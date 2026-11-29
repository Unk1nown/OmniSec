"""Agente de programación autónomo para PulseAI Coder.

Sigue el patrón de Claude Code: el modelo local elige una herramienta por paso,
este módulo la ejecuta, le devuelve la observación y repite hasta que el modelo
llama a ``finish``. Todo ocurre dentro de PulseProyect. Los comandos se
ejecutan con Bubblewrap (sin red) y solo si el usuario los confirma.
"""
import json
import os
import re
import shlex
import shutil
import subprocess

from workspace_tools import ensure_workspace

MAX_STEPS = 12
MAX_READ = 24_000
MAX_WRITE = 60_000
MAX_OBSERVATION = 6_000
MAX_CONTEXT = 24_000
MAX_MATCHES = 60
COMMAND_TIMEOUT = 25
SKIP_DIRS = {'.git', '.pulseai-build', 'node_modules', '__pycache__', 'target', 'dist', '.venv'}
COMMANDS = ('python3', 'python', 'node', 'javac', 'java', 'g++', 'gcc', 'make', 'ls', 'cat')


class AgentError(ValueError):
    """Error controlado: se devuelve al modelo como observación."""


def system_prompt(workspace):
    allowed = ', '.join(COMMANDS)
    return f"""Eres PulseAI Agent, un ingeniero de software autónomo que trabaja dentro de {workspace}.
Resuelves la petición real del usuario, no la describes. En cada paso eliges UNA herramienta y esperas la observación.

Responde SIEMPRE con un solo objeto JSON, sin texto antes ni después.

Herramientas:
{{"tool":"list_files","path":"."}}
{{"tool":"read_file","path":"src/main.py"}}
{{"tool":"write_file","path":"src/main.py","content":"contenido completo del archivo"}}
{{"tool":"search","pattern":"texto o expresión regular","path":"."}}
{{"tool":"run_command","command":"python3 app.py"}}
{{"tool":"finish","summary":"qué hiciste, cómo se ejecuta y qué falta"}}

Reglas obligatorias:
1. Una sola herramienta por respuesta. Nada de explicaciones fuera del JSON.
2. Antes de modificar un archivo existente, léelo primero.
3. Escribe archivos completos y ejecutables: imports, clases, cierre de bloques y punto de entrada. Prohibido TODO, «...» o fragmentos omitidos.
4. Todo el contenido real va dentro de "content"; los saltos de línea pueden ir como \\n y las comillas escapadas como \\".
5. Usa rutas relativas dentro del proyecto; nunca rutas absolutas, "~" ni "..".
6. Verifica el código con run_command cuando exista un intérprete adecuado (python3, node, javac, g++, gcc) y corrige los errores que muestre la observación.
7. No inventes resultados: solo puedes afirmar lo que aparezca en una observación.
8. Si algo ya funciona, no lo reescribas sin motivo.
9. Termina con finish y un resumen breve y honesto, con el comando para ejecutar el proyecto.
Comandos permitidos: {allowed}. Cada comando se ejecuta aislado, sin red, y el usuario puede rechazarlo."""


def _resolve(base, path):
    raw = (path or '.').strip()
    if not raw:
        raw = '.'
    if raw.startswith(('/', '~')) or '\0' in raw:
        raise AgentError('Usa una ruta relativa dentro del proyecto, sin "/" inicial ni "~".')
    target = os.path.realpath(os.path.join(base, raw))
    try:
        inside = os.path.commonpath([base, target]) == base
    except ValueError:
        inside = False
    if not inside:
        raise AgentError('La ruta sale del proyecto. Usa solo rutas relativas dentro de él.')
    return target


def _clip(text, limit=MAX_OBSERVATION):
    text = text or ''
    if len(text) <= limit:
        return text
    half = limit // 2
    return text[:half].rstrip() + '\n\n[… contenido recortado …]\n\n' + text[-half:].lstrip()


