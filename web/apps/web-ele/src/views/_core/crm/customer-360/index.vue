<script lang="ts" setup>
import type { CrmCustomer360 } from '#/api/core/crm';

import { computed, onMounted, reactive, ref, watch } from 'vue';
import { useRoute, useRouter } from 'vue-router';

import { Page } from '@vben/common-ui';

import {
  ElAlert,
  ElButton,
  ElCard,
  ElDatePicker,
  ElDescriptions,
  ElDescriptionsItem,
  ElDialog,
  ElEmpty,
  ElForm,
  ElFormItem,
  ElInput,
  ElInputNumber,
  ElMessage,
  ElOption,
  ElSelect,
  ElTable,
  ElTableColumn,
  ElTag,
  ElTimeline,
  ElTimelineItem,
} from 'element-plus';

import {
  createCrmActivityApi,
  createCrmOpportunityApi,
  createCrmTicketApi,
  getCrmCustomer360Api,
} from '#/api/core/crm';

import AiAssistantDrawer from '#/components/ai-assistant/index.vue';
import CrmClientSelect from '../components/crm-client-select.vue';

defineOptions({ name: 'CrmCustomer360' });

const STAGE_LABELS: Record<string, string> = {
  prospect: '潜客',
  intent: '意向',
  won: '成交',
  dormant: '沉睡',
  lost: '流失',
};

const STAGE_TAG: Record<string, 'info' | 'success' | 'warning' | 'danger' | 'primary'> = {
  prospect: 'info',
  intent: 'primary',
  won: 'success',
  dormant: 'warning',
  lost: 'danger',
};

const POOL_LABELS: Record<string, string> = {
  private: '私海',
  public: '公海',
};

const CONTACT_ROLE: Record<string, string> = {
  decision: '决策人',
  buyer: '采购',
  finance: '财务',
  tech: '技术',
  other: '其他',
};

const TIMELINE_TYPE: Record<string, string> = {
  lead: '线索',
  lead_converted: '线索转化',
  opportunity: '商机',
  opportunity_closed: '商机结案',
  quote: '报价',
  sales_order: '销售订单',
  sales_out: '销售出库',
  receipt: '收款',
  pos_order: 'POS 订单',
  follow: '跟进',
  visit: '拜访',
  task: '任务',
  collection: '催收',
  ticket: '工单',
  activity: '活动',
};

const PHASE_LABELS: Record<string, string> = {
  lead: '线索',
  qualify: '商机确认',
  proposal: '方案报价',
  negotiate: '谈判',
  contract: '签约',
  delivery: '交付',
  collection: '回款',
};

const route = useRoute();
const router = useRouter();
const clientId = ref('');
const loading = ref(false);
const data = ref<CrmCustomer360 | null>(null);
const saving = ref(false);

const followVisible = ref(false);
const oppVisible = ref(false);
const ticketVisible = ref(false);
const aiAssistantVisible = ref(false);

const followForm = reactive({
  content: '',
  next_follow_at: '',
  promise_type: '' as string,
  promise_due_at: '',
  promise_note: '',
});
const oppForm = reactive({ name: '', amount: 0, remark: '' });
const ticketForm = reactive({
  subject: '',
  ticket_type: 'consult',
  description: '',
});

const finance = computed(() => {
  return (
    data.value?.finance || {
      arrears_amount: data.value?.client?.arrears_amount,
      credit_limit: data.value?.client?.credit_limit,
      over_credit: false,
      credit_usage_pct: null as number | null,
      aging_bucket_label: null as string | null,
      aging_days: null as number | null,
    }
  );
});

const hasArrears = computed(() => Number(finance.value.arrears_amount || 0) > 0);

