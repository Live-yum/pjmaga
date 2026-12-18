"use strict";
const $ = id => document.getElementById(id);
const main = $("main"), notice = $("notice"), dock = $("project-dock");
const basics = {name:"项目名称",party_a:"甲方",party_b:"乙方",order_no:"订单号",amount:"金额",date:"日期",manager:"负责人",items:"设备与服务清单"};
const kinds = {material:"材料归档",template:"模板与出件",signature:"签名图片",export:"生成记录"};
const navIcons = {base:"book",material:"folder",template:"file",signature:"pen",export:"history"};
const paths = {
  book:"M4 19V5a2 2 0 0 1 2-2h13v18H6a2 2 0 0 1 0-4h13M8 7h7m-7 4h7",
  folder:"M3 7a2 2 0 0 1 2-2h4l2 2h8a2 2 0 0 1 2 2v9a2 2 0 0 1-2 2H5a2 2 0 0 1-2-2z",
  file:"M13 3H6a2 2 0 0 0-2 2v14a2 2 0 0 0 2 2h12a2 2 0 0 0 2-2V10ZM13 3v7h7M8 14h8m-8 3h5",
  pen:"m16 4 4 4M4 20l1-5L17 3l4 4L9 19z",
  history:"M3 12a9 9 0 1 1 3 6.7M3 4v8h8m1-5v5l3 2",
  search:"M20 20l-4.4-4.4m2.4-5.1a6.5 6.5 0 1 1-13 0 6.5 6.5 0 0 1 13 0",
  upload:"M12 15V3m-4 4 4-4 4 4M4 14v5a1 1 0 0 0 1 1h14a1 1 0 0 0 1-1v-5",
  download:"M12 3v12m-4-4 4 4 4-4M4 16v3a1 1 0 0 0 1 1h14a1 1 0 0 0 1-1v-3",
  arrow:"M4 12h15m-6-6 6 6-6 6", back:"M19 12H4m6-6-6 6 6 6",
  check:"m5 12 4 4 10-10", stack:"m12 3 9 5-9 5-9-5zm-9 9 9 5 9-5m-18 4 9 5 9-5",
  link:"M9 15l6-6M7 13l-2 2a3 3 0 0 0 4 4l3-3m0-8 3-3a3 3 0 0 1 4 4l-2 2",
  plus:"M12 5v14M5 12h14", box:"M4 8l8-4 8 4v9l-8 4-8-4zm0 0 8 4 8-4m-8 4v9"
};
let current = null, tab = "base", skip = 0, dirty = false, formStatus;
let feedback, searchTimer, projectRequest = 0, listRequest = 0, viewToken = 0, asking = false;
const vp = matchMedia("(max-width: 760px)");

