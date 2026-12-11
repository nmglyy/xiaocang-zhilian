<script lang="ts" setup>
import { onMounted, reactive, ref } from 'vue';

import {
  ElButton,
  ElDatePicker,
  ElDialog,
  ElInput,
  ElInputNumber,
  ElMessage,
  ElTable,
  ElTableColumn,
  ElTag,
} from 'element-plus';

import {
  portalInvoiceCreateApi,
  portalInvoiceListApi,
} from '#/api/core/portal';

defineOptions({ name: 'PortalInvoice' });

const rows = ref<any[]>([]);
const loading = ref(false);
const dialog = ref(false);
const form = reactive({
  invoice_no: '',
  invoice_date: '',
  amount: 0,
  tax_amount: 0,
  tax_rate: 13,
  remark: '',
});

async function load() {
  loading.value = true;
  try {
    rows.value = await portalInvoiceListApi();
  } finally {
    loading.value = false;
  }
}

async function submit() {
  if (!form.invoice_no || !form.invoice_date) {
    ElMessage.warning('请填写发票号与开票日期');
    return;
  }
  await portalInvoiceCreateApi({
    invoice_no: form.invoice_no,
    invoice_date: form.invoice_date,
    amount: form.amount,
    tax_amount: form.tax_amount,
    tax_rate: form.tax_rate,
    remark: form.remark,
  });
  ElMessage.success('已提交草稿，等待财务登记');
  dialog.value = false;
  await load();
}

onMounted(load);
</script>

<template>
  <div>
    <div class="head">
      <h2 class="page-title">进项发票</h2>
      <ElButton type="primary" @click="dialog = true">登记发票</ElButton>
    </div>
    <ElTable v-loading="loading" :data="rows" border stripe>
      <ElTableColumn prop="invoice_no" label="发票号码" min-width="140" />
      <ElTableColumn prop="number" label="内部单号" min-width="140" />
      <ElTableColumn prop="invoice_date" label="开票日" width="120" />
      <ElTableColumn prop="total_amount" label="价税合计" width="120" />
      <ElTableColumn prop="status" label="状态" width="100">
        <template #default="{ row }">
          <ElTag size="small">{{ row.status }}</ElTag>
        </template>
      </ElTableColumn>
    </ElTable>

    <ElDialog v-model="dialog" title="登记进项发票草稿" width="480px">
      <div class="form-row">
        <span>发票号码</span>
        <ElInput v-model="form.invoice_no" />
      </div>
      <div class="form-row">
        <span>开票日期</span>
        <ElDatePicker v-model="form.invoice_date" value-format="YYYY-MM-DD" />
      </div>
      <div class="form-row">
        <span>不含税金额</span>
        <ElInputNumber v-model="form.amount" :min="0" :precision="2" />
      </div>
      <div class="form-row">
        <span>税额</span>
        <ElInputNumber v-model="form.tax_amount" :min="0" :precision="2" />
      </div>
      <div class="form-row">
        <span>税率%</span>
        <ElInputNumber v-model="form.tax_rate" :min="0" :precision="2" />
      </div>
      <div class="form-row">
        <span>备注</span>
        <ElInput v-model="form.remark" />
      </div>
      <template #footer>
        <ElButton @click="dialog = false">取消</ElButton>
        <ElButton type="primary" @click="submit">提交</ElButton>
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
.form-row > span {
  width: 96px;
  flex-shrink: 0;
}
</style>
