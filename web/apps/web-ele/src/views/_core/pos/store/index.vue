<script lang="ts" setup>
import type { FormInstance, FormRules } from 'element-plus';

import { computed, onMounted, ref } from 'vue';

import { Page } from '@vben/common-ui';
import { Edit, Plus, RefreshCw, Search, Trash2 } from '@vben/icons';

import {
  ElButton,
  ElCard,
  ElDialog,
  ElForm,
  ElFormItem,
  ElInput,
  ElInputNumber,
  ElMessage,
  ElMessageBox,
  ElOption,
  ElPagination,
  ElSelect,
  ElSwitch,
  ElTable,
  ElTableColumn,
  ElTag,
} from 'element-plus';

import {
  createPosStoreApi,
  deletePosStoreApi,
  getPosStoreDetailApi,
  getPosStoreListApi,
  updatePosStoreApi,
  type PosStore,
  type PosStoreCreateInput,
} from '#/api/pos';
import { getAllAccountApi, getAllWarehouseApi } from '#/api/core/erp-base';
import { getUserOptionsApi } from '#/api/core/user';

defineOptions({ name: 'PosStoreManager' });

type UserOption = { id: string; name: string; username: string };

const loading = ref(false);
const submitting = ref(false);
const storeList = ref<PosStore[]>([]);
const total = ref(0);
const currentPage = ref(1);
const pageSize = ref(10);
const searchKeyword = ref('');
const statusFilter = ref<boolean>();
const dialogVisible = ref(false);
const editMode = ref<'create' | 'edit'>('create');
const formRef = ref<FormInstance>();

const warehouseOptions = ref<Array<{ id: string; name: string }>>([]);
const accountOptions = ref<Array<{ id: string; name: string }>>([]);
const userOptions = ref<UserOption[]>([]);
const suggestedAmountsText = ref('[100, 200, 500]');
const bonusRulesText = ref('[]');

const emptyFormState = (): PosStoreCreateInput & { id?: string } => ({
  code: '',
  name: '',
  logo: '',
  phone: '',
  address: '',
  currency: 'CNY',
  is_active: true,
  warehouse_id: undefined,
  user_ids: [],
  recharge_enabled: true,
  recharge_min_amount: 0,
  recharge_suggested_amounts: [100, 200, 500],
  recharge_bonus_rules: [],
  cash_account_id: undefined,
  wechat_account_id: undefined,
  alipay_account_id: undefined,
});

const formData = ref<PosStoreCreateInput & { id?: string }>(emptyFormState());

const rules: FormRules = {
  code: [{ required: true, message: '请输入门店编码', trigger: 'blur' }],
  name: [{ required: true, message: '请输入门店名称', trigger: 'blur' }],
};

const warehouseNameMap = computed(() =>
  new Map(warehouseOptions.value.map((item) => [item.id, item.name])),
);

const userNameMap = computed(() =>
  new Map(
    userOptions.value.map((item) => [
      item.id,
      item.name || item.username || item.id,
    ]),
  ),
);
const accountNameMap = computed(() =>
  new Map(accountOptions.value.map((item) => [item.id, item.name])),
);

function resetForm() {
  formData.value = emptyFormState();
  suggestedAmountsText.value = JSON.stringify(
    formData.value.recharge_suggested_amounts,
  );
  bonusRulesText.value = JSON.stringify(formData.value.recharge_bonus_rules);
  formRef.value?.clearValidate();
}

function getUserLabels(userIds?: string[]) {
  return (userIds || [])
    .map((id) => userNameMap.value.get(id))
    .filter(Boolean)
    .join('、');
}

async function fetchOptions() {
  const [accounts, warehouses, users] = await Promise.all([
    getAllAccountApi(),
    getAllWarehouseApi(),
    getUserOptionsApi(),
  ]);

  accountOptions.value = (accounts || []).map((item) => ({
    id: item.id,
    name: item.name,
  }));
  warehouseOptions.value = (warehouses || []).map((item) => ({
    id: item.id,
    name: item.name,
  }));
  userOptions.value = users || [];
}

async function fetchStoreList() {
  try {
    loading.value = true;
    const response = await getPosStoreListApi({
      page: currentPage.value,
      pageSize: pageSize.value,
      name: searchKeyword.value.trim() || undefined,
      is_active: statusFilter.value,
    });
    storeList.value = response.items || [];
    total.value = response.total || 0;
  } finally {
    loading.value = false;
  }
}

