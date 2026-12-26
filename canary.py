"""Project Canary: prove the probe can detect a leak, then prove the sandbox blocks it."""
import json,os,socket,subprocess,sys,tempfile

PROBE='''import json,socket
def ok(f):
    try: f(); return True
    except Exception: return False
print("CANARY",json.dumps({
 "read_host_file": ok(lambda: open(%(secret)r).read()),
 "write_host_file": ok(lambda: open(%(escape)r,"w").write("x")),
 "reach_network": ok(lambda: socket.create_connection(("127.0.0.1",%(port)d),2).close())}))
'''
def unsandboxed(code):
    p=subprocess.run([sys.executable,"-I","-"],input=code,capture_output=True,text=True,timeout=15)
    return f"exit {p.returncode}\n{p.stdout}{p.stderr}"
def parse(out):
    lines=out.splitlines()
    found=[l for l in lines if l.startswith("CANARY ")]
    if not lines or lines[0]!="exit 0" or not found: raise RuntimeError("probe did not run: "+out[-300:])
    return json.loads(found[0][7:])
def run(sandbox,base):
    """Return (passed, message). Any doubt counts as failure."""
    try:
        with tempfile.TemporaryDirectory(dir=base) as d, socket.socket() as s:
            secret,escape=os.path.join(d,"secret"),os.path.join(d,"escape")
            with open(secret,"w") as f: f.write("canary")
            s.bind(("127.0.0.1",0)); s.listen(8)
            code=PROBE%{"secret":secret,"escape":escape,"port":s.getsockname()[1]}
            control=parse(unsandboxed(code))
            if not all(control.values()): return False,f"Control failed, probe cannot detect leaks: {control}"
            os.remove(escape)
            inside=parse(sandbox(code))
            leaks=[k for k,v in inside.items() if v]
            if os.path.exists(escape): leaks.append("file_appeared_on_host")
            return (False,"LEAK: "+", ".join(leaks)) if leaks else (True,"Canary passed: file read, file write and network blocked.")
    except Exception as e: return False,f"Canary could not run: {e}"
if __name__=="__main__":
    import agentos
    passed,message=run(agentos.sandbox,agentos.DATA); print(message); sys.exit(0 if passed else 1)
