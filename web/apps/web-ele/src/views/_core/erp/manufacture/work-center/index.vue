<script lang="ts" setup>
import type { WorkCenter, Workshop } from '#/api/core/erp-routing';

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
  ElTag,
} from 'element-plus';

import {
  createWorkCenterApi,
  createWorkshopApi,
  deleteWorkCenterApi,
  getWorkCenterListApi,
  getWorkshopAllApi,
  updateWorkCenterApi,
} from '#/api/core/erp-routing';
import { useZqTable } from '#/components/zq-table';

defineOptions({ name: 'ErpWorkCenter' });

const workshops = ref<Workshop[]>([]);
const dialogVisible = ref(false);
const editingId = ref<string | null>(null);
const form = reactive({
  number: '',
  name: '',
  workshop_id: '',
  daily_capacity: 8,
  shift_count: 1,
  efficiency: 100,
  is_outsource: false,
  is_active: true,
  remark: '',
});

async function fetchWorkCenterList(params: any) {
  const list = await getWorkCenterListApi({
    page: params.page?.currentPage || 1,
    size: params.page?.pageSize || 20,
    number: params.form?.number || undefined,
    name: params.form?.name || undefined,
  });
  const rows = list || [];
  return { items: rows, total: rows.length };
}

const [Grid, gridApi] = useZqTable({
  gridOptions: {
    columns: [
      { key: 'number', title: '编号', width: 120 },
      { key: 'name', title: '名称', minWidth: 140 },
      { key: 'workshop_name', title: '车间', width: 120 },
      {
        key: 'daily_capacity',
        title: '日产能h',
        width: 100,
        align: 'right',
      },
      {
        key: 'shift_count',
        title: '班次',
        width: 80,
        align: 'right',
      },
      {
        key: 'efficiency',
        title: '效率%',
        width: 90,
        align: 'right',
      },
      {
        key: 'is_outsource',
        title: '外协',
        width: 80,
        align: 'center',
        slots: { default: 'cell-is_outsource' },
      },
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
      ajax: { query: fetchWorkCenterList },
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
        label: '编号',
        component: 'Input',
        componentProps: { placeholder: '请输入编号', clearable: true },
      },
      {
        fieldName: 'name',
        label: '名称',
        component: 'Input',
        componentProps: { placeholder: '请输入名称', clearable: true },
      },
    ],
    showCollapseButton: false,
    submitOnChange: false,
  },
});

async function loadWorkshops() {
  workshops.value = (await getWorkshopAllApi().catch(() => [])) || [];
}

function openCreate() {
  editingId.value = null;
  Object.assign(form, {
    number: '',
    name: '',
    workshop_id: '',
    daily_capacity: 8,
    shift_count: 1,
    efficiency: 100,
    is_outsource: false,
    is_active: true,
    remark: '',
  });
  dialogVisible.value = true;
}

function openEdit(row: WorkCenter) {
  editingId.value = row.id;
  Object.assign(form, {
    number: row.number,
    name: row.name,
    workshop_id: row.workshop_id || '',
    daily_capacity: Number(row.daily_capacity || 8),
    shift_count: Number(row.shift_count || 1),
    efficiency: Number(row.efficiency || 100),
    is_outsource: !!row.is_outsource,
    is_active: !!row.is_active,
    remark: row.remark || '',
  });
  dialogVisible.value = true;
}

async function ensureWorkshop() {
  const { value } = await ElMessageBox.prompt('输入车间名称', '新建车间', {
    inputPlaceholder: '车间名称',
  });
  if (!value) return;
  await createWorkshopApi({ name: value, is_active: true });
  await loadWorkshops();
  ElMessage.success('车间已创建');
}

async function save() {
  if (!form.name) {
    ElMessage.warning('请填写名称');
    return;
  }
  const payload = {
    ...form,
    workshop_id: form.workshop_id || undefined,
  };
  if (editingId.value) {
    await updateWorkCenterApi(editingId.value, payload);
    ElMessage.success('已更新');
  } else {
    await createWorkCenterApi(payload);
    ElMessage.success('已创建');
  }
  dialogVisible.value = false;
  gridApi.reload();
}

async function remove(row: WorkCenter) {
  await ElMessageBox.confirm(`删除工作中心 ${row.number}？`, '提示', {
    type: 'warning',
  });
  await deleteWorkCenterApi(row.id);
  ElMessage.success('已删除');
  gridApi.reload();
}

onMounted(loadWorkshops);
</script>

<template>
  <Page auto-content-height>
    <Grid>
      <template #toolbar-actions>
        <ElButton @click="ensureWorkshop">新建车间</ElButton>
        <ElButton type="primary" :icon="Plus" @click="openCreate">新建</ElButton>
      </template>
      <template #cell-is_outsource="{ row }">
        <ElTag :type="row.is_outsource ? 'warning' : 'info'" size="small">
          {{ row.is_outsource ? '是' : '否' }}
        </ElTag>
      </template>
      <template #cell-is_active="{ row }">
        <ElTag :type="row.is_active ? 'success' : 'info'" size="small">
          {{ row.is_active ? '是' : '否' }}
        </ElTag>
      </template>
      <template #cell-actions="{ row }">
        <ElButton link type="primary" @click="openEdit(row)">编辑</ElButton>
        <ElButton link type="danger" @click="remove(row)">删除</ElButton>
      </template>
    </Grid>

    <ElDialog
      v-model="dialogVisible"
      :title="editingId ? '编辑工作中心' : '新建工作中心'"
      width="520px"
      destroy-on-close
    >
      <ElForm label-width="100px">
        <ElFormItem label="编号"><ElInput v-model="form.number" /></ElFormItem>
        <ElFormItem label="名称" required
          ><ElInput v-model="form.name"
        /></ElFormItem>
        <ElFormItem label="车间">
          <ElSelect
            v-model="form.workshop_id"
            clearable
            filterable
            class="w-full"
          >
            <ElOption
              v-for="w in workshops"
              :key="w.id"
              :label="`${w.number} ${w.name}`"
              :value="w.id"
            />
          </ElSelect>
        </ElFormItem>
        <ElFormItem label="日产能(h)">
          <ElInputNumber
            v-model="form.daily_capacity"
            :min="0"
            :precision="2"
          />
        </ElFormItem>
        <ElFormItem label="班次数">
          <ElInputNumber v-model="form.shift_count" :min="1" :max="3" />
        </ElFormItem>
        <ElFormItem label="效率%">
          <ElInputNumber
            v-model="form.efficiency"
            :min="1"
            :max="200"
            :precision="2"
          />
        </ElFormItem>
        <ElFormItem label="外协"
          ><ElSwitch v-model="form.is_outsource"
        /></ElFormItem>
        <ElFormItem label="启用"
          ><ElSwitch v-model="form.is_active"
        /></ElFormItem>
        <ElFormItem label="备注"><ElInput v-model="form.remark" /></ElFormItem>
      </ElForm>
      <template #footer>
        <ElButton @click="dialogVisible = false">取消</ElButton>
        <ElButton type="primary" @click="save">保存</ElButton>
      </template>
    </ElDialog>
  </Page>
</template>
