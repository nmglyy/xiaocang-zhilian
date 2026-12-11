<script lang="ts" setup>
import type { EquivalentFactor, LaborRate } from '#/api/core/erp-cost-alloc';
import type { WorkCenter } from '#/api/core/erp-routing';

import { onMounted, reactive, ref } from 'vue';

import { Page } from '@vben/common-ui';
import { Plus } from '@vben/icons';

import {
  ElButton,
  ElDialog,
  ElForm,
  ElFormItem,
  ElInput,
  ElInputNumber,
  ElMessage,
  ElMessageBox,
  ElOption,
  ElSelect,
  ElSwitch,
  ElTabPane,
  ElTabs,
  ElTag,
} from 'element-plus';

import {
  createEquivalentFactorApi,
  createLaborRateApi,
  deleteEquivalentFactorApi,
  deleteLaborRateApi,
  getEquivalentFactorListApi,
  getLaborRateListApi,
  updateEquivalentFactorApi,
  updateLaborRateApi,
} from '#/api/core/erp-cost-alloc';
import { getWorkCenterListApi } from '#/api/core/erp-routing';
import { useZqTable } from '#/components/zq-table';

defineOptions({ name: 'ErpLaborRate' });

const activeTab = ref('rates');
const workCenters = ref<WorkCenter[]>([]);
const factorsCache = ref<EquivalentFactor[]>([]);

const rateVisible = ref(false);
const rateEditingId = ref<string | null>(null);
const rateForm = reactive({
  number: '',
  name: '',
  rate_type: 'labor',
  work_center_id: '',
  hourly_rate: 0,
  is_active: true,
  remark: '',
});

const eqVisible = ref(false);
const eqEditingId = ref<string | null>(null);
const eqForm = reactive({
  number: '',
  name: '',
  material_pct: 100,
  conversion_pct: 50,
  is_default: false,
  is_active: true,
  remark: '',
});

async function fetchRates(params: any) {
  const list = (await getLaborRateListApi()) || [];
  const keyword = (params.form?.keyword || '').trim().toLowerCase();
  const rows = keyword
    ? list.filter((r) =>
        `${r.number || ''} ${r.name || ''}`.toLowerCase().includes(keyword),
      )
    : list;
  return { items: rows, total: rows.length };
}

async function fetchFactors(params: any) {
  const list = (await getEquivalentFactorListApi()) || [];
  factorsCache.value = list;
  const keyword = (params.form?.keyword || '').trim().toLowerCase();
  const rows = keyword
    ? list.filter((r) =>
        `${r.number || ''} ${r.name || ''}`.toLowerCase().includes(keyword),
      )
    : list;
  return { items: rows, total: rows.length };
}

const [RateGrid, rateGridApi] = useZqTable({
  gridOptions: {
    columns: [
      { key: 'number', title: '编号', width: 110 },
      { key: 'name', title: '名称', minWidth: 140 },
      {
        key: 'rate_type',
        title: '类型',
        width: 100,
        slots: { default: 'cell-rate_type' },
      },
      {
        key: 'work_center',
        title: '工作中心',
        minWidth: 140,
        slots: { default: 'cell-work_center' },
      },
      { key: 'hourly_rate', title: '小时费率', width: 110, align: 'right' },
      {
        key: 'is_active',
        title: '状态',
        width: 80,
        align: 'center',
        slots: { default: 'cell-is_active' },
      },
      {
        key: 'actions',
        title: '操作',
        width: 140,
        fixed: true,
        align: 'center',
        slots: { default: 'cell-actions' },
      },
    ],
    border: true,
    stripe: true,
    showIndex: true,
    proxyConfig: {
      autoLoad: true,
      ajax: { query: fetchRates },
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
        label: '编号/名称',
        component: 'Input',
        componentProps: { placeholder: '编号或名称', clearable: true },
      },
    ],
    showCollapseButton: false,
    submitOnChange: false,
  },
});

const [EqGrid, eqGridApi] = useZqTable({
  gridOptions: {
    columns: [
      { key: 'number', title: '编号', width: 110 },
      { key: 'name', title: '名称', minWidth: 140 },
      { key: 'material_pct', title: '材料约当%', width: 110, align: 'right' },
      {
        key: 'conversion_pct',
        title: '加工约当%',
        width: 110,
        align: 'right',
      },
      {
        key: 'is_default',
        title: '默认',
        width: 80,
        align: 'center',
        slots: { default: 'cell-is_default' },
      },
      {
        key: 'actions',
        title: '操作',
        width: 140,
        fixed: true,
        align: 'center',
        slots: { default: 'cell-actions' },
      },
    ],
    border: true,
    stripe: true,
    showIndex: true,
    proxyConfig: {
      autoLoad: true,
      ajax: { query: fetchFactors },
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
        label: '编号/名称',
        component: 'Input',
        componentProps: { placeholder: '编号或名称', clearable: true },
      },
    ],
    showCollapseButton: false,
    submitOnChange: false,
  },
});

