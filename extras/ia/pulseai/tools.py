"""Herramientas locales y de bajo impacto para PulseAI Cybersecurity.

No ejecutan ataques, explotación ni escaneos activos contra terceros.
"""
import ipaddress
import socket
from urllib.parse import urlparse
from urllib.request import Request, build_opener, HTTPRedirectHandler

def _domain(value):
    value=value.strip().lower()
    if not value or any(char not in 'abcdefghijklmnopqrstuvwxyz0123456789.-' for char in value):
        raise ValueError('El dominio contiene caracteres no permitidos.')
    return value

def dns_lookup(domain):
    domain=_domain(domain)
    addresses=sorted({row[4][0] for row in socket.getaddrinfo(domain,None,type=socket.SOCK_STREAM)})
    return 'DNS de '+domain+':\n'+'\n'.join('• '+address for address in addresses)

class NoRedirect(HTTPRedirectHandler):
    def redirect_request(self,*args,**kwargs): return None

def http_headers(url):
    if not url.startswith(('http://','https://')): url='https://'+url
    parsed=urlparse(url)
    if parsed.scheme not in {'http','https'} or not parsed.hostname: raise ValueError('Usa una URL HTTP o HTTPS válida.')
    request=Request(url,method='HEAD',headers={'User-Agent':'PulseAI-Cybersecurity/2.1'})
    try:
        response=build_opener(NoRedirect).open(request,timeout=8)
        status=f'{response.status} {response.reason}'; headers=response.headers
    except Exception as error:
        if hasattr(error,'code'): status=f'{error.code} {getattr(error,"reason","")}'.strip(); headers=getattr(error,'headers',{})
        else: raise RuntimeError(f'No pude consultar la URL: {error}')
    selected=['server','content-type','strict-transport-security','content-security-policy','x-frame-options','referrer-policy']
    rows=[f'HTTP {status}']+[f'{key}: {headers[key]}' for key in selected if key in headers]
    return '\n'.join(rows)

def local_scan(target='localhost'):
    """Comprueba unos pocos puertos solo en la propia máquina."""
    local={'localhost','127.0.0.1','::1'}
    if target not in local:
        return 'El escaneo activo está limitado a localhost. Para activos externos necesitas autorización y una herramienta aprobada.'
    found=[]
    for port in (22,80,443,3000,4173,4174,8000,8080):
        connection=socket.socket(socket.AF_INET,socket.SOCK_STREAM); connection.settimeout(.25)
        try:
            if connection.connect_ex(('127.0.0.1',port))==0: found.append(str(port))
        finally: connection.close()
    return 'Puertos locales abiertos: '+(', '.join(found) if found else 'ninguno en la lista limitada')

def passive_inspect(target):
    """Revisión pasiva de un dominio: DNS y cabeceras HTTP, sin sondeo de puertos."""
    raw=target.strip()
    parsed=urlparse(raw if '://' in raw else 'https://'+raw)
    domain=_domain(parsed.hostname or '')
    dns=dns_lookup(domain)
    try:
        headers=http_headers(raw)
    except RuntimeError as error:
        headers='HTTP no disponible: '+str(error)
    return f'Revisión pasiva de {domain} (sin escaneo activo):\n\n{dns}\n\n{headers}'

def tool_help():
    return ('Herramientas disponibles:\n'
            '• /dns dominio — consulta DNS\n'
            '• /headers dominio-o-url — revisa cabeceras HTTP\n'
            '• /inspect dominio-o-url — DNS y cabeceras, sin escaneo activo\n'
            '• /scan-local — comprueba puertos comunes solo en localhost\n'
            '• /system, /files [carpeta], /read archivo — inspección local de solo lectura\n'
            '• /sandbox py código — ejecuta Python en un entorno aislado sin red\n'
            '• /search-status — muestra si SearXNG está configurado\n'
            '• /web pregunta — busca contexto web')
