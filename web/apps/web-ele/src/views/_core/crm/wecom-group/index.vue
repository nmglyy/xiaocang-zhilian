<script lang="ts" setup>
import type { CrmWecomGroupChat } from '#/api/core/crm';

import { onMounted, ref } from 'vue';

import { Page } from '@vben/common-ui';

import {
  ElButton,
  ElCard,
  ElDialog,
  ElForm,
  ElFormItem,
  ElInput,
  ElInputNumber,
  ElMessage,
  ElSwitch,
  ElTable,
  ElTableColumn,
  ElTag,
} from 'element-plus';

import {
  getCrmWecomGroupChatListApi,
  syncCrmWecomGroupChatsApi,
  syncOneCrmWecomGroupChatApi,
  updateCrmWecomGroupChatApi,
} from '#/api/core/crm';

defineOptions({ name: 'CrmWecomGroupChat' });

const list = ref<CrmWecomGroupChat[]>([]);
const loading = ref(false);
const syncing = ref(false);
const keyword = ref('');
const dialogVisible = ref(false);
const saving = ref(false);
const editing = ref<CrmWecomGroupChat | null>(null);
const tagsText = ref('');
const remark = ref('');
const isActive = ref(true);
const sopEnabled = ref(false);
const sopFollowHours = ref(24);
const sopTaskTitle = ref('');

const STATUS_LABEL: Record<number, string> = {
  0: '正常',
  1: '离职待继承',
  2: '继承中',
  3: '继承完成',
};

async function fetchList() {
  try {
    loading.value = true;
    list.value =
      (await getCrmWecomGroupChatListApi({
        active_only: false,
        keyword: keyword.value.trim() || undefined,
      })) || [];
  } catch {
    list.value = [];
    ElMessage.error('加载客户群失败');
  } finally {
    loading.value = false;
  }
}

async function handleSyncAll() {
  try {
    syncing.value = true;
    const res = await syncCrmWecomGroupChatsApi({ max_pages: 20 });
    ElMessage.success(
      `同步完成：列表 ${res?.listed ?? 0}，入库 ${res?.upserted ?? 0}` +
        (res?.error_count ? `，失败 ${res.error_count}` : ''),
    );
    await fetchList();
  } catch (e: any) {
    ElMessage.error(e?.message || '同步失败（请检查客户群权限与 CorpSecret）');
  } finally {
    syncing.value = false;
  }
}

async function handleSyncOne(row: CrmWecomGroupChat) {
  try {
    await syncOneCrmWecomGroupChatApi(row.id);
    ElMessage.success('已刷新');
    await fetchList();
  } catch (e: any) {
    ElMessage.error(e?.message || '刷新失败');
  }
}

function openEdit(row: CrmWecomGroupChat) {
  editing.value = row;
  tagsText.value = (row.tags || []).join(', ');
  remark.value = row.remark || '';
  isActive.value = row.is_active !== false;
  sopEnabled.value = !!row.sop_enabled;
  sopFollowHours.value = row.sop_follow_hours || 24;
  sopTaskTitle.value = row.sop_task_title || '';
  dialogVisible.value = true;
}

async function handleSave() {
  if (!editing.value) return;
  const tags = tagsText.value
    .split(/[,，]/)
    .map((x) => x.trim())
    .filter(Boolean);
  try {
    saving.value = true;
    await updateCrmWecomGroupChatApi(editing.value.id, {
      tags,
      remark: remark.value.trim() || undefined,
      is_active: isActive.value,
      sop_enabled: sopEnabled.value,
      sop_follow_hours: sopFollowHours.value,
      sop_task_title: sopTaskTitle.value.trim() || undefined,
    });
    ElMessage.success('已保存');
    dialogVisible.value = false;
    await fetchList();
  } catch (e: any) {
    ElMessage.error(e?.message || '保存失败');
  } finally {
    saving.value = false;
  }
}

function formatTime(val?: string | null) {
  if (!val) return '-';
  return String(val).replace('T', ' ').slice(0, 16);
}

onMounted(fetchList);
</script>

<template>
  <Page
    title="客户群"
    description="同步企微客户群；本地标签；入群 SOP（外部成员入群后建跟进待办）"
  >
    <ElCard shadow="never">
      <div class="mb-4 flex flex-wrap gap-2">
        <ElInput
          v-model="keyword"
          clearable
          placeholder="搜索群名 / chat_id / 群主"
          style="width: 240px"
          @keyup.enter="fetchList"
        />
        <ElButton type="primary" @click="fetchList">查询</ElButton>
        <ElButton type="success" :loading="syncing" @click="handleSyncAll">从企微同步</ElButton>
      </div>

      <ElTable v-loading="loading" :data="list" stripe border>
        <ElTableColumn prop="name" label="群名" min-width="140" show-overflow-tooltip />
        <ElTableColumn prop="owner_userid" label="群主" width="120" show-overflow-tooltip />
        <ElTableColumn label="成员" width="100" align="center">
          <template #default="{ row }">
            {{ row.member_count ?? 0 }}
            <span class="text-xs text-gray-400">
              / 外{{ row.external_member_count ?? 0 }}
            </span>
          </template>
        </ElTableColumn>
        <ElTableColumn label="状态" width="110" align="center">
          <template #default="{ row }">
            {{ STATUS_LABEL[row.status ?? 0] || row.status }}
          </template>
        </ElTableColumn>
        <ElTableColumn label="本地标签" min-width="140">
          <template #default="{ row }">
            <ElTag
              v-for="t in row.tags || []"
              :key="t"
              size="small"
              class="mr-1"
              type="info"
            >
              {{ t }}
            </ElTag>
            <span v-if="!(row.tags || []).length">-</span>
          </template>
        </ElTableColumn>
        <ElTableColumn label="最近同步" width="140">
          <template #default="{ row }">{{ formatTime(row.last_synced_at) }}</template>
        </ElTableColumn>
        <ElTableColumn label="操作" width="160" fixed="right">
          <template #default="{ row }">
            <ElButton link type="primary" size="small" @click="handleSyncOne(row)">
              刷新
            </ElButton>
            <ElButton link type="primary" size="small" @click="openEdit(row)">编辑</ElButton>
          </template>
        </ElTableColumn>
      </ElTable>
    </ElCard>

    <ElDialog v-model="dialogVisible" title="编辑客户群" width="520px" destroy-on-close>
      <ElForm label-width="110px">
        <ElFormItem label="本地标签">
          <ElInput v-model="tagsText" placeholder="逗号分隔" />
        </ElFormItem>
        <ElFormItem label="备注">
          <ElInput v-model="remark" type="textarea" :rows="2" />
        </ElFormItem>
        <ElFormItem label="启用">
          <ElSwitch v-model="isActive" />
        </ElFormItem>
        <ElFormItem label="入群SOP">
          <ElSwitch v-model="sopEnabled" />
        </ElFormItem>
        <template v-if="sopEnabled">
          <ElFormItem label="跟进时限(小时)">
            <ElInputNumber v-model="sopFollowHours" :min="1" :max="720" class="!w-full" />
          </ElFormItem>
          <ElFormItem label="待办标题">
            <ElInput v-model="sopTaskTitle" placeholder="空则「客户群新成员首跟」" />
          </ElFormItem>
        </template>
      </ElForm>
      <template #footer>
        <ElButton @click="dialogVisible = false">取消</ElButton>
        <ElButton type="primary" :loading="saving" @click="handleSave">保存</ElButton>
      </template>
    </ElDialog>
  </Page>
</template>
