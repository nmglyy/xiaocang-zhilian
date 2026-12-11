<script lang="ts" setup>
import type {
  GoodsCategoryCreate,
  GoodsCategoryTreeNode,
  GoodsListItem,
} from '#/api/core/goods';

import { computed, onMounted, reactive, ref, watch } from 'vue';

import { Page } from '@vben/common-ui';
import { IconifyIcon, Plus, Search } from '@vben/icons';
import { $t } from '@vben/locales';

import {
  ElButton,
  ElCard,
  ElEmpty,
  ElForm,
  ElFormItem,
  ElInput,
  ElMessage,
  ElMessageBox,
  ElOption,
  ElPagination,
  ElSelect,
  ElSkeleton,
  ElSkeletonItem,
  ElTable,
  ElTableColumn,
  ElTag,
  ElTooltip,
} from 'element-plus';

import {
  createGoodsCategoryApi,
  deleteGoodsCategoryApi,
  getGoodsCategoryTreeApi,
  getGoodsListApi,
  updateGoodsCategoryApi,
} from '#/api/core/goods';
import { ZqDialog } from '#/components/zq-dialog';

defineOptions({ name: 'GoodsCategoryManager' });

const treeData = ref<GoodsCategoryTreeNode[]>([]);
const loading = ref(false);
const goodsLoading = ref(false);
const selectedId = ref<string>();
const selectedNode = ref<GoodsCategoryTreeNode>();
const searchKeyword = ref('');
const hoveredId = ref<string>();
const expandedIds = ref<Set<string>>(new Set());

const goodsList = ref<GoodsListItem[]>([]);
const goodsTotal = ref(0);
const goodsPage = ref(1);
const goodsPageSize = ref(20);

const dialogVisible = ref(false);
const confirmLoading = ref(false);
const isEdit = ref(false);
const editId = ref('');
const formData = reactive<GoodsCategoryCreate>({
  name: '',
  remark: '',
  parent_id: null,
});

function flattenOptions(
  nodes: GoodsCategoryTreeNode[],
  excludeId?: string,
  prefix = '',
): { label: string; value: string }[] {
  const result: { label: string; value: string }[] = [];
  for (const node of nodes) {
    if (excludeId && node.id === excludeId) continue;
    result.push({
      label: prefix ? `${prefix} / ${node.name}` : node.name,
      value: node.id,
    });
    if (node.children?.length) {
      result.push(
        ...flattenOptions(
          node.children,
          excludeId,
          prefix ? `${prefix} / ${node.name}` : node.name,
        ),
      );
    }
  }
  return result;
}

const parentOptions = computed(() =>
  flattenOptions(treeData.value, isEdit.value ? editId.value : undefined),
);

function hasChildren(node: GoodsCategoryTreeNode) {
  return !!(node.children && node.children.length > 0);
}

function findNode(
  nodes: GoodsCategoryTreeNode[],
  id: string,
): GoodsCategoryTreeNode | undefined {
  for (const node of nodes) {
    if (node.id === id) return node;
    if (node.children?.length) {
      const found = findNode(node.children, id);
      if (found) return found;
    }
  }
  return undefined;
}

function filterTree(
  nodes: GoodsCategoryTreeNode[],
  keyword: string,
): GoodsCategoryTreeNode[] {
  const kw = keyword.trim().toLowerCase();
  if (!kw) return nodes;
  const result: GoodsCategoryTreeNode[] = [];
  for (const node of nodes) {
    const children = node.children?.length
      ? filterTree(node.children, keyword)
      : [];
    if (node.name.toLowerCase().includes(kw) || children.length > 0) {
      result.push({ ...node, children });
    }
  }
  return result;
}

function autoExpand(nodes: GoodsCategoryTreeNode[]) {
  for (const node of nodes) {
    if (node.children?.length) {
      expandedIds.value.add(node.id);
      autoExpand(node.children);
    }
  }
}

