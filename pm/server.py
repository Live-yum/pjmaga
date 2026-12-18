"""Local-only project ledger. No remote requests, CDNs, telemetry, or Office automation."""
import argparse, contextlib, datetime, hashlib, json, os, re, shutil, sqlite3, tempfile, threading, uuid
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from pathlib import Path
from urllib.parse import parse_qs, quote, urlsplit
from .render import BASIC, Invalid, normalize_png, process

MIB=1024**2
CHUNK=128*1024
STATIC=Path(__file__).with_name("static")
FRONTEND=STATIC/"dist"
ASSET_NAME=re.compile(r"[A-Za-z0-9_-]+\.(?:js|css)\Z")
SLOTS=threading.BoundedSemaphore(1)
MAX_ARCHIVE=96*MIB
def now():return datetime.datetime.now(datetime.timezone.utc).isoformat(timespec="seconds")
def uid():return uuid.uuid4().hex
def obj(d):return json.dumps(d,ensure_ascii=False,separators=(",",":"),allow_nan=False)
def txt(v,n):
    if v is None:return ""
    if not isinstance(v,str) or len(v)>n or any(ord(c)<32 and c not in "\n\r\t" for c in v):raise Invalid("内容格式不正确或过长")
    return v.strip()
def data_project(v):
    basics={k:txt(v.get(k,""),2000) for k in BASIC if k!="items"}
    if not basics["name"]:raise Invalid("请填写项目名称")
    amount=basics.get("amount")
    if amount and not re.fullmatch(r"\d{1,13}(?:\.\d{1,2})?",amount):raise Invalid("金额需为非负数，最多两位小数")
    custom=v.get("custom",{}); items=v.get("items",[])
    if not isinstance(custom,dict) or len(custom)>50 or not isinstance(items,list) or len(items)>400:raise Invalid("自定义字段或设备服务行过多")
    extra={}
    for k,val in custom.items():
        k=txt(k,60)
        if not k or k in BASIC or k.startswith("@") or k.startswith(":"):raise Invalid("自定义字段名为空或与系统字段冲突")
        extra[k]=txt(val,2000)
    lines=[]
    for it in items:
        if not isinstance(it,dict):raise Invalid("明细需为字典")
        row={k:txt(it.get(k,""),300) for k in ("kind","name","quantity","unit","note")}
        if row["kind"] not in ("设备","服务") or not row["name"]:raise Invalid("明细需要类别、名称")
        lines.append(row)
    return {**basics,"custom":extra,"items":lines}
def fielddata(v):
    val={k:v[k] for k in BASIC if k!="items"};val.update(v["custom"]);val["items"]="；".join(f"{i['kind']}：{i['name']} {i['quantity']}{i['unit']} {i['note']}".strip() for i in v["items"])
    return val
def stream(src,dst,n,hasher=None):
    while n:
        buf=src.read(min(n,CHUNK))
        if not buf:raise Invalid("上传未完成")
        dst.write(buf);n-=len(buf)
        if hasher:hasher.update(buf)
def safe_name(name):
    name=txt(name,180).replace("\\","/").split("/")[-1]
    if not name or name in (".",".."):raise Invalid("文件名无效")
    return name
class Store:
    def __init__(self,path):
        self.root=Path(path);self.root.mkdir(parents=True,exist_ok=True)
        self.files=self.root/"files";self.files.mkdir(exist_ok=True)
        self.dbfile=self.root/"projects.sqlite3"
        with self.db() as db:
            db.executescript("""
            PRAGMA journal_mode=WAL;
            CREATE TABLE IF NOT EXISTS projects(id TEXT PRIMARY KEY,name TEXT NOT NULL,data TEXT NOT NULL,updated TEXT NOT NULL,version INTEGER NOT NULL DEFAULT 1);
            CREATE TABLE IF NOT EXISTS files(id TEXT PRIMARY KEY,project TEXT NOT NULL REFERENCES projects(id),kind TEXT NOT NULL,name TEXT NOT NULL,category TEXT NOT NULL,bytes INTEGER NOT NULL,sha TEXT NOT NULL,created TEXT NOT NULL,meta TEXT NOT NULL DEFAULT '{}');
            CREATE INDEX IF NOT EXISTS files_project ON files(project,kind,created DESC);
            CREATE INDEX IF NOT EXISTS projects_updated ON projects(updated DESC);
            """)
    @contextlib.contextmanager
    def db(self):
        c=sqlite3.connect(self.dbfile,timeout=5);c.row_factory=sqlite3.Row;c.execute("PRAGMA foreign_keys=ON")
        try:
            with c:yield c
        finally:c.close()
    def get(self,c,table,id):
        if table not in ("files","projects"):raise AssertionError()
        row=c.execute("SELECT * FROM "+table+" WHERE id=?",(id,)).fetchone()
        if row is None:raise FileNotFoundError()
        return dict(row)
    def record(self,c,id,pid,kind,name,category,size,digest,meta):
        c.execute("INSERT INTO files VALUES (?,?,?,?,?,?,?,?,?)",(id,pid,kind,name,category,size,digest,now(),obj(meta)))
    def temp(self): return tempfile.NamedTemporaryFile(dir=self.files,prefix=".pending-",delete=False)
