<script setup>
defineProps({title:String, hint:String});
</script>

<template>
  <section class="panel">
    <div class="panel-heading">
      <h2>{{ title }}</h2>
      <p v-if="hint" class="muted">{{ hint }}</p>
    </div>
    <slot />
  </section>
</template>
