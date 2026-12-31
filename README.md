# WikiRobot

Biblioteca de robots para consultar, comparar y ver en acción: fichas técnicas con la fuente de cada dato, videos en
terreno real, clasificación por entorno de uso y un laboratorio de proyectos open source para ESP32, Arduino, Raspberry Pi
y Jetson.

## Usarla

```bash
python3 -m venv .venv && .venv/bin/pip install -r requirements.txt
.venv/bin/streamlit run app.py        # abre http://localhost:8501 o el siguiente puerto libre
```

La base se compila sola la primera vez y cada vez que cambian los datos.

## Cómo funciona

`data/*.json` (fuente de verdad) → `construir` valida → `wikirobot.db` (SQLite, no se sube) → `app.py`

| Ruta | Qué hay |
|---|---|
| `data/empresas/<id>.json` | Empresa, sus robots, datos técnicos, entornos, videos y fuentes |
| `data/directorio.json` | Directorio mundial: otras empresas, con país, categoría, web y fuente |
| `data/reconocimiento.json` | Idiomas en que cada empresa tiene artículo en Wikipedia (fuente: Wikidata) |
| `data/aguas.json` | Robots acuáticos: si el fabricante declara mar, agua dulce o ambos, con su evidencia |
| `data/oportunidades.json` | Oportunidades de negocio: nichos, hechos con fuente, robot base, kit y hoja de ruta |
| `wikirobot/nichos.py` | Evaluador de nichos: puntaje con la oferta de la biblioteca y las entrevistas de cada equipo (no se guardan en el servidor) |
| `data/tecnologias.json` | Tecnologías que nombra la página oficial de cada robot, con su fuente |
| `static/` | Banderas ([flag-icons](https://github.com/lipis/flag-icons), MIT) y su fuente para las listas |
| `data/proyectos/<id>.json` | Proyectos open source |
| `data/{entornos,placas,paises}.json` | Listas de referencia |
| `estado/` | Huella de cada página revisada y estado de los enlaces |
| `wikirobot/` | Validación, consultas, exportación, guía con IA y actualizador |

```bash
python -m wikirobot construir                    # valida y compila
python -m wikirobot estado                       # cuántos robots, datos y videos hay
python -m wikirobot enlaces [--todos]            # revisa páginas, imágenes y videos
python -m wikirobot actualizar --simular         # revisa las fuentes sin escribir nada
python -m wikirobot exportar carpeta             # Markdown para NotebookLM
python -m pytest -q                              # requiere requirements-dev.txt
```

## Reglas de los datos

- El valor se copia **tal como lo publica el fabricante**; la conversión de unidades va aparte.
- Cada dato lleva su fuente y fecha. Lo que falta se muestra como «No publicado»: no se estima.
- Si dos fuentes se contradicen, se guardan las dos.
- El país es el de la sede de la empresa, con fuente. Si su página no lo dice, queda «Sin confirmar».
- **Nivel agéntico** (0 programado, 1 autónomo, 2 conversa con IA, 3 percibe, decide y actúa): se asigna con lo que declara
  el fabricante, y se guarda la evidencia.
- **Videos**: `terreno` solo si se ve el robot trabajando en un lugar real, y hay que decir cuál. Lo demás es `demostracion`
  o `animacion`. Se indica si lo publicó un tercero.
- En defensa solo hay información pública de producto.

## Agregar un robot

Edita el archivo de su empresa en `data/empresas/` (o crea uno con el mismo formato) y ejecuta `construir`. Si falta una
fuente o un entorno no existe, dice exactamente qué corregir.

## Actualización automática

Cada día, GitHub Actions revisa las páginas y abre un Pull Request. La IA solo propone: un valor entra si aparece
literalmente en la página y el anterior ya no está. Se respeta `robots.txt`, y los sitios que bloquean la lectura
automática se revisan a mano. La configuración está al inicio de `.github/workflows/actualizar.yml`.

Desde la app, **Actualizar → Buscar novedades** hace la misma revisión al momento y, si nada cambió, responde «No hay
movimiento». Los datos nuevos se guardan en `data/`; publicada en Streamlit Cloud, esos cambios se pierden al reiniciar la
app, y los permanentes llegan por el Pull Request diario. La revisión mira las páginas ya registradas: no descubre empresas.

## Ranking e informe

- **Estrellas (0 a 5)**: se calculan en `wikirobot/perfil.py` con reconocimiento, uso real, autonomía, ficha abierta y si se programa. No se ponen a mano.
- **Empresas destacadas**: las de 2,5 estrellas o más. La app abre mostrando solo esas; el resto se ve con un botón.
- **Contacto**: campo opcional `contacto_url` de cada empresa. Si falta, el botón abre el sitio oficial.
- **Informe**: en Comparar, resumen en pantalla y descarga en Word (`wikirobot/informe.py`), con conclusiones calculadas de las cifras publicadas.

## Exportar a Excel

Desde la ficha, el comparador, Explorar (respeta los filtros), cada empresa y el directorio.

## Claves (opcionales)

Copia `.env.example` a `.env`. La app funciona sin ninguna.

- `GROQ_API_KEY`: solo para el actualizador y su botón. En la guía con IA cada visitante usa la suya, que vive en su sesión.
- `CLAVE_ACTUALIZAR`: contraseña del botón «Actualizar» cuando la app está publicada. Sin ella, ahí no aparece.
- `NOTEBOOKLM_URL`: enlace a un cuaderno público, para mostrar el botón «Preguntar en el cuaderno».
