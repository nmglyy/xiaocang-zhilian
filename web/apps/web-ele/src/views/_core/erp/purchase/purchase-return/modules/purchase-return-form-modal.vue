<script lang="ts" setup>
import type { GoodsItem } from '#/api/core/erp-base';
import type { PurchaseReturn, PurchaseReturnItem } from '#/api/core/erp-purchase';

import { computed, ref } from 'vue';

import ErpGoodsQuickPicker from '#/components/erp-goods-quick-picker/index.vue';
import ErpTaxRateSelect from '#/components/erp-tax-rate-select/index.vue';
import { ZqDialog } from '#/components/zq-dialog';

import { ElButton, ElDivider, ElInputNumber, ElMessage, ElTable, ElTableColumn } from 'element-plus';

import { useVbenForm } from '#/adapter/form';

import {
  createPurchaseReturnApi,
  getPurchaseInDetailApi,
  getPurchaseInListApi,
  getPurchaseReturnDetailApi,
  getPurchaseReturnNumberApi,
  getPurchaseReturnListApi,
  updatePurchaseReturnApi,
} from '#/api/core/erp-purchase';
import { applyTaxProfile, presentUnitPrice, submitUnitPrice, taxedLineAmount } from '#/utils/goods-tax';
import {
  getGoodsDetailApi,
  getSupplierOptionsApi,
  getWarehouseOptionsApi,
} from '#/api/core/erp-base';
import {
  getBusinessProjectsAllApi,
  mapBusinessProjectsToSelectOptions,
} from '#/api/core/erp-project';

import { usePurchaseReturnFormSchema } from '../data';

defineOptions({ name: 'PurchaseReturnFormModal' });

type PurchaseReturnFormItem = PurchaseReturnItem & {
  goods_spec?: string;
  source_quantity?: number;
  remaining_quantity?: number;
};

const emit = defineEmits(['success']);

const visible = ref(false);
const loading = ref(false);
const editingId = ref('');
const title = computed(() => (editingId.value ? '编辑采购退货单' : '新建采购退货单'));

const materialItems = ref<PurchaseReturnFormItem[]>([]);
const projectNameById = ref<Record<string, string>>({});

const [Form, formApi] = useVbenForm({
  layout: 'vertical',
  schema: usePurchaseReturnFormSchema(),
  showDefaultActions: false,
  wrapperClass: 'grid-cols-1 gap-x-4 md:grid-cols-2',
});

function onProjectChange(id?: string) {
  formApi.setFieldValue('project_name', id ? projectNameById.value[id] || '' : '');
}

function returnLineAmount(item: { quantity?: number; price?: number; tax_rate?: number; price_includes_tax?: boolean }) {
  return taxedLineAmount(item.quantity, item.price, item);
}

const goodsData = computed(() => {
  const totalQuantity = materialItems.value.reduce((sum, item) => sum + Number(item.quantity || 0), 0);
  const amount = materialItems.value.reduce((sum, item) => sum + returnLineAmount(item), 0);
  return [
    ...materialItems.value,
    {
      id: '__total__',
      goods_name: '合计',
      quantity: totalQuantity,
      total_amount: amount,
      isTotal: true,
    },
  ];
});

const totalAmount = computed(() => {
  return materialItems.value.reduce((sum, item) => sum + returnLineAmount(item), 0);
});

