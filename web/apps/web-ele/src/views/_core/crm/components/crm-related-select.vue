<script lang="ts" setup>
import type { Client } from '#/api/core/erp-base';

import { onMounted, ref, watch } from 'vue';

import { ElOption, ElSelect } from 'element-plus';

import { getAllClientApi } from '#/api/core/erp-base';
import {
  getCrmLeadListApi,
  getCrmOpportunityListApi,
} from '#/api/core/crm';

defineOptions({ name: 'CrmRelatedSelect' });

const model = defineModel<string>({ default: '' });

const props = withDefaults(
  defineProps<{
    relatedType?: string;
    placeholder?: string;
    clearable?: boolean;
  }>(),
  {
    relatedType: 'client',
    placeholder: '请选择关联对象',
    clearable: true,
  },
);

const options = ref<{ label: string; value: string }[]>([]);
const loading = ref(false);

function clientLabel(c: Client) {
  return [c.name, c.number, c.phone || c.mobile].filter(Boolean).join(' / ');
}

async function loadOptions() {
  loading.value = true;
  try {
    const type = props.relatedType || 'client';
    if (type === 'lead') {
      const res = await getCrmLeadListApi({ page: 1, pageSize: 500, status: 'open' });
      options.value = (res.items || []).map((item) => ({
        value: String(item.id),
        label: [item.name, item.company, item.phone].filter(Boolean).join(' / '),
      }));
    } else if (type === 'opportunity') {
      const res = await getCrmOpportunityListApi({
        page: 1,
        pageSize: 500,
        status: 'open',
      });
      options.value = (res.items || []).map((item) => ({
        value: String(item.id),
        label: [item.name, item.client_name].filter(Boolean).join(' / '),
      }));
    } else {
      const clients = await getAllClientApi();
      options.value = (clients || []).map((c) => ({
        value: String(c.id),
        label: clientLabel(c),
      }));
    }
  } catch {
    options.value = [];
  } finally {
    loading.value = false;
  }
}

watch(
  () => props.relatedType,
  async () => {
    model.value = '';
    await loadOptions();
  },
);

onMounted(loadOptions);
</script>

<template>
  <ElSelect
    v-model="model"
    filterable
    :clearable="clearable"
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
