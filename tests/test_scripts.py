"""Tests de los scripts de verificación del ecosistema (scripts/).

Los scripts son la red de seguridad del ecosistema (CI E2E, smoke, fuzz): un
error en ellos oculta regresiones en todas las herramientas. Se prueban con
manifiestos, documentos y ejecutables falsos creados en tmp_path.

Uso: uvx pytest tests
"""

from __future__ import annotations

import json
import os
import stat
import subprocess
import sys
import textwrap
from pathlib import Path

import pytest

SCRIPTS = Path(__file__).resolve().parents[1] / "scripts"
sys.path.insert(0, str(SCRIPTS))  # los scripts se importan como módulos sueltos

import ecosistema  # noqa: E402
import fuzz_subcomandos  # noqa: E402
import readme_generado  # noqa: E402
import verificar_comandos_docs  # noqa: E402
import verificar_contrato_cli  # noqa: E402
import verificar_docs_instalacion  # noqa: E402
import verificar_enlaces_md  # noqa: E402
import verificar_salidas_json  # noqa: E402
import verificar_tono  # noqa: E402

MANIFIESTO = """
[perfiles]
estudiante = "Herramientas del estudiante"

[[repo]]
nombre = "ripley"
tipo = "cli"
estado = "activo"
url = "https://github.com/INGCOM-UNRN-P1/ripley"
paquete = "ripley"
ejecutables = ["ripley"]
perfiles = ["estudiante"]

[[repo]]
nombre = "moodle-toolbox"
tipo = "cli"
estado = "activo"
url = "https://github.com/INGCOM-UNRN/moodle-toolbox"
paquete = "questions"
ejecutables = ["moodle-toolbox"]
extras = ["ai", "ui"]
perfiles = ["estudiante"]
"""


def _manifiesto(tmp_path: Path, texto: str = MANIFIESTO) -> Path:
    ruta = tmp_path / "ecosistema.toml"
    ruta.write_text(textwrap.dedent(texto), encoding="utf-8")
    return ruta


def _ejecutable(carpeta: Path, nombre: str, cuerpo: str) -> Path:
    ruta = carpeta / nombre
    ruta.write_text(f"#!{sys.executable}\nimport sys, json\nargs = sys.argv[1:]\n{textwrap.dedent(cuerpo)}\n",
                    encoding="utf-8")
    ruta.chmod(ruta.stat().st_mode | stat.S_IXUSR)
    return ruta


# --- ecosistema.py -----------------------------------------------------------------------

def test_requisito_git_con_y_sin_extras(tmp_path):
    _, repos = ecosistema.cargar(_manifiesto(tmp_path))
    por_nombre = {r.nombre: r for r in repos}
    assert por_nombre["ripley"].requisito_git() == "git+https://github.com/INGCOM-UNRN-P1/ripley"
    assert por_nombre["moodle-toolbox"].requisito_git() == (
        "questions[ai,ui] @ git+https://github.com/INGCOM-UNRN/moodle-toolbox")


@pytest.mark.parametrize("entrada, mensaje", [
    ('nombre = "x"\ntipo = "cli"\nestado = "activo"\nurl = "u"\npaquete = "x"', "falta `ejecutables`"),
    ('nombre = "x"\ntipo = "cli"\nestado = "activo"\nejecutables = ["x"]\npaquete = "x"', "necesita `url`"),
    ('nombre = "x"\ntipo = "inventado"\nestado = "activo"', "tipo desconocido"),
    ('nombre = "x"\ntipo = "contenido"\nestado = "activo"\nperfiles = ["nadie"]', "perfil desconocido"),
])
def test_manifiesto_invalido(tmp_path, entrada, mensaje):
    ruta = _manifiesto(tmp_path, f'[perfiles]\nestudiante = "e"\n\n[[repo]]\n{entrada}\n')
    with pytest.raises(SystemExit, match=mensaje):
        ecosistema.cargar(ruta)


@pytest.mark.parametrize("matriz, mensaje", [
    ('ripley = "main"', "«main» no es un tag"),
    ('ripley = "4591509"', "«4591509» no es un tag"),
    ('nadie = "v1.0.0"', "«nadie» no es un repo"),
])
def test_la_matriz_del_cuatrimestre_no_admite_refs_mutables(tmp_path, matriz, mensaje):
    """Ola 11: el CI rechaza una matriz que fija una rama o un commit abreviado."""
    ruta = _manifiesto(tmp_path, MANIFIESTO + f'\n[cuatrimestres."2027-1"]\n{matriz}\n')
    with pytest.raises(SystemExit, match=mensaje):
        ecosistema.cargar(ruta)


def test_la_matriz_admite_tags_y_commits_completos(tmp_path):
    ruta = _manifiesto(tmp_path, 'cuatrimestre_vigente = "2027-A.0"\n' + MANIFIESTO
                       + '\n[cuatrimestres."2027-A.0"]\nripley = "2027-A.0"\n'
                       + 'moodle-toolbox = "0123456789abcdef0123456789abcdef01234567"\n')
    _, repos = ecosistema.cargar(ruta)
    assert len(repos) == 2
    with pytest.raises(SystemExit, match="cuatrimestre_vigente = 2030-A.0"):
        ecosistema.cargar(_manifiesto(tmp_path, 'cuatrimestre_vigente = "2030-A.0"\n' + MANIFIESTO))
    with pytest.raises(SystemExit, match="ref = «develop»"):
        ecosistema.cargar(_manifiesto(tmp_path, MANIFIESTO + 'ref = "develop"\n'))


def test_instalar_local_reconstruye_el_paquete(tmp_path, capsys):
    """Sin --reinstall-package, uv reutiliza la rueda cacheada y se prueba código viejo."""
    codigo = ecosistema.main(["--manifiesto", str(_manifiesto(tmp_path)), "instalar", "--local", "/raiz", "--simular"])
    salida = capsys.readouterr().out
    assert codigo == 0
    assert "uv tool install --reinstall-package ripley /raiz/ripley" in salida
    assert "--reinstall-package questions" in salida


