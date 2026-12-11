<script lang="ts" setup>
import type {
  BatchCreate,
  BatchListItem,
  Goods,
  InventoryListItem,
} from '#/api/core/goods';

import { onMounted, reactive, ref, watch } from 'vue';

import { $t } from '@vben/locales';
import { Calendar, Edit, Plus, Trash2 } from '@vben/icons';

import {
  ElButton,
  ElDatePicker,
  ElDialog,
  ElForm,
  ElFormItem,
  ElInput,
  ElInputNumber,
  ElMessage,
  ElMessageBox,
  ElOption,
  ElSelect,
  ElTag,
} from 'element-plus';

import {
  createBatchApi,
  deleteBatchApi,
  getAllGoodsApi,
  getBatchDetailApi,
  getBatchListApi,
  getInventoryListApi,
  updateBatchApi,
} from '#/api/core/goods';
import { getAllWarehouseApi } from '#/api/core/erp-base';
import { useZqTable } from '#/components/zq-table';

defineOptions({ name: 'GoodsBatchManager' });

type SelectOption = { label: string; value: string };
type BatchStatusFilter = '' | 'expired' | 'warning';

interface BatchFormState {
  number: string;
  goods_id: string;
  warehouse_id: string;
  total_quantity: number;
  remain_quantity: number;
  production_date: string;
  expiration_date: string;
  remark: string;
}

const props = defineProps<{
  goodsId?: string;
}>();

const fetchBatchList = async (params: any) => {
  const status = (params.form?.status || '') as BatchStatusFilter;
  const res = await getBatchListApi({
    page: params.page.currentPage,
    pageSize: params.page.pageSize,
    number: params.form?.number,
    goods_id: props.goodsId || undefined,
    warehouse_id: params.form?.warehouse_id,
    is_expired: status === 'expired' ? true : undefined,
    is_warning: status === 'warning' ? true : undefined,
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
        key: 'goods_name',
        title: $t('goods.batch.goods'),
        minWidth: 200,
        slots: { default: 'cell-goods' },
      },
      {
        key: 'warehouse_name',
        title: $t('goods.batch.warehouse'),
        width: 150,
      },
      {
        key: 'number',
        title: $t('goods.batch.batchNumber'),
        width: 150,
      },
      {
        key: 'total_quantity',
        title: $t('goods.batch.quantity'),
        width: 120,
        align: 'right',
      },
      {
        key: 'remain_quantity',
        title: $t('goods.batch.remainQuantity'),
        width: 120,
        align: 'right',
      },
      {
        key: 'production_date',
        title: $t('goods.batch.productionDate'),
        width: 140,
        slots: { default: 'cell-production_date' },
      },
      {
        key: 'expiration_date',
        title: $t('goods.batch.expiryDate'),
        width: 140,
        slots: { default: 'cell-expiration_date' },
      },
      {
        key: 'status',
        title: $t('goods.batch.status'),
        width: 100,
        align: 'center',
        slots: { default: 'cell-status' },
      },
      {
        key: 'actions',
        title: $t('goods.batch.actions'),
        width: 150,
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
        query: fetchBatchList,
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
        fieldName: 'number',
        label: $t('goods.batch.batchNumber'),
        component: 'Input',
        componentProps: {
          placeholder: $t('goods.batch.formBatchNumberPlaceholder'),
        },
      },
      {
        fieldName: 'warehouse_id',
        label: $t('goods.batch.warehouse'),
        component: 'Select',
        componentProps: {
          options: [],
          placeholder: $t('goods.batch.warehousePlaceholder'),
        },
      },
      {
        fieldName: 'status',
        label: $t('goods.batch.status'),
        component: 'Select',
        componentProps: {
          options: [
            { label: $t('goods.batch.statusAll'), value: '' },
            { label: $t('goods.batch.statusWarning'), value: 'warning' },
            { label: $t('goods.batch.statusExpired'), value: 'expired' },
          ],
        },
      },
    ],
    showCollapseButton: false,
    submitOnChange: false,
  },
});

const dialogVisible = ref(false);
const dialogTitle = ref('');
const isEdit = ref(false);
const editId = ref('');
const formData = reactive<BatchFormState>({
  number: '',
  goods_id: '',
  warehouse_id: '',
  total_quantity: 0,
  remain_quantity: 0,
  production_date: '',
  expiration_date: '',
  remark: '',
});

