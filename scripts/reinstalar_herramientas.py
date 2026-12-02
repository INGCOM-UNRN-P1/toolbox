#!/usr/bin/env python3
"""Reinstala localmente todas las herramientas de este directorio, desde sus clones.

- Python: cada repositorio con `[project.scripts]` en su pyproject.toml se instala con
  `uv tool install --force --editable <repo>[extras]`. Los extras son los que la herramienta ya
  tiene instalados (del recibo de uv); si no está instalada, `ecosistema` cuando lo declara.
  Editable: los cambios en el código se ven sin reinstalar. Hace falta reinstalar cuando cambian
  las dependencias, los extras o los comandos que expone.
- Rust: cada repositorio con Cargo.toml instala sus crates con `src/main.rs` (en la raíz o en
  `crates/*`) con `cargo install --path <crate> --locked` (jonesy).

Las dependencias del ecosistema (yutani, brett, daedalus…) siguen viniendo de las referencias git
fijadas en cada pyproject.toml, no de los clones locales.

Uso:
    ./reinstalar_herramientas.py                 # todas las que ya están instaladas
    ./reinstalar_herramientas.py bishop jonesy   # sólo esas (por carpeta o por nombre del paquete)
    ./reinstalar_herramientas.py --lista         # qué haría, sin instalar nada
    ./reinstalar_herramientas.py --nuevas --completo

Opciones:
    --lista            muestra los comandos sin correrlos
    --nuevas           instala también las herramientas Python que hoy no están instaladas con uv
                       (sin esto se saltean: yutani, por ejemplo, es una biblioteca)
    --completo         reinstala también todas las dependencias (`--reinstall`), no sólo el paquete
    --sin-rust         sólo las herramientas Python
    --sin-python       sólo las herramientas Rust
"""

from __future__ import annotations

import argparse
import shutil
import subprocess
import sys
import time
import tomllib
from dataclasses import dataclass, field
from pathlib import Path

CATEGORIAS_RAIZ = {"c", "python", "java", "docente", "comun"}
IGNORAR_CARPETAS = {"node_modules", "__pycache__", "_build", ".venv"}
RAIZ = next(
    (p for p in Path(__file__).resolve().parents if any((p / c).is_dir() for c in CATEGORIAS_RAIZ)),
    Path(__file__).resolve().parents[4],
)


@dataclass
class Herramienta:
    carpeta: Path
    nombre: str
    tipo: str  # "python" o "rust"
    extras: list[str] = field(default_factory=list)
    crates: list[Path] = field(default_factory=list)
    instalada: bool = False

    def comandos(self, completo: bool) -> list[list[str]]:
        if self.tipo == "rust":
            return [["cargo", "install", "--path", str(c), "--locked"] for c in self.crates]
        destino = str(self.carpeta) + (f"[{','.join(self.extras)}]" if self.extras else "")
        reinstalar = ["--reinstall"] if completo else ["--reinstall-package", self.nombre]
        return [["uv", "tool", "install", "--force", *reinstalar, "--editable", destino]]


def dir_herramientas_uv() -> Path | None:
    try:
        salida = subprocess.run(["uv", "tool", "dir"], capture_output=True, text=True, check=True).stdout
    except (OSError, subprocess.CalledProcessError):
        return None
    return Path(salida.strip())


def extras_instalados(dir_uv: Path | None, nombre: str) -> list[str] | None:
    """Los extras con los que está instalada la herramienta, o None si no está instalada."""
    recibo = dir_uv / nombre / "uv-receipt.toml" if dir_uv else None
    if recibo is None or not recibo.is_file():
        return None
    datos = tomllib.loads(recibo.read_text(encoding="utf-8"))
    for requisito in datos.get("tool", {}).get("requirements", []):
        if requisito.get("name") == nombre:
            return list(requisito.get("extras", []))
    return []


def _carpetas_candidatas() -> list[Path]:
    candidatas: list[Path] = []
    for p in sorted(RAIZ.iterdir()):
        if not p.is_dir() or p.name.startswith(".") or p.name in IGNORAR_CARPETAS:
            continue
        if p.name in CATEGORIAS_RAIZ:
            for sub in sorted(p.iterdir()):
                if not sub.is_dir() or sub.name.startswith(".") or sub.name in IGNORAR_CARPETAS:
                    continue
                for repo in sorted(sub.iterdir()):
                    if repo.is_dir() and not repo.name.startswith(".") and repo.name not in IGNORAR_CARPETAS:
                        candidatas.append(repo)
        else:
            candidatas.append(p)
    return candidatas