function el(tag, cls, content) {
  const x = document.createElement(tag);
  if (cls) x.className = cls;
  if (content !== undefined) x.textContent = content;
  return x;
}
function icon(name) {
  const ns = "http://www.w3.org/2000/svg", svg = document.createElementNS(ns,"svg");
  const path = document.createElementNS(ns,"path");
  for (const [k,v] of Object.entries({viewBox:"0 0 24 24",fill:"none",stroke:"currentColor","stroke-width":"1.7","stroke-linecap":"round","stroke-linejoin":"round","aria-hidden":"true",focusable:"false",class:"icon"})) svg.setAttribute(k,v);
  path.setAttribute("d",paths[name]);svg.append(path);return svg;
}
function tell(msg, err = false) {
  notice.className = err ? "error" : "";
  notice.textContent = msg;
  clearTimeout(feedback);
  if (msg) feedback = setTimeout(() => {notice.textContent = "";}, err ? 10000 : 3600);
}
function b(text, fn, cls = "", ic) {
  const x = el("button",cls);
  x.type = "button";
  if (ic) x.append(icon(ic));
  x.append(el("span","",text));
  x.onclick = async () => {
    if (x.hasAttribute("aria-busy")) return;
    x.setAttribute("aria-busy","true");
    try { await fn(); } catch(e) { tell(e.message,true); }
    finally { x.removeAttribute("aria-busy"); }
  };
  return x;
}
function inp(value = "", ph = "") {
  const i = el("input");i.value = value;i.placeholder = ph;return i;
}
function sel(opts, value) {
  const s = el("select");
  for (const [v,t] of opts) { const o = el("option","",t);o.value = v;s.add(o); }
  if (value !== undefined) s.value = value;
  return s;
}
function lab(text, input, cls = "") {
  input.setAttribute("aria-label",text);
  const l = el("label",cls);l.append(el("span","",text),input);return l;
}
function block(title, subtitle, ic) {
  const p = el("section","panel"), head = el("div","panel-head"), h = el("h2");
  if (ic) h.append(icon(ic));
  h.append(el("span","",title));head.append(h);
  if (subtitle) head.append(el("p","muted",subtitle));
  p.append(head);return p;
}
function act(...nodes) { const r = el("div","actions");r.append(...nodes);return r; }
function link(url, name, filename, ic = "download") {
  const a = el("a","btn");a.append(icon(ic),el("span","",name));a.href = url;a.download = filename;return a;
}
function download(f) { return link("/api/files/"+f.id+"/download","下载",f.name); }
function pill(text, tone = "") {return el("span",tone ? "pill "+tone : "pill",text);}
function setDirty(value) {dirty = value;if (formStatus?.isConnected) formStatus.textContent = value ? "有未保存的修改" : "";}
function focusTitle() {
  const h = main.querySelector("h1");
  if (h) {h.tabIndex = -1;h.focus({preventScroll:true});}
}
async function api(path, body, raw = false) {
  const c = body === undefined ? {} : {method:"POST",headers:{"X-PJ-Local":"1","Content-Type":raw?"application/octet-stream":"application/json"},body:raw?body:JSON.stringify(body)};
  const r = await fetch("/api/"+path,c), j = await r.json();
  if (!r.ok) throw Error(j.error || "请求失败");
  return j;
}

async function confirmAction(title, desc, label) {
  const d = $("confirm-dialog");
  if (typeof d.showModal !== "function") return window.confirm(desc);
  if (asking) return false;
  asking = true;
  const previous = document.activeElement;
  $("confirm-title").textContent = title;
  $("confirm-description").textContent = desc;
  const yes = $("confirm-accept");
  yes.textContent = label;yes.className = "danger-solid";
  d.returnValue = "";
  return new Promise(resolve => {
    const listener = new AbortController(), opts = {signal:listener.signal};
    const finish = accepted => {
      listener.abort();
      asking = false;
      if (d.open) d.close(accepted ? "yes" : "cancel");
      if (previous?.isConnected) previous.focus({preventScroll:true});
      resolve(accepted);
    };
    // Resolve at the gesture, not the later queued close event. A second keyboard
    // activation immediately after Esc should be able to reopen the dialog.
    d.addEventListener("cancel",e => {e.preventDefault();finish(false);},opts);
    d.querySelector("form").addEventListener("submit",e => {e.preventDefault();finish(e.submitter?.value === "yes");},opts);
    d.addEventListener("close",() => {if (!d.open) finish(d.returnValue === "yes");},opts);
    d.showModal();
    $("confirm-cancel").focus();
  });
}
async function leave() {
  if (dirty && !(await confirmAction("放弃未保存的修改？","离开后，本次未保存的内容将不会保留。","放弃修改"))) return false;
  setDirty(false);return true;
}
window.addEventListener("beforeunload", e => { if (dirty) {e.preventDefault();e.returnValue = "";} });

function listExpanded(open) {
  dock.classList.toggle("expanded",open);
  $("project-toggle").setAttribute("aria-expanded",String(open));
}
$("project-toggle").onclick = () => {
  const open = !dock.classList.contains("expanded");listExpanded(open);
  if (open) $("search").focus();
};
vp.addEventListener("change",() => { if (vp.matches) listExpanded(dock.contains(document.activeElement)); });
document.querySelector(".search-field").prepend(icon("search"));

