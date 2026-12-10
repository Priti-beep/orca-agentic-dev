import json, os, threading, webbrowser
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from pathlib import Path
from urllib.parse import urlparse
from .research import make_report
from .store import Store

ROOT=Path(__file__).resolve().parent.parent
DATA=Path(os.environ.get("EYE_DATA_DIR",ROOT/"data"))
store=Store(DATA)

class Handler(BaseHTTPRequestHandler):
    def _send(self, code, body, kind="application/json; charset=utf-8"):
        data=body if isinstance(body,bytes) else (json.dumps(body).encode() if kind.startswith("application/json") else body.encode())
        self.send_response(code); self.send_header("Content-Type",kind); self.send_header("Content-Length",str(len(data))); self.end_headers(); self.wfile.write(data)
    def do_GET(self):
        path=urlparse(self.path).path
        if path=="/api/health": return self._send(200,{"name":"EYE","status":"ready","version":"0.2.0","mode":"portable-local"})
        if path=="/api/history": return self._send(200,store.recent())
        if path=="/":
            f=ROOT/"ui"/"index.html"; return self._send(200,f.read_bytes(),"text/html; charset=utf-8")
        if path.startswith("/api/report/"):
            try: report=store.get(int(path.rsplit("/",1)[1]))
            except ValueError: report=None
            return self._send(200 if report else 404,report or {"error":"Not found"})
        return self._send(404,{"error":"Not found"})
    def do_POST(self):
        if self.path!="/api/research": return self._send(404,{"error":"Not found"})
        try:
            size=int(self.headers.get("Content-Length","0"))
            if size>10000: return self._send(413,{"error":"Request too large"})
            payload=json.loads(self.rfile.read(size) or b"{}"); query=str(payload.get("query","")).strip()[:300]
            report=make_report(query); report["history_id"]=store.save(report); return self._send(200,report)
        except PermissionError as e: return self._send(403,{"error":str(e)})
        except ValueError as e: return self._send(400,{"error":str(e)})
        except Exception: return self._send(502,{"error":"Research failed. Check internet connection and retry."})
    def log_message(self,*args): pass

def run(host="127.0.0.1",port=8765,open_browser=True):
    server=ThreadingHTTPServer((host,port),Handler)
    if open_browser: threading.Timer(1.0,lambda:webbrowser.open(f"http://{host}:{port}")).start()
    print(f"EYE running at http://{host}:{port}. Ctrl+C to stop.")
    try: server.serve_forever()
    except KeyboardInterrupt: print("\\nStopping EYE...")
    finally: server.server_close()
