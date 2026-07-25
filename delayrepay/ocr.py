"""PDF text extraction, OCR fallback and barcode decoding.

Everything here depends on optional third-party libraries. Each function
imports its dependency lazily and raises a clear, actionable error if the
library is missing, so the pure-Python core (parsing, operator resolution,
compensation) works with no system packages installed.

Dependency map (see requirements.txt):
    * text layer  -> pypdf
    * OCR         -> pdf2image + pytesseract (needs poppler + tesseract binaries)
    * barcode     -> pdf2image + pyzbar     (needs poppler + zbar binary)
"""

from __future__ import annotations

from typing import List, Optional


class MissingDependency(RuntimeError):
    """A required optional dependency is not installed."""


def extract_pdf_text(path: str) -> str:
    """Return the embedded text layer of a PDF (empty string if none)."""
    try:
        from pypdf import PdfReader
    except ImportError as e:  # pragma: no cover - env dependent
        raise MissingDependency(
            "pypdf is required to read PDF tickets. Install it with "
            "`pip install pypdf`."
        ) from e

    reader = PdfReader(path)
    parts: List[str] = []
    for page in reader.pages:
        try:
            parts.append(page.extract_text() or "")
        except Exception:  # pragma: no cover - malformed page
            continue
    return "\n".join(parts)


def ocr_pdf(path: str, dpi: int = 300) -> str:
    """OCR a scanned/flat PDF ticket and return the recognised text."""
    images = _render_pdf(path, dpi)
    try:
        import pytesseract
    except ImportError as e:  # pragma: no cover - env dependent
        raise MissingDependency(
            "pytesseract is required for OCR. Install it with "
            "`pip install pytesseract` and ensure the `tesseract` binary is "
            "on PATH."
        ) from e
    return "\n".join(pytesseract.image_to_string(img) for img in images)


def decode_barcode(path: str, dpi: int = 300) -> Optional[str]:
    """Decode the first 2D barcode found in a PDF ticket, if any.

    UK rail e-tickets carry an Aztec barcode. Its payload is a binary RSP
    format rather than plain text, so we return the raw decoded bytes as a
    latin-1 string for callers that want to inspect it; most field extraction
    should rely on the PDF text layer instead.
    """
    images = _render_pdf(path, dpi)
    try:
        from pyzbar.pyzbar import decode
    except ImportError as e:  # pragma: no cover - env dependent
        raise MissingDependency(
            "pyzbar is required to decode ticket barcodes. Install it with "
            "`pip install pyzbar` and ensure the `zbar` library is present."
        ) from e
    for img in images:
        for result in decode(img):
            try:
                return result.data.decode("latin-1")
            except Exception:  # pragma: no cover
                return repr(result.data)
    return None


def _render_pdf(path: str, dpi: int):
    try:
        from pdf2image import convert_from_path
    except ImportError as e:  # pragma: no cover - env dependent
        raise MissingDependency(
            "pdf2image is required to rasterise PDFs for OCR/barcodes. Install "
            "it with `pip install pdf2image` and ensure `poppler` is installed."
        ) from e
    return convert_from_path(path, dpi=dpi)
