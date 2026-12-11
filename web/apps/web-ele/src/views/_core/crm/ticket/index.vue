<script lang="ts" setup>
import type { CrmTicket, CrmTicketCreateInput, CrmTicketReturnCandidate } from '#/api/core/crm';

import { onMounted, reactive, ref } from 'vue';

import { Page } from '@vben/common-ui';
import { Plus, Search } from '@vben/icons';

import {
  ElButton,
  ElCard,
  ElDialog,
  ElForm,
  ElFormItem,
  ElInput,
  ElMessage,
  ElMessageBox,
  ElOption,
  ElRadio,
  ElRadioGroup,
  ElSelect,
  ElTable,
  ElTableColumn,
  ElTag,
} from 'element-plus';

import {
  assignCrmTicketApi,
  createCrmTicketApi,
  dispatchCrmTicketApi,
  evaluateCrmTicketWarrantyApi,
  getCrmTicketListApi,
  getCrmTicketReturnCandidatesApi,
  linkCrmTicketReturnApi,
  registerCrmTicketPartsApi,
  resumeCrmTicketPartsApi,
  syncCrmTicketReturnApi,
  transitionCrmTicketApi,
} from '#/api/core/crm';

import CrmClientSelect from '../components/crm-client-select.vue';

defineOptions({ name: 'CrmTicket' });

const TYPE_LABELS: Record<string, string> = {
  consult: '咨询解答',
  complaint: '投诉建议',
  return: '退货退款',
  exchange: '换货',
  repair: '质保维修',
  install: '安装调试',
  maintenance: '保养巡检',
  pickup: '上门取送',
};

const PRIORITY_LABELS: Record<string, string> = {
  urgent: '紧急',
  high: '高',
  medium: '中',
  low: '低',
};

const STATUS_LABELS: Record<string, string> = {
  new: '新建',
  assigned: '已分派',
  processing: '处理中',
  pending_visit: '待上门',
  visiting: '上门中',
  pending_parts: '待备件',
  pending_return: '待退换审核',
  pending_confirm: '待客户确认',
  closed: '已结案',
  escalated: '已升级',
};

const VISIT_TYPES = new Set(['repair', 'install', 'maintenance', 'pickup']);

const list = ref<CrmTicket[]>([]);
const loading = ref(false);
const total = ref(0);
const currentPage = ref(1);
const pageSize = ref(20);
const keyword = ref('');
const statusFilter = ref<string>();
const typeFilter = ref<string>();

const createVisible = ref(false);
const saving = ref(false);
const form = reactive<CrmTicketCreateInput>({
  client_id: '',
  subject: '',
  ticket_type: 'consult',
  priority: 'medium',
  channel: 'manual',
  contact_name: '',
  contact_phone: '',
  description: '',
  remark: '',
});

const linkVisible = ref(false);
const linkSaving = ref(false);
const linkRow = ref<CrmTicket | null>(null);
const candidates = ref<CrmTicketReturnCandidate[]>([]);
const candidatesLoading = ref(false);
const linkForm = reactive({
  mode: 'manual' as 'manual' | 'pick',
  erp_no: '',
  pos_no: '',
  pick_id: '',
  pick_source: '' as '' | 'erp_return' | 'pos_refund',
});

const dispatchVisible = ref(false);
const dispatchSaving = ref(false);
const dispatchRow = ref<CrmTicket | null>(null);
const dispatchForm = reactive({
  assignee_id: '',
  appointment_at: '',
  address: '',
});

async function fetchList() {
  try {
    loading.value = true;
    const res = await getCrmTicketListApi({
      page: currentPage.value,
      pageSize: pageSize.value,
      keyword: keyword.value.trim() || undefined,
      status: statusFilter.value,
      ticket_type: typeFilter.value,
    });
    list.value = res.items || [];
    total.value = res.total || 0;
  } catch {
    ElMessage.error('加载工单失败');
  } finally {
    loading.value = false;
  }
}

