<script lang="ts" setup>
import type { Client } from '#/api/core/erp-base';

import { onMounted, ref } from 'vue';

import { ElOption, ElSelect } from 'element-plus';

import { getAllClientApi } from '#/api/core/erp-base';

defineOptions({ name: 'CrmClientSelect' });

const model = defineModel<string>({ default: '' });

withDefaults(
  defineProps<{
    placeholder?: string;
    clearable?: boolean;
    disabled?: boolean;
  }>(),
  {
    placeholder: '请选择客户（可搜索名称/编号/电话）',
    clearable: true,
    disabled: false,
  },
);

const options = ref<{ label: string; value: string }[]>([]);
const loading = ref(false);

function formatLabel(c: Client) {
  return [c.name, c.number, c.phone || c.mobile].filter(Boolean).join(' / ');
}

async function loadOptions() {
  loading.value = true;
  try {
    const clients = await getAllClientApi();
    options.value = (clients || []).map((c) => ({
      value: String(c.id),
      label: formatLabel(c),
    }));
  } catch {
    options.value = [];
  } finally {
    loading.value = false;
  }
}

onMounted(loadOptions);

defineExpose({ reload: loadOptions });
</script>

<template>
  <ElSelect
    v-model="model"
    filterable
    :clearable="clearable"
    :disabled="disabled"
    :loading="loading"
    :placeholder="placeholder"
    style="width: 100%"
  >
    <ElOption
      v-for="item in options"
      :key="item.value"
      :label="item.label"
      :value="item.value"
    />
  </ElSelect>
</template>