function openRateCreate() {
  rateEditingId.value = null;
  Object.assign(rateForm, {
    number: '',
    name: '',
    rate_type: 'labor',
    work_center_id: '',
    hourly_rate: 0,
    is_active: true,
    remark: '',
  });
  rateVisible.value = true;
}

function openRateEdit(row: LaborRate) {
  rateEditingId.value = row.id;
  Object.assign(rateForm, {
    number: row.number,
    name: row.name,
    rate_type: row.rate_type,
    work_center_id: row.work_center_id || '',
    hourly_rate: Number(row.hourly_rate || 0),
    is_active: row.is_active,
    remark: row.remark || '',
  });
  rateVisible.value = true;
}

async function submitRate() {
  if (!rateForm.name) {
    ElMessage.warning('请填写名称');
    return;
  }
  const payload = {
    ...rateForm,
    work_center_id: rateForm.work_center_id || undefined,
    number: rateForm.number || undefined,
  };
  try {
    if (rateEditingId.value) {
      await updateLaborRateApi(rateEditingId.value, payload);
    } else {
      await createLaborRateApi(payload);
    }
    ElMessage.success('已保存');
    rateVisible.value = false;
    rateGridApi.reload();
  } catch (error: any) {
    ElMessage.error(error?.message || '保存失败');
  }
}

async function removeRate(row: LaborRate) {
  try {
    await ElMessageBox.confirm(`删除费率 ${row.number}？`, '确认', {
      type: 'warning',
    });
    await deleteLaborRateApi(row.id);
    ElMessage.success('已删除');
    rateGridApi.reload();
  } catch (error: any) {
    if (error === 'cancel' || error === 'close') return;
    ElMessage.error(error?.message || '删除失败');
  }
}

function openEqCreate() {
  eqEditingId.value = null;
  Object.assign(eqForm, {
    number: '',
    name: '标准约当',
    material_pct: 100,
    conversion_pct: 50,
    is_default: factorsCache.value.length === 0,
    is_active: true,
    remark: '',
  });
  eqVisible.value = true;
}

function openEqEdit(row: EquivalentFactor) {
  eqEditingId.value = row.id;
  Object.assign(eqForm, {
    number: row.number,
    name: row.name,
    material_pct: Number(row.material_pct),
    conversion_pct: Number(row.conversion_pct),
    is_default: row.is_default,
    is_active: row.is_active,
    remark: row.remark || '',
  });
  eqVisible.value = true;
}

async function submitEq() {
  if (!eqForm.name) {
    ElMessage.warning('请填写名称');
    return;
  }
  const payload = { ...eqForm, number: eqForm.number || undefined };
  try {
    if (eqEditingId.value) {
      await updateEquivalentFactorApi(eqEditingId.value, payload);
    } else {
      await createEquivalentFactorApi(payload);
    }
    ElMessage.success('已保存');
    eqVisible.value = false;
    eqGridApi.reload();
  } catch (error: any) {
    ElMessage.error(error?.message || '保存失败');
  }
}

async function removeEq(row: EquivalentFactor) {
  try {
    await ElMessageBox.confirm(`删除约当系数 ${row.number}？`, '确认', {
      type: 'warning',
    });
    await deleteEquivalentFactorApi(row.id);
    ElMessage.success('已删除');
    eqGridApi.reload();
  } catch (error: any) {
    if (error === 'cancel' || error === 'close') return;
    ElMessage.error(error?.message || '删除失败');
  }
}

onMounted(async () => {
  workCenters.value =
    (await getWorkCenterListApi({ page: 1, size: 200 }).catch(() => [])) || [];
});
</script>

