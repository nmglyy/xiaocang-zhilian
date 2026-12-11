<script lang="ts" setup>
import type {
  ProjectAlert,
  ProjectPortfolio,
  ProjectPortfolioTrend,
  ProjectResourceLoad,
} from '#/api/core/erp-project';
import type { CockpitFilters } from './types';

import { computed, onMounted, onUnmounted, reactive, ref, watch } from 'vue';
import { useRouter } from 'vue-router';

import { Page } from '@vben/common-ui';

import {
  ElButton,
  ElInputNumber,
  ElMessage,
  ElOption,
  ElSelect,
} from 'element-plus';

import {
  getProjectPortfolioApi,
  getProjectPortfolioTrendApi,
  getProjectResourceLoadApi,
  scanProjectAlertsApi,
  updateProjectAlertStatusApi,
} from '#/api/core/erp-project';

import AlertPanel from './components/AlertPanel.vue';
import HealthScatter from './components/HealthScatter.vue';
import KpiStrip from './components/KpiStrip.vue';
import ProjectTable from './components/ProjectTable.vue';
import ResourceLoadChart from './components/ResourceLoadChart.vue';
import StatusDonut from './components/StatusDonut.vue';
import TrendChart from './components/TrendChart.vue';
import { DEFAULT_FILTERS, healthLevel } from './types';
import { formatMoney } from './use-cockpit-charts';

defineOptions({ name: 'ErpProjectCockpit' });

const REFRESH_OPTIONS = [
  { value: 0, label: '手动刷新' },
  { value: 30, label: '30 秒' },
  { value: 60, label: '1 分钟' },
  { value: 300, label: '5 分钟' },
];

const router = useRouter();
const loading = ref(false);
const scanning = ref(false);
const data = ref<ProjectPortfolio | null>(null);
const trend = ref<ProjectPortfolioTrend | null>(null);
const resourceLoad = ref<ProjectResourceLoad | null>(null);
const filters = reactive<CockpitFilters>({ ...DEFAULT_FILTERS });
const resYear = ref(new Date().getFullYear());
const resMonth = ref<number | undefined>(undefined);
const refreshSeconds = ref(0);
const updatedAt = ref('');
const alertBox = ref<HTMLElement | null>(null);

let timer: ReturnType<typeof setInterval> | null = null;

const projects = computed(() => data.value?.projects || []);
const alerts = computed<ProjectAlert[]>(() => data.value?.alerts || []);

const filteredProjects = computed(() => {
  const keyword = filters.keyword.trim().toLowerCase();
  return projects.value.filter((row) => {
    if (filters.status !== 'all' && row.status !== filters.status) return false;
    if (filters.health !== 'all' && healthLevel(row.health) !== filters.health) {
      return false;
    }
    if (!keyword) return true;
    return [row.code, row.name, row.client_name]
      .filter(Boolean)
      .some((text) => String(text).toLowerCase().includes(keyword));
  });
});

async function loadResources() {
  try {
    resourceLoad.value = await getProjectResourceLoadApi({
      year: resYear.value || undefined,
      month: resMonth.value || undefined,
    });
  } catch (error) {
    console.error('加载资源负载失败', error);
    resourceLoad.value = null;
  }
}

async function loadTrend() {
  try {
    trend.value = await getProjectPortfolioTrendApi({ months: 12 });
  } catch (error) {
    // 趋势接口失败只降级图表，不影响 KPI 与表格
    console.error('加载月度趋势失败', error);
    trend.value = null;
  }
}

async function load() {
  loading.value = true;
  try {
    const [portfolio] = await Promise.all([
      getProjectPortfolioApi(),
      loadTrend(),
      loadResources(),
    ]);
    data.value = portfolio;
    updatedAt.value = new Date().toLocaleTimeString('zh-CN', { hour12: false });
  } catch (error) {
    console.error('加载驾驶舱失败', error);
    ElMessage.error('加载驾驶舱失败');
  } finally {
    loading.value = false;
  }
}

