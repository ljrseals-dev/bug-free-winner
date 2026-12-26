#!/usr/bin/env python3
"""Seals Agent Desktop: local model -> gate -> human approval -> bubblewrap sandbox -> SHA-256 ledger."""
import canary,hashlib,json,os,platform,re,resource,shutil,subprocess,sys,threading,time,urllib.request
from http.server import BaseHTTPRequestHandler,ThreadingHTTPServer
HERE=os.path.dirname(os.path.abspath(__file__))
DATA=os.environ.get("AGENTOS_DATA",os.path.expanduser("~/.seals-agentos"))
MODEL=os.environ.get("MODEL_URL","http://127.0.0.1:8080/v1/chat/completions")
PORT=int(os.environ.get("PORT","8765"))
LOCK=threading.Lock(); TASK={}
os.makedirs(DATA,exist_ok=True)
LEDGER=os.path.join(DATA,"ledger.jsonl"); FACTS=os.path.join(DATA,"facts.json")

def digest(r): return hashlib.sha256(json.dumps({k:v for k,v in r.items() if k!="hash"},sort_keys=True).encode()).hexdigest()
def records():
    if not os.path.exists(LEDGER): return []
    with open(LEDGER) as f: return [json.loads(l) for l in f]
def verify():
    prev="0"*64
    try:
        for r in records():
            if r["prev"]!=prev or digest(r)!=r["hash"]: return False
            prev=r["hash"]
    except (ValueError,KeyError): return False
    return True
def log(event,detail):
    if not verify(): raise RuntimeError("Ledger chain is broken. Halted.")
    rs=records(); r={"prev":rs[-1]["hash"] if rs else "0"*64,"time":time.time(),"event":event,"detail":detail}
    r["hash"]=digest(r)
    with open(LEDGER,"a") as f: f.write(json.dumps(r)+"\n"); f.flush(); os.fsync(f.fileno())
def facts():
    if not os.path.exists(FACTS): return []
    with open(FACTS) as f: return json.load(f)

def northstar():
    """Read-only status from the real NORTHSTAR CLI."""
    exe=os.path.join(HERE,"northstar","build","northstar")
    if not os.path.exists(exe): return "NORTHSTAR is not built. Run ./install.sh"
    a,b=(os.path.join(DATA,n) for n in("marker-a","marker-b"))
    p=subprocess.run([exe,"status",a,b],capture_output=True,text=True,timeout=5)
    return (p.stdout+p.stderr).strip()

def route(risk,budget):
    gear="high"
    if risk in("security","policy","cross_repo_refactor"): gear="max"
    elif budget<4000: gear="low"
    return gear,min({"low":1024,"high":4096,"max":8192}[gear],budget)
def generate(goal,risk,budget):
    gear,tokens=route(risk,budget)
    known="\n".join(f["text"] for f in facts() if f["status"]=="APPROVED")
    body={"messages":[{"role":"system","content":"Reply with one Python 3 program in a code block. Standard library only.\nApproved facts:\n"+known},
          {"role":"user","content":goal}],"max_tokens":tokens,"temperature":0.2}
    req=urllib.request.Request(MODEL,json.dumps(body).encode(),{"Content-Type":"application/json"})
    with urllib.request.urlopen(req,timeout=600) as r: text=json.load(r)["choices"][0]["message"]["content"]
    m=re.search(r"```(?:python)?\s*\n(.*?)```",text,re.S)
    code=(m.group(1) if m else text).strip()
    try: compile(code,"<candidate>","exec"); state="pending"; note="Syntax OK. Read the code before approving."
    except (SyntaxError,ValueError) as e: state="rejected"; note=f"Gate rejected: {e}"
    TASK.clear(); TASK.update(goal=goal,gear=gear,code=code,state=state,note=note,sha=hashlib.sha256(code.encode()).hexdigest())
    log("gate",f"{state} gear={gear} code={TASK['sha']}")

def limits():
    resource.setrlimit(resource.RLIMIT_CPU,(10,10))
    resource.setrlimit(resource.RLIMIT_AS,(1<<30,1<<30))
    resource.setrlimit(resource.RLIMIT_FSIZE,(1<<22,1<<22))
