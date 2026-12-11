<script lang="ts" setup>
import { onMounted, reactive, ref } from 'vue';

import { Page } from '@vben/common-ui';
import { Plus, Refresh } from '@vben/icons';

import {
  ElButton,
  ElDialog,
  ElForm,
  ElFormItem,
  ElInput,
  ElMessage,
  ElTable,
  ElTableColumn,
} from 'element-plus';

import {
  createAccountingProjectApi,
  getAccountingProjectsApi,
} from '#/api/core/erp-ledger';

defineOptions({ name: 'ErpAccountingProjects' });

const loading = ref(false);
const rows = ref<any[]>([]);
const createVisible = ref(false);
const form = reactive({
  code: '',
  name: '',
  remark: '',
});

async function loadData() {
  loading.value = true;
  try {
    const data = await getAccountingProjectsApi();
    rows.value = Array.isArray(data) ? data : [];
  } catch (error) {
    console.error(error);
    ElMessage.error('加载核算项目失败');
  } finally {
    loading.value = false;
  }
}

async function submitCreate() {
  if (!form.code || !form.name) {
    ElMessage.warning('请填写编码和名称');
    return;
  }
  try {
    await createAccountingProjectApi({ ...form });
    ElMessage.success('已新增核算项目');
    createVisible.value = false;
    form.code = '';
    form.name = '';
    form.remark = '';
    await loadData();
  } catch (error) {
    console.error(error);
  }
}

onMounted(loadData);
</script>

<template>
  <Page auto-content-height>
    <div class="flex flex-col gap-3 p-3">
      <div class="flex gap-2">
        <ElButton type="primary" @click="loadData">
          <Refresh class="mr-1 size-4" />
          刷新
        </ElButton>
        <ElButton type="success" @click="createVisible = true">
          <Plus class="mr-1 size-4" />
          新增项目
        </ElButton>
      </div>

      <ElTable v-loading="loading" :data="rows" border stripe>
        <ElTableColumn prop="code" label="编码" width="140" />
        <ElTableColumn prop="name" label="名称" min-width="180" />
        <ElTableColumn prop="remark" label="备注" min-width="200" show-overflow-tooltip />
      </ElTable>
    </div>

    <ElDialog v-model="createVisible" title="新增核算项目" width="420px">
      <ElForm label-width="80px">
        <ElFormItem label="编码" required>
          <ElInput v-model="form.code" />
        </ElFormItem>
        <ElFormItem label="名称" required>
          <ElInput v-model="form.name" />
        </ElFormItem>
        <ElFormItem label="备注">
          <ElInput v-model="form.remark" type="textarea" />
        </ElFormItem>
      </ElForm>
      <template #footer>
        <ElButton @click="createVisible = false">取消</ElButton>
        <ElButton type="primary" @click="submitCreate">保存</ElButton>
      </template>
    </ElDialog>
  </Page>
</template>