const kpiItems = computed(() => {
  const f = finance.value;
  const next = data.value?.profile?.next_follow_at;
  return [
    {
      key: 'arrears',
      label: '欠款金额',
      value: `¥${money(f.arrears_amount)}`,
      hint: f.aging_bucket_label || '账龄正常',
      tone: hasArrears.value ? 'danger' : 'ok',
    },
    {
      key: 'credit',
      label: '信用占用',
      value:
        f.credit_usage_pct != null ? `${f.credit_usage_pct}%` : '—',
      hint: `额度 ¥${money(f.credit_limit)}`,
      tone: f.over_credit ? 'danger' : 'ok',
    },
    {
      key: 'opp',
      label: '进行中商机',
      value: String((data.value?.opportunities || []).length),
      hint: '当前关联商机',
      tone: 'info',
    },
    {
      key: 'follow',
      label: '下次跟进',
      value: next ? formatTime(next) : '未安排',
      hint: `最近跟进 ${formatTime(data.value?.profile?.last_follow_at)}`,
      tone: next ? 'ok' : 'warn',
    },
  ];
});

function money(v?: number | string | null) {
  if (v == null || v === '') return '—';
  const n = Number(v);
  if (!Number.isFinite(n)) return String(v);
  return n.toLocaleString('zh-CN', {
    minimumFractionDigits: 2,
    maximumFractionDigits: 2,
  });
}

function formatTime(val?: string | null) {
  if (!val) return '—';
  return val.replace('T', ' ').slice(0, 16);
}

function timelineColor(type: string) {
  if (type === 'lead' || type === 'lead_converted') return '#6366f1';
  if (type === 'opportunity' || type === 'opportunity_closed') return 'var(--el-color-warning)';
  if (type === 'quote') return '#8b5cf6';
  if (type === 'sales_order') return 'var(--el-color-primary)';
  if (type === 'sales_out') return '#0ea5e9';
  if (type === 'receipt' || type === 'collection') return '#10b981';
  if (type === 'pos_order') return 'var(--el-color-success)';
  if (type === 'ticket') return 'var(--el-color-danger)';
  if (type === 'visit') return '#f59e0b';
  return 'var(--el-text-color-secondary)';
}

function timelineTypeLabel(type: string) {
  return TIMELINE_TYPE[type] || type;
}

const timelinePhaseFilter = ref<string>('all');

const filteredTimeline = computed(() => {
  const list = data.value?.timeline || [];
  if (timelinePhaseFilter.value === 'all') return list;
  return list.filter((item) => item.phase === timelinePhaseFilter.value);
});

const journeyPhases = computed(() => {
  const phases =
    data.value?.journey_phases ||
    Object.entries(PHASE_LABELS).map(([key, name]) => ({ key, name }));
  const summary = data.value?.phase_summary || {};
  return phases.map((p) => ({
    ...p,
    count: summary[p.key] || 0,
  }));
});

async function fetch360() {
  const id = clientId.value;
  if (!id) {
    ElMessage.warning('请选择客户');
    return;
  }
  if (String(route.query.client_id || '') !== id) {
    await router.replace({ query: { ...route.query, client_id: id } });
  }
  try {
    loading.value = true;
    data.value = await getCrmCustomer360Api(id);
    timelinePhaseFilter.value = 'all';
  } catch {
    data.value = null;
    ElMessage.error('加载客户 360 失败');
  } finally {
    loading.value = false;
  }
}

function openFollow() {
  Object.assign(followForm, {
    content: '',
    next_follow_at: '',
    promise_type: '',
    promise_due_at: '',
    promise_note: '',
  });
  followVisible.value = true;
}

function openOpp() {
  const name = data.value?.client?.name || '客户';
  Object.assign(oppForm, { name: `${name} 商机`, amount: 0, remark: '' });
  oppVisible.value = true;
}

function openTicket() {
  Object.assign(ticketForm, {
    subject: '',
    ticket_type: 'consult',
    description: '',
  });
  ticketVisible.value = true;
}

