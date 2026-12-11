<script lang="ts" setup>
import type { Equipment, OeeRow } from '#/api/core/erp-equipment';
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
  ElOption,
  ElSelect,
  ElTable,
  ElTableColumn,
  ElTabPane,
  ElTabs,
  ElTag,
} from 'element-plus';

import {
  createEquipmentApi,
  createEquipmentEventApi,
  getEquipmentListApi,
  getEquipmentOeeListApi,
  setEquipmentStatusApi,
} from '#/api/core/erp-equipment';
import { getWorkCenterListApi } from '#/api/core/erp-routing';
import { useZqTable } from '#/components/zq-table';

defineOptions({ name: 'ErpEquipment' });

const oeeRows = ref<OeeRow[]>([]);
const centers = ref<WorkCenter[]>([]);
const activeTab = ref('list');
const createVisible = ref(false);
const eventVisible = ref(false);
const current = ref<Equipment | null>(null);

const form = reactive({
  number: '',
  name: '',
  work_center_id: '',
  line_name: '',
  rated_speed: 60,
  status: 'idle',
  remark: '',
});

const eventForm = reactive({
  good_qty: 0,
  scrap_qty: 0,
  run_minutes: 60,
  down_minutes: 0,
  planned_minutes: 60,
  remark: '',
});

