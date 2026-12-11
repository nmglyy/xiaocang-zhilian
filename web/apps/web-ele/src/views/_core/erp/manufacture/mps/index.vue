<script lang="ts" setup>
import type { MpsPlan } from '#/api/core/erp-mrp';

import { onMounted, reactive, ref } from 'vue';

import { Page } from '@vben/common-ui';
import { Plus } from '@vben/icons';

import {
  ElButton,
  ElDatePicker,
  ElDialog,
  ElForm,
  ElFormItem,
  ElInput,
  ElInputNumber,
  ElMessage,
  ElOption,
  ElSelect,
  ElSwitch,
  ElTable,
  ElTableColumn,
  ElTag,
} from 'element-plus';

import {
  createMpsApi,
  getMpsListApi,
  toggleMpsLockApi,
} from '#/api/core/erp-mrp';
import { getAllGoodsApi } from '#/api/core/goods';
import { useZqTable } from '#/components/zq-table';

defineOptions({ name: 'ErpMps' });

const goodsOptions = ref<{ label: string; value: string }[]>([]);
const visible = ref(false);
const linesVisible = ref(false);
const currentPlan = ref<MpsPlan | null>(null);
const form = reactive({
  name: '',
  period_type: 'week',
  start_date: new Date() as Date | null,
  end_date: new Date() as Date | null,
  product_id: '',
  quantity: 1,
  is_locked: false,
});

function formatDate(d: Date | null) {
  if (!d) return '';
  return `${d.getFullYear()}-${String(d.getMonth() + 1).padStart(2, '0')}-${String(d.getDate()).padStart(2, '0')}`;
}

async function fetchList(params: any) {
  const list = (await getMpsListApi()) || [];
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
      { key: 'period_type', title: '期间', width: 90 },
      { key: 'start_date', title: '起', width: 110 },
      { key: 'end_date', title: '止', width: 110 },
      {
        key: 'lines_count',
        title: '明细行',
        width: 90,
        align: 'right',
        slots: { default: 'cell-lines_count' },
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

function openCreate() {
  Object.assign(form, {
    name: '主计划',
    period_type: 'week',
    start_date: new Date(),
    end_date: new Date(),
    product_id: '',
    quantity: 1,
    is_locked: false,
  });
  visible.value = true;
}

function openLines(plan: MpsPlan) {
  currentPlan.value = plan;
  linesVisible.value = true;
}

async function submit() {
  if (!form.name || !form.product_id || !form.start_date || !form.end_date) {
    ElMessage.warning('请填写完整');
    return;
  }
  try {
    await createMpsApi({
      name: form.name,
      period_type: form.period_type,
      start_date: formatDate(form.start_date),
      end_date: formatDate(form.end_date),
      lines: [
        {
          product_id: form.product_id,
          period_start: formatDate(form.start_date),
          period_end: formatDate(form.end_date),
          quantity: form.quantity,
          is_locked: form.is_locked,
        },
      ],
    });
    ElMessage.success('已创建');
    visible.value = false;
    gridApi.reload();
  } catch (error: any) {
    ElMessage.error(error?.message || '创建失败');
  }
}

async function toggleLock(plan: MpsPlan, line: any) {
  await toggleMpsLockApi(plan.id, line.id, !line.is_locked);
  ElMessage.success(line.is_locked ? '已解锁' : '已锁定');
  gridApi.reload();
  const list = (await getMpsListApi()) || [];
  currentPlan.value = list.find((p) => p.id === plan.id) || null;
}

onMounted(async () => {
  const goods = await getAllGoodsApi({ can_produce: true }).catch(() => []);
  goodsOptions.value = (goods || []).map((g: any) => ({
    label: `${g.number} ${g.name}`,
    value: g.id,
  }));
});
</script>

<template>
  <Page auto-content-height>
    <Grid>
      <template #toolbar-actions>
        <ElButton type="primary" :icon="Plus" @click="openCreate">新建</ElButton>
      </template>
      <template #cell-lines_count="{ row }">
        {{ (row.lines || []).length }}
      </template>
      <template #cell-actions="{ row }">
        <ElButton link type="primary" @click="openLines(row)">明细</ElButton>
      </template>
    </Grid>

    <ElDialog v-model="visible" title="新建 MPS" width="480px" destroy-on-close>
      <ElForm label-width="90px">
        <ElFormItem label="名称"><ElInput v-model="form.name" /></ElFormItem>
        <ElFormItem label="期间类型">
          <ElSelect v-model="form.period_type" class="w-full">
            <ElOption label="周" value="week" />
            <ElOption label="日" value="day" />
          </ElSelect>
        </ElFormItem>
        <ElFormItem label="起止">
          <div class="flex w-full gap-2">
            <ElDatePicker
              v-model="form.start_date"
              type="date"
              class="flex-1"
            />
            <ElDatePicker v-model="form.end_date" type="date" class="flex-1" />
          </div>
        </ElFormItem>
        <ElFormItem label="产品">
          <ElSelect v-model="form.product_id" filterable class="w-full">
            <ElOption
              v-for="g in goodsOptions"
              :key="g.value"
              :label="g.label"
              :value="g.value"
            />
          </ElSelect>
        </ElFormItem>
        <ElFormItem label="数量">
          <ElInputNumber
            v-model="form.quantity"
            :min="0.0001"
            :precision="4"
            class="w-full"
          />
        </ElFormItem>
        <ElFormItem label="锁定"
          ><ElSwitch v-model="form.is_locked"
        /></ElFormItem>
      </ElForm>
      <template #footer>
        <ElButton @click="visible = false">取消</ElButton>
        <ElButton type="primary" @click="submit">保存</ElButton>
      </template>
    </ElDialog>

    <ElDialog
      v-model="linesVisible"
      :title="
        currentPlan
          ? `${currentPlan.number} ${currentPlan.name} 明细`
          : '计划明细'
      "
      width="780px"
      destroy-on-close
    >
      <ElTable :data="currentPlan?.lines || []" border stripe>
        <ElTableColumn label="产品" min-width="160">
          <template #default="{ row }"
            >{{ row.product_number }} {{ row.product_name }}</template
          >
        </ElTableColumn>
        <ElTableColumn prop="period_start" label="起" width="110" />
        <ElTableColumn prop="period_end" label="止" width="110" />
        <ElTableColumn prop="quantity" label="数量" width="90" align="right" />
        <ElTableColumn label="锁定" width="80">
          <template #default="{ row }">
            <ElTag :type="row.is_locked ? 'warning' : 'info'" size="small">
              {{ row.is_locked ? '锁定' : '开放' }}
            </ElTag>
          </template>
        </ElTableColumn>
        <ElTableColumn label="操作" width="100">
          <template #default="{ row }">
            <ElButton
              v-if="currentPlan"
              link
              type="primary"
              @click="toggleLock(currentPlan, row)"
            >
              {{ row.is_locked ? '解锁' : '锁定' }}
            </ElButton>
          </template>
        </ElTableColumn>
      </ElTable>
    </ElDialog>
  </Page>
</template>