def descubrir() -> list[Herramienta]:
    dir_uv = dir_herramientas_uv()
    encontradas = []
    for carpeta in _carpetas_candidatas():
        pyproject = carpeta / "pyproject.toml"
        if pyproject.is_file():
            proyecto = tomllib.loads(pyproject.read_text(encoding="utf-8")).get("project", {})
            if proyecto.get("name") and proyecto.get("scripts"):
                nombre = proyecto["name"]
                declarados = (proyecto.get("optional-dependencies") or {}).keys()
                previos = extras_instalados(dir_uv, nombre)
                if previos is None:
                    extras = ["ecosistema"] if "ecosistema" in declarados else []
                else:
                    extras = [e for e in previos if e in declarados]
                encontradas.append(Herramienta(carpeta, nombre, "python", extras, instalada=previos is not None))
        if (carpeta / "Cargo.toml").is_file():
            crates = [c for c in [carpeta, *sorted((carpeta / "crates").glob("*"))]
                      if (c / "src" / "main.rs").is_file() and (c / "Cargo.toml").is_file()]
            if crates:
                encontradas.append(Herramienta(carpeta, carpeta.name, "rust", crates=crates))
    return encontradas


def main() -> int:
    parser = argparse.ArgumentParser(description="Reinstala localmente las herramientas de este directorio.")
    parser.add_argument("nombres", nargs="*", help="carpetas o paquetes a reinstalar (por defecto, todas)")
    parser.add_argument("--lista", action="store_true", help="mostrar los comandos sin correrlos")
    parser.add_argument("--nuevas", action="store_true",
                        help="instalar también las herramientas Python que hoy no están instaladas con uv")
    parser.add_argument("--completo", action="store_true", help="reinstalar también todas las dependencias")
    parser.add_argument("--sin-rust", action="store_true", help="sólo las herramientas Python")
    parser.add_argument("--sin-python", action="store_true", help="sólo las herramientas Rust")
    args = parser.parse_args()

    herramientas = descubrir()
    if args.nombres:
        pedidos = set(args.nombres)
        herramientas = [
            h for h in herramientas
            if h.carpeta.name in pedidos
            or h.nombre in pedidos
            or h.carpeta.relative_to(RAIZ).as_posix() in pedidos
        ]
        conocidos = (
            {h.carpeta.name for h in herramientas}
            | {h.nombre for h in herramientas}
            | {h.carpeta.relative_to(RAIZ).as_posix() for h in herramientas}
        )
        desconocidos = pedidos - conocidos
        if desconocidos:
            print(f"No encontré: {', '.join(sorted(desconocidos))}", file=sys.stderr)
            return 2
    if not args.nuevas and not args.nombres:
        nuevas = [h.carpeta.name for h in herramientas if h.tipo == "python" and not h.instalada]
        if nuevas:
            print(f"Sin instalar (se saltean; --nuevas las suma): {', '.join(nuevas)}")
        herramientas = [h for h in herramientas if h.tipo == "rust" or h.instalada]
    if args.sin_rust:
        herramientas = [h for h in herramientas if h.tipo != "rust"]
    if args.sin_python:
        herramientas = [h for h in herramientas if h.tipo != "python"]

    faltan = {"python": "uv", "rust": "cargo"}
    for tipo, programa in faltan.items():
        if any(h.tipo == tipo for h in herramientas) and shutil.which(programa) is None and not args.lista:
            print(f"Falta {programa} en el PATH: no puedo instalar las herramientas {tipo}.", file=sys.stderr)
            return 1

    fallidas: list[str] = []
    inicio = time.monotonic()
    for i, h in enumerate(herramientas, 1):
        detalle = f" [{', '.join(h.extras)}]" if h.extras else ""
        nueva = "" if h.instalada or h.tipo == "rust" else " (nueva)"
        print(f"\n[{i}/{len(herramientas)}] {h.carpeta.name} ({h.tipo}){detalle}{nueva}", flush=True)
        for comando in h.comandos(args.completo):
            print("  $ " + " ".join(comando), flush=True)
            if args.lista:
                continue
            if subprocess.run(comando, cwd=h.carpeta, check=False).returncode != 0:
                fallidas.append(h.carpeta.name)
                break

    if args.lista:
        return 0
    segundos = time.monotonic() - inicio
    duracion = f"{segundos:.0f} s" if segundos < 90 else f"{segundos / 60:.1f} min"
    print(f"\n{len(herramientas) - len(fallidas)} de {len(herramientas)} reinstaladas en {duracion}.")
    if fallidas:
        print("Fallaron: " + ", ".join(fallidas), file=sys.stderr)
        return 1
    return 0


if __name__ == "__main__":
    sys.exit(main())
