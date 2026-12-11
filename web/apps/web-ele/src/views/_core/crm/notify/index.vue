<script lang="ts" setup>
import type { CrmNotifyLogRow, CrmNotifyPolicy } from '#/api/core/crm';

import { onMounted, reactive, ref } from 'vue';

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
  ElOption,
  ElSelect,
  ElSwitch,
  ElTable,
  ElTableColumn,
  ElTag,
} from 'element-plus';

import {
  ensureCrmNotifyDefaultsApi,
  getCrmNotifyLogsApi,
  getCrmNotifyPolicyListApi,
  testCrmNotifyApi,
  updateCrmNotifyPolicyApi,
} from '#/api/core/crm';

defineOptions({ name: 'CrmNotify' });

/** 与后端 crm_notify_service.ALLOWED_CHANNELS 对齐；wecom 入库会归一成 wechat */
const CHANNEL_OPTIONS = [
  { value: 'wechat', label: '企业微信' },
  { value: 'site', label: '站内消息' },
  { value: 'sms', label: '短信' },
] as const;

const CHANNEL_LABEL: Record<string, string> = {
  wechat: '企业微信',
  wecom: '企业微信',
  site: '站内消息',
  sms: '短信',
};

function channelLabel(code: string) {
  return CHANNEL_LABEL[code] || code;
}

const policies = ref<CrmNotifyPolicy[]>([]);
const logs = ref<CrmNotifyLogRow[]>([]);
const loading = ref(false);
const logLoading = ref(false);
const dialogVisible = ref(false);
const saving = ref(false);
const editingIntent = ref('');

const form = reactive({
  name: '',
  channel_priority: ['wechat', 'site'] as string[],
  fallback_until_success: true,
  rate_limit_hours: 1,
  quiet_start: null as number | null,
  quiet_end: null as number | null,
  allow_in_quiet: ['site'] as string[],
  is_active: true,
  remark: '',
});

function normalizeChannels(raw: string[] | string | undefined | null): string[] {
  const parts = Array.isArray(raw)
    ? raw
    : String(raw || '')
        .split(/[,，\s]+/)
        .map((s) => s.trim())
        .filter(Boolean);
  const out: string[] = [];
  for (const item of parts) {
    let c = item.toLowerCase();
    if (c === 'wecom') c = 'wechat';
    if (c === 'voice' || c === 'notify_voice_call' || c === 'voice_call') continue;
    if (!CHANNEL_OPTIONS.some((o) => o.value === c)) continue;
    if (!out.includes(c)) out.push(c);
  }
  return out;
}

async function fetchPolicies() {
  try {
    loading.value = true;
    policies.value = (await getCrmNotifyPolicyListApi()) || [];
  } catch {
    policies.value = [];
    ElMessage.error('加载策略失败');
  } finally {
    loading.value = false;
  }
}

async function fetchLogs() {
  try {
    logLoading.value = true;
    logs.value = (await getCrmNotifyLogsApi({ limit: 50 })) || [];
  } catch {
    logs.value = [];
  } finally {
    logLoading.value = false;
  }
}

async function handleEnsure() {
  try {
    const res = await ensureCrmNotifyDefaultsApi();
    ElMessage.success(`已初始化 ${res?.count ?? 0} 条策略`);
    await fetchPolicies();
  } catch (e: any) {
    ElMessage.error(e?.message || '初始化失败');
  }
}

function openEdit(row: CrmNotifyPolicy) {
  editingIntent.value = row.intent;
  Object.assign(form, {
    name: row.name || '',
    channel_priority: normalizeChannels(row.channel_priority),
    fallback_until_success: row.fallback_until_success !== false,
    rate_limit_hours: row.rate_limit_hours ?? 1,
    quiet_start: row.quiet_start ?? null,
    quiet_end: row.quiet_end ?? null,
    allow_in_quiet: normalizeChannels(row.allow_in_quiet || ['site']),
    is_active: row.is_active !== false,
    remark: row.remark || '',
  });
  dialogVisible.value = true;
}

async function handleSave() {
  if (!editingIntent.value) return;
  const channels = normalizeChannels(form.channel_priority);
  if (!channels.length) {
    ElMessage.warning('请至少选择一个通道');
    return;
  }
  try {
    saving.value = true;
    await updateCrmNotifyPolicyApi(editingIntent.value, {
      name: form.name.trim() || editingIntent.value,
      channel_priority: channels,
      fallback_until_success: form.fallback_until_success,
      rate_limit_hours: form.rate_limit_hours,
      quiet_start: form.quiet_start,
      quiet_end: form.quiet_end,
      allow_in_quiet: normalizeChannels(form.allow_in_quiet) || ['site'],
      is_active: form.is_active,
      remark: form.remark.trim() || undefined,
    });
    ElMessage.success('已保存');
    dialogVisible.value = false;
    await fetchPolicies();
  } catch (e: any) {
    ElMessage.error(e?.message || '保存失败');
  } finally {
    saving.value = false;
  }
}

async function handleTest(row: CrmNotifyPolicy) {
  try {
    const labels = (row.channel_priority || []).map(channelLabel).join('→');
    await testCrmNotifyApi({
      intent: row.intent,
      title: `测试：${row.name}`,
      content: `意图 ${row.intent} 通道 ${labels}`,
      force_channels: row.channel_priority,
    });
    ElMessage.success('已发送测试通知（给当前用户）');
    await fetchLogs();
  } catch (e: any) {
    ElMessage.error(e?.message || '测试失败');
  }
}

onMounted(async () => {
  await Promise.all([fetchPolicies(), fetchLogs()]);
});
</script>

