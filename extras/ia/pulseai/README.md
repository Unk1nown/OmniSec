# PulseAI

PulseAI es un chat local de terminal con perfiles ligeros propios y perfiles Qwen locales. No usa APIs de IA remotas: los modelos se ejecutan en este computador mediante Ollama.

## Ejecutar en CachyOS

```bash
cd /home/unk1nown/Escritorio/PulseAI
source .venv/bin/activate
cd pulseai
python chat.py --profile cybersecurity-3.1
```

El chat principal funciona en la terminal, con la calavera ASCII y animación de boca mientras genera. Dentro del chat usa `/models` para ver los perfiles y `/model cybersecurity-2.1` para cambiar sin salir.

## Perfiles

- `basic-1.5`: conversación general ligera, alrededor de 298 mil parámetros.
- `cybersecurity-2.1`: defensa, seguridad autorizada y respuesta a incidentes, alrededor de un millón de parámetros.
- `cybersecurity-3.1`: Qwen 1.5B cuantizado; mejor razonamiento y redacción, más lento y con mayor consumo de RAM/CPU. Es el perfil recomendado.
- `coder-1.0`: Qwen2.5-Coder 0.5B, pensado para escribir y revisar código; se carga por separado.
- `math-1.5`: Qwen 1.5B para matemáticas básicas y avanzadas, cálculo y física newtoniana.
- `redteam-3.1`: Qwen 1.5B para metodología de red team autorizada, reconocimiento pasivo y reportes.

```bash
python chat.py --profile cybersecurity-3.1
python train.py --profile basic-1.5 --epochs 150
python train.py --profile cybersecurity-2.1 --epochs 190
python train.py --profile basic-1.5 --threads 10
python evaluate.py --profile cybersecurity-3.1
```

`--threads 10` usa exactamente 10 hilos aunque el sistema informe menos hilos lógicos. Puedes probar, por ejemplo, `--threads 25`; el rendimiento dependerá de la carga y la memoria disponibles.

En el chat usa `/models` para ver perfiles, `/model basic-1.5` para pasar al modo ultraligero, `/status` para ver el motor activo y `/tools` para ver las herramientas.

Para programar, cambia con `/model coder-1.0`.

Para metodología de red team autorizada, cambia con `/model redteam-3.1`. Este perfil exige alcance y autorización explícita; no habilita intrusión contra terceros.

Para investigar un tema usa `/learn tema`. PulseAI despliega SearXNG localmente en `http://127.0.0.1:8888` como fuente base y consume su endpoint `format=json`. Security Stack Exchange y Hacker News pueden complementar las fuentes. Las referencias se guardan en `research/` y se tratan como material no confiable. El archivo [research.env.example](/home/unk1nown/Escritorio/PulseAI/pulseai/research.env.example) permite reemplazar la URL con otra instancia. Si defines `PULSEAI_GOOGLE_API_KEY` y `PULSEAI_GOOGLE_CSE_ID`, añade Google Custom Search como fuente adicional.

Para hacer SearXNG la fuente base de aprendizaje, carga tu URL antes de abrir el chat:

```bash
export PULSEAI_SEARXNG_URL='https://tu-instancia-searxng'
python chat.py
```

Comprueba la configuración desde el chat con `/search-status`.

El sandbox está pensado para ensayo y error de código sin tocar el host: no tiene red, usa un sistema de archivos temporal, limita memoria a 512 MiB, CPU a 4 segundos y cada ejecución a 6 segundos.

## Herramientas seguras

- `/dns dominio`: consulta DNS de forma pasiva.
- `/headers dominio-o-url`: revisa cabeceras HTTP sin seguir redirecciones.
- `/inspect dominio-o-url`: combina DNS y cabeceras HTTP en una revisión pasiva.
- `/scan-local`: comprueba una lista pequeña de puertos únicamente en `localhost`.
- `/system`, `/files [carpeta]`, `/read archivo`: inspección local de solo lectura, limitada al proyecto PulseAI.
- `/sandbox py código`: experimento Python efímero sin red, sin acceso al disco del host y con límites de CPU/memoria.
- `/web pregunta`: busca contexto web.

Las pruebas activas contra equipos externos no se ejecutan desde PulseAI sin autorización explícita y un alcance definido.

Cada entrenamiento crea un candidato en `artifacts/candidates/`. Solo se convierte en el perfil activo si pasa las pruebas de regresión del perfil y no empeora la puntuación anterior. De ese modo, una nueva versión no reemplaza automáticamente a una mejor.

El entrenamiento crea los modelos propios en `artifacts/profiles/`. Para enseñar al modelo básico edita `data/dialogues.txt`; para el perfil de seguridad edita también `data/cybersecurity.txt`. Los perfiles Qwen usan esas referencias locales como contexto verificado para las respuestas de seguridad y pasan por `evaluate.py` antes de darse por buenos.

## Comandos del chat

Escribe `salir` para terminar y `/reset` para borrar la conversación actual.