const filteredTree = computed(() => {
  const data = filterTree(treeData.value, searchKeyword.value);
  if (searchKeyword.value.trim()) {
    autoExpand(data);
  }
  return data;
});

function renderFlat(
  nodes: GoodsCategoryTreeNode[],
  level = 0,
): Array<{ level: number; node: GoodsCategoryTreeNode }> {
  return nodes.flatMap((node) => [
    { node, level },
    ...(expandedIds.value.has(node.id) && node.children?.length
      ? renderFlat(node.children, level + 1)
      : []),
  ]);
}

const flattenedTree = computed(() => renderFlat(filteredTree.value));

async function fetchTree(keepSelection = true) {
  loading.value = true;
  try {
    const data = await getGoodsCategoryTreeApi();
    treeData.value = Array.isArray(data) ? data : [];
    if (treeData.value.length === 0) {
      selectedId.value = undefined;
      selectedNode.value = undefined;
      goodsList.value = [];
      goodsTotal.value = 0;
      return;
    }
    const keepId = keepSelection ? selectedId.value : undefined;
    const next =
      (keepId && findNode(treeData.value, keepId)) || treeData.value[0];
    if (next) {
      selectedId.value = next.id;
      selectedNode.value = next;
      await loadGoods();
    }
  } finally {
    loading.value = false;
  }
}

async function loadGoods() {
  if (!selectedId.value) {
    goodsList.value = [];
    goodsTotal.value = 0;
    return;
  }
  goodsLoading.value = true;
  try {
    const res = await getGoodsListApi({
      category_id: selectedId.value,
      page: goodsPage.value,
      pageSize: goodsPageSize.value,
    });
    goodsList.value = res.items || [];
    goodsTotal.value = res.total || 0;
  } catch (error) {
    console.error(error);
    goodsList.value = [];
    goodsTotal.value = 0;
  } finally {
    goodsLoading.value = false;
  }
}

function toggleExpand(node: GoodsCategoryTreeNode) {
  if (expandedIds.value.has(node.id)) {
    expandedIds.value.delete(node.id);
  } else {
    expandedIds.value.add(node.id);
  }
}

function onSelect(node: GoodsCategoryTreeNode) {
  selectedId.value = node.id;
  selectedNode.value = node;
  goodsPage.value = 1;
  loadGoods();
}

function openCreate(parentId?: string | null) {
  isEdit.value = false;
  editId.value = '';
  Object.assign(formData, {
    name: '',
    remark: '',
    parent_id: parentId || null,
  });
  dialogVisible.value = true;
}

function openEdit(node: GoodsCategoryTreeNode) {
  isEdit.value = true;
  editId.value = node.id;
  Object.assign(formData, {
    name: node.name,
    remark: node.remark || '',
    parent_id: node.parent_id || null,
  });
  dialogVisible.value = true;
}

async function onDelete(node: GoodsCategoryTreeNode) {
  try {
    await ElMessageBox.confirm(
      $t('goods.category.deleteConfirm', { name: node.name }),
      $t('goods.category.deleteConfirmTitle'),
      {
        confirmButtonText: $t('common.confirm'),
        cancelButtonText: $t('common.cancel'),
        type: 'warning',
      },
    );
    await deleteGoodsCategoryApi(node.id);
    ElMessage.success($t('goods.category.deleteSuccess'));
    if (selectedId.value === node.id) {
      selectedId.value = undefined;
      selectedNode.value = undefined;
    }
    await fetchTree();
  } catch {
    // cancel
  }
}

