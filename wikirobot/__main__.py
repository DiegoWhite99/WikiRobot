"""python -m wikirobot construir | actualizar [--simular] [--empresa ID] | enlaces [--todos] | estado | exportar CARPETA"""
from __future__ import annotations

import argparse
import sys
from pathlib import Path

from .config import cargar_config
from .construir import DatosInvalidos, asegurar, construir


def main() -> int:
    p = argparse.ArgumentParser(prog="python -m wikirobot", description="Biblioteca de robots")
    s = p.add_subparsers(dest="orden", required=True)
    s.add_parser("construir", help="valida data/ y compila wikirobot.db")
    a = s.add_parser("actualizar", help="revisa las fuentes y propone cambios en data/")
    a.add_argument("--simular", action="store_true", help="no escribe nada")
    a.add_argument("--empresa", help="solo esta empresa (id)")
    e = s.add_parser("enlaces", help="revisa páginas, imágenes y videos")
    e.add_argument("--todos", action="store_true")
    s.add_parser("estado", help="resumen de la biblioteca")
    x = s.add_parser("exportar", help="paquete Markdown para NotebookLM")
    x.add_argument("carpeta", type=Path)
    args = p.parse_args()
    try:
        if args.orden == "construir":
            print("Base compilada:", ", ".join(f"{n} {t}" for t, n in construir().items()))
        elif args.orden == "actualizar":
            from .actualizador import actualizar

            print(actualizar(cargar_config(), simular=args.simular, empresa=args.empresa).markdown())
        elif args.orden == "enlaces":
            from .enlaces import revisar

            print("Enlaces:", ", ".join(f"{k} {v}" for k, v in revisar(todos=args.todos).items()))
        else:
            from .consultas import abrir

            asegurar()
            b = abrir()
            if args.orden == "estado":
                print(f"{len(b.empresas)} empresas · {len(b.robots)} robots · {len(b.specs)} datos · {len(b.videos)} videos · "
                      f"{len(b.proyectos)} proyectos · compilada {b.meta['construida']} UTC")
            else:
                from .exportar import paquete

                args.carpeta.mkdir(parents=True, exist_ok=True)
                archivos = paquete(b)
                for nombre, texto in archivos.items():
                    (args.carpeta / nombre).write_text(texto, encoding="utf-8")
                print(f"{len(archivos)} archivos en {args.carpeta}")
    except DatosInvalidos as error:
        print(error, file=sys.stderr)
        return 1
    return 0


if __name__ == "__main__":
    sys.exit(main())