const goodsOptions = ref<SelectOption[]>([]);
const warehouseOptions = ref<SelectOption[]>([]);

async function loadOptions() {
  const [goods, warehouses] = await Promise.all([getAllGoodsApi(), getAllWarehouseApi()]);
  goodsOptions.value = goods.map((item: Goods) => ({
    label: `${item.number} - ${item.name}`,
    value: item.id,
  }));
  warehouseOptions.value = warehouses.map((item) => ({
    label: item.name,
    value: item.id,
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

function resetForm() {
  Object.assign(formData, {
    number: '',
    goods_id: props.goodsId || '',
    warehouse_id: '',
    total_quantity: 0,
    remain_quantity: 0,
    production_date: '',
    expiration_date: '',
    remark: '',
  });
}

async function resolveInventory(goodsId: string, warehouseId: string) {
  const res = await getInventoryListApi({
    goods_id: goodsId,
    warehouse_id: warehouseId,
    page: 1,
    pageSize: 1,
  });
  return res.items?.[0] as InventoryListItem | undefined;
}

function getStatusType(row: BatchListItem) {
  if (row.is_expired) {
    return 'danger';
  }
  if (row.is_warning) {
    return 'warning';
  }
  return 'success';
}

function getStatusText(row: BatchListItem) {
  if (row.is_expired) {
    return $t('goods.batch.statusExpired');
  }
  if (row.is_warning) {
    return $t('goods.batch.statusWarning');
  }
  return $t('goods.batch.statusActive');
}

function formatDate(dateString?: string) {
  if (!dateString) return '-';
  return new Date(dateString).toLocaleDateString();
}

function handleCreate() {
  isEdit.value = false;
  editId.value = '';
  dialogTitle.value = $t('goods.batch.createTitle');
  resetForm();
  dialogVisible.value = true;
}

async function handleEdit(row: BatchListItem) {
  isEdit.value = true;
  editId.value = row.id;
  dialogTitle.value = $t('goods.batch.editTitle');

  const detail = await getBatchDetailApi(row.id);
  Object.assign(formData, {
    number: detail.number,
    goods_id: detail.goods_id,
    warehouse_id: detail.warehouse_id,
    total_quantity: detail.total_quantity,
    remain_quantity: detail.remain_quantity,
    production_date: detail.production_date || '',
    expiration_date: detail.expiration_date || '',
    remark: detail.remark || '',
  });
  dialogVisible.value = true;
}

async function handleDelete(row: BatchListItem) {
  try {
    await ElMessageBox.confirm(
      $t('goods.batch.deleteConfirm', {
        goods: row.goods_name || '-',
        batch: row.number,
      }),
      $t('goods.batch.deleteConfirmTitle'),
      {
        confirmButtonText: $t('common.confirm'),
        cancelButtonText: $t('common.cancel'),
        type: 'warning',
      },
    );
    await deleteBatchApi(row.id);
    ElMessage.success($t('goods.batch.deleteSuccess'));
    gridApi.reload();
  } catch {
    // ignore
  }
}

async function handleSave() {
  try {
    const inventory = await resolveInventory(formData.goods_id, formData.warehouse_id);
    if (!inventory) {
      ElMessage.warning($t('goods.batch.inventoryRequired'));
      return;
    }

    const payload: BatchCreate = {
      number: formData.number,
      goods_id: formData.goods_id,
      warehouse_id: formData.warehouse_id,
      inventory_id: inventory.id,
      initial_quantity: formData.total_quantity,
      total_quantity: formData.total_quantity,
      remain_quantity: isEdit.value ? formData.remain_quantity : formData.total_quantity,
      production_date: formData.production_date || undefined,
      expiration_date: formData.expiration_date || undefined,
      remark: formData.remark || undefined,
    };

    if (isEdit.value) {
      await updateBatchApi(editId.value, payload);
      ElMessage.success($t('goods.batch.updateSuccess'));
    } else {
      await createBatchApi(payload);
      ElMessage.success($t('goods.batch.createSuccess'));
    }
    dialogVisible.value = false;
    gridApi.reload();
  } catch (error) {
    console.error('保存失败:', error);
  }
}

onMounted(() => {
  loadOptions();
  resetForm();
});

watch(
  () => props.goodsId,
  () => {
    resetForm();
    gridApi.reload();
  },
);
</script>

<template>
  <div class="flex h-[600px] flex-col p-4">
    <Grid>
      <template #toolbar-actions>
        <ElButton type="primary" :icon="Plus" @click="handleCreate">
          {{ $t('goods.batch.createButton') }}
        </ElButton>
      </template>

      <template #cell-goods="{ row }">
        <div class="flex flex-col">
          <span class="font-medium">{{ row.goods_name || '-' }}</span>
          <span class="text-sm text-gray-500">{{ row.goods_number || '' }}</span>
        </div>
      </template>

      <template #cell-production_date="{ row }">
        <div class="flex items-center gap-1">
          <Calendar class="h-4 w-4 text-gray-400" />
          {{ formatDate(row.production_date) }}
        </div>
      </template>

      <template #cell-expiration_date="{ row }">
        <div class="flex items-center gap-1">
          <Calendar class="h-4 w-4 text-gray-400" />
          <span :class="row.is_expired ? 'font-medium text-red-600' : ''">
            {{ formatDate(row.expiration_date) }}
          </span>
        </div>
      </template>

      <template #cell-status="{ row }">
        <ElTag :type="getStatusType(row)" size="small">
          {{ getStatusText(row) }}
        </ElTag>
      </template>

      <template #cell-actions="{ row }">
        <ElButton link type="primary" :icon="Edit" @click="handleEdit(row)">
          {{ $t('goods.batch.editButton') }}
        </ElButton>
        <ElButton link type="danger" :icon="Trash2" @click="handleDelete(row)">
          {{ $t('goods.batch.deleteButton') }}
        </ElButton>
      </template>
    </Grid>

    <ElDialog v-model="dialogVisible" :title="dialogTitle" width="600px">
      <ElForm :model="formData" label-width="120px">
        <ElFormItem :label="$t('goods.batch.formGoodsLabel')" required>
          <ElSelect
            v-model="formData.goods_id"
            style="width: 100%"
            :placeholder="$t('goods.batch.formGoodsPlaceholder')"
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
        <ElFormItem :label="$t('goods.batch.formWarehouseLabel')" required>
          <ElSelect
            v-model="formData.warehouse_id"
            style="width: 100%"
            :placeholder="$t('goods.batch.formWarehousePlaceholder')"
          >
            <ElOption
              v-for="item in warehouseOptions"
              :key="item.value"
              :label="item.label"
              :value="item.value"
            />
          </ElSelect>
        </ElFormItem>
        <ElFormItem :label="$t('goods.batch.formBatchNumberLabel')" required>
          <ElInput
            v-model="formData.number"
            :placeholder="$t('goods.batch.formBatchNumberPlaceholder')"
          />
        </ElFormItem>
        <ElFormItem :label="$t('goods.batch.formQuantityLabel')" required>
          <ElInputNumber
            v-model="formData.total_quantity"
            :precision="2"
            :min="0"
            style="width: 100%"
          />
        </ElFormItem>
        <ElFormItem :label="$t('goods.batch.formRemainQuantityLabel')">
          <ElInputNumber
            v-model="formData.remain_quantity"
            :precision="2"
            :min="0"
            style="width: 100%"
          />
        </ElFormItem>
        <ElFormItem :label="$t('goods.batch.formProductionDateLabel')">
          <ElDatePicker
            v-model="formData.production_date"
            type="date"
            style="width: 100%"
            :placeholder="$t('goods.batch.formProductionDatePlaceholder')"
            format="YYYY-MM-DD"
            value-format="YYYY-MM-DD"
          />
        </ElFormItem>
        <ElFormItem :label="$t('goods.batch.formExpiryDateLabel')">
          <ElDatePicker
            v-model="formData.expiration_date"
            type="date"
            style="width: 100%"
            :placeholder="$t('goods.batch.formExpiryDatePlaceholder')"
            format="YYYY-MM-DD"
            value-format="YYYY-MM-DD"
          />
        </ElFormItem>
        <ElFormItem :label="$t('goods.batch.formRemarkLabel')">
          <ElInput
            v-model="formData.remark"
            type="textarea"
            :rows="3"
            :placeholder="$t('goods.batch.formRemarkPlaceholder')"
          />
        </ElFormItem>
      </ElForm>
      <template #footer>
        <ElButton @click="dialogVisible = false">{{ $t('goods.batch.formCancelButton') }}</ElButton>
        <ElButton type="primary" @click="handleSave">{{ $t('goods.batch.formSaveButton') }}</ElButton>
      </template>
    </ElDialog>
  </div>
</template>