function openCreate() {
  Object.assign(form, {
    client_id: '',
    subject: '',
    ticket_type: 'consult',
    priority: 'medium',
    channel: 'manual',
    contact_name: '',
    contact_phone: '',
    description: '',
    remark: '',
  });
  createVisible.value = true;
}

async function handleCreate() {
  if (!form.client_id || !form.subject.trim()) {
    ElMessage.warning('请选择客户并填写主题');
    return;
  }
  try {
    saving.value = true;
    await createCrmTicketApi({ ...form });
    ElMessage.success('工单已创建');
    createVisible.value = false;
    await fetchList();
  } catch (e: any) {
    ElMessage.error(e?.message || '创建失败');
  } finally {
    saving.value = false;
  }
}

async function handleTransition(row: CrmTicket, status: string) {
  try {
    let note: string | undefined;
    if (status === 'closed') {
      const { value } = await ElMessageBox.prompt('请输入结案说明', '结案', {
        confirmButtonText: '确定',
        cancelButtonText: '取消',
        inputPlaceholder: '处理结果',
      });
      note = value;
    }
    await transitionCrmTicketApi(row.id, status, note);
    ElMessage.success('状态已更新');
    await fetchList();
  } catch (e: any) {
    if (e !== 'cancel' && e?.toString?.() !== 'cancel') {
      ElMessage.error(e?.message || '流转失败');
    }
  }
}

async function handleAssign(row: CrmTicket) {
  try {
    const { value } = await ElMessageBox.prompt('请输入处理人用户 ID', '分派工单', {
      confirmButtonText: '确定',
      cancelButtonText: '取消',
      inputValue: row.assignee_id || '',
    });
    if (!value?.trim()) return;
    await assignCrmTicketApi(row.id, value.trim());
    ElMessage.success('已分派');
    await fetchList();
  } catch (e: any) {
    if (e !== 'cancel' && e?.toString?.() !== 'cancel') {
      ElMessage.error(e?.message || '分派失败');
    }
  }
}

function openDispatch(row: CrmTicket) {
  dispatchRow.value = row;
  dispatchForm.assignee_id = row.assignee_id || '';
  dispatchForm.appointment_at = row.appointment_at
    ? String(row.appointment_at).slice(0, 19)
    : '';
  dispatchForm.address = row.address || '';
  dispatchVisible.value = true;
}

async function handleDispatch() {
  if (!dispatchRow.value) return;
  if (!dispatchForm.assignee_id.trim()) {
    ElMessage.warning('请填写工程师用户 ID');
    return;
  }
  try {
    dispatchSaving.value = true;
    await dispatchCrmTicketApi(dispatchRow.value.id, {
      assignee_id: dispatchForm.assignee_id.trim(),
      appointment_at: dispatchForm.appointment_at || undefined,
      address: dispatchForm.address || undefined,
    });
    ElMessage.success('已派工上门');
    dispatchVisible.value = false;
    await fetchList();
  } catch (e: any) {
    ElMessage.error(e?.message || '派工失败');
  } finally {
    dispatchSaving.value = false;
  }
}

async function handleEvaluateWarranty(row: CrmTicket) {
  try {
    const res = await evaluateCrmTicketWarrantyApi(row.id);
    ElMessage.success(
      `${res.message || res.warranty_status}` +
        (res.warranty_end_date ? `（至 ${res.warranty_end_date}）` : ''),
    );
    await fetchList();
  } catch (e: any) {
    ElMessage.error(e?.message || '质保判断失败');
  }
}