async function loadOptions() {
  const [suppliers, warehouses, purchaseIns, projects] = await Promise.all([
    getSupplierOptionsApi(),
    getWarehouseOptionsApi(),
    getPurchaseInListApi({ page: 1, pageSize: 200 }),
    getBusinessProjectsAllApi().catch(() => []),
  ]);

  const mapped = mapBusinessProjectsToSelectOptions(
    Array.isArray(projects) ? projects : [],
  );
  projectNameById.value = mapped.nameById;

  formApi.updateSchema([
    {
      fieldName: 'supplier_id',
      componentProps: {
        options: suppliers.map((item) => ({ label: item.name, value: item.id })),
      },
    },
    {
      fieldName: 'warehouse_id',
      componentProps: {
        options: warehouses.map((item) => ({ label: item.name, value: item.id })),
      },
    },
    {
      fieldName: 'purchase_in_id',
      componentProps: {
        options: (purchaseIns.items || []).map((item) => ({
          label: `${item.number} / ${item.supplier_name || '-'}`,
          value: item.id,
        })),
        onChange: handlePurchaseInChange,
      },
    },
    {
      fieldName: 'project_id',
      componentProps: {
        options: mapped.options,
        clearable: true,
        filterable: true,
        onChange: onProjectChange,
      },
    },
  ]);
}

async function initData() {
  await loadOptions();
  if (!editingId.value) {
    const [today, numberResponse] = await Promise.all([
      Promise.resolve(new Date().toISOString().split('T')[0]),
      getPurchaseReturnNumberApi(),
    ]);
    await formApi.setFieldValue('return_date', today);
    await formApi.setFieldValue('number', numberResponse.number);
  }
}

function resetForm() {
  formApi.resetForm();
  materialItems.value = [];
  editingId.value = '';
}

async function open(data?: PurchaseReturn) {
  visible.value = true;
  loading.value = true;
  resetForm();
  editingId.value = data?.id || '';
  try {
    await initData();

    if (data?.id) {
      const detail = await getPurchaseReturnDetailApi(data.id);
      await formApi.setValues({
        number: detail.number || '',
        return_date: detail.return_date || '',
        warehouse_id: detail.warehouse_id || '',
        supplier_id: detail.supplier_id || '',
        purchase_in_id: detail.purchase_in_id || '',
        project_id: detail.project_id || '',
        project_name: detail.project_name || '',
        remark: detail.remark || '',
      });

      materialItems.value = (detail.items || []).map((item) => ({
        ...item,
        price: presentUnitPrice(item.price, item as any),
        tax_profile_id: (item as any).tax_profile_id || '',
        price_includes_tax: !!(item as any).price_includes_tax,
        goods_specification: item.goods_specification || item.goods_spec || '',
        goods_spec: item.goods_specification || item.goods_spec || '',
      })) as PurchaseReturnFormItem[];

      if (detail.purchase_in_id) {
        const purchaseInDetail = await getPurchaseInDetailApi(detail.purchase_in_id);
        await formApi.setValues({
          warehouse_id: detail.warehouse_id || purchaseInDetail.warehouse_id || '',
          supplier_id: detail.supplier_id || purchaseInDetail.supplier_id || '',
          purchase_in_id: detail.purchase_in_id,
        });

        const sourceItemMap = new Map(
          (purchaseInDetail.items || []).map((item) => [item.goods_id, item]),
        );
        materialItems.value = materialItems.value.map((item) => {
          const sourceItem = sourceItemMap.get(item.goods_id);
          return {
            ...item,
            goods_name: item.goods_name || sourceItem?.goods_name || '',
            goods_number: item.goods_number || sourceItem?.goods_number || '',
            goods_specification:
              item.goods_specification || sourceItem?.goods_specification || sourceItem?.goods_spec || '',
            goods_spec:
              item.goods_spec || item.goods_specification || sourceItem?.goods_specification || sourceItem?.goods_spec || '',
            unit_id: item.unit_id || sourceItem?.unit_id,
            unit_name: item.unit_name || sourceItem?.unit_name || '',
            batch_id: item.batch_id || sourceItem?.batch_id,
            batch_number: item.batch_number || sourceItem?.batch_number || '',
          };
        });
        await decoratePurchaseInItems(detail.purchase_in_id, materialItems.value);
      }
    }
  } catch (error) {
    console.error('打开采购退货单弹窗失败:', error);
    ElMessage.error('初始化退货单表单失败，请稍后重试');
  } finally {
    loading.value = false;
  }
}