def _tree(base, limit=120):
    rows = []
    for root, dirs, names in os.walk(base):
        dirs[:] = sorted(item for item in dirs if item not in SKIP_DIRS and not item.startswith('.'))
        relative = os.path.relpath(root, base)
        depth = 0 if relative == '.' else relative.count(os.sep) + 1
        if depth >= 3:
            dirs[:] = []
        prefix = '' if relative == '.' else relative + os.sep
        for name in sorted(names):
            if len(rows) >= limit:
                break
            if name.startswith('.') or name.endswith(('.pyc', '.class', '.o')):
                continue
            rows.append(prefix + name)
        if len(rows) >= limit:
            break
    return '\n'.join(rows) if rows else '(proyecto vacío)'


def _load_json(raw):
    try:
        return json.loads(raw)
    except json.JSONDecodeError:
        try:
            # strict=False acepta saltos de línea literales dentro de las cadenas,
            # algo habitual cuando un modelo pequeño escribe archivos completos.
            return json.loads(raw, strict=False)
        except json.JSONDecodeError:
            return None


def _objects(text):
    """Recorre objetos JSON equilibrados, aunque estén dentro de un bloque Markdown."""
    for match in re.finditer(r'\{', text):
        start = match.start()
        depth, quoted, escaped = 0, False, False
        for index in range(start, len(text)):
            char = text[index]
            if quoted:
                if escaped:
                    escaped = False
                elif char == '\\':
                    escaped = True
                elif char == '"':
                    quoted = False
            elif char == '"':
                quoted = True
            elif char == '{':
                depth += 1
            elif char == '}':
                depth -= 1
                if depth == 0:
                    yield text[start:index + 1]
                    break


def _loose_write(text):
    """Recupera una escritura cuando el JSON está mal formado (modelos pequeños)."""
    tool = re.search(r'"tool"\s*:\s*"(write_file)"', text)
    path = re.search(r'"path"\s*:\s*"([^"\n]+)"', text)
    content = re.search(r'"content"\s*:\s*"', text)
    if not (tool and path and content):
        return None
    body = text[content.end():]
    end = body.rfind('"')
    if end != -1:
        body = body[:end]
    decoded = _load_json('"' + body + '"')
    return {'tool': 'write_file', 'path': path.group(1), 'content': decoded if isinstance(decoded, str) else body}


def parse_action(text):
    """Devuelve la acción del modelo o None si no hay JSON utilizable."""
    for raw in _objects(text or ''):
        data = _load_json(raw)
        if isinstance(data, dict):
            tool = data.get('tool') or data.get('action') or data.get('herramienta')
            if isinstance(tool, str) and tool.strip():
                data['tool'] = tool.strip()
                return data
    return _loose_write(text or '')


def _list_files(base, path):
    target = _resolve(base, path)
    if not os.path.isdir(target):
        raise AgentError('No es una carpeta del proyecto.')
    rows = []
    for name in sorted(os.listdir(target))[:200]:
        full = os.path.join(target, name)
        rows.append(name + ('/' if os.path.isdir(full) else ''))
    return '\n'.join(rows) if rows else 'Carpeta vacía.'


def _read_file(base, path):
    target = _resolve(base, path)
    if not os.path.isfile(target) or os.path.islink(target):
        raise AgentError('No es un archivo normal del proyecto: ' + path)
    if os.path.getsize(target) > MAX_READ:
        raise AgentError(f'El archivo supera {MAX_READ // 1000} KB. Divídelo o lee solo lo necesario.')
    with open(target, 'rb') as handle:
        data = handle.read()
    if b'\0' in data:
        raise AgentError('El archivo parece binario y no se muestra.')
    return data.decode('utf8', 'replace')


def _write_file(base, path, content, state):
    if not isinstance(content, str) or not content.strip():
        raise AgentError('Falta "content" con el contenido completo del archivo.')
    if len(content.encode('utf8')) > MAX_WRITE:
        raise AgentError(f'El archivo supera {MAX_WRITE // 1000} KB; divídelo en módulos.')
    target = _resolve(base, path)
    if os.path.islink(target):
        raise AgentError('No se escriben enlaces simbólicos.')
    parent = os.path.dirname(target) or base
    os.makedirs(parent, mode=0o700, exist_ok=True)
    existed = os.path.exists(target)
    with open(target, 'w', encoding='utf8') as handle:
        handle.write(content.rstrip() + '\n')
    relative = os.path.relpath(target, base)
    if relative not in state['files']:
        state['files'].append(relative)
    size = os.path.getsize(target)
    return ('Actualizado' if existed else 'Creado') + f': {relative} ({size} bytes)'