async function saveFollow() {
  if (!clientId.value || !followForm.content.trim()) {
    ElMessage.warning('请填写跟进内容');
    return;
  }
  if (followForm.promise_type && !followForm.promise_due_at) {
    ElMessage.warning('请填写承诺到期时间');
    return;
  }
  try {
    saving.value = true;
    await createCrmActivityApi({
      activity_type: 'follow',
      related_type: 'client',
      related_id: clientId.value,
      title: followForm.content.trim().slice(0, 64) || '跟进',
      content: followForm.content.trim(),
      status: 'done',
      channel: 'manual',
      next_follow_at: followForm.next_follow_at || undefined,
      promise_type: followForm.promise_type || undefined,
      promise_due_at: followForm.promise_due_at || undefined,
      promise_note: followForm.promise_note || undefined,
    });
    ElMessage.success(
      followForm.promise_due_at ? '跟进已保存，并已生成承诺任务' : '跟进已保存',
    );
    followVisible.value = false;
    await fetch360();
  } catch {
    ElMessage.error('保存失败');
  } finally {
    saving.value = false;
  }
}

async function saveOpp() {
  if (!clientId.value || !oppForm.name.trim()) {
    ElMessage.warning('请填写商机名称');
    return;
  }
  try {
    saving.value = true;
    await createCrmOpportunityApi({
      name: oppForm.name.trim(),
      client_id: clientId.value,
      amount: oppForm.amount || 0,
      remark: oppForm.remark || undefined,
    });
    ElMessage.success('商机已创建');
    oppVisible.value = false;
    await fetch360();
  } catch {
    ElMessage.error('创建失败');
  } finally {
    saving.value = false;
  }
}

async function saveTicket() {
  if (!clientId.value || !ticketForm.subject.trim()) {
    ElMessage.warning('请填写工单主题');
    return;
  }
  try {
    saving.value = true;
    await createCrmTicketApi({
      client_id: clientId.value,
      subject: ticketForm.subject.trim(),
      ticket_type: ticketForm.ticket_type,
      description: ticketForm.description || undefined,
      channel: 'manual',
      priority: 'medium',
    });
    ElMessage.success('工单已创建');
    ticketVisible.value = false;
    await fetch360();
  } catch {
    ElMessage.error('创建失败');
  } finally {
    saving.value = false;
  }
}

watch(
  () => route.query.client_id || route.query.id,
  (q) => {
    const id = String(q || '');
    if (id && id !== clientId.value) {
      clientId.value = id;
      void fetch360();
    }
  },
);

onMounted(() => {
  const q = String(route.query.client_id || route.query.id || '');
  if (q) {
    clientId.value = q;
    void fetch360();
  }
});
</script>

