<script lang="ts" setup>
import type { CrmActivity, CrmActivityCreateInput } from '#/api/core/crm';

import { onMounted, reactive, ref } from 'vue';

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
  ElMessageBox,
  ElOption,
  ElSelect,
  ElTable,
  ElTableColumn,
  ElTag,
} from 'element-plus';

import {
  createCrmActivityApi,
  checkinCrmActivityApi,
  doneCrmActivityApi,
  getCrmActivityListApi,
} from '#/api/core/crm';

import CrmRelatedSelect from '../components/crm-related-select.vue';

defineOptions({ name: 'CrmVisit' });

const RELATED_LABELS: Record<string, string> = {
  client: '客户',
  lead: '线索',
  opportunity: '商机',
};

const STATUS_LABELS: Record<string, string> = {
  open: '计划中',
  done: '已完成',
  cancelled: '已取消',
};

const list = ref<CrmActivity[]>([]);
const loading = ref(false);
const total = ref(0);
const currentPage = ref(1);
const pageSize = ref(20);
const statusFilter = ref<string>('open');

const createVisible = ref(false);
const doneVisible = ref(false);
const saving = ref(false);
const currentRow = ref<CrmActivity | null>(null);
const doneNote = ref('');

const form = reactive<CrmActivityCreateInput>({
  activity_type: 'visit',
  related_type: 'client',
  related_id: '',
  title: '',
  content: '',
  status: 'open',
  due_at: '',
  channel: 'visit',
});

async function fetchList() {
  try {
    loading.value = true;
    const res = await getCrmActivityListApi({
      page: currentPage.value,
      pageSize: pageSize.value,
      activity_type: 'visit',
      status: statusFilter.value || undefined,
    });
    list.value = res.items || [];
    total.value = res.total || 0;
  } catch {
    ElMessage.error('加载拜访计划失败');
  } finally {
    loading.value = false;
  }
}

