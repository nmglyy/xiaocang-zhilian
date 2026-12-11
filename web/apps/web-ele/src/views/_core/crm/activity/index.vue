<script lang="ts" setup>
import type { CrmActivity, CrmActivityCreateInput } from '#/api/core/crm';

import { computed, onMounted, reactive, ref } from 'vue';

import { Page } from '@vben/common-ui';
import { Plus, Search } from '@vben/icons';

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
  ElSwitch,
  ElTable,
  ElTableColumn,
  ElTag,
} from 'element-plus';

import {
  createCrmActivityApi,
  doneCrmActivityApi,
  getCrmActivityListApi,
  getCrmOverdueActivityListApi,
} from '#/api/core/crm';

import CrmRelatedSelect from '../components/crm-related-select.vue';

defineOptions({ name: 'CrmActivity' });

const TYPE_LABELS: Record<string, string> = {
  follow: '跟进记录',
  task: '待办任务',
  visit: '拜访',
  collection: '催收任务',
};

const RELATED_LABELS: Record<string, string> = {
  client: '客户',
  lead: '线索',
  opportunity: '商机',
};

const STATUS_LABELS: Record<string, string> = {
  open: '未完成',
  done: '已完成',
  cancelled: '已取消',
};

const list = ref<CrmActivity[]>([]);
const overdueIds = ref<Set<string>>(new Set());
const loading = ref(false);
const total = ref(0);
const currentPage = ref(1);
const pageSize = ref(20);
const statusFilter = ref<string>();
const typeFilter = ref<string>();
const onlyOverdue = ref(false);

const createVisible = ref(false);
const saving = ref(false);
const form = reactive<CrmActivityCreateInput>({
  activity_type: 'task',
  related_type: 'client',
  related_id: '',
  title: '',
  content: '',
  status: 'open',
  due_at: '',
  channel: '',
});

const displayList = computed(() => {
  if (!onlyOverdue.value) return list.value;
  return list.value.filter((item) => overdueIds.value.has(item.id));
});

async function fetchOverdueIds() {
  try {
    const res = await getCrmOverdueActivityListApi({ page: 1, pageSize: 200 });
    overdueIds.value = new Set((res.items || []).map((i) => i.id));
  } catch {
    overdueIds.value = new Set();
  }
}

async function fetchList() {
  try {
    loading.value = true;
    if (onlyOverdue.value) {
      const res = await getCrmOverdueActivityListApi({
        page: currentPage.value,
        pageSize: pageSize.value,
      });
      list.value = res.items || [];
      total.value = res.total || 0;
      overdueIds.value = new Set(list.value.map((i) => i.id));
    } else {
      const res = await getCrmActivityListApi({
        page: currentPage.value,
        pageSize: pageSize.value,
        status: statusFilter.value,
        activity_type: typeFilter.value,
      });
      list.value = res.items || [];
      total.value = res.total || 0;
      await fetchOverdueIds();
    }
  } catch {
    ElMessage.error('加载跟进任务失败');
  } finally {
    loading.value = false;
  }
}

function openCreate() {
  Object.assign(form, {
    activity_type: 'task',
    related_type: 'client',
    related_id: '',
    title: '',
    content: '',
    status: 'open',
    due_at: '',
    channel: '',
  });
  createVisible.value = true;
}

async function handleCreate() {
  if (!form.title.trim() || !form.related_id) {
    ElMessage.warning('请填写标题并选择关联对象');
    return;
  }
  try {
    saving.value = true;
    const payload: CrmActivityCreateInput = {
      ...form,
      title: form.title.trim(),
      related_id: form.related_id,
      due_at: form.due_at || undefined,
    };
    await createCrmActivityApi(payload);
    ElMessage.success('创建成功');
    createVisible.value = false;
    await fetchList();
  } catch {
    ElMessage.error('创建失败');
  } finally {
    saving.value = false;
  }
}

async function handleDone(row: CrmActivity) {
  try {
    await doneCrmActivityApi(row.id);
    ElMessage.success('已完成');
    await fetchList();
  } catch {
    ElMessage.error('操作失败');
  }
}

function handleSearch() {
  currentPage.value = 1;
  fetchList();
}

function handlePageChange(page: number) {
  currentPage.value = page;
  fetchList();
}

function handleSizeChange(size: number) {
  pageSize.value = size;
  currentPage.value = 1;
  fetchList();
}

function isOverdue(row: CrmActivity) {
  return overdueIds.value.has(row.id) || (onlyOverdue.value && row.status === 'open');
}

function formatTime(val?: string | null) {
  if (!val) return '-';
  return val.replace('T', ' ').slice(0, 16);
}

function rowClassName({ row }: { row: CrmActivity }) {
  return isOverdue(row) ? 'crm-overdue-row' : '';
}

onMounted(fetchList);
</script>

