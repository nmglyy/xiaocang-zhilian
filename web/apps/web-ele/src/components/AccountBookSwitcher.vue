<script lang="ts" setup>
import type { AccountBook } from '#/api/core/erp-ledger';

import { onMounted, onUnmounted, ref } from 'vue';

import { ElMessage, ElOption, ElSelect } from 'element-plus';

import {
  getAccountBooksApi,
  getCurrentAccountBookApi,
} from '#/api/core/erp-ledger';
import {
  getAccountBookId,
  setAccountBook,
} from '#/utils/account-book';

const books = ref<AccountBook[]>([]);
const currentId = ref(getAccountBookId());
const loading = ref(false);

async function loadBooks() {
  loading.value = true;
  try {
    const list = await getAccountBooksApi({ status: 'active' });
    books.value = Array.isArray(list) ? list : [];
    if (!currentId.value) {
      const cur = await getCurrentAccountBookApi();
      if (cur?.id) {
        currentId.value = cur.id;
        setAccountBook(cur.id, cur.name);
      }
    } else if (!books.value.some((b) => b.id === currentId.value) && books.value[0]) {
      currentId.value = books.value[0].id;
      setAccountBook(books.value[0].id, books.value[0].name);
    }
  } catch (error) {
    console.error(error);
  } finally {
    loading.value = false;
  }
}

function onChange(id: string) {
  const book = books.value.find((b) => b.id === id);
  setAccountBook(id, book?.name);
  ElMessage.success(`已切换账套：${book?.name || id}`);
  // 刷新当前页数据
  window.setTimeout(() => window.location.reload(), 300);
}

function onExternalChange() {
  currentId.value = getAccountBookId();
}

onMounted(() => {
  loadBooks();
  window.addEventListener('zq-account-book-changed', onExternalChange);
});

onUnmounted(() => {
  window.removeEventListener('zq-account-book-changed', onExternalChange);
});
</script>

<template>
  <div v-if="books.length > 0" class="account-book-switcher">
    <span class="account-book-switcher__label">账套</span>
    <ElSelect
      v-model="currentId"
      :loading="loading"
      size="small"
      style="width: 160px"
      @change="onChange"
    >
      <ElOption
        v-for="b in books"
        :key="b.id"
        :label="b.is_default ? `${b.name}（默认）` : b.name"
        :value="b.id"
      />
    </ElSelect>
  </div>
</template>

<style scoped>
.account-book-switcher {
  display: inline-flex;
  align-items: center;
  gap: 6px;
  margin-right: 12px;
}
.account-book-switcher__label {
  font-size: 12px;
  opacity: 0.75;
  white-space: nowrap;
}
</style>