async function handlePurchaseInChange(inId?: string) {
  if (!inId) return;
  try {
    const detail = await getPurchaseInDetailApi(inId);
    const relatedReturnList = await getPurchaseReturnListApi({ page: 1, pageSize: 200, purchase_in_id: inId });
    const relatedDetails = await Promise.all(
      (relatedReturnList.items || [])
        .filter((item) => item.id !== editingId.value && item.status !== 'cancelled')
        .map((item) => getPurchaseReturnDetailApi(item.id)),
    );
    const usedMap = new Map<string, number>();
    relatedDetails.forEach((doc) => {
      (doc.items || []).forEach((item) => {
        const key = (item as any).purchase_in_item_id || item.goods_id;
        usedMap.set(key, Number(usedMap.get(key) || 0) + Number(item.quantity || 0));
      });
    });
    await formApi.setValues({
      supplier_id: detail.supplier_id,
      warehouse_id: detail.warehouse_id,
      project_id: detail.project_id || '',
      project_name: detail.project_name || '',
      orphan_allowed: false,
      orphan_reason: '',
    });
    materialItems.value = (detail.items || [])
      .map((item) => {
        const sourceQuantity = Number(item.quantity || 0);
        const key = item.id;
        const usedQuantity = Number(usedMap.get(key) || usedMap.get(item.goods_id) || 0);
        const remainingQuantity = Math.max(sourceQuantity - usedQuantity, 0);
        return {
          purchase_in_item_id: item.id,
          goods_id: item.goods_id,
          goods_name: item.goods_name,
          goods_number: item.goods_number,
          goods_specification: item.goods_specification,
          goods_spec: item.goods_specification,
          unit_id: item.unit_id,
          unit_name: item.unit_name,
          batch_id: item.batch_id,
          batch_number: item.batch_number,
          quantity: remainingQuantity,
          price: presentUnitPrice(item.price, item as any),
          discount_rate: item.discount_rate ?? 0,
          tax_rate: item.tax_rate ?? 0,
          tax_profile_id: (item as any).tax_profile_id || '',
          price_includes_tax: !!(item as any).price_includes_tax,
          remark: item.remark,
          source_quantity: sourceQuantity,
          remaining_quantity: remainingQuantity,
        };
      })
      .filter((item) => item.remaining_quantity && item.remaining_quantity > 0) as PurchaseReturnFormItem[];
    if (materialItems.value.length === 0) {
      ElMessage.warning('该入库单已无剩余可退数量');
    }
  } catch (error) {
    console.error('带入采购入库单明细失败', error);
    ElMessage.error('带入采购入库单明细失败');
  }
}

async function decoratePurchaseInItems(inId: string, items: PurchaseReturnFormItem[]) {
  try {
    const detail = await getPurchaseInDetailApi(inId);
    const sourceMap = new Map(
      (detail.items || []).map((item) => [item.goods_id, Number(item.quantity || 0)]),
    );
    const relatedReturnList = await getPurchaseReturnListApi({ page: 1, pageSize: 200, purchase_in_id: inId });
    const relatedDetails = await Promise.all(
      (relatedReturnList.items || [])
        .filter((item) => item.id !== editingId.value && item.status !== 'cancelled')
        .map((item) => getPurchaseReturnDetailApi(item.id)),
    );
    const usedMap = new Map<string, number>();
    relatedDetails.forEach((doc) => {
      (doc.items || []).forEach((item) => {
        usedMap.set(item.goods_id, Number(usedMap.get(item.goods_id) || 0) + Number(item.quantity || 0));
      });
    });
    materialItems.value = items.map((item) => {
      const sourceQuantity = Number(sourceMap.get(item.goods_id) || item.quantity || 0);
      const remainingQuantity = Math.max(sourceQuantity - Number(usedMap.get(item.goods_id) || 0), 0);
      return {
        ...item,
        source_quantity: sourceQuantity,
        remaining_quantity: remainingQuantity,
      };
    });
  } catch (error) {
    console.error('计算剩余可退数量失败', error);
  }
}

