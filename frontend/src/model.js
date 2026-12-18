export const basics = {
  name:'项目名称', party_a:'甲方', party_b:'乙方', order_no:'订单号',
  amount:'金额', date:'日期', manager:'负责人', items:'设备与服务清单'
};
export const tabs = {
  base:'基础信息', material:'材料归档', template:'模板与出件', signature:'签名图片', export:'生成记录'
};
export const kinds = {
  material:{title:'上传项目材料',hint:'原样归档甲方来件、乙方交付、设备或服务资料。单份最大 96 MiB。',empty:'还没有材料。可先上传一份交付清单。'},
  template:{title:'上传母版',hint:'支持 .docx 和 .xlsx，标记可自动识别，也可上传后选择位置。单份最大 24 MiB。',empty:'上传母版，或从其他项目复用已绑定的模板。'},
  signature:{title:'上传签名图片',hint:'请使用有权使用的 PNG（最大 2 MiB）。每次出件需重新确认，签名图片不是证书数字签章。',empty:'不使用签名时会保留手写位置。'},
  export:{hint:'每次生成都独立归档，不覆盖母版或旧文件。',empty:'绑定一份母版即可生成项目文件。'}
};
export function fileUrl(file) {return '/api/files/'+file.id+'/download';}
const dt = new Intl.DateTimeFormat('zh-CN',{dateStyle:'medium',timeStyle:'short'});
export function dateText(value) {const d = new Date(value);return Number.isNaN(d.valueOf()) ? '时间未知' : dt.format(d);}
export async function api(path, data, raw = false) {
  const init = data === undefined ? undefined : {
    method:'POST',headers:{'X-PJ-Local':'1','Content-Type':raw?'application/octet-stream':'application/json'},
    body:raw ? data : JSON.stringify(data)
  };
  let r;
  try {r = await fetch('/api/'+path,init);} catch {throw Error('无法连接本机服务，请确认册间仍在运行。');}
  const type = r.headers.get('content-type') || '';
  const body = type.includes('application/json') ? await r.json() : {};
  if (!r.ok) throw Error(body.error || '请求未完成，请重试。');
  return body;
}