async function scan() {
  scanning.value = true;
  try {
    const res = await scanProjectAlertsApi();
    ElMessage.success(`已扫描 ${res.scanned} 个项目，刷新预警 ${res.upserted} 条`);
    await load();
  } catch (error: any) {
    ElMessage.error(error?.message || '扫描失败');
  } finally {
    scanning.value = false;
  }
}

async function setAlertStatus(row: ProjectAlert, status: string, tip: string) {
  if (!row.id) return;
  await updateProjectAlertStatusApi(row.id, status);
  ElMessage.success(tip);
  await load();
}

const ack = (row: ProjectAlert) => setAlertStatus(row, 'acked', '已确认');
const closeAlert = (row: ProjectAlert) => setAlertStatus(row, 'closed', '已关闭');

function openProject(id: string) {
  router.push({ path: '/project/detail', query: { id } });
}

function focusAlerts() {
  alertBox.value?.scrollIntoView({ behavior: 'smooth', block: 'start' });
}

function toggleHealth() {
  filters.health = filters.health === 'danger' ? 'all' : 'danger';
}

function selectStatus(status: string) {
  filters.status = filters.status === status ? 'all' : status;
}

function applyFilters(next: CockpitFilters) {
  Object.assign(filters, next);
}

function stopTimer() {
  if (timer) {
    clearInterval(timer);
    timer = null;
  }
}

function startTimer() {
  stopTimer();
  if (refreshSeconds.value <= 0) return;
  timer = setInterval(() => {
    if (document.visibilityState === 'visible') load();
  }, refreshSeconds.value * 1000);
}

function onVisibilityChange() {
  if (document.visibilityState === 'hidden') {
    stopTimer();
  } else {
    startTimer();
  }
}

watch(refreshSeconds, startTimer);

onMounted(() => {
  load();
  document.addEventListener('visibilitychange', onVisibilityChange);
});

onUnmounted(() => {
  stopTimer();
  document.removeEventListener('visibilitychange', onVisibilityChange);
});
</script>

