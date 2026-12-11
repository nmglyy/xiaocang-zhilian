<script lang="ts" setup>
import type {
  GoodsBrandCreate,
  GoodsBrandListItem,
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
  createGoodsBrandApi,
  deleteGoodsBrandApi,
  getGoodsBrandDetailApi,
  getGoodsBrandListApi,
  updateGoodsBrandApi,
} from '#/api/core/goods';
import { useZqTable } from '#/components/zq-table';

defineOptions({ name: 'GoodsBrandManager' });

const fetchBrandList = async (params: any) => {
  const res = await getGoodsBrandListApi({
    page: params.page.currentPage,
    pageSize: params.page.pageSize,
    name: params.form?.name,
  });
  return {
    items: res.items,
    total: res.total,
  };
};

const [Grid, gridApi] = useZqTable({
  gridOptions: {
    columns: [
      {
        key: 'name',
        title: $t('goods.brand.name'),
        minWidth: 200,
      },
      {
        key: 'remark',
        title: $t('goods.brand.remark'),
        minWidth: 300,
      },
      {
        key: 'created_at',
        title: $t('goods.brand.createdAt'),
        width: 180,
      },
      {
        key: 'actions',
        title: $t('goods.brand.actions'),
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
        query: fetchBrandList,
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
        label: $t('goods.brand.name'),
        component: 'Input',
        componentProps: {
          placeholder: $t('goods.brand.namePlaceholder'),
        },
      },
    ],
    showCollapseButton: false,
    submitOnChange: false,
  },
});

const selectedItems = ref<GoodsBrandListItem[]>([]);
const dialogVisible = ref(false);
const dialogTitle = ref('');
const isEdit = ref(false);
const editId = ref('');
const formData = reactive<GoodsBrandCreate>({
  name: '',
  remark: '',
});

function handleSelectionChange(items: Record<string, any>[]) {
  selectedItems.value = items as GoodsBrandListItem[];
}

function handleCreate() {
  isEdit.value = false;
  editId.value = '';
  dialogTitle.value = $t('goods.brand.createTitle');
  resetForm();
  dialogVisible.value = true;
}

async function handleEdit(row: GoodsBrandListItem) {
  isEdit.value = true;
  editId.value = row.id;
  dialogTitle.value = $t('goods.brand.editTitle');

  const detail = await getGoodsBrandDetailApi(row.id);
  Object.assign(formData, {
    name: detail.name,
    remark: detail.remark || '',
  });
  dialogVisible.value = true;
}

async function handleDelete(row: GoodsBrandListItem) {
  try {
    await ElMessageBox.confirm(
      $t('goods.brand.deleteConfirm', { name: row.name }),
      $t('goods.brand.deleteConfirmTitle'),
      {
        confirmButtonText: $t('common.confirm'),
        cancelButtonText: $t('common.cancel'),
        type: 'warning',
      },
    );
    await deleteGoodsBrandApi(row.id);
    ElMessage.success($t('goods.brand.deleteSuccess'));
    gridApi.reload();
  } catch {
    // cancelled
  }
}

async function handleSave() {
  try {
    if (isEdit.value) {
      await updateGoodsBrandApi(editId.value, formData);
      ElMessage.success($t('goods.brand.updateSuccess'));
    } else {
      await createGoodsBrandApi(formData);
      ElMessage.success($t('goods.brand.createSuccess'));
    }
    dialogVisible.value = false;
    gridApi.reload();
  } catch (error) {
    console.error('保存失败:', error);
  }
}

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
      <template #toolbar-actions>
        <ElButton type="primary" :icon="Plus" @click="handleCreate">
          {{ $t('goods.brand.createButton') }}
        </ElButton>
      </template>

      <template #cell-actions="{ row }">
        <ElButton link type="primary" :icon="Edit" @click="handleEdit(row)">
          {{ $t('goods.brand.editButton') }}
        </ElButton>
        <ElButton link type="danger" :icon="Trash2" @click="handleDelete(row)">
          {{ $t('goods.brand.deleteButton') }}
        </ElButton>
      </template>
    </Grid>

    <ElDialog v-model="dialogVisible" :title="dialogTitle" width="500px">
      <ElForm :model="formData" label-width="100px">
        <ElFormItem :label="$t('goods.brand.name')" required>
          <ElInput
            v-model="formData.name"
            :placeholder="$t('goods.brand.namePlaceholder')"
          />
        </ElFormItem>
        <ElFormItem :label="$t('goods.brand.remark')">
          <ElInput
            v-model="formData.remark"
            type="textarea"
            :rows="3"
            :placeholder="$t('goods.brand.remark')"
          />
        </ElFormItem>
      </ElForm>
      <template #footer>
        <ElButton @click="dialogVisible = false">
          {{ $t('goods.brand.cancelButton') }}
        </ElButton>
        <ElButton type="primary" @click="handleSave">
          {{ $t('goods.brand.saveButton') }}
        </ElButton>
      </template>
    </ElDialog>
  </Page>
</template>
