<script lang="ts" setup>
import type { CrmDashboard } from '#/api/core/crm';

import { computed, onMounted, ref } from 'vue';

import { Page } from '@vben/common-ui';

import {
  ElButton,
  ElCard,
  ElCol,
  ElMessage,
  ElOption,
  ElProgress,
  ElRow,
  ElSelect,
  ElTabPane,
  ElTabs,
  ElTable,
  ElTableColumn,
  ElTag,
} from 'element-plus';

import { getCrmDashboardApi } from '#/api/core/crm';

defineOptions({ name: 'CrmDashboard' });

const loading = ref(false);
const days = ref(30);
const data = ref<CrmDashboard | null>(null);

async function fetchDashboard() {
  try {
    loading.value = true;
    data.value = await getCrmDashboardApi(days.value);
  } catch {
    data.value = null;
    ElMessage.error('加载驾驶舱失败');
  } finally {
    loading.value = false;
  }
}

function num(v: unknown) {
  const n = Number(v ?? 0);
  return Number.isFinite(n) ? n : 0;
}

function money(v: unknown) {
  return num(v).toLocaleString('zh-CN', {
    minimumFractionDigits: 2,
    maximumFractionDigits: 2,
  });
}

const kpiItems = computed(() => {
  const d = data.value;
  if (!d?.funnel || !d?.ticket || !d?.activity) return [];
  return [
    {
      label: '线索',
      value: String(d.funnel.leads?.total ?? 0),
      hint: `转化 ${num(d.funnel.leads?.convert_rate).toFixed(1)}%`,
    },
    {
      label: '赢单金额',
      value: money(d.funnel.won_amount),
      hint: `赢单率 ${num(d.funnel.win_rate).toFixed(1)}%`,
    },
    {
      label: '新增客户',
      value: String(d.customer?.new || 0),
      hint: `活跃 ${d.customer?.active || 0}`,
    },
    {
      label: '公海在池',
      value: String(d.customer?.pool_public || 0),
      hint: `领取 ${d.customer?.pool_claimed || 0}`,
    },
    {
      label: '工单量',
      value: String(d.ticket.total ?? 0),
      hint: `结案率 ${num(d.ticket.on_time_rate).toFixed(1)}%`,
    },
    {
      label: 'SLA 超时',
      value: String(d.ticket.sla_breach_open ?? 0),
      hint: `退换 ${num(d.service?.return_ratio).toFixed(1)}%`,
    },
    {
      label: '跟进/拜访',
      value: String(d.activity.follow_or_visit ?? 0),
      hint: `逾期 ${d.activity.overdue_open ?? 0}`,
    },
    {
      label: '企微已绑',
      value: String(d.wecom?.bound_accounts || 0),
      hint: `周期线索 ${d.wecom?.leads_period || 0}`,
    },
    {
      label: '催收待办',
      value: String(d.collection?.open_tasks || 0),
      hint: `完成率 ${num(d.collection?.done_rate).toFixed(1)}%`,
    },
    {
      label: '欠款客户',
      value: String(d.collection?.ar_clients || 0),
      hint: `本期结案 ${d.collection?.done_period || 0}`,
    },
  ];
});

const lifecycleRows = computed(() => {
  const s = data.value?.customer?.by_stage;
  const rows = [
    { name: '潜客', count: s?.prospect || 0, color: '#909399' },
    { name: '意向', count: s?.intent || 0, color: '#409eff' },
    { name: '成交', count: s?.won || 0, color: '#67c23a' },
    { name: '沉睡', count: s?.dormant || 0, color: '#e6a23c' },
    { name: '流失', count: s?.lost || 0, color: '#f56c6c' },
  ];
  const max = Math.max(...rows.map((r) => r.count), 1);
  return rows.map((r) => ({ ...r, pct: Math.round((r.count / max) * 100) }));
});

const funnelRows = computed(() => {
  const stages = data.value?.funnel?.stages || [];
  const max = Math.max(...stages.map((s) => num(s.count)), 1);
  return stages.map((s) => ({
    ...s,
    pct: Math.round((num(s.count) / max) * 100),
    amountText: money(s.amount),
  }));
});

const gapErp = computed(() => num(data.value?.reconcile?.gap_crm_vs_erp));
const gapPos = computed(() => num(data.value?.reconcile?.gap_crm_vs_pos));

onMounted(fetchDashboard);
</script>

