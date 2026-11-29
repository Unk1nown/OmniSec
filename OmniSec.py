import os
import re
import shutil
import stat
import subprocess
import sys
import tempfile
from dataclasses import dataclass, field
from pathlib import Path

BASE_DIR = Path(__file__).resolve().parent
OPTIONS_DIR = BASE_DIR / "options"

RESET = "\033[0m"
ROJO_BRILLANTE = "\033[38;2;220;20;40m"
ROJO_MEDIO = "\033[38;2;140;15;25m"
ROJO_OSCURO = "\033[38;2;55;8;12m"
TEXTO_CLARO = "\033[38;2;235;235;235m"

RAW_BANNER = [
    "- ***                                                *******                         ",
    "-  ****                                    *         *       ***                       ",
    "-  *  ***                                  ***       *         **                       ",
    "-  **   ***                                  *        **        *                        ",
    "-  ***    ***                                           ***                               ",
    "**   **     ** *** **** ****    ***  ****    ***        ** ***           ***       ****    ",
    "**   **     **  *** **** ***  *  **** **** *  ***        *** ***        * ***     * ***  * ",
    "**   **     **   **  **** ****    **   ****    **          *** ***     *   ***   *   ****  ",
    "**   **     **   **   **   **     **    **     **            *** ***  **    *** **         ",
    "**   **     **   **   **   **     **    **     **              ** *** ********  **         ",
    " **  **     **   **   **   **     **    **     **               ** ** *******   **         ",
    "  ** *      *    **   **   **     **    **     **                * *  **        **         ",
    "   ***     *     **   **   **     **    **     **      ***        *   ****    * ***     *  ",
    "    *******      ***  ***  ***    ***   ***    *** *  *  *********     *******   *******   ",
    "      ***         ***  ***  ***    ***   ***    ***  *     *****        *****     *****    ",
    "-                                     ",
    "                                                      **                                   ",
    "                             Made By Unk1nown/NullBreach                                   ",
    "                             github=https://github.com/Unk1nown/                           ",
    "                             Discord=https://discord.gg/FS2xNmX9bT                         ",
    "                   Please donate me im poor, BTC=bc1qag04075pmxdcaqfwp5wz4h7kx575p9m7alc5t3",
    "                           FUCK YOU REDTIGER AND YOUR CRYPTOMINER                          ",

]

COLOR_STOPS = [
    (230, 20, 35),
    (175, 14, 24),
    (115, 10, 16),
    (55, 6, 9),
]


@dataclass
class ModuloDecorativo:
    ejemplo: str = ""
    banner: list[str] = field(default_factory=list)


def obtener_ruta_decorativo() -> Path:
    candidato_local = BASE_DIR / "decorative.txt"
    if candidato_local.exists():
        return candidato_local
    candidato_padre = BASE_DIR.parent / "decorative.txt"
    if candidato_padre.exists():
        return candidato_padre
    return candidato_local


def interpolar_color(c1: tuple[int, int, int], c2: tuple[int, int, int], t: float) -> tuple[int, int, int]:
    t = max(0.0, min(1.0, t))
    return (
        int(c1[0] + (c2[0] - c1[0]) * t),
        int(c1[1] + (c2[1] - c1[1]) * t),
        int(c1[2] + (c2[2] - c1[2]) * t),
    )


def color_degradado_x(x: int, ancho: int) -> str:
    if ancho <= 1:
        r, g, b = COLOR_STOPS[0]
        return f"\033[38;2;{r};{g};{b}m"

    pos = (x / (ancho - 1)) * (len(COLOR_STOPS) - 1)
    idx = min(int(pos), len(COLOR_STOPS) - 2)
    frac = pos - idx
    r, g, b = interpolar_color(COLOR_STOPS[idx], COLOR_STOPS[idx + 1], frac)
    return f"\033[38;2;{r};{g};{b}m"