async function fetchList(params: any) {
  const list = (await getEquipmentListApi()) || [];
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
      { key: 'number', title: '编号', width: 110 },
      { key: 'name', title: '名称', minWidth: 120 },
      { key: 'work_center_name', title: '工作中心', width: 120 },
      { key: 'line_name', title: '产线', width: 100 },
      { key: 'rated_speed', title: '额定件/时', width: 100, align: 'right' },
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
        width: 260,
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

async function loadOeeAndCenters() {
  try {
    const [oee, wc] = await Promise.all([
      getEquipmentOeeListApi(),
      getWorkCenterListApi({ page: 1, size: 200 }).catch(() => []),
    ]);
    oeeRows.value = oee || [];
    centers.value = (wc as any) || [];
  } catch (error) {
    console.error(error);
  }
}

function openCreate() {
  Object.assign(form, {
    number: '',
    name: '',
    work_center_id: '',
    line_name: '',
    rated_speed: 60,
    status: 'idle',
    remark: '',
  });
  createVisible.value = true;
}

async function submitCreate() {
  if (!form.name) {
    ElMessage.warning('请填写设备名称');
    return;
  }
  try {
    await createEquipmentApi({
      number: form.number || undefined,
      name: form.name,
      work_center_id: form.work_center_id || undefined,
      line_name: form.line_name || undefined,
      rated_speed: form.rated_speed,
      status: form.status,
      remark: form.remark || undefined,
    });
    ElMessage.success('已创建');
    createVisible.value = false;
    gridApi.reload();
    await loadOeeAndCenters();
  } catch (error: any) {
    ElMessage.error(error?.message || '创建失败');
  }
}

async function changeStatus(row: Equipment, status: string) {
  try {
    await setEquipmentStatusApi(row.id, status);
    ElMessage.success('状态已更新');
    gridApi.reload();
    await loadOeeAndCenters();
  } catch (error: any) {
    ElMessage.error(error?.message || '更新失败');
  }
}

function openEvent(row: Equipment) {
  current.value = row;
  Object.assign(eventForm, {
    good_qty: 0,
    scrap_qty: 0,
    run_minutes: 60,
    down_minutes: 0,
    planned_minutes: 60,
    remark: '',
  });
  eventVisible.value = true;
}

async function submitEvent() {
  if (!current.value) return;
  try {
    await createEquipmentEventApi(current.value.id, {
      event_type: 'output',
      ...eventForm,
    });
    ElMessage.success('已登记');
    eventVisible.value = false;
    gridApi.reload();
    await loadOeeAndCenters();
  } catch (error: any) {
    ElMessage.error(error?.message || '登记失败');
  }
}

function pct(v: number | null | undefined) {
  if (v == null) return '—';
  return `${(Number(v) * 100).toFixed(1)}%`;
}

onMounted(loadOeeAndCenters);
</script>

<template>
  <Page auto-content-height>
    <div class="flex h-full min-h-0 flex-col">
      <ElTabs v-model="activeTab">
        <ElTabPane label="设备" name="list" />
        <ElTabPane label="OEE" name="oee" />
      </ElTabs>

      <div class="min-h-0 flex-1">
        <Grid v-show="activeTab === 'list'">
          <template #toolbar-actions>
            <ElButton type="primary" :icon="Plus" @click="openCreate"
              >新建</ElButton
            >
          </template>
          <template #cell-status="{ row }">
            <ElTag size="small">{{ row.status_display || row.status }}</ElTag>
          </template>
          <template #cell-actions="{ row }">
            <ElButton link type="primary" @click="changeStatus(row, 'running')"
              >运行</ElButton
            >
            <ElButton link @click="changeStatus(row, 'idle')">待机</ElButton>
            <ElButton link type="danger" @click="changeStatus(row, 'down')"
              >停机</ElButton
            >
            <ElButton link type="success" @click="openEvent(row)"
              >产量</ElButton
            >
          </template>
        </Grid>

        <div v-show="activeTab === 'oee'" class="p-2">
          <ElTable :data="oeeRows" border stripe>
            <ElTableColumn prop="equipment_number" label="设备" width="110" />
            <ElTableColumn prop="equipment_name" label="名称" min-width="120" />
            <ElTableColumn prop="work_center_name" label="中心" width="110" />
            <ElTableColumn label="可用率" width="90" align="right">
              <template #default="{ row }">{{
                pct(row.availability)
              }}</template>
            </ElTableColumn>
            <ElTableColumn label="性能率" width="90" align="right">
              <template #default="{ row }">{{ pct(row.performance) }}</template>
            </ElTableColumn>
            <ElTableColumn label="良率" width="90" align="right">
              <template #default="{ row }">{{ pct(row.quality) }}</template>
            </ElTableColumn>
            <ElTableColumn label="OEE" width="90" align="right">
              <template #default="{ row }">
                <span :class="row.incomplete ? 'text-amber-600' : ''">{{
                  pct(row.oee)
                }}</span>
              </template>
            </ElTableColumn>
            <ElTableColumn label="数据" min-width="160">
              <template #default="{ row }">
                <span v-if="row.incomplete" class="text-xs text-amber-600">
                  缺失: {{ (row.incomplete_reasons || []).join(', ') }}
                </span>
                <span v-else class="text-muted-foreground text-xs">完整</span>
              </template>
            </ElTableColumn>
          </ElTable>
        </div>
      </div>
    </div>

    <ElDialog
      v-model="createVisible"
      title="新建设备"
      width="480px"
      destroy-on-close
    >
      <ElForm label-width="100px">
        <ElFormItem label="编号"
          ><ElInput v-model="form.number" placeholder="空则自动"
        /></ElFormItem>
        <ElFormItem label="名称" required
          ><ElInput v-model="form.name"
        /></ElFormItem>
        <ElFormItem label="工作中心">
          <ElSelect
            v-model="form.work_center_id"
            clearable
            filterable
            class="w-full"
          >
            <ElOption
              v-for="c in centers"
              :key="c.id"
              :label="`${c.number} ${c.name}`"
              :value="c.id"
            />
          </ElSelect>
        </ElFormItem>
        <ElFormItem label="产线"
          ><ElInput v-model="form.line_name"
        /></ElFormItem>
        <ElFormItem label="额定件/时">
          <ElInputNumber
            v-model="form.rated_speed"
            :min="0"
            :precision="2"
            class="w-full"
          />
        </ElFormItem>
        <ElFormItem label="备注"><ElInput v-model="form.remark" /></ElFormItem>
      </ElForm>
      <template #footer>
        <ElButton @click="createVisible = false">取消</ElButton>
        <ElButton type="primary" @click="submitCreate">保存</ElButton>
      </template>
    </ElDialog>

    <ElDialog
      v-model="eventVisible"
      title="登记产量"
      width="440px"
      destroy-on-close
    >
      <ElForm label-width="100px">
        <ElFormItem label="合格数">
          <ElInputNumber
            v-model="eventForm.good_qty"
            :min="0"
            :precision="4"
            class="w-full"
          />
        </ElFormItem>
        <ElFormItem label="不良数">
          <ElInputNumber
            v-model="eventForm.scrap_qty"
            :min="0"
            :precision="4"
            class="w-full"
          />
        </ElFormItem>
        <ElFormItem label="运行分钟">
          <ElInputNumber
            v-model="eventForm.run_minutes"
            :min="0"
            :precision="2"
            class="w-full"
          />
        </ElFormItem>
        <ElFormItem label="停机分钟">
          <ElInputNumber
            v-model="eventForm.down_minutes"
            :min="0"
            :precision="2"
            class="w-full"
          />
        </ElFormItem>
        <ElFormItem label="计划分钟">
          <ElInputNumber
            v-model="eventForm.planned_minutes"
            :min="0"
            :precision="2"
            class="w-full"
          />
        </ElFormItem>
        <ElFormItem label="备注"
          ><ElInput v-model="eventForm.remark"
        /></ElFormItem>
      </ElForm>
      <template #footer>
        <ElButton @click="eventVisible = false">取消</ElButton>
        <ElButton type="primary" @click="submitEvent">保存</ElButton>
      </template>
    </ElDialog>
  </Page>
</template>
