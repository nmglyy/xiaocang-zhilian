<script lang="ts" setup>
import type { CrmAccount, CrmWecomTransferLog } from '#/api/core/crm';

import { onMounted, reactive, ref, watch } from 'vue';

import { Page } from '@vben/common-ui';

import {
  ElButton,
  ElCard,
  ElForm,
  ElFormItem,
  ElInput,
  ElMessage,
  ElOption,
  ElSelect,
  ElSwitch,
  ElTabPane,
  ElTable,
  ElTableColumn,
  ElTabs,
  ElTag,
} from 'element-plus';

import {
  getCrmAccountListApi,
  getCrmWecomResignedQueueApi,
  getCrmWecomTransferLogsApi,
  transferCrmWecomCustomersApi,
} from '#/api/core/crm';

import CrmUserSelect from '../components/crm-user-select.vue';

defineOptions({ name: 'CrmWecomTransfer' });

type QueueItem = {
  id: string;
  client_name?: string | null;
  owner_name?: string | null;
  owner_wecom_userid?: string | null;
  owner_inactive?: boolean;
  wecom_external_userid?: string | null;
  wecom_follow_userids?: string[];
};

const activeTab = ref<'on_job' | 'resigned'>('on_job');
const accounts = ref<CrmAccount[]>([]);
const queue = ref<QueueItem[]>([]);
const inactiveOwners = ref<
  Array<{ id: string; name: string; wecom_userid?: string | null }>
>([]);
const logs = ref<CrmWecomTransferLog[]>([]);
const selected = ref<Array<CrmAccount | QueueItem>>([]);
const loading = ref(false);
const submitting = ref(false);
const keyword = ref('');

const form = reactive({
  handover_userid: '',
  takeover_userid: '',
  transfer_success_msg: '您好，后续将由我的同事继续为您服务。',
  update_local_owner: true,
});

async function fetchOnJobAccounts() {
  try {
    loading.value = true;
    const res = await getCrmAccountListApi({
      page: 1,
      pageSize: 100,
      keyword: keyword.value.trim() || undefined,
    });
    const rows = res?.items || [];
    accounts.value = rows.filter((r) => !!(r.wecom_external_userid || '').trim());
  } catch {
    accounts.value = [];
    ElMessage.error('加载客户失败');
  } finally {
    loading.value = false;
  }
}

async function fetchResignedQueue() {
  try {
    loading.value = true;
    const res = await getCrmWecomResignedQueueApi({
      handover_userid: form.handover_userid || undefined,
      limit: 200,
    });
    queue.value = res?.items || [];
    inactiveOwners.value = res?.inactive_owners || [];
  } catch (e: any) {
    queue.value = [];
    ElMessage.error(e?.message || '加载待分配队列失败');
  } finally {
    loading.value = false;
  }
}

async function fetchLogs() {
  try {
    logs.value =
      (await getCrmWecomTransferLogsApi(30, activeTab.value)) || [];
  } catch {
    logs.value = [];
  }
}

async function refreshList() {
  selected.value = [];
  if (activeTab.value === 'resigned') {
    await fetchResignedQueue();
  } else {
    await fetchOnJobAccounts();
  }
  await fetchLogs();
}

function onSelectionChange(rows: Array<CrmAccount | QueueItem>) {
  selected.value = rows || [];
}

function onInactiveOwnerPick(wecom?: string) {
  if (wecom) {
    form.handover_userid = wecom;
    void fetchResignedQueue();
  }
}

async function handleSubmit() {
  if (!form.handover_userid || !form.takeover_userid) {
    ElMessage.warning('请选择原跟进与接替员工（需已绑定企微）');
    return;
  }
  if (form.handover_userid === form.takeover_userid) {
    ElMessage.warning('原跟进与接替员工不能相同');
    return;
  }
  const ids = selected.value.map((r) => r.id).filter(Boolean);
  if (!ids.length) {
    ElMessage.warning('请勾选要继承的客户');
    return;
  }
  try {
    submitting.value = true;
    const res = await transferCrmWecomCustomersApi({
      handover_userid: form.handover_userid,
      takeover_userid: form.takeover_userid,
      profile_ids: ids,
      transfer_kind: activeTab.value,
      transfer_success_msg:
        activeTab.value === 'on_job'
          ? form.transfer_success_msg.trim() || undefined
          : undefined,
      update_local_owner: form.update_local_owner,
    });
    ElMessage.success(
      `已提交：企微成功 ${res?.wecom_success ?? 0}，本地更新 ${res?.local_updated ?? 0}`,
    );
    await refreshList();
  } catch (e: any) {
    ElMessage.error(e?.message || '继承失败');
  } finally {
    submitting.value = false;
  }
}

function statusType(s?: string) {
  if (s === 'failed') return 'danger';
  if (s === 'partial') return 'warning';
  return 'success';
}

function statusLabel(s?: string) {
  if (s === 'failed') return '失败';
  if (s === 'partial') return '部分成功';
  return '已提交';
}

function kindLabel(k?: string) {
  return k === 'resigned' ? '离职' : '在职';
}

function formatTime(val?: string | null) {
  if (!val) return '-';
  return String(val).replace('T', ' ').slice(0, 16);
}

watch(activeTab, () => {
  void refreshList();
});

onMounted(() => {
  void refreshList();
});
</script>

