<script lang="ts" setup>
import type { HrCandidate, HrJobRequisition } from '#/api/core/hr-recruit';

import { onMounted, reactive, ref } from 'vue';

import { Page } from '@vben/common-ui';

import {
  ElButton,
  ElDialog,
  ElForm,
  ElFormItem,
  ElInput,
  ElInputNumber,
  ElMessage,
  ElMessageBox,
  ElOption,
  ElSelect,
  ElTabPane,
  ElTabs,
  ElTable,
  ElTableColumn,
  ElTag,
} from 'element-plus';

import {
  closeHrJobRequisitionApi,
  createHrCandidateApi,
  createHrJobRequisitionApi,
  getHrCandidateListApi,
  getHrJobRequisitionListApi,
  hireHrCandidateApi,
  updateHrCandidateStatusApi,
  voidHrJobRequisitionApi,
} from '#/api/core/hr-recruit';

defineOptions({ name: 'HrRecruit' });

const tab = ref('req');
const loading = ref(false);
const reqRows = ref<HrJobRequisition[]>([]);
const candRows = ref<HrCandidate[]>([]);
const reqDlg = ref(false);
const candDlg = ref(false);

const reqForm = reactive({
  title: '',
  headcount: 1,
  remark: '',
});

const candForm = reactive({
  name: '',
  mobile: '',
  requisition_id: '' as string,
  remark: '',
});

const reqStatusMap: Record<string, { label: string; type: 'info' | 'success' | 'danger' }> = {
  open: { label: '招聘中', type: 'success' },
  closed: { label: '已关闭', type: 'info' },
  void: { label: '已作废', type: 'danger' },
};

const candStatusMap: Record<string, string> = {
  applied: '已投递',
  interview: '面试中',
  offer: '已发 Offer',
  hired: '已入职',
  rejected: '已淘汰',
  withdrawn: '已放弃',
};

async function loadReq() {
  loading.value = true;
  try {
    const res = await getHrJobRequisitionListApi({ page: 1, pageSize: 50 });
    reqRows.value = res.items || [];
  } catch {
    ElMessage.error('加载需求失败');
  } finally {
    loading.value = false;
  }
}

async function loadCand() {
  loading.value = true;
  try {
    const res = await getHrCandidateListApi({ page: 1, pageSize: 50 });
    candRows.value = res.items || [];
  } catch {
    ElMessage.error('加载候选人失败');
  } finally {
    loading.value = false;
  }
}

async function load() {
  if (tab.value === 'req') await loadReq();
  else await loadCand();
}

function openReq() {
  reqForm.title = '';
  reqForm.headcount = 1;
  reqForm.remark = '';
  reqDlg.value = true;
}

async function submitReq() {
  if (!reqForm.title.trim()) {
    ElMessage.warning('请填写职位名称');
    return;
  }
  await createHrJobRequisitionApi({
    title: reqForm.title,
    headcount: reqForm.headcount,
    remark: reqForm.remark || undefined,
  });
  ElMessage.success('需求已创建');
  reqDlg.value = false;
  await loadReq();
}

function openCand() {
  candForm.name = '';
  candForm.mobile = '';
  candForm.requisition_id = '';
  candForm.remark = '';
  candDlg.value = true;
}

async function submitCand() {
  if (!candForm.name.trim()) {
    ElMessage.warning('请填写姓名');
    return;
  }
  await createHrCandidateApi({
    name: candForm.name,
    mobile: candForm.mobile || undefined,
    requisition_id: candForm.requisition_id || undefined,
    remark: candForm.remark || undefined,
  });
  ElMessage.success('候选人已登记');
  candDlg.value = false;
  tab.value = 'cand';
  await loadCand();
}

async function closeReq(row: HrJobRequisition) {
  if (!row.id) return;
  await ElMessageBox.confirm(`关闭需求 ${row.number}？`, '关闭');
  await closeHrJobRequisitionApi(row.id);
  ElMessage.success('已关闭');
  await loadReq();
}

async function voidReq(row: HrJobRequisition) {
  if (!row.id) return;
  await ElMessageBox.confirm(`作废需求 ${row.number}？`, '作废');
  await voidHrJobRequisitionApi(row.id);
  ElMessage.success('已作废');
  await loadReq();
}

async function setCandStatus(row: HrCandidate, status: string) {
  if (!row.id) return;
  await updateHrCandidateStatusApi(row.id, status);
  ElMessage.success('状态已更新');
  await loadCand();
}

async function hireCand(row: HrCandidate) {
  if (!row.id) return;
  await ElMessageBox.confirm(`确认入职 ${row.name}？将创建员工档案`, '入职');
  const res = await hireHrCandidateApi(row.id);
  ElMessage.success(`已入职，工号 ${res.employee_code || ''}`);
  await loadCand();
  await loadReq();
}

onMounted(load);
</script>

