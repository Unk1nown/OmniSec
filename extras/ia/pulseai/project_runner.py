"""Comprobación y ejecución aislada de proyectos creados por PulseAI.

Solo opera en PulseProyect. Compila Java y C++ sin ejecutar scripts de npm;
la ejecución se aísla con Bubblewrap, sin red ni acceso al resto del host.
"""
import os
import shutil
import subprocess
from workspace_tools import WORKSPACE, ensure_workspace

BUILD = os.path.join(WORKSPACE, '.pulseai-build')


def _sources(suffix):
    rows = []
    for root, dirs, names in os.walk(WORKSPACE):
        dirs[:] = [item for item in dirs if item != '.pulseai-build']
        for name in names:
            if name.endswith(suffix):
                rows.append(os.path.relpath(os.path.join(root, name), WORKSPACE))
    return sorted(rows)


def _command(command, timeout=35):
    try:
        result = subprocess.run(command, cwd=WORKSPACE, text=True, capture_output=True, timeout=timeout)
    except subprocess.TimeoutExpired:
        return False, 'Tiempo agotado durante la comprobación.'
    output = (result.stdout + result.stderr).strip()
    return result.returncode == 0, output or 'Comprobación terminada sin salida.'


def test_project():
    ensure_workspace()
    os.makedirs(BUILD, mode=0o700, exist_ok=True)
    reports = []
    success = True
    java = _sources('.java')
    cpp = _sources('.cpp') + _sources('.cc') + _sources('.cxx')
    if java:
        target = os.path.join(BUILD, 'java')
        os.makedirs(target, mode=0o700, exist_ok=True)
        ok, output = _command(['javac', '-proc:none', '-d', target, *java])
        success &= ok; reports.append(('Java', ok, output))
    if cpp:
        target = os.path.join(BUILD, 'app')
        ok, output = _command(['g++', '-std=c++17', '-Wall', '-Wextra', '-O0', *cpp, '-o', target])
        success &= ok; reports.append(('C++', ok, output))
    if os.path.exists(os.path.join(WORKSPACE, 'package.json')):
        reports.append(('Electron', True, 'package.json detectado. PulseAI no ejecuta scripts npm automáticamente; revisa el proyecto y ejecuta npm install/start de forma manual.'))
    if not reports:
        return False, 'No encontré archivos Java, C++ ni package.json en PulseProyect.'
    text = '\n\n'.join(f'[{name}: {"OK" if ok else "ERROR"}]\n{output}' for name, ok, output in reports)
    return success, text


def run_project(kind, entry=''):
    bwrap = shutil.which('bwrap')
    if not bwrap:
        raise RuntimeError('Bubblewrap no está instalado; no puedo ejecutar el proyecto de forma aislada.')
    if kind == 'cpp':
        command = ['/project/.pulseai-build/app']
    elif kind == 'java' and entry:
        command = ['/usr/bin/java', '-cp', '/project/.pulseai-build/java', entry]
    else:
        raise ValueError('Usa /run cpp o /run java NombreDeClase.')
    if kind == 'cpp' and not os.path.isfile(os.path.join(BUILD, 'app')):
        raise ValueError('Primero usa /test para compilar el proyecto C++.')
    if kind == 'java' and not os.path.isdir(os.path.join(BUILD, 'java')):
        raise ValueError('Primero usa /test para compilar el proyecto Java.')
    isolated = [
        bwrap, '--unshare-all', '--die-with-parent', '--new-session',
        '--ro-bind', '/usr', '/usr', '--symlink', 'usr/lib', '/lib', '--symlink', 'usr/lib', '/lib64',
        '--ro-bind', WORKSPACE, '/project', '--tmpfs', '/tmp', '--proc', '/proc', '--dev', '/dev',
        '--chdir', '/project', '--clearenv', '--setenv', 'PATH', '/usr/bin', *command,
    ]
    return _command(isolated, timeout=12)
