<script lang="ts" setup>
import type { VbenFormSchema } from '#/adapter/form';
import type { SalesReturn, SalesReturnItem } from '#/api/core/sales';
import type { BatchListItem } from '#/api/core/goods';

import { computed, ref } from 'vue';

import ErpGoodsQuickPicker from '#/components/erp-goods-quick-picker/index.vue';
import ErpTaxRateSelect from '#/components/erp-tax-rate-select/index.vue';
import { ZqDialog } from '#/components/zq-dialog';

import { ElButton, ElSelect, ElOption, ElMessage } from 'element-plus';

import { useVbenForm, z } from '#/adapter/form';

import { applyTaxProfile, taxedLineAmount } from '#/utils/goods-tax';
import {
  createSalesReturnApi,
  getSalesReturnDetailApi,
  updateSalesReturnApi,
  getSalesReturnNumberApi,
  getSalesOutDetailApi,
  getSalesOutListApi,
} from '#/api/core/sales';
import { getAllClientApi, getAllWarehouseApi, getAllGoodsApi } from '#/api/core/erp-base';
import { getSimpleDeptListApi } from '#/api/core/dept';
import {
  getBusinessProjectsAllApi,
  mapBusinessProjectsToSelectOptions,
} from '#/api/core/erp-project';
import { getBatchListApi } from '#/api/core/goods';

const emit = defineEmits(['success']);

const formData = ref<SalesReturn>();
const visible = ref(false);
const confirmLoading = ref(false);

const clientOptions = ref<any[]>([]);
const warehouseOptions = ref<any[]>([]);
const goodsOptions = ref<any[]>([]);
const salesOutOptions = ref<any[]>([]);
const deptOptions = ref<any[]>([]);
const projectOptions = ref<any[]>([]);
const projectNameById = ref<Record<string, string>>({});
const tableData = ref<SalesReturnItem[]>([]);
const batchOptionsMap = ref<Record<string, BatchListItem[]>>({});

function onProjectChange(id?: string) {
  formApi.setFieldValue('project_name', id ? projectNameById.value[id] || '' : '');
}

async function handleSalesOutChange(outId?: string) {
  if (!outId) {
    return;
  }
  try {
    const detail = await getSalesOutDetailApi(outId);
    await formApi.setValues({
      client_id: detail.client_id,
      warehouse_id: detail.warehouse_id,
      dept_id: detail.dept_id || '',
      project_id: detail.project_id || '',
      project_name: detail.project_name || '',
      orphan_allowed: false,
      orphan_reason: '',
    });
    tableData.value = (detail.items || []).map((item: any) => ({
      sales_out_item_id: item.id,
      goods_id: item.goods_id,
      goods_name: item.goods_name,
      goods_number: item.goods_number,
      goods_spec: item.goods_specification || item.goods_spec,
      unit_id: item.unit_id,
      unit_name: item.unit_name,
      batch_id: item.batch_id,
      batch_number: item.batch_number,
      return_quantity: Number(item.quantity || 0),
      quantity: Number(item.quantity || 0),
      price: item.price || 0,
      tax_rate: item.tax_rate ?? 0,
      tax_profile_id: item.tax_profile_id || '',
      price_includes_tax: !!item.price_includes_tax,
      remark: item.remark,
    })) as SalesReturnItem[];
    await preloadBatchOptions();
  } catch (e) {
    console.error('带入出库单明细失败', e);
    ElMessage.error('带入出库单明细失败');
  }
}

