<script lang="ts" setup>
import type { BusinessProject } from '#/api/core/erp-project';

import { onMounted, reactive, ref } from 'vue';
import { useRouter } from 'vue-router';

import { Page } from '@vben/common-ui';

import {
  ElButton,
  ElCard,
  ElDialog,
  ElForm,
  ElFormItem,
  ElInput,
  ElMessage,
  ElOption,
  ElSelect,
  ElTable,
  ElTableColumn,
  ElTag,
} from 'element-plus';

import { getSimpleDeptListApi } from '#/api/core/dept';
import { getAllClientApi } from '#/api/core/erp-base';
import {
  createBusinessProjectApi,
  getBusinessProjectsApi,
  syncBusinessProjectsFromAccountingApi,
} from '#/api/core/erp-project';

defineOptions({ name: 'ErpBusinessProjectList' });

const router = useRouter();
const loading = ref(false);
const rows = ref<BusinessProject[]>([]);
const keyword = ref('');
const statusFilter = ref('');
const typeFilter = ref('');
const archivedFilter = ref('0');
const createVisible = ref(false);
const clientOptions = ref<Array<{ label: string; value: string }>>([]);
const deptOptions = ref<Array<{ label: string; value: string }>>([]);
const form = reactive({
  code: '',
  name: '',
  project_type: 'other',
  client_id: '',
  dept_id: '',
  owner_name: '',
  status: 'active',
  remark: '',
});

const STATUS_MAP: Record<string, { label: string; type: string }> = {
  draft: { label: '立项', type: 'info' },
  active: { label: '执行', type: 'success' },
  completed: { label: '完工', type: 'warning' },
  closed: { label: '关闭', type: 'danger' },
};

const TYPE_MAP: Record<string, string> = {
  investment: '投资',
  engineering: '工程',
  it_service: 'IT服务',
  research: '科研',
  other: '其他',
};

async function loadData() {
  loading.value = true;
  try {
    const res = await getBusinessProjectsApi({
      page: 1,
      pageSize: 200,
      name: keyword.value || undefined,
      status: statusFilter.value || undefined,
      project_type: typeFilter.value || undefined,
      archived: archivedFilter.value || '0',
    });
    rows.value = Array.isArray(res) ? res : (res as any).items || [];
  } catch {
    ElMessage.error('加载项目失败');
  } finally {
    loading.value = false;
  }
}

async function loadClients() {
  try {
    const list = await getAllClientApi();
    clientOptions.value = (list || []).map((c: any) => ({
      label: c.name,
      value: c.id,
    }));
  } catch {
    clientOptions.value = [];
  }
}

async function loadDepts() {
  try {
    const list = await getSimpleDeptListApi();
    deptOptions.value = (Array.isArray(list) ? list : []).map((d: any) => ({
      label: d.name,
      value: d.id,
    }));
  } catch {
    deptOptions.value = [];
  }
}

async function submitCreate() {
  if (!form.code || !form.name) {
    ElMessage.warning('请填写编码和名称');
    return;
  }
  try {
    await createBusinessProjectApi({
      code: form.code,
      name: form.name,
      project_type: form.project_type,
      client_id: form.client_id || undefined,
      dept_id: form.dept_id || undefined,
      owner_name: form.owner_name || undefined,
      status: form.status,
      remark: form.remark || undefined,
      auto_create_accounting: true,
    });
    ElMessage.success('已创建项目（并绑定核算项目）');
    createVisible.value = false;
    form.code = '';
    form.name = '';
    form.project_type = 'other';
    form.client_id = '';
    form.dept_id = '';
    form.owner_name = '';
    form.remark = '';
    await loadData();
  } catch (e) {
    console.error(e);
  }
}

async function syncFromAccounting() {
  try {
    const res = await syncBusinessProjectsFromAccountingApi();
    ElMessage.success(`同步完成：新建 ${res.created}，跳过 ${res.skipped}`);
    await loadData();
  } catch (e) {
    console.error(e);
  }
}

function openDetail(row: BusinessProject) {
  void router.push({
    path: '/project/detail',
    query: { id: row.id },
  });
}

onMounted(async () => {
  await Promise.all([loadClients(), loadDepts()]);
  await loadData();
});
</script>

