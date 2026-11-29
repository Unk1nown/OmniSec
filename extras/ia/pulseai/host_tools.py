"""Inspección local de solo lectura, limitada al proyecto PulseAI."""
import os
import platform
import shutil

PROJECT = os.path.realpath(os.path.join(os.path.dirname(__file__), '..'))

def _within_project(value):
    target=os.path.realpath(os.path.join(PROJECT,value))
    if os.path.commonpath([PROJECT,target]) != PROJECT:
        raise ValueError('La ruta debe permanecer dentro del proyecto PulseAI.')
    return target

def system_status():
    usage=shutil.disk_usage(PROJECT)
    memory={}
    try:
        for line in open('/proc/meminfo',encoding='utf8'):
            key,value=line.split(':',1); memory[key]=value.strip()
    except OSError: pass
    return ('Sistema local:\n'
            f'• SO: {platform.system()} {platform.release()}\n'
            f'• CPU lógicas: {os.cpu_count()}\n'
            f'• RAM disponible: {memory.get("MemAvailable","no disponible")}\n'
            f'• Disco libre del proyecto: {usage.free // (1024**2)} MiB\n'
            f'• Proyecto: {PROJECT}')

def list_project_files(relative='.'):
    target=_within_project(relative or '.')
    if not os.path.isdir(target):
        raise ValueError('La ruta no es una carpeta del proyecto.')
    rows=[]
    for name in sorted(os.listdir(target))[:120]:
        path=os.path.join(target,name)
        suffix='/' if os.path.isdir(path) else ''
        rows.append('• '+name+suffix)
    return 'Contenido de '+os.path.relpath(target,PROJECT)+':\n'+'\n'.join(rows)

def read_project_file(relative):
    target=_within_project(relative)
    if not os.path.isfile(target):
        raise ValueError('La ruta no es un archivo del proyecto.')
    if os.path.getsize(target)>16_000:
        raise ValueError('El archivo supera el límite de lectura de 16 KB.')
    with open(target,'rb') as handle: data=handle.read()
    if b'\0' in data:
        raise ValueError('El archivo parece binario y no se muestra.')
    return f'Archivo: {os.path.relpath(target,PROJECT)}\n\n'+data.decode('utf8','replace')
