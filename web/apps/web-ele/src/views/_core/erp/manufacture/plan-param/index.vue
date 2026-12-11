<script lang="ts" setup>
import type { ManufactureSetting, PlanParam } from '#/api/core/erp-mfg-ext';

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
  ElOption,
  ElSelect,
  ElSwitch,
  ElTabPane,
  ElTabs,
} from 'element-plus';

import {
  createPlanParamApi,
  getManufactureSettingApi,
  getPlanParamListApi,
  updateManufactureSettingApi,
  updatePlanParamApi,
} from '#/api/core/erp-mfg-ext';
import { getAllGoodsApi, getAllGoodsCategoryApi } from '#/api/core/goods';
import { useZqTable } from '#/components/zq-table';

defineOptions({ name: 'ErpPlanParam' });

const setting = ref<ManufactureSetting | null>(null);
const activeTab = ref('params');
const visible = ref(false);
const editing = ref<PlanParam | null>(null);
const categoryOptions = ref<{ label: string; value: string }[]>([]);
const goodsOptions = ref<{ label: string; value: string }[]>([]);

const form = reactive({
  number: '',
  name: '',
  goods_id: '',
  category_id: '',
  lot_size: 1,
  lead_time_days: 1,
  safety_stock: 0,
  scrap_rate: 0,
  is_active: true,
  remark: '',
});

const settingForm = reactive({
  over_issue_tolerance_pct: 0,
  require_over_issue_approval: false,
  default_loss_threshold_pct: 5,
  kit_complete_ratio: 1,
  allow_incomplete_complete: false,
  remark: '',
});

async function fetchList(params: any) {
  const list = (await getPlanParamListApi()) || [];
  const keyword = (params.form?.keyword || '').trim().toLowerCase();
  const rows = keyword
    ? list.filter((r) =>
        `${r.number || ''} ${r.name || ''}`.toLowerCase().includes(keyword),
      )
    : list;
  return { items: rows, total: rows.length };
}

const [Grid, gridApi] = useZqTable({
  gridOptions: {
    columns: [
      { key: 'number', title: '编号', width: 120 },
      { key: 'name', title: '名称', minWidth: 140 },
      {
        key: 'scope',
        title: '范围',
        minWidth: 180,
        slots: { default: 'cell-scope' },
      },
      { key: 'lot_size', title: '批量', width: 100, align: 'right' },
      { key: 'lead_time_days', title: '提前期', width: 90, align: 'right' },
      { key: 'safety_stock', title: '安全库存', width: 100, align: 'right' },
      { key: 'scrap_rate', title: '损耗%', width: 90, align: 'right' },
      {
        key: 'is_active',
        title: '启用',
        width: 80,
        align: 'center',
        slots: { default: 'cell-is_active' },
      },
      {
        key: 'actions',
        title: '操作',
        width: 100,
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
        label: '编号/名称',
        component: 'Input',
        componentProps: { placeholder: '编号或名称', clearable: true },
      },
    ],
    showCollapseButton: false,
    submitOnChange: false,
  },
});

async function loadSetting() {
  try {
    const cfg = await getManufactureSettingApi();
    setting.value = cfg;
    Object.assign(settingForm, {
      over_issue_tolerance_pct: Number(cfg.over_issue_tolerance_pct || 0),
      require_over_issue_approval: !!cfg.require_over_issue_approval,
      default_loss_threshold_pct: Number(cfg.default_loss_threshold_pct || 5),
      kit_complete_ratio: Number(cfg.kit_complete_ratio ?? 1),
      allow_incomplete_complete: !!cfg.allow_incomplete_complete,
      remark: cfg.remark || '',
    });
  } catch (error) {
    console.error(error);
  }
}

function openCreate() {
  editing.value = null;
  Object.assign(form, {
    number: '',
    name: '',
    goods_id: '',
    category_id: '',
    lot_size: 1,
    lead_time_days: 1,
    safety_stock: 0,
    scrap_rate: 0,
    is_active: true,
    remark: '',
  });
  visible.value = true;
}

function openEdit(row: PlanParam) {
  editing.value = row;
  Object.assign(form, {
    number: row.number,
    name: row.name,
    goods_id: row.goods_id || '',
    category_id: row.category_id || '',
    lot_size: Number(row.lot_size),
    lead_time_days: row.lead_time_days,
    safety_stock: Number(row.safety_stock),
    scrap_rate: Number(row.scrap_rate),
    is_active: row.is_active,
    remark: row.remark || '',
  });
  visible.value = true;
}

async function submit() {
  if (!form.name) {
    ElMessage.warning('请填写名称');
    return;
  }
  const payload = {
    number: form.number || undefined,
    name: form.name,
    goods_id: form.goods_id || undefined,
    category_id: form.category_id || undefined,
    lot_size: form.lot_size,
    lead_time_days: form.lead_time_days,
    safety_stock: form.safety_stock,
    scrap_rate: form.scrap_rate,
    is_active: form.is_active,
    remark: form.remark || undefined,
  };
  try {
    if (editing.value) {
      await updatePlanParamApi(editing.value.id, payload);
    } else {
      await createPlanParamApi(payload);
    }
    ElMessage.success('保存成功');
    visible.value = false;
    gridApi.reload();
  } catch (error) {
    console.error(error);
  }
}

