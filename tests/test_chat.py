import json

import pytest

from wikirobot import chat


def test_herramientas(b):
    r = chat.ejecutar(b, "buscar_robots", {"entorno": "hosteleria", "carga_min_kg": 40})
    assert r["robots"] and all(x["enlace"].startswith("http") for x in r["robots"])
    ids = [x["id"] for x in r["robots"][:2]]
    assert len(chat.ejecutar(b, "comparar_robots", {"ids": ids})["tabla"]) > 5
    assert chat.ejecutar(b, "buscar_proyectos", {"placa": "jetson-thor"})["total"] >= 1
    assert chat.ejecutar(b, "buscar_robots", {"pais": "dinamarca"})["total"] >= 4
    assert "error" in chat.ejecutar(b, "borrar_todo", {}) and "error" in chat.ejecutar(b, "buscar_robots", {"limite": "x"})
    json.dumps(chat.herramientas(b))


class Resp:
    ok, status_code, headers = True, 200, {}

    def __init__(self, mensaje=None, codigo=200, error=None):
        self.m, self.status_code, self.ok, self.e = mensaje, codigo, codigo < 400, error

    def json(self):
        return {"choices": [{"message": self.m}]} if self.ok else {"error": self.e or {}}


def test_responder_usa_la_biblioteca(b, monkeypatch):
    enviados = []
    cola = [Resp({"content": None, "tool_calls": [{"id": "1", "type": "function", "function": {
        "name": "buscar_robots", "arguments": '{"texto":"D1 Ultra"}'}}]}), Resp({"content": "Listo\nOPCIONES: Sí | No"})]
    monkeypatch.setattr(chat.requests, "post", lambda *a, **k: (enviados.append(json.loads(json.dumps(k["json"]))), cola.pop(0))[1])
    r = chat.responder("gsk_x", "openai/gpt-oss-20b", [{"role": "user", "content": "hola"}], b)
    assert chat.separar_opciones(r) == ("Listo", ["Sí", "No"])
    assert "D1 Ultra" in enviados[1]["messages"][-1]["content"]


def test_errores_amables(b, monkeypatch):
    monkeypatch.setattr(chat.requests, "post", lambda *a, **k: Resp(codigo=401))
    with pytest.raises(chat.ClaveInvalida):
        chat.responder("gsk_x", "m", [{"role": "user", "content": "hola"}], b)
    assert chat.validar_clave("abc", "m")[0] is False
