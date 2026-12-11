<script lang="ts" setup>
import type { Bom, BomItem } from '#/api/core/erp-manufacture';

import { onMounted, reactive, ref, watch } from 'vue';

import { $t } from '@vben/locales';
import { Plus, Trash2 } from '@vben/icons';

import {
  ElButton,
  ElForm,
  ElFormItem,
  ElInput,
  ElInputNumber,
  ElMessage,
  ElOption,
  ElSelect,
  ElSwitch,
  ElTable,
  ElTableColumn,
  ElTag,
} from 'element-plus';

import {
  createBomApi,
  getActiveBomsByProductApi,
  getBomDetailApi,
  getNextBomNumberApi,
  updateBomApi,
} from '#/api/core/erp-manufacture';
import { getAllGoodsApi } from '#/api/core/goods';

const props = defineProps<{
  goodsId: string;
  goodsName?: string;
}>();

type GoodsOption = { label: string; value: string; unit_id?: string };

const loading = ref(false);
const saving = ref(false);
const editingId = ref<string | null>(null);
const materialOptions = ref<GoodsOption[]>([]);

const form = reactive({
  number: '',
  version: '1.0',
  is_active: true,
  remark: '',
});

const items = ref<
  Array<{
    material_id: string;
    unit_id: string;
    qty_per: number;
    loss_rate: number;
  }>
>([{ material_id: '', unit_id: '', qty_per: 1, loss_rate: 0 }]);

async function loadMaterials() {
  const list = await getAllGoodsApi();
  materialOptions.value = (list || [])
    .filter((g: any) => g.id !== props.goodsId && g.goods_type !== 'service')
    .map((g: any) => ({
      label: `${g.number} ${g.name}`,
      value: g.id,
      unit_id: g.unit_id || g.unit?.id,
    }));
}

function resetBlank() {
  editingId.value = null;
  Object.assign(form, {
    number: '',
    version: '1.0',
    is_active: true,
    remark: '',
  });
  items.value = [{ material_id: '', unit_id: '', qty_per: 1, loss_rate: 0 }];
}

async function loadBom() {
  if (!props.goodsId) return;
  loading.value = true;
  try {
    const list = await getActiveBomsByProductApi(props.goodsId);
    const first = Array.isArray(list) ? list[0] : (list as any)?.[0];
    if (!first?.id) {
      resetBlank();
      const next = await getNextBomNumberApi();
      form.number = next.number;
      return;
    }
    const detail = await getBomDetailApi(first.id);
    editingId.value = detail.id;
    Object.assign(form, {
      number: detail.number,
      version: detail.version || '1.0',
      is_active: detail.is_active !== false,
      remark: detail.remark || '',
    });
    items.value = (detail.items || []).map((it: BomItem) => ({
      material_id: it.material_id,
      unit_id: it.unit_id,
      qty_per: Number(it.qty_per || 0),
      loss_rate: Number(it.loss_rate || 0),
    }));
    if (!items.value.length) {
      items.value = [{ material_id: '', unit_id: '', qty_per: 1, loss_rate: 0 }];
    }
  } catch (error) {
    console.error(error);
    ElMessage.error($t('goods.bom.loadFailed'));
  } finally {
    loading.value = false;
  }
}

function onMaterialChange(row: { material_id: string; unit_id: string }) {
  const goods = materialOptions.value.find((g) => g.value === row.material_id);
  if (goods?.unit_id) row.unit_id = goods.unit_id;
}

function addItem() {
  items.value.push({ material_id: '', unit_id: '', qty_per: 1, loss_rate: 0 });
}

function removeItem(index: number) {
  if (items.value.length <= 1) {
    ElMessage.warning($t('goods.bom.atLeastOne'));
    return;
  }
  items.value.splice(index, 1);
}

