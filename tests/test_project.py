import hashlib, http.client, io, json, tempfile, threading, unittest, zipfile
from pathlib import Path
from urllib.parse import quote
from docx import Document
from openpyxl import Workbook,load_workbook
from openpyxl.chart import BarChart,Reference
from openpyxl.styles import Font
from PIL import Image
from pm.office import Invalid
from pm.render import process
from pm.server import Server,Store

def blob(save):
    b=io.BytesIO();save(b);return b.getvalue()
def fixtures():
    d=Document();p=d.add_paragraph();p.add_run("合同：{{项").bold=True;p.add_run("目}}").italic=True
    d.sections[0].header.paragraphs[0].text="项目 {{项目}}";d.sections[0].footer.paragraphs[0].text="留白 {{签字日}}"
    tb=d.add_table(rows=1,cols=1);tb.cell(0,0).text="{{签名}}";d.add_paragraph("地点替换")
    w=Workbook();s=w.active;s.title="报价";s["A1"]="{{项目}}";s["B2"]="{{金额}}";s["B2"].number_format="#,##0.00";s["B2"].font=Font(bold=True);s["A3"]="{{签名}}";s["A4"]="=B2*2";s.merge_cells("A6:B6");s["A6"]="{{签字日}}";s["C1"]=42;chart=BarChart();chart.add_data(Reference(s,min_col=3,min_row=1,max_row=1));s.add_chart(chart,"F4")
    return blob(d.save),blob(w.save),blob(lambda b:Image.new("RGBA",(103,28),(30,40,90,255)).save(b,"PNG"))