<template>
  <Page auto-content-height content-class="crm360-page">
    <section class="crm360-toolbar">
      <div class="crm360-toolbar__search">
        <CrmClientSelect
          v-model="clientId"
          placeholder="搜索并选择客户"
          class="crm360-toolbar__select"
        />
        <ElButton
          type="primary"
          :loading="loading"
          :disabled="!clientId"
          @click="fetch360"
        >
          查询
        </ElButton>
      </div>
      <p class="crm360-toolbar__hint">
        客户 360：线索 → 商机 → 报价 → 销售单 → 出库 → 收款全链路时间线
      </p>
    </section>

    <div v-loading="loading" class="crm360-body">
      <template v-if="data">
        <header class="crm360-hero">
          <div class="crm360-hero__main">
            <div class="crm360-hero__eyebrow">客户详情</div>
            <h1 class="crm360-hero__title">
              {{ data.client?.name || '未命名客户' }}
            </h1>
            <div class="crm360-hero__meta">
              <span v-if="data.client?.number">编号 {{ data.client.number }}</span>
              <span v-if="data.client?.phone">{{ data.client.phone }}</span>
              <span v-if="data.client?.email">{{ data.client.email }}</span>
              <span v-if="data.profile?.owner_name">
                负责人 {{ data.profile.owner_name }}
              </span>
            </div>
            <div class="crm360-hero__tags">
              <ElTag
                v-if="data.profile?.stage"
                size="small"
                effect="plain"
                :type="STAGE_TAG[data.profile.stage] || 'info'"
              >
                {{ STAGE_LABELS[data.profile.stage] || data.profile.stage }}
              </ElTag>
              <ElTag
                v-if="data.profile?.pool_status"
                size="small"
                effect="plain"
                type="info"
              >
                {{
                  POOL_LABELS[data.profile.pool_status] || data.profile.pool_status
                }}
              </ElTag>
              <ElTag v-if="data.client?.level" size="small" effect="plain">
                等级 {{ data.client.level }}
              </ElTag>
              <ElTag
                v-for="tag in data.profile?.tags || []"
                :key="tag"
                size="small"
                effect="plain"
                type="warning"
              >
                {{ tag }}
              </ElTag>
            </div>
          </div>
          <div class="crm360-hero__actions">
            <ElButton type="primary" @click="openFollow">写跟进</ElButton>
            <ElButton type="success" plain @click="aiAssistantVisible = true">
              AI 助手
            </ElButton>
            <ElButton @click="openOpp">建商机</ElButton>
            <ElButton @click="openTicket">建工单</ElButton>
          </div>
        </header>

        <ElAlert
          v-if="finance.over_credit"
          class="crm360-alert"
          type="error"
          show-icon
          :closable="false"
          title="信用预警：当前欠款已达到或超过信用额度，跟进与下单请谨慎。"
        />

        <div class="crm360-kpi" role="list">
          <div
            v-for="item in kpiItems"
            :key="item.key"
            class="crm360-kpi__item"
            :class="`is-${item.tone}`"
            role="listitem"
          >
            <div class="crm360-kpi__label">{{ item.label }}</div>
            <div class="crm360-kpi__value">{{ item.value }}</div>
            <div class="crm360-kpi__hint">{{ item.hint }}</div>
          </div>
        </div>

        <div class="crm360-grid">
          <div class="crm360-col">
            <ElCard shadow="never" class="crm360-card">
              <template #header>
                <div class="crm360-card__head">
                  <span>客户档案</span>
                </div>
              </template>
              <ElDescriptions :column="2" class="crm360-desc">
                <ElDescriptionsItem label="联系人">
                  {{ data.client?.contact || '—' }}
                </ElDescriptionsItem>
                <ElDescriptionsItem label="地址">
                  {{ data.client?.address || '—' }}
                </ElDescriptionsItem>
                <ElDescriptionsItem label="协作人">
                  <template v-if="(data.profile?.collaborator_names || []).length">
                    <ElTag
                      v-for="(name, idx) in data.profile?.collaborator_names"
                      :key="`${name}-${idx}`"
                      size="small"
                      effect="plain"
                      type="info"
                      class="crm360-chip"
                    >
                      {{ name }}
                    </ElTag>
                  </template>
                  <span v-else>—</span>
                </ElDescriptionsItem>
                <ElDescriptionsItem label="备注">
                  {{ data.profile?.remark || '—' }}
                </ElDescriptionsItem>
              </ElDescriptions>
            </ElCard>

            <ElCard shadow="never" class="crm360-card">
              <template #header>
                <div class="crm360-card__head">
                  <span>联系人</span>
                  <span class="crm360-card__count">
                    {{ (data.contacts || []).length }}
                  </span>
                </div>
              </template>
              <ElTable
                v-if="(data.contacts || []).length"
                :data="data.contacts || []"
                size="small"
                class="crm360-table"
              >
                <ElTableColumn prop="name" label="姓名" min-width="96" />
                <ElTableColumn label="角色" width="88">
                  <template #default="{ row }">
                    {{ CONTACT_ROLE[row.role || ''] || row.role || '—' }}
                  </template>
                </ElTableColumn>
                <ElTableColumn prop="title" label="职务" min-width="96" />
                <ElTableColumn prop="phone" label="手机" min-width="120" />
                <ElTableColumn
                  prop="email"
                  label="邮箱"
                  min-width="140"
                  show-overflow-tooltip
                />
                <ElTableColumn label="主联系人" width="88" align="center">
                  <template #default="{ row }">
                    <ElTag v-if="row.is_primary" type="success" size="small">
                      主
                    </ElTag>
                    <span v-else class="crm360-muted">—</span>
                  </template>
                </ElTableColumn>
              </ElTable>
              <ElEmpty
                v-else
                description="暂无联系人，可先写跟进记录关键沟通对象"
                :image-size="56"
              />
            </ElCard>

            <div class="crm360-split">
              <ElCard shadow="never" class="crm360-card">
                <template #header>
                  <div class="crm360-card__head"><span>POS 概况</span></div>
                </template>
                <template v-if="data.pos_customer">
                  <div class="crm360-mini-stats">
                    <div>
                      <div class="crm360-mini-stats__label">累计消费</div>
                      <div class="crm360-mini-stats__value">
                        ¥{{ money(data.pos_customer.total_consumption) }}
                      </div>
                    </div>
                    <div>
                      <div class="crm360-mini-stats__label">订单数</div>
                      <div class="crm360-mini-stats__value">
                        {{ data.pos_customer.total_orders ?? 0 }}
                      </div>
                    </div>
                    <div>
                      <div class="crm360-mini-stats__label">积分</div>
                      <div class="crm360-mini-stats__value">
                        {{ data.pos_customer.total_points ?? 0 }}
                      </div>
                    </div>
                    <div>
                      <div class="crm360-mini-stats__label">余额</div>
                      <div class="crm360-mini-stats__value">
                        {{
                          data.pos_customer.balance != null
                            ? money(data.pos_customer.balance)
                            : '—'
                        }}
                      </div>
                    </div>
                  </div>
                </template>
                <ElEmpty
                  v-else
                  description="暂无 POS 客户数据"
                  :image-size="48"
                />
              </ElCard>

              <ElCard shadow="never" class="crm360-card">
                <template #header>
                  <div class="crm360-card__head">
                    <span>商机</span>
                    <ElButton
                      link
                      type="primary"
                      @click="openOpp"
                    >
                      新建
                    </ElButton>
                  </div>
                </template>
                <ElTable
                  v-if="(data.opportunities || []).length"
                  :data="data.opportunities || []"
                  size="small"
                  max-height="220"
                  class="crm360-table"
                >
                  <ElTableColumn prop="name" label="名称" min-width="120" />
                  <ElTableColumn prop="stage_name" label="阶段" width="88" />
                  <ElTableColumn label="金额" width="100" align="right">
                    <template #default="{ row }">
                      ¥{{ money(row.amount) }}
                    </template>
                  </ElTableColumn>
                  <ElTableColumn prop="status" label="状态" width="72" />
                </ElTable>
                <ElEmpty
                  v-else
                  description="还没有商机"
                  :image-size="48"
                >
                  <ElButton type="primary" size="small" @click="openOpp">
                    创建商机
                  </ElButton>
                </ElEmpty>
              </ElCard>
            </div>
          </div>

          <aside class="crm360-aside">
            <ElCard shadow="never" class="crm360-card crm360-card--timeline">
              <template #header>
                <div class="crm360-card__head">
                  <span>全链路时间线</span>
                  <ElButton link type="primary" @click="openFollow">
                    写跟进
                  </ElButton>
                </div>
              </template>
              <div class="crm360-phase-filters">
                <ElTag
                  class="crm360-phase-filters__item"
                  :effect="timelinePhaseFilter === 'all' ? 'dark' : 'plain'"
                  :type="timelinePhaseFilter === 'all' ? 'primary' : 'info'"
                  style="cursor: pointer"
                  @click="timelinePhaseFilter = 'all'"
                >
                  全部 {{ data.timeline?.length || 0 }}
                </ElTag>
                <ElTag
                  v-for="p in journeyPhases"
                  :key="p.key"
                  class="crm360-phase-filters__item"
                  :effect="timelinePhaseFilter === p.key ? 'dark' : 'plain'"
                  :type="timelinePhaseFilter === p.key ? 'primary' : 'info'"
                  style="cursor: pointer"
                  @click="timelinePhaseFilter = p.key"
                >
                  {{ p.name }} {{ p.count }}
                </ElTag>
              </div>
              <ElTimeline v-if="filteredTimeline.length" class="crm360-timeline">
                <ElTimelineItem
                  v-for="item in filteredTimeline"
                  :key="`${item.type}-${item.id}`"
                  :timestamp="formatTime(item.occurred_at)"
                  :color="timelineColor(item.type)"
                  placement="top"
                >
                  <div class="crm360-timeline__title">{{ item.title }}</div>
                  <div v-if="item.subtitle" class="crm360-timeline__sub">
                    {{ item.subtitle }}
                  </div>
                  <div class="crm360-timeline__meta">
                    <ElTag size="small" effect="plain" type="info">
                      {{ timelineTypeLabel(item.type) }}
                    </ElTag>
                    <ElTag
                      v-if="item.phase"
                      size="small"
                      effect="plain"
                    >
                      {{ PHASE_LABELS[item.phase] || item.phase }}
                    </ElTag>
                    <span v-if="item.status">{{ item.status }}</span>
                    <span v-if="item.amount != null">
                      ¥{{ money(item.amount) }}
                    </span>
                    <span v-if="item.stage">{{ item.stage }}</span>
                  </div>
                </ElTimelineItem>
              </ElTimeline>
              <ElEmpty
                v-else
                description="暂无时间线，写一条跟进开始记录"
                :image-size="56"
              >
                <ElButton type="primary" size="small" @click="openFollow">
                  写跟进
                </ElButton>
              </ElEmpty>
            </ElCard>
          </aside>
        </div>
      </template>

      <section v-else class="crm360-empty">
        <ElEmpty description="选择客户后查看完整 360 视图">
          <p class="crm360-empty__tip">
            支持从客户列表、公海池或工作台跳转进入
          </p>
        </ElEmpty>
      </section>
    </div>

    <ElDialog v-model="followVisible" title="写跟进" width="520px" destroy-on-close>
      <ElForm label-width="100px">
        <ElFormItem label="内容" required>
          <ElInput
            v-model="followForm.content"
            type="textarea"
            :rows="3"
            placeholder="记录沟通要点、客户反馈或下次动作"
          />
        </ElFormItem>
        <ElFormItem label="下次跟进">
          <ElDatePicker
            v-model="followForm.next_follow_at"
            type="datetime"
            value-format="YYYY-MM-DDTHH:mm:ss"
            class="!w-full"
            placeholder="可选"
          />
        </ElFormItem>
        <ElFormItem label="承诺类型">
          <ElSelect
            v-model="followForm.promise_type"
            clearable
            placeholder="无承诺可不填"
            class="!w-full"
          >
            <ElOption label="回款" value="payment" />
            <ElOption label="下单" value="order" />
            <ElOption label="拜访" value="visit" />
            <ElOption label="其他" value="other" />
          </ElSelect>
        </ElFormItem>
        <ElFormItem v-if="followForm.promise_type" label="承诺到期" required>
          <ElDatePicker
            v-model="followForm.promise_due_at"
            type="datetime"
            value-format="YYYY-MM-DDTHH:mm:ss"
            class="!w-full"
            placeholder="到期自动生成待办"
          />
        </ElFormItem>
        <ElFormItem v-if="followForm.promise_type" label="承诺说明">
          <ElInput
            v-model="followForm.promise_note"
            placeholder="如：周五前回款 2 万"
          />
        </ElFormItem>
      </ElForm>
      <template #footer>
        <ElButton @click="followVisible = false">取消</ElButton>
        <ElButton type="primary" :loading="saving" @click="saveFollow">
          保存
        </ElButton>
      </template>
    </ElDialog>

    <ElDialog v-model="oppVisible" title="新建商机" width="480px" destroy-on-close>
      <ElForm label-width="90px">
        <ElFormItem label="名称" required>
          <ElInput v-model="oppForm.name" />
        </ElFormItem>
        <ElFormItem label="金额">
          <ElInputNumber
            v-model="oppForm.amount"
            :min="0"
            :precision="2"
            class="!w-full"
          />
        </ElFormItem>
        <ElFormItem label="备注">
          <ElInput v-model="oppForm.remark" />
        </ElFormItem>
      </ElForm>
      <template #footer>
        <ElButton @click="oppVisible = false">取消</ElButton>
        <ElButton type="primary" :loading="saving" @click="saveOpp">
          创建
        </ElButton>
      </template>
    </ElDialog>

    <ElDialog v-model="ticketVisible" title="新建工单" width="480px" destroy-on-close>
      <ElForm label-width="90px">
        <ElFormItem label="类型">
          <ElSelect v-model="ticketForm.ticket_type" class="!w-full">
            <ElOption label="咨询" value="consult" />
            <ElOption label="投诉" value="complaint" />
            <ElOption label="退货退款" value="return" />
            <ElOption label="换货" value="exchange" />
            <ElOption label="维修" value="repair" />
          </ElSelect>
        </ElFormItem>
        <ElFormItem label="主题" required>
          <ElInput v-model="ticketForm.subject" />
        </ElFormItem>
        <ElFormItem label="描述">
          <ElInput
            v-model="ticketForm.description"
            type="textarea"
            :rows="2"
          />
        </ElFormItem>
      </ElForm>
      <template #footer>
        <ElButton @click="ticketVisible = false">取消</ElButton>
        <ElButton type="primary" :loading="saving" @click="saveTicket">
          创建
        </ElButton>
      </template>
    </ElDialog>

    <AiAssistantDrawer
      v-model="aiAssistantVisible"
      agent-key="crm"
      business-type="client"
      :business-id="clientId"
      :client-id="clientId"
      :business-number="data?.client?.name || ''"
      :title="`CRM助手 · ${data?.client?.name || ''}`"
      @draft-applied="fetch360"
    />
  </Page>
