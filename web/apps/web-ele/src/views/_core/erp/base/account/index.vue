<script lang="ts" setup>
import type { Account } from '#/api/core/erp-base';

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
  deleteAccountApi,
  getAccountListApi,
  type AccountListParams,
} from '#/api/core/erp-base';

import AccountFormModal from './modules/account-form-modal.vue';
import { getAccountTypeLabel, getAccountTypeOptions } from './data';

defineOptions({ name: 'ErpAccount' });

const accountList = ref<Account[]>([]);
const loading = ref(false);
const total = ref(0);
const searchKeyword = ref<string>('');
const statusFilter = ref<boolean>();
const typeFilter = ref<string>();
const currentPage = ref(1);
const pageSize = ref(16);
const accountFormModalRef = ref<InstanceType<typeof AccountFormModal>>();

// 计算过滤后的结算账户列表
const filteredAccountList = computed(() => {
  let list = accountList.value;

  if (searchKeyword.value.trim()) {
    const keyword = searchKeyword.value.toLowerCase();
    list = list.filter(
      (account) =>
        account.name.toLowerCase().includes(keyword) ||
        account.number.toLowerCase().includes(keyword) ||
        account.remark?.toLowerCase().includes(keyword),
    );
  }

  if (statusFilter.value !== undefined) {
    list = list.filter((account) => account.is_active === statusFilter.value);
  }

  if (typeFilter.value) {
    list = list.filter((account) => account.type === typeFilter.value);
  }

  return list;
});

async function fetchAccountList() {
  try {
    loading.value = true;
    const params: AccountListParams = {
      page: currentPage.value,
      pageSize: pageSize.value,
      is_active: statusFilter.value,
    };
    const response = await getAccountListApi(params);
    accountList.value = response.items || [];
    total.value = response.total || 0;
  } finally {
    loading.value = false;
  }
}

/**
 * 打开添加结算账户对话框
 */
function onAddAccount() {
  accountFormModalRef.value?.open();
}

/**
 * 打开编辑结算账户对话框
 */
function onEditAccount(account: Account) {
  accountFormModalRef.value?.open(account);
}

/**
 * 删除结算账户
 */
async function onDeleteAccount(account: Account) {
  ElMessageBox.confirm(
    `确定要删除结算账户 "${account.name}" 吗？`,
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
        await deleteAccountApi(account.id);
        ElMessage.success('删除成功');
        await fetchAccountList();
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
async function onAccountFormSuccess() {
  ElMessage.success('保存成功');
  await fetchAccountList();
}

/**
 * 处理分页变化
 */
function handlePageChange(page: number) {
  currentPage.value = page;
  fetchAccountList();
}

/**
 * 处理每页数量变化
 */
function handleSizeChange(size: number) {
  pageSize.value = size;
  currentPage.value = 1;
  fetchAccountList();
}

/**
 * 获取账户类型标签颜色
 */
function getAccountTypeColor(type: string) {
  const colorMap: Record<string, 'danger' | 'info' | 'primary' | 'success' | 'warning'> = {
    cash: 'success',
    alipay: 'primary',
    wechat: 'success',
    bank_account: 'warning',
    other: 'info',
  };
  return colorMap[type] || 'info';
}

onMounted(() => {
  fetchAccountList();
});
</script>

<template>
  <Page auto-content-height>
    <ElCard shadow="never" style="border: none">
      <AccountFormModal ref="accountFormModalRef" @success="onAccountFormSuccess" />

      <!-- 搜索和操作区域 -->
      <div class="mb-4 flex flex-wrap items-center gap-3">
        <ElSelect
          v-model="typeFilter"
          placeholder="账户类型"
          clearable
          style="width: 140px"
          @change="currentPage = 1"
        >
          <ElOption
            v-for="opt in getAccountTypeOptions()"
            :key="opt.value"
            :label="opt.label"
            :value="opt.value"
          />
        </ElSelect>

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

        <ElButton :icon="Plus" type="primary" @click="onAddAccount">
          新增结算账户
        </ElButton>
      </div>

      <!-- 数据表格 -->
      <ElTable
        :data="filteredAccountList"
        v-loading="loading"
        stripe
        style="width: 100%"
      >
        <ElTableColumn type="index" label="序号" width="60" />

        <ElTableColumn prop="number" label="账户编号" min-width="120" />

        <ElTableColumn prop="name" label="账户名称" min-width="150" />

        <ElTableColumn label="账户类型" width="100" align="center">
          <template #default="{ row }">
            <ElTag :type="getAccountTypeColor(row.type)">
              {{ getAccountTypeLabel(row.type) }}
            </ElTag>
          </template>
        </ElTableColumn>

        <ElTableColumn prop="holder" label="开户人" min-width="100" />

        <ElTableColumn prop="card_number" label="账号" min-width="150" show-overflow-tooltip />

        <ElTableColumn prop="initial_balance_amount" label="初期余额" width="120" align="right">
          <template #default="{ row }">
            {{ Number(row.initial_balance_amount || 0).toFixed(2) }}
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
            <ElButton type="primary" text size="small" @click="onEditAccount(row)">
              编辑
            </ElButton>
            <ElButton type="danger" text size="small" @click="onDeleteAccount(row)">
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