<template>
  <Page
    title="主管驾驶舱"
    description="漏斗 · 客户 · 售后 · 企微 · CRM 赢单 vs ERP/POS 对账"
    auto-content-height
  >
    <div class="dash">
      <div class="dash-toolbar">
        <ElSelect v-model="days" style="width: 140px" @change="fetchDashboard">
          <ElOption :value="7" label="近 7 天" />
          <ElOption :value="30" label="近 30 天" />
          <ElOption :value="90" label="近 90 天" />
        </ElSelect>
        <ElButton type="primary" :loading="loading" @click="fetchDashboard">刷新</ElButton>
        <span v-if="data?.reconcile?.since_date" class="dash-toolbar__meta">
          统计自 {{ data.reconcile.since_date }}
        </span>
      </div>

      <template v-if="data?.funnel && data?.activity && data?.ticket">
        <!-- KPI 满宽网格 -->
        <div class="kpi-grid">
          <div v-for="item in kpiItems" :key="item.label" class="kpi-card">
            <div class="kpi-card__label">{{ item.label }}</div>
            <div class="kpi-card__value">{{ item.value }}</div>
            <div class="kpi-card__hint">{{ item.hint }}</div>
          </div>
        </div>

        <ElTabs class="mb-4">
          <ElTabPane label="人效">
            <div class="mb-3 text-sm text-gray-500">
              加权管道 ¥{{ money(data.performance?.weighted_pipeline) }}
              · 达成率按本月目标 × 统计天数/30
            </div>
            <ElTable :data="data.performance?.people || []" size="small" stripe empty-text="暂无人员数据">
              <ElTableColumn prop="owner_name" label="负责人" min-width="100" />
              <ElTableColumn prop="follow_count" label="跟进" width="70" align="right" />
              <ElTableColumn prop="won_count" label="赢单" width="70" align="right" />
              <ElTableColumn label="赢单金额" width="120" align="right">
                <template #default="{ row }">¥{{ money(row.won_amount) }}</template>
              </ElTableColumn>
              <ElTableColumn label="加权管道" width="120" align="right">
                <template #default="{ row }">¥{{ money(row.weighted_pipeline) }}</template>
              </ElTableColumn>
              <ElTableColumn label="本月目标" width="120" align="right">
                <template #default="{ row }">¥{{ money(row.month_target) }}</template>
              </ElTableColumn>
              <ElTableColumn label="达成%" width="80" align="right">
                <template #default="{ row }">{{ num(row.achieve_rate).toFixed(1) }}</template>
              </ElTableColumn>
            </ElTable>
            <div class="mt-4 grid grid-cols-1 gap-4 lg:grid-cols-2">
              <ElTable :data="data.performance?.stage_dwell || []" size="small" empty-text="暂无停留数据">
                <ElTableColumn prop="name" label="阶段停留" />
                <ElTableColumn prop="avg_days" label="均天" width="80" align="right" />
                <ElTableColumn prop="sample" label="样本" width="70" align="right" />
              </ElTable>
              <ElTable :data="data.performance?.lost_reasons || []" size="small" empty-text="暂无输单">
                <ElTableColumn prop="name" label="输单原因" />
                <ElTableColumn prop="count" label="次数" width="80" align="right" />
              </ElTable>
            </div>
          </ElTabPane>
          <ElTabPane label="漏斗">
            <div class="text-sm text-gray-500">漏斗与生命周期见下方卡片。</div>
          </ElTabPane>
          <ElTabPane label="企微">
            <div class="text-sm text-gray-500">
              已绑 {{ data.wecom?.bound_accounts || 0 }} · 周期线索 {{ data.wecom?.leads_period || 0 }}
              · 活码明细见下方「企微活码获客」。
            </div>
          </ElTabPane>
        </ElTabs>

        <!-- 经营对账 -->
        <ElCard shadow="never" class="section-card">
          <template #header>
            <div class="section-head">
              <span>经营对账</span>
              <span class="section-head__sub">口径不同，仅作参考</span>
            </div>
          </template>
          <ElRow :gutter="12">
            <ElCol :xs="24" :sm="8">
              <div class="recon-item">
                <div class="recon-item__label">CRM 赢单金额</div>
                <div class="recon-item__value">¥ {{ money(data.reconcile?.crm_won_amount) }}</div>
                <div class="recon-item__meta">单数 {{ data.reconcile?.crm_won_count || 0 }}</div>
              </div>
            </ElCol>
            <ElCol :xs="24" :sm="8">
              <div class="recon-item">
                <div class="recon-item__label">ERP 销售额</div>
                <div class="recon-item__value">¥ {{ money(data.reconcile?.erp_sales_amount) }}</div>
                <div class="recon-item__meta">
                  单数 {{ data.reconcile?.erp_sales_count || 0 }}
                  <ElTag
                    size="small"
                    class="ml-1"
                    :type="gapErp === 0 ? 'info' : gapErp > 0 ? 'warning' : 'success'"
                  >
                    差额 {{ money(gapErp) }}
                  </ElTag>
                </div>
              </div>
            </ElCol>
            <ElCol :xs="24" :sm="8">
              <div class="recon-item">
                <div class="recon-item__label">POS 销售额</div>
                <div class="recon-item__value">¥ {{ money(data.reconcile?.pos_sales_amount) }}</div>
                <div class="recon-item__meta">
                  单数 {{ data.reconcile?.pos_sales_count || 0 }}
                  <ElTag
                    size="small"
                    class="ml-1"
                    :type="gapPos === 0 ? 'info' : gapPos > 0 ? 'warning' : 'success'"
                  >
                    差额 {{ money(gapPos) }}
                  </ElTag>
                </div>
              </div>
            </ElCol>
          </ElRow>
        </ElCard>

        <!-- 漏斗 + 生命周期 -->
        <ElRow :gutter="16" class="section-row">
          <ElCol :xs="24" :lg="12">
            <ElCard shadow="never" class="section-card fill-h">
              <template #header>
                <div class="section-head">
                  <span>商机漏斗</span>
                  <span class="section-head__sub">
                    赢单 ¥{{ money(data.funnel?.won_amount) }} · 输单
                    {{ data.funnel?.lost_count || 0 }}
                  </span>
                </div>
              </template>
              <div v-if="funnelRows.length" class="bar-list">
                <div v-for="row in funnelRows" :key="row.stage_id || row.code" class="bar-row">
                  <div class="bar-row__top">
                    <span class="bar-row__name">
                      {{ row.name }}
                      <ElTag v-if="row.is_won" size="small" type="success">赢</ElTag>
                      <ElTag v-else-if="row.is_lost" size="small" type="danger">输</ElTag>
                    </span>
                    <span class="bar-row__num">{{ row.count }} · ¥{{ row.amountText }}</span>
                  </div>
                  <ElProgress
                    :percentage="row.pct"
                    :stroke-width="10"
                    :show-text="false"
                    :color="row.is_won ? '#67c23a' : row.is_lost ? '#f56c6c' : '#409eff'"
                  />
                </div>
              </div>
              <div v-else class="empty-hint">暂无商机阶段数据</div>
            </ElCard>
          </ElCol>
          <ElCol :xs="24" :lg="12">
            <ElCard shadow="never" class="section-card fill-h">
              <template #header>
                <div class="section-head">
                  <span>客户生命周期</span>
                  <span class="section-head__sub">
                    公海进入 {{ data.customer?.pool_entered || 0 }} · 领取
                    {{ data.customer?.pool_claimed || 0 }}
                  </span>
                </div>
              </template>
              <div class="bar-list">
                <div v-for="row in lifecycleRows" :key="row.name" class="bar-row">
                  <div class="bar-row__top">
                    <span class="bar-row__name">{{ row.name }}</span>
                    <span class="bar-row__num">{{ row.count }}</span>
                  </div>
                  <ElProgress
                    :percentage="row.pct"
                    :stroke-width="10"
                    :show-text="false"
                    :color="row.color"
                  />
                </div>
              </div>
            </ElCard>
          </ElCol>
        </ElRow>

        <!-- 人效 + 企微 -->
        <ElRow :gutter="16" class="section-row">
          <ElCol :xs="24" :lg="12">
            <ElCard shadow="never" class="section-card fill-h">
              <template #header>
                <div class="section-head">
                  <span>工程师人效</span>
                  <span class="section-head__sub">
                    上门 {{ data.service?.visit_tickets || 0 }} · 备件
                    {{ data.service?.parts_tickets || 0 }}
                  </span>
                </div>
              </template>
              <ElTable
                :data="data.service?.engineer_stats || []"
                size="small"
                stripe
                empty-text="暂无上门工单"
              >
                <ElTableColumn prop="assignee_name" label="工程师" min-width="100" />
                <ElTableColumn prop="total" label="工单" width="72" align="right" />
                <ElTableColumn prop="closed" label="结案" width="72" align="right" />
              </ElTable>
            </ElCard>
          </ElCol>
          <ElCol :xs="24" :lg="12">
            <ElCard shadow="never" class="section-card fill-h">
              <template #header>
                <div class="section-head">
                  <span>企微活码获客</span>
                  <span class="section-head__sub">
                    已绑 {{ data.wecom?.bound_accounts || 0 }} · 周期线索
                    {{ data.wecom?.leads_period || 0 }}
                  </span>
                </div>
              </template>
              <ElTable
                :data="data.wecom?.contact_ways || []"
                size="small"
                stripe
                max-height="280"
                empty-text="暂无活码"
              >
                <ElTableColumn prop="name" label="活码" min-width="110" />
                <ElTableColumn prop="code" label="编码" width="100" />
                <ElTableColumn prop="lead_count" label="累计获客" width="90" align="right" />
                <ElTableColumn label="状态" width="64" align="center">
                  <template #default="{ row }">
                    <ElTag size="small" :type="row.is_active ? 'success' : 'info'">
                      {{ row.is_active ? '启' : '停' }}
                    </ElTag>
                  </template>
                </ElTableColumn>
              </ElTable>
            </ElCard>
          </ElCol>
        </ElRow>

        <!-- 跟进 TOP + 工单类型 -->
        <ElRow :gutter="16" class="section-row">
          <ElCol :xs="24" :lg="12">
            <ElCard shadow="never" class="section-card fill-h">
              <template #header>
                <div class="section-head"><span>人效跟进 TOP</span></div>
              </template>
              <ElTable
                :data="data.activity?.by_owner || []"
                size="small"
                stripe
                empty-text="暂无跟进数据"
              >
                <ElTableColumn prop="owner_name" label="负责人" min-width="120" />
                <ElTableColumn prop="count" label="活动数" width="90" align="right" />
              </ElTable>
            </ElCard>
          </ElCol>
          <ElCol :xs="24" :lg="12">
            <ElCard shadow="never" class="section-card fill-h">
              <template #header>
                <div class="section-head"><span>工单按类型</span></div>
              </template>
              <ElTable
                :data="data.ticket?.by_type || []"
                size="small"
                stripe
                empty-text="暂无工单"
              >
                <ElTableColumn prop="ticket_type" label="类型" min-width="120" />
                <ElTableColumn prop="count" label="数量" width="90" align="right" />
              </ElTable>
            </ElCard>
          </ElCol>
        </ElRow>
      </template>
    </div>
  </Page>
