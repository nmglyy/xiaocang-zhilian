<script lang="ts" setup>
import type { DashboardWarningCard, DashboardWarningDetail } from '#/api/core/dashboard';

import { computed, onMounted, ref } from 'vue';
import { useRoute } from 'vue-router';

import { Page } from '@vben/common-ui';

import { ElCard, ElPagination, ElTable, ElTableColumn, ElTag } from 'element-plus';

import { getDashboardWarningDetailsApi, getDashboardWarningsApi } from '#/api/core/dashboard';

defineOptions({ name: 'ErpWarningCenter' });

const activeKey = ref('all');
const warningCards = ref<DashboardWarningCard[]>([]);
const warningRows = ref<DashboardWarningDetail[]>([]);
const loading = ref(false);
const currentPage = ref(1);
const pageSize = ref(20);
const total = ref(0);

const warningTypeOptions = [
  { label: '全部预警', value: 'all' },
  { label: '库存不足', value: 'shortage' },
  { label: '库存超储', value: 'overstock' },
  { label: '临期批次', value: 'expiring' },
  { label: '呆滞库存', value: 'stale' },
];

const displayCards = computed(() => {
  const totalCount = warningCards.value.reduce((sum, item) => sum + Number(item.count || 0), 0);
  return [
    {
      key: 'all',
      title: '全部预警',
      count: totalCount,
      description: '当前全部库存风险汇总',
    },
    ...warningCards.value,
  ];
});

const warningTypeMap: Record<string, 'danger' | 'info' | 'success' | 'warning' | 'primary'> = {
  shortage: 'danger',
  overstock: 'warning',
  expiring: 'warning',
  stale: 'info',
};

async function loadCards() {
  const result = await getDashboardWarningsApi();
  warningCards.value = result.cards ?? [];
}

async function loadDetails() {
  loading.value = true;
  try {
    const res = await getDashboardWarningDetailsApi({
      page: currentPage.value,
      pageSize: pageSize.value,
      key: activeKey.value,
    });
    warningRows.value = res.items ?? [];
    total.value = res.total ?? 0;
  } finally {
    loading.value = false;
  }
}

function switchWarningType(key: string) {
  activeKey.value = key;
  currentPage.value = 1;
  void loadDetails();
}

function handlePageChange(page: number) {
  currentPage.value = page;
  void loadDetails();
}

function handleSizeChange(size: number) {
  pageSize.value = size;
  currentPage.value = 1;
  void loadDetails();
}

// S61：待办中心带参直达（?type=shortage|overstock|expiring|stale）
// 类型值与 warningTypeOptions 同键，非法值忽略回落「全部」
const route = useRoute();

function applyRouteQuery() {
  const type = route.query.type;
  if (
    typeof type === 'string' &&
    warningTypeOptions.some((option) => option.value === type)
  ) {
    activeKey.value = type;
  }
}

onMounted(async () => {
  applyRouteQuery();
  await loadCards();
  await loadDetails();
});
</script>

<template>
  <Page auto-content-height>
    <div class="p-4">
      <div class="mb-4 grid grid-cols-1 gap-4 md:grid-cols-2 xl:grid-cols-5">
        <ElCard
          v-for="card in displayCards"
          :key="card.key"
          shadow="never"
          class="cursor-pointer transition-all duration-200"
          :class="activeKey === card.key ? 'border-[var(--el-color-primary)] ring-1 ring-[var(--el-color-primary-light-5)]' : ''"
          @click="switchWarningType(card.key)"
        >
          <div class="text-sm text-gray-500">{{ card.title }}</div>
          <div class="mt-3 flex items-end justify-between">
            <div class="text-2xl font-semibold">{{ card.count }}</div>
            <div class="text-xs text-gray-400">{{ card.description }}</div>
          </div>
        </ElCard>
      </div>

      <ElCard shadow="never">
        <div class="mb-4 flex items-center justify-between">
          <div class="flex items-center gap-2 text-sm text-gray-500">
            <span>预警类型：</span>
            <span class="font-medium text-gray-700">
              {{ warningTypeOptions.find((item) => item.value === activeKey)?.label || '全部预警' }}
            </span>
          </div>
          <div class="text-sm text-gray-500">共 {{ total }} 条</div>
        </div>

        <ElTable
          v-loading="loading"
          :data="warningRows"
          border
          stripe
          style="width: 100%"
          max-height="460"
        >
          <ElTableColumn prop="title" label="预警类型" width="120" align="center">
            <template #default="{ row }">
              <ElTag size="small" :type="warningTypeMap[row.key] || 'info'">
                {{ row.title }}
              </ElTag>
            </template>
          </ElTableColumn>
          <ElTableColumn prop="business_number" label="编号/批次号" width="160" />
          <ElTableColumn prop="business_name" label="商品名称" min-width="180" />
          <ElTableColumn prop="warehouse_name" label="仓库" width="140" />
          <ElTableColumn prop="secondary_text" label="说明" min-width="180" />
          <ElTableColumn prop="value" label="当前值" width="120" align="right" />
          <ElTableColumn prop="threshold" label="阈值/参考" width="140" align="right" />
          <ElTableColumn prop="status_text" label="处理建议" min-width="120" />
        </ElTable>

        <div class="mt-4 flex justify-end">
          <ElPagination
            v-model:current-page="currentPage"
            v-model:page-size="pageSize"
            :total="total"
            :page-sizes="[10, 20, 50, 100]"
            layout="total, sizes, prev, pager, next, jumper"
            background
            @current-change="handlePageChange"
            @size-change="handleSizeChange"
          />
        </div>
      </ElCard>
    </div>
  </Page>
</template>
