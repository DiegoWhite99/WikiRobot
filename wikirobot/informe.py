"""Informe de una comparación: conclusiones calculadas de las fichas, en pantalla (Markdown) y en Word."""
from __future__ import annotations

import io
from datetime import date

import pandas as pd
from docx import Document
from docx.enum.section import WD_ORIENT
from docx.oxml import OxmlElement
from docx.oxml.ns import qn
from docx.shared import Cm, Pt, RGBColor

from .consultas import NO_PUBLICADO, Biblioteca
from .perfil import dibujar
from .unidades import CLAVES

MIME = "application/vnd.openxmlformats-officedocument.wordprocessingml.document"
# clave: (frase, True si más es mejor)
METRICAS = {"carga": ("mayor carga", True), "autonomia": ("mayor autonomía", True), "velocidad": ("mayor velocidad", True),
            "alcance": ("mayor alcance", True), "distancia": ("más distancia por carga", True), "pendiente": ("supera más pendiente", True),
            "escalon": ("supera obstáculos más altos", True), "tops": ("más potencia de IA", True), "peso": ("menor peso", False),
            "tiempo_carga": ("carga más rápida", False), "repetibilidad": ("mejor repetibilidad", False), "paso_minimo": ("cabe por pasos más angostos", False),
            "ruido": ("menos ruido", False)}


def _numero(b: Biblioteca, robot: str, clave: str, mas: bool) -> float | None:
    claves = ("carga", "carga_brazo") if clave == "carga" else (clave,)
    for c in claves:
        d = b.specs[(b.specs["robot"] == robot) & (b.specs["clave"] == c)]
        v = [x for x in (pd.to_numeric(d["maximo"]).combine_first(pd.to_numeric(d["minimo"])) if mas
                         else pd.to_numeric(d["minimo"]).combine_first(pd.to_numeric(d["maximo"]))) if pd.notna(x)]
        if v:
            return max(v) if mas else min(v)
    return None


def analizar(b: Biblioteca, ids: list[str], entorno: str | None = None) -> dict:
    """Quién gana en cada dato. Solo compara si al menos dos robots lo publican y no hay empate."""
    ventajas: dict[str, list[str]] = {i: [] for i in ids}
    ganadores = []
    for clave, (frase, mas) in METRICAS.items():
        v = {i: x for i in ids if (x := _numero(b, i, clave, mas)) is not None}
        if len(v) < 2 or len(set(v.values())) == 1:
            continue
        mejor = (max if mas else min)(v.values())
        quienes = [i for i in v if v[i] == mejor]
        texto = b._para_comparar(quienes[0], clave, CLAVES[clave][2])
        if texto == NO_PUBLICADO:
            texto = b._para_comparar(quienes[0], "carga_brazo", "kg")
        for i in quienes:
            ventajas[i].append(f"{frase} ({texto})")
        ganadores.append((frase[0].upper() + frase[1:], " y ".join(b.por_id[i]["nombre"] for i in quienes), texto, f"{len(v)} de {len(ids)}"))
    aptos = [i for i in ids if entorno in b.por_id[i]["entornos"]] if entorno else []
    return {"ventajas": ventajas, "ganadores": ganadores, "aptos": aptos}


def _faltan(b, i) -> str:
    return ", ".join(x[0].lower() + x[1:] for x in b.faltantes(i))


def _nombre(b, i) -> str:
    return f"{b.por_id[i]['nombre']} ({b.por_id[i]['empresa_nombre']})"


def conclusiones(b: Biblioteca, ids: list[str], a: dict, entorno: str | None = None) -> list[str]:
    l = []
    if entorno:
        nombre = b.entornos.set_index("id").loc[entorno, "nombre"]
        if a["aptos"]:
            l.append(f"Para {nombre.lower()}, su fabricante o su ficha respaldan el uso de: {', '.join(_nombre(b, i) for i in a['aptos'])}.")
        else:
            l.append(f"Ninguno de estos robots tiene un uso documentado en {nombre.lower()}. Conviene ampliar la búsqueda.")
    candidatos = a["aptos"] or ids
    orden = sorted(candidatos, key=lambda i: -len(a["ventajas"][i]))
    if len(orden) > 1 and len(a["ventajas"][orden[0]]) > len(a["ventajas"][orden[1]]):
        l.append(f"{_nombre(b, orden[0])} es el que lidera en más datos comparables ({len(a['ventajas'][orden[0]])} de {len(a['ganadores'])}).")
    elif len(orden) > 1 and a["ganadores"]:
        l.append("No hay un ganador claro: los primeros lideran en la misma cantidad de datos. Decide según el dato que más te importe.")
    prog = [_nombre(b, i) for i in ids if b.por_id[i]["programable"] == "Sí"]
    l.append(f"Se pueden programar: {', '.join(prog)}." if prog else "En las fuentes consultadas no consta cómo programar ninguno de ellos.")
    huecos = [f"{_nombre(b, i)}: {_faltan(b, i)}" for i in ids if b.faltantes(i)]
    if huecos:
        l.append("Antes de decidir, pide al fabricante lo que no publica. " + "; ".join(huecos) + ".")
    return l


