import logging
import shutil
from dataclasses import dataclass
from pathlib import Path
from typing import Optional
import pytesseract
from django.conf import settings
from PIL import Image, ImageOps

logger = logging.getLogger(__name__)


@dataclass
class OcrResult:
    text: str
    confidence: Optional[float]
    success: bool
    error: str = ""


def configure_tesseract() -> Optional[str]:
    cmd = settings.TESSERACT_CMD or shutil.which("tesseract")
    if cmd and Path(cmd).exists():
        pytesseract.pytesseract.tesseract_cmd = cmd
        return cmd
    return None


def run_ocr_on_image(image_path: Path, lang: str = "eng") -> OcrResult:
    if not configure_tesseract():
        return OcrResult(
            text="",
            confidence=None,
            success=False,
            error="Tesseract OCR executable is not installed or configured.",
        )

    try:
        with Image.open(image_path) as img:
            gray = ImageOps.grayscale(img)
            data = pytesseract.image_to_data(
                gray, lang=lang, output_type=pytesseract.Output.DICT, config="--oem 3 --psm 6"
            )
            text = pytesseract.image_to_string(gray, lang=lang, config="--oem 3 --psm 6").strip()

        confidences = []
        for conf in data.get("conf", []):
            try:
                val = float(conf)
                if val >= 0:
                    confidences.append(val)
            except (TypeError, ValueError):
                continue

        avg_conf = round(sum(confidences) / len(confidences), 2) if confidences else None
        return OcrResult(text=text, confidence=avg_conf, success=True)
    except Exception as exc:
        logger.warning("OCR failed for %s: %s", image_path.name, exc)
        return OcrResult(text="", confidence=None, success=False, error=f"OCR processing failed: {type(exc).__name__}")
