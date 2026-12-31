"""Evaluador de nichos: junta la oferta de la biblioteca con las entrevistas de cada equipo y calcula un puntaje.

Nada se guarda en el servidor: la lista vive en la sesión del visitante, que la descarga y la vuelve a cargar en JSON."""
from __future__ import annotations

import json
import secrets
from datetime import date

from .oportunidades import a_docx

NIVEL = ("No", "En parte", "Sí")
RESPUESTAS = {"problema": ("¿Tiene ese problema?", ("No", "Leve", "Serio")), "pago": ("¿Pagaría por resolverlo?", ("No", "Tal vez", "Sí")),
              "piloto": ("¿Prestaría un sitio para el piloto?", ("No", "Tal vez", "Sí"))}
CAPACIDAD = {"equipo": "¿El equipo sabe construirlo?", "dinero": "¿Alcanza el dinero para el prototipo?"}
PESOS = {"problema": 25, "pago": 20, "piloto": 20, "capacidad": 25, "oferta": 10}
CRITERIOS = (("Problema", 25, "Promedio de las entrevistas: no, leve o serio"), ("Pago", 20, "Promedio de las entrevistas: no, tal vez o sí"),
             ("Piloto", 20, "Promedio de las entrevistas: no, tal vez o sí"), ("Capacidad", 25, "Lo que ustedes respondan sobre equipo y dinero"),
             ("Poca oferta", 10, "Parte de los robots del sector que no conversa ni decide con IA, según la biblioteca"))
MINIMO, MAX_NICHOS, MAX_ENTREVISTAS, MAX_BYTES = 5, 20, 100, 500_000


def nuevo(nombre: str, entorno: str, pais: str) -> dict:
    return {"id": secrets.token_hex(4), "nombre": nombre.strip()[:80], "entorno": entorno, "pais": pais, "equipo": None, "dinero": None, "entrevistas": []}


def evidencia(b, n: dict) -> dict:
    """Lo que la biblioteca sabe del sector. No dice nada de la demanda."""
    r = b.robots[b.robots["entornos"].map(lambda e: n["entorno"] in e)]
    total, ia, prog = len(r), int((r["agentico"] >= 2).sum()), int((r["programable"] == "Sí").sum())
    con_precio = set(b.specs.loc[b.specs["clave"] == "precio", "robot"])
    precio, terreno, local = int(r["id"].isin(con_precio).sum()), int((r["en_terreno"] > 0).sum()), int((r["pais"] == n["pais"]).sum())
    faltan = [f"{total - v} de {total} {t}" for v, t in (
        (ia, "no declaran que conversen o decidan con IA"), (prog, "no declaran que se puedan programar libremente"),
        (precio, "no tienen precio en esta biblioteca"), (terreno, "no tienen aquí un video en terreno real")) if total - v]
    if not local:
        faltan.append("Ninguno es de un fabricante del país elegido")
    return {"robots": total, "empresas": r["empresa"].nunique(), "ia": ia, "programables": prog, "locales": local, "faltan": faltan,
            "ids": list(r.sort_values("estrellas", ascending=False)["id"])}


def evaluar(b, n: dict) -> dict:
    """Puntaje de 0 a 100. Sin entrevistas no hay puntaje: la oferta sola no prueba que exista un negocio."""
    h, e = n["entrevistas"], evidencia(b, n)
    partes = {k: PESOS[k] * sum(x[k] for x in h) / (2 * len(h)) if h else 0 for k in RESPUESTAS}
    partes["capacidad"] = PESOS["capacidad"] * sum(n[k] or 0 for k in CAPACIDAD) / 4
    partes["oferta"] = PESOS["oferta"] * (1 - e["ia"] / e["robots"]) if e["robots"] else 0
    pendientes = []
    if len(h) < MINIMO:
        f = MINIMO - len(h)
        pendientes.append(f"{'falta' if f == 1 else 'faltan'} {f} {'entrevista' if f == 1 else 'entrevistas'}")
    if any(n[k] is None for k in CAPACIDAD):
        pendientes.append("falta su capacidad")
    if not h:
        return {"puntaje": None, "partes": partes, "lectura": "Sin puntaje: " + " y ".join(pendientes)}
    p = round(sum(partes.values()))
    if pendientes:
        lectura = "Provisional: " + " y ".join(pendientes)
    elif p >= 70:
        lectura = "Listo para un piloto" if any(x["piloto"] == 2 for x in h) else "Buen nicho, falta quien preste el sitio del piloto"
    else:
        lectura = "Sigan averiguando" if p >= 45 else "Mejor buscar otro nicho"
    return {"puntaje": p, "partes": partes, "lectura": lectura}


