"""Exporta la biblioteca a Markdown, con la fuente de cada dato: para leer, compartir o cargar en NotebookLM."""
from __future__ import annotations

import io
import zipfile
from datetime import date

from .consultas import Biblioteca
from .db import TIPOS_VIDEO
from .oportunidades import oportunidad_md
from .unidades import GRUPOS

MAX_FUENTES = 50  # límite por cuaderno de NotebookLM en el plan gratuito


def _c(texto) -> str:
    """Texto seguro dentro de una tabla Markdown."""
    return str(texto or "").replace("|", "\\|").replace("\n", " ")


def _fuente(f) -> str:
    return f"[{_c(f['titulo'])}]({f['url']})" if f["url"] else f"{_c(f['titulo'])} ({_c(f['nota'])})"


def ficha_md(b: Biblioteca, robot: str, nivel: int = 1) -> str:
    r, h = b.por_id[robot], "#" * nivel
    l = [f"{h} {r['nombre']} · {r['empresa_nombre']}", "", r["resumen"], "",
         f"- **Sector:** {r['sector']}", f"- **¿Se programa?** {r['programable']}. {r['programable_txt']}",
         f"- **Tecnologías:** {r['tecnologias_txt']}", f"- **Terreno:** {r['medios_txt']}", f"- **Calificación de la empresa en WikiRobot:** {r['estrellas']:g} de 5", f"- **País de la empresa:** {r['pais_nombre']}",
         f"- **Nivel agéntico:** {r['nivel_txt']}. {r['agentico_evidencia']} Fuente: {_fuente(b.fuentes.loc[r['agentico_fuente']])}",
         f"- **Página oficial:** {r['url']}"]
    if r["nota"]:
        l.append(f"- **Nota:** {r['nota']}")
    l += ["", f"{h}# Entornos de uso", ""]
    for _, e in b.robot_entornos[b.robot_entornos["robot"] == robot].iterrows():
        l.append(f"- **{e['nombre']}**" + (f": {e['uso']}" if e["uso"] else "") + f". Fuente: {_fuente(b.fuentes.loc[e['fuente']])}")
    specs = b.specs_de(robot)
    l += ["", f"{h}# Ficha técnica", ""]
    if specs.empty:
        l.append("El fabricante no publica cifras técnicas.")
    else:
        l += ["| Dato | Valor publicado | Condición | Fuente | Consultado |", "|---|---|---|---|---|"]
        for g in GRUPOS:
            for _, s in specs[specs["grupo"] == g].iterrows():
                f = b.fuentes.loc[s["fuente"]]
                l.append(f"| {s['etiqueta']} | {_c(s['valor'])} | {_c(s['condicion'])} | {_fuente(f)} | {f['consultado']} |")
    if falta := b.faltantes(robot):
        l += ["", f"**No publicado por el fabricante:** {', '.join(falta)}."]
    videos = b.videos[b.videos["robot"] == robot]
    if len(videos):
        l += ["", f"{h}# En acción", ""] + [_video(v) for _, v in videos.iterrows()]
    return "\n".join(l) + "\n"


def _video(v) -> str:
    return (f"- {TIPOS_VIDEO[v['tipo']][1]}: [{_c(v['titulo'])}]({v['url']})" + (f" · {v['lugar']}" if v["lugar"] else "")
            + f" · {v['autor']}" + ("" if v["oficial"] else " (tercero)"))


def _encabezado(b: Biblioteca, titulo: str) -> str:
    return (f"# {titulo}\n\nBiblioteca WikiRobot, exportada el {date.today().isoformat()}. Los valores se copian como los publica "
            "cada fabricante. «No publicado» significa que no se encontró el dato en las fuentes consultadas.\n")


def robots_md(b: Biblioteca, ids: list[str], titulo: str = "Selección de robots") -> str:
    return _encabezado(b, titulo) + "\n" + "\n---\n\n".join(ficha_md(b, i, 2) for i in ids)


def empresa_md(b: Biblioteca, empresa: str) -> str:
    e = b.empresas.set_index("id").loc[empresa]
    ids = list(b.robots.loc[b.robots["empresa"] == empresa, "id"])
    pais = e["pais_nombre"] + (f" ({e['ciudad']})" if e["ciudad"] else "")
    if e["pais_fuente"]:
        pais += f". Fuente: {_fuente(b.fuentes.loc[e['pais_fuente']])}"
    return (_encabezado(b, f"{e['nombre']}: {len(ids)} robots") + f"\n{e['resumen']}\n\n- **País:** {pais}\n- **Web:** {e['web']}\n\n"
            + "\n---\n\n".join(ficha_md(b, i, 2) for i in ids))


def entornos_md(b: Biblioteca) -> str:
    l = [_encabezado(b, "Robots por entorno de uso")]
    for _, e in b.entornos.iterrows():
        l.append(f"## {e['nombre']}\n\n{e['descripcion']}\n")
        for _, re in b.robot_entornos[b.robot_entornos["entorno"] == e["id"]].iterrows():
            r = b.por_id[re["robot"]]
            l.append(f"- **{r['nombre']}** ({r['empresa_nombre']}, {r['pais_nombre']}): {re['uso'] or r['resumen']}. Nivel: {r['nivel_txt']}.")
        l.append("")
    return "\n".join(l)


