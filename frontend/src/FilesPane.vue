<script setup>
import {computed,defineAsyncComponent,inject,ref,shallowRef,watch,onBeforeUnmount} from 'vue';
import AButton from 'ant-design-vue/es/button';
import AForm from 'ant-design-vue/es/form';
import AInput from 'ant-design-vue/es/input';
import ASelect from 'ant-design-vue/es/select';
import AUpload from 'ant-design-vue/es/upload';
import ATag from 'ant-design-vue/es/tag';
import AEmpty from 'ant-design-vue/es/empty';
import UiPanel from './UiPanel.vue';
import {api,tabs,kinds,fileUrl,dateText} from './model.js';

const ATable = defineAsyncComponent(() => import('ant-design-vue/es/table'));
const Snapshot = defineAsyncComponent(() => import('./Snapshot.vue'));
const FormItem = AForm.Item, formModel = {};
const props = defineProps({project:{type:Object,required:true},kind:{type:String,required:true}});
const emit = defineEmits(['bind']);
const desk = inject('desk');
const files = shallowRef([]), loading = ref(false), saving = ref(false), offset = ref(0), more = ref(false);
const picked = shallowRef(null), category = ref(''), table = ref(null);
const reveal = ref(false), find = ref(''), choices = shallowRef([]), selected = ref(), reuseOffset = ref(0), reuseMore = ref(false), reusing = ref(false);
const detail = shallowRef(null);
let listRequest = 0, reuseRequest = 0, detailRequest = 0, alive = true;
onBeforeUnmount(() => {alive = false;});
const page = computed(() => kinds[props.kind]);
const columns = computed(() => desk.compact.value ? [{title:'文件与操作',key:'file'}] : [
  {title:'文件名称',key:'file'},{title:'分类',key:'category',width:142},{title:'保存时间',key:'date',width:182},{title:'操作',key:'actions',width:260}
]);
const customRow = () => ({'data-testid':'file-row'});
const accept = computed(() => props.kind==='template'?'.docx,.xlsx':props.kind==='signature'?'.png':undefined);
function choose(file) {picked.value = file;return false;}
const load = desk.run(async (at = 0) => {
  const id = ++listRequest;loading.value = true;
  try {
    const r = await api('projects/'+props.project.id+'/files?kind='+props.kind+'&offset='+at);
    if (!alive || id!==listRequest) return;
    files.value = r.rows;offset.value = at;more.value = r.more;
    if (!r.rows.some(f => f.id===detail.value?.file.id)) detail.value = null;
  } finally {if (id===listRequest) loading.value = false;}
});
watch(() => props.kind,() => load(),{immediate:true});
const upload = desk.run(async () => {
  const file = picked.value;
  if (!file) throw Error('请先选择文件');
  if (saving.value) return;
  saving.value = true;
  try {
    await api('projects/'+props.project.id+'/files?kind='+props.kind+'&name='+encodeURIComponent(file.name)+'&category='+encodeURIComponent(category.value || tabs[props.kind]),file,true);
    if (alive) {picked.value = null;category.value = '';await load();desk.notice('上传成功');}
  } finally {saving.value = false;}
});
const remove = desk.run(async file => {
  if (!await desk.ask({title:'删除本地文件？',body:'「'+file.name+'」将从本地删除。已经生成的快照不会改变。',action:'删除文件'})) return;
  await api('files/'+file.id+'/remove',{});
  if (alive) {await load(offset.value);if (!files.value.length && offset.value) await load(Math.max(0,offset.value-50));desk.notice('本地文件已删除');}
});
const expand = desk.run(async file => {
  const id = ++detailRequest;
  if (detail.value?.file.id===file.id) {detail.value = null;return;}
  const info = await api('files/'+file.id+'/info');
  if (alive && id===detailRequest) detail.value = {file,info};
});
const getChoices = desk.run(async (at = 0) => {
  const id = ++reuseRequest;
  const r = await api('templates?exclude='+props.project.id+'&q='+encodeURIComponent(find.value)+'&offset='+at);
  if (!alive || id!==reuseRequest) return;
  choices.value = r.rows.map(x => ({value:x.id,label:x.project_name+' · '+x.name}));
  selected.value = choices.value[0]?.value;reuseOffset.value = at;reuseMore.value = r.more;
});
function toggleReuse() {reveal.value = !reveal.value;if (reveal.value) getChoices();else reuseRequest++;}
const reuse = desk.run(async () => {
  if (!selected.value || reusing.value) return;
  reusing.value = true;
  try {
    await api('projects/'+props.project.id+'/reuse',{template:selected.value});
    if (alive) {reveal.value = false;await load();desk.notice('已复制母版和绑定，请核对本项目字段后生成');}
  } finally {reusing.value = false;}
});
</script>

