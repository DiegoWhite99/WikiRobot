import io

import pandas as pd
import pytest
from docx import Document

from wikirobot.construir import CATEGORIAS, TIPOS_ROBOT
from wikirobot.informe import analizar, informe_docx, informe_md
from wikirobot.perfil import CRITERIOS, SECTOR_DE_CATEGORIA, SECTOR_DE_TIPO, dibujar, estrellas, programable, puntos, tecnologias


def _specs(*pares):
    return pd.DataFrame([{"clave": c, "valor": v, "condicion": k} for c, v, k in pares], columns=["clave", "valor", "condicion"])


def _robot(tipo="Dron", resumen="", evidencia=""):
    return {"tipo": tipo, "resumen": resumen, "agentico_evidencia": evidencia}


def test_todo_tipo_y_categoria_tiene_sector():
    assert set(TIPOS_ROBOT) == set(SECTOR_DE_TIPO) and set(CATEGORIAS) == set(SECTOR_DE_CATEGORIA)


def test_estrellas_de_cero_a_cinco():
    assert sum(p for _, p, _ in CRITERIOS) == 5
    assert estrellas(puntos(0, 0, 0, 0, False)) == 0 and estrellas(puntos(99, 9, 3, 1, True)) == 5
    assert dibujar(3.5) == "★★★½☆" and dibujar(0) == "☆☆☆☆☆" and dibujar(5) == "★★★★★"


@pytest.mark.parametrize("tipo, specs, esperado", [
    ("Dron", [("sdk", "ROS 2, Python", None)], "Sí"), ("Dron", [("sdk", "No disponible en esta versión", None)], "No"),
    ("Dron", [("sdk", "API", "para integrarlo con otros sistemas")], "Limitado"), ("Brazo", [("gdl", "6", None)], "Sí"),
    ("Brazo", [], "No publicado"), ("Dron", [("gdl", "6", None)], "No publicado")])
def test_programable(tipo, specs, esperado):
    assert programable(_robot(tipo), _specs(*specs))[0] == esperado


def test_tecnologias_sin_falsos_positivos():
    ruido = "Transforms the workforce, vibration 0.5G, no GPS, see example.ai, thermally stable, pantalla táctil"
    assert tecnologias(_robot(resumen=ruido), _specs()) == []
    assert tecnologias(_robot(), _specs(("sensores", "LiDAR, RGB-D camera", None), ("computo", "NVIDIA Jetson Orin", None))) == [
        "LiDAR o escáner láser", "Visión 3D", "Cámaras", "NVIDIA Jetson"]


def test_ranking(b):
    r = b.ranking
    assert r["estrellas"].is_monotonic_decreasing and r["estrellas"].between(0, 5).all() and (r["estrellas"] * 2 % 1 == 0).all()
    assert len(b.filtrar(estrellas_min=2.5).robots) < len(b.robots) and (b.filtrar(estrellas_min=2.5).robots["estrellas"] >= 2.5).all()
    assert (b.filtrar(solo_programables=True).robots["programable"] == "Sí").all()


def test_informe(b):
    ids = ["agibot-d1-ultra", "unitree-b2"] if "agibot-d1-ultra" in b.por_id else list(b.robots["id"].head(2))
    a = analizar(b, ids)
    for _, quien, valor, cuantos in a["ganadores"]:
        assert valor != "No publicado" and cuantos.startswith("2") and quien
    assert "Conclusiones" in informe_md(b, ids, "cine")
    doc = Document(io.BytesIO(informe_docx(b, ids, "Mi informe", None)))
    texto = "\n".join(p.text for p in doc.paragraphs)
    assert texto.startswith("Mi informe") and all(b.por_id[i]["nombre"] in texto for i in ids) and "Fuentes y método" in texto


def test_informe_no_inventa_ganador(b):
    """Con un solo robot que publica el dato no hay nada que comparar."""
    sin = [i for i in b.por_id if b.specs[b.specs["robot"] == i].empty][:2]
    if len(sin) == 2:
        assert analizar(b, sin)["ganadores"] == []
