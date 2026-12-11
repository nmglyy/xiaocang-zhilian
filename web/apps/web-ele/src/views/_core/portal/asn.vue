<script lang="ts" setup>
import { onMounted, reactive, ref } from 'vue';

import {
  ElButton,
  ElDatePicker,
  ElDialog,
  ElInputNumber,
  ElMessage,
  ElOption,
  ElSelect,
  ElTable,
  ElTableColumn,
  ElTag,
} from 'element-plus';

import {
  portalAsnCreateApi,
  portalAsnListApi,
  portalAsnSubmitApi,
  portalPoDetailApi,
  portalPoListApi,
} from '#/api/core/portal';

defineOptions({ name: 'PortalAsn' });

const rows = ref<any[]>([]);
const pos = ref<any[]>([]);
const loading = ref(false);
const dialog = ref(false);
const form = reactive({
  purchase_order_id: '',
  expected_date: '',
  lines: [] as { purchase_order_item_id: string; goods_name: string; quantity: number }[],
});

async function load() {
  loading.value = true;
  try {
    rows.value = await portalAsnListApi();
    pos.value = await portalPoListApi();
  } finally {
    loading.value = false;
  }
}

async function onPoChange(poId: string) {
  form.purchase_order_id = poId;
  const detail = await portalPoDetailApi(poId);
  form.lines = (detail.items || []).map((i: any) => ({
    purchase_order_item_id: i.id,
    goods_name: i.goods_name,
    quantity: Number(i.quantity),
  }));
}

async function create() {
  if (!form.purchase_order_id || !form.lines.length) {
    ElMessage.warning('请选择订单并填写数量');
    return;
  }
  const asn = await portalAsnCreateApi({
    purchase_order_id: form.purchase_order_id,
    expected_date: form.expected_date || undefined,
    lines: form.lines.map((l) => ({
      purchase_order_item_id: l.purchase_order_item_id,
      quantity: l.quantity,
    })),
  });
  await portalAsnSubmitApi(asn.id);
  ElMessage.success('预报已提交');
  dialog.value = false;
  await load();
}

onMounted(load);
</script>

<template>
  <div>
    <div class="head">
      <h2 class="page-title">到货预报</h2>
      <ElButton type="primary" @click="dialog = true">新建预报</ElButton>
    </div>
    <ElTable v-loading="loading" :data="rows" border stripe>
      <ElTableColumn prop="number" label="预报单号" min-width="140" />
      <ElTableColumn prop="purchase_order_number" label="采购订单" min-width="140" />
      <ElTableColumn prop="expected_date" label="预计到货" width="120" />
      <ElTableColumn prop="status" label="状态" width="110">
        <template #default="{ row }">
          <ElTag size="small">{{ row.status }}</ElTag>
        </template>
      </ElTableColumn>
    </ElTable>

    <ElDialog v-model="dialog" title="新建到货预报" width="640px">
      <div class="form-row">
        <span>采购订单</span>
        <ElSelect
          v-model="form.purchase_order_id"
          filterable
          style="width: 280px"
          @change="onPoChange"
        >
          <ElOption
            v-for="p in pos"
            :key="p.id"
            :label="p.number"
            :value="p.id"
          />
        </ElSelect>
      </div>
      <div class="form-row">
        <span>预计到货</span>
        <ElDatePicker v-model="form.expected_date" value-format="YYYY-MM-DD" />
      </div>
      <ElTable :data="form.lines" border size="small" style="margin-top: 12px">
        <ElTableColumn prop="goods_name" label="物料" />
        <ElTableColumn label="预报数量" width="160">
          <template #default="{ row }">
            <ElInputNumber v-model="row.quantity" :min="0" :precision="4" />
          </template>
        </ElTableColumn>
      </ElTable>
      <template #footer>
        <ElButton @click="dialog = false">取消</ElButton>
        <ElButton type="primary" @click="create">创建并提交</ElButton>
      </template>
    </ElDialog>
  </div>
</template>

<style scoped>
.head {
  display: flex;
  justify-content: space-between;
  align-items: center;
  margin-bottom: 16px;
}
.page-title {
  margin: 0;
  font-size: 22px;
}
.form-row {
  display: flex;
  align-items: center;
  gap: 12px;
  margin-bottom: 10px;
}
</style>
