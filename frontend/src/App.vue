<script setup>
import { computed, defineAsyncComponent, nextTick, onMounted, onUnmounted, provide, ref, shallowRef, watch } from 'vue';
import AConfigProvider from 'ant-design-vue/es/config-provider';
import AButton from 'ant-design-vue/es/button';
import AInput from 'ant-design-vue/es/input';
import ATag from 'ant-design-vue/es/tag';
import AAlert from 'ant-design-vue/es/alert';
import zhCN from 'ant-design-vue/es/locale/zh_CN';
import { api,tabs } from './model.js';

const ProjectForm = defineAsyncComponent(() => import('./ProjectForm.vue'));
const FilesPane = defineAsyncComponent(() => import('./FilesPane.vue'));
const BindPane = defineAsyncComponent(() => import('./BindPane.vue'));
const ConfirmBox = defineAsyncComponent(() => import('./ConfirmBox.vue'));
const theme = {token:{
  colorPrimary:'#1a624b', colorText:'#202f29', colorTextSecondary:'#52635a', colorBorder:'#9aac9f',
  colorBgContainer:'#fff', colorError:'#a32b29', borderRadius:8, controlHeight:44, fontSize:15,
  fontFamily:'system-ui, -apple-system, "Segoe UI", "PingFang SC", "Microsoft YaHei", "Noto Sans CJK SC", sans-serif'
}, components:{Table:{headerBg:'#f5f7f3', rowHoverBg:'#f9fbf8'},Modal:{titleFontSize:20}}};
const nav = Object.entries(tabs);
const current = shallowRef(null), section = ref('base'), binding = shallowRef(null), view = ref(0);
const dirty = ref(false), query = ref(''), dockOpen = ref(false), entries = shallowRef([]), skip = ref(0), more = ref(false);
const status = ref(''), statusKind = ref('success'), confirm = shallowRef(null), heading = ref(null), search = ref(null);
const screen = matchMedia('(max-width: 760px)'), smallTable = matchMedia('(max-width: 1050px)');
const mobile = ref(screen.matches), compact = ref(smallTable.matches);
const activeId = computed(() => current.value?.id);
let feedback, searchDelay, revision = 0, loadSequence = 0, settleRequest;
const showNotice = (text, error = false) => {
  clearTimeout(feedback);status.value = text;statusKind.value = error?'error':'success';
  if (text) feedback = setTimeout(() => {status.value = '';},error ? 10000 : 3400);
};
function run(fn) {return async (...args) => {try {return await fn(...args);} catch(e) {showNotice(e.message,true);}};}
function ask(details) {
  if (settleRequest) return Promise.resolve(false);
  const trigger = document.activeElement;
  confirm.value = details;
  return new Promise(resolve => {settleRequest = {trigger,resolve};});
}
async function settle(accepted) {
  if (!settleRequest) return;
  const target = settleRequest;settleRequest = undefined;confirm.value = null;
  await nextTick();
  if (!accepted && target.trigger?.isConnected) target.trigger.focus({preventScroll:true});
  target.resolve(accepted);
}
async function leave() {
  if (dirty.value && !await ask({title:'放弃未保存的修改？',body:'离开后，本次未保存的内容将不会保留。',action:'放弃修改'})) return false;
  dirty.value = false;return true;
}
async function focusTitle() {
  await nextTick();window.scrollTo(0,0);heading.value?.focus({preventScroll:true});
}
async function toggleDock() {
  dockOpen.value = !dockOpen.value;
  if (dockOpen.value) {await nextTick();search.value?.focus();}
}
const getProjects = run(async () => {
  const seq = ++loadSequence, q = query.value;
  const p = await api('projects?q='+encodeURIComponent(q)+'&offset='+skip.value);
  if (seq !== loadSequence || q !== query.value) return;
  entries.value = p.rows;more.value = p.more;
});
watch(query, () => {
  skip.value = 0;++loadSequence;clearTimeout(searchDelay);searchDelay = setTimeout(getProjects,150);
});
async function projectPage(direction) {
  skip.value = Math.max(0,skip.value + direction*50);await getProjects();search.value?.focus();
}
const openProject = run(async (id, force = false) => {
  if (!force && !await leave()) return;
  const seq = ++revision, p = await api('projects/'+id);
  if (seq !== revision) return;
  current.value = p;section.value = 'base';binding.value = null;view.value++;
  dockOpen.value = false;await focusTitle();await getProjects();
});
const newProject = run(async () => {
  if (!await leave()) return;
  ++revision;current.value = {id:null,data:{custom:{},items:[]},version:0};section.value = 'base';binding.value = null;
  view.value++;dockOpen.value = false;await focusTitle();
});
const go = run(async key => {
  if (key === section.value || !await leave()) return;
  ++revision;section.value = key;binding.value = null;view.value++;
  showNotice('');await focusTitle();
});
const openBinding = run(async file => {
  if (!await leave()) return;
  binding.value = file;showNotice('');await focusTitle();
});
const closeBinding = run(async () => {
  if (!await leave()) return;
  binding.value = null;section.value = 'template';showNotice('');view.value++;await focusTitle();
});
const saved = run(async id => {dirty.value = false;await openProject(id,true);showNotice('项目已保存');});
function handleUnload(e) {if (dirty.value) {e.preventDefault();e.returnValue='';}}
function resize() {
  mobile.value = screen.matches;compact.value=smallTable.matches;
  if (mobile.value && document.querySelector('#project-dock')?.contains(document.activeElement)) dockOpen.value = true;
}
provide('desk',{ask,notice:showNotice,run,mobile,compact});
onMounted(() => {screen.addEventListener('change',resize);smallTable.addEventListener('change',resize);window.addEventListener('beforeunload',handleUnload);getProjects();});
onUnmounted(() => {screen.removeEventListener('change',resize);smallTable.removeEventListener('change',resize);window.removeEventListener('beforeunload',handleUnload);clearTimeout(searchDelay);clearTimeout(feedback);});
</script>

