"""WikiRobot: interfaz web.  Ejecutar con:  .venv/bin/streamlit run app.py"""
from __future__ import annotations

import html
import re
from urllib.parse import quote

import altair as alt
import pandas as pd
import streamlit as st

import threading

from wikirobot import __version__
from wikirobot import enlaces, nichos
from wikirobot.actualizador import actualizar, anotar_revision, ultima_revision
from wikirobot.chat import SALUDO, ClaveInvalida, ErrorChat, responder, separar_opciones, validar_clave
from wikirobot.config import cargar_config
from wikirobot.construir import DatosInvalidos, asegurar
from wikirobot.consultas import NO_PUBLICADO, SIN_PAIS, Biblioteca, abrir
from wikirobot.db import NIVELES, TIPOS_VIDEO
from wikirobot.excel import MIME as EXCEL, directorio_excel, libro_excel
from wikirobot.informe import MIME as WORD, informe_docx, informe_md
from wikirobot.oportunidades import costo, dolares, oferta_local, oportunidad_docx, rango, vacios
from wikirobot.perfil import CRITERIOS, DESTACADA, MEDIOS, SECTORES, dibujar
from wikirobot.exportar import MAX_FUENTES, empresa_md, ficha_md, paquete, paquete_zip, robots_md
from wikirobot.unidades import GRUPOS

st.set_page_config(page_title="WikiRobot · Biblioteca de robots", page_icon="🤖", layout="wide")
st.html(
    """<script>(function(){var d=document;try{if(window.parent&&window.parent.document)d=window.parent.document}catch(e){}
    d.documentElement.setAttribute("lang","es");d.documentElement.setAttribute("translate","no");
    // Si el servidor se reinicia, las descargas de una pestaña ya abierta caducan: al reconectar se refresca con «r», el atajo de Streamlit.
    if(d.wrReconexion)return;d.wrReconexion=true;var caida=false;setInterval(function(){
      var a=d.querySelector('[data-testid="stApp"]');if(!a)return;var ok=a.getAttribute("data-test-connection-state")==="CONNECTED";
      if(ok&&caida){["keydown","keyup"].forEach(function(t){d.dispatchEvent(new KeyboardEvent(t,{key:"r",code:"KeyR",keyCode:82,which:82,bubbles:true}))})}
      caida=!ok},500)})();</script>""",
    unsafe_allow_javascript=True,
)

AZUL = "#3300ff"
AUTOR = "Diego Fernando Castelblanco Jimenez"
POR_PAGINA = 12
VISTAS = {"explorar": "Explorar", "entornos": "Por entorno", "comparar": "Comparar", "paises": "Países",
          "empresas": "Empresas", "oportunidades": "Oportunidades", "lab": "Open source", "datos": "Estadísticas", "notebook": "NotebookLM"}
CSS = """<style>
@import url('https://fonts.googleapis.com/css2?family=Montserrat:wght@400;500;600;700;800&display=swap');
@font-face { font-family: "Banderas"; src: url("app/static/TwemojiCountryFlags.woff2") format("woff2"); unicode-range: U+1F1E6-1F1FF; }
.stApp, .stApp button, .stApp input, .stApp textarea, [data-baseweb="popover"], [role="listbox"], [role="option"] { font-family: Banderas, Montserrat, system-ui, sans-serif; }
.block-container { padding-top: 3.2rem; padding-bottom: 6rem; max-width: 1280px; }
.wr-cab { display: flex; flex-wrap: wrap; align-items: end; justify-content: space-between; gap: 8px 32px; }
.wr-cab b { font-size: clamp(1.7rem, 4vw, 2.3rem); font-weight: 800; letter-spacing: -.03em; line-height: 1.1; }
.wr-cab b i { font-style: normal; color: #3300ff; }
.wr-version { display: inline-block; margin-left: 10px; padding: 2px 9px; border-radius: 6px; background: #ece8ff; color: #3300ff; font-size: .76rem; font-weight: 600; vertical-align: middle; white-space: nowrap; }
.wr-cab p { margin: 4px 0 0; opacity: .75; }
.wr-cifras { display: flex; flex-wrap: wrap; gap: 6px 24px; font-size: .88rem; }
.wr-cifras strong { font-size: 1.15rem; font-weight: 700; margin-right: 4px; }
.wr-foto { position: relative; border-radius: 10px; background: #f3f3f8; display: grid; place-items: center; font-size: 46px; overflow: hidden; }
.wr-foto span { position: absolute; inset: 8px; background-size: contain; background-position: center; background-repeat: no-repeat; }
.wr-nombre { font-weight: 700; font-size: 1.05rem; line-height: 1.25; margin-top: 10px; }
.wr-sub { font-size: .84rem; color: color-mix(in srgb, currentColor 74%, transparent); margin-top: 2px; }
[data-testid="stButtonGroup"] img { width: 19px !important; height: 14px !important; max-width: none !important; object-fit: cover; border-radius: 2px; }
.wr-ban { height: 1em; width: 1.333em; object-fit: cover; vertical-align: -.13em; border-radius: 2px; box-shadow: 0 0 0 1px rgba(120,120,150,.35); }
.wr-est { position: relative; display: inline-block; white-space: nowrap; color: #c3c3d2; letter-spacing: 1px; line-height: 1; }
.wr-est i { position: absolute; left: 0; top: 0; overflow: hidden; font-style: normal; color: #d98a00; }
.wr-res { font-size: .88rem; line-height: 1.45; margin-top: 8px; display: -webkit-box; -webkit-line-clamp: 3; -webkit-box-orient: vertical; overflow: hidden; min-height: 3.85rem; }
.wr-datos { display: grid; grid-template-columns: 1fr 1fr 1fr; gap: 6px; margin-top: 10px; font-size: .8rem; }
.wr-datos div { min-width: 0; } .wr-datos small { display: block; opacity: .65; font-size: .72rem; }
.wr-datos b { font-weight: 600; display: block; overflow: hidden; text-overflow: ellipsis; white-space: nowrap; }
.wr-datos b.no { font-weight: 400; opacity: .6; }
.wr-rk { display: flex; gap: 14px; align-items: center; } .wr-rk > b { font-size: 1.5rem; font-weight: 800; min-width: 2.1rem; color: #3300ff; }
.wr-chips { display: flex; flex-wrap: wrap; gap: 6px; margin-top: 10px; }
.wr-chips span { font-size: .77rem; font-weight: 500; padding: 3px 9px; border-radius: 6px; background: rgba(51,0,255,.07); }
.wr-chips span.ok { background: #0b7a4b; color: #fff; } .wr-chips span.ojo { background: #ffe9c7; color: #5c3a00; }
.wr-tabla { width: 100%; border-collapse: collapse; font-size: .9rem; margin: 2px 0 14px; }
.wr-tabla th { text-align: left; font-size: .76rem; font-weight: 600; opacity: .65; padding: 4px 10px 6px 0; }
.wr-tabla td { border-top: 1px solid rgba(120,120,150,.22); padding: 8px 10px 8px 0; vertical-align: top; overflow-wrap: anywhere; }
.wr-tabla td:first-child { width: 26%; opacity: .8; } .wr-tabla td:nth-child(2) { font-weight: 600; width: 36%; }
.wr-tabla td:last-child { font-size: .8rem; width: 26%; } .wr-tabla a { color: #3300ff; }
.wr-comp td:nth-child(n) { width: auto; font-size: .87rem; font-weight: 400; } .wr-comp td:first-child { min-width: 130px; }
.wr-comp tr.dif td:not(:first-child) { background: rgba(0,229,255,.13); } .wr-comp td, .wr-comp th { padding-left: 10px; }
.wr-comp .no { opacity: .55; } .wr-rueda { overflow-x: auto; }
.st-key-guia { position: fixed !important; right: 24px; bottom: 76px; z-index: 999990; width: auto !important; }
.st-key-guia button { border-radius: 999px !important; background: #3300ff !important; color: #fff !important; border: 0 !important;
  padding: 12px 20px !important; font-weight: 600; box-shadow: 0 10px 24px -8px rgba(51,0,255,.65); }
[data-testid="stPopoverBody"]:has(.st-key-ventana_guia) { width: min(420px, calc(100vw - 32px)) !important; max-width: calc(100vw - 32px) !important; }
.wr-marca { position: fixed; bottom: 10px; left: 50%; transform: translateX(-50%); z-index: 99990; pointer-events: none; white-space: nowrap;
  font-size: .66rem; font-weight: 400; color: rgba(60,60,85,.38); }
@media (max-width: 640px) {
  .wr-marca { left: 8px; transform: none; font-size: .58rem; }
  .wr-tabla:not(.wr-comp) thead { display: none; }
  .wr-tabla:not(.wr-comp) tr { display: block; border-top: 1px solid rgba(120,120,150,.22); padding: 8px 0; }
  .wr-tabla:not(.wr-comp) td { display: block; width: auto !important; border: 0; padding: 1px 0; }
  .st-key-guia { right: 14px; bottom: 66px; } }
</style>"""


# ───────────────────────────── datos ─────────────────────────────
@st.cache_resource(show_spinner="Preparando la biblioteca…", max_entries=1)
def _biblioteca(huella: str) -> Biblioteca:  # la huella cambia cuando cambian los datos → recarga automática
    return abrir()


@st.cache_data(show_spinner=False, max_entries=1)
def _paquete(huella: str) -> tuple[bytes, dict[str, int]]:
    b = _biblioteca(huella)
    return paquete_zip(b), {n: len(t.encode()) for n, t in paquete(b).items()}


@st.cache_data(show_spinner=False, max_entries=60)
def _excel(huella: str, ids: tuple[str, ...]) -> bytes:
    return libro_excel(_biblioteca(huella), list(ids))


@st.cache_data(show_spinner=False, max_entries=20)
def _excel_directorio(huella: str, texto: str, paises: tuple[str, ...], sectores: tuple[str, ...]) -> bytes:
    return directorio_excel(_biblioteca(huella).filtrar_directorio(texto, list(paises), list(sectores)))


@st.cache_data(show_spinner=False, max_entries=60)
def _informe(huella: str, ids: tuple[str, ...], titulo: str, entorno: str | None) -> bytes:
    return informe_docx(_biblioteca(huella), list(ids), titulo, entorno)


