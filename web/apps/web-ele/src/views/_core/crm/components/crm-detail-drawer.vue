<script lang="ts" setup>
import type {
  CrmAccount,
  CrmActivity,
  CrmContact,
  CrmCustomer360,
  CrmLead,
  CrmOpportunity,
} from '#/api/core/crm';

import { computed, reactive, ref, watch } from 'vue';
import { useRouter } from 'vue-router';

import {
  ElButton,
  ElDatePicker,
  ElDrawer,
  ElEmpty,
  ElForm,
  ElFormItem,
  ElInput,
  ElMessage,
  ElOption,
  ElSelect,
  ElTabPane,
  ElTabs,
  ElTag,
} from 'element-plus';

import {
  createCrmActivityApi,
  doneCrmActivityApi,
  getCrmActivityListApi,
  getCrmCustomer360Api,
  setCrmAccountCollaboratorsApi,
  syncCrmAccountTagsFromWecomApi,
} from '#/api/core/crm';

import AiAssistantDrawer from '#/components/ai-assistant/index.vue';
import CrmUserSelect from './crm-user-select.vue';

export type CrmDetailEntity = 'account' | 'lead' | 'opportunity';

const props = defineProps<{
  modelValue: boolean;
  entityType: CrmDetailEntity;
  record: CrmAccount | CrmLead | CrmOpportunity | null;
}>();

const emit = defineEmits<{
  'update:modelValue': [boolean];
  refreshed: [];
}>();

const router = useRouter();
const activeTab = ref('overview');
const loadingActs = ref(false);
const loading360 = ref(false);
const saving = ref(false);
const follows = ref<CrmActivity[]>([]);
const visits = ref<CrmActivity[]>([]);
const data360 = ref<CrmCustomer360 | null>(null);

const collabIds = ref<string[]>([]);
const collabNames = ref<string[]>([]);
const editingCollab = ref(false);
const collabSaving = ref(false);

const followForm = reactive({
  content: '',
  next_follow_at: '',
  promise_type: '',
  promise_due_at: '',
  promise_note: '',
});
const visitForm = reactive({
  title: '',
  content: '',
  due_at: '',
});
const showFollowForm = ref(false);
const showVisitForm = ref(false);
const aiAssistantVisible = ref(false);

const STAGE_LABELS: Record<string, string> = {
  prospect: '潜客',
  intent: '意向',
  won: '成交',
  dormant: '沉睡',
  lost: '流失',
};
const POOL_LABELS: Record<string, string> = {
  private: '私海',
  public: '公海',
};
const LEAD_STATUS: Record<string, string> = {
  open: '跟进中',
  converted: '已转化',
  discarded: '已废弃',
};
const OPP_STATUS: Record<string, string> = {
  open: '进行中',
  won: '赢单',
  lost: '输单',
};
const SOURCE_LABELS: Record<string, string> = {
  manual: '手工',
  import: '导入',
  wecom: '企微',
  outbound: '外呼',
  referral: '转介绍',
  store: '门店',
  other: '其他',
};
const ROLE_LABELS: Record<string, string> = {
  decision: '决策人',
  buyer: '采购',
  finance: '财务',
  tech: '技术',
  other: '其他',
};

const TIMELINE_META: Record<
  string,
  { label: string; tone: 'danger' | 'warning' | 'primary' | 'success' | 'info' }
> = {
  collection: { label: '催收', tone: 'warning' },
  collection_task: { label: '催收', tone: 'warning' },
  opportunity: { label: '商机', tone: 'primary' },
  pos_order: { label: 'POS', tone: 'success' },
  sales_order: { label: '销售', tone: 'info' },
  activity: { label: '动态', tone: 'info' },
  follow: { label: '跟进', tone: 'primary' },
  visit: { label: '拜访', tone: 'warning' },
  ticket: { label: '工单', tone: 'danger' },
};

const visible = computed({
  get: () => props.modelValue,
  set: (v) => emit('update:modelValue', v),
});

const related = computed(() => {
  const r = props.record;
  if (!r) return { type: '', id: '' };
  if (props.entityType === 'account') {
    const a = r as CrmAccount;
    return { type: 'client', id: String(a.client_id || '') };
  }
  if (props.entityType === 'lead') {
    return { type: 'lead', id: String((r as CrmLead).id) };
  }
  return { type: 'opportunity', id: String((r as CrmOpportunity).id) };
});

const entityLabel = computed(() => {
  if (props.entityType === 'account') return '客户';
  if (props.entityType === 'lead') return '线索';
  return '商机';
});

const title = computed(() => {
  const r = props.record;
  if (!r) return '详情';
  if (props.entityType === 'account') return (r as CrmAccount).client_name || '客户档案';
  if (props.entityType === 'lead') return (r as CrmLead).name || '线索';
  return (r as CrmOpportunity).name || '商机';
});

const subtitle = computed(() => {
  const r = props.record;
  if (!r) return '';
  if (props.entityType === 'account') {
    const a = r as CrmAccount;
    return [a.client_phone, a.owner_name ? `负责人 ${a.owner_name}` : '']
      .filter(Boolean)
      .join(' · ');
  }
  if (props.entityType === 'lead') {
    const l = r as CrmLead;
    return [l.company, l.phone, l.owner_name ? `负责人 ${l.owner_name}` : '']
      .filter(Boolean)
      .join(' · ');
  }
  const o = r as CrmOpportunity;
  return [o.client_name, o.stage_name, o.owner_name ? `负责人 ${o.owner_name}` : '']
    .filter(Boolean)
    .join(' · ');
});

const openVisitCount = computed(() => visits.value.filter((v) => v.status === 'open').length);

const finance = computed(() => data360.value?.finance);
const hasArrears = computed(() => Number(finance.value?.arrears_amount || 0) > 0);
const overCredit = computed(() => !!finance.value?.over_credit);

