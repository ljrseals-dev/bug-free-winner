#!/usr/bin/env python3
"""slot.py stage IMAGE SIGNATURE PUBLIC_KEY | boot | healthy | fail | show
Writes a signed image to the inactive slot, then marks it pending."""
import fcntl,hashlib,os,shutil,subprocess,sys,tempfile
HERE=os.path.dirname(os.path.abspath(__file__))
DATA=os.environ.get("AGENTOS_DATA",os.path.expanduser("~/.seals-agentos"))
def mark(cmd):
    p=subprocess.run([os.path.join(HERE,"nsmark"),DATA,cmd],capture_output=True,text=True)
    if p.returncode: raise SystemExit(p.stderr.strip() or "marker error")
    return p.stdout.strip()
def sha(path):
    h=hashlib.sha256()
    with open(path,"rb") as f:
        for block in iter(lambda:f.read(1<<20),b""): h.update(block)
    return h.hexdigest()
def stage(image,signature,key):
    with tempfile.TemporaryDirectory(dir=DATA) as d:
        copy=os.path.join(d,"image")
        shutil.copyfile(image,copy)          # verify the private copy, not a file that can change
        if subprocess.run(["openssl","pkeyutl","-verify","-pubin","-inkey",key,"-rawin","-in",copy,"-sigfile",signature],capture_output=True).returncode:
            raise SystemExit("Signature check failed. Nothing was written.")
        want=sha(copy)
        state=mark("stage")
        slot="B" if "active=A" in state else "A"
        target=os.path.join(DATA,f"slot-{slot}.img")
        with open(copy,"rb+") as f: os.fsync(f.fileno())
        os.replace(copy,target)
        fd=os.open(DATA,os.O_RDONLY); os.fsync(fd); os.close(fd)
        if sha(target)!=want: raise SystemExit("Read-back mismatch. Left in STAGING; boot will discard it.")
    return f"slot {slot} sha256={want}\n"+mark("pending")
def main(a):
    os.makedirs(DATA,exist_ok=True)
    with open(os.path.join(DATA,"slot.lock"),"w") as lock:
        fcntl.flock(lock,fcntl.LOCK_EX)      # NORTHSTAR marker writes are single-writer
        mark("init")
        if len(a)==4 and a[0]=="stage": print(stage(*a[1:]))
        elif len(a)==1 and a[0] in("boot","healthy","fail","show"): print(mark(a[0]))
        else: raise SystemExit(__doc__)
main(sys.argv[1:])