<template>
  <Page auto-content-height>
    <div class="flex h-full min-h-0 flex-col">
      <ElTabs v-model="activeTab">
        <ElTabPane label="工时费率" name="rates" />
        <ElTabPane label="约当系数" name="factors" />
      </ElTabs>

      <div class="min-h-0 flex-1">
        <RateGrid v-show="activeTab === 'rates'">
          <template #toolbar-actions>
            <ElButton type="primary" :icon="Plus" @click="openRateCreate"
              >新建</ElButton
            >
          </template>
          <template #cell-rate_type="{ row }">
            {{ row.rate_type_display || row.rate_type }}
          </template>
          <template #cell-work_center="{ row }">
            {{ row.work_center_name || '全局默认' }}
          </template>
          <template #cell-is_active="{ row }">
            <ElTag :type="row.is_active ? 'success' : 'info'" size="small">
              {{ row.is_active ? '启用' : '停用' }}
            </ElTag>
          </template>
          <template #cell-actions="{ row }">
            <ElButton link type="primary" @click="openRateEdit(row)"
              >编辑</ElButton
            >
            <ElButton link type="danger" @click="removeRate(row)"
              >删除</ElButton
            >
          </template>
        </RateGrid>

        <EqGrid v-show="activeTab === 'factors'">
          <template #toolbar-actions>
            <ElButton type="primary" :icon="Plus" @click="openEqCreate"
              >新建</ElButton
            >
          </template>
          <template #cell-is_default="{ row }">
            <ElTag v-if="row.is_default" type="success" size="small"
              >默认</ElTag
            >
            <span v-else>—</span>
          </template>
          <template #cell-actions="{ row }">
            <ElButton link type="primary" @click="openEqEdit(row)"
              >编辑</ElButton
            >
            <ElButton link type="danger" @click="removeEq(row)">删除</ElButton>
          </template>
        </EqGrid>
      </div>
    </div>

    <ElDialog
      v-model="rateVisible"
      :title="rateEditingId ? '编辑费率' : '新建费率'"
      width="480px"
      destroy-on-close
    >
      <ElForm label-width="100px">
        <ElFormItem label="编号"
          ><ElInput v-model="rateForm.number" placeholder="自动生成"
        /></ElFormItem>
        <ElFormItem label="名称" required
          ><ElInput v-model="rateForm.name"
        /></ElFormItem>
        <ElFormItem label="类型">
          <ElSelect v-model="rateForm.rate_type" class="w-full">
            <ElOption label="人工" value="labor" />
            <ElOption label="制造费用" value="overhead" />
          </ElSelect>
        </ElFormItem>
        <ElFormItem label="工作中心">
          <ElSelect
            v-model="rateForm.work_center_id"
            clearable
            filterable
            class="w-full"
            placeholder="空=全局默认"
          >
            <ElOption
              v-for="wc in workCenters"
              :key="wc.id"
              :label="`${wc.number} ${wc.name}`"
              :value="wc.id"
            />
          </ElSelect>
        </ElFormItem>
        <ElFormItem label="小时费率">
          <ElInputNumber
            v-model="rateForm.hourly_rate"
            :min="0"
            :precision="4"
            class="w-full"
          />
        </ElFormItem>
        <ElFormItem label="启用"
          ><ElSwitch v-model="rateForm.is_active"
        /></ElFormItem>
        <ElFormItem label="备注"
          ><ElInput v-model="rateForm.remark"
        /></ElFormItem>
      </ElForm>
      <template #footer>
        <ElButton @click="rateVisible = false">取消</ElButton>
        <ElButton type="primary" @click="submitRate">保存</ElButton>
      </template>
    </ElDialog>

    <ElDialog
      v-model="eqVisible"
      :title="eqEditingId ? '编辑约当' : '新建约当'"
      width="480px"
      destroy-on-close
    >
      <ElForm label-width="110px">
        <ElFormItem label="编号"
          ><ElInput v-model="eqForm.number" placeholder="自动生成"
        /></ElFormItem>
        <ElFormItem label="名称" required
          ><ElInput v-model="eqForm.name"
        /></ElFormItem>
        <ElFormItem label="材料约当%">
          <ElInputNumber
            v-model="eqForm.material_pct"
            :min="0"
            :max="100"
            :precision="2"
            class="w-full"
          />
        </ElFormItem>
        <ElFormItem label="加工约当%">
          <ElInputNumber
            v-model="eqForm.conversion_pct"
            :min="0"
            :max="100"
            :precision="2"
            class="w-full"
          />
        </ElFormItem>
        <ElFormItem label="默认"
          ><ElSwitch v-model="eqForm.is_default"
        /></ElFormItem>
        <ElFormItem label="启用"
          ><ElSwitch v-model="eqForm.is_active"
        /></ElFormItem>
      </ElForm>
      <template #footer>
        <ElButton @click="eqVisible = false">取消</ElButton>
        <ElButton type="primary" @click="submitEq">保存</ElButton>
      </template>
    </ElDialog>
  </Page>
</template>