function getFormSchema(): VbenFormSchema[] {
  return [
    {
      component: 'Input',
      fieldName: 'number',
      label: '退货单号',
      rules: z.string().min(1, '请输入退货单号'),
    },
    {
      component: 'Select',
      componentProps: {
        options: clientOptions.value,
      },
      fieldName: 'client_id',
      label: '客户',
      rules: z.string().min(1, '请选择客户'),
    },
    {
      component: 'Select',
      componentProps: {
        options: warehouseOptions.value,
      },
      fieldName: 'warehouse_id',
      label: '仓库',
      rules: z.string().min(1, '请选择仓库'),
    },
    {
      component: 'Select',
      componentProps: {
        options: salesOutOptions.value,
        clearable: true,
        onChange: handleSalesOutChange,
      },
      fieldName: 'sales_out_id',
      label: '来源出库单',
    },
    {
      component: 'Switch',
      fieldName: 'orphan_allowed',
      label: '无来源例外',
      defaultValue: false,
      componentProps: {
        activeText: '允许',
        inactiveText: '否',
      },
    },
    {
      component: 'Input',
      fieldName: 'orphan_reason',
      label: '例外原因',
      componentProps: {
        placeholder: '无来源退货时必填',
      },
    },
    {
      component: 'Select',
      componentProps: {
        options: deptOptions.value,
        clearable: true,
        filterable: true,
      },
      fieldName: 'dept_id',
      label: '销售部门',
      rules: z.string().min(1, '请选择销售部门'),
    },
    {
      component: 'Select',
      componentProps: {
        options: projectOptions.value,
        clearable: true,
        filterable: true,
        onChange: onProjectChange,
      },
      fieldName: 'project_id',
      label: '项目',
    },
    {
      component: 'Input',
      fieldName: 'project_name',
      label: '项目名称',
      dependencies: {
        show: () => false,
        triggerFields: ['project_id'],
      },
    },
    {
      component: 'DatePicker',
      componentProps: {
        type: 'date',
        valueFormat: 'YYYY-MM-DD',
        class: 'w-full',
      },
      fieldName: 'return_date',
      label: '退货日期',
      defaultValue: new Date().toISOString().split('T')[0],
      rules: z.string().min(1, '请选择退货日期'),
    },
    {
      component: 'Textarea',
      componentProps: {
        rows: 2,
      },
      fieldName: 'remark',
      label: '备注',
    },
  ];
}

const [Form, formApi] = useVbenForm({
  layout: 'vertical',
  schema: getFormSchema(),
  showDefaultActions: false,
  wrapperClass: 'grid-cols-1 gap-x-4 md:grid-cols-2',
});

const getTitle = computed(() => {
  return formData.value?.id ? '编辑销售退货单' : '新建销售退货单';
});

async function loadOptions() {
  const [clients, warehouses, goods, depts, projects, salesOuts] = await Promise.all([
    getAllClientApi(),
    getAllWarehouseApi(),
    getAllGoodsApi(),
    getSimpleDeptListApi().catch(() => []),
    getBusinessProjectsAllApi().catch(() => []),
    getSalesOutListApi({ page: 1, pageSize: 200 }).catch(() => ({ items: [] })),
  ]);
  clientOptions.value = clients.map((item: any) => ({
    label: item.name,
    value: item.id,
  }));
  warehouseOptions.value = warehouses.map((item: any) => ({
    label: item.name,
    value: item.id,
  }));
  goodsOptions.value = goods.map((item: any) => ({
    label: `${item.number} - ${item.name}`,
    value: item.id,
    ...item,
  }));
  deptOptions.value = (Array.isArray(depts) ? depts : []).map((item: any) => ({
    label: item.name,
    value: String(item.id),
  }));
  salesOutOptions.value = ((salesOuts as any).items || [])
    .filter((item: any) => ['approved', 'completed'].includes(item.status))
    .map((item: any) => ({
      label: `${item.number} / ${item.client_name || '-'}`,
      value: item.id,
    }));
  const mapped = mapBusinessProjectsToSelectOptions(
    Array.isArray(projects) ? projects : [],
  );
  projectOptions.value = mapped.options;
  projectNameById.value = mapped.nameById;
  formApi.updateSchema?.([
    {
      fieldName: 'client_id',
      componentProps: {
        options: clientOptions.value,
      },
    },
    {
      fieldName: 'warehouse_id',
      componentProps: {
        options: warehouseOptions.value,
      },
    },
    {
      fieldName: 'sales_out_id',
      componentProps: {
        options: salesOutOptions.value,
        clearable: true,
        onChange: handleSalesOutChange,
      },
    },
    {
      fieldName: 'dept_id',
      componentProps: {
        options: deptOptions.value,
        clearable: true,
        filterable: true,
      },
    },
    {
      fieldName: 'project_id',
      componentProps: {
        options: projectOptions.value,
        clearable: true,
        filterable: true,
        onChange: onProjectChange,
      },
    },
  ]);
}

function resetForm() {
  formApi.resetForm();
  tableData.value = [];
}

