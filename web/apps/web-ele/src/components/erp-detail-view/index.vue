<script setup lang="ts">
import { computed, ref, useSlots, watch } from 'vue';

import { ElTabPane, ElTabs, ElTag } from 'element-plus';

interface MetaItem {
  label: string;
  value?: null | string;
}

interface StatItem {
  label: string;
  value?: null | number | string;
}

const props = withDefaults(
  defineProps<{
    approvalBadge?: string;
    approvalTitle?: string;
    /** 是否已有审批工单（用于 TAB 徽标；有 #approval 插槽即显示审批 TAB） */
    approvalVisible?: boolean;
    amountLabel?: string;
    amountSub?: string;
    amountValue?: string;
    detailTabLabel?: string;
    eyebrow?: string;
    metaItems?: MetaItem[];
    note?: string;
    noteLabel?: string;
    number?: string;
    stats?: StatItem[];
    statusLabel?: string;
    statusType?: '' | 'danger' | 'info' | 'primary' | 'success' | 'warning';
    tableExtra?: string;
    tableTitle?: string;
  }>(),
  {
    approvalBadge: '',
    approvalTitle: '审批流程',
    approvalVisible: false,
    amountLabel: '业务金额',
    amountSub: '',
    amountValue: '¥0.00',
    detailTabLabel: '业务详情',
    eyebrow: '业务详情',
    metaItems: () => [],
    note: '',
    noteLabel: '备注说明',
    number: '-',
    stats: () => [],
    statusLabel: '-',
    statusType: 'info',
    tableExtra: '',
    tableTitle: '明细清单',
  },
);

const slots = useSlots();
const activeTab = ref<'detail' | 'approval'>('detail');

const hasTable = computed(() => !!slots.table);
const hasApproval = computed(() => !!slots.approval);
const useTabs = computed(() => hasTable.value && hasApproval.value);

const normalizedMetaItems = computed(() =>
  (props.metaItems || []).filter((item) => item?.label),
);
const normalizedStats = computed(() =>
  (props.stats || []).filter((item) => item?.label),
);

const approvalTabBadge = computed(() => {
  if (props.approvalBadge) return props.approvalBadge;
  return props.approvalVisible ? '已发起' : '';
});

watch(
  () => props.number,
  () => {
    activeTab.value = 'detail';
  },
);
</script>

<template>
  <div class="erp-detail">
    <div class="erp-detail__hero">
      <div class="erp-detail__hero-main">
        <div class="erp-detail__eyebrow">{{ eyebrow }}</div>
        <div class="erp-detail__number-row">
          <div class="erp-detail__number">{{ number || '-' }}</div>
          <ElTag :type="statusType" size="large">
            {{ statusLabel || '-' }}
          </ElTag>
        </div>
        <div v-if="normalizedMetaItems.length" class="erp-detail__hero-meta">
          <span v-for="item in normalizedMetaItems" :key="item.label">
            {{ item.label }}：{{ item.value || '-' }}
          </span>
        </div>
        <div class="erp-detail__hero-note">
          <div class="erp-detail__hero-note-label">{{ noteLabel }}</div>
          <div class="erp-detail__hero-note-text">
            {{ note || '暂无备注信息' }}
          </div>
        </div>
      </div>

      <div class="erp-detail__hero-side">
        <div class="erp-detail__hero-kpi">
          <div class="erp-detail__hero-label">{{ amountLabel }}</div>
          <div class="erp-detail__hero-value">{{ amountValue || '¥0.00' }}</div>
          <div class="erp-detail__hero-sub">{{ amountSub || ' ' }}</div>
        </div>

        <div v-if="normalizedStats.length" class="erp-detail__hero-stats">
          <div
            v-for="item in normalizedStats"
            :key="item.label"
            class="erp-detail__hero-stat"
          >
            <span>{{ item.label }}</span>
            <strong>{{ item.value ?? '-' }}</strong>
          </div>
        </div>
      </div>
    </div>

    <ElTabs v-if="useTabs" v-model="activeTab" class="erp-detail__tabs">
      <ElTabPane name="detail">
        <template #label>
          <span class="erp-detail__tab-label">
            {{ detailTabLabel }}
            <span v-if="tableExtra" class="erp-detail__tab-count">
              {{ tableExtra.replace(/^共\s*/, '').replace(/\s*条$/, '') || tableExtra }}
            </span>
          </span>
        </template>
        <div class="erp-detail__panel">
          <div class="erp-detail__panel-header">
            <div class="erp-detail__panel-title">{{ tableTitle }}</div>
            <div class="erp-detail__panel-extra">{{ tableExtra }}</div>
          </div>
          <slot name="table" />
        </div>
      </ElTabPane>

      <ElTabPane name="approval">
        <template #label>
          <span class="erp-detail__tab-label">
            {{ approvalTitle }}
            <ElTag
              v-if="approvalTabBadge"
              size="small"
              effect="plain"
              :type="approvalVisible ? 'warning' : 'info'"
              class="erp-detail__tab-tag"
            >
              {{ approvalTabBadge }}
            </ElTag>
          </span>
        </template>
        <div class="erp-detail__panel erp-detail__panel--approval">
          <slot name="approval" />
        </div>
      </ElTabPane>
    </ElTabs>

    <template v-else>
      <div v-if="hasTable" class="erp-detail__panel">
        <div class="erp-detail__panel-header">
          <div class="erp-detail__panel-title">{{ tableTitle }}</div>
          <div class="erp-detail__panel-extra">{{ tableExtra }}</div>
        </div>
        <slot name="table" />
      </div>

      <div v-if="hasApproval" class="erp-detail__panel erp-detail__panel--approval">
        <div class="erp-detail__panel-header">
          <div class="erp-detail__panel-title">{{ approvalTitle }}</div>
        </div>
        <slot name="approval" />
      </div>
    </template>
  </div>
