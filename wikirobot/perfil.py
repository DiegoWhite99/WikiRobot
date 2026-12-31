"""Lo que se deduce de la ficha: sector, si se programa, tecnologías y calificación de cada empresa. Nada se escribe a mano."""
from __future__ import annotations

import re

SECTORES = {
    "Humanoides y cuadrúpedos": ("🧍", {"Humanoide", "Cuadrúpedo"}, {"Humanoide"}),
    "Industria y logística": ("🏭", {"Brazo", "Manipulador móvil", "Móvil autónomo (AMR)", "Almacén automatizado"},
                              {"Industrial", "Móvil y logística", "Maquinaria"}),
    "Servicio y comercio": ("🛎️", {"Servicio y recepción", "Reparto", "Reparto exterior", "Limpieza", "Compañía y hogar", "Cámara robótica"},
                            {"Servicio", "Limpieza"}),
    "Salud": ("🩺", {"Médico o quirúrgico", "Exoesqueleto", "Desinfección"}, {"Médico", "Exoesqueleto"}),
    "Agro y construcción": ("🌱", {"Tractor o vehículo agrícola", "Construcción"}, {"Agrícola", "Construcción"}),
    "Seguridad y defensa": ("🛡️", {"Vigilancia", "Terrestre táctico"}, {"Defensa y seguridad"}),
    "Drones y submarinos": ("🚁", {"Dron", "Submarino o acuático"}, {"Dron", "Submarino"}),
    "Componentes y software": ("🧩", set(), {"Componentes", "Software"}),
    "Proveedores y educación": ("🤝", set(), {"Distribuidor o integrador", "Educación", "Otro"}),
}
SECTOR_DE_TIPO = {t: s for s, (_, tipos, _) in SECTORES.items() for t in tipos}
SECTOR_DE_CATEGORIA = {c: s for s, (_, _, categorias) in SECTORES.items() for c in categorias}

# Por dónde se mueve. Tierra, aire y fijo salen del tipo de robot; mar y agua dulce, solo de lo que dice el fabricante (data/aguas.json).
MEDIOS = {"tierra": ("🛞", "Tierra"), "aire": ("🪽", "Aire"), "mar": ("🌊", "Mar"), "dulce": ("🏞️", "Ríos y lagos"), "fijo": ("📍", "Fijo")}
_FIJOS = {"Brazo", "Cámara robótica", "Médico o quirúrgico"}
_MEDIOS_PROPIOS = {"robotican-rooster": ["tierra", "aire"], "lely-astronaut-a5-next": ["fijo"], "delaval-vms-v300": ["fijo"]}


def medios(robot, aguas: dict) -> list[str]:
    if robot["id"] in _MEDIOS_PROPIOS:
        return _MEDIOS_PROPIOS[robot["id"]]
    if robot["tipo"] == "Submarino o acuático":
        return [m for m in ("mar", "dulce") if m in aguas]
    return ["aire"] if robot["tipo"] == "Dron" else ["fijo"] if robot["tipo"] in _FIJOS else ["tierra"]


_TECNOLOGIAS = [(n, re.compile(p, re.I)) for n, p in (
    ("LiDAR o escáner láser", r"\bli-?dar|láser 2d|laser (scanner|radar)"), ("Visión 3D", r"3d (vision|camera|sensor)|cámaras? 3d|depth[- ](camera|sensor|vision|sensing)|c[aá]maras? de profundidad|stereo (camera|vision)|estéreo|rgb-?d|realsense"),
    ("Cámaras", r"c[aá]mera|cámara|\brgb\b"), ("SLAM", r"\bv?slam\b"), ("GPS o RTK", r"(?<!no )\bg(ps|nss)\b|\brtk\b|beidou"), ("Radar", r"(?<!laser )\bradar"),
    ("Sonar o ultrasonido", r"sonar|ultras[oó]n|ultrasonic"), ("Cámara térmica", r"(?<!no )thermal (imag|camera|sensor|vision)|c[aá]maras? t[eé]rmica|infrared camera"),
    ("Sensores de fuerza", r"(?<!additional )\b(force|torque)([-/ ](and )?torque)? ?(sens|control|feedback)|sensor(es)? de (fuerza|par)|tactile sens|sensor(es)? t[aá]ctil"),
    ("IA generativa o VLA", r"\bvla\b|\bllm\b|\bvlm\b|\b(chat)?gpt\b|\bgemini\b|large language|modelo de lenguaje|modelos? fundacional|foundation model|generative ai|ia generativa"),
    ("Inteligencia artificial", r"\bia\b|(?<![.\w])ai\b|inteligencia artificial|artificial intelligence|machine learning|deep learning|aprendizaje autom|neural network"),
    ("NVIDIA Jetson", r"jetson|\borin\b|\bthor\b(?=.*nvidia)|xavier"), ("ROS", r"\bros ?[12]?\b"), ("4G o 5G", r"(?<![\d.])\b[45]g\b|\blte\b"),
    ("Wi-Fi", r"wi-?fi|wlan"), ("Bluetooth", r"bluetooth|\bbt ?\d"), ("Control por voz", r"\bvoz\b|voice[- ](control|interact|command|recogn|assist|dialog)|speech|speak to"))]
