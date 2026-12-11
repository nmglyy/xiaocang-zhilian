<script lang="ts" setup>
import type { FormInstance, FormRules } from 'element-plus';

import { onMounted, ref } from 'vue';

import { Page } from '@vben/common-ui';
import { Plus, RefreshCw, Search, Trash2 } from '@vben/icons';

import {
  ElButton,
  ElCard,
  ElDatePicker,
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
  batchIssuePosCouponApi,
  createPosCouponApi,
  deletePosCouponApi,
  getPosCouponListApi,
  updatePosCouponApi,
  type PosCoupon,
  type PosCouponCreateInput,
} from '#/api/pos';
import { getAllClientApi } from '#/api/core/erp-base';

defineOptions({ name: 'PosCouponManager' });

type ClientOption = { id: string; name: string; number?: string };

const loading = ref(false);
const submitting = ref(false);
const couponList = ref<PosCoupon[]>([]);
const total = ref(0);
const currentPage = ref(1);
const pageSize = ref(10);
const searchKeyword = ref('');
const typeFilter = ref<string>();
const statusFilter = ref<string>();
const activeFilter = ref<boolean>();
const dialogVisible = ref(false);
const issueMode = ref<'single' | 'batch'>('single');
const formRef = ref<FormInstance>();
const clientOptions = ref<ClientOption[]>([]);
const editingId = ref<string>();

const couponTypeOptions = [
  { label: '现金券', value: 'cash' },
  { label: '折扣券', value: 'discount' },
  { label: '礼品券', value: 'gift' },
];

const statusOptions = [
  { label: '可用', value: 'valid' },
  { label: '已用完', value: 'used' },
  { label: '已过期', value: 'expired' },
  { label: '已停用', value: 'inactive' },
];

const emptyForm = (): PosCouponCreateInput & {
  client_ids?: string[];
  date_range?: [string, string];
} => {
  const now = new Date();
  const end = new Date(now.getTime() + 30 * 24 * 3600 * 1000);
  const fmt = (d: Date) => {
    const pad = (n: number) => String(n).padStart(2, '0');
    return `${d.getFullYear()}-${pad(d.getMonth() + 1)}-${pad(d.getDate())} ${pad(d.getHours())}:${pad(d.getMinutes())}:${pad(d.getSeconds())}`;
  };
  return {
    name: '',
    coupon_type: 'cash',
    discount_value: 10,
    min_amount: 0,
    client_id: undefined,
    client_ids: [],
    start_date: fmt(now),
    end_date: fmt(end),
    date_range: [fmt(now), fmt(end)],
    max_usage: 1,
    is_active: true,
  };
};

const formData = ref(emptyForm());

const rules: FormRules = {
  name: [{ required: true, message: '请输入优惠券名称', trigger: 'blur' }],
  coupon_type: [{ required: true, message: '请选择券类型', trigger: 'change' }],
  discount_value: [{ required: true, message: '请输入优惠面值', trigger: 'blur' }],
  date_range: [{ required: true, message: '请选择有效期', trigger: 'change' }],
};

function resetForm() {
  formData.value = emptyForm();
  editingId.value = undefined;
  formRef.value?.clearValidate();
}

async function fetchClients() {
  const clients = await getAllClientApi();
  clientOptions.value = (clients || []).map((item) => ({
    id: item.id,
    name: item.name,
    number: item.number,
  }));
}

async function fetchList() {
  loading.value = true;
  try {
    const response = await getPosCouponListApi({
      page: currentPage.value,
      pageSize: pageSize.value,
      name: searchKeyword.value.trim() || undefined,
      coupon_type: typeFilter.value,
      is_active: activeFilter.value,
      status: statusFilter.value,
    });
    couponList.value = response.items || [];
    total.value = response.total || 0;
  } finally {
    loading.value = false;
  }
}

function openCreate(mode: 'single' | 'batch' = 'single') {
  issueMode.value = mode;
  resetForm();
  dialogVisible.value = true;
}

async function openEdit(row: PosCoupon) {
  issueMode.value = 'single';
  resetForm();
  editingId.value = row.id;
  formData.value = {
    name: row.name,
    coupon_type: row.coupon_type,
    discount_value: row.discount_value,
    min_amount: row.min_amount,
    client_id: row.client_id || undefined,
    client_ids: row.client_id ? [row.client_id] : [],
    start_date: row.start_date,
    end_date: row.end_date,
    date_range: [row.start_date, row.end_date],
    max_usage: row.max_usage,
    is_active: row.is_active,
  };
  dialogVisible.value = true;
}

async function handleDelete(row: PosCoupon) {
  try {
    await ElMessageBox.confirm(`确定删除优惠券「${row.name}」吗？`, '删除确认', {
      type: 'warning',
    });
  } catch {
    return;
  }
  await deletePosCouponApi(row.id);
  ElMessage.success('删除成功');
  if (couponList.value.length === 1 && currentPage.value > 1) {
    currentPage.value -= 1;
  }
  await fetchList();
}

