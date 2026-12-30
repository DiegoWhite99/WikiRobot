"""Cliente mínimo de Groq para la actualización automática (respuestas en JSON). Adaptado de WikiIA."""
from __future__ import annotations

import json
import time

import requests

GROQ_URL = "https://api.groq.com/openai/v1"


class ErrorLLM(Exception):
    pass


def pedir_json(clave: str, modelo: str, sistema: str, usuario: str) -> dict:
    cuerpo = {"model": modelo, "temperature": 0, "max_completion_tokens": 2500, "response_format": {"type": "json_object"},
              "messages": [{"role": "system", "content": sistema}, {"role": "user", "content": usuario}]}
    if "gpt-oss" in modelo:
        cuerpo["reasoning_effort"] = "low"
    for intento in range(3):
        try:
            r = requests.post(f"{GROQ_URL}/chat/completions", json=cuerpo, timeout=90,
                              headers={"Authorization": f"Bearer {clave}"})
        except requests.RequestException as e:
            raise ErrorLLM(f"sin conexión con Groq ({e.__class__.__name__})") from None
        if r.status_code == 429 and intento < 2:
            try:
                espera = float(r.headers.get("retry-after", 20))
            except ValueError:
                espera = 20.0
            if espera <= 60:
                time.sleep(espera + 1)
                continue
        if not r.ok:
            raise ErrorLLM(f"Groq respondió {r.status_code}")
        try:
            datos = json.loads(r.json()["choices"][0]["message"]["content"])
        except (ValueError, KeyError, TypeError):
            raise ErrorLLM("Groq no devolvió un JSON válido") from None
        if not isinstance(datos, dict):
            raise ErrorLLM("Groq no devolvió un objeto JSON")
        return datos
    raise ErrorLLM("Groq sigue ocupado")
