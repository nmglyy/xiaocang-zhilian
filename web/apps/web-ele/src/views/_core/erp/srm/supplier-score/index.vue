<script lang="ts" setup>
import type { ScoreCard, ScoreRankRow } from '#/api/core/erp-srm';

import { onMounted, ref } from 'vue';

import { Page } from '@vben/common-ui';

import {
  ElAlert,
  ElButton,
  ElDialog,
  ElInput,
  ElMessage,
  ElTable,
  ElTableColumn,
  ElTag,
} from 'element-plus';

import {
  getScoreRankingApi,
  getSupplierScoreApi,
  applySuggestedGradesApi,
  refreshSupplierScoresApi,
} from '#/api/core/erp-srm';

defineOptions({ name: 'ErpSrmSupplierScore' });

const rows = ref<ScoreRankRow[]>([]);
const loading = ref(false);
const period = ref('');
const refreshing = ref(false);

const detailVisible = ref(false);
const detailTitle = ref('');
const cards = ref<ScoreCard[]>([]);
const detail = ref<any>({});

const gradeType = (g?: null | string) =>
  g === 'A' ? 'success' : g === 'B' ? 'primary' : g === 'C' ? 'warning' : 'danger';

/** 兼容 {items} 与历史 {code,data:{items}} 两种包体 */
function unwrap<T extends Record<string, any>>(res: any): T {
  if (res && typeof res === 'object' && res.data && typeof res.data === 'object') {
    // response_success 包体：业务字段在 data 里
    if ('code' in res && (res.data.items !== undefined || res.data.refreshed !== undefined || res.data.applied_count !== undefined || res.data.cards !== undefined)) {
      return res.data as T;
    }
  }
  return (res || {}) as T;
}

async function fetchRows() {
  loading.value = true;
  try {
    const res = unwrap<{ items?: ScoreRankRow[] }>(
      await getScoreRankingApi({
        period: period.value || undefined,
        limit: 100,
      }),
    );
    rows.value = res.items || [];
  } catch (error) {
    console.error(error);
    ElMessage.error('加载绩效排行失败');
    rows.value = [];
  } finally {
    loading.value = false;
  }
}

async function onRefresh() {
  refreshing.value = true;
  try {
    const res = unwrap<{ refreshed?: number; period?: string }>(
      await refreshSupplierScoresApi({ period: period.value || undefined }),
    );
    ElMessage.success(`已重算 ${res.refreshed ?? 0} 家供应商（${res.period || period.value || '上月'}）`);
    await fetchRows();
  } catch (error) {
    console.error(error);
    ElMessage.error('重算失败');
  } finally {
    refreshing.value = false;
  }
}

const applying = ref(false);
async function onApplyGrade() {
  applying.value = true;
  try {
    const res = unwrap<{ applied_count?: number; period?: string }>(
      await applySuggestedGradesApi({
        period: period.value || undefined,
        only_if_changed: true,
      }),
    );
    ElMessage.success(
      `已回写 ${res.applied_count ?? 0} 家供应商等级（${res.period || period.value || '上月'}）`,
    );
    await fetchRows();
  } catch (error) {
    console.error(error);
    ElMessage.error('回写等级失败');
  } finally {
    applying.value = false;
  }
}

async function openDetail(row: ScoreRankRow) {
  detailTitle.value = row.supplier_name;
  const res = await getSupplierScoreApi(row.supplier_id, 6);
  cards.value = res.cards || [];
  detail.value = res.latest_detail || {};
  detailVisible.value = true;
}

onMounted(fetchRows);
</script>

