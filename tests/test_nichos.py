import io
import json

import pytest
from docx import Document

from wikirobot import nichos
from test_app import abrir_app


def entrevista(p=2, q=2, r=2):
    return {"quien": "Mantenimiento", "nota": "ok", "problema": p, "pago": q, "piloto": r}


@pytest.fixture
def n():
    return nichos.nuevo("Subestaciones", "inspeccion", "CO")


def test_puntaje(b, n):
    assert sum(nichos.PESOS.values()) == 100 and [p for _, p, _ in nichos.CRITERIOS] == list(nichos.PESOS.values())
    assert nichos.evaluar(b, n)["puntaje"] is None  # sin entrevistas no hay puntaje
    n["entrevistas"] = [entrevista()] * 4
    n.update(equipo=2, dinero=2)
    assert nichos.evaluar(b, n)["lectura"] == "Provisional: falta 1 entrevista"
    n["entrevistas"] = [entrevista()] * 5
    e = nichos.evaluar(b, n)
    assert 90 <= e["puntaje"] <= 100 and e["lectura"] == "Listo para un piloto"
    n["entrevistas"] = [entrevista(r=1)] * 5
    assert "falta quien preste" in nichos.evaluar(b, n)["lectura"]
    n["entrevistas"] = [entrevista(0, 0, 0)] * 5
    assert nichos.evaluar(b, n)["lectura"] == "Mejor buscar otro nicho"


def test_evidencia_cuadra_con_la_biblioteca(b, n):
    v = nichos.evidencia(b, n)
    assert v["robots"] == len(b.filtrar(entornos=["inspeccion"]).robots) == len(v["ids"]) and v["ia"] <= v["robots"]


def test_guardar_y_cargar(b, n):
    n["entrevistas"], n["equipo"] = [entrevista(1, 0, 2)], 1
    ent, pais = set(b.entornos["id"]), set(b.paises["codigo"])
    m = nichos.de_json(nichos.a_json([n]).encode(), ent, pais)[0]
    assert {**m, "id": 0} == {**n, "id": 0}
    malo = json.loads(nichos.a_json([n]))
    malo["nichos"][0]["entrevistas"][0]["pago"] = 99
    for crudo in (b"hola", b"[]", b'{"nichos": []}', b"\xff\xfe", json.dumps(malo).encode(), b" " * (nichos.MAX_BYTES + 1)):
        with pytest.raises(ValueError):
            nichos.de_json(crudo, ent, pais)


def test_word(b, n):
    n["entrevistas"] = [entrevista()]
    doc = Document(io.BytesIO(nichos.nichos_docx(b, [n])))
    assert any("Mantenimiento" in c.text for t in doc.tables for f in t.rows for c in f.cells)


def test_recorrido_en_la_app():
    at = abrir_app(vista="oportunidades")
    at.session_state["op_modo"] = "Evaluador de nichos"
    at.run()
    at.text_input(key="ev_nombre").set_value("Riego en Boyacá")
    at.button(key="ev_agregar").click().run()
    assert not at.exception
    n = at.session_state["nichos"][0]
    for k in nichos.CAPACIDAD:
        at.radio(key=f"ev_{k}_{n['id']}").set_value(2)
    at.run()
    next(t for t in at.text_input if t.label == "Empresa o cargo").set_value("Finca")
    for k in nichos.RESPUESTAS:
        at.radio(key=f"ev_{k}_nueva_{n['id']}").set_value(2)
    next(x for x in at.button if x.label == "Guardar entrevista").click().run()
    assert not at.exception and len(at.session_state["nichos"][0]["entrevistas"]) == 1
    assert at.session_state["nichos"][0]["equipo"] == 2
    tabla = next(d.value for d in at.dataframe if "Puntaje" in d.value)
    assert tabla["Puntaje"].iloc[0] > 80 and tabla["Lectura"].iloc[0] == "Provisional: faltan 4 entrevistas"
    at.button(key="ev_robots").click().run()
    assert not at.exception and at.session_state["f_entorno"] == [n["entorno"]]