def _search(base, pattern, path):
    if not isinstance(pattern, str) or not pattern.strip():
        raise AgentError('Falta "pattern" para buscar.')
    try:
        expression = re.compile(pattern)
    except re.error:
        expression = re.compile(re.escape(pattern))
    target = _resolve(base, path or '.')
    roots = [target] if os.path.isfile(target) else None
    matches, skipped = [], 0

    def visit(filename):
        nonlocal skipped
        if len(matches) >= MAX_MATCHES:
            return
        try:
            if os.path.getsize(filename) > 256_000:
                skipped += 1
                return
            with open(filename, 'rb') as handle:
                data = handle.read()
        except OSError:
            skipped += 1
            return
        if b'\0' in data:
            skipped += 1
            return
        for number, line in enumerate(data.decode('utf8', 'replace').splitlines(), 1):
            if expression.search(line):
                matches.append(f'{os.path.relpath(filename, base)}:{number}: {line.strip()[:200]}')
                if len(matches) >= MAX_MATCHES:
                    return

    if roots:
        visit(target)
    else:
        for root, dirs, names in os.walk(target):
            dirs[:] = [item for item in dirs if item not in SKIP_DIRS and not item.startswith('.')]
            for name in sorted(names):
                visit(os.path.join(root, name))
                if len(matches) >= MAX_MATCHES:
                    break
            if len(matches) >= MAX_MATCHES:
                break
    if not matches:
        return f'Sin coincidencias para {pattern!r}.' + (f' ({skipped} archivos omitidos)' if skipped else '')
    header = f'{len(matches)} coincidencia(s)' + (' (límite alcanzado)' if len(matches) >= MAX_MATCHES else '')
    return header + ':\n' + '\n'.join(matches)


def _argv(command):
    if not isinstance(command, str) or not command.strip():
        raise AgentError('Falta "command".')
    if any(char in command for char in '`;$|&><\n'):
        raise AgentError('El comando usa operadores de shell no permitidos. Ejecuta un solo programa.')
    try:
        argv = shlex.split(command)
    except ValueError as error:
        raise AgentError('El comando está mal formado: ' + str(error)) from error
    if not argv:
        raise AgentError('Comando vacío.')
    executable = argv[0]
    if os.path.basename(executable) != executable or executable not in COMMANDS:
        raise AgentError('Comando no permitido. Permitidos: ' + ', '.join(COMMANDS))
    return argv


def _run_command(base, command, state, confirm):
    argv = _argv(command)
    if not state['allow_all']:
        if confirm is None:
            raise AgentError('El usuario no autorizó ejecutar comandos en esta sesión.')
        approved = confirm(command)
        if approved == 'all':
            state['allow_all'] = True
        elif not approved:
            return 'El usuario rechazó ejecutar el comando. Prueba otra comprobación o termina con finish explicando qué falta.'
    bwrap = shutil.which('bwrap')
    if not bwrap:
        raise AgentError('Bubblewrap no está instalado; no ejecuto comandos sin aislamiento.')
    isolated = [
        bwrap, '--unshare-all', '--die-with-parent', '--new-session',
        '--ro-bind', '/usr', '/usr',
        '--symlink', 'usr/lib', '/lib', '--symlink', 'usr/lib', '/lib64',
        '--bind', base, '/project',
        '--tmpfs', '/tmp', '--proc', '/proc', '--dev', '/dev',
        '--chdir', '/project', '--clearenv',
        '--setenv', 'PATH', '/usr/bin', '--setenv', 'HOME', '/tmp',
        '--setenv', 'PYTHONDONTWRITEBYTECODE', '1',
        *argv,
    ]
    state['commands'] += 1
    try:
        result = subprocess.run(isolated, text=True, capture_output=True, timeout=COMMAND_TIMEOUT)
    except FileNotFoundError as error:
        raise AgentError('Comando no disponible en el sistema: ' + argv[0]) from error
    except subprocess.TimeoutExpired:
        return f'Tiempo agotado ({COMMAND_TIMEOUT}s) al ejecutar: {command}'
    output = (result.stdout + result.stderr).strip() or 'Sin salida.'
    return f'Comando: {command}\nCódigo de salida: {result.returncode}\n{output}'