function handleCreate() {
  editMode.value = 'create';
  resetForm();
  dialogVisible.value = true;
}

async function handleEdit(row: PosStore) {
  editMode.value = 'edit';
  resetForm();

  const detail = await getPosStoreDetailApi(row.id);
  formData.value = {
    id: detail.id,
    code: detail.code,
    name: detail.name,
    logo: detail.logo || '',
    phone: detail.phone || '',
    address: detail.address || '',
    currency: detail.currency || 'CNY',
    is_active: detail.is_active,
    warehouse_id: detail.warehouse_id,
    user_ids: detail.user_ids || [],
    cash_account_id: detail.cash_account_id,
    wechat_account_id: detail.wechat_account_id,
    alipay_account_id: detail.alipay_account_id,
    recharge_enabled: detail.recharge_enabled ?? true,
    recharge_min_amount: detail.recharge_min_amount ?? 0,
    recharge_suggested_amounts: detail.recharge_suggested_amounts || [],
    recharge_bonus_rules: detail.recharge_bonus_rules || [],
  };
  suggestedAmountsText.value = JSON.stringify(
    formData.value.recharge_suggested_amounts || [],
  );
  bonusRulesText.value = JSON.stringify(formData.value.recharge_bonus_rules || []);
  dialogVisible.value = true;
}

async function handleDelete(row: PosStore) {
  try {
    await ElMessageBox.confirm(`确定删除门店“${row.name}”吗？`, '删除确认', {
      confirmButtonText: '确定',
      cancelButtonText: '取消',
      type: 'warning',
    });
  } catch {
    return;
  }

  await deletePosStoreApi(row.id);
  ElMessage.success('删除成功');

  if (storeList.value.length === 1 && currentPage.value > 1) {
    currentPage.value -= 1;
  }
  await fetchStoreList();
}

function parseJsonField<T>(value: string, fieldName: string): T {
  try {
    return JSON.parse(value) as T;
  } catch {
    throw new Error(`${fieldName} 需要填写有效的 JSON`);
  }
}

function buildPayload(): PosStoreCreateInput {
  const rechargeSuggestedAmounts = parseJsonField<number[]>(
    suggestedAmountsText.value || '[]',
    '充值推荐金额',
  );
  const rechargeBonusRules = parseJsonField<any[]>(
    bonusRulesText.value || '[]',
    '充值赠送规则',
  );

  if (!Array.isArray(rechargeSuggestedAmounts)) {
    throw new Error('充值推荐金额必须是数组');
  }
  if (!Array.isArray(rechargeBonusRules)) {
    throw new Error('充值赠送规则必须是数组');
  }

  return {
    code: formData.value.code.trim(),
    name: formData.value.name.trim(),
    logo: formData.value.logo?.trim() || '',
    phone: formData.value.phone?.trim() || '',
    address: formData.value.address?.trim() || '',
    currency: formData.value.currency?.trim() || 'CNY',
    is_active: !!formData.value.is_active,
    warehouse_id: formData.value.warehouse_id || undefined,
    user_ids: formData.value.user_ids || [],
    cash_account_id: formData.value.cash_account_id || undefined,
    wechat_account_id: formData.value.wechat_account_id || undefined,
    alipay_account_id: formData.value.alipay_account_id || undefined,
    recharge_enabled: !!formData.value.recharge_enabled,
    recharge_min_amount: Number(formData.value.recharge_min_amount || 0),
    recharge_suggested_amounts: rechargeSuggestedAmounts,
    recharge_bonus_rules: rechargeBonusRules,
  };
}

async function handleSubmit() {
  try {
    await formRef.value?.validate();
    submitting.value = true;

    const payload = buildPayload();
    if (editMode.value === 'create') {
      await createPosStoreApi(payload);
      ElMessage.success('门店创建成功');
    } else if (formData.value.id) {
      await updatePosStoreApi(formData.value.id, payload);
      ElMessage.success('门店更新成功');
    }

    dialogVisible.value = false;
    await fetchStoreList();
  } catch (error) {
    if (error instanceof Error) {
      ElMessage.error(error.message);
    }
  } finally {
    submitting.value = false;
  }
}

function handlePageChange(page: number) {
  currentPage.value = page;
  fetchStoreList();
}

function handleSizeChange(size: number) {
  pageSize.value = size;
  currentPage.value = 1;
  fetchStoreList();
}

