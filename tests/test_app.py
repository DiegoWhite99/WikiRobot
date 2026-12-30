import pytest
from streamlit.testing.v1 import AppTest

from wikirobot.config import RAIZ


def abrir_app(**consulta):
    at = AppTest.from_file(str(RAIZ / "app.py"), default_timeout=60)
    for k, v in consulta.items():
        at.query_params[k] = v
    return at


@pytest.mark.parametrize("vista", ["explorar", "entornos", "comparar", "paises", "empresas", "lab", "datos", "notebook"])
def test_vistas(vista):
    at = abrir_app()
    at.session_state["vista"] = vista
    at.session_state["comparar"] = ["agibot-d1-ultra", "unitree-b2", "ur20"]
    at.run()
    assert not at.exception
    at.text_input(key="f_texto").set_value("alpha").run()
    assert not at.exception


@pytest.mark.parametrize("robot", ["agibot-d1-ultra", "diligent-moxi", "agxeed-agbot-t2", "alpha-panda-ultra"])
def test_ficha(robot):
    at = abrir_app(robot=robot).run()
    assert not at.exception
    assert any(s.value == "En acción" for s in at.subheader) and any(s.value == "Ficha técnica" for s in at.subheader)


def test_robot_inexistente():
    at = abrir_app(robot="<script>").run()
    assert not at.exception and "no está en la biblioteca" in at.warning[0].value


def test_flujo_comparar():
    at = abrir_app().run()
    for _ in range(2):
        next(x for x in at.button if x.key.startswith("cmp_") and x.label == "Comparar").click().run()
    at.session_state["vista"] = "comparar"
    at.run()
    assert not at.exception and len(at.multiselect(key="comparar").value) == 2


def test_filtro_sin_resultados():
    at = abrir_app().run()
    at.text_input(key="f_texto").set_value("xyzzy").run()
    assert not at.exception and any("Ningún robot" in i.value for i in at.info)
