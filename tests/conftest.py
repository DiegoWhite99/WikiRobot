import shutil

import pytest

from wikirobot.config import DATOS
from wikirobot.construir import construir
from wikirobot.consultas import abrir


@pytest.fixture(scope="session")
def ruta_db(tmp_path_factory):
    ruta = tmp_path_factory.mktemp("db") / "wikirobot.db"
    construir(DATOS, ruta)
    return ruta


@pytest.fixture(scope="session")
def b(ruta_db):
    return abrir(ruta_db)


@pytest.fixture
def datos(tmp_path):
    """Copia de data/ para modificarla sin tocar la real."""
    return shutil.copytree(DATOS, tmp_path / "data")
