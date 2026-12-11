<script lang="ts" setup>
import type { Warehouse } from '#/api/core/erp-base';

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
  deleteWarehouseApi,
  getWarehouseListApi,
  type WarehouseListParams,
} from '#/api/core/erp-base';

import WarehouseFormModal from './modules/warehouse-form-modal.vue';

defineOptions({ name: 'ErpWarehouse' });

const warehouseList = ref<Warehouse[]>([]);
const loading = ref(false);
const total = ref(0);
const searchKeyword = ref<string>('');
const statusFilter = ref<boolean>();
const currentPage = ref(1);
const pageSize = ref(16);
const warehouseFormModalRef = ref<InstanceType<typeof WarehouseFormModal>>();

// 计算过滤后的仓库列表
const filteredWarehouseList = computed(() => {
  let list = warehouseList.value;

  if (searchKeyword.value.trim()) {
    const keyword = searchKeyword.value.toLowerCase();
    list = list.filter(
      (warehouse) =>
        warehouse.name.toLowerCase().includes(keyword) ||
        warehouse.number.toLowerCase().includes(keyword) ||
        warehouse.remark?.toLowerCase().includes(keyword),
    );
  }

  if (statusFilter.value !== undefined) {
    list = list.filter((warehouse) => warehouse.is_active === statusFilter.value);
  }

  return list;
});

async function fetchWarehouseList() {
  try {
    loading.value = true;
    const params: WarehouseListParams = {
      page: currentPage.value,
      pageSize: pageSize.value,
      is_active: statusFilter.value,
    };
    const response = await getWarehouseListApi(params);
    warehouseList.value = response.items || [];
    total.value = response.total || 0;
  } finally {
    loading.value = false;
  }
}

/**
 * 打开添加仓库对话框
 */
function onAddWarehouse() {
  warehouseFormModalRef.value?.open();
}

/**
 * 打开编辑仓库对话框
 */
function onEditWarehouse(warehouse: Warehouse) {
  warehouseFormModalRef.value?.open(warehouse);
}

/**
 * 删除仓库
 */
async function onDeleteWarehouse(warehouse: Warehouse) {
  ElMessageBox.confirm(
    `确定要删除仓库 "${warehouse.name}" 吗？`,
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
        await deleteWarehouseApi(warehouse.id);
        ElMessage.success('删除成功');
        await fetchWarehouseList();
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
async function onWarehouseFormSuccess() {
  ElMessage.success('保存成功');
  await fetchWarehouseList();
}

/**
 * 处理分页变化
 */
function handlePageChange(page: number) {
  currentPage.value = page;
  fetchWarehouseList();
}

/**
 * 处理每页数量变化
 */
function handleSizeChange(size: number) {
  pageSize.value = size;
  currentPage.value = 1;
  fetchWarehouseList();
}

onMounted(() => {
  fetchWarehouseList();
});
</script>

<template>
  <Page auto-content-height>
    <ElCard shadow="never" style="border: none">
      <WarehouseFormModal ref="warehouseFormModalRef" @success="onWarehouseFormSuccess" />

      <!-- 搜索和操作区域 -->
      <div class="mb-4 flex flex-wrap items-center gap-3">
        <ElSelect
          v-model="statusFilter"
          placeholder="状态"
          clearable
          style="width: 120px"
          @change="currentPage = 1"
        >
          <ElOption :value="true" label="激活" />
          <ElOption :value="false" label="冻结" />
        </ElSelect>

        <ElInput
          v-model="searchKeyword"
          placeholder="编号、名称、备注"
          clearable
          :prefix-icon="Search"
          style="width: 200px"
          @input="currentPage = 1"
        />

        <ElButton :icon="Plus" type="primary" @click="onAddWarehouse">
          新增仓库
        </ElButton>
      </div>

      <!-- 数据表格 -->
      <ElTable
        :data="filteredWarehouseList"
        v-loading="loading"
        stripe
        style="width: 100%"
      >
        <ElTableColumn type="index" label="序号" width="60" />

        <ElTableColumn prop="number" label="仓库编号" min-width="120" />

        <ElTableColumn prop="name" label="仓库名称" min-width="150" />

        <ElTableColumn prop="manager_name" label="管理员" min-width="100" />

        <ElTableColumn prop="phone" label="手机号" min-width="120" />

        <ElTableColumn prop="address" label="地址" min-width="180" show-overflow-tooltip />

        <ElTableColumn label="状态" width="80" align="center">
          <template #default="{ row }">
            <ElTag :type="row.is_active ? 'success' : 'danger'">
              {{ row.is_active ? '激活' : '冻结' }}
            </ElTag>
          </template>
        </ElTableColumn>

        <ElTableColumn label="操作" width="150" align="center" fixed="right">
          <template #default="{ row }">
            <ElButton
              type="primary"
              text
              size="small"
              @click="onEditWarehouse(row)"
            >
              编辑
            </ElButton>
            <ElButton
              type="danger"
              text
              size="small"
              @click="onDeleteWarehouse(row)"
            >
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
