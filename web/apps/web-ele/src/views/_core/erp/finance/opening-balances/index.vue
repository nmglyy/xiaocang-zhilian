<script lang="ts" setup>
import { computed, onMounted, ref } from 'vue';

import { Page } from '@vben/common-ui';

import {
  ElButton,
  ElInputNumber,
  ElMessage,
  ElMessageBox,
  ElTable,
  ElTableColumn,
  ElTag,
} from 'element-plus';

import {
  getOpeningBalancesApi,
  saveOpeningBalancesApi,
} from '#/api/core/erp-ledger';

defineOptions({ name: 'ErpOpeningBalances' });

const loading = ref(false);
const saving = ref(false);
const year = ref(new Date().getFullYear());
const month = ref(1);
const rows = ref<
  Array<{
    subject_id: string;
    subject_code: string;
    subject_name: string;
    opening_debit: number;
    opening_credit: number;
  }>
>([]);
const totalDebit = ref(0);
const totalCredit = ref(0);

const balanced = computed(
  () => Math.abs(Number(totalDebit.value) - Number(totalCredit.value)) < 0.005,
);

async function loadData() {
  loading.value = true;
  try {
    const data = await getOpeningBalancesApi(year.value, month.value);
    rows.value = (data?.rows || []).map((r) => ({
      ...r,
      opening_debit: Number(r.opening_debit || 0),
      opening_credit: Number(r.opening_credit || 0),
    }));
    totalDebit.value = Number(data?.total_debit || 0);
    totalCredit.value = Number(data?.total_credit || 0);
  } catch (error) {
    console.error(error);
    ElMessage.error('加载期初余额失败');
  } finally {
    loading.value = false;
  }
}

function recalc() {
  totalDebit.value = rows.value.reduce((s, r) => s + Number(r.opening_debit || 0), 0);
  totalCredit.value = rows.value.reduce((s, r) => s + Number(r.opening_credit || 0), 0);
}

async function saveData() {
  recalc();
  const payload = rows.value
    .filter((r) => Number(r.opening_debit) > 0 || Number(r.opening_credit) > 0)
    .map((r) => ({
      subject_id: r.subject_id,
      opening_debit: Number(r.opening_debit || 0),
      opening_credit: Number(r.opening_credit || 0),
    }));

  if (payload.length === 0) {
    ElMessage.warning('没有需要保存的期初余额');
    return;
  }

  // FIN-P0-04：后端默认阻断不平衡的期初，需用户显式确认后才以 force 强制保存
  let force = false;
  if (!balanced.value) {
    try {
      await ElMessageBox.confirm(
        `当前期初借贷不平衡（借 ${Number(totalDebit.value).toFixed(2)} / 贷 ${Number(
          totalCredit.value,
        ).toFixed(2)}），直接保存会被系统拒绝。是否强制保存？`,
        '期初余额不平衡',
        {
          type: 'warning',
          confirmButtonText: '强制保存',
          cancelButtonText: '返回修改',
        },
      );
      force = true;
    } catch {
      return;
    }
  }

  saving.value = true;
  try {
    const result: any = await saveOpeningBalancesApi({
      year: year.value,
      month: month.value,
      rows: payload,
      force,
    });
    if (result?.forced) {
      ElMessage.warning(
        `已强制保存，但期初仍不平衡（借${result.total_debit}/贷${result.total_credit}）`,
      );
    } else {
      ElMessage.success('期初余额已保存');
    }
    await loadData();
  } catch (error) {
    console.error(error);
  } finally {
    saving.value = false;
  }
}

onMounted(loadData);
</script>

<template>
  <Page auto-content-height>
    <div class="flex flex-col gap-3 p-3">
      <div class="flex flex-wrap items-center gap-2">
        <span class="text-sm">启用年</span>
        <ElInputNumber v-model="year" :min="2000" :max="2100" controls-position="right" />
        <span class="text-sm">月</span>
        <ElInputNumber v-model="month" :min="1" :max="12" controls-position="right" />
        <ElButton type="primary" @click="loadData">查询</ElButton>
        <ElButton type="success" :loading="saving" @click="saveData">保存期初</ElButton>
        <ElTag :type="balanced ? 'success' : 'danger'" class="ml-2">
          借 {{ totalDebit.toFixed(2) }} / 贷 {{ totalCredit.toFixed(2) }}
          {{ balanced ? '平衡' : '不平衡' }}
        </ElTag>
      </div>

      <ElTable v-loading="loading" :data="rows" border stripe height="calc(100vh - 220px)">
        <ElTableColumn prop="subject_code" label="编码" width="110" fixed />
        <ElTableColumn prop="subject_name" label="科目" min-width="160" fixed />
        <ElTableColumn label="期初借方" width="160" align="right">
          <template #default="{ row }">
            <ElInputNumber
              v-model="row.opening_debit"
              :min="0"
              :precision="2"
              controls-position="right"
              class="w-full"
              @change="recalc"
            />
          </template>
        </ElTableColumn>
        <ElTableColumn label="期初贷方" width="160" align="right">
          <template #default="{ row }">
            <ElInputNumber
              v-model="row.opening_credit"
              :min="0"
              :precision="2"
              controls-position="right"
              class="w-full"
              @change="recalc"
            />
          </template>
        </ElTableColumn>
      </ElTable>
    </div>
  </Page>
</template>
