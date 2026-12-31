import io
import json

import pytest
from docx import Document

from wikirobot.construir import DatosInvalidos, construir
from wikirobot.oportunidades import costo, dolares, oferta_local, oportunidad_docx, oportunidad_md, vacios


@pytest.fixture
def o(b):
    return b.oportunidades[0]


def test_costo_suma_solo_lo_publicado(o):
    kit = sum(x["precio"] or 0 for x in o["kit"])
    minimo, maximo, faltan = costo(o, "agilex-scout-2")
    assert (minimo, maximo) == (14190 + kit, 16900 + kit) and len(faltan) == sum(x["precio"] is None for x in o["kit"])
    assert costo(o, "agilex-ranger-mini-3") is None and dolares(None) == "Por cotizar" and dolares(15937.95) == "US$15.938"


@pytest.mark.parametrize("romper", [
    lambda o: o["nichos"][0]["hechos"].append(["Dato suelto", "no-existe"]), lambda o: o["kit"][0].update(fuente=None),
    lambda o: o["bases"][0].update(robot="no-existe"), lambda o: o["fuentes"]["sei"].update(url="sin url"), lambda o: o.pop("aviso")])
def test_rechaza_datos_sin_respaldo(datos, tmp_path, romper):
    ruta = datos / "oportunidades.json"
    lista = json.loads(ruta.read_text())
    romper(lista[0])
    ruta.write_text(json.dumps(lista))
    with pytest.raises(DatosInvalidos):
        construir(datos, tmp_path / "x.db")


def test_tablas(b):
    v = vacios(b)
    assert v["% con IA"].between(0, 100).all() and set(v["Sector"]) == set(b.entornos["nombre"])
    assert {"Black Square", "RobotFlow"} <= set(oferta_local(b, "CO")["Empresa"])


def test_documentos(b, o):
    md = oportunidad_md(b, o)
    assert all(f["url"] in md for f in o["fuentes"].values()) and o["aviso"] in md
    assert Document(io.BytesIO(oportunidad_docx(b, o))).paragraphs[0].text == o["titulo"]
