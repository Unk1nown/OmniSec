"""Voz de PulseAI mediante la API oficial de Fish Audio.

La clave solo se lee de FISH_AUDIO_API_KEY en el entorno. Nunca se guarda en
el proyecto. El audio se genera y reproduce en una cola de fondo, y se borra
al terminar cada fragmento.
"""
import json
import os
import queue
import subprocess
import tempfile
import threading
from urllib.error import HTTPError, URLError
from urllib.request import Request, urlopen

API_URL = 'https://api.fish.audio/v1/tts'
DEFAULT_VOICE = 'a7dbcc9fbf9348debb8c92151a8c799d'
MAX_CHARS = 500


def _speed():
    """Velocidad apenas superior a la normal, configurable por entorno."""
    try:
        value = float(os.environ.get('PULSEAI_VOICE_SPEED', '1.08'))
    except ValueError:
        return 1.08
    return min(2.0, max(0.5, value))


def split_text(text, limit=MAX_CHARS):
    """Divide texto en límites seguros, prefiriendo puntuación y espacios."""
    cleaned = ' '.join(text.strip().split())
    chunks = []
    while cleaned:
        if len(cleaned) <= limit:
            chunks.append(cleaned)
            break
        boundary = max(cleaned.rfind(mark, 0, limit + 1) for mark in '.!?;:')
        if boundary < limit // 2:
            boundary = cleaned.rfind(' ', 0, limit + 1)
        if boundary <= 0:
            boundary = limit
        chunks.append(cleaned[:boundary + 1].strip())
        cleaned = cleaned[boundary + 1:].lstrip()
    return [chunk for chunk in chunks if chunk]


def _synthesize(text):
    key = os.environ.get('FISH_AUDIO_API_KEY', '').strip()
    if not key:
        raise RuntimeError('Falta FISH_AUDIO_API_KEY. Crea una clave nueva y expórtala solo en esta terminal.')
    payload = {
        'text': text,
        'reference_id': os.environ.get('FISH_AUDIO_VOICE_ID', DEFAULT_VOICE),
        'format': 'mp3',
        'language': 'es-CL',
        'chunk_length': 300,
        'latency': 'balanced',
        'prosody': {'speed': _speed(), 'normalize_loudness': True},
    }
    request = Request(API_URL, data=json.dumps(payload).encode('utf8'), headers={
        'Authorization': 'Bearer ' + key,
        'Content-Type': 'application/json',
        'model': 's2.1-pro-free',
    })
    try:
        with urlopen(request, timeout=180) as response:
            return response.read()
    except HTTPError as error:
        detail = error.read().decode('utf8', 'replace')[:400]
        raise RuntimeError(f'Fish Audio respondió {error.code}: {detail}') from error
    except URLError as error:
        raise RuntimeError('No pude conectar con Fish Audio.') from error


def _play(audio):
    player = '/usr/bin/ffplay'
    if not os.path.exists(player):
        raise RuntimeError('Falta ffplay para reproducir el audio.')
    with tempfile.NamedTemporaryFile(prefix='pulseai-voice-', suffix='.mp3', delete=False) as handle:
        path = handle.name
        handle.write(audio)
    try:
        subprocess.run([player, '-nodisp', '-autoexit', '-loglevel', 'error', path], check=False)
    finally:
        try:
            os.unlink(path)
        except OSError:
            pass


class VoiceQueue:
    def __init__(self):
        self._jobs = queue.Queue()
        self.enabled = False
        self.last_error = None
        self._worker = threading.Thread(target=self._run, daemon=True, name='pulseai-voice')
        self._worker.start()

    def enable(self):
        if not os.environ.get('FISH_AUDIO_API_KEY', '').strip():
            raise RuntimeError('Falta FISH_AUDIO_API_KEY. La clave no se guarda en PulseAI.')
        self.enabled = True

    def disable(self):
        self.enabled = False

    def enqueue(self, text):
        if self.enabled and text.strip():
            self._jobs.put(text)

    def status(self):
        state = 'activa' if self.enabled else 'apagada'
        pending = self._jobs.qsize()
        result = f'Voz: {state}. Fragmentos pendientes: {pending}.'
        if self.last_error:
            result += ' Último error: ' + self.last_error
        return result

    def _run(self):
        while True:
            text = self._jobs.get()
            try:
                for chunk in split_text(text):
                    audio = _synthesize(chunk)
                    _play(audio)
                self.last_error = None
            except RuntimeError as error:
                self.last_error = str(error)
            finally:
                self._jobs.task_done()
