<script setup>
import { nextTick,onMounted,ref } from 'vue';
import AModal from 'ant-design-vue/es/modal';
import AButton from 'ant-design-vue/es/button';
defineProps({details:{type:Object,required:true}});
const emit = defineEmits(['result']);
const cancel = ref(null);
onMounted(async () => {
  await nextTick();
  requestAnimationFrame(() => cancel.value?.$el?.focus());
});
</script>

<template>
  <AModal :open="true" :title="details.title" :closable="false" :mask-closable="false"
    :get-container="false" :focus-trigger-after-close="false" :transition-name="''" :mask-transition-name="''"
    centered :width="460" @cancel="emit('result',false)">
    <p class="confirm-copy">{{ details.body }}</p>
    <template #footer>
      <AButton ref="cancel" @click="emit('result',false)">取消</AButton>
      <AButton type="primary" danger @click="emit('result',true)">{{details.action}}</AButton>
    </template>
  </AModal>
</template>
