<script lang="ts" setup>
import type {
  Goods,
  InventoryCreate,
  InventoryListItem,
  InventorySummary,
} from '#/api/core/goods';

import { computed, onMounted, reactive, ref, watch } from 'vue';

import { $t } from '@vben/locales';
import { Edit, Plus, Trash2 } from '@vben/icons';

import {
  ElButton,
  ElCard,
  ElCheckbox,
  ElDialog,
  ElForm,
  ElFormItem,
  ElInput,
  ElInputNumber,
  ElMessage,
  ElMessageBox,
  ElOption,
  ElSelect,
  ElStatistic,
  ElTag,
} from 'element-plus';

import {
  adjustInventoryApi,
  createInventoryApi,
  deleteInventoryApi,
  getAllGoodsApi,
  getInventoryDetailApi,
  getInventoryListApi,
  getInventorySummaryApi,
} from '#/api/core/goods';
import { getAllWarehouseApi } from '#/api/core/erp-base';
import { useZqTable } from '#/components/zq-table';

defineOptions({ name: 'GoodsInventoryManager' });

type SelectOption = { label: string; value: string; enable_batch_control?: boolean };

const props = defineProps<{
  goodsId?: string;
}>();

const fetchInventoryList = async (params: any) => {
  const res = await getInventoryListApi({
    page: params.page.currentPage,
    pageSize: params.page.pageSize,
    warehouse_id: params.form?.warehouse_id,
    goods_id: props.goodsId || undefined,
    has_stock: params.form?.has_stock,
  });
  return {
    items: res.items,
    total: res.total,
  };
};

const [Grid, gridApi] = useZqTable({
  gridOptions: {
    columns: [
      {
        key: 'goods_number',
        title: $t('goods.inventory.goodsNumber'),
        width: 140,
        slots: { default: 'cell-goods_number' },
      },
      {
        key: 'goods_name',
        title: $t('goods.inventory.goodsName'),
        minWidth: 160,
        slots: { default: 'cell-goods_name' },
      },
      {
        key: 'goods_category_name',
        title: $t('goods.inventory.categoryLabel'),
        width: 120,
        slots: { default: 'cell-category' },
      },
      {
        key: 'warehouse_name',
        title: $t('goods.inventory.warehouseLabel'),
        width: 120,
        slots: { default: 'cell-warehouse' },
      },
      {
        key: 'total_quantity',
        title: $t('goods.inventory.totalQuantity'),
        width: 120,
        align: 'right',
        slots: { default: 'cell-quantity' },
      },
      {
        key: 'unit_cost',
        title: $t('goods.inventory.unitCost'),
        width: 110,
        align: 'right',
        slots: { default: 'cell-unit_cost' },
      },
      {
        key: 'has_stock',
        title: $t('goods.inventory.hasStock'),
        width: 100,
        align: 'center',
        slots: { default: 'cell-has_stock' },
      },
      {
        key: 'batch_count',
        title: $t('goods.inventory.batchCount'),
        width: 90,
        align: 'right',
      },
      {
        key: 'sys_create_datetime',
        title: $t('goods.inventory.createdAt'),
        width: 180,
        slots: { default: 'cell-sys_create_datetime' },
      },
      {
        key: 'actions',
        title: $t('goods.inventory.actions'),
        width: 200,
        fixed: true,
        align: 'center',
        slots: { default: 'cell-actions' },
      },
    ],
    border: true,
    stripe: true,
    showSelection: true,
    showIndex: true,
    proxyConfig: {
      autoLoad: true,
      ajax: {
        query: fetchInventoryList,
      },
    },
    pagerConfig: {
      enabled: true,
      pageSize: 20,
    },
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
        fieldName: 'warehouse_id',
        label: $t('goods.inventory.warehouseLabel'),
        component: 'Select',
        componentProps: {
          options: [],
          placeholder: $t('goods.inventory.warehousePlaceholder'),
        },
      },
      {
        fieldName: 'has_stock',
        label: $t('goods.inventory.hasStockLabel'),
        component: 'Select',
        componentProps: {
          options: [
            { label: $t('goods.inventory.stockAllLabel'), value: '' },
            { label: $t('goods.inventory.stockYesLabel'), value: true },
            { label: $t('goods.inventory.stockNoLabel'), value: false },
          ],
        },
      },
    ],
    showCollapseButton: false,
    submitOnChange: false,
  },
});

