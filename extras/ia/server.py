import json, os, sys
from http.server import ThreadingHTTPServer, SimpleHTTPRequestHandler
from urllib.parse import urlparse
sys.path.insert(0, os.path.join(os.path.dirname(__file__), 'pulseai'))
from chat import load_model, reply
from internet import search

BASE=os.path.dirname(__file__)
ROOT=os.path.join(BASE, 'web')
os.chdir(os.path.join(BASE, 'pulseai'))
MODEL,TOK,SPEC=load_model('basic-1.5'); print('PulseAI web listo')

class Handler(SimpleHTTPRequestHandler):
    def __init__(self,*args,**kwargs): super().__init__(*args,directory=ROOT,**kwargs)
    def do_POST(self):
        if urlparse(self.path).path != '/api/chat': self.send_error(404); return
        try:
            body=json.loads(self.rfile.read(int(self.headers.get('Content-Length','0'))))
            history=body.get('history',[]); message=body.get('message','').strip()
            if message.startswith('/web '):
                query=message[5:].strip(); message='Resultados web:\n'+search(query)+'\nPregunta: '+query
            history.append('<human> '+message+'\n'); answer=reply(MODEL,TOK,message,SPEC)
            self.send_response(200); self.send_header('Content-Type','application/json'); self.end_headers(); self.wfile.write(json.dumps({'answer':answer,'history':history+['<assistant> '+answer+'\n']},ensure_ascii=False).encode())
        except Exception as exc:
            self.send_error(500,str(exc))
    def log_message(self,*args): pass

if __name__=='__main__': ThreadingHTTPServer(('127.0.0.1',4174),Handler).serve_forever()
