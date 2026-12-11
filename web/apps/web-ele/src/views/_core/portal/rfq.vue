<script lang="ts" setup>
import { onMounted, reactive, ref } from 'vue';

import {
  ElButton,
  ElDrawer,
  ElInputNumber,
  ElMessage,
  ElTable,
  ElTableColumn,
  ElTag,
} from 'element-plus';

import {
  portalRfqDetailApi,
  portalRfqListApi,
  portalRfqQuoteApi,
} from '#/api/core/portal';

defineOptions({ name: 'PortalRfq' });

const rows = ref<any[]>([]);
const loading = ref(false);
const detail = ref<any>(null);
const open = ref(false);
const quoteForm = reactive<Record<string, { price: number; lead_time_days?: number }>>({});

async function load() {
  loading.value = true;
  try {
    rows.value = await portalRfqListApi();
  } finally {
    loading.value = false;
  }
}

async function openDetail(row: any) {
  detail.value = await portalRfqDetailApi(row.id);
  for (const line of detail.value.lines || []) {
    quoteForm[line.id] = {
      price: Number(line.my_quote?.price || 0),
      lead_time_days: line.my_quote?.lead_time_days || undefined,
    };
  }
  open.value = true;
}

async function submitQuote(line: any) {
  const f = quoteForm[line.id];
  if (!f?.price || f.price <= 0) {
    ElMessage.warning('请输入有效单价');
    return;
  }
  await portalRfqQuoteApi(detail.value.id, {
    line_id: line.id,
    price: f.price,
    lead_time_days: f.lead_time_days,
  });
  ElMessage.success('报价已提交');
  await openDetail(detail.value);
  await load();
}

onMounted(load);
</script>

<template>
  <div>
    <h2 class="page-title">询价报价</h2>
    <ElTable v-loading="loading" :data="rows" border stripe>
      <ElTableColumn prop="number" label="询价单号" min-width="140" />
      <ElTableColumn prop="name" label="主题" min-width="160" />
      <ElTableColumn prop="status" label="状态" width="100">
        <template #default="{ row }">
          <ElTag size="small">{{ row.status }}</ElTag>
        </template>
      </ElTableColumn>
      <ElTableColumn prop="order_date" label="询价日" width="120" />
      <ElTableColumn label="操作" width="100" fixed="right">
        <template #default="{ row }">
          <ElButton link type="primary" @click="openDetail(row)">报价</ElButton>
        </template>
      </ElTableColumn>
    </ElTable>

    <ElDrawer v-model="open" size="640px" title="询价明细">
      <template v-if="detail">
        <p class="meta">{{ detail.number }} · {{ detail.name || '—' }}</p>
        <div v-for="line in detail.lines" :key="line.id" class="line-card">
          <div class="line-head">
            <strong>{{ line.goods_name }}</strong>
            <span>{{ line.quantity }} {{ line.unit_name }}</span>
          </div>
          <div class="line-form">
            <label>单价</label>
            <ElInputNumber
              v-model="quoteForm[line.id].price"
              :min="0"
              :precision="2"
            />
            <label>交期(天)</label>
            <ElInputNumber
              v-model="quoteForm[line.id].lead_time_days"
              :min="0"
            />
            <ElButton type="primary" @click="submitQuote(line)">提交</ElButton>
          </div>
          <div v-if="line.my_quote" class="my-quote">
            已报 {{ line.my_quote.price }}
            <ElTag v-if="line.my_quote.selected" size="small" type="success">
              已中选
            </ElTag>
          </div>
        </div>
      </template>
    </ElDrawer>
  </div>
</template>

<style scoped>
.page-title {
  margin: 0 0 16px;
  font-size: 22px;
}
.meta {
  color: #5a6b62;
  margin-bottom: 12px;
}
.line-card {
  padding: 12px;
  margin-bottom: 12px;
  border: 1px solid rgba(28, 43, 36, 0.1);
  border-radius: 8px;
  background: #fff;
}
.line-head {
  display: flex;
  justify-content: space-between;
  margin-bottom: 8px;
}
.line-form {
  display: flex;
  flex-wrap: wrap;
  gap: 8px;
  align-items: center;
}
.my-quote {
  margin-top: 8px;
  font-size: 13px;
  color: #3a4a42;
}
</style>
