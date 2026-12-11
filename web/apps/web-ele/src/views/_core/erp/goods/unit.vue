<script lang="ts" setup>
import type {
  GoodsUnitCreate,
  GoodsUnitListItem,
} from '#/api/core/goods';

import { reactive, ref } from 'vue';

import { Page } from '@vben/common-ui';
import { $t } from '@vben/locales';
import { Edit, Plus, Trash2 } from '@vben/icons';

import {
  ElButton,
  ElDialog,
  ElForm,
  ElFormItem,
  ElInput,
  ElMessage,
  ElMessageBox,
} from 'element-plus';

import {
  createGoodsUnitApi,
  deleteGoodsUnitApi,
  getGoodsUnitDetailApi,
  getGoodsUnitListApi,
  updateGoodsUnitApi,
} from '#/api/core/goods';
import { useZqTable } from '#/components/zq-table';

defineOptions({ name: 'GoodsUnitManager' });

// 列表 API
const fetchUnitList = async (params: any) => {
  const res = await getGoodsUnitListApi({
    page: params.page.currentPage,
    pageSize: params.page.pageSize,
    name: params.form?.name,
  });
  return {
    items: res.items,
    total: res.total,
  };
};

// 使用 ZqTable
const [Grid, gridApi] = useZqTable({
  gridOptions: {
    columns: [
      {
        key: 'name',
        title: $t('goods.unit.name'),
        minWidth: 200,
      },
      {
        key: 'remark',
        title: $t('goods.unit.remark'),
        minWidth: 300,
      },
      {
        key: 'created_at',
        title: $t('goods.unit.createdAt'),
        width: 180,
      },
      {
        key: 'actions',
        title: $t('goods.unit.actions'),
        width: 150,
        fixed: true,
        align: 'center',
        slots: { default: 'cell-actions' },
      },
    ],
    border: true,
    stripe: true,
    showSelection: true,
    showIndex: true,
    proxyConfig: {
      autoLoad: true,
      ajax: {
        query: fetchUnitList,
      },
    },
    pagerConfig: {
      enabled: true,
      pageSize: 20,
    },
    toolbarConfig: {
      search: true,
      refresh: true,
      zoom: true,
      custom: true,
    },
  },
  formOptions: {
    schema: [
      {
        fieldName: 'name',
        label: $t('goods.unit.name'),
        component: 'Input',
        componentProps: {
          placeholder: $t('goods.unit.namePlaceholder'),
        },
      },
    ],
    showCollapseButton: false,
    submitOnChange: false,
  },
});

const selectedItems = ref<GoodsUnitListItem[]>([]);

// 表单弹窗
const dialogVisible = ref(false);
const dialogTitle = ref('');
const isEdit = ref(false);
const editId = ref('');
const formData = reactive<GoodsUnitCreate>({
  name: '',
  remark: '',
});

function handleSelectionChange(items: Record<string, any>[]) {
  selectedItems.value = items as GoodsUnitListItem[];
}

// 新增
function handleCreate() {
  isEdit.value = false;
  editId.value = '';
  dialogTitle.value = $t('goods.unit.createTitle');
  resetForm();
  dialogVisible.value = true;
}

// 编辑
async function handleEdit(row: GoodsUnitListItem) {
  isEdit.value = true;
  editId.value = row.id;
  dialogTitle.value = $t('goods.unit.editTitle');

  const detail = await getGoodsUnitDetailApi(row.id);

  Object.assign(formData, {
    name: detail.name,
    remark: detail.remark || '',
  });

  dialogVisible.value = true;
}

// 删除
async function handleDelete(row: GoodsUnitListItem) {
  try {
    await ElMessageBox.confirm(
      $t('goods.unit.deleteConfirm', { name: row.name }),
      $t('goods.unit.deleteConfirmTitle'),
      {
        confirmButtonText: $t('common.confirm'),
        cancelButtonText: $t('common.cancel'),
        type: 'warning',
      },
    );
    await deleteGoodsUnitApi(row.id);
    ElMessage.success($t('goods.unit.deleteSuccess'));
    gridApi.reload();
  } catch {
    // 用户取消
  }
}

// 保存
async function handleSave() {
  try {
    if (isEdit.value) {
      await updateGoodsUnitApi(editId.value, formData);
      ElMessage.success($t('goods.unit.updateSuccess'));
    } else {
      await createGoodsUnitApi(formData);
      ElMessage.success($t('goods.unit.createSuccess'));
    }
    dialogVisible.value = false;
    gridApi.reload();
  } catch (error) {
    console.error('保存失败:', error);
  }
}

// 重置表单
function resetForm() {
  Object.assign(formData, {
    name: '',
    remark: '',
  });
}
</script>

<template>
  <Page auto-content-height>
    <Grid @selection-change="handleSelectionChange">
      <!-- 工具栏操作 -->
      <template #toolbar-actions>
        <ElButton type="primary" :icon="Plus" @click="handleCreate">
          {{ $t('goods.unit.createButton') }}
        </ElButton>
      </template>

      <!-- 操作列 -->
      <template #cell-actions="{ row }">
        <ElButton link type="primary" :icon="Edit" @click="handleEdit(row)">
          {{ $t('goods.unit.editButton') }}
        </ElButton>
        <ElButton link type="danger" :icon="Trash2" @click="handleDelete(row)">
          {{ $t('goods.unit.deleteButton') }}
        </ElButton>
      </template>
    </Grid>

    <!-- 编辑弹窗 -->
    <ElDialog v-model="dialogVisible" :title="dialogTitle" width="500px">
      <ElForm :model="formData" label-width="100px">
        <ElFormItem :label="$t('goods.unit.name')" required>
          <ElInput v-model="formData.name" :placeholder="$t('goods.unit.namePlaceholder')" />
        </ElFormItem>
        <ElFormItem :label="$t('goods.unit.remark')">
          <ElInput
            v-model="formData.remark"
            type="textarea"
            :rows="3"
            :placeholder="$t('goods.unit.remark')"
          />
        </ElFormItem>
      </ElForm>
      <template #footer>
        <ElButton @click="dialogVisible = false">{{ $t('goods.unit.cancelButton') }}</ElButton>
        <ElButton type="primary" @click="handleSave">{{ $t('goods.unit.saveButton') }}</ElButton>
      </template>
    </ElDialog>
  </Page>
</template>