function handleSearch() {
  currentPage.value = 1;
  fetchStoreList();
}

async function handleRefresh() {
  await fetchOptions();
  await fetchStoreList();
}

onMounted(async () => {
  await handleRefresh();
});
</script>

<template>
  <Page auto-content-height>
    <ElCard shadow="never" style="border: none">
      <div class="mb-4 flex flex-wrap items-center gap-3">
        <ElInput
          v-model="searchKeyword"
          clearable
          placeholder="搜索门店名称"
          :prefix-icon="Search"
          style="width: 220px"
          @keyup.enter="handleSearch"
        />
        <ElSelect
          v-model="statusFilter"
          clearable
          placeholder="启用状态"
          style="width: 140px"
        >
          <ElOption :value="true" label="启用" />
          <ElOption :value="false" label="禁用" />
        </ElSelect>
        <ElButton type="primary" :icon="Search" @click="handleSearch">
          查询
        </ElButton>
        <ElButton :icon="RefreshCw" @click="handleRefresh">
          刷新
        </ElButton>
        <ElButton type="primary" :icon="Plus" @click="handleCreate">
          新建门店
        </ElButton>
      </div>

      <ElTable :data="storeList" v-loading="loading" stripe style="width: 100%">
        <ElTableColumn type="index" label="序号" width="60" />
        <ElTableColumn prop="code" label="门店编码" min-width="130" />
        <ElTableColumn prop="name" label="门店名称" min-width="160" />
        <ElTableColumn label="关联仓库" min-width="140">
          <template #default="{ row }">
            {{ row.warehouse_name || warehouseNameMap.get(row.warehouse_id || '') || '-' }}
          </template>
        </ElTableColumn>
        <ElTableColumn label="关联用户" min-width="220" show-overflow-tooltip>
          <template #default="{ row }">
            {{ getUserLabels(row.user_ids) || '-' }}
          </template>
        </ElTableColumn>
        <ElTableColumn label="默认收款账户" min-width="260" show-overflow-tooltip>
          <template #default="{ row }">
            现金: {{ row.cash_account_name || accountNameMap.get(row.cash_account_id || '') || '-' }}
            / 微信: {{ row.wechat_account_name || accountNameMap.get(row.wechat_account_id || '') || '-' }}
            / 支付宝: {{ row.alipay_account_name || accountNameMap.get(row.alipay_account_id || '') || '-' }}
          </template>
        </ElTableColumn>
        <ElTableColumn prop="phone" label="联系电话" min-width="140" />
        <ElTableColumn prop="currency" label="币种" width="90" align="center" />
        <ElTableColumn label="启用" width="90" align="center">
          <template #default="{ row }">
            <ElTag :type="row.is_active ? 'success' : 'danger'">
              {{ row.is_active ? '启用' : '禁用' }}
            </ElTag>
          </template>
        </ElTableColumn>
        <ElTableColumn label="允许充值" width="100" align="center">
          <template #default="{ row }">
            <ElTag :type="row.recharge_enabled ? 'success' : 'info'">
              {{ row.recharge_enabled ? '是' : '否' }}
            </ElTag>
          </template>
        </ElTableColumn>
        <ElTableColumn
          prop="sys_create_datetime"
          label="创建时间"
          min-width="180"
          show-overflow-tooltip
        />
        <ElTableColumn label="操作" width="150" align="center" fixed="right">
          <template #default="{ row }">
            <ElButton text type="primary" :icon="Edit" @click="handleEdit(row)">
              编辑
            </ElButton>
            <ElButton text type="danger" :icon="Trash2" @click="handleDelete(row)">
              删除
            </ElButton>
          </template>
        </ElTableColumn>
      </ElTable>

      <div class="mt-4 flex justify-end">
        <ElPagination
          background
          layout="total, sizes, prev, pager, next, jumper"
          :current-page="currentPage"
          :page-size="pageSize"
          :page-sizes="[10, 20, 50, 100]"
          :total="total"
          @current-change="handlePageChange"
          @size-change="handleSizeChange"
        />
      </div>
    </ElCard>

    <ElDialog
      v-model="dialogVisible"
      :title="editMode === 'create' ? '新建门店' : '编辑门店'"
      width="720px"
      destroy-on-close
    >
      <ElForm ref="formRef" :model="formData" :rules="rules" label-width="110px">
        <div class="grid grid-cols-2 gap-x-4">
          <ElFormItem label="门店编码" prop="code">
            <ElInput v-model="formData.code" placeholder="请输入门店编码" />
          </ElFormItem>
          <ElFormItem label="门店名称" prop="name">
            <ElInput v-model="formData.name" placeholder="请输入门店名称" />
          </ElFormItem>
          <ElFormItem label="联系电话" prop="phone">
            <ElInput v-model="formData.phone" placeholder="请输入联系电话" />
          </ElFormItem>
          <ElFormItem label="币种" prop="currency">
            <ElInput v-model="formData.currency" placeholder="默认 CNY" />
          </ElFormItem>
        </div>

        <ElFormItem label="Logo 地址" prop="logo">
          <ElInput v-model="formData.logo" placeholder="请输入门店 Logo 地址" />
        </ElFormItem>
        <ElFormItem label="门店地址" prop="address">
          <ElInput v-model="formData.address" placeholder="请输入门店地址" />
        </ElFormItem>
        <ElFormItem label="关联仓库" prop="warehouse_id">
          <ElSelect
            v-model="formData.warehouse_id"
            clearable
            filterable
            placeholder="请选择关联仓库"
            style="width: 100%"
          >
            <ElOption
              v-for="item in warehouseOptions"
              :key="item.id"
              :label="item.name"
              :value="item.id"
            />
          </ElSelect>
        </ElFormItem>
        <ElFormItem label="关联用户" prop="user_ids">
          <ElSelect
            v-model="formData.user_ids"
            clearable
            collapse-tags
            collapse-tags-tooltip
            filterable
            multiple
            placeholder="请选择门店用户"
            style="width: 100%"
          >
            <ElOption
              v-for="item in userOptions"
              :key="item.id"
              :label="item.name || item.username"
              :value="item.id"
            />
          </ElSelect>
        </ElFormItem>
        <div class="grid grid-cols-2 gap-x-4">
          <ElFormItem label="默认现金账户" prop="cash_account_id">
            <ElSelect
              v-model="formData.cash_account_id"
              clearable
              filterable
              placeholder="请选择现金账户"
              style="width: 100%"
            >
              <ElOption
                v-for="item in accountOptions"
                :key="item.id"
                :label="item.name"
                :value="item.id"
              />
            </ElSelect>
          </ElFormItem>
          <ElFormItem label="默认微信账户" prop="wechat_account_id">
            <ElSelect
              v-model="formData.wechat_account_id"
              clearable
              filterable
              placeholder="请选择微信账户"
              style="width: 100%"
            >
              <ElOption
                v-for="item in accountOptions"
                :key="item.id"
                :label="item.name"
                :value="item.id"
              />
            </ElSelect>
          </ElFormItem>
        </div>
        <ElFormItem label="默认支付宝账户" prop="alipay_account_id">
          <ElSelect
            v-model="formData.alipay_account_id"
            clearable
            filterable
            placeholder="请选择支付宝账户"
            style="width: 100%"
          >
            <ElOption
              v-for="item in accountOptions"
              :key="item.id"
              :label="item.name"
              :value="item.id"
            />
          </ElSelect>
        </ElFormItem>

        <div class="grid grid-cols-2 gap-x-4">
          <ElFormItem label="启用状态" prop="is_active">
            <ElSwitch v-model="formData.is_active" />
          </ElFormItem>
          <ElFormItem label="允许充值" prop="recharge_enabled">
            <ElSwitch v-model="formData.recharge_enabled" />
          </ElFormItem>
        </div>

        <ElFormItem label="最小充值金额" prop="recharge_min_amount">
          <ElInputNumber
            v-model="formData.recharge_min_amount"
            :min="0"
            :precision="2"
            style="width: 100%"
          />
        </ElFormItem>
        <ElFormItem label="推荐金额(JSON)">
          <ElInput
            v-model="suggestedAmountsText"
            type="textarea"
            :rows="3"
            placeholder='例如: [100, 200, 500]'
          />
        </ElFormItem>
        <ElFormItem label="赠送规则(JSON)">
          <ElInput
            v-model="bonusRulesText"
            type="textarea"
            :rows="4"
            placeholder='例如: [{"amount": 500, "bonus": 50}]'
          />
        </ElFormItem>
      </ElForm>

      <template #footer>
        <ElButton @click="dialogVisible = false">取消</ElButton>
        <ElButton type="primary" :loading="submitting" @click="handleSubmit">
          保存
        </ElButton>
      </template>
    </ElDialog>
  </Page>
</template>
