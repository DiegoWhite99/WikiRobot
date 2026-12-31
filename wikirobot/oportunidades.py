"""Oportunidades de negocio: valida data/oportunidades.json y arma la hoja de ruta en Markdown y en Word."""
from __future__ import annotations

import io
import re

import pandas as pd
from docx import Document
from docx.enum.section import WD_ORIENT
from docx.shared import Cm, Pt

CAMPOS = ("id", "titulo", "pais", "entorno", "consultado", "respuesta", "aviso", "nichos", "bases", "kit", "pasos", "preguntas", "fuentes")


def validar(lista: list[dict], paises: set, entornos: set, robots: set, proyectos: set) -> list[str]:
    """Todo hecho necesita fuente, y todo precio también."""
    err = []
    for o in lista:
        donde = f"oportunidades/{o.get('id')}"
        if faltan := [c for c in CAMPOS if not o.get(c)]:
            err.append(f"{donde}: falta {', '.join(faltan)}")
            continue
        if o["pais"] not in paises or o["entorno"] not in entornos:
            err.append(f"{donde}: país o entorno desconocido")
        for k, f in o["fuentes"].items():
            if not f.get("titulo") or not re.match(r"https?://[^\s\"'<>]+$", str(f.get("url"))):
                err.append(f"{donde}: fuente «{k}» sin título o con URL inválida")
        usadas = [k for n in o["nichos"] for _, k in n["hechos"]] + [k for x in o["bases"] for k in x["fuentes"]]
        usadas += [k for _, k in o.get("software", [])] + [x["fuente"] for x in o.get("actores", [])] + [k for _, ks in o.get("normas", []) for k in ks]
        usadas += [x["fuente"] for x in o["kit"] if x["fuente"]]
        err += [f"{donde}: fuente desconocida «{k}»" for k in sorted(set(usadas) - set(o["fuentes"]))]
        err += [f"{donde}: «{x['pieza']}» tiene precio sin fuente" for x in o["kit"] if x["precio"] and not x["fuente"]]
        err += [f"{donde}: «{x['robot']}» tiene precio sin fuente" for x in o["bases"] if x["precio_min"] and not x["fuentes"]]
        err += [f"{donde}: robot desconocido «{x['robot']}»" for x in o["bases"] if x["robot"] not in robots]
        err += [f"{donde}: proyecto desconocido «{p}»" for p in o.get("proyectos", []) if p not in proyectos]
    return err


def dolares(n: float | None) -> str:
    return "Por cotizar" if n is None else "US$" + f"{n:,.0f}".replace(",", ".")


def rango(x: dict) -> str:
    a, b = x["precio_min"], x["precio_max"]
    return dolares(a) if a == b else f"{dolares(a)} a {dolares(b)}"


def costo(o: dict, robot: str) -> tuple[float, float, list[str]] | None:
    """(mínimo, máximo, lo que falta cotizar) de la base más el kit. None si la base no publica precio."""
    base = next(x for x in o["bases"] if x["robot"] == robot)
    if base["precio_min"] is None:
        return None
    kit = sum(x["precio"] or 0 for x in o["kit"])
    return base["precio_min"] + kit, base["precio_max"] + kit, [x["pieza"] for x in o["kit"] if x["precio"] is None]


def vacios(b) -> pd.DataFrame:
    """Por sector: cuánta oferta hay en la biblioteca y qué tan avanzada es."""
    x = b.robots.explode("entornos")
    g = x.groupby("entornos").agg(Robots=("id", "size"), Empresas=("empresa", "nunique"), ia=("agentico", lambda s: int((s >= 2).sum())),
                                  prog=("programable", lambda s: int((s == "Sí").sum())))
    g.index = g.index.map(b.entornos.set_index("id")["nombre"])
    g["% con IA"] = (g["ia"] / g["Robots"] * 100).round(1)
    return (g.rename_axis("Sector").reset_index().rename(columns={"ia": "Conversan o deciden con IA", "prog": "Programables"})
            .sort_values(["% con IA", "Robots"], ascending=[True, False]).reset_index(drop=True))


def oferta_local(b, pais: str) -> pd.DataFrame:
    """Empresas del país: las que tienen ficha y las del directorio."""
    e = b.empresas[b.empresas["pais"] == pais]
    d = b.directorio[b.directorio["pais"] == pais]
    return pd.concat([
        pd.DataFrame({"Empresa": e["nombre"], "Qué hace": e["resumen"], "Robots con ficha": e["n_robots"], "Sitio web": e["web"]}),
        pd.DataFrame({"Empresa": d["nombre"], "Qué hace": d["productos"], "Robots con ficha": 0, "Sitio web": d["web"]})], ignore_index=True)


