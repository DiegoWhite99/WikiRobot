"""Lectura de la biblioteca: filtros, fichas y comparador. No depende de Streamlit."""
from __future__ import annotations

import json
import re
import sqlite3
import unicodedata
from dataclasses import dataclass

import pandas as pd

from . import db
from .perfil import MEDIOS, SECTOR_DE_CATEGORIA, SECTOR_DE_TIPO, estrellas, medios, programable, puntos, tecnologias
from .unidades import CLAVES, GRUPOS
from .unidades import mostrar_numero as n

NO_PUBLICADO = "No publicado"
SIN_PAIS = "Sin confirmar"
# Lo que se espera de cualquier ficha: si falta se dice, y con esto se mide la cobertura de cada fabricante.
ESENCIALES = ["altura", "peso", "velocidad", "carga", "autonomia", "tiempo_carga", "proteccion", "sensores", "precio"]
# Un brazo o un humanoide publica su carga «por brazo»: cuenta para el dato esencial y para el filtro.
EQUIVALENTES = {"carga": ("carga", "carga_brazo", "carga_bandeja"), "velocidad": ("velocidad", "velocidad_camara"),
                "sensores": ("sensores", "navegacion"), "altura": ("altura", "dimensiones")}


def _comparable(v: str) -> str:
    """Misma escritura para «-20℃~55℃», «-20°C to 55°C» y «-20 °C ~ 55 °C»."""
    v = re.sub(r"\s+to\s+|\s*[–—]\s*", "~", v.replace("℃", "°C"))
    return re.sub(r"\s+", "", v).lower()


def normal(texto) -> str:
    """Minúsculas y sin tildes."""
    t = unicodedata.normalize("NFKD", str(texto or ""))
    return "".join(c for c in t if not unicodedata.combining(c)).lower().strip()


# Palabras que no distinguen un robot de otro: «robots de Colombia» debe buscar «Colombia».
_VACIAS = {"robot", "robots", "robotica", "empresa", "empresas", "de", "del", "en", "la", "las", "el", "los", "para", "con", "y", "que"}


@dataclass
class Resultado:
    robots: pd.DataFrame
    sin_dato: pd.DataFrame  # cumplen todo lo demás, pero el fabricante no publica la cifra pedida