const contacts = computed<CrmContact[]>(() => (data360.value?.contacts || []) as CrmContact[]);

const overviewFields = computed(() => {
  if (props.entityType === 'account') {
    const a = account();
    return [
      { k: '负责人', v: a.owner_name || '-' },
      { k: '最近跟进', v: formatTime(a.last_follow_at) },
      { k: '下次跟进', v: formatTime(a.next_follow_at) },
      { k: '备注', v: a.remark || '-' },
    ];
  }
  if (props.entityType === 'lead') {
    const l = lead();
    return [
      { k: '公司', v: l.company || '-' },
      { k: '手机', v: l.phone || '-' },
      { k: '邮箱', v: l.email || '-' },
      { k: '意向', v: l.intent_category || '-' },
      { k: '负责人', v: l.owner_name || '-' },
      { k: '下次跟进', v: formatTime(l.next_follow_at) },
      { k: '备注', v: l.remark || '-' },
    ];
  }
  const o = opp();
  return [
    { k: '客户', v: o.client_name || '-' },
    { k: '阶段', v: o.stage_name || '-' },
    { k: '金额', v: `¥${money(o.amount)}` },
    { k: '赢单率', v: `${o.win_rate ?? '-'}%` },
    { k: '负责人', v: o.owner_name || '-' },
    { k: '预计成交', v: formatTime(o.expected_close_date) },
    { k: '下次跟进', v: formatTime(o.next_follow_at) },
    { k: '备注', v: o.remark || '-' },
  ];
});

const recentActs = computed(() =>
  [...follows.value, ...visits.value]
    .sort((a, b) =>
      String(b.sys_create_datetime || b.due_at || '').localeCompare(
        String(a.sys_create_datetime || a.due_at || ''),
      ),
    )
    .slice(0, 5),
);

function money(v?: number | string | null) {
  if (v == null || v === '') return '-';
  const n = Number(v);
  if (!Number.isFinite(n)) return String(v);
  return n.toLocaleString('zh-CN', { minimumFractionDigits: 2, maximumFractionDigits: 2 });
}

function formatTime(val?: string | null) {
  if (!val) return '-';
  return String(val).replace('T', ' ').slice(0, 16);
}

function timelineMeta(type?: string) {
  return TIMELINE_META[type || ''] || { label: '动态', tone: 'info' as const };
}

function syncCollaboratorsFromRecord() {
  if (props.entityType !== 'account' || !props.record) {
    collabIds.value = [];
    collabNames.value = [];
    return;
  }
  const a = props.record as CrmAccount;
  const from360 = data360.value?.profile;
  collabIds.value = [...(from360?.collaborator_ids || a.collaborator_ids || [])].map(String);
  collabNames.value = [...(from360?.collaborator_names || a.collaborator_names || [])];
}

async function loadActivities() {
  const { type, id } = related.value;
  if (!type || !id) {
    follows.value = [];
    visits.value = [];
    return;
  }
  try {
    loadingActs.value = true;
    const [f, v] = await Promise.all([
      getCrmActivityListApi({
        page: 1,
        pageSize: 50,
        related_type: type,
        related_id: id,
        activity_type: 'follow',
      }),
      getCrmActivityListApi({
        page: 1,
        pageSize: 50,
        related_type: type,
        related_id: id,
        activity_type: 'visit',
      }),
    ]);
    follows.value = f.items || [];
    visits.value = v.items || [];
  } catch {
    follows.value = [];
    visits.value = [];
    ElMessage.error('加载跟进/拜访失败');
  } finally {
    loadingActs.value = false;
  }
}

async function load360() {
  if (props.entityType !== 'account') return;
  const id = related.value.id;
  if (!id) return;
  try {
    loading360.value = true;
    data360.value = await getCrmCustomer360Api(id);
    syncCollaboratorsFromRecord();
  } catch {
    data360.value = null;
  } finally {
    loading360.value = false;
  }
}

async function refreshAll() {
  await loadActivities();
  if (props.entityType === 'account') await load360();
  emit('refreshed');
}

watch(
  () => [props.modelValue, props.record, props.entityType] as const,
  async ([open]) => {
    if (!open || !props.record) return;
    activeTab.value = 'overview';
    showFollowForm.value = false;
    showVisitForm.value = false;
    editingCollab.value = false;
    Object.assign(followForm, {
      content: '',
      next_follow_at: '',
      promise_type: '',
      promise_due_at: '',
      promise_note: '',
    });
    Object.assign(visitForm, { title: '', content: '', due_at: '' });
    data360.value = null;
    syncCollaboratorsFromRecord();
    await Promise.all([
      loadActivities(),
      props.entityType === 'account' ? load360() : Promise.resolve(),
    ]);
  },
);

watch(activeTab, async (tab) => {
  if (tab === '360' && !data360.value) await load360();
});