def test_repos_retirados_no_se_clonan_ni_se_instalan(tmp_path, capsys):
    manifiesto = MANIFIESTO + textwrap.dedent("""
        [[repo]]
        nombre = "esper"
        url = "https://github.com/INGCOM-UNRN-P1/esper"
        tipo = "cli"
        paquete = "esper"
        ejecutables = ["esper"]
        perfiles = ["estudiante"]
        estado = "retirado"
        """)
    ruta = str(_manifiesto(tmp_path, manifiesto))
    ecosistema.main(["--manifiesto", ruta, "listar", "--formato", "clonar"])
    ecosistema.main(["--manifiesto", ruta, "listar", "--formato", "requisito"])
    salida = capsys.readouterr().out
    assert "ripley" in salida and "esper" not in salida


def test_binarios_se_clonan_pero_no_se_instalan_con_uv(tmp_path, capsys):
    """jonesy (Rust) se distribuye en los releases del repo: se clona, pero no es un requisito de uv."""
    manifiesto = MANIFIESTO + textwrap.dedent("""
        [[repo]]
        nombre = "jonesy"
        url = "https://github.com/INGCOM-UNRN-P1/jonesy"
        tipo = "binario"
        ejecutables = ["jonesy"]
        perfiles = ["estudiante"]
        estado = "activo"
        """)
    ruta = str(_manifiesto(tmp_path, manifiesto))
    ecosistema.main(["--manifiesto", ruta, "listar", "--formato", "clonar"])
    clonar = capsys.readouterr().out
    ecosistema.main(["--manifiesto", ruta, "listar", "--formato", "requisito"])
    requisitos = capsys.readouterr().out
    assert "jonesy" in clonar and "jonesy" not in requisitos


@pytest.mark.parametrize("igual", [True, False])
def test_verificar_compara_la_copia_del_manifiesto_de_mother(tmp_path, capsys, igual):
    """N-ECO-25: la copia que mother incluye quedó con sulaco y corpus `sin-publicar`."""
    ruta = _manifiesto(tmp_path)
    raiz = tmp_path / "tools"
    copia = raiz / "mother" / "src" / "mother" / "ecosistema.toml"
    copia.parent.mkdir(parents=True)
    copia.write_bytes(ruta.read_bytes() if igual else ruta.read_bytes() + b"# vieja\n")
    codigo = ecosistema.main(["--manifiesto", str(ruta), "verificar", "--raiz", str(raiz)])
    salida = capsys.readouterr().out
    assert ("la copia incluida" in salida) is not igual
    assert codigo == (0 if igual else 1)


def test_repos_sin_publicar_no_se_clonan(tmp_path, capsys):
    manifiesto = MANIFIESTO + textwrap.dedent("""
        [[repo]]
        nombre = "yutani"
        url = "https://github.com/INGCOM-UNRN-P1/yutani"
        tipo = "biblioteca"
        paquete = "yutani"
        estado = "sin-publicar"
        """)
    ecosistema.main(["--manifiesto", str(_manifiesto(tmp_path, manifiesto)), "listar", "--formato", "clonar"])
    salida = capsys.readouterr().out
    assert "ripley" in salida and "yutani" not in salida


def test_instalar_desde_git_nunca_por_nombre(tmp_path, capsys):
    ecosistema.main(["--manifiesto", str(_manifiesto(tmp_path)), "instalar", "--simular"])
    for linea in capsys.readouterr().out.splitlines():
        assert "git+https://" in linea


def test_las_urls_del_pyproject_apuntan_al_repositorio_del_manifiesto():
    proyecto = {"urls": {"Homepage": "https://github.com/INGCOM-UNRN/deckard",
                         "Repository": "https://github.com/INGCOM-UNRN/deckard.git",
                         "Documentación": "https://deckard.readthedocs.io"}}
    assert ecosistema.revisar_urls(proyecto, "https://github.com/INGCOM-UNRN/deckard") == []
    proyecto["urls"]["Issues"] = "https://github.com/INGCOM-UNRN-P1/deckard/issues"  # un repo que no existe
    (problema,) = ecosistema.revisar_urls(proyecto, "https://github.com/INGCOM-UNRN/deckard")
    assert "INGCOM-UNRN-P1/deckard/issues" in problema


# --- verificar_docs_instalacion.py ----------------------------------------------------------

@pytest.mark.parametrize("linea, insegura", [
    ("uv tool install ripley", True),
    ("pipx install ripley", True),
    ("uv tool install --force ripley", True),
    ("uv tool install git+https://github.com/INGCOM-UNRN-P1/ripley", False),
    ('uv tool install "questions[ai] @ git+https://github.com/INGCOM-UNRN/moodle-toolbox"', False),
    ("uv tool install --from git+https://github.com/x/ripley ripley", False),
    ("uv tool install ruff", False),
])
def test_instalacion_por_nombre(linea, insegura):
    patron = verificar_docs_instalacion.patron_inseguro({"ripley", "questions"})
    assert bool(patron.search(linea)) is insegura


@pytest.mark.parametrize("linea, local", [
    ("uv tool install --editable /home/mrtin/dev/tools/gaff", True),
    ("uv tool install --editable ~/dev/tools/gaff", True),
    ("pip install -e C:\\Users\\docente\\gaff", True),
    ("uv tool install --editable .", False),
    ("uv tool install git+https://github.com/INGCOM-UNRN-P1/gaff", False),
])
def test_instalacion_desde_una_ruta_de_una_maquina(tmp_path, linea, local):
    doc = tmp_path / "MANUAL.md"
    doc.write_text(f"```bash\n{linea}\n```\n", encoding="utf-8")
    hallazgos = verificar_docs_instalacion.revisar([doc], {"gaff"})
    assert bool(hallazgos) is local


# --- verificar_enlaces_md.py ----------------------------------------------------------------

def test_enlaces(tmp_path):
    (tmp_path / "existe.md").write_text("# a\n")
    (tmp_path / "capitulo.md").write_text("# c\n")
    md = tmp_path / "doc.md"
    md.write_text(textwrap.dedent("""\
        [bien](existe.md) [ancla](existe.md#seccion) [myst](capitulo) [etiqueta](sec-intro)
        [web](https://example.com) [local](#arriba)
        [absoluto](file:///home/alguien/x.md)
        [roto](falta/archivo.c)
        `[en código](falta.md)`
        ```
        [en bloque](falta2.md)
        ```
        """))
    problemas = verificar_enlaces_md.revisar(md, solo_absolutos=False)
    assert [(tipo, destino) for tipo, _, destino in problemas] == [
        ("absoluto", "file:///home/alguien/x.md"),
        ("roto", "falta/archivo.c"),
    ]
    assert [p[1] for p in problemas] == [3, 4]