<template>
  <Page auto-content-height description="意图 → 通道优先级（站内/企微/短信），不含语音" title="通知编排">
    <ElCard shadow="never" class="mb-4">
      <div class="mb-3 flex items-center justify-between gap-2">
        <div class="text-sm text-gray-500">
          业务只发意图（逾期/分派/SLA/公海等），由策略决定通道顺序、降级、频控与免打扰。
        </div>
        <div class="flex gap-2">
          <ElButton @click="fetchLogs">刷新日志</ElButton>
          <ElButton type="primary" @click="handleEnsure">初始化默认策略</ElButton>
        </div>
      </div>
      <ElTable v-loading="loading" :data="policies" border stripe>
        <ElTableColumn prop="intent" label="意图" min-width="160" />
        <ElTableColumn prop="name" label="名称" min-width="140" />
        <ElTableColumn label="通道优先级" min-width="220">
          <template #default="{ row }">
            <ElTag
              v-for="ch in row.channel_priority || []"
              :key="ch"
              class="mr-1"
              size="small"
              type="info"
            >
              {{ channelLabel(ch) }}
            </ElTag>
          </template>
        </ElTableColumn>
        <ElTableColumn label="频控(h)" width="90" align="center">
          <template #default="{ row }">{{ row.rate_limit_hours ?? 0 }}</template>
        </ElTableColumn>
        <ElTableColumn label="免打扰" width="120" align="center">
          <template #default="{ row }">
            <span v-if="row.quiet_start != null && row.quiet_end != null">
              {{ row.quiet_start }}–{{ row.quiet_end }}
            </span>
            <span v-else>—</span>
          </template>
        </ElTableColumn>
        <ElTableColumn label="启用" width="80" align="center">
          <template #default="{ row }">
            <ElTag :type="row.is_active ? 'success' : 'info'" size="small">
              {{ row.is_active ? '是' : '否' }}
            </ElTag>
          </template>
        </ElTableColumn>
        <ElTableColumn label="操作" width="180" fixed="right">
          <template #default="{ row }">
            <ElButton link type="primary" @click="openEdit(row)">编辑</ElButton>
            <ElButton link type="warning" @click="handleTest(row)">测试</ElButton>
          </template>
        </ElTableColumn>
      </ElTable>
    </ElCard>

    <ElCard shadow="never" header="最近发送日志">
      <ElTable v-loading="logLoading" :data="logs" border stripe>
        <ElTableColumn prop="created_at" label="时间" min-width="160" />
        <ElTableColumn prop="intent" label="意图" min-width="140" />
        <ElTableColumn prop="title" label="标题" min-width="180" show-overflow-tooltip />
        <ElTableColumn label="通道" min-width="180">
          <template #default="{ row }">
            {{
              (row.channels_tried || []).map(channelLabel).join(' → ') || '—'
            }}
          </template>
        </ElTableColumn>
        <ElTableColumn label="结果" width="100" align="center">
          <template #default="{ row }">
            <ElTag :type="row.success ? 'success' : 'danger'" size="small">
              {{ row.success ? '成功' : row.skipped_reason || '失败' }}
            </ElTag>
          </template>
        </ElTableColumn>
        <ElTableColumn prop="recipient_id" label="接收人" min-width="120" show-overflow-tooltip />
      </ElTable>
    </ElCard>

    <ElDialog v-model="dialogVisible" :title="`编辑策略 · ${editingIntent}`" width="560px">
      <ElForm label-width="120px">
        <ElFormItem label="名称">
          <ElInput v-model="form.name" />
        </ElFormItem>
        <ElFormItem label="通道优先级">
          <ElSelect
            v-model="form.channel_priority"
            multiple
            filterable
            collapse-tags
            collapse-tags-tooltip
            placeholder="按选择顺序作为优先级"
            style="width: 100%"
          >
            <ElOption
              v-for="opt in CHANNEL_OPTIONS"
              :key="opt.value"
              :label="opt.label"
              :value="opt.value"
            />
          </ElSelect>
          <div class="mt-1 text-xs text-gray-400">选择顺序即发送优先级（先选的优先）</div>
        </ElFormItem>
        <ElFormItem label="成功即停">
          <ElSwitch v-model="form.fallback_until_success" />
        </ElFormItem>
        <ElFormItem label="频控小时">
          <ElInputNumber v-model="form.rate_limit_hours" :min="0" :max="168" />
        </ElFormItem>
        <ElFormItem label="免打扰开始">
          <ElInputNumber v-model="form.quiet_start" :min="0" :max="23" controls-position="right" />
        </ElFormItem>
        <ElFormItem label="免打扰结束">
          <ElInputNumber v-model="form.quiet_end" :min="0" :max="23" controls-position="right" />
        </ElFormItem>
        <ElFormItem label="免打扰仍发">
          <ElSelect
            v-model="form.allow_in_quiet"
            multiple
            filterable
            collapse-tags
            collapse-tags-tooltip
            placeholder="免打扰时段仍允许的通道"
            style="width: 100%"
          >
            <ElOption
              v-for="opt in CHANNEL_OPTIONS"
              :key="opt.value"
              :label="opt.label"
              :value="opt.value"
            />
          </ElSelect>
        </ElFormItem>
        <ElFormItem label="启用">
          <ElSwitch v-model="form.is_active" />
        </ElFormItem>
        <ElFormItem label="备注">
          <ElInput v-model="form.remark" type="textarea" :rows="2" />
        </ElFormItem>
      </ElForm>
      <template #footer>
        <ElButton @click="dialogVisible = false">取消</ElButton>
        <ElButton type="primary" :loading="saving" @click="handleSave">保存</ElButton>
      </template>
    </ElDialog>
  </Page>
</template>
