"""Herramientas limitadas para el espacio de trabajo de PulseAI.

Por defecto operan únicamente en ~/Escritorio/PulseProyect. En modo ROOT
(solo si el chat se inicia con sudo) pueden leer y escribir cualquier ruta
del sistema de archivos. Nunca borran archivos ni ejecutan comandos.
"""
import os

WORKSPACE = '/home/unk1nown/Escritorio/PulseProyect'
MAX_READ = 24_000
MAX_WRITE = 20_000

_ROOT_MODE = False
_ROOT_BASE = os.getcwd()


def set_root_mode(enabled):
    """Activa o desactiva el acceso total al sistema de archivos."""
    global _ROOT_MODE, _ROOT_BASE
    _ROOT_MODE = bool(enabled)
    if _ROOT_MODE:
        _ROOT_BASE = os.getcwd()


def is_root_mode():
    return _ROOT_MODE


def _base():
    return _ROOT_BASE if _ROOT_MODE else WORKSPACE


def ensure_workspace():
    os.makedirs(WORKSPACE, mode=0o700, exist_ok=True)
    return WORKSPACE


def _path(relative):
    base = _base()
    if not relative or relative.strip() in {'.', '/'}:
        return base
    target = os.path.realpath(os.path.join(base, relative.strip()))
    if not _ROOT_MODE:
        if os.path.commonpath([WORKSPACE, target]) != WORKSPACE:
            raise ValueError('La ruta debe permanecer dentro de PulseProyect.')
    return target


def status(mode):
    if mode == 'root':
        return ('Riesgo ROOT activo (sudo). Lectura y escritura en todo el sistema de archivos.\n'
                f'Base para rutas relativas: {_base()}\n'
                'Usa rutas absolutas (ej. /etc/hosts) para salir de la base.\n'
                'Comandos: /workfiles [carpeta], /workread archivo, /workwrite archivo | texto, /save, /fix. '
                'No borra archivos y no ejecuta comandos.')
    if mode == 'medium':
        return ('Riesgo MEDIUM activo. Acceso limitado a:\n'
                f'• {WORKSPACE}\n'
                'Comandos: /workfiles [carpeta], /workread archivo, '
                '/workwrite archivo | texto. No borra archivos, no ejecuta comandos y no sale de esa carpeta.')
    return ('Riesgo LOW activo. Solo herramientas aisladas y lectura del proyecto PulseAI.\n'
            'Usa /risk medium para habilitar un espacio de trabajo limitado en Escritorio/PulseProyect.')


def list_files(relative='.'):
    root = _base() if _ROOT_MODE else ensure_workspace()
    target = _path(relative)
    if not os.path.isdir(target):
        raise ValueError('La ruta no es una carpeta accesible.')
    rows = []
    for name in sorted(os.listdir(target))[:150]:
        item = os.path.join(target, name)
        rows.append('• ' + name + ('/' if os.path.isdir(item) else ''))
    label = target if _ROOT_MODE else os.path.relpath(target, root)
    if label == '.':
        label = root
    return f'Contenido de {label}:\n' + ('\n'.join(rows) if rows else 'Carpeta vacía.')


def read_file(relative):
    target = _path(relative)
    if not os.path.isfile(target) or os.path.islink(target):
        raise ValueError('La ruta no es un archivo normal accesible.')
    if os.path.getsize(target) > MAX_READ:
        raise ValueError('El archivo supera el límite de lectura de 24 KB.')
    with open(target, 'rb') as handle:
        data = handle.read()
    if b'\0' in data:
        raise ValueError('El archivo parece binario y no se muestra.')
    return f'Archivo: {target}\n\n' + data.decode('utf8', 'replace')


def write_file(relative, text):
    if not relative or not text:
        raise ValueError('Formato: /workwrite archivo | texto')
    if len(text.encode('utf8')) > MAX_WRITE:
        raise ValueError('El texto supera el límite de 20 KB por escritura.')
    if not _ROOT_MODE:
        ensure_workspace()
    target = _path(relative)
    if os.path.islink(target):
        raise ValueError('No se escriben enlaces simbólicos.')
    parent = os.path.dirname(target) or '/'
    if not _ROOT_MODE and os.path.commonpath([WORKSPACE, parent]) != WORKSPACE:
        raise ValueError('La ruta debe permanecer dentro de PulseProyect.')
    os.makedirs(parent, mode=0o700, exist_ok=True)
    existed = os.path.exists(target)
    with open(target, 'w', encoding='utf8') as handle:
        handle.write(text)
    return ('Actualizado' if existed else 'Creado') + ': ' + target