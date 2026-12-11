<script lang="ts" setup>
import type { VbenFormSchema } from '#/adapter/form';
import type { SalesOrder, SalesOrderItem } from '#/api/core/sales';

import { computed, ref } from 'vue';

import ErpGoodsQuickPicker from '#/components/erp-goods-quick-picker/index.vue';
import ErpTaxRateSelect from '#/components/erp-tax-rate-select/index.vue';
import { ZqDialog } from '#/components/zq-dialog';

import { ElButton } from 'element-plus';

import { useVbenForm, z } from '#/adapter/form';

import {
  createSalesOrderApi,
  getSalesOrderDetailApi,
  updateSalesOrderApi,
  getSalesOrderNumberApi,
} from '#/api/core/sales';
import { getAllClientApi, getAllWarehouseApi, getAllGoodsApi } from '#/api/core/erp-base';
import { getSimpleDeptListApi } from '#/api/core/dept';
import {
  getBusinessProjectsAllApi,
  mapBusinessProjectsToSelectOptions,
} from '#/api/core/erp-project';
import { applyTaxProfile, taxedLineAmount } from '#/utils/goods-tax';

const emit = defineEmits(['success']);

const formData = ref<SalesOrder>();
const visible = ref(false);
const confirmLoading = ref(false);

const clientOptions = ref<any[]>([]);
const warehouseOptions = ref<any[]>([]);
const goodsOptions = ref<any[]>([]);
const deptOptions = ref<any[]>([]);
const projectOptions = ref<any[]>([]);
const projectNameById = ref<Record<string, string>>({});
const tableData = ref<SalesOrderItem[]>([]);

function onProjectChange(id?: string) {
  formApi.setFieldValue('project_name', id ? projectNameById.value[id] || '' : '');
}

function getFormSchema(): VbenFormSchema[] {
  return [
    {
      component: 'Input',
      fieldName: 'number',
      label: '订单编号',
      rules: z.string().min(1, '请输入订单编号'),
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
      component: 'Input',
      fieldName: 'contact',
      label: '联系人',
    },
    {
      component: 'Input',
      fieldName: 'phone',
      label: '联系电话',
    },
    {
      component: 'DatePicker',
      componentProps: {
        type: 'date',
        valueFormat: 'YYYY-MM-DD',
        class: 'w-full',
      },
      fieldName: 'order_date',
      label: '订单日期',
      defaultValue: new Date().toISOString().split('T')[0],
      rules: z.string().min(1, '请选择订单日期'),
    },
    {
      component: 'DatePicker',
      componentProps: {
        type: 'date',
        valueFormat: 'YYYY-MM-DD',
        class: 'w-full',
      },
      fieldName: 'delivery_date',
      label: '交货日期',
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
  return formData.value?.id ? '编辑销售订单' : '新建销售订单';
});

async function loadOptions() {
  const [clients, warehouses, goods, depts, projects] = await Promise.all([
    getAllClientApi(),
    getAllWarehouseApi(),
    getAllGoodsApi({ can_sale: true }),
    getSimpleDeptListApi().catch(() => []),
    getBusinessProjectsAllApi().catch(() => []),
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
    const submitData = {
      ...data,
      items: tableData.value,
    };

    await (formData.value?.id
      ? updateSalesOrderApi(formData.value.id, submitData as any)
      : createSalesOrderApi(submitData as any));

    visible.value = false;
    emit('success');
  } finally {
    confirmLoading.value = false;
  }
}

async function open(data?: SalesOrder) {
  visible.value = true;
  await loadOptions();

  if (data) {
    const detail = await getSalesOrderDetailApi(data.id);
    formData.value = detail;
    formApi.setValues(detail);
    tableData.value = (detail.items || []).map((item) => ({ ...item })) as SalesOrderItem[];
  } else {
    formData.value = undefined;
    resetForm();
    generateNumber();
  }
}

async function generateNumber() {
  try {
    const res = await getSalesOrderNumberApi();
    formApi.setFieldValue('number', res.number);
  } catch {
    console.error('生成订单编号失败');
  }
}

function addGoods(goods: any) {
  const exists = tableData.value.some((item) => item.goods_id === goods.id);
  if (exists) return;

  tableData.value.push({
    goods_id: goods.id,
    goods_name: goods.name,
    goods_number: goods.number,
    goods_spec: goods.spec,
    unit_id: goods.unit_id,
    unit_name: goods.unit_name,
    sales_quantity: 1,
    sales_price: goods.retail_price || 0,
    discount_rate: 0,
    tax_profile_id: goods.output_tax_id || '',
    tax_rate: Number(goods.output_tax_rate) || 0,
    price_includes_tax: !!goods.output_price_includes_tax,
  } as any);
}

function removeGoods(index: number) {
  tableData.value.splice(index, 1);
}

function calculateTotal(item: SalesOrderItem) {
  const amount = taxedLineAmount(item.sales_quantity, item.sales_price, item as any);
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
            <th class="border p-2 w-24">数量</th>
            <th class="border p-2 w-24">单价</th>
            <th class="border p-2 w-20">折扣率%</th>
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
              <input
                v-model.number="item.sales_quantity"
                type="number"
                class="w-full px-2 py-1 border rounded"
                @change="calculateTotal(item)"
              />
            </td>
            <td class="border p-2">
              <input
                v-model.number="item.sales_price"
                type="number"
                class="w-full px-2 py-1 border rounded"
                @change="calculateTotal(item)"
              />
            </td>
            <td class="border p-2">
              <input
                v-model.number="item.discount_rate"
                type="number"
                class="w-full px-2 py-1 border rounded"
              />
            </td>
            <td class="border p-2">
              <ErpTaxRateSelect
                v-model="item.tax_profile_id"
                @change="(tax) => { applyTaxProfile(item, tax, 'sales_price'); calculateTotal(item); }"
              />
            </td>
            <td class="border p-2 text-right">{{ calculateTotal(item) }}</td>
            <td class="border p-2">
              <ElButton type="danger" link size="small" @click="removeGoods(index)">移除</ElButton>
            </td>
          </tr>
          <tr v-if="tableData.length === 0">
            <td colspan="12" class="border p-4 text-center text-gray-400">暂无数据</td>
          </tr>
        </tbody>
      </table>

      <div class="mt-4 flex flex-col gap-4 lg:flex-row lg:items-end lg:justify-between">
        <div class="rounded-lg border border-[var(--el-border-color-lighter)] bg-[var(--el-fill-color-lighter)] px-4 py-3">
          <div class="text-xs text-[var(--el-text-color-secondary)]">订单总金额</div>
          <div class="mt-1 text-[22px] font-semibold text-[var(--el-color-warning)]">
            {{ totalAmount.toFixed(2) }}
          </div>
          <div class="mt-1 text-xs text-[var(--el-text-color-secondary)]">
            已录入 {{ tableData.length }} 条商品明细
          </div>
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
