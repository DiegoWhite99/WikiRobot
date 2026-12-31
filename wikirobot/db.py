"""Esquema y consultas de wikirobot.db. La base se compila desde data/ (ver construir.py)."""
from __future__ import annotations

import sqlite3
from datetime import datetime, timezone
from pathlib import Path

from .config import DB_RUTA

ESQUEMA = """
CREATE TABLE paises(codigo TEXT PRIMARY KEY, nombre TEXT NOT NULL, bandera TEXT, iso_num INTEGER, lat REAL, lon REAL);
CREATE TABLE entornos(id TEXT PRIMARY KEY, nombre TEXT NOT NULL, icono TEXT, descripcion TEXT, orden INTEGER);
CREATE TABLE empresas(id TEXT PRIMARY KEY, nombre TEXT NOT NULL, pais TEXT REFERENCES paises(codigo), ciudad TEXT,
  pais_fuente TEXT REFERENCES fuentes(id), web TEXT NOT NULL, resumen TEXT, contacto TEXT, contacto_url TEXT, idiomas INTEGER NOT NULL DEFAULT 0, entidad TEXT);
CREATE TABLE directorio(id INTEGER PRIMARY KEY, nombre TEXT NOT NULL, pais TEXT NOT NULL REFERENCES paises(codigo), ciudad TEXT,
  web TEXT NOT NULL, categoria TEXT NOT NULL, productos TEXT, fuente TEXT NOT NULL);
CREATE TABLE fuentes(id TEXT PRIMARY KEY, titulo TEXT NOT NULL, url TEXT, tipo TEXT NOT NULL, consultado TEXT NOT NULL, nota TEXT);
CREATE TABLE robots(id TEXT PRIMARY KEY, empresa TEXT NOT NULL REFERENCES empresas(id), nombre TEXT NOT NULL, familia TEXT,
  tipo TEXT NOT NULL, resumen TEXT NOT NULL, url TEXT NOT NULL, imagen TEXT, nota TEXT,
  agentico INTEGER NOT NULL, agentico_evidencia TEXT NOT NULL, agentico_fuente TEXT NOT NULL REFERENCES fuentes(id));
CREATE TABLE specs(id INTEGER PRIMARY KEY, robot TEXT NOT NULL REFERENCES robots(id), clave TEXT NOT NULL, valor TEXT NOT NULL,
  minimo REAL, maximo REAL, unidad TEXT, condicion TEXT, fuente TEXT NOT NULL REFERENCES fuentes(id));
CREATE TABLE robot_entornos(robot TEXT NOT NULL REFERENCES robots(id), entorno TEXT NOT NULL REFERENCES entornos(id),
  uso TEXT, fuente TEXT NOT NULL REFERENCES fuentes(id), PRIMARY KEY(robot, entorno));
CREATE TABLE tecnologias(robot TEXT NOT NULL REFERENCES robots(id), nombre TEXT NOT NULL,
  fuente TEXT NOT NULL REFERENCES fuentes(id), PRIMARY KEY(robot, nombre));
CREATE TABLE aguas(robot TEXT NOT NULL REFERENCES robots(id), medio TEXT NOT NULL CHECK(medio IN ('mar','dulce')), evidencia TEXT NOT NULL,
  url TEXT NOT NULL, cuidado TEXT, PRIMARY KEY(robot, medio));
CREATE TABLE oportunidades(id TEXT PRIMARY KEY, contenido TEXT NOT NULL);
CREATE TABLE videos(id INTEGER PRIMARY KEY, robot TEXT REFERENCES robots(id), proyecto TEXT REFERENCES proyectos(id),
  titulo TEXT NOT NULL, url TEXT NOT NULL, tipo TEXT NOT NULL, lugar TEXT, autor TEXT NOT NULL, oficial INTEGER NOT NULL);
CREATE TABLE placas(id TEXT PRIMARY KEY, nombre TEXT NOT NULL, familia TEXT, resumen TEXT, ideal TEXT, url TEXT, fuente_nota TEXT, orden INTEGER);
CREATE TABLE placa_specs(placa TEXT NOT NULL REFERENCES placas(id), clave TEXT NOT NULL, valor TEXT NOT NULL);
CREATE TABLE proyectos(id TEXT PRIMARY KEY, nombre TEXT NOT NULL, repo TEXT NOT NULL, clase TEXT NOT NULL, resumen TEXT NOT NULL,
  pais TEXT REFERENCES paises(codigo), agentico INTEGER NOT NULL, agentico_evidencia TEXT NOT NULL,
  licencia_software TEXT, licencia_hardware TEXT, uso_comercial TEXT, materiales TEXT, guia TEXT, costo TEXT, estado TEXT NOT NULL,
  estrellas INTEGER, ultimo_push TEXT, consultado TEXT);
CREATE TABLE proyecto_placas(proyecto TEXT NOT NULL REFERENCES proyectos(id), placa TEXT NOT NULL REFERENCES placas(id), papel TEXT,
  PRIMARY KEY(proyecto, placa));
CREATE TABLE meta(clave TEXT PRIMARY KEY, valor TEXT);
CREATE INDEX ix_specs ON specs(robot, clave);
CREATE INDEX ix_videos ON videos(robot);
"""

NIVELES = {
    0: ("🕹️", "Teleoperado o programado"),
    1: ("🧭", "Autónomo"),
    2: ("💬", "Conversa con IA"),
    3: ("🧠", "Percibe, decide y actúa"),
}
TIPOS_VIDEO = {
    "terreno": ("🌍", "Uso en terreno real"),
    "demostracion": ("🎬", "Demostración"),
    "animacion": ("🖥️", "Animación o render"),
}


def ahora() -> str:
    return datetime.now(timezone.utc).strftime("%Y-%m-%d %H:%M")


def conectar(ruta: Path | str = DB_RUTA) -> sqlite3.Connection:
    con = sqlite3.connect(ruta)
    con.row_factory = sqlite3.Row
    con.execute("PRAGMA foreign_keys = ON")
    return con
