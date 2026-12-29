"""OCR processor for scanned PDF pages using RapidOCR, Tesseract, or Windows native WinRT OCR."""

from __future__ import annotations

import os
import subprocess
import tempfile
from io import BytesIO
from pathlib import Path
from typing import List, Optional, Tuple

from config.logging_config import get_logger
from modules.pdf_extractor import PDFExtractor

logger = get_logger("ocr_processor")

_WINDOWS_OCR_PS_SCRIPT = r"""
param([string]$ImagePath)
$ErrorActionPreference = 'Stop'
Add-Type -AssemblyName System.Runtime.WindowsRuntime
$asTaskGeneric = ([System.WindowsRuntimeSystemExtensions].GetMethods() | Where-Object {
    $_.Name -eq 'AsTask' -and $_.GetParameters().Count -eq 1 -and
    $_.GetParameters()[0].ParameterType.Name -eq 'IAsyncOperation`1'
})[0]
function Await($WinRtTask, $ResultType) {
    $asTask = $asTaskGeneric.MakeGenericMethod($ResultType)
    $netTask = $asTask.Invoke($null, @($WinRtTask))
    $netTask.Wait(-1) | Out-Null
    return $netTask.Result
}
[void][Windows.Storage.StorageFile,Windows.Storage,ContentType=WindowsRuntime]
[void][Windows.Graphics.Imaging.BitmapDecoder,Windows.Graphics.Imaging,ContentType=WindowsRuntime]
[void][Windows.Media.Ocr.OcrEngine,Windows.Foundation,ContentType=WindowsRuntime]
$file = Await ([Windows.Storage.StorageFile]::GetFileFromPathAsync($ImagePath)) ([Windows.Storage.StorageFile])
$stream = Await ($file.OpenAsync([Windows.Storage.FileAccessMode]::Read)) ([Windows.Storage.Streams.IRandomAccessStream])
$decoder = Await ([Windows.Graphics.Imaging.BitmapDecoder]::CreateAsync($stream)) ([Windows.Graphics.Imaging.BitmapDecoder])
$bitmap = Await ($decoder.GetSoftwareBitmapAsync()) ([Windows.Graphics.Imaging.SoftwareBitmap])
$engine = [Windows.Media.Ocr.OcrEngine]::TryCreateFromUserProfileLanguages()
$result = Await ($engine.RecognizeAsync($bitmap)) ([Windows.Media.Ocr.OcrResult])
$lines = $result.Lines | ForEach-Object { $_.Text }
[Console]::OutputEncoding = [System.Text.Encoding]::UTF8
Write-Output ($lines -join "`n")
"""


