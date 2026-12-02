# Plan de Reorganización del Workspace `tools`

## 1. Diferencia entre `p1-tools` y `mother`

| Dimensión | `p1-tools` | `mother` |
| :--- | :--- | :--- |
| **Naturaleza** | Meta-repositorio de gobernanza, especificación y CI del ecosistema C. | Herramienta CLI ejecutable (`uv tool` / zipapp `mother.pyz`). |
| **Rol** | Define la fuente de verdad ([ecosistema.toml](file:///home/mrtin/dev/tools/p1-tools/ecosistema.toml)), los lineamientos arquitectónicos ([LINEAMIENTOS.md](file:///home/mrtin/dev/tools/p1-tools/LINEAMIENTOS.md)) y los manuales globales. | Consume `ecosistema.toml` para instalar, actualizar, diagnosticar y auditar versiones de paquetes en la máquina local o CI. |
| **Dependencia** | Contiene los scripts de verificación (`ecosistema.py`, `verificar_contrato_cli.py`, `benchmark_satelites.py`). | Reemplaza a los antiguos scripts bash (`clone_repos.sh`, `install_tools.sh`, `health_check.sh`) delegando en `uv`. |

---

## 2. Estructura de Directorios

```text
tools/
├── c/                                 # Ecosistema completo de C
│   ├── satelites/                     # Análisis estático, linters, fuzzers y chequeos
│   │   ├── bishop/                    # Visualizador de memoria (stack/heap)
│   │   ├── brett/                     # Auditor de alineación y padding de structs
│   │   ├── callahan/                  # Validador de signaturas main/argv
│   │   ├── corbel/                    # Documentación e interfaces de encabezados
│   │   ├── crowe/                     # Portabilidad y endianness
│   │   ├── daedalus/                  # Compilación guiada y parseo de errores GCC/Clang
│   │   ├── dietrich/                  # Detección de leaks y recursos
│   │   ├── drake/                     # Fuzzer de valores límite
│   │   ├── ferro/                     # Análisis de rendimiento por ciclos de reloj
│   │   ├── gaff/                      # Linter de estilo y convenciones C
│   │   ├── giger/                     # Call graphs y dead code
│   │   ├── hal/                       # Diagnóstico post-mortem (GDB / Valgrind)
│   │   ├── holden/                    # Mocks con ld --wrap
│   │   ├── kane/                      # Inspección de binarios ELF y secciones
│   │   ├── kaneda/                    # Auditor de llamadas a funciones inseguras
│   │   ├── motoko/                    # Encapsulamiento de TDA
│   │   ├── nostromo/                  # Aislamiento y ejecución en sandbox (bwrap)
│   │   ├── parker/                    # Auditor de ABI dinámica y visibilidad de símbolos
│   │   ├── rachel/                    # Desensamblado y jump tables
│   │   ├── ripley/                    # Orquestador pedagógico de verificación C
│   │   ├── sebastian/                 # Consumo de stack frames y recursión profunda
│   │   ├── spunkmeyer/                # Detección de antipatrones didácticos
│   │   ├── tetsuo/                    # Satélite de análisis
│   │   ├── tyrell/                    # Generador de pruebas deterministas de I/O
│   │   ├── vasquez/                   # Satélite de análisis
│   │   ├── vassili/                   # Satélite de análisis
│   │   ├── weyl/                      # Comparador textual de funciones
│   │   ├── wierzbowski/               # Auditor de Makefiles e includes
│   │   └── zhora/                     # Auditor de macros de preprocesador
│   ├── soporte/                       # IDE, debuggers y emulación
│   │   ├── jonesy/                    # TUI debugger e IDE liviano en Rust
│   │   ├── construct/                 # VM pedagógica con QEMU
│   │   ├── cyberdeck/                 # Interfaz de periféricos emulados
│   │   └── hardboiled/                # Emulador de arquitectura RISC-V
│   ├── gestion/                       # Gobernanza y ciclo de vida de C
│   │   ├── mother/                    # CLI instalador, orquestador y diagnóstico
│   │   └── p1-tools/                  # Manifiesto único (ecosistema.toml), CI y lineamientos
│   ├── documentacion/                 # Manuales y documentación de C
│   │   ├── manual-herramientas/       # Manual web MyST de las herramientas C
│   │   └── apunte/                    # Apunte de cátedra de Programación 1
│   ├── librerias/                     # Bibliotecas C didácticas
│   │   ├── bitmaps/
│   │   ├── mini_valgrind/             # Rastreador C11 de fugas de memoria para Windows/MSYS2
│   │   ├── sonido/
│   │   └── treadstone/
│   ├── plantillas/                    # Plantillas de proyectos en C
│   │   ├── plantilla-TP/
│   │   ├── plantilla-final/
│   │   └── plantilla-libreria/
│   └── datos/                         # Conjuntos de prueba
│       └── corpus/                    # Casos de prueba reales y sintéticos de C
│           ├── actividad-estudiante-ejemplo/  # Entrega estudiantil de ejemplo (E2E)
│           └── smoke_scorm/                   # Caso smoke para scorm-tools
│
├── python/                            # Espacio para herramientas de Python (nueva fase)
│   ├── satelites/                     # Linters, analizadores AST y runners
│   ├── librerias/                     # Librerías didácticas
│   └── plantillas/                    # Estructuras base de proyectos
│
├── java/                              # Espacio para herramientas de Java (nueva fase)
│   ├── satelites/                     # Analizadores de bytecode y verificadores
│   ├── librerias/                     # Clases y dependencias de soporte
│   └── plantillas/                    # Proyectos Maven/Gradle didácticos
│
├── docente/                           # Herramientas pedagógicas y administrativas (org: INGCOM-UNRN, salvo sulaco/ y enunciados/)
│   ├── evaluacion/                    # Corrección y auditoría multi-lenguaje y de cohortes
│   │   ├── dredd/                     # Calificación automatizada multi-lenguaje (transferido a INGCOM-UNRN en R7)
│   │   └── sulaco/                    # Workflows de corrección para GitHub Actions (permanece en INGCOM-UNRN-P1)
│   ├── supervisión/                   # Exámenes y telemetría (org: INGCOM-UNRN)
│   │   ├── proctorexam/               # Utilidades de supervisión
│   │   ├── uatu/                      # Extensión VS Code de auditoría
│   │   ├── uatu-demo/                 # Caso de prueba de supervisión
│   │   └── uatu-tools/                # CLI de administración de sesiones uatu
│   ├── contenidos/                    # Material didáctico agnóstico y evaluación (org: INGCOM-UNRN, salvo enunciados/)
│   │   ├── alucarD/                   # Compilador Typst de exámenes y variantes
│   │   ├── deckard/                   # Curaduría de bancos de ejercicios
│   │   ├── enunciados/                # Repositorio de enunciados de C (permanece en INGCOM-UNRN-P1)
│   │   ├── guias/                     # Guías de trabajos prácticos
│   │   ├── idkfa/                     # Generador procedural de variantes
│   │   ├── voight/                    # Gestor de bancos GIFT y Moodle XML
│   │   └── walter/                    # Extensión VS Code de autoría de exámenes para alucarD
│   └── administracion/                # Gestión de clases y cátedra (org: INGCOM-UNRN)
│       ├── gestion/                   # Automatización administrativa (Apps Script)
│       ├── meet-tools/                # Integración con Google Meet
│       └── slide-tools/               # Integración con Google Slides
│
├── comun/                             # Infraestructura transversal del sistema (org: INGCOM-UNRN)
│   ├── librerias/                     # Bibliotecas base compartidas
│   │   ├── yutani/                    # SDK base para CLIs (Typer, Rich, diagnósticos)
│   │   └── cast-tools-common/         # Utilidades comunes de transmisión
│   ├── formatos/                      # Herramientas de procesamiento de medios
│   │   ├── myst-tools/                # Procesador de Markdown MyST
│   │   └── scorm-tools/               # Empaquetador SCORM para LMS
│   ├── entorno/                       # Contenedores y entornos portables
│   │   └── entorno/
│   └── soporte/                       # Utilidades generales del repositorio
│       ├── docs/
│       ├── scripts/
│       ├── skills/
│       └── statics/
│
├── revision/                          # Ledger global de auditoría, métricas y roadmap
└── reinstalar_herramientas.py         # Script raíz de instalación local
```

---

## 3. Migración de Organización en GitHub (`INGCOM-UNRN`)

La separación física del workspace se refleja en las organizaciones de GitHub:

- **`INGCOM-UNRN-P1`**: mantiene todo el ecosistema específico de Programación 1 en C (`c/**`), los workflows de C (`sulaco`) y el banco de enunciados de C (**`enunciados`**).
- **`INGCOM-UNRN`**: concentra toda la infraestructura transversal (`comun/**`) y las herramientas docentes transversales o multi-lenguaje (`dredd` tras R7, `docente/supervisión/`, `docente/contenidos/` salvo `enunciados`, y `docente/administracion/`).

### Estado actual de remotos y acciones requeridas

| Grupo | Repositorio | Remoto actual (`origin`) | Organización destino | Acción |
| :--- | :--- | :--- | :--- | :--- |
| `comun/librerias/` | `yutani` | `INGCOM-UNRN-P1/yutani` | **`INGCOM-UNRN`** | Transferir repo + actualizar URLs en consumidores |
| `comun/librerias/` | `cast-tools-common` | `martinvilu/cast-tools-common` | **`INGCOM-UNRN`** | Transferir repo + actualizar dependencias |
| `comun/formatos/` | `myst-tools` | `martinvilu/mystmd-tools` | **`INGCOM-UNRN`** | Transferir repo |
| `comun/formatos/` | `scorm-tools` | `INGCOM-UNRN/scorm-tools` | **`INGCOM-UNRN`** | Ya en `INGCOM-UNRN` |
| `comun/entorno/` | `entorno` | `INGCOM-UNRN-P1/entorno` | **`INGCOM-UNRN`** | Transferir repo |
| `docente/evaluacion/` | `dredd` | `INGCOM-UNRN/dredd` | **`INGCOM-UNRN`** | Transferido a `INGCOM-UNRN` en R7 |
| `docente/evaluacion/` | `sulaco` | `INGCOM-UNRN-P1/sulaco` | **`INGCOM-UNRN-P1`** | Permanece en `INGCOM-UNRN-P1` |
| `docente/supervisión/` | `proctorexam` | *(sin remoto)* | **`INGCOM-UNRN`** | Crear remoto inicial en `INGCOM-UNRN` |
| `docente/supervisión/` | `uatu` | `INGCOM-UNRN-P1/uatu` | **`INGCOM-UNRN`** | Transferir repo |
| `docente/supervisión/` | `uatu-demo` | `INGCOM-UNRN-P1/uatu-demo` | **`INGCOM-UNRN`** | Transferir repo |
| `docente/supervisión/` | `uatu-tools` | `INGCOM-UNRN-P1/uatu-tools` | **`INGCOM-UNRN`** | Transferir repo |
| `docente/contenidos/` | `alucarD` | `INGCOM-UNRN/alucarD` | **`INGCOM-UNRN`** | Ya en `INGCOM-UNRN` |
| `docente/contenidos/` | `deckard` | `INGCOM-UNRN/deckard` | **`INGCOM-UNRN`** | Ya en `INGCOM-UNRN` |
| `docente/contenidos/` | `enunciados` | `INGCOM-UNRN-P1/enunciados` | **`INGCOM-UNRN-P1`** | Permanece en `INGCOM-UNRN-P1` (banco de C) |
| `docente/contenidos/` | `idkfa` | `INGCOM-UNRN-P1/idkfa` | **`INGCOM-UNRN`** | Transferir repo |
| `docente/contenidos/` | `voight` | `INGCOM-UNRN/voight` | **`INGCOM-UNRN`** | Ya en `INGCOM-UNRN` |
| `docente/contenidos/` | `walter` | *(sin remoto)* | **`INGCOM-UNRN`** | Crear remoto inicial en `INGCOM-UNRN` |
| `docente/administracion/` | `gestion` | `martinvilu/gestion` | **`INGCOM-UNRN`** | Transferir repo |
| `docente/administracion/` | `meet-tools` | `martinvilu/meet-tools` | **`INGCOM-UNRN`** | Transferir repo |
| `docente/administracion/` | `slide-tools` | `martinvilu/slides-tools` | **`INGCOM-UNRN`** | Transferir repo |

---

## 4. Puntos de Quiebre y Dependencias Críticas

1. **`reinstalar_herramientas.py`**:
   - Asume que los paquetes están en subdirectorios directos de `RAIZ`. Al mover los proyectos a subcarpetas, la función `descubrir()` dejará de encontrar los proyectos si no se actualiza a un recorrido recursivo o guiado por manifiesto.

2. **`p1-tools/ecosistema.toml`**:
   - `mother` y los scripts de CI resuelven los repositorios locales según el atributo `carpeta` y la organización/URL de cada entrada `[[repo]]`. Cada entrada reubicada o transferida debe actualizar su ruta relativa (ej. `carpeta = "c/satelites/gaff"`, `carpeta = "comun/librerias/yutani"`) y su organización GitHub (`INGCOM-UNRN` vs `INGCOM-UNRN-P1`).

3. **Dependencias Git y URLs de instalación (`pyproject.toml` y CI)**:
   - Transferir `yutani` y `cast-tools-common` a `INGCOM-UNRN` requiere actualizar las referencias `git+https://github.com/INGCOM-UNRN-P1/yutani` → `INGCOM-UNRN/yutani` (y equivalentes de `martinvilu/*`) en los `pyproject.toml`, workflows de GitHub Actions y remotos locales (`git remote set-url origin`).

4. **Referencias Git internas y submódulos**:
   - Cualquier script o workflow que use rutas relativas directas (`../daedalus`, `../yutani`) requerirá revisión.

---

## 5. Secuencia de Ejecución

1. **Fase 1: Adaptación de scripts**
   - Actualizar `reinstalar_herramientas.py` para soportar estructura anidada.
   - Ajustar `p1-tools/scripts/ecosistema.py` si depende de rutas relativas fijas a 1 nivel.
2. **Fase 2: Creación de estructura y migración física**
   - Crear las carpetas de primer y segundo nivel (`c/`, `python/`, `java/`, `docente/`, `comun/`).
   - Mover cada directorio a su destino preservando los repositorios Git locales (`.git`).
3. **Fase 3: Transferencia de organización en GitHub y actualización de remotos**
   - Transferir a `INGCOM-UNRN` los repositorios de `comun/` y `docente/` listados en §3 (manteniendo `c/**`, `sulaco` y `enunciados` en `INGCOM-UNRN-P1`; `dredd` pasó a `INGCOM-UNRN` al completar la Ola R7), y crear los remotos iniciales de `proctorexam` y `walter` en `INGCOM-UNRN`.
   - Actualizar `git remote set-url origin` local y las URLs de dependencias (`yutani`, `cast-tools-common`, etc.) en `pyproject.toml` y workflows de CI.
4. **Fase 4: Actualización del manifiesto**
   - Actualizar las propiedades `carpeta` y la organización/URL en `p1-tools/ecosistema.toml`.
5. **Fase 5: Verificación**
   - Ejecutar `./reinstalar_herramientas.py --lista`.
   - Ejecutar `python3 c/gestion/p1-tools/scripts/ecosistema.py verificar`.
   - Correr `mother doctor` para validar enlaces, remotos y comandos.
