import io
import json

import pytest
from openpyxl import load_workbook

from wikirobot.construir import construir
from wikirobot.consultas import NO_PUBLICADO, abrir
from wikirobot.excel import directorio_excel, libro_excel


def leer(b, ids):
    return load_workbook(io.BytesIO(libro_excel(b, ids)))


def test_ficha(b):
    libro = leer(b, ["agibot-d1-ultra"])
    assert libro.sheetnames == ["D1 Ultra", "Usos y videos"]
    filas = {f[0].value: f for f in libro["D1 Ultra"].iter_rows()}
    v = filas["Velocidad"]
    assert v[1].value == "3.7m/s" and v[4].value == 3.7 and v[5].value == "m/s" and v[6].hyperlink.target.startswith("https://agibot.com")
    assert filas["Peso"][1].value == NO_PUBLICADO


def test_comparacion(b):
    libro = leer(b, ["agibot-g1", "unitree-g1", "unitree-b2"])
    # Dos robots distintos se llaman G1: cada uno conserva su hoja.
    assert libro.sheetnames == ["Comparación", "G1", "G1 (2)", "B2", "Datos técnicos", "Usos y videos"]
    h = libro["Comparación"]
    assert [c.value for c in h[4]] == ["Dato", "G1 · AgiBot", "G1 · Unitree Robotics", "B2 · Unitree Robotics", "¿Distinto?"]
    peso = next(f for f in h.iter_rows(values_only=True) if f[0] == "Peso")
    assert peso[1] == "150 kg" and peso[4] == "Sí"


def test_toda_la_biblioteca(b):
    libro = leer(b, list(b.robots["id"]))
    assert libro.sheetnames == ["Robots", "Datos técnicos", "Usos y videos"]
    assert libro["Robots"].max_row == len(b.robots) + 1 and libro["Datos técnicos"].max_row == len(b.specs) + 1


def test_sin_formulas(datos, tmp_path):
    archivo = datos / "empresas" / "agibot.json"
    e = json.loads(archivo.read_text())
    e["robots"][0]["specs"][0]["valor"] = '=HYPERLINK("http://malo","x")'
    archivo.write_text(json.dumps(e))
    construir(datos, tmp_path / "x.db")
    libro = leer(abrir(tmp_path / "x.db"), [e["robots"][0]["id"]])
    assert all(c.data_type != "f" for h in libro for f in h.iter_rows() for c in f)


def test_vacio(b):
    with pytest.raises(ValueError):
        libro_excel(b, [])


def test_directorio_excel(b):
    hoja = load_workbook(io.BytesIO(directorio_excel(b.directorio))).active
    assert hoja.max_row == max(len(b.directorio), 0) + 1 and hoja["B1"].value == "País"
