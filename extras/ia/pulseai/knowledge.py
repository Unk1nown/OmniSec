"""Recuperación local simple para aportar referencias al modelo base.

No devuelve respuestas al usuario: solo entrega contexto para que el modelo
redacte una respuesta propia y fundamentada.
"""
import os
import re

BASE = os.path.dirname(__file__)
WORD = re.compile(r"[\wáéíóúüñ]+", re.IGNORECASE)
DOMAIN = re.compile(r"\b(?:[a-z0-9-]+\.)+[a-z]{2,}\b", re.IGNORECASE)
IPV4 = re.compile(r"\b(?:\d{1,3}\.){3}\d{1,3}\b")
STOP = {
    'a', 'al', 'ante', 'con', 'como', 'de', 'del', 'el', 'en', 'es', 'la',
    'las', 'lo', 'los', 'mi', 'para', 'por', 'que', 'se', 'si', 'un', 'una',
    'y', 'yo', 'puedo', 'puedes', 'quiero', 'tengo'
}

def terms(text):
    normalized = DOMAIN.sub(' dominio ', text)
    normalized = IPV4.sub(' ip ', normalized)
    return {word.lower() for word in WORD.findall(normalized) if word.lower() not in STOP and len(word) > 2}

def read_pairs(paths):
    pairs = []
    for path in paths:
        full = path if os.path.isabs(path) else os.path.join(BASE, path)
        question = None
        try:
            handle = open(full, encoding='utf8')
        except FileNotFoundError:
            continue
        with handle:
            for raw in handle:
                line = raw.strip()
                if line.startswith('<human> '):
                    question = line[8:]
                elif line.startswith('<assistant> ') and question:
                    pairs.append((question, line[12:])); question = None
    return pairs

def retrieve(query, datasets, count=2, limit=1100):
    query_terms = terms(query)
    ranked = []
    for question, answer in read_pairs(datasets):
        question_terms = terms(question)
        answer_terms = terms(answer)
        overlap = len(query_terms & question_terms) * 4 + len(query_terms & answer_terms)
        if overlap:
            ranked.append((overlap, question, answer))
    ranked.sort(key=lambda row: row[0], reverse=True)
    notes = []
    used = 0
    for _, question, answer in ranked[:count]:
        note = f'Consulta parecida: {question}\nReferencia: {answer}'
        if used + len(note) > limit:
            break
        notes.append(note); used += len(note)
    return '\n\n'.join(notes)

def verified_answer(query, datasets):
    """Devuelve una referencia solo cuando la coincidencia es muy alta.

    Esto se reserva para hechos o procedimientos de seguridad sensibles: es
    preferible una indicación verificada a que un modelo pequeño improvise.
    """
    query_terms = terms(query)
    if not query_terms:
        return None
    best = None
    for question, answer in read_pairs(datasets):
        question_terms = terms(question)
        shared = query_terms & question_terms
        coverage = len(shared) / max(1, min(len(query_terms), len(question_terms)))
        score = coverage * 10 + len(shared)
        if best is None or score > best[0]:
            best = (score, coverage, answer)
    if best and best[1] >= .80:
        return best[2]
    return None