function welcome() {
  current = null;main.replaceChildren();
  const hero = el("section","hero"), actions = act(b("新建第一个项目",create,"primary","plus"));
  hero.append(el("span","eyebrow","本地项目工作区"),el("h1","","一份台账，多种交付。"),
    el("p","","集中整理甲乙方资料、设备和服务。绑定自己的 Word 或 Excel 母版，随时生成交付文件，原件不变。"),actions);
  const list = el("div","cards");
  for (const [step,title,desc,ic] of [
    ["01","建立台账","集中记录甲乙方资料、设备和服务。","book"],
    ["02","绑定模板","为标记、段落或单元格指定字段，也可留给手写。","link"],
    ["03","生成并归档","按需使用签名图片，每次出件都留下独立记录。","history"]
  ]) {
    const card = el("article","card"), top = el("div","card-head"), glyph = el("span","icon-box"), copy = el("div");
    glyph.append(icon(ic));top.append(glyph,el("span","step",step));copy.append(el("h3","",title),el("p","muted",desc));
    card.append(top,copy);list.append(card);
  }
  main.append(hero,el("h2","guide-head","三个步骤，从建档到交付"),list);
}

async function projects() {
  const rid = ++listRequest, query = $("search").value;
  const r = await api("projects?q="+encodeURIComponent(query)+"&offset="+skip);
  if (rid !== listRequest || query !== $("search").value) return;
  const nav = $("projects"), focused = nav.contains(document.activeElement) ? document.activeElement.dataset.project : null;
  nav.replaceChildren();
  for (const p of r.rows) {
    const item = b(p.name,() => openProject(p.id),"quiet-button project-link","folder");
    item.dataset.project = p.id;
    if (current?.id === p.id) item.setAttribute("aria-current","page");
    nav.append(item);
    if (focused === p.id) item.focus({preventScroll:true});
  }
  if (!r.rows.length) nav.append(el("p","aside-empty",query ? "没有匹配的项目。" : "还没有项目。"));
  $("listnav").replaceChildren();
  if (skip) $("listnav").append(b("上一页",async () => {skip = Math.max(0,skip-50);await projects();$("search").focus();}));
  if (r.more) $("listnav").append(b("下一页",async () => {skip += 50;await projects();$("search").focus();}));
}
async function openProject(id, force = false) {
  if (!force && !(await leave())) return;
  const rid = ++projectRequest, next = await api("projects/"+id);
  if (rid !== projectRequest) return;
  current = next;tab = "base";setDirty(false);
  await show(true);
  if (vp.matches) listExpanded(false);
  await projects();
}
async function create() {
  if (!(await leave())) return;
  ++projectRequest;
  current = {id:null,data:{custom:{},items:[]},version:0};tab = "base";
  await show(true);
  if (vp.matches) listExpanded(false);
  await projects();
}
$("new").onclick = () => create().catch(e => tell(e.message,true));
$("search").oninput = () => {
  skip = 0;++listRequest;clearTimeout(searchTimer);
  searchTimer = setTimeout(() => projects().catch(e => tell(e.message,true)),160);
};