<template>
  <Page
    title="客户继承"
    description="在职 / 离职继承：转移企微外部联系人，并更新本地跟进人与负责人"
  >
    <ElCard shadow="never" class="mb-4">
      <ElTabs v-model="activeTab">
        <ElTabPane label="在职继承" name="on_job" />
        <ElTabPane label="离职继承" name="resigned" />
      </ElTabs>

      <ElForm label-width="120px" class="max-w-3xl">
        <ElFormItem v-if="activeTab === 'resigned'" label="离职员工快捷">
          <ElSelect
            clearable
            filterable
            placeholder="从停用/锁定且已绑企微的用户中选"
            style="width: 100%"
            @change="onInactiveOwnerPick"
          >
            <ElOption
              v-for="u in inactiveOwners"
              :key="u.id"
              :label="`${u.name}（${u.wecom_userid}）`"
              :value="u.wecom_userid || ''"
            />
          </ElSelect>
        </ElFormItem>
        <ElFormItem label="原跟进员工" required>
          <CrmUserSelect
            v-model="form.handover_userid"
            value-field="wecom_userid"
            only-wecom-bound
            placeholder="选择原跟进（企微 userid）"
          />
        </ElFormItem>
        <ElFormItem label="接替员工" required>
          <CrmUserSelect
            v-model="form.takeover_userid"
            value-field="wecom_userid"
            only-wecom-bound
            placeholder="选择接替（企微 userid）"
          />
        </ElFormItem>
        <ElFormItem v-if="activeTab === 'on_job'" label="成功提示语">
          <ElInput
            v-model="form.transfer_success_msg"
            type="textarea"
            :rows="2"
            maxlength="200"
            show-word-limit
          />
        </ElFormItem>
        <ElFormItem label="更新本地负责人">
          <ElSwitch v-model="form.update_local_owner" />
          <span class="ml-2 text-xs text-gray-400">接替员工需已绑定系统用户</span>
        </ElFormItem>
        <ElFormItem :label="activeTab === 'resigned' ? '待分配客户' : '筛选客户'">
          <div class="flex flex-wrap gap-2">
            <ElInput
              v-if="activeTab === 'on_job'"
              v-model="keyword"
              clearable
              placeholder="客户名/手机号"
              style="width: 220px"
              @keyup.enter="fetchOnJobAccounts"
            />
            <ElButton @click="refreshList">
              {{ activeTab === 'resigned' ? '刷新待分配队列' : '查询已绑企微客户' }}
            </ElButton>
            <ElButton
              type="primary"
              :loading="submitting"
              :disabled="!selected.length"
              @click="handleSubmit"
            >
              提交{{ activeTab === 'resigned' ? '离职' : '在职' }}继承（已选
              {{ selected.length }}）
            </ElButton>
          </div>
        </ElFormItem>
      </ElForm>

      <ElTable
        v-if="activeTab === 'on_job'"
        v-loading="loading"
        :data="accounts"
        stripe
        border
        row-key="id"
        max-height="420"
        @selection-change="onSelectionChange"
      >
        <ElTableColumn type="selection" width="48" />
        <ElTableColumn prop="client_name" label="客户" min-width="140" />
        <ElTableColumn prop="owner_name" label="负责人" width="110" />
        <ElTableColumn
          prop="wecom_external_userid"
          label="外部联系人"
          min-width="160"
          show-overflow-tooltip
        />
        <ElTableColumn label="跟进员工" min-width="140" show-overflow-tooltip>
          <template #default="{ row }">
            {{ (row.wecom_follow_userids || []).join(', ') || '-' }}
          </template>
        </ElTableColumn>
      </ElTable>

      <ElTable
        v-else
        v-loading="loading"
        :data="queue"
        stripe
        border
        row-key="id"
        max-height="420"
        @selection-change="onSelectionChange"
      >
        <ElTableColumn type="selection" width="48" />
        <ElTableColumn prop="client_name" label="客户" min-width="140" />
        <ElTableColumn label="原负责人" width="140" show-overflow-tooltip>
          <template #default="{ row }">
            {{ row.owner_name || '-' }}
            <ElTag v-if="row.owner_inactive" size="small" type="danger" class="ml-1">
              已停用
            </ElTag>
          </template>
        </ElTableColumn>
        <ElTableColumn
          prop="owner_wecom_userid"
          label="原负责人企微"
          width="120"
          show-overflow-tooltip
        />
        <ElTableColumn
          prop="wecom_external_userid"
          label="外部联系人"
          min-width="150"
          show-overflow-tooltip
        />
        <ElTableColumn label="跟进员工" min-width="140" show-overflow-tooltip>
          <template #default="{ row }">
            {{ (row.wecom_follow_userids || []).join(', ') || '-' }}
          </template>
        </ElTableColumn>
      </ElTable>
    </ElCard>

    <ElCard shadow="never" header="最近继承记录">
      <ElTable :data="logs" size="small" stripe border>
        <ElTableColumn label="类型" width="80">
          <template #default="{ row }">{{ kindLabel(row.transfer_kind) }}</template>
        </ElTableColumn>
        <ElTableColumn prop="handover_userid" label="原跟进" min-width="120" />
        <ElTableColumn prop="takeover_userid" label="接替" min-width="120" />
        <ElTableColumn prop="profile_count" label="客户数" width="80" />
        <ElTableColumn prop="success_count" label="成功" width="70" />
        <ElTableColumn prop="fail_count" label="失败" width="70" />
        <ElTableColumn label="状态" width="100">
          <template #default="{ row }">
            <ElTag :type="statusType(row.status)" size="small">
              {{ statusLabel(row.status) }}
            </ElTag>
          </template>
        </ElTableColumn>
        <ElTableColumn label="时间" width="150">
          <template #default="{ row }">{{ formatTime(row.created_at) }}</template>
        </ElTableColumn>
      </ElTable>
    </ElCard>
  </Page>
</template>