class Service(unittest.TestCase):
    def setUp(self):
        self.tmp=tempfile.TemporaryDirectory();self.s=Server(("127.0.0.1",0),Store(self.tmp.name));self.t=threading.Thread(target=self.s.serve_forever,daemon=True);self.t.start()
        self.port=self.s.server_port;self.doc,self.book,self.png=fixtures()
    def tearDown(self):
        self.s.shutdown();self.s.server_close();self.t.join();self.tmp.cleanup()
    def http(self,method,path,data=None,headers=None,status=200):
        h={"X-PJ-Local":"1"};h.update(headers or {})
        if isinstance(data,dict):data=json.dumps(data).encode();h["Content-Type"]="application/json"
        c=http.client.HTTPConnection("127.0.0.1",self.port,timeout=15)
        try:
            c.request(method,path,body=data,headers=h);r=c.getresponse();b=r.read()
            self.assertEqual(r.status,status,(path,b[:600]))
            return json.loads(b) if r.getheader("Content-Type","").startswith("application/json") else b
        finally:c.close()
    def post(self,path,data,status=200):return self.http("POST","/api/"+path,data,status=status)
    def get(self,path,status=200):return self.http("GET","/api/"+path,status=status)
    def project(self,name="青禾交付"):
        return self.post("projects",dict(name=name,party_a="甲方示例",party_b="乙方示例",amount="100.05",custom={"地址":"=1+2"},items=[{"kind":"设备","name":"控制箱","quantity":"2","unit":"件"}]),201)["id"]
    def upload(self,p,kind,name,content,status=201):
        return self.post(f"projects/{p}/files?kind={kind}&name={quote(name)}",content,status)
    def test_roundtrip(self):
        self.assertIn("册间",self.http("GET","/").decode());p=self.project();sig=self.upload(p,"signature","签名.png",self.png)["id"]
        for ext,source in (("docx",self.doc),("xlsx",self.book)):
            with self.subTest(ext=ext):
                f=self.upload(p,"template","母版."+ext,source)["id"];m=self.get("files/"+f+"/info")
                plan={"mark:项目":"name","mark:签名":"@signature","mark:签字日":"@blank"}
                if ext=="docx":plan[next(k["key"] for k in m["catalog"]["positions"] if "地点替换" in k["label"]) ]="地址"
                else:
                    plan["mark:金额"]="amount";plan["pos:"+m["catalog"]["sheets"][0]["part"]+"!C22"]="地址"
                rev=self.post(f"files/{f}/bind",{"revision":1,"plan":plan})["revision"]
                self.post(f"files/{f}/bind",{"revision":1,"plan":plan},409)
                request={"revision":rev,"version":1,"signature":sig,"consent":True}
                self.post(f"files/{f}/generate",{**request,"consent":False},400)
                exported=self.post(f"files/{f}/generate",request,201);out=self.get("files/"+exported["id"]+"/download")
                self.assertEqual(self.get("files/"+f+"/download"),source);self.assertEqual(hashlib.sha256(out).hexdigest(),exported["sha"])
                if ext=="docx":
                    d=Document(io.BytesIO(out));self.assertEqual(d.paragraphs[0].text,"合同：青禾交付");self.assertTrue(d.paragraphs[0].runs[0].bold)
                    self.assertIn("青禾交付",d.sections[0].header.paragraphs[0].text);self.assertIn("____",d.sections[0].footer.paragraphs[0].text)
                    self.assertEqual(d.paragraphs[1].text,"=1+2");self.assertEqual(len(d.inline_shapes),1)
                else:
                    bk=load_workbook(io.BytesIO(out));s=bk["报价"]
                    self.assertEqual(s["A1"].value,"青禾交付");self.assertEqual(s["B2"].value,100.05);self.assertEqual(s["B2"].number_format,"#,##0.00")
                    self.assertTrue(s["B2"].font.bold);self.assertEqual(s["A4"].value,"=B2*2");self.assertIn("____",s["A6"].value)
                    self.assertEqual(s["C22"].value,"=1+2");self.assertEqual(s["C22"].data_type,"s");self.assertEqual(len(s._charts),1)
                    self.assertEqual((s._images[0].anchor._from.col,s._images[0].anchor._from.row),(0,2))
                    self.assertIn("A6:B6",list(map(str,s.merged_cells.ranges)));bk.close()
                other=self.project("另一个项目");bad=self.upload(other,"signature","其他.png",self.png)["id"]
                self.post(f"files/{f}/generate",{**request,"signature":bad},400)
                unsigned=self.post(f"files/{f}/generate",{**request,"signature":None,"consent":False},201)
                self.assertNotEqual(exported["id"],unsigned["id"]);self.assertEqual(out,self.get("files/"+exported["id"]+"/download"))
                blank=self.get("files/"+unsigned["id"]+"/download")
                if ext=="docx":self.assertIn("____",Document(io.BytesIO(blank)).tables[0].cell(0,0).text)
                else:
                    bk=load_workbook(io.BytesIO(blank));self.assertEqual(len(bk.active._images),0);self.assertIn("____",bk.active["A3"].value);bk.close()
                pmeta=self.get("files/"+exported["id"]+"/info");self.assertEqual(pmeta["project_version"],1)
                self.assertEqual(pmeta["project_snapshot"]["amount"],"100.05")
    def test_reuse_keeps_bindings_without_copying_customer_values(self):
        old=self.project("原项目");new=self.project("新项目");source=self.upload(old,"template","shared.docx",self.doc)["id"]
        sign=self.upload(old,"signature","原项目.png",self.png)["id"]
        plan={"mark:项目":"name","mark:签字日":"@blank","mark:签名":"@signature"}
        self.post(f"files/{source}/bind",{"revision":1,"plan":plan})
        found=self.get("templates?exclude="+new+"&q=shared");self.assertEqual(found["rows"][0]["id"],source)
        f=self.post(f"projects/{new}/reuse",{"template":source},201)["id"]
        self.assertNotEqual(f,source);self.assertEqual(self.get(f"files/{f}/info")["plan"],plan)
        self.assertFalse(self.get(f"projects/{new}/files?kind=signature")["rows"])
        self.post(f"files/{f}/generate",{"revision":1,"version":1,"signature":sign,"consent":True},400)
        out=self.post(f"files/{f}/generate",{"revision":1,"version":1},201)
        d=Document(io.BytesIO(self.get(f"files/{out['id']}/download")))
        self.assertEqual(d.paragraphs[0].text,"合同：新项目");self.assertEqual(len(d.inline_shapes),0)
        self.post(f"files/{f}/bind",{"revision":1,"plan":{**plan,"mark:项目":"party_b"}})
        self.assertEqual(self.get(f"files/{source}/info")["plan"],plan)
    def test_shipped_example_templates(self):
        pid=self.project()
        for name,fmt in (("delivery.docx","docx"),("quote.xlsx","xlsx")):
            with self.subTest(name=name):
                raw=self.http("GET","/examples/"+name);fid=self.upload(pid,"template",name,raw)["id"]
                meta=self.get("files/"+fid+"/info");basis={"项目名称":"name","订单号":"order_no","甲方":"party_a","乙方":"party_b","设备与服务清单":"items","金额":"amount","手写备注":"@blank","签收":"@signature"}
                self.assertEqual(set(meta["catalog"]["markers"]),set(basis))
                rev=self.post(f"files/{fid}/bind",{"revision":1,"plan":{"mark:"+k:v for k,v in basis.items()}})["revision"]
                out=self.post(f"files/{fid}/generate",{"revision":rev,"version":1},201)
                buf=io.BytesIO(self.get(f"files/{out['id']}/download"))
                if fmt=="docx":self.assertIn("青禾交付",str([p.text for p in Document(buf).paragraphs]))
                else:
                    bk=load_workbook(buf);self.assertEqual((bk.active["B8"].value,bk.active["B9"].value),(100.05,"=B8"));bk.close()
    def test_limits_refs_and_snapshots(self):
        p=self.project();f=self.upload(p,"template","母版.docx",self.doc)["id"]
        self.post(f"files/{f}/generate",{"revision":1,"version":1},400)
        self.upload(p,"template","坏.docx",b"not Office",400);self.upload(p,"template","bad.docm",self.doc,400)
        self.upload(p,"signature","坏.png",b"invalid",400)
        m=self.upload(p,"material","交付.txt",b"example")["id"];self.assertEqual(self.get(f"files/{m}/download"),b"example")
        self.post(f"files/{m}/remove",{});self.get(f"files/{m}/download",404)
        self.http("POST","/api/projects",{"name":"oops"},headers={"Origin":"https://third-party.example"},status=403)
        self.http("GET","/api/health",headers={"Host":"elsewhere.example"},status=403)
        self.post(f"projects/{p}",{"name":"v2","version":1});self.post(f"projects/{p}",{"name":"lost","version":1},409)
        self.post(f"files/{f}/generate",{"revision":1,"version":1},409)
        self.assertEqual(self.get(f"projects/{p}")["data"]["name"],"v2")
    def test_limited_files_and_bounded_copy(self):
        p=self.project();data=b"x"*(3*1024*1024+79);f=self.upload(p,"material","large.bin",data)["id"]
        self.assertEqual(self.get(f"files/{f}/download"),data);self.assertEqual(self.get(f"projects/{p}/files?kind=material")["rows"][0]["bytes"],len(data))
    def test_indexed_and_legacy_outputs_match(self):
        b=Workbook();b.active.title="封面";b.active["C2"]="{{工程}}"
        s2=b.create_sheet("没有标记但有绑定");s2["A1"]="不受影响";s2.merge_cells("D5:F5")
        s3=b.create_sheet("原样附件");s3["E2"]="=1+2"
        raw=blob(b.save);file=io.BytesIO(raw);cat=process(file,"xlsx");self.assertEqual(cat["marker_parts"],["xl/worksheets/sheet1.xml"])
        plan={"mark:工程":"name","pos:xl/worksheets/sheet2.xml!B10":"@blank"}
        def render(ix,bindings=plan):
            out=io.BytesIO();process(io.BytesIO(raw),"xlsx",bindings,{"name":"A"},None,out,indexed_parts=ix)
            return out
        def digest(stream):
            with zipfile.ZipFile(stream) as z:return {n:hashlib.sha256(z.read(n)).hexdigest() for n in z.namelist()}
        full=render(None);indexed=render(cat["marker_parts"]);self.assertEqual(digest(full),digest(indexed))
        bk=load_workbook(indexed);self.assertEqual(bk.worksheets[1]["B10"].value,"____________");self.assertEqual(bk.worksheets[2]["E2"].value,"=1+2");bk.close()
        for extra in ("pos:xl/worksheets/sheet2.xml!E5","pos:xl/worksheets/sheet3.xml!E2","pos:xl/worksheets/does-not-exist.xml!B2"):
            with self.assertRaises(Invalid):render(cat["marker_parts"],{**plan,extra:"name"})
    def test_external_template_change_rejected_not_silently_stale(self):
        p=self.project();f=self.upload(p,"template","t.docx",self.doc)["id"];plan={"mark:项目":"name","mark:签字日":"@blank","mark:签名":"@signature"}
        rev=self.post(f"files/{f}/bind",{"plan":plan,"revision":1})["revision"]
        with (self.s.store.files/f).open("ab") as h:h.write(b"changed")
        msg=self.post(f"files/{f}/generate",{"revision":rev,"version":1},400)
        self.assertIn("摘要",msg["error"]);self.assertFalse(self.get(f"projects/{p}/files?kind=export")["rows"])
    def test_shared_string_only_changes_bound_cell(self):
        base=io.BytesIO();b=Workbook();b.active["A1"]="placeholder";b.active["B1"]="placeholder";b.save(base)
        import lxml.etree as ET
        from pm.office import S,C,P,R,q
        fixed=io.BytesIO()
        with zipfile.ZipFile(base) as src,zipfile.ZipFile(fixed,"w") as out:
            for n in src.namelist():
                d=src.read(n)
                if n.endswith("sheet1.xml"):
                    root=ET.fromstring(d)
                    for c in root.iter(q(S,"c")):
                        for ch in list(c):c.remove(ch)
                        c.set("t","s");ET.SubElement(c,q(S,"v")).text="0"
                    d=ET.tostring(root)
                if n=="[Content_Types].xml":
                    root=ET.fromstring(d);ET.SubElement(root,q(C,"Override"),PartName="/xl/sharedStrings.xml",ContentType="application/vnd.openxmlformats-officedocument.spreadsheetml.sharedStrings+xml");d=ET.tostring(root)
                if n=="xl/_rels/workbook.xml.rels":
                    root=ET.fromstring(d);ET.SubElement(root,q(P,"Relationship"),Id="rShared",Type=R+"/sharedStrings",Target="sharedStrings.xml");d=ET.tostring(root)
                out.writestr(n,d)
            out.writestr("xl/sharedStrings.xml",f'<sst xmlns="{S}" count="2" uniqueCount="1"><si><t>同文</t></si></sst>')
        out=io.BytesIO();process(fixed,"xlsx",{"pos:xl/worksheets/sheet1.xml!A1":"name"},{"name":"只改这里"},None,out)
        bk=load_workbook(out);self.assertEqual([bk.active[k].value for k in ("A1","B1")],["只改这里","同文"]);bk.close()
if __name__=="__main__":unittest.main()
