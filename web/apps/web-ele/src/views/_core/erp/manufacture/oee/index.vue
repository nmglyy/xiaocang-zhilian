<script lang="ts" setup>
import type { Equipment, OeeRecord } from '#/api/core/erp-equipment';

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
  ElMessageBox,
  ElOption,
  ElSelect,
  ElTag,
} from 'element-plus';

import {
  deleteOeeRecordApi,
  getEquipmentListApi,
  getOeeRecordListApi,
  upsertOeeRecordApi,
} from '#/api/core/erp-equipment';
import { useZqTable } from '#/components/zq-table';

defineOptions({ name: 'ErpEquipmentOee' });

const equipments = ref<Equipment[]>([]);
const visible = ref(false);
const form = reactive({
  equipment_id: '',
  record_date: '' as string,
  availability: null as null | number,
  performance: null as null | number,
  quality: null as null | number,
  remark: '',
});

async function fetchList(params: any) {
  const list =
    (await getOeeRecordListApi({
      equipment_id: params.form?.equipment_id || undefined,
      start_date: params.form?.start_date || undefined,
      end_date: params.form?.end_date || undefined,
    })) || [];
  return { items: list, total: list.length };
}

const [Grid, gridApi] = useZqTable({
  gridOptions: {
    columns: [
      { key: 'record_date', title: '日期', width: 120 },
      {
        key: 'equipment',
        title: '设备',
        minWidth: 160,
        slots: { default: 'cell-equipment' },
      },
      { key: 'availability', title: '可用率', width: 100, align: 'right' },
      { key: 'performance', title: '性能率', width: 100, align: 'right' },
      { key: 'quality', title: '良率', width: 100, align: 'right' },
      {
        key: 'oee',
        title: 'OEE',
        width: 120,
        align: 'right',
        slots: { default: 'cell-oee' },
      },
      { key: 'remark', title: '备注', minWidth: 120 },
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
        fieldName: 'equipment_id',
        label: '设备',
        component: 'Select',
        componentProps: {
          clearable: true,
          filterable: true,
          options: [],
        },
      },
      {
        fieldName: 'start_date',
        label: '开始日',
        component: 'DatePicker',
        componentProps: { valueFormat: 'YYYY-MM-DD', clearable: true },
      },
      {
        fieldName: 'end_date',
        label: '结束日',
        component: 'DatePicker',
        componentProps: { valueFormat: 'YYYY-MM-DD', clearable: true },
      },
    ],
    showCollapseButton: false,
    submitOnChange: false,
  },
});

function openCreate() {
  Object.assign(form, {
    equipment_id: '',
    record_date: new Date().toISOString().slice(0, 10),
    availability: 1,
    performance: 1,
    quality: 1,
    remark: '',
  });
  visible.value = true;
}

function openEdit(row: OeeRecord) {
  Object.assign(form, {
    equipment_id: row.equipment_id,
    record_date: row.record_date,
    availability: row.availability,
    performance: row.performance,
    quality: row.quality,
    remark: row.remark || '',
  });
  visible.value = true;
}

async function submit() {
  if (!form.equipment_id || !form.record_date) {
    ElMessage.warning('请选择设备与日期');
    return;
  }
  await upsertOeeRecordApi({
    equipment_id: form.equipment_id,
    record_date: form.record_date,
    availability: form.availability,
    performance: form.performance,
    quality: form.quality,
    remark: form.remark || undefined,
  });
  ElMessage.success('已保存');
  visible.value = false;
  gridApi.reload();
}

async function remove(row: OeeRecord) {
  try {
    await ElMessageBox.confirm('确认删除该 OEE 记录？', '提示', {
      type: 'warning',
    });
    await deleteOeeRecordApi(row.id);
    ElMessage.success('已删除');
    gridApi.reload();
  } catch (error: any) {
    if (error !== 'cancel') console.error(error);
  }
}

onMounted(async () => {
  equipments.value = (await getEquipmentListApi()) || [];
  gridApi.formApi?.updateSchema?.([
    {
      fieldName: 'equipment_id',
      componentProps: {
        clearable: true,
        filterable: true,
        options: equipments.value.map((e) => ({
          label: `${e.number} ${e.name}`,
          value: e.id,
        })),
      },
    },
  ]);
});
</script>

<template>
  <Page auto-content-height>
    <Grid>
      <template #toolbar-actions>
        <ElButton type="primary" :icon="Plus" @click="openCreate">录入</ElButton>
      </template>
      <template #cell-equipment="{ row }">
        {{ row.equipment_number }} {{ row.equipment_name }}
      </template>
      <template #cell-oee="{ row }">
        <ElTag v-if="row.incomplete" type="warning" size="small">数据不足</ElTag>
        <span v-else>{{ row.oee }}</span>
      </template>
      <template #cell-actions="{ row }">
        <ElButton link type="primary" @click="openEdit(row)">编辑</ElButton>
        <ElButton link type="danger" @click="remove(row)">删除</ElButton>
      </template>
    </Grid>

    <ElDialog v-model="visible" title="设备日 OEE" width="480px" destroy-on-close>
      <ElForm label-width="90px">
        <ElFormItem label="设备" required>
          <ElSelect v-model="form.equipment_id" filterable class="w-full">
            <ElOption
              v-for="e in equipments"
              :key="e.id"
              :label="`${e.number} ${e.name}`"
              :value="e.id"
            />
          </ElSelect>
        </ElFormItem>
        <ElFormItem label="日期" required>
          <ElDatePicker
            v-model="form.record_date"
            value-format="YYYY-MM-DD"
            class="w-full"
          />
        </ElFormItem>
        <ElFormItem label="可用率">
          <ElInputNumber
            v-model="form.availability"
            :min="0"
            :max="1"
            :step="0.01"
            :precision="4"
            class="w-full"
          />
        </ElFormItem>
        <ElFormItem label="性能率">
          <ElInputNumber
            v-model="form.performance"
            :min="0"
            :max="1"
            :step="0.01"
            :precision="4"
            class="w-full"
          />
        </ElFormItem>
        <ElFormItem label="良率">
          <ElInputNumber
            v-model="form.quality"
            :min="0"
            :max="1"
            :step="0.01"
            :precision="4"
            class="w-full"
          />
        </ElFormItem>
        <ElFormItem label="备注">
          <ElInput v-model="form.remark" />
        </ElFormItem>
      </ElForm>
      <template #footer>
        <ElButton @click="visible = false">取消</ElButton>
        <ElButton type="primary" @click="submit">保存</ElButton>
      </template>
    </ElDialog>
  </Page>
</template>
