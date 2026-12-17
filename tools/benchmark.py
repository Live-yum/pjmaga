"""Reproducible local microbenchmark. Never needs real customer material."""
import hashlib,json,os,statistics,subprocess,sys,tempfile,time,tracemalloc,urllib.request
from pathlib import Path
sys.path.insert(0,str(Path(__file__).resolve().parents[1]))
from pm.server import MIB,stream
def worker(mode,root):
    a=Path(root)/"input";b=Path(root)/"output";h=hashlib.sha256()
    tracemalloc.start();t=time.perf_counter()
    with a.open("rb") as src,b.open("wb") as dest:
        if mode=="buffer":
            whole=src.read();h.update(whole);dest.write(whole)
        else:stream(src,dest,a.stat().st_size,h)
    elapsed=(time.perf_counter()-t)*1000;_,peak=tracemalloc.get_traced_memory();tracemalloc.stop()
    return {"ms":round(elapsed,2),"python_peak_mib":round(peak/MIB,3),"sha256":h.hexdigest()}
def main():
    if len(sys.argv)>1:
        print(json.dumps(worker(sys.argv[1],sys.argv[2])));return
    with tempfile.TemporaryDirectory() as tmp:
        a=Path(tmp)/"input"
        with a.open("wb") as fh:
            for _ in range(32):fh.write(b"p"*MIB)
        r={}
        for mode in ("buffer","stream"):
            runs=[json.loads(subprocess.check_output([sys.executable,__file__,mode,tmp])) for _ in range(3)]
            r[mode]={"p50_ms":statistics.median(s["ms"] for s in runs),"peak_python_mib":max(s["python_peak_mib"] for s in runs),"sha256":runs[0]["sha256"]}
        assert r["buffer"]["sha256"]==r["stream"]["sha256"] and r["stream"]["peak_python_mib"]<1 and r["buffer"]["peak_python_mib"]>31
        print(json.dumps({"fixture_mib":32,"runs":3,"note":"peak Python allocations for data transfer, not process RSS; times depend on filesystem cache. Full-buffer is an explicit reference implementation, not an old product.","results":r},indent=2))
if __name__=="__main__":main()