def colorear_lineas_degradado(lineas: list[str]) -> str:
    ancho_max = max((len(linea.rstrip("\r\n")) for linea in lineas), default=1)
    salida = []
    for linea in lineas:
        linea_limpia = linea.rstrip("\r\n")
        construida = []
        for x, ch in enumerate(linea_limpia):
            if ch == " ":
                construida.append(" ")
            else:
                construida.append(f"{color_degradado_x(x, ancho_max)}{ch}")
        construida.append(RESET)
        salida.append("".join(construida))
    return "\n".join(salida)


def get_gradient_banner() -> str:
    return colorear_lineas_degradado(RAW_BANNER)


def restaurar_terminal() -> None:
    sys.stdout.write(RESET)
    sys.stdout.flush()
    if os.name != "nt" and sys.stdin.isatty() and shutil.which("stty"):
        subprocess.run(["stty", "sane"], stdin=sys.stdin, stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)


def limpiar_pantalla() -> None:
    restaurar_terminal()
    if os.name == "nt":
        os.system("cls")
    else:
        sys.stdout.write("\033[2J\033[H")
        sys.stdout.flush()


def leer_entrada(prompt: str) -> str:
    sys.stdout.write(RESET)
    sys.stdout.flush()
    try:
        return input(prompt)
    except (EOFError, KeyboardInterrupt):
        return "00"


def pausar(mensaje: str = "  Presiona Enter para continuar...") -> None:
    leer_entrada(f"\n{ROJO_MEDIO}{mensaje}{RESET}")


def linea_degradada(longitud: int = 62) -> str:
    partes = [f"{color_degradado_x(i, longitud)}─" for i in range(longitud)]
    partes.append(RESET)
    return "".join(partes)


def parsear_bloque_decorativo(contenido: str) -> tuple[str, ModuloDecorativo] | None:
    lineas = [ln.rstrip("\r") for ln in contenido.splitlines()]
    while lineas and not lineas[0].strip():
        lineas.pop(0)
    while lineas and not lineas[-1].strip():
        lineas.pop()
    if not lineas:
        return None

    cabecera = lineas[0].strip()
    if ":" not in cabecera:
        return None

    carpeta, ejemplo = cabecera.split(":", 1)
    carpeta = carpeta.strip()
    ejemplo = ejemplo.strip()
    if not carpeta:
        return None

    lineas_banner: list[str] = []
    for ln in lineas[1:]:
        if re.match(r"^\s*banner\s*=\s*", ln, flags=re.IGNORECASE):
            resto = re.sub(r"^\s*banner\s*=\s*", "", ln, flags=re.IGNORECASE)
            if resto.strip():
                lineas_banner.append(resto)
        else:
            lineas_banner.append(ln)

    while lineas_banner and not lineas_banner[-1].strip():
        lineas_banner.pop()

    return carpeta, ModuloDecorativo(ejemplo=ejemplo, banner=lineas_banner)


def cargar_config_decorativa() -> dict[str, ModuloDecorativo]:
    config: dict[str, ModuloDecorativo] = {}
    ruta_deco = obtener_ruta_decorativo()
    if not ruta_deco.exists():
        return config

    texto = ruta_deco.read_text(encoding="utf-8")
    bloques = re.findall(r'"(.*?)"', texto, flags=re.DOTALL)

    for bloque in bloques:
        resultado = parsear_bloque_decorativo(bloque)
        if resultado:
            carpeta, mod = resultado
            config[carpeta] = mod

    return config


def formatear_etiqueta_carpeta(carpeta: Path, config: dict[str, ModuloDecorativo]) -> str:
    mod = config.get(carpeta.name)
    if mod and mod.ejemplo:
        return f"{TEXTO_CLARO}{carpeta.name}{RESET} {ROJO_MEDIO}[{mod.ejemplo}]{RESET}"
    return f"{TEXTO_CLARO}{carpeta.name}{RESET}"


