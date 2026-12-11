<script lang="ts" setup>
import type { CrmCollectionBoardItem } from '#/api/core/crm';

import { onMounted, reactive, ref } from 'vue';
import { useRouter } from 'vue-router';

import { Page } from '@vben/common-ui';
import { Search } from '@vben/icons';

import {
  ElButton,
  ElCard,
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
  createCrmCollectionTaskApi,
  getCrmCollectionBoardApi,
  scanCrmCollectionApi,
} from '#/api/core/crm';

defineOptions({ name: 'CrmCollection' });

const BUCKET_LABELS: Record<string, string> = {
  within_30: '0-30天',
  within_60: '31-60天',
  within_90: '61-90天',
  over_90: '90天以上',
  opening: '期初欠款',
};

const router = useRouter();
const loading = ref(false);
const scanning = ref(false);
const list = ref<CrmCollectionBoardItem[]>([]);
const total = ref(0);
const currentPage = ref(1);
const pageSize = ref(20);

const filters = reactive({
  keyword: '',
  aging_bucket: undefined as string | undefined,
  min_arrears: 0.01,
  only_open_task: false,
});

const scanVisible = ref(false);
const scanForm = reactive({
  dry_run: true,
  min_aging_days: 30,
  min_arrears: 0.01,
});
const scanResult = ref<any>(null);

function money(v?: number | string | null) {
  if (v == null || v === '') return '-';
  const n = Number(v);
  if (!Number.isFinite(n)) return String(v);
  return n.toLocaleString('zh-CN', { minimumFractionDigits: 2, maximumFractionDigits: 2 });
}

function formatTime(val?: string | null) {
  if (!val) return '-';
  return val.replace('T', ' ').slice(0, 16);
}

async function fetchList() {
  try {
    loading.value = true;
    const res = await getCrmCollectionBoardApi({
      page: currentPage.value,
      pageSize: pageSize.value,
      keyword: filters.keyword.trim() || undefined,
      aging_bucket: filters.aging_bucket,
      min_arrears: filters.min_arrears,
      only_open_task: filters.only_open_task || undefined,
    });
    list.value = res?.items || [];
    total.value = res?.total || 0;
  } catch {
    list.value = [];
    ElMessage.error('加载催收工作台失败');
  } finally {
    loading.value = false;
  }
}

function handleSearch() {
  currentPage.value = 1;
  fetchList();
}

function go360(row: CrmCollectionBoardItem) {
  router.push({ path: '/crm/customer-360', query: { client_id: row.client_id } });
}

function goReceivable(row: CrmCollectionBoardItem) {
  router.push({
    path: '/erp/finance/client-receivable',
    query: { client_id: row.client_id },
  });
}

async function createTask(row: CrmCollectionBoardItem) {
  try {
    await createCrmCollectionTaskApi({ client_id: row.client_id, due_days: 3 });
    ElMessage.success('催收任务已创建/刷新');
    await fetchList();
  } catch (e: any) {
    ElMessage.error(e?.message || '创建失败');
  }
}

function openScan() {
  scanForm.dry_run = true;
  scanResult.value = null;
  scanVisible.value = true;
}

