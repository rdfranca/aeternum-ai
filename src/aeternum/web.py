"""Interface de demonstração local; não é servidor de produção."""
import argparse
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
import json
from pathlib import Path
import sys
import threading

from .__main__ import load_records
from .experimental import add_options, make_app
from .rag import ExtractiveDemo, OllamaLocal, answer
from .vector_search import build_index, corpus_profile, get_embedder

STATIC=Path(__file__).with_name("static")
ASSETS={"/":("index.html","text/html; charset=utf-8"),
        "/styles.css":("styles.css","text/css; charset=utf-8"),
        "/app.js":("app.js","text/javascript; charset=utf-8")}

class DemoApp:
    def __init__(self,records,embedder,generator,prompt,*,allow_pilot=False):
        self.records=records
        self.embedder=embedder
        self.generator=generator
        self.prompt=prompt
        self.profile=corpus_profile(records,allow_pilot)
        self.allow_pilot=allow_pilot
        self.index=build_index(records,embedder,allow_pilot=allow_pilot)
        self.lock=threading.Lock()

    def config(self):
        return {"synthetic_only":self.profile=="synthetic","corpus_profile":self.profile,"generation_mode":self.generator.name,
                "embedding_provider":self.embedder.name}

    def ask(self,question):
        if not isinstance(question,str) or not question.strip() or len(question)>4000:
            raise ValueError("Digite uma pergunta de até 4.000 caracteres.")
        with self.lock:
            return answer(self.index,self.records,question,self.embedder,self.generator,self.prompt,allow_pilot=self.allow_pilot)

def handler_factory(app):
    class Handler(BaseHTTPRequestHandler):
        def log_message(self,fmt,*args):
            # Não registrar conversas nem parâmetros de consulta.
            return

        def _allowed(self):
            port=self.server.server_address[1]
            allowed={f"127.0.0.1:{port}",f"localhost:{port}"}
            host=self.headers.get("Host","").lower()
            origin=self.headers.get("Origin")
            return host in allowed and (origin is None or origin in {f"http://{h}" for h in allowed})

        def _reply(self,status,content_type,body):
            self.send_response(status)
            self.send_header("Content-Type",content_type)
            self.send_header("Content-Length",str(len(body)))
            self.send_header("Cache-Control","no-store")
            self.send_header("X-Content-Type-Options","nosniff")
            self.send_header("Referrer-Policy","no-referrer")
            self.send_header("Content-Security-Policy","default-src 'none'; script-src 'self'; style-src 'self'; connect-src 'self'; form-action 'self'; frame-ancestors 'none'; base-uri 'none'")
            self.end_headers()
            self.wfile.write(body)

        def _json(self,status,data):
            self._reply(status,"application/json; charset=utf-8",
                        json.dumps(data,ensure_ascii=False).encode("utf-8"))

        def do_GET(self):
            if not self._allowed():
                self._json(403,{"error":"Acesso apenas pela interface local."})
                return
            if self.path=="/api/config":
                self._json(200,app.config())
            elif self.path in ASSETS:
                name,mime=ASSETS[self.path]
                self._reply(200,mime,(STATIC/name).read_bytes())
            else:
                self._json(404,{"error":"Página não encontrada."})

        def do_POST(self):
            if not self._allowed():
                self._json(403,{"error":"Acesso apenas pela interface local."})
                return
            if self.path!="/api/ask":
                self._json(404,{"error":"Endpoint não encontrado."})
                return
            try:
                size=int(self.headers.get("Content-Length","0"))
                if not 1<=size<=20000:
                    raise ValueError("Tamanho de mensagem inválido.")
                if self.headers.get_content_type()!="application/json":
                    raise ValueError("Formato inválido.")
                raw=json.loads(self.rfile.read(size))
                history=getattr(app,"accepts_history",False)
                if not isinstance(raw,dict) or not {"question"}<=set(raw)<=({"question","history"} if history else {"question"}):
                    raise ValueError("Formato de pergunta inválido.")
                result=app.ask(raw["question"],raw.get("history",[])) if history else app.ask(raw["question"])
                self._json(200,result)
            except (ValueError,TypeError,UnicodeError):
                self._json(400,{"error":"Pergunta ou formato inválido."})
            except (OSError,RuntimeError):
                self._json(503,{"error":"Gerador indisponível. Verifique o serviço local."})

    return Handler

def demo_app(args):
    path=args.corpus or Path("data/pilot_kardec.jsonl" if args.pilot else "data/synthetic.jsonl")
    return DemoApp(load_records(path),get_embedder(args),
                   OllamaLocal(args.ollama_model) if args.ollama_model else ExtractiveDemo(),
                   args.prompt.read_text(encoding="utf-8"),allow_pilot=args.pilot)

def main():
    parser=argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--corpus",type=Path)
    parser.add_argument("--pilot",action="store_true",help="ativa piloto fixo de 3 questões; não produção")
    parser.add_argument("--experimental",type=Path,metavar="ACERVO",help="RAG experimental com acervo privado, sem aprovação humana; não produção")
    add_options(parser)
    parser.add_argument("--prompt",type=Path,default=Path("prompts/system.md"))
    parser.add_argument("--model-dir",type=Path)
    parser.add_argument("--model-revision")
    parser.add_argument("--ollama-model")
    parser.add_argument("--port",type=int,default=8000)
    args=parser.parse_args()
    if not 1024<=args.port<=65535:
        parser.error("porta deve estar entre 1024 e 65535")
    if args.experimental and (args.pilot or args.corpus):
        parser.error("--experimental não pode ser combinado com --pilot ou --corpus")
    try:
        if args.experimental:
            app=make_app(args)
        else:
            app=demo_app(args)
        with ThreadingHTTPServer(("127.0.0.1",args.port),handler_factory(app)) as server:
            print(f"Aeternum ({app.profile}): http://127.0.0.1:{args.port}",flush=True)
            server.serve_forever()
    except KeyboardInterrupt:
        return 0
    except (OSError,ValueError,RuntimeError) as exc:
        print(f"Erro: {exc}",file=sys.stderr)
        return 1
    return 0

if __name__=="__main__":
    raise SystemExit(main())
