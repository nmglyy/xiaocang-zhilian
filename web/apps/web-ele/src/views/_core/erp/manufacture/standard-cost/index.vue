<script lang="ts" setup>
import type { StandardCostReval } from '#/api/core/erp-mfg-ext';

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
  ElTabPane,
  ElTabs,
  ElTag,
} from 'element-plus';

import {
  createStandardCostRevalApi,
  getStandardCostListApi,
  getStandardCostRevalListApi,
  postStandardCostRevalApi,
  upsertStandardCostApi,
} from '#/api/core/erp-mfg-ext';
import { getAllGoodsApi } from '#/api/core/goods';
import { useZqTable } from '#/components/zq-table';

defineOptions({ name: 'ErpStandardCost' });

const activeTab = ref('cost');
const costVisible = ref(false);
const revalVisible = ref(false);
const goodsOptions = ref<{ label: string; value: string }[]>([]);

const costForm = reactive({
  goods_id: '',
  material_cost: 0,
  labor_cost: 0,
  overhead_cost: 0,
  remark: '',
});

const revalForm = reactive({
  goods_id: '',
  new_unit_cost: 0,
  remark: '',
});

async function fetchCosts(params: any) {
  const list = (await getStandardCostListApi()) || [];
  const keyword = (params.form?.keyword || '').trim().toLowerCase();
  const rows = keyword
    ? list.filter((r) =>
        `${r.goods_number || ''} ${r.goods_name || ''}`
          .toLowerCase()
          .includes(keyword),
      )
    : list;
  return { items: rows, total: rows.length };
}

async function fetchRevals(params: any) {
  const list = (await getStandardCostRevalListApi()) || [];
  const number = (params.form?.number || '').trim().toLowerCase();
  const rows = number
    ? list.filter((r) => String(r.number || '').toLowerCase().includes(number))
    : list;
  return { items: rows, total: rows.length };
}

const [CostGrid, costGridApi] = useZqTable({
  gridOptions: {
    columns: [
      { key: 'goods_number', title: '料号', width: 120 },
      { key: 'goods_name', title: '料名', minWidth: 140 },
      { key: 'material_cost', title: '料费', width: 100, align: 'right' },
      { key: 'labor_cost', title: '人工', width: 100, align: 'right' },
      { key: 'overhead_cost', title: '制费', width: 100, align: 'right' },
      { key: 'unit_cost', title: '单位成本', width: 110, align: 'right' },
      { key: 'effective_date', title: '生效日', width: 120 },
    ],
    border: true,
    stripe: true,
    showIndex: true,
    proxyConfig: {
      autoLoad: true,
      ajax: { query: fetchCosts },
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
        label: '物料',
        component: 'Input',
        componentProps: { placeholder: '料号/名称', clearable: true },
      },
    ],
    showCollapseButton: false,
    submitOnChange: false,
  },
});

const [RevalGrid, revalGridApi] = useZqTable({
  gridOptions: {
    columns: [
      { key: 'number', title: '单号', width: 140 },
      { key: 'goods_number', title: '料号', width: 120 },
      { key: 'old_unit_cost', title: '原成本', width: 100, align: 'right' },
      { key: 'new_unit_cost', title: '新成本', width: 100, align: 'right' },
      { key: 'inventory_qty', title: '库存量', width: 100, align: 'right' },
      {
        key: 'variance_amount',
        title: '差异额',
        width: 110,
        align: 'right',
      },
      {
        key: 'status',
        title: '状态',
        width: 100,
        align: 'center',
        slots: { default: 'cell-status' },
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
      ajax: { query: fetchRevals },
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
        fieldName: 'number',
        label: '单号',
        component: 'Input',
        componentProps: { placeholder: '单号', clearable: true },
      },
    ],
    showCollapseButton: false,
    submitOnChange: false,
  },
});

function openCost() {
  Object.assign(costForm, {
    goods_id: '',
    material_cost: 0,
    labor_cost: 0,
    overhead_cost: 0,
    remark: '',
  });
  costVisible.value = true;
}

function openReval() {
  Object.assign(revalForm, {
    goods_id: '',
    new_unit_cost: 0,
    remark: '',
  });
  revalVisible.value = true;
}

async function submitCost() {
  if (!costForm.goods_id) {
    ElMessage.warning('请选择物料');
    return;
  }
  try {
    await upsertStandardCostApi({ ...costForm });
    ElMessage.success('已保存');
    costVisible.value = false;
    costGridApi.reload();
  } catch (error) {
    console.error(error);
  }
}

