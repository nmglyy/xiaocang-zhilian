<script lang="ts" setup>
import type { AccountBook } from '#/api/core/erp-ledger';

import { onMounted, reactive, ref } from 'vue';

import { Page } from '@vben/common-ui';
import { Plus, Refresh } from '@vben/icons';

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
  ElTable,
  ElTableColumn,
  ElTag,
} from 'element-plus';

import {
  createAccountBookApi,
  getAccountBooksApi,
  setDefaultAccountBookApi,
  updateAccountBookApi,
} from '#/api/core/erp-ledger';
import { setAccountBook } from '#/utils/account-book';

defineOptions({ name: 'ErpAccountBooks' });

const loading = ref(false);
const rows = ref<AccountBook[]>([]);
const createVisible = ref(false);
const form = reactive({
  name: '',
  company_name: '',
  tax_no: '',
  standard: 'small',
  taxpayer_type: 'general',
  industry: '',
  start_year: new Date().getFullYear(),
  start_month: new Date().getMonth() + 1,
  require_approve: true,
  make_default: false,
  accountant: '',
});

async function loadData() {
  loading.value = true;
  try {
    const list = await getAccountBooksApi();
    rows.value = Array.isArray(list) ? list : [];
  } catch (error) {
    console.error(error);
    ElMessage.error('加载账套失败');
  } finally {
    loading.value = false;
  }
}

function openCreate() {
  Object.assign(form, {
    name: '',
    company_name: '',
    tax_no: '',
    standard: 'small',
    taxpayer_type: 'general',
    industry: '',
    start_year: new Date().getFullYear(),
    start_month: new Date().getMonth() + 1,
    require_approve: true,
    make_default: false,
    accountant: '',
  });
  createVisible.value = true;
}

async function submitCreate() {
  if (!form.name.trim()) {
    ElMessage.warning('请填写账套名称');
    return;
  }
  try {
    const book = await createAccountBookApi({ ...form });
    ElMessage.success('账套已创建');
    createVisible.value = false;
    setAccountBook(book.id, book.name);
    await loadData();
  } catch (error) {
    console.error(error);
  }
}

async function setDefault(row: AccountBook) {
  try {
    await setDefaultAccountBookApi(row.id);
    ElMessage.success('已设为默认账套');
    await loadData();
  } catch (error) {
    console.error(error);
  }
}

async function toggleStatus(row: AccountBook) {
  const next = row.status === 'active' ? 'disabled' : 'active';
  try {
    await updateAccountBookApi(row.id, { status: next });
    ElMessage.success(next === 'active' ? '已启用' : '已停用');
    await loadData();
  } catch (error) {
    console.error(error);
  }
}

function switchTo(row: AccountBook) {
  setAccountBook(row.id, row.name);
  ElMessage.success(`已切换到 ${row.name}`);
}

onMounted(loadData);
</script>

<template>
  <Page auto-content-height>
    <div class="flex flex-col gap-3 p-3">
      <div class="flex items-center gap-2">
        <ElButton type="primary" @click="loadData">
          <Refresh class="mr-1 size-4" />
          刷新
        </ElButton>
        <ElButton type="success" @click="openCreate">
          <Plus class="mr-1 size-4" />
          新建账套
        </ElButton>
      </div>

      <ElTable v-loading="loading" :data="rows" border stripe>
        <ElTableColumn prop="name" label="账套名称" min-width="140" />
        <ElTableColumn prop="company_name" label="企业名称" min-width="160" />
        <ElTableColumn label="准则" width="140">
          <template #default="{ row }">
            {{ row.standard_display || row.standard }}
          </template>
        </ElTableColumn>
        <ElTableColumn label="纳税性质" width="120">
          <template #default="{ row }">
            {{ row.taxpayer_type_display || row.taxpayer_type }}
          </template>
        </ElTableColumn>
        <ElTableColumn label="启用期间" width="110">
          <template #default="{ row }">
            {{ row.start_year }}-{{ String(row.start_month).padStart(2, '0') }}
          </template>
        </ElTableColumn>
        <ElTableColumn label="默认" width="80" align="center">
          <template #default="{ row }">
            <ElTag v-if="row.is_default" type="success" size="small">默认</ElTag>
          </template>
        </ElTableColumn>
        <ElTableColumn label="状态" width="90" align="center">
          <template #default="{ row }">
            <ElTag :type="row.status === 'active' ? 'success' : 'info'" size="small">
              {{ row.status_display || row.status }}
            </ElTag>
          </template>
        </ElTableColumn>
        <ElTableColumn label="操作" width="260" fixed="right">
          <template #default="{ row }">
            <ElButton link type="primary" @click="switchTo(row)">切换</ElButton>
            <ElButton
              link
              type="success"
              :disabled="row.is_default"
              @click="setDefault(row)"
            >
              设默认
            </ElButton>
            <ElButton link type="warning" @click="toggleStatus(row)">
              {{ row.status === 'active' ? '停用' : '启用' }}
            </ElButton>
          </template>
        </ElTableColumn>
      </ElTable>
    </div>

    <ElDialog v-model="createVisible" title="新建账套" width="520px" destroy-on-close>
      <ElForm label-width="100px">
        <ElFormItem label="账套名称" required>
          <ElInput v-model="form.name" placeholder="如：总部账套" />
        </ElFormItem>
        <ElFormItem label="企业名称">
          <ElInput v-model="form.company_name" />
        </ElFormItem>
        <ElFormItem label="税号">
          <ElInput v-model="form.tax_no" />
        </ElFormItem>
        <ElFormItem label="会计准则">
          <ElSelect v-model="form.standard" style="width: 100%">
            <ElOption label="小企业会计准则" value="small" />
            <ElOption label="企业会计准则" value="enterprise" />
          </ElSelect>
        </ElFormItem>
        <ElFormItem label="纳税性质">
          <ElSelect v-model="form.taxpayer_type" style="width: 100%">
            <ElOption label="一般纳税人" value="general" />
            <ElOption label="小规模纳税人" value="small_scale" />
          </ElSelect>
        </ElFormItem>
        <ElFormItem label="所属行业">
          <ElInput v-model="form.industry" />
        </ElFormItem>
        <ElFormItem label="启用年/月">
          <div class="flex gap-2">
            <ElInputNumber v-model="form.start_year" :min="2000" :max="2100" />
            <ElInputNumber v-model="form.start_month" :min="1" :max="12" />
          </div>
        </ElFormItem>
        <ElFormItem label="会计主管">
          <ElInput v-model="form.accountant" />
        </ElFormItem>
        <ElFormItem label="须先审核">
          <ElSwitch v-model="form.require_approve" />
        </ElFormItem>
        <ElFormItem label="设为默认">
          <ElSwitch v-model="form.make_default" />
        </ElFormItem>
      </ElForm>
      <template #footer>
        <ElButton @click="createVisible = false">取消</ElButton>
        <ElButton type="primary" @click="submitCreate">创建并初始化科目</ElButton>
      </template>
    </ElDialog>
  </Page>
</template>
