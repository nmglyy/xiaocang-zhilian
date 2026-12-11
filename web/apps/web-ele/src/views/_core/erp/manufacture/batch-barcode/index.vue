<script lang="ts" setup>
import type { BatchBarcode } from '#/api/core/erp-barcode';

import { onMounted, ref } from 'vue';

import { Page } from '@vben/common-ui';

import {
  ElButton,
  ElInput,
  ElMessage,
  ElOption,
  ElSelect,
  ElTag,
} from 'element-plus';

import {
  generateBatchBarcodeApi,
  listBatchBarcodesApi,
  printBatchBarcodesApi,
  resolveBarcodeApi,
} from '#/api/core/erp-barcode';
import { getBatchListApi } from '#/api/core/goods';
import { useZqTable } from '#/components/zq-table';

defineOptions({ name: 'ErpBatchBarcode' });

const batchId = ref('');
const scanCode = ref('');
const selected = ref<string[]>([]);
const batchOptions = ref<{ label: string; value: string }[]>([]);

async function loadBatches() {
  try {
    const data = await getBatchListApi({ page: 1, pageSize: 200 });
    const items = (data as any)?.items || (Array.isArray(data) ? data : []);
    batchOptions.value = (items || []).map((b: any) => ({
      label:
        `${b.number} · ${b.goods_number || ''} ${b.goods_name || ''}`.trim(),
      value: b.id,
    }));
  } catch (error) {
    console.error(error);
    batchOptions.value = [];
  }
}

async function fetchList(params: any) {
  const list = (await listBatchBarcodesApi()) || [];
  const keyword = (params.form?.keyword || '').trim().toLowerCase();
  const rows = keyword
    ? list.filter((r) =>
        `${r.code || ''} ${r.batch_number || ''} ${r.goods_number || ''} ${r.goods_name || ''}`
          .toLowerCase()
          .includes(keyword),
      )
    : list;
  return { items: rows, total: rows.length };
}

const [Grid, gridApi] = useZqTable({
  gridOptions: {
    columns: [
      { key: 'code', title: '条码', minWidth: 160 },
      { key: 'batch_number', title: '批次号', width: 120 },
      {
        key: 'goods',
        title: '物料',
        minWidth: 180,
        slots: { default: 'cell-goods' },
      },
      { key: 'print_count', title: '打印次数', width: 100, align: 'right' },
      {
        key: 'is_active',
        title: '状态',
        width: 90,
        align: 'center',
        slots: { default: 'cell-is_active' },
      },
    ],
    border: true,
    stripe: true,
    showIndex: true,
    showSelection: true,
    proxyConfig: {
      autoLoad: true,
      ajax: { query: fetchList },
    },
    pagerConfig: { enabled: true, pageSize: 20 },
    toolbarConfig: {
      search: true,
      refresh: true,
      zoom: true,
      custom: true,
    },
  },
  formOptions: {
    schema: [
      {
        fieldName: 'keyword',
        label: '条码/批次',
        component: 'Input',
        componentProps: { placeholder: '条码/批次/物料', clearable: true },
      },
    ],
    showCollapseButton: false,
    submitOnChange: false,
  },
});

function handleSelectionChange(sel: BatchBarcode[]) {
  selected.value = (sel || []).map((x) => x.id);
}

async function onGenerate() {
  const id = batchId.value;
  if (!id) {
    ElMessage.warning('请选择批次');
    return;
  }
  try {
    const bc = await generateBatchBarcodeApi(id);
    ElMessage.success(`已生成 ${bc.code}`);
    batchId.value = '';
    gridApi.reload();
  } catch (error: any) {
    ElMessage.error(error?.message || '生成失败');
  }
}

async function onScanResolve() {
  const code = scanCode.value.trim();
  if (!code) return;
  try {
    const r = await resolveBarcodeApi(code);
    if (r.kind !== 'batch') {
      ElMessage.warning('不是批次条码');
    } else {
      ElMessage.success(
        `批次 ${r.batch_number} / ${r.goods_number} ${r.goods_name} 剩余 ${r.remain_quantity}`,
      );
    }
  } catch (error: any) {
    ElMessage.error(error?.message || '解析失败');
  } finally {
    scanCode.value = '';
  }
}

async function onPrint() {
  if (!selected.value.length) {
    ElMessage.warning('请勾选条码');
    return;
  }
  try {
    const res = await printBatchBarcodesApi(selected.value);
    ElMessage.success(`已记录打印 ${res.printed} 张`);
    gridApi.reload();
  } catch (error: any) {
    ElMessage.error(error?.message || '打印登记失败');
  }
}

onMounted(loadBatches);
</script>

<template>
  <Page auto-content-height>
    <Grid @selection-change="handleSelectionChange">
      <template #toolbar-actions>
        <ElSelect
          v-model="batchId"
          filterable
          clearable
          placeholder="选择批次"
          class="!w-72"
        >
          <ElOption
            v-for="b in batchOptions"
            :key="b.value"
            :label="b.label"
            :value="b.value"
          />
        </ElSelect>
        <ElButton type="primary" @click="onGenerate">生成</ElButton>
        <ElInput
          v-model="scanCode"
          placeholder="扫描批次条码验证"
          clearable
          class="!w-64"
          @keyup.enter="onScanResolve"
        />
        <ElButton @click="onPrint">登记打印</ElButton>
      </template>
      <template #cell-goods="{ row }">
        {{ row.goods_number }} {{ row.goods_name }}
      </template>
      <template #cell-is_active="{ row }">
        <ElTag :type="row.is_active ? 'success' : 'info'" size="small">
          {{ row.is_active ? '启用' : '停用' }}
        </ElTag>
      </template>
    </Grid>
  </Page>
</template>
