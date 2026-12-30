import json

import pytest

from wikirobot import actualizador as act
from wikirobot.config import Config
from wikirobot.fuentes.web import Descargador, texto_html

CFG = Config("clave", "m", "m", "", "")
TEXTO = "Speed 4.1m/s\nPayload 15 kg\nWeight 9kg/h"
ROBOT = {"id": "r", "specs": [{"clave": "velocidad", "valor": "3.7m/s", "fuente": "f"}, {"clave": "carga", "valor": "15 kg", "fuente": "f"}]}


def cambio(**k):
    return {"robot": "r", "clave": "velocidad", "valor_anterior": "3.7m/s", "valor_nuevo": "4.1m/s", "cita": "Speed 4.1m/s", **k}


@pytest.mark.parametrize("c,motivo", [
    (cambio(), None),
    (cambio(valor_nuevo="9 m/s", cita="Speed 9 m/s"), "literalmente"),
    (cambio(valor_nuevo="9 m/s"), "literalmente"),
    (cambio(clave="carga", valor_anterior="15 kg", valor_nuevo="5 kg", cita="Payload 15 kg"), "literalmente"),
    (cambio(clave="peso", valor_anterior=None, valor_nuevo="9kg", cita="Weight 9kg/h"), "literalmente"),
    (cambio(clave="carga", valor_anterior="15 kg"), "sigue en la página"),
    (cambio(valor_anterior=None), "no se indicó"),
    (cambio(valor_anterior="99"), "no se identifica"),
    (cambio(robot="otro"), "robot"),
    (cambio(clave="magia"), "desconocido"),
])
def test_comprobar(c, motivo):
    r = act.comprobar(c, TEXTO, {"r": ROBOT}, "f")
    assert r is None if motivo is None else motivo in r


class Falso:
    def __init__(self, texto):
        self.t = texto

    def texto(self, url):
        return self.t


@pytest.fixture
def escenario(datos, tmp_path):
    archivo = datos / "empresas" / "agibot.json"
    e = json.loads(archivo.read_text())
    huellas = tmp_path / "h.json"
    huellas.write_text(json.dumps({f["url"]: "vieja" for f in e["fuentes"].values()}))
    texto = "Maximum Speed\n4.1m/s hasta aquí"

    def proponer(cfg, t, robots, fuente):
        if "agibot-d1-ultra" not in robots:
            return []
        base = {"robot": "agibot-d1-ultra", "clave": "velocidad", "valor_anterior": "3.7m/s"}
        return [{**base, "valor_nuevo": "9 m/s", "cita": "9 m/s"}, {**base, "valor_nuevo": "4.1m/s", "cita": "4.1m/s hasta aquí"}]

    def correr(simular):
        return act.actualizar(CFG, simular=simular, datos=datos, empresa="agibot", proponer=proponer, descargador=Falso(texto),
                              con_github=False, huellas=huellas, ruta_informe=tmp_path / "i.md")
    return datos, archivo, correr


def _velocidad(archivo):
    r = next(r for r in json.loads(archivo.read_text())["robots"] if r["id"] == "agibot-d1-ultra")
    return next(s["valor"] for s in r["specs"] if s["clave"] == "velocidad")


def test_simular_no_escribe(escenario):
    datos, archivo, correr = escenario
    antes = {p: p.read_bytes() for p in datos.rglob("*.json")}
    inf = correr(True)
    assert len(inf.aceptados) == 1 and len(inf.rechazados) == 1
    assert {p: p.read_bytes() for p in datos.rglob("*.json")} == antes


def test_actualiza_solo_lo_literal(escenario):
    _, archivo, correr = escenario
    correr(False)
    assert _velocidad(archivo) == "4.1m/s"
    assert not correr(False).cambiaron  # la huella quedó guardada: la segunda vez no hay nada nuevo


def test_huella_ignora_ruido():
    assert act.huella_texto("Peso 5kg\nNoticias\n© 2026") == act.huella_texto("Otra cosa\nPeso  5kg\n© 2027")
    assert act.huella_texto("Peso 5kg") != act.huella_texto("Peso 6kg")


def test_sitios_no_automatizables():
    d = Descargador()
    assert not d.permitido("https://www.raspberrypi.com/products/raspberry-pi-5/") and not d.permitido("https://anybotics.com/x")


def test_texto_html():
    assert texto_html("<p>Peso <b>5kg</b></p><script>var x=1</script>") == "Peso\n5kg"
