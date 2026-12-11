<script lang="ts" setup>
import type { BusinessTicketInfo } from '#/api/core/workflow-business';
import type { Ticket, TicketStatistics } from '#/api/workflow/simple';
import type { AnalysisOverviewItem } from '@vben/common-ui';
import type { TabOption } from '@vben/types';

import { computed, onMounted, reactive, ref } from 'vue';

import {
  AnalysisChartCard,
  AnalysisChartsTabs,
  AnalysisOverview,
} from '@vben/common-ui';
import {
  SvgBellIcon,
  SvgCakeIcon,
  SvgCardIcon,
  SvgDownloadIcon,
} from '@vben/icons';

import {
  ElButton,
  ElDrawer,
  ElEmpty,
  ElInput,
  ElMessage,
  ElMessageBox,
  ElOption,
  ElSelect,
  ElTag,
} from 'element-plus';

import WorkflowApprovalFlow from '#/components/workflow-approval-flow/index.vue';
import AiAssistantDrawer from '#/components/ai-assistant/index.vue';
import { getBusinessTicketApi, approveWorkflowTicketApi, rejectWorkflowTicketApi } from '#/api/core/workflow-business';
import {
  getCreatedTickets,
  getDoneTickets,
  getTicketStatistics,
  getTodoTickets,
} from '#/api/workflow/simple';

import AnalyticsResultDistribution from './analytics-result-distribution.vue';
import AnalyticsWorkbenchList from './analytics-workbench-list.vue';
import AnalyticsWorkflowDistribution from './analytics-workflow-distribution.vue';

const loading = ref(false);
const todoTickets = ref<Ticket[]>([]);
const createdTickets = ref<Ticket[]>([]);
const doneTickets = ref<Ticket[]>([]);
const filterWorkflowId = ref('');
const filterKeyword = ref('');
const stats = ref<TicketStatistics>({
  total_todos: 0,
  total_dones: 0,
  total_created: 0,
  overdue_todos: 0,
  today_dones: 0,
  by_workflow: [],
  by_result: {},
});
const pager = reactive({
  todo: {
    page: 1,
    pageSize: 6,
    total: 0,
  },
  created: {
    page: 1,
    pageSize: 6,
    total: 0,
  },
  done: {
    page: 1,
    pageSize: 6,
    total: 0,
  },
});

const drawerVisible = ref(false);
const activeTicket = ref<Ticket | null>(null);
const approvalInfo = ref<BusinessTicketInfo | null>(null);
const detailLoading = ref(false);
const aiAssistantVisible = ref(false);

const chartTabs: TabOption[] = [
  { label: '待我审核', value: 'todo' },
  { label: '我发起的审核', value: 'created' },
  { label: '已审批', value: 'done' },
];

const overviewItems = computed<AnalysisOverviewItem[]>(() => [
  {
    icon: SvgCardIcon,
    title: '待我审核',
    totalTitle: '超时待审',
    totalValue: Number(stats.value.overdue_todos || 0),
    value: Number(stats.value.total_todos || 0),
  },
  {
    icon: SvgCakeIcon,
    title: '我发起的审核',
    totalTitle: '涉及流程',
    totalValue: Number(stats.value.by_workflow.length || 0),
    value: Number(stats.value.total_created || 0),
  },
  {
    icon: SvgDownloadIcon,
    title: '已审批',
    totalTitle: '今日已审批',
    totalValue: Number(stats.value.today_dones || 0),
    value: Number(stats.value.total_dones || 0),
  },
  {
    icon: SvgBellIcon,
    title: '驳回记录',
    totalTitle: '转交记录',
    totalValue: Number(stats.value.by_result.transferred || 0),
    value: Number(stats.value.by_result.rejected || 0),
  },
]);