async function show(move = false) {
  const token = ++viewToken;main.replaceChildren();
  if (!current) {welcome();return;}
  const h = el("div","topline"), title = el("div");
  title.append(el("span","eyebrow",current.id ? "项目档案" : "项目台账"),el("h1","",current.data.name || "新建项目"));
  h.append(title,pill(current.id ? "台账版本 "+current.version : "尚未保存","neutral"));main.append(h);
  if (current.id) {
    const tabs = el("nav","tabs");tabs.setAttribute("aria-label","项目页面");
    for (const [key,text] of Object.entries({base:"基础信息",...kinds})) {
      const item = b(text,async () => {
        if (tab !== key && await leave()) {++projectRequest;tab = key;tell("");await show(true);}
      },key === tab ? "active" : "",navIcons[key]);
      if (key === tab) item.setAttribute("aria-current","page");
      tabs.append(item);
    }
    main.append(tabs);
  }
  if (move) {window.scrollTo(0,0);focusTitle();}
  if (tab === "base") form();else await files(tab,0,token);
}
function form() {
  const project = current, v = project.data, fields = new Map();
  const head = block("基础信息","同一份资料只填一次，已生成的历史文件不会被改写。","book"), grid = el("div","grid");
  for (const [key,title] of Object.entries(basics)) {
    if (key === "items") continue;
    const i = inp(v[key] || ""), name = title+(key === "name" ? " *" : "");
    if (key === "name") i.required = true;
    if (key === "amount") i.inputMode = "decimal";
    if (key === "date") i.type = "date";
    const field = lab(name,i,key === "name" ? "field-name" : ""), error = el("span","field-error");
    error.id = "error-"+key;i.setAttribute("aria-describedby",error.id);field.append(error);grid.append(field);
    i.addEventListener("input", () => {error.textContent = "";i.removeAttribute("aria-invalid");});
    fields.set(key,{i,error});
  }
  head.append(grid);
  const extra = el("div"), extras = block("自定义字段","例如合同编号、交付地点。新增字段后可在模板中选择。","stack");
  extras.append(extra);
  function extraRow(k = "", val = "") {
    const row = el("div","entry custom"), a = inp(k,"例如：交付地点"), x = inp(val,"填写字段值");
    row.append(lab("自定义字段名",a),lab("自定义字段值",x),b("移除",() => {setDirty(true);row.remove();extraAdd.focus();},"quiet-button"));
    extra.append(row);return a;
  }
  const extraAdd = b("＋ 添加字段",() => {setDirty(true);extraRow().focus();},"soft");
  for (const [k,val] of Object.entries(v.custom || {})) extraRow(k,val);
  extras.append(act(extraAdd));
  const list = el("div"), lines = block("设备与服务","为每条明细填写数量、单位、规格或服务范围。","box");
  lines.append(list);
  function line(i = {}) {
    const row = el("div","entry");
    const k = sel([["设备","设备"],["服务","服务"]],i.kind || "设备");row.append(lab("类别",k));
    for (const [key,name] of [["name","名称"],["quantity","数量"],["unit","单位"],["note","规格 / 范围"]]) {
      const x = inp(i[key] || ""), field = lab(name,x,key === "note" ? "wide-on-phone":"");
      x.setAttribute("aria-label","明细"+name);row.append(field);
    }
    row.append(b("移除",() => {setDirty(true);row.remove();lineAdd.focus();},"quiet-button"));list.append(row);return row.querySelector("input");
  }
  const lineAdd = b("＋ 添加明细",() => {setDirty(true);line().focus();},"soft");
  for (const i of v.items || []) line(i);
  lines.append(act(lineAdd));
  for (const p of [head,extras,lines]) {
    p.addEventListener("input",() => setDirty(true));
    p.addEventListener("change",() => setDirty(true));
  }
  formStatus = pill("","neutral");formStatus.setAttribute("role","status");
  const fail = (f,msg,error) => {
    f.setAttribute("aria-invalid","true");if (error) error.textContent = msg;f.focus();throw Error(msg);
  };
  const footer = act(formStatus,b("保存项目",async () => {
    const d = Object.create(null);
    for (const [k,{i}] of fields) d[k] = i.value;
    if (!d.name.trim()) fail(fields.get("name").i,"请填写项目名称",fields.get("name").error);
    if (d.amount.trim() && !/^\d{1,13}(?:\.\d{1,2})?$/.test(d.amount.trim())) fail(fields.get("amount").i,"金额需为非负数，最多两位小数",fields.get("amount").error);
    d.custom = Object.create(null);
    for (const row of extra.children) {
      const [a,x] = row.querySelectorAll("input"), k = a.value.trim();
      if (!k) {a.focus();throw Error("请填写自定义字段名");}
      if (Object.hasOwn(d.custom,k)) {a.focus();throw Error("自定义字段名不能重复");}
      d.custom[k] = x.value;
    }
    d.items = [...list.children].map(row => {
      const [kind,name,quantity,unit,note] = [...row.querySelectorAll("select,input")].map(x => x.value);return {kind,name,quantity,unit,note};
    });
    d.version = project.version;
    const answer = await api("projects"+(project.id ? "/"+project.id : ""),d);
    if (current === project) {setDirty(false);await openProject(answer.id,true);tell("项目已保存");}
  },"primary","check"));footer.classList.add("form-footer");main.append(head,extras,lines,footer);
}