</template>

<style scoped>
.crm360-toolbar {
  display: flex;
  flex-wrap: wrap;
  align-items: center;
  justify-content: space-between;
  gap: 12px;
  margin-bottom: 16px;
  padding: 14px 16px;
  border: 1px solid var(--el-border-color-lighter);
  border-radius: 10px;
  background: var(--el-bg-color);
}

.crm360-toolbar__search {
  display: flex;
  flex-wrap: wrap;
  align-items: center;
  gap: 10px;
  min-width: min(100%, 420px);
}

.crm360-toolbar__select {
  width: min(360px, 70vw);
}

.crm360-toolbar__hint {
  margin: 0;
  color: var(--el-text-color-secondary);
  font-size: 13px;
}

.crm360-body {
  min-height: 320px;
}

.crm360-hero {
  display: flex;
  flex-wrap: wrap;
  align-items: flex-start;
  justify-content: space-between;
  gap: 16px;
  margin-bottom: 14px;
  padding: 18px 18px 16px;
  border: 1px solid var(--el-border-color-lighter);
  border-radius: 12px;
  background:
    linear-gradient(
      135deg,
      color-mix(in srgb, var(--el-color-primary) 8%, var(--el-bg-color)) 0%,
      var(--el-bg-color) 48%
    );
}