const summaryData = ref<InventorySummary[]>([]);
const dialogVisible = ref(false);
const adjustDialogVisible = ref(false);
const dialogTitle = ref('');
const isEdit = ref(false);
const editId = ref('');
const warehouseOptions = ref<SelectOption[]>([]);
const goodsOptions = ref<SelectOption[]>([]);

const formData = reactive<InventoryCreate>({
  warehouse_id: '',
  goods_id: '',
  initial_quantity: 0,
  total_quantity: 0,
});

const adjustFormData = reactive({
  warehouse_id: '',
  goods_id: '',
  quantity: 0,
  remark: '',
  is_opening: false,
  batch_number: '',
});

const adjustGoodsIsBatch = computed(
  () => !!goodsOptions.value.find((item) => item.value === adjustFormData.goods_id)?.enable_batch_control,
);

async function loadOptions() {
  const [warehouses, goods] = await Promise.all([getAllWarehouseApi(), getAllGoodsApi()]);
  warehouseOptions.value = warehouses.map((item) => ({
    label: item.name,
    value: item.id,
  }));
  goodsOptions.value = goods.map((item: Goods) => ({
    label: `${item.number} - ${item.name}`,
    value: item.id,
    enable_batch_control: !!(item as any).enable_batch_control,
  }));
  gridApi.formApi?.updateSchema?.([
    {
      fieldName: 'warehouse_id',
      componentProps: {
        options: warehouseOptions.value,
      },
    },
  ]);
}

async function loadSummaryData() {
  try {
    const res = await getInventorySummaryApi();
    summaryData.value = res;
  } catch (error) {
    console.error('加载汇总数据失败:', error);
  }
}

function resetForm() {
  Object.assign(formData, {
    warehouse_id: '',
    goods_id: props.goodsId || '',
    initial_quantity: 0,
    total_quantity: 0,
  });
}

function formatDateTime(value?: string) {
  if (!value) return '-';
  const date = new Date(value);
  if (Number.isNaN(date.getTime())) return value;
  return date.toLocaleString();
}

function formatCost(value?: number | string | null) {
  if (value === null || value === undefined || value === '') return '-';
  const num = Number(value);
  if (Number.isNaN(num)) return '-';
  return num.toFixed(4);
}

function handleCreate() {
  isEdit.value = false;
  editId.value = '';
  dialogTitle.value = $t('goods.inventory.createTitle');
  resetForm();
  dialogVisible.value = true;
}

async function handleEdit(row: InventoryListItem) {
  isEdit.value = true;
  editId.value = row.id;
  dialogTitle.value = $t('goods.inventory.editTitle');

  const detail = await getInventoryDetailApi(row.id);
  Object.assign(formData, {
    warehouse_id: detail.warehouse_id,
    goods_id: detail.goods_id,
    initial_quantity: detail.initial_quantity,
    total_quantity: detail.total_quantity,
  });
  dialogVisible.value = true;
}

async function handleDelete(row: InventoryListItem) {
  try {
    await ElMessageBox.confirm(
      $t('goods.inventory.deleteConfirm', {
        goods: row.goods_name || row.goods?.name || '-',
        warehouse: row.warehouse_name || row.warehouse?.name || '-',
      }),
      $t('goods.inventory.deleteConfirmTitle'),
      {
        confirmButtonText: $t('common.confirm'),
        cancelButtonText: $t('common.cancel'),
        type: 'warning',
      },
    );
    await deleteInventoryApi(row.id);
    ElMessage.success($t('goods.inventory.deleteSuccess'));
    gridApi.reload();
    loadSummaryData();
  } catch {
    // ignore
  }
}

function handleAdjust(row: InventoryListItem) {
  Object.assign(adjustFormData, {
    warehouse_id: row.warehouse_id,
    goods_id: row.goods_id,
    quantity: 0,
    remark: '',
    is_opening: false,
    batch_number: '',
  });
  adjustDialogVisible.value = true;
}

