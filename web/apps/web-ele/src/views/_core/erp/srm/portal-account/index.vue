<script lang="ts" setup>
import { onMounted, reactive, ref } from 'vue';

import { Page } from '@vben/common-ui';

import {
  ElButton,
  ElDialog,
  ElForm,
  ElFormItem,
  ElInput,
  ElMessage,
  ElMessageBox,
  ElOption,
  ElSelect,
  ElTable,
  ElTableColumn,
  ElTag,
} from 'element-plus';

import { getSrmSupplierListApi, type SrmSupplier } from '#/api/core/erp-srm';
import {
  createPortalAccountApi,
  listPortalAccountsApi,
  resetPortalPasswordApi,
  setPortalAccountActiveApi,
} from '#/api/core/portal';

defineOptions({ name: 'ErpSrmPortalAccount' });

const rows = ref<any[]>([]);
const suppliers = ref<SrmSupplier[]>([]);
const loading = ref(false);
const dialog = ref(false);
const form = reactive({
  supplier_id: '',
  username: '',
  password: '',
  name: '',
  mobile: '',
});

async function load() {
  loading.value = true;
  try {
    rows.value = await listPortalAccountsApi();
  } finally {
    loading.value = false;
  }
}

async function loadSuppliers() {
  const res = await getSrmSupplierListApi({ page: 1, size: 200 });
  suppliers.value = res.items || [];
}

async function create() {
  if (!form.supplier_id || !form.username || !form.password) {
    ElMessage.warning('请填写供应商、用户名、密码');
    return;
  }
  await createPortalAccountApi({ ...form });
  ElMessage.success('已创建门户账号');
  dialog.value = false;
  await load();
}

async function toggleActive(row: any) {
  await setPortalAccountActiveApi(row.id, !row.is_active);
  ElMessage.success(row.is_active ? '已停用' : '已启用');
  await load();
}

async function resetPwd(row: any) {
  const { value } = await ElMessageBox.prompt('新密码（至少6位）', '重置密码', {
    inputPattern: /.{6,}/,
    inputErrorMessage: '至少6位',
  });
  await resetPortalPasswordApi(row.id, value);
  ElMessage.success('密码已重置');
}

onMounted(async () => {
  await Promise.all([load(), loadSuppliers()]);
});
</script>

<template>
  <Page description="为供应商创建门户登录账号（一人一家供应商）" title="门户账号">
    <div class="toolbar">
      <ElButton type="primary" @click="dialog = true">新建账号</ElButton>
    </div>
    <ElTable v-loading="loading" :data="rows" border stripe>
      <ElTableColumn prop="supplier_name" label="供应商" min-width="160" />
      <ElTableColumn prop="username" label="用户名" width="140" />
      <ElTableColumn prop="name" label="姓名" width="120" />
      <ElTableColumn prop="mobile" label="手机" width="130" />
      <ElTableColumn prop="is_active" label="状态" width="90">
        <template #default="{ row }">
          <ElTag :type="row.is_active ? 'success' : 'info'" size="small">
            {{ row.is_active ? '启用' : '停用' }}
          </ElTag>
        </template>
      </ElTableColumn>
      <ElTableColumn label="操作" width="200" fixed="right">
        <template #default="{ row }">
          <ElButton link type="primary" @click="toggleActive(row)">
            {{ row.is_active ? '停用' : '启用' }}
          </ElButton>
          <ElButton link type="warning" @click="resetPwd(row)">重置密码</ElButton>
        </template>
      </ElTableColumn>
    </ElTable>

    <ElDialog v-model="dialog" title="新建门户账号" width="480px">
      <ElForm label-width="90px">
        <ElFormItem label="供应商">
          <ElSelect v-model="form.supplier_id" filterable style="width: 100%">
            <ElOption
              v-for="s in suppliers"
              :key="s.id"
              :label="`${s.number} ${s.name}`"
              :value="s.id"
            />
          </ElSelect>
        </ElFormItem>
        <ElFormItem label="用户名">
          <ElInput v-model="form.username" />
        </ElFormItem>
        <ElFormItem label="密码">
          <ElInput v-model="form.password" type="password" show-password />
        </ElFormItem>
        <ElFormItem label="姓名">
          <ElInput v-model="form.name" />
        </ElFormItem>
        <ElFormItem label="手机">
          <ElInput v-model="form.mobile" />
        </ElFormItem>
      </ElForm>
      <template #footer>
        <ElButton @click="dialog = false">取消</ElButton>
        <ElButton type="primary" @click="create">创建</ElButton>
      </template>
    </ElDialog>
  </Page>
</template>

<style scoped>
.toolbar {
  margin-bottom: 12px;
}
</style>