def ordenar(b, nichos: list[dict]) -> list[tuple[dict, dict]]:
    return sorted(((n, evaluar(b, n)) for n in nichos), key=lambda x: -1 if x[1]["puntaje"] is None else x[1]["puntaje"], reverse=True)


def a_json(nichos: list[dict]) -> str:
    return json.dumps({"wikirobot": "nichos", "version": 1, "nichos": nichos}, ensure_ascii=False, indent=1)


def de_json(crudo: bytes, entornos: set, paises: set) -> list[dict]:
    """Lee un archivo guardado. Se rehace campo por campo porque lo pudo editar cualquiera. ValueError si no sirve."""
    if len(crudo) > MAX_BYTES:
        raise ValueError("El archivo es demasiado grande.")
    try:
        lista = json.loads(crudo.decode("utf-8"))["nichos"]
        salida = []
        for x in lista:
            n = nuevo(str(x["nombre"]), x["entorno"], x["pais"])
            if not n["nombre"] or n["entorno"] not in entornos or n["pais"] not in paises:
                raise ValueError
            for k in CAPACIDAD:
                n[k] = None if x[k] is None else _nivel(x[k])
            n["entrevistas"] = [{"quien": str(h["quien"])[:80], "nota": str(h["nota"])[:600], **{k: _nivel(h[k]) for k in RESPUESTAS}} for h in x["entrevistas"]]
            if len(n["entrevistas"]) > MAX_ENTREVISTAS:
                raise ValueError
            salida.append(n)
    except (ValueError, KeyError, TypeError, AttributeError, RecursionError):
        raise ValueError("Ese archivo no es una evaluación guardada de WikiRobot, o está dañado.") from None
    if not salida or len(salida) > MAX_NICHOS:
        raise ValueError(f"El archivo debe tener entre 1 y {MAX_NICHOS} nichos.")
    return salida


def _nivel(v) -> int:
    if type(v) is not int or v not in (0, 1, 2):
        raise ValueError
    return v


def _bloques(b, nichos: list[dict]):
    ent, pais = b.entornos.set_index("id")["nombre"], b.paises.set_index("codigo")["nombre"]
    orden = ordenar(b, nichos)
    yield "p", f"Fecha: {date.today():%d/%m/%Y}. El puntaje va de 0 a 100 y es provisional con menos de {MINIMO} entrevistas."
    yield "h", "Comparación"
    yield "t", ["Nicho", "Sector", "País", "Entrevistas", "Puntaje", "Lectura"], [
        [n["nombre"], ent[n["entorno"]], pais[n["pais"]], str(len(n["entrevistas"])), "Sin puntaje" if e["puntaje"] is None else str(e["puntaje"]), e["lectura"]] for n, e in orden]
    yield "h", "Cómo se calcula"
    yield "t", ["Criterio", "Puntos", "Cómo se mide"], [[c, str(p), t] for c, p, t in CRITERIOS]
    for n, e in orden:
        v = evidencia(b, n)
        yield "h", n["nombre"]
        yield "p", f"En la biblioteca hay {v['robots']} robots de {v['empresas']} empresas para {ent[n['entorno']].lower()}. {v['locales']} son de fabricantes de {pais[n['pais']]}."
        yield "l", v["faltan"]
        yield "l", [f"{t} {'Sin responder' if n[k] is None else NIVEL[n[k]]}" for k, t in CAPACIDAD.items()]
        if n["entrevistas"]:
            yield "t", ["Entrevista", "Problema", "Pago", "Piloto", "Qué dijo"], [
                [h["quien"], *(RESPUESTAS[k][1][h[k]] for k in RESPUESTAS), h["nota"]] for h in n["entrevistas"]]


def nichos_docx(b, nichos: list[dict]) -> bytes:
    return a_docx("Evaluación de nichos", _bloques(b, nichos))
