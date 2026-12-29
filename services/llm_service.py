"""Unified LangChain + HuggingFace LLM service with retries, timeouts, and honest fallback."""

from __future__ import annotations

import json
import os
import re
import time
from dataclasses import dataclass
from typing import Any, Callable, Dict, Iterator, Optional

from config.logging_config import get_logger
from config.settings import MODEL_REGISTRY, AppSettings, ModelSpec, get_settings

logger = get_logger("llm_service")


@dataclass
class LLMResult:
    """Result returned by LLMService invocations."""

    text: str
    model_name: str
    used_fallback: bool = False
    fallback_reason: str = ""
    latency_sec: float = 0.0


class LLMService:
    """Manages HuggingFace LLM invocation via LangChain with resilient error handling."""

    def __init__(
        self,
        settings: Optional[AppSettings] = None,
        api_token: Optional[str] = None,
        mock_handler: Optional[Callable[[str, str], str]] = None,
    ) -> None:
        self.settings = settings or get_settings()
        self._api_token = (
            api_token
            if api_token is not None
            else (os.getenv("HUGGINGFACEHUB_API_TOKEN") or self.settings.huggingface_api_token)
        ).strip()
        self._mock_handler = mock_handler
        self._client_cache: Dict[tuple, Any] = {}

    @property
    def has_api_token(self) -> bool:
        return bool(self._api_token and self._api_token != "your_huggingface_token_here")

    def set_api_token(self, token: str) -> None:
        cleaned = (token or "").strip()
        if cleaned != self._api_token:
            self._api_token = cleaned
            self._client_cache.clear()

    def get_model_spec(self, model_name: str) -> ModelSpec:
        if model_name in MODEL_REGISTRY:
            return MODEL_REGISTRY[model_name]
        # Allow custom HuggingFace repo IDs directly
        is_chat = "flan-t5" not in model_name.lower()
        return ModelSpec(
            display_name=model_name,
            repo_id=model_name,
            is_chat=is_chat,
            description="Custom HuggingFace model repository.",
        )

    def _get_langchain_model(
        self,
        model_name: str,
        temperature: float,
        max_new_tokens: int,
        timeout: int,
    ):
        """Lazily initialize and cache LangChain HuggingFaceEndpoint / ChatHuggingFace."""
        cache_key = (model_name, round(temperature, 2), max_new_tokens, timeout)
        if cache_key in self._client_cache:
            return self._client_cache[cache_key]

        spec = self.get_model_spec(model_name)
        from langchain_huggingface import ChatHuggingFace, HuggingFaceEndpoint

        endpoint = HuggingFaceEndpoint(
            repo_id=spec.repo_id,
            huggingfacehub_api_token=self._api_token,
            temperature=max(temperature, 0.01),
            max_new_tokens=max_new_tokens,
            timeout=timeout,
        )
        if spec.is_chat:
            model = ChatHuggingFace(llm=endpoint)
        else:
            model = endpoint

        self._client_cache[cache_key] = (model, spec.is_chat)
        return model, spec.is_chat

    def _invoke_hf_inference_client(
        self,
        spec: ModelSpec,
        prompt: str,
        system_prompt: Optional[str],
        temperature: float,
        max_new_tokens: int,
        timeout: int,
    ) -> str:
        """Secondary fallback using huggingface_hub.InferenceClient directly."""
        from huggingface_hub import InferenceClient

        client = InferenceClient(token=self._api_token, timeout=timeout)
        if spec.is_chat:
            messages = []
            if system_prompt:
                messages.append({"role": "system", "content": system_prompt})
            messages.append({"role": "user", "content": prompt})
            resp = client.chat_completion(
                model=spec.repo_id,
                messages=messages,
                temperature=max(temperature, 0.01),
                max_tokens=max_new_tokens,
            )
            return (resp.choices[0].message.content or "").strip()

        text = client.text_generation(
            prompt,
            model=spec.repo_id,
            max_new_tokens=max_new_tokens,
            temperature=max(temperature, 0.01),
        )
        return (text or "").strip()

    def generate(
        self,
        prompt: str,
        *,
        model_name: Optional[str] = None,
        system_prompt: Optional[str] = None,
        temperature: Optional[float] = None,
        max_new_tokens: Optional[int] = None,
        timeout: Optional[int] = None,
        fallback_fn: Optional[Callable[[], str]] = None,
    ) -> LLMResult:
        """Invoke the configured LLM with retries and optional honest local fallback."""
        chosen_model = model_name or self.settings.default_llm_model
        temp = self.settings.llm_temperature if temperature is None else temperature
        max_tok = self.settings.llm_max_new_tokens if max_new_tokens is None else max_new_tokens
        req_timeout = self.settings.llm_timeout_seconds if timeout is None else timeout
        start = time.perf_counter()

        # Testing / deterministic mock hook
        if self._mock_handler is not None:
            text = self._mock_handler(prompt, chosen_model)
            return LLMResult(
                text=text,
                model_name=chosen_model,
                used_fallback=False,
                latency_sec=time.perf_counter() - start,
            )

        if not self.has_api_token:
            reason = (
                "HUGGINGFACEHUB_API_TOKEN is not configured. Configure it in .env or Settings "
                "to enable remote HuggingFace LLM inference."
            )
            logger.warning("LLM call skipped (%s): %s", chosen_model, reason)
            if fallback_fn is not None:
                return LLMResult(
                    text=fallback_fn(),
                    model_name=f"{chosen_model} (Local Extractive Fallback)",
                    used_fallback=True,
                    fallback_reason=reason,
                    latency_sec=time.perf_counter() - start,
                )
            return LLMResult(
                text=f"Unable to reach HuggingFace LLM: {reason}",
                model_name=chosen_model,
                used_fallback=True,
                fallback_reason=reason,
                latency_sec=time.perf_counter() - start,
            )

        spec = self.get_model_spec(chosen_model)
        last_error: Optional[Exception] = None
        max_attempts = max(1, self.settings.llm_max_retries + 1)

        for attempt in range(1, max_attempts + 1):
            try:
                model, is_chat = self._get_langchain_model(
                    chosen_model, temp, max_tok, req_timeout
                )
                if is_chat:
                    from langchain_core.messages import HumanMessage, SystemMessage

                    msgs = []
                    if system_prompt:
                        msgs.append(SystemMessage(content=system_prompt))
                    msgs.append(HumanMessage(content=prompt))
                    response = model.invoke(msgs)
                    content = getattr(response, "content", str(response))
                else:
                    full_prompt = f"{system_prompt}\n\n{prompt}" if system_prompt else prompt
                    content = model.invoke(full_prompt)
                    if not isinstance(content, str):
                        content = getattr(content, "content", str(content))

                cleaned = (content or "").strip()
                if cleaned:
                    return LLMResult(
                        text=cleaned,
                        model_name=chosen_model,
                        used_fallback=False,
                        latency_sec=time.perf_counter() - start,
                    )
                raise RuntimeError("Model returned an empty response.")
            except Exception as exc:
                last_error = exc
                logger.warning(
                    "LangChain invocation failed for %s (attempt %d/%d): %s",
                    chosen_model,
                    attempt,
                    max_attempts,
                    exc,
                )
                # Try InferenceClient direct fallback on second failure or provider routing error
                try:
                    direct_text = self._invoke_hf_inference_client(
                        spec, prompt, system_prompt, temp, max_tok, req_timeout
                    )
                    if direct_text:
                        return LLMResult(
                            text=direct_text,
                            model_name=chosen_model,
                            used_fallback=False,
                            latency_sec=time.perf_counter() - start,
                        )
                except Exception as direct_exc:
                    last_error = direct_exc
                    logger.warning(
                        "Direct InferenceClient failed for %s: %s", chosen_model, direct_exc
                    )

                if attempt < max_attempts:
                    time.sleep(min(2.0 * attempt, 4.0))

        reason = f"HuggingFace model '{spec.repo_id}' failed after {max_attempts} attempts: {last_error}"
        logger.error(reason)
        if fallback_fn is not None:
            return LLMResult(
                text=fallback_fn(),
                model_name=f"{chosen_model} (Local Extractive Fallback)",
                used_fallback=True,
                fallback_reason=reason,
                latency_sec=time.perf_counter() - start,
            )
        return LLMResult(
            text=f"Error invoking {chosen_model}: {last_error}",
            model_name=chosen_model,
            used_fallback=True,
            fallback_reason=reason,
            latency_sec=time.perf_counter() - start,
        )

    def stream_text(self, text: str, chunk_size: int = 18) -> Iterator[str]:
        """Yield text chunks smoothly for Streamlit st.write_stream."""
        for idx in range(0, len(text), chunk_size):
            yield text[idx : idx + chunk_size]

    @staticmethod
    def parse_json_response(raw_text: str) -> Optional[Dict[str, Any]]:
        """Safely extract and parse a JSON object from an LLM response."""
        if not raw_text:
            return None
        candidate = raw_text.strip()
        # Strip markdown fences if present
        fence_match = re.search(r"```(?:json)?\s*(\{.*?\})\s*```", candidate, re.DOTALL)
        if fence_match:
            candidate = fence_match.group(1)
        else:
            start = candidate.find("{")
            end = candidate.rfind("}")
            if start != -1 and end != -1 and end > start:
                candidate = candidate[start : end + 1]

        try:
            parsed = json.loads(candidate)
            return parsed if isinstance(parsed, dict) else None
        except json.JSONDecodeError:
            # Remove trailing commas before } or ]
            repaired = re.sub(r",\s*([}\]])", r"\1", candidate)
            try:
                parsed = json.loads(repaired)
                return parsed if isinstance(parsed, dict) else None
            except json.JSONDecodeError:
                return None