async function onSubmit() {
  const { valid } = await formApi.validate();
  if (!valid) return;

  if (tableData.value.length === 0) {
    formApi.setFieldValue('goods_error', '请添加商品');
    return;
  }

  confirmLoading.value = true;
  const data = await formApi.getValues();

  try {
    for (const item of tableData.value) {
      if (isBatchManaged(item.goods_id) && !item.batch_id) {
        ElMessage.error(`商品 ${item.goods_name || item.goods_number || ''} 启用了批次管理，请选择批次`);
        confirmLoading.value = false;
        return;
      }
    }

    const submitData = {
      ...data,
      items: tableData.value,
    };

    await (formData.value?.id
      ? updateSalesReturnApi(formData.value.id, submitData as any)
      : createSalesReturnApi(submitData as any));

    visible.value = false;
    emit('success');
  } finally {
    confirmLoading.value = false;
  }
}

async function open(data?: SalesReturn) {
  visible.value = true;
  await loadOptions();
  batchOptionsMap.value = {};

  if (data) {
    const detail = await getSalesReturnDetailApi(data.id);
    formData.value = detail;
    formApi.setValues(detail);
    tableData.value = (detail.items || []).map((item) => ({ ...item })) as SalesReturnItem[];
    await preloadBatchOptions();
  } else {
    formData.value = undefined;
    resetForm();
    generateNumber();
  }
}

async function generateNumber() {
  try {
    const res = await getSalesReturnNumberApi();
    formApi.setFieldValue('number', res.number);
  } catch {
    console.error('生成退货单号失败');
  }
}

function isBatchManaged(goodsId?: string) {
  if (!goodsId) return false;
  const goods = goodsOptions.value.find((g) => g.value === goodsId);
  return !!goods?.enable_batch_control;
}

function getBatchOptions(goodsId?: string) {
  if (!goodsId) return [];
  const batches = batchOptionsMap.value[goodsId] || [];
  return batches.map((item) => ({
    label: `${item.number}${item.remain_quantity != null ? ` (余量:${item.remain_quantity})` : ''}`,
    value: item.id,
  }));
}

function handleBatchChange(item: SalesReturnItem) {
  if (!item.goods_id || !item.batch_id) return;
  const batch = (batchOptionsMap.value[item.goods_id] || []).find((entry) => entry.id === item.batch_id);
  item.batch_number = batch?.number;
}

async function loadBatchOptions(goodsId: string) {
  const values = await formApi.getValues();
  const warehouseId = values.warehouse_id;
  if (!warehouseId || !goodsId) return;

  const res = await getBatchListApi({
    warehouse_id: warehouseId,
    goods_id: goodsId,
    page: 1,
    pageSize: 200,
  });
  batchOptionsMap.value = {
    ...batchOptionsMap.value,
    [goodsId]: (res.items || []).filter((item) => Number(item.remain_quantity || 0) > 0),
  };
}

async function preloadBatchOptions() {
  const goodsIds = Array.from(new Set(tableData.value.map((item) => item.goods_id).filter(Boolean)));
  for (const goodsId of goodsIds) {
    if (isBatchManaged(goodsId)) {
      await loadBatchOptions(goodsId);
    }
  }
}

async function addGoods(goods: any) {
  const values = await formApi.getValues();
  if (values.sales_out_id && !values.orphan_allowed) {
    ElMessage.warning('已关联出库单时只能从来源明细退货，请清空来源单或勾选无来源例外');
    return;
  }
  if (!values.warehouse_id) {
    ElMessage.warning('请先选择仓库');
    return;
  }

  const exists = tableData.value.some((item) => item.goods_id === goods.id);
  if (exists) return;

  tableData.value.push({
    goods_id: goods.id,
    goods_name: goods.name,
    goods_number: goods.number,
    goods_spec: goods.spec || goods.specification,
    unit_id: goods.unit_id,
    unit_name: goods.unit_name,
    return_quantity: 1,
    price: goods.retail_price || 0,
    tax_profile_id: goods.output_tax_id || '',
    tax_rate: Number(goods.output_tax_rate) || 0,
    price_includes_tax: !!goods.output_price_includes_tax,
  } as any);

  if (goods.enable_batch_control) {
    await loadBatchOptions(goods.id);
  }

}

function removeGoods(index: number) {
  tableData.value.splice(index, 1);
}

function calculateTotal(item: SalesReturnItem) {
  const amount = taxedLineAmount(item.return_quantity, item.price, item as any);
  item.total_amount = Number(amount.toFixed(2));
  return item.total_amount;
}

const totalAmount = computed(() => {
  return tableData.value.reduce((sum, item) => sum + (item.total_amount || 0), 0);
});

defineExpose({ open });
</script>