def obtener_carpetas_opciones() -> list[Path]:
    OPTIONS_DIR.mkdir(exist_ok=True)
    carpetas = [p for p in OPTIONS_DIR.iterdir() if p.is_dir() and not p.name.startswith(".")]
    carpetas.sort(key=lambda p: p.name.lower())
    return carpetas


def es_ejecutable_binario(archivo: Path) -> bool:
    if not archivo.is_file() or archivo.name.startswith("."):
        return False
    sufijo = archivo.suffix.lower()
    if sufijo in {".py", ".sh", ".cpp", ".cc", ".cxx", ".rs", ".go", ".txt", ".md"}:
        return False
    if os.name == "nt":
        return sufijo == ".exe"
    return os.access(archivo, os.X_OK) and bool(archivo.stat().st_mode & (stat.S_IXUSR | stat.S_IXGRP | stat.S_IXOTH))


def obtener_scripts(carpeta: Path) -> list[Path]:
    extensiones_fuente = {".py", ".sh", ".cpp", ".cc", ".cxx", ".rs", ".go"}
    archivos = [
        p for p in carpeta.iterdir()
        if p.is_file() and (p.suffix.lower() in extensiones_fuente or es_ejecutable_binario(p))
    ]
    archivos.sort(key=lambda p: p.name.lower())
    return archivos


def ejecutar_script(script: Path) -> None:
    sufijo = script.suffix.lower()
    limpiar_pantalla()
    print(f"{ROJO_BRILLANTE}[*] Ejecutando: {TEXTO_CLARO}{script.name}{RESET}\n", flush=True)

    try:
        if sufijo == ".py":
            subprocess.run([sys.executable, str(script)], cwd=str(script.parent))

        elif sufijo == ".sh":
            if not shutil.which("bash"):
                print(f"{ROJO_MEDIO}[!] No se encontró 'bash'.{RESET}")
            else:
                subprocess.run(["bash", str(script)], cwd=str(script.parent))

        elif sufijo == ".go":
            if not shutil.which("go"):
                print(f"{ROJO_MEDIO}[!] No se encontró 'go'.{RESET}")
            else:
                subprocess.run(["go", "run", str(script)], cwd=str(script.parent))

        elif sufijo in {".cpp", ".cc", ".cxx"}:
            compilador = shutil.which("g++") or shutil.which("clang++")
            if not compilador:
                print(f"{ROJO_MEDIO}[!] No se encontró 'g++' ni 'clang++'.{RESET}")
            else:
                with tempfile.TemporaryDirectory() as tmpdir:
                    bin_path = Path(tmpdir) / ("prog.exe" if os.name == "nt" else "prog")
                    comp = subprocess.run([compilador, str(script), "-O2", "-o", str(bin_path)], cwd=str(script.parent))
                    if comp.returncode == 0:
                        subprocess.run([str(bin_path)], cwd=str(script.parent))

        elif sufijo == ".rs":
            if not shutil.which("rustc"):
                print(f"{ROJO_MEDIO}[!] No se encontró 'rustc'.{RESET}")
            else:
                with tempfile.TemporaryDirectory() as tmpdir:
                    bin_path = Path(tmpdir) / ("prog.exe" if os.name == "nt" else "prog")
                    comp = subprocess.run(["rustc", str(script), "-O", "-o", str(bin_path)], cwd=str(script.parent))
                    if comp.returncode == 0:
                        subprocess.run([str(bin_path)], cwd=str(script.parent))

        elif es_ejecutable_binario(script):
            subprocess.run([str(script)], cwd=str(script.parent))

        else:
            print(f"{ROJO_MEDIO}[!] Tipo de archivo no soportado: {script.name}{RESET}")

    except PermissionError:
        print(f"{ROJO_MEDIO}[!] Sin permisos para ejecutar {script.name} (usa chmod +x).{RESET}")
    except FileNotFoundError as exc:
        print(f"{ROJO_MEDIO}[!] Ejecutable o intérprete no encontrado: {exc}{RESET}")
    except Exception as exc:
        print(f"{ROJO_MEDIO}[!] Error al ejecutar: {exc}{RESET}")
    finally:
        restaurar_terminal()

    pausar("Presiona Enter para volver...")


