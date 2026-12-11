<script lang="ts" setup>
import type { TaxRate } from '#/api/core/erp-base';

import { onMounted, ref } from 'vue';

import { Page } from '@vben/common-ui';
import { Plus, Search } from '@vben/icons';

import {
  ElButton,
  ElCard,
  ElInput,
  ElMessage,
  ElMessageBox,
  ElTable,
  ElTableColumn,
  ElTag,
} from 'element-plus';

import {
  deleteTaxRateApi,
  getTaxRateListApi,
  type TaxRateListParams,
} from '#/api/core/erp-base';

import TaxRateFormModal from './modules/tax-rate-form-modal.vue';

defineOptions({ name: 'ErpTaxRate' });

const list = ref<TaxRate[]>([]);
const loading = ref(false);
const total = ref(0);
const keyword = ref('');
const currentPage = ref(1);
const pageSize = ref(16);
const formModalRef = ref<InstanceType<typeof TaxRateFormModal>>();

async function fetchList() {
  loading.value = true;
  try {
    const params: TaxRateListParams = {
      page: currentPage.value,
      pageSize: pageSize.value,
      name: keyword.value.trim() || undefined,
    };
    const response = await getTaxRateListApi(params);
    list.value = response.items || [];
    total.value = response.total || 0;
  } finally {
    loading.value = false;
  }
}

function onAdd() {
  formModalRef.value?.open();
}

function onEdit(row: TaxRate) {
  formModalRef.value?.open(row);
}

async function onDelete(row: TaxRate) {
  try {
    await ElMessageBox.confirm(
      `确定要删除税率「${row.name}」吗？已引用的商品会清空该税率。`,
      '删除确认',
      {
        confirmButtonText: '确定',
        cancelButtonText: '取消',
        type: 'warning',
        showClose: false,
      },
    );
    await deleteTaxRateApi(row.id);
    ElMessage.success('删除成功');
    await fetchList();
  } catch {
    // cancelled or failed
  }
}

async function onFormSuccess() {
  ElMessage.success('保存成功');
  await fetchList();
}

function handlePageChange(page: number) {
  currentPage.value = page;
  fetchList();
}

function handleSizeChange(size: number) {
  pageSize.value = size;
  currentPage.value = 1;
  fetchList();
}

function handleSearch() {
  currentPage.value = 1;
  fetchList();
}

onMounted(fetchList);
</script>

<template>
  <Page auto-content-height>
    <ElCard shadow="never" style="border: none">
      <TaxRateFormModal ref="formModalRef" @success="onFormSuccess" />

      <div class="mb-4 flex flex-wrap items-center gap-3">
        <ElInput
          v-model="keyword"
          placeholder="名称"
          clearable
          :prefix-icon="Search"
          style="width: 200px"
          @keyup.enter="handleSearch"
          @clear="handleSearch"
        />
        <ElButton type="primary" @click="handleSearch">查询</ElButton>
        <ElButton :icon="Plus" type="primary" @click="onAdd">新增税率</ElButton>
      </div>

      <ElTable v-loading="loading" :data="list" stripe style="width: 100%">
        <ElTableColumn type="index" label="序号" width="60" />
        <ElTableColumn prop="name" label="名称" min-width="160" />
        <ElTableColumn prop="rate" label="税率(%)" width="110" align="right" />
        <ElTableColumn label="标价含税" width="110" align="center">
          <template #default="{ row }">
            <ElTag :type="row.price_includes_tax ? 'warning' : 'info'" size="small">
              {{ row.price_includes_tax ? '含税' : '不含税' }}
            </ElTag>
          </template>
        </ElTableColumn>
        <ElTableColumn label="状态" width="90" align="center">
          <template #default="{ row }">
            <ElTag :type="row.is_active ? 'success' : 'info'" size="small">
              {{ row.is_active ? '启用' : '停用' }}
            </ElTag>
          </template>
        </ElTableColumn>
        <ElTableColumn prop="remark" label="备注" min-width="180" show-overflow-tooltip />
        <ElTableColumn label="操作" width="140" align="center" fixed="right">
          <template #default="{ row }">
            <ElButton type="primary" text size="small" @click="onEdit(row)">编辑</ElButton>
            <ElButton type="danger" text size="small" @click="onDelete(row)">删除</ElButton>
          </template>
        </ElTableColumn>
      </ElTable>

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
