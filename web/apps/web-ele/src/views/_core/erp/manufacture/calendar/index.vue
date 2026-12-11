<script lang="ts" setup>
import type { WorkCalendar, WorkCalendarDay } from '#/api/core/erp-routing';

import { reactive, ref } from 'vue';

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
  ElMessageBox,
  ElOption,
  ElSelect,
  ElSwitch,
  ElTable,
  ElTableColumn,
  ElTag,
} from 'element-plus';

import {
  checkWorkingDayApi,
  createWorkCalendarApi,
  deleteWorkCalendarApi,
  getNextWorkCalendarNumberApi,
  getWorkCalendarDetailApi,
  getWorkCalendarListApi,
  updateWorkCalendarApi,
} from '#/api/core/erp-routing';
import { useZqTable } from '#/components/zq-table';

defineOptions({ name: 'ErpWorkCalendar' });

const DAY_TYPES = [
  { label: '工作日', value: 'work' },
  { label: '休息日', value: 'off' },
  { label: '节假日', value: 'holiday' },
  { label: '停机日', value: 'downtime' },
];

const dialogVisible = ref(false);
const editingId = ref<string | null>(null);
const form = reactive({
  number: '',
  name: '',
  is_default: false,
  is_active: true,
  remark: '',
});
const days = ref<
  Array<{ day_date: string; day_type: string; shift_count: number }>
>([]);
const checkDate = ref<Date | null>(new Date());
const checkResult = ref('');

async function fetchCalendarList(params: any) {
  const list = await getWorkCalendarListApi({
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
      { key: 'name', title: '名称', minWidth: 160 },
      {
        key: 'is_default',
        title: '默认',
        width: 80,
        align: 'center',
        slots: { default: 'cell-is_default' },
      },
      {
        key: 'days_count',
        title: '日明细',
        width: 90,
        align: 'right',
        slots: { default: 'cell-days_count' },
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
      ajax: { query: fetchCalendarList },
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

async function openCreate() {
  editingId.value = null;
  Object.assign(form, {
    number: '',
    name: '',
    is_default: false,
    is_active: true,
    remark: '',
  });
  days.value = [];
  try {
    form.number = (await getNextWorkCalendarNumberApi()).number;
  } catch {
    /* ignore */
  }
  dialogVisible.value = true;
}

async function openEdit(row: WorkCalendar) {
  editingId.value = row.id;
  const detail = await getWorkCalendarDetailApi(row.id);
  Object.assign(form, {
    number: detail.number,
    name: detail.name,
    is_default: detail.is_default,
    is_active: detail.is_active,
    remark: detail.remark || '',
  });
  days.value = (detail.days || []).map((d: WorkCalendarDay) => ({
    day_date: String(d.day_date).slice(0, 10),
    day_type: d.day_type,
    shift_count: Number(d.shift_count || 1),
  }));
  dialogVisible.value = true;
}

function addDay() {
  days.value.push({
    day_date: new Date().toISOString().slice(0, 10),
    day_type: 'work',
    shift_count: 1,
  });
}

function removeDay(index: number) {
  days.value.splice(index, 1);
}

async function save() {
  if (!form.name) {
    ElMessage.warning('请填写名称');
    return;
  }
  const data = {
    number: form.number || undefined,
    name: form.name,
    is_default: form.is_default,
    is_active: form.is_active,
    remark: form.remark,
    days: days.value,
  };
  if (editingId.value) {
    await updateWorkCalendarApi(editingId.value, data);
    ElMessage.success('已更新');
  } else {
    await createWorkCalendarApi(data);
    ElMessage.success('已创建');
  }
  dialogVisible.value = false;
  gridApi.reload();
}

async function remove(row: WorkCalendar) {
  await ElMessageBox.confirm(`删除日历 ${row.name}？`, '提示', {
    type: 'warning',
  });
  await deleteWorkCalendarApi(row.id);
  ElMessage.success('已删除');
  gridApi.reload();
}

async function doCheck() {
  if (!checkDate.value) return;
  const d = checkDate.value;
  const day = `${d.getFullYear()}-${String(d.getMonth() + 1).padStart(2, '0')}-${String(d.getDate()).padStart(2, '0')}`;
  const res = await checkWorkingDayApi(day);
  checkResult.value = `${res.day} → ${res.is_working_day ? '工作日' : '非工作日'}${
    res.calendar_name ? `（${res.calendar_name}）` : ''
  }`;
}

</script>

<template>
  <Page auto-content-height>
    <Grid>
      <template #toolbar-actions>
        <ElButton type="primary" :icon="Plus" @click="openCreate">新建</ElButton>
        <ElDatePicker v-model="checkDate" type="date" />
        <ElButton @click="doCheck">判定工作日</ElButton>
        <span class="text-muted-foreground text-sm">{{ checkResult }}</span>
      </template>
      <template #cell-is_default="{ row }">
        <ElTag :type="row.is_default ? 'success' : 'info'" size="small">
          {{ row.is_default ? '是' : '否' }}
        </ElTag>
      </template>
      <template #cell-days_count="{ row }">
        {{ row.days_count || 0 }}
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
      :title="editingId ? '编辑工厂日历' : '新建工厂日历'"
      width="720px"
      destroy-on-close
    >
      <ElForm label-width="90px">
        <ElFormItem label="编号"><ElInput v-model="form.number" /></ElFormItem>
        <ElFormItem label="名称" required
          ><ElInput v-model="form.name"
        /></ElFormItem>
        <ElFormItem label="默认"
          ><ElSwitch v-model="form.is_default"
        /></ElFormItem>
        <ElFormItem label="启用"
          ><ElSwitch v-model="form.is_active"
        /></ElFormItem>
        <ElFormItem label="备注"><ElInput v-model="form.remark" /></ElFormItem>
      </ElForm>
      <ElTable :data="days" border stripe class="mt-2">
        <ElTableColumn label="日期" width="160">
          <template #default="{ row }">
            <ElInput v-model="row.day_date" placeholder="YYYY-MM-DD" />
          </template>
        </ElTableColumn>
        <ElTableColumn label="类型" width="140">
          <template #default="{ row }">
            <ElSelect v-model="row.day_type" class="w-full">
              <ElOption
                v-for="t in DAY_TYPES"
                :key="t.value"
                :label="t.label"
                :value="t.value"
              />
            </ElSelect>
          </template>
        </ElTableColumn>
        <ElTableColumn label="班次" width="110">
          <template #default="{ row }">
            <ElInputNumber v-model="row.shift_count" :min="0" :max="3" />
          </template>
        </ElTableColumn>
        <ElTableColumn label="" width="60">
          <template #default="{ $index }">
            <ElButton link type="danger" @click="removeDay($index)"
              >删</ElButton
            >
          </template>
        </ElTableColumn>
      </ElTable>
      <div class="mt-2"><ElButton @click="addDay">加一日</ElButton></div>
      <template #footer>
        <ElButton @click="dialogVisible = false">取消</ElButton>
        <ElButton type="primary" @click="save">保存</ElButton>
      </template>
    </ElDialog>
  </Page>
</template>