<template>
  <Page auto-content-height>
    <ElCard shadow="never" style="border: none">
      <div class="mb-4 flex flex-wrap items-center gap-3">
        <ElSelect
          v-model="typeFilter"
          clearable
          placeholder="类型"
          style="width: 130px"
          :disabled="onlyOverdue"
          @change="handleSearch"
        >
          <ElOption
            v-for="(label, value) in TYPE_LABELS"
            :key="value"
            :label="label"
            :value="value"
          />
        </ElSelect>
        <ElSelect
          v-model="statusFilter"
          clearable
          placeholder="状态"
          style="width: 120px"
          :disabled="onlyOverdue"
          @change="handleSearch"
        >
          <ElOption
            v-for="(label, value) in STATUS_LABELS"
            :key="value"
            :label="label"
            :value="value"
          />
        </ElSelect>
        <div class="flex items-center gap-2">
          <span class="text-sm text-gray-600">仅看逾期</span>
          <ElSwitch v-model="onlyOverdue" @change="handleSearch" />
        </div>
        <ElButton type="primary" :icon="Search" @click="handleSearch">查询</ElButton>
        <ElButton :icon="Plus" type="primary" @click="openCreate">新建任务</ElButton>
      </div>

      <ElTable
        v-loading="loading"
        :data="displayList"
        :row-class-name="rowClassName"
        stripe
        style="width: 100%"
      >
        <ElTableColumn type="index" label="序号" width="60" />
        <ElTableColumn prop="title" label="标题" min-width="160">
          <template #default="{ row }">
            {{ row.title }}
            <ElTag v-if="row.channel === 'promise'" size="small" type="warning" class="ml-1">
              承诺
            </ElTag>
          </template>
        </ElTableColumn>
        <ElTableColumn label="类型" width="110">
          <template #default="{ row }">
            {{ TYPE_LABELS[row.activity_type] || row.activity_type }}
          </template>
        </ElTableColumn>
        <ElTableColumn label="关联" min-width="140">
          <template #default="{ row }">
            {{ RELATED_LABELS[row.related_type] || row.related_type }} /
            {{ row.related_id?.slice(0, 8) }}
          </template>
        </ElTableColumn>
        <ElTableColumn label="状态" width="100" align="center">
          <template #default="{ row }">
            <ElTag :type="isOverdue(row) ? 'danger' : row.status === 'done' ? 'success' : 'warning'">
              {{ isOverdue(row) && row.status === 'open' ? '逾期' : STATUS_LABELS[row.status] || row.status }}
            </ElTag>
          </template>
        </ElTableColumn>
        <ElTableColumn label="截止时间" min-width="140">
          <template #default="{ row }">
            {{ formatTime(row.due_at) }}
          </template>
        </ElTableColumn>
        <ElTableColumn prop="owner_name" label="负责人" min-width="100" />
        <ElTableColumn prop="content" label="内容" min-width="160" show-overflow-tooltip />
        <ElTableColumn label="操作" fixed="right" width="100" align="center">
          <template #default="{ row }">
            <ElButton
              v-if="row.status === 'open'"
              link
              type="success"
              @click="handleDone(row)"
            >
              完成
            </ElButton>
            <span v-else class="text-gray-400">-</span>
          </template>
        </ElTableColumn>
      </ElTable>

      <div class="mt-4 flex justify-end">
        <el-pagination
          :current-page="currentPage"
          :page-size="pageSize"
          :page-sizes="[10, 20, 50, 100]"
          :total="total"
          background
          layout="total, sizes, prev, pager, next, jumper"
          @current-change="handlePageChange"
          @size-change="handleSizeChange"
        />
      </div>
    </ElCard>

    <ElDialog v-model="createVisible" title="新建跟进 / 任务" width="520px" destroy-on-close>
      <ElForm label-width="90px">
        <ElFormItem label="类型">
          <ElSelect v-model="form.activity_type" style="width: 100%">
            <ElOption
              v-for="(label, value) in TYPE_LABELS"
              :key="value"
              :label="label"
              :value="value"
            />
          </ElSelect>
        </ElFormItem>
        <ElFormItem label="关联类型">
          <ElSelect v-model="form.related_type" style="width: 100%">
            <ElOption
              v-for="(label, value) in RELATED_LABELS"
              :key="value"
              :label="label"
              :value="value"
            />
          </ElSelect>
        </ElFormItem>
        <ElFormItem label="关联对象" required>
          <CrmRelatedSelect v-model="form.related_id" :related-type="form.related_type" />
        </ElFormItem>
        <ElFormItem label="标题" required>
          <ElInput v-model="form.title" />
        </ElFormItem>
        <ElFormItem label="内容">
          <ElInput v-model="form.content" type="textarea" :rows="2" />
        </ElFormItem>
        <ElFormItem label="截止时间">
          <ElInput v-model="form.due_at" placeholder="YYYY-MM-DDTHH:mm:ss" />
        </ElFormItem>
        <ElFormItem label="渠道">
          <ElInput v-model="form.channel" placeholder="phone / wecom / visit" />
        </ElFormItem>
      </ElForm>
      <template #footer>
        <ElButton @click="createVisible = false">取消</ElButton>
        <ElButton type="primary" :loading="saving" @click="handleCreate">保存</ElButton>
      </template>
    </ElDialog>
  </Page>
</template>

<style scoped>
:deep(.crm-overdue-row) {
  --el-table-tr-bg-color: #fef2f2;
}
:deep(.crm-overdue-row td.el-table__cell) {
  color: #b91c1c;
}
</style>