def test_enlaces_ignora_dependencias_y_carpetas_ocultas(tmp_path):
    for carpeta in ("node_modules/pkg", ".docs_backup", ".github", "docs"):
        (tmp_path / carpeta).mkdir(parents=True)
        (tmp_path / carpeta / "README.md").write_text("x")
    encontrados = {p.parent.name for p in verificar_enlaces_md.archivos_md(tmp_path)}
    assert encontrados == {".github", "docs"}


# --- verificar_contrato_cli.py y fuzz_subcomandos.py ----------------------------------------

HERRAMIENTA_QUE_CUMPLE = """
if args in (["-h"], ["--help"]):
    print("Usage: falsa [OPTIONS] COMMAND\\n╭─ Commands ─╮\\n│ doctor   Diagnóstico\\n│ analizar Analiza\\n╰────────────╯")
elif args in (["--version"], ["-v"]):
    print("falsa 1.0.0")
elif args == ["doctor", "--help"]:
    print("Usage: falsa doctor [--json]")
elif args[:1] == ["doctor"]:
    informe = {"schema_version": "1.0.0", "herramienta": "falsa", "ok": True, "chequeos": []}
    print(json.dumps(informe) if "--json" in args else "todo bien")
elif args[:1] == ["analizar"]:
    if args[1:] == ["--help"]:
        print("Usage: falsa analizar ARCHIVO")
    elif args[1:] and args[1].endswith(".c"):
        raise ValueError("no se pudo analizar")
else:
    print(f"No such command '{args[0]}'.", file=sys.stderr)
    sys.exit(2)
"""


# La misma herramienta con la ayuda de Typer en español, como las que usan yutani (N-ECO-14).
HERRAMIENTA_EN_ESPANOL = HERRAMIENTA_QUE_CUMPLE.replace("Usage:", "Uso:").replace("Commands", "Comandos").replace(
    "No such command '{args[0]}'.", "No existe el comando '{args[0]}'.")


@pytest.fixture
def herramienta_falsa(tmp_path, monkeypatch):
    bin_dir = tmp_path / "bin"
    bin_dir.mkdir()
    _ejecutable(bin_dir, "falsa", HERRAMIENTA_QUE_CUMPLE)
    _ejecutable(bin_dir, "falsa-es", HERRAMIENTA_EN_ESPANOL)
    _ejecutable(bin_dir, "incumple", 'print("sin contrato"); sys.exit(0 if args in (["--help"],) else 2)')
    monkeypatch.setenv("PATH", f"{bin_dir}{os.pathsep}{os.environ['PATH']}")
    monkeypatch.setattr(verificar_contrato_cli, "ENTORNO", dict(os.environ))
    monkeypatch.setattr(fuzz_subcomandos, "ENTORNO", dict(os.environ))
    monkeypatch.setattr(verificar_comandos_docs, "ENTORNO", dict(os.environ))
    monkeypatch.setattr(readme_generado, "ENTORNO", dict(os.environ))
    verificar_comandos_docs.subcomandos.cache_clear()
    verificar_comandos_docs.acepta_como_argumento.cache_clear()
    return bin_dir


def test_contrato_cli(herramienta_falsa):
    assert verificar_contrato_cli.verificar("falsa")["cumple"] is True
    resultado = verificar_contrato_cli.verificar("incumple")
    assert resultado["cumple"] is False
    assert resultado["--help"] is True and resultado["-h"] is False


def test_fuzz_descubre_subcomandos_y_detecta_tracebacks(herramienta_falsa, tmp_path, capsys):
    assert fuzz_subcomandos.subcomandos("falsa") == ["doctor", "analizar"]
    salida = tmp_path / "fuzz.json"
    codigo = fuzz_subcomandos.main(["falsa", "--salida", str(salida)])
    assert codigo == 1
    resultados = json.loads(salida.read_text(encoding="utf-8"))
    con_traceback = [r for r in resultados if r["traceback"]]
    assert [(r["comando"], r["args"][0]) for r in con_traceback] == [("analizar", "src/data_structures.c")]
    assert con_traceback[0]["excepcion"] == ["ValueError", "no se pudo analizar"]


def test_fuzz_lista_los_subcomandos_que_aceptan_rutas_inexistentes(herramienta_falsa, tmp_path, capsys):
    """`falsa doctor no_existe_p1.c` sale con 0 (ignora el argumento): se lista para revisarlo."""
    codigo = fuzz_subcomandos.main(["falsa", "--rutas-inexistentes"])
    salida = capsys.readouterr().out
    assert codigo == 1  # por el traceback de `analizar`, no por las rutas
    assert "? falsa doctor no_existe_p1.c → 0" in salida
    assert "aceptan una ruta inexistente: 1" in salida


def test_comandos_citados(herramienta_falsa):
    herramientas = {"falsa"}
    assert verificar_comandos_docs.verificar_linea("falsa analizar main.c", herramientas) is None
    assert verificar_comandos_docs.verificar_linea("otra cosa", herramientas) is None
    error = verificar_comandos_docs.verificar_linea("falsa inexistente", herramientas)
    assert error is not None and "no existe" in error


def test_bloque_con_salida_json_y_codigos_de_salida(herramienta_falsa):
    """N-ECO-09: el bloque generado dice qué comandos aceptan --json y qué significa cada código."""
    repo = readme_generado.Repo(nombre="falsa", tipo="cli", estado="activo", ejecutables=["falsa"])
    texto = readme_generado.bloque(repo)
    json_seccion = texto.split("### Salida JSON", 1)[1].split("###", 1)[0]
    assert "`falsa doctor`." in json_seccion and "`falsa analizar`" not in json_seccion
    assert "El de `doctor --json` lleva `schema_version` y `ok`." in json_seccion
    assert "| `2` | Error de uso: comando, opción o argumento inválido. |" in texto
    propio = readme_generado.bloque(readme_generado.Repo(
        nombre="hardboiled", tipo="cli", estado="activo", ejecutables=["falsa"]))
    assert "| `3` | `run --headless`: el programa cayó en una trampa. |" in propio