class OCRProcessor:
    """Lazy-loaded local OCR engine supporting RapidOCR, Tesseract, and Windows 10/11 WinRT OCR."""

    def __init__(self) -> None:
        self._rapid_ocr = None
        self._backend_name: Optional[str] = None
        self._init_attempted = False

    def _ensure_engine(self) -> Optional[str]:
        if self._init_attempted:
            return self._backend_name
        self._init_attempted = True

        # 1. Prefer RapidOCR (ONNXRuntime)
        try:
            from rapidocr_onnxruntime import RapidOCR

            self._rapid_ocr = RapidOCR()
            self._backend_name = "rapidocr"
            logger.info("Initialized RapidOCR engine for scanned PDF pages.")
            return self._backend_name
        except Exception as exc:
            logger.warning("RapidOCR unavailable (%s); checking fallback OCR engines.", exc)

        # 2. Optional Tesseract fallback if installed on the system
        try:
            import pytesseract

            _ = pytesseract.get_tesseract_version()
            self._backend_name = "tesseract"
            logger.info("Initialized Tesseract OCR engine.")
            return self._backend_name
        except Exception:
            pass

        # 3. Native Windows 10/11 WinRT OCR (zero external DLL/install dependencies)
        if os.name == "nt":
            try:
                check = subprocess.run(
                    [
                        "powershell",
                        "-NoProfile",
                        "-NonInteractive",
                        "-Command",
                        (
                            "Add-Type -AssemblyName System.Runtime.WindowsRuntime; "
                            "[void][Windows.Media.Ocr.OcrEngine,Windows.Foundation,ContentType=WindowsRuntime]; "
                            "if ($null -ne [Windows.Media.Ocr.OcrEngine]::TryCreateFromUserProfileLanguages()) { exit 0 } else { exit 1 }"
                        ),
                    ],
                    capture_output=True,
                    timeout=10,
                    check=False,
                )
                if check.returncode == 0:
                    self._backend_name = "windows_ocr"
                    logger.info("Initialized Windows native WinRT OCR engine.")
                    return self._backend_name
            except Exception as exc:
                logger.warning("Windows native OCR probe failed: %s", exc)

        logger.warning("No local OCR backend available.")
        self._backend_name = None
        return None

    @property
    def backend_name(self) -> str:
        backend = self._ensure_engine()
        return backend or "unavailable"

    def ocr_image_bytes(self, image_bytes: bytes) -> str:
        """Run OCR on PNG/JPEG image bytes and return extracted plain text."""
        backend = self._ensure_engine()
        if backend is None:
            return ""

        if backend == "rapidocr" and self._rapid_ocr is not None:
            try:
                import numpy as np
                from PIL import Image

                img = Image.open(BytesIO(image_bytes)).convert("RGB")
                result, _ = self._rapid_ocr(np.array(img))
                if not result:
                    return ""
                lines = [str(item[1]).strip() for item in result if len(item) >= 2 and item[1]]
                return "\n".join(lines).strip()
            except Exception as exc:
                logger.error("RapidOCR failed on image: %s", exc)
                return ""

        if backend == "tesseract":
            try:
                import pytesseract
                from PIL import Image

                img = Image.open(BytesIO(image_bytes)).convert("RGB")
                return (pytesseract.image_to_string(img) or "").strip()
            except Exception as exc:
                logger.error("Tesseract OCR failed on image: %s", exc)
                return ""

        if backend == "windows_ocr":
            return self._run_windows_ocr(image_bytes)

        return ""

    @staticmethod
    def _run_windows_ocr(image_bytes: bytes) -> str:
        tmp_img: Optional[Path] = None
        tmp_ps1: Optional[Path] = None
        try:
            with tempfile.NamedTemporaryFile(suffix=".png", delete=False) as img_f:
                img_f.write(image_bytes)
                tmp_img = Path(img_f.name)
            with tempfile.NamedTemporaryFile(
                mode="w", suffix=".ps1", encoding="utf-8", delete=False
            ) as ps_f:
                ps_f.write(_WINDOWS_OCR_PS_SCRIPT)
                tmp_ps1 = Path(ps_f.name)

            proc = subprocess.run(
                [
                    "powershell",
                    "-NoProfile",
                    "-NonInteractive",
                    "-ExecutionPolicy",
                    "Bypass",
                    "-File",
                    str(tmp_ps1),
                    str(tmp_img),
                ],
                capture_output=True,
                text=True,
                encoding="utf-8",
                errors="replace",
                timeout=30,
                check=False,
            )
            if proc.returncode == 0:
                return (proc.stdout or "").strip()
            logger.error("Windows WinRT OCR failed: %s", proc.stderr)
            return ""
        except Exception as exc:
            logger.error("Windows WinRT OCR execution error: %s", exc)
            return ""
        finally:
            for p in (tmp_img, tmp_ps1):
                if p and p.exists():
                    try:
                        p.unlink()
                    except OSError:
                        pass

    def ocr_pdf_pages(
        self,
        file_path: Path,
        page_numbers: List[int],
        dpi: int = 200,
    ) -> List[Tuple[int, str]]:
        """Render specified 1-indexed PDF pages and run OCR on each."""
        if not page_numbers:
            return []
        if self._ensure_engine() is None:
            logger.warning("Skipping OCR for %d page(s): no OCR engine installed.", len(page_numbers))
            return []

        results: List[Tuple[int, str]] = []
        for page_num in page_numbers:
            try:
                png_bytes = PDFExtractor.render_page_image(file_path, page_number=page_num, dpi=dpi)
                text = self.ocr_image_bytes(png_bytes)
                results.append((page_num, text))
            except Exception as exc:
                logger.error("OCR failed on %s page %d: %s", file_path.name, page_num, exc)
                results.append((page_num, ""))
        return results