async function handleSave() {
  try {
    if (isEdit.value) {
      ElMessage.warning($t('goods.inventory.editWarning'));
      return;
    }
    // 期初建账：若未填总数则用初始数量
    if (!formData.total_quantity && formData.initial_quantity) {
      formData.total_quantity = formData.initial_quantity;
    }
    await createInventoryApi(formData);
    ElMessage.success($t('goods.inventory.createSuccess'));
    dialogVisible.value = false;
    gridApi.reload();
    loadSummaryData();
  } catch (error) {
    console.error('保存失败:', error);
  }
}

async function handleAdjustConfirm() {
  try {
    if (!adjustFormData.quantity) {
      ElMessage.warning('调整数量不能为 0');
      return;
    }
    if (adjustFormData.is_opening && adjustFormData.quantity <= 0) {
      ElMessage.warning('期初调整数量必须大于 0');
      return;
    }
    await adjustInventoryApi({
      warehouse_id: adjustFormData.warehouse_id,
      goods_id: adjustFormData.goods_id,
      quantity: adjustFormData.quantity,
      remark: adjustFormData.remark,
      is_opening: adjustFormData.is_opening,
      batch_number: adjustFormData.batch_number || undefined,
    });
    ElMessage.success($t('goods.inventory.adjustSuccess'));
    adjustDialogVisible.value = false;
    gridApi.reload();
    loadSummaryData();
  } catch (error) {
    console.error('库存调整失败:', error);
  }
}

onMounted(async () => {
  await loadOptions();
  resetForm();
  loadSummaryData();
});

watch(
  () => props.goodsId,
  (newVal) => {
    resetForm();
    formData.goods_id = newVal || '';
    gridApi.reload();
  },
);
</script>

