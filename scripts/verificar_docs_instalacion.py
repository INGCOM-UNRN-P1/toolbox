#!/usr/bin/env python3
"""Verifica que la documentación instale las herramientas de cátedra solo desde git.

21 de los nombres de paquete del ecosistema (ripley, gaff, hal, nostromo, …)
pertenecen en PyPI a proyectos ajenos: una instrucción como
``uv tool install gaff`` instala código de terceros. Este chequeo falla si algún
documento indica instalar una herramienta propia por nombre en lugar de hacerlo
desde su repositorio (``uv tool install git+https://github.com/…`` o
``uv tool install "paquete[extra] @ git+https://…"``).

Uso:
    verificar_docs_instalacion.py [--raiz DIR] [RUTA ...]

Cada RUTA puede ser un archivo o un directorio (se recorre recursivamente). Sin
rutas revisa los repositorios de la raíz. La raíz (por defecto la carpeta que
contiene a p1-tools) es de donde se leen los nombres propios (pyproject.toml).
Sale con 0 si no hay instrucciones inseguras y con 1 si encuentra alguna.
"""

from __future__ import annotations

import re
import sys
import tomllib
from pathlib import Path

# Nombres propios que no aparecen como carpeta con pyproject (alias de scripts).
NOMBRES_EXTRA = {"alucard", "generador-examenes", "gift-linter", "voight", "questions", "moodle-toolbox",
                 "ripley-check", "uatu-audit", "uatu-admin", "mother", "yutani", "sulaco"}

INSTALADORES = r"(?:uv\s+tool\s+install|uvx|pipx\s+install|pip3?\s+install|uv\s+pip\s+install|uv\s+add)"
# La ruta de la máquina de alguien (`uv tool install --editable /home/<usuario>/dev/tools/gaff`) no
# existe en otra; desde un clon sirve una ruta relativa (`uv tool install --editable .`).
RUTA_LOCAL = re.compile(
    rf"{INSTALADORES}(?:\s+-{{1,2}}[\w-]+)*\s+[\"']?(?P<ruta>(?:/home/|/Users/|~/|[A-Za-z]:\\Users\\)\S*)",
    re.IGNORECASE,
)
EXTENSIONES = {".md", ".sh", ".ps1", ".bat", ".txt", ".rst", ".yml", ".yaml"}
EXCLUIR_PARTES = {".git", ".venv", "node_modules", "_build", "historico", ".docs_backup", "revision", "build", "dist"}
# qol.md y CHANGELOG.md son historia; publicar.md describe un flujo de PyPI no vigente.
EXCLUIR_ARCHIVOS = {"qol.md", "CHANGELOG.md", "publicar.md"}


def nombres_propios(raiz: Path) -> set[str]:
    """Nombres de paquete y de ejecutable de las herramientas del ecosistema."""
    nombres = set(NOMBRES_EXTRA)
    for patron in ("*/pyproject.toml", "*/*/*/pyproject.toml"):
        for pyproject in raiz.glob(patron):
            try:
                datos = tomllib.loads(pyproject.read_text(encoding="utf-8"))
            except (OSError, tomllib.TOMLDecodeError):
                continue
            proyecto = datos.get("project", {})
            if proyecto.get("name"):
                nombres.add(proyecto["name"].lower())
            nombres.update(s.lower() for s in proyecto.get("scripts", {}))
            nombres.add(pyproject.parent.name.lower())
    return nombres


def patron_inseguro(nombres: set[str]) -> re.Pattern[str]:
    alternativas = "|".join(sorted((re.escape(n) for n in nombres), key=len, reverse=True))
    # instalador, opciones sueltas (no --from), comillas opcionales, nombre propio
    # con extras opcionales, y que NO siga una referencia directa "@ git+".
    return re.compile(
        rf"{INSTALADORES}(?:\s+-{{1,2}}(?!-)(?!from\b)[\w-]+(?:[= ][^\s\"']+)?)*\s+[\"']?"
        rf"(?P<nombre>{alternativas})(?:\[[\w,-]+\])?(?![\w./\[-])(?!\s*@\s*git\+)",
        re.IGNORECASE,
    )


def revisar(rutas: list[Path], nombres: set[str]) -> list[str]:
    """Revisa archivos sueltos o directorios completos (recursivamente)."""
    patron = patron_inseguro(nombres)
    hallazgos = []
    for base in rutas:
        candidatos = [base] if base.is_file() else sorted(base.rglob("*"))
        for archivo in candidatos:
            if (not archivo.is_file() or archivo.suffix.lower() not in EXTENSIONES
                    or archivo.name in EXCLUIR_ARCHIVOS
                    or EXCLUIR_PARTES & set(archivo.parts)):
                continue
            try:
                lineas = archivo.read_text(encoding="utf-8", errors="replace").splitlines()
            except OSError:
                continue
            for numero, linea in enumerate(lineas, 1):
                for m in patron.finditer(linea):
                    hallazgos.append(f"{archivo}:{numero}: instala «{m.group('nombre')}» por nombre: {linea.strip()}")
                for m in RUTA_LOCAL.finditer(linea):
                    hallazgos.append(f"{archivo}:{numero}: instala desde una ruta de una máquina "
                                     f"({m.group('ruta')}): {linea.strip()}")
    return hallazgos


def _raiz_por_defecto() -> Path:
    scripts_dir = Path(__file__).resolve().parent
    if str(scripts_dir) not in sys.path:
        sys.path.insert(0, str(scripts_dir))
    try:
        from ecosistema import RAIZ_TOOLS
        return RAIZ_TOOLS
    except Exception:
        return Path(__file__).resolve().parents[2]


def main(argv: list[str]) -> int:
    raiz = _raiz_por_defecto()
    if argv[:1] == ["--raiz"] and len(argv) >= 2:
        raiz = Path(argv[1]).resolve()
        argv = argv[2:]
    directorios = [Path(a).resolve() for a in argv]
    if not directorios:
        scripts_dir = Path(__file__).resolve().parent
        if str(scripts_dir) not in sys.path:
            sys.path.insert(0, str(scripts_dir))
        try:
            from ecosistema import cargar, candidatos_locales
            _, repos = cargar()
            ajenos = {
                (raiz / r.ruta).resolve()
                for r in repos
                if r.estado in ("ajeno", "retirado")
            }
            directorios = [d for d in candidatos_locales(raiz) if d.resolve() not in ajenos]
        except Exception:
            directorios = sorted(p for p in raiz.iterdir() if p.is_dir())
    hallazgos = revisar(directorios, nombres_propios(raiz))
    for h in hallazgos:
        print(h)
    if hallazgos:
        print(f"\n{len(hallazgos)} instrucción(es) instalan herramientas propias por nombre o desde la ruta "
              "de una máquina. Usá `uv tool install git+https://github.com/<org>/<repo>` "
              "o `uv tool install \"paquete[extra] @ git+https://…\"`.", file=sys.stderr)
        return 1
    print("✓ La documentación instala las herramientas propias solo desde git.")
    return 0


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))
