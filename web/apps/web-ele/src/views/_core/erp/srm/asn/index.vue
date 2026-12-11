<script lang="ts" setup>
import { onMounted, ref } from 'vue';

import { Page } from '@vben/common-ui';

import {
  ElButton,
  ElMessage,
  ElMessageBox,
  ElOption,
  ElSelect,
  ElTable,
  ElTableColumn,
  ElTag,
} from 'element-plus';

import {
  acceptSrmAsnApi,
  listSrmAsnApi,
  rejectSrmAsnApi,
} from '#/api/core/portal';

defineOptions({ name: 'ErpSrmAsn' });

const rows = ref<any[]>([]);
const loading = ref(false);
const status = ref('submitted');

async function load() {
  loading.value = true;
  try {
    rows.value = await listSrmAsnApi(status.value || undefined);
  } finally {
    loading.value = false;
  }
}

async function accept(row: any) {
  const res = await acceptSrmAsnApi(row.id);
  ElMessage.success(`已接受，入库草稿 ${res.purchase_in_number || res.purchase_in_id}`);
  await load();
}

async function reject(row: any) {
  const { value } = await ElMessageBox.prompt('拒绝原因', '拒绝预报', {
    inputPlaceholder: '原因',
  });
  await rejectSrmAsnApi(row.id, value);
  ElMessage.success('已拒绝');
  await load();
}

onMounted(load);
</script>

<template>
  <Page description="接受后生成采购入库草稿，不直接过账" title="到货预报">
    <div class="toolbar">
      <ElSelect v-model="status" clearable style="width: 160px" @change="load">
        <ElOption label="已提交" value="submitted" />
        <ElOption label="已接受" value="accepted" />
        <ElOption label="已拒绝" value="rejected" />
        <ElOption label="草稿" value="draft" />
      </ElSelect>
      <ElButton @click="load">刷新</ElButton>
    </div>
    <ElTable v-loading="loading" :data="rows" border stripe>
      <ElTableColumn prop="number" label="预报单号" min-width="140" />
      <ElTableColumn prop="supplier_name" label="供应商" min-width="140" />
      <ElTableColumn prop="purchase_order_number" label="采购订单" min-width="140" />
      <ElTableColumn prop="expected_date" label="预计到货" width="120" />
      <ElTableColumn prop="status" label="状态" width="100">
        <template #default="{ row }">
          <ElTag size="small">{{ row.status }}</ElTag>
        </template>
      </ElTableColumn>
      <ElTableColumn prop="purchase_in_id" label="入库草稿" width="120" />
      <ElTableColumn label="操作" width="180" fixed="right">
        <template #default="{ row }">
          <template v-if="row.status === 'submitted'">
            <ElButton link type="primary" @click="accept(row)">接受</ElButton>
            <ElButton link type="danger" @click="reject(row)">拒绝</ElButton>
          </template>
        </template>
      </ElTableColumn>
    </ElTable>
  </Page>
</template>

<style scoped>
.toolbar {
  display: flex;
  gap: 8px;
  margin-bottom: 12px;
}
</style>
