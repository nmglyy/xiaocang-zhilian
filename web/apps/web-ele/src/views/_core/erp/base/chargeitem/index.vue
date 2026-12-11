<script lang="ts" setup>
import type { ChargeItem } from '#/api/core/erp-base';

import { computed, onMounted, ref } from 'vue';

import { Plus, Search } from '@vben/icons';

import { Page } from '@vben/common-ui';

import {
  ElButton,
  ElCard,
  ElInput,
  ElMessage,
  ElMessageBox,
  ElSelect,
  ElTable,
  ElTableColumn,
  ElTag,
} from 'element-plus';

import {
  deleteChargeItemApi,
  getChargeItemListApi,
  type ChargeItemListParams,
} from '#/api/core/erp-base';

import ChargeItemFormModal from './modules/chargeitem-form-modal.vue';
import {
  getChargeTypeColor,
  getChargeTypeLabel,
  getChargeTypeOptions,
} from './data';

defineOptions({ name: 'ErpChargeItem' });

const chargeItemList = ref<ChargeItem[]>([]);
const loading = ref(false);
const total = ref(0);
const searchKeyword = ref<string>('');
const typeFilter = ref<string>();
const currentPage = ref(1);
const pageSize = ref(16);
const chargeItemFormModalRef = ref<InstanceType<typeof ChargeItemFormModal>>();

// 计算过滤后的收支项目列表
const filteredChargeItemList = computed(() => {
  let list = chargeItemList.value;

  if (searchKeyword.value.trim()) {
    const keyword = searchKeyword.value.toLowerCase();
    list = list.filter(
      (item) =>
        item.name.toLowerCase().includes(keyword) ||
        item.remark?.toLowerCase().includes(keyword),
    );
  }

  if (typeFilter.value) {
    list = list.filter((item) => item.type === typeFilter.value);
  }

  return list;
});

async function fetchChargeItemList() {
  try {
    loading.value = true;
    const params: ChargeItemListParams = {
      page: currentPage.value,
      pageSize: pageSize.value,
    };
    const response = await getChargeItemListApi(params);
    chargeItemList.value = response.items || [];
    total.value = response.total || 0;
  } finally {
    loading.value = false;
  }
}

/**
 * 打开添加收支项目对话框
 */
function onAddChargeItem() {
  chargeItemFormModalRef.value?.open();
}

/**
 * 打开编辑收支项目对话框
 */
function onEditChargeItem(chargeItem: ChargeItem) {
  chargeItemFormModalRef.value?.open(chargeItem);
}

/**
 * 删除收支项目
 */
async function onDeleteChargeItem(chargeItem: ChargeItem) {
  ElMessageBox.confirm(
    `确定要删除收支项目 "${chargeItem.name}" 吗？`,
    '删除确认',
    {
      confirmButtonText: '确定',
      cancelButtonText: '取消',
      type: 'warning',
      showClose: false,
    },
  )
    .then(async () => {
      try {
        await deleteChargeItemApi(chargeItem.id);
        ElMessage.success('删除成功');
        await fetchChargeItemList();
      } catch {
        ElMessage.error('删除失败');
      }
    })
    .catch(() => {
      // 用户取消了操作
    });
}

/**
 * 添加/编辑成功后的回调
 */
async function onChargeItemFormSuccess() {
  ElMessage.success('保存成功');
  await fetchChargeItemList();
}

/**
 * 处理分页变化
 */
function handlePageChange(page: number) {
  currentPage.value = page;
  fetchChargeItemList();
}

/**
 * 处理每页数量变化
 */
function handleSizeChange(size: number) {
  pageSize.value = size;
  currentPage.value = 1;
  fetchChargeItemList();
}

onMounted(() => {
  fetchChargeItemList();
});
</script>

<template>
  <Page auto-content-height>
    <ElCard shadow="never" style="border: none">
      <ChargeItemFormModal ref="chargeItemFormModalRef" @success="onChargeItemFormSuccess" />

      <!-- 搜索和操作区域 -->
      <div class="mb-4 flex flex-wrap items-center gap-3">
        <ElSelect
          v-model="typeFilter"
          placeholder="收支类型"
          clearable
          style="width: 120px"
          @change="currentPage = 1"
        >
          <ElOption
            v-for="opt in getChargeTypeOptions()"
            :key="opt.value"
            :label="opt.label"
            :value="opt.value"
          />
        </ElSelect>

        <ElInput
          v-model="searchKeyword"
          placeholder="名称、备注"
          clearable
          :prefix-icon="Search"
          style="width: 200px"
          @input="currentPage = 1"
        />

        <ElButton :icon="Plus" type="primary" @click="onAddChargeItem">
          新增收支项目
        </ElButton>
      </div>

      <!-- 数据表格 -->
      <ElTable
        :data="filteredChargeItemList"
        v-loading="loading"
        stripe
        style="width: 100%"
      >
        <ElTableColumn type="index" label="序号" width="60" />

        <ElTableColumn prop="name" label="项目名称" min-width="200" />

        <ElTableColumn label="收支类型" width="100" align="center">
          <template #default="{ row }">
            <ElTag :type="getChargeTypeColor(row.type)">
              {{ getChargeTypeLabel(row.type) }}
            </ElTag>
          </template>
        </ElTableColumn>

        <ElTableColumn prop="remark" label="备注" min-width="200" show-overflow-tooltip />

        <ElTableColumn label="操作" width="150" align="center" fixed="right">
          <template #default="{ row }">
            <ElButton type="primary" text size="small" @click="onEditChargeItem(row)">
              编辑
            </ElButton>
            <ElButton type="danger" text size="small" @click="onDeleteChargeItem(row)">
              删除
            </ElButton>
          </template>
        </ElTableColumn>
      </ElTable>

      <!-- 分页 -->
      <div class="mt-4 flex justify-end">
        <el-pagination
          v-model:current-page="currentPage"
          v-model:page-size="pageSize"
          :page-sizes="[10, 16, 20, 50, 100]"
          :total="total"
          layout="total, sizes, prev, pager, next, jumper"
          @current-change="handlePageChange"
          @size-change="handleSizeChange"
        />
      </div>
    </ElCard>
  </Page>
</template>

<style scoped>
.el-button--text {
  padding: 0 4px;
}
</style>
