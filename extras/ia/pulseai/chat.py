"""Interfaz principal de terminal para los perfiles de PulseAI."""
import argparse
import os
import re
import socket
import sys

# Si se ejecuta ``python chat.py`` desde esta carpeta, evita el Python global
# (que puede contener paquetes CUDA incompletos) y usa el entorno del proyecto.
PROJECT_PYTHON = os.path.abspath(os.path.join(os.path.dirname(__file__), '..', '.venv', 'bin', 'python'))
if __name__ == '__main__' and os.path.exists(PROJECT_PYTHON) and os.path.abspath(sys.executable) != PROJECT_PYTHON:
    os.execv(PROJECT_PYTHON, [PROJECT_PYTHON, __file__, *sys.argv[1:]])

import torch
from tokenizer import WordTokenizer
from model import PulseTransformer
from engine import generate
from internet import search
from profiles import get_profile, paths, profiles
from tools import dns_lookup, http_headers, passive_inspect, local_scan, tool_help
from qwen_backend import chat as qwen_chat, is_available as qwen_available
from qwen_backend import summarize_research
from research import investigate, search_status
from host_tools import system_status, list_project_files, read_project_file
from sandbox import run_python, help_text as sandbox_help
from workspace_tools import ensure_workspace, status as risk_status, list_files as workspace_files, read_file as workspace_read, write_file as workspace_write, set_root_mode
from voice import VoiceQueue
from project_agent import build_prompt, parse_manifest, write_manifest
from project_runner import test_project, run_project
from agent import run_agent
import library

BASE=os.path.dirname(__file__)
ART=os.path.join(BASE,'..','web','assets')
ROOT_AVAILABLE = hasattr(os, 'geteuid') and os.geteuid() == 0

def paint(text,color='255;90;96'):
    return f'\033[38;2;{color}m{text}\033[0m'

def avatar(opened=False):
    filename='skull-open.txt' if opened else 'skull-closed.txt'
    with open(os.path.join(ART,filename),encoding='utf8') as handle: return handle.read()

def confirm_agent_command(command):
    """Pide permiso antes de que el agente ejecute un comando aislado."""
    print(paint('\nEl agente quiere ejecutar en aislamiento (sin red):\n  '+command, '255;190;190'))
    while True:
        try:
            answer=input(paint('¿Ejecutar? [s]í / [n]o / [t]odo el resto de esta tarea: ','255;235;235')).strip().lower()
        except (EOFError,KeyboardInterrupt):
            print(); return False
        if answer in {'s','si','sí','y','yes'}: return True
        if answer in {'t','todo','a','all'}: return 'all'
        if answer in {'n','no',''}: return False

def load_model(profile_name='cybersecurity-3.1'):
    spec=get_profile(profile_name); location=paths(profile_name)
    if spec.get('backend') == 'ollama':
        if not qwen_available(spec):
            raise FileNotFoundError(f'Falta {spec["model"]} o Ollama no está activo. Ejecuta: ollama serve && ollama pull {spec["model"]}')
        return None,None,spec
    if not os.path.exists(location['model']):
        raise FileNotFoundError(f'El perfil {profile_name} no está entrenado. Ejecuta: python train.py --profile {profile_name}')
    tokenizer=WordTokenizer.load(location['vocab'])
    checkpoint=torch.load(location['model'],map_location='cpu',weights_only=True)
    model=PulseTransformer(checkpoint['vocab_size'],**checkpoint['config'])
    model.load_state_dict(checkpoint['model']); model.eval()
    return model,tokenizer,spec

def reply(model,tokenizer,message,spec,history=None,limit=56,on_token=None,predict=None):
    if spec.get('backend') == 'ollama':
        return qwen_chat(spec,message,history,on_token,predict=predict)
    return generate(model,tokenizer,message,limit,on_token)

