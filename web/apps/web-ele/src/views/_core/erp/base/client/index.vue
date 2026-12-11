<script lang="ts" setup>
import type { Client } from '#/api/core/erp-base';
import type { PosLevelPointsRule } from '#/api/pos';

import { computed, onMounted, ref } from 'vue';

import { Plus, Search } from '@vben/icons';
import { Page } from '@vben/common-ui';

import {
  ElButton,
  ElCard,
  ElInput,
  ElMessage,
  ElMessageBox,
  ElOption,
  ElSelect,
  ElTable,
  ElTableColumn,
  ElTag,
} from 'element-plus';

import {
  deleteClientApi,
  getClientListApi,
  type ClientListParams,
} from '#/api/core/erp-base';
import { getPosSystemConfigApi } from '#/api/pos';

import ClientFormModal from './modules/client-form-modal.vue';

defineOptions({ name: 'ErpClient' });

const clientList = ref<Client[]>([]);
const loading = ref(false);
const total = ref(0);
const searchKeyword = ref<string>('');
const statusFilter = ref<boolean>();
const currentPage = ref(1);
const pageSize = ref(16);
const clientFormModalRef = ref<InstanceType<typeof ClientFormModal>>();
const levelLabelMap = ref<Record<string, string>>({
  normal: '普通会员',
  silver: '银卡会员',
  gold: '金卡会员',
  platinum: '白金会员',
  diamond: '钻石会员',
});

const filteredClientList = computed(() => {
  let list = clientList.value;

  if (searchKeyword.value.trim()) {
    const keyword = searchKeyword.value.toLowerCase();
    list = list.filter(
      (client) =>
        client.name.toLowerCase().includes(keyword) ||
        client.number.toLowerCase().includes(keyword) ||
        client.remark?.toLowerCase().includes(keyword),
    );
  }

  if (statusFilter.value !== undefined) {
    list = list.filter((client) => client.is_active === statusFilter.value);
  }

  return list;
});

async function fetchLevelMap() {
  try {
    const config = await getPosSystemConfigApi();
    const rules = Array.isArray(config.level_points_rules) ? config.level_points_rules : [];
    if (rules.length > 0) {
      levelLabelMap.value = rules.reduce<Record<string, string>>((acc, item: PosLevelPointsRule) => {
        if (item.level) {
          acc[item.level] = item.label || item.level;
        }
        return acc;
      }, {});
    }
  } catch {
    // ignore, fallback to defaults
  }
}

async function fetchClientList() {
  try {
    loading.value = true;
    const params: ClientListParams = {
      page: currentPage.value,
      pageSize: pageSize.value,
      is_active: statusFilter.value,
    };
    const response = await getClientListApi(params);
    clientList.value = response.items || [];
    total.value = response.total || 0;
  } finally {
    loading.value = false;
  }
}

function onAddClient() {
  clientFormModalRef.value?.open();
}

function onEditClient(client: Client) {
  clientFormModalRef.value?.open(client);
}

async function onDeleteClient(client: Client) {
  ElMessageBox.confirm(`确定要删除客户 "${client.name}" 吗？`, '删除确认', {
    confirmButtonText: '确定',
    cancelButtonText: '取消',
    type: 'warning',
    showClose: false,
  })
    .then(async () => {
      try {
        await deleteClientApi(client.id);
        ElMessage.success('删除成功');
        await fetchClientList();
      } catch {
        ElMessage.error('删除失败');
      }
    })
    .catch(() => {});
}

async function onClientFormSuccess() {
  ElMessage.success('保存成功');
  await fetchClientList();
}

function handlePageChange(page: number) {
  currentPage.value = page;
  fetchClientList();
}

function handleSizeChange(size: number) {
  pageSize.value = size;
  currentPage.value = 1;
  fetchClientList();
}

function getLevelLabel(client: Client) {
  return client.level_display || levelLabelMap.value[client.level] || client.level || '-';
}

function getLevelType(level: string) {
  const typeMap: Record<string, 'danger' | 'success' | 'warning' | undefined> = {
    normal: undefined,
    silver: 'success',
    gold: 'warning',
    platinum: 'danger',
    diamond: 'danger',
  };
  return typeMap[level];
}

function getClientPoints(client: Client) {
  return client.available_points ?? 0;
}

function getClientCouponCount(client: Client) {
  return client.coupon_count ?? 0;
}

onMounted(async () => {
  await fetchLevelMap();
  await fetchClientList();
});
</script>

<template>
  <Page auto-content-height>
    <ElCard shadow="never" style="border: none">
      <ClientFormModal ref="clientFormModalRef" @success="onClientFormSuccess" />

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

        <ElButton :icon="Plus" type="primary" @click="onAddClient">
          新增客户
        </ElButton>
      </div>

      <ElTable
        :data="filteredClientList"
        v-loading="loading"
        stripe
        style="width: 100%"
      >
        <ElTableColumn type="index" label="序号" width="60" />
        <ElTableColumn prop="number" label="客户编号" min-width="120" />
        <ElTableColumn prop="name" label="客户名称" min-width="150" />

        <ElTableColumn label="客户等级" width="120" align="center">
          <template #default="{ row }">
            <ElTag v-if="getLevelType(row.level)" :type="getLevelType(row.level)">
              {{ getLevelLabel(row) }}
            </ElTag>
            <span v-else>{{ getLevelLabel(row) }}</span>
          </template>
        </ElTableColumn>

        <ElTableColumn label="客户积分" width="100" align="right">
          <template #default="{ row }">
            {{ getClientPoints(row) }}
          </template>
        </ElTableColumn>

        <ElTableColumn label="优惠券" width="90" align="right">
          <template #default="{ row }">
            {{ getClientCouponCount(row) }}
          </template>
        </ElTableColumn>

        <ElTableColumn prop="contact" label="联系人" min-width="100" />
        <ElTableColumn prop="phone" label="手机号" min-width="120" />
        <ElTableColumn prop="email" label="邮箱" min-width="150" show-overflow-tooltip />
        <ElTableColumn prop="address" label="地址" min-width="180" show-overflow-tooltip />

        <ElTableColumn prop="initial_arrears_amount" label="初期欠款" width="100" align="right">
          <template #default="{ row }">
            {{ row.initial_arrears_amount ?? 0 }}
          </template>
        </ElTableColumn>
        <ElTableColumn prop="credit_limit" label="信用额度" width="110" align="right">
          <template #default="{ row }">
            {{ Number(row.credit_limit || 0) > 0 ? row.credit_limit : '不限' }}
          </template>
        </ElTableColumn>

        <ElTableColumn prop="remark" label="备注" min-width="160" show-overflow-tooltip />

        <ElTableColumn label="状态" width="90" align="center">
          <template #default="{ row }">
            <ElTag :type="row.is_active ? 'success' : 'info'">
              {{ row.is_active ? '激活' : '冻结' }}
            </ElTag>
          </template>
        </ElTableColumn>

        <ElTableColumn label="操作" fixed="right" width="160" align="center">
          <template #default="{ row }">
            <ElButton link type="primary" @click="onEditClient(row)">编辑</ElButton>
            <ElButton link type="danger" @click="onDeleteClient(row)">删除</ElButton>
          </template>
        </ElTableColumn>
      </ElTable>

      <div class="mt-4 flex justify-end">
        <el-pagination
          :current-page="currentPage"
          :page-size="pageSize"
          :page-sizes="[16, 32, 64, 128]"
          :total="total"
          background
          layout="total, sizes, prev, pager, next, jumper"
          @current-change="handlePageChange"
          @size-change="handleSizeChange"
        />
      </div>
    </ElCard>
  </Page>
</template>