<template>
  <Page
    title="供应商绩效"
    description="近月准时率 / 来料合格率 / 退货率，综合分 = 准时 40% + 合格 40% + 退货健康度 20%。"
  >
    <ElAlert
      class="mb-3"
      type="info"
      :closable="false"
      title="指标取自入库/IQC/退货。可点「回写等级」把建议等级写入供应商档案；也可设 SRM_SCORE_AUTO_APPLY_GRADE=true 在重算后自动回写。"
    />
    <div class="mb-3 flex items-center gap-2">
      <ElInput v-model="period" class="w-40" placeholder="期间 YYYY-MM（空=上月）" />
      <ElButton :loading="refreshing" type="primary" @click="onRefresh">
        重算本期
      </ElButton>
      <ElButton :loading="applying" type="warning" @click="onApplyGrade">
        回写等级
      </ElButton>
      <ElButton @click="fetchRows">刷新列表</ElButton>
    </div>
    <ElTable v-loading="loading" :data="rows" border @row-click="openDetail">
      <ElTableColumn type="index" label="#" width="50" />
      <ElTableColumn prop="supplier_number" label="供应商编号" width="140" />
      <ElTableColumn prop="supplier_name" label="供应商" min-width="160" />
      <ElTableColumn label="现等级" width="90">
        <template #default="{ row }">
          <ElTag v-if="row.grade" :type="gradeType(row.grade)">{{ row.grade }}</ElTag>
          <span v-else class="text-gray-400">未评级</span>
        </template>
      </ElTableColumn>
      <ElTableColumn prop="on_time_rate" label="准时率 %" width="100" />
      <ElTableColumn prop="qualified_rate" label="合格率 %" width="100" />
      <ElTableColumn prop="return_rate" label="退货率 %" width="100" />
      <ElTableColumn label="综合分" width="110">
        <template #default="{ row }">
          <span class="font-bold">{{ row.score }}</span>
        </template>
      </ElTableColumn>
      <ElTableColumn label="建议等级" width="100">
        <template #default="{ row }">
          <ElTag v-if="row.suggested_grade" :type="gradeType(row.suggested_grade)">
            {{ row.suggested_grade }}
          </ElTag>
        </template>
      </ElTableColumn>
    </ElTable>

    <ElDialog v-model="detailVisible" :title="`绩效明细 · ${detailTitle}`" width="820">
      <ElTable :data="cards" border size="small">
        <ElTableColumn prop="period_start" label="期间起" width="110" />
        <ElTableColumn prop="period_end" label="期间止" width="110" />
        <ElTableColumn prop="on_time_rate" label="准时率 %" width="90" />
        <ElTableColumn prop="qualified_rate" label="合格率 %" width="90" />
        <ElTableColumn prop="return_rate" label="退货率 %" width="90" />
        <ElTableColumn prop="score" label="综合分" width="90" />
        <ElTableColumn label="建议等级" width="90">
          <template #default="{ row }">
            <ElTag v-if="row.suggested_grade" :type="gradeType(row.suggested_grade)">
              {{ row.suggested_grade }}
            </ElTag>
          </template>
        </ElTableColumn>
        <ElTableColumn prop="computed_at" label="计算时间" min-width="140" />
      </ElTable>
      <div class="mt-3">
        <div class="mb-1 font-bold">最近一期可追溯单据</div>
        <div class="text-sm">
          <div>
            迟到入库：
            <span v-if="!detail.late_receipts?.length" class="text-gray-400">无</span>
            <span v-for="r in detail.late_receipts || []" :key="r.number" class="mr-2">
              {{ r.number }}（应到 {{ r.due }} / 实到 {{ r.in }}）
            </span>
          </div>
          <div>
            不合格/退货检验：
            <span v-if="!detail.reject_iqc?.length" class="text-gray-400">无</span>
            <span v-for="n in detail.reject_iqc || []" :key="n" class="mr-2">{{ n }}</span>
          </div>
          <div>
            退货单：
            <span v-if="!detail.returns?.length" class="text-gray-400">无</span>
            <span v-for="n in detail.returns || []" :key="n" class="mr-2">{{ n }}</span>
          </div>
        </div>
      </div>
    </ElDialog>
  </Page>
</template>