</template>

<style scoped>
.erp-detail {
  display: flex;
  flex-direction: column;
  gap: 16px;
}

.erp-detail__hero {
  display: flex;
  justify-content: space-between;
  gap: 24px;
  padding: 20px 22px;
  border: 1px solid var(--el-border-color-lighter);
  border-radius: 18px;
  background:
    linear-gradient(135deg, rgb(245 248 255 / 95%) 0%, rgb(255 255 255 / 100%) 55%),
    linear-gradient(180deg, rgb(64 158 255 / 6%) 0%, transparent 100%);
}

.erp-detail__hero-main {
  flex: 1;
  min-width: 0;
}

.erp-detail__eyebrow {
  color: var(--el-text-color-secondary);
  font-size: 12px;
  letter-spacing: 0.08em;
}

.erp-detail__number-row {
  margin-top: 8px;
  display: flex;
  align-items: center;
  gap: 12px;
  flex-wrap: wrap;
}

.erp-detail__number {
  color: var(--el-text-color-primary);
  font-size: 28px;
  font-weight: 700;
  line-height: 1.2;
  word-break: break-word;
}

.erp-detail__hero-meta {
  margin-top: 12px;
  display: flex;
  flex-wrap: wrap;
  gap: 16px;
  color: var(--el-text-color-regular);
  font-size: 13px;
}

.erp-detail__hero-note {
  margin-top: 16px;
  padding: 14px 16px;
  border-radius: 14px;
  background: rgb(255 255 255 / 72%);
  border: 1px dashed rgb(64 158 255 / 20%);
}

.erp-detail__hero-note-label {
  color: var(--el-text-color-secondary);
  font-size: 12px;
}

.erp-detail__hero-note-text {
  margin-top: 8px;
  color: var(--el-text-color-primary);
  font-size: 14px;
  line-height: 1.7;
  word-break: break-word;
}

.erp-detail__hero-side {
  width: 320px;
  display: flex;
  flex-direction: column;
  gap: 14px;
}

.erp-detail__hero-kpi,
.erp-detail__hero-stats {
  padding: 16px 18px;
  border-radius: 16px;
  background: rgb(255 255 255 / 88%);
  border: 1px solid rgb(64 158 255 / 12%);
  box-shadow: 0 10px 24px rgb(31 35 41 / 6%);
}

.erp-detail__hero-label {
  color: var(--el-text-color-secondary);
  font-size: 12px;
}

.erp-detail__hero-value {
  margin-top: 8px;
  color: var(--el-color-warning);
  font-size: 28px;
  font-weight: 700;
  line-height: 1.2;
}

.erp-detail__hero-sub {
  margin-top: 6px;
  min-height: 18px;
  color: var(--el-text-color-secondary);
  font-size: 12px;
}

.erp-detail__tabs :deep(.el-tabs__header) {
  margin-bottom: 12px;
}

.erp-detail__tabs :deep(.el-tabs__nav-wrap::after) {
  height: 1px;
}

.erp-detail__tab-label {
  display: inline-flex;
  align-items: center;
  gap: 8px;
}

.erp-detail__tab-count {
  display: inline-flex;
  align-items: center;
  justify-content: center;
  min-width: 20px;
  height: 20px;
  padding: 0 6px;
  border-radius: 999px;
  background: var(--el-fill-color);
  color: var(--el-text-color-secondary);
  font-size: 12px;
  line-height: 1;
}

.erp-detail__tab-tag {
  margin-left: 2px;
}

.erp-detail__panel {
  padding: 18px 20px;
  border: 1px solid var(--el-border-color-lighter);
  border-radius: 16px;
  background: var(--el-fill-color-blank);
  box-shadow: 0 10px 24px rgb(31 35 41 / 4%);
}

.erp-detail__panel--approval {
  min-height: 240px;
}

.erp-detail__panel-title {
  color: var(--el-text-color-primary);
  font-size: 16px;
  font-weight: 700;
}

.erp-detail__panel-header {
  margin-bottom: 14px;
  display: flex;
  align-items: center;
  justify-content: space-between;
  gap: 12px;
}

.erp-detail__panel-extra {
  color: var(--el-text-color-secondary);
  font-size: 12px;
}

.erp-detail__hero-stats {
  display: grid;
  grid-template-columns: repeat(2, minmax(0, 1fr));
  gap: 12px;
}

.erp-detail__hero-stat {
  padding: 12px 0;
  border-bottom: 1px solid var(--el-border-color-lighter);
}

.erp-detail__hero-stat:nth-last-child(-n + 2) {
  border-bottom: none;
  padding-bottom: 0;
}

.erp-detail__hero-stat span {
  display: block;
  color: var(--el-text-color-secondary);
  font-size: 12px;
}

.erp-detail__hero-stat strong {
  display: block;
  margin-top: 6px;
  color: var(--el-text-color-primary);
  font-size: 15px;
  font-weight: 700;
  line-height: 1.5;
}

@media (max-width: 960px) {
  .erp-detail__hero {
    flex-direction: column;
  }

  .erp-detail__hero-side {
    width: 100%;
  }
}
</style>
