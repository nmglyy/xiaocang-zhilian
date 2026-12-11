<script lang="ts" setup>
import type {
  GoodsCreate,
  GoodsListItem,
} from '#/api/core/goods';

import { h, onMounted, reactive, ref } from 'vue';

import { Page } from '@vben/common-ui';
import { $t } from '@vben/locales';
import { Edit, Eye, MoreHorizontal, Plus, Trash2 } from '@vben/icons';
import { getPublicFileUrl } from '#/api/core/file';

import BatchManager from './batch.vue';
import InventoryManager from './inventory.vue';
import ImageManager from './image.vue';
import BomManager from './bom.vue';

import {
  ElButton,
  ElDialog,
  ElDropdown,
  ElDropdownItem,
  ElDropdownMenu,
  ElForm,
  ElFormItem,
  ElInput,
  ElMessage,
  ElMessageBox,
  ElOption,
  ElSelect,
  ElSwitch,
  ElTag,
  ElInputNumber,
} from 'element-plus';

import { getAllSupplierApi, getTaxRateOptionsApi } from '#/api/core/erp-base';
import {
  createGoodsApi,
  deleteGoodsApi,
  getAllGoodsBrandApi,
  getGoodsCategoryListApi,
  getGoodsUnitListApi,
  getGoodsDetailApi,
  getGoodsListApi,
  updateGoodsApi,
} from '#/api/core/goods';
import { useZqTable } from '#/components/zq-table';

defineOptions({ name: 'GoodsManager' });
type SelectOption = { label: string; value: string };

// 列表 API
const fetchGoodsList = async (params: any) => {
  const res = await getGoodsListApi({
    page: params.page.currentPage,
    pageSize: params.page.pageSize,
    number: params.form?.number,
    name: params.form?.name,
    barcode: params.form?.barcode,
    category_id: params.form?.category_id,
    brand_id: params.form?.brand_id,
    unit_id: params.form?.unit_id,
    goods_type: params.form?.goods_type || undefined,
    is_active: params.form?.is_active,
  });
  return {
    items: res.items,
    total: res.total,
  };
};

