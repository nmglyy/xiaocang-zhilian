<script lang="ts" setup>
import type { FormInstance, FormRules } from 'element-plus';

import { onMounted, ref } from 'vue';

import { Page } from '@vben/common-ui';
import { Plus, RefreshCw, Trash2 } from '@vben/icons';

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
  ElSelect,
  ElSwitch,
  ElTable,
  ElTableColumn,
  ElTag,
} from 'element-plus';

import { getAllGoodsApi, type Goods } from '#/api/core/goods';
import {
  createGrouponDealMapApi,
  deleteGrouponDealMapApi,
  getGrouponDealMapListApi,
  updateGrouponDealMapApi,
  type PosGrouponDealMap,
  type PosGrouponDealMapInput,
} from '#/api/pos';

defineOptions({ name: 'PosGrouponMapManager' });

const loading = ref(false);
const submitting = ref(false);
const list = ref<PosGrouponDealMap[]>([]);
const goodsOptions = ref<Goods[]>([]);
const dialogVisible = ref(false);
const formRef = ref<FormInstance>();
const editingId = ref<string>();
const channelFilter = ref<string>();

const emptyForm = (): PosGrouponDealMapInput => ({
  channel: 'meituan',
  deal_id: '',
  goods_id: '',
  quantity: 1,
  deal_title: '',
  remark: '',
  is_active: true,
});

const formData = ref(emptyForm());

const rules: FormRules = {
  channel: [{ required: true, message: '请选择渠道', trigger: 'change' }],
  deal_id: [{ required: true, message: '请填写平台套餐/SKU ID', trigger: 'blur' }],
  goods_id: [{ required: true, message: '请选择本系统商品', trigger: 'change' }],
};

const channelOptions = [
  { label: '美团', value: 'meituan' },
  { label: '抖音', value: 'douyin' },
];

async function loadGoods() {
  try {
    goodsOptions.value = await getAllGoodsApi({ can_sale: true });
  } catch {
    goodsOptions.value = [];
  }
}

async function loadList() {
  loading.value = true;
  try {
    const res = await getGrouponDealMapListApi({
      channel: channelFilter.value || undefined,
      page: 1,
      limit: 200,
    });
    list.value = res?.list || [];
  } finally {
    loading.value = false;
  }
}

function openCreate() {
  editingId.value = undefined;
  formData.value = emptyForm();
  dialogVisible.value = true;
}

function openEdit(row: PosGrouponDealMap) {
  editingId.value = row.id;
  formData.value = {
    channel: row.channel,
    deal_id: row.deal_id,
    goods_id: row.goods_id,
    quantity: row.quantity || 1,
    deal_title: row.deal_title || '',
    remark: row.remark || '',
    is_active: row.is_active,
  };
  dialogVisible.value = true;
}

async function handleSubmit() {
  await formRef.value?.validate();
  submitting.value = true;
  try {
    if (editingId.value) {
      await updateGrouponDealMapApi(editingId.value, formData.value);
    } else {
      await createGrouponDealMapApi(formData.value);
    }
    ElMessage.success('保存成功');
    dialogVisible.value = false;
    await loadList();
  } finally {
    submitting.value = false;
  }
}

async function handleDelete(row: PosGrouponDealMap) {
  await ElMessageBox.confirm(
    `确定删除映射「${row.deal_title || row.deal_id}」？`,
    '提示',
    { type: 'warning' },
  );
  await deleteGrouponDealMapApi(row.id);
  ElMessage.success('已删除');
  await loadList();
}

onMounted(async () => {
  await Promise.all([loadGoods(), loadList()]);
});
</script>

<template>
  <Page auto-content-height>
    <ElCard shadow="never" class="h-full !border-none">
      <div class="mb-4 flex flex-wrap items-center gap-2">
        <ElSelect
          v-model="channelFilter"
          clearable
          placeholder="渠道"
          class="!w-[140px]"
          @change="loadList"
        >
          <ElOption
            v-for="opt in channelOptions"
            :key="opt.value"
            :label="opt.label"
            :value="opt.value"
          />
        </ElSelect>
        <ElButton :icon="RefreshCw" @click="loadList">刷新</ElButton>
        <ElButton type="primary" :icon="Plus" @click="openCreate">
          新增映射
        </ElButton>
        <span class="ml-2 text-xs" style="color: var(--el-text-color-secondary)">
          把美团/抖音套餐 ID 绑到本系统商品；POS 验券后即可识别对应产品
        </span>
      </div>

      <ElTable v-loading="loading" :data="list" stripe>
        <ElTableColumn label="渠道" width="90">
          <template #default="{ row }">
            <ElTag size="small">
              {{ row.channel === 'douyin' ? '抖音' : '美团' }}
            </ElTag>
          </template>
        </ElTableColumn>
        <ElTableColumn prop="deal_id" label="平台套餐/SKU ID" min-width="160" />
        <ElTableColumn prop="deal_title" label="平台套餐名" min-width="160" show-overflow-tooltip />
        <ElTableColumn label="本系统商品" min-width="180">
          <template #default="{ row }">
            <div>{{ row.goods_name }}</div>
            <div class="text-xs opacity-60">{{ row.goods_number }}</div>
          </template>
        </ElTableColumn>
        <ElTableColumn prop="quantity" label="核销数量" width="100" />
        <ElTableColumn label="状态" width="90">
          <template #default="{ row }">
            <ElTag :type="row.is_active ? 'success' : 'info'" size="small">
              {{ row.is_active ? '启用' : '停用' }}
            </ElTag>
          </template>
        </ElTableColumn>
        <ElTableColumn label="操作" width="160" fixed="right">
          <template #default="{ row }">
            <ElButton link type="primary" @click="openEdit(row)">编辑</ElButton>
            <ElButton link type="danger" :icon="Trash2" @click="handleDelete(row)">
              删除
            </ElButton>
          </template>
        </ElTableColumn>
      </ElTable>
    </ElCard>

    <ElDialog
      v-model="dialogVisible"
      :title="editingId ? '编辑映射' : '新增映射'"
      width="520px"
      append-to-body
      destroy-on-close
      align-center
    >
      <ElForm ref="formRef" :model="formData" :rules="rules" label-position="top">
        <ElFormItem label="渠道" prop="channel">
          <ElSelect v-model="formData.channel" class="w-full">
            <ElOption
              v-for="opt in channelOptions"
              :key="opt.value"
              :label="opt.label"
              :value="opt.value"
            />
          </ElSelect>
        </ElFormItem>
        <ElFormItem label="平台套餐/SKU ID" prop="deal_id">
          <ElInput
            v-model="formData.deal_id"
            placeholder="美团 dealId / 抖音 sku_id"
          />
        </ElFormItem>
        <ElFormItem label="平台套餐名称（可选）">
          <ElInput v-model="formData.deal_title" placeholder="便于识别" />
        </ElFormItem>
        <ElFormItem label="本系统商品" prop="goods_id">
          <ElSelect
            v-model="formData.goods_id"
            filterable
            class="w-full"
            placeholder="搜索选择商品"
          >
            <ElOption
              v-for="g in goodsOptions"
              :key="g.id"
              :label="`${g.name} (${g.number})`"
              :value="g.id"
            />
          </ElSelect>
        </ElFormItem>
        <ElFormItem label="每张券对应数量">
          <ElInputNumber v-model="formData.quantity" :min="0.0001" :step="1" />
        </ElFormItem>
        <ElFormItem label="启用">
          <ElSwitch v-model="formData.is_active" />
        </ElFormItem>
        <ElFormItem label="备注">
          <ElInput v-model="formData.remark" type="textarea" :rows="2" />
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