@st.cache_data(show_spinner=False, max_entries=5)
def _oportunidad(huella: str, n: int) -> bytes:
    b = _biblioteca(huella)
    return oportunidad_docx(b, b.oportunidades[n])


@st.cache_data(ttl=600, show_spinner=False)
def _rotos() -> frozenset[str]:
    return enlaces.rotos()


try:
    HUELLA = asegurar()
except DatosInvalidos as error:
    st.error("Los datos no pasaron la validación. Corrige estos puntos en `data/`:")
    st.code(str(error))
    st.stop()
B, ROTOS, CFG = _biblioteca(HUELLA), _rotos(), cargar_config()
E = html.escape
EMPRESA = B.empresas.set_index("id", drop=False)
ENTORNO = B.entornos.set_index("id", drop=False)


# ───────────────────────────── navegación ─────────────────────────────
def abrir_robot(robot: str) -> None:
    st.query_params["robot"] = robot


def cerrar_robot() -> None:
    st.query_params.pop("robot", None)


def alternar_comparar(robot: str) -> None:
    elegidos = list(st.session_state.get("comparar", []))
    if robot in elegidos:
        elegidos.remove(robot)
    elif len(elegidos) < 4:
        elegidos.append(robot)
    else:
        st.toast("Ya hay 4 robots para comparar. Quita uno primero.", icon="⚖️")
    st.session_state["comparar"] = elegidos


def cambiar_vista() -> None:
    cerrar_robot()
    st.query_params["vista"] = st.session_state["vista"]  # para compartir el enlace a una sección


def limpiar_filtros() -> None:
    for k in ("f_texto", "f_entorno", "f_nivel", "f_sector", "f_empresa", "f_pais", "f_carga", "f_autonomia", "f_terreno", "f_programa", "f_medio"):
        st.session_state.pop(k, None)


# ───────────────────────────── piezas ─────────────────────────────
def url_bandera(codigo) -> str | None:
    """SVG de flag-icons servido por la app: los emojis de bandera no se ven en Windows."""
    return f"app/static/flags/{codigo.lower()}.svg" if codigo else None


EMOJI_PAIS = dict(zip(B.paises["nombre"], B.paises["bandera"]))


def pais_con_bandera(nombre: str) -> str:
    """Para las listas, que solo admiten texto; la fuente «Banderas» las dibuja también en Windows."""
    return f"{EMOJI_PAIS.get(nombre, '🏳️')} {nombre}"


def bandera(codigo) -> str:
    return f'<img class="wr-ban" src="{url_bandera(codigo)}" alt="">' if codigo else "🏳️"


def coma(n: float) -> str:
    return f"{n:g}".replace(".", ",")


def estrellas_html(n: float) -> str:
    """Cinco estrellas grises con la parte ganada encima; el número va en el texto alternativo."""
    return (f'<span class="wr-est" role="img" aria-label="{coma(n)} de 5 estrellas" title="{coma(n)} de 5 estrellas">★★★★★'
            f'<i style="width:{n * 20:g}%">★★★★★</i></span>')


def boton_contacto(donde, e, clave: str, tipo: str = "secondary") -> None:
    """La página de contacto del fabricante; si no la encontramos, su sitio oficial."""
    donde.link_button("Contactar" if e["contacto_url"] else "Sitio web", e["contacto_url"] or e["web"], icon=":material/mail:", type=tipo, key=clave,
                      width="stretch", help=None if e["contacto_url"] else "No encontramos una página de contacto: se abre su sitio oficial.")


def ver_empresa(empresa: str) -> None:
    cerrar_robot()
    st.session_state.update(vista="empresas", modo_empresas="ficha", empresa_elegida=empresa)
    st.query_params["vista"] = "empresas"


def foto(r, alto: int) -> str:
    """El icono queda detrás: si el sitio del fabricante no entrega la imagen, se ve el icono."""
    capa = ""
    if r["imagen"] and r["imagen"] not in ROTOS:
        capa = f"<span style=\"background-image:url('{E(quote(r['imagen'], safe=':/?&=%~+,@!*;#'))}')\"></span>"
    return f'<div class="wr-foto" style="height:{alto}px">{capa or SECTORES[r["sector"]][0]}</div>'


def tarjeta(r, donde: str) -> None:
    with st.container(border=True, height="stretch"):
        chips = [f'<span>{r["nivel_icono"]} {E(r["nivel_txt"])}</span>']
        if r["en_terreno"]:
            chips.append("<span>🌍 Video en terreno real</span>")
        celdas = ""
        for claves, nombre in ((("peso",), "Peso"), (("carga", "carga_brazo"), "Carga"), (("autonomia",), "Autonomía")):
            valor = next((v for c in claves if (v := B.corto(r["id"], c))), "")
            celdas += f'<div><small>{nombre}</small><b class="{"" if valor else "no"}" title="{E(valor)}">{E(valor or "Sin publicar")}</b></div>'
        chips += [f"<span>{MEDIOS[m][0]} {MEDIOS[m][1]}</span>" for m in r["medios"] if m in ("aire", "mar", "dulce")]
        if r["programable"] == "Sí":
            chips.append("<span>⌨️ Programable</span>")
        st.html(f'{foto(r, 170)}<div class="wr-nombre">{E(r["nombre"])}</div>'
                f'<div class="wr-sub">{bandera(r["pais"])} {E(r["empresa_nombre"])} {estrellas_html(r["estrellas"])}</div><div class="wr-sub">{E(r["sector"])}</div>'
                f'<div class="wr-res">{E(r["resumen"])}</div><div class="wr-datos">{celdas}</div>'
                f'<div class="wr-chips">{"".join(chips)}</div>')
        a, c = st.columns(2, gap="small")
        a.button("Ver ficha", key=f"ver_{donde}_{r['id']}", on_click=abrir_robot, args=(r["id"],), type="primary", width="stretch")
        puesto = r["id"] in st.session_state.get("comparar", [])
        c.button("✓ Elegido" if puesto else "Comparar", key=f"cmp_{donde}_{r['id']}", on_click=alternar_comparar, args=(r["id"],), width="stretch")


