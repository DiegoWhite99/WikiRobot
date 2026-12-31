"""Claves de la ficha técnica y normalización de unidades.

El valor original nunca se toca: aquí solo se calcula min/max en la unidad de comparación para poder
filtrar y ordenar. Si un texto no se entiende con seguridad se devuelve (None, None) y la ficha muestra
el texto original.
"""
from __future__ import annotations

import re

GRUPOS = ["Físicas", "Movilidad", "Carga y alcance", "Energía", "Sensores y navegación", "Cómputo y software",
          "Interacción", "Trabajo", "Comercial"]

# clave: (grupo, etiqueta, unidad de comparación o None si es texto)
CLAVES: dict[str, tuple[str, str, str | None]] = {
    "dimensiones": ("Físicas", "Dimensiones", None),
    "dimensiones_plegado": ("Físicas", "Dimensiones plegado o tumbado", None),
    "altura": ("Físicas", "Altura", "mm"),
    "peso": ("Físicas", "Peso", "kg"),
    "material": ("Físicas", "Material", None),
    "proteccion": ("Físicas", "Protección (IP)", None),
    "temperatura": ("Físicas", "Temperatura de trabajo", None),
    "velocidad": ("Movilidad", "Velocidad", "m/s"),
    "distancia": ("Movilidad", "Distancia por carga", "km"),
    "pendiente": ("Movilidad", "Pendiente superable", "°"),
    "escalon": ("Movilidad", "Obstáculo o escalón superable", "mm"),
    "salto": ("Movilidad", "Salto", "mm"),
    "paso_minimo": ("Movilidad", "Paso mínimo", "mm"),
    "precision": ("Movilidad", "Precisión de posición", "mm"),
    "gdl": ("Movilidad", "Grados de libertad", "gdl"),
    "par_maximo": ("Movilidad", "Par máximo de articulación", "N·m"),
    "locomocion": ("Movilidad", "Locomoción", None),
    "carga": ("Carga y alcance", "Carga máxima", "kg"),
    "carga_brazo": ("Carga y alcance", "Carga por brazo", "kg"),
    "carga_bandeja": ("Carga y alcance", "Carga por bandeja", "kg"),
    "arrastre": ("Carga y alcance", "Arrastre", "kg"),
    "alcance": ("Carga y alcance", "Alcance del brazo", "mm"),
    "volumen": ("Carga y alcance", "Volumen de carga", "L"),
    "autonomia": ("Energía", "Autonomía", "h"),
    "bateria": ("Energía", "Batería", None),
    "tiempo_carga": ("Energía", "Tiempo de carga", "h"),
    "alimentacion": ("Energía", "Alimentación", None),
    "sensores": ("Sensores y navegación", "Sensores", None),
    "navegacion": ("Sensores y navegación", "Navegación", None),
    "computo": ("Cómputo y software", "Cómputo", None),
    "tops": ("Cómputo y software", "Potencia de IA", "TOPS"),
    "sdk": ("Cómputo y software", "Desarrollo (SDK)", None),
    "conectividad": ("Cómputo y software", "Conectividad", None),
    "pantalla": ("Interacción", "Pantalla", None),
    "audio": ("Interacción", "Audio y voz", None),
    "idiomas": ("Interacción", "Idiomas", None),
    "manos": ("Trabajo", "Manos o pinza", None),
    "rendimiento": ("Trabajo", "Rendimiento de limpieza", "m²/h"),
    "ancho_trabajo": ("Trabajo", "Ancho de trabajo", "mm"),
    "depositos": ("Trabajo", "Depósitos", None),
    "caudal": ("Trabajo", "Caudal", "L/min"),
    "ruido": ("Trabajo", "Ruido", "dB"),
    "velocidad_camara": ("Trabajo", "Velocidad de cámara", "m/s"),
    "repetibilidad": ("Trabajo", "Repetibilidad", "mm"),
    "accesorios": ("Trabajo", "Módulos y accesorios", None),
    "precio": ("Comercial", "Precio publicado", None),
    "garantia": ("Comercial", "Garantía", None),
}

