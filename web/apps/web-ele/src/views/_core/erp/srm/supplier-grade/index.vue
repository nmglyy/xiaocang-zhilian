<script lang="ts" setup>
import type { SrmSupplier } from '#/api/core/erp-srm';

import { onMounted, reactive, ref } from 'vue';

import { Page } from '@vben/common-ui';

import {
  ElAlert,
  ElMessage,
  ElOption,
  ElPagination,
  ElSelect,
  ElTable,
  ElTableColumn,
  ElTag,
} from 'element-plus';

import {
  getSrmSupplierListApi,
  setSupplierCoopStatusApi,
  setSupplierGradeApi,
} from '#/api/core/erp-srm';

defineOptions({ name: 'ErpSrmSupplierGrade' });

const GRADE_OPTIONS = [
  { value: 'A', label: 'A 级' },
  { value: 'B', label: 'B 级' },
  { value: 'C', label: 'C 级' },
  { value: 'D', label: 'D 级' },
];
const COOP_OPTIONS = [
  { value: 'normal', label: '正常' },
  { value: 'frozen', label: '冻结' },
  { value: 'blacklist', label: '黑名单' },
];

const rows = ref<SrmSupplier[]>([]);
const total = ref(0);
const loading = ref(false);
const query = reactive({ page: 1, size: 20, grade: '', coop_status: '' });

const coopTagType = (status: string) =>
  status === 'normal' ? 'success' : status === 'frozen' ? 'warning' : 'danger';
const gradeTagType = (grade?: null | string) =>
  grade === 'A' ? 'success' : grade === 'B' ? 'primary' : grade === 'C' ? 'warning' : 'danger';

async function fetchRows() {
  loading.value = true;
  try {
    const res = await getSrmSupplierListApi({
      page: query.page,
      size: query.size,
      grade: query.grade || undefined,
      coop_status: query.coop_status || undefined,
    });
    rows.value = res.items || [];
    total.value = res.total || 0;
  } finally {
    loading.value = false;
  }
}

async function onGradeChange(row: SrmSupplier, grade: string) {
  if (!grade || grade === row.grade) return;
  try {
    await setSupplierGradeApi(row.id, grade);
    ElMessage.success(`已将「${row.name}」设为 ${grade} 级`);
    await fetchRows();
  } catch {
    await fetchRows();
  }
}

async function onCoopChange(row: SrmSupplier, coopStatus: string) {
  if (!coopStatus || coopStatus === row.coop_status) return;
  try {
    await setSupplierCoopStatusApi(row.id, coopStatus);
    ElMessage.success(`「${row.name}」合作状态已更新`);
    await fetchRows();
  } catch {
    await fetchRows();
  }
}

onMounted(fetchRows);
</script>

<template>
  <Page title="供应商分级" description="A–D 分级与冻结/黑名单管理；冻结或黑名单供应商将被采购下单拦截。">
    <ElAlert
      class="mb-3"
      type="info"
      :closable="false"
      title="等级与合作状态变更会记录操作人；采购订单在创建、更换供应商、审核生效三个环节校验准入。"
    />
    <div class="mb-3 flex gap-2">
      <ElSelect v-model="query.grade" clearable placeholder="等级" class="w-32" @change="fetchRows">
        <ElOption v-for="g in GRADE_OPTIONS" :key="g.value" :label="g.label" :value="g.value" />
      </ElSelect>
      <ElSelect
        v-model="query.coop_status"
        clearable
        placeholder="合作状态"
        class="w-32"
        @change="fetchRows"
      >
        <ElOption v-for="c in COOP_OPTIONS" :key="c.value" :label="c.label" :value="c.value" />
      </ElSelect>
    </div>
    <ElTable v-loading="loading" :data="rows" border>
      <ElTableColumn prop="number" label="编号" width="140" />
      <ElTableColumn prop="name" label="名称" min-width="180" />
      <ElTableColumn prop="contact" label="联系人" width="120" />
      <ElTableColumn label="等级" width="150">
        <template #default="{ row }">
          <ElSelect
            :model-value="row.grade"
            placeholder="未评级"
            size="small"
            @change="(v: string) => onGradeChange(row, v)"
          >
            <ElOption v-for="g in GRADE_OPTIONS" :key="g.value" :label="g.label" :value="g.value" />
          </ElSelect>
        </template>
      </ElTableColumn>
      <ElTableColumn label="合作状态" width="150">
        <template #default="{ row }">
          <ElSelect
            :model-value="row.coop_status"
            size="small"
            @change="(v: string) => onCoopChange(row, v)"
          >
            <ElOption v-for="c in COOP_OPTIONS" :key="c.value" :label="c.label" :value="c.value" />
          </ElSelect>
        </template>
      </ElTableColumn>
      <ElTableColumn label="状态标签" width="140">
        <template #default="{ row }">
          <ElTag :type="coopTagType(row.coop_status)">
            {{ COOP_OPTIONS.find((c) => c.value === row.coop_status)?.label }}
          </ElTag>
          <ElTag v-if="row.grade" class="ml-1" :type="gradeTagType(row.grade)">{{ row.grade }} 级</ElTag>
        </template>
      </ElTableColumn>
      <ElTableColumn prop="settle_method" label="结算方式" width="120" />
      <ElTableColumn prop="category" label="分组" width="120" />
    </ElTable>
    <ElPagination
      v-model:current-page="query.page"
      v-model:page-size="query.size"
      class="mt-3 justify-end"
      layout="total, prev, pager, next"
      :total="total"
      @current-change="fetchRows"
    />
  </Page>
</template>
