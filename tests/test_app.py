import pytest
from streamlit.testing.v1 import AppTest

from wikirobot.config import RAIZ


def abrir_app(**consulta):
    at = AppTest.from_file(str(RAIZ / "app.py"), default_timeout=60)
    for k, v in consulta.items():
        at.query_params[k] = v
    return at


@pytest.mark.parametrize("vista", ["explorar", "entornos", "comparar", "paises", "empresas", "oportunidades", "lab", "datos", "notebook"])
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


def test_destacadas_y_mostrar_todas():
    at = abrir_app().run()
    pocos = next(m.value for m in at.markdown if m.value.endswith("robots**"))
    at.button(key="ver_resto").click().run()
    assert not at.exception and at.toggle(key="f_destacadas").value is False
    assert next(m.value for m in at.markdown if m.value.endswith("robots**")) != pocos


def test_ranking_abre_empresa_y_contacto():
    at = abrir_app(vista="empresas").run()
    primero = next(b for b in at.button if (b.key or "").startswith("rk_ver_"))
    empresa = primero.key.removeprefix("rk_ver_")
    primero.click().run()
    assert not at.exception and at.selectbox(key="empresa_elegida").value == empresa


def test_ficha_con_sectores_programacion_y_tecnologias():
    at = abrir_app(robot="agibot-d1-ultra").run()
    texto = " ".join(m.value for m in at.markdown)
    assert all(t in texto for t in ("Sectores donde se destaca", "¿Se puede programar?", "Tecnologías que usa"))


def test_excel_grande_en_dos_pasos():
    at = abrir_app().run()
    at.button(key="prep_xls_explorar").click().run()
    assert not at.exception and "prep_xls_explorar" not in {b.key for b in at.button}


@pytest.mark.parametrize("consulta", [{}, {"robot": "agibot-d1-ultra"}, {"vista": "oportunidades"}])
def test_marca_de_agua(consulta):
    at = abrir_app(**consulta).run()
    assert any("Desarrollado por Diego Fernando Castelblanco Jimenez" in h.proto.body for h in at.get("html"))


def test_todo_pais_muestra_algo_en_explorar():
    """«Solo destacadas» no puede dejar un país vacío."""
    at = abrir_app().run()
    for pais in ("Colombia", "España", "Corea del Sur", "Perú"):
        at.multiselect(key="f_pais").set_value([pais]).run()
        assert not at.exception
        robots = [b for b in at.button if (b.key or "").startswith("ver_explorar_")]
        assert robots or any("Más empresas de robots" in s.value for s in at.subheader), pais
    at.multiselect(key="f_pais").set_value(["Colombia"]).run()
    assert "ver_explorar_blacksquare-hercules-x4" in {b.key for b in at.button}


def test_etiqueta_de_version():
    at = abrir_app().run()
    assert any("Versión 1.0.6" in h.proto.body for h in at.get("html"))


def test_filtro_y_ficha_de_terreno():
    at = abrir_app().run()
    at.multiselect(key="f_medio").set_value(["dulce"]).run()
    assert not at.exception and "ver_explorar_blueye-x7" in {b.key for b in at.button}
    at = abrir_app(robot="saildrone-surveyor").run()
    assert not at.exception and any("Ríos y lagos: sin confirmar" in m.value for m in at.markdown)
