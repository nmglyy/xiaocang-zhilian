<script lang="ts" setup>
import { onMounted, ref } from 'vue';

import { ElTable, ElTableColumn } from 'element-plus';

import { portalPayableListApi } from '#/api/core/portal';

defineOptions({ name: 'PortalPayable' });

const rows = ref<any[]>([]);
const loading = ref(false);

onMounted(async () => {
  loading.value = true;
  try {
    rows.value = await portalPayableListApi();
  } finally {
    loading.value = false;
  }
});
</script>

<template>
  <div>
    <h2 class="page-title">应付对账</h2>
    <p class="hint">只读未结应付明细，如有异议请联系采购/财务。</p>
    <ElTable v-loading="loading" :data="rows" border stripe>
      <ElTableColumn prop="number" label="单据号" min-width="140" />
      <ElTableColumn prop="item_type" label="类型" width="100" />
      <ElTableColumn prop="biz_date" label="业务日期" width="120" />
      <ElTableColumn prop="original_amount" label="原金额" width="120" />
      <ElTableColumn prop="settled_amount" label="已结" width="120" />
      <ElTableColumn prop="open_amount" label="未结" width="120" />
    </ElTable>
  </div>
</template>

<style scoped>
.page-title {
  margin: 0 0 8px;
  font-size: 22px;
}
.hint {
  margin: 0 0 16px;
  color: #5a6b62;
  font-size: 13px;
}
</style>
