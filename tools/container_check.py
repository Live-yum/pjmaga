"""CI runs this inside a network-isolated container twice, straddling a restart."""
import io,json,sys,time,urllib.request,zipfile
base="http://127.0.0.1:8765"
def req(path,data=None):
    ctype="application/octet-stream"
    if isinstance(data,dict):data=json.dumps(data).encode();ctype="application/json"
    return urllib.request.urlopen(urllib.request.Request(base+path,data=data,headers={"X-PJ-Local":"1","Content-Type":ctype}),timeout=3).read()
def call(path,data=None):return json.loads(req(path,data))
for _ in range(45):
    try:
        if call("/api/health")["ok"]:break
    except OSError:time.sleep(.25)
else:raise RuntimeError("No local health response")
if "check" in sys.argv:
    p=call("/api/projects")["rows"][0]["id"];row=call("/api/projects/"+p+"/files?kind=export")["rows"][0]
    with zipfile.ZipFile(io.BytesIO(req("/api/files/"+row["id"]+"/download"))) as z:
        assert b"OFFLINE" in z.read("word/document.xml")
    print("OK persisted archive after restart");sys.exit()
t=io.BytesIO()
with zipfile.ZipFile(t,"w") as z:
    z.writestr("[Content_Types].xml",'<Types xmlns="http://schemas.openxmlformats.org/package/2006/content-types"><Default Extension="rels" ContentType="application/vnd.openxmlformats-package.relationships+xml"/><Override PartName="/word/document.xml" ContentType="application/vnd.openxmlformats-officedocument.wordprocessingml.document.main+xml"/></Types>')
    z.writestr("_rels/.rels",'<Relationships xmlns="http://schemas.openxmlformats.org/package/2006/relationships"><Relationship Id="rId1" Type="http://schemas.openxmlformats.org/officeDocument/2006/relationships/officeDocument" Target="word/document.xml"/></Relationships>')
    z.writestr("word/document.xml",'<w:document xmlns:w="http://schemas.openxmlformats.org/wordprocessingml/2006/main"><w:body><w:p><w:r><w:t>{{name}}</w:t></w:r></w:p></w:body></w:document>')
p=call("/api/projects",{"name":"OFFLINE"})["id"];f=call("/api/projects/"+p+"/files?kind=template&name=q.docx",t.getvalue())["id"]
rev=call("/api/files/"+f+"/bind",{"plan":{"mark:name":"name"},"revision":1})["revision"]
eid=call("/api/files/"+f+"/generate",{"revision":rev,"version":1})["id"]
with zipfile.ZipFile(io.BytesIO(req("/api/files/"+eid+"/download"))) as z:assert b"OFFLINE" in z.read("word/document.xml")
print("OK offline project → uploaded template → bind → generated file")