.crm360-hero__eyebrow {
  margin-bottom: 4px;
  color: var(--el-text-color-secondary);
  font-size: 12px;
  letter-spacing: 0.04em;
}

.crm360-hero__title {
  margin: 0;
  color: var(--el-text-color-primary);
  font-size: 24px;
  font-weight: 650;
  line-height: 1.25;
}

.crm360-hero__meta {
  display: flex;
  flex-wrap: wrap;
  gap: 8px 14px;
  margin-top: 8px;
  color: var(--el-text-color-regular);
  font-size: 13px;
}

.crm360-hero__tags {
  display: flex;
  flex-wrap: wrap;
  gap: 8px;
  margin-top: 12px;
}

.crm360-hero__actions {
  display: flex;
  flex-wrap: wrap;
  gap: 8px;
}

.crm360-alert {
  margin-bottom: 14px;
}

.crm360-kpi {
  display: grid;
  grid-template-columns: repeat(4, minmax(0, 1fr));
  gap: 12px;
  margin-bottom: 16px;
}

.crm360-kpi__item {
  padding: 14px 16px;
  border: 1px solid var(--el-border-color-lighter);
  border-radius: 10px;
  background: var(--el-bg-color);
  transition: border-color 0.2s ease, box-shadow 0.2s ease;
}

