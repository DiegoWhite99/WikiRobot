"""Exporta fichas y comparaciones a Excel, con la fuente de cada dato y las cifras como números."""
from __future__ import annotations

import io
import re
from datetime import date

from openpyxl import Workbook
from openpyxl.cell.cell import ILLEGAL_CHARACTERS_RE
from openpyxl.styles import Alignment, Border, Font, PatternFill, Side
from openpyxl.utils import get_column_letter

from .consultas import NO_PUBLICADO, Biblioteca
from .db import TIPOS_VIDEO
from .unidades import CLAVES

MIME = "application/vnd.openxmlformats-officedocument.spreadsheetml.sheet"
MAX_FICHAS = 4  # hasta aquí cada robot lleva su propia hoja; con más, los datos van juntos y filtrables

_CABECERA = PatternFill("solid", fgColor="3300FF")
_GRUPO = PatternFill("solid", fgColor="E9E5FF")
_DISTINTO = PatternFill("solid", fgColor="D9FAFF")
_LINEA = Border(bottom=Side("thin", color="DDDDE6"))
_GRIS, _ENLACE = Font(color="6B6B7B"), Font(color="3300FF", underline="single")
_AJUSTE = Alignment(wrap_text=True, vertical="top")
_NOTA = ("Valores copiados como los publica cada fabricante. «No publicado» significa que no se encontró el dato en las fuentes "
         "consultadas. Confirma con el fabricante antes de comprar.")


def _poner(hoja, fila: int, columna: int, valor, fuente: Font | None = None, relleno: PatternFill | None = None, enlace: str | None = None):
    c = hoja.cell(fila, columna)
    if isinstance(valor, str):
        c.value = ILLEGAL_CHARACTERS_RE.sub("", valor)
        c.data_type = "s"  # siempre texto: un valor que empiece por «=» no debe volverse fórmula
    else:
        c.value = valor
    c.alignment = _AJUSTE
    if enlace:
        c.hyperlink, c.font = enlace, _ENLACE
    if fuente:
        c.font = fuente
    if relleno:
        c.fill = relleno
    return c


def _cabecera(hoja, fila: int, titulos: list[str]) -> None:
    for i, t in enumerate(titulos, 1):
        _poner(hoja, fila, i, t, Font(bold=True, color="FFFFFF"), _CABECERA)


def _anchos(hoja, anchos: list[float]) -> None:
    for i, a in enumerate(anchos, 1):
        hoja.column_dimensions[get_column_letter(i)].width = a


def _imprimir(hoja, fila_titulos: int) -> None:
    hoja.page_setup.orientation, hoja.page_setup.fitToHeight = "landscape", 0
    hoja.sheet_properties.pageSetUpPr.fitToPage = True
    hoja.print_title_rows = f"{fila_titulos}:{fila_titulos}"
    hoja.sheet_view.showGridLines = False


def _hoja(libro: Workbook, nombre: str):
    """Hoja nueva con un nombre válido y sin repetir (Excel admite 31 caracteres)."""
    base = re.sub(r"[\[\]:*?/\\']", " ", nombre).strip()[:31] or "Hoja"
    usados, final, n = {h.title.lower() for h in libro}, base, 2
    while final.lower() in usados:
        final, n = f"{base[:27]} ({n})", n + 1
    return libro.create_sheet(final)


def _titulo(hoja, texto: str, detalle: str) -> None:
    _poner(hoja, 1, 1, texto, Font(bold=True, size=16)).alignment = Alignment(vertical="center")
    _poner(hoja, 2, 1, detalle, _GRIS).alignment = Alignment(vertical="center")
    hoja.row_dimensions[1].height = 26


def _fuente(b: Biblioteca, clave: str) -> tuple[str, str | None, str]:
    f = b.fuentes.loc[clave]
    return f["titulo"], f["url"], f["consultado"]


