<template>
  <div class="page">
    <div class="header">
      <div>
        <h2>{{ graph?.workflow.name || '流程详情' }}</h2>
        <p class="subtitle">{{ graph?.workflow.description }}</p>
      </div>
      <div class="actions">
        <el-button @click="load">刷新</el-button>
        <el-button @click="goBack">返回</el-button>
      </div>
    </div>

    <el-row :gutter="12">
      <el-col :span="8">
        <el-card shadow="never" class="panel">
          <div class="panel-title">节点</div>
          <el-timeline v-if="graph?.states?.length">
            <el-timeline-item
              v-for="node in orderedStates"
              :key="node.id"
              :type="node.type_id === 1 ? 'success' : node.type_id === 2 ? 'info' : 'primary'"
              :timestamp="`序号 ${node.order_id}`"
            >
              <div class="node-line">
                <span>{{ node.label }}</span>
                <el-tag v-if="node.type_id === 1" size="small" type="success">初始</el-tag>
                <el-tag v-else-if="node.type_id === 2" size="small" type="info">结束</el-tag>
              </div>
            </el-timeline-item>
          </el-timeline>
          <el-empty v-else description="暂无节点" />
        </el-card>
      </el-col>
      <el-col :span="16">
        <el-card shadow="never" class="panel">
          <div class="panel-title">连线 / 流转</div>
          <el-table :data="transitionRows" size="small" border v-loading="loading">
            <el-table-column prop="label" label="名称" min-width="160" />
            <el-table-column prop="sourceName" label="源节点" min-width="140" />
            <el-table-column prop="targetName" label="目标节点" min-width="140" />
          </el-table>
          <div class="stats">
            <el-tag type="info">节点 {{ graph?.states?.length || 0 }}</el-tag>
            <el-tag type="info">连线 {{ graph?.transitions?.length || 0 }}</el-tag>
          </div>
        </el-card>
      </el-col>
    </el-row>
  </div>
</template>

<script setup lang="ts">
import { computed, onMounted, ref } from 'vue';
import { useRoute, useRouter } from 'vue-router';
import {
  ElButton,
  ElCard,
  ElCol,
  ElEmpty,
  ElRow,
  ElTable,
  ElTableColumn,
  ElTag,
  ElTimeline,
  ElTimelineItem,
} from 'element-plus';
import { getWorkflowGraph, type WorkflowGraph } from '#/api/workflow/simple';

const route = useRoute();
const router = useRouter();
const graph = ref<WorkflowGraph>();
const loading = ref(false);

const stateMap = computed(() => {
  const map = new Map<string, string>();
  for (const s of graph.value?.states || []) {
    map.set(s.id, s.label);
  }
  return map;
});

const orderedStates = computed(() => {
  return [...(graph.value?.states || [])].sort(
    (a, b) => (a.order_id || 0) - (b.order_id || 0),
  );
});

const transitionRows = computed(() => {
  return (graph.value?.transitions || []).map((t) => ({
    ...t,
    sourceName: stateMap.value.get(t.source) || t.source,
    targetName: stateMap.value.get(t.target) || t.target,
  }));
});

const load = async () => {
  const id = route.params.id as string;
  loading.value = true;
  try {
    const data = await getWorkflowGraph(id);
    graph.value = data as WorkflowGraph;
  } catch {
    graph.value = undefined;
  } finally {
    loading.value = false;
  }
};

const goBack = () => router.back();

onMounted(load);
</script>

<style scoped>
.page {
  display: flex;
  flex-direction: column;
  gap: 12px;
}
.header {
  display: flex;
  align-items: center;
  justify-content: space-between;
}
.actions {
  display: flex;
  gap: 8px;
  align-items: center;
}
.subtitle {
  margin: 0;
  color: var(--el-text-color-secondary);
}
.panel {
  height: 100%;
}
.panel-title {
  font-weight: 600;
  margin-bottom: 8px;
}
.node-line {
  display: flex;
  align-items: center;
  gap: 8px;
}
.stats {
  display: flex;
  gap: 8px;
  margin-top: 10px;
  justify-content: flex-end;
}
</style>