async function handleRegisterParts(row: CrmTicket) {
  try {
    const { value } = await ElMessageBox.prompt(
      '格式：名称,数量（可继续关联其他出库单号，暂不改库存）',
      '登记备件',
      {
        confirmButtonText: '登记',
        cancelButtonText: '取消',
        inputPlaceholder: '例如：主板,1',
      },
    );
    const parts = String(value || '')
      .split(/[;；\n]/)
      .map((s) => s.trim())
      .filter(Boolean)
      .map((line) => {
        const [name, qty] = line.split(/[,，]/);
        return { name: (name || '').trim(), qty: Number(qty) || 1 };
      })
      .filter((i) => i.name);
    if (!parts.length) {
      ElMessage.warning('未解析到备件');
      return;
    }
    let outNo: string | undefined;
    try {
      const prompt = await ElMessageBox.prompt('可选：关联其他出库单号', '关联出库', {
        confirmButtonText: '确定',
        cancelButtonText: '跳过',
        inputPlaceholder: 'OtherOut.number',
      });
      outNo = prompt.value?.trim() || undefined;
    } catch {
      /* skip */
    }
    await registerCrmTicketPartsApi(row.id, {
      items: parts,
      related_other_out_no: outNo,
    });
    ElMessage.success('备件已登记');
    await fetchList();
  } catch (e: any) {
    if (e !== 'cancel' && e?.toString?.() !== 'cancel') {
      ElMessage.error(e?.message || '登记失败');
    }
  }
}

async function handleResumeParts(row: CrmTicket) {
  try {
    await resumeCrmTicketPartsApi(row.id, 'processing');
    ElMessage.success('已恢复处理');
    await fetchList();
  } catch (e: any) {
    ElMessage.error(e?.message || '恢复失败');
  }
}

async function openLinkReturn(row: CrmTicket) {
  linkRow.value = row;
  linkForm.mode = 'manual';
  linkForm.erp_no = row.related_erp_return_no || '';
  linkForm.pos_no = row.related_pos_refund_no || '';
  linkForm.pick_id = '';
  linkForm.pick_source = '';
  linkVisible.value = true;
  candidatesLoading.value = true;
  try {
    candidates.value = (await getCrmTicketReturnCandidatesApi(row.id)) || [];
  } catch {
    candidates.value = [];
  } finally {
    candidatesLoading.value = false;
  }
}

function selectCandidate(row: CrmTicketReturnCandidate) {
  linkForm.mode = 'pick';
  linkForm.pick_id = row.id;
  linkForm.pick_source = row.source as 'erp_return' | 'pos_refund';
  if (row.source === 'erp_return') {
    linkForm.erp_no = row.number;
    linkForm.pos_no = '';
  } else {
    linkForm.pos_no = row.number;
    linkForm.erp_no = '';
  }
}

async function handleLinkReturn() {
  if (!linkRow.value) return;
  const payload: {
    related_erp_return_no?: string;
    related_pos_refund_no?: string;
    related_erp_return_id?: string;
    related_pos_refund_id?: string;
  } = {};

  if (linkForm.mode === 'pick' && linkForm.pick_id) {
    if (linkForm.pick_source === 'erp_return') {
      payload.related_erp_return_id = linkForm.pick_id;
    } else if (linkForm.pick_source === 'pos_refund') {
      payload.related_pos_refund_id = linkForm.pick_id;
    }
  } else {
    if (linkForm.erp_no.trim()) payload.related_erp_return_no = linkForm.erp_no.trim();
    if (linkForm.pos_no.trim()) payload.related_pos_refund_no = linkForm.pos_no.trim();
  }

  if (
    !payload.related_erp_return_id
    && !payload.related_erp_return_no
    && !payload.related_pos_refund_id
    && !payload.related_pos_refund_no
  ) {
    ElMessage.warning('请填写或选择退货/退款单');
    return;
  }

  try {
    linkSaving.value = true;
    await linkCrmTicketReturnApi(linkRow.value.id, payload);
    ElMessage.success('已关联，工单进入待退换审核');
    linkVisible.value = false;
    await fetchList();
  } catch (e: any) {
    ElMessage.error(e?.message || '关联失败');
  } finally {
    linkSaving.value = false;
  }
}