async function submitReval() {
  if (!revalForm.goods_id) {
    ElMessage.warning('请选择物料');
    return;
  }
  try {
    await createStandardCostRevalApi({ ...revalForm });
    ElMessage.success('重估单已创建');
    revalVisible.value = false;
    revalGridApi.reload();
    activeTab.value = 'reval';
  } catch (error) {
    console.error(error);
  }
}

async function postReval(row: StandardCostReval) {
  try {
    await postStandardCostRevalApi(row.id);
    ElMessage.success('已过账');
    revalGridApi.reload();
    costGridApi.reload();
  } catch (error) {
    console.error(error);
  }
}

onMounted(async () => {
  const goods = await getAllGoodsApi().catch(() => []);
  goodsOptions.value = (goods || []).map((g: any) => ({
    label: `${g.number} ${g.name}`,
    value: g.id,
  }));
});
</script>

<template>
  <Page auto-content-height>
    <div class="flex h-full min-h-0 flex-col">
      <ElTabs v-model="activeTab">
        <ElTabPane label="当前标准" name="cost" />
        <ElTabPane label="重估单" name="reval" />
      </ElTabs>

      <div class="min-h-0 flex-1">
        <CostGrid v-show="activeTab === 'cost'">
          <template #toolbar-actions>
            <ElButton type="primary" :icon="Plus" @click="openCost"
              >维护成本</ElButton
            >
            <ElButton :icon="Plus" @click="openReval">新建重估</ElButton>
          </template>
        </CostGrid>

        <RevalGrid v-show="activeTab === 'reval'">
          <template #toolbar-actions>
            <ElButton type="primary" :icon="Plus" @click="openReval"
              >新建重估</ElButton
            >
          </template>
          <template #cell-status="{ row }">
            <ElTag>{{ row.status_display || row.status }}</ElTag>
          </template>
          <template #cell-actions="{ row }">
            <ElButton
              v-if="row.status === 'draft'"
              link
              type="primary"
              @click="postReval(row)"
            >
              过账
            </ElButton>
          </template>
        </RevalGrid>
      </div>
    </div>

    <ElDialog
      v-model="costVisible"
      title="维护标准成本"
      width="480px"
      destroy-on-close
    >
      <ElForm label-width="100px">
        <ElFormItem label="物料" required>
          <ElSelect
            v-model="costForm.goods_id"
            filterable
            clearable
            class="w-full"
          >
            <ElOption
              v-for="g in goodsOptions"
              :key="g.value"
              :label="g.label"
              :value="g.value"
            />
          </ElSelect>
        </ElFormItem>
        <ElFormItem label="料费">
          <ElInputNumber
            v-model="costForm.material_cost"
            :min="0"
            :precision="4"
            class="w-full"
          />
        </ElFormItem>
        <ElFormItem label="人工">
          <ElInputNumber
            v-model="costForm.labor_cost"
            :min="0"
            :precision="4"
            class="w-full"
          />
        </ElFormItem>
        <ElFormItem label="制费">
          <ElInputNumber
            v-model="costForm.overhead_cost"
            :min="0"
            :precision="4"
            class="w-full"
          />
        </ElFormItem>
        <ElFormItem label="备注"
          ><ElInput v-model="costForm.remark"
        /></ElFormItem>
      </ElForm>
      <template #footer>
        <ElButton @click="costVisible = false">取消</ElButton>
        <ElButton type="primary" @click="submitCost">保存</ElButton>
      </template>
    </ElDialog>

    <ElDialog
      v-model="revalVisible"
      title="新建成本重估"
      width="480px"
      destroy-on-close
    >
      <ElForm label-width="100px">
        <ElFormItem label="物料" required>
          <ElSelect
            v-model="revalForm.goods_id"
            filterable
            clearable
            class="w-full"
          >
            <ElOption
              v-for="g in goodsOptions"
              :key="g.value"
              :label="g.label"
              :value="g.value"
            />
          </ElSelect>
        </ElFormItem>
        <ElFormItem label="新单位成本" required>
          <ElInputNumber
            v-model="revalForm.new_unit_cost"
            :min="0"
            :precision="4"
            class="w-full"
          />
        </ElFormItem>
        <ElFormItem label="备注"
          ><ElInput v-model="revalForm.remark"
        /></ElFormItem>
      </ElForm>
      <template #footer>
        <ElButton @click="revalVisible = false">取消</ElButton>
        <ElButton type="primary" @click="submitReval">创建</ElButton>
      </template>
    </ElDialog>
  </Page>
</template>