class Biblioteca:
    def __init__(self, con: sqlite3.Connection):
        def t(sql: str) -> pd.DataFrame:
            d = pd.read_sql_query(sql, con)
            return d.astype(object).where(d.notna(), None)

        self.meta = dict(con.execute("SELECT clave, valor FROM meta").fetchall())
        self.paises = t("SELECT * FROM paises ORDER BY nombre")
        self.entornos = t("SELECT * FROM entornos ORDER BY orden")
        self.fuentes = t("SELECT * FROM fuentes").set_index("id", drop=False)
        self.placas = t("SELECT * FROM placas ORDER BY orden")
        self.placa_specs = t("SELECT * FROM placa_specs")
        self.videos = t("SELECT * FROM videos ORDER BY CASE tipo WHEN 'terreno' THEN 0 WHEN 'demostracion' THEN 1 ELSE 2 END, id")
        self.robot_entornos = t("SELECT re.*, e.nombre, e.icono FROM robot_entornos re JOIN entornos e ON e.id=re.entorno ORDER BY re.rowid")
        self.specs = t("SELECT * FROM specs ORDER BY id")
        self.empresas = t("SELECT e.*, p.nombre pais_nombre, p.bandera FROM empresas e LEFT JOIN paises p ON p.codigo=e.pais "
                          "ORDER BY e.nombre COLLATE NOCASE")
        self.directorio = t("SELECT d.*, p.nombre pais_nombre FROM directorio d JOIN paises p ON p.codigo=d.pais ORDER BY d.nombre COLLATE NOCASE")
        self.directorio["sector"] = self.directorio["categoria"].map(SECTOR_DE_CATEGORIA)
        self.directorio["_busca"] = [normal(f"{f['nombre']} {f['productos'] or ''} {f['categoria']} {f['pais_nombre']} {f['ciudad'] or ''}")
                                     for _, f in self.directorio.iterrows()]
        self.proyecto_placas = t("SELECT pp.*, p.nombre FROM proyecto_placas pp JOIN placas p ON p.id=pp.placa")
        self.empresas["pais_nombre"] = self.empresas["pais_nombre"].fillna(SIN_PAIS)
        self.empresas["bandera"] = self.empresas["bandera"].fillna("🏳️")

        # Orden: con video en terreno real y ficha más completa primero.
        r = t("SELECT * FROM robots")
        e = self.empresas.set_index("id")
        r["empresa_nombre"] = r["empresa"].map(e["nombre"])
        r["pais"] = r["empresa"].map(e["pais"])
        r["pais_nombre"], r["bandera"] = r["empresa"].map(e["pais_nombre"]), r["empresa"].map(e["bandera"])
        r["nivel_txt"] = r["agentico"].map(lambda n: db.NIVELES[n][1])
        r["nivel_icono"] = r["agentico"].map(lambda n: db.NIVELES[n][0])
        ent = self.robot_entornos.groupby("robot")
        r["entornos"] = r["id"].map(ent["entorno"].apply(list))
        r["entornos_txt"] = r["id"].map(ent["nombre"].apply(", ".join))
        r["usos"] = r["id"].map(ent["uso"].apply(lambda s: " ".join(x for x in s if x)))
        terreno = self.videos[self.videos["tipo"] == "terreno"].groupby("robot").size()
        r["en_terreno"] = r["id"].map(terreno).astype(float).fillna(0).astype(int)
        r["n_videos"] = r["id"].map(self.videos.groupby("robot").size()).astype(float).fillna(0).astype(int)
        mayor = self.specs.assign(v=pd.to_numeric(self.specs["maximo"]).combine_first(pd.to_numeric(self.specs["minimo"])))
        for clave in ("carga", "autonomia"):
            claves = EQUIVALENTES.get(clave, (clave,))
            r[clave + "_num"] = r["id"].map(mayor[mayor["clave"].isin(claves)].groupby("robot")["v"].max())
        publicadas = self.specs.groupby("robot")["clave"].apply(set).to_dict()
        r["cobertura"] = r["id"].map(lambda i: sum(
            any(c in publicadas.get(i, ()) for c in EQUIVALENTES.get(k, (k,))) for k in ESENCIALES) / len(ESENCIALES))
        r["sector"] = r["tipo"].map(SECTOR_DE_TIPO)
        self.aguas = t("SELECT * FROM aguas")
        declaradas = self.aguas.groupby("robot")["medio"].agg(set).to_dict()
        r["medios"] = [medios(f, declaradas.get(f["id"], ())) for _, f in r.iterrows()]
        r["medios_txt"] = [", ".join(MEDIOS[m][1] for m in x) or NO_PUBLICADO for x in r["medios"]]
        self.oportunidades = [json.loads(x) for x in t("SELECT contenido FROM oportunidades")["contenido"]]
        self.tecnologias = t("SELECT * FROM tecnologias")
        halladas = self.tecnologias.groupby("robot")["nombre"].agg(set).to_dict()
        por_robot = dict(iter(self.specs.groupby("robot")))
        vacio = self.specs.iloc[0:0]
        prog = [programable(f, por_robot.get(f["id"], vacio)) for _, f in r.iterrows()]
        r["programable"], r["programable_txt"] = [p[0] for p in prog], [p[1] for p in prog]
        r["tecnologias"] = [tecnologias(f, por_robot.get(f["id"], vacio), halladas.get(f["id"], ())) for _, f in r.iterrows()]
        r["tecnologias_txt"] = [", ".join(t) or NO_PUBLICADO for t in r["tecnologias"]]
        self._calificar(r)
        r["estrellas"] = r["empresa"].map(self.empresas.set_index("id")["estrellas"])
        r["_busca"] = r.apply(lambda f: normal(" ".join(str(f[c] or "") for c in (
            "nombre", "familia", "empresa_nombre", "tipo", "resumen", "entornos_txt", "usos", "pais_nombre", "nivel_txt", "medios_txt"))) + " " + normal(" ".join(f["tecnologias"])), axis=1)
        r["_or"] = (r["en_terreno"] > 0).astype(int)
        self.robots = r.sort_values(["estrellas", "_or", "cobertura", "nombre"], ascending=[False, False, False, True]).drop(columns="_or").reset_index(drop=True)
        self.por_id = {f["id"]: f for _, f in self.robots.iterrows()}

        p = t("SELECT p.*, pa.nombre pais_nombre, pa.bandera FROM proyectos p LEFT JOIN paises pa ON pa.codigo=p.pais "
              "ORDER BY p.agentico DESC, p.estrellas DESC")
        pl = self.proyecto_placas.groupby("proyecto")
        p["placas"], p["placas_txt"] = p["id"].map(pl["placa"].apply(list)), p["id"].map(pl["nombre"].apply(", ".join))
        p["nivel_txt"] = p["agentico"].map(lambda n: db.NIVELES[n][1])
        p["nivel_icono"] = p["agentico"].map(lambda n: db.NIVELES[n][0])
        p["prohibe_comercial"] = p["uso_comercial"].map(lambda v: str(v or "").startswith("No"))
        p["_busca"] = p.apply(lambda f: normal(" ".join(str(f[c] or "") for c in (
            "nombre", "resumen", "placas_txt", "nivel_txt", "agentico_evidencia", "pais_nombre"))), axis=1)
        self.proyectos = p

    def _calificar(self, r: pd.DataFrame) -> None:
        """Agrega a cada empresa sus estrellas, el detalle por criterio y su puesto."""
        g = r.groupby("empresa").agg(terreno=("en_terreno", "sum"), nivel=("agentico", "max"), cobertura=("cobertura", "mean"),
                                     robots=("id", "size"), programa=("programable", lambda p: (p == "Sí").any()))
        e = self.empresas
        detalle = [puntos(f["idiomas"], *g.loc[f["id"], ["terreno", "nivel", "cobertura", "programa"]]) if f["id"] in g.index else None for _, f in e.iterrows()]
        e["detalle"], e["estrellas"] = detalle, [None if d is None else estrellas(d) for d in detalle]
        e["n_robots"] = e["id"].map(g["robots"]).fillna(0).astype(int)
        e["sectores"] = e["id"].map(r.groupby("empresa")["sector"].agg(lambda s: list(s.value_counts().index)))
        self.ranking = e[e["estrellas"].notna()].sort_values(["estrellas", "idiomas", "n_robots", "nombre"], ascending=[False, False, False, True]).reset_index(drop=True)

    # ---------- filtros ----------
    @staticmethod
    def _contiene(serie: pd.Series, texto: str) -> pd.Series:
        ok = pd.Series(True, index=serie.index)
        palabras = [p for p in re.findall(r"[^\s,;]+", normal(texto)) if p not in _VACIAS] or normal(texto).split()
        for palabra in palabras:
            formas = {palabra, *(palabra[:-len(f)] for f in ("es", "s") if palabra.endswith(f) and len(palabra) - len(f) >= 4)}  # «drones» → «dron»
            ok &= serie.map(lambda t: any(f in t for f in formas)).astype(bool)
        return ok

    def filtrar_directorio(self, texto: str = "", paises=None, categorias=None) -> pd.DataFrame:
        d = self.directorio
        d = d[self._contiene(d["_busca"], texto)]
        if paises:
            d = d[d["pais_nombre"].isin(paises)]
        return d[d["sector"].isin(categorias)] if categorias else d

    def filtrar(self, texto: str = "", entornos=None, tipos=None, empresas=None, paises=None, niveles=None, nivel_min: int = 0,
                carga_min: float = 0, autonomia_min: float = 0, solo_terreno: bool = False, sectores=None,
                estrellas_min: float = 0, solo_programables: bool = False, terrenos=None) -> Resultado:
        d = self.robots
        if texto.strip():
            d = d[self._contiene(d["_busca"], texto)]
        if entornos:
            d = d[d["entornos"].map(lambda e: bool(set(e) & set(entornos)))]
        if terrenos:
            d = d[d["medios"].map(lambda m: bool(set(m) & set(terrenos)))]
        for columna, elegidos in (("tipo", tipos), ("sector", sectores), ("empresa", empresas), ("pais_nombre", paises), ("agentico", niveles)):
            if elegidos:
                d = d[d[columna].isin(elegidos)]
        if nivel_min:
            d = d[d["agentico"] >= nivel_min]
        if estrellas_min:
            d = d[d["estrellas"] >= estrellas_min]
        if solo_programables:
            d = d[d["programable"] == "Sí"]
        if solo_terreno:
            d = d[d["en_terreno"] > 0]
        cumple, falta = pd.Series(True, index=d.index), pd.Series(False, index=d.index)
        for columna, minimo in (("carga_num", carga_min), ("autonomia_num", autonomia_min)):
            if minimo:
                vacio = d[columna].isna()
                cumple &= vacio | (d[columna] >= minimo)
                falta |= vacio
        return Resultado(d[cumple & ~falta], d[cumple & falta])

    def filtrar_proyectos(self, texto: str = "", placas=None, niveles=None, nivel_min: int = 0, clases=None,
                          solo_comercial: bool = False) -> pd.DataFrame:
        d = self.proyectos
        if texto.strip():
            d = d[self._contiene(d["_busca"], texto)]
        if placas:
            d = d[d["placas"].map(lambda p: bool(set(p) & set(placas)))]
        if niveles:
            d = d[d["agentico"].isin(niveles)]
        if clases:
            d = d[d["clase"].isin(clases)]
        if solo_comercial:
            d = d[~d["prohibe_comercial"]]
        return d[d["agentico"] >= nivel_min]

    # ---------- fichas ----------
    def specs_de(self, robot: str) -> pd.DataFrame:
        d = self.specs[self.specs["robot"] == robot].copy()
        d["grupo"] = d["clave"].map(lambda c: CLAVES[c][0])
        d["etiqueta"] = d["clave"].map(lambda c: CLAVES[c][1])
        orden = {c: i for i, c in enumerate(CLAVES)}
        d["_g"], d["_c"] = d["grupo"].map(GRUPOS.index), d["clave"].map(orden)
        return d.sort_values(["_g", "_c", "id"]).drop(columns=["_g", "_c"])

    def valor(self, robot: str, clave: str) -> str:
        """Todos los valores publicados de un dato, con su condición: «3 h (de pie) · 1.5h+ (caminando)»."""
        d = self.specs[(self.specs["robot"] == robot) & (self.specs["clave"] == clave)]
        return " · ".join(f["valor"] + (f" ({f['condicion']})" if f["condicion"] else "") for _, f in d.iterrows())

    def faltantes(self, robot: str) -> list[str]:
        hay = set(self.specs.loc[self.specs["robot"] == robot, "clave"])
        return [CLAVES[k][1] for k in ESENCIALES if not hay & set(EQUIVALENTES.get(k, (k,)))]

    def comparar(self, ids: list[str]) -> pd.DataFrame:
        """Una fila por dato y una columna por robot. «distinto» marca las filas donde los publicados no coinciden."""
        nombres = {i: f"{self.por_id[i]['nombre']} · {self.por_id[i]['empresa_nombre']}" for i in ids}
        filas = [{"Grupo": "General", "Dato": dato, **{nombres[i]: self.por_id[i][col] for i in ids}} for dato, col in (
            ("Sector", "sector"), ("País", "pais_nombre"), ("Nivel agéntico", "nivel_txt"), ("Terreno", "medios_txt"), ("Dónde se usa", "entornos_txt"),
            ("¿Se programa?", "programable"), ("Tecnologías", "tecnologias_txt"))]
        hay = set(self.specs.loc[self.specs["robot"].isin(ids), "clave"]) | set(ESENCIALES)
        for clave, (grupo, etiqueta, unidad) in CLAVES.items():
            if clave in hay:
                filas.append({"Grupo": grupo, "Dato": etiqueta,
                              **{nombres[i]: self._para_comparar(i, clave, unidad) for i in ids}})
        t = pd.DataFrame(filas)
        t["distinto"] = t[list(nombres.values())].apply(lambda f: len({_comparable(v) for v in f if v != NO_PUBLICADO}) > 1, axis=1)
        return t

    def corto(self, robot: str, clave: str) -> str:
        """Primer valor publicado, en unidades métricas y sin su condición: para las tarjetas."""
        d = self.specs[(self.specs["robot"] == robot) & (self.specs["clave"] == clave)].head(1)
        return "" if d.empty else self._cifra(d.iloc[0], CLAVES[clave][2])

    @staticmethod
    def _cifra(f, unidad: str | None) -> str:
        a, b = f["minimo"], f["maximo"]
        if not unidad or (a is None and b is None):
            return f["valor"]
        # Las unidades grandes se leen mejor en metros.
        k, u = (1000, "m") if unidad == "mm" and max(a or 0, b or 0) >= 1000 else (1, unidad)
        a, b = (None if x is None else x / k for x in (a, b))
        v = f"≥ {n(a)}" if b is None else f"≤ {n(b)}" if a is None else n(a) if a == b else f"{n(a)} a {n(b)}"
        return f"{v}{'' if u == '°' else ' '}{u}"

    def _para_comparar(self, robot: str, clave: str, unidad: str | None) -> str:
        d = self.specs[(self.specs["robot"] == robot) & (self.specs["clave"] == clave)]
        partes = [self._cifra(f, unidad) + (f" ({f['condicion']})" if f["condicion"] else "") for _, f in d.iterrows()]
        return " · ".join(dict.fromkeys(partes)) or NO_PUBLICADO


def abrir(ruta=None) -> Biblioteca:
    con = db.conectar(ruta or db.DB_RUTA)
    try:
        return Biblioteca(con)
    finally:
        con.close()