def paises_md(b: Biblioteca) -> str:
    l = [_encabezado(b, "Países y sus desarrollos"), "Los conteos son de esta biblioteca, no de la producción total del país.\n"]
    for pais, g in b.empresas.groupby("pais_nombre"):
        robots = b.robots[b.robots["pais_nombre"] == pais]
        l.append(f"## {pais}\n\n{len(g)} empresas y {len(robots)} robots.\n")
        for _, e in g.iterrows():
            l.append(f"- **{e['nombre']}**: {', '.join(robots.loc[robots['empresa'] == e['id'], 'nombre'])}")
        l.append("")
    l.append("## Directorio mundial: otras empresas de robots\n")
    for pais, g in b.directorio.groupby("pais_nombre"):
        l.append(f"**{pais}:** " + "; ".join(f"[{_c(e['nombre'])}]({e['web']}) ({e['sector'].lower()})" for _, e in g.iterrows()) + "\n")
    l.append("## Proyectos open source con país comprobable\n")
    l += [f"- **{p['pais_nombre']}**: [{p['nombre']}]({p['repo']}). {p['resumen']}"
          for _, p in b.proyectos[b.proyectos["pais"].notna()].sort_values("pais_nombre").iterrows()]
    return "\n".join(l) + "\n"


def proyecto_md(b: Biblioteca, p) -> str:
    papeles = b.proyecto_placas[b.proyecto_placas["proyecto"] == p["id"]]
    l = [f"## {p['nombre']}", "", p["resumen"], "", f"- **Repositorio:** {p['repo']}",
         "- **Placas:** " + "; ".join(f"{x['nombre']} ({x['papel']})" for _, x in papeles.iterrows()),
         f"- **Nivel agéntico:** {p['nivel_txt']}. {p['agentico_evidencia']}",
         f"- **Licencia del software:** {p['licencia_software'] or 'No detectada: revisa el repositorio'}",
         f"- **Licencia del hardware:** {p['licencia_hardware'] or 'No indicada por separado'}"]
    for campo, nombre in (("uso_comercial", "Uso comercial"), ("costo", "Costo"), ("materiales", "Materiales"), ("guia", "Guía")):
        if p[campo]:
            l.append(f"- **{nombre}:** {p[campo]}")
    l.append(f"- **Estado:** {p['estado']}, {p['estrellas']} estrellas, último cambio {p['ultimo_push']} (consultado {p['consultado']})")
    l += [_video(v) for _, v in b.videos[b.videos["proyecto"] == p["id"]].iterrows()]
    return "\n".join(l) + "\n"


def laboratorio_md(b: Biblioteca) -> str:
    l = [_encabezado(b, "Laboratorio open source: placas y proyectos"), "# Placas\n"]
    for _, p in b.placas.iterrows():
        l += [f"## {p['nombre']}\n", f"{p['resumen']} **Ideal para:** {p['ideal']}\n"]
        l += [f"- **{s['clave']}:** {s['valor']}" for _, s in b.placa_specs[b.placa_specs["placa"] == p["id"]].iterrows()]
        l.append(f"- **Fuente:** {p['url']}" + (f" ({p['fuente_nota']})" if p["fuente_nota"] else "") + "\n")
    l.append("# Proyectos\n")
    return "\n".join(l + [proyecto_md(b, p) for _, p in b.proyectos.iterrows()])


def paquete(b: Biblioteca) -> dict[str, str]:
    """{nombre de archivo: Markdown}. Un archivo por empresa más tres temáticos: cabe en un cuaderno gratuito."""
    archivos = {"00-entornos.md": entornos_md(b), "01-paises.md": paises_md(b), "02-laboratorio-open-source.md": laboratorio_md(b)}
    if b.oportunidades:
        archivos["03-oportunidades.md"] = "\n\n".join(oportunidad_md(b, o) for o in b.oportunidades)
    con_robots = [e for e in b.empresas["id"] if (b.robots["empresa"] == e).any()]
    libres = MAX_FUENTES - len(archivos)
    if len(con_robots) <= libres:
        archivos.update({f"empresa-{e}.md": empresa_md(b, e) for e in con_robots})
    else:  # si algún día hay más empresas que espacio, se agrupan sin perder ninguna
        porcion = -(-len(con_robots) // libres)
        for n, i in enumerate(range(0, len(con_robots), porcion), 1):
            archivos[f"empresas-{n:02d}.md"] = "\n\n".join(empresa_md(b, e) for e in con_robots[i:i + porcion])
    return archivos


def paquete_zip(b: Biblioteca) -> bytes:
    memoria = io.BytesIO()
    with zipfile.ZipFile(memoria, "w", zipfile.ZIP_DEFLATED) as z:
        for nombre, texto in paquete(b).items():
            z.writestr(nombre, texto)
    return memoria.getvalue()