def _bloques(b, o: dict):
    """El contenido una sola vez, para Markdown y Word: («h», texto) | («p», texto) | («l», [textos]) | («t», títulos, filas)."""
    f = lambda k: f"{o['fuentes'][k]['titulo']}: {o['fuentes'][k]['url']}"  # noqa: E731
    yield "p", o["respuesta"]
    yield "p", o["aviso"]
    yield "h", "Dónde empezar"
    yield "t", ["Nicho", "Lectura", "Por qué", "Qué lo frena"], [[n["nombre"], n["lectura"], n["por_que"], n["barrera"]] for n in o["nichos"]]
    yield "h", "Evidencia"
    yield "l", [f"{n['nombre']}: {t} ({o['fuentes'][k]['titulo']})" for n in o["nichos"] for t, k in n["hechos"]]
    yield "h", "Robot base"
    yield "t", ["Robot", "Papel", "Precio publicado", "Nota"], [
        [f"{b.por_id[x['robot']]['nombre']} ({b.por_id[x['robot']]['empresa_nombre']})", x["papel"], rango(x), x["nota"]] for x in o["bases"]]
    yield "h", "Módulo de inspección"
    yield "t", ["Pieza", "Para qué", "Precio publicado"], [[x["pieza"], x["para"], dolares(x["precio"])] for x in o["kit"]]
    if c := costo(o, o["bases"][0]["robot"]):
        yield "p", (f"Base recomendada más piezas con precio: {dolares(c[0])} a {dolares(c[1])}. No incluye: {', '.join(x[0].lower() + x[1:] for x in c[2])}; "
                    "tampoco envío, impuestos, la versión IP64, trabajo ni certificaciones.")
    yield "h", "Qué desarrollarías tú"
    yield "l", o.get("propio", [])
    yield "h", "Software abierto para arrancar"
    yield "l", [f"{t}: {f(k)}" for t, k in o.get("software", [])]
    yield "h", "Hoja de ruta"
    yield "t", ["Etapa", "Qué hacer", "Seguir solo si"], [[p["nombre"], p["hacer"], p["seguir_si"]] for p in o["pasos"]]
    yield "h", "Preguntas para las entrevistas"
    yield "l", o["preguntas"]
    yield "h", "Con quién hablar"
    yield "l", [f"{a['nombre']}: {a['papel']}. {a['url']}" for a in o.get("actores", [])]
    yield "h", "Seguridad y normas"
    yield "l", [t for t, _ in o.get("normas", [])] + ["Confirma los requisitos vigentes con cada autoridad antes de operar."]
    yield "h", "Fuentes"
    yield "l", [f"{f(k)} (consultado {o['consultado']})" for k in o["fuentes"]]


def oportunidad_md(b, o: dict) -> str:
    l = [f"# {o['titulo']}", ""]
    for tipo, *v in _bloques(b, o):
        if tipo == "h":
            l += [f"## {v[0]}", ""]
        elif tipo == "p":
            l += [v[0], ""]
        elif tipo == "l":
            l += [f"- {x}" for x in v[0]] + [""]
        else:
            l += ["| " + " | ".join(v[0]) + " |", "|" + "---|" * len(v[0])] + ["| " + " | ".join(str(c).replace("|", "/") for c in fila) + " |" for fila in v[1]] + [""]
    return "\n".join(l)


def oportunidad_docx(b, o: dict) -> bytes:
    return a_docx(o["titulo"], _bloques(b, o))


def a_docx(titulo: str, bloques) -> bytes:
    """Word horizontal a partir de los bloques."""
    from .informe import _tabla

    doc = Document()
    s = doc.sections[0]
    s.orientation, s.page_width, s.page_height = WD_ORIENT.LANDSCAPE, Cm(29.7), Cm(21)
    s.left_margin = s.right_margin = s.top_margin = s.bottom_margin = Cm(2)
    doc.styles["Normal"].font.name, doc.styles["Normal"].font.size = "Calibri", Pt(11)
    doc.core_properties.author, doc.core_properties.title = "WikiRobot", titulo
    doc.add_heading(titulo, 0)
    for tipo, *v in bloques:
        if tipo == "h":
            doc.add_heading(v[0], 1)
        elif tipo == "p":
            doc.add_paragraph(v[0])
        elif tipo == "l":
            for x in v[0]:
                doc.add_paragraph(x, style="List Bullet")
        else:
            _tabla(doc, v[0], v[1], [25.7 / len(v[0])] * len(v[0]))
    memoria = io.BytesIO()
    doc.save(memoria)
    return memoria.getvalue()
