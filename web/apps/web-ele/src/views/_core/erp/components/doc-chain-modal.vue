<script lang="ts" setup>
// S121c/审计#06：端到端单据链路时间线弹窗（通用组件）
// 传入 order_type/order_id，后端 /api/core/erp/doc-chain 双向 BFS 出全链路
import type { TimelineSlotProps } from 'element-plus';

import { ref, watch } from 'vue';

import { ElDialog, ElMessage, ElTag, ElTimeline, ElTimelineItem } from 'element-plus';

import { requestClient } from '#/api/request';

const props = defineProps<{
  orderId?: string;
  orderType?: string;
  visible: boolean;
}>();

const emit = defineEmits<{ (e: 'update:visible', v: boolean): void }>();

const loading = ref(false);
const nodes = ref<any[]>([]);
const edges = ref<any[]>([]);

const NODE_TAG_TYPE: Record<string, string> = {
  sales_order: 'primary',
  sales_out: 'success',
  sales_return: 'warning',
  purchase_order: 'primary',
  purchase_in: 'success',
  purchase_return: 'warning',
  tax_invoice: 'info',
  receipt: 'success',
  payment: 'warning',
  return_refund: 'danger',
  voucher: 'info',
};

async function load() {
  if (!props.orderType || !props.orderId) return;
  loading.value = true;
  try {
    const res: any = await requestClient.get(
      `/api/core/erp/doc-chain/${props.orderType}/${props.orderId}`,
    );
    nodes.value = res?.nodes ?? [];
    edges.value = res?.edges ?? [];
  } catch (e: any) {
    ElMessage.error(e?.message || '链路加载失败');
    nodes.value = [];
  } finally {
    loading.value = false;
  }
}

watch(
  () => [props.visible, props.orderType, props.orderId],
  ([v]) => {
    if (v) load();
  },
);

function childrenOf(key: string): string[] {
  return edges.value.filter((e: any) => e[0] === key).map((e: any) => e[1]);
}

function statusText(s: string) {
  const map: Record<string, string> = {
    draft: '草稿', approved: '已审核', processing: '处理中', completed: '已完成',
    posted: '已记账', registered: '已登记', matched: '已勾稽', certified: '已认证',
    cancelled: '已取消', red: '红字', void: '作废',
  };
  return map[s] || s;
}
</script>

<template>
  <ElDialog
    :model-value="visible"
    title="单据链路时间线"
    width="640px"
    @update:model-value="(v: boolean) => emit('update:visible', v)"
  >
    <div v-loading="loading">
      <ElTimeline v-if="nodes.length > 0">
        <ElTimelineItem
          v-for="n in nodes"
          :key="`${n.node_type}:${n.id}`"
          :timestamp="`${n.date || '-'}｜${n.number || '-'}`"
          :type="(childrenOf(`${n.node_type}:${n.id}`).length > 0 ? 'primary' : undefined) as TimelineSlotProps['type']"
        >
          <div class="flex items-center gap-2">
            <ElTag :type="(NODE_TAG_TYPE[n.node_type] || 'info') as any" size="small">
              {{ n.label }}
            </ElTag>
            <span class="text-sm">金额 {{ n.amount }}</span>
            <ElTag v-if="n.status" size="small" type="info">{{ statusText(n.status) }}</ElTag>
          </div>
        </ElTimelineItem>
      </ElTimeline>
      <div v-else-if="!loading" class="py-6 text-center text-gray-400">暂无链路数据</div>
    </div>
  </ElDialog>
</template>
