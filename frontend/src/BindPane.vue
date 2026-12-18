<script setup>
import {computed,defineAsyncComponent,inject,nextTick,onBeforeUnmount,ref,shallowRef,watch} from 'vue';
import AButton from 'ant-design-vue/es/button';
import AInput from 'ant-design-vue/es/input';
import ASelect from 'ant-design-vue/es/select';
import AForm from 'ant-design-vue/es/form';
import ACheckbox from 'ant-design-vue/es/checkbox';
import AAlert from 'ant-design-vue/es/alert';
import ATag from 'ant-design-vue/es/tag';
import ASpin from 'ant-design-vue/es/spin';
import UiPanel from './UiPanel.vue';
import {api,basics,fileUrl} from './model.js';

const ATable = defineAsyncComponent(() => import('ant-design-vue/es/table'));
const FormItem = AForm.Item, formModel = {};
const props = defineProps({file:{type:Object,required:true},project:{type:Object,required:true}});
const emit = defineEmits(['dirty']);
const desk = inject('desk');
const meta = shallowRef(null), rows = ref([]), signatureOptions = shallowRef([]);
const position = ref(), sheet = ref(), addr = ref(''), signature = ref(), consent = ref(false), result = shallowRef(null);
const working = ref(''), invalid = ref(), positionInput = ref(null), consentInput = ref(null), selectIds = new Map();
let alive = true, serial = 0, savedPlan = Object.create(null), revision;
onBeforeUnmount(() => {alive = false;});
const columns = computed(() => desk.compact.value?[{title:'模板位置和绑定字段',key:'mobile'}]:[
  {title:'模板位置',key:'position'},{title:'绑定字段',key:'field'},{title:'操作',key:'action',width:112}
]);
const rowProps = () => ({'data-testid':'binding-row'});
const choices = computed(() => [
  ...Object.entries(basics),...Object.keys(props.project.data.custom || {}).map(k=>[k,k]),
  ['@blank','留给手写（下划线）'],['@signature','签名图片（可选）']
].map(([value,label])=>({value,label})));
const positionOptions = computed(() => (meta.value?.positions || []).map(x=>({value:x.key,label:x.label})));
const sheetOptions = computed(() => (meta.value?.sheets || []).map(x=>({value:x.part,label:x.name})));
watch(signature,() => {consent.value = false;});
const init = desk.run(async () => {
  const m = await api('files/'+props.file.id+'/info'), sigs = [];
  for (let offset = 0;;offset += 50) {
    if (!alive) return;
    const sr = await api('projects/'+props.project.id+'/files?kind=signature&offset='+offset);
    sigs.push(...sr.rows);if (!sr.more) break;
  }
  if (!alive) return;
  revision = m.revision;savedPlan = Object.assign(Object.create(null),m.plan);
  meta.value = m.catalog;sheet.value = m.catalog.sheets[0]?.part;
  signatureOptions.value = [{value:'',label:'不使用签名，留给手写'},...sigs.map(f=>({value:f.id,label:f.name}))];
  signature.value = '';
  for (const [k,count] of Object.entries(m.catalog.markers)) {
    const value = savedPlan['mark:'+k] || choices.value.find(o=>o.value===k || o.label===k)?.value;
    add('mark:'+k,'{{'+k+'}} × '+count,true,value);
  }
  for (const key of Object.keys(savedPlan).filter(k=>k.startsWith('pos:'))) {
    const label = m.catalog.positions.find(x=>x.key===key)?.label || formatPosition(key);
    add(key,label,false,savedPlan[key]);
  }
});
function formatPosition(key) {
  const parsed = /^pos:(.*)!([^!]*)$/.exec(key);
  if (!parsed) return key.slice(4);
  const sh = sheetOptions.value.find(x=>x.value===parsed[1]);
  return (sh?.label || parsed[1])+'!'+parsed[2];
}
function add(key,label,required,value) {
  let row = rows.value.find(x=>x.key===key);
  if (!row) {
    if (value && !choices.value.some(o=>o.value===value)) value = undefined;
    rows.value.push({key,label,required,value,id:++serial});
    row = rows.value.at(-1);
  }
  return row;
}
function change() {invalid.value = undefined;emit('dirty',true);}
function refFor(key,c) {if (c) selectIds.set(key,c);else selectIds.delete(key);}
const appendPosition = desk.run(async (type) => {
  let key = position.value, label = positionOptions.value.find(o=>o.value===key)?.label;
  if (type==='sheet') {
    const a = addr.value.trim().toUpperCase();
    if (!sheet.value || !/^[A-Z]{1,3}[1-9]\d{0,6}$/.test(a)) throw Error('请输入有效的单元格');
    key = 'pos:'+sheet.value+'!'+a;label = formatPosition(key);
  }
  if (!key) {positionInput.value?.focus();throw Error('请选择段落或单元格');}
  add(key,label,false,savedPlan[key]);change();await nextTick();selectIds.get(key)?.focus();
});
async function remove(row) {
  rows.value = rows.value.filter(x=>x.key!==row.key);change();await nextTick();positionInput.value?.focus();
}
async function save() {
  const plan = Object.create(null);
  for (const row of rows.value) {
    if (!row.value) {
      invalid.value = row.key;
      selectIds.get(row.key)?.focus();
      throw Error('请为每个位置选择字段或留白');
    }
    plan[row.key] = row.value;
  }
  if (!Object.keys(plan).length) throw Error('请至少绑定一个标记或位置');
  if (Object.keys(plan).length!==Object.keys(savedPlan).length || Object.entries(plan).some(([k,v])=>savedPlan[k]!==v)) {
    const r = await api('files/'+props.file.id+'/bind',{plan,revision});revision = r.revision;savedPlan = plan;
  }
  if (alive) emit('dirty',false);
}
const finish = desk.run(async (mode) => {
  if (working.value) return;
  const use = signature.value || null, confirmation = consent.value;
  if (mode==='generate' && use && !confirmation) {consentInput.value?.focus();throw Error('请先确认本次签名授权');}
  working.value = mode;
  try {
    await save();
    if (!alive) return;
    if (mode==='save') {desk.notice('字段绑定已保存');return;}
    const output = await api('files/'+props.file.id+'/generate',{revision,version:props.project.version,signature:use,consent:confirmation});
    if (alive) {result.value = output;signature.value = '';consent.value = false;desk.notice('生成成功，可下载文件');}
  } finally {working.value = '';}
});
const ready = ref(false);
init().finally(() => {ready.value=true;});
</script>

