"""Detect markers and bind entire Word paragraphs or Excel cells without a desktop Office installation."""
import copy, json, re, zipfile
from .office import *
BASIC={"name":"项目名称","party_a":"甲方","party_b":"乙方","order_no":"订单号","amount":"金额","date":"日期","manager":"负责人","items":"设备与服务清单"}
def resolve(binding,fields,signature):
    if binding=="@blank":return "____________",False
    if binding=="@signature":return ("",True) if signature else ("____________",False)
    if binding not in fields: raise Invalid("字段已不存在，请重新绑定："+str(binding))
    return str(fields[binding]),False
def wordparts(names):
    return sorted(n for n in names if n=="word/document.xml" or re.fullmatch(r"word/(?:header|footer)\d+\.xml",n))
def process(source,ext,plan=None,fields=None,signature=None,destination=None,*,indexed_parts=None):
    scan=destination is None
    # Only the service-provided, hash-verified upload catalogue may select parts.
    # Old uploads without an index retain a complete scan; a newly added position selects its part.
    selected=None if scan or indexed_parts is None else set(indexed_parts)
    if selected is not None:
        for k in (plan or {}):
            if k.startswith("pos:"):selected.add(re.split(r"[#!]",k[4:],maxsplit=1)[0])
    mark_parts=set()
    if not isinstance(plan or {},dict): raise Invalid("绑定须为对象")
    plan=plan or {};fields=fields or {}; marks={}; places=[]; sheets=[]; seen=set(); applied=set(); n_nodes=0
    def addlocation(key,label,part):
        if len(places)<MAX_TARGETS:places.append({"key":"pos:"+key,"label":part+" · "+(label or "（空白）")[:85]})
    def apply(part,loc,key,nodes,txt,label,ns,pkg,setwhole):
        nonlocal n_nodes
        n_nodes+=1; kws=list(MARK.finditer(txt))
        if n_nodes>250000: raise Invalid("模板段落或单元格太多；请拆分模板")
        if len(kws)>128: raise Invalid("单个位置的标记太多")
        if kws and scan:mark_parts.add(part)
        for m in kws:
            token=m[1].strip();marks[token]=marks.get(token,0)+1
            if len(marks)>300:raise Invalid("模板标记超过 300 种")
        if scan:addlocation(key,txt,label);return False
        pos="pos:"+key
        if pos in plan:
            if kws:raise Invalid("位置与标记重叠；请只绑定标记")
            applied.add(pos);v,isimg=resolve(plan[pos],fields,signature);setwhole(v,plan[pos])
            if isimg:pkg.place(part,loc,signature)
            return True
        if not kws:return False
        for m in reversed(kws):
            token=m[1].strip(); mk="mark:"+token
            if mk not in plan:raise Invalid("尚未绑定标记："+token)
            applied.add(mk); binding=plan[mk];v,isimg=resolve(binding,fields,signature)
            if binding=="@signature" and (len(kws)!=1 or txt.strip()!=m[0]):raise Invalid("签名标记请单独放在一段或一个单元格")
            if isimg:pkg.place(part,loc,signature)
            if ns==S and len(kws)==1 and txt==m[0] and binding=="amount" and re.fullmatch(r"-?\d{1,13}(?:\.\d{1,2})?",v):
                setwhole(v,binding)
            else:replace_span(nodes,m.start(),m.end(),v)
        return True
    try:
        with zipfile.ZipFile(source) as z:
            pkg=Package(z,ext)
            if ext=="docx":
                for part in wordparts(pkg.names):
                    if selected is not None and part not in selected:continue
                    root=readxml(z,part);changed=False
                    for i,p in enumerate(root.iter(q(W,"p")),1):
                        nodes=[n for n in textnodes(p,W) if next(n.iterancestors(q(W,"p")),None) is p]
                        txt=joined(nodes);key=f"{part}#{i}"
                        def whole(v,k):
                            if nodes:
                                nodes[0].text=v;nodes[0].set(q(XML,"space"),"preserve")
                                for t in nodes[1:]:t.text=""
                            elif v:sub(sub(p,W,"r"),W,"t").text=v
                        changed=apply(part,p,key,nodes,txt,part.split("/")[-1]+" ¶"+str(i),W,pkg,whole) or changed
                    if changed:pkg.edits[part]=root
            else:
                shared=None
                for sname,part in sheet_parts(z):
                    if "/worksheets/" not in "/"+part:continue
                    sheets.append({"name":sname,"part":part})
                    if selected is not None and part not in selected:continue
                    root=readxml(z,part);sd=root.find(q(S,"sheetData"))
                    if sd is None:continue
                    changed=False; present=set()
                    wanted={k[len("pos:"+part+"!"):] for k in plan if k.startswith("pos:"+part+"!")}
                    for key in plan:
                        prefix="pos:"+part+"!"
                        if not key.startswith(prefix):continue
                        address=key[len(prefix):];xx,yy=coord(address)
                        for merged in root.iter(q(S,"mergeCell")):
                            pair=merged.get("ref","").split(":")
                            if len(pair)!=2:continue
                            (x1,y1),(x2,y2)=map(coord,pair)
                            if x1<=xx<=x2 and y1<=yy<=y2 and address!=pair[0]:raise Invalid("合并单元格请绑定左上角："+pair[0])
                    def one(c,cell,key,txt,nodes):
                        def whole(v,k):
                            for node in list(c):
                                if node.tag in (q(S,"v"),q(S,"is"),q(S,"f")):c.remove(node)
                            if k=="amount" and re.fullmatch(r"-?\d{1,13}(?:\.\d{1,2})?",v):c.set("t","n");sub(c,S,"v").text=v
                            else:
                                c.set("t","inlineStr");t=sub(sub(c,S,"is"),S,"t");t.text=v;t.set(q(XML,"space"),"preserve")
                        return apply(part,c,key,nodes,txt,sname+"!"+cell,S,pkg,whole)
                    for c in sd.iter(q(S,"c")):
                        cell=c.get("r","");key=part+"!"+cell
                        if cell in wanted:present.add(cell)
                        if c.find(q(S,"f")) is not None:continue
                        typ=c.get("t","");v=c.findtext(q(S,"v"),"");si=None
                        if typ=="s":
                            if shared is None:shared=list(readxml(z,"xl/sharedStrings.xml").iter(q(S,"si")))
                            if not v.isdigit() or int(v)>=len(shared):raise Invalid("共享字符串索引无效")
                            si=shared[int(v)];nodes=textnodes(si,S)
                        elif typ=="inlineStr":nodes=textnodes(c,S)
                        elif typ=="str" and not scan and MARK.search(v):
                            old=c.find(q(S,"v"));c.remove(old);c.set("t","inlineStr");node=sub(sub(c,S,"is"),S,"t");node.text=v;nodes=[node]
                        else:nodes=[]
                        txt=joined(nodes) if nodes or typ in ("s","inlineStr") else v
                        if not scan and si is not None and (MARK.search(txt) or "pos:"+key in plan):
                            value=c.find(q(S,"v"))
                            if value is not None:c.remove(value)
                            c.set("t","inlineStr");ins=E.Element(q(S,"is"))
                            for node in si:ins.append(copy.deepcopy(node))
                            c.insert(0,ins);nodes=textnodes(ins,S)
                        changed=one(c,cell,key,txt,nodes) or changed
                    if not scan:
                        prefix="pos:"+part+"!"
                        for pos in [p for p in plan if p.startswith(prefix)]:
                            address=pos[len(prefix):];col,row=coord(address)
                            if address in present:continue
                            rows=sd.findall(q(S,"row"));rr=next((r for r in rows if int(r.get("r","0"))==row),None)
                            if rr is None:
                                rr=E.Element(q(S,"row"),r=str(row));idx=next((i for i,r in enumerate(rows) if int(r.get("r","0"))>row),len(rows));sd.insert(idx,rr)
                            children=rr.findall(q(S,"c")); c=E.Element(q(S,"c"),r=address);idx=next((i for i,ch in enumerate(children) if coord(ch.get("r"))[0]>col),len(children));rr.insert(idx,c)
                            changed=one(c,address,part+"!"+address,"",[]) or changed
                            dim=root.find(q(S,"dimension"))
                            if dim is not None:root.remove(dim) # optional; an obsolete cached range hides new cells
                    if changed:pkg.edits[part]=root
            if not scan and set(plan)!=applied:raise Invalid("绑定位置无效、已变化或位于公式单元格："+", ".join(sorted(set(plan)-applied)[:3]))
            if not scan:pkg.output(destination)
    except (zipfile.BadZipFile,KeyError,IndexError,RuntimeError) as e:raise Invalid("模板损坏或缺少必要部件") from e
    return {"index_version":1,"marker_parts":sorted(mark_parts),"markers":marks,"positions":places,"sheets":sheets,"positions_truncated":n_nodes>len(places)}
