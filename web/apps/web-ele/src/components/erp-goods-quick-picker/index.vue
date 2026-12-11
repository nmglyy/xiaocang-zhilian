<script lang="ts" setup>
import type { GoodsItem } from '#/api/core/erp-base';

import { nextTick, onBeforeUnmount, ref } from 'vue';

import { ElInput, ElMessage } from 'element-plus';

import { getGoodsListApi } from '#/api/core/erp-base';

type GoodsSuggestion = GoodsItem & {
  display_label: string;
};

const props = withDefaults(
  defineProps<{
    placeholder?: string;
    tip?: string;
  }>(),
  {
    placeholder: '输入商品编号或名称',
    tip: '输入关键字后自动下拉，支持上下键选择，回车确认',
  },
);

const emit = defineEmits<{
  select: [goods: GoodsItem];
}>();

const rootRef = ref<HTMLElement | null>(null);
const keyword = ref('');
const loading = ref(false);
const dropdownVisible = ref(false);
const suggestions = ref<GoodsSuggestion[]>([]);
const activeIndex = ref(-1);
const dropdownStyle = ref<Record<string, string>>({});

let searchTimer: ReturnType<typeof setTimeout> | null = null;

function getAnchorRect(): DOMRect | null {
  const input = rootRef.value?.querySelector('.el-input__wrapper');
  if (input instanceof HTMLElement) {
    return input.getBoundingClientRect();
  }
  return rootRef.value?.getBoundingClientRect() ?? null;
}

function updateDropdownPosition() {
  const rect = getAnchorRect();
  if (!rect) return;

  const maxPanel = 288;
  const gap = 4;
  const spaceBelow = window.innerHeight - rect.bottom - gap;
  const spaceAbove = rect.top - gap;
  const openUp = spaceBelow < Math.min(maxPanel, 160) && spaceAbove > spaceBelow;
  const maxHeight = Math.max(
    120,
    Math.min(maxPanel, openUp ? spaceAbove : spaceBelow),
  );

  dropdownStyle.value = {
    position: 'fixed',
    left: `${Math.max(8, rect.left)}px`,
    width: `${Math.max(rect.width, 200)}px`,
    zIndex: '4100',
    maxHeight: `${maxHeight}px`,
    ...(openUp
      ? {
          top: 'auto',
          bottom: `${window.innerHeight - rect.top + gap}px`,
        }
      : {
          top: `${rect.bottom + gap}px`,
          bottom: 'auto',
        }),
  };
}

function bindPositionListeners() {
  window.addEventListener('resize', updateDropdownPosition);
  window.addEventListener('scroll', updateDropdownPosition, true);
}

function unbindPositionListeners() {
  window.removeEventListener('resize', updateDropdownPosition);
  window.removeEventListener('scroll', updateDropdownPosition, true);
}

async function loadSuggestions(searchKeyword?: string) {
  try {
    loading.value = true;
    const query = (searchKeyword ?? keyword.value ?? '').trim();
    const res = await getGoodsListApi({
      page: 1,
      pageSize: 20,
      number: query || undefined,
      name: query || undefined,
      is_active: true,
    });
    suggestions.value = (res.items || []).map((item) => ({
      ...item,
      display_label: `${item.number || ''} - ${item.name || ''}${item.specification || item.spec ? ` / ${item.specification || item.spec}` : ''}`,
    }));
    return suggestions.value;
  } finally {
    loading.value = false;
  }
}

function closeDropdown() {
  dropdownVisible.value = false;
  activeIndex.value = -1;
  unbindPositionListeners();
}

async function openDropdown() {
  dropdownVisible.value = true;
  await nextTick();
  updateDropdownPosition();
  bindPositionListeners();
}

async function searchGoods(searchKeyword: string) {
  const query = searchKeyword.trim();
  if (!query) {
    suggestions.value = [];
    closeDropdown();
    return;
  }

  const list = await loadSuggestions(query);
  if (list.length > 0) {
    activeIndex.value = 0;
    await openDropdown();
  } else {
    closeDropdown();
  }
}