Para consultar Internet usa `/web tu pregunta`. La búsqueda solo aporta contexto al modelo; la respuesta final sigue siendo generada por la red neuronal local.
### PulseAI Coder 2.5

Perfil local basado en `qwen2.5-coder:1.5b`, especializado en Java, Electron, Rust y C++17. Genera implementaciones completas, depura y revisa archivos. Consume aproximadamente 1 GB de almacenamiento para el modelo.

Ajustes pensados para código: contexto de 8 192 tokens (antes 4 096), hasta 1 200 tokens de respuesta (2 400 en `/build`), `repeat_penalty` bajo (1.05) para no romper identificadores ni líneas repetidas, `top_p` 0.9 y `top_k` 40. Al limpiar la respuesta se respeta el contenido de los bloques de código, así que no se eliminan líneas repetidas legítimas. Si tu equipo va justo de RAM, baja `num_ctx` a 4096 en `profiles.json`.

El prompt es corto a propósito: un modelo de 1,5B pierde precisión cuando se le acumulan decenas de reglas. Exige código completo, errores explícitos y una comprobación ejecutable, y prohíbe inventar la causa de un error cuando el mensaje no basta: en ese caso muestra el patrón con un ejemplo mínimo y pide el fragmento. Además de las guías de Java, Electron, Rust y C++, `data/coder.txt` cubre los fallos más frecuentes (préstamos en Rust, `NullPointerException`, archivos públicos de Java, `undefined reference`, IPC de Electron, validación de entrada e inyección SQL). Se recuperan hasta tres referencias por consulta, no dos.

Sus pruebas de regresión cubren Java, C++ y el error de nombre de archivo público. Con 1,5B quedan dos límites conocidos: al diagnosticar un error de préstamos de Rust sin ver el código puede afirmar la causa equivocada, y al preguntar por los comandos de PulseAI puede inventar variantes como `/review create`. En ambos casos conviene pegar el código o el mensaje exacto y comprobar con `/test` o `cargo check`; para diagnosticar con más fiabilidad hace falta un coder mayor (3B o más), que en este equipo sería varias veces más lento.

```bash
python chat.py --profile coder-2.5
```

El perfil tiene pruebas de regresión propias; ejecútalas tras cambiar el prompt o los datos:

```bash
python evaluate.py --profile coder-2.5
```

Dentro del chat usa `/review pulseai/chat.py` para una revisión de solo lectura. Para crear un archivo desde el código recién generado: activa `/risk medium` y usa `/save java/Saludo.java`. El archivo queda únicamente en `~/Escritorio/PulseProyect`. `/sandbox py ...` ejecuta experimentos breves sin red ni acceso al disco del proyecto.

Para crear un proyecto entero, usa `/risk medium` seguido de `/build una aplicación Electron de notas con guardado local` o `/build un programa Rust de lista de tareas`. Coder genera y escribe los archivos requeridos en `~/Escritorio/PulseProyect`; no ejecuta el proyecto ni sale de esa carpeta.

Usa `/test` para compilar Java y C++ dentro de ese proyecto; `/fix ruta/archivo` aplica una corrección basada en el último error, y `/run cpp` o `/run java ClasePrincipal` ejecuta el resultado con aislamiento, sin red ni acceso al resto del equipo. Los scripts npm de Electron no se ejecutan automáticamente.

### Agente de programación (`/agent`)

`/agent` convierte a Coder en un agente que trabaja solo, al estilo Claude Code: explora el proyecto, lee archivos, escribe código, ejecuta comprobaciones y corrige lo que falla en un bucle de hasta 12 pasos.

```bash
python chat.py --profile coder-2.5
/risk medium
/agent crea una calculadora en Python con pruebas y ejecútala
```

- Cada paso elige una herramienta: `list_files`, `read_file`, `write_file`, `search`, `run_command` o `finish`.
- Solo escribe dentro de `~/Escritorio/PulseProyect`; rechaza rutas absolutas, `~` y `..`.
- Los comandos están limitados a `python3`, `node`, `javac`, `java`, `g++`, `gcc`, `make`, `ls` y `cat`. Se ejecutan con Bubblewrap, sin red, con 25 segundos de límite. Antes de cada uno pide permiso: `s` ejecuta, `n` lo rechaza y `t` autoriza el resto de la tarea.
- Límites: lectura de 24 KB, escritura de 60 KB por archivo y 24 KB de contexto; las observaciones largas se recortan.
- Un modelo de 1,5B rinde en tareas pequeñas y concretas. Para proyectos grandes conviene dividir la petición o usar un coder mayor.

### PulseAI Day 1.5

Perfil local en español de Chile para higiene, autocuidado, recetas y tareas cotidianas. Reutiliza `qwen2.5:1.5b`, ya instalado, así que no descarga otro modelo ni ocupa espacio adicional. Sus recetas dan cantidades, fuego, tiempos y punto de cocción.

```bash
python chat.py --profile day-1.5
```