const reminderItems = computed(() => {
  const items: Array<{ label: string; value: string; type: 'danger' | 'info' | 'success' | 'warning' }> = [];
  items.push({
    label: '超时待审',
    value: `${stats.value.overdue_todos || 0} 项`,
    type: 'danger',
  });
  items.push({
    label: '今日已审批',
    value: `${stats.value.today_dones || 0} 项`,
    type: 'success',
  });
  const rejectedCreated = createdTickets.value.filter((item) => item.business_status === 'draft').length;
  items.push({
    label: '我发起被驳回',
    value: `${rejectedCreated} 项`,
    type: 'warning',
  });
  const nearestTodo = todoTickets.value[0];
  items.push({
    label: '最优先处理',
    value: nearestTodo?.business_number || nearestTodo?.title || '暂无',
    type: 'info',
  });
  return items;
});

const workflowOptions = computed(() => {
  const source = Array.isArray(stats.value.by_workflow) ? stats.value.by_workflow : [];
  return source.map((item) => ({
    label: item.workflow_name,
    value: item.workflow_id,
  }));
});

async function loadWorkbench() {
  loading.value = true;
  try {
    const [todoRes, createdRes, doneRes, statsRes] = await Promise.all([
      getTodoTickets({
        page: pager.todo.page,
        pageSize: pager.todo.pageSize,
        workflow_id: filterWorkflowId.value || undefined,
        keyword: filterKeyword.value || undefined,
      }),
      getCreatedTickets({
        page: pager.created.page,
        pageSize: pager.created.pageSize,
        workflow_id: filterWorkflowId.value || undefined,
        keyword: filterKeyword.value || undefined,
      }),
      getDoneTickets({
        page: pager.done.page,
        pageSize: pager.done.pageSize,
        workflow_id: filterWorkflowId.value || undefined,
        keyword: filterKeyword.value || undefined,
      }),
      getTicketStatistics(),
    ]);
    todoTickets.value = todoRes.items || [];
    createdTickets.value = createdRes.items || [];
    doneTickets.value = doneRes.items || [];
    pager.todo.total = Number(todoRes.total || 0);
    pager.created.total = Number(createdRes.total || 0);
    pager.done.total = Number(doneRes.total || 0);
    stats.value = statsRes;
  } finally {
    loading.value = false;
  }
}

function handleQuery() {
  pager.todo.page = 1;
  pager.created.page = 1;
  pager.done.page = 1;
  void loadWorkbench();
}

function handleReset() {
  filterWorkflowId.value = '';
  filterKeyword.value = '';
  pager.todo.page = 1;
  pager.created.page = 1;
  pager.done.page = 1;
  void loadWorkbench();
}

function handlePageChange(mode: 'created' | 'done' | 'todo', page: number) {
  pager[mode].page = page;
  void loadWorkbench();
}

function handlePageSizeChange(mode: 'created' | 'done' | 'todo', pageSize: number) {
  pager[mode].pageSize = pageSize;
  pager[mode].page = 1;
  void loadWorkbench();
}

async function openTicket(ticket: Ticket) {
  activeTicket.value = ticket;
  drawerVisible.value = true;
  approvalInfo.value = null;
  if (!ticket.business_type || !ticket.business_id) {
    return;
  }
  detailLoading.value = true;
  try {
    approvalInfo.value = await getBusinessTicketApi(ticket.business_type, ticket.business_id);
  } catch {
    ElMessage.error('加载审批详情失败');
  } finally {
    detailLoading.value = false;
  }
}

async function handleApprove(ticket: Ticket, prefill = '') {
  try {
    const result = await ElMessageBox.prompt('请输入审批意见（可为空）', '审批通过', {
      confirmButtonText: '确定',
      cancelButtonText: '取消',
      inputPlaceholder: '例如：同意执行',
      inputValue: prefill,
    });
    await approveWorkflowTicketApi(ticket.id, result.value || '');
    ElMessage.success('审批通过');
    aiAssistantVisible.value = false;
    await loadWorkbench();
    if (activeTicket.value?.id === ticket.id) {
      await openTicket(ticket);
    }
  } catch {
    // ignore
  }
}