function handleInput(value: string) {
  keyword.value = value;
  if (searchTimer) {
    clearTimeout(searchTimer);
  }
  searchTimer = setTimeout(() => {
    void searchGoods(value);
  }, 150);
}

function handleFocus() {
  if (keyword.value.trim()) {
    void searchGoods(keyword.value);
    return;
  }
  if (suggestions.value.length > 0) {
    activeIndex.value = 0;
    void openDropdown();
  }
}

function handleBlur() {
  window.setTimeout(() => {
    closeDropdown();
  }, 120);
}

function moveSelection(step: number) {
  if (!suggestions.value.length) return;
  if (!dropdownVisible.value) {
    activeIndex.value = 0;
    void openDropdown();
    return;
  }

  const nextIndex = activeIndex.value + step;
  if (nextIndex < 0) {
    activeIndex.value = suggestions.value.length - 1;
    return;
  }
  if (nextIndex >= suggestions.value.length) {
    activeIndex.value = 0;
    return;
  }
  activeIndex.value = nextIndex;
}

function confirmSelection() {
  const target = suggestions.value[activeIndex.value] || suggestions.value[0];
  if (!target) {
    ElMessage.warning('未找到可添加的商品');
    return;
  }

  emit('select', target);
  keyword.value = '';
  suggestions.value = [];
  closeDropdown();
}

function handleKeydown(evt: Event | KeyboardEvent) {
  const event = evt as KeyboardEvent;
  if (event.key === 'ArrowDown') {
    event.preventDefault();
    moveSelection(1);
    return;
  }
  if (event.key === 'ArrowUp') {
    event.preventDefault();
    moveSelection(-1);
    return;
  }
  if (event.key === 'Enter') {
    event.preventDefault();
    confirmSelection();
    return;
  }
  if (event.key === 'Escape') {
    closeDropdown();
  }
}

function handleSelect(goods: GoodsSuggestion) {
  emit('select', goods);
  keyword.value = '';
  suggestions.value = [];
  closeDropdown();
}

onBeforeUnmount(() => {
  if (searchTimer) {
    clearTimeout(searchTimer);
  }
  unbindPositionListeners();
});
</script>

<template>
  <div ref="rootRef" class="relative">
    <ElInput
      v-model="keyword"
      clearable
      :placeholder="props.placeholder"
      @input="handleInput"
      @focus="handleFocus"
      @blur="handleBlur"
      @keydown="handleKeydown"
    />
    <Teleport to="body">
      <div
        v-if="dropdownVisible"
        class="overflow-auto rounded-md border border-[var(--el-border-color)] bg-white shadow-lg"
        :style="dropdownStyle"
      >
        <div
          v-for="(item, index) in suggestions"
          :key="item.id"
          class="cursor-pointer border-b border-[var(--el-border-color-lighter)] px-3 py-2 last:border-b-0"
          :class="
            index === activeIndex
              ? 'bg-[var(--el-color-primary-light-9)] text-[var(--el-color-primary)]'
              : 'bg-white'
          "
          @mousedown.prevent="handleSelect(item)"
          @mouseenter="activeIndex = index"
        >
          <div class="text-sm font-medium">
            {{ item.name || '-' }}
          </div>
          <div class="mt-1 text-xs text-[var(--el-text-color-secondary)]">
            编号：{{ item.number || '-' }}
            <span v-if="item.specification || item.spec">
              / 规格：{{ item.specification || item.spec }}
            </span>
            <span v-if="item.unit_name"> / 单位：{{ item.unit_name }}</span>
          </div>
        </div>
        <div
          v-if="!loading && suggestions.length === 0"
          class="px-3 py-2 text-xs text-[var(--el-text-color-secondary)]"
        >
          未找到匹配商品
        </div>
      </div>
    </Teleport>
    <div class="mt-2 text-xs text-[var(--el-text-color-secondary)]">
      {{ props.tip }}
    </div>
  </div>
</template>