function prettyDate(x) {
  const d = new Date(x);
  return Number.isNaN(d.getTime()) ? x : new Intl.DateTimeFormat("zh-CN",{dateStyle:"medium",timeStyle:"short"}).format(d);
}
function fileTitle(f, kind) {
  const title = el("div","file-title"), glyph = el("span","file-icon"), content = el("div"), meta = el("div","file-meta");
  glyph.append(icon(navIcons[kind] || "file"));
  if (f.category) meta.append(pill(f.category,"neutral"));
  if (f.bytes != null) meta.append(el("small","",Math.ceil(f.bytes/1024)+" KiB"));
  if (f.created) {const date = el("time","quiet",prettyDate(f.created));date.dateTime = f.created;meta.append(date);}
  content.append(el("div","file-name",f.name),meta);title.append(glyph,content);return title;
}
function keyValues(container, pairs) {
  const dl = el("dl","detail-pairs");
  for (const [name,value,wide,cls] of pairs) {
    const group = el("div",wide ? "meta-wide" : "");
    group.append(el("dt","",name),el("dd",cls || "",value === "" || value == null ? "未填写":String(value)));
    dl.append(group);
  }
  container.append(dl);
}
function snapshot(f,m,detail) {
  detail.replaceChildren(el("h3","","文件快照"));
  keyValues(detail,[
    ["项目版本",m.project_version],["模板绑定版本",m.revision],
    ["签名图片",m.signature_id ? "已插入" : "未使用"],
    ["文件 SHA-256",f.sha,true,"hash"]
  ]);
  const project = m.project_snapshot || {};
  detail.append(el("h4","","项目资料"));
  keyValues(detail,Object.entries(basics).filter(([k]) => k !== "items").map(([k,name]) => [name,project[k]]));
  if (Object.keys(project.custom || {}).length) {
    detail.append(el("h4","","自定义字段"));keyValues(detail,Object.entries(project.custom));
  }
  if (project.items?.length) {
    detail.append(el("h4","","设备与服务"));
    const ul = el("ul","item-summary");
    for (const i of project.items) ul.append(el("li","",[i.kind+" · "+i.name,[i.quantity,i.unit].filter(Boolean).join(" "),i.note].filter(Boolean).join(" · ")));
    detail.append(ul);
  }
}
function attachUpload(panel,pid,kind,token) {
  const f = el("input"), cat = inp("","例如：甲方来件 / 设备验收"), row = el("div","file-upload");
  f.type = "file";
  if (kind === "template") f.accept = ".docx,.xlsx";
  if (kind === "signature") f.accept = ".png";
  const upload = lab("选择本地文件",f), box = el("span","file-input-shell"), pick = el("span","file-pick");
  const pickedName = el("span","file-selection","尚未选择文件");
  pick.append(icon("folder"),el("span","","选择文件"));pick.setAttribute("aria-hidden","true");
  pickedName.setAttribute("aria-hidden","true");
  box.append(pick,pickedName,f);upload.append(box);row.append(upload);
  f.addEventListener("change",() => {pickedName.textContent = f.files[0]?.name || "尚未选择文件";});
  if (kind === "material") row.append(lab("材料分类",cat));
  panel.append(row,act(b("上传并保存",async () => {
    const picked = f.files[0];
    if (!picked) {f.focus();throw Error("请先选择文件");}
    tell("正在保存到本机…");
    await api("projects/"+pid+"/files?kind="+kind+"&name="+encodeURIComponent(picked.name)+"&category="+encodeURIComponent(cat.value || kinds[kind]),picked,true);
    if (token === viewToken) {await show(true);tell("上传成功");}
  },"primary","upload")));
  if (kind === "template") {
    const demo = el("div","hint hint-after");
    demo.append(el("strong","","初次使用？可下载示例母版。"),act(
      link("/examples/delivery.docx","示例 Word 交付确认单","delivery.docx"),
      link("/examples/quote.xlsx","示例 Excel 报价确认","quote.xlsx")
    ),el("small","","同名基础字段会自动匹配。可把“手写备注”设为留白、“签收”设为签名图片。"));
    panel.append(demo);
  }
}
function reusePanel(pid, token) {
  const panel = block("复用已绑定模板","只复制母版和绑定规则，不带原项目的资料、签名或成品。请核对母版的固定文字。","link");
  const chooser = el("div","reuse-chooser"), results = el("div"), query = inp("","按模板名或项目名");
  chooser.hidden = true;chooser.id = "reuse-chooser";
  const start = b("从其他项目选择",async () => {
    if (!chooser.hidden) {chooser.hidden = true;start.setAttribute("aria-expanded","false");return;}
    chooser.hidden = false;start.setAttribute("aria-expanded","true");query.focus();
    await loadChoices(0);
  },"soft","folder");
  start.setAttribute("aria-expanded","false");start.setAttribute("aria-controls",chooser.id);
  let request = 0;
  async function loadChoices(offset) {
    const req = ++request, q = query.value;
    const r = await api("templates?exclude="+pid+"&q="+encodeURIComponent(q)+"&offset="+offset);
    if (token !== viewToken || req !== request) return;
    results.replaceChildren();
    if (!r.rows.length) results.append(el("p","empty","没有匹配的其他项目模板。"));
    else {
      const picks = sel(r.rows.map(x => [x.id,x.project_name+" · "+x.name]));
      const tools = el("div","tools"), label = lab("选择可复用模板",picks,"field");
      tools.append(label,b("复制到本项目",async () => {
        await api("projects/"+pid+"/reuse",{template:picks.value});
        if (token === viewToken) {await show(true);tell("已复制母版和绑定，请核对本项目字段后生成");}
      },"primary","plus"));
      results.append(tools);
    }
    const prev = act();
    if (offset) prev.append(b("上一页模板",async () => {await loadChoices(offset-50);query.focus();}));
    if (r.more) prev.append(b("下一页模板",async () => {await loadChoices(offset+50);query.focus();}));
    results.append(prev);
  }
  const filtering = el("div","tools");filtering.append(lab("查找可复用模板",query,"field"),b("查找",() => loadChoices(0),"","search"));
  chooser.append(filtering,results);panel.append(act(start),chooser);return panel;
}
async function files(kind, offset, token) {
  const pid = current.id;
  const list = await api("projects/"+pid+"/files?kind="+kind+"&offset="+offset);
  if (token !== viewToken) return;
  if (kind !== "export") {
    const title = {material:"上传项目材料",template:"上传母版",signature:"上传签名图片"}[kind];
    const subtitle = {
      material:"原样归档甲方来件、乙方交付、设备或服务资料。单份最大 96 MiB。",
      template:"支持 .docx 和 .xlsx；可提前写 {{项目名称}}，也可上传后直接指定位置。单份最大 24 MiB。",
      signature:"仅上传有权用于本项目的 PNG。每次出件需重新选择和确认；签名图片不等同于证书数字签章。"
    }[kind];
    const p = block(title,subtitle,"upload");attachUpload(p,pid,kind,token);main.append(p);
  }
  if (kind === "template") main.append(reusePanel(pid,token));
  const hints = {material:"按材料名称和分类查看本地文件。",template:"打开母版，设置字段映射并生成交付文件。",signature:"上传的签名图片仅用于本项目。",export:"每次生成都单独归档，不覆盖母版或旧文件。"};
  const p = block(kinds[kind],hints[kind],navIcons[kind]);
  if (!list.rows.length) p.append(el("p","empty",{
    material:"还没有材料。可先上传一份甲方来件或交付清单。",
    template:"还没有模板。上传母版，或从其他项目复制已绑定的模板。",
    signature:"还没有签名图片。直接出件时会保留手写位置。",
    export:"还没有生成记录。绑定一份母版后即可出件。"
  }[kind]));
  else {
    const listing = el("div","file-list");
    for (const f of list.rows) {
      const row = el("article","file"), aa = act(download(f));
      if (kind === "template") aa.prepend(b("绑定与生成",() => bind(f,token),"soft","link"));
      if (kind === "export") {
        const detail = el("div","file-detail");detail.id = "snapshot-"+f.id;detail.hidden = true;
        let loaded = false;
        const toggle = b("快照详情",async () => {
          if (!detail.hidden) {detail.hidden = true;toggle.setAttribute("aria-expanded","false");return;}
          if (!loaded) {snapshot(f,await api("files/"+f.id+"/info"),detail);loaded = true;}
          detail.hidden = false;toggle.setAttribute("aria-expanded","true");
        },"quiet-button");
        toggle.setAttribute("aria-expanded","false");toggle.setAttribute("aria-controls",detail.id);
        aa.append(toggle);row.append(fileTitle(f,kind),aa,detail);
      } else {
        if (kind === "signature" || kind === "material") aa.append(b("删除",async () => {
          const accepted = await confirmAction("删除本地文件？","「"+f.name+"」将从本地删除。已经生成的快照不会改变。","删除文件");
          if (accepted) {await api("files/"+f.id+"/remove",{});if (token === viewToken) {await show(true);tell("本地文件已删除");}}
        },"danger"));
        row.append(fileTitle(f,kind),aa);
      }
      listing.append(row);
    }
    p.append(listing);
  }
  async function page(off) {
    const t = ++viewToken;main.querySelectorAll("main > section.panel").forEach(x => x.remove());await files(kind,off,t);
    if (t === viewToken) {window.scrollTo(0,0);focusTitle();}
  }
  const paging = act();
  if (offset) paging.append(b("上一页",() => page(offset-50)));
  if (list.more) paging.append(b("下一页",() => page(offset+50)));
  p.append(paging);main.append(p);
}
async function bind(f,previous) {
  if (previous !== viewToken || !(await leave())) return;
  const token = ++viewToken, project = current, m = await api("files/"+f.id+"/info");
  if (token !== viewToken) return;
  const sigs = [];
  for (let off = 0;;off += 50) {
    const r = await api("projects/"+project.id+"/files?kind=signature&offset="+off);
    if (token !== viewToken) return;
    sigs.push(...r.rows);if (!r.more) break;
  }
  main.replaceChildren();
  const top = el("div","binding-title"), header = el("div");
  header.append(el("span","eyebrow","模板工作区"),el("h1","",f.name));
  top.append(header,b("返回模板列表",async () => {if (await leave()) {tell("");await show(true);}},"","back"));
  main.append(top);window.scrollTo(0,0);focusTitle();
  const p = block("字段绑定","标记可重复使用。手写位置会保留下划线；签名标记应单独放在一个段落或单元格。","link");
  const catalog = m.catalog, choices = Object.entries(basics).concat(Object.keys(project.data.custom).map(k => [k,k]),[["@blank","留给手写（下划线）"],["@signature","签名图片（可选）"]]);
  let plan = Object.assign(Object.create(null),m.plan);
  const bykey = new Map(), area = el("div","binding-list");p.append(area);
  function add(key,label,required,guess) {
    if (bykey.has(key)) return bykey.get(key);
    const row = el("div",required ? "binding" : "binding has-remove");
    const s = sel([["","请选择字段"],...choices],plan[key] || guess || "");
    s.setAttribute("aria-label",label+" 对应字段");
    row.append(el("span","binding-name",label),s);
    if (!required) row.append(b("移除绑定",() => {row.remove();bykey.delete(key);delete plan[key];setDirty(true);positions.focus();},"quiet-button"));
    area.append(row);bykey.set(key,s);s.onchange = () => {s.removeAttribute("aria-invalid");setDirty(true);};return s;
  }
  for (const [k,n] of Object.entries(catalog.markers)) {
    const guess = choices.find(([val,name]) => val === k || name === k);
    add("mark:"+k,"{{"+k+"}} × "+n,true,guess?.[0]);
  }
  for (const key of Object.keys(plan).filter(k => k.startsWith("pos:"))) {
    const place = catalog.positions.find(x => x.key === key);add(key,place?.label || key.slice(4),false);
  }
  if (!Object.keys(catalog.markers).length) p.append(el("p","hint hint-after","没有检测到 {{标记}}，可以直接选择母版里的位置。"));
  const editor = el("div","binding-editor"), tools = el("div","tools");
  const positions = sel([["","请选择段落或单元格"],...catalog.positions.map(x => [x.key,x.label])]);
  tools.append(lab("模板位置",positions,"field"),b("绑定所选位置",() => {
    if (!positions.value) {positions.focus();throw Error("请选择段落或单元格");}
    add(positions.value,positions.selectedOptions[0].text,false).focus();setDirty(true);
  },"soft","plus"));editor.append(tools);
  if (catalog.positions_truncated) editor.append(el("small","","仅显示前 250 个位置；其他位置可在 Office 添加 {{标记}} 后重新上传。"));
  if (catalog.sheets.length) {
    const sh = sel(catalog.sheets.map(x => [x.part,x.name])), addr = inp("","例如 B12");
    addr.autocapitalize = "characters";
    const t = el("div","tools hint-after");
    t.append(lab("工作表",sh,"field"),lab("目标单元格",addr,"field"),b("绑定单元格",() => {
      const a = addr.value.trim().toUpperCase();
      if (!/^[A-Z]{1,3}[1-9]\d{0,6}$/.test(a)) {addr.focus();throw Error("请输入有效的单元格");}
      add("pos:"+sh.value+"!"+a,sh.selectedOptions[0].text+"!"+a,false).focus();setDirty(true);
    },"soft","plus"));editor.append(t);
  }
  p.append(editor);
  async function save() {
    const out = Object.create(null);
    for (const [k,s] of bykey) {
      if (!s.value) {s.setAttribute("aria-invalid","true");s.focus();throw Error("请为每个位置选择字段或留白");}
      out[k] = s.value;
    }
    if (!Object.keys(out).length) throw Error("请至少绑定一个标记或位置");
    if (Object.keys(out).length === Object.keys(m.plan).length && Object.entries(out).every(([k,v]) => m.plan[k] === v)) {setDirty(false);return;}
    const r = await api("files/"+f.id+"/bind",{plan:out,revision:m.revision});
    m.revision = r.revision;m.plan = out;plan = Object.assign(Object.create(null),out);
    if (token === viewToken) setDirty(false);
  }
  p.append(act(b("保存绑定",async () => {await save();if (token === viewToken) tell("字段绑定已保存");},"soft","check")));
  main.append(p);
  const gen = block("生成项目文件","不选签名就留给手写。文件会归档，并记录当时的项目版本与哈希。","file");
  const ss = sel([["","不使用签名，留给手写"],...sigs.map(x => [x.id,x.name])]), check = el("input");
  check.type = "checkbox";check.disabled = true;
  ss.onchange = () => {check.checked = false;check.disabled = !ss.value;};
  const ok = lab("我有权在这份文件中使用所选签名",check,"chk");
  ok.prepend(check);
  const sign = el("div","gen-signature");sign.append(lab("本次签名",ss),ok);
  const result = el("div","generated hint");result.hidden = true;
  gen.append(sign,act(b("生成并归档",async () => {
    if (ss.value && !check.checked) {check.focus();throw Error("请先确认本次签名授权");}
    const signature = ss.value || null, consent = check.checked;
    await save();if (token !== viewToken) return;
    const out = await api("files/"+f.id+"/generate",{revision:m.revision,version:project.version,signature,consent});
    if (token !== viewToken) return;
    ss.value = "";check.checked = false;check.disabled = true;
    const row = el("div","file");row.append(fileTitle(out,"export"),act(download(out)));
    result.replaceChildren(el("strong","","已归档："+out.name),row);result.hidden = false;tell("生成成功，可下载文件");
  },"primary","file")),result);main.append(gen);
}
welcome();
projects().catch(e => tell(e.message,true));
