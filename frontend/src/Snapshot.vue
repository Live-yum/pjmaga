<script setup>
import ADescriptions from 'ant-design-vue/es/descriptions';
import ATag from 'ant-design-vue/es/tag';
import {basics} from './model.js';
const Item = ADescriptions.Item;
defineProps({snapshot:Object,file:Object,columns:Number});
</script>

<template>
  <section class="snapshot" aria-label="文件快照">
    <h3>文件快照</h3>
    <ADescriptions bordered size="small" :column="columns">
      <Item label="项目版本">{{snapshot.project_version}}</Item>
      <Item label="模板绑定版本">{{snapshot.revision}}</Item>
      <Item label="签名图片"><ATag :color="snapshot.signature_id?'success':'default'">{{snapshot.signature_id?'已插入':'未使用'}}</ATag></Item>
      <Item label="文件 SHA-256" :span="columns"><code>{{file.sha}}</code></Item>
    </ADescriptions>
    <h4>项目资料</h4>
    <ADescriptions size="small" :column="columns">
      <Item v-for="[key,label] in Object.entries(basics).filter(([k])=>k!=='items')" :key="key" :label="label">
        {{snapshot.project_snapshot?.[key] || '未填写'}}
      </Item>
      <Item v-for="[label,value] in Object.entries(snapshot.project_snapshot?.custom || {})" :key="'custom-'+label" :label="label">{{value || '未填写'}}</Item>
    </ADescriptions>
    <template v-if="snapshot.project_snapshot?.items?.length">
      <h4>设备与服务</h4>
      <ul class="item-summary">
        <li v-for="(i,index) in snapshot.project_snapshot.items" :key="index">{{[i.kind+' · '+i.name,[i.quantity,i.unit].filter(Boolean).join(' '),i.note].filter(Boolean).join(' · ')}}</li>
      </ul>
    </template>
  </section>
</template>
