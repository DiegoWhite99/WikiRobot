import pytest

from wikirobot.unidades import mostrar_numero, normalizar


@pytest.mark.parametrize("clave,valor,esperado", [
    ("velocidad", "2,5 m/s", (2.5, 2.5)), ("arrastre", "1.100 kg", (1100, 1100)), ("velocidad", "0.5~1.2 m/s", (.5, 1.2)),
    ("autonomia", "≤8h", (None, 8)), ("autonomia", "≥ 12 h", (12, None)), ("velocidad", "7.2km/h", (2, 2)),
    ("distancia", "6 ± 1 km", (5, 7)), ("autonomia", "90 mins", (1.5, 1.5)), ("peso", "7.8t", (7800, 7800)),
    ("altura", "5’6”", (1676.4, 1676.4)), ("alcance", "10 ft 2 in", (3098.8, 3098.8)), ("altura", "14 feet", (4267.2, 4267.2)),
    ("alcance", "5'9\"", (1752.6, 1752.6)), ("alcance", "0-2m", (0, 2000)), ("rendimiento", "1980㎡/h", (1980, 1980)),
    ("gdl", "22", (22, 22)), ("gdl", "12+4dof", (None, None)), ("carga", "220 lb (100 kg)", (100, 100)), ("peso", "16 lbs / 7.3 kg", (7.3, 7.3)),
    ("velocidad", "5.8 mph (9.3 km/h)", (2.5833, 2.5833)), ("precio", "US $13.5K", (None, None)), ("peso", "ligero", (None, None)),
    ("carga", "2.000 kg", (2000, 2000)), ("peso", "121,7 kg", (121.7, 121.7)), ("repetibilidad", "±0.05 mm", (.05, .05)),
])
def test_normalizar(clave, valor, esperado):
    assert normalizar(clave, valor) == pytest.approx(esperado) if None not in esperado else normalizar(clave, valor) == esperado


def test_mostrar():
    assert mostrar_numero(1100) == "1 100" and mostrar_numero(2.5) == "2,5" and mostrar_numero(None) == "—"
