<script lang="ts" setup>
import { onMounted, reactive, ref } from 'vue';

import {
  ElButton,
  ElDialog,
  ElMessage,
  ElOption,
  ElSelect,
  ElTable,
  ElTableColumn,
  ElTag,
} from 'element-plus';

import { requestClient } from '#/api/request';

interface EventLogRow {
  id: string;
  event_type: string;
  payload: null | Record<string, any>;
  status: string;
  handlers_result: null | { error?: string; handler: string; ok: boolean }[];
  error: null | string;
  replay_count: number;
  sys_create_datetime: null | string;
}

const STATUS_TAG: Record<string, string> = {
  done: 'success',
  failed: 'danger',
  pending: 'info',
};

const rows = ref<EventLogRow[]>([]);
const loading = ref(false);
const filters = reactive({ event_type: '', status: '' });
const detailVisible = ref(false);
const detailRow = ref<null | EventLogRow>(null);

const EVENT_TYPES = [
  { value: 'work_order.completed', label: '工单完工' },
  { value: 'sales_out.approved', label: '出库审核' },
  { value: 'shipment.created', label: '发货通知' },
];

async function load() {
  loading.value = true;
  try {
    const params: Record<string, string> = {};
    if (filters.event_type) params.event_type = filters.event_type;
    if (filters.status) params.status = filters.status;
    const res = await requestClient.get('/api/core/event-logs', { params });
    rows.value = res.items || res || [];
  } catch (error) {
    console.error(error);
  } finally {
    loading.value = false;
  }
}

async function replay(row: EventLogRow) {
  try {
    await requestClient.post('/api/core/event-logs/replay', {
      event_log_id: row.id,
    });
    ElMessage.success('重放完成');
    await load();
  } catch (error) {
    console.error(error);
  }
}

function openDetail(row: EventLogRow) {
  detailRow.value = row;
  detailVisible.value = true;
}

function fmtHandlers(row: EventLogRow) {
  if (!row.handlers_result?.length) return '-';
  return row.handlers_result
    .map((h) => `${h.ok ? 'OK' : 'FAIL'}:${h.handler}${h.error ? ` (${h.error})` : ''}`)
    .join('；');
}

onMounted(load);
</script>

<template>
  <Page title="事件日志" description="业务事件总线留痕：failed 事件可一键重放补发。">
    <div class="mb-3 flex items-center gap-2">
      <ElSelect
        v-model="filters.event_type"
        placeholder="事件类型"
        clearable
        class="w-48"
        size="small"
      >
        <ElOption
          v-for="t in EVENT_TYPES"
          :key="t.value"
          :label="t.label"
          :value="t.value"
        />
      </ElSelect>
      <ElSelect v-model="filters.status" placeholder="状态" clearable class="w-32" size="small">
        <ElOption label="成功" value="done" />
        <ElOption label="失败" value="failed" />
        <ElOption label="待分发" value="pending" />
      </ElSelect>
      <ElButton size="small" type="primary" @click="load">查询</ElButton>
    </div>

    <ElTable :data="rows" border size="small" v-loading="loading">
      <ElTableColumn prop="sys_create_datetime" label="时间" width="170" />
      <ElTableColumn prop="event_type" label="事件类型" width="180" />
      <ElTableColumn label="状态" width="90">
        <template #default="{ row }">
          <ElTag :type="STATUS_TAG[row.status] || 'info'" size="small">
            {{ row.status }}
          </ElTag>
        </template>
      </ElTableColumn>
      <ElTableColumn label="处理结果" min-width="240">
        <template #default="{ row }">
          <span class="text-xs">{{ fmtHandlers(row) }}</span>
        </template>
      </ElTableColumn>
      <ElTableColumn prop="replay_count" label="重放" width="70" align="center" />
      <ElTableColumn label="操作" width="150" fixed="right">
        <template #default="{ row }">
          <ElButton link type="primary" size="small" @click="openDetail(row)">详情</ElButton>
          <ElButton
            v-if="row.status === 'failed'"
            link
            type="warning"
            size="small"
            @click="replay(row)"
          >
            重放
          </ElButton>
        </template>
      </ElTableColumn>
    </ElTable>

    <ElDialog v-model="detailVisible" title="事件详情" width="640px" destroy-on-close>
      <template v-if="detailRow">
        <div class="mb-2 text-sm">
          <b>{{ detailRow.event_type }}</b>
          <ElTag class="ml-2" :type="STATUS_TAG[detailRow.status] || 'info'" size="small">
            {{ detailRow.status }}
          </ElTag>
          <span class="ml-2 text-xs text-gray-500">
            {{ detailRow.sys_create_datetime }} · 重放 {{ detailRow.replay_count }} 次
          </span>
        </div>
        <div v-if="detailRow.error" class="mb-2 text-xs text-red-500">
          错误：{{ detailRow.error }}
        </div>
        <pre class="max-h-80 overflow-auto rounded bg-gray-50 p-2 text-xs">{{
          JSON.stringify(detailRow.payload, null, 2)
        }}</pre>
      </template>
    </ElDialog>
  </Page>
</template>