# unidad escrita -> (unidad de comparación, factor)
_UNIDADES = {
    "mm": ("mm", 1), "cm": ("mm", 10), "m": ("mm", 1000), "in": ("mm", 25.4), "ft": ("mm", 304.8), "feet": ("mm", 304.8),
    "kg": ("kg", 1), "kilos": ("kg", 1), "g": ("kg", .001), "t": ("kg", 1000),
    "lb": ("kg", .45359237), "lbs": ("kg", .45359237),
    "m/s": ("m/s", 1), "km/h": ("m/s", 1 / 3.6), "mph": ("m/s", .44704),
    "h": ("h", 1), "hr": ("h", 1), "hrs": ("h", 1), "hours": ("h", 1), "hour": ("h", 1),
    "min": ("h", 1 / 60), "mins": ("h", 1 / 60), "minutes": ("h", 1 / 60),
    "km": ("km", 1), "°": ("°", 1), "º": ("°", 1), "l": ("L", 1),
    "l/min": ("L/min", 1), "m²/h": ("m²/h", 1), "㎡/h": ("m²/h", 1), "m2/h": ("m²/h", 1),
    "n·m": ("N·m", 1), "nm": ("N·m", 1), "n.m": ("N·m", 1), "n•m": ("N·m", 1),
    "tops": ("TOPS", 1), "db(a)": ("dB", 1), "db": ("dB", 1),
    "dof": ("gdl", 1), "gdl": ("gdl", 1), "degrees of freedom": ("gdl", 1), "dba": ("dB", 1),
    "kilograms": ("kg", 1), "pounds": ("kg", .45359237), '"': ("mm", 25.4), "meters": ("mm", 1000),
    "mm/s": ("m/s", .001), "mm/sec": ("m/s", .001), "cm/s": ("m/s", .01), "m/sec": ("m/s", 1), "m/秒": ("m/s", 1),
    "m/min": ("m/s", 1 / 60), "meters per second": ("m/s", 1), "ft/s": ("m/s", .3048), "miles per hour": ("m/s", .44704),
    "knots": ("m/s", .514444), "miles": ("km", 1.609344), "分": ("h", 1 / 60), "時間": ("h", 1), "days": ("h", 24),
    "度": ("°", 1), "degree": ("°", 1), "degrees": ("°", 1), "litre": ("L", 1),
    "m2/hr": ("m²/h", 1), "m2 /hr": ("m²/h", 1), "sq ft/hr": ("m²/h", .09290304),
}
_IMPERIALES = {"in", '"', "ft", "feet", "lb", "lbs", "pounds", "mph", "miles per hour", "ft/s", "miles", "sq ft/hr"}
_ANCHOS = {c: c - 0xFEE0 for c in range(0xFF01, 0xFF5F)}  # «６０ｋｇ» = «60kg»
_ALT = "|".join(sorted((re.escape(u) for u in _UNIDADES), key=len, reverse=True))
_NUM = r"\d+(?:[.,]\d+)*"
_RE_VALOR = re.compile(
    rf"(?P<a>{_NUM})\s*(?:(?:{_ALT})?\s*(?P<sep>±|~|-|–|—|to|a|hasta)\s*(?P<b>{_NUM}))?(?P<mas>\+)?[\s-]*(?P<u>{_ALT})(?![\w/²])",
    re.I)


_RE_PIES = re.compile(r"(\d+)\s*(?:foot|ft|'|’)\s*(\d+(?:\.\d+)?)\s*(?:inches|in|\"|”|″)")  # 5’6”, 5'9", 10 ft 2 in


def numero(texto: str) -> float | None:
    """«2,5» = 2.5 · «1.100» = 1100 · «1,980» = 1980 · «0.045» = 0.045."""
    texto = texto.strip()
    if re.fullmatch(r"[1-9]\d{0,2}(?:[.,]\d{3})+", texto):
        return float(re.sub(r"[.,]", "", texto))
    if "," in texto and "." in texto:
        decimal = max(texto.rfind(","), texto.rfind("."))
        texto = re.sub(r"[.,]", "", texto[:decimal]) + "." + texto[decimal + 1:]
    try:
        return float(texto.replace(",", "."))
    except ValueError:
        return None


def normalizar(clave: str, valor: str) -> tuple[float | None, float | None]:
    """(mínimo, máximo) del primer dato con una unidad compatible con la clave."""
    unidad = CLAVES[clave][2]
    if unidad is None:
        return None, None
    valor = valor.translate(_ANCHOS)
    if unidad == "gdl" and re.fullmatch(r"\d+", valor.strip()):
        return float(valor), float(valor)
    if unidad == "mm" and (m := _RE_PIES.search(valor)):
        mm = round((int(m[1]) * 12 + float(m[2])) * 25.4, 4)
        return mm, mm
    # Si el fabricante da ambas («220 lb (100 kg)»), vale su cifra métrica y no una conversión de la imperial.
    for m in sorted(_RE_VALOR.finditer(valor), key=lambda m: m["u"].lower() in _IMPERIALES):
        destino, factor = _UNIDADES[m["u"].lower()]
        if unidad == "km" and m["u"].lower() in ("m", "meters"):
            destino, factor = "km", .001
        if destino != unidad:
            continue
        if unidad == "gdl" and re.match(r"\s*per (leg|arm|hand)", valor[m.end():], re.I):  # no es el total del robot
            return None, None
        a, b = numero(m["a"]), numero(m["b"]) if m["b"] else None
        if a is None or (m["b"] and b is None):
            return None, None
        antes = valor[:m.start()].rstrip()
        if re.search(r"\d\s*\+$", antes):  # «12+4dof» es una suma: se deja el texto original
            return None, None
        if b is None:
            minimo = maximo = a
            if re.search(r"(≤|<|＜|up to|hasta|máx\.?|max\.?|jusqu’à)$", antes, re.I):
                minimo = None
            elif re.search(r"(≥|>|＞|más de|at least)$", antes, re.I):
                maximo = None
            if m["mas"]:  # «180+ min»
                maximo = None
        elif m["sep"] == "±":
            minimo, maximo = a - b, a + b
        else:
            minimo, maximo = min(a, b), max(a, b)
        return (None if minimo is None else round(minimo * factor, 4),
                None if maximo is None else round(maximo * factor, 4))
    return None, None


def mostrar_numero(n: float | None) -> str:
    if n is None:
        return "—"
    return f"{n:,.2f}".rstrip("0").rstrip(".").replace(",", " ").replace(".", ",")