<template>
  <ZqDialog
    v-model="visible"
    :title="getTitle"
    :confirm-loading="confirmLoading"
    width="900px"
    @confirm="onSubmit"
  >
    <Form class="mx-4" />
    <template #footer-left>
      <ElButton type="primary" @click="resetForm">重置</ElButton>
    </template>

    <div class="mx-4 mb-4">
      <div class="mb-2 flex items-center justify-between">
        <h4 class="font-medium">商品明细</h4>
      </div>

      <table class="w-full border-collapse border">
        <thead>
          <tr class="bg-gray-100">
            <th class="border p-2 w-10">序号</th>
            <th class="border p-2">商品编号</th>
            <th class="border p-2">商品名称</th>
            <th class="border p-2">规格</th>
            <th class="border p-2 w-20">单位</th>
            <th class="border p-2 w-56">批次</th>
            <th class="border p-2 w-24">退货数量</th>
            <th class="border p-2 w-24">单价</th>
            <th class="border p-2 w-20">税率%</th>
            <th class="border p-2 w-24">金额</th>
            <th class="border p-2 w-16">操作</th>
          </tr>
        </thead>
        <tbody>
          <tr v-for="(item, index) in tableData" :key="index">
            <td class="border p-2 text-center">{{ index + 1 }}</td>
            <td class="border p-2">{{ item.goods_number }}</td>
            <td class="border p-2">{{ item.goods_name }}</td>
            <td class="border p-2">{{ item.goods_spec || '-' }}</td>
            <td class="border p-2">{{ item.unit_name }}</td>
            <td class="border p-2">
              <ElSelect
                v-if="isBatchManaged(item.goods_id)"
                v-model="item.batch_id"
                placeholder="选择批次"
                filterable
                clearable
                style="width: 100%;"
                @change="handleBatchChange(item)"
              >
                <ElOption
                  v-for="batch in getBatchOptions(item.goods_id)"
                  :key="batch.value"
                  :label="batch.label"
                  :value="batch.value"
                />
              </ElSelect>
              <span v-else class="text-gray-400">无需批次</span>
            </td>
            <td class="border p-2">
              <input
                v-model.number="item.return_quantity"
                type="number"
                class="w-full px-2 py-1 border rounded"
                @change="calculateTotal(item)"
              />
            </td>
            <td class="border p-2">
              <input
                v-model.number="item.price"
                type="number"
                class="w-full px-2 py-1 border rounded"
                @change="calculateTotal(item)"
              />
            </td>
            <td class="border p-2">
              <ErpTaxRateSelect
                v-model="item.tax_profile_id"
                @change="(tax) => { applyTaxProfile(item, tax, 'price'); calculateTotal(item); }"
              />
            </td>
            <td class="border p-2 text-right">{{ calculateTotal(item) }}</td>
            <td class="border p-2">
              <ElButton type="danger" link size="small" @click="removeGoods(index)">移除</ElButton>
            </td>
          </tr>
          <tr v-if="tableData.length === 0">
            <td colspan="11" class="border p-4 text-center text-gray-400">暂无数据</td>
          </tr>
        </tbody>
      </table>

      <div class="mt-4 flex flex-col gap-4 lg:flex-row lg:items-end lg:justify-between">
        <div class="rounded-lg border border-[var(--el-border-color-lighter)] bg-[var(--el-fill-color-lighter)] px-4 py-3">
          <div class="text-xs text-[var(--el-text-color-secondary)]">销售退货总金额</div>
          <div class="mt-1 text-[22px] font-semibold text-[var(--el-color-warning)]">
            {{ totalAmount.toFixed(2) }}
          </div>
          <div class="mt-1 text-xs text-[var(--el-text-color-secondary)]">已录入 {{ tableData.length }} 条商品明细</div>
        </div>
        <div class="w-full max-w-[420px] rounded-lg border border-[var(--el-border-color-lighter)] bg-white px-4 py-3 shadow-sm">
          <div class="mb-2 flex items-center justify-between">
            <div class="text-sm font-medium text-[var(--el-text-color-primary)]">快捷添加商品</div>
            <div class="text-xs text-[var(--el-text-color-secondary)]">上下键选择，回车确认</div>
          </div>
          <ErpGoodsQuickPicker
            placeholder="输入商品编号或名称"
            tip="自动模糊搜索，支持上下键选择，回车直接添加"
            @select="addGoods"
          />
        </div>
      </div>
    </div>
  </ZqDialog>
</template>
