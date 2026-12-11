<script lang="ts" setup>
import type { UomConversion } from '#/api/core/erp-uom';

import { onMounted, reactive, ref } from 'vue';

import { Page } from '@vben/common-ui';
import { Plus } from '@vben/icons';

import {
  ElButton,
  ElDialog,
  ElForm,
  ElFormItem,
  ElInput,
  ElInputNumber,
  ElMessage,
  ElOption,
  ElSelect,
  ElSwitch,
  ElTag,
} from 'element-plus';

import {
  createUomConversionApi,
  deleteUomConversionApi,
  getUomConversionListApi,
  updateUomConversionApi,
} from '#/api/core/erp-uom';
import { getAllGoodsApi, getAllGoodsUnitApi } from '#/api/core/goods';
import { useZqTable } from '#/components/zq-table';

defineOptions({ name: 'ErpUomConversion' });

const visible = ref(false);
const editing = ref<UomConversion | null>(null);
const goodsOptions = ref<{ label: string; value: string }[]>([]);
const unitOptions = ref<{ label: string; value: string }[]>([]);

const form = reactive({
  goods_id: '',
  from_unit_id: '',
  to_unit_id: '',
  factor: 1,
  is_active: true,
  remark: '',
});

async function fetchList(params: any) {
  const list = (await getUomConversionListApi()) || [];
  const keyword = (params.form?.keyword || '').trim().toLowerCase();
  const rows = keyword
    ? list.filter((r) =>
        `${r.goods_number || ''} ${r.goods_name || ''}`
          .toLowerCase()
          .includes(keyword),
      )
    : list;
  return { items: rows, total: rows.length };
}

const [Grid, gridApi] = useZqTable({
  gridOptions: {
    columns: [
      {
        key: 'goods',
        title: '物料',
        minWidth: 180,
        slots: { default: 'cell-goods' },
      },
      { key: 'from_unit_name', title: '源单位', width: 100 },
      { key: 'factor', title: '换算率', width: 100, align: 'right' },
      { key: 'to_unit_name', title: '目标单位', width: 110 },
      {
        key: 'is_active',
        title: '启用',
        width: 80,
        align: 'center',
        slots: { default: 'cell-is_active' },
      },
      { key: 'remark', title: '备注', minWidth: 120 },
      {
        key: 'actions',
        title: '操作',
        width: 140,
        fixed: true,
        align: 'center',
        slots: { default: 'cell-actions' },
      },
    ],
    border: true,
    stripe: true,
    showIndex: true,
    proxyConfig: {
      autoLoad: true,
      ajax: { query: fetchList },
    },
    pagerConfig: { enabled: true, pageSize: 20 },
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
        fieldName: 'keyword',
        label: '物料',
        component: 'Input',
        componentProps: { placeholder: '料号/名称', clearable: true },
      },
    ],
    showCollapseButton: false,
    submitOnChange: false,
  },
});

function openCreate() {
  editing.value = null;
  Object.assign(form, {
    goods_id: '',
    from_unit_id: '',
    to_unit_id: '',
    factor: 1,
    is_active: true,
    remark: '',
  });
  visible.value = true;
}

function openEdit(row: UomConversion) {
  editing.value = row;
  Object.assign(form, {
    goods_id: row.goods_id,
    from_unit_id: row.from_unit_id,
    to_unit_id: row.to_unit_id,
    factor: Number(row.factor),
    is_active: row.is_active,
    remark: row.remark || '',
  });
  visible.value = true;
}

async function submit() {
  if (
    !form.goods_id ||
    !form.from_unit_id ||
    !form.to_unit_id ||
    form.factor <= 0
  ) {
    ElMessage.warning('请填写物料、单位与换算率');
    return;
  }
  const payload = {
    goods_id: form.goods_id,
    from_unit_id: form.from_unit_id,
    to_unit_id: form.to_unit_id,
    factor: form.factor,
    is_active: form.is_active,
    remark: form.remark || undefined,
  };
  try {
    if (editing.value) {
      await updateUomConversionApi(editing.value.id, payload);
    } else {
      await createUomConversionApi(payload);
    }
    ElMessage.success('保存成功');
    visible.value = false;
    gridApi.reload();
  } catch (error) {
    console.error(error);
  }
}

async function remove(row: UomConversion) {
  try {
    await deleteUomConversionApi(row.id);
    ElMessage.success('已删除');
    gridApi.reload();
  } catch (error) {
    console.error(error);
  }
}

onMounted(async () => {
  const [goods, units] = await Promise.all([
    getAllGoodsApi(),
    getAllGoodsUnitApi(),
  ]);
  goodsOptions.value = (goods || []).map((g: any) => ({
    label: `${g.number} ${g.name}`,
    value: g.id,
  }));
  unitOptions.value = (units || []).map((u: any) => ({
    label: u.name,
    value: u.id,
  }));
});
</script>

<template>
  <Page auto-content-height>
    <Grid>
      <template #toolbar-actions>
        <ElButton type="primary" :icon="Plus" @click="openCreate">新建</ElButton>
      </template>
      <template #cell-goods="{ row }">
        {{ row.goods_number }} {{ row.goods_name }}
      </template>
      <template #cell-is_active="{ row }">
        <ElTag :type="row.is_active ? 'success' : 'info'" size="small">
          {{ row.is_active ? '是' : '否' }}
        </ElTag>
      </template>
      <template #cell-actions="{ row }">
        <ElButton link type="primary" @click="openEdit(row)">编辑</ElButton>
        <ElButton link type="danger" @click="remove(row)">删除</ElButton>
      </template>
    </Grid>

    <ElDialog
      v-model="visible"
      :title="editing ? '编辑换算' : '新建换算'"
      width="520px"
      destroy-on-close
    >
      <ElForm label-width="100px">
        <ElFormItem label="物料" required>
          <ElSelect v-model="form.goods_id" filterable class="w-full">
            <ElOption
              v-for="g in goodsOptions"
              :key="g.value"
              :label="g.label"
              :value="g.value"
            />
          </ElSelect>
        </ElFormItem>
        <ElFormItem label="源单位" required>
          <ElSelect v-model="form.from_unit_id" filterable class="w-full">
            <ElOption
              v-for="u in unitOptions"
              :key="u.value"
              :label="u.label"
              :value="u.value"
            />
          </ElSelect>
        </ElFormItem>
        <ElFormItem label="目标单位" required>
          <ElSelect v-model="form.to_unit_id" filterable class="w-full">
            <ElOption
              v-for="u in unitOptions"
              :key="u.value"
              :label="u.label"
              :value="u.value"
            />
          </ElSelect>
        </ElFormItem>
        <ElFormItem label="换算率" required>
          <ElInputNumber v-model="form.factor" :min="0.000001" :step="1" />
          <span class="text-muted-foreground ml-2 text-xs"
            >1 源 = factor 目标</span
          >
        </ElFormItem>
        <ElFormItem label="启用"
          ><ElSwitch v-model="form.is_active"
        /></ElFormItem>
        <ElFormItem label="备注"><ElInput v-model="form.remark" /></ElFormItem>
      </ElForm>
      <template #footer>
        <ElButton @click="visible = false">取消</ElButton>
        <ElButton type="primary" @click="submit">确定</ElButton>
      </template>
    </ElDialog>
  </Page>
</template>
