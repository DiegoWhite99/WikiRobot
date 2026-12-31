import json

import pytest

from wikirobot.config import RAIZ
from wikirobot.construir import DatosInvalidos, construir

BUENA = {"nombre": "Prueba", "pais": "JP", "web": "https://prueba.example", "categoria": "Industrial", "productos": "Brazos", "fuente": "https://prueba.example"}


@pytest.mark.parametrize("cambio", [{"pais": "XX"}, {"categoria": "Rara"}, {"web": "javascript:alert(1)"}, {"fuente": None},
                                    {"web": "https://www.unitree.com/"}])
def test_directorio_invalido(datos, tmp_path, cambio):
    (datos / "directorio.json").write_text(json.dumps([BUENA | cambio]))
    with pytest.raises(DatosInvalidos):
        construir(datos, tmp_path / "x.db")


def test_directorio_repetido(datos, tmp_path):
    (datos / "directorio.json").write_text(json.dumps([BUENA, BUENA | {"web": "http://www.prueba.example/"}]))
    with pytest.raises(DatosInvalidos, match="repetida"):
        construir(datos, tmp_path / "x.db")


def test_banderas(b):
    faltan = [c for c in b.paises["codigo"] if not (RAIZ / "static" / "flags" / f"{c.lower()}.svg").exists()]
    assert not faltan