def test_ayuda_en_espanol(herramienta_falsa):
    """Con la ayuda de Typer en español (yutani) los subcomandos se siguen viendo: antes se buscaba
    «Commands» y, al no encontrarlo, ninguna cita se verificaba ni se fuzzeaba ningún subcomando."""
    assert verificar_comandos_docs.verificar_linea("falsa-es analizar main.c", {"falsa-es"}) is None
    error = verificar_comandos_docs.verificar_linea("falsa-es inexistente", {"falsa-es"})
    assert error is not None and "no existe" in error
    assert fuzz_subcomandos.subcomandos("falsa-es") == ["doctor", "analizar"]
    assert verificar_contrato_cli.verificar("falsa-es")["cumple"] is True


# --- dependencias entre herramientas (ecosistema.py verificar) -------------------------------

def test_revisar_dependencias_exige_referencias_fijadas():
    sha = "cd3eb998193cd5bd9ea881aa9a0e19f5fe6d9a86"
    proyecto = {
        "dependencies": ["typer>=0.12", f"daedalus @ git+https://github.com/INGCOM-UNRN-P1/daedalus@{sha}"],
        "optional-dependencies": {
            "ecosistema": ["nostromo @ git+https://github.com/INGCOM-UNRN-P1/nostromo@2027-A.0",
                           "yutani @ git+https://github.com/INGCOM-UNRN-P1/yutani@v0.2.0"],
            "flojo": ["gaff @ git+https://github.com/INGCOM-UNRN-P1/gaff",
                      "kaneda @ git+https://github.com/INGCOM-UNRN-P1/kaneda@main"],
        },
    }
    problemas = ecosistema.revisar_dependencias(proyecto)
    assert len(problemas) == 2
    assert all("extra flojo" in p for p in problemas)


HERMANO = 'import sys\nsys.path.insert(0, "../daedalus/src")\n'


@pytest.mark.parametrize("disposicion, pyproject, archivo", [
    ("src", {}, "src/herramienta/core.py"),
    ("rueda de hatch", {"tool": {"hatch": {"build": {"targets": {"wheel": {"packages": ["herramienta"]}}}}}},
     "herramienta/core.py"),
    ("paquete en la raíz", {}, "herramienta/core.py"),
])
def test_revisar_imports_hermanos(tmp_path, disposicion, pyproject, archivo):
    """sys.path.insert en el código instalable, esté o no en src/ (alucarD e idkfa no usan src/)."""
    ruta = tmp_path / archivo
    ruta.parent.mkdir(parents=True)
    (ruta.parent / "__init__.py").write_text("", encoding="utf-8")
    ruta.write_text(HERMANO, encoding="utf-8")
    (tmp_path / "tests").mkdir()
    (tmp_path / "tests" / "__init__.py").write_text(HERMANO, encoding="utf-8")  # los tests no se instalan

    problemas = ecosistema.revisar_imports_hermanos(tmp_path, pyproject)
    assert len(problemas) == 1 and archivo in problemas[0], disposicion

    ruta.write_text("import daedalus\n", encoding="utf-8")
    assert ecosistema.revisar_imports_hermanos(tmp_path, pyproject) == []


# --- política de versiones (ecosistema.py verificar) -----------------------------------------

def test_revisar_versionado(tmp_path):
    repo = tmp_path / "demo"
    (repo / "src" / "demo").mkdir(parents=True)
    proyecto = {"name": "demo", "version": "0.2.0", "license": {"text": "GPL-3.0-or-later"}}
    (repo / "src" / "demo" / "__init__.py").write_text('__version__ = "0.1.0"\n')
    problemas = ecosistema.revisar_versionado(repo, proyecto)
    assert any("LICENSE" in p for p in problemas)
    assert any("CHANGELOG" in p for p in problemas)
    assert any("__version__ = '0.1.0'" in p for p in problemas)

    (repo / "LICENSE").write_text("GPL")
    (repo / "CHANGELOG.md").write_text("# Changelog\n\n## [2026-A.0] - 2026-09-28\n\n## [0.1.0] - 2026-01-01\n")
    (repo / "src" / "demo" / "__init__.py").write_text('__version__ = "2026-A.0"\n')
    proyecto["version"] = "2026-A.0"
    assert ecosistema.revisar_versionado(repo, proyecto) == []

    (repo / "CHANGELOG.md").write_text("# Changelog\n\n## [5.10.1] - 2025-11-06\n")
    assert ecosistema.revisar_versionado(repo, proyecto) == [
        "la última versión del CHANGELOG es 5.10.1 y pyproject dice 2026-A.0"]


def test_revisar_versionado_plugin_con_version_fija(tmp_path):
    repo = tmp_path / "demo"
    (repo / "src" / "demo").mkdir(parents=True)
    (repo / "LICENSE").write_text("GPL")
    (repo / "CHANGELOG.md").write_text("# Changelog\n\n## [0.2.0] - 2026-09-28\n")
    (repo / "src" / "demo" / "ripley_plugin.py").write_text('class P:\n    name = "x"\n    version = "0.1.0"\n')
    proyecto = {"name": "demo", "version": "0.2.0", "license": {"text": "GPL-3.0-or-later"}}
    assert ecosistema.revisar_versionado(repo, proyecto) == [
        "src/demo/ripley_plugin.py declara version = '0.1.0' y pyproject '0.2.0'"]


# --- README: bloque generado (readme_generado.py) --------------------------------------------