def menu_carpeta(carpeta: Path, config: dict[str, ModuloDecorativo]) -> None:
    mod = config.get(carpeta.name)
    while True:
        limpiar_pantalla()

        if mod and mod.banner:
            print(colorear_lineas_degradado(mod.banner))
        else:
            print(get_gradient_banner())

        descripcion = mod.ejemplo if (mod and mod.ejemplo) else ""
        if descripcion:
            print(f"\n  {ROJO_BRILLANTE}[+]{RESET} {TEXTO_CLARO}{carpeta.name}{RESET} {ROJO_MEDIO}— {descripcion}{RESET}")
        else:
            print(f"\n  {ROJO_BRILLANTE}[+]{RESET} {TEXTO_CLARO}{carpeta.name}{RESET}")

        print(f"  {linea_degradada(58)}")

        scripts = obtener_scripts(carpeta)
        if not scripts:
            print(f"\n    {ROJO_MEDIO}No hay scripts ni ejecutables en {carpeta.name}/{RESET}")
        else:
            print()
            for idx, archivo in enumerate(scripts, start=1):
                etiqueta_tipo = archivo.suffix.lstrip(".").upper() if archivo.suffix else "BIN"
                print(f"    {ROJO_BRILLANTE}{idx:02d}.{RESET} {ROJO_MEDIO}[{etiqueta_tipo}]{RESET} {TEXTO_CLARO}{archivo.name}{RESET}")

        print(f"\n    {ROJO_OSCURO}00.{RESET} {ROJO_MEDIO}Volver{RESET}")
        print(f"  {linea_degradada(58)}", flush=True)

        opcion = leer_entrada(f"\n  {ROJO_BRILLANTE}──({carpeta.name})──>{RESET} ").strip()
        if opcion in {"0", "00"}:
            break

        if opcion.isdigit():
            indice = int(opcion) - 1
            if 0 <= indice < len(scripts):
                ejecutar_script(scripts[indice])
                continue

        print(f"  {ROJO_MEDIO}Opción no válida.{RESET}", flush=True)
        pausar()


def menu_principal() -> None:
    while True:
        limpiar_pantalla()
        print(get_gradient_banner())
        print(f"\n  {ROJO_BRILLANTE}[+]{RESET} {TEXTO_CLARO}Carpetas en options{RESET}")
        print(f"  {linea_degradada(58)}")

        carpetas = obtener_carpetas_opciones()
        config = cargar_config_decorativa()

        if not carpetas:
            print(f"\n    {ROJO_MEDIO}Crea subcarpetas dentro de 'options/' para verlas aquí.{RESET}")
        else:
            print()
            for idx, carpeta in enumerate(carpetas, start=1):
                etiqueta = formatear_etiqueta_carpeta(carpeta, config)
                print(f"    {ROJO_BRILLANTE}{idx:02d}.{RESET} {etiqueta}")

        print(f"\n    {ROJO_OSCURO}00.{RESET} {ROJO_MEDIO}Salir{RESET}")
        print(f"  {linea_degradada(58)}", flush=True)

        opcion = leer_entrada(f"\n  {ROJO_BRILLANTE}──(options)──>{RESET} ").strip()
        if opcion in {"0", "00"}:
            print(f"\n  {ROJO_OSCURO}Saliendo...{RESET}", flush=True)
            restaurar_terminal()
            break

        if opcion.isdigit():
            indice = int(opcion) - 1
            if 0 <= indice < len(carpetas):
                menu_carpeta(carpetas[indice], config)
                continue

        print(f"  {ROJO_MEDIO}Opción no válida.{RESET}", flush=True)
        pausar()


if __name__ == "__main__":
    menu_principal()
