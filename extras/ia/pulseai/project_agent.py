"""Creación acotada de proyectos para PulseAI Coder.

El modelo propone un manifiesto JSON y este módulo valida cada ruta antes de
escribirla dentro del espacio de trabajo. No ejecuta código ni accede a rutas
fuera del límite que fije ``workspace_tools``.
"""
import json
import re
from workspace_tools import write_file

MAX_FILES = 24
MAX_FILE_BYTES = 20_000


def build_prompt(request):
    return f"""Crea un proyecto completo y funcional para: {request}

Devuelve ÚNICAMENTE JSON válido, sin Markdown ni explicación, con esta forma:
{{"summary":"descripción breve","files":[{{"path":"ruta/archivo.ext","content":"contenido completo"}}]}}

Reglas obligatorias:
- Elige el lenguaje según la petición. Preferidos y verificables aquí: Java 17 (sin Maven ni Gradle, solo javac), C++17 y Electron. Si piden Rust, entrega src/main.rs y Cargo.toml sabiendo que la comprobación será manual.
- Rutas relativas con "/", sin rutas absolutas, sin "..", sin espacios raros y sin rutas repetidas.
- Cada archivo debe ser completo y compilar: imports, clases, cierre de bloques y punto de entrada. Nada de TODO, "..." ni fragmentos omitidos.
- Incluye solo los archivos necesarios: el proyecto debe poder compilarse o abrirse tal cual. Para Java una clase pública por archivo con el nombre del archivo. Para Electron: package.json, proceso principal, preload y renderer, con contextIsolation activo y nodeIntegration desactivado. Para C++: archivos .cpp/.hpp coherentes.
- Cada archivo debe pesar menos de 20 KB; si algo es más grande, divídelo en módulos con nombres claros.
- No incluyas binarios, node_modules, dependencias instaladas, secretos ni contenido en base64.
- En summary resume en una frase qué hace el proyecto y cómo se compila o se abre. Máximo {MAX_FILES} archivos."""


def parse_manifest(answer):
    candidate = answer.strip()
    fenced = re.search(r'```(?:json)?\s*(\{.*\})\s*```', candidate, re.DOTALL | re.IGNORECASE)
    if fenced:
        candidate = fenced.group(1)
    else:
        start, end = candidate.find('{'), candidate.rfind('}')
        if start != -1 and end > start:
            candidate = candidate[start:end + 1]
    try:
        data = json.loads(candidate)
    except json.JSONDecodeError as error:
        raise ValueError('Coder no devolvió un manifiesto de proyecto válido. Prueba con una descripción más pequeña.') from error
    if not isinstance(data, dict):
        raise ValueError('El manifiesto debe ser un objeto JSON con summary y files.')
    files = data.get('files')
    if not isinstance(files, list) or not files or len(files) > MAX_FILES:
        raise ValueError(f'El proyecto debe contener entre 1 y {MAX_FILES} archivos.')
    validated = []
    seen = set()
    for item in files:
        if not isinstance(item, dict):
            raise ValueError('El manifiesto contiene un archivo inválido.')
        path, content = item.get('path'), item.get('content')
        if not isinstance(path, str) or not path.strip() or not isinstance(content, str):
            raise ValueError('Cada archivo necesita ruta y contenido de texto.')
        path = path.strip()
        if path.startswith('./'):
            path = path[2:]
        path = path.lstrip('/')
        if not path:
            raise ValueError('El manifiesto contiene una ruta vacía.')
        if path in seen:
            raise ValueError(f'El manifiesto repite la ruta {path}.')
        seen.add(path)
        validated.append((path, content))
    summary = data.get('summary')
    if not isinstance(summary, str) or not summary.strip():
        summary = 'Proyecto creado.'
    return summary.strip(), validated


def write_manifest(files):
    """Escribe el proyecto solo si todos los archivos pasan las validaciones."""
    prepared = []
    for path, content in files:
        text = content.rstrip() + '\n'
        if len(text.encode('utf8')) > MAX_FILE_BYTES:
            raise ValueError(f'{path} supera 20 KB. Pide a Coder que lo divida en módulos más pequeños.')
        prepared.append((path, text))
    written = []
    for path, text in prepared:
        write_file(path, text)
        written.append(path)
    return written
