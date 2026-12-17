"""Surgical Office Open XML editing. Render a fresh copy, never replace the uploaded master."""
from __future__ import annotations
import copy, io, posixpath, re, shutil, uuid, zipfile
from collections import Counter
from pathlib import PurePosixPath
from lxml import etree as E
from PIL import Image

W="http://schemas.openxmlformats.org/wordprocessingml/2006/main"
S="http://schemas.openxmlformats.org/spreadsheetml/2006/main"
R="http://schemas.openxmlformats.org/officeDocument/2006/relationships"
P="http://schemas.openxmlformats.org/package/2006/relationships"
C="http://schemas.openxmlformats.org/package/2006/content-types"
XDR="http://schemas.openxmlformats.org/drawingml/2006/spreadsheetDrawing"
WP="http://schemas.openxmlformats.org/drawingml/2006/wordprocessingDrawing"
A="http://schemas.openxmlformats.org/drawingml/2006/main"
PIC="http://schemas.openxmlformats.org/drawingml/2006/picture"
XML="http://www.w3.org/XML/1998/namespace"
MARK=re.compile(r"\{\{\s*([^{}\r\n]{1,60}?)\s*\}\}")
CELL=re.compile(r"([A-Z]{1,3})([1-9][0-9]{0,6})\Z")
MAX_XML=12*1024**2
MAX_SUM=96*1024**2
MAX_ZIP=24*1024**2
MAX_TARGETS=250
class Invalid(ValueError): pass
def q(ns,n): return "{"+ns+"}"+n
def sub(parent,ns,n,**attrs): return E.SubElement(parent,q(ns,n),attrs)
def xml(data):
    if len(data)>MAX_XML: raise Invalid("单个 XML 部件超过 12 MiB")
    try:
        root=E.fromstring(data,E.XMLParser(resolve_entities=False,no_network=True,load_dtd=False,huge_tree=False))
    except E.XMLSyntaxError as e: raise Invalid("Office XML 无效") from e
    if root.getroottree().docinfo.doctype: raise Invalid("不接受带 DTD 的模板")
    return root
def dump(root): return E.tostring(root,encoding="UTF-8",xml_declaration=True,standalone=True)
def relpart(part): return posixpath.join(posixpath.dirname(part),"_rels",posixpath.basename(part)+".rels")
def readxml(z,part):
    if z.getinfo(part).file_size>MAX_XML: raise Invalid("单个 XML 部件超过 12 MiB")
    return xml(z.read(part))
def abs_part(part,target):
    p=posixpath.normpath(posixpath.join(posixpath.dirname(part),target)) if not target.startswith("/") else target[1:]
    if p.startswith("../") or "\\" in p or ":" in p: raise Invalid("无效的部件引用")
    return p
def validate(z,ext):
    infos=z.infolist(); names=set()
    if len(infos)>3000 or sum(i.file_size for i in infos)>MAX_SUM: raise Invalid("模板解包后过大或部件太多")
    for i in infos:
        n=i.filename; lo=n.lower()
        if n in names or n.startswith("/") or "\\" in n or ".." in PurePosixPath(n).parts or i.flag_bits&1: raise Invalid("模板路径重复、不规范或已加密")
        if i.compress_type not in (0,8) or (n.endswith((".xml",".rels")) and i.file_size>MAX_XML): raise Invalid("不支持的压缩或超大 XML 部件")
        if any(b in lo for b in ("vbaproject","/activex/","/embeddings/","_xmlsignatures","/externallinks/","/connections.xml","/querytables/","altchunk","vmldrawing")): raise Invalid("请使用无宏、无嵌入活动对象、无旧式 VML 或外部数据连接的模板")
        names.add(n)
    main={"docx":"word/document.xml","xlsx":"xl/workbook.xml"}.get(ext)
    if not main or main not in names or "[Content_Types].xml" not in names: raise Invalid("内容不匹配 .docx / .xlsx 扩展名")
    ct=readxml(z,"[Content_Types].xml")
    if any("macroenabled" in c.get("ContentType","").lower() for c in ct): raise Invalid("不支持宏模板")
    for n in names:
        if n.endswith(".rels"):
            for rel in readxml(z,n):
                if rel.get("TargetMode")=="External" and not rel.get("Type","").endswith("/hyperlink"): raise Invalid("模板含外部数据或图片；请先嵌入")
    return names
def normalize_png(path):
    try:
        with Image.open(path) as im:
            if im.format!="PNG" or im.width*im.height>2_000_000 or max(im.size)>4096: raise Invalid("签名须为 PNG，至多 200 万像素且最长边不超过 4096")
            w,h=im.size; b=io.BytesIO(); im.convert("RGBA").save(b,"PNG")
            return b.getvalue(),w,h
    except (OSError,Image.DecompressionBombError) as e: raise Invalid("签名不是有效的 PNG") from e
def col_number(a):
    n=0
    for v in a: n=n*26+ord(v)-64
    return n
def coord(s):
    m=CELL.fullmatch(s)
    if not m: raise Invalid("单元格坐标无效")
    col,row=col_number(m[1]),int(m[2])
    if col>16384 or row>1048576: raise Invalid("单元格超出 Excel 范围")
    return col,row
def textnodes(elem,ns):
    return list(elem.iter(q(ns,"t")))
def joined(nodes): return "".join(t.text or "" for t in nodes)
def replace_span(nodes,start,end,value):
    off=0; inserted=False
    for n in nodes:
        t=n.text or ""; p=off; off+=len(t)
        if off<=start or p>=end: continue
        l=max(0,start-p); r=min(len(t),end-p)
        n.text=t[:l]+(value if not inserted else "")+t[r:]; n.set(q(XML,"space"),"preserve"); inserted=True