.crm360-kpi__item.is-danger {
  border-color: color-mix(in srgb, var(--el-color-danger) 35%, transparent);
  background: color-mix(in srgb, var(--el-color-danger) 6%, var(--el-bg-color));
}

.crm360-kpi__item.is-warn {
  border-color: color-mix(in srgb, var(--el-color-warning) 35%, transparent);
}

.crm360-kpi__label {
  color: var(--el-text-color-secondary);
  font-size: 12px;
}

.crm360-kpi__value {
  margin-top: 6px;
  color: var(--el-text-color-primary);
  font-size: 20px;
  font-weight: 650;
  line-height: 1.2;
  word-break: break-all;
}

.crm360-kpi__item.is-danger .crm360-kpi__value {
  color: var(--el-color-danger);
}

.crm360-kpi__hint {
  margin-top: 6px;
  color: var(--el-text-color-secondary);
  font-size: 12px;
}

.crm360-grid {
  display: grid;
  grid-template-columns: minmax(0, 1.35fr) minmax(280px, 0.9fr);
  gap: 14px;
  align-items: start;
}

.crm360-col,
.crm360-aside {
  display: flex;
  flex-direction: column;
  gap: 14px;
  min-width: 0;
}

.crm360-card {
  border: 1px solid var(--el-border-color-lighter);
  border-radius: 10px;
}

