<template>
  <div class="tabs" style="margin-bottom: 12px;">
    <button
      v-for="t in tabs"
      :key="t.key"
      class="tab"
      :class="{ active: t.key === activeKey }"
      @click="$emit('select', t.key)"
    >
      {{ t.label }}
    </button>
  </div>
</template>

<script setup>
defineProps({
  activeKey: { type: String, required: true },
  tabs: { type: Array, required: true },
});

defineEmits(["select"]);
</script>