<template>
  <Page auto-content-height>
    <ElCard shadow="never" class="mb-3">
      <ElForm inline>
        <ElFormItem label="名称">
          <ElInput v-model="keyword" clearable placeholder="项目名称" style="width: 180px" />
        </ElFormItem>
        <ElFormItem label="类型">
          <ElSelect v-model="typeFilter" clearable placeholder="全部" style="width: 120px">
            <ElOption v-for="(label, key) in TYPE_MAP" :key="key" :label="label" :value="key" />
          </ElSelect>
        </ElFormItem>
        <ElFormItem label="状态">
          <ElSelect v-model="statusFilter" clearable placeholder="全部" style="width: 120px">
            <ElOption label="立项" value="draft" />
            <ElOption label="执行" value="active" />
            <ElOption label="完工" value="completed" />
            <ElOption label="关闭" value="closed" />
          </ElSelect>
        </ElFormItem>
        <ElFormItem label="归档">
          <ElSelect v-model="archivedFilter" style="width: 120px">
            <ElOption label="未归档" value="0" />
            <ElOption label="已归档" value="1" />
            <ElOption label="全部" value="all" />
          </ElSelect>
        </ElFormItem>
        <ElFormItem>
          <ElButton type="primary" @click="loadData">查询</ElButton>
          <ElButton type="success" @click="createVisible = true">新建项目</ElButton>
          <ElButton @click="syncFromAccounting">从核算项目同步</ElButton>
        </ElFormItem>
      </ElForm>
    </ElCard>

    <ElCard shadow="never">
      <ElTable v-loading="loading" :data="rows" border stripe>
        <ElTableColumn prop="code" label="编码" width="120" />
        <ElTableColumn prop="name" label="名称" min-width="160" />
        <ElTableColumn label="类型" width="100">
          <template #default="{ row }">
            {{ row.project_type_display || TYPE_MAP[row.project_type || ''] || '-' }}
          </template>
        </ElTableColumn>
        <ElTableColumn prop="client_name" label="客户" min-width="120" />
        <ElTableColumn prop="dept_name" label="部门" width="120" />
        <ElTableColumn prop="owner_name" label="负责人" width="100" />
        <ElTableColumn label="核算项目" min-width="140">
          <template #default="{ row }">
            {{ row.accounting_project_code || '-' }}
            <span v-if="row.accounting_project_name" class="text-gray-400">
              / {{ row.accounting_project_name }}
            </span>
          </template>
        </ElTableColumn>
        <ElTableColumn label="状态" width="120" align="center">
          <template #default="{ row }">
            <ElTag :type="(STATUS_MAP[row.status]?.type as any) || 'info'" size="small">
              {{ row.status_display || STATUS_MAP[row.status]?.label || row.status }}
            </ElTag>
            <ElTag v-if="row.is_archived" class="ml-1" type="info" size="small">归档</ElTag>
          </template>
        </ElTableColumn>
        <ElTableColumn label="操作" width="100" fixed="right">
          <template #default="{ row }">
            <ElButton link type="primary" @click="openDetail(row)">详情</ElButton>
          </template>
        </ElTableColumn>
      </ElTable>
    </ElCard>

    <ElDialog v-model="createVisible" title="新建业务项目" width="520px">
      <ElForm label-width="96px">
        <ElFormItem label="编码" required>
          <ElInput v-model="form.code" placeholder="将同步为核算项目编码" />
        </ElFormItem>
        <ElFormItem label="名称" required>
          <ElInput v-model="form.name" />
        </ElFormItem>
        <ElFormItem label="类型">
          <ElSelect v-model="form.project_type" class="w-full">
            <ElOption v-for="(label, key) in TYPE_MAP" :key="key" :label="label" :value="key" />
          </ElSelect>
        </ElFormItem>
        <ElFormItem label="客户">
          <ElSelect v-model="form.client_id" clearable filterable class="w-full">
            <ElOption
              v-for="c in clientOptions"
              :key="c.value"
              :label="c.label"
              :value="c.value"
            />
          </ElSelect>
        </ElFormItem>
        <ElFormItem label="部门">
          <ElSelect v-model="form.dept_id" clearable filterable class="w-full">
            <ElOption
              v-for="d in deptOptions"
              :key="d.value"
              :label="d.label"
              :value="d.value"
            />
          </ElSelect>
        </ElFormItem>
        <ElFormItem label="负责人">
          <ElInput v-model="form.owner_name" />
        </ElFormItem>
        <ElFormItem label="状态">
          <ElSelect v-model="form.status" class="w-full">
            <ElOption label="立项" value="draft" />
            <ElOption label="执行" value="active" />
          </ElSelect>
        </ElFormItem>
        <ElFormItem label="备注">
          <ElInput v-model="form.remark" type="textarea" />
        </ElFormItem>
      </ElForm>
      <template #footer>
        <ElButton @click="createVisible = false">取消</ElButton>
        <ElButton type="primary" @click="submitCreate">创建</ElButton>
      </template>
    </ElDialog>
  </Page>
</template>
