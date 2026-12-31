"""Valida data/*.json y compila wikirobot.db. Si algo falla no se reemplaza la base anterior."""
from __future__ import annotations

import hashlib
import json
import os
import re
import tempfile
from pathlib import Path

from . import db
from .config import DATOS, DB_RUTA
from . import oportunidades
from .unidades import CLAVES, normalizar

RE_ID = re.compile(r"[a-z0-9][a-z0-9-]*")
RE_FECHA = re.compile(r"\d{4}-\d{2}-\d{2}")
TIPOS_FUENTE = {"web", "pdf", "imagen", "documento", "github"}
TIPOS_ROBOT = {"Humanoide", "Cuadrúpedo", "Servicio y recepción", "Reparto", "Limpieza", "Vigilancia", "Desinfección",
               "Móvil autónomo (AMR)", "Brazo", "Manipulador móvil", "Terrestre táctico", "Cámara robótica",
               "Tractor o vehículo agrícola", "Dron", "Médico o quirúrgico", "Exoesqueleto", "Submarino o acuático",
               "Compañía y hogar", "Construcción", "Reparto exterior", "Almacén automatizado"}
CATEGORIAS = {"Industrial", "Móvil y logística", "Servicio", "Humanoide", "Médico", "Agrícola", "Defensa y seguridad", "Dron", "Submarino",
              "Limpieza", "Construcción", "Educación", "Exoesqueleto", "Componentes", "Software", "Maquinaria",
              "Distribuidor o integrador", "Otro"}
CLASES = {"robot", "brazo", "software"}


class DatosInvalidos(Exception):
    def __init__(self, errores: list[str]):
        self.errores = errores
        super().__init__(f"{len(errores)} errores en data/:\n- " + "\n- ".join(errores[:60]))


def huella(datos: Path = DATOS) -> str:
    """Huella de los datos y del código que los compila: si cambia, hay que reconstruir."""
    h = hashlib.sha256()
    aqui = Path(__file__).parent
    for ruta in [*sorted(datos.rglob("*.json")), aqui / "construir.py", aqui / "db.py", aqui / "unidades.py"]:
        h.update(ruta.name.encode())
        h.update(ruta.read_bytes())
    return h.hexdigest()


def leer(datos: Path = DATOS) -> dict:
    def j(ruta: Path):
        try:
            return json.loads(ruta.read_text(encoding="utf-8"))
        except ValueError as e:
            raise DatosInvalidos([f"{ruta.name}: JSON mal escrito ({e})"]) from None

    return {
        "paises": j(datos / "paises.json"), "entornos": j(datos / "entornos.json"), "placas": j(datos / "placas.json"),
        "directorio": j(datos / "directorio.json"), "reconocimiento": j(datos / "reconocimiento.json"),
        "tecnologias": j(datos / "tecnologias.json"), "oportunidades": j(datos / "oportunidades.json"),
        "aguas": j(datos / "aguas.json"),
        "empresas": [(r.stem, j(r)) for r in sorted((datos / "empresas").glob("*.json"))],
        "proyectos": [(r.stem, j(r)) for r in sorted((datos / "proyectos").glob("*.json"))],
    }


def _url(u) -> bool:
    return isinstance(u, str) and re.match(r"https?://[^\s\"'<>]+$", u) is not None


def _sitio(u) -> str:
    """Dominio y ruta, para detectar la misma empresa escrita de dos formas."""
    return re.sub(r"^https?://(www\.)?", "", str(u or "").lower()).rstrip("/")


def _validar_videos(videos, donde: str, err: list[str]) -> None:
    for v in videos:
        if not v.get("titulo") or not v.get("autor"):
            err.append(f"{donde}: video sin título o autor")
        if not _url(v.get("url")):
            err.append(f"{donde}: video con URL inválida ({v.get('url')})")
        if v.get("tipo") not in db.TIPOS_VIDEO:
            err.append(f"{donde}: tipo de video desconocido «{v.get('tipo')}»")
        if not isinstance(v.get("oficial"), bool):
            err.append(f"{donde}: el video debe decir si es oficial (true/false)")
        if v.get("tipo") == "terreno" and not v.get("lugar"):
            err.append(f"{donde}: un video «terreno» debe decir qué lugar muestra")