async function handleSave() {
  const payloadItems = items.value
    .filter((it) => it.material_id && Number(it.qty_per) > 0)
    .map((it, idx) => {
      const g = materialOptions.value.find((x) => x.value === it.material_id);
      return {
        material_id: it.material_id,
        unit_id: it.unit_id || g?.unit_id || '',
        qty_per: Number(it.qty_per),
        loss_rate: Number(it.loss_rate || 0),
        sort: idx + 1,
      };
    });
  if (!payloadItems.length || payloadItems.some((it) => !it.unit_id)) {
    ElMessage.warning($t('goods.bom.incomplete'));
    return;
  }
  saving.value = true;
  try {
    const data = {
      number: form.number || undefined,
      product_id: props.goodsId,
      version: form.version || '1.0',
      is_active: form.is_active,
      remark: form.remark,
      items: payloadItems,
    };
    if (editingId.value) {
      await updateBomApi(editingId.value, data);
    } else {
      const created = await createBomApi(data);
      editingId.value = created.id;
    }
    ElMessage.success($t('goods.bom.saveSuccess'));
    await loadBom();
  } catch (error) {
    console.error(error);
    ElMessage.error($t('goods.bom.saveFailed'));
  } finally {
    saving.value = false;
  }
}

watch(
  () => props.goodsId,
  () => {
    loadBom();
  },
);

onMounted(async () => {
  await loadMaterials();
  await loadBom();
});
</script>

<template>
  <div v-loading="loading" class="p-2">
    <div class="mb-3 flex items-center justify-between gap-2">
      <div class="text-sm text-gray-500">
        {{ $t('goods.bom.hint') }}
        <ElTag v-if="editingId" size="small" class="ml-2" type="success">
          {{ form.number }}
        </ElTag>
      </div>
      <ElButton type="primary" :loading="saving" @click="handleSave">
        {{ $t('goods.bom.save') }}
      </ElButton>
    </div>

    <ElForm label-width="90px" class="mb-4">
      <div class="grid grid-cols-1 gap-2 md:grid-cols-3">
        <ElFormItem :label="$t('goods.bom.number')">
          <ElInput v-model="form.number" />
        </ElFormItem>
        <ElFormItem :label="$t('goods.bom.version')">
          <ElInput v-model="form.version" />
        </ElFormItem>
        <ElFormItem :label="$t('goods.bom.active')">
          <ElSwitch v-model="form.is_active" />
        </ElFormItem>
      </div>
      <ElFormItem :label="$t('goods.form.remarkLabel')">
        <ElInput v-model="form.remark" type="textarea" :rows="2" />
      </ElFormItem>
    </ElForm>

    <ElTable :data="items" border size="small">
      <ElTableColumn :label="$t('goods.bom.material')" min-width="220">
        <template #default="{ row }">
          <ElSelect
            v-model="row.material_id"
            filterable
            class="w-full"
            :placeholder="$t('goods.bom.materialPlaceholder')"
            @change="onMaterialChange(row)"
          >
            <ElOption
              v-for="opt in materialOptions"
              :key="opt.value"
              :label="opt.label"
              :value="opt.value"
            />
          </ElSelect>
        </template>
      </ElTableColumn>
      <ElTableColumn :label="$t('goods.bom.qtyPer')" width="140">
        <template #default="{ row }">
          <ElInputNumber v-model="row.qty_per" :min="0" :precision="4" controls-position="right" class="!w-full" />
        </template>
      </ElTableColumn>
      <ElTableColumn :label="$t('goods.bom.lossRate')" width="120">
        <template #default="{ row }">
          <ElInputNumber v-model="row.loss_rate" :min="0" :max="100" :precision="2" controls-position="right" class="!w-full" />
        </template>
      </ElTableColumn>
      <ElTableColumn :label="$t('goods.table.actions')" width="80" align="center">
        <template #default="{ $index }">
          <ElButton link type="danger" :icon="Trash2" @click="removeItem($index)" />
        </template>
      </ElTableColumn>
    </ElTable>

    <div class="mt-3">
      <ElButton :icon="Plus" @click="addItem">{{ $t('goods.bom.addLine') }}</ElButton>
    </div>
  </div>
</template>