async function submitFollow() {
  if (!followForm.content.trim()) {
    ElMessage.warning('请填写跟进内容');
    return;
  }
  if (followForm.promise_type && !followForm.promise_due_at) {
    ElMessage.warning('请填写承诺到期时间');
    return;
  }
  const { type, id } = related.value;
  if (!type || !id) return;
  try {
    saving.value = true;
    await createCrmActivityApi({
      activity_type: 'follow',
      related_type: type,
      related_id: id,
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
    showFollowForm.value = false;
    Object.assign(followForm, {
      content: '',
      next_follow_at: '',
      promise_type: '',
      promise_due_at: '',
      promise_note: '',
    });
    await refreshAll();
    activeTab.value = 'follow';
  } catch {
    ElMessage.error('保存失败');
  } finally {
    saving.value = false;
  }
}

async function submitVisit() {
  if (!visitForm.title.trim()) {
    ElMessage.warning('请填写拜访主题');
    return;
  }
  const { type, id } = related.value;
  if (!type || !id) return;
  try {
    saving.value = true;
    await createCrmActivityApi({
      activity_type: 'visit',
      related_type: type,
      related_id: id,
      title: visitForm.title.trim(),
      content: visitForm.content.trim() || undefined,
      status: 'open',
      channel: 'visit',
      due_at: visitForm.due_at || undefined,
    });
    ElMessage.success('拜访计划已创建');
    showVisitForm.value = false;
    Object.assign(visitForm, { title: '', content: '', due_at: '' });
    await refreshAll();
    activeTab.value = 'visit';
  } catch {
    ElMessage.error('创建失败');
  } finally {
    saving.value = false;
  }
}

async function completeVisit(row: CrmActivity) {
  try {
    await doneCrmActivityApi(row.id);
    ElMessage.success('已完成');
    await loadActivities();
  } catch {
    ElMessage.error('操作失败');
  }
}

async function saveCollaborators() {
  const a = account();
  if (!a?.id) {
    ElMessage.warning('客户档案缺少 ID，请刷新后重试');
    return;
  }
  try {
    collabSaving.value = true;
    const updated = await setCrmAccountCollaboratorsApi(a.id, collabIds.value);
    collabIds.value = [...(updated.collaborator_ids || [])];
    collabNames.value = [...(updated.collaborator_names || [])];
    if (props.record && props.entityType === 'account') {
      const row = props.record as CrmAccount;
      row.collaborator_ids = [...collabIds.value];
      row.collaborator_names = [...collabNames.value];
    }
    editingCollab.value = false;
    ElMessage.success('协作人已更新');
    emit('refreshed');
  } catch {
    ElMessage.error('保存协作人失败（仅负责人或超管可改）');
  } finally {
    collabSaving.value = false;
  }
}

function cancelEditCollab() {
  editingCollab.value = false;
  syncCollaboratorsFromRecord();
}

function openFull360() {
  const id = related.value.id;
  if (!id) return;
  router.push({ path: '/crm/customer-360', query: { client_id: id } });
}

function startFollow() {
  showFollowForm.value = true;
  showVisitForm.value = false;
  activeTab.value = 'follow';
}

function startVisit() {
  showVisitForm.value = true;
  showFollowForm.value = false;
  activeTab.value = 'visit';
}

function account() {
  return props.record as CrmAccount;
}
function lead() {
  return props.record as CrmLead;
}
function opp() {
  return props.record as CrmOpportunity;
}

const syncingWecomTags = ref(false);

async function handleSyncTagsFromWecom() {
  const a = account();
  if (!a?.id || !a.wecom_external_userid) {
    ElMessage.warning('客户未绑定企微');
    return;
  }
  try {
    syncingWecomTags.value = true;
    const res: any = await syncCrmAccountTagsFromWecomApi(a.id, 'merge_add');
    const data = res?.data || res;
    if (data?.skipped) {
      ElMessage.warning(data.reason || '已跳过');
      return;
    }
    const added = (data?.added || []).join('、') || '无';
    ElMessage.success(
      data?.changed ? `已从企微同步标签，新增：${added}` : '企微标签与本地一致，无变更',
    );
    emit('refreshed');
  } catch (e: any) {
    ElMessage.error(e?.message || '同步失败');
  } finally {
    syncingWecomTags.value = false;
  }
}

const aiBusinessType = computed(() => {
  if (props.entityType === 'opportunity') return 'opportunity';
  return 'client';
});

const aiBusinessId = computed(() => {
  if (props.entityType === 'opportunity') return String((props.record as CrmOpportunity)?.id || '');
  if (props.entityType === 'account') return String((props.record as CrmAccount)?.client_id || '');
  return String((props.record as CrmLead)?.client_id || related.value.id || '');
});

const aiClientId = computed(() => {
  if (props.entityType === 'account') return String((props.record as CrmAccount)?.client_id || '');
  if (props.entityType === 'opportunity') return String((props.record as CrmOpportunity)?.client_id || '');
  return String((props.record as CrmLead)?.client_id || '');
});

const canOpenAi = computed(() => Boolean(aiClientId.value || aiBusinessId.value));
</script>

<template>
  <ElDrawer
    v-model="visible"
    direction="rtl"
    size="1100px"
    :with-header="false"
    class="crm-detail-drawer"
    destroy-on-close
  >
    <div v-if="record" class="drawer-root">
      <header class="drawer-hero">
        <div class="drawer-hero__top">
          <div>
            <div class="drawer-hero__eyebrow">{{ entityLabel }}详情</div>
            <h2 class="drawer-hero__title">{{ title }}</h2>
            <p v-if="subtitle" class="drawer-hero__sub">{{ subtitle }}</p>
          </div>
          <button type="button" class="drawer-hero__close" @click="visible = false">✕</button>
        </div>

        <div class="drawer-hero__tags">
          <template v-if="entityType === 'account'">
            <ElTag size="small" effect="plain">
              {{ STAGE_LABELS[account().stage] || account().stage }}
            </ElTag>
            <ElTag size="small" effect="plain" type="info">
              {{ POOL_LABELS[account().pool_status] || account().pool_status }}
            </ElTag>
            <ElTag
              v-if="account().wecom_external_userid"
              size="small"
              effect="plain"
              :type="account().wecom_friend_status === 'lost' ? 'danger' : 'success'"
            >
              企微{{ account().wecom_friend_status === 'lost' ? '已流失' : '已绑定' }}
            </ElTag>
            <ElButton
              v-if="account().wecom_external_userid"
              link
              type="primary"
              size="small"
              :loading="syncingWecomTags"
              @click="handleSyncTagsFromWecom"
            >
              同步企微标签
            </ElButton>
            <ElTag
              v-for="t in account().tags || []"
              :key="t"
              size="small"
              effect="plain"
              type="warning"
            >
              {{ t }}
            </ElTag>
          </template>
          <template v-else-if="entityType === 'lead'">
            <ElTag
              size="small"
              effect="plain"
              :type="
                lead().status === 'open'
                  ? 'primary'
                  : lead().status === 'converted'
                    ? 'success'
                    : 'info'
              "
            >
              {{ LEAD_STATUS[lead().status] || lead().status }}
            </ElTag>
            <ElTag v-if="lead().source" size="small" effect="plain" type="info">
              {{ SOURCE_LABELS[lead().source] || lead().source }}
            </ElTag>
            <ElTag v-if="lead().budget" size="small" effect="plain" type="warning">
              预算 ¥{{ money(lead().budget) }}
            </ElTag>
          </template>
          <template v-else>
            <ElTag
              size="small"
              effect="plain"
              :type="
                opp().status === 'won' ? 'success' : opp().status === 'lost' ? 'danger' : 'primary'
              "
            >
              {{ OPP_STATUS[opp().status] || opp().status }}
            </ElTag>
            <ElTag v-if="opp().stage_name" size="small" effect="plain" type="info">
              {{ opp().stage_name }}
            </ElTag>
            <ElTag size="small" effect="plain" type="warning">¥{{ money(opp().amount) }}</ElTag>
          </template>
        </div>

        <!-- 财务只在头部展示一次，360 不再重复 -->
        <div
          v-if="entityType === 'account' && finance"
          class="kpi-strip"
          :class="{ 'is-warn': overCredit || hasArrears }"
        >
          <div class="kpi">
            <span class="kpi__l">欠款</span>
            <span class="kpi__v" :class="{ 'is-danger': hasArrears }">
              ¥{{ money(finance.arrears_amount) }}
            </span>
          </div>
          <div class="kpi">
            <span class="kpi__l">信用额度</span>
            <span class="kpi__v">¥{{ money(finance.credit_limit) }}</span>
          </div>
          <div class="kpi">
            <span class="kpi__l">账龄</span>
            <span class="kpi__v">{{ finance.aging_bucket_label || '-' }}</span>
          </div>
          <div class="kpi">
            <span class="kpi__l">POS消费</span>
            <span class="kpi__v">¥{{ money(data360?.pos_customer?.total_consumption) }}</span>
          </div>
        </div>
        <div v-if="overCredit" class="credit-tip">已超信用额度，建议优先催收</div>
      </header>

      <div class="drawer-body">
        <ElTabs v-model="activeTab" class="drawer-tabs">
          <ElTabPane label="概况" name="overview">
            <div class="overview-layout">
              <div class="overview-layout__main">
                <section class="panel">
                  <div class="kv-grid">
                    <div v-for="f in overviewFields" :key="f.k" class="kv">
                      <span class="kv__k">{{ f.k }}</span>
                      <span class="kv__v">{{ f.v }}</span>
                    </div>
                  </div>
                </section>

                <div
                  v-if="entityType === 'account'"
                  v-loading="loading360"
                  class="people-grid"
                >
                  <section class="panel">
                    <div class="panel__hd">
                      <span>联系人</span>
                      <span class="panel__count">{{ contacts.length }}</span>
                    </div>
                    <div v-if="contacts.length" class="people-list">
                      <div v-for="c in contacts" :key="c.id || c.name" class="people-row">
                        <div class="people-row__main">
                          <div class="people-row__name">
                            {{ c.name }}
                            <ElTag v-if="c.is_primary" size="small" type="success" class="ml-1">
                              主
                            </ElTag>
                          </div>
                          <div class="people-row__sub">
                            {{ ROLE_LABELS[c.role || ''] || c.role || '其他' }}
                            <template v-if="c.title"> · {{ c.title }}</template>
                          </div>
                        </div>
                        <div class="people-row__contact">
                          <div v-if="c.phone">{{ c.phone }}</div>
                          <div v-if="c.email" class="people-row__email">{{ c.email }}</div>
                          <div v-if="!c.phone && !c.email" class="text-muted">无联系方式</div>
                        </div>
                      </div>
                    </div>
                    <ElEmpty v-else description="暂无联系人" :image-size="40" />
                  </section>

                  <section class="panel">
                    <div class="panel__hd">
                      <span>协作人</span>
                      <div class="panel__actions">
                        <span class="panel__count">{{ collabNames.length }}</span>
                        <ElButton
                          v-if="!editingCollab"
                          link
                          type="primary"
                          @click="editingCollab = true"
                        >
                          编辑
                        </ElButton>
                      </div>
                    </div>
                    <div v-if="editingCollab" class="collab-edit">
                      <CrmUserSelect
                        v-model="collabIds"
                        multiple
                        placeholder="选择可协同跟进的同事"
                      />
                      <div class="collab-edit__tip">协作人可查看该客户；仅负责人或超管可修改</div>
                      <div class="collab-edit__btns">
                        <ElButton size="small" @click="cancelEditCollab">取消</ElButton>
                        <ElButton
                          size="small"
                          type="primary"
                          :loading="collabSaving"
                          @click="saveCollaborators"
                        >
                          保存
                        </ElButton>
                      </div>
                    </div>
                    <div v-else-if="collabNames.length" class="collab-tags">
                      <ElTag
                        v-for="(name, idx) in collabNames"
                        :key="`${collabIds[idx] || name}-${idx}`"
                        size="small"
                        effect="plain"
                        type="info"
                      >
                        {{ name }}
                      </ElTag>
                    </div>
                    <ElEmpty v-else description="暂无协作人" :image-size="40" />
                  </section>
                </div>
              </div>

              <div class="overview-layout__side">
                <div class="stat-row">
                  <button type="button" class="stat-chip" @click="activeTab = 'follow'">
                    <div class="stat-chip__n">{{ follows.length }}</div>
                    <div class="stat-chip__l">跟进</div>
                  </button>
                  <button type="button" class="stat-chip" @click="activeTab = 'visit'">
                    <div class="stat-chip__n">{{ visits.length }}</div>
                    <div class="stat-chip__l">拜访</div>
                  </button>
                  <div class="stat-chip is-static">
                    <div class="stat-chip__n" :class="{ 'is-warn': openVisitCount > 0 }">
                      {{ openVisitCount }}
                    </div>
                    <div class="stat-chip__l">待拜访</div>
                  </div>
                  <button
                    v-if="entityType === 'account'"
                    type="button"
                    class="stat-chip"
                    @click="activeTab = '360'"
                  >
                    <div class="stat-chip__n">
                      {{ data360?.opportunities?.length || 0 }}
                    </div>
                    <div class="stat-chip__l">商机</div>
                  </button>
                </div>

                <section v-if="recentActs.length" class="panel mt">
                  <div class="panel__hd">
                    <span>最近动态</span>
                    <ElButton link type="primary" @click="activeTab = 'follow'">全部</ElButton>
                  </div>
                  <div class="feed">
                    <div v-for="item in recentActs" :key="item.id" class="feed-row">
                      <ElTag
                        size="small"
                        effect="plain"
                        :type="item.activity_type === 'visit' ? 'warning' : 'primary'"
                      >
                        {{ item.activity_type === 'visit' ? '拜访' : '跟进' }}
                      </ElTag>
                      <span class="feed-row__t">{{ item.title }}</span>
                      <span class="feed-row__d">
                        {{ formatTime(item.done_at || item.due_at || item.sys_create_datetime) }}
                      </span>
                    </div>
                  </div>
                </section>
                <div v-else class="empty-hint">暂无跟进/拜访，可从底部快速记录</div>
              </div>
            </div>
          </ElTabPane>

          <ElTabPane name="follow">
            <template #label>跟进 {{ follows.length }}</template>

            <div v-if="showFollowForm" class="quick-form">
              <div class="quick-form__title">写跟进</div>
              <ElForm label-position="top" @submit.prevent>
                <ElFormItem label="内容" required>
                  <ElInput
                    v-model="followForm.content"
                    type="textarea"
                    :rows="3"
                    placeholder="沟通要点、客户反馈、下一步…"
                  />
                </ElFormItem>
                <div class="form-grid">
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
                      placeholder="无"
                      class="!w-full"
                    >
                      <ElOption label="回款" value="payment" />
                      <ElOption label="下单" value="order" />
                      <ElOption label="拜访" value="visit" />
                      <ElOption label="其他" value="other" />
                    </ElSelect>
                  </ElFormItem>
                </div>
                <ElFormItem v-if="followForm.promise_type" label="承诺到期">
                  <ElDatePicker
                    v-model="followForm.promise_due_at"
                    type="datetime"
                    value-format="YYYY-MM-DDTHH:mm:ss"
                    class="!w-full"
                  />
                </ElFormItem>
                <div class="quick-form__btns">
                  <ElButton @click="showFollowForm = false">取消</ElButton>
                  <ElButton type="primary" :loading="saving" @click="submitFollow">保存</ElButton>
                </div>
              </ElForm>
            </div>

            <div v-loading="loadingActs" class="feed-list">
              <div v-for="item in follows" :key="item.id" class="act-card">
                <div class="act-card__head">
                  <span class="act-card__title">{{ item.title }}</span>
                  <span class="act-card__time">
                    {{ formatTime(item.done_at || item.sys_create_datetime) }}
                  </span>
                </div>
                <div v-if="item.content" class="act-card__body">{{ item.content }}</div>
                <div class="act-card__meta">
                  <span>{{ item.owner_name || '-' }}</span>
                  <ElTag
                    v-if="item.channel === 'promise'"
                    size="small"
                    type="warning"
                    effect="plain"
                  >
                    承诺
                  </ElTag>
                </div>
              </div>
              <ElEmpty
                v-if="!follows.length"
                description="暂无跟进，点击下方写跟进"
                :image-size="48"
              />
            </div>
          </ElTabPane>

          <ElTabPane name="visit">
            <template #label>拜访 {{ visits.length }}</template>

            <div v-if="showVisitForm" class="quick-form">
              <div class="quick-form__title">新建拜访</div>
              <ElForm label-position="top" @submit.prevent>
                <ElFormItem label="主题" required>
                  <ElInput v-model="visitForm.title" placeholder="如：上门演示 / 需求沟通" />
                </ElFormItem>
                <ElFormItem label="说明">
                  <ElInput v-model="visitForm.content" type="textarea" :rows="2" />
                </ElFormItem>
                <ElFormItem label="计划时间">
                  <ElDatePicker
                    v-model="visitForm.due_at"
                    type="datetime"
                    value-format="YYYY-MM-DDTHH:mm:ss"
                    class="!w-full"
                  />
                </ElFormItem>
                <div class="quick-form__btns">
                  <ElButton @click="showVisitForm = false">取消</ElButton>
                  <ElButton type="primary" :loading="saving" @click="submitVisit">保存</ElButton>
                </div>
              </ElForm>
            </div>

            <div v-loading="loadingActs" class="feed-list">
              <div v-for="item in visits" :key="item.id" class="act-card">
                <div class="act-card__head">
                  <span class="act-card__title">{{ item.title }}</span>
                  <ElTag
                    size="small"
                    effect="plain"
                    :type="item.status === 'done' ? 'success' : 'warning'"
                  >
                    {{
                      item.status === 'done'
                        ? '已完成'
                        : item.status === 'open'
                          ? '计划中'
                          : item.status
                    }}
                  </ElTag>
                </div>
                <div class="act-card__meta">
                  计划 {{ formatTime(item.due_at) }}
                  <template v-if="item.checkin_at">
                    · 签到 {{ formatTime(item.checkin_at) }}
                  </template>
                </div>
                <div v-if="item.content" class="act-card__body">{{ item.content }}</div>
                <div v-if="item.status === 'open'" class="act-card__ops">
                  <ElButton link type="success" @click="completeVisit(item)">完成拜访</ElButton>
                </div>
              </div>
              <ElEmpty
                v-if="!visits.length"
                description="暂无拜访计划，点击下方建拜访"
                :image-size="48"
              />
            </div>
          </ElTabPane>

          <ElTabPane v-if="entityType === 'account'" label="业务" name="360">
            <div v-loading="loading360">
              <template v-if="data360">
                <div class="biz-layout">
                  <div class="biz-layout__left">
                    <section class="panel">
                      <div class="panel__hd">
                        <span>联系人</span>
                        <span class="panel__count">{{ data360.contacts?.length || 0 }}</span>
                      </div>
                      <div v-if="data360.contacts?.length" class="biz-list">
                        <div
                          v-for="c in data360.contacts.slice(0, 8)"
                          :key="c.id"
                          class="biz-row"
                        >
                          <div class="biz-row__main">
                            <span class="biz-row__name">
                              {{ c.name }}
                              <ElTag v-if="c.is_primary" size="small" type="success" class="ml-1">
                                主
                              </ElTag>
                            </span>
                            <span class="biz-row__sub">
                              {{ c.role || '-' }} · {{ c.phone || c.email || '-' }}
                            </span>
                          </div>
                        </div>
                      </div>
                      <ElEmpty v-else description="暂无联系人" :image-size="40" />
                    </section>
                    <section class="panel">
                      <div class="panel__hd">
                        <span>商机</span>
                        <span class="panel__count">{{ data360.opportunities?.length || 0 }}</span>
                      </div>
                      <div v-if="data360.opportunities?.length" class="biz-list">
                        <div
                          v-for="o in data360.opportunities.slice(0, 8)"
                          :key="o.id"
                          class="biz-row"
                        >
                          <div class="biz-row__main">
                            <span class="biz-row__name">{{ o.name }}</span>
                            <span class="biz-row__sub">
                              {{ o.stage_name || '-' }} · {{ o.owner_name || '-' }}
                            </span>
                          </div>
                          <span class="biz-row__amt">¥{{ money(o.amount) }}</span>
                        </div>
                      </div>
                      <div v-else class="panel-empty">暂无商机</div>
                    </section>

                    <section class="panel mt">
                      <div class="panel__hd">
                        <span>销售订单</span>
                        <span class="panel__count">{{ data360.sales_orders?.length || 0 }}</span>
                      </div>
                      <div v-if="data360.sales_orders?.length" class="biz-list">
                        <div
                          v-for="so in data360.sales_orders.slice(0, 6)"
                          :key="so.id"
                          class="biz-row"
                        >
                          <div class="biz-row__main">
                            <span class="biz-row__name">{{ so.number }}</span>
                            <span class="biz-row__sub">
                              {{ formatTime(so.order_date) }} · {{ so.status || '-' }}
                            </span>
                          </div>
                          <span class="biz-row__amt">¥{{ money(so.total_amount) }}</span>
                        </div>
                      </div>
                      <div v-else class="panel-empty">暂无销售订单</div>
                    </section>

                    <section class="panel mt">
                      <div class="panel__hd">
                        <span>POS 订单</span>
                        <span class="panel__count">{{ data360.pos_orders?.length || 0 }}</span>
                      </div>
                      <div v-if="data360.pos_orders?.length" class="biz-list">
                        <div
                          v-for="po in data360.pos_orders.slice(0, 6)"
                          :key="po.id"
                          class="biz-row"
                        >
                          <div class="biz-row__main">
                            <span class="biz-row__name">{{ po.number }}</span>
                            <span class="biz-row__sub">
                              {{ formatTime(po.order_date) }} · {{ po.order_status || '-' }}
                            </span>
                          </div>
                          <span class="biz-row__amt">¥{{ money(po.total_amount) }}</span>
                        </div>
                      </div>
                      <div v-else class="panel-empty">暂无 POS 订单</div>
                    </section>
                  </div>

                  <section class="panel biz-layout__right">
                    <div class="panel__hd">
                      <span>最近时间线</span>
                    </div>
                    <div v-if="data360.timeline?.length" class="tl">
                      <div
                        v-for="t in data360.timeline.slice(0, 14)"
                        :key="`${t.type}-${t.id}`"
                        class="tl-row"
                      >
                        <ElTag size="small" effect="plain" :type="timelineMeta(t.type).tone">
                          {{ timelineMeta(t.type).label }}
                        </ElTag>
                        <div class="tl-row__main">
                          <div class="tl-row__t">{{ t.title }}</div>
                          <div class="tl-row__d">{{ formatTime(t.occurred_at) }}</div>
                        </div>
                        <span v-if="t.amount != null && t.amount !== ''" class="tl-row__amt">
                          ¥{{ money(t.amount) }}
                        </span>
                      </div>
                    </div>
                    <div v-else class="panel-empty">暂无时间线</div>
                  </section>
                </div>
              </template>
              <ElEmpty v-else description="暂无业务数据" :image-size="48" />
            </div>
          </ElTabPane>
        </ElTabs>
      </div>

      <footer class="drawer-foot">
        <div class="drawer-foot__main">
          <ElButton type="primary" @click="startFollow">写跟进</ElButton>
          <ElButton @click="startVisit">建拜访</ElButton>
          <ElButton
            v-if="canOpenAi"
            type="success"
            plain
            @click="aiAssistantVisible = true"
          >
            AI 助手
          </ElButton>
        </div>
        <ElButton
          v-if="entityType === 'account' && related.id"
          link
          type="primary"
          @click="openFull360"
        >
          完整客户360 →
        </ElButton>
      </footer>
    </div>

    <AiAssistantDrawer
      v-model="aiAssistantVisible"
      agent-key="crm"
      :business-type="aiBusinessType"
      :business-id="aiBusinessId"
      :client-id="aiClientId"
      :business-number="title"
      :title="`CRM助手 · ${title}`"
      @draft-applied="refreshAll"
    />
  </ElDrawer>
</template>

<style scoped>
.drawer-root {
  display: flex;
  flex-direction: column;
  height: 100%;
  margin: -20px;
  background: #f8fafc;
}

.drawer-hero {
  padding: 16px 20px 14px;
  background: #fff;
  border-bottom: 1px solid #e2e8f0;
}

.drawer-hero__top {
  display: flex;
  gap: 12px;
  align-items: flex-start;
  justify-content: space-between;
}

.drawer-hero__eyebrow {
  font-size: 12px;
  color: #94a3b8;
}

.drawer-hero__title {
  margin: 2px 0 0;
  font-size: 20px;
  font-weight: 700;
  line-height: 1.25;
  color: #0f172a;
}

.drawer-hero__sub {
  margin: 4px 0 0;
  font-size: 12px;
  line-height: 1.4;
  color: #64748b;
}

.drawer-hero__close {
  flex-shrink: 0;
  width: 28px;
  height: 28px;
  font-size: 13px;
  color: #64748b;
  cursor: pointer;
  background: #f8fafc;
  border: 1px solid #e2e8f0;
  border-radius: 8px;
}

.drawer-hero__tags {
  display: flex;
  flex-wrap: wrap;
  gap: 6px;
  margin-top: 10px;
}

.kpi-strip {
  display: grid;
  grid-template-columns: repeat(4, 1fr);
  gap: 6px;
  margin-top: 12px;
  padding: 8px;
  background: #f1f5f9;
  border-radius: 10px;
}

.kpi-strip.is-warn {
  background: #fff7ed;
}

.kpi {
  min-width: 0;
  padding: 4px 6px;
  text-align: center;
}

.kpi__l {
  display: block;
  font-size: 11px;
  color: #94a3b8;
}

.kpi__v {
  display: block;
  margin-top: 2px;
  overflow: hidden;
  font-size: 13px;
  font-weight: 700;
  color: #0f172a;
  text-overflow: ellipsis;
  white-space: nowrap;
}

.kpi__v.is-danger {
  color: #c2410c;
}

.credit-tip {
  margin-top: 8px;
  font-size: 12px;
  color: #c2410c;
}

.drawer-body {
  flex: 1;
  min-height: 0;
  padding: 0 20px 10px;
  overflow: auto;
}

.drawer-tabs :deep(.el-tabs__header) {
  margin: 6px 0 10px;
}

.drawer-tabs :deep(.el-tabs__nav-wrap::after) {
  height: 1px;
  background: #e2e8f0;
}

.drawer-tabs :deep(.el-tabs__item) {
  height: 36px;
  padding: 0 14px;
  font-size: 13px;
  line-height: 36px;
}

.drawer-tabs :deep(.el-tabs__item.is-active) {
  color: #1d4ed8;
  font-weight: 600;
}

.drawer-tabs :deep(.el-tabs__active-bar) {
  background: #1d4ed8;
}

.panel {
  overflow: hidden;
  background: #fff;
  border: 1px solid #e2e8f0;
  border-radius: 10px;
}

.panel__hd {
  display: flex;
  align-items: center;
  justify-content: space-between;
  padding: 10px 12px 0;
  font-size: 13px;
  font-weight: 600;
  color: #334155;
}

.panel__count {
  font-size: 12px;
  font-weight: 500;
  color: #94a3b8;
}

.panel-empty {
  padding: 16px 12px;
  font-size: 13px;
  color: #94a3b8;
  text-align: center;
}

.kv-grid {
  display: grid;
  grid-template-columns: 1fr 1fr 1fr;
  gap: 0;
}

.kv {
  display: flex;
  flex-direction: column;
  gap: 2px;
  padding: 12px 14px;
  border-right: 1px solid #f1f5f9;
  border-bottom: 1px solid #f1f5f9;
}

.kv:nth-child(3n) {
  border-right: none;
}

.kv__k {
  font-size: 11px;
  color: #94a3b8;
}

.kv__v {
  font-size: 13px;
  line-height: 1.35;
  color: #0f172a;
  word-break: break-all;
}

.stat-row {
  display: grid;
  grid-template-columns: repeat(4, 1fr);
  gap: 8px;
  margin-top: 10px;
}

.stat-chip {
  padding: 10px 4px;
  text-align: center;
  cursor: pointer;
  background: #fff;
  border: 1px solid #e2e8f0;
  border-radius: 10px;
}

.stat-chip:hover:not(.is-static) {
  border-color: #93c5fd;
}

.stat-chip.is-static {
  cursor: default;
}

.stat-chip__n {
  font-size: 18px;
  font-weight: 700;
  color: #0f172a;
}

.stat-chip__n.is-warn {
  color: #c2410c;
}

.stat-chip__l {
  margin-top: 1px;
  font-size: 11px;
  color: #64748b;
}

.feed,
.feed-list {
  display: flex;
  flex-direction: column;
}

.feed-row {
  display: flex;
  gap: 8px;
  align-items: center;
  padding: 8px 12px;
  border-bottom: 1px solid #f1f5f9;
}

.feed-row:last-child {
  border-bottom: none;
}

.feed-row__t {
  flex: 1;
  overflow: hidden;
  font-size: 13px;
  color: #334155;
  text-overflow: ellipsis;
  white-space: nowrap;
}

.feed-row__d {
  font-size: 11px;
  color: #94a3b8;
  white-space: nowrap;
}

.empty-hint {
  margin-top: 12px;
  padding: 14px;
  font-size: 13px;
  color: #94a3b8;
  text-align: center;
  background: #fff;
  border: 1px dashed #e2e8f0;
  border-radius: 10px;
}

.quick-form {
  margin-bottom: 10px;
  padding: 12px;
  background: #fff;
  border: 1px solid #bfdbfe;
  border-radius: 10px;
}

.quick-form__title {
  margin-bottom: 8px;
  font-size: 13px;
  font-weight: 600;
  color: #0f172a;
}

.form-grid {
  display: grid;
  grid-template-columns: 1fr 1fr;
  gap: 0 8px;
}

.quick-form__btns {
  display: flex;
  gap: 8px;
  justify-content: flex-end;
}

.act-card {
  padding: 10px 12px;
  margin-bottom: 8px;
  background: #fff;
  border: 1px solid #e2e8f0;
  border-radius: 10px;
}

.act-card__head {
  display: flex;
  gap: 8px;
  align-items: center;
  justify-content: space-between;
}

.act-card__title {
  font-size: 13px;
  font-weight: 600;
  color: #0f172a;
}

.act-card__time {
  font-size: 11px;
  color: #94a3b8;
  white-space: nowrap;
}

.act-card__body {
  margin-top: 4px;
  font-size: 12px;
  line-height: 1.5;
  color: #475569;
  white-space: pre-wrap;
}

.act-card__meta {
  display: flex;
  gap: 8px;
  align-items: center;
  margin-top: 6px;
  font-size: 12px;
  color: #94a3b8;
}

.act-card__ops {
  margin-top: 4px;
}

.biz-list {
  padding: 4px 0;
}

.biz-row {
  display: flex;
  gap: 10px;
  align-items: center;
  padding: 9px 12px;
  border-bottom: 1px solid #f1f5f9;
}

.biz-row:last-child {
  border-bottom: none;
}

.biz-row__main {
  flex: 1;
  min-width: 0;
}

.biz-row__name {
  display: block;
  overflow: hidden;
  font-size: 13px;
  font-weight: 600;
  color: #0f172a;
  text-overflow: ellipsis;
  white-space: nowrap;
}

.biz-row__sub {
  display: block;
  margin-top: 2px;
  font-size: 11px;
  color: #94a3b8;
}

.biz-row__amt {
  font-size: 13px;
  font-weight: 600;
  color: #334155;
  white-space: nowrap;
}

.tl {
  padding: 4px 0 8px;
}

.tl-row {
  display: flex;
  gap: 8px;
  align-items: flex-start;
  padding: 8px 12px;
  border-bottom: 1px solid #f1f5f9;
}

.tl-row:last-child {
  border-bottom: none;
}

.tl-row__main {
  flex: 1;
  min-width: 0;
}

.tl-row__t {
  font-size: 13px;
  line-height: 1.35;
  color: #334155;
}

.tl-row__d {
  margin-top: 2px;
  font-size: 11px;
  color: #94a3b8;
}

.tl-row__amt {
  font-size: 12px;
  font-weight: 600;
  color: #64748b;
  white-space: nowrap;
}

.drawer-foot {
  display: flex;
  gap: 8px;
  align-items: center;
  justify-content: space-between;
  padding: 12px 20px 14px;
  background: #fff;
  border-top: 1px solid #e2e8f0;
}

.drawer-foot__main {
  display: flex;
  gap: 8px;
}

.mt {
  margin-top: 10px;
}

.biz-layout {
  display: grid;
  grid-template-columns: 1.1fr 0.9fr;
  gap: 12px;
  align-items: start;
}

.biz-layout__right {
  position: sticky;
  top: 0;
  max-height: calc(100vh - 280px);
  overflow: auto;
}

.overview-layout {
  display: grid;
  grid-template-columns: 1.2fr 0.8fr;
  gap: 12px;
  align-items: start;
}

.overview-layout__main {
  display: flex;
  flex-direction: column;
  gap: 12px;
  min-width: 0;
}

.overview-layout .stat-row {
  margin-top: 0;
}

.people-grid {
  display: grid;
  grid-template-columns: 1fr 1fr;
  gap: 12px;
  align-items: start;
}

.panel__actions {
  display: flex;
  gap: 8px;
  align-items: center;
}

.people-list {
  padding: 4px 0 8px;
}

.people-row {
  display: flex;
  gap: 10px;
  align-items: flex-start;
  justify-content: space-between;
  padding: 10px 12px;
  border-bottom: 1px solid #f1f5f9;
}

.people-row:last-child {
  border-bottom: none;
}

.people-row__main {
  flex: 1;
  min-width: 0;
}

.people-row__name {
  font-size: 13px;
  font-weight: 600;
  color: #0f172a;
}

.people-row__sub {
  margin-top: 2px;
  font-size: 12px;
  color: #94a3b8;
}

.people-row__contact {
  max-width: 46%;
  font-size: 12px;
  line-height: 1.4;
  color: #334155;
  text-align: right;
  word-break: break-all;
}

.people-row__email {
  margin-top: 2px;
  color: #64748b;
}

.text-muted {
  color: #94a3b8;
}

.collab-tags {
  display: flex;
  flex-wrap: wrap;
  gap: 6px;
  padding: 10px 12px 14px;
}

.collab-edit {
  padding: 10px 12px 14px;
}

.collab-edit__tip {
  margin-top: 8px;
  font-size: 11px;
  color: #94a3b8;
}

.collab-edit__btns {
  display: flex;
  gap: 8px;
  justify-content: flex-end;
  margin-top: 10px;
}

@media (max-width: 900px) {
  .people-grid {
    grid-template-columns: 1fr;
  }
}
</style>