async function handleSave() {
  if (!formData.name?.trim()) {
    ElMessage.warning($t('goods.category.namePlaceholder'));
    return;
  }
  confirmLoading.value = true;
  try {
    const payload = {
      name: formData.name.trim(),
      remark: formData.remark || '',
      parent_id: formData.parent_id || null,
    };
    if (isEdit.value) {
      await updateGoodsCategoryApi(editId.value, payload);
      ElMessage.success($t('goods.category.updateSuccess'));
    } else {
      await createGoodsCategoryApi(payload);
      ElMessage.success($t('goods.category.createSuccess'));
      if (payload.parent_id) {
        expandedIds.value.add(payload.parent_id);
      }
    }
    dialogVisible.value = false;
    await fetchTree();
  } catch (error) {
    console.error(error);
  } finally {
    confirmLoading.value = false;
  }
}

function goodsTypeLabel(type?: string) {
  if (type === 'service') return $t('goods.type.service');
  if (type === 'package') return $t('goods.type.package');
  return $t('goods.type.physical');
}

watch([goodsPage, goodsPageSize], () => {
  loadGoods();
});

onMounted(() => {
  fetchTree(false);
});
</script>

<template>
  <Page auto-content-height>
    <div class="flex h-full min-h-0">
      <!-- 左侧分类树：对齐部门管理风格 -->
      <div class="w-1/4 min-w-[240px] max-w-[360px]">
        <ElCard
          style="border: none"
          class="mr-[10px] flex h-full flex-col"
          shadow="never"
        >
          <div class="mb-4 flex gap-2">
            <ElInput
              v-model="searchKeyword"
              :placeholder="$t('common.search')"
              clearable
              :prefix-icon="Search"
            />
            <ElButton :icon="Plus" @click="openCreate()" />
          </div>

          <div class="min-h-0 flex-1 overflow-auto">
            <ElSkeleton :loading="loading" animated :count="8">
              <template #template>
                <div class="space-y-1">
                  <div v-for="i in 8" :key="i" class="cat-skeleton-item">
                    <ElSkeletonItem
                      variant="text"
                      style="width: 100%; height: 40px"
                    />
                  </div>
                </div>
              </template>
              <template #default>
                <div v-if="flattenedTree.length === 0" class="py-8">
                  <ElEmpty :description="$t('goods.category.empty')" :image-size="72" />
                </div>
                <div v-else class="space-y-2">
                  <div
                    v-for="(item, index) in flattenedTree"
                    :key="`${item.node.id}-${index}`"
                    class="cat-item flex cursor-pointer items-center rounded-[8px] px-3 py-2 transition-colors"
                    :class="[
                      selectedId === item.node.id
                        ? 'bg-primary/15 dark:bg-accent text-primary'
                        : 'hover:bg-[var(--el-fill-color-light)]',
                    ]"
                    :style="{ paddingLeft: `calc(12px + ${item.level * 20}px)` }"
                    @mouseenter="hoveredId = item.node.id"
                    @mouseleave="hoveredId = undefined"
                    @click="onSelect(item.node)"
                  >
                    <div class="flex min-w-0 flex-1 items-center gap-1">
                      <div
                        v-if="hasChildren(item.node)"
                        class="hover:text-primary flex w-5 flex-shrink-0 cursor-pointer items-center justify-center"
                        @click.stop="toggleExpand(item.node)"
                      >
                        <IconifyIcon
                          icon="ep:caret-right"
                          class="size-4 transform transition-transform"
                          :class="expandedIds.has(item.node.id) ? 'rotate-90' : ''"
                        />
                      </div>
                      <div v-else class="w-5 flex-shrink-0" />
                      <div class="truncate text-sm" :title="item.node.name">
                        {{ item.node.name }}
                      </div>
                      <span
                        v-if="(item.node.goods_count || 0) > 0"
                        class="ml-1 flex-shrink-0 text-xs text-[var(--el-text-color-secondary)]"
                      >
                        ({{ item.node.goods_count }})
                      </span>
                    </div>

                    <div
                      v-if="hoveredId === item.node.id"
                      class="ml-2 flex flex-shrink-0 gap-0.5"
                      @click.stop
                    >
                      <ElTooltip
                        :content="$t('goods.category.addChild')"
                        placement="top"
                      >
                        <ElButton
                          type="primary"
                          text
                          size="small"
                          circle
                          @click="openCreate(item.node.id)"
                        >
                          <IconifyIcon icon="ep:plus" class="size-4" />
                        </ElButton>
                      </ElTooltip>
                      <ElTooltip
                        :content="$t('goods.category.editButton')"
                        placement="top"
                      >
                        <ElButton
                          type="primary"
                          text
                          size="small"
                          circle
                          style="margin-left: 0"
                          @click="openEdit(item.node)"
                        >
                          <IconifyIcon icon="ep:edit" class="size-4" />
                        </ElButton>
                      </ElTooltip>
                      <ElButton
                        type="danger"
                        text
                        size="small"
                        circle
                        style="margin-left: 0"
                        :title="$t('common.delete')"
                        @click="onDelete(item.node)"
                      >
                        <IconifyIcon icon="ep:delete" class="size-4" />
                      </ElButton>
                    </div>
                  </div>
                </div>
              </template>
            </ElSkeleton>
          </div>
        </ElCard>
      </div>

      <!-- 右侧：分类详情 + 下属商品 -->
      <div class="flex min-h-0 min-w-0 flex-1 flex-col gap-3">
        <ElCard shadow="never" style="border: none">
          <template #header>
            <div class="flex items-center justify-between">
              <span class="font-medium">
                {{ selectedNode?.name || $t('goods.category.selectFirst') }}
              </span>
              <div v-if="selectedNode" class="flex gap-2">
                <ElButton size="small" @click="openCreate(selectedNode.id)">
                  {{ $t('goods.category.addChild') }}
                </ElButton>
                <ElButton size="small" type="primary" @click="openEdit(selectedNode)">
                  {{ $t('goods.category.editButton') }}
                </ElButton>
              </div>
            </div>
          </template>
          <ElEmpty
            v-if="!selectedNode"
            :description="$t('goods.category.selectFirst')"
            :image-size="80"
          />
          <div v-else class="category-meta">
            <div class="category-meta__item">
              <span class="category-meta__label">{{ $t('goods.category.nameLabel') }}</span>
              <span class="category-meta__value">{{ selectedNode.name }}</span>
            </div>
            <div class="category-meta__item">
              <span class="category-meta__label">{{ $t('goods.category.goodsCount') }}</span>
              <span class="category-meta__value">
                <ElTag size="small" type="primary" effect="plain" round>
                  {{ selectedNode.goods_count ?? 0 }}
                </ElTag>
              </span>
            </div>
            <div class="category-meta__item">
              <span class="category-meta__label">{{ $t('goods.category.parentLabel') }}</span>
              <span class="category-meta__value category-meta__value--muted">
                {{
                  selectedNode.parent_id
                    ? findNode(treeData, selectedNode.parent_id)?.name || '-'
                    : $t('goods.category.root')
                }}
              </span>
            </div>
            <div class="category-meta__item category-meta__item--wide">
              <span class="category-meta__label">{{ $t('goods.category.remark') }}</span>
              <span
                class="category-meta__value"
                :class="{ 'category-meta__value--muted': !selectedNode.remark }"
              >
                {{ selectedNode.remark || '-' }}
              </span>
            </div>
          </div>
        </ElCard>

        <ElCard
          v-loading="goodsLoading"
          class="min-h-0 flex-1"
          shadow="never"
          style="border: none"
          :body-style="{ height: 'calc(100% - 56px)', display: 'flex', flexDirection: 'column' }"
        >
          <template #header>
            <span class="font-medium">{{ $t('goods.category.goodsInCategory') }}</span>
          </template>
          <ElTable
            :data="goodsList"
            height="100%"
            class="min-h-0 flex-1"
            empty-text=" "
          >
            <ElTableColumn prop="number" :label="$t('goods.table.number')" width="120" />
            <ElTableColumn prop="name" :label="$t('goods.table.name')" min-width="160" />
            <ElTableColumn :label="$t('goods.table.goodsType')" width="90" align="center">
              <template #default="{ row }">
                <ElTag size="small">{{ goodsTypeLabel(row.goods_type) }}</ElTag>
              </template>
            </ElTableColumn>
            <ElTableColumn prop="unit_name" :label="$t('goods.table.unit')" width="80" />
            <ElTableColumn
              prop="retail_price"
              :label="$t('goods.table.retailPrice')"
              width="100"
              align="right"
            />
            <ElTableColumn :label="$t('goods.table.status')" width="80" align="center">
              <template #default="{ row }">
                <ElTag :type="row.is_active ? 'success' : 'info'" size="small">
                  {{ row.is_active ? $t('goods.statusActive') : $t('goods.statusInactive') }}
                </ElTag>
              </template>
            </ElTableColumn>
          </ElTable>
          <div v-if="!goodsLoading && goodsList.length === 0" class="py-6">
            <ElEmpty :description="$t('goods.category.noGoods')" :image-size="64" />
          </div>
          <div class="mt-3 flex justify-end">
            <ElPagination
              v-model:current-page="goodsPage"
              v-model:page-size="goodsPageSize"
              background
              layout="total, prev, pager, next"
              :total="goodsTotal"
            />
          </div>
        </ElCard>
      </div>
    </div>

    <ZqDialog
      v-model="dialogVisible"
      :title="isEdit ? $t('goods.category.editTitle') : $t('goods.category.createTitle')"
      :confirm-loading="confirmLoading"
      @confirm="handleSave"
    >
      <ElForm :model="formData" label-position="top" class="px-1">
        <ElFormItem :label="$t('goods.category.nameLabel')" required>
          <ElInput
            v-model="formData.name"
            :placeholder="$t('goods.category.namePlaceholder')"
          />
        </ElFormItem>
        <ElFormItem :label="$t('goods.category.parentLabel')">
          <ElSelect
            v-model="formData.parent_id"
            clearable
            filterable
            class="w-full"
            :placeholder="$t('goods.category.parentPlaceholder')"
          >
            <ElOption
              v-for="item in parentOptions"
              :key="item.value"
              :label="item.label"
              :value="item.value"
            />
          </ElSelect>
        </ElFormItem>
        <ElFormItem :label="$t('goods.category.remark')">
          <ElInput
            v-model="formData.remark"
            type="textarea"
            :rows="3"
            :placeholder="$t('goods.category.descriptionPlaceholder')"
          />
        </ElFormItem>
      </ElForm>
    </ZqDialog>
  </Page>
