"""CPU/RSS and output equivalence of actual export paths on a sparse, multi-sheet workbook."""
import hashlib,json,os,statistics,subprocess,sys,tempfile,time,zipfile
from pathlib import Path
sys.path.insert(0,str(Path(__file__).resolve().parents[1]))
from pm.render import process
def manifest(path):
    result={}
    with zipfile.ZipFile(path) as z:
        for name in z.namelist():
            with z.open(name) as f:result[name]=hashlib.file_digest(f,"sha256").hexdigest()
    return hashlib.sha256(json.dumps(result,sort_keys=True).encode()).hexdigest()
def work(which,root):
    import resource
    src=root/"source.xlsx";out=root/"out.xlsx";meta=json.loads((root/"meta.json").read_text())
    parts=meta["marker_parts"] if which=="indexed" else None
    plan={"mark:project":"name","pos:xl/worksheets/sheet3.xml!C1":"party"};fields={"name":"样本工程","party":"甲方样本"}
    t=time.perf_counter()
    if parts is not None:
        with src.open("rb") as f:assert hashlib.file_digest(f,"sha256").hexdigest()==meta["sha"]
    process(src,"xlsx",plan,fields,None,out,indexed_parts=parts)
    elapsed=(time.perf_counter()-t)*1000;rss=resource.getrusage(resource.RUSAGE_SELF).ru_maxrss
    if sys.platform.startswith("linux"):
        # /proc reports the current executable image rather than a parent pre-exec high-water mark.
        rss=int(next(line.split()[1] for line in Path("/proc/self/status").read_text().splitlines() if line.startswith("VmHWM:")))
    return {"ms":round(elapsed,2),"maxrss_mib":round(rss/(1024*1024 if sys.platform=="darwin" else 1024),2),"manifest":manifest(out)}
def main():
    if len(sys.argv)>1:print(json.dumps(work(sys.argv[1],Path(sys.argv[2]))));return
    from openpyxl import Workbook
    with tempfile.TemporaryDirectory() as tmp:
        root=Path(tmp);wb=Workbook(write_only=True);s=wb.create_sheet("封面");s.append(["{{project}}"])
        for n in range(1,9):
            s=wb.create_sheet("附表"+str(n))
            # One manually bound sheet stays small, the rest simulate reference annexes.
            for row in range(1,(51 if n==2 else 3001)):s.append([f"材料-{n}-{row}",f"注记-{row}",""])
        src=root/"source.xlsx";wb.save(src);meta=process(src,"xlsx")
        with src.open("rb") as f:meta["sha"]=hashlib.file_digest(f,"sha256").hexdigest()
        (root/"meta.json").write_text(json.dumps(meta))
        # Render in fresh child interpreters; fixture creation is excluded.
        batches={m:[] for m in ("full","indexed")}
        for _ in range(3):
            for m in batches:batches[m].append(json.loads(subprocess.check_output([sys.executable,__file__,m,tmp])))
        hashes={x["manifest"] for runs in batches.values() for x in runs};assert len(hashes)==1
        print(json.dumps({"fixture":"9 worksheets; 7 x 3000-row unbound annexes; marker on cover, explicit cell on another sheet","compressed_bytes":src.stat().st_size,"runs":3,"all_output_parts_same_sha256":True,"results":{k:{"median_ms":statistics.median(x["ms"] for x in runs),"maxrss_mib":max(x["maxrss_mib"] for x in runs),"times_ms":[x["ms"] for x in runs]} for k,runs in batches.items()}},indent=2))
if __name__=="__main__":main()
