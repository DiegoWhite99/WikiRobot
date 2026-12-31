import json
import re

import pytest

from wikirobot.construir import DatosInvalidos, construir, leer, validar
from wikirobot.consultas import NO_PUBLICADO
from wikirobot.exportar import MAX_FUENTES, ficha_md, paquete


def _editar(datos, ruta, cambio):
    archivo = datos / ruta
    d = json.loads(archivo.read_text())
    cambio(d)
    archivo.write_text(json.dumps(d))


@pytest.mark.parametrize("ruta,cambio,mensaje", [
    ("empresas/agibot.json", lambda d: d["robots"][0]["specs"][0].update(fuente="nada"), "sin fuente"),
    ("empresas/agibot.json", lambda d: d["robots"][0]["entornos"][0].update(id="luna"), "entorno desconocido"),
    ("empresas/agibot.json", lambda d: d["robots"].append(d["robots"][0]), "id repetido"),
    ("empresas/agibot.json", lambda d: d["robots"][0]["videos"][0].pop("lugar"), "qué lugar"),
    ("empresas/agibot.json", lambda d: d["robots"][0]["agentico"].pop("evidencia"), "agéntico"),
    ("empresas/agibot.json", lambda d: d.update(pais_fuente=None), "país necesita una fuente"),
    ("empresas/agibot.json", lambda d: d["robots"][0].update(url="javascript:alert(1)"), "URL"),
    ("proyectos/moss.json", lambda d: d["placas"].append({"id": "z80"}), "placa desconocida"),
])
def test_rechaza_datos_malos(datos, tmp_path, ruta, cambio, mensaje):
    _editar(datos, ruta, cambio)
    destino = tmp_path / "x.db"
    with pytest.raises(DatosInvalidos) as e:
        construir(datos, destino)
    assert mensaje in str(e.value) and not destino.exists()


def test_datos_reales_validos():
    assert validar(leer()) == []


def test_empresas_pedidas(b):
    n = b.robots["empresa"].value_counts()
    assert n["agibot"] == 16 and n["orionstar"] == 13 and n["alpha"] == 18


def test_nada_del_correo_ni_datos_personales():
    from wikirobot.config import DATOS
    todo = " ".join(p.read_text() for p in DATOS.rglob("*.json"))
    assert not re.findall(r"[\w.+-]+@[\w-]+\.[a-z]{2,}", todo) and "Descargas" not in todo


def test_valores_en_conflicto_se_muestran(b):
    v = b.valor("orionstar-luckibot", "carga")
    assert "40 Kg" in v and "37 Kg" in v
    assert "80L" in b.valor("alpha-speedybot-pro", "volumen") and "100L" in b.valor("alpha-speedybot-pro", "volumen")


def test_filtros(b):
    r = b.filtrar(carga_min=100)
    assert (r.robots["carga_num"] >= 100).all() and r.sin_dato["carga_num"].isna().all() and len(r.sin_dato)
    assert not set(r.robots["id"]) & set(r.sin_dato["id"])
    assert set(b.filtrar(entornos=["cine"]).robots["empresa"]) == {"mrmc", "motorized-precision", "camerabotics"}
    assert set(b.filtrar("agibot cuadrupedo").robots["tipo"]) == {"Cuadrúpedo"}
    assert (b.filtrar(solo_terreno=True).robots["en_terreno"] > 0).all()
    assert b.filtrar("xyzzy").robots.empty
    assert (b.filtrar(niveles=[0]).robots["agentico"] == 0).all()  # el 0 no se confunde con «sin filtro»


def test_filtrar_proyectos(b):
    d = b.filtrar_proyectos(placas=["esp32"])
    assert len(d) >= 5 and d["placas"].map(lambda p: "esp32" in p).all()
    assert "xgoduck" not in set(b.filtrar_proyectos(solo_comercial=True)["id"])


def test_comparar(b):
    t = b.comparar(["agibot-d1-ultra", "unitree-b2"]).set_index("Dato")
    a, u = [c for c in t.columns if "D1 Ultra" in c][0], [c for c in t.columns if "B2" in c][0]
    assert t.loc["Peso", a] == NO_PUBLICADO and t.loc["Peso", u].startswith("60 kg")
    assert t.loc["Velocidad", a].startswith("3,7 m/s") and t.loc["Velocidad", "distinto"]
    assert not t.loc["Peso", "distinto"]


def test_comparar_ignora_la_escritura(b):
    t = b.comparar(["agibot-d1-max", "agibot-d1-maxpro", "deep-x30"]).set_index("Dato")
    assert not t.loc["Temperatura de trabajo", "distinto"]
    assert "12+4dof" in list(t.loc["Grados de libertad"])


def test_exportar(b):
    p = paquete(b)
    assert len(p) <= MAX_FUENTES and all(len(t) > 200 for t in p.values())
    todo = "\n".join(p.values())
    assert all(f"{r['nombre']} · {r['empresa_nombre']}" in todo for _, r in b.robots.iterrows())
    ficha = ficha_md(b, "agibot-d1-ultra")
    assert "3.7m/s" in ficha and "Consultado" in ficha and "En acción" in ficha and "No publicado" in ficha


def test_busqueda_en_plural_y_con_palabras_comunes(b):
    dron = set(b.filtrar("dron").robots["id"])
    assert dron and dron <= set(b.filtrar("drones").robots["id"])
    assert set(b.filtrar("robots de Colombia").robots["pais"]) == {"CO"} and len(b.filtrar("drones Colombia").robots)
    assert len(b.filtrar("robots").robots)


def test_terreno(b, datos, tmp_path):
    r = b.robots.set_index("id")
    acuaticos = r[r["tipo"] == "Submarino o acuático"]
    assert set(b.aguas["robot"]) == set(acuaticos.index) and r["medios"].map(len).min() > 0
    assert r.loc["blueye-x7", "medios"] == ["mar", "dulce"] and r.loc["saildrone-surveyor", "medios"] == ["mar"]
    assert r.loc["ciac-quimbaya", "medios"] == ["aire"] and r.loc["ur20", "medios"] == ["fijo"] and r.loc["robotican-rooster", "medios"] == ["tierra", "aire"]
    dulce = b.filtrar(terrenos=["dulce"]).robots
    assert 0 < len(dulce) < len(b.filtrar(terrenos=["mar"]).robots) == len(acuaticos)
    ruta = datos / "aguas.json"
    malo = json.loads(ruta.read_text())
    malo["blueye-x7"]["mar"]["evidencia"] = ""
    ruta.write_text(json.dumps(malo))
    with pytest.raises(DatosInvalidos):
        construir(datos, tmp_path / "x.db")
