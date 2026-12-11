<script lang="ts" setup>
import type { GoodsItem } from '#/api/core/erp-base';

import { computed, ref } from 'vue';
import { useDebounceFn } from '@vueuse/core';

import { Search } from '@vben/icons';

import { ZqDialog } from '#/components/zq-dialog';

import {
  ElButton,
  ElCard,
  ElInput,
  ElOption,
  ElPagination,
  ElSelect,
  ElTable,
  ElTableColumn,
  ElTag,
} from 'element-plus';

import { getGoodsListApi } from '#/api/core/erp-base';

defineProps<{
  warehouseId?: number | string;
}>();

const emit = defineEmits<{
  select: [item: GoodsItem];
}>();

const visible = ref(false);
const loading = ref(false);
const searchKeyword = ref('');
const goodsList = ref<GoodsItem[]>([]);
const currentPage = ref(1);
const pageSize = ref(20);
const total = ref(0);
const categoryFilter = ref('');

// 计算过滤后的商品列表
const filteredGoodsList = computed(() => {
  let list = goodsList.value;

  if (searchKeyword.value.trim()) {
    const keyword = searchKeyword.value.toLowerCase();
    list = list.filter(
      (goods) =>
        goods.name.toLowerCase().includes(keyword) ||
        goods.number.toLowerCase().includes(keyword) ||
        goods.specification?.toLowerCase().includes(keyword),
    );
  }

  if (categoryFilter.value) {
    list = list.filter((goods) => goods.category_name === categoryFilter.value);
  }

  return list;
});

async function fetchGoodsList() {
  try {
    loading.value = true;
    const params = {
      page: currentPage.value,
      pageSize: pageSize.value,
      is_active: true,
      can_purchase: true,
    };
    const response = await getGoodsListApi(params);
    goodsList.value = response.items || [];
    total.value = response.total || 0;
  } finally {
    loading.value = false;
  }
}

/**
 * 打开选择物料对话框
 */
function open() {
  visible.value = true;
  fetchGoodsList();
}

/**
 * 选择物料
 */
function onSelectGoods(goods: GoodsItem) {
  emit('select', goods);
  visible.value = false;
}

/**
 * 双击选择物料
 */
function onRowDblClick(row: GoodsItem) {
  onSelectGoods(row);
}

/**
 * 搜索
 */
function handleSearch() {
  currentPage.value = 1;
  fetchGoodsList();
}

const debouncedSearch = useDebounceFn(handleSearch, 300);

/**
 * 分页变化
 */
function handlePageChange(page: number) {
  currentPage.value = page;
  fetchGoodsList();
}

/**
 * 每页数量变化
 */
function handleSizeChange(size: number) {
  pageSize.value = size;
  currentPage.value = 1;
  fetchGoodsList();
}

/**
 * 重置搜索条件
 */
function resetSearch() {
  searchKeyword.value = '';
  categoryFilter.value = '';
  currentPage.value = 1;
  fetchGoodsList();
}

defineExpose({
  open,
});
</script>

<template>
  <ZqDialog
    v-model="visible"
    title="选择产品"
    width="900px"
    :show-footer="false"
  >
    <!-- 搜索区域 -->
    <div class="mb-4 flex flex-wrap items-center gap-3">
      <ElInput
        v-model="searchKeyword"
        placeholder="产品编号、名称、规格"
        clearable
        :prefix-icon="Search"
        style="width: 240px"
        @input="debouncedSearch"
      />

      <ElSelect
        v-model="categoryFilter"
        placeholder="产品分类"
        clearable
        style="width: 160px"
        @change="handleSearch"
      >
        <ElOption label="原材料" value="raw_material" />
        <ElOption label="半成品" value="semi_finished" />
        <ElOption label="成品" value="finished_product" />
      </ElSelect>

      <ElButton @click="resetSearch">重置</ElButton>
    </div>

    <!-- 产品列表 -->
    <ElCard shadow="never" style="border: none">
      <ElTable
        :data="filteredGoodsList"
        v-loading="loading"
        stripe
        style="width: 100%"
        height="400"
        @row-dblclick="onRowDblClick"
      >
        <ElTableColumn type="index" label="序号" width="60" />

        <ElTableColumn prop="number" label="产品编号" min-width="120" />

        <ElTableColumn prop="name" label="产品名称" min-width="150" />

        <ElTableColumn prop="specification" label="规格型号" min-width="120" show-overflow-tooltip />

        <ElTableColumn prop="unit_name" label="单位" width="80" />

        <ElTableColumn prop="category_name" label="分类" width="100">
          <template #default="{ row }">
            <ElTag size="small" type="info">
              {{ row.category_name }}
            </ElTag>
          </template>
        </ElTableColumn>

        <ElTableColumn prop="purchase_price" label="采购价格" width="100" align="right">
          <template #default="{ row }">
            {{ row.purchase_price?.toFixed(2) || '0.00' }}
          </template>
        </ElTableColumn>

        <ElTableColumn prop="stock_quantity" label="库存数量" width="100" align="right">
          <template #default="{ row }">
            {{ row.stock_quantity || 0 }}
          </template>
        </ElTableColumn>

        <ElTableColumn label="操作" width="80" align="center">
          <template #default="{ row }">
            <ElButton type="primary" text size="small" @click="onSelectGoods(row)">
              选择
            </ElButton>
          </template>
        </ElTableColumn>
      </ElTable>

      <!-- 分页 -->
      <div class="mt-4 flex justify-end">
        <ElPagination
          v-model:current-page="currentPage"
          v-model:page-size="pageSize"
          :page-sizes="[10, 20, 50, 100]"
          :total="total"
          layout="total, sizes, prev, pager, next, jumper"
          @current-change="handlePageChange"
          @size-change="handleSizeChange"
        />
      </div>
    </ElCard>
  </ZqDialog>
</template>

<style scoped>
.el-button--text {
  padding: 0 4px;
}
</style>