function openCreate() {
  Object.assign(form, {
    activity_type: 'visit',
    related_type: 'client',
    related_id: '',
    title: '',
    content: '',
    status: 'open',
    due_at: '',
    channel: 'visit',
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
    await createCrmActivityApi({
      ...form,
      activity_type: 'visit',
      channel: 'visit',
      status: 'open',
      title: form.title.trim(),
      related_id: form.related_id,
      due_at: form.due_at || undefined,
    });
    ElMessage.success('拜访计划已创建');
    createVisible.value = false;
    await fetchList();
  } catch {
    ElMessage.error('创建失败');
  } finally {
    saving.value = false;
  }
}

function openDone(row: CrmActivity) {
  currentRow.value = row;
  doneNote.value = '';
  doneVisible.value = true;
}

async function handleDone() {
  if (!currentRow.value) return;
  try {
    saving.value = true;
    await doneCrmActivityApi(currentRow.value.id, doneNote.value.trim() || undefined);
    ElMessage.success('拜访纪要已保存');
    doneVisible.value = false;
    await fetchList();
  } catch {
    ElMessage.error('操作失败');
  } finally {
    saving.value = false;
  }
}

function readGeo(): Promise<{ lat?: number; lng?: number; address?: string }> {
  return new Promise((resolve) => {
    if (!navigator.geolocation) {
      resolve({});
      return;
    }
    navigator.geolocation.getCurrentPosition(
      (pos) => {
        resolve({
          lat: Number(pos.coords.latitude.toFixed(6)),
          lng: Number(pos.coords.longitude.toFixed(6)),
        });
      },
      () => resolve({}),
      { enableHighAccuracy: true, timeout: 8000 },
    );
  });
}

async function handleCheckin(row: CrmActivity) {
  try {
    saving.value = true;
    const geo = await readGeo();
    let address = geo.lat != null ? undefined : undefined;
    if (geo.lat == null) {
      const { value } = await ElMessageBox.prompt('无法获取定位，请填写签到地址', '拜访签到', {
        confirmButtonText: '签到',
        cancelButtonText: '取消',
        inputPlaceholder: '如：客户公司门口',
      });
      address = value?.trim() || '手填签到';
    }
    await checkinCrmActivityApi(row.id, {
      lat: geo.lat,
      lng: geo.lng,
      address,
    });
    ElMessage.success('签到成功');
    await fetchList();
  } catch (e: any) {
    if (e === 'cancel' || e?.action === 'cancel') return;
    ElMessage.error(e?.message || '签到失败');
  } finally {
    saving.value = false;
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

function formatTime(val?: string | null) {
  if (!val) return '-';
  return val.replace('T', ' ').slice(0, 16);
}

onMounted(fetchList);
</script>

<template>
  <Page auto-content-height>
    <ElCard shadow="never" style="border: none">
      <div class="mb-4 flex flex-wrap items-center gap-3">
        <ElSelect
          v-model="statusFilter"
          clearable
          placeholder="状态"
          style="width: 120px"
          @change="handleSearch"
        >
          <ElOption
            v-for="(label, value) in STATUS_LABELS"
            :key="value"
            :label="label"
            :value="value"
          />
        </ElSelect>
        <ElButton type="primary" :icon="Search" @click="handleSearch">查询</ElButton>
        <ElButton :icon="Plus" type="primary" @click="openCreate">新建拜访</ElButton>
      </div>

      <ElTable v-loading="loading" :data="list" stripe style="width: 100%">
        <ElTableColumn type="index" label="序号" width="60" />
        <ElTableColumn prop="title" label="拜访主题" min-width="160" />
        <ElTableColumn label="关联" min-width="140">
          <template #default="{ row }">
            {{ RELATED_LABELS[row.related_type] || row.related_type }} /
            {{ row.related_id?.slice(0, 8) }}
          </template>
        </ElTableColumn>
        <ElTableColumn label="状态" width="100" align="center">
          <template #default="{ row }">
            <ElTag :type="row.status === 'done' ? 'success' : 'warning'">
              {{ STATUS_LABELS[row.status] || row.status }}
            </ElTag>
          </template>
        </ElTableColumn>
        <ElTableColumn label="计划时间" min-width="140">
          <template #default="{ row }">
            {{ formatTime(row.due_at) }}
          </template>
        </ElTableColumn>
        <ElTableColumn label="签到" min-width="140">
          <template #default="{ row }">
            {{ formatTime(row.checkin_at) }}
          </template>
        </ElTableColumn>
        <ElTableColumn prop="owner_name" label="负责人" min-width="100" />
        <ElTableColumn prop="content" label="纪要" min-width="180" show-overflow-tooltip />
        <ElTableColumn label="操作" fixed="right" width="160" align="center">
          <template #default="{ row }">
            <template v-if="row.status === 'open'">
              <ElButton
                v-if="!row.checkin_at"
                link
                type="primary"
                @click="handleCheckin(row)"
              >
                签到
              </ElButton>
              <ElButton link type="success" @click="openDone(row)">写纪要</ElButton>
            </template>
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

    <ElDialog v-model="createVisible" title="新建拜访计划" width="520px" destroy-on-close>
      <ElForm label-width="90px">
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
        <ElFormItem label="主题" required>
          <ElInput v-model="form.title" placeholder="如：上门演示 / 需求沟通" />
        </ElFormItem>
        <ElFormItem label="计划说明">
          <ElInput v-model="form.content" type="textarea" :rows="2" />
        </ElFormItem>
        <ElFormItem label="计划时间">
          <ElInput v-model="form.due_at" placeholder="YYYY-MM-DDTHH:mm:ss" />
        </ElFormItem>
      </ElForm>
      <template #footer>
        <ElButton @click="createVisible = false">取消</ElButton>
        <ElButton type="primary" :loading="saving" @click="handleCreate">保存</ElButton>
      </template>
    </ElDialog>

    <ElDialog v-model="doneVisible" title="填写拜访纪要" width="480px" destroy-on-close>
      <ElForm label-width="80px">
        <ElFormItem label="主题">
          {{ currentRow?.title }}
        </ElFormItem>
        <ElFormItem label="纪要">
          <ElInput
            v-model="doneNote"
            type="textarea"
            :rows="4"
            placeholder="沟通要点、客户反馈、下一步"
          />
        </ElFormItem>
      </ElForm>
      <template #footer>
        <ElButton @click="doneVisible = false">取消</ElButton>
        <ElButton type="primary" :loading="saving" @click="handleDone">完成拜访</ElButton>
      </template>
    </ElDialog>
  </Page>
</template>