def test_readme_generado(herramienta_falsa, tmp_path, capsys):
    """Requisitos por sistema y tabla de comandos desde `--help` (N-ECO-09), idempotente."""
    assert readme_generado.comandos("falsa") == [("doctor", "Diagnóstico"), ("analizar", "Analiza")]
    assert readme_generado.comandos("falsa-es") == readme_generado.comandos("falsa")  # ayuda en español

    manifiesto = MANIFIESTO + textwrap.dedent("""
        [[repo]]
        nombre = "falsa"
        url = "https://github.com/INGCOM-UNRN-P1/falsa"
        tipo = "cli"
        paquete = "falsa"
        ejecutables = ["falsa"]
        perfiles = ["estudiante"]
        sistema = ["gcc", "valgrind"]
        estado = "activo"
        """)
    raiz = tmp_path / "tools"
    (raiz / "falsa").mkdir(parents=True)
    readme = raiz / "falsa" / "README.md"
    readme.write_text("# falsa\n\nPropósito.\n\n## Licencia\n\nGPL\n", encoding="utf-8")
    ruta = str(_manifiesto(tmp_path, manifiesto))
    argumentos = ["--raiz", str(raiz), "--manifiesto", ruta, "falsa"]

    assert readme_generado.main(["verificar", *argumentos]) == 1
    assert readme_generado.main(["actualizar", *argumentos]) == 0
    texto = readme.read_text(encoding="utf-8")
    assert texto.index("## Referencia rápida") < texto.index("## Licencia")  # antes de la licencia
    assert "| `falsa doctor` | Diagnóstico |" in texto and "`sudo apt install valgrind`" in texto
    assert "no existe: usar WSL" in texto  # valgrind en Windows
    assert readme_generado.main(["verificar", *argumentos]) == 0
    assert readme_generado.main(["actualizar", *argumentos]) == 0
    assert readme.read_text(encoding="utf-8") == texto  # idempotente


AYUDA_ARGPARSE = """{uso}: conargparse [-h] [-v] [--repo REPO] {{new,run}} ...

Emulador de prueba.

{argumentos}:
  {{new,run}}
    new                 crea un proyecto
                        nuevo
    run                 ejecuta un ELF

{opciones}:
  -h, --help            {ayuda}
  -v, --version         muestra la versión y sale
  --repo REPO           Ruta del repositorio
  --teacher-key TEACHER_KEY
                        Clave pública docente
"""


@pytest.mark.parametrize("textos", [
    dict(uso="uso", argumentos="argumentos", opciones="opciones", ayuda="muestra esta ayuda y sale"),
    dict(uso="usage", argumentos="positional arguments", opciones="options", ayuda="show this help message and exit"),
])
def test_readme_generado_con_ayuda_de_argparse(tmp_path, monkeypatch, textos):
    """hardboiled y uatu-tools usan argparse: subcomandos después de {…} y opciones de la raíz."""
    bin_dir = tmp_path / "bin"
    bin_dir.mkdir()
    _ejecutable(bin_dir, "conargparse", f"print({AYUDA_ARGPARSE.format(**textos)!r})")
    monkeypatch.setenv("PATH", f"{bin_dir}{os.pathsep}{os.environ['PATH']}")
    monkeypatch.setattr(readme_generado, "ENTORNO", dict(os.environ))
    assert readme_generado.comandos("conargparse") == [("new", "crea un proyecto nuevo"), ("run", "ejecuta un ELF")]
    assert readme_generado.opciones("conargparse") == [
        ("`--repo`", "Ruta del repositorio"),
        ("`--teacher-key`", "Clave pública docente"),
    ]


def test_readme_generado_con_metavar_en_los_subcomandos(tmp_path, monkeypatch):
    """mother nombra la línea de los subcomandos con un metavar (COMANDO) en lugar de {a,b}."""
    bin_dir = tmp_path / "bin"
    bin_dir.mkdir()
    ayuda = AYUDA_ARGPARSE.format(uso="uso", argumentos="argumentos", opciones="opciones",
                                  ayuda="muestra esta ayuda y sale").replace("  {new,run}\n", "  COMANDO\n")
    _ejecutable(bin_dir, "conmetavar", f"print({ayuda!r})")
    monkeypatch.setenv("PATH", f"{bin_dir}{os.pathsep}{os.environ['PATH']}")
    monkeypatch.setattr(readme_generado, "ENTORNO", dict(os.environ))
    assert readme_generado.comandos("conmetavar") == [("new", "crea un proyecto nuevo"), ("run", "ejecuta un ELF")]


def test_readme_generado_sin_modo_terminal_forzado():
    """En GitHub Actions Typer fuerza el modo terminal (GITHUB_ACTIONS) y Rich emite estilos ANSI aunque
    esté NO_COLOR: la referencia del CI salía sin comandos en casi todos los README."""
    entorno = readme_generado.entorno_sin_terminal({"GITHUB_ACTIONS": "true", "FORCE_COLOR": "1", "PATH": "/bin"})
    assert entorno == {"PATH": "/bin", "NO_COLOR": "1", "TERM": "xterm", "COLUMNS": "250"}


def test_readme_generado_con_estilos_ansi(tmp_path, monkeypatch):
    """Aunque una herramienta emita estilos ANSI, el panel de comandos se reconoce."""
    bin_dir = tmp_path / "bin"
    bin_dir.mkdir()
    ayuda = ("\x1b[2m╭─\x1b[0m\x1b[2m Comandos \x1b[0m\x1b[2m──────────────────╮\x1b[0m\n"
             "\x1b[2m│\x1b[0m \x1b[1mdoctor    \x1b[0m\x1b[1m \x1b[0m Diagnóstico   \x1b[2m│\x1b[0m\n"
             "\x1b[2m│\x1b[0m \x1b[1manalizar  \x1b[0m\x1b[1m \x1b[0m Analiza       \x1b[2m│\x1b[0m\n"
             "\x1b[2m╰────────────────────────────╯\x1b[0m")
    _ejecutable(bin_dir, "conestilos", f"print({ayuda!r})")
    monkeypatch.setenv("PATH", f"{bin_dir}{os.pathsep}{os.environ['PATH']}")
    monkeypatch.setattr(readme_generado, "ENTORNO", dict(os.environ))
    assert readme_generado.comandos("conestilos") == [("doctor", "Diagnóstico"), ("analizar", "Analiza")]


def test_readme_generado_python_minimo(tmp_path):
    pyproject = tmp_path / "pyproject.toml"
    assert readme_generado.python_minimo(pyproject) == "3.11"  # sin pyproject
    pyproject.write_text('[project]\nname = "x"\nrequires-python = ">=3.12"\n', encoding="utf-8")
    assert readme_generado.python_minimo(pyproject) == "3.12"