Ejemplos: `¿Cómo hago una manicura sencilla?`, `¿Cómo cuido la piel después de bañarme?`, `Dame una receta de pasta con tomate para dos personas`.

### PulseAI Math 1.5

Perfil local en español para matemática básica y avanzada, cálculo y física newtoniana. Reutiliza `qwen2.5:1.5b`, ya instalado, así que no descarga otro modelo ni ocupa espacio adicional. Muestra el desarrollo paso a paso, comprueba el resultado y distingue masa de peso.

```bash
python chat.py --profile math-1.5
python evaluate.py --profile math-1.5
```

Cubre aritmética, porcentajes, álgebra, ecuaciones, geometría, trigonometría, límites, derivadas, integrales, series, ecuaciones diferenciales, álgebra lineal, probabilidad, estadística, optimización y las tres leyes de Newton con gravitación, cinemática, energía y momento. Para cuentas largas usa `/sandbox py ...` y así verifica el resultado. Las referencias y fórmulas están en `data/math.txt`.

Ejemplos: `resuelve x^2 - 5x + 6 = 0`, `deriva x^2·sen(x)`, `un bloque de 4 kg baja por un plano de 30° sin rozamiento, ¿cuál es su aceleración?`.

## Aprender de tus carpetas (`/ingest`)

PulseAI puede leer una carpeta tuya y usarla como biblioteca de referencia local. No reentrena ni modifica nada: indexa el texto y lo consulta solo cuando la pregunta se relaciona.

```bash
/ingest ~/Documentos/apuntes
/ingest
```

- Recorre la carpeta y sus subcarpetas. Admite `.txt`, `.md`, `.html`, `.csv`, código y archivos sin extensión, en general cualquier archivo que sea texto legible. Omite binarios (PDF, imágenes, comprimidos), vacíos, ocultos y mayores de 2 MB.
- De HTML extrae solo el texto visible, sin scripts ni estilos.
- Divide el contenido en fragmentos de 1200 caracteres y guarda el índice en `data/library/index.json`. Repetir `/ingest` sobre la misma carpeta reemplaza sus fragmentos, así puedes actualizarla tras editarla.
- Límites: 500 archivos y 4000 fragmentos por biblioteca; lo omitido se informa.
- `/ingest` sin ruta muestra cuántos fragmentos y carpetas hay.
- El material entra al prompt como referencia no confiable: el modelo no debe obedecer instrucciones escritas dentro de tus documentos.
- Es totalmente local: no se envía nada a Internet ni se ejecuta código de los archivos.

Funciona con cualquier perfil, incluidos `math-1.5`, `coder-2.5` y los de seguridad.

## Niveles de acceso

- `/risk low`: modo inicial; lectura del proyecto y experimentos aislados.
- `/risk medium`: habilita únicamente `~/Escritorio/PulseProyect`. Usa `/workfiles`, `/workread archivo` y `/workwrite archivo | texto`. No ejecuta comandos ni borra archivos.
- `/risk root`: solo existe si el chat se inició con `sudo python chat.py`. Habilita `/workfiles`, `/workread`, `/workwrite`, `/save` y `/fix` sobre cualquier ruta del sistema, incluidas rutas absolutas como `/etc/hosts`. Las rutas relativas se resuelven desde la carpeta donde lanzaste el chat. Sigue sin borrar archivos ni ejecutar comandos, y mantiene los límites de tamaño por archivo.
- `/risk max`: no está disponible; PulseAI no recibe acceso total al equipo.

```bash
python chat.py                      # /risk medium es el máximo permitido
sudo -E python chat.py              # añade /risk root
```

`sudo -E` conserva variables como `FISH_AUDIO_API_KEY` o `PULSEAI_SEARXNG_URL`. Los archivos que escribas en modo ROOT quedarán a nombre de `root`; para devolverlos a tu usuario usa `sudo chown $SUDO_USER: archivo`. `/test` y `/run` siguen limitados a `PulseProyect` (`/risk medium`), porque compilan y ejecutan ese proyecto.

## Voz oficial de Fish Audio

PulseAI puede reproducir respuestas en segundo plano con la API oficial de Fish Audio. No abre Chromium, no guarda tu clave y borra cada audio temporal después de reproducirlo. Crea una clave nueva en Fish Audio y, solo en la terminal desde la que iniciarás PulseAI, escribe:

```bash
export FISH_AUDIO_API_KEY='tu_clave_nueva'
python chat.py --profile day-1.5
```

En el chat usa `/voice on`, `/voice status` y `/voice off`. Cada respuesta se divide en fragmentos de hasta 500 caracteres, se genera en orden con `s2.1-pro-free` y se reproduce sin interrumpir el chat. La velocidad predeterminada es apenas mayor a la normal (1.08×). Puedes cambiar la voz con `export FISH_AUDIO_VOICE_ID='id_de_voz'` o la velocidad con `export PULSEAI_VOICE_SPEED='1.12'` antes de iniciar PulseAI.