def _execute(name, action, base, state, confirm):
    if name == 'list_files':
        return _list_files(base, action.get('path'))
    if name == 'read_file':
        path = action.get('path')
        if not isinstance(path, str) or not path.strip():
            raise AgentError('Falta "path".')
        return _read_file(base, path)
    if name == 'write_file':
        path = action.get('path')
        if not isinstance(path, str) or not path.strip():
            raise AgentError('Falta "path".')
        return _write_file(base, path, action.get('content'), state)
    if name == 'search':
        return _search(base, action.get('pattern'), action.get('path'))
    if name == 'run_command':
        return _run_command(base, action.get('command'), state, confirm)
    raise AgentError(f'Herramienta desconocida: {name}. Usa list_files, read_file, write_file, search, run_command o finish.')


def _trim(messages, budget=MAX_CONTEXT):
    while len(messages) > 4 and sum(len(item['content']) for item in messages) > budget:
        del messages[2:4]


def _detail(action):
    for key in ('path', 'command', 'pattern'):
        value = action.get(key)
        if isinstance(value, str) and value.strip():
            return value.strip()[:120]
    return ''


def run_agent(profile, request, *, workspace=None, ask=None, confirm=None, log=print,
              max_steps=MAX_STEPS, predict=None, tick=None):
    """Ejecuta el bucle del agente hasta ``finish`` o hasta agotar los pasos.

    ``ask(messages)`` devuelve la respuesta cruda del modelo; ``confirm(command)``
    decide si se ejecuta un comando (True, False o 'all'). El resultado es un
    diccionario con ok, summary, steps, files y commands.
    """
    base = os.path.realpath(workspace) if workspace else os.path.realpath(ensure_workspace())
    os.makedirs(base, mode=0o700, exist_ok=True)

    def _ask(messages):
        if ask is not None:
            return ask(messages)
        from qwen_backend import complete
        return complete(profile, messages, predict=predict, on_token=tick)

    state = {'allow_all': False, 'files': [], 'commands': 0}
    messages = [
        {'role': 'system', 'content': system_prompt(base)},
        {'role': 'user', 'content': 'Archivos actuales del proyecto:\n' + _tree(base)
                                    + '\n\nPetición del usuario: ' + ' '.join(request.split())},
    ]
    failures = 0
    for step in range(1, max_steps + 1):
        log(f'[{step}/{max_steps}] pensando…')
        answer = _ask(messages)
        action = parse_action(answer)
        if action is None:
            failures += 1
            if failures >= 3:
                return {'ok': False, 'summary': 'El modelo no devolvió acciones JSON válidas. Prueba con una petición más corta o un modelo mayor.',
                        'steps': step, 'files': state['files'], 'commands': state['commands']}
            messages.append({'role': 'assistant', 'content': _clip(answer, 1200)})
            messages.append({'role': 'user', 'content': 'No pude leer tu acción. Responde solo con un objeto JSON como '
                                                        '{"tool":"read_file","path":"archivo"}. Sin texto alrededor.'})
            continue
        failures = 0
        name = action['tool']
        if name == 'finish':
            summary = action.get('summary') or action.get('message') or 'Trabajo terminado.'
            return {'ok': True, 'summary': str(summary).strip(), 'steps': step,
                    'files': state['files'], 'commands': state['commands']}
        log(f'[{step}/{max_steps}] {name} {_detail(action)}'.rstrip())
        try:
            observation = _execute(name, action, base, state, confirm)
        except AgentError as error:
            observation = 'ERROR: ' + str(error)
        except OSError as error:
            observation = 'ERROR de archivo: ' + str(error)
        messages.append({'role': 'assistant', 'content': _clip(json.dumps(action, ensure_ascii=False), 2000)})
        messages.append({'role': 'user', 'content': 'OBSERVACIÓN\n' + _clip(str(observation))})
        _trim(messages)
    return {'ok': False, 'summary': f'Alcancé el límite de {max_steps} pasos sin llamar a finish. Revisa los archivos y continúa con otra petición.',
            'steps': max_steps, 'files': state['files'], 'commands': state['commands']}