<template>
  <Page title="招聘管理" description="需求 → 候选人 → 入职挂员工（薄做，非 ATS）">
    <ElTabs v-model="tab" @tab-change="load">
      <ElTabPane label="招聘需求" name="req">
        <div class="mb-3">
          <ElButton type="primary" @click="openReq">新建需求</ElButton>
          <ElButton class="ml-2" @click="loadReq">刷新</ElButton>
        </div>
        <ElTable v-loading="loading" :data="reqRows" border>
          <ElTableColumn prop="number" label="单号" width="120" />
          <ElTableColumn prop="title" label="职位" min-width="140" />
          <ElTableColumn prop="headcount" label="计划" width="70" />
          <ElTableColumn prop="hired_count" label="已入职" width="80" />
          <ElTableColumn prop="active_count" label="在途" width="70" />
          <ElTableColumn label="状态" width="100">
            <template #default="{ row }">
              <ElTag :type="reqStatusMap[row.status]?.type || 'info'">
                {{ reqStatusMap[row.status]?.label || row.status }}
              </ElTag>
            </template>
          </ElTableColumn>
          <ElTableColumn label="操作" width="180" fixed="right">
            <template #default="{ row }">
              <ElButton
                v-if="row.status === 'open'"
                link
                type="primary"
                @click="closeReq(row)"
              >
                关闭
              </ElButton>
              <ElButton
                v-if="row.status !== 'void'"
                link
                type="danger"
                @click="voidReq(row)"
              >
                作废
              </ElButton>
            </template>
          </ElTableColumn>
        </ElTable>
      </ElTabPane>

      <ElTabPane label="候选人" name="cand">
        <div class="mb-3">
          <ElButton type="primary" @click="openCand">登记候选人</ElButton>
          <ElButton class="ml-2" @click="loadCand">刷新</ElButton>
        </div>
        <ElTable v-loading="loading" :data="candRows" border>
          <ElTableColumn prop="number" label="编号" width="120" />
          <ElTableColumn prop="name" label="姓名" width="100" />
          <ElTableColumn prop="mobile" label="手机" width="120" />
          <ElTableColumn prop="requisition_title" label="需求" min-width="120" />
          <ElTableColumn label="状态" width="110">
            <template #default="{ row }">
              {{ candStatusMap[row.status] || row.status }}
            </template>
          </ElTableColumn>
          <ElTableColumn prop="employee_code" label="工号" width="100" />
          <ElTableColumn label="操作" width="260" fixed="right">
            <template #default="{ row }">
              <template v-if="row.status !== 'hired' && row.status !== 'rejected' && row.status !== 'withdrawn'">
                <ElButton link type="primary" @click="setCandStatus(row, 'interview')">
                  面试
                </ElButton>
                <ElButton link type="primary" @click="setCandStatus(row, 'offer')">
                  Offer
                </ElButton>
                <ElButton link type="success" @click="hireCand(row)">入职</ElButton>
                <ElButton link type="danger" @click="setCandStatus(row, 'rejected')">
                  淘汰
                </ElButton>
              </template>
            </template>
          </ElTableColumn>
        </ElTable>
      </ElTabPane>
    </ElTabs>

    <ElDialog v-model="reqDlg" title="新建招聘需求" width="480px">
      <ElForm label-width="90px">
        <ElFormItem label="职位">
          <ElInput v-model="reqForm.title" />
        </ElFormItem>
        <ElFormItem label="计划人数">
          <ElInputNumber v-model="reqForm.headcount" :min="1" />
        </ElFormItem>
        <ElFormItem label="备注">
          <ElInput v-model="reqForm.remark" />
        </ElFormItem>
      </ElForm>
      <template #footer>
        <ElButton @click="reqDlg = false">取消</ElButton>
        <ElButton type="primary" @click="submitReq">保存</ElButton>
      </template>
    </ElDialog>

    <ElDialog v-model="candDlg" title="登记候选人" width="480px">
      <ElForm label-width="90px">
        <ElFormItem label="姓名">
          <ElInput v-model="candForm.name" />
        </ElFormItem>
        <ElFormItem label="手机">
          <ElInput v-model="candForm.mobile" />
        </ElFormItem>
        <ElFormItem label="需求">
          <ElSelect
            v-model="candForm.requisition_id"
            clearable
            filterable
            placeholder="可选"
            style="width: 100%"
          >
            <ElOption
              v-for="r in reqRows.filter((x) => x.status === 'open')"
              :key="r.id"
              :label="`${r.number} ${r.title}`"
              :value="r.id!"
            />
          </ElSelect>
        </ElFormItem>
        <ElFormItem label="备注">
          <ElInput v-model="candForm.remark" />
        </ElFormItem>
      </ElForm>
      <template #footer>
        <ElButton @click="candDlg = false">取消</ElButton>
        <ElButton type="primary" @click="submitCand">保存</ElButton>
      </template>
    </ElDialog>
  </Page>
</template>