async function handleReject(ticket: Ticket, prefill = '') {
  try {
    const result = await ElMessageBox.prompt('请输入驳回原因', '审批驳回', {
      confirmButtonText: '确定',
      cancelButtonText: '取消',
      inputPlaceholder: '例如：请补充说明',
      inputValue: prefill,
    });
    await rejectWorkflowTicketApi(ticket.id, result.value || '');
    ElMessage.success('已驳回');
    aiAssistantVisible.value = false;
    await loadWorkbench();
    if (activeTicket.value?.id === ticket.id) {
      await openTicket(ticket);
    }
  } catch {
    // ignore
  }
}

function onApplyApproveDraft(comment: string) {
  if (!activeTicket.value) return;
  void handleApprove(activeTicket.value, comment);
}

function onApplyRejectDraft(comment: string) {
  if (!activeTicket.value) return;
  void handleReject(activeTicket.value, comment);
}

function formatDate(value?: string) {
  if (!value) return '-';
  const date = new Date(value);
  if (Number.isNaN(date.getTime())) return value;
  return date.toLocaleString();
}

onMounted(() => {
  loadWorkbench();
});
</script>

<template>
  <div class="p-3">
    <AnalysisOverview :items="overviewItems" />

    <div class="mt-5 filter-toolbar">
      <ElSelect
        v-model="filterWorkflowId"
        clearable
        placeholder="流程筛选"
        style="width: 220px"
      >
        <ElOption v-for="item in workflowOptions" :key="item.value" :label="item.label" :value="item.value" />
      </ElSelect>
      <ElInput
        v-model="filterKeyword"
        clearable
        placeholder="关键字：标题/编号/发起人"
        style="width: 280px"
        @keyup.enter="handleQuery"
      />
      <ElButton type="primary" @click="handleQuery">查询</ElButton>
      <ElButton @click="handleReset">重置</ElButton>
    </div>

    <AnalysisChartsTabs :tabs="chartTabs" class="mt-5">
      <template #todo>
        <AnalyticsWorkbenchList
          :items="todoTickets"
          :loading="loading"
          :current-page="pager.todo.page"
          mode="todo"
          :page-size="pager.todo.pageSize"
          :total="pager.todo.total"
          @open="openTicket"
          @approve="handleApprove"
          @page-change="handlePageChange"
          @page-size-change="handlePageSizeChange"
          @reject="handleReject"
        />
      </template>

      <template #created>
        <AnalyticsWorkbenchList
          :items="createdTickets"
          :loading="loading"
          :current-page="pager.created.page"
          mode="created"
          :page-size="pager.created.pageSize"
          :total="pager.created.total"
          @open="openTicket"
          @approve="handleApprove"
          @page-change="handlePageChange"
          @page-size-change="handlePageSizeChange"
          @reject="handleReject"
        />
      </template>

      <template #done>
        <AnalyticsWorkbenchList
          :items="doneTickets"
          :loading="loading"
          :current-page="pager.done.page"
          mode="done"
          :page-size="pager.done.pageSize"
          :total="pager.done.total"
          @open="openTicket"
          @approve="handleApprove"
          @page-change="handlePageChange"
          @page-size-change="handlePageSizeChange"
          @reject="handleReject"
        />
      </template>
    </AnalysisChartsTabs>

    <div class="mt-5 w-full md:flex">
      <AnalysisChartCard class="mt-5 md:mr-4 md:mt-0 md:w-1/3" title="审批流程分布">
        <AnalyticsWorkflowDistribution :items="stats.by_workflow || []" />
      </AnalysisChartCard>

      <AnalysisChartCard class="mt-5 md:mr-4 md:mt-0 md:w-1/3" title="审批结果分布">
        <AnalyticsResultDistribution :result-map="stats.by_result || {}" />
      </AnalysisChartCard>

      <AnalysisChartCard class="mt-5 md:mt-0 md:w-1/3" title="审批提醒">
        <div class="reminder-list">
          <div v-for="item in reminderItems" :key="item.label" class="reminder-item">
            <div class="reminder-item__label">{{ item.label }}</div>
            <div class="reminder-item__value">
              <ElTag :type="item.type" size="small">{{ item.value }}</ElTag>
            </div>
          </div>
        </div>
      </AnalysisChartCard>
    </div>

    <ElDrawer v-model="drawerVisible" :title="activeTicket?.title || '审批详情'" size="42%">
      <div v-if="activeTicket" class="drawer-summary">
        <div class="drawer-summary__row">
          <span>流程</span>
          <strong>{{ activeTicket.workflow_name || '-' }}</strong>
        </div>
        <div class="drawer-summary__row">
          <span>当前节点</span>
          <strong>{{ activeTicket.state_name || '-' }}</strong>
        </div>
        <div class="drawer-summary__row">
          <span>业务编号</span>
          <strong>{{ activeTicket.business_number || '-' }}</strong>
        </div>
        <div class="drawer-summary__row">
          <span>发起人</span>
          <strong>{{ activeTicket.applicant_name || activeTicket.applicant || '-' }}</strong>
        </div>
        <div class="drawer-summary__row">
          <span>创建时间</span>
          <strong>{{ formatDate(activeTicket.created_at) }}</strong>
        </div>
      </div>

      <WorkflowApprovalFlow
        v-if="approvalInfo"
        :approval-info="approvalInfo"
        :can-submit="false"
        @approve="activeTicket && handleApprove(activeTicket)"
        @reject="activeTicket && handleReject(activeTicket)"
      />
      <div v-else-if="detailLoading" class="drawer-empty">审批详情加载中...</div>
      <ElEmpty v-else description="当前工单没有业务审批详情" />

      <template #footer>
        <div class="drawer-foot">
          <ElButton
            v-if="activeTicket"
            type="success"
            plain
            @click="aiAssistantVisible = true"
          >
            AI 助手
          </ElButton>
          <ElButton @click="drawerVisible = false">关闭</ElButton>
        </div>
      </template>
    </ElDrawer>

    <AiAssistantDrawer
      v-if="activeTicket"
      v-model="aiAssistantVisible"
      agent-key="approval"
      :business-type="activeTicket.business_type || ''"
      :business-id="activeTicket.business_id || ''"
      :business-number="activeTicket.business_number || ''"
      :ticket-id="activeTicket.id"
      :title="`审批助手 · ${activeTicket.business_number || activeTicket.title || ''}`"
      @apply-approve-draft="onApplyApproveDraft"
      @apply-reject-draft="onApplyRejectDraft"
    />
  </div>