<template>
  <div v-if="!ready" class="progress"><ASpin tip="正在读取模板…"/></div>
  <div v-else-if="!meta"><AAlert type="error" message="无法读取模板，请返回模板列表重试。" show-icon/></div>
  <template v-else>
    <UiPanel title="字段绑定" hint="标记可以复用；手写位置会保留下划线。签名标记应单独占用一个段落或单元格。">
      <AForm :model="formModel" layout="vertical" :disabled="!!working" @finish="finish('save')">
        <ATable :columns="columns" :data-source="rows" :pagination="false" row-key="key"
          :custom-row="rowProps" size="middle" table-layout="fixed">
          <template #emptyText>没有检测到 <code v-pre>{{标记}}</code>，请直接选择模板位置。</template>
          <template #bodyCell="{column,record}">
            <label v-if="column.key==='position' || column.key==='mobile'" :for="'binding-input-'+record.id" class="binding-position">{{record.label}}<span class="sr-only"> 对应字段</span></label>
            <ASelect v-if="column.key==='field' || column.key==='mobile'" :ref="c=>refFor(record.key,c)"
              :id="'binding-input-'+record.id" v-model:value="record.value" :status="invalid===record.key?'error':undefined"
              :options="choices" :virtual="false" :aria-label="record.label+' 对应字段'" placeholder="请选择字段"
              class="binding-select" @change="change"/>
            <AButton v-if="!record.required && (column.key==='action' || column.key==='mobile')" type="text" @click="remove(record)">移除绑定</AButton>
          </template>
        </ATable>
        <div class="tools">
          <div class="controls">
            <FormItem label="模板位置" html-for="binding-position">
              <ASelect id="binding-position" ref="positionInput" v-model:value="position" :options="positionOptions" :virtual="false" aria-label="模板位置" placeholder="选择段落或单元格"/>
            </FormItem>
            <AButton @click="appendPosition('position')">绑定所选位置</AButton>
          </div>
          <small v-if="meta.positions_truncated">这里只显示前 250 个位置；其他位置可在 Office 添加标记后重新上传。</small>
          <div v-if="sheetOptions.length" class="controls">
            <FormItem label="工作表" html-for="binding-sheet"><ASelect id="binding-sheet" v-model:value="sheet" :options="sheetOptions" :virtual="false" aria-label="工作表"/></FormItem>
            <FormItem label="目标单元格" html-for="binding-coordinate"><AInput id="binding-coordinate" v-model:value="addr" aria-label="目标单元格" placeholder="例如 B12"/></FormItem>
            <AButton @click="appendPosition('sheet')">绑定单元格</AButton>
          </div>
        </div>
        <div class="actions paged"><AButton type="primary" ghost html-type="submit" :loading="working==='save'">保存绑定</AButton></div>
      </AForm>
    </UiPanel>
    <UiPanel title="生成项目文件" hint="不选签名就留给手写。文件归档，记录当时的项目版本与哈希。">
      <AForm :model="formModel" layout="vertical" :disabled="!!working" @finish="finish('generate')">
        <div class="form-grid signature-grid">
          <FormItem label="本次签名" html-for="generation-signature"><ASelect id="generation-signature" v-model:value="signature" :options="signatureOptions" :virtual="false" aria-label="本次签名"/></FormItem>
          <FormItem class="consent"><ACheckbox ref="consentInput" v-model:checked="consent" :disabled="!signature">我有权在这份文件中使用所选签名</ACheckbox></FormItem>
        </div>
        <AButton type="primary" html-type="submit" :loading="working==='generate'">生成并归档</AButton>
      </AForm>
      <div v-if="result" class="hint result">
        <ATag color="success">已归档</ATag><strong>{{result.name}}</strong>
        <AButton :href="fileUrl(result)" :download="result.name">下载</AButton>
      </div>
    </UiPanel>
  </template>
</template>
