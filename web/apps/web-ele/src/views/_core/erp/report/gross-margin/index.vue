<script lang="ts" setup>
import type { GrossMarginStatistics } from '#/api/core/report';

import { computed, onMounted, ref } from 'vue';

import { Page } from '@vben/common-ui';
import { Refresh } from '@vben/icons';

import {
  ElButton,
  ElCard,
  ElDatePicker,
  ElOption,
  ElSelect,
  ElStatistic,
  ElTabPane,
  ElTabs,
} from 'element-plus';

import { getGrossMarginStatisticsApi } from '#/api/core/report';
import { getAllGoodsCategoryApi } from '#/api/core/goods';

import GrossMarginFlow from './modules/gross-margin-flow.vue';
import GrossMarginGoods from './modules/gross-margin-goods.vue';

defineOptions({ name: 'GrossMarginReport' });

const statistics = ref<GrossMarginStatistics>({
  sales_count: 0,
  sales_quantity: 0,
  sales_amount: 0,
  cost_amount: 0,
  gross_profit: 0,
  gross_margin_rate: 0,
});

const dateRange = ref<[Date, Date]>([
  new Date(Date.now() - 30 * 24 * 60 * 60 * 1000),
  new Date(),
]);
const selectedCategory = ref<string>('');
const activeTab = ref('flow');
const categoryOptions = ref<Array<{ label: string; value: string }>>([]);

const flowRef = ref<InstanceType<typeof GrossMarginFlow>>();
const goodsRef = ref<InstanceType<typeof GrossMarginGoods>>();

const startDate = computed(() =>
  dateRange.value[0] ? formatDate(dateRange.value[0]) : '',
);
const endDate = computed(() =>
  dateRange.value[1] ? formatDate(dateRange.value[1]) : '',
);

function formatDate(date: Date): string {
  const year = date.getFullYear();
  const month = String(date.getMonth() + 1).padStart(2, '0');
  const day = String(date.getDate()).padStart(2, '0');
  return `${year}-${month}-${day}`;
}

async function loadStatistics() {
  try {
    statistics.value = await getGrossMarginStatisticsApi({
      start_date: startDate.value,
      end_date: endDate.value,
      category_id: selectedCategory.value || undefined,
    });
  } catch (error) {
    console.error('获取毛利统计失败', error);
  }
}

function handleQuery() {
  void loadStatistics();
  if (activeTab.value === 'flow') {
    flowRef.value?.reload();
  } else {
    goodsRef.value?.reload();
  }
}

function setQuickDate(days: number) {
  const end = new Date();
  const start = new Date(Date.now() - days * 24 * 60 * 60 * 1000);
  dateRange.value = [start, end];
  handleQuery();
}

async function loadCategories() {
  try {
    const categories = await getAllGoodsCategoryApi();
    categoryOptions.value = categories.map((item: any) => ({
      label: item.name,
      value: item.id,
    }));
  } catch (error) {
    console.error('获取分类失败', error);
  }
}

onMounted(() => {
  void loadStatistics();
  void loadCategories();
});
</script>

<template>
  <Page auto-content-height>
    <div class="p-4">
      <ElCard class="mb-4">
        <div class="flex items-center gap-4 flex-wrap">
          <div class="flex items-center gap-2">
            <span class="text-sm text-gray-600">日期范围：</span>
            <ElDatePicker
              v-model="dateRange"
              type="daterange"
              range-separator="至"
              start-placeholder="开始日期"
              end-placeholder="结束日期"
              @change="handleQuery"
            />
          </div>
          <div class="flex items-center gap-2">
            <ElButton size="small" @click="setQuickDate(0)">今日</ElButton>
            <ElButton size="small" @click="setQuickDate(1)">昨天</ElButton>
            <ElButton size="small" @click="setQuickDate(7)">近7天</ElButton>
            <ElButton size="small" @click="setQuickDate(30)">近30天</ElButton>
          </div>
          <div class="flex items-center gap-2">
            <span class="text-sm text-gray-600">商品分类：</span>
            <ElSelect
              v-model="selectedCategory"
              placeholder="全部分类"
              clearable
              style="width: 150px"
              @change="handleQuery"
            >
              <ElOption
                v-for="item in categoryOptions"
                :key="item.value"
                :label="item.label"
                :value="item.value"
              />
            </ElSelect>
          </div>
          <ElButton type="primary" :icon="Refresh" @click="handleQuery">
            查询
          </ElButton>
        </div>
      </ElCard>

      <div class="grid grid-cols-3 gap-4 mb-4 lg:grid-cols-6">
        <ElCard>
          <ElStatistic title="出库单数" :value="statistics.sales_count" />
        </ElCard>
        <ElCard>
          <ElStatistic title="销售数量" :value="statistics.sales_quantity" />
        </ElCard>
        <ElCard>
          <ElStatistic
            title="销售收入"
            :value="statistics.sales_amount"
            :precision="2"
          />
        </ElCard>
        <ElCard>
          <ElStatistic
            title="销售成本"
            :value="statistics.cost_amount"
            :precision="2"
          />
        </ElCard>
        <ElCard>
          <ElStatistic
            title="毛利"
            :value="statistics.gross_profit"
            :precision="2"
          />
        </ElCard>
        <ElCard>
          <ElStatistic
            title="毛利率(%)"
            :value="statistics.gross_margin_rate"
            :precision="2"
          />
        </ElCard>
      </div>

      <ElCard>
        <ElTabs v-model="activeTab">
          <ElTabPane label="毛利明细" name="flow">
            <GrossMarginFlow
              v-if="activeTab === 'flow'"
              ref="flowRef"
              :start-date="startDate"
              :end-date="endDate"
              :category-id="selectedCategory"
            />
          </ElTabPane>
          <ElTabPane label="商品汇总" name="goods">
            <GrossMarginGoods
              v-if="activeTab === 'goods'"
              ref="goodsRef"
              :start-date="startDate"
              :end-date="endDate"
              :category-id="selectedCategory"
            />
          </ElTabPane>
        </ElTabs>
      </ElCard>
    </div>
  </Page>
</template>
