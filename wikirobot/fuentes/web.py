"""Descarga respetuosa de páginas: consulta robots.txt y no insiste si el sitio bloquea."""
from __future__ import annotations

from urllib.parse import urlparse
from urllib.robotparser import RobotFileParser

import requests
from bs4 import BeautifulSoup

from ..config import USER_AGENT
from .pdf import texto_pdf

# Lo restringe su robots.txt o bloquean la lectura automática: solo carga manual.
NO_AUTOMATIZAR = ("milremrobotics.com", "clearpathrobotics.com", "kinovarobotics.com", "anybotics.com", "burro.ai",
                  "solinftec.com", "edelkrone.com", "farmdroid.com", "farmdroid.dk", "raspberrypi.com", "espressif.com")
LIMITE = 25 * 1024 * 1024


class NoPermitido(Exception):
    pass


class Descargador:
    def __init__(self):
        self.sesion = requests.Session()
        self.sesion.headers["User-Agent"] = USER_AGENT
        self._robots: dict[str, RobotFileParser] = {}

    def permitido(self, url: str) -> bool:
        p = urlparse(url)
        host = p.netloc.lower().split(":")[0]
        if any(host == h or host.endswith("." + h) for h in NO_AUTOMATIZAR):
            return False
        base = f"{p.scheme}://{p.netloc}"
        if base not in self._robots:
            rp = RobotFileParser()
            try:
                r = self.sesion.get(base + "/robots.txt", timeout=15)
                if r.status_code in (401, 403):
                    rp.disallow_all = True
                elif r.status_code >= 500:  # el sitio falla: no se asume permiso
                    rp.disallow_all = True
                else:
                    rp.parse(r.text.splitlines() if r.ok else [])
            except requests.RequestException:
                rp.disallow_all = True
            self._robots[base] = rp
        return self._robots[base].can_fetch(USER_AGENT, url)

    def texto(self, url: str) -> str:
        if not self.permitido(url):
            raise NoPermitido("el sitio no permite la lectura automática")
        with self.sesion.get(url, timeout=30, stream=True) as r:
            if r.status_code in (401, 403, 429):
                raise NoPermitido(f"el sitio bloquea la lectura automática (código {r.status_code})")
            r.raise_for_status()
            datos = b""
            for trozo in r.iter_content(65536):
                datos += trozo
                if len(datos) > LIMITE:
                    raise ValueError("archivo demasiado grande")
            tipo, codificacion = r.headers.get("content-type", ""), r.encoding
        if "pdf" in tipo or datos[:5] == b"%PDF-":
            return texto_pdf(datos)
        return texto_html(datos, codificacion if codificacion and "charset" in tipo else None)


def texto_html(datos: bytes | str, codificacion: str | None = None) -> str:
    sopa = BeautifulSoup(datos, "html.parser", from_encoding=codificacion if isinstance(datos, bytes) else None)
    for n in sopa(["script", "style", "noscript", "template", "svg"]):
        n.decompose()
    lineas = (" ".join(l.split()) for l in sopa.get_text("\n").splitlines())
    return "\n".join(l for l in lineas if l)
