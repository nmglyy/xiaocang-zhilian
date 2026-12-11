<script lang="ts" setup>
import type { Factory } from '#/api/core/erp-mfg-ext';

import { reactive, ref } from 'vue';

import { Page } from '@vben/common-ui';
import { Plus } from '@vben/icons';

import {
  ElButton,
  ElDialog,
  ElForm,
  ElFormItem,
  ElInput,
  ElMessage,
  ElSwitch,
  ElTag,
} from 'element-plus';

import {
  createFactoryApi,
  getFactoryListApi,
  updateFactoryApi,
} from '#/api/core/erp-mfg-ext';
import { useZqTable } from '#/components/zq-table';

defineOptions({ name: 'ErpFactory' });

const visible = ref(false);
const editing = ref<Factory | null>(null);
const form = reactive({
  number: '',
  name: '',
  is_active: true,
  remark: '',
});

async function fetchFactoryList(params: any) {
  const list = (await getFactoryListApi()) || [];
  const number = (params.form?.number || '').trim().toLowerCase();
  const name = (params.form?.name || '').trim().toLowerCase();
  const rows = list.filter((r) => {
    if (number && !String(r.number || '').toLowerCase().includes(number)) {
      return false;
    }
    if (name && !String(r.name || '').toLowerCase().includes(name)) {
      return false;
    }
    return true;
  });
  return { items: rows, total: rows.length };
}

const [Grid, gridApi] = useZqTable({
  gridOptions: {
    columns: [
      { key: 'number', title: '编号', width: 140 },
      { key: 'name', title: '名称', minWidth: 180 },
      {
        key: 'is_active',
        title: '启用',
        width: 90,
        align: 'center',
        slots: { default: 'cell-is_active' },
      },
      { key: 'remark', title: '备注', minWidth: 160 },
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
      ajax: { query: fetchFactoryList },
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

function openCreate() {
  editing.value = null;
  Object.assign(form, { number: '', name: '', is_active: true, remark: '' });
  visible.value = true;
}

function openEdit(row: Factory) {
  editing.value = row;
  Object.assign(form, {
    number: row.number,
    name: row.name,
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
  try {
    const payload = {
      number: form.number || undefined,
      name: form.name,
      is_active: form.is_active,
      remark: form.remark || undefined,
    };
    if (editing.value) await updateFactoryApi(editing.value.id, payload);
    else await createFactoryApi(payload);
    ElMessage.success('保存成功');
    visible.value = false;
    gridApi.reload();
  } catch (error) {
    console.error(error);
  }
}
</script>

<template>
  <Page auto-content-height>
    <Grid>
      <template #toolbar-actions>
        <ElButton type="primary" :icon="Plus" @click="openCreate">新建</ElButton>
      </template>
      <template #cell-is_active="{ row }">
        <ElTag :type="row.is_active ? 'success' : 'info'" size="small">
          {{ row.is_active ? '是' : '否' }}
        </ElTag>
      </template>
      <template #cell-actions="{ row }">
        <ElButton link type="primary" @click="openEdit(row)">编辑</ElButton>
      </template>
    </Grid>

    <ElDialog
      v-model="visible"
      :title="editing ? '编辑工厂' : '新建工厂'"
      width="480px"
    >
      <ElForm label-width="80px">
        <ElFormItem label="编号"
          ><ElInput v-model="form.number"
        /></ElFormItem>
        <ElFormItem label="名称" required
          ><ElInput v-model="form.name"
        /></ElFormItem>
        <ElFormItem label="启用"
          ><ElSwitch v-model="form.is_active"
        /></ElFormItem>
        <ElFormItem label="备注"
          ><ElInput v-model="form.remark"
        /></ElFormItem>
      </ElForm>
      <template #footer>
        <ElButton @click="visible = false">取消</ElButton>
        <ElButton type="primary" @click="submit">确定</ElButton>
      </template>
    </ElDialog>
  </Page>
</template>