// 使用 ZqTable
const [Grid, gridApi] = useZqTable({
  gridOptions: {
    columns: [
      {
        key: 'main_image_url',
        title: $t('goods.table.image'),
        width: 80,
        align: 'center',
        cellRenderer: ({ rowData }: any) => {
          const fileId = rowData.main_image_id;
          const rawUrl = rowData.main_image_url || '';
          // 后端本地 url 可能是 goods_images/xxx，不能直接当 img src
          const usableUrl =
            rawUrl.startsWith('http://') ||
            rawUrl.startsWith('https://') ||
            rawUrl.startsWith('/api/') ||
            rawUrl.startsWith('/basic-api/')
              ? rawUrl
              : '';
          const mainImageUrl = fileId
            ? getPublicFileUrl(String(fileId))
            : usableUrl;
          return h(
            'div',
            { class: 'flex items-center justify-center p-1' },
            [
              mainImageUrl 
                ? h('img', { 
                    src: mainImageUrl, 
                    class: 'w-12 h-12 rounded object-cover border border-gray-100' 
                  })
                : h('div', { 
                    class: 'w-12 h-12 rounded bg-gray-50 flex items-center justify-center text-gray-300 text-xs border border-gray-50' 
                  }, 'No Img')
            ]
          );
        },
      },
      {
        key: 'number',
        title: $t('goods.table.number'),
        width: 120,
      },
      {
        key: 'name',
        title: $t('goods.table.name'),
        minWidth: 200,
        slots: { default: 'cell-name' },
      },
      {
        key: 'category',
        title: $t('goods.table.category'),
        width: 120,
        slots: { default: 'cell-category' },
      },
      {
        key: 'brand',
        title: $t('goods.table.brand'),
        width: 120,
        slots: { default: 'cell-brand' },
      },
      {
        key: 'unit',
        title: $t('goods.table.unit'),
        width: 100,
        slots: { default: 'cell-unit' },
      },
      {
        key: 'goods_type',
        title: $t('goods.table.goodsType'),
        width: 90,
        align: 'center',
        slots: { default: 'cell-goods_type' },
      },
      { key: 'barcode', title: $t('goods.table.barcode'), width: 120 },
      { key: 'spec', title: $t('goods.table.spec'), width: 100 },
      {
        key: 'purchase_price',
        title: $t('goods.table.purchasePrice'),
        width: 100,
        align: 'right',
      },
      {
        key: 'retail_price',
        title: $t('goods.table.retailPrice'),
        width: 100,
        align: 'right',
      },
      {
        key: 'is_active',
        title: $t('goods.table.status'),
        width: 80,
        align: 'center',
        slots: { default: 'cell-is_active' },
      },
      {
        key: 'can_sale',
        title: $t('goods.table.canSale'),
        width: 88,
        align: 'center',
        slots: { default: 'cell-can_sale' },
      },
      {
        key: 'can_purchase',
        title: $t('goods.table.canPurchase'),
        width: 88,
        align: 'center',
        slots: { default: 'cell-can_purchase' },
      },
      {
        key: 'can_produce',
        title: $t('goods.table.canProduce'),
        width: 88,
        align: 'center',
        slots: { default: 'cell-can_produce' },
      },
      {
        key: 'supply_type',
        title: '供给类型',
        width: 96,
        align: 'center',
        slots: { default: 'cell-supply_type' },
      },
      {
        key: 'enable_batch_control',
        title: $t('goods.main.batchManagement'),
        width: 100,
        align: 'center',
        cellRenderer: ({ rowData }: any) =>
          h(
            'div',
            { class: 'flex items-center justify-center' },
            [
              h(ElSwitch, {
                modelValue: !!rowData?.enable_batch_control,
                disabled: true,
                inlinePrompt: true,
                activeText: $t('goods.form.switchOn'),
                inactiveText: $t('goods.form.switchOff'),
              }),
            ],
          ),
      },
      {
        key: 'enable_inventory_warning',
        title: $t('goods.form.inventoryWarningLabel'),
        width: 120,
        align: 'center',
        cellRenderer: ({ rowData }: any) =>
          h(
            'div',
            { class: 'flex items-center justify-center' },
            [
              h(ElSwitch, {
                modelValue: !!rowData?.enable_inventory_warning,
                disabled: true,
                inlinePrompt: true,
                activeText: $t('goods.form.switchOn'),
                inactiveText: $t('goods.form.switchOff'),
              }),
            ],
          ),
      },
      {
        key: 'actions',
        title: $t('goods.table.actions'),
        width: 250,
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
        query: fetchGoodsList,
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
        label: $t('goods.table.number'),
        component: 'Input',
        componentProps: {
          placeholder: $t('goods.table.numberPlaceholder'),
        },
      },
      {
        fieldName: 'name',
        label: $t('goods.table.name'),
        component: 'Input',
        componentProps: {
          placeholder: $t('goods.table.namePlaceholder'),
        },
      },
      {
        fieldName: 'barcode',
        label: $t('goods.table.barcode'),
        component: 'Input',
        componentProps: {
          placeholder: $t('goods.table.barcodePlaceholder'),
        },
      },
      {
        fieldName: 'category_id',
        label: $t('goods.table.category'),
        component: 'Select',
        componentProps: {
          options: [],
          placeholder: $t('goods.main.categoryPlaceholder'),
        },
      },
      {
        fieldName: 'brand_id',
        label: $t('goods.table.brand'),
        component: 'Select',
        componentProps: {
          options: [],
          clearable: true,
          placeholder: $t('goods.table.brandPlaceholder'),
        },
      },
      {
        fieldName: 'unit_id',
        label: $t('goods.table.unit'),
        component: 'Select',
        componentProps: {
          options: [],
          placeholder: $t('goods.table.unitPlaceholder'),
        },
      },
      {
        fieldName: 'goods_type',
        label: $t('goods.table.goodsType'),
        component: 'Select',
        componentProps: {
          clearable: true,
          options: [
            { label: $t('goods.main.statusAll'), value: '' },
            { label: $t('goods.type.physical'), value: 'physical' },
            { label: $t('goods.type.service'), value: 'service' },
            { label: $t('goods.type.package'), value: 'package' },
          ],
          placeholder: $t('goods.form.goodsTypePlaceholder'),
        },
      },
      {
        fieldName: 'is_active',
        label: $t('goods.table.status'),
        component: 'Select',
        componentProps: {
          options: [
            { label: $t('goods.main.statusAll'), value: '' },
            { label: $t('goods.main.statusActive'), value: true },
            { label: $t('goods.main.statusInactive'), value: false },
          ],
        },
      },
    ],
    showCollapseButton: false,
    submitOnChange: false,
  },
});