def main():
    parser=argparse.ArgumentParser(); parser.add_argument('--profile',default='cybersecurity-3.1',choices=profiles().keys()); args=parser.parse_args()
    profile_name=args.profile
    try: model,tokenizer,spec=load_model(profile_name)
    except (FileNotFoundError,ValueError) as error: print(error); return
    print('\033[2J\033[H',end='')
    print(paint(avatar(),'255;215;215'))
    print(paint(f'                 {spec["label"]}','255;70;80'))
    print(paint(f'       {spec["description"]}','255;190;190'))
    print('\nComandos: /models, /model nombre, /risk, /voice, /tools, /learn tema, /ingest carpeta, /sandbox, /review archivo, /agent tarea, /save archivo, /build proyecto, /test, /fix archivo, /run, /lab, /reset, /web pregunta, salir.\n')
    if ROOT_AVAILABLE:
        print(paint('Modo ROOT disponible: este chat se inició con sudo. Usa /risk root para modificar cualquier archivo.', '255;190;190'))
    history=[]; open_frame=False; risk='low'; voice=VoiceQueue(); last_answer=''; last_test=''
    while True:
        try: message=input(paint('Tú: ','255;235;235')).strip()
        except (EOFError,KeyboardInterrupt): print(); break
        if message.lower() in {'salir','exit','quit'}: break
        if message=='/reset': history=[]; print(paint('Memoria de sesión reiniciada.','255;190;190')); continue
        if message=='/models':
            for name,details in profiles().items(): print(paint(f'• {name}: ','255;90;96')+details['label'])
            continue
        if message=='/status':
            base=spec.get('model','Transformer propio')
            print(paint(f'Perfil: {spec["label"]}\nMotor: {base}\nModo: local','255;190;190')); continue
        if message == '/voice' or message == '/voice status':
            print(paint(voice.status(), '255;190;190')); continue
        if message == '/voice on':
            try:
                voice.enable(); print(paint('Voz activada. Las próximas respuestas se reproducirán en segundo plano.', '255;190;190'))
            except RuntimeError as error: print(paint(str(error), '255;150;150'))
            continue
        if message == '/voice off':
            voice.disable(); print(paint('Voz desactivada. Lo que ya esté sonando terminará.', '255;190;190')); continue
        if message == '/risk' or message == '/risk low':
            risk = 'low'; set_root_mode(False)
            print(paint(risk_status(risk), '255;190;190')); continue
        if message == '/risk medium':
            ensure_workspace(); risk = 'medium'; set_root_mode(False)
            print(paint(risk_status(risk), '255;190;190')); continue
        if message == '/risk root':
            if not ROOT_AVAILABLE:
                print(paint('ROOT solo está disponible al ejecutar el chat con sudo: sudo python chat.py', '255;150;150')); continue
            risk = 'root'; set_root_mode(True)
            print(paint(risk_status(risk), '255;190;190')); continue
        if message == '/risk max':
            print(paint('MAX no existe: PulseAI no recibe acceso total al equipo. Usa /risk medium o, si iniciaste con sudo, /risk root.', '255;150;150')); continue
        if message.startswith('/workfiles'):
            if risk not in ('medium', 'root'): print(paint('Activa primero /risk medium o /risk root (sudo).', '255;150;150')); continue
            try: print(paint(workspace_files(message[10:].strip() or '.'), '255;190;190'))
            except ValueError as error: print(paint(str(error), '255;150;150'))
            continue
        if message.startswith('/workread '):
            if risk not in ('medium', 'root'): print(paint('Activa primero /risk medium o /risk root (sudo).', '255;150;150')); continue
            try: print(paint(workspace_read(message[10:].strip()), '255;190;190'))
            except (ValueError, OSError) as error: print(paint(str(error), '255;150;150'))
            continue
        if message.startswith('/workwrite '):
            if risk not in ('medium', 'root'): print(paint('Activa primero /risk medium o /risk root (sudo).', '255;150;150')); continue
            try:
                payload = message[11:]
                path, text = payload.split('|', 1)
                print(paint(workspace_write(path.strip(), text.lstrip()), '255;190;190'))
            except (ValueError, OSError) as error: print(paint(str(error), '255;150;150'))
            continue
        if message.startswith('/save '):
            if spec.get('role') != 'coder':
                print(paint('Cambia primero a /model coder-2.5 para guardar código.', '255;150;150')); continue
            if risk not in ('medium', 'root'):
                print(paint('Activa primero /risk medium o /risk root (sudo).', '255;150;150')); continue
            blocks=re.findall(r'```(?:[\w+.-]+)?\s*\n(.*?)```', last_answer, flags=re.DOTALL)
            if not blocks:
                print(paint('No hay un bloque de código reciente para guardar.', '255;150;150')); continue
            try:
                print(paint(workspace_write(message[6:].strip(), blocks[0].strip()+'\n'), '255;190;190'))
            except (ValueError, OSError) as error: print(paint(str(error), '255;150;150'))
            continue
        if message.startswith('/build '):
            if spec.get('role') != 'coder':
                print(paint('Cambia primero a /model coder-2.5 para crear proyectos.', '255;150;150')); continue
            if risk not in ('medium', 'root'):
                print(paint('Activa primero /risk medium o /risk root (sudo).', '255;150;150')); continue
            request=message[7:].strip()
            if not request:
                print(paint('Describe el proyecto después de /build.', '255;150;150')); continue
            print(paint('Coder está preparando los archivos del proyecto…', '255;190;190'))
            try:
                answer=reply(model,tokenizer,build_prompt(request),spec,history,on_token=None,predict=2400)
                last_answer=answer
                summary, files=parse_manifest(answer)
                written=write_manifest(files)
                history.extend([('user','Creó proyecto: '+request),('assistant',summary)])
                print(paint(f'{summary}\n\nArchivos creados ({len(written)}):\n'+'\n'.join('• '+path for path in written), '255;190;190'))
            except (ValueError, OSError, RuntimeError) as error:
                print(paint(str(error), '255;150;150'))
            continue
        if message == '/agent' or message.startswith('/agent '):
            request=message[6:].strip()
            if spec.get('role') != 'coder':
                print(paint('Cambia primero a /model coder-2.5 para usar el agente de código.','255;150;150')); continue
            if risk not in ('medium', 'root'):
                print(paint('Activa primero /risk medium (o /risk root con sudo) para dar al agente un espacio de trabajo.','255;150;150')); continue
            if not request:
                print(paint('Uso: /agent crea una calculadora Python con pruebas y ejecútala','255;190;190')); continue
            def animate_agent():
                nonlocal open_frame
                open_frame=not open_frame
                sys.stdout.write('\033[s\033[H'+paint(avatar(open_frame),'255;215;215')+'\n'+paint(f'                 {spec["label"]} · agente trabajando…','255;70;80')+'\033[u')
                sys.stdout.flush()
            try:
                result=run_agent(spec,request,confirm=confirm_agent_command,tick=animate_agent,
                                 log=lambda line: print(paint(line,'255;190;190')))
            except RuntimeError as error:
                print(paint(str(error),'255;150;150')); continue
            color='255;190;190' if result['ok'] else '255;150;150'
            print(paint(f'\nAgente · {result["steps"]} pasos · {result["commands"]} comando(s)\n{result["summary"]}',color))
            if result['files']:
                print(paint('Archivos escritos:\n'+'\n'.join('• '+path for path in result['files']),'255;190;190'))
            history.extend([('user','Tarea del agente: '+request),('assistant',result['summary'])])
            last_answer=result['summary']
            continue
        if message == '/test':
            if spec.get('role') != 'coder' or risk != 'medium':
                print(paint('Usa /model coder-2.5 y /risk medium para comprobar un proyecto.', '255;150;150')); continue
            ok, last_test=test_project()
            color='255;190;190' if ok else '255;150;150'
            print(paint(last_test, color)); continue
        if message.startswith('/run '):
            if spec.get('role') != 'coder' or risk != 'medium':
                print(paint('Usa /model coder-2.5 y /risk medium para ejecutar en aislamiento.', '255;150;150')); continue
            parts=message[5:].split(maxsplit=1)
            try:
                ok, output=run_project(parts[0] if parts else '', parts[1] if len(parts) > 1 else '')
                print(paint(output, '255;190;190' if ok else '255;150;150'))
            except (ValueError, RuntimeError) as error: print(paint(str(error), '255;150;150'))
            continue
        if message.startswith('/fix '):
            if spec.get('role') != 'coder' or risk not in ('medium', 'root'):
                print(paint('Usa /model coder-2.5 y /risk medium (o /risk root con sudo) para corregir un archivo.', '255;150;150')); continue
            path=message[5:].strip()
            try:
                source=workspace_read(path)
                fix_prompt=(f'Repara solo el archivo {path}. Devuelve un bloque de código completo, sin explicación, '
                            f'para reemplazarlo. Errores de compilación recientes:\n{last_test or "No hay salida de /test todavía."}\n\n{source}')
                answer=reply(model,tokenizer,fix_prompt,spec,history,on_token=None)
                blocks=re.findall(r'```(?:[\w+.-]+)?\s*\n(.*?)```', answer, flags=re.DOTALL)
                if not blocks: raise ValueError('Coder no devolvió un bloque de código para aplicar.')
                print(paint(workspace_write(path, blocks[0].strip()+'\n'), '255;190;190'))
                last_answer=answer
            except (ValueError, OSError, RuntimeError) as error: print(paint(str(error), '255;150;150'))
            continue
        if message=='/lab':
            print(paint('Modo laboratorio: puedes usar /scan-local, /dns, /headers, /inspect, /system, /files y /read. Las pruebas activas externas no se habilitan desde PulseAI.','255;190;190')); continue
        if message=='/search-status':
            print(paint(search_status(),'255;190;190')); continue
        if message=='/sandbox':
            print(paint(sandbox_help(),'255;190;190')); continue
        if message.startswith('/sandbox py '):
            try: print(paint(run_python(message[12:]),'255;190;190'))
            except (ValueError,RuntimeError) as error: print(paint(str(error),'255;150;150'))
            continue
        if message=='/tools':
            print(paint(tool_help(),'255;190;190')); continue
        if message.startswith('/dns '):
            try: print(paint(dns_lookup(message[5:]),'255;190;190'))
            except (ValueError,RuntimeError,socket.gaierror) as error: print(paint(str(error),'255;150;150'))
            continue
        if message.startswith('/headers '):
            try: print(paint(http_headers(message[9:]),'255;190;190'))
            except (ValueError,RuntimeError) as error: print(paint(str(error),'255;150;150'))
            continue
        if message.startswith('/inspect '):
            try: print(paint(passive_inspect(message[9:]),'255;190;190'))
            except (ValueError,RuntimeError,socket.gaierror) as error: print(paint(str(error),'255;150;150'))
            continue
        if message.startswith('/learn '):
            topic=message[7:].strip(); print(paint('Investigando fuentes públicas y foros…','255;190;190'))
            try:
                report=investigate(topic)
                def animate_research():
                    nonlocal open_frame
                    open_frame=not open_frame
                    sys.stdout.write('\033[s\033[H'+paint(avatar(open_frame),'255;215;215')+'\n'+paint(f'                 {spec["label"]} · investigando…','255;70;80')+'\033[u')
                    sys.stdout.flush()
                if spec.get('backend') == 'ollama':
                    summary=summarize_research(spec,report['topic'],report['sources'],animate_research)
                else:
                    summary='Investigación guardada. Cambia a Cybersecurity 3.1 Plus para obtener un resumen local.'
                links='\n'.join(f'• {source["title"]} — {source["url"]}' for source in report['sources'][:6])
                print('\n'+paint('PulseAI: ','255;90;96')+summary+'\n'+paint('Fuentes guardadas:\n','255;190;190')+links)
                history.extend([('user','Investigó: '+topic),('assistant',summary)])
            except (ValueError,RuntimeError,OSError) as error:
                print(paint(str(error),'255;150;150'))
            continue
        if message == '/ingest' or message.startswith('/ingest '):
            folder=message[7:].strip()
            if not folder:
                print(paint(library.status(),'255;190;190')); continue
            print(paint(f'Leyendo texto de {folder} (solo lectura)…','255;190;190'))
            try:
                report=library.ingest(folder)
                print(paint(library.describe(report),'255;190;190'))
            except (ValueError,OSError) as error:
                print(paint(str(error),'255;150;150'))
            continue
        if message=='/scan-local':
            print(paint(local_scan(),'255;190;190')); continue
        if message=='/system':
            print(paint(system_status(),'255;190;190')); continue
        if message.startswith('/files'):
            try: print(paint(list_project_files(message[6:].strip() or '.'),'255;190;190'))
            except ValueError as error: print(paint(str(error),'255;150;150'))
            continue
        if message.startswith('/read '):
            try: print(paint(read_project_file(message[6:].strip()),'255;190;190'))
            except (ValueError,OSError) as error: print(paint(str(error),'255;150;150'))
            continue
        if message.startswith('/review '):
            if spec.get('role') != 'coder':
                print(paint('Cambia primero a /model coder-2.5 para revisar código.','255;150;150')); continue
            try:
                path=message[8:].strip()
                content=read_project_file(path)
                max_review_chars=4800
                if len(content) > max_review_chars:
                    content=(content[:3600] + '\n\n[... parte central omitida por límite de memoria ...]\n\n' + content[-1100:])
                    scope='Revisa este fragmento representativo del archivo; hay contenido central omitido.'
                else:
                    scope='Revisa este archivo completo.'
                review_prompt=(f'{scope} Identifica errores, riesgos, mejoras de claridad y pruebas recomendadas. '
                               'No afirmes haberlo modificado.\n\n' + content)
                def animate_review():
                    nonlocal open_frame
                    open_frame=not open_frame
                    sys.stdout.write('\033[s\033[H'+paint(avatar(open_frame),'255;215;215')+'\n'+paint(f'                 {spec["label"]} · revisando…','255;70;80')+'\033[u')
                    sys.stdout.flush()
                answer=reply(model,tokenizer,review_prompt,spec,history,on_token=animate_review)
                last_answer=answer
                history.extend([('user','Revisión de '+path),('assistant',answer)])
                print('\n'+paint(f'{spec["label"]}: ','255;90;96')+answer)
            except (ValueError,OSError,RuntimeError) as error: print(paint(str(error),'255;150;150'))
            continue
        if message.startswith('/model '):
            chosen=message[7:].strip()
            try:
                model,tokenizer,spec=load_model(chosen); profile_name=chosen; history=[]
                print(paint(f'Perfil activo: {spec["label"]}','255;190;190'))
            except (FileNotFoundError,ValueError) as error: print(paint(str(error),'255;150;150'))
            continue
        if not message: continue
        if message.startswith('/web '):
            query=message[5:].strip(); web_results=search(query)
            print(paint('\nResultados de Internet:\n','255;190;190')+web_results+'\n')
            message=f'Pregunta: {query}\n\nResultados web para considerar como contexto: {web_results}'
        def animate():
            nonlocal open_frame
            open_frame=not open_frame
            sys.stdout.write('\033[s\033[H'+paint(avatar(open_frame),'255;215;215')+'\n'+paint(f'                 {spec["label"]} · hablando…','255;70;80')+'\033[u')
            sys.stdout.flush()
        try:
            answer=reply(model,tokenizer,message,spec,history,on_token=animate)
        except RuntimeError as error:
            print('\n'+paint(str(error),'255;150;150')); continue
        history.extend([('user',message),('assistant',answer)])
        last_answer=answer
        print('\n'+paint(f'{spec["label"]}: ','255;90;96')+answer)
        voice.enqueue(answer)

if __name__=='__main__': main()