<template>
  <div class="flex h-[600px] flex-col p-4">
    <div class="mb-4">
      <ElCard>
        <div class="grid grid-cols-4 gap-4">
          <ElStatistic
            v-for="item in summaryData"
            :key="item.warehouse_id"
            :title="item.warehouse_name"
            :value="item.total_quantity"
            :suffix="$t('goods.inventory.summarySuffix')"
          />
        </div>
      </ElCard>
    </div>

    <Grid>
      <template #toolbar-actions>
        <ElButton type="primary" :icon="Plus" @click="handleCreate">
          {{ $t('goods.inventory.createButton') }}
        </ElButton>
        <ElButton type="warning" @click="loadSummaryData">
          {{ $t('goods.inventory.refreshSummary') }}
        </ElButton>
      </template>

      <template #cell-goods_number="{ row }">
        {{ row.goods_number || row.goods?.number || '-' }}
      </template>

      <template #cell-goods_name="{ row }">
        {{ row.goods_name || row.goods?.name || '-' }}
      </template>

      <template #cell-category="{ row }">
        {{ row.goods_category_name || row.goods?.category?.name || '-' }}
      </template>

      <template #cell-warehouse="{ row }">
        {{ row.warehouse_name || row.warehouse?.name || '-' }}
      </template>

      <template #cell-quantity="{ row }">
        <div class="flex items-center gap-2">
          <span :class="row.has_stock ? 'text-green-600' : 'text-red-600'">
            {{ row.total_quantity }}
          </span>
          <ElTag v-if="!row.has_stock" type="danger" size="small">
            {{ $t('goods.inventory.outOfStock') }}
          </ElTag>
        </div>
      </template>

      <template #cell-unit_cost="{ row }">
        {{ formatCost(row.unit_cost) }}
      </template>

      <template #cell-has_stock="{ row }">
        <ElTag :type="row.has_stock ? 'success' : 'danger'" size="small">
          {{ row.has_stock ? $t('goods.inventory.stockYes') : $t('goods.inventory.stockNo') }}
        </ElTag>
      </template>

      <template #cell-sys_create_datetime="{ row }">
        {{ formatDateTime(row.sys_create_datetime || row.created_at) }}
      </template>

      <template #cell-actions="{ row }">
        <ElButton link type="primary" :icon="Edit" @click="handleEdit(row)">
          {{ $t('goods.inventory.editButton') }}
        </ElButton>
        <ElButton link type="warning" @click="handleAdjust(row)">
          {{ $t('goods.inventory.adjustButton') }}
        </ElButton>
        <ElButton link type="danger" :icon="Trash2" @click="handleDelete(row)">
          {{ $t('goods.inventory.deleteButton') }}
        </ElButton>
      </template>
    </Grid>

    <ElDialog v-model="dialogVisible" :title="dialogTitle" width="500px">
      <ElForm :model="formData" label-width="120px">
        <ElFormItem :label="$t('goods.inventory.formWarehouseLabel')" required>
          <ElSelect
            v-model="formData.warehouse_id"
            style="width: 100%"
            :placeholder="$t('goods.inventory.formWarehousePlaceholder')"
          >
            <ElOption
              v-for="item in warehouseOptions"
              :key="item.value"
              :label="item.label"
              :value="item.value"
            />
          </ElSelect>
        </ElFormItem>
        <ElFormItem :label="$t('goods.inventory.formGoodsLabel')" required>
          <ElSelect
            v-model="formData.goods_id"
            style="width: 100%"
            :placeholder="$t('goods.inventory.formGoodsPlaceholder')"
            :disabled="!!props.goodsId"
          >
            <ElOption
              v-for="item in goodsOptions"
              :key="item.value"
              :label="item.label"
              :value="item.value"
            />
          </ElSelect>
        </ElFormItem>
        <ElFormItem :label="$t('goods.inventory.formInitialQuantityLabel')">
          <ElInputNumber
            v-model="formData.initial_quantity"
            :precision="2"
            :min="0"
            style="width: 100%"
          />
        </ElFormItem>
        <ElFormItem :label="$t('goods.inventory.formTotalQuantityLabel')" required>
          <ElInputNumber
            v-model="formData.total_quantity"
            :precision="2"
            :min="0"
            style="width: 100%"
          />
        </ElFormItem>
      </ElForm>
      <template #footer>
        <ElButton @click="dialogVisible = false">{{ $t('goods.inventory.formCancelButton') }}</ElButton>
        <ElButton type="primary" @click="handleSave">{{ $t('goods.inventory.formSaveButton') }}</ElButton>
      </template>
    </ElDialog>

    <ElDialog v-model="adjustDialogVisible" :title="$t('goods.inventory.adjustTitle')" width="500px">
      <ElForm :model="adjustFormData" label-width="120px">
        <ElFormItem :label="$t('goods.inventory.formWarehouseLabel')">
          <ElInput :value="warehouseOptions.find(w => w.value === adjustFormData.warehouse_id)?.label" readonly />
        </ElFormItem>
        <ElFormItem :label="$t('goods.inventory.formGoodsLabel')">
          <ElInput :value="goodsOptions.find(g => g.value === adjustFormData.goods_id)?.label" readonly />
        </ElFormItem>
        <ElFormItem label="期初调整">
          <ElCheckbox v-model="adjustFormData.is_opening">记为期初入库（仅正数）</ElCheckbox>
        </ElFormItem>
        <ElFormItem :label="$t('goods.inventory.formAdjustQuantityLabel')" required>
          <ElInputNumber
            v-model="adjustFormData.quantity"
            :precision="2"
            style="width: 100%"
            :placeholder="$t('goods.inventory.formAdjustQuantityPlaceholder')"
          />
          <div class="mt-1 text-sm text-gray-500">
            {{ $t('goods.inventory.adjustQuantityHint') }}
          </div>
        </ElFormItem>
        <ElFormItem v-if="adjustGoodsIsBatch && adjustFormData.quantity > 0" label="批次号">
          <ElInput
            v-model="adjustFormData.batch_number"
            placeholder="留空则按调整单号自动生成批次"
          />
        </ElFormItem>
        <ElFormItem :label="$t('goods.inventory.formRemarkLabel')">
          <ElInput
            v-model="adjustFormData.remark"
            type="textarea"
            :rows="3"
            :placeholder="$t('goods.inventory.formRemarkPlaceholder')"
          />
        </ElFormItem>
      </ElForm>
      <template #footer>
        <ElButton @click="adjustDialogVisible = false">{{ $t('goods.inventory.formCancelButton') }}</ElButton>
        <ElButton type="primary" @click="handleAdjustConfirm">{{ $t('goods.inventory.formConfirmButton') }}</ElButton>
      </template>
    </ElDialog>
  </div>
</template>