def sandbox_command():
    bw=shutil.which("bwrap")
    if not bw: raise RuntimeError("bubblewrap is not installed.")
    cmd=[bw,"--unshare-all","--die-with-parent","--new-session","--clearenv","--ro-bind","/usr","/usr"]
    for d in("/bin","/lib","/lib64"):
        if os.path.islink(d): cmd+=["--symlink",os.readlink(d),d]
        elif os.path.isdir(d): cmd+=["--ro-bind",d,d]
    cmd+=["--proc","/proc","--dev","/dev","--tmpfs","/tmp","--chdir","/tmp","/usr/bin/python3","-I","-"]
    return cmd
def sandbox(code):
    cmd=sandbox_command()
    p=subprocess.run(cmd,input=code,capture_output=True,text=True,timeout=15,preexec_fn=limits)
    return f"exit {p.returncode}\n{p.stdout[-4000:]}{p.stderr[-4000:]}"

def bundle(canary_message):
    """Save what is needed to repeat one approved run."""
    d=os.path.join(DATA,"reproduce",f"{int(time.time())}-{TASK['sha'][:12]}")
    os.makedirs(d)
    with open(os.path.join(d,"code.py"),"w",newline="") as f: f.write(TASK["code"])
    out=sandbox(TASK["code"])
    with open(os.path.join(d,"output.txt"),"w") as f: f.write(out)
    m={"goal":TASK["goal"],"gear":TASK["gear"],"model_url":MODEL,"code_sha256":TASK["sha"],
       "output_sha256":hashlib.sha256(out.encode()).hexdigest(),"command":sandbox_command(),
       "limits":{"cpu_s":10,"memory_bytes":1<<30,"file_bytes":1<<22,"wall_s":15},
       "python":platform.python_version(),"kernel":platform.release(),"canary":canary_message}
    text=json.dumps(m,indent=2,sort_keys=True)
    with open(os.path.join(d,"manifest.json"),"w") as f: f.write(text)
    log("bundle",f"{os.path.basename(d)} manifest={hashlib.sha256(text.encode()).hexdigest()}")
    return out

def act(a,d):
    if a=="generate": generate(str(d["goal"]),str(d["risk"]),max(1,int(d["budget"])))
    elif a in("approve","reject"):
        if TASK.get("state")!="pending" or d.get("sha")!=TASK["sha"]: raise RuntimeError("That code is no longer waiting.")
        log("approval",f"{a} code={TASK['sha']}")
        TASK["state"]="rejected"
        if a=="approve":
            passed,message=canary.run(sandbox,DATA); log("canary",message)
            if not passed: TASK["state"]="pending"; raise RuntimeError(message+" Nothing was run.")
            TASK["state"]="approved"; TASK["note"]=bundle(message); log("run",TASK["note"].split("\n")[0])
    elif a in("fact","promote"):
        fs=facts()
        if a=="fact": fs.append({"text":str(d["text"])[:500],"status":"CANDIDATE"})
        else: fs[int(d["i"])]["status"]="APPROVED"
        with open(FACTS,"w") as f: json.dump(fs,f)
        log("memory",a)

class H(BaseHTTPRequestHandler):
    def log_message(self,*a): pass
    def send(self,code,body,kind="application/json"):
        self.send_response(code); self.send_header("Content-Type",kind); self.end_headers(); self.wfile.write(body)
    def local(self): return self.headers.get("Host") in(f"127.0.0.1:{PORT}",f"localhost:{PORT}")
    def state(self,error=""):
        return json.dumps({"task":TASK,"facts":facts(),"ledger":records()[-20:] if verify() else [],"ok":verify(),"sandbox":bool(shutil.which("bwrap")),"error":error,"northstar":northstar()}).encode()
    def do_GET(self):
        if not self.local(): return self.send(403,b"{}")
        if self.path=="/state": return self.send(200,self.state())
        with open(os.path.join(HERE,"index.html"),"rb") as f: self.send(200,f.read(),"text/html; charset=utf-8")
    def do_POST(self):
        # custom header + Host check: other websites cannot drive this server
        if not self.local() or self.headers.get("X-AgentOS")!="1": return self.send(403,b"{}")
        err=""
        with LOCK:
            try:
                d=json.loads(self.rfile.read(min(int(self.headers["Content-Length"]),65536)))
                act(self.path[1:],d)
            except Exception as e: err=str(e)
        self.send(200,self.state(err))

if __name__=="__main__":
    if not verify(): sys.exit("Ledger chain is broken; refusing to start.")
    ThreadingHTTPServer(("127.0.0.1",PORT),H).serve_forever()