<template>
  <AConfigProvider :locale="zhCN" :theme="theme" :auto-insert-space-in-button="false">
    <a class="skip" href="#main">跳到主要内容</a>
    <header class="page-edge">
      <div class="header-inner">
        <div class="brand"><span class="monogram" aria-hidden="true">册</span><div><strong>册间</strong><small>离线项目台账</small></div></div>
        <ATag color="success" class="local"><span aria-hidden="true">●</span> 本机离线</ATag>
      </div>
    </header>
    <div class="workspace">
      <aside aria-label="项目台账">
        <div class="rail-heading">
          <h2>项目台账</h2>
          <div class="rail-actions">
            <AButton v-if="mobile" type="text" :aria-expanded="dockOpen" aria-controls="project-dock" @click="toggleDock">项目列表</AButton>
            <AButton type="primary" ghost @click="newProject">＋ 新建</AButton>
          </div>
        </div>
        <div v-show="!mobile || dockOpen" id="project-dock">
          <label class="field-label" for="project-search">查找项目</label>
          <AInput ref="search" id="project-search" v-model:value="query" placeholder="按项目名称查找" allow-clear aria-label="查找项目"/>
          <nav class="projects" aria-label="项目">
            <AButton v-for="p in entries" :key="p.id" type="text" block class="project-link" :aria-current="activeId === p.id ? 'page' : undefined" @click="openProject(p.id)">{{ p.name }}</AButton>
            <p v-if="!entries.length" class="muted">{{query ? '没有匹配的项目。':'还没有项目。'}}</p>
          </nav>
          <div class="actions compact">
            <AButton v-if="skip" @click="projectPage(-1)">上一页</AButton><AButton v-if="more" @click="projectPage(1)">下一页</AButton>
          </div>
        </div>
        <p class="rail-foot">资料保存在本机，不会上传云端。</p>
      </aside>
      <main id="main" tabindex="-1">
        <template v-if="!current">
          <section class="hero">
            <p class="eyebrow">本地项目工作区</p>
            <h1>一份台账，多种交付。</h1>
            <p>集中整理甲乙方资料、设备和服务。绑定自己的 Word 或 Excel 母版，生成归档文件，原件不变。</p>
            <AButton size="large" @click="newProject">新建第一个项目</AButton>
          </section>
          <h2 class="guide-title">从建档到交付</h2>
          <div class="guide-grid">
            <article v-for="[n,t,d] in [['01','建立台账','把项目资料录入一次。'],['02','绑定模板','用字段填充、签名或保留手写。'],['03','出件归档','生成独立文件，保留历史版本。']]" :key="n">
              <span>{{n}}</span><h3>{{t}}</h3><p>{{d}}</p>
            </article>
          </div>
        </template>
        <template v-else>
          <div class="titlebar">
            <div><p class="eyebrow">{{binding ? '模板工作区':'项目档案'}}</p>
            <h1 ref="heading" tabindex="-1">{{binding?.name || current.data.name || '新建项目'}}</h1></div>
            <AButton v-if="binding" @click="closeBinding">返回模板列表</AButton>
            <ATag v-else>{{current.id ? '台账版本 '+current.version:'尚未保存'}}</ATag>
          </div>
          <nav v-if="current.id && !binding" class="project-nav" aria-label="项目页面">
            <AButton v-for="[key,title] in nav" :key="key" :type="section===key ? 'primary':'text'" :ghost="section===key" :aria-current="section===key ? 'page':undefined" @click="go(key)">{{title}}</AButton>
          </nav>
          <BindPane v-if="binding" :key="binding.id" :file="binding" :project="current" @dirty="dirty = $event"/>
          <ProjectForm v-else-if="section==='base'" :key="view" :project="current" @dirty="dirty = $event" @saved="saved"/>
          <FilesPane v-else :key="view" :project="current" :kind="section" @bind="openBinding"/>
        </template>
      </main>
    </div>
    <div class="feedback" role="status" aria-live="polite" aria-atomic="true">
      <AAlert v-if="status" :type="statusKind" :message="status" show-icon />
    </div>
    <ConfirmBox v-if="confirm" :details="confirm" @result="settle"/>
  </AConfigProvider>
</template>