def validar(d: dict) -> list[str]:
    err: list[str] = []
    paises = {p["codigo"] for p in d["paises"]}
    entornos = {e["id"] for e in d["entornos"]}
    placas = {p["id"] for p in d["placas"]}
    vistos: set[str] = set()

    def unico(clase: str, ident) -> None:
        if not RE_ID.fullmatch(str(ident or "")):
            err.append(f"{clase}: id inválido «{ident}»")
        if (clase, ident) in vistos:
            err.append(f"{clase}: id repetido «{ident}»")
        vistos.add((clase, ident))

    for archivo, e in d["empresas"]:
        unico("empresa", e.get("id"))
        if e.get("id") != archivo:
            err.append(f"{archivo}.json: el id «{e.get('id')}» no coincide con el archivo")
        fuentes = e.get("fuentes", {})
        for k, f in fuentes.items():
            if f.get("tipo") not in TIPOS_FUENTE:
                err.append(f"{archivo}: fuente «{k}» con tipo desconocido")
            if f.get("tipo") == "documento":
                if not f.get("nota"):
                    err.append(f"{archivo}: la fuente «{k}» es un documento y debe decir de dónde salió")
            elif not _url(f.get("url")):
                err.append(f"{archivo}: fuente «{k}» sin URL válida")
            if not RE_FECHA.fullmatch(f.get("consultado", "")) or not f.get("titulo"):
                err.append(f"{archivo}: fuente «{k}» sin título o fecha")
        if not _url(e.get("web")):
            err.append(f"{archivo}: web inválida")
        if e.get("contacto_url") and not _url(e["contacto_url"]):
            err.append(f"{archivo}: página de contacto inválida")
        if e.get("pais"):
            if e["pais"] not in paises:
                err.append(f"{archivo}: país desconocido «{e['pais']}»")
            if e.get("pais_fuente") not in fuentes:
                err.append(f"{archivo}: el país necesita una fuente")
        for r in e.get("robots", []):
            unico("robot", r.get("id"))
            donde = f"{archivo}/{r.get('id')}"
            for campo in ("nombre", "tipo", "resumen", "url"):
                if not r.get(campo):
                    err.append(f"{donde}: falta «{campo}»")
            if r.get("tipo") not in TIPOS_ROBOT:
                err.append(f"{donde}: tipo desconocido «{r.get('tipo')}»")
            if not _url(r.get("url")) or (r.get("imagen") and not _url(r["imagen"])):
                err.append(f"{donde}: URL o imagen inválida")
            a = r.get("agentico") or {}
            if a.get("nivel") not in db.NIVELES or not a.get("evidencia") or a.get("fuente") not in fuentes:
                err.append(f"{donde}: el nivel agéntico necesita nivel, evidencia y fuente")
            if not r.get("entornos"):
                err.append(f"{donde}: sin entornos")
            for en in r.get("entornos", []):
                if en.get("id") not in entornos:
                    err.append(f"{donde}: entorno desconocido «{en.get('id')}»")
                if en.get("fuente") not in fuentes:
                    err.append(f"{donde}: entorno «{en.get('id')}» sin fuente")
            for s in r.get("specs", []):
                if s.get("clave") not in CLAVES:
                    err.append(f"{donde}: dato desconocido «{s.get('clave')}»")
                if not str(s.get("valor", "")).strip():
                    err.append(f"{donde}: «{s.get('clave')}» sin valor")
                if s.get("fuente") not in fuentes:
                    err.append(f"{donde}: «{s.get('clave')}» sin fuente")
            _validar_videos(r.get("videos", []), donde, err)
    conocidas = {_sitio(e.get("web")): a for a, e in d["empresas"]}
    for x in d.get("directorio", []):
        donde, sitio = f"directorio/{x.get('nombre')}", _sitio(x.get("web"))
        if not x.get("nombre") or x.get("categoria") not in CATEGORIAS:
            err.append(f"{donde}: sin nombre o con categoría desconocida «{x.get('categoria')}»")
        if x.get("pais") not in paises:
            err.append(f"{donde}: país desconocido «{x.get('pais')}»")
        if not _url(x.get("web")) or not _url(x.get("fuente")):
            err.append(f"{donde}: necesita web y fuente válidas")
        elif sitio in conocidas:
            err.append(f"{donde}: repetida con «{conocidas[sitio]}» ({sitio})")
        else:
            conocidas[sitio] = x.get("nombre")
    for archivo, p in d["proyectos"]:
        unico("proyecto", p.get("id"))
        if p.get("id") != archivo:
            err.append(f"{archivo}.json: el id no coincide con el archivo")
        for campo in ("nombre", "repo", "resumen", "estado"):
            if not p.get(campo):
                err.append(f"{archivo}: falta «{campo}»")
        if not _url(p.get("repo")):
            err.append(f"{archivo}: repo inválido")
        if p.get("clase") not in CLASES:
            err.append(f"{archivo}: clase desconocida")
        if p.get("pais") and p["pais"] not in paises:
            err.append(f"{archivo}: país desconocido")
        a = p.get("agentico") or {}
        if a.get("nivel") not in db.NIVELES or not a.get("evidencia"):
            err.append(f"{archivo}: el nivel agéntico necesita evidencia")
        if not p.get("placas"):
            err.append(f"{archivo}: sin placas")
        for pl in p.get("placas", []):
            if pl.get("id") not in placas:
                err.append(f"{archivo}: placa desconocida «{pl.get('id')}»")
        _validar_videos(p.get("videos", []), archivo, err)
    acuaticos = {r.get("id") for _, e in d["empresas"] for r in e["robots"] if r.get("tipo") == "Submarino o acuático"}
    for robot, aguas in d["aguas"].items():
        if robot not in acuaticos:
            err.append(f"aguas/{robot}: no es un robot acuático de la biblioteca")
        for medio, a in aguas.items():
            if medio not in ("mar", "dulce") or not a.get("evidencia") or not _url(a.get("url")):
                err.append(f"aguas/{robot}: «{medio}» necesita evidencia y una URL")
    return err + oportunidades.validar(d["oportunidades"], paises, entornos, {r.get("id") for _, e in d["empresas"] for r in e["robots"]},
                                       {p.get("id") for _, p in d["proyectos"]})


