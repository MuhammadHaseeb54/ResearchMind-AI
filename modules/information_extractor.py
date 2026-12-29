"""Structured research information extraction module — never invents missing values."""

from __future__ import annotations

import json
import re
from typing import Any, Dict, List, Optional, Tuple

from database.models import Document, DocumentPage
from database.repository import ResearchRepository
from prompts.templates import INFORMATION_EXTRACTION_PROMPT
from services.llm_service import LLMService
from services.schema_models import ExtractedPaperInfo


class InformationExtractor:
    """Extracts 16 structured academic fields from an uploaded research paper."""

    def __init__(
        self,
        *,
        repository: ResearchRepository,
        llm_service: LLMService,
    ) -> None:
        self.repository = repository
        self.llm_service = llm_service

    def extract(
        self,
        document: Document,
        *,
        model_name: str = "Zephyr-7B",
        save_to_db: bool = True,
    ) -> ExtractedPaperInfo:
        pages = self.repository.get_document_pages(document.id)
        if not pages:
            raise ValueError(f"Document #{document.id} has no extracted pages.")

        baseline = self._heuristic_extract(document, pages)
        spec = self.llm_service.get_model_spec(model_name)

        # Build representative excerpt budget covering front matter, methods, experiments, limitations, references
        excerpts = self._select_extraction_context(
            pages, max_chars=max(2600, int(spec.max_context_chars * 0.85))
        )
        prompt = INFORMATION_EXTRACTION_PROMPT.format(
            paper_title=document.title,
            document_text=excerpts,
        )

        res = self.llm_service.generate(
            prompt,
            model_name=model_name,
            temperature=0.1,
            max_new_tokens=1100,
            fallback_fn=lambda: json.dumps(baseline.model_dump(), ensure_ascii=False),
        )

        parsed = self.llm_service.parse_json_response(res.text)
        if parsed and not res.used_fallback:
            extracted = self._merge_with_baseline(baseline, parsed, res.used_fallback, res.fallback_reason)
        else:
            extracted = baseline.model_copy(
                update={
                    "used_fallback": res.used_fallback,
                    "fallback_note": res.fallback_reason,
                }
            )

        if save_to_db:
            self.repository.save_extracted_info(
                document_id=document.id,
                model_name=res.model_name,
                result_data=extracted.model_dump(),
            )

        return extracted

    @staticmethod
    def _select_extraction_context(pages: List[DocumentPage], max_chars: int) -> str:
        """Select high-value pages (first 2 pages + methods/results/limitations + last 2 pages)."""
        if len(pages) <= 6:
            chosen = pages
        else:
            selected_indices = {0, 1, len(pages) - 2, len(pages) - 1}
            priority_terms = (
                "method", "dataset", "experiment", "result", "metric", "limitation", "future work", "conclusion"
            )
            for idx, page in enumerate(pages):
                low = (page.section_heading + " " + page.text[:500]).lower()
                if any(t in low for t in priority_terms):
                    selected_indices.add(idx)
            chosen = [pages[i] for i in sorted(selected_indices)]

        parts: List[str] = []
        total = 0
        for p in chosen:
            block = f"[Page {p.page_number} | {p.section_heading or 'Body'}]\n{p.text}"
            if total + len(block) > max_chars and parts:
                remaining = max_chars - total
                if remaining > 300:
                    parts.append(block[:remaining])
                break
            parts.append(block)
            total += len(block)
        return "\n\n---\n\n".join(parts)

    @staticmethod
    def _find_lines_with_pages(
        pages: List[DocumentPage], keywords: Tuple[str, ...], limit: int = 5
    ) -> Tuple[List[str], List[int]]:
        hits: List[str] = []
        hit_pages: List[int] = []
        for page in pages:
            cleaned = re.sub(r"\s+", " ", page.text or "")
            for sent in re.split(r"(?<=[.!?])\s+", cleaned):
                s = sent.strip()
                if len(s) < 25:
                    continue
                low = s.lower()
                if any(kw in low for kw in keywords):
                    hits.append(f"{s} (p. {page.page_number})")
                    if page.page_number not in hit_pages:
                        hit_pages.append(page.page_number)
                    if len(hits) >= limit:
                        return hits, hit_pages
        return hits, hit_pages

    @classmethod
    def _heuristic_extract(cls, document: Document, pages: List[DocumentPage]) -> ExtractedPaperInfo:
        full_text = "\n".join(p.text for p in pages)
        source_pages: Dict[str, List[int]] = {}

        authors = [a.strip() for a in re.split(r"[,;]", document.authors or "") if a.strip()]
        keywords = [k.strip() for k in re.split(r"[,;·•]", document.keywords or "") if k.strip()]

        objectives, obj_pages = cls._find_lines_with_pages(
            pages, ("we propose", "objective", "our goal", "this paper presents", "we introduce"), 4
        )
        source_pages["research_objectives"] = obj_pages

        method_hits, meth_pages = cls._find_lines_with_pages(
            pages, ("methodology", "proposed method", "architecture", "framework", "pipeline", "trained using"), 3
        )
        source_pages["methodology"] = meth_pages

        # Dataset names & sizes
        dataset_matches = re.findall(
            r"\b(ImageNet(?:-\d+[kK]?)?|CIFAR-(?:10|100)|MNIST|COCO|SQuAD(?: v?\d\.\d)?|"
            r"WMT\s?\d{2,4}|GLUE|SuperGLUE|MMLU|PubMed|MIMIC-(?:III|IV)|arXiv|WikiText-\d+|"
            r"BookCorpus|Common Crawl|MS MARCO|Natural Questions|HotpotQA|SciFact|BioASQ)\b",
            full_text,
            re.IGNORECASE,
        )
        dataset_names = list(dict.fromkeys(dataset_matches))[:12]

        dataset_sizes: Dict[str, str] = {}
        for ds in dataset_names:
            size_match = re.search(
                rf"{re.escape(ds)}[^.\n]{{0,80}}?\b(\d[\d,\.]*\s*(?:k|K|M|B|million|thousand|samples|examples|images|papers|documents|sentences|pairs))",
                full_text,
                re.IGNORECASE,
            )
            if size_match:
                dataset_sizes[ds] = size_match.group(1).strip()

        algo_matches = re.findall(
            r"\b(AdamW?|SGD|RMSProp|Backpropagation|Beam Search|Contrastive Learning|Fine-tuning|"
            r"LoRA|QLoRA|BM25|TF-IDF|FAISS|HNSW|K-Means|PCA|SVD|Gradient Descent|Dropout|BatchNorm|LayerNorm)\b",
            full_text,
            re.IGNORECASE,
        )
        algorithms = list(dict.fromkeys(algo_matches))[:12]

        arch_matches = re.findall(
            r"\b(Transformer|Encoder-Decoder|BERT|RoBERTa|GPT-[234]|ResNet(?:-\d+)?|VGG(?:-\d+)?|"
            r"ViT|CLIP|U-Net|CNN|RNN|LSTM|GRU|GNN|GAT|GCN|MLP|Autoencoder|VAE|GAN|Diffusion|T5|Llama|Mistral|Zephyr)\b",
            full_text,
        )
        architectures = list(dict.fromkeys(arch_matches))[:12]

        metric_matches = re.findall(
            r"\b(Accuracy|F1(?:-score)?|BLEU(?:-\d+)?|ROUGE(?:-[12L])?|Precision|Recall|AUC(?:-ROC)?|"
            r"mAP|IoU|MSE|RMSE|MAE|Perplexity|MRR|NDCG|Exact Match)\b",
            full_text,
            re.IGNORECASE,
        )
        metrics = list(dict.fromkeys(metric_matches))[:12]

        results, res_pages = cls._find_lines_with_pages(
            pages, ("achieve", "outperform", "accuracy of", "f1 of", "bleu", "improvement of", "score of"), 5
        )
        source_pages["experimental_results"] = res_pages

        limitations, lim_pages = cls._find_lines_with_pages(
            pages, ("limitation", "drawback", "weakness", "threat to validity", "constrained by", "computational cost"), 5
        )
        source_pages["limitations"] = lim_pages

        future_work, fut_pages = cls._find_lines_with_pages(
            pages, ("future work", "future research", "future direction", "plan to extend", "remains open"), 5
        )
        source_pages["future_work"] = fut_pages

        references = cls._extract_references(pages)

        return ExtractedPaperInfo(
            paper_title=document.title or "Not specified in document",
            authors=authors,
            publication_year=document.publication_year or "Not specified in document",
            abstract=document.abstract or "Not specified in document",
            keywords=keywords,
            research_objectives=objectives,
            methodology=" ".join(method_hits) if method_hits else "Not specified in document",
            dataset_names=dataset_names,
            dataset_sizes=dataset_sizes,
            algorithms=algorithms,
            model_architectures=architectures,
            evaluation_metrics=metrics,
            experimental_results=results,
            limitations=limitations,
            future_work=future_work,
            references=references,
            source_pages=source_pages,
        )

    @staticmethod
    def _extract_references(pages: List[DocumentPage], limit: int = 20) -> List[str]:
        refs: List[str] = []
        in_refs = False
        for page in pages:
            lines = [ln.strip() for ln in (page.text or "").splitlines() if ln.strip()]
            for ln in lines:
                if re.match(r"^(?:\d+\.?\s+)?references\b|^bibliography\b", ln, re.IGNORECASE):
                    in_refs = True
                    continue
                if not in_refs:
                    continue
                if re.match(r"^\[\d+\]\s+.{15,}", ln) or re.match(r"^\d+\.\s+[A-Z].{15,}", ln):
                    refs.append(ln[:300])
                elif len(ln) > 35 and re.search(r"\b(19|20)\d{2}\b", ln):
                    refs.append(ln[:300])
                if len(refs) >= limit:
                    return refs
        return refs

    @staticmethod
    def _merge_with_baseline(
        baseline: ExtractedPaperInfo,
        parsed: Dict[str, Any],
        used_fallback: bool,
        fallback_note: str,
    ) -> ExtractedPaperInfo:
        def _str(key: str, default: str) -> str:
            val = str(parsed.get(key) or "").strip()
            if not val or val.lower() in {"none", "null", "n/a", "unknown"}:
                return default
            return val

        def _lst(key: str, default: List[str]) -> List[str]:
            val = parsed.get(key)
            if isinstance(val, list):
                cleaned = [str(x).strip() for x in val if str(x).strip()]
                if cleaned:
                    return cleaned
            return default

        ds_sizes = dict(baseline.dataset_sizes)
        if isinstance(parsed.get("dataset_sizes"), dict):
            for k, v in parsed["dataset_sizes"].items():
                if str(k).strip() and str(v).strip():
                    ds_sizes[str(k).strip()] = str(v).strip()

        return ExtractedPaperInfo(
            paper_title=_str("paper_title", baseline.paper_title),
            authors=_lst("authors", baseline.authors),
            publication_year=_str("publication_year", baseline.publication_year),
            abstract=_str("abstract", baseline.abstract),
            keywords=_lst("keywords", baseline.keywords),
            research_objectives=_lst("research_objectives", baseline.research_objectives),
            methodology=_str("methodology", baseline.methodology),
            dataset_names=_lst("dataset_names", baseline.dataset_names),
            dataset_sizes=ds_sizes,
            algorithms=_lst("algorithms", baseline.algorithms),
            model_architectures=_lst("model_architectures", baseline.model_architectures),
            evaluation_metrics=_lst("evaluation_metrics", baseline.evaluation_metrics),
            experimental_results=_lst("experimental_results", baseline.experimental_results),
            limitations=_lst("limitations", baseline.limitations),
            future_work=_lst("future_work", baseline.future_work),
            references=_lst("references", baseline.references),
            source_pages=baseline.source_pages,
            used_fallback=used_fallback,
            fallback_note=fallback_note,
        )