</template>

<style scoped>
.filter-toolbar {
  display: flex;
  flex-wrap: wrap;
  align-items: center;
  gap: 12px;
}

.drawer-foot {
  display: flex;
  width: 100%;
  justify-content: space-between;
  align-items: center;
}

.reminder-list {
  display: flex;
  flex-direction: column;
  gap: 12px;
}

.reminder-item {
  display: flex;
  align-items: center;
  justify-content: space-between;
  gap: 12px;
  border-bottom: 1px dashed var(--el-border-color-light);
  padding-bottom: 12px;
}

.reminder-item:last-child {
  border-bottom: none;
  padding-bottom: 0;
}

.reminder-item__label {
  color: var(--el-text-color-secondary);
  font-size: 13px;
}

.drawer-summary {
  margin-bottom: 16px;
  display: grid;
  grid-template-columns: repeat(2, minmax(0, 1fr));
  gap: 12px;
}

.drawer-summary__row {
  border: 1px solid var(--el-border-color-light);
  border-radius: 12px;
  padding: 12px 14px;
  background: var(--el-fill-color-blank);
}

.drawer-summary__row span {
  display: block;
  margin-bottom: 6px;
  color: var(--el-text-color-secondary);
  font-size: 12px;
}

.drawer-summary__row strong {
  color: var(--el-text-color-primary);
  font-size: 14px;
}

.drawer-empty {
  color: var(--el-text-color-secondary);
  padding: 12px 0;
}

@media (max-width: 768px) {
  .drawer-summary {
    grid-template-columns: 1fr;
  }
}
</style>