async function handleScan() {
  try {
    scanning.value = true;
    if (!scanForm.dry_run) {
      await ElMessageBox.confirm(
        '将按账龄规则正式创建催收任务，确认继续？',
        '正式扫描',
        { type: 'warning' },
      );
    }
    scanResult.value = await scanCrmCollectionApi({
      dry_run: scanForm.dry_run,
      min_aging_days: scanForm.min_aging_days,
      min_arrears: scanForm.min_arrears,
    });
    ElMessage.success(
      scanForm.dry_run
        ? `预演：将新建 ${scanResult.value?.will_create_count ?? 0}，更新 ${scanResult.value?.will_update_count ?? 0}`
        : `已执行：新建 ${scanResult.value?.created ?? 0}，更新 ${scanResult.value?.updated ?? 0}`,
    );
    if (!scanForm.dry_run) await fetchList();
  } catch (e: any) {
    if (e === 'cancel' || e?.action === 'cancel') return;
    ElMessage.error(e?.message || '扫描失败');
  } finally {
    scanning.value = false;
  }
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

onMounted(fetchList);
</script>

<template>
  <Page auto-content-height>
    <ElCard shadow="never" style="border: none">
      <div class="mb-4 flex flex-wrap items-center gap-3">
        <ElInput
          v-model="filters.keyword"
          clearable
          placeholder="客户名 / 编号 / 手机"
          style="width: 200px"
          :prefix-icon="Search"
          @keyup.enter="handleSearch"
        />
        <ElSelect
          v-model="filters.aging_bucket"
          clearable
          placeholder="账龄桶"
          style="width: 140px"
          @change="handleSearch"
        >
          <ElOption
            v-for="(label, value) in BUCKET_LABELS"
            :key="value"
            :label="label"
            :value="value"
          />
        </ElSelect>
        <ElInputNumber
          v-model="filters.min_arrears"
          :min="0"
          :precision="2"
          :step="100"
          controls-position="right"
          style="width: 140px"
        />
        <span class="text-sm text-gray-500">最低欠款</span>
        <div class="flex items-center gap-2">
          <span class="text-sm text-gray-600">仅有催收任务</span>
          <ElSwitch v-model="filters.only_open_task" @change="handleSearch" />
        </div>
        <ElButton type="primary" @click="handleSearch">查询</ElButton>
        <ElButton type="warning" @click="openScan">账龄扫描</ElButton>
      </div>

      <ElTable v-loading="loading" :data="list" stripe style="width: 100%">
        <ElTableColumn type="index" label="#" width="50" />
        <ElTableColumn prop="client_name" label="客户" min-width="140" />
        <ElTableColumn prop="owner_name" label="负责人" width="100" />
        <ElTableColumn label="欠款" width="110" align="right">
          <template #default="{ row }">
            <span class="font-medium text-red-500">¥{{ money(row.arrears_amount) }}</span>
          </template>
        </ElTableColumn>
        <ElTableColumn label="账龄" width="110">
          <template #default="{ row }">
            {{ row.aging_bucket_label || BUCKET_LABELS[row.aging_bucket] || row.aging_bucket || '-' }}
            <span v-if="row.aging_days" class="text-xs text-gray-400">
              ({{ row.aging_days }}天)
            </span>
          </template>
        </ElTableColumn>
        <ElTableColumn label="信用" width="100" align="center">
          <template #default="{ row }">
            <ElTag v-if="row.over_credit" type="danger" size="small">超信用</ElTag>
            <span v-else class="text-gray-400">正常</span>
          </template>
        </ElTableColumn>
        <ElTableColumn label="催收任务" width="90" align="center">
          <template #default="{ row }">
            {{ row.open_collection_tasks ?? 0 }}
          </template>
        </ElTableColumn>
        <ElTableColumn label="最近跟进" width="140">
          <template #default="{ row }">{{ formatTime(row.last_follow_at) }}</template>
        </ElTableColumn>
        <ElTableColumn label="承诺回款" width="140">
          <template #default="{ row }">{{ formatTime(row.next_promise_at) }}</template>
        </ElTableColumn>
        <ElTableColumn label="操作" fixed="right" width="220" align="center">
          <template #default="{ row }">
            <ElButton link type="primary" @click="go360(row)">360</ElButton>
            <ElButton link type="warning" @click="createTask(row)">建催收</ElButton>
            <ElButton link @click="goReceivable(row)">应收</ElButton>
          </template>
        </ElTableColumn>
      </ElTable>

      <div class="mt-4 flex justify-end">
        <el-pagination
          :current-page="currentPage"
          :page-size="pageSize"
          :page-sizes="[10, 20, 50]"
          :total="total"
          background
          layout="total, sizes, prev, pager, next"
          @current-change="handlePageChange"
          @size-change="handleSizeChange"
        />
      </div>
    </ElCard>

    <ElDialog v-model="scanVisible" title="账龄扫描 → 催收任务" width="560px" destroy-on-close>
      <ElForm label-width="110px">
        <ElFormItem label="最低账龄(天)">
          <ElInputNumber v-model="scanForm.min_aging_days" :min="1" :max="365" />
        </ElFormItem>
        <ElFormItem label="最低欠款">
          <ElInputNumber v-model="scanForm.min_arrears" :min="0" :precision="2" />
        </ElFormItem>
        <ElFormItem label="仅预演">
          <ElSwitch v-model="scanForm.dry_run" />
          <span class="ml-2 text-sm text-gray-500">关闭后将正式写入任务</span>
        </ElFormItem>
      </ElForm>
      <div v-if="scanResult" class="mt-2 rounded bg-gray-50 p-3 text-sm">
        <div>
          新建 {{ scanResult.created ?? scanResult.will_create_count ?? 0 }} /
          更新 {{ scanResult.updated ?? scanResult.will_update_count ?? 0 }}
          <ElTag v-if="scanResult.dry_run" size="small" class="ml-2">预演</ElTag>
        </div>
      </div>
      <template #footer>
        <ElButton @click="scanVisible = false">关闭</ElButton>
        <ElButton type="primary" :loading="scanning" @click="handleScan">
          {{ scanForm.dry_run ? '预演扫描' : '正式执行' }}
        </ElButton>
      </template>
    </ElDialog>
  </Page>
</template>