const selectedItems = ref<GoodsListItem[]>([]);

// 库存管理弹窗
const inventoryVisible = ref(false);
const inventoryGoodsId = ref('');
const inventoryTitle = ref('');

// 批次管理弹窗
const batchVisible = ref(false);
const batchGoodsId = ref('');
const batchTitle = ref('');

// 图片管理弹窗
const imageVisible = ref(false);
const imageGoodsId = ref('');
const imageTitle = ref('');

// BOM 管理弹窗（套餐）
const bomVisible = ref(false);
const bomGoodsId = ref('');
const bomGoodsName = ref('');
const bomTitle = ref('');

// 表单弹窗
const dialogVisible = ref(false);
const dialogTitle = ref('');
const isEdit = ref(false);
const editId = ref('');
const formData = reactive<GoodsCreate>({
  number: '',
  name: '',
  barcode: '',
  category_id: '',
  brand_id: '',
  unit_id: '',
  default_supplier_id: '',
  input_tax_id: '',
  output_tax_id: '',
  goods_type: 'physical',
  spec: '',
  enable_batch_control: false,
  shelf_life_days: 0,
  shelf_life_warning_days: 0,
  enable_inventory_warning: false,
  inventory_upper: 0,
  inventory_lower: 0,
  lead_time_days: 0,
  safety_days: 0,
  purchase_price: 0,
  retail_price: 0,
  level_price1: 0,
  level_price2: 0,
  level_price3: 0,
  can_sale: true,
  can_purchase: true,
  can_produce: false,
  supply_type: 'buy' as 'make' | 'buy' | 'subcontract' | 'phantom',
  remark: '',
  is_active: true,
});

const supplyTypeOptions = [
  { label: '自制', value: 'make' },
  { label: '采购', value: 'buy' },
  { label: '委外', value: 'subcontract' },
  { label: '虚拟件', value: 'phantom' },
];

function supplyTypeLabel(v?: string) {
  return supplyTypeOptions.find((o) => o.value === v)?.label || v || '采购';
}

function onSupplyTypeChange(v: string) {
  formData.supply_type = v as typeof formData.supply_type;
  if (v === 'make') {
    formData.can_produce = true;
    formData.can_purchase = false;
  } else if (v === 'buy' || v === 'subcontract') {
    formData.can_produce = false;
    formData.can_purchase = true;
  } else if (v === 'phantom') {
    formData.can_produce = false;
    formData.can_purchase = false;
  }
}

// 选项数据
const categoryOptions = ref<SelectOption[]>([]);
const brandOptions = ref<SelectOption[]>([]);
const unitOptions = ref<SelectOption[]>([]);
const supplierOptions = ref<SelectOption[]>([]);
const taxRateOptions = ref<SelectOption[]>([]);

function handleSelectionChange(items: Record<string, any>[]) {
  selectedItems.value = items as GoodsListItem[];
}

// 新增
function handleCreate() {
  isEdit.value = false;
  editId.value = '';
  dialogTitle.value = $t('goods.form.createTitle');
  resetForm();
  dialogVisible.value = true;
}

