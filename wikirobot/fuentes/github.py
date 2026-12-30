from __future__ import annotations

import requests

from ..config import USER_AGENT


def repositorio(repo_url: str, token: str = "") -> dict:
    """Estrellas, licencia, último cambio y si está archivado."""
    nombre = repo_url.removeprefix("https://github.com/").strip("/")
    cab = {"User-Agent": USER_AGENT, "Accept": "application/vnd.github+json"}
    if token:
        cab["Authorization"] = f"Bearer {token}"
    r = requests.get(f"https://api.github.com/repos/{nombre}", headers=cab, timeout=20)
    r.raise_for_status()
    d = r.json()
    licencia = (d.get("license") or {}).get("spdx_id")
    return {"estrellas": d["stargazers_count"], "ultimo_push": d["pushed_at"][:10], "archivado": bool(d["archived"]),
            "licencia": licencia if licencia not in (None, "NOASSERTION") else None}
