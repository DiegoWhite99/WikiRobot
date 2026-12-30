from __future__ import annotations

import io

from pypdf import PdfReader


def texto_pdf(datos: bytes) -> str:
    return "\n".join((p.extract_text() or "") for p in PdfReader(io.BytesIO(datos)).pages)