.crm360-card :deep(.el-card__header) {
  padding: 12px 16px;
  border-bottom-color: var(--el-border-color-extra-light);
}

.crm360-card :deep(.el-card__body) {
  padding: 14px 16px 16px;
}

.crm360-card__head {
  display: flex;
  align-items: center;
  justify-content: space-between;
  gap: 8px;
  color: var(--el-text-color-primary);
  font-weight: 600;
}

.crm360-card__count {
  color: var(--el-text-color-secondary);
  font-size: 12px;
  font-weight: 500;
}

.crm360-desc :deep(.el-descriptions__label) {
  color: var(--el-text-color-secondary);
  width: 72px;
}

.crm360-chip {
  margin: 0 6px 4px 0;
}

.crm360-muted {
  color: var(--el-text-color-placeholder);
}

.crm360-split {
  display: grid;
  grid-template-columns: 1fr 1fr;
  gap: 14px;
}

.crm360-mini-stats {
  display: grid;
  grid-template-columns: 1fr 1fr;
  gap: 12px 10px;
}

.crm360-mini-stats__label {
  color: var(--el-text-color-secondary);
  font-size: 12px;
}

.crm360-mini-stats__value {
  margin-top: 4px;
  color: var(--el-text-color-primary);
  font-size: 16px;
  font-weight: 600;
}

.crm360-phase-filters {
  display: flex;
  flex-wrap: wrap;
  gap: 6px;
  margin-bottom: 14px;
}

.crm360-phase-filters__item {
  margin: 0;
}

.crm360-timeline__title {
  color: var(--el-text-color-primary);
  font-size: 14px;
  font-weight: 600;
  line-height: 1.4;
}

.crm360-timeline__sub {
  margin-top: 2px;
  color: var(--el-text-color-secondary);
  font-size: 12px;
}

.crm360-timeline__meta {
  display: flex;
  flex-wrap: wrap;
  align-items: center;
  gap: 6px 10px;
  margin-top: 6px;
  color: var(--el-text-color-secondary);
  font-size: 12px;
}

.crm360-empty {
  display: flex;
  align-items: center;
  justify-content: center;
  min-height: 360px;
  border: 1px dashed var(--el-border-color);
  border-radius: 12px;
  background: var(--el-fill-color-blank);
}

.crm360-empty__tip {
  margin: 8px 0 0;
  color: var(--el-text-color-secondary);
  font-size: 13px;
}

@media (max-width: 1100px) {
  .crm360-kpi {
    grid-template-columns: repeat(2, minmax(0, 1fr));
  }

  .crm360-grid,
  .crm360-split {
    grid-template-columns: 1fr;
  }
}

@media (max-width: 640px) {
  .crm360-kpi {
    grid-template-columns: 1fr;
  }

  .crm360-hero__title {
    font-size: 20px;
  }

  .crm360-toolbar__select {
    width: 100%;
  }
}

@media (prefers-reduced-motion: reduce) {
  .crm360-kpi__item {
    transition: none;
  }
}
</style>