def test_readme_generado_opciones_de_la_raiz(tmp_path, monkeypatch):
    """Las CLI que trabajan con opciones (alucard --definicion …) listan sus opciones propias."""
    bin_dir = tmp_path / "bin"
    bin_dir.mkdir()
    _ejecutable(bin_dir, "conopciones", '''print("Usage: conopciones [OPTIONS]\\n╭─ Options ─╮\\n"
      "│ --version            -v         Muestra la versión.  │\\n"
      "│ --definicion         -d  <path>  Ruta al YAML         │\\n"
      "│ --spellcheck,--lt               Revisa la ortografía │\\n"
      "│                                 [default: False]     │\\n"
      "│ --help               -h         Muestra esta ayuda.  │\\n╰───╯")''')
    monkeypatch.setenv("PATH", f"{bin_dir}{os.pathsep}{os.environ['PATH']}")
    monkeypatch.setattr(readme_generado, "ENTORNO", dict(os.environ))
    assert readme_generado.opciones("conopciones") == [
        ("`--definicion`, `-d`", "Ruta al YAML"),
        ("`--spellcheck`, `--lt`", "Revisa la ortografía [default: False]"),
    ]


# --- verificar_salidas_json.py -------------------------------------------------------------

def _validar_falso(datos, base):
    """Lo mínimo de yutani.hallazgos.validar_salida (que no está en el entorno de estos tests)."""
    if not isinstance(datos.get("hallazgos"), list):
        return ["la salida no tiene la lista «hallazgos»"]
    return [f"«archivo» no está normalizada: «{h['archivo']}»" for h in datos["hallazgos"]
            if str(h.get("archivo", "")).startswith(("./", "/"))]


@pytest.mark.parametrize("cuerpo, problema", [
    ('print(json.dumps({"hallazgos": [{"id": "x:1", "archivo": "tp/m.c"}]}))', None),
    ('print("aviso\\n" + json.dumps({"hallazgos": [{"id": "x:1", "archivo": "./tp/m.c"}]}))', "normalizada"),
    ('print(json.dumps({"hallazgos": [{"id": "x:1", "archivo": "m.c"}]}))', "esperaba el archivo"),
    ('print(json.dumps({"hallazgos": [{"id": "x:1", "archivo": None}]}))', "sin «archivo»"),
    ('print(json.dumps({"hallazgos": []}))', "ningún hallazgo"),
    ('print(json.dumps({"violaciones": []}))', "«hallazgos»"),
    ('print("Traceback"); sys.exit(1)', "no emitió JSON"),
])
def test_salidas_json(tmp_path, monkeypatch, cuerpo, problema):
    bin_dir = tmp_path / "bin"
    bin_dir.mkdir()
    _ejecutable(bin_dir, "analizador", "sys.stdin.read()\n" + cuerpo)
    monkeypatch.setenv("PATH", f"{bin_dir}{os.pathsep}{os.environ['PATH']}")
    monkeypatch.setattr(verificar_salidas_json, "ENTORNO", dict(os.environ))
    caso = verificar_salidas_json.Caso("falso", ["analizador", "--json"], entrada=lambda d: "int x;\n",
                                       archivos={"tp/m.c"})
    problemas = verificar_salidas_json.verificar(caso, tmp_path, _validar_falso)["problemas"]
    if problema is None:
        assert problemas == []
    else:
        assert any(problema in p for p in problemas), problemas


def test_salidas_json_sin_la_herramienta(tmp_path):
    caso = verificar_salidas_json.Caso("ausente", ["no-existe-esta-herramienta", "--json"])
    assert verificar_salidas_json.verificar(caso, tmp_path, _validar_falso)["problemas"] == [
        "no-existe-esta-herramienta no está en el PATH"]


def test_salidas_json_cubre_los_analizadores_de_la_ola_7():
    herramientas = {c.comando[0] for c in verificar_salidas_json.CASOS}
    assert {"gaff", "daedalus", "tetsuo", "ripley", "hal"} <= herramientas
    for c in verificar_salidas_json.CASOS:
        for archivo in c.archivos - {"src/main.c"}:
            assert (verificar_salidas_json.SMOKE / archivo).is_file(), archivo


def test_benchmark_satelites_historico_y_alerta_25_porciento(tmp_path):
    import benchmark_satelites

    mediciones_ok = [
        {"satelite": "gaff", "tiempo_ms": 200.0, "max_rss_kb": 30000, "factor_complejidad": 0.40},
        {"satelite": "kaneda", "tiempo_ms": 150.0, "max_rss_kb": 25000, "factor_complejidad": 0.30},
    ]
    base = {
        "gaff": {"satelite": "gaff", "tiempo_ms": 180.0, "max_rss_kb": 29000, "factor_complejidad": 0.38},
        "kaneda": {"satelite": "kaneda", "tiempo_ms": 140.0, "max_rss_kb": 25000, "factor_complejidad": 0.29},
    }
    assert benchmark_satelites.evaluar_alertas(mediciones_ok, base, umbral=0.25) == []

    # Aumento de complejidad algorítmica > 25% dispara alerta
    mediciones_degradadas = [
        {"satelite": "gaff", "tiempo_ms": 200.0, "max_rss_kb": 30000, "factor_complejidad": 1.45},
        {"satelite": "kaneda", "tiempo_ms": 200.0, "max_rss_kb": 25000, "factor_complejidad": 0.42},
    ]
    alertas = benchmark_satelites.evaluar_alertas(mediciones_degradadas, base, umbral=0.25)
    tipos = {(a["satelite"], a["tipo"]) for a in alertas}
    assert ("gaff", "complejidad_algoritmica") in tipos
    assert ("gaff", "regresion_complejidad") in tipos
    assert ("kaneda", "regresion_tiempo") in tipos
    assert ("kaneda", "regresion_complejidad") in tipos

    hist_file = tmp_path / "historico.json"
    benchmark_satelites.actualizar_historico(hist_file, {"fecha_utc": "2026-10-27T00:00:00Z", "satelites": mediciones_ok})
    datos = benchmark_satelites.actualizar_historico(hist_file, {"fecha_utc": "2026-11-03T00:00:00Z", "satelites": mediciones_degradadas})
    assert len(datos["corridas"]) == 2
    assert hist_file.is_file()