async function onSelectMaterial(item: GoodsItem) {
  const values = await formApi.getValues();
  if (values.purchase_in_id && !values.orphan_allowed) {
    ElMessage.warning('已关联入库单时只能从来源明细退货，请清空来源单或勾选无来源例外');
    return;
  }
  if (!values.warehouse_id) {
    ElMessage.warning('请先选择仓库');
    return;
  }

  if (materialItems.value.some((material) => material.goods_id === item.id)) {
    ElMessage.warning('该商品已添加');
    return;
  }

  let unitId = item.unit_id;
  let unitName = item.unit_name;
  let goodsSpec = item.specification;
  if (!unitId || !unitName) {
    try {
      const detail = await getGoodsDetailApi(item.id);
      unitId = detail.unit_id || unitId;
      unitName = detail.unit_name || unitName;
      goodsSpec = detail.specification || goodsSpec;
    } catch {
      // keep fallback values
    }
  }

  if (!unitId) {
    ElMessage.error('该商品缺少单位信息，无法添加');
    return;
  }

  materialItems.value.push({
    goods_id: item.id,
    goods_name: item.name,
    goods_number: item.number,
    goods_specification: goodsSpec,
    goods_spec: goodsSpec,
    unit_id: unitId,
    unit_name: unitName,
    quantity: 1,
    price: item.purchase_price || 0,
    discount_rate: 0,
    tax_profile_id: item.input_tax_id || '',
    tax_rate: Number(item.input_tax_rate) || 0,
    price_includes_tax: !!item.input_price_includes_tax,
  } as any);
}

function removeMaterial(row: PurchaseReturnFormItem) {
  materialItems.value = materialItems.value.filter((item) => item.goods_id !== row.goods_id);
}

async function onSubmit() {
  const { valid } = await formApi.validate();
  if (!valid) {
    ElMessage.error('请填写完整的采购退货单信息');
    return;
  }

  if (materialItems.value.length === 0) {
    ElMessage.warning('请添加退货商品');
    return;
  }

  if (materialItems.value.some((item) => !item.quantity || item.quantity <= 0 || item.price === undefined || item.price < 0 || !item.unit_id)) {
    ElMessage.warning('请填写完整的退货数量、单价和单位');
    return;
  }

  if (materialItems.value.some((item) => item.remaining_quantity !== undefined && Number(item.quantity || 0) > Number(item.remaining_quantity || 0))) {
    ElMessage.warning('存在退货数量超过剩余可退数量的商品');
    return;
  }

  loading.value = true;
  try {
    const values = await formApi.getValues();
    const submitData = {
      ...values,
      orphan_allowed: !!values.orphan_allowed,
      orphan_reason: values.orphan_reason || '',
      items: materialItems.value.map((item) => ({
        purchase_in_item_id: item.purchase_in_item_id || null,
        goods_id: item.goods_id,
        batch_id: item.batch_id,
        unit_id: item.unit_id!,
        quantity: item.quantity,
        price: submitUnitPrice(item.price, item as any),
        discount_rate: item.discount_rate ?? 0,
        tax_rate: item.tax_rate ?? 0,
        tax_profile_id: (item as any).tax_profile_id || null,
        remark: item.remark,
      })),
    };

    if (editingId.value) {
      await updatePurchaseReturnApi(editingId.value, submitData as any);
      ElMessage.success('更新成功');
    } else {
      await createPurchaseReturnApi(submitData as any);
      ElMessage.success('创建成功');
    }
    visible.value = false;
    emit('success');
  } catch (error) {
    console.error('保存采购退货单失败:', error);
    ElMessage.error('保存失败，请重试');
  } finally {
    loading.value = false;
  }
}

