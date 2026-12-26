import json,os,tempfile,threading,urllib.request,urllib.error
from http.server import BaseHTTPRequestHandler,ThreadingHTTPServer
class Fake(BaseHTTPRequestHandler):
    def log_message(self,*a): pass
    def do_POST(self):
        self.rfile.read(int(self.headers["Content-Length"]));self.send_response(200);self.end_headers()
        self.wfile.write(json.dumps({"choices":[{"message":{"content":"```python\nprint(6*7)\n```"}}]}).encode())
f=ThreadingHTTPServer(("127.0.0.1",0),Fake);threading.Thread(target=f.serve_forever,daemon=True).start()
os.environ.update(AGENTOS_DATA=tempfile.mkdtemp(),MODEL_URL=f"http://127.0.0.1:{f.server_port}",PORT="8799")
import agentos as A
s=ThreadingHTTPServer(("127.0.0.1",8799),A.H);threading.Thread(target=s.serve_forever,daemon=True).start()
def post(p,d,h={"X-AgentOS":"1"}):
    return json.load(urllib.request.urlopen(urllib.request.Request("http://127.0.0.1:8799/"+p,json.dumps(d).encode(),h)))
try: post("generate",{},{}); raise SystemExit("FAIL: no header accepted")
except urllib.error.HTTPError as e: assert e.code==403
r=post("generate",{"goal":"multiply","risk":"security","budget":9000}); assert r["task"]["state"]=="pending" and r["task"]["gear"]=="max"
assert post("approve",{"sha":"wrong"})["error"]
r=post("approve",{"sha":r["task"]["sha"]}); print("run:",r["error"] or r["task"]["note"]); assert r["ok"]
open(A.LEDGER,"a").write('{"prev":"x","hash":"y"}\n'); assert not A.verify()
print("tests passed")
# bundle path, with the sandbox stubbed
A.sandbox=lambda c:"exit 0\n42\n"; A.sandbox_command=lambda:["stub"]; A.canary.run=lambda s,b:(True,"stub")
open(A.LEDGER,"w").close()
r=post("generate",{"goal":"multiply","risk":"reasoning","budget":4096}); r=post("approve",{"sha":r["task"]["sha"]})
assert not r["error"] and len(os.listdir(os.path.join(A.DATA,"reproduce")))==1
print("bundle test passed")
