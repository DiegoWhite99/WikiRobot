"""Rutas y variables de entorno (.env en local, Secrets en Streamlit Cloud)."""
from __future__ import annotations

import os
import sys
from dataclasses import dataclass
from pathlib import Path

RAIZ = Path(__file__).resolve().parent.parent
DATOS = RAIZ / "data"
DB_RUTA = RAIZ / "wikirobot.db"
USER_AGENT = "WikiRobot/1.0 (catalogo de robots)"

try:
    from dotenv import load_dotenv

    load_dotenv(RAIZ / ".env")
except ImportError:
    pass


def _valor(nombre: str, defecto: str = "") -> str:
    valor = (os.getenv(nombre) or "").strip()
    if not valor and "streamlit" in sys.modules:
        try:
            valor = str(sys.modules["streamlit"].secrets.get(nombre, "")).strip()
        except Exception:  # noqa: BLE001 - no hay secrets.toml
            valor = ""
    return valor or defecto


@dataclass(frozen=True)
class Config:
    groq_api_key: str
    groq_modelo: str
    groq_modelo_guia: str
    github_token: str
    notebooklm_url: str
    clave_actualizar: str = ""


def cargar_config() -> Config:
    return Config(
        groq_api_key=_valor("GROQ_API_KEY"),
        groq_modelo=_valor("GROQ_MODELO", "openai/gpt-oss-120b"),
        groq_modelo_guia=_valor("GROQ_MODELO_GUIA", "openai/gpt-oss-20b"),
        github_token=_valor("GITHUB_TOKEN"),
        notebooklm_url=_valor("NOTEBOOKLM_URL"),
        clave_actualizar=_valor("CLAVE_ACTUALIZAR"),
    )
