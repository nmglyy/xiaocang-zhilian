<script lang="ts" setup>
import type { CrmFunnelReport, CrmReportSummary } from '#/api/core/crm';

import { computed, onMounted, ref } from 'vue';

import { Page } from '@vben/common-ui';

import {
  ElAlert,
  ElButton,
  ElCard,
  ElCol,
  ElMessage,
  ElOption,
  ElProgress,
  ElRow,
  ElSelect,
  ElStatistic,
  ElTable,
  ElTableColumn,
  ElTag,
} from 'element-plus';

import { getCrmFunnelReportApi, getCrmReportSummaryApi } from '#/api/core/crm';

defineOptions({ name: 'CrmReport' });

const loading = ref(false);
const days = ref(30);
const report = ref<CrmReportSummary | null>(null);
const funnelReport = ref<CrmFunnelReport | null>(null);

async function fetchReport() {
  try {
    loading.value = true;
    const [summary, funnel] = await Promise.all([
      getCrmReportSummaryApi(days.value),
      getCrmFunnelReportApi(days.value),
    ]);
    report.value = summary;
    funnelReport.value = funnel || summary.funnel_report || null;
  } catch {
    report.value = null;
    funnelReport.value = null;
    ElMessage.error('加载报表失败');
  } finally {
    loading.value = false;
  }
}

const process = computed(() => funnelReport.value?.process || []);
const metrics = computed(() => funnelReport.value?.metrics || []);
const dwellDist = computed(() => funnelReport.value?.dwell_distribution || []);
const velocity = computed(() => funnelReport.value?.velocity);
const health = computed(() => funnelReport.value?.health_signals || []);
const activity = computed(() => report.value?.activity);
const ticket = computed(() => report.value?.ticket);

const dwellMax = computed(() =>
  Math.max(1, ...dwellDist.value.map((d) => d.count || 0)),
);

function fmtMom(v?: number | null) {
  if (v === null || v === undefined) return '—';
  const sign = v > 0 ? '+' : '';
  return `${sign}${v}%`;
}

function momType(v?: number | null): 'success' | 'danger' | 'info' {
  if (v === null || v === undefined) return 'info';
  if (v > 0) return 'success';
  if (v < 0) return 'danger';
  return 'info';
}

function healthType(level: string): 'success' | 'warning' | 'error' | 'info' {
  if (level === 'ok') return 'success';
  if (level === 'warn') return 'warning';
  if (level === 'danger') return 'error';
  return 'info';
}

function money(v: number | string | undefined | null) {
  const n = Number(v || 0);
  return n.toLocaleString('zh-CN', { maximumFractionDigits: 2 });
}

onMounted(fetchReport);
</script>