// 编辑
async function handleEdit(row: GoodsListItem) {
  isEdit.value = true;
  editId.value = row.id;
  dialogTitle.value = $t('goods.form.editTitle');

  const detail = await getGoodsDetailApi(row.id);

  Object.assign(formData, {
    number: detail.number,
    name: detail.name,
    barcode: detail.barcode,
    category_id: detail.category_id,
    brand_id: detail.brand_id || '',
    unit_id: detail.unit_id,
    default_supplier_id: detail.default_supplier_id || '',
    input_tax_id: detail.input_tax_id || '',
    output_tax_id: detail.output_tax_id || '',
    goods_type: detail.goods_type || 'physical',
    spec: detail.spec,
    enable_batch_control: detail.enable_batch_control,
    shelf_life_days: detail.shelf_life_days,
    shelf_life_warning_days: detail.shelf_life_warning_days,
    enable_inventory_warning: detail.enable_inventory_warning,
    inventory_upper: detail.inventory_upper,
    inventory_lower: detail.inventory_lower,
    lead_time_days: detail.lead_time_days ?? 0,
    safety_days: detail.safety_days ?? 0,
    purchase_price: detail.purchase_price,
    retail_price: detail.retail_price,
    level_price1: detail.level_price1,
    level_price2: detail.level_price2,
    level_price3: detail.level_price3,
    can_sale: detail.can_sale ?? true,
    can_purchase: detail.can_purchase ?? true,
    can_produce: detail.can_produce ?? false,
    supply_type:
      (detail as any).supply_type ||
      (detail.can_produce ? 'make' : detail.can_purchase === false ? 'phantom' : 'buy'),
    remark: detail.remark,
    is_active: detail.is_active,
  });

  dialogVisible.value = true;
}

// 删除
async function handleDelete(row: GoodsListItem) {
  try {
    await ElMessageBox.confirm(
      $t('goods.deleteConfirm', { name: row.name }),
      $t('goods.deleteConfirmTitle'),
      {
        confirmButtonText: $t('common.confirm'),
        cancelButtonText: $t('common.cancel'),
        type: 'warning',
      },
    );
    await deleteGoodsApi(row.id);
    ElMessage.success($t('goods.deleteSuccess'));
    gridApi.reload();
  } catch {
    // 用户取消
  }
}

// 保存
async function handleSave() {
  try {
    const payload = {
      ...formData,
      brand_id: formData.brand_id || undefined,
      default_supplier_id: formData.default_supplier_id || null,
    };
    if (isEdit.value) {
      await updateGoodsApi(editId.value, payload);
      ElMessage.success($t('goods.updateSuccess'));
    } else {
      await createGoodsApi(payload);
      ElMessage.success($t('goods.createSuccess'));
    }
    dialogVisible.value = false;
    gridApi.reload();
  } catch (error) {
    console.error('保存失败:', error);
  }
}

// 重置表单
function resetForm() {
  Object.assign(formData, {
    number: '',
    name: '',
    barcode: '',
    category_id: '',
    brand_id: '',
    unit_id: '',
    default_supplier_id: '',
    input_tax_id: '',
    output_tax_id: '',
    goods_type: 'physical',
    spec: '',
    enable_batch_control: false,
    shelf_life_days: 0,
    shelf_life_warning_days: 0,
    enable_inventory_warning: false,
    inventory_upper: 0,
    inventory_lower: 0,
    lead_time_days: 0,
    safety_days: 0,
    purchase_price: 0,
    retail_price: 0,
    level_price1: 0,
    level_price2: 0,
    level_price3: 0,
    can_sale: true,
    can_purchase: true,
    can_produce: false,
    supply_type: 'buy',
    remark: '',
    is_active: true,
  });
}

