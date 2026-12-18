<script setup>
import { inject,nextTick,reactive,ref,watch } from 'vue';
import AForm from 'ant-design-vue/es/form';
import AInput from 'ant-design-vue/es/input';
import ASelect from 'ant-design-vue/es/select';
import AButton from 'ant-design-vue/es/button';
import ATag from 'ant-design-vue/es/tag';
import UiPanel from './UiPanel.vue';
import {api,basics} from './model.js';

const FormItem = AForm.Item;
const props = defineProps({project:{type:Object,required:true}});
const emit = defineEmits(['dirty','saved']);
const desk = inject('desk');
const sending = ref(false), altered = ref(false), form = ref(null), fieldErrors = reactive({});
const core = Object.entries(basics).filter(([k]) => k !== 'items');
const lines = [['name','名称'],['quantity','数量'],['unit','单位'],['note','规格 / 范围']];
const types = [{value:'设备',label:'设备'},{value:'服务',label:'服务'}];
let serial = 0;
const model = reactive({
  ...Object.fromEntries(core.map(([k]) => [k,props.project.data[k] || ''])),
  custom:Object.entries(props.project.data.custom || {}).map(([name,value]) => ({id:++serial,name,value})),
  items:(props.project.data.items || []).map(x => ({...x,id:++serial}))
});
const required = (message) => ({required:true, whitespace:true, message, trigger:'blur'});
const rules = {
  name:[required('请填写项目名称')],
  amount:[{trigger:'blur',validator:(_,v) => !v?.trim() || /^\d{1,13}(?:\.\d{1,2})?$/.test(v.trim()) ? Promise.resolve() : Promise.reject('金额需为非负数，最多两位小数')}]
};
watch(model,() => {altered.value = true;emit('dirty',true);},{deep:true,flush:'sync'});
async function focus(id) {await nextTick();document.getElementById(id)?.focus();}
function rows(kind) {
  const id = ++serial;
  if (kind==='custom') {model.custom.push({id,name:'',value:''});focus('custom-'+id);}
  else {model.items.push({id,kind:'设备',name:'',quantity:'',unit:'',note:''});focus('item-'+id+'-name');}
}
function customRule(index) {
  return {trigger:'blur',validator:(_,text) => {
    const n = text?.trim();
    if (!n) return Promise.reject('请填写自定义字段名');
    if (model.custom.some((x,i) => i!==index && x.name.trim()===n)) return Promise.reject('自定义字段名不能重复');
    return Promise.resolve();
  }};
}
const save = desk.run(async () => {
  if (sending.value) return;
  sending.value = true;
  try {
    const data = {
      ...Object.fromEntries(core.map(([k]) => [k,model[k]])),
      custom:Object.fromEntries(model.custom.map(x => [x.name.trim(),x.value])),
      items:model.items.map(({id,...item}) => item),version:props.project.version
    };
    const p = await api('projects'+(props.project.id ? '/'+props.project.id:''),data);
    altered.value = false;emit('saved',p.id);
  } finally {sending.value = false;}
});
function validated(name,passed) {fieldErrors[(Array.isArray(name)?name:[name]).join("_")] = !passed;}
async function failed(error) {
  const fields = error.errorFields?.[0];if (!fields) return;
  await nextTick();
  const id = fields.name.map(String).join('_');fieldErrors[id] = true;
  form.value?.scrollToField(fields.name,{block:'center'});
  const input = document.getElementById('project-form_'+id);
  input?.focus({preventScroll:true});
  desk.notice(fields.errors[0],true);
}
function imeEnter(e) {if (e.key==='Enter' && e.isComposing) e.preventDefault();}
</script>

<template>
  <AForm ref="form" id="project-form" name="project-form" :model="model" :rules="rules" layout="vertical"
    :disabled="sending" @finish="save" @finish-failed="failed" @validate="validated" @keydown.capture="imeEnter">
    <UiPanel title="基础信息" hint="同一份资料只填一次，已生成的历史文件不会被改写。">
      <div class="form-grid">
        <FormItem v-for="[key,title] in core" :key="key" :name="key" :label="title" :class="{'field-name':key==='name'}">
          <AInput v-model:value="model[key]" :aria-label="key==='name' ? title+' *':title"
            :aria-invalid="fieldErrors[key] || undefined" :type="key==='date'?'date':'text'" :inputmode="key==='amount'?'decimal':undefined"/>
        </FormItem>
      </div>
    </UiPanel>
    <UiPanel title="自定义字段" hint="例如合同编号、交付地点。新增字段后可在模板中选择。">
      <div v-for="(row,index) of model.custom" :key="row.id" class="entry is-custom">
        <FormItem :name="['custom',index,'name']" label="自定义字段名" :rules="[customRule(index)]">
          <AInput :id="'custom-'+row.id" v-model:value="row.name" aria-label="自定义字段名" placeholder="例如：交付地点"/>
        </FormItem>
        <FormItem :name="['custom',index,'value']" label="自定义字段值">
          <AInput v-model:value="row.value" aria-label="自定义字段值"/>
        </FormItem>
        <AButton type="text" @click="model.custom.splice(index,1);focus('add-custom')">移除</AButton>
      </div>
      <AButton id="add-custom" @click="rows('custom')">＋ 添加字段</AButton>
    </UiPanel>
    <UiPanel title="设备与服务" hint="为每条明细填写数量、单位、规格或服务范围。">
      <div v-for="(row,index) of model.items" :key="row.id" class="entry">
        <FormItem :name="['items',index,'kind']" label="类别">
          <ASelect v-model:value="row.kind" :options="types" :virtual="false" aria-label="类别"/>
        </FormItem>
        <FormItem v-for="[k,t] of lines" :key="k" :name="['items',index,k]" :label="t"
          :class="{'field-name':k==='note'}" :rules="k==='name'?[required('请填写明细名称')]:[]">
          <AInput :id="'item-'+row.id+'-'+k" v-model:value="row[k]" :aria-label="'明细'+t"/>
        </FormItem>
        <AButton type="text" @click="model.items.splice(index,1);focus('add-item')">移除</AButton>
      </div>
      <AButton id="add-item" @click="rows('items')">＋ 添加明细</AButton>
    </UiPanel>
    <div class="actions form-footer">
      <AButton :loading="sending" html-type="submit" type="primary">保存项目</AButton>
      <ATag v-if="altered" color="warning">有未保存的修改</ATag>
    </div>
  </AForm>
</template>