async function handleSyncReturn(row: CrmTicket) {
  try {
    const res = await syncCrmTicketReturnApi(row.id);
    ElMessage.success(res?.message || (res?.changed ? '已回写' : '状态无变化'));
    await fetchList();
  } catch (e: any) {
    ElMessage.error(e?.message || '同步失败');
  }
}

function priorityTag(p: string) {
  if (p === 'urgent') return 'danger';
  if (p === 'high') return 'warning';
  if (p === 'low') return 'info';
  return '';
}

function linkedSummary(row: CrmTicket) {
  const bits: string[] = [];
  if (row.related_erp_return_no || row.related_erp_return_id) {
    bits.push(
      `ERP:${row.related_erp_return_no || row.related_erp_return_id}${
        row.related_erp_return_status ? `(${row.related_erp_return_status})` : ''
      }`,
    );
  }
  if (row.related_pos_refund_no || row.related_pos_refund_id) {
    bits.push(
      `POS:${row.related_pos_refund_no || row.related_pos_refund_id}${
        row.related_pos_refund_status ? `(${row.related_pos_refund_status})` : ''
      }`,
    );
  }
  return bits.join(' / ') || '-';
}

onMounted(fetchList);
</script>

<template>
  <Page title="售后工单" description="受理 / SLA / 退换货协同 / 派工上门（C-13～C-18）">
    <ElCard shadow="never">
      <div class="mb-4 flex flex-wrap items-center gap-2">
        <ElInput
          v-model="keyword"
          clearable
          placeholder="单号/主题/客户/电话"
          class="!w-56"
          @keyup.enter="fetchList"
        />
        <ElSelect v-model="statusFilter" clearable placeholder="状态" class="!w-36" @change="fetchList">
          <ElOption v-for="(label, key) in STATUS_LABELS" :key="key" :label="label" :value="key" />
        </ElSelect>
        <ElSelect v-model="typeFilter" clearable placeholder="类型" class="!w-36" @change="fetchList">
          <ElOption v-for="(label, key) in TYPE_LABELS" :key="key" :label="label" :value="key" />
        </ElSelect>
        <ElButton type="primary" :icon="Search" @click="fetchList">查询</ElButton>
        <ElButton type="success" :icon="Plus" @click="openCreate">建单</ElButton>
      </div>

      <ElTable v-loading="loading" :data="list" stripe border>
        <ElTableColumn prop="ticket_no" label="单号" width="120" />
        <ElTableColumn prop="subject" label="主题" min-width="160" show-overflow-tooltip />
        <ElTableColumn label="客户" min-width="120">
          <template #default="{ row }">
            {{ row.client_name || row.contact_name || '-' }}
          </template>
        </ElTableColumn>
        <ElTableColumn label="类型" width="100">
          <template #default="{ row }">
            {{ TYPE_LABELS[row.ticket_type] || row.ticket_type }}
          </template>
        </ElTableColumn>
        <ElTableColumn label="优先级" width="90">
          <template #default="{ row }">
            <ElTag :type="priorityTag(row.priority)" size="small">
              {{ PRIORITY_LABELS[row.priority] || row.priority }}
            </ElTag>
          </template>
        </ElTableColumn>
        <ElTableColumn label="状态" width="110">
          <template #default="{ row }">
            <ElTag :type="row.sla_breached ? 'danger' : 'info'" size="small">
              {{ STATUS_LABELS[row.status] || row.status }}
              <span v-if="row.sla_breached"> ·SLA</span>
            </ElTag>
          </template>
        </ElTableColumn>
        <ElTableColumn label="退换货单" min-width="160" show-overflow-tooltip>
          <template #default="{ row }">
            {{ linkedSummary(row) }}
          </template>
        </ElTableColumn>
        <ElTableColumn prop="assignee_name" label="处理人" width="100" />
        <ElTableColumn label="预约上门" width="150">
          <template #default="{ row }">
            {{ row.appointment_at?.slice(0, 16) || '-' }}
          </template>
        </ElTableColumn>
        <ElTableColumn label="解决SLA" width="160">
          <template #default="{ row }">
            {{ row.sla_resolve_at?.slice(0, 16) || '-' }}
          </template>
        </ElTableColumn>
        <ElTableColumn label="操作" width="420" fixed="right">
          <template #default="{ row }">
            <ElButton link type="primary" size="small" @click="handleAssign(row)">分派</ElButton>
            <ElButton
              v-if="row.status !== 'closed'"
              link
              type="primary"
              size="small"
              @click="openDispatch(row)"
            >
              派工
            </ElButton>
            <ElButton
              v-if="row.status !== 'closed'"
              link
              type="success"
              size="small"
              @click="handleEvaluateWarranty(row)"
            >
              质保
            </ElButton>
            <ElButton
              v-if="row.status !== 'closed'"
              link
              type="primary"
              size="small"
              @click="handleRegisterParts(row)"
            >
              备件
            </ElButton>
            <ElButton
              v-if="row.status === 'pending_parts'"
              link
              type="success"
              size="small"
              @click="handleResumeParts(row)"
            >
              备件到货
            </ElButton>
            <ElButton
              v-if="row.status !== 'processing' && row.status !== 'closed'"
              link
              type="success"
              size="small"
              @click="handleTransition(row, 'processing')"
            >
              处理
            </ElButton>
            <ElButton
              v-if="row.status !== 'closed'"
              link
              type="primary"
              size="small"
              @click="openLinkReturn(row)"
            >
              关联退换
            </ElButton>
            <ElButton
              v-if="row.status === 'pending_return' || row.related_erp_return_id || row.related_pos_refund_id"
              link
              type="warning"
              size="small"
              @click="handleSyncReturn(row)"
            >
              同步状态
            </ElButton>
            <ElButton
              v-if="row.status !== 'closed'"
              link
              type="warning"
              size="small"
              @click="handleTransition(row, 'closed')"
            >
              结案
            </ElButton>
            <ElButton
              v-if="row.status !== 'escalated' && row.status !== 'closed'"
              link
              type="danger"
              size="small"
              @click="handleTransition(row, 'escalated')"
            >
              升级
            </ElButton>
          </template>
        </ElTableColumn>
      </ElTable>

      <div class="mt-4 flex justify-end text-sm text-gray-500">
        共 {{ total }} 条 · 第 {{ currentPage }} 页
        <ElButton class="ml-2" size="small" :disabled="currentPage <= 1" @click="currentPage--; fetchList()">
          上一页
        </ElButton>
        <ElButton
          size="small"
          :disabled="currentPage * pageSize >= total"
          @click="currentPage++; fetchList()"
        >
          下一页
        </ElButton>
      </div>
    </ElCard>

    <ElDialog v-model="createVisible" title="新建售后工单" width="560px" destroy-on-close>
      <ElForm label-width="96px">
        <ElFormItem label="客户" required>
          <CrmClientSelect v-model="form.client_id" />
        </ElFormItem>
        <ElFormItem label="主题" required>
          <ElInput v-model="form.subject" />
        </ElFormItem>
        <ElFormItem label="类型">
          <ElSelect v-model="form.ticket_type" class="!w-full">
            <ElOption v-for="(label, key) in TYPE_LABELS" :key="key" :label="label" :value="key" />
          </ElSelect>
        </ElFormItem>
        <ElFormItem label="优先级">
          <ElSelect v-model="form.priority" class="!w-full">
            <ElOption v-for="(label, key) in PRIORITY_LABELS" :key="key" :label="label" :value="key" />
          </ElSelect>
        </ElFormItem>
        <ElFormItem label="联系人">
          <ElInput v-model="form.contact_name" />
        </ElFormItem>
        <ElFormItem label="电话">
          <ElInput v-model="form.contact_phone" />
        </ElFormItem>
        <ElFormItem label="描述">
          <ElInput v-model="form.description" type="textarea" :rows="3" />
        </ElFormItem>
      </ElForm>
      <template #footer>
        <ElButton @click="createVisible = false">取消</ElButton>
        <ElButton type="primary" :loading="saving" @click="handleCreate">创建</ElButton>
      </template>
    </ElDialog>

    <ElDialog v-model="linkVisible" title="关联退货/退款（C-14）" width="640px" destroy-on-close>
      <p class="mb-3 text-sm text-gray-500">
        CRM 不直接改库存或退款，仅关联 ERP 退货单 / POS 退款单并跟踪状态。
      </p>
      <ElForm label-width="110px">
        <ElFormItem label="方式">
          <ElRadioGroup v-model="linkForm.mode">
            <ElRadio value="manual">手工单号</ElRadio>
            <ElRadio value="pick">从候选选择</ElRadio>
          </ElRadioGroup>
        </ElFormItem>
        <template v-if="linkForm.mode === 'manual'">
          <ElFormItem label="ERP退货单号">
            <ElInput v-model="linkForm.erp_no" placeholder="SalesReturn.number" />
          </ElFormItem>
          <ElFormItem label="POS退款单号">
            <ElInput v-model="linkForm.pos_no" placeholder="PosRefund.refund_number" />
          </ElFormItem>
        </template>
      </ElForm>
      <ElTable
        v-loading="candidatesLoading"
        :data="candidates"
        size="small"
        border
        highlight-current-row
        max-height="260"
        @row-click="selectCandidate"
      >
        <ElTableColumn label="来源" width="100">
          <template #default="{ row }">
            {{ row.source === 'erp_return' ? 'ERP退货' : 'POS退款' }}
          </template>
        </ElTableColumn>
        <ElTableColumn prop="number" label="单号" min-width="140" />
        <ElTableColumn prop="status_label" label="状态" width="90" />
        <ElTableColumn prop="amount" label="金额" width="90" />
        <ElTableColumn label="选用" width="80">
          <template #default="{ row }">
            <ElButton link type="primary" size="small" @click.stop="selectCandidate(row)">
              {{ linkForm.pick_id === row.id ? '已选' : '选择' }}
            </ElButton>
          </template>
        </ElTableColumn>
      </ElTable>
      <template #footer>
        <ElButton @click="linkVisible = false">取消</ElButton>
        <ElButton type="primary" :loading="linkSaving" @click="handleLinkReturn">确认关联</ElButton>
      </template>
    </ElDialog>

    <ElDialog v-model="dispatchVisible" title="派工上门（C-18）" width="520px" destroy-on-close>
      <p class="mb-3 text-sm text-gray-500">
        指定工程师与预约时间后进入「待上门」；工程师在接单池 H5 接单/签到/写纪要。
        <span v-if="dispatchRow && VISIT_TYPES.has(dispatchRow.ticket_type)">
          当前为上门类工单，结案前需签到+纪要。
        </span>
      </p>
      <ElForm label-width="110px">
        <ElFormItem label="工程师用户ID" required>
          <ElInput v-model="dispatchForm.assignee_id" placeholder="User UUID" />
        </ElFormItem>
        <ElFormItem label="预约时间">
          <ElInput v-model="dispatchForm.appointment_at" placeholder="YYYY-MM-DDTHH:mm:ss" />
        </ElFormItem>
        <ElFormItem label="上门地址">
          <ElInput v-model="dispatchForm.address" type="textarea" :rows="2" />
        </ElFormItem>
      </ElForm>
      <template #footer>
        <ElButton @click="dispatchVisible = false">取消</ElButton>
        <ElButton type="primary" :loading="dispatchSaving" @click="handleDispatch">确认派工</ElButton>
      </template>
    </ElDialog>
  </Page>
</template>