// 处理更多菜单命令
function handleCommand(command: string, row: GoodsListItem) {
  switch (command) {
    case 'inventory': {
      inventoryGoodsId.value = row.id;
      inventoryTitle.value = `${$t('goods.form.inventoryButton')} - ${row.name}`;
      inventoryVisible.value = true;
      break;
    }
    case 'batch': {
      batchGoodsId.value = row.id;
      batchTitle.value = `${$t('goods.form.batchButton')} - ${row.name}`;
      batchVisible.value = true;
      break;
    }
    case 'image': {
      imageGoodsId.value = row.id;
      imageTitle.value = `${$t('goods.form.imageButton')} - ${row.name}`;
      imageVisible.value = true;
      break;
    }
    case 'bom': {
      bomGoodsId.value = row.id;
      bomGoodsName.value = row.name;
      bomTitle.value = `${$t('goods.form.bomButton')} - ${row.name}`;
      bomVisible.value = true;
      break;
    }
  }
}

// 加载选项数据
async function loadOptions() {
  const [categories, brands, units, suppliers, taxRates] = await Promise.all([
    getGoodsCategoryListApi(),
    getAllGoodsBrandApi(),
    getGoodsUnitListApi(),
    getAllSupplierApi(),
    getTaxRateOptionsApi(),
  ]);

  categoryOptions.value = categories.items.map((item) => ({
    label: item.name,
    value: item.id,
  }));

  brandOptions.value = (brands || []).map((item) => ({
    label: item.name,
    value: item.id,
  }));

  unitOptions.value = units.items.map((item) => ({
    label: item.name,
    value: item.id,
  }));

  supplierOptions.value = (suppliers || []).map((item: any) => ({
    label: item.name,
    value: item.id,
  }));

  taxRateOptions.value = (taxRates || []).map((item) => ({
    label: `${item.name} ${item.rate}%${item.price_includes_tax ? ' 含税' : ''}`,
    value: item.id,
  }));

  gridApi.formApi.updateSchema([
    {
      fieldName: 'category_id',
      componentProps: {
        options: categoryOptions.value,
      },
    },
    {
      fieldName: 'brand_id',
      componentProps: {
        options: brandOptions.value,
        clearable: true,
      },
    },
    {
      fieldName: 'unit_id',
      componentProps: {
        options: unitOptions.value,
      },
    },
  ]);
}

onMounted(() => {
  loadOptions();
});

function goodsTypeLabel(type?: string) {
  if (type === 'service') return $t('goods.type.service');
  if (type === 'package') return $t('goods.type.package');
  return $t('goods.type.physical');
}

function goodsTypeTagType(type?: string): 'success' | 'warning' | 'info' | 'primary' {
  if (type === 'service') return 'warning';
  if (type === 'package') return 'primary';
  return 'success';
}
</script>