defineExpose({ open });
</script>

<template>
  <ZqDialog
    v-model="visible"
    :title="title"
    :loading="loading"
    :confirm-loading="loading"
    width="1100px"
    @confirm="onSubmit"
  >
    <div class="p-4">
      <div class="mb-6">
        <Form />
      </div>

      <ElDivider content-position="left">退货明细</ElDivider>

      <div class="mb-6">
        <ElTable :data="goodsData" border stripe style="width: 100%">
          <ElTableColumn type="index" label="序号" width="60" align="center" />
          <ElTableColumn prop="goods_name" label="商品名称" min-width="150" />
          <ElTableColumn prop="goods_number" label="商品编号" min-width="120" />
          <ElTableColumn prop="goods_specification" label="规格" min-width="120" />
          <ElTableColumn prop="unit_name" label="单位" width="80" align="center" />
          <ElTableColumn label="源单数量" width="120" align="right">
            <template #default="{ row }">
              <span>{{ row.isTotal ? '-' : (row.source_quantity ?? '-') }}</span>
            </template>
          </ElTableColumn>
          <ElTableColumn label="可退数量" width="120" align="right">
            <template #default="{ row }">
              <span>{{ row.isTotal ? '-' : (row.remaining_quantity ?? '-') }}</span>
            </template>
          </ElTableColumn>
          <ElTableColumn label="退货数量" width="140">
            <template #default="{ row }">
              <span v-if="row.isTotal">{{ row.quantity }}</span>
              <ElInputNumber
                v-else
                v-model="row.quantity"
                :min="0"
                :precision="2"
                size="small"
                style="width: 100%"
              />
            </template>
          </ElTableColumn>
          <ElTableColumn label="退货单价(元)" width="140">
            <template #default="{ row }">
              <span v-if="row.isTotal">-</span>
              <ElInputNumber
                v-else
                v-model="row.price"
                :min="0"
                :precision="2"
                size="small"
                style="width: 100%"
              />
            </template>
          </ElTableColumn>
          <ElTableColumn label="税率" width="220">
            <template #default="{ row }">
              <span v-if="row.isTotal">-</span>
              <ErpTaxRateSelect
                v-else
                v-model="row.tax_profile_id"
                @change="(tax) => applyTaxProfile(row, tax, 'price')"
              />
            </template>
          </ElTableColumn>
          <ElTableColumn label="金额" width="120" align="right">
            <template #default="{ row }">
              <span v-if="row.isTotal">{{ Number(row.total_amount || 0).toFixed(2) }}</span>
              <span v-else>{{ returnLineAmount(row).toFixed(2) }}</span>
            </template>
          </ElTableColumn>
          <ElTableColumn label="操作" width="80" fixed="right" align="center">
            <template #default="{ row }">
              <ElButton
                v-if="!row.isTotal"
                type="danger"
                text
                size="small"
                @click="removeMaterial(row)"
              >
                移除
              </ElButton>
            </template>
          </ElTableColumn>
        </ElTable>

        <div class="mt-4 flex flex-col gap-4 lg:flex-row lg:items-end lg:justify-between">
          <div class="rounded-lg border border-[var(--el-border-color-lighter)] bg-[var(--el-fill-color-lighter)] px-4 py-3">
            <div class="text-xs text-[var(--el-text-color-secondary)]">采购退货总金额</div>
            <div class="mt-1 text-[22px] font-semibold text-[var(--el-color-warning)]">
              {{ totalAmount.toFixed(2) }}
            </div>
            <div class="mt-1 text-xs text-[var(--el-text-color-secondary)]">
              已录入 {{ materialItems.length }} 条商品明细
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
              @select="onSelectMaterial"
            />
          </div>
        </div>
      </div>
    </div>
  </ZqDialog>
</template>

<style scoped>
.el-button--text {
  padding: 0 4px;
}
</style>