<template>
  <UiPanel v-if="kind!=='export'" :title="page.title" :hint="page.hint">
    <AForm :model="formModel" layout="vertical" :disabled="saving" @finish="upload">
      <div class="upload-grid">
        <FormItem label="选择本地文件">
          <AUpload :accept="accept" :before-upload="choose" :show-upload-list="false" :file-list="[]">
            <AButton>选择本地文件</AButton>
          </AUpload>
          <span class="file-chosen" role="status">{{picked?.name || '尚未选择文件'}}</span>
        </FormItem>
        <FormItem v-if="kind==='material'" label="材料分类">
          <AInput v-model:value="category" aria-label="材料分类" placeholder="例如：甲方来件 / 设备验收"/>
        </FormItem>
      </div>
      <AButton type="primary" html-type="submit" :loading="saving">上传并保存</AButton>
    </AForm>
    <div v-if="kind==='template'" class="hint">
      <strong>初次使用？可下载示例母版。</strong>
      <div class="actions">
        <AButton href="/examples/delivery.docx" download="delivery.docx">示例 Word 交付确认单</AButton>
        <AButton href="/examples/quote.xlsx" download="quote.xlsx">示例 Excel 报价确认</AButton>
      </div>
      <small>同名基础字段可自动匹配，签名和手写处需要确认绑定。</small>
    </div>
  </UiPanel>
  <UiPanel v-if="kind==='template'" title="复用已绑定模板" hint="只复制母版和字段绑定，不带来源项目的资料、签名或成品。">
    <AButton :aria-expanded="reveal" aria-controls="reuse-chooser" @click="toggleReuse">从其他项目选择</AButton>
    <div v-if="reveal" id="reuse-chooser" class="reuse">
      <AForm :model="formModel" layout="vertical" @finish="getChoices()">
        <div class="controls">
          <FormItem label="查找可复用模板"><AInput v-model:value="find" aria-label="查找可复用模板" placeholder="输入模板名或项目名"/></FormItem>
          <AButton html-type="submit">查找</AButton>
        </div>
      </AForm>
      <div v-if="choices.length" class="controls">
        <div class="stack"><label for="reuse-selected">选择可复用模板</label>
          <ASelect id="reuse-selected" v-model:value="selected" :options="choices" :virtual="false" aria-label="选择可复用模板"/>
        </div>
        <AButton type="primary" :loading="reusing" @click="reuse">复制到本项目</AButton>
      </div>
      <p v-else class="muted">没有匹配的其他项目模板。</p>
      <div class="actions paged">
        <AButton v-if="reuseOffset" @click="getChoices(reuseOffset-50)">上一页模板</AButton>
        <AButton v-if="reuseMore" @click="getChoices(reuseOffset+50)">下一页模板</AButton>
      </div>
    </div>
  </UiPanel>
  <UiPanel :title="tabs[kind]" :hint="kind==='export' ? page.hint : undefined">
    <ATable ref="table" :columns="columns" :data-source="files" :pagination="false" :loading="loading"
      :custom-row="customRow" row-key="id" size="middle" table-layout="fixed">
      <template #emptyText><AEmpty :description="page.empty"/></template>
      <template #bodyCell="{column,record}">
        <div v-if="column.key==='file'" class="file-info">
          <strong>{{record.name}}</strong>
          <small>{{Math.ceil(record.bytes/1024)}} KiB</small>
          <div v-if="desk.compact.value" class="file-meta"><ATag>{{record.category}}</ATag><span>{{dateText(record.created)}}</span></div>
        </div>
        <ATag v-if="column.key==='category'">{{record.category}}</ATag>
        <time v-if="column.key==='date'" :datetime="record.created">{{dateText(record.created)}}</time>
        <div v-if="column.key==='actions' || desk.compact.value" class="actions file-actions">
          <AButton v-if="kind==='template'" type="primary" ghost @click="emit('bind',record)">绑定与生成</AButton>
          <AButton :href="fileUrl(record)" :download="record.name">下载</AButton>
          <AButton v-if="kind==='export'" type="text" :aria-expanded="detail?.file.id===record.id" @click="expand(record)">快照详情</AButton>
          <AButton v-if="kind==='material' || kind==='signature'" danger type="text" @click="remove(record)">删除</AButton>
        </div>
      </template>
    </ATable>
    <div class="actions paged">
      <AButton v-if="offset" @click="load(offset-50)">上一页</AButton>
      <AButton v-if="more" @click="load(offset+50)">下一页</AButton>
    </div>
    <Snapshot v-if="detail" :snapshot="detail.info" :file="detail.file" :columns="desk.compact.value ? 1:3"/>
  </UiPanel>
</template>