class Handler(BaseHTTPRequestHandler):
    protocol_version="HTTP/1.0"
    server_version="ProjectDesk"
    def log_message(self,fmt,*args): pass # no project data/filenames or signatures in access logs
    def headers_for(self,code,ct,n,*,ui=False,cache="no-store"):
        self.send_response(code);self.send_header("Content-Type",ct);self.send_header("Content-Length",str(n))
        self.send_header("X-Content-Type-Options","nosniff");self.send_header("Cache-Control",cache)
        # Ant Design Vue 4 registers component styles at runtime. Allow inline
        # CSS on the app document only; JavaScript still must be same-origin files.
        style_policy="'self' 'unsafe-inline'" if ui else "'self'"
        self.send_header("Content-Security-Policy",f"default-src 'self'; script-src 'self'; style-src {style_policy}; img-src 'self' blob:; object-src 'none'; frame-ancestors 'none'; base-uri 'none'; form-action 'self'; connect-src 'self'")
        self.send_header("Referrer-Policy","no-referrer")
    def json(self,d,code=200):
        b=obj(d).encode();self.headers_for(code,"application/json; charset=utf-8",len(b));self.end_headers();self.wfile.write(b)
    def fetch_json(self):
        if self.headers.get("Content-Type","").split(";")[0]!="application/json":raise Invalid("需要 JSON")
        size=self.length(2*MIB);raw=self.rfile.read(size)
        d=json.loads(raw)
        if not isinstance(d,dict):raise Invalid("请求须为对象")
        return d
    def length(self,limit):
        h=self.headers.get("Content-Length","")
        if not h.isascii() or not h.isdigit() or self.headers.get("Transfer-Encoding"):raise Invalid("需要已知文件长度")
        n=int(h)
        if n>limit:raise Invalid("超过本次上传或请求大小上限")
        return n
    def do_GET(self):self.route("GET")
    def do_POST(self):self.route("POST")
    def route(self,method):
        try:
            host=self.headers.get("Host",""); origin=self.headers.get("Origin"); url=urlsplit(self.path)
            if host.lower().split(":")[0] not in ("localhost","127.0.0.1") and not re.fullmatch(r"\[::1\](?::\d+)?",host,re.I):return self.json({"error":"仅限本机 Host"},403)
            if url.scheme or url.netloc or (origin and origin not in ("http://"+host,"https://"+host)):return self.json({"error":"请求来源不匹配"},403)
            if method=="POST" and self.headers.get("X-PJ-Local")!="1":return self.json({"error":"需要本地应用请求头"},403)
            p=url.path;q=parse_qs(url.query,keep_blank_values=True);arg=lambda k,d="":q.get(k,[d])[0];st=self.server.store
            if method=="GET" and p in ("/examples/delivery.docx","/examples/quote.xlsx"):
                sample=STATIC/"examples"/p.rsplit("/",1)[-1]
                with sample.open("rb") as fh:
                    self.headers_for(200,"application/octet-stream",sample.stat().st_size);self.send_header("Content-Disposition","attachment; filename="+sample.name);self.end_headers();shutil.copyfileobj(fh,self.wfile,CHUNK)
                return
            if method=="GET" and p=="/api/health":return self.json({"ok":True})
            if method=="GET" and p=="/":
                index=FRONTEND/"index.html"
                if not index.is_file():
                    msg="册间前端尚未构建。请在仓库根目录执行 npm --prefix frontend ci --ignore-scripts 和 npm --prefix frontend run build，或使用已构建的 Docker 离线包。".encode()
                    self.headers_for(503,"text/plain; charset=utf-8",len(msg));self.end_headers();self.wfile.write(msg);return
                page=index.read_bytes()
                self.headers_for(200,"text/html; charset=utf-8",len(page),ui=True);self.end_headers();self.wfile.write(page);return
            if method=="GET" and p.startswith("/assets/"):
                name=p.removeprefix("/assets/")
                if ASSET_NAME.fullmatch(name):return self.serve_asset(name)
            if method=="GET" and p=="/api/templates":
                query=txt(arg("q"),120);offset=max(0,int(arg("offset","0")))
                with st.db() as db:
                    rows=[dict(r) for r in db.execute("SELECT f.id,f.name,p.name AS project_name FROM files f JOIN projects p ON p.id=f.project WHERE f.kind='template' AND p.id!=? AND (instr(f.name,?)>0 OR instr(p.name,?)>0) ORDER BY f.created DESC,f.rowid DESC LIMIT 51 OFFSET ?",(arg("exclude"),query,query,offset))]
                return self.json({"rows":rows[:50],"more":len(rows)>50})
            if method=="GET" and p=="/api/projects":
                pattern=txt(arg("q"),120); offset=max(0,int(arg("offset","0")))
                with st.db() as db:rows=[dict(r) for r in db.execute("SELECT id,name,updated FROM projects WHERE instr(name,?)>0 ORDER BY updated DESC,rowid DESC LIMIT 51 OFFSET ?",(pattern,offset))]
                return self.json({"rows":rows[:50],"more":len(rows)>50})
            if method=="POST" and p=="/api/projects":
                j=self.fetch_json();v=data_project(j);pid=uid();stamp=now()
                with st.db() as db:db.execute("INSERT INTO projects(id,name,data,updated,version) VALUES (?,?,?,?,1)",(pid,v["name"],obj(v),stamp))
                return self.json({"id":pid,"version":1},201)
            m=re.fullmatch(r"/api/projects/([a-f0-9]{32})(?:/(files|reuse))?",p)
            if m:
                pid=m[1];sub=m[2]
                with st.db() as db:proj=st.get(db,"projects",pid)
                if not sub and method=="GET":return self.json({"id":pid,"data":json.loads(proj["data"]),"version":proj["version"],"fields":BASIC})
                if not sub and method=="POST":
                    j=self.fetch_json();v=data_project(j)
                    with st.db() as db:
                        changed=db.execute("UPDATE projects SET name=?,data=?,updated=?,version=version+1 WHERE id=? AND version=?",(v["name"],obj(v),now(),pid,j.get("version"))).rowcount
                    if not changed:return self.json({"error":"其他窗口已修改，请重新打开后再保存"},409)
                    return self.json({"id":pid,"version":j["version"]+1})
                if sub=="reuse" and method=="POST":return self.reuse_template(pid,self.fetch_json())
                if sub=="files" and method=="GET":
                    offset=max(0,int(arg("offset","0")));kind=arg("kind")
                    with st.db() as db:
                        rows=[dict(r) for r in db.execute("SELECT id,kind,name,category,bytes,sha,created FROM files WHERE project=? AND kind=? ORDER BY created DESC,rowid DESC LIMIT 51 OFFSET ?",(pid,kind,offset))]
                    return self.json({"rows":rows[:50],"more":len(rows)>50})
                if sub=="files" and method=="POST":return self.upload(pid,arg("kind"),safe_name(arg("name")),txt(arg("category","未分类"),80))
            m=re.fullmatch(r"/api/files/([a-f0-9]{32})/(info|download|bind|generate|remove)",p)
            if m:
                fid,action=m.groups()
                with st.db() as db:f=st.get(db,"files",fid)
                if action=="download" and method=="GET":
                    path=st.files/fid
                    with path.open("rb") as fh:
                        self.headers_for(200,"application/octet-stream",path.stat().st_size);self.send_header("Content-Disposition","attachment; filename*=UTF-8''"+quote(f["name"],safe=""));self.end_headers();shutil.copyfileobj(fh,self.wfile,CHUNK)
                    return
                if action=="info" and method=="GET":return self.json({"id":fid,"name":f["name"],**json.loads(f["meta"])})
                if action=="bind" and method=="POST" and f["kind"]=="template":
                    j=self.fetch_json();plan=j.get("plan")
                    if not isinstance(plan,dict) or len(plan)>400 or any(not isinstance(k,str) or len(k)>250 or not isinstance(v,str) or len(v)>80 for k,v in plan.items()):raise Invalid("无效的字段绑定")
                    with st.db() as db:
                        db.execute("BEGIN IMMEDIATE");f=st.get(db,"files",fid);meta=json.loads(f["meta"])
                        if j.get("revision")!=meta["revision"]:return self.json({"error":"模板绑定已更新，请重新打开"},409)
                        meta.update(plan=plan,revision=meta["revision"]+1);db.execute("UPDATE files SET meta=? WHERE id=?",(obj(meta),fid))
                    return self.json({"revision":meta["revision"]})
                if action=="generate" and method=="POST" and f["kind"]=="template":return self.generate(f,self.fetch_json())
                if action=="remove" and method=="POST" and f["kind"] in ("material","signature"):
                    self.fetch_json()
                    with st.db() as db:db.execute("DELETE FROM files WHERE id=?",(fid,))
                    (st.files/fid).unlink(missing_ok=True);return self.json({"ok":True})
            self.json({"error":"未找到"},404)
        except (BrokenPipeError,ConnectionResetError):pass
        except FileNotFoundError:self.json({"error":"记录或文件不存在"},404)
        except (ValueError,UnicodeError,TypeError,OverflowError) as e:self.json({"error":str(e)[:240]},400)
        except (OSError,sqlite3.Error) as e:self.json({"error":"本地存储读写失败，请检查磁盘空间及权限"},500)
        except Exception:self.json({"error":"无法处理文件，请检查是否为受支持的标准 Office 模板"},500)
    def serve_asset(self,name):
        asset=FRONTEND/"assets"/name
        use_gzip=False
        for encoding in self.headers.get("Accept-Encoding","").lower().split(","):
            tag,*params=encoding.strip().split(";")
            if tag!="gzip":continue
            try:
                quality=next((float(v.strip()[2:]) for v in params if v.strip().startswith("q=")),1)
            except ValueError:
                quality=0
            use_gzip=quality>0
        zipped=asset.with_name(asset.name+".gz")
        compression=use_gzip and zipped.is_file()
        with (zipped if compression else asset).open("rb") as f:
            content_type="text/css" if name.endswith(".css") else "text/javascript"
            self.headers_for(200,content_type+"; charset=utf-8",os.fstat(f.fileno()).st_size,cache="public,max-age=31536000,immutable")
            self.send_header("Vary","Accept-Encoding")
            if compression:self.send_header("Content-Encoding","gzip")
            self.end_headers();shutil.copyfileobj(f,self.wfile,CHUNK)
    def upload(self,pid,kind,name,category):
        if kind not in ("template","signature","material"):raise Invalid("文件类型无效")
        limit={"template":24*MIB,"signature":2*MIB,"material":MAX_ARCHIVE}[kind];n=self.length(limit)
        if n==0:raise Invalid("不能上传空文件")
        ext=name.rsplit(".",1)[-1].lower(); st=self.server.store
        if kind=="template" and ext not in ("docx","xlsx"):raise Invalid("模板只接受 .docx 和 .xlsx")
        gate=kind!="material"
        if gate and not SLOTS.acquire(blocking=False):return self.json({"error":"已有模板或签名正在处理，请稍后重试"},429)
        tmp=None; final=None
        try:
            with st.temp() as t:
                tmp=Path(t.name);h=hashlib.sha256();stream(self.rfile,t,n,h)
            meta={}
            if kind=="template":meta={"ext":ext,"catalog":process(tmp,ext),"plan":{},"revision":1}
            if kind=="signature":
                b,_,_=normalize_png(tmp);tmp.write_bytes(b);h=hashlib.sha256(b);n=len(b)
            fid=uid();final=st.files/fid;tmp.replace(final)
            with st.db() as db:st.record(db,fid,pid,kind,name,category,n,h.hexdigest(),meta)
            final=None;return self.json({"id":fid,"name":name},201)
        finally:
            if tmp:tmp.unlink(missing_ok=True)
            if final:final.unlink(missing_ok=True)
            if gate:SLOTS.release()
    def reuse_template(self,pid,j):
        st=self.server.store;tmp=None;final=None;source_id=j.get("template")
        with st.db() as db:src=st.get(db,"files",source_id)
        if src["kind"]!="template" or src["project"]==pid:raise Invalid("请选择其他项目的模板")
        if not SLOTS.acquire(blocking=False):return self.json({"error":"已有模板正在处理，请稍后重试"},429)
        try:
            with (st.files/source_id).open("rb") as origin,st.temp() as t:
                tmp=Path(t.name);h=hashlib.sha256();stream(origin,t,src["bytes"],h)
                if origin.read(1) or h.hexdigest()!=src["sha"]:raise Invalid("来源模板与归档摘要不符")
            meta=json.loads(src["meta"]);meta["revision"]=1
            # Only template metadata is copied: no source project data, signatures or generated files.
            meta={"ext":meta["ext"],"catalog":meta["catalog"],"plan":meta["plan"],"revision":1}
            fid=uid();final=st.files/fid;tmp.replace(final)
            with st.db() as db:st.record(db,fid,pid,"template",src["name"],"复用模板",src["bytes"],src["sha"],meta)
            final=None;return self.json({"id":fid,"name":src["name"]},201)
        finally:
            if tmp:tmp.unlink(missing_ok=True)
            if final:final.unlink(missing_ok=True)
            SLOTS.release()
    def generate(self,f,j):
        if not SLOTS.acquire(blocking=False):return self.json({"error":"已有文件正在生成，请稍后重试"},429)
        st=self.server.store;tmp=None;final=None
        try:
            with st.db() as db:
                db.execute("BEGIN");f=st.get(db,"files",f["id"]);p=st.get(db,"projects",f["project"]);meta=json.loads(f["meta"]);snapshot=json.loads(p["data"])
                if (meta["revision"],p["version"])!=(j.get("revision"),j.get("version")):return self.json({"error":"资料或模板有新版本，请重新打开后生成"},409)
                png=None;sig=j.get("signature")
                if sig:
                    if j.get("consent") is not True or "@signature" not in meta["plan"].values():raise Invalid("使用签名需要确认并绑定签名位置")
                    s=st.get(db,"files",sig)
                    if s["project"]!=f["project"] or s["kind"]!="signature":raise Invalid("请选择本项目提供的签名")
                    png=normalize_png(st.files/sig)
            with st.temp() as t:tmp=Path(t.name)
            catalog=meta["catalog"]; parts=catalog.get("marker_parts") if catalog.get("index_version")==1 else None
            if parts is not None:
                with (st.files/f["id"]).open("rb") as fh:
                    if hashlib.file_digest(fh,"sha256").hexdigest()!=f["sha"]:raise Invalid("模板文件与归档摘要不符，请从备份恢复或重新上传")
            process(st.files/f["id"],meta["ext"],meta["plan"],fielddata(snapshot),png,tmp,indexed_parts=parts)
            with tmp.open("rb") as fh:digest=hashlib.file_digest(fh,"sha256").hexdigest()
            fid=uid();size=tmp.stat().st_size;name=safe_name(snapshot["name"][:70].replace("/","-")+"-"+Path(f["name"]).stem[:65]+"-"+fid[:8]+"."+meta["ext"])
            final=st.files/fid;tmp.replace(final)
            audit={"source_template":f["id"],"template_sha":f["sha"],"revision":meta["revision"],"project_version":p["version"],"project_snapshot":snapshot,"plan":meta["plan"],"signature_id":sig,"signature_sha":s["sha"] if sig else None}
            with st.db() as db:st.record(db,fid,f["project"],"export",name,"生成快照",size,digest,audit)
            final=None;return self.json({"id":fid,"name":name,"sha":digest},201)
        finally:
            if tmp:tmp.unlink(missing_ok=True)
            if final:final.unlink(missing_ok=True)
            SLOTS.release()
class Server(ThreadingHTTPServer):
    daemon_threads=True
    def __init__(self,addr,store):
        self.store=store;self.limit=threading.BoundedSemaphore(8);super().__init__(addr,Handler)
    def process_request(self,request,addr):
        if not self.limit.acquire(blocking=False):
            self.shutdown_request(request);return
        request.settimeout(60)
        try:super().process_request(request,addr)
        except Exception:self.limit.release();raise
    def process_request_thread(self,r,a):
        try:super().process_request_thread(r,a)
        finally:self.limit.release()
def main():
    parser=argparse.ArgumentParser();parser.add_argument("--host",choices=["127.0.0.1","0.0.0.0"],default="127.0.0.1");parser.add_argument("--port",type=int,default=8765);parser.add_argument("--data",default=os.environ.get("PJMAGA_DATA","data"));a=parser.parse_args()
    srv=Server((a.host,a.port),Store(a.data));print(f"Project Desk: http://127.0.0.1:{srv.server_port}",flush=True)
    try:srv.serve_forever()
    except KeyboardInterrupt:pass
    finally:srv.server_close()
if __name__=="__main__":main()