async function saveSetting() {
  try {
    await updateManufactureSettingApi({ ...settingForm });
    ElMessage.success('参数已保存');
    await loadSetting();
  } catch (error) {
    console.error(error);
  }
}

onMounted(async () => {
  try {
    const [cats, goods] = await Promise.all([
      getAllGoodsCategoryApi(),
      getAllGoodsApi().catch(() => []),
    ]);
    categoryOptions.value = (cats || []).map((c: any) => ({
      label: c.name || c.label,
      value: c.id || c.value,
    }));
    goodsOptions.value = (goods || []).map((g: any) => ({
      label: `${g.number} ${g.name}`,
      value: g.id,
    }));
  } catch (error) {
    console.error(error);
  }
  await loadSetting();
});
</script>

<template>
  <Page auto-content-height>
    <div class="flex h-full min-h-0 flex-col">
      <ElTabs v-model="activeTab">
        <ElTabPane label="计划参数" name="params" />
        <ElTabPane label="超领/损耗阈值" name="setting" />
      </ElTabs>

      <div class="min-h-0 flex-1">
        <Grid v-show="activeTab === 'params'">
          <template #toolbar-actions>
            <ElButton type="primary" :icon="Plus" @click="openCreate"
              >新建</ElButton
            >
          </template>
          <template #cell-scope="{ row }">
            <span v-if="row.goods_number"
              >物料 {{ row.goods_number }} {{ row.goods_name }}</span
            >
            <span v-else-if="row.category_name"
              >物料组 {{ row.category_name }}</span
            >
            <span v-else>全局</span>
          </template>
          <template #cell-is_active="{ row }">
            {{ row.is_active ? '是' : '否' }}
          </template>
          <template #cell-actions="{ row }">
            <ElButton link type="primary" @click="openEdit(row)">编辑</ElButton>
          </template>
        </Grid>

        <div v-show="activeTab === 'setting'" class="p-2">
          <ElForm label-width="140px" class="max-w-xl">
            <ElFormItem label="超领容差%">
              <ElInputNumber
                v-model="settingForm.over_issue_tolerance_pct"
                :min="0"
                :max="100"
              />
            </ElFormItem>
            <ElFormItem label="超容差须审批">
              <ElSwitch v-model="settingForm.require_over_issue_approval" />
            </ElFormItem>
            <ElFormItem label="默认损耗阈值%">
              <ElInputNumber
                v-model="settingForm.default_loss_threshold_pct"
                :min="0"
                :max="100"
              />
            </ElFormItem>
            <ElFormItem label="齐套率门槛">
              <ElInputNumber
                v-model="settingForm.kit_complete_ratio"
                :min="0"
                :max="1"
                :step="0.05"
                :precision="4"
              />
              <span class="text-muted-foreground ml-2 text-xs">0~1，默认1</span>
            </ElFormItem>
            <ElFormItem label="允许缺料特批完工">
              <ElSwitch v-model="settingForm.allow_incomplete_complete" />
            </ElFormItem>
            <ElFormItem label="备注">
              <ElInput v-model="settingForm.remark" />
            </ElFormItem>
            <ElFormItem>
              <ElButton type="primary" @click="saveSetting">保存</ElButton>
            </ElFormItem>
          </ElForm>
        </div>
      </div>
    </div>

    <ElDialog
      v-model="visible"
      :title="editing ? '编辑计划参数' : '新建计划参数'"
      width="520px"
      destroy-on-close
    >
      <ElForm label-width="100px">
        <ElFormItem label="编号"
          ><ElInput v-model="form.number" placeholder="可空自动编号"
        /></ElFormItem>
        <ElFormItem label="名称" required
          ><ElInput v-model="form.name"
        /></ElFormItem>
        <ElFormItem label="物料">
          <ElSelect
            v-model="form.goods_id"
            clearable
            filterable
            class="w-full"
            placeholder="优先；与物料组二选一"
          >
            <ElOption
              v-for="g in goodsOptions"
              :key="g.value"
              :label="g.label"
              :value="g.value"
            />
          </ElSelect>
        </ElFormItem>
        <ElFormItem label="物料组">
          <ElSelect
            v-model="form.category_id"
            clearable
            filterable
            class="w-full"
            placeholder="空=不按组"
          >
            <ElOption
              v-for="c in categoryOptions"
              :key="c.value"
              :label="c.label"
              :value="c.value"
            />
          </ElSelect>
        </ElFormItem>
        <ElFormItem label="批量"
          ><ElInputNumber v-model="form.lot_size" :min="0.0001"
        /></ElFormItem>
        <ElFormItem label="提前期"
          ><ElInputNumber v-model="form.lead_time_days" :min="0"
        /></ElFormItem>
        <ElFormItem label="安全库存"
          ><ElInputNumber v-model="form.safety_stock" :min="0"
        /></ElFormItem>
        <ElFormItem label="损耗%"
          ><ElInputNumber v-model="form.scrap_rate" :min="0"
        /></ElFormItem>
        <ElFormItem label="启用"
          ><ElSwitch v-model="form.is_active"
        /></ElFormItem>
        <ElFormItem label="备注"><ElInput v-model="form.remark" /></ElFormItem>
      </ElForm>
      <template #footer>
        <ElButton @click="visible = false">取消</ElButton>
        <ElButton type="primary" @click="submit">确定</ElButton>
      </template>
    </ElDialog>
  </Page>
</template>
