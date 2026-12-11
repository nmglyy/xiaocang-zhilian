<script lang="ts" setup>
import type { PurchaseReportStatistics } from '#/api/core/report';

import { ref, computed, onMounted } from 'vue';

import { Page } from '@vben/common-ui';

import { ElCard, ElStatistic, ElDatePicker, ElSelect, ElOption, ElTabs, ElTabPane, ElButton } from 'element-plus';
import { Refresh } from '@vben/icons';

import {
  getPurchaseReportStatisticsApi,
} from '#/api/core/report';
import { getAllGoodsCategoryApi } from '#/api/core/goods';

import PurchaseReportFlow from './modules/purchase-report-flow.vue';
import PurchaseReportGoods from './modules/purchase-report-goods.vue';

defineOptions({ name: 'PurchaseReport' });

const statistics = ref<PurchaseReportStatistics>({
  purchase_count: 0,
  purchase_quantity: 0,
  purchase_amount: 0,
});

const dateRange = ref<[Date, Date]>([
  new Date(Date.now() - 30 * 24 * 60 * 60 * 1000),
  new Date(),
]);
const selectedCategory = ref<string>('');
const activeTab = ref('flow');

const categoryOptions = ref<Array<{ label: string; value: string }>>([]);

const flowRef = ref<InstanceType<typeof PurchaseReportFlow>>();
const goodsRef = ref<InstanceType<typeof PurchaseReportGoods>>();

const startDate = computed(() => {
  return dateRange.value[0] ? formatDate(dateRange.value[0]) : '';
});

const endDate = computed(() => {
  return dateRange.value[1] ? formatDate(dateRange.value[1]) : '';
});

function formatDate(date: Date): string {
  const year = date.getFullYear();
  const month = String(date.getMonth() + 1).padStart(2, '0');
  const day = String(date.getDate()).padStart(2, '0');
  return `${year}-${month}-${day}`;
}

async function loadStatistics() {
  try {
    const res = await getPurchaseReportStatisticsApi({
      start_date: startDate.value,
      end_date: endDate.value,
      category_id: selectedCategory.value || undefined,
    });
    statistics.value = res;
  } catch (error) {
    console.error('获取采购统计失败', error);
  }
}

function handleQuery() {
  loadStatistics();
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
  loadStatistics();
  loadCategories();
});
</script>

<template>
  <Page auto-content-height>
    <div class="p-4">
      <!-- 筛选条件 -->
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
              value-format="YYYY-MM-DD"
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
          <ElButton type="primary" :icon="Refresh" @click="handleQuery">查询</ElButton>
        </div>
      </ElCard>

      <!-- 统计概览 -->
      <div class="grid grid-cols-3 gap-4 mb-4">
        <ElCard>
          <ElStatistic title="采购次数" :value="statistics.purchase_count" />
        </ElCard>
        <ElCard>
          <ElStatistic title="采购数量" :value="statistics.purchase_quantity" />
        </ElCard>
        <ElCard>
          <ElStatistic title="采购金额" :value="statistics.purchase_amount" :precision="2" />
        </ElCard>
      </div>

      <!-- 详情表格 -->
      <ElCard>
        <ElTabs v-model="activeTab">
          <ElTabPane label="流水明细" name="flow">
            <PurchaseReportFlow
              v-if="activeTab === 'flow'"
              ref="flowRef"
              :start-date="startDate"
              :end-date="endDate"
              :category-id="selectedCategory"
            />
          </ElTabPane>
          <ElTabPane label="商品汇总" name="goods">
            <PurchaseReportGoods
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