</template>

<style scoped>
.dash {
  display: flex;
  flex-direction: column;
  gap: 16px;
}

.dash-toolbar {
  display: flex;
  flex-wrap: wrap;
  align-items: center;
  gap: 12px;
}

.dash-toolbar__meta {
  margin-left: auto;
  font-size: 12px;
  color: var(--el-text-color-secondary);
}

.kpi-grid {
  display: grid;
  grid-template-columns: repeat(4, minmax(0, 1fr));
  gap: 12px;
}

@media (max-width: 1200px) {
  .kpi-grid {
    grid-template-columns: repeat(2, minmax(0, 1fr));
  }
}

@media (max-width: 640px) {
  .kpi-grid {
    grid-template-columns: repeat(2, minmax(0, 1fr));
  }

  .dash-toolbar__meta {
    margin-left: 0;
    width: 100%;
  }
}

.kpi-card {
  padding: 14px 16px;
  background: var(--el-bg-color);
  border: 1px solid var(--el-border-color-lighter);
  border-radius: 8px;
  min-height: 88px;
}

.kpi-card__label {
  font-size: 13px;
  color: var(--el-text-color-secondary);
  line-height: 1.2;
}

.kpi-card__value {
  margin-top: 8px;
  font-size: 22px;
  font-weight: 600;
  line-height: 1.2;
  color: var(--el-text-color-primary);
  word-break: break-all;
}