def _ficha(libro: Workbook, b: Biblioteca, robot: str) -> None:
    r = b.por_id[robot]
    h = _hoja(libro, r["nombre"])
    _titulo(h, f"{r['nombre']} · {r['empresa_nombre']}", r["resumen"])
    n = 4
    for dato, valor, enlace in (("Sector", r["sector"], None), ("Calificación de la empresa", f"{r['estrellas']:g} de 5", None),
                                ("¿Se programa?", f"{r['programable']}. {r['programable_txt']}", None), ("Tecnologías", r["tecnologias_txt"], None),
                                ("País de la empresa", r["pais_nombre"], None),
                                ("Nivel agéntico", f"{r['nivel_txt']}. {r['agentico_evidencia']}", None), ("Terreno", r["medios_txt"], None), ("Entornos", r["entornos_txt"], None),
                                ("Página oficial", r["url"], r["url"]), ("Nota", r["nota"], None)):
        if valor:
            _poner(h, n, 1, dato, Font(bold=True))
            _poner(h, n, 2, valor, enlace=enlace)
            h.merge_cells(start_row=n, start_column=2, end_row=n, end_column=8)
            h.row_dimensions[n].height = 15 * (1 + len(valor) // 115)
            n += 1
    n += 1
    _cabecera(h, n, ["Dato", "Valor publicado", "Condición", "Mínimo", "Máximo", "Unidad", "Fuente", "Consultado"])
    _imprimir(h, n)
    h.freeze_panes = h.cell(n + 1, 1)
    grupo = None
    for _, s in b.specs_de(robot).iterrows():
        if s["grupo"] != grupo:
            grupo, n = s["grupo"], n + 1
            for c in range(1, 9):
                _poner(h, n, c, grupo if c == 1 else None, Font(bold=True), _GRUPO)
        n += 1
        titulo, url, fecha = _fuente(b, s["fuente"])
        hay = s["minimo"] is not None or s["maximo"] is not None
        for c, v in enumerate((s["etiqueta"], s["valor"], s["condicion"], s["minimo"], s["maximo"], s["unidad"] if hay else None), 1):
            _poner(h, n, c, v, Font(bold=True) if c == 2 else None).border = _LINEA
        _poner(h, n, 7, titulo, enlace=url).border = _LINEA
        _poner(h, n, 8, date.fromisoformat(fecha)).border = _LINEA
        h.cell(n, 8).number_format = "yyyy-mm-dd"
    for dato in b.faltantes(robot):
        n += 1
        _poner(h, n, 1, dato).border = _LINEA
        _poner(h, n, 2, NO_PUBLICADO, _GRIS).border = _LINEA
    _poner(h, n + 2, 1, _NOTA, _GRIS).alignment = Alignment(vertical="top")
    _anchos(h, [30, 42, 34, 11, 11, 9, 40, 13])


def _comparacion(libro: Workbook, b: Biblioteca, ids: list[str]) -> None:
    h = _hoja(libro, "Comparación")
    _titulo(h, "Comparación de robots", "Las filas con color tienen valores distintos. Cifras en las mismas unidades.")
    t = b.comparar(ids)
    columnas = [c for c in t.columns if c not in ("Grupo", "Dato", "distinto")]
    _cabecera(h, 4, ["Dato", *columnas, "¿Distinto?"])
    n, grupo = 4, None
    for _, f in t.iterrows():
        if f["Grupo"] != grupo:
            grupo, n = f["Grupo"], n + 1
            for c in range(1, len(columnas) + 3):
                _poner(h, n, c, grupo if c == 1 else None, Font(bold=True), _GRUPO)
        n += 1
        _poner(h, n, 1, f["Dato"], Font(bold=True)).border = _LINEA
        for c, col in enumerate(columnas, 2):
            _poner(h, n, c, f[col], _GRIS if f[col] == NO_PUBLICADO else None, _DISTINTO if f["distinto"] else None).border = _LINEA
        _poner(h, n, len(columnas) + 2, "Sí" if f["distinto"] else "No").border = _LINEA
    _poner(h, n + 2, 1, _NOTA, _GRIS).alignment = Alignment(vertical="top")
    h.freeze_panes = "B5"
    _imprimir(h, 4)
    _anchos(h, [30, *[38] * len(columnas), 12])


def _tabla(libro: Workbook, nombre: str, titulos: list[str], filas: list[list], anchos: list[float]) -> None:
    """Tabla con filtros. Una celda (texto, url) queda como enlace."""
    h = _hoja(libro, nombre)
    _cabecera(h, 1, titulos)
    for i, fila in enumerate(filas, 2):
        for c, v in enumerate(fila, 1):
            celda = _poner(h, i, c, v[0], enlace=v[1]) if isinstance(v, tuple) else _poner(h, i, c, v)
            if isinstance(v, date):
                celda.number_format = "yyyy-mm-dd"
    h.auto_filter.ref = f"A1:{get_column_letter(len(titulos))}{len(filas) + 1}"
    h.freeze_panes = "B2"
    _imprimir(h, 1)
    _anchos(h, anchos)


def _resumen(libro: Workbook, b: Biblioteca, ids: list[str]) -> None:
    claves = ("altura", "peso", "velocidad", "carga", "carga_brazo", "autonomia", "tiempo_carga", "proteccion", "precio")
    filas = []
    for i in ids:
        r = b.por_id[i]
        filas.append([r["nombre"], r["empresa_nombre"], r["pais_nombre"], r["estrellas"], r["sector"], r["programable"], r["tecnologias_txt"], r["nivel_txt"], r["medios_txt"], r["entornos_txt"],
                      *[b.valor(i, k) or NO_PUBLICADO for k in claves], int(r["en_terreno"]), (r["url"], r["url"])])
    _tabla(libro, "Robots", ["Robot", "Empresa", "País", "Estrellas", "Sector", "¿Se programa?", "Tecnologías", "Nivel agéntico", "Terreno", "Entornos", *[CLAVES[k][1] for k in claves],
                             "Videos en terreno real", "Página oficial"], filas, [24, 22, 16, 10, 26, 14, 40, 24, 18, 36, *[24] * len(claves), 13, 46])


def _datos(libro: Workbook, b: Biblioteca, ids: list[str]) -> None:
    filas = []
    for i in ids:
        r = b.por_id[i]
        for _, s in b.specs_de(i).iterrows():
            titulo, url, fecha = _fuente(b, s["fuente"])
            hay = s["minimo"] is not None or s["maximo"] is not None
            filas.append([r["nombre"], r["empresa_nombre"], s["grupo"], s["etiqueta"], s["valor"], s["condicion"], s["minimo"], s["maximo"],
                          s["unidad"] if hay else None, (titulo, url), date.fromisoformat(fecha)])
    _tabla(libro, "Datos técnicos", ["Robot", "Empresa", "Grupo", "Dato", "Valor publicado", "Condición", "Mínimo", "Máximo", "Unidad", "Fuente", "Consultado"],
           filas, [24, 22, 22, 28, 40, 32, 11, 11, 9, 42, 13])


def _usos(libro: Workbook, b: Biblioteca, ids: list[str]) -> None:
    filas = []
    for i in ids:
        r = b.por_id[i]
        for _, u in b.robot_entornos[b.robot_entornos["robot"] == i].iterrows():
            titulo, url, _ = _fuente(b, u["fuente"])
            filas.append([r["nombre"], r["empresa_nombre"], "Entorno de uso", u["nombre"], u["uso"], (titulo, url)])
        for _, v in b.videos[b.videos["robot"] == i].iterrows():
            autor = v["autor"] + ("" if v["oficial"] else " (tercero)")
            filas.append([r["nombre"], r["empresa_nombre"], f"Video: {TIPOS_VIDEO[v['tipo']][1].lower()}", v["titulo"],
                          " · ".join(x for x in (v["lugar"], autor) if x), (v["url"], v["url"])])
    _tabla(libro, "Usos y videos", ["Robot", "Empresa", "Clase", "Nombre", "Detalle", "Enlace"], filas, [24, 22, 30, 48, 48, 60])


def _guardar(libro: Workbook) -> bytes:
    memoria = io.BytesIO()
    libro.save(memoria)
    return memoria.getvalue()


def _nuevo(titulo: str) -> Workbook:
    libro = Workbook()
    libro.remove(libro.active)
    libro.properties.creator, libro.properties.title = "WikiRobot", titulo
    return libro


def directorio_excel(d) -> bytes:
    libro = _nuevo("Directorio mundial de empresas de robots")
    _tabla(libro, "Empresas", ["Empresa", "País", "Ciudad", "Categoría", "Productos", "Sitio web", "Fuente"],
           [[f["nombre"], f["pais_nombre"], f["ciudad"], f["sector"], f["productos"], (f["web"], f["web"]), (f["fuente"], f["fuente"])]
            for _, f in d.iterrows()], [30, 20, 20, 24, 60, 40, 50])
    return _guardar(libro)


def libro_excel(b: Biblioteca, ids: list[str]) -> bytes:
    """Un robot: su ficha. De 2 a 4: comparación y una ficha por hoja. Más: tablas filtrables con todos."""
    if not ids:
        raise ValueError("no hay robots para exportar")
    libro = _nuevo("Fichas técnicas de robots")
    if 2 <= len(ids) <= MAX_FICHAS:
        _comparacion(libro, b, ids)
    if len(ids) <= MAX_FICHAS:
        for i in ids:
            _ficha(libro, b, i)
    else:
        _resumen(libro, b, ids)
    if len(ids) > 1:
        _datos(libro, b, ids)
    _usos(libro, b, ids)
    return _guardar(libro)
