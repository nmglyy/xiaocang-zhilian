<script lang="ts" setup>
import type { ProjectAlert } from '#/api/core/erp-project';

import { computed, ref, watch } from 'vue';

import { ElButton, ElEmpty, ElTable, ElTableColumn, ElTag } from 'element-plus';

const props = defineProps<{ alerts: ProjectAlert[] }>();

const emit = defineEmits<{
  (e: 'ack', row: ProjectAlert): void;
  (e: 'close-alert', row: ProjectAlert): void;
  (e: 'open', id: string): void;
}>();

const SEVERITIES = [
  { key: 'critical', label: '严重', tone: 'text-rose-500', dot: 'bg-rose-500' },
  { key: 'warning', label: '警告', tone: 'text-amber-500', dot: 'bg-amber-500' },
  { key: 'info', label: '提示', tone: 'text-sky-500', dot: 'bg-sky-500' },
] as const;

const active = ref<string>('critical');

function severityOf(row: ProjectAlert): string {
  const value = row.severity || 'info';
  return ['critical', 'warning'].includes(value) ? value : 'info';
}

const buckets = computed(() =>
  SEVERITIES.map((item) => ({
    ...item,
    rows: (props.alerts || []).filter((row) => severityOf(row) === item.key),
  })),
);

const currentRows = computed(
  () => buckets.value.find((item) => item.key === active.value)?.rows || [],
);

watch(
  () => props.alerts,
  () => {
    // 默认落在第一个非空级别，避免打开页面看到空页签
    if (currentRows.value.length > 0) return;
    const first = buckets.value.find((item) => item.rows.length > 0);
    if (first) active.value = first.key;
  },
  { deep: true },
);

function rowClass({ row }: { row: ProjectAlert }) {
  return severityOf(row) === 'critical' ? 'alert-critical-row' : '';
}
</script>

<template>
  <div>
    <div class="mb-3 flex flex-wrap items-center gap-2">
      <button
        v-for="item in buckets"
        :key="item.key"
        type="button"
        class="group relative flex items-center gap-1.5 rounded-lg border px-3 py-1.5 text-xs transition-all"
        :class="
          active === item.key
            ? 'border-[#4f6bff]/50 bg-[#4f6bff]/10 font-medium text-[#4f6bff]'
            : 'border-border bg-card text-muted-foreground hover:border-[#4f6bff]/30'
        "
        @click="active = item.key"
      >
        <span class="h-1.5 w-1.5 rounded-full" :class="item.dot"></span>
        {{ item.label }}
        <span
          class="rounded-full px-1.5 py-0.5 text-[10px] tabular-nums"
          :class="active === item.key ? 'bg-[#4f6bff]/15' : 'bg-slate-500/10'"
        >
          {{ item.rows.length }}
        </span>
        <span
          v-if="active === item.key"
          class="absolute inset-x-2 -bottom-px h-0.5 rounded-full bg-gradient-to-r from-[#4f6bff] to-[#22d3ee]"
        ></span>
      </button>
      <span class="ml-auto text-[11px] text-muted-foreground">
        仅显示未关闭预警，共 {{ alerts.length }} 条
      </span>
    </div>

    <ElTable
      v-if="currentRows.length > 0"
      :data="currentRows"
      size="small"
      :row-class-name="rowClass"
      max-height="320"
    >
      <ElTableColumn label="项目" min-width="180">
        <template #default="{ row }">
          <button
            type="button"
            class="text-left text-[13px] font-medium text-[#4f6bff] hover:underline"
            @click="emit('open', row.project_id)"
          >
            {{ row.project_code }} {{ row.project_name }}
          </button>
        </template>
      </ElTableColumn>
      <ElTableColumn prop="alert_type_display" label="类型" width="110" />
      <ElTableColumn prop="title" label="标题" min-width="150" show-overflow-tooltip />
      <ElTableColumn prop="message" label="说明" min-width="200" show-overflow-tooltip />
      <ElTableColumn label="级别" width="86" align="center">
        <template #default="{ row }">
          <ElTag
            size="small"
            :type="
              severityOf(row) === 'critical'
                ? 'danger'
                : severityOf(row) === 'warning'
                  ? 'warning'
                  : 'info'
            "
          >
            {{ row.severity_display || row.severity }}
          </ElTag>
        </template>
      </ElTableColumn>
      <ElTableColumn label="操作" width="120" align="right">
        <template #default="{ row }">
          <ElButton link type="primary" size="small" @click="emit('ack', row)">
            确认
          </ElButton>
          <ElButton
            link
            type="danger"
            size="small"
            @click="emit('close-alert', row)"
          >
            关闭
          </ElButton>
        </template>
      </ElTableColumn>
    </ElTable>
    <ElEmpty v-else description="该级别暂无预警，可先扫描预警" :image-size="60" />
  </div>
</template>

<style scoped>
:deep(.alert-critical-row) {
  position: relative;
  box-shadow: inset 3px 0 0 0 #ef4444;
}
</style>
