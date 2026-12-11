<script lang="ts" setup>
import { onMounted, ref } from 'vue';

import {
  ElButton,
  ElDrawer,
  ElInput,
  ElMessage,
  ElMessageBox,
  ElTable,
  ElTableColumn,
  ElTag,
} from 'element-plus';

import {
  portalPoAckApi,
  portalPoDetailApi,
  portalPoListApi,
} from '#/api/core/portal';

defineOptions({ name: 'PortalPo' });

const rows = ref<any[]>([]);
const loading = ref(false);
const detail = ref<any>(null);
const open = ref(false);

async function load() {
  loading.value = true;
  try {
    rows.value = await portalPoListApi();
  } finally {
    loading.value = false;
  }
}

async function openDetail(row: any) {
  detail.value = await portalPoDetailApi(row.id);
  open.value = true;
}

async function ack(action: 'confirmed' | 'rejected') {
  let remark = '';
  if (action === 'rejected') {
    const { value } = await ElMessageBox.prompt('请填写拒绝原因', '拒绝订单', {
      inputPlaceholder: '原因',
    });
    remark = value || '';
  }
  await portalPoAckApi(detail.value.id, { action, remark });
  ElMessage.success(action === 'confirmed' ? '已确认' : '已拒绝');
  await openDetail(detail.value);
  await load();
}

onMounted(load);
</script>

<template>
  <div>
    <h2 class="page-title">采购订单</h2>
    <ElTable v-loading="loading" :data="rows" border stripe>
      <ElTableColumn prop="number" label="订单号" min-width="140" />
      <ElTableColumn prop="status" label="状态" width="100" />
      <ElTableColumn prop="total_amount" label="金额" width="120" />
      <ElTableColumn prop="supplier_ack_status" label="确认" width="110">
        <template #default="{ row }">
          <ElTag
            :type="
              row.supplier_ack_status === 'confirmed'
                ? 'success'
                : row.supplier_ack_status === 'rejected'
                  ? 'danger'
                  : 'info'
            "
            size="small"
          >
            {{ row.supplier_ack_status }}
          </ElTag>
        </template>
      </ElTableColumn>
      <ElTableColumn label="操作" width="100" fixed="right">
        <template #default="{ row }">
          <ElButton link type="primary" @click="openDetail(row)">详情</ElButton>
        </template>
      </ElTableColumn>
    </ElTable>

    <ElDrawer v-model="open" size="560px" title="订单详情">
      <template v-if="detail">
        <p>{{ detail.number }} · {{ detail.total_amount }}</p>
        <ElTable :data="detail.items || []" border size="small">
          <ElTableColumn prop="goods_name" label="物料" />
          <ElTableColumn prop="quantity" label="数量" width="90" />
          <ElTableColumn prop="price" label="单价" width="90" />
        </ElTable>
        <div
          v-if="detail.supplier_ack_status === 'none' && ['approved', 'processing'].includes(detail.status)"
          class="actions"
        >
          <ElButton type="primary" @click="ack('confirmed')">确认接单</ElButton>
          <ElButton type="danger" @click="ack('rejected')">拒绝</ElButton>
        </div>
        <p v-else class="ack">
          确认状态：{{ detail.supplier_ack_status }}
          <span v-if="detail.supplier_ack_remark">
            （{{ detail.supplier_ack_remark }}）
          </span>
        </p>
      </template>
    </ElDrawer>
  </div>
</template>

<style scoped>
.page-title {
  margin: 0 0 16px;
  font-size: 22px;
}
.actions {
  margin-top: 16px;
  display: flex;
  gap: 8px;
}
.ack {
  margin-top: 16px;
  color: #5a6b62;
}
</style>