def sheet_parts(z):
    part="xl/workbook.xml"; rels={r.get("Id"):r.get("Target") for r in readxml(z,relpart(part))}
    return [(s.get("name"),abs_part(part,rels[s.get(q(R,"id"))])) for s in readxml(z,part).iter(q(S,"sheet")) if s.get(q(R,"id")) in rels]
def drawing_picture(parent,ns,name,pid,rid,cx,cy):
    pic=sub(parent,ns,"pic"); nv=sub(pic,ns,"nvPicPr"); sub(nv,ns,"cNvPr",id=str(pid),name=name); sub(nv,ns,"cNvPicPr")
    fill=sub(pic,ns,"blipFill"); sub(fill,A,"blip").set(q(R,"embed"),rid); sub(sub(fill,A,"stretch"),A,"fillRect")
    sp=sub(pic,ns,"spPr"); xf=sub(sp,A,"xfrm"); sub(xf,A,"off",x="0",y="0"); sub(xf,A,"ext",cx=str(cx),cy=str(cy)); sub(sub(sp,A,"prstGeom",prst="rect"),A,"avLst")
class Package:
    def __init__(self,z,ext):
        self.z=z; self.names=validate(z,ext); self.ext=ext; self.edits={}; self.extras={}; self.picture_n=0
    def root(self,p,ns=None):
        if p not in self.edits:
            self.edits[p]=readxml(self.z,p) if p in self.names else E.Element(q(ns,"Relationships"),nsmap={None:ns})
        return self.edits[p]
    def relationship(self,part,kind,target):
        rr=self.root(relpart(part),P); ids={r.get("Id") for r in rr}; i=1
        while f"rIdPJ{i}" in ids:i+=1
        rid=f"rIdPJ{i}"; sub(rr,P,"Relationship",Id=rid,Type=R+"/"+kind,Target=posixpath.relpath(target,posixpath.dirname(part)));return rid
    def image(self,raw):
        if not hasattr(self,"imgpath"):
            self.imgpath=("word" if self.ext=="docx" else "xl")+"/media/pj-"+uuid.uuid4().hex+".png"
            self.extras[self.imgpath]=raw; ct=self.root("[Content_Types].xml")
            if not any(c.get("Extension","").lower()=="png" for c in ct): sub(ct,C,"Default",Extension="png",ContentType="image/png")
        return self.imgpath
    def place(self,part,location,png):
        raw,w,h=png; scale=min(154/w,54/h,1); cx=max(1,round(w*scale*9525)); cy=max(1,round(h*scale*9525)); img=self.image(raw); self.picture_n+=1
        if self.ext=="docx":
            rid=self.relationship(part,"image",img); run=sub(location,W,"r"); inline=sub(sub(run,W,"drawing"),WP,"inline"); sub(inline,WP,"extent",cx=str(cx),cy=str(cy))
            root=location.getroottree().getroot()
            ids={node.get("id") for node in root.iter(q(WP,"docPr"))}; k=1
            while str(k) in ids:k+=1
            sub(inline,WP,"docPr",id=str(k),name=f"签名 {k}"); sub(inline,WP,"cNvGraphicFramePr")
            dat=sub(sub(inline,A,"graphic"),A,"graphicData",uri=PIC);drawing_picture(dat,PIC,"签名",k,rid,cx,cy)
        else:
            addr=location.get("r"); col,row=coord(addr); sheet=location.getroottree().getroot()
            d=sheet.find(q(S,"drawing"))
            if d is None:
                path="xl/drawings/pj-"+uuid.uuid4().hex+".xml"; rid=self.relationship(part,"drawing",path)
                d=E.Element(q(S,"drawing"));d.set(q(R,"id"),rid)
                later={q(S,n) for n in ("legacyDrawing","legacyDrawingHF","drawingHF","picture","oleObjects","controls","webPublishItems","tableParts","extLst")}
                idx=next((i for i,ch in enumerate(sheet) if ch.tag in later),len(sheet));sheet.insert(idx,d)
                self.edits[path]=E.Element(q(XDR,"wsDr"),nsmap={"xdr":XDR,"a":A,"r":R})
                sub(self.root("[Content_Types].xml"),C,"Override",PartName="/"+path,ContentType="application/vnd.openxmlformats-officedocument.drawing+xml")
            else:
                rels=self.root(relpart(part),P); rid=d.get(q(R,"id"));link=next((r for r in rels if r.get("Id")==rid),None)
                if link is None:raise Invalid("工作表绘图引用无效")
                path=abs_part(part,link.get("Target"))
            drawing=self.root(path);ids={n.get("id") for n in drawing.iter(q(XDR,"cNvPr"))};k=1
            while str(k) in ids:k+=1
            rid=self.relationship(path,"image",img); anchor=sub(drawing,XDR,"oneCellAnchor"); origin=sub(anchor,XDR,"from")
            for nm,val in (("col",col-1),("colOff",0),("row",row-1),("rowOff",0)):sub(origin,XDR,nm).text=str(val)
            sub(anchor,XDR,"ext",cx=str(cx),cy=str(cy));drawing_picture(anchor,XDR,"签名",k,rid,cx,cy);sub(anchor,XDR,"clientData")
    def output(self,path):
        with zipfile.ZipFile(path,"w",compression=zipfile.ZIP_DEFLATED,compresslevel=3,allowZip64=False) as out:
            for i in self.z.infolist():
                name=i.filename
                if name in self.edits: out.writestr(name,dump(self.edits.pop(name)))
                else:
                    with self.z.open(i) as source,out.open(name,"w") as dest:shutil.copyfileobj(source,dest,128*1024)
            for n,el in self.edits.items():out.writestr(n,dump(el))
            for n,raw in self.extras.items():out.writestr(n,raw)
