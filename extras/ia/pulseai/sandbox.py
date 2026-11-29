"""Sandbox efímero para experimentar código Python sin tocar el host.

Usa Bubblewrap con red aislada, sistema de archivos mínimo y límites de
recursos. El código solo puede escribir en un tmpfs que desaparece al terminar.
"""
import os
import resource
import shutil
import subprocess
import base64

MAX_CODE = 8_000
MAX_OUTPUT = 10_000

def run_python(code):
    if not code or not code.strip():
        raise ValueError('Escribe código Python después de /sandbox py.')
    if len(code) > MAX_CODE or '\0' in code:
        raise ValueError('El código supera el límite del sandbox o contiene bytes no válidos.')
    bwrap=shutil.which('bwrap')
    if not bwrap:
        raise RuntimeError('Bubblewrap no está instalado; el sandbox no puede iniciarse.')
    # Los límites se aplican dentro del espacio de nombres, no antes de crear
    # Bubblewrap: el límite de procesos del host incluye las apps del usuario.
    wrapper=(
        "import os,base64,resource;"
        "resource.setrlimit(resource.RLIMIT_CPU,(4,4));"
        "resource.setrlimit(resource.RLIMIT_AS,(512*1024*1024,)*2);"
        "resource.setrlimit(resource.RLIMIT_FSIZE,(2*1024*1024,)*2);"
        "resource.setrlimit(resource.RLIMIT_NPROC,(32,32));"
        "exec(compile(base64.b64decode(os.environ['PULSEAI_CODE']),'sandbox.py','exec'))"
    )
    encoded=base64.b64encode(code.encode('utf8')).decode('ascii')
    command=[
        bwrap, '--unshare-all', '--die-with-parent', '--new-session',
        '--ro-bind', '/usr', '/usr', '--symlink', 'usr/lib', '/lib', '--symlink', 'usr/lib', '/lib64',
        '--tmpfs', '/work', '--tmpfs', '/tmp', '--proc', '/proc', '--dev', '/dev',
        '--chdir', '/work', '--clearenv', '--setenv', 'PATH', '/usr/bin', '--setenv', 'HOME', '/tmp',
        '--setenv', 'PYTHONDONTWRITEBYTECODE', '1', '--setenv', 'PYTHONHASHSEED', '0',
        '--setenv', 'PULSEAI_CODE', encoded,
        '/usr/bin/python3', '-I', '-c', wrapper,
    ]
    try:
        completed=subprocess.run(command,text=True,capture_output=True,timeout=6)
    except subprocess.TimeoutExpired:
        return 'Sandbox: tiempo agotado (límite de 6 segundos).'
    stdout=completed.stdout[:MAX_OUTPUT]; stderr=completed.stderr[:MAX_OUTPUT]
    result=f'Sandbox Python · salida {completed.returncode}\n'
    if stdout: result+='\nSTDOUT:\n'+stdout
    if stderr: result+='\nSTDERR:\n'+stderr
    if not stdout and not stderr: result+='\nSin salida.'
    return result

def help_text():
    return ('Sandbox aislado (sin red, sin acceso al disco del host, 6 s CPU/tiempo):\n'
            '• /sandbox py print(2 + 2)\n'
            '• /sandbox py import os; print(os.listdir("."))\n'
            'El directorio de trabajo es temporal y se elimina tras cada ejecución.')