</template>

<style scoped>
:deep(.el-input__icon) {
  cursor: pointer;
}

:deep(.el-button--text) {
  padding: 0 4px;
}

.cat-skeleton-item {
  box-sizing: border-box;
  display: flex;
  align-items: center;
  width: 100%;
  padding: 8px 12px;
}

.cat-item {
  min-height: 40px;
}

.category-meta {
  display: grid;
  grid-template-columns: repeat(4, minmax(0, 1fr));
  gap: 16px 24px;
}

.category-meta__item {
  display: flex;
  flex-direction: column;
  gap: 6px;
  min-width: 0;
}

.category-meta__item--wide {
  grid-column: span 1;
}

.category-meta__label {
  font-size: 12px;
  line-height: 1.2;
  color: var(--el-text-color-secondary);
}

.category-meta__value {
  font-size: 14px;
  font-weight: 500;
  line-height: 1.4;
  color: var(--el-text-color-primary);
  word-break: break-word;
}

.category-meta__value--muted {
  font-weight: 400;
  color: var(--el-text-color-secondary);
}

@media (max-width: 1100px) {
  .category-meta {
    grid-template-columns: repeat(2, minmax(0, 1fr));
  }

  .category-meta__item--wide {
    grid-column: span 2;
  }
}
</style>