def informe_md(b: Biblioteca, ids: list[str], entorno: str | None = None) -> str:
    a = analizar(b, ids, entorno)
    l = ["#### Conclusiones", ""] + [f"- {x}" for x in conclusiones(b, ids, a, entorno)]
    if a["ganadores"]:
        l += ["", "#### Quién lidera en cada dato", "", "| Dato | Robot | Valor publicado | Lo publican |", "|---|---|---|---|"]
        l += [f"| {d} | **{q}** | {v.replace('|', '/')} | {n} |" for d, q, v, n in a["ganadores"]]
    return "\n".join(l)


def _color(celda, hexa: str) -> None:
    s = OxmlElement("w:shd")
    s.set(qn("w:val"), "clear")
    s.set(qn("w:fill"), hexa)
    celda._tc.get_or_add_tcPr().append(s)


def _tabla(doc, titulos: list[str], filas: list[list[str]], anchos: list[float], distintas: list[bool] | None = None) -> None:
    t = doc.add_table(rows=1, cols=len(titulos))
    t.style, t.autofit = "Table Grid", False
    fila_titulos = OxmlElement("w:tblHeader")
    fila_titulos.set(qn("w:val"), "true")
    t.rows[0]._tr.get_or_add_trPr().append(fila_titulos)  # se repite en cada página
    for n, valores in enumerate([titulos, *filas]):
        celdas = t.rows[0].cells if n == 0 else t.add_row().cells
        for c, (celda, v) in enumerate(zip(celdas, valores)):
            celda.width = Cm(anchos[c])
            r = celda.paragraphs[0].add_run(str(v))
            r.font.size, r.bold = Pt(9), n == 0 or c == 0
            if n == 0:
                r.font.color.rgb = RGBColor(255, 255, 255)
                _color(celda, "3300FF")
            elif c and distintas and distintas[n - 1]:
                _color(celda, "E3FBFF")
    doc.add_paragraph()


def informe_docx(b: Biblioteca, ids: list[str], titulo: str = "", entorno: str | None = None) -> bytes:
    a, doc = analizar(b, ids, entorno), Document()
    s = doc.sections[0]
    s.orientation, s.page_width, s.page_height = WD_ORIENT.LANDSCAPE, Cm(29.7), Cm(21)
    s.left_margin = s.right_margin = s.top_margin = s.bottom_margin = Cm(2)
    doc.styles["Normal"].font.name, doc.styles["Normal"].font.size = "Calibri", Pt(11)
    doc.core_properties.author, doc.core_properties.title = "WikiRobot", titulo or "Informe comparativo de robots"
    doc.add_heading(titulo or "Informe comparativo de robots", 0)
    doc.add_paragraph(f"{', '.join(_nombre(b, i) for i in ids)}. Fecha: {date.today().isoformat()}.")
    doc.add_heading("Conclusiones", 1)
    for x in conclusiones(b, ids, a, entorno):
        doc.add_paragraph(x, style="List Bullet")
    if a["ganadores"]:
        doc.add_heading("Quién lidera en cada dato", 1)
        _tabla(doc, ["Dato", "Robot", "Valor publicado", "Lo publican"], [list(g) for g in a["ganadores"]], [6, 6, 10.5, 3.2])
    doc.add_heading("Perfil de cada robot", 1)
    for i in ids:
        r, e = b.por_id[i], b.empresas.set_index("id").loc[b.por_id[i]["empresa"]]
        doc.add_heading(f"{r['nombre']} · {r['empresa_nombre']}", 2)
        doc.add_paragraph(r["resumen"])
        for dato, v in (("Empresa", f"{e['nombre']}, {r['pais_nombre']}. Calificación: {dibujar(r['estrellas'])} ({r['estrellas']:g} de 5)"),
                        ("Sectores", r["entornos_txt"]), ("Autonomía", f"{r['nivel_txt']}. {r['agentico_evidencia']}"),
                        ("¿Se programa?", f"{r['programable']}. {r['programable_txt']}"), ("Tecnologías", ", ".join(r["tecnologias"]) or NO_PUBLICADO),
                        ("Lidera en", ", ".join(a["ventajas"][i]) or "ningún dato comparable"), ("No publica", _faltan(b, i) or "nada esencial"),
                        ("Contacto", e["contacto_url"] or e["web"])):
            p = doc.add_paragraph(style="List Bullet")
            p.add_run(f"{dato}: ").bold = True
            p.add_run(str(v))
    doc.add_heading("Comparación completa", 1)
    t = b.comparar(ids)
    columnas = [c for c in t.columns if c not in ("Grupo", "Dato", "distinto")]
    _tabla(doc, ["Dato", *columnas], [[f["Dato"], *(f[c] for c in columnas)] for _, f in t.iterrows()],
           [5, *[20.7 / len(columnas)] * len(columnas)], list(t["distinto"]))
    doc.add_paragraph("Las celdas con color tienen valores distintos entre robots.")
    doc.add_heading("Fuentes y método", 1)
    doc.add_paragraph("Los datos son los que publica cada fabricante, convertidos a las mismas unidades. Las conclusiones se calculan con esas cifras: "
                      "no son pruebas propias, y dos fabricantes pueden medir en condiciones distintas. «No publicado» significa que no se encontró "
                      "el dato en las fuentes consultadas.")
    for k in dict.fromkeys(b.specs.loc[b.specs["robot"].isin(ids), "fuente"]):
        f = b.fuentes.loc[k]
        doc.add_paragraph(f"{f['titulo']}. {f['url'] or f['nota']} (consultado {f['consultado']})", style="List Bullet")
    memoria = io.BytesIO()
    doc.save(memoria)
    return memoria.getvalue()