def cuadricula(robots: pd.DataFrame, donde: str, por_pagina: int = POR_PAGINA) -> None:
    paginas = max(1, -(-len(robots) // por_pagina))
    clave = f"pag_{donde}"
    pagina = min(st.session_state.get(clave, 1), paginas)
    visibles = [f for _, f in robots.iloc[(pagina - 1) * por_pagina: pagina * por_pagina].iterrows()]
    for i in range(0, len(visibles), 3):
        for col, r in zip(st.columns(3), visibles[i:i + 3]):
            with col:
                tarjeta(r, donde)
    if paginas > 1:
        if st.session_state.get(clave, 1) > paginas:
            st.session_state[clave] = paginas
        st.pagination(paginas, key=clave, persist_state="session")


def enlace_fuente(fuente: str) -> str:
    f = B.fuentes.loc[fuente]
    titulo = E(f["titulo"]) + (" (imagen)" if f["tipo"] == "imagen" else "")
    cuerpo = f'<a href="{E(f["url"])}" target="_blank" rel="noopener">{titulo}</a>' if f["url"] else titulo
    nota = f'<br><span style="opacity:.7">{E(f["nota"])}</span>' if f["nota"] else ""
    return f'{cuerpo}<br><span style="opacity:.7">Consultado: {f["consultado"]}</span>{nota}'


def boton_excel(donde, etiqueta: str, ids: list[str], archivo: str, clave: str) -> None:
    """El archivo va listo en la página. Los grandes tardan unos segundos, así que se arman al pedirlos."""
    if len(ids) > 30 and st.session_state.get(f"listo_{clave}") != ids:
        if not donde.button(f"Preparar {etiqueta}", key=f"prep_{clave}", icon=":material/table_view:", width="stretch"):
            return
        st.session_state[f"listo_{clave}"] = ids
        with st.spinner("Armando el Excel…"):
            _excel(HUELLA, tuple(ids))
        st.rerun()
    donde.download_button(f"Descargar {etiqueta}" if len(ids) > 30 else etiqueta, _excel(HUELLA, tuple(ids)), f"{archivo}.xlsx", EXCEL, key=clave,
                          icon=":material/download:", on_click="ignore", width="stretch", type="primary" if len(ids) > 30 else "secondary")


def seccion_videos(videos: pd.DataFrame, clave: str) -> None:
    """Un solo reproductor: el video se carga cuando se elige."""
    videos = videos[~videos["url"].isin(ROTOS)]
    if videos.empty:
        st.info("Aún no hay un video verificado de este robot.", icon="🎥")
        return
    filas = {f["id"]: f for _, f in videos.iterrows()}
    izquierda, derecha = st.columns([5, 3], gap="large")
    with derecha:
        elegido = st.radio("Elige un video", list(filas), key=f"video_{clave}",
                           format_func=lambda i: f"{TIPOS_VIDEO[filas[i]['tipo']][0]} {filas[i]['titulo']}")
        v = filas[elegido]
        st.markdown(f"**{TIPOS_VIDEO[v['tipo']][1]}**" + (f"  \nLugar: {v['lugar']}" if v["lugar"] else ""))
        st.caption(f"Publicado por {v['autor']}" + (" (canal o página oficial)" if v["oficial"] else " (tercero, no es el fabricante)")
                   + f" · [Abrir en su sitio]({v['url']})")
        if not (videos["tipo"] == "terreno").any():
            st.caption("No encontramos grabaciones en terreno real; estos videos son promocionales o de prueba.")
    with izquierda:
        if "vimeo.com" in v["url"]:
            st.iframe(f"https://player.vimeo.com/video/{v['url'].rstrip('/').split('/')[-1]}", height=380)
        else:
            st.video(v["url"])


# ───────────────────────────── ficha ─────────────────────────────
def mostrar_ficha(robot: str) -> None:
    r = B.por_id[robot]
    st.button("← Volver", on_click=cerrar_robot, key="volver")
    izq, der = st.columns([2, 3], gap="large")
    izq.html(foto(r, 340))
    if r["imagen"]:
        izq.caption(f"Imagen: {r['empresa_nombre']}")
    with der:
        st.header(r["nombre"], anchor=False)
        st.html(f'<div class="wr-sub" style="font-size:.95rem">{bandera(r["pais"])} {E(r["empresa_nombre"])} · {E(r["pais_nombre"])} · {E(r["sector"])}</div>'
                f'<div class="wr-sub">Calificación de la empresa: {estrellas_html(r["estrellas"])} {coma(r["estrellas"])} de 5</div>')
        st.write(r["resumen"])
        st.markdown(f"**{r['nivel_icono']} Nivel agéntico: {r['nivel_txt']}.** {r['agentico_evidencia']}")
        st.markdown("**Terreno:** " + (" · ".join(" ".join(MEDIOS[m]) for m in r["medios"]) or NO_PUBLICADO))
        if r["nota"]:
            st.warning(r["nota"], icon="⚠️")
        k, a, b = st.columns(3)
        boton_contacto(k, EMPRESA.loc[r["empresa"]], "contacto_ficha", "primary")
        a.link_button("Página oficial", r["url"], width="stretch")
        puesto = robot in st.session_state.get("comparar", [])
        b.button("✓ En comparación" if puesto else "Comparar", key="cmp_ficha", on_click=alternar_comparar, args=(robot,), width="stretch")
        c, d = st.columns(2)
        boton_excel(c, "Ficha en Excel", [robot], f"ficha-{robot}", "xls_ficha")
        d.download_button("Ficha en Markdown", ficha_md(B, robot), f"{robot}.md", "text/markdown", width="stretch")
        st.button(f"Ver todo sobre {r['empresa_nombre']}", key="ficha_empresa", on_click=ver_empresa, args=(r["empresa"],), type="tertiary")

    usos = B.robot_entornos[B.robot_entornos["robot"] == robot]
    for col, titulo, cuerpo in zip(st.columns(3, gap="medium"), ("Sectores donde se destaca", "¿Se puede programar?", "Tecnologías que usa"), (
            "\n".join(f"- {u['icono']} **{u['nombre']}**" + (f": {u['uso']}" if u["uso"] else "") for _, u in usos.iterrows()),
            f"**{ {'Sí': '✅', 'Limitado': '🟡', 'No': '⛔'}.get(r['programable'], '❔')} {r['programable']}.** {r['programable_txt']}",
            " ".join(f":blue-badge[{x}]" for x in r["tecnologias"]) or "Las fuentes consultadas no nombran tecnologías concretas.")):
        with col.container(border=True, height="stretch"):
            st.markdown(f"##### {titulo}\n{cuerpo}")
            if titulo.startswith("Tec") and r["tecnologias"]:
                st.caption("Nombradas en la página o la ficha del fabricante. Algunas pueden ser opcionales.")

    aguas = B.aguas[B.aguas["robot"] == robot].set_index("medio")
    if len(aguas):
        with st.container(border=True):
            st.markdown("##### ¿Sirve en el mar y en ríos?\n" + "\n".join(
                f"- {MEDIOS[m][0]} **{MEDIOS[m][1]}: sí.** {aguas.loc[m, 'evidencia']} [Ver fuente]({aguas.loc[m, 'url']})" if m in aguas.index else
                f"- {MEDIOS[m][0]} **{MEDIOS[m][1]}: sin confirmar.** No lo encontramos en las fuentes consultadas; pregúntale al fabricante antes de usarlo ahí." for m in ("mar", "dulce")))
            if cuidado := next((x for x in aguas["cuidado"] if x), None):
                st.warning(cuidado, icon="🧂")

    st.subheader("En acción", anchor=False)
    seccion_videos(B.videos[B.videos["robot"] == robot], robot)

    st.subheader("Ficha técnica", anchor=False)
    specs = B.specs_de(robot)
    if specs.empty:
        st.info("El fabricante no publica cifras técnicas de este robot.")
    else:
        st.caption("Los valores se copian tal como los publica el fabricante. Si dos fuentes no coinciden, se muestran ambas.")
        for g in GRUPOS:
            d = specs[specs["grupo"] == g]
            if d.empty:
                continue
            filas = "".join(f'<tr><td>{E(s["etiqueta"])}</td><td>{E(s["valor"])}</td><td>{E(s["condicion"] or "")}</td>'
                            f'<td>{enlace_fuente(s["fuente"])}</td></tr>' for _, s in d.iterrows())
            st.html(f'<b>{g}</b><table class="wr-tabla"><thead><tr><th>Dato</th><th>Valor publicado</th><th>Condición</th><th>Fuente</th></tr></thead><tbody>{filas}</tbody></table>')
    if falta := B.faltantes(robot):
        st.markdown(f"**{NO_PUBLICADO} por el fabricante:** {', '.join(falta).lower()}.")
    parecidos = B.robots[(B.robots["tipo"] == r["tipo"]) & (B.robots["id"] != robot)].head(3)  # el tipo detallado solo se usa aquí
    if len(parecidos):
        st.subheader("Robots parecidos", anchor=False)
        cuadricula(parecidos, "parecidos")


# ───────────────────────────── vistas ─────────────────────────────
def aviso_sin_dato(faltan: pd.DataFrame) -> None:
    if len(faltan):
        with st.expander(f"{len(faltan)} robots más podrían servir, pero el fabricante no publica la cifra que pides"):
            st.write(", ".join(f"{f['nombre']} ({f['empresa_nombre']})" for _, f in faltan.iterrows()) + ".")


def aviso_resto(cuantos: int) -> None:
    """Los robots que deja fuera «Solo empresas destacadas»."""
    if cuantos:
        a, b = st.columns([4, 1.4], vertical_alignment="center")
        a.caption(f"Ves solo empresas destacadas ({coma(DESTACADA)} estrellas o más). Hay {cuantos} robots más de otras empresas.")
        b.button("Mostrar todas", key="ver_resto", on_click=lambda: st.session_state.update(f_destacadas=False), width="stretch")


def vista_explorar(res) -> None:
    d = res.robots
    a, x, b = st.columns([1.6, 1.5, 1.2], vertical_alignment="center")
    if len(d):
        boton_excel(x, f"Excel ({len(d)})", list(d["id"]), "robots", "xls_explorar")
    a.markdown(f"**{len(d)} {'robot' if len(d) == 1 else 'robots'}**")
    aviso_resto(RESTO)
    modo = b.segmented_control("Ver como", ["Tarjetas", "Tabla"], default="Tarjetas", key="modo", persist_state="session", label_visibility="collapsed")
    if d.empty:
        st.info("Ningún robot con ficha técnica cumple todos los filtros." + (" Mira abajo las empresas del directorio." if len(OTRAS) else " Quita alguno o escribe menos palabras."))
        st.button("Quitar filtros", on_click=limpiar_filtros)
    elif modo == "Tabla":
        t = pd.DataFrame({"Robot": d["nombre"], "Empresa": d["empresa_nombre"], " ": d["pais"].map(url_bandera), "País": d["pais_nombre"], "Estrellas": d["estrellas"], "Sector": d["sector"],
                          "¿Se programa?": d["programable"], "Tecnologías": d["tecnologias_txt"], "Nivel agéntico": d["nivel_txt"], "Terreno": d["medios_txt"], "Entornos": d["entornos_txt"],
                          **{n: d["id"].map(lambda i, c=c: B.valor(i, c) or NO_PUBLICADO) for n, c in
                             (("Peso", "peso"), ("Carga", "carga"), ("Autonomía", "autonomia"), ("Velocidad", "velocidad"))}})
        ev = st.dataframe(t, hide_index=True, on_select="rerun", selection_mode="single-row", key="tabla_robots", height=560,
                          column_config={" ": st.column_config.ImageColumn(width=45)})
        filas = ev.selection.rows
        if filas and filas[0] < len(d):
            r = d.iloc[filas[0]]
            st.button(f"Ver ficha de {r['nombre']}", type="primary", on_click=abrir_robot, args=(r["id"],))
        else:
            st.caption("Marca una fila para abrir su ficha.")
    else:
        cuadricula(d, "explorar")
    aviso_sin_dato(res.sin_dato)
    if len(OTRAS):
        st.subheader(f"Más empresas de robots{' de ' + ' y '.join(f_pais) if f_pais else ''} ({len(OTRAS)})", anchor=False)
        st.caption("Están en el directorio mundial, con su sitio web, pero aún no tienen fichas técnicas aquí.")
        tabla_directorio(OTRAS, "dir_explorar")


def vista_entornos(res) -> None:
    d = res.robots
    conteo = d["entornos"].explode().value_counts()
    ids = list(B.entornos["id"])
    elegido = st.pills("Elige un entorno", ids, default=ids[0], key="entorno_elegido", persist_state="session", required=True,
                       format_func=lambda i: f"{ENTORNO.loc[i, 'icono']} {ENTORNO.loc[i, 'nombre']} ({conteo.get(i, 0)})")
    st.write(ENTORNO.loc[elegido, "descripcion"])
    aviso_resto(RESTO)
    del_entorno = d[d["entornos"].map(lambda e: elegido in e)]
    if del_entorno.empty:
        st.info("Con los filtros de la barra lateral no queda ningún robot en este entorno.")
        st.button("Quitar filtros", on_click=limpiar_filtros)
        return
    usos = B.robot_entornos[(B.robot_entornos["entorno"] == elegido) & B.robot_entornos["robot"].isin(del_entorno["id"]) & B.robot_entornos["uso"].notna()]
    with st.expander("Para qué se usa cada uno"):
        st.markdown("\n".join(f"- **{B.por_id[u['robot']]['nombre']}** ({B.por_id[u['robot']]['empresa_nombre']}): {u['uso']}" for _, u in usos.iterrows()))
    cuadricula(del_entorno, f"ent_{elegido}")


def vista_comparar() -> None:
    st.session_state.setdefault("comparar", [])
    st.multiselect("Elige de 2 a 4 robots", sorted(B.por_id, key=lambda i: B.por_id[i]["nombre"].lower()), max_selections=4, key="comparar",
                   format_func=lambda i: f"{B.por_id[i]['nombre']} · {B.por_id[i]['empresa_nombre']}", placeholder="Escribe un nombre o una empresa")
    ids = st.session_state["comparar"]
    if len(ids) < 2:
        st.info("Agrega robots aquí o con el botón «Comparar» de cada tarjeta.", icon="⚖️")
        return
    t = B.comparar(ids)
    columnas = [c for c in t.columns if c not in ("Grupo", "Dato", "distinto")]
    for col, i in zip(st.columns(4), ids):
        with col:
            st.html(foto(B.por_id[i], 130))
            st.button(B.por_id[i]["nombre"], key=f"abrir_cmp_{i}", on_click=abrir_robot, args=(i,), width="stretch")
    if st.toggle("Mostrar solo las diferencias", key="solo_dif", persist_state="session"):
        t = t[t["distinto"]]
    filas, grupo = "", None
    for _, f in t.iterrows():
        if f["Grupo"] != grupo:
            grupo = f["Grupo"]
            filas += f'<tr><td colspan="{len(columnas) + 1}" style="padding-top:18px"><b>{grupo}</b></td></tr>'
        celdas = "".join(f'<td class="{"no" if f[c] == NO_PUBLICADO else ""}">{E(str(f[c]))}</td>' for c in columnas)
        filas += f'<tr class="{"dif" if f["distinto"] else ""}"><td>{E(f["Dato"])}</td>{celdas}</tr>'
    st.html(f'<div class="wr-rueda"><table class="wr-tabla wr-comp"><thead><tr><th>Dato</th>{"".join(f"<th>{E(c)}</th>" for c in columnas)}</tr></thead><tbody>{filas}</tbody></table></div>')
    st.caption("Las filas con color tienen valores distintos. Las cifras se convierten a las mismas unidades; el texto original y su fuente están en cada ficha.")
    x, a, b = st.columns(3)
    boton_excel(x, "Comparación en Excel", ids, "comparacion-robots", "xls_comparar")
    a.download_button("Descargar CSV", t.drop(columns="distinto").to_csv(index=False).encode("utf-8-sig"), "comparacion-robots.csv", "text/csv", width="stretch")
    b.download_button("Descargar para NotebookLM", robots_md(B, ids, "Comparación de robots"), "comparacion-robots.md", "text/markdown", width="stretch")
    st.subheader("Informe de la comparación", anchor=False)
    a, b, c = st.columns([2, 2, 1.4], vertical_alignment="bottom")
    titulo = a.text_input("Título (opcional)", key="inf_titulo", persist_state="session", max_chars=120, placeholder="Informe comparativo de robots")
    entorno = b.selectbox("¿Para qué sector lo necesitas?", list(ENTORNO.index), index=None, key="inf_entorno", persist_state="session",
                          placeholder="Cualquiera", format_func=lambda i: f"{ENTORNO.loc[i, 'icono']} {ENTORNO.loc[i, 'nombre']}")
    c.download_button("Descargar en Word", _informe(HUELLA, tuple(ids), titulo.strip(), entorno), "informe-comparacion-robots.docx", WORD, key="informe_word",
                      type="primary", icon=":material/description:", on_click="ignore", width="stretch")
    with st.container(border=True):
        st.markdown(informe_md(B, ids, entorno))
    st.caption("El Word incluye además el perfil y el contacto de cada empresa, la tabla completa y las fuentes. Las conclusiones se calculan con las cifras publicadas.")


def barras(serie: pd.Series, nombre: str, unidad: str = "Robots", formato: str = "d", maximo: float | None = None):
    """Barras horizontales de un solo tono: una magnitud, sin leyenda, con la cifra al final."""
    d = serie.rename_axis(nombre).reset_index(name=unidad)
    base = alt.Chart(d).encode(y=alt.Y(f"{nombre}:N", sort=None, title=None, axis=alt.Axis(labelLimit=230, ticks=False, domain=False, labelPadding=8)),
                               x=alt.X(f"{unidad}:Q", title=None, axis=None, scale=alt.Scale(domain=[0, (maximo or max(d[unidad].max(), 1)) * 1.12])),
                               tooltip=[nombre, alt.Tooltip(f"{unidad}:Q", format=formato)])
    return (base.mark_bar(color=AZUL, height=16, cornerRadiusEnd=4) + base.mark_text(align="left", dx=6, fontSize=12).encode(text=alt.Text(f"{unidad}:Q", format=formato))
            ).properties(height=30 * len(d) + 10).configure_view(stroke=None)


def vista_paises() -> None:
    st.caption("Los conteos son de esta biblioteca, no de la producción total de cada país. El país es el de la sede de la empresa, según la fuente enlazada en cada una.")
    robots = B.robots["pais_nombre"].value_counts()
    empresas = B.empresas["pais_nombre"].value_counts().add(B.directorio["pais_nombre"].value_counts(), fill_value=0).astype(int)
    proyectos = B.proyectos["pais_nombre"].value_counts()
    p = B.paises.assign(Robots=B.paises["nombre"].map(robots).fillna(0).astype(int), Empresas=B.paises["nombre"].map(empresas).fillna(0).astype(int),
                        Proyectos=B.paises["nombre"].map(proyectos).fillna(0).astype(int)).rename(columns={"nombre": "País"})
    p = p[(p["Robots"] > 0) | (p["Empresas"] > 0) | (p["Proyectos"] > 0)]
    mundo = alt.topo_feature("https://cdn.jsdelivr.net/npm/vega-datasets@2/data/world-110m.json", "countries")
    fondo = alt.Chart(mundo).mark_geoshape(fill="#e3e3ec", stroke="#ffffff", strokeWidth=.6)
    puntos = alt.Chart(p[["País", "Robots", "Empresas", "Proyectos", "lat", "lon"]].astype({"lat": float, "lon": float})).mark_circle(color=AZUL, opacity=.8, stroke="#ffffff", strokeWidth=2).encode(
        longitude="lon:Q", latitude="lat:Q", size=alt.Size("Empresas:Q", scale=alt.Scale(domain=[0, max(int(p["Empresas"].max()), 1)], range=[70, 1500]), legend=None),
        tooltip=["País", "Robots", "Empresas", alt.Tooltip("Proyectos:Q", title="Proyectos open source")])
    st.altair_chart((fondo + puntos).project("equalEarth").properties(height=380).configure_view(stroke=None), width="stretch")
    nombres = sorted(set(empresas.index) | set(proyectos.index), key=lambda n: (n == SIN_PAIS, -int(empresas.get(n, 0)), n))
    codigos = dict(zip(B.paises["nombre"], B.paises["codigo"]))
    elegido = st.pills("Elige un país (número de empresas)", nombres, default=nombres[0], key="pais_elegido", persist_state="session", required=True,
                       format_func=lambda n: (f"![{n}]({url_bandera(codigos[n])}) " if n in codigos else "🏳️ ") + f"{n} ({empresas.get(n, 0)})")
    st.html(f'<div style="font-size:1.7rem;font-weight:700">{bandera(codigos.get(elegido))} {E(elegido)}</div>')
    st.caption(f"{robots.get(elegido, 0)} robots con ficha · {empresas.get(elegido, 0)} empresas · {proyectos.get(elegido, 0)} proyectos open source")
    if elegido == SIN_PAIS:
        st.write("Las páginas oficiales consultadas de estas empresas no indican el país de su sede.")
    suyos = B.robots[B.robots["pais_nombre"] == elegido]
    for _, e in B.ranking[B.ranking["pais_nombre"] == elegido].iterrows():
        with st.container(border=True):
            lista = suyos[suyos["empresa"] == e["id"]]
            st.markdown(f"**{e['nombre']}** · {dibujar(e['estrellas'])}" + (f" · {e['ciudad']}" if e["ciudad"] else "") + f"  \n{e['resumen']}")
            with st.container(horizontal=True):
                for _, r in lista.iterrows():
                    st.button(f"{SECTORES[r['sector']][0]} {r['nombre']}", key=f"pais_{r['id']}", on_click=abrir_robot, args=(r["id"],))
    otras = B.directorio[B.directorio["pais_nombre"] == elegido]
    if len(otras):
        st.markdown("**Más empresas de robots del país**")
        tabla_directorio(otras, "dir_pais")
    if len(suyos):
        a, b = st.columns(2, gap="large")
        a.markdown("**Entornos que cubre**")
        a.altair_chart(barras(suyos["entornos"].explode().map(ENTORNO["nombre"]).value_counts(), "Entorno"), width="stretch")
        b.markdown("**Nivel agéntico**")
        b.altair_chart(barras(suyos["nivel_txt"].value_counts(), "Nivel"), width="stretch")
    locales = B.proyectos[B.proyectos["pais_nombre"] == elegido]
    if len(locales):
        st.markdown("**Proyectos open source**\n" + "\n".join(f"- [{x['nombre']}]({x['repo']}): {x['resumen']}" for _, x in locales.iterrows()))


def tabla_directorio(d: pd.DataFrame, clave: str) -> None:
    st.dataframe(pd.DataFrame({" ": d["pais"].map(url_bandera), "Empresa": d["nombre"], "País": d["pais_nombre"], "Sector": d["sector"],
                               "Productos": d["productos"], "Sitio web": d["web"], "Fuente": d["fuente"]}),
                 hide_index=True, key=clave, column_config={
                     " ": st.column_config.ImageColumn(width=45), "Productos": st.column_config.TextColumn(width="large"),
                     "Sitio web": st.column_config.LinkColumn(display_text=r"https?://(?:www\.)?([^/]+)"), "Fuente": st.column_config.LinkColumn(display_text="Ver")})


def vista_directorio() -> None:
    st.caption("Empresas de robots de todo el mundo, con el enlace donde consta cada una. Las que tienen ficha técnica están en «Con ficha técnica».")
    a, b, c, x = st.columns([2, 2, 2, 1.3], vertical_alignment="bottom")
    texto = a.text_input("Buscar empresa", key="dir_texto", persist_state="session", placeholder="nombre, producto o ciudad")
    paises = b.multiselect("País", sorted(B.directorio["pais_nombre"].unique()), key="dir_pais_f", persist_state="session", placeholder="Todos", format_func=pais_con_bandera)
    tipos = c.multiselect("Sector", [s for s in SECTORES if s in set(B.directorio["sector"])], key="dir_cat", persist_state="session", placeholder="Todas")
    d = B.filtrar_directorio(texto, paises, tipos)
    if d.empty:
        st.info("Ninguna empresa cumple esos filtros.")
        return
    x.download_button("Excel", _excel_directorio(HUELLA, texto, tuple(paises), tuple(tipos)), "directorio-empresas-robots.xlsx", EXCEL, key="xls_dir", icon=":material/download:", on_click="ignore", width="stretch")
    st.markdown(f"**{len(d)} empresas** de {d['pais'].nunique()} países")
    tabla_directorio(d, "dir_tabla")


def vista_ranking() -> None:
    a, b, c = st.columns([2, 2, 1.6], vertical_alignment="bottom")
    sector = a.selectbox("Sector", [s for s in SECTORES if s in set(B.robots["sector"])], index=None, key="rk_sector", persist_state="session",
                         placeholder="Todos", format_func=lambda s: f"{SECTORES[s][0]} {s}")
    pais = b.selectbox("País", sorted(B.ranking["pais_nombre"].unique()), index=None, key="rk_pais", persist_state="session", placeholder="Todos", format_func=pais_con_bandera)
    todas = c.toggle("Mostrar todas", key="rk_todas", persist_state="session")
    d = B.ranking
    if sector:
        d = d[d["sectores"].map(lambda s: sector in s)]
    if pais:
        d = d[d["pais_nombre"] == pais]
    todas = todas or pais is not None or not (d["estrellas"] >= DESTACADA).any()  # por país se ven todas
    fuera = int((d["estrellas"] < DESTACADA).sum())
    if not todas:
        d = d[d["estrellas"] >= DESTACADA]
    st.markdown(f"**{len(d)} empresas**" + (f" destacadas, con {coma(DESTACADA)} estrellas o más. Otras {fuera} quedan ocultas." if fuera and not todas else ""))
    with st.expander("Cómo se calculan las estrellas"):
        st.markdown("| Criterio | Aporta hasta | Cómo se mide |\n|---|---|---|\n" + "\n".join(f"| {n} | {coma(p)} ★ | {t} |" for n, p, t in CRITERIOS))
        st.caption("Es una calificación de WikiRobot con datos públicos, no de compradores. El reconocimiento es el de la marca completa: Yamaha o Honda "
                   "también son conocidas por sus motos. Una nota baja puede significar solo que hay poca información publicada.")
    if d.empty:
        st.info("Ninguna empresa destacada con esos filtros. Activa «Mostrar todas».")
        return
    paginas = max(1, -(-len(d) // 10))
    if st.session_state.get("pag_rk", 1) > paginas:
        st.session_state["pag_rk"] = paginas
    inicio = (st.session_state.get("pag_rk", 1) - 1) * 10
    for n, (_, e) in enumerate(d.iloc[inicio:inicio + 10].iterrows(), inicio + 1):
        with st.container(border=True):
            info, v, k = st.columns([5, 1.3, 1.6], vertical_alignment="center")
            info.html(f'<div class="wr-rk"><b>{n}</b><div><div class="wr-nombre" style="margin:0">{bandera(e["pais"])} {E(e["nombre"])} {estrellas_html(e["estrellas"])} '
                      f'<small>{coma(e["estrellas"])}</small></div><div class="wr-sub">{E(e["pais_nombre"])} · {e["n_robots"]} {"robot" if e["n_robots"] == 1 else "robots"} · '
                      f'{E(", ".join(e["sectores"]))}</div></div></div>')
            v.button("Ver empresa", key=f"rk_ver_{e['id']}", on_click=ver_empresa, args=(e["id"],), width="stretch")
            boton_contacto(k, e, f"rk_con_{e['id']}", "primary")
    if paginas > 1:
        st.pagination(paginas, key="pag_rk", persist_state="session")


def vista_empresas() -> None:
    modos = {"ranking": "Ranking", "ficha": f"Con ficha técnica ({len(B.empresas)})", "mundo": f"Directorio mundial ({len(B.directorio)})"}
    modo = st.segmented_control("Ver", list(modos), default="ranking", key="modo_empresas", persist_state="session", required=True,
                                format_func=modos.get, label_visibility="collapsed")
    if modo != "ficha":
        {"ranking": vista_ranking, "mundo": vista_directorio}[modo]()
        return
    ids = list(EMPRESA.index)
    e = EMPRESA.loc[st.selectbox("Elige una empresa", ids, index=ids.index("agibot") if "agibot" in ids else 0, key="empresa_elegida", persist_state="session",
                                 format_func=lambda i: f"{EMPRESA.loc[i, 'bandera']} {EMPRESA.loc[i, 'nombre']} · {EMPRESA.loc[i, 'pais_nombre']} ({(B.robots['empresa'] == i).sum()})")]
    st.html(f'<div style="font-size:1.6rem;font-weight:700">{bandera(e["pais"])} {E(e["nombre"])} {estrellas_html(e["estrellas"])}</div>')
    st.write(e["resumen"])
    st.caption(f"{coma(e['estrellas'])} de 5 estrellas: " + "; ".join(f"{n.lower()} {coma(round(f * p, 2))} de {coma(p)}" for f, (n, p, _) in zip(e["detalle"], CRITERIOS)) + ".")
    pais = e["pais_nombre"] + (f", {e['ciudad']}" if e["ciudad"] else "")
    if e["pais_fuente"]:
        f = B.fuentes.loc[e["pais_fuente"]]
        pais += f" ([fuente]({f['url']}))"
    st.markdown(f"**País:** {pais}" + (f"  \n**Contacto comercial:** {e['contacto']}" if e["contacto"] else ""))
    suyos = B.robots[B.robots["empresa"] == e["id"]]
    k, a, x, b = st.columns(4)
    boton_contacto(k, e, "contacto_empresa", "primary")
    boton_excel(x, "Sus fichas en Excel", list(suyos["id"]), f"fichas-{e['id']}", "xls_empresa")
    a.link_button("Sitio oficial", e["web"], width="stretch")
    b.download_button("Sus fichas en Markdown", empresa_md(B, e["id"]), f"{e['id']}.md", "text/markdown", width="stretch")
    cuadricula(suyos, f"emp_{e['id']}")
    with st.expander("Fuentes consultadas"):
        for _, f in B.fuentes[B.fuentes["id"].str.startswith(e["id"] + ":")].iterrows():
            titulo = f"[{f['titulo']}]({f['url']})" if f["url"] else f["titulo"]
            st.markdown(f"- {titulo} · {f['consultado']}" + (f" · {f['nota']}" if f["nota"] else ""))


def vista_oportunidades() -> None:
    modo = st.segmented_control("Qué quieres ver", ["Estudio", "Evaluador de nichos"], default="Estudio", required=True, key="op_modo", persist_state="session", label_visibility="collapsed")
    if modo == "Evaluador de nichos":
        vista_evaluador()
    else:
        vista_estudio()


def ev_agregar() -> None:
    s = st.session_state
    if not s["ev_nombre"].strip():
        s["ev_aviso"] = "Escribe el nombre del nicho."
    elif len(s["nichos"]) >= nichos.MAX_NICHOS:
        s["ev_aviso"] = f"El máximo es {nichos.MAX_NICHOS} nichos."
    else:
        n = nichos.nuevo(s["ev_nombre"], s["ev_entorno"], s["ev_pais"])
        s["nichos"].append(n)
        s.update(ev_elegido=n["id"], ev_nombre="")


def ev_ejemplos() -> None:
    o = B.oportunidades[0]
    st.session_state["nichos"] = [nichos.nuevo(d["nombre"], o["entorno"], o["pais"]) for d in o["nichos"]]


def ev_cargar() -> None:
    s, archivo = st.session_state, st.session_state.get("ev_archivo")
    if archivo is None:
        return
    try:
        s["nichos"] = nichos.de_json(archivo.getvalue(), set(ENTORNO.index), set(B.paises["codigo"]))
        s.pop("ev_elegido", None)
    except ValueError as error:
        s["ev_aviso"] = str(error)


def ev_quitar(nicho: str) -> None:
    st.session_state["nichos"] = [n for n in st.session_state["nichos"] if n["id"] != nicho]
    st.session_state.pop("ev_elegido", None)


def ev_robots(entorno: str) -> None:
    limpiar_filtros()
    st.session_state.update(vista="explorar", f_entorno=[entorno], f_destacadas=False)
    st.query_params["vista"] = "explorar"


def vista_evaluador() -> None:
    lista = st.session_state.setdefault("nichos", [])
    codigos = dict(zip(B.paises["codigo"], B.paises["nombre"]))
    st.header("Evaluador de nichos", anchor=False)
    st.write("Comparen ideas de negocio con datos. La biblioteca pone la oferta de robots; ustedes ponen lo que digan las empresas en las entrevistas.")
    with st.container(border=True):
        a, b, c, d = st.columns([2.2, 1.6, 1.6, 1.1], vertical_alignment="bottom")
        a.text_input("Nicho", key="ev_nombre", max_chars=80, placeholder="Ej.: inspección de subestaciones")
        b.selectbox("Sector", list(ENTORNO.index), index=list(ENTORNO.index).index("inspeccion"), key="ev_entorno", persist_state="session", format_func=lambda i: f"{ENTORNO.loc[i, 'icono']} {ENTORNO.loc[i, 'nombre']}")
        paises = sorted(codigos, key=codigos.get)
        c.selectbox("País", paises, index=paises.index("CO"), key="ev_pais", persist_state="session", format_func=lambda x: pais_con_bandera(codigos[x]))
        d.button("Agregar", key="ev_agregar", type="primary", on_click=ev_agregar, width="stretch")
    if aviso := st.session_state.pop("ev_aviso", None):
        st.warning(aviso)
    if not lista:
        a, b = st.columns(2, gap="large")
        a.markdown("**¿Primera vez?** Empieza con los nichos del estudio de Colombia. Llegan sin puntaje, porque falta entrevistar.")
        a.button("Usar los nichos del estudio", key="ev_ejemplos", on_click=ev_ejemplos)
        b.file_uploader("¿Ya tienes una evaluación guardada?", type="json", key="ev_archivo", on_change=ev_cargar, max_upload_size=1)
        return

    tabla = st.container()
    ids = [n["id"] for n in lista]
    if st.session_state.get("ev_elegido") not in ids:
        st.session_state["ev_elegido"] = ids[0]
    a, x = st.columns([4, 1], vertical_alignment="bottom")
    elegido = a.selectbox("Nicho que estás evaluando", ids, key="ev_elegido", persist_state="session", format_func=lambda i: next(n["nombre"] for n in lista if n["id"] == i))
    x.button("Quitar nicho", key="ev_quitar", on_click=ev_quitar, args=(elegido,), width="stretch")
    n = next(n for n in lista if n["id"] == elegido)

    izq, der = st.columns(2, gap="large")
    with izq:
        v = nichos.evidencia(B, n)
        st.subheader("1. Lo que ya existe", anchor=False)
        st.markdown(f"**{v['robots']} robots** de {v['empresas']} empresas para {ENTORNO.loc[n['entorno'], 'nombre'].lower()}. "
                    f"De fabricantes de {codigos[n['pais']]}: **{v['locales']}**.\n\n**Lo que les falta**\n" + "\n".join(f"- {t}" for t in v["faltan"]))
        st.caption("Solo cuenta los robots de esta biblioteca. Poca oferta es una pista, no prueba que haya compradores.")
        st.button("Ver esos robots", key="ev_robots", on_click=ev_robots, args=(n["entorno"],))
        st.subheader("2. Nuestra capacidad", anchor=False)
        for k, pregunta in nichos.CAPACIDAD.items():
            clave = f"ev_{k}_{n['id']}"
            st.session_state.setdefault(clave, n[k])
            n[k] = st.radio(pregunta, range(3), index=None, key=clave, horizontal=True, format_func=lambda i: nichos.NIVEL[i])
    with der:
        st.subheader("3. Entrevistas", anchor=False)
        with st.form(f"ev_form_{n['id']}", clear_on_submit=True):
            quien = st.text_input("Empresa o cargo", max_chars=80, placeholder="Ej.: jefe de mantenimiento, sector energía")
            r = {k: st.radio(p, range(3), index=None, horizontal=True, format_func=lambda i, o=o: o[i], key=f"ev_{k}_nueva_{n['id']}") for k, (p, o) in nichos.RESPUESTAS.items()}
            nota = st.text_area("Qué dijo", max_chars=600, height=80, placeholder="Cómo lo hacen hoy, cuánto les cuesta, qué les falta")
            if st.form_submit_button("Guardar entrevista", type="primary"):
                if not quien.strip() or None in r.values():
                    st.warning("Falta la empresa o cargo, o alguna de las tres respuestas.")
                elif len(n["entrevistas"]) >= nichos.MAX_ENTREVISTAS:
                    st.warning(f"El máximo es {nichos.MAX_ENTREVISTAS} entrevistas por nicho.")
                else:
                    n["entrevistas"].append({"quien": quien.strip(), "nota": nota.strip(), **r})
        for i, h in enumerate(n["entrevistas"]):
            with st.container(border=True):
                a, x = st.columns([5, 1.3], vertical_alignment="center")
                a.text(h["quien"] + "\n" + " · ".join(f"{k.capitalize()}: {o[h[k]].lower()}" for k, (_, o) in nichos.RESPUESTAS.items()) + (f"\n{h['nota']}" if h["nota"] else ""))
                x.button("", icon=":material/delete:", help="Borrar entrevista", key=f"ev_borrar_{n['id']}_{i}", on_click=n["entrevistas"].pop, args=(i,), width="stretch")
        with st.expander("Qué preguntar"):
            st.markdown("- ¿Cómo hacen hoy ese trabajo y cada cuánto?\n- ¿Cuánto les cuesta?\n- ¿Qué se les ha pasado y qué consecuencias tuvo?\n"
                        "- ¿Ya usan robots o drones? ¿Qué les falta?\n- ¿Prestarían un sitio para una prueba? ¿Pagarían por un piloto?")

    with tabla:  # se dibuja al final para que ya cuente lo que se acaba de responder
        orden = nichos.ordenar(B, lista)
        st.dataframe(pd.DataFrame([{"Nicho": m["nombre"], "Puntaje": e["puntaje"], "Lectura": e["lectura"], "Entrevistas": len(m["entrevistas"]),
                                    "Sector": ENTORNO.loc[m["entorno"], "nombre"], "País": codigos[m["pais"]]} for m, e in orden]).astype({"Puntaje": "Int64"}), hide_index=True, key="ev_tabla",
                     column_config={"Puntaje": st.column_config.ProgressColumn(format="%d", min_value=0, max_value=100), "Lectura": st.column_config.TextColumn(width=385)})
        with st.expander("Cómo se calcula el puntaje"):
            st.markdown("| Criterio | Puntos | Cómo se mide |\n|---|---|---|\n" + "\n".join(f"| {c} | {p} | {t} |" for c, p, t in nichos.CRITERIOS))
            st.caption(f"Sin entrevistas no hay puntaje, y con menos de {nichos.MINIMO} es provisional. Los pesos son un criterio de WikiRobot para comparar ideas, no un pronóstico de ventas.")
    st.divider()
    a, b = st.columns(2)
    a.download_button("Guardar evaluación", nichos.a_json(lista), "evaluacion-nichos.json", "application/json", key="ev_guardar", icon=":material/save:", on_click="ignore", width="stretch")
    b.download_button("Informe en Word", nichos.nichos_docx(B, lista), "evaluacion-nichos.docx", WORD, key="ev_word", icon=":material/description:", on_click="ignore", width="stretch")
    st.caption("Tus respuestas solo viven en esta pestaña y se pierden al recargarla. Usa «Guardar evaluación» para continuar otro día. No escribas nombres ni teléfonos de personas.")
    with st.expander("Cargar una evaluación guardada"):
        st.file_uploader("Reemplaza la lista actual", type="json", key="ev_archivo", on_change=ev_cargar, max_upload_size=1)


def vista_estudio() -> None:
    n = 0
    if len(B.oportunidades) > 1:
        n = st.selectbox("Oportunidad", range(len(B.oportunidades)), key="op_elegida", persist_state="session", format_func=lambda i: B.oportunidades[i]["titulo"])
    o = B.oportunidades[n]

    def fuente(k: str) -> str:
        return f"[{o['fuentes'][k]['titulo']}]({o['fuentes'][k]['url']})".replace("$", "\\$")

    a, x = st.columns([3, 1.2], vertical_alignment="center")
    a.header(o["titulo"], anchor=False)
    x.download_button("Hoja de ruta en Word", _oportunidad(HUELLA, n), f"oportunidad-{o['id']}.docx", WORD, key="op_word", type="primary",
                      icon=":material/description:", on_click="ignore", width="stretch")
    st.success(o["respuesta"], icon="🎯")
    st.caption(o["aviso"])

    st.subheader("Dónde empezar", anchor=False)
    for i, d in enumerate(o["nichos"]):
        with st.expander(f"**{i + 1}. {d['nombre']}** · {d['lectura']}", expanded=i == 0):
            st.write(d["por_que"])
            st.markdown("\n".join(f"- {t} {fuente(k)}" for t, k in d["hechos"]) + f"\n\n**Qué lo frena:** {d['barrera']}")

    st.subheader("El robot base", anchor=False)
    cols = st.columns(len(o["bases"]))
    for col, d in zip(cols, o["bases"]):
        r = B.por_id[d["robot"]]
        with col.container(border=True, height="stretch"):
            st.html(f'{foto(r, 120)}<div class="wr-nombre">{E(r["nombre"])}</div><div class="wr-sub">{E(r["empresa_nombre"])}</div>'
                    f'<div style="margin-top:8px"><b>{E(d["papel"])}</b></div><div class="wr-sub">{E(d["nota"])}</div><div style="margin-top:8px"><b>{E(rango(d))}</b></div>')
            if d["fuentes"]:
                st.caption("Precio: " + " · ".join(fuente(k) for k in d["fuentes"]))
            st.button("Ver ficha", key=f"op_ver_{d['robot']}", on_click=abrir_robot, args=(d["robot"],), width="stretch")

    st.subheader("El módulo que montarías encima", anchor=False)
    filas = "".join(f'<tr><td>{E(d["pieza"])}</td><td style="font-weight:400">{E(d["para"])}</td><td>{E(dolares(d["precio"]))}</td><td>'
                    + (f'<a href="{E(o["fuentes"][d["fuente"]]["url"])}" target="_blank" rel="noopener">{E(o["fuentes"][d["fuente"]]["titulo"])}</a>' if d["fuente"] else "") + "</td></tr>"
                    for d in o["kit"])
    st.html(f'<table class="wr-tabla"><thead><tr><th>Pieza</th><th>Para qué</th><th>Precio publicado</th><th>Fuente</th></tr></thead><tbody>{filas}</tbody></table>')
    if c := costo(o, o["bases"][0]["robot"]):
        st.markdown(f"**Base recomendada más piezas con precio: {dolares(c[0])} a {dolares(c[1])}.** No incluye {', '.join(p[0].lower() + p[1:] for p in c[2])}; "
                    "tampoco envío, impuestos, la versión IP64, trabajo ni certificaciones.".replace("$", "\\$"))
    a, b = st.columns(2, gap="large")
    a.markdown("**Lo que desarrollarías tú**\n" + "\n".join(f"- {t}" for t in o["propio"]))
    b.markdown("**Software abierto para arrancar**\n" + "\n".join(f"- {t}: {fuente(k)}" for t, k in o["software"])
               + "\n" + "\n".join(f"- {p['nombre']}: [{p['resumen']}]({p['repo']})" for _, p in B.proyectos[B.proyectos["id"].isin(o["proyectos"])].iterrows()))

    st.subheader("Hoja de ruta", anchor=False)
    for col, p in zip(st.columns(len(o["pasos"])), o["pasos"]):
        with col.container(border=True, height="stretch"):
            st.markdown(f"**{p['nombre']}**\n\n{p['hacer']}\n\n**Seguir solo si:** {p['seguir_si'][0].lower() + p['seguir_si'][1:]}")
    a, b = st.columns(2, gap="large")
    a.markdown("**Con quién hablar**\n" + "\n".join(f"- [{d['nombre']}]({d['url']}): {d['papel']}. Según {fuente(d['fuente'])}" for d in o["actores"]))
    b.markdown("**Qué preguntarles**\n" + "\n".join(f"- {p}" for p in o["preguntas"]))
    with st.expander("Seguridad y normas"):
        st.markdown("\n".join(f"- {t} {' · '.join(fuente(k) for k in ks)}" for t, ks in o["normas"]))
        st.caption("Confirma los requisitos vigentes con cada autoridad antes de operar.")

    st.subheader("Vacíos por sector", anchor=False)
    st.caption("Robots de esta biblioteca, de todo el mundo. Poca oferta con IA es una pista, no una prueba de que haya compradores.")
    st.dataframe(vacios(B), hide_index=True, key="op_vacios", column_config={"% con IA": st.column_config.ProgressColumn(format="%.1f %%", min_value=0, max_value=100)})
    st.subheader("Quién ofrece robots en el país", anchor=False)
    codigos = dict(zip(B.paises["codigo"], B.paises["nombre"]))
    con_empresas = sorted({*B.empresas["pais"].dropna(), *B.directorio["pais"]}, key=codigos.get)
    pais = st.selectbox("País", con_empresas, index=con_empresas.index(o["pais"]), key="op_pais", persist_state="session", format_func=lambda c: pais_con_bandera(codigos[c]))
    st.dataframe(oferta_local(B, pais), hide_index=True, key="op_local", column_config={
        "Qué hace": st.column_config.TextColumn(width="large"), "Sitio web": st.column_config.LinkColumn(display_text=r"https?://(?:www\.)?([^/]+)")})


def vista_lab() -> None:
    st.write("Proyectos abiertos para construir robots que perciben, conversan o deciden, según la placa que tengas.")
    PL = B.placas.set_index("id", drop=False)
    placa = st.pills("¿Qué placa tienes?", list(PL.index), key="lab_placa", persist_state="session", format_func=lambda i: PL.loc[i, "nombre"])
    if placa:
        p = PL.loc[placa]
        with st.container(border=True):
            a, b = st.columns([3, 2], gap="large")
            a.markdown(f"**{p['nombre']}** · {p['familia']}\n\n{p['resumen']}\n\n**Ideal para:** {p['ideal']}")
            a.caption(f"[Página oficial]({p['url']})" + (f" · {p['fuente_nota']}" if p["fuente_nota"] else ""))
            b.markdown("\n".join(f"- **{s['clave']}:** {s['valor']}" for _, s in B.placa_specs[B.placa_specs["placa"] == placa].iterrows()))
            if placa == "jetson-thor":
                st.info("Todavía hay muy pocos robots abiertos construidos con Thor. El único diseño de la lista aún no se ha construido.", icon="ℹ️")
    else:
        with st.expander("¿Qué placa elegir?"):
            st.dataframe(pd.DataFrame({"Placa": B.placas["nombre"], "Tipo": B.placas["familia"], "Ideal para": B.placas["ideal"]}), hide_index=True)
    a, b, c = st.columns(3, vertical_alignment="bottom")
    texto = a.text_input("Buscar proyecto", key="lab_texto", persist_state="session", placeholder="brazo, voz, ROS…")
    niveles = b.multiselect("Nivel agéntico", list(NIVELES), key="lab_nivel", persist_state="session", format_func=lambda n: " ".join(NIVELES[n]), placeholder="Todos")
    comercial = c.toggle("Sin prohibición comercial", key="lab_comercial", persist_state="session")
    d = B.filtrar_proyectos(texto, [placa] if placa else None, niveles, solo_comercial=comercial)
    st.markdown(f"**{len(d)} {'proyecto' if len(d) == 1 else 'proyectos'}**")
    for clase, titulo in (("robot", "Robots completos"), ("brazo", "Brazos"), ("software", "Cerebros y software")):
        g = d[d["clase"] == clase]
        if g.empty:
            continue
        st.subheader(titulo, anchor=False)
        for _, p in g.iterrows():
            aviso = {"archivado": " · 🗄️ Archivado", "en diseño": " · 📐 En diseño, sin construir"}.get(p["estado"], "")
            with st.expander(f"**{p['nombre']}** · {p['nivel_icono']} {p['nivel_txt']} · {p['placas_txt']}{aviso}"):
                st.write(p["resumen"])
                papeles = B.proyecto_placas[B.proyecto_placas["proyecto"] == p["id"]]
                lineas = [f"**Nivel agéntico:** {p['agentico_evidencia']}",
                          "**Placas:** " + "; ".join(f"{x['nombre']} ({x['papel']})" for _, x in papeles.iterrows()),
                          f"**Licencia del software:** {p['licencia_software'] or 'no detectada, revisa el repositorio'}",
                          f"**Licencia del hardware:** {p['licencia_hardware'] or 'no indicada por separado'}"]
                if p["costo"]:
                    lineas.append(f"**Costo:** {p['costo']}")
                lineas.append(f"**Actividad:** ⭐ {p['estrellas']:,} · último cambio {p['ultimo_push']}".replace(",", " "))
                st.markdown("\n".join(f"- {x}" for x in lineas))
                if p["uso_comercial"]:
                    (st.warning if p["prohibe_comercial"] else st.info)(f"Uso comercial: {p['uso_comercial']}.")
                with st.container(horizontal=True):
                    st.link_button("Repositorio", p["repo"], type="primary")
                    if p["materiales"]:
                        st.link_button("Lista de materiales", p["materiales"])
                    if p["guia"]:
                        st.link_button("Guía de armado", p["guia"])
                videos = B.videos[B.videos["proyecto"] == p["id"]]
                if len(videos):
                    seccion_videos(videos, p["id"])


def vista_datos() -> None:
    r = B.robots
    for col, (n, t) in zip(st.columns(4), ((len(r), "robots"), (len(B.specs), "datos con fuente"), (int((r["en_terreno"] > 0).sum()), "robots con video en terreno real"),
                                           (int((r["agentico"] >= 2).sum()), "conversan o deciden con IA"))):
        col.metric(t, n)
    a, b = st.columns(2, gap="large")
    a.markdown("**Robots por entorno**")
    a.altair_chart(barras(r["entornos"].explode().map(ENTORNO["nombre"]).value_counts(), "Entorno"), width="stretch")
    b.markdown("**Robots por sector**")
    b.altair_chart(barras(r["sector"].value_counts(), "Sector"), width="stretch")
    a.markdown("**Robots por país de la empresa**")
    a.altair_chart(barras(r["pais_nombre"].value_counts(), "País"), width="stretch")
    b.markdown("**Nivel agéntico**")
    b.altair_chart(barras(r["nivel_txt"].value_counts(), "Nivel"), width="stretch")
    st.markdown("**Qué tanto publica cada fabricante**")
    st.caption("Promedio de nueve datos esenciales publicados: altura, peso, velocidad, carga, autonomía, tiempo de carga, protección IP, sensores y precio. "
               "Mide la información disponible, no la calidad del robot.")
    st.altair_chart(barras(r.groupby("empresa_nombre")["cobertura"].mean().sort_values(ascending=False), "Empresa", "Cobertura", ".0%", 1), width="stretch")


def vista_notebook() -> None:
    st.write("Lleva la biblioteca a NotebookLM para hacerle preguntas, crear resúmenes o generar un audio. Cada dato viaja con su fuente.")
    if CFG.notebooklm_url.startswith("https://"):
        st.link_button("Preguntar en el cuaderno de WikiRobot", CFG.notebooklm_url, type="primary")
        st.caption("Necesitas una cuenta de Google.")
    contenido, archivos = _paquete(HUELLA)
    st.markdown(f"1. Descarga el paquete y descomprímelo: son {len(archivos)} archivos y el plan gratuito admite {MAX_FUENTES} fuentes por cuaderno.\n"
                "2. Abre NotebookLM y crea un cuaderno.\n3. En «Agregar fuentes», sube los archivos `.md`.")
    with st.container(horizontal=True):
        st.download_button(f"Descargar paquete completo ({len(contenido) / 1024:.0f} KB)", contenido, "wikirobot-notebooklm.zip", "application/zip", type="primary")
        st.link_button("Abrir NotebookLM", "https://notebooklm.google.com/")
    ids = [i for i in FILTRO.robots["id"]]
    if len(ids) < len(B.robots):
        st.download_button(f"Descargar solo los {len(ids)} robots filtrados", robots_md(B, ids), "robots-filtrados.md", "text/markdown", disabled=not ids)
    st.caption(f"Datos del {B.meta['construida'][:10]}. NotebookLM no se actualiza solo: si la biblioteca cambia, vuelve a subir los archivos.")
    with st.expander("Archivos del paquete"):
        st.dataframe(pd.DataFrame({"Archivo": archivos.keys(), "KB": [round(t / 1024, 1) for t in archivos.values()]}), hide_index=True)


# ───────────────────────────── buscar novedades ─────────────────────────────
@st.cache_resource
def _turno() -> threading.Lock:
    return threading.Lock()


def _es_local() -> bool:
    return re.match(r"https?://(localhost|127\.0\.0\.1)([:/]|$)", st.context.url or "http://localhost") is not None


def boton_novedades() -> None:
    """Relee las páginas de los fabricantes. Publicada, exige CLAVE_ACTUALIZAR: si no, cualquiera gastaría la clave de Groq."""
    if not CFG.groq_api_key or not (_es_local() or CFG.clave_actualizar):
        return
    with st.popover("Actualizar", icon=":material/sync:", width="stretch"):
        st.write("Revisa ahora las páginas de los fabricantes y trae los datos que hayan cambiado. Puede tardar un par de minutos.")
        st.caption(f"Última revisión desde aquí: {ultima_revision() or 'ninguna'}")
        permitido = _es_local() or st.text_input("Contraseña", type="password", key="clave_novedades") == CFG.clave_actualizar
        if st.button("Buscar novedades", type="primary", width="stretch", key="buscar_novedades", disabled=not permitido):
            turno = _turno()
            if not turno.acquire(blocking=False):
                st.warning("Ya hay una revisión en curso.")
                return
            try:
                with st.spinner("Leyendo las páginas de los fabricantes…"):
                    st.session_state["novedades"] = actualizar(CFG)
                anotar_revision()
            except Exception as error:  # noqa: BLE001 - el detalle va al registro, no a la pantalla
                print("Actualización fallida:", type(error).__name__, error)
                st.error("No se pudo completar la revisión. Los datos no cambiaron.")
                return
            finally:
                turno.release()
            st.rerun()
    if inf := st.session_state.get("novedades"):
        if inf.hay_movimiento:
            st.success(f"{len(inf.aceptados)} datos actualizados. {len(inf.cambiaron)} páginas y {len(inf.proyectos)} proyectos con cambios.")
        else:
            st.info(f"No hay movimiento: se revisaron {inf.revisadas} páginas y nada cambió.")
        with st.expander("Ver detalle"):
            st.markdown(inf.markdown())


# ───────────────────────────── guía con IA ─────────────────────────────
def _nueva_charla() -> None:
    st.session_state["charla"] = [{"role": "assistant", "content": SALUDO}]


def _olvidar_clave() -> None:
    st.session_state.pop("clave_groq", None)
    _nueva_charla()


def _sin_imagenes(md: str) -> str:
    """Una respuesta no debe cargar imágenes externas: podrían filtrar lo que escribió la persona."""
    return re.sub(r"!\[([^\]]*)\]\([^)]*\)", r"\1", md)


@st.fragment
def guia() -> None:
    clave = st.session_state.get("clave_groq")
    if not clave:
        st.markdown("**Guía con IA**  \nTe hace unas preguntas y busca en la biblioteca el robot o proyecto que encaja.")
        with st.form("form_clave", border=False):
            nueva = st.text_input("Tu clave gratuita de Groq", type="password", placeholder="gsk_…")
            if st.form_submit_button("Empezar", type="primary", width="stretch"):
                bien, mensaje = validar_clave(nueva.strip(), CFG.groq_modelo_guia)
                if bien:
                    st.session_state["clave_groq"] = nueva.strip()
                    _nueva_charla()
                    st.rerun(scope="fragment")
                st.error(mensaje)
        st.caption("Se crea en [console.groq.com/keys](https://console.groq.com/keys). Solo se usa en esta sesión: no se guarda y se borra al cerrar la página.")
        return
    charla = st.session_state.setdefault("charla", [{"role": "assistant", "content": SALUDO}])
    pregunta = None
    with st.container(height=380, border=False):
        for i, m in enumerate(charla):
            cuerpo, opciones = separar_opciones(m["content"]) if m["role"] == "assistant" else (m["content"], [])
            with st.chat_message(m["role"], avatar="🤖" if m["role"] == "assistant" else "🙂"):
                st.markdown(_sin_imagenes(cuerpo))
                if opciones and i == len(charla) - 1:
                    for n, o in enumerate(opciones):
                        if st.button(o, key=f"op_{i}_{n}"):
                            pregunta = o
        espacio = st.container()
    pregunta = st.chat_input("Escribe tu respuesta…", key="entrada_guia") or pregunta
    a, b = st.columns(2)
    a.button("Empezar de nuevo", on_click=_nueva_charla, width="stretch", key="nueva_charla")
    b.button("Olvidar mi clave", on_click=_olvidar_clave, width="stretch", key="olvidar_clave")
    if pregunta:
        charla.append({"role": "user", "content": pregunta})
        with espacio:
            st.chat_message("user", avatar="🙂").markdown(pregunta)
            estado = st.empty()
            estado.caption("Buscando en la biblioteca…")
            try:
                charla.append({"role": "assistant", "content": responder(clave, CFG.groq_modelo_guia, charla, B, estado.caption)})
            except ClaveInvalida as error:
                st.session_state.pop("clave_groq", None)
                charla.append({"role": "assistant", "content": str(error)})
            except ErrorChat as error:
                charla.append({"role": "assistant", "content": str(error)})
        st.rerun(scope="fragment")


# ───────────────────────────── página ─────────────────────────────
st.html(CSS)
st.html(f'<div class="wr-cab"><div><b>Wiki<i>Robot</i></b><span class="wr-version">Versión {__version__}</span><p>Encuentra, compara y mira trabajar robots de todo el mundo.</p></div><div class="wr-cifras">'
        + "".join(f"<span><strong>{n}</strong>{t}</span>" for n, t in ((len(B.robots), "robots"), (len(B.empresas) + len(B.directorio), "empresas"),
                                                                       (len({*B.empresas["pais"].dropna(), *B.directorio["pais"]}), "países"), (len(B.proyectos), "proyectos open source"))) + "</div></div>")

with st.sidebar:
    boton_novedades()
    st.session_state.setdefault("f_destacadas", True)
    st.markdown("### Filtros")
    f_texto = st.text_input("Buscar", key="f_texto", placeholder="nombre, empresa o uso")
    f_destacadas = st.toggle("Solo empresas destacadas", key="f_destacadas", help="Las mejor calificadas del ranking de Empresas. No se aplica si buscas por texto, empresa o país: ahí ves todo.")
    f_sector = st.multiselect("Sector", [s for s in SECTORES if s in set(B.robots["sector"])], key="f_sector", placeholder="Todos", format_func=lambda s: f"{SECTORES[s][0]} {s}")
    f_medio = st.multiselect("Terreno", list(MEDIOS), key="f_medio", placeholder="Todos", format_func=lambda m: " ".join(MEDIOS[m]),
                             help="Por dónde se mueve. «Mar» y «Ríos y lagos» van aparte porque la sal corroe: solo aparecen si el fabricante lo respalda. "
                                  "«Fijo» son brazos, cámaras y equipos que no se desplazan solos.")
    f_entorno = st.multiselect("Entorno", list(ENTORNO.index), key="f_entorno", placeholder="Todos", format_func=lambda i: f"{ENTORNO.loc[i, 'icono']} {ENTORNO.loc[i, 'nombre']}")
    f_nivel = st.multiselect("Nivel agéntico", list(NIVELES), key="f_nivel", placeholder="Todos", format_func=lambda n: " ".join(NIVELES[n]),
                             help="Qué tanto decide el robot por sí mismo. Se asigna solo con lo que declara el fabricante, y cada ficha muestra la evidencia.")
    f_terreno = st.toggle("Con video en terreno real", key="f_terreno")
    f_programa = st.toggle("Se puede programar", key="f_programa")
    f_empresa = st.multiselect("Empresa", list(EMPRESA.index), key="f_empresa", placeholder="Todas", format_func=lambda i: EMPRESA.loc[i, "nombre"])
    f_pais = st.multiselect("País", sorted({*B.robots["pais_nombre"], *B.directorio["pais_nombre"]}), key="f_pais", placeholder="Todos", format_func=pais_con_bandera)
    f_carga = st.number_input("Carga mínima (kg)", 0, 10000, key="f_carga", step=5, help="Usa la carga máxima publicada; en brazos y humanoides, la carga por brazo.")
    f_autonomia = st.number_input("Autonomía mínima (horas)", 0, 48, key="f_autonomia")
    st.button("Quitar filtros", on_click=limpiar_filtros, width="stretch", key="quitar_lateral")
    st.caption("Se aplican en Explorar y en Por entorno.")
COMPLETO = B.filtrar(f_texto, f_entorno, None, f_empresa, f_pais, f_nivel, 0, f_carga, f_autonomia, f_terreno, sectores=f_sector, solo_programables=f_programa, terrenos=f_medio)
FILTRO = COMPLETO
# «Solo destacadas» acorta la lista al explorar. Si la persona busca algo concreto (texto, empresa o país) lo ve todo.
if f_destacadas and not (f_empresa or f_pais or f_texto.strip()) and (COMPLETO.robots["estrellas"] >= DESTACADA).any():
    FILTRO = type(COMPLETO)(*(x[x["estrellas"] >= DESTACADA].reset_index(drop=True) for x in (COMPLETO.robots, COMPLETO.sin_dato)))
RESTO = len(COMPLETO.robots) - len(FILTRO.robots)
# Empresas sin ficha que también responden a la búsqueda; los demás filtros son de robots y no aplican a una empresa.
OTRAS = (B.filtrar_directorio(f_texto, f_pais, f_sector) if (f_texto.strip() or f_pais)
         and not (f_medio or f_entorno or f_nivel or f_empresa or f_carga or f_autonomia or f_terreno or f_programa) else B.directorio.iloc[:0])

n_cmp = len(st.session_state.get("comparar", []))
st.session_state["comparar"] = list(st.session_state.get("comparar", []))  # se conserva aunque el selector no esté en pantalla
if "vista" not in st.session_state:
    pedida = st.query_params.get("vista")
    st.session_state["vista"] = pedida if pedida in VISTAS else "explorar"
vista = st.segmented_control("Sección", list(VISTAS), key="vista", required=True, label_visibility="collapsed", on_change=cambiar_vista,
                             format_func=lambda v: VISTAS[v] + (f" ({n_cmp})" if v == "comparar" and n_cmp else ""))

robot = st.query_params.get("robot")
if robot in B.por_id:
    mostrar_ficha(robot)
else:
    if robot:
        st.warning("Ese robot no está en la biblioteca. Búscalo aquí por nombre o empresa.")
    if vista == "explorar":
        vista_explorar(FILTRO)
    elif vista == "entornos":
        vista_entornos(FILTRO)
    else:
        {"comparar": vista_comparar, "paises": vista_paises, "empresas": vista_empresas, "oportunidades": vista_oportunidades, "lab": vista_lab, "datos": vista_datos,
         "notebook": vista_notebook}[vista]()

with st.container(key="guia"):
    with st.popover("💬 ¿Te ayudo a elegir?"):
        with st.container(key="ventana_guia"):
            guia()
st.divider()
st.caption("Los datos vienen de páginas y documentos públicos de cada fabricante, con su fecha de consulta. Confirma siempre con el fabricante antes de comprar. "
           "Las marcas, imágenes y videos pertenecen a sus dueños.")
st.html(f'<div class="wr-marca">Desarrollado por {AUTOR}</div>')