<template>
  <Page auto-content-height>
    <Grid @selection-change="handleSelectionChange">
      <!-- 工具栏操作 -->
      <template #toolbar-actions>
        <ElButton type="primary" :icon="Plus" @click="handleCreate">
          {{ $t('goods.main.createButton') }}
        </ElButton>
      </template>

      <!-- 商品名列 -->
      <template #cell-name="{ row }">
        <div class="flex items-center gap-2">
          <ElTag v-if="!row.is_active" type="info" size="small">{{ $t('goods.statusInactive') }}</ElTag>
          <span>{{ row.name }}</span>
        </div>
      </template>

      <!-- 分类列 -->
      <template #cell-category="{ row }">
        {{ row.category_name || row.category?.name || '-' }}
      </template>

      <!-- 品牌列 -->
      <template #cell-brand="{ row }">
        {{ row.brand_name || row.brand?.name || '-' }}
      </template>

      <!-- 单位列 -->
      <template #cell-unit="{ row }">
        {{ row.unit_name || row.unit?.name || '-' }}
      </template>

      <template #cell-goods_type="{ row }">
        <ElTag :type="goodsTypeTagType(row.goods_type)" size="small">
          {{ goodsTypeLabel(row.goods_type) }}
        </ElTag>
      </template>

      <!-- 状态列 -->
      <template #cell-is_active="{ row }">
        <ElTag :type="row.is_active ? 'success' : 'info'" size="small">
          {{ row.is_active ? $t('goods.batch.statusActive') : $t('goods.batch.statusInactive') }}
        </ElTag>
      </template>
      <template #cell-can_sale="{ row }">
        <ElTag :type="row.can_sale !== false ? 'success' : 'info'" size="small">
          {{ row.can_sale !== false ? $t('common.yes') : $t('common.no') }}
        </ElTag>
      </template>
      <template #cell-can_purchase="{ row }">
        <ElTag :type="row.can_purchase !== false ? 'success' : 'info'" size="small">
          {{ row.can_purchase !== false ? $t('common.yes') : $t('common.no') }}
        </ElTag>
      </template>
      <template #cell-supply_type="{ row }">
        <ElTag size="small">{{ supplyTypeLabel(row.supply_type) }}</ElTag>
      </template>

      <template #cell-can_produce="{ row }">
        <ElTag :type="row.can_produce ? 'success' : 'info'" size="small">
          {{ row.can_produce ? $t('common.yes') : $t('common.no') }}
        </ElTag>
      </template>

      <!-- 操作列 -->
      <template #cell-actions="{ row }">
        <ElButton link type="primary" :icon="Edit" @click="handleEdit(row)">
          {{ $t('goods.form.editButton') }}
        </ElButton>
        <ElButton link type="danger" :icon="Trash2" @click="handleDelete(row)">
          {{ $t('goods.form.deleteButton') }}
        </ElButton>
        <ElDropdown
          trigger="click"
          @command="(cmd: string) => handleCommand(cmd, row)"
        >
          <ElButton link type="primary" :icon="MoreHorizontal"> {{ $t('goods.form.moreButton') }} </ElButton>
          <template #dropdown>
            <ElDropdownMenu>
              <ElDropdownItem command="inventory">
                {{ $t('goods.form.inventoryButton') }}
              </ElDropdownItem>
              <ElDropdownItem v-if="row.enable_batch_control" command="batch">
                {{ $t('goods.form.batchButton') }}
              </ElDropdownItem>
              <ElDropdownItem command="image" :icon="Eye">
                {{ $t('goods.form.imageButton') }}
              </ElDropdownItem>
              <ElDropdownItem v-if="row.goods_type === 'package'" command="bom">
                {{ $t('goods.form.bomButton') }}
              </ElDropdownItem>
            </ElDropdownMenu>
          </template>
        </ElDropdown>
      </template>
    </Grid>

    <!-- 编辑弹窗 -->
    <ElDialog v-model="dialogVisible" :title="dialogTitle" width="800px">
      <ElForm :model="formData" label-width="120px">
        <ElFormItem :label="$t('goods.form.numberLabel')" required>
          <ElInput v-model="formData.number" :placeholder="$t('goods.form.numberPlaceholder')" />
        </ElFormItem> 
        <ElFormItem :label="$t('goods.form.nameLabel')" required>
          <ElInput v-model="formData.name" :placeholder="$t('goods.form.namePlaceholder')" />
        </ElFormItem>
        <ElFormItem :label="$t('goods.form.barcodeLabel')">
          <ElInput v-model="formData.barcode" :placeholder="$t('goods.form.barcodePlaceholder')" />
        </ElFormItem>
        <ElFormItem :label="$t('goods.form.categoryLabel')" required>
          <ElSelect v-model="formData.category_id" style="width: 200px" :placeholder="$t('goods.form.categoryPlaceholder')">
            <ElOption
              v-for="item in categoryOptions"
              :key="item.value"
              :label="item.label"
              :value="item.value"
            />
          </ElSelect>
        </ElFormItem>
        <ElFormItem :label="$t('goods.form.brandLabel')">
          <ElSelect
            v-model="formData.brand_id"
            clearable
            style="width: 200px"
            :placeholder="$t('goods.form.brandPlaceholder')"
          >
            <ElOption
              v-for="item in brandOptions"
              :key="item.value"
              :label="item.label"
              :value="item.value"
            />
          </ElSelect>
        </ElFormItem>
        <ElFormItem :label="$t('goods.form.unitLabel')" required>
          <ElSelect v-model="formData.unit_id" style="width: 200px" :placeholder="$t('goods.form.unitPlaceholder')">
            <ElOption
              v-for="item in unitOptions"
              :key="item.value"
              :label="item.label"
              :value="item.value"
            />
          </ElSelect>
        </ElFormItem>
        <ElFormItem label="默认供应商">
          <ElSelect
            v-model="formData.default_supplier_id"
            clearable
            filterable
            style="width: 200px"
            placeholder="补货转采购优先使用"
          >
            <ElOption
              v-for="item in supplierOptions"
              :key="item.value"
              :label="item.label"
              :value="item.value"
            />
          </ElSelect>
        </ElFormItem>
        <ElFormItem label="进项税">
          <ElSelect
            v-model="formData.input_tax_id"
            clearable
            filterable
            style="width: 240px"
            placeholder="采购选商品时带入"
          >
            <ElOption
              v-for="item in taxRateOptions"
              :key="item.value"
              :label="item.label"
              :value="item.value"
            />
          </ElSelect>
        </ElFormItem>
        <ElFormItem label="销项税">
          <ElSelect
            v-model="formData.output_tax_id"
            clearable
            filterable
            style="width: 240px"
            placeholder="销售选商品时带入"
          >
            <ElOption
              v-for="item in taxRateOptions"
              :key="item.value"
              :label="item.label"
              :value="item.value"
            />
          </ElSelect>
        </ElFormItem>
        <ElFormItem :label="$t('goods.form.goodsTypeLabel')" required>
          <ElSelect
            v-model="formData.goods_type"
            style="width: 200px"
            :placeholder="$t('goods.form.goodsTypePlaceholder')"
          >
            <ElOption :label="$t('goods.type.physical')" value="physical" />
            <ElOption :label="$t('goods.type.service')" value="service" />
            <ElOption :label="$t('goods.type.package')" value="package" />
          </ElSelect>
          <div v-if="formData.goods_type === 'package'" class="mt-1 text-xs text-gray-400">
            {{ $t('goods.form.packageHint') }}
          </div>
        </ElFormItem>
        <ElFormItem :label="$t('goods.form.specLabel')">
          <ElInput v-model="formData.spec" :placeholder="$t('goods.form.specPlaceholder')" />
        </ElFormItem>
        
        <!-- 价格信息 -->
        <ElFormItem :label="$t('goods.form.priceInfoLabel')">
          <div class="grid grid-cols-2 gap-4">
            <ElFormItem :label="$t('goods.form.purchasePriceLabel')">
              <ElInputNumber v-model="formData.purchase_price" :precision="2" :min="0" />
            </ElFormItem>
            <ElFormItem :label="$t('goods.form.retailPriceLabel')">
              <ElInputNumber v-model="formData.retail_price" :precision="2" :min="0" />
            </ElFormItem>
          </div>
        </ElFormItem>
        
        <!-- 库存控制 -->
        <ElFormItem :label="$t('goods.form.inventoryWarningLabel')">
          <div class="space-y-2">
            <ElSwitch v-model="formData.enable_inventory_warning" :active-text="$t('goods.form.inventoryWarningLabel')" />
            <div v-if="formData.enable_inventory_warning" class="grid grid-cols-2 gap-4 mt-2">
              <ElFormItem :label="$t('goods.form.inventoryUpperLabel')">
                <ElInputNumber v-model="formData.inventory_upper" :precision="2" :min="0" />
              </ElFormItem>
              <ElFormItem :label="$t('goods.form.inventoryLowerLabel')">
                <ElInputNumber v-model="formData.inventory_lower" :precision="2" :min="0" />
              </ElFormItem>
            </div>
          </div>
        </ElFormItem>

        <!-- 轻量 ROP -->
        <ElFormItem label="补货参数(ROP)">
          <div class="grid grid-cols-2 gap-4 w-full">
            <ElFormItem label="采购提前期(天)">
              <ElInputNumber v-model="formData.lead_time_days" :min="0" :precision="0" />
              <div class="text-xs text-[var(--el-text-color-secondary)] mt-1">
                0=系统默认；再订货点=日均×(提前期+安全天数)
              </div>
            </ElFormItem>
            <ElFormItem label="安全天数">
              <ElInputNumber v-model="formData.safety_days" :min="0" :precision="0" />
              <div class="text-xs text-[var(--el-text-color-secondary)] mt-1">
                0=系统默认
              </div>
            </ElFormItem>
          </div>
        </ElFormItem>
        
        <!-- 批次控制 -->
        <ElFormItem :label="$t('goods.form.batchControlLabel')">
          <div class="space-y-2">
            <ElSwitch v-model="formData.enable_batch_control" :active-text="$t('goods.form.enableBatchControl')" />
            <div v-if="formData.enable_batch_control" class="grid grid-cols-2 gap-4 mt-2">
              <ElFormItem :label="$t('goods.form.shelfLifeDaysLabel')">
                <ElInputNumber v-model="formData.shelf_life_days" :min="0" />
              </ElFormItem>
              <ElFormItem :label="$t('goods.form.shelfLifeWarningDaysLabel')">
                <ElInputNumber v-model="formData.shelf_life_warning_days" :min="0" />
              </ElFormItem>
            </div>
          </div>
        </ElFormItem>
        
        <ElFormItem label="供给类型">
          <ElSelect
            :model-value="formData.supply_type"
            class="w-full"
            @change="onSupplyTypeChange"
          >
            <ElOption
              v-for="o in supplyTypeOptions"
              :key="o.value"
              :label="o.label"
              :value="o.value"
            />
          </ElSelect>
        </ElFormItem>

        <ElFormItem :label="$t('goods.form.bizFlagsLabel')">
          <div class="flex flex-wrap gap-6">
            <ElSwitch
              v-model="formData.can_sale"
              :active-text="$t('goods.form.canSaleLabel')"
            />
            <ElSwitch
              v-model="formData.can_purchase"
              :active-text="$t('goods.form.canPurchaseLabel')"
            />
            <ElSwitch
              v-model="formData.can_produce"
              :active-text="$t('goods.form.canProduceLabel')"
            />
          </div>
        </ElFormItem>

        <ElFormItem :label="$t('goods.form.isActiveLabel')">
          <ElSwitch v-model="formData.is_active" :active-text="$t('goods.statusActive')" />
        </ElFormItem>
        
        <ElFormItem :label="$t('goods.form.remarkLabel')">
          <ElInput
            v-model="formData.remark"
            type="textarea"
            :rows="3"
            :placeholder="$t('goods.form.remarkPlaceholder')"
          />
        </ElFormItem>
      </ElForm>
      <template #footer>
        <ElButton @click="dialogVisible = false">{{ $t('goods.form.cancelButton') }}</ElButton>
        <ElButton type="primary" @click="handleSave">{{ $t('goods.form.saveButton') }}</ElButton>
      </template>
    </ElDialog>

    <!-- 库存管理弹窗 -->
    <ElDialog v-model="inventoryVisible" :title="inventoryTitle" width="1000px" destroy-on-close>
      <InventoryManager :goods-id="inventoryGoodsId" />
    </ElDialog>

    <!-- 批次管理弹窗 -->
    <ElDialog v-model="batchVisible" :title="batchTitle" width="1000px" destroy-on-close>
      <BatchManager :goods-id="batchGoodsId" />
    </ElDialog>

    <!-- 图片管理弹窗 -->
    <ElDialog 
      v-model="imageVisible" 
      :title="imageTitle" 
      width="1000px" 
      destroy-on-close
      @close="gridApi.reload()"
    >
      <ImageManager :goods-id="imageGoodsId" />
    </ElDialog>

    <!-- 套餐 BOM -->
    <ElDialog v-model="bomVisible" :title="bomTitle" width="900px" destroy-on-close>
      <BomManager :goods-id="bomGoodsId" :goods-name="bomGoodsName" />
    </ElDialog>
  </Page>
</template>