def _insertar(con, tabla: str, **campos) -> None:
    con.execute(f"INSERT INTO {tabla}({','.join(campos)}) VALUES({','.join('?' * len(campos))})", list(campos.values()))


def construir(datos: Path = DATOS, ruta: Path = DB_RUTA) -> dict:
    d = leer(datos)
    errores = validar(d)
    if errores:
        raise DatosInvalidos(errores)
    fd, temporal = tempfile.mkstemp(dir=ruta.parent, prefix=ruta.name + ".")
    os.close(fd)
    try:
        con = db.conectar(temporal)
        con.executescript(db.ESQUEMA)
        for p in d["paises"]:
            _insertar(con, "paises", **p)
        for x in d["directorio"]:
            _insertar(con, "directorio", **{k: x.get(k) for k in ("nombre", "pais", "ciudad", "web", "categoria", "productos", "fuente")})
        for o in d["oportunidades"]:
            _insertar(con, "oportunidades", id=o["id"], contenido=json.dumps(o, ensure_ascii=False))
        for i, e in enumerate(d["entornos"]):
            _insertar(con, "entornos", **e, orden=i)
        for i, p in enumerate(d["placas"]):
            specs = p.pop("specs")
            _insertar(con, "placas", **p, orden=i)
            for clave, valor in specs.items():
                _insertar(con, "placa_specs", placa=p["id"], clave=clave, valor=valor)
        for _, e in d["empresas"]:
            pref = e["id"] + ":"
            for k, f in e["fuentes"].items():
                _insertar(con, "fuentes", id=pref + k, titulo=f["titulo"], url=f.get("url"), tipo=f["tipo"],
                          consultado=f["consultado"], nota=f.get("nota"))
            _insertar(con, "empresas", id=e["id"], nombre=e["nombre"], pais=e.get("pais"), ciudad=e.get("ciudad"),
                      pais_fuente=pref + e["pais_fuente"] if e.get("pais") else None, web=e["web"],
                      resumen=e.get("resumen"), contacto=e.get("contacto"),
                      contacto_url=e.get("contacto_url"), idiomas=(d["reconocimiento"].get(e["id"]) or {}).get("idiomas", 0),
                      entidad=(d["reconocimiento"].get(e["id"]) or {}).get("entidad"))
            for r in e["robots"]:
                a = r["agentico"]
                _insertar(con, "robots", id=r["id"], empresa=e["id"], nombre=r["nombre"], familia=r.get("familia"),
                          tipo=r["tipo"], resumen=r["resumen"], url=r["url"], imagen=r.get("imagen"), nota=r.get("nota"),
                          agentico=a["nivel"], agentico_evidencia=a["evidencia"], agentico_fuente=pref + a["fuente"])
                for s in r.get("specs", []):
                    minimo, maximo = normalizar(s["clave"], s["valor"])
                    _insertar(con, "specs", robot=r["id"], clave=s["clave"], valor=s["valor"], minimo=minimo, maximo=maximo,
                              unidad=CLAVES[s["clave"]][2], condicion=s.get("condicion"), fuente=pref + s["fuente"])
                for en in r["entornos"]:
                    _insertar(con, "robot_entornos", robot=r["id"], entorno=en["id"], uso=en.get("uso"), fuente=pref + en["fuente"])
                for nombre, fuente in d["tecnologias"].get(r["id"], {}).items():
                    _insertar(con, "tecnologias", robot=r["id"], nombre=nombre, fuente=pref + fuente)
                for medio, a in d["aguas"].get(r["id"], {}).items():
                    _insertar(con, "aguas", robot=r["id"], medio=medio, evidencia=a["evidencia"], url=a["url"], cuidado=a.get("cuidado"))
                for v in r.get("videos", []):
                    _insertar(con, "videos", robot=r["id"], titulo=v["titulo"], url=v["url"], tipo=v["tipo"],
                              lugar=v.get("lugar"), autor=v["autor"], oficial=int(v["oficial"]))
        for _, p in d["proyectos"]:
            a = p["agentico"]
            _insertar(con, "proyectos", id=p["id"], nombre=p["nombre"], repo=p["repo"], clase=p["clase"], resumen=p["resumen"],
                      pais=p.get("pais"), agentico=a["nivel"], agentico_evidencia=a["evidencia"],
                      **{k: p.get(k) for k in ("licencia_software", "licencia_hardware", "uso_comercial", "materiales", "guia",
                                               "costo", "estado", "estrellas", "ultimo_push", "consultado")})
            for pl in p["placas"]:
                _insertar(con, "proyecto_placas", proyecto=p["id"], placa=pl["id"], papel=pl.get("papel"))
            for v in p.get("videos", []):
                _insertar(con, "videos", proyecto=p["id"], titulo=v["titulo"], url=v["url"], tipo=v["tipo"],
                          lugar=v.get("lugar"), autor=v["autor"], oficial=int(v["oficial"]))
        _insertar(con, "meta", clave="huella", valor=huella(datos))
        _insertar(con, "meta", clave="construida", valor=db.ahora())
        con.commit()
        conteo = {t: con.execute(f"SELECT COUNT(*) FROM {t}").fetchone()[0]
                  for t in ("empresas", "directorio", "robots", "specs", "videos", "proyectos", "placas", "fuentes")}
        con.close()
        os.replace(temporal, ruta)
        return conteo
    finally:
        if os.path.exists(temporal):
            os.unlink(temporal)


def asegurar(datos: Path = DATOS, ruta: Path = DB_RUTA) -> str:
    """Reconstruye la base si falta o si cambió algún JSON. Devuelve la huella vigente."""
    actual = huella(datos)
    if ruta.exists():
        try:
            con = db.conectar(ruta)
            fila = con.execute("SELECT valor FROM meta WHERE clave='huella'").fetchone()
            con.close()
            if fila and fila[0] == actual:
                return actual
        except Exception:  # noqa: BLE001 - base vieja o dañada: se vuelve a compilar
            pass
    construir(datos, ruta)
    return actual