# --- ecosistema.py: verificar --estricto y tablero (Ola 26) -------------------------------

def _git_repo(carpeta: Path, pyproject: str = "") -> str:
    carpeta.mkdir(parents=True)
    git = ["git", "-C", str(carpeta), "-c", "user.name=t", "-c", "user.email=t@x"]
    subprocess.run([*git[:3], "init", "-q"], check=True)
    if pyproject:
        (carpeta / "pyproject.toml").write_text(textwrap.dedent(pyproject), encoding="utf-8")
    (carpeta / "README.md").write_text("x\n", encoding="utf-8")
    subprocess.run([*git, "add", "-A"], check=True)
    subprocess.run([*git, "commit", "-q", "-m", "inicio"], check=True)
    return subprocess.run([*git[:3], "rev-parse", "HEAD"], capture_output=True, text=True, check=True).stdout.strip()


MANIFIESTO_PINES = """
[perfiles]
estudiante = "e"

[[repo]]
nombre = "lib"
tipo = "contenido"
estado = "activo"
url = "https://github.com/org/lib"

[[repo]]
nombre = "app"
tipo = "contenido"
estado = "activo"
url = "https://github.com/org/app"
"""


def test_estricto_detecta_un_pin_a_un_commit_que_no_existe(tmp_path, capsys):
    raiz = tmp_path / "raiz"
    sha = _git_repo(raiz / "lib")
    inexistente = "0" * 40
    _git_repo(raiz / "app", f'[project]\nname = "app"\ndependencies = ["lib @ git+https://github.com/org/lib@{inexistente}"]\n')
    _git_repo(raiz / "otra", "")  # no figura en el manifiesto: problema también sin --estricto
    manifiesto = str(_manifiesto(tmp_path, MANIFIESTO_PINES))
    assert ecosistema.main(["--manifiesto", manifiesto, "verificar", "--raiz", str(raiz), "--estricto"]) == 1
    salida = capsys.readouterr().out
    assert "app: fija lib a 000000000000, que no existe en https://github.com/org/lib" in salida

    pines, divergencia = ecosistema.pines_entre_repos(raiz, ecosistema.cargar(Path(manifiesto))[1])
    assert len(pines) == 1 and divergencia == {}
    (raiz / "app" / "pyproject.toml").write_text(
        f'[project]\nname = "app"\ndependencies = ["lib @ git+https://github.com/org/lib@{sha}"]\n', encoding="utf-8")
    assert ecosistema.pines_entre_repos(raiz, ecosistema.cargar(Path(manifiesto))[1])[0] == []


def test_estricto_un_repo_activo_sin_clonar_es_error(tmp_path, capsys):
    raiz = tmp_path / "raiz"
    _git_repo(raiz / "lib")
    manifiesto = str(_manifiesto(tmp_path, MANIFIESTO_PINES))
    assert ecosistema.main(["--manifiesto", manifiesto, "verificar", "--raiz", str(raiz)]) == 0
    assert ecosistema.main(["--manifiesto", manifiesto, "verificar", "--raiz", str(raiz), "--estricto"]) == 1
    assert "✗ app: no está clonado" in capsys.readouterr().out


def test_estricto_no_exige_clonar_lo_que_no_tiene_url(tmp_path, capsys):
    raiz = tmp_path / "raiz"
    raiz.mkdir()
    manifiesto = _manifiesto(tmp_path, """
[perfiles]
docente = "x"

[[repo]]
nombre = "ejemplo-local"
tipo = "ejemplo"
perfiles = ["docente"]
estado = "activo"
""")
    assert ecosistema.main(["--manifiesto", str(manifiesto), "verificar", "--raiz", str(raiz), "--estricto"]) == 0
    assert "no está clonado" not in capsys.readouterr().out


def test_tablero(tmp_path, capsys):
    raiz = tmp_path / "raiz"
    _git_repo(raiz / "lib", '[project]\nname = "lib"\nversion = "1.2.0"\n')
    subprocess.run(["git", "-C", str(raiz / "lib"), "tag", "v1.1.0"], check=True)
    _git_repo(raiz / "app")
    manifiesto = str(_manifiesto(tmp_path, MANIFIESTO_PINES))
    assert ecosistema.main(["--manifiesto", manifiesto, "tablero", "--raiz", str(raiz), "--json"]) == 0
    filas = {f["repo"]: f for f in json.loads(capsys.readouterr().out)["repos"]}
    assert filas["lib"]["version"] == "1.2.0" and filas["lib"]["tag"] == "v1.1.0" and not filas["lib"]["publicada"]
    assert filas["lib"]["desde_tag"] == 0 and filas["lib"]["sin_push"] is None
    assert len(filas["app"]["ultimo_commit"]["hash"]) >= 7
    assert ecosistema.main(["--manifiesto", manifiesto, "tablero", "--raiz", str(raiz)]) == 0
    texto = capsys.readouterr().out
    assert "v1.1.0 ≠" in texto and "1 con versión sin tag" in texto


MANIFIESTO_CATEDRA = """
[perfiles]
estudiante = "e"

[[repo]]
nombre = "treadstone"
tipo = "contenido"
estado = "activo"
url = "https://github.com/org/treadstone"

[[repo]]
nombre = "plantilla"
tipo = "contenido"
estado = "activo"
url = "https://github.com/org/plantilla"
"""


