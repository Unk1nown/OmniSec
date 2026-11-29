"""Consulta web mínima, sin API ni servicio externo de IA."""
from urllib.parse import quote
from urllib.request import Request, urlopen
import json

def search(query, limit=3):
    url = 'https://api.duckduckgo.com/?q=' + quote(query) + '&format=json&no_html=1'
    req = Request(url, headers={'User-Agent': 'PulseAI/0.1'})
    try:
        data = json.loads(urlopen(req, timeout=8).read().decode('utf8', 'ignore'))
    except Exception as exc:
        return '[Internet no disponible: %s]' % exc
    rows = []
    if data.get('AbstractText'):
        rows.append('%s — %s' % (data.get('Heading', query), data['AbstractText']))
    for item in data.get('RelatedTopics', []):
        if isinstance(item, dict) and item.get('Text'):
            rows.append('%s — %s' % (item['Text'], item.get('FirstURL', '')))
        if len(rows) >= limit: break
    return '\n'.join('%d. %s' % (i + 1, row) for i, row in enumerate(rows)) or '[No se encontraron resultados web]'