<template>
  <Page auto-content-height>
    <div class="mb-4 flex flex-wrap items-center justify-between gap-3">
      <div>
        <div class="text-lg font-semibold text-gray-800">销售漏斗报告</div>
        <div class="mt-1 text-sm text-gray-500">
          同时观察规模、转化率、停留时间与商机质量 · 从线索到合同全流程视角
        </div>
      </div>
      <div class="flex items-center gap-3">
        <ElSelect v-model="days" style="width: 140px" @change="fetchReport">
          <ElOption :value="7" label="近 7 天" />
          <ElOption :value="30" label="近 30 天" />
          <ElOption :value="90" label="近 90 天" />
        </ElSelect>
        <ElButton type="primary" :loading="loading" @click="fetchReport">刷新</ElButton>
      </div>
    </div>

    <template v-if="funnelReport">
      <!-- 五段流程 -->
      <ElCard shadow="never" class="mb-4 process-card">
        <div class="process-row">
          <div v-for="(step, idx) in process" :key="step.key" class="process-item">
            <div class="process-seq">{{ step.seq }}</div>
            <div class="process-name">{{ step.name }}</div>
            <div class="process-meta">
              数量 {{ step.count }}
              <template v-if="step.conversion_rate != null">
                · 转化 {{ step.conversion_rate }}%
              </template>
            </div>
            <div v-if="idx < process.length - 1" class="process-arrow">→</div>
          </div>
        </div>
        <div v-if="funnelReport.contract_note" class="mt-3 text-xs text-gray-400">
          {{ funnelReport.contract_note }}
        </div>
      </ElCard>

      <ElRow :gutter="16" class="mb-4">
        <!-- 各阶段关键指标 -->
        <ElCol :xs="24" :lg="10" class="mb-4">
          <ElCard shadow="never" header="各阶段关键指标">
            <ElTable :data="metrics" size="small" stripe>
              <ElTableColumn prop="name" label="阶段" min-width="90" />
              <ElTableColumn prop="count" label="数量" width="70" align="right" />
              <ElTableColumn label="金额(万)" width="90" align="right">
                <template #default="{ row }">
                  {{ row.amount_wan ?? '—' }}
                </template>
              </ElTableColumn>
              <ElTableColumn label="转化率%" width="80" align="right">
                <template #default="{ row }">
                  {{ row.conversion_rate != null ? row.conversion_rate : '—' }}
                </template>
              </ElTableColumn>
              <ElTableColumn label="停留天" width="80" align="right">
                <template #default="{ row }">
                  {{ row.avg_dwell_days != null ? row.avg_dwell_days : '—' }}
                </template>
              </ElTableColumn>
              <ElTableColumn label="环比" width="90" align="right">
                <template #default="{ row }">
                  <ElTag size="small" :type="momType(row.mom_count_change)" effect="plain">
                    {{ fmtMom(row.mom_count_change) }}
                  </ElTag>
                </template>
              </ElTableColumn>
            </ElTable>
          </ElCard>
        </ElCol>

        <!-- 停留分布 -->
        <ElCol :xs="24" :lg="7" class="mb-4">
          <ElCard shadow="never" header="商机停留时间分布（当前阶段）">
            <div v-for="b in dwellDist" :key="b.key" class="dwell-row">
              <div class="dwell-label">
                <span>{{ b.label }}</span>
                <span class="dwell-count">{{ b.count }}</span>
              </div>
              <ElProgress
                :percentage="Math.round((b.count / dwellMax) * 100)"
                :stroke-width="12"
                :show-text="false"
                :color="
                  b.key === 'gt_90'
                    ? '#ef4444'
                    : b.key === '61_90'
                      ? '#f59e0b'
                      : b.key === '31_60'
                        ? '#3b82f6'
                        : '#10b981'
                "
              />
              <div class="dwell-hint">{{ b.hint }}</div>
            </div>
          </ElCard>
        </ElCol>

        <!-- 健康信号 -->
        <ElCol :xs="24" :lg="7" class="mb-4">
          <ElCard shadow="never" header="漏斗健康信号">
            <div class="health-list">
              <ElAlert
                v-for="h in health"
                :key="h.code"
                class="mb-2"
                :title="h.title"
                :type="healthType(h.level)"
                :description="h.detail"
                show-icon
                :closable="false"
              />
            </div>
          </ElCard>
        </ElCol>
      </ElRow>

      <ElRow :gutter="16" class="mb-4">
        <ElCol :xs="24" :md="14" class="mb-4">
          <ElCard shadow="never" header="销售速度公式">
            <div class="velocity-formula">
              {{ velocity?.formula }}
            </div>
            <ElRow :gutter="12" class="mt-3">
              <ElCol :span="6">
                <ElStatistic title="商机数量" :value="velocity?.opp_count || 0" />
              </ElCol>
              <ElCol :span="6">
                <div class="stat-label">平均客单价</div>
                <div class="stat-value">¥{{ money(velocity?.avg_deal_amount) }}</div>
              </ElCol>
              <ElCol :span="6">
                <ElStatistic
                  title="赢率 %"
                  :value="velocity?.win_rate || 0"
                  :precision="1"
                />
              </ElCol>
              <ElCol :span="6">
                <div class="stat-label">销售周期(天)</div>
                <div class="stat-value">
                  {{ velocity?.sales_cycle_days != null ? velocity.sales_cycle_days : '—' }}
                </div>
              </ElCol>
            </ElRow>
            <div class="mt-4 rounded bg-slate-50 px-4 py-3 text-sm">
              销售速度 =
              <strong class="text-base text-blue-600">
                {{ velocity?.value != null ? money(velocity.value) : '—' }}
              </strong>
              <span class="ml-2 text-gray-400">（元/天，管道兑现节奏）</span>
            </div>
          </ElCard>
        </ElCol>
        <ElCol :xs="24" :md="10" class="mb-4">
          <ElCard shadow="never" class="conclusion-card">
            <div class="conclusion-title">结论</div>
            <div class="conclusion-text">
              {{ funnelReport.conclusion }}
            </div>
            <div class="mt-4 text-xs text-gray-400">
              销售管理 · 业务运营 · 数据洞察
            </div>
          </ElCard>
        </ElCol>
      </ElRow>

      <!-- 原有人效/工单摘要 -->
      <ElRow v-if="activity && ticket" :gutter="16">
        <ElCol :xs="12" :sm="8" :md="6" class="mb-4">
          <ElCard shadow="never">
            <ElStatistic title="跟进/拜访" :value="activity.follow_or_visit || 0" />
          </ElCard>
        </ElCol>
        <ElCol :xs="12" :sm="8" :md="6" class="mb-4">
          <ElCard shadow="never">
            <ElStatistic title="完成任务" :value="activity.task_done || 0" />
          </ElCard>
        </ElCol>
        <ElCol :xs="12" :sm="8" :md="6" class="mb-4">
          <ElCard shadow="never">
            <ElStatistic title="逾期待办" :value="activity.overdue_open || 0" />
          </ElCard>
        </ElCol>
        <ElCol :xs="12" :sm="8" :md="6" class="mb-4">
          <ElCard shadow="never">
            <ElStatistic title="工单量" :value="ticket.total || 0" />
          </ElCard>
        </ElCol>
      </ElRow>
    </template>
  </Page>