def test_copias_de_catedra(tmp_path):
    """Ola 30: libs/<x>/.catedra tiene que ser idéntica al commit declarado del repo de origen."""
    raiz = tmp_path / "raiz"
    origen = raiz / "treadstone"
    origen.mkdir(parents=True)
    git = ["git", "-C", str(origen), "-c", "user.name=t", "-c", "user.email=t@x"]
    subprocess.run([*git[:3], "init", "-q"], check=True)
    (origen / "include").mkdir()
    (origen / "include" / "p1_test.h").write_text("#define V 1\n", encoding="utf-8")
    subprocess.run([*git, "add", "-A"], check=True)
    subprocess.run([*git, "commit", "-q", "-m", "v1"], check=True)
    commit = subprocess.run([*git[:3], "rev-parse", "HEAD"], capture_output=True, text=True).stdout.strip()

    copia = raiz / "plantilla" / "libs" / "p1_test"
    (copia / "include").mkdir(parents=True)
    (copia / "include" / "p1_test.h").write_text("#define V 1\n", encoding="utf-8")
    (copia / "build").mkdir()
    (copia / "build" / "libp1_test.a").write_bytes(b"binario")  # lo compilado no se compara
    marca = copia / ".catedra"
    marca.write_text(f'repositorio = "https://github.com/org/treadstone"\ncommit = "{commit}"\n', encoding="utf-8")
    _, repos = ecosistema.cargar(_manifiesto(tmp_path, MANIFIESTO_CATEDRA))
    assert ecosistema.copias_de_catedra(raiz, repos) == ([], [])

    (origen / "include" / "p1_test.h").write_text("#define V 2\n", encoding="utf-8")
    subprocess.run([*git, "commit", "-qam", "v2"], check=True)
    problemas, avisos = ecosistema.copias_de_catedra(raiz, repos)
    assert problemas == [] and "treadstone cambió después de" in avisos[0]

    (copia / "include" / "p1_test.h").write_text("#define V 9\n", encoding="utf-8")
    problemas, _ = ecosistema.copias_de_catedra(raiz, repos)
    assert problemas == [f"plantilla/libs/p1_test: include/p1_test.h difiere de treadstone@{commit[:12]} (la copia no se edita)"]

    marca.write_text('repositorio = "https://github.com/org/treadstone"\ncommit = "' + "0" * 40 + '"\n', encoding="utf-8")
    problemas, _ = ecosistema.copias_de_catedra(raiz, repos)
    assert problemas == ["plantilla/libs/p1_test: el commit 000000000000 no existe en https://github.com/org/treadstone"]


# --- verificar_tono.py (Ola 43) --------------------------------------------------------------

@pytest.mark.parametrize("texto, esperado", [
    ("Debés revisar el lazo: tienes que cortarlo.", [("tuteo", "tienes")]),
    ("Posible bucle infinito en la función.", [("lazo", "bucle")]),
    ("Timeout durante la compilación.", [("anglicismo", "Timeout")]),
    ("Se cayó con un crash en la línea 3.", [("anglicismo", "crash")]),
])
def test_tono_detecta(texto, esperado):
    assert verificar_tono.revisar_texto(texto) == esperado


@pytest.mark.parametrize("texto", [
    "Asegurate de liberar la memoria y revisá tu programa.",  # voseo
    "Desbordamiento de pila (Stack Overflow) por recursión.",  # glosa
    "Agregá un `loop variant` que decrezca en cada vuelta.",  # palabra clave de ACSL
    "> [!WARNING]\n> Se superó el tiempo límite de la prueba.",  # marca de Markdown
    r"(?P<file>[^:]+):\d+: warning: en la línea",  # patrón para leer la salida de gcc
    "loop:\n    // ...\n    goto loop; // salto hacia atrás",  # código C
    "Target not found",  # no es una frase en español
])
def test_tono_acepta(texto):
    assert verificar_tono.revisar_texto(texto) == []


def test_tono_lee_el_docstring_de_un_comando_y_no_el_de_una_funcion_interna(tmp_path):
    fuente = tmp_path / "cli.py"
    fuente.write_text('''
@app.command("check")
def check():
    """Diagnostica el crash del programa."""

def interna():
    """Recorre el bucle de la lista."""
''', encoding="utf-8")
    assert [(h.tipo, h.termino) for h in verificar_tono.revisar_archivo(fuente)] == [("anglicismo", "crash")]


def test_tono_sale_con_1_si_encuentra_algo(tmp_path, capsys):
    carpeta = tmp_path / "ripley" / "src"
    carpeta.mkdir(parents=True)
    (carpeta / "m.py").write_text('MENSAJE = "Revisá el bucle de la función."\n', encoding="utf-8")
    assert verificar_tono.main(["--raiz", str(tmp_path), "ripley"]) == 1
    assert "lazo «bucle»" in capsys.readouterr().out
    (carpeta / "m.py").write_text('MENSAJE = "Revisá el lazo de la función."\n', encoding="utf-8")
    assert verificar_tono.main(["--raiz", str(tmp_path), "ripley"]) == 0


def test_revisar_gobernanza_org():
    ok_java = ecosistema.Repo("rj", "cli", "activo", "https://github.com/INGCOM-UNRN-PII/ripley-java",
                              "java/satelites/ripley-java")
    mal_java = ecosistema.Repo("rj", "cli", "activo", "https://github.com/INGCOM-UNRN/ripley-java",
                               "java/satelites/ripley-java")
    ok_py = ecosistema.Repo("rp", "cli", "activo", "https://github.com/INGCOM-UNRN/ripley-py",
                            "python/satelites/ripley-py")
    ajeno = ecosistema.Repo("x", "cli", "ajeno", "https://github.com/otro/x", "python/satelites/x")
    assert ecosistema.revisar_gobernanza_org(ok_java) is None
    assert ecosistema.revisar_gobernanza_org(ok_py) is None
    assert ecosistema.revisar_gobernanza_org(ajeno) is None
    assert "INGCOM-UNRN-PII" in (ecosistema.revisar_gobernanza_org(mal_java) or "")


def test_verificar_acepta_repos_de_manifiestos_hermanos(tmp_path):
    (tmp_path / "python/gestion/toolbox").mkdir(parents=True)
    (tmp_path / "python/satelites/ripley-py/.git").mkdir(parents=True)
    (tmp_path / "python/gestion/toolbox/ecosistema.toml").write_text(
        '[perfiles]\n[ [repo] ]\n'.replace("[ [", "[[").replace("] ]", "]]")
        + 'nombre = "ripley-py"\ncarpeta = "python/satelites/ripley-py"\n'
        'url = "https://github.com/INGCOM-UNRN/ripley-py"\ntipo = "contenido"\nestado = "activo"\n',
        encoding="utf-8",
    )
    manif = tmp_path / "ecosistema.toml"
    manif.write_text("[perfiles]\n", encoding="utf-8")
    args = type("A", (), {"raiz": str(tmp_path), "manifiesto": str(manif), "estricto": False})()
    assert ecosistema.cmd_verificar(args, []) == 0
