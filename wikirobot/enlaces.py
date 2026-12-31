"""Revisa que páginas, imágenes y videos sigan abriendo. Resultado en estado/enlaces.json; la app oculta los rotos.

ok = true abre · false roto · null no se pudo confirmar (bloquea robots, tardó o su certificado está mal configurado).
"""
from __future__ import annotations

import json
import time
from concurrent.futures import ThreadPoolExecutor
from datetime import date, timedelta
from urllib.parse import quote, urlparse

import requests

from .config import DATOS, RAIZ, USER_AGENT
from .construir import leer

RUTA = RAIZ / "estado" / "enlaces.json"
DIAS_VIGENCIA = 14
HILOS = 12


def cargar() -> dict:
    try:
        return json.loads(RUTA.read_text(encoding="utf-8"))
    except (OSError, ValueError):
        return {}


def rotos() -> frozenset[str]:
    return frozenset(u for u, e in cargar().items() if e.get("ok") is False)


def recolectar(datos=DATOS) -> set[str]:
    d, urls = leer(datos), set()
    for _, e in d["empresas"]:
        urls.add(e["web"])
        urls |= {f.get("url") for f in e["fuentes"].values()}
        for r in e["robots"]:
            urls |= {r["url"], r.get("imagen")} | {v["url"] for v in r.get("videos", [])}
    for _, p in d["proyectos"]:
        urls |= {p["repo"], p.get("guia"), p.get("materiales")} | {v["url"] for v in p.get("videos", [])}
    for o in d["oportunidades"]:
        urls |= {f["url"] for f in o["fuentes"].values()} | {a["url"] for a in o.get("actores", [])}
    return (urls | {p["url"] for p in d["placas"]}) - {None}


def revisar_url(url: str, sesion: requests.Session) -> tuple[bool | None, int | None, str]:
    host = urlparse(url).netloc.lower().removeprefix("www.")
    # Un video borrado responde 200 en su página normal: oEmbed sí dice si existe y se puede insertar.
    destino = {"youtube.com": "https://www.youtube.com/oembed?format=json&url=",
               "vimeo.com": "https://vimeo.com/api/oembed.json?url="}.get(host)
    for intento in range(2):
        try:
            with sesion.get(destino + quote(url, safe="") if destino else url, timeout=20, stream=True) as r:
                codigo = r.status_code
        except requests.exceptions.SSLError:
            return None, None, "certificado mal configurado; suele abrir en el navegador"
        except requests.exceptions.Timeout:
            if intento:
                return None, None, "no respondió a tiempo"
            continue
        except requests.exceptions.ConnectionError as e:
            if intento:
                sin_dominio = "NameResolution" in repr(e)
                return (False if sin_dominio else None), None, "el dominio no existe" if sin_dominio else "no aceptó la conexión"
            time.sleep(1)
            continue
        except requests.RequestException as e:
            return None, None, e.__class__.__name__
        if codigo < 400:
            return True, codigo, "ok"
        if codigo in (404, 410) or (destino and codigo in (400, 401, 403)):
            return False, codigo, "video no disponible" if destino else "página no encontrada"
        if codigo >= 500 and not intento:
            time.sleep(1)
            continue
        return None, codigo, "no deja revisarlo automáticamente" if codigo < 500 else "el servidor falló"
    return None, None, "sin respuesta"


def revisar(todos: bool = False, guardar: bool = True, progreso=print) -> dict:
    urls, antes = recolectar(), cargar()
    limite = (date.today() - timedelta(days=DIAS_VIGENCIA)).isoformat()
    vigentes = {u: antes[u] for u in urls & antes.keys()}
    pendientes = sorted(u for u in urls if todos or u not in vigentes or vigentes[u]["ok"] is not True or vigentes[u]["revisado"] < limite)
    sesion = requests.Session()
    sesion.headers["User-Agent"] = USER_AGENT
    sesion.mount("https://", requests.adapters.HTTPAdapter(pool_maxsize=HILOS))
    conteo = {"revisados": len(pendientes), "abren": 0, "rotos": 0, "sin_confirmar": 0}
    with ThreadPoolExecutor(HILOS) as grupo:
        for url, (ok, codigo, detalle) in zip(pendientes, grupo.map(lambda u: revisar_url(u, sesion), pendientes)):
            vigentes[url] = {"ok": ok, "codigo": codigo, "detalle": detalle, "revisado": date.today().isoformat()}
            conteo["abren" if ok else "rotos" if ok is False else "sin_confirmar"] += 1
            if not ok:
                progreso(f"{'✗' if ok is False else '?'} {url} → {detalle}" + (f" ({codigo})" if codigo else ""))
    if guardar:
        RUTA.parent.mkdir(exist_ok=True)
        RUTA.write_text(json.dumps(dict(sorted(vigentes.items())), ensure_ascii=False, indent=1) + "\n", encoding="utf-8")
    return conteo