.kpi-card__hint {
  margin-top: 6px;
  font-size: 12px;
  color: var(--el-text-color-placeholder);
}

.section-card {
  margin-bottom: 0;
}

.section-row {
  margin-left: 0 !important;
  margin-right: 0 !important;
}

.section-row > .el-col {
  margin-bottom: 16px;
}

.fill-h {
  height: 100%;
}

.section-head {
  display: flex;
  flex-wrap: wrap;
  align-items: baseline;
  gap: 8px 12px;
  font-weight: 600;
}

.section-head__sub {
  font-size: 12px;
  font-weight: 400;
  color: var(--el-text-color-secondary);
}

.recon-item {
  padding: 8px 4px 4px;
}

.recon-item__label {
  font-size: 13px;
  color: var(--el-text-color-secondary);
}

.recon-item__value {
  margin-top: 6px;
  font-size: 20px;
  font-weight: 600;
  line-height: 1.3;
}

.recon-item__meta {
  margin-top: 6px;
  display: flex;
  flex-wrap: wrap;
  align-items: center;
  gap: 4px;
  font-size: 12px;
  color: var(--el-text-color-placeholder);
}

.bar-list {
  display: flex;
  flex-direction: column;
  gap: 14px;
}

.bar-row__top {
  display: flex;
  justify-content: space-between;
  align-items: center;
  gap: 12px;
  margin-bottom: 6px;
  font-size: 13px;
}

.bar-row__name {
  display: inline-flex;
  align-items: center;
  gap: 6px;
  color: var(--el-text-color-primary);
}

.bar-row__num {
  color: var(--el-text-color-secondary);
  white-space: nowrap;
}

.empty-hint {
  padding: 24px 0;
  text-align: center;
  color: var(--el-text-color-placeholder);
  font-size: 13px;
}
</style>