_CLAVES_TEC = ("sensores", "navegacion", "computo", "sdk", "conectividad", "audio", "accesorios", "tops")


def tecnologias(robot, specs, de_la_pagina=()) -> list[str]:
    """Las que nombran los datos del robot, más las halladas en su página oficial (data/tecnologias.json)."""
    texto = " | ".join([str(robot["resumen"] or ""), str(robot["agentico_evidencia"] or "")]
                       + [f"{s['valor']} {s['condicion'] or ''}" for _, s in specs[specs["clave"].isin(_CLAVES_TEC)].iterrows()])
    hay = [n for n, p in _TECNOLOGIAS if n in de_la_pagina or p.search(texto)]
    return [n for n in hay if not (n == "Inteligencia artificial" and "IA generativa o VLA" in hay)]


def programable(robot, specs) -> tuple[str, str]:
    """(«Sí» | «Limitado» | «No» | «No publicado», explicación)."""
    d = specs[specs["clave"] == "sdk"]
    if len(d):
        texto = " · ".join(dict.fromkeys(f"{s['valor']}" + (f" ({s['condicion']})" if s["condicion"] else "") for _, s in d.iterrows()))
        if re.search(r"no disponible|not (supported|available)", texto, re.I):
            return "No", f"El fabricante indica: {texto}."
        if "integrarlo con otros sistemas" in texto:
            return "Limitado", f"{texto}. No consta que se pueda cambiar su comportamiento."
        return "Sí", f"{texto}."
    if robot["tipo"] == "Brazo" and (specs["clave"] == "gdl").any():
        return "Sí", "Los brazos industriales se programan con el controlador del fabricante. La página consultada no detalla lenguajes ni SDK."
    return "No publicado", "Las fuentes consultadas no dicen si admite programación. Pregúntalo al fabricante."


# ───────── calificación ─────────
CRITERIOS = (  # nombre, estrellas que aporta, cómo se mide
    ("Reconocimiento", 2.0, "En cuántos idiomas tiene artículo en Wikipedia; el máximo se alcanza con 15."),
    ("Uso real", 1.0, "Videos de sus robots trabajando en un lugar real identificado; el máximo se alcanza con 3."),
    ("Autonomía", .5, "Nivel agéntico de su robot más avanzado."),
    ("Ficha abierta", .75, "Qué tanto publica de los datos esenciales de sus robots."),
    ("Programable", .75, "Ofrece SDK, ROS, API u otra forma de programar sus robots."),
)


def puntos(idiomas: int, en_terreno: int, nivel: int, cobertura: float, programa: bool) -> list[float]:
    """Fracción de 0 a 1 en cada criterio, en el orden de CRITERIOS."""
    return [min(idiomas / 15, 1) ** .5, min(en_terreno / 3, 1), nivel / 3, min(cobertura / .7, 1), float(programa)]


def estrellas(fracciones: list[float]) -> float:
    """De 0 a 5, en medias estrellas."""
    return round(sum(f * peso for f, (_, peso, _) in zip(fracciones, CRITERIOS)) * 2) / 2


DESTACADA = 2.5  # desde cuántas estrellas una empresa se muestra primero


def dibujar(n: float | None) -> str:
    if n is None:
        return "Sin calificar"
    return "★" * int(n) + ("½" if n % 1 else "") + "☆" * (5 - int(n) - (1 if n % 1 else 0))
