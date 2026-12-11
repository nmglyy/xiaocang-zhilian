<script lang="ts" setup>
import type { Supplier } from '#/api/core/erp-base';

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
  deleteSupplierApi,
  getSupplierListApi,
  type SupplierListParams,
} from '#/api/core/erp-base';

import SupplierFormModal from './modules/supplier-form-modal.vue';

defineOptions({ name: 'ErpSupplier' });

const supplierList = ref<Supplier[]>([]);
const loading = ref(false);
const total = ref(0);
const searchKeyword = ref<string>('');
const statusFilter = ref<boolean>();
const currentPage = ref(1);
const pageSize = ref(16);
const supplierFormModalRef = ref<InstanceType<typeof SupplierFormModal>>();

// 计算过滤后的供应商列表
const filteredSupplierList = computed(() => {
  let list = supplierList.value;

  if (searchKeyword.value.trim()) {
    const keyword = searchKeyword.value.toLowerCase();
    list = list.filter(
      (supplier) =>
        supplier.name.toLowerCase().includes(keyword) ||
        supplier.number.toLowerCase().includes(keyword) ||
        supplier.remark?.toLowerCase().includes(keyword),
    );
  }

  if (statusFilter.value !== undefined) {
    list = list.filter((supplier) => supplier.is_active === statusFilter.value);
  }

  return list;
});

async function fetchSupplierList() {
  try {
    loading.value = true;
    const params: SupplierListParams = {
      page: currentPage.value,
      pageSize: pageSize.value,
      is_active: statusFilter.value,
    };
    const response = await getSupplierListApi(params);
    supplierList.value = response.items || [];
    total.value = response.total || 0;
  } finally {
    loading.value = false;
  }
}

/**
 * 打开添加供应商对话框
 */
function onAddSupplier() {
  supplierFormModalRef.value?.open();
}

/**
 * 打开编辑供应商对话框
 */
function onEditSupplier(supplier: Supplier) {
  supplierFormModalRef.value?.open(supplier);
}

/**
 * 删除供应商
 */
async function onDeleteSupplier(supplier: Supplier) {
  ElMessageBox.confirm(
    `确定要删除供应商 "${supplier.name}" 吗？`,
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
        await deleteSupplierApi(supplier.id);
        ElMessage.success('删除成功');
        await fetchSupplierList();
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
async function onSupplierFormSuccess() {
  ElMessage.success('保存成功');
  await fetchSupplierList();
}

/**
 * 处理分页变化
 */
function handlePageChange(page: number) {
  currentPage.value = page;
  fetchSupplierList();
}

/**
 * 处理每页数量变化
 */
function handleSizeChange(size: number) {
  pageSize.value = size;
  currentPage.value = 1;
  fetchSupplierList();
}

onMounted(() => {
  fetchSupplierList();
});
</script>

<template>
  <Page auto-content-height>
    <ElCard shadow="never" style="border: none">
      <SupplierFormModal ref="supplierFormModalRef" @success="onSupplierFormSuccess" />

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

        <ElButton :icon="Plus" type="primary" @click="onAddSupplier">
          新增供应商
        </ElButton>
      </div>

      <!-- 数据表格 -->
      <ElTable
        :data="filteredSupplierList"
        v-loading="loading"
        stripe
        style="width: 100%"
      >
        <ElTableColumn type="index" label="序号" width="60" />

        <ElTableColumn prop="number" label="供应商编号" min-width="120" />

        <ElTableColumn prop="name" label="供应商名称" min-width="150" />

        <ElTableColumn prop="contact" label="联系人" min-width="100" />

        <ElTableColumn prop="mobile" label="手机号" min-width="120" />

        <ElTableColumn prop="email" label="邮箱" min-width="150" show-overflow-tooltip />

        <ElTableColumn prop="bank_name" label="开户行" min-width="120" show-overflow-tooltip />

        <ElTableColumn prop="bank_account" label="银行账号" min-width="150" show-overflow-tooltip />

        <ElTableColumn prop="initial_arrears_amount" label="初期欠款" width="100" align="right">
          <template #default="{ row }">
            {{ Number(row.initial_arrears_amount ?? row.initial_amount ?? 0).toFixed(2) }}
          </template>
        </ElTableColumn>

        <ElTableColumn prop="credit_limit" label="信用额度" width="110" align="right">
          <template #default="{ row }">
            {{ Number(row.credit_limit || 0) > 0 ? Number(row.credit_limit).toFixed(2) : '不限' }}
          </template>
        </ElTableColumn>

        <ElTableColumn label="状态" width="80" align="center">
          <template #default="{ row }">
            <ElTag :type="row.is_active ? 'success' : 'danger'">
              {{ row.is_active ? '激活' : '冻结' }}
            </ElTag>
          </template>
        </ElTableColumn>

        <ElTableColumn label="操作" width="150" align="center" fixed="right">
          <template #default="{ row }">
            <ElButton type="primary" text size="small" @click="onEditSupplier(row)">
              编辑
            </ElButton>
            <ElButton type="danger" text size="small" @click="onDeleteSupplier(row)">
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