async function handleSubmit() {
  await formRef.value?.validate();
  const range = formData.value.date_range;
  if (!range || range.length !== 2) {
    ElMessage.warning('请选择有效期');
    return;
  }
  submitting.value = true;
  try {
    const payload: PosCouponCreateInput = {
      name: formData.value.name.trim(),
      coupon_type: formData.value.coupon_type,
      discount_value: Number(formData.value.discount_value || 0),
      min_amount: Number(formData.value.min_amount || 0),
      start_date: range[0],
      end_date: range[1],
      max_usage: Math.max(Number(formData.value.max_usage || 1), 1),
      is_active: !!formData.value.is_active,
    };

    if (editingId.value) {
      await updatePosCouponApi(editingId.value, {
        ...payload,
        client_id: formData.value.client_id || null,
      });
      ElMessage.success('更新成功');
    } else if (issueMode.value === 'batch') {
      const clientIds = formData.value.client_ids || [];
      if (!clientIds.length) {
        ElMessage.warning('请选择至少一个会员');
        return;
      }
      const result = await batchIssuePosCouponApi({
        ...payload,
        client_ids: clientIds,
      });
      ElMessage.success(`已发放 ${result?.count ?? clientIds.length} 张优惠券`);
    } else {
      await createPosCouponApi({
        ...payload,
        client_id: formData.value.client_id || null,
      });
      ElMessage.success('创建成功');
    }
    dialogVisible.value = false;
    await fetchList();
  } finally {
    submitting.value = false;
  }
}

function statusTagType(status?: string) {
  if (status === '可用') return 'success';
  if (status === '已用完') return 'info';
  if (status === '已过期') return 'warning';
  if (status === '已停用') return 'danger';
  return '';
}

onMounted(async () => {
  await Promise.all([fetchClients(), fetchList()]);
});
</script>