</template>

<style scoped>
.process-card :deep(.el-card__body) {
  padding-top: 20px;
  padding-bottom: 16px;
}
.process-row {
  display: flex;
  flex-wrap: wrap;
  gap: 8px;
  align-items: stretch;
  justify-content: space-between;
}
.process-item {
  position: relative;
  flex: 1 1 140px;
  min-width: 120px;
  padding: 12px 14px;
  background: linear-gradient(180deg, #f8fafc 0%, #fff 100%);
  border: 1px solid #e2e8f0;
  border-radius: 10px;
}
.process-seq {
  font-size: 12px;
  font-weight: 600;
  color: #64748b;
}
.process-name {
  margin-top: 4px;
  font-size: 16px;
  font-weight: 600;
  color: #0f172a;
}
.process-meta {
  margin-top: 6px;
  font-size: 12px;
  color: #64748b;
}
.process-arrow {
  position: absolute;
  top: 50%;
  right: -14px;
  z-index: 1;
  display: none;
  color: #94a3b8;
  transform: translateY(-50%);
}
@media (min-width: 1100px) {
  .process-arrow {
    display: block;
  }
}
.dwell-row {
  margin-bottom: 14px;
}
.dwell-label {
  display: flex;
  justify-content: space-between;
  margin-bottom: 4px;
  font-size: 13px;
  color: #334155;
}
.dwell-count {
  font-weight: 600;
}
.dwell-hint {
  margin-top: 2px;
  font-size: 11px;
  color: #94a3b8;
}
.health-list :deep(.el-alert) {
  align-items: flex-start;
}
.velocity-formula {
  font-size: 14px;
  font-weight: 500;
  color: #334155;
}
.stat-label {
  font-size: 12px;
  color: #909399;
}
.stat-value {
  margin-top: 4px;
  font-size: 20px;
  font-weight: 600;
  color: #303133;
}
.conclusion-card {
  height: 100%;
  background: linear-gradient(145deg, #0f172a 0%, #1e293b 55%, #334155 100%);
  border: none;
}
.conclusion-card :deep(.el-card__body) {
  color: #e2e8f0;
}
.conclusion-title {
  margin-bottom: 10px;
  font-size: 13px;
  letter-spacing: 0.08em;
  color: #94a3b8;
  text-transform: uppercase;
}
.conclusion-text {
  font-size: 16px;
  line-height: 1.7;
  color: #f8fafc;
}
</style>