<template>
  <Page auto-content-height>
    <div class="relative">
      <div
        class="pointer-events-none absolute inset-x-0 top-0 -z-10 h-40 bg-[radial-gradient(60%_100%_at_50%_0%,rgba(79,107,255,0.14),transparent_70%)]"
      ></div>

      <div class="mb-3 flex flex-wrap items-center justify-between gap-3">
        <div>
          <div class="flex items-center gap-2">
            <span
              class="h-4 w-1 rounded-full bg-gradient-to-b from-[#4f6bff] to-[#22d3ee]"
            ></span>
            <h1 class="text-lg font-semibold tracking-tight">项目组合驾驶舱</h1>
            <span
              class="rounded-full border border-[#4f6bff]/30 bg-[#4f6bff]/10 px-2 py-0.5 text-[11px] text-[#4f6bff]"
            >
              {{ trend?.range_start || '--' }} ~ {{ trend?.range_end || '--' }}
            </span>
          </div>
          <p class="mt-1 text-xs text-muted-foreground">
            组合健康、预算执行与资源负载一屏概览
            <span v-if="updatedAt">· 更新于 {{ updatedAt }}</span>
          </p>
        </div>
        <div class="flex flex-wrap items-center gap-2">
          <div class="flex items-center gap-1.5 text-xs text-muted-foreground">
            <span
              class="h-1.5 w-1.5 rounded-full"
              :class="refreshSeconds > 0 ? 'animate-pulse bg-emerald-500' : 'bg-slate-400'"
            ></span>
            自动刷新
          </div>
          <ElSelect v-model="refreshSeconds" size="small" class="w-[108px]">
            <ElOption
              v-for="opt in REFRESH_OPTIONS"
              :key="opt.value"
              :label="opt.label"
              :value="opt.value"
            />
          </ElSelect>
          <ElButton :loading="scanning" type="primary" @click="scan">
            扫描预警
          </ElButton>
          <ElButton :loading="loading" @click="load">刷新</ElButton>
        </div>
      </div>

      <KpiStrip
        :summary="data?.summary"
        :health-filter="filters.health"
        class="mb-4"
        @focus-alerts="focusAlerts"
        @toggle-health="toggleHealth"
      />

      <div class="mb-4 grid grid-cols-1 gap-3 xl:grid-cols-12">
        <div
          class="rounded-xl border border-border bg-card p-4 shadow-sm xl:col-span-8"
        >
          <div class="mb-2 flex items-center justify-between">
            <div class="text-sm font-medium">收入 · 成本 · 费用趋势</div>
            <div class="text-[11px] text-muted-foreground">
              预算 {{ formatMoney(trend?.budget_expenditure_total) }} 元 ·
              执行率 {{ Number(trend?.spend_rate || 0).toFixed(1) }}%
            </div>
          </div>
          <TrendChart :trend="trend" :loading="loading" />
        </div>
        <div
          class="rounded-xl border border-border bg-card p-4 shadow-sm xl:col-span-4"
        >
          <div class="mb-2 flex items-center justify-between">
            <div class="text-sm font-medium">项目状态分布</div>
            <span class="text-[11px] text-muted-foreground">点击扇区筛选</span>
          </div>
          <StatusDonut
            :status-counts="data?.summary?.status_counts || {}"
            :active-status="filters.status"
            @select="selectStatus"
          />
        </div>
      </div>

      <div class="mb-4 grid grid-cols-1 gap-3 xl:grid-cols-12">
        <div
          class="rounded-xl border border-border bg-card p-4 shadow-sm xl:col-span-7"
        >
          <div class="mb-2 flex items-center justify-between">
            <div class="text-sm font-medium">进度 × 健康度分布</div>
            <span class="text-[11px] text-muted-foreground">
              气泡大小 = 开放预警数，点击进入项目
            </span>
          </div>
          <HealthScatter :projects="projects" @open="openProject" />
        </div>
        <div
          class="rounded-xl border border-border bg-card p-4 shadow-sm xl:col-span-5"
        >
          <div class="mb-2 flex flex-wrap items-center justify-between gap-2">
            <div class="text-sm font-medium">
              资源负载
              <span class="ml-1 text-[11px] font-normal text-muted-foreground">
                超载 {{ resourceLoad?.summary?.overload_count || 0 }} 人
              </span>
            </div>
            <div class="flex items-center gap-1">
              <ElInputNumber
                v-model="resYear"
                :min="2000"
                :max="2100"
                size="small"
                controls-position="right"
                class="!w-[86px]"
              />
              <ElInputNumber
                v-model="resMonth"
                :min="1"
                :max="12"
                size="small"
                controls-position="right"
                placeholder="月"
                class="!w-[74px]"
              />
              <ElButton size="small" @click="loadResources">查询</ElButton>
            </div>
          </div>
          <ResourceLoadChart :people="resourceLoad?.people || []" />
        </div>
      </div>

      <div
        ref="alertBox"
        class="mb-4 rounded-xl border border-border bg-card p-4 shadow-sm"
      >
        <div class="mb-2 flex items-center justify-between">
          <div class="text-sm font-medium">预警中心</div>
          <span class="text-[11px] text-muted-foreground">
            严重预警会在列表中显示红色竖条
          </span>
        </div>
        <AlertPanel
          :alerts="alerts"
          @ack="ack"
          @close-alert="closeAlert"
          @open="openProject"
        />
      </div>

      <div class="rounded-xl border border-border bg-card p-4 shadow-sm">
        <div class="mb-2 flex items-center justify-between">
          <div class="text-sm font-medium">项目健康度</div>
          <span class="text-[11px] text-muted-foreground">
            进度条超过 100% 会标红，健康分阈值 80 / 60
          </span>
        </div>
        <ProjectTable
          :projects="filteredProjects"
          :total="projects.length"
          :filters="filters"
          :loading="loading"
          @open="openProject"
          @update:filters="applyFilters"
        />
      </div>
    </div>
  </Page>
</template>