<template>
  <Page auto-content-height>
    <ElCard shadow="never">
      <template #header>
        <div class="flex flex-wrap items-center justify-between gap-3">
          <span class="text-base font-medium">发券管理</span>
          <div class="flex flex-wrap gap-2">
            <ElButton type="primary" @click="openCreate('single')">
              <Plus class="mr-1 size-4" /> 单张发券
            </ElButton>
            <ElButton @click="openCreate('batch')">
              <Plus class="mr-1 size-4" /> 批量发券
            </ElButton>
          </div>
        </div>
      </template>

      <div class="mb-4 flex flex-wrap gap-3">
        <ElInput
          v-model="searchKeyword"
          clearable
          placeholder="优惠券名称"
          style="width: 200px"
          @keyup.enter="fetchList"
        />
        <ElSelect
          v-model="typeFilter"
          clearable
          placeholder="券类型"
          style="width: 140px"
        >
          <ElOption
            v-for="item in couponTypeOptions"
            :key="item.value"
            :label="item.label"
            :value="item.value"
          />
        </ElSelect>
        <ElSelect
          v-model="statusFilter"
          clearable
          placeholder="状态"
          style="width: 140px"
        >
          <ElOption
            v-for="item in statusOptions"
            :key="item.value"
            :label="item.label"
            :value="item.value"
          />
        </ElSelect>
        <ElSelect
          v-model="activeFilter"
          clearable
          placeholder="启用状态"
          style="width: 140px"
        >
          <ElOption :value="true" label="启用" />
          <ElOption :value="false" label="停用" />
        </ElSelect>
        <ElButton type="primary" @click="fetchList">
          <Search class="mr-1 size-4" /> 查询
        </ElButton>
        <ElButton
          @click="
            () => {
              searchKeyword = '';
              typeFilter = undefined;
              statusFilter = undefined;
              activeFilter = undefined;
              currentPage = 1;
              fetchList();
            }
          "
        >
          <RefreshCw class="mr-1 size-4" /> 重置
        </ElButton>
      </div>

      <ElTable v-loading="loading" :data="couponList" border stripe>
        <ElTableColumn prop="name" label="名称" min-width="160" />
        <ElTableColumn label="类型" width="100">
          <template #default="{ row }">
            {{ row.coupon_type_display || row.coupon_type }}
          </template>
        </ElTableColumn>
        <ElTableColumn prop="discount_value" label="面值/折扣" width="110" />
        <ElTableColumn prop="min_amount" label="门槛" width="100" />
        <ElTableColumn label="会员" min-width="140">
          <template #default="{ row }">
            {{ row.client_name || '-' }}
          </template>
        </ElTableColumn>
        <ElTableColumn label="有效期" min-width="220">
          <template #default="{ row }">
            <div class="text-xs leading-5">
              <div>{{ row.start_date }}</div>
              <div>{{ row.end_date }}</div>
            </div>
          </template>
        </ElTableColumn>
        <ElTableColumn label="使用次数" width="110">
          <template #default="{ row }">
            {{ row.usage_count }}/{{ row.max_usage }}
          </template>
        </ElTableColumn>
        <ElTableColumn label="状态" width="100">
          <template #default="{ row }">
            <ElTag :type="statusTagType(row.status_display)" size="small">
              {{ row.status_display || '-' }}
            </ElTag>
          </template>
        </ElTableColumn>
        <ElTableColumn label="操作" width="160" fixed="right">
          <template #default="{ row }">
            <ElButton link type="primary" @click="openEdit(row)">编辑</ElButton>
            <ElButton link type="danger" @click="handleDelete(row)">
              <Trash2 class="mr-1 size-3.5" />删除
            </ElButton>
          </template>
        </ElTableColumn>
      </ElTable>

      <div class="mt-4 flex justify-end">
        <ElPagination
          v-model:current-page="currentPage"
          v-model:page-size="pageSize"
          :total="total"
          layout="total, sizes, prev, pager, next"
          :page-sizes="[10, 20, 50]"
          @current-change="fetchList"
          @size-change="
            () => {
              currentPage = 1;
              fetchList();
            }
          "
        />
      </div>
    </ElCard>

    <ElDialog
      v-model="dialogVisible"
      :title="
        editingId
          ? '编辑优惠券'
          : issueMode === 'batch'
            ? '批量发券'
            : '单张发券'
      "
      width="640px"
      destroy-on-close
    >
      <ElForm ref="formRef" :model="formData" :rules="rules" label-position="top">
        <ElFormItem label="优惠券名称" prop="name">
          <ElInput v-model="formData.name" placeholder="例如：满100减20" />
        </ElFormItem>
        <div class="grid grid-cols-2 gap-x-4">
          <ElFormItem label="券类型" prop="coupon_type">
            <ElSelect v-model="formData.coupon_type" style="width: 100%">
              <ElOption
                v-for="item in couponTypeOptions"
                :key="item.value"
                :label="item.label"
                :value="item.value"
              />
            </ElSelect>
          </ElFormItem>
          <ElFormItem
            :label="formData.coupon_type === 'discount' ? '折扣(%)' : '面值(元)'"
            prop="discount_value"
          >
            <ElInputNumber
              v-model="formData.discount_value"
              :min="0"
              :precision="2"
              style="width: 100%"
            />
          </ElFormItem>
        </div>
        <div class="grid grid-cols-2 gap-x-4">
          <ElFormItem label="使用门槛(元)">
            <ElInputNumber
              v-model="formData.min_amount"
              :min="0"
              :precision="2"
              style="width: 100%"
            />
          </ElFormItem>
          <ElFormItem label="最大使用次数">
            <ElInputNumber
              v-model="formData.max_usage"
              :min="1"
              :precision="0"
              style="width: 100%"
            />
          </ElFormItem>
        </div>
        <ElFormItem label="有效期" prop="date_range">
          <ElDatePicker
            v-model="formData.date_range"
            type="datetimerange"
            value-format="YYYY-MM-DD HH:mm:ss"
            start-placeholder="开始时间"
            end-placeholder="结束时间"
            style="width: 100%"
          />
        </ElFormItem>
        <ElFormItem
          v-if="issueMode === 'batch' && !editingId"
          label="发放会员"
          required
        >
          <ElSelect
            v-model="formData.client_ids"
            multiple
            filterable
            collapse-tags
            collapse-tags-tooltip
            placeholder="请选择会员"
            style="width: 100%"
          >
            <ElOption
              v-for="item in clientOptions"
              :key="item.id"
              :label="`${item.name}${item.number ? ` (${item.number})` : ''}`"
              :value="item.id"
            />
          </ElSelect>
        </ElFormItem>
        <ElFormItem v-else label="绑定会员">
          <ElSelect
            v-model="formData.client_id"
            clearable
            filterable
            placeholder="可不选（未绑定会员）"
            style="width: 100%"
          >
            <ElOption
              v-for="item in clientOptions"
              :key="item.id"
              :label="`${item.name}${item.number ? ` (${item.number})` : ''}`"
              :value="item.id"
            />
          </ElSelect>
        </ElFormItem>
        <ElFormItem label="启用">
          <ElSwitch v-model="formData.is_active" />
        </ElFormItem>
      </ElForm>
      <template #footer>
        <ElButton @click="dialogVisible = false">取消</ElButton>
        <ElButton type="primary" :loading="submitting" @click="handleSubmit">
          确定
        </ElButton>
      </template>
    </ElDialog>
  </Page>
</template>
