<script lang="ts" setup>
import type {
  BusinessProject,
  ProjectBudgetAdjustment,
  ProjectBudgetByElement,
  ProjectBudgetByWbs,
  ProjectBudgetChangeLog,
  ProjectBudgetCompare,
  ProjectBudgetLine,
  ProjectDashboard,
  ProjectCashChain,
  ProjectFiveCalc,
  ProjectLinkedSalesOrder,
  ProjectMember,
  ProjectMilestone,
  ProjectCostBreakdown,
  ProjectReceiptPlan,
  ProjectReconcile,
  ProjectRevenueConfirm,
  ProjectRisk,
  ProjectSalesContract,
  ProjectSchedule,
  ProjectTimesheet,
  ProjectWbs,
  ProjectWbsDependency,
} from '#/api/core/erp-project';

import { computed, onMounted, reactive, ref, watch } from 'vue';
import { useRoute, useRouter } from 'vue-router';

import { Page } from '@vben/common-ui';

import {
  ElButton,
  ElCard,
  ElDatePicker,
  ElDialog,
  ElForm,
  ElFormItem,
  ElInput,
  ElInputNumber,
  ElMessage,
  ElMessageBox,
  ElOption,
  ElSelect,
  ElStatistic,
  ElCheckbox,
  ElSwitch,
  ElTabPane,
  ElTable,
  ElTableColumn,
  ElTabs,
  ElTag,
} from 'element-plus';

import {
  approveProjectBudgetAdjustmentApi,
  archiveBusinessProjectApi,
  compareProjectBudgetVersionsApi,
  createProjectBudgetAdjustmentApi,
  createProjectBudgetApi,
  createProjectContractApi,
  createProjectMemberApi,
  createProjectMilestoneApi,
  createProjectReceiptPlanApi,
  createProjectRevenueConfirmApi,
  createProjectRiskApi,
  createProjectSnapshotApi,
  createProjectTimesheetApi,
  createProjectWbsApi,
  createProjectWbsDependencyApi,
  deleteProjectBudgetApi,
  deleteProjectContractApi,
  deleteProjectMemberApi,
  deleteProjectMilestoneApi,
  deleteProjectReceiptPlanApi,
  deleteProjectRiskApi,
  deleteProjectTimesheetApi,
  deleteProjectWbsApi,
  deleteProjectWbsDependencyApi,
  getBusinessProjectApi,
  getProjectBudgetAdjustmentsApi,
  getProjectBudgetLogsApi,
  getProjectBudgetsApi,
  getProjectBudgetsByElementApi,
  getProjectBudgetsByWbsApi,
  getProjectCloseCheckApi,
  submitProjectCloseRequestApi,
  getProjectContractsApi,
  getProjectDashboardApi,
  getProjectCashChainApi,
  getProjectFiveCalcApi,
  getProjectLinkedSalesOrdersApi,
  getProjectMembersApi,
  getProjectMilestonesApi,
  getProjectReceiptPlansApi,
  getProjectCostBreakdownApi,
  getProjectReconcileApi,
  exportProjectReconcileApi,
  getProjectRevenueConfirmsApi,
  getProjectRisksApi,
  getProjectScheduleApi,
  getProjectTimesheetsApi,
  getProjectWbsApi,
  getProjectWbsDependenciesApi,
  postProjectRevenueConfirmApi,
  rejectProjectBudgetAdjustmentApi,
  setProjectBudgetStageApi,
  submitProjectBudgetAdjustmentApi,
  unarchiveBusinessProjectApi,
  updateBusinessProjectApi,
  updateProjectMemberApi,
  updateProjectRiskApi,
  voidProjectRevenueConfirmApi,
} from '#/api/core/erp-project';

defineOptions({ name: 'ErpBusinessProjectDetail' });

const route = useRoute();
const router = useRouter();
const projectId = computed(() => String(route.query.id || ''));
const loading = ref(false);
const tab = ref('overview');
const project = ref<BusinessProject | null>(null);
const dashboard = ref<ProjectDashboard | null>(null);
const budgets = ref<ProjectBudgetLine[]>([]);
const budgetByWbs = ref<ProjectBudgetByWbs | null>(null);
const budgetByElement = ref<ProjectBudgetByElement | null>(null);
const budgetLogs = ref<ProjectBudgetChangeLog[]>([]);
const budgetAdjustments = ref<ProjectBudgetAdjustment[]>([]);
const budgetCompare = ref<ProjectBudgetCompare | null>(null);
const compareV1 = ref<number>(1);
const compareV2 = ref<number>(2);
const contracts = ref<ProjectSalesContract[]>([]);
const timesheets = ref<ProjectTimesheet[]>([]);
const milestones = ref<ProjectMilestone[]>([]);
const wbsFlat = ref<ProjectWbs[]>([]);
const wbsTree = ref<ProjectWbs[]>([]);
const wbsDeps = ref<ProjectWbsDependency[]>([]);
const members = ref<ProjectMember[]>([]);
const risks = ref<ProjectRisk[]>([]);
const userOptions = ref<Array<{ label: string; value: string }>>([]);
const receiptPlans = ref<ProjectReceiptPlan[]>([]);
const revenueConfirms = ref<ProjectRevenueConfirm[]>([]);
const linkedSalesOrders = ref<ProjectLinkedSalesOrder[]>([]);
const cashChain = ref<ProjectCashChain | null>(null);
const fiveCalc = ref<ProjectFiveCalc | null>(null);
const schedule = ref<ProjectSchedule | null>(null);
const reconcile = ref<ProjectReconcile | null>(null);
const costBreakdown = ref<ProjectCostBreakdown | null>(null);
const costSubTab = ref('material');
const filterYear = ref<number | undefined>(undefined);
const filterPhase = ref('');
const isArchived = computed(() => !!project.value?.is_archived);

const budgetDlg = ref(false);
const adjDlg = ref(false);
const contractDlg = ref(false);
const profileDlg = ref(false);
const tsDlg = ref(false);
const msDlg = ref(false);
const wbsDlg = ref(false);
const depDlg = ref(false);
const memberDlg = ref(false);
const riskDlg = ref(false);
const rpDlg = ref(false);
const rcDlg = ref(false);
const clientOptions = ref<Array<{ label: string; value: string }>>([]);
const deptOptions = ref<Array<{ label: string; value: string }>>([]);
const profileForm = reactive({
  name: '',
  project_type: 'other',
  client_id: '' as string,
  dept_id: '' as string,
  owner_id: '' as string,
  owner_name: '',
  start_date: '',
  end_date: '',
  remark: '',
});

const budgetForm = reactive({
  direction: 'expenditure' as 'income' | 'expenditure',
  expense_type: '',
  subject_code: '',
  budget_amount: 0,
  budget_year: undefined as number | undefined,
  phase: '',
  wbs_id: '' as string,
  remark: '',
});
const adjForm = reactive({
  title: '',
  reason: '',
  direction: 'expenditure' as 'income' | 'expenditure',
  expense_type: '',
  budget_amount: 0,
  budget_year: undefined as number | undefined,
  phase: '',
  wbs_id: '' as string,
  remark: '',
});
const contractForm = reactive({
  number: '',
  name: '',
  client_id: '' as string,
  sign_date: '',
  start_date: '',
  end_date: '',
  amount: 0,
  tax_amount: 0,
  payment_terms: '',
  delivery_terms: '',
  status: 'draft',
  sales_order_number: '',
  remark: '',
});
const tsForm = reactive({
  employee_id: '' as string,
  user_name: '',
  work_date: new Date().toISOString().slice(0, 10),
  hours: 8,
  hourly_rate: 0,
  rate_source: '' as string,
  remark: '',
});
const hrOptions = ref<
  { id: string; code: string; name: string; hourly_rate: number; user_id?: string | null }[]
>([]);
const msForm = reactive({
  name: '',
  wbs_id: '' as string,
  plan_date: '',
  progress_pct: 0,
  status: 'pending',
  remark: '',
});
const wbsForm = reactive({
  code: '',
  name: '',
  parent_id: '' as string,
  owner_name: '',
  plan_start: '',
  plan_end: '',
  progress_pct: 0,
  status: 'pending',
  remark: '',
});
const depForm = reactive({
  predecessor_id: '' as string,
  successor_id: '' as string,
  lag_days: 0,
  remark: '',
});
const memberForm = reactive({
  user_id: '',
  user_name: '',
  can_view: true,
  can_budget: false,
  can_cost: false,
  can_close: false,
  remark: '',
});
const riskForm = reactive({
  title: '',
  description: '',
  level: 'medium',
  probability: 50,
  impact: 50,
  owner_name: '',
  mitigation: '',
  status: 'open',
  wbs_id: '' as string,
  due_date: '',
  remark: '',
});
const rpForm = reactive({
  name: '',
  contract_id: '' as string,
  sales_order_number: '',
  plan_date: '',
  plan_amount: 0,
  received_amount: 0,
  status: 'pending',
  remark: '',
});
const rcForm = reactive({
  method: 'manual' as 'manual' | 'percent' | 'milestone',
  contract_id: '' as string,
  milestone_id: '' as string,
  confirm_date: new Date().toISOString().slice(0, 10),
  progress_pct: 0,
  amount: 0,
  contract_amount: 0,
  remark: '',
  auto_post: true,
});

function money(v?: number) {
  return Number(v || 0).toFixed(2);
}

async function loadAll() {
  if (!projectId.value) {
    ElMessage.warning('缺少项目ID');
    return;
  }
  loading.value = true;
  try {
    project.value = await getBusinessProjectApi(projectId.value);
    const periodParams = {
      year: filterYear.value || undefined,
      phase: filterPhase.value || undefined,
    };
    dashboard.value = await getProjectDashboardApi(projectId.value, periodParams);
    budgets.value = await getProjectBudgetsApi(projectId.value, periodParams);
    budgetByWbs.value = await getProjectBudgetsByWbsApi(projectId.value, periodParams).catch(
      () => null,
    );
    budgetByElement.value = await getProjectBudgetsByElementApi(
      projectId.value,
      periodParams,
    ).catch(() => null);
    budgetLogs.value = await getProjectBudgetLogsApi(projectId.value).catch(() => []);
    budgetAdjustments.value = await getProjectBudgetAdjustmentsApi(projectId.value).catch(
      () => [],
    );
    contracts.value = await getProjectContractsApi(projectId.value).catch(() => []);
    const curVer = Number(project.value?.budget_version || 1);
    compareV1.value = Math.max(1, curVer - 1);
    compareV2.value = curVer;
    timesheets.value = await getProjectTimesheetsApi(projectId.value);
    milestones.value = await getProjectMilestonesApi(projectId.value);
    wbsFlat.value = await getProjectWbsApi(projectId.value, false).catch(() => []);
    wbsTree.value = await getProjectWbsApi(projectId.value, true).catch(() => []);
    wbsDeps.value = await getProjectWbsDependenciesApi(projectId.value).catch(() => []);
    members.value = await getProjectMembersApi(projectId.value).catch(() => []);
    risks.value = await getProjectRisksApi(projectId.value).catch(() => []);
    receiptPlans.value = await getProjectReceiptPlansApi(projectId.value).catch(() => []);
    revenueConfirms.value = await getProjectRevenueConfirmsApi(projectId.value).catch(
      () => [],
    );
    linkedSalesOrders.value = await getProjectLinkedSalesOrdersApi(projectId.value).catch(
      () => [],
    );
    cashChain.value = await getProjectCashChainApi(projectId.value).catch(() => null);
    fiveCalc.value = await getProjectFiveCalcApi(projectId.value).catch(() => null);
    schedule.value = await getProjectScheduleApi(projectId.value).catch(() => null);
    reconcile.value = await getProjectReconcileApi(
      projectId.value,
      filterYear.value || undefined,
    ).catch(() => null);
    costBreakdown.value = await getProjectCostBreakdownApi(
      projectId.value,
      filterYear.value || undefined,
    ).catch(() => null);
  } catch {
    ElMessage.error('加载项目详情失败');
  } finally {
    loading.value = false;
  }
}

async function saveStatus(status: string, forceClose = false) {
  if (!project.value) return;
  if (isArchived.value) {
    ElMessage.warning('项目已归档，请先解档');
    return;
  }
  await updateBusinessProjectApi(project.value.id, {
    status,
    force_close: forceClose,
  });
  ElMessage.success('状态已更新');
  await loadAll();
}

async function doArchive() {
  if (!project.value) return;
  await ElMessageBox.confirm('归档后项目只读，确认归档？', '归档确认', { type: 'warning' });
  await archiveBusinessProjectApi(project.value.id);
  ElMessage.success('已归档');
  await loadAll();
}

async function doUnarchive() {
  if (!project.value) return;
  await unarchiveBusinessProjectApi(project.value.id);
  ElMessage.success('已解档');
  await loadAll();
}

async function requestClose() {
  if (!project.value) return;
  try {
    const check = await getProjectCloseCheckApi(project.value.id);
    let forceClose = false;
    if (check.blockers?.length) {
      await ElMessageBox.confirm(
        `存在阻断项：${check.blockers.join('；')}\n仍要强制提交结项申请？`,
        '结项阻断',
        { type: 'warning', confirmButtonText: '强制提交', cancelButtonText: '取消' },
      );
      forceClose = true;
    } else if (check.warnings?.length) {
      await ElMessageBox.confirm(
        `${check.warnings.join('；')}\n确认提交结项申请？`,
        '结项提示',
        { type: 'warning', confirmButtonText: '提交申请', cancelButtonText: '取消' },
      );
    } else {
      await ElMessageBox.confirm(
        '确认提交结项申请？若已绑定工作流将进入审批，否则立即关闭。',
        '结项确认',
        { type: 'warning' },
      );
    }
    await submitProjectCloseRequestApi(project.value.id, {
      force_close: forceClose,
      reason: '项目结项',
    });
    ElMessage.success('结项申请已提交');
    await loadAll();
  } catch (e: any) {
    if (e === 'cancel' || e?.action === 'cancel') return;
    console.error(e);
  }
}

async function submitBudget() {
  if (!budgetForm.expense_type) {
    ElMessage.warning('请填写费用/收入类型');
    return;
  }
  await createProjectBudgetApi(projectId.value, {
    ...budgetForm,
    budget_year: budgetForm.budget_year || undefined,
    phase: budgetForm.phase || undefined,
    wbs_id: budgetForm.wbs_id || undefined,
  });
  budgetDlg.value = false;
  budgetForm.direction = 'expenditure';
  budgetForm.expense_type = '';
  budgetForm.subject_code = '';
  budgetForm.budget_amount = 0;
  budgetForm.budget_year = undefined;
  budgetForm.phase = '';
  budgetForm.wbs_id = '';
  budgetForm.remark = '';
  ElMessage.success('预算已添加');
  await loadAll();
}

async function exportReconcile() {
  try {
    const blob: any = await exportProjectReconcileApi(
      projectId.value,
      filterYear.value || undefined,
    );
    const url = window.URL.createObjectURL(blob instanceof Blob ? blob : new Blob([blob]));
    const a = document.createElement('a');
    a.href = url;
    a.download = `pm-reconcile-${project.value?.code || projectId.value}.xlsx`;
    a.click();
    window.URL.revokeObjectURL(url);
  } catch (e) {
    console.error(e);
    ElMessage.error('导出失败');
  }
}

async function submitAdjustment() {
  if (!adjForm.title || !adjForm.expense_type) {
    ElMessage.warning('请填写标题与费用类型');
    return;
  }
  const row = await createProjectBudgetAdjustmentApi(projectId.value, {
    title: adjForm.title,
    reason: adjForm.reason || undefined,
    remark: adjForm.remark || undefined,
    lines_json: [
      {
        op: 'add',
        direction: adjForm.direction,
        expense_type: adjForm.expense_type,
        budget_amount: adjForm.budget_amount,
        budget_year: adjForm.budget_year || undefined,
        phase: adjForm.phase || undefined,
        wbs_id: adjForm.wbs_id || undefined,
      },
    ],
  });
  if (row?.id) {
    await submitProjectBudgetAdjustmentApi(row.id);
  }
  adjDlg.value = false;
  adjForm.title = '';
  adjForm.reason = '';
  adjForm.expense_type = '';
  adjForm.budget_amount = 0;
  adjForm.budget_year = undefined;
  adjForm.phase = '';
  adjForm.wbs_id = '';
  adjForm.remark = '';
  ElMessage.success('调整单已创建并提交');
  await loadAll();
}

async function approveAdj(id?: string) {
  if (!id) return;
  await approveProjectBudgetAdjustmentApi(id);
  ElMessage.success('已审批通过');
  await loadAll();
}

async function rejectAdj(id?: string) {
  if (!id) return;
  const { value } = await ElMessageBox.prompt('驳回原因', '驳回预算调整', {
    confirmButtonText: '驳回',
    cancelButtonText: '取消',
  }).catch(() => ({ value: null }));
  if (value === null) return;
  await rejectProjectBudgetAdjustmentApi(id, value || undefined);
  ElMessage.success('已驳回');
  await loadAll();
}

async function doCompareVersions() {
  budgetCompare.value = await compareProjectBudgetVersionsApi(
    projectId.value,
    compareV1.value,
    compareV2.value,
  );
}

async function submitContract() {
  if (!contractForm.number || !contractForm.name) {
    ElMessage.warning('请填写合同编号与名称');
    return;
  }
  await createProjectContractApi(projectId.value, {
    number: contractForm.number,
    name: contractForm.name,
    client_id: contractForm.client_id || undefined,
    sign_date: contractForm.sign_date || undefined,
    start_date: contractForm.start_date || undefined,
    end_date: contractForm.end_date || undefined,
    amount: contractForm.amount,
    tax_amount: contractForm.tax_amount,
    payment_terms: contractForm.payment_terms || undefined,
    delivery_terms: contractForm.delivery_terms || undefined,
    status: contractForm.status,
    sales_order_number: contractForm.sales_order_number || undefined,
    remark: contractForm.remark || undefined,
  });
  contractDlg.value = false;
  ElMessage.success('合同已创建');
  await loadAll();
}

async function removeContract(id?: string) {
  if (!id) return;
  await deleteProjectContractApi(id);
  ElMessage.success('已删除');
  await loadAll();
}

async function removeBudget(id?: string) {
  if (!id) return;
  await deleteProjectBudgetApi(id);
  ElMessage.success('已删除');
  await loadAll();
}

async function loadHrOptions() {
  try {
    const { getHrEmployeeOptionsApi } = await import('#/api/core/hr-employee');
    hrOptions.value = await getHrEmployeeOptionsApi();
  } catch {
    hrOptions.value = [];
  }
}

function onPickEmployee(id: string) {
  const emp = hrOptions.value.find((e) => e.id === id);
  if (!emp) return;
  tsForm.employee_id = emp.id;
  tsForm.user_name = emp.name;
  tsForm.hourly_rate = Number(emp.hourly_rate || 0);
  tsForm.rate_source = '';
}

async function openTimesheetDlg() {
  tsForm.employee_id = '';
  tsForm.user_name = '';
  tsForm.work_date = new Date().toISOString().slice(0, 10);
  tsForm.hours = 8;
  tsForm.hourly_rate = 0;
  tsForm.rate_source = '';
  tsForm.remark = '';
  await loadHrOptions();
  tsDlg.value = true;
}

async function submitTimesheet() {
  if ((!tsForm.user_name && !tsForm.employee_id) || !tsForm.work_date) {
    ElMessage.warning('请填写人员和日期');
    return;
  }
  await createProjectTimesheetApi(projectId.value, {
    employee_id: tsForm.employee_id || undefined,
    user_name: tsForm.user_name,
    work_date: tsForm.work_date,
    hours: tsForm.hours,
    hourly_rate: tsForm.hourly_rate,
    rate_source: tsForm.rate_source || undefined,
    remark: tsForm.remark,
  });
  tsDlg.value = false;
  ElMessage.success('报工已登记');
  await loadAll();
}

async function removeTimesheet(id?: string) {
  if (!id) return;
  await deleteProjectTimesheetApi(id);
  ElMessage.success('已删除');
  await loadAll();
}

async function submitMilestone() {
  if (!msForm.name) {
    ElMessage.warning('请填写里程碑名称');
    return;
  }
  await createProjectMilestoneApi(projectId.value, {
    ...msForm,
    wbs_id: msForm.wbs_id || undefined,
    plan_date: msForm.plan_date || undefined,
  });
  msDlg.value = false;
  msForm.name = '';
  msForm.wbs_id = '';
  msForm.plan_date = '';
  msForm.progress_pct = 0;
  msForm.status = 'pending';
  msForm.remark = '';
  ElMessage.success('里程碑已添加');
  await loadAll();
}

async function openWbsDlg(parentId?: string) {
  wbsForm.code = '';
  wbsForm.name = '';
  wbsForm.parent_id = parentId || '';
  wbsForm.owner_name = '';
  wbsForm.plan_start = '';
  wbsForm.plan_end = '';
  wbsForm.progress_pct = 0;
  wbsForm.status = 'pending';
  wbsForm.remark = '';
  wbsDlg.value = true;
}

async function submitWbs() {
  if (!wbsForm.code || !wbsForm.name) {
    ElMessage.warning('请填写 WBS 编码和名称');
    return;
  }
  await createProjectWbsApi(projectId.value, {
    code: wbsForm.code,
    name: wbsForm.name,
    parent_id: wbsForm.parent_id || undefined,
    owner_name: wbsForm.owner_name || undefined,
    plan_start: wbsForm.plan_start || undefined,
    plan_end: wbsForm.plan_end || undefined,
    progress_pct: wbsForm.progress_pct,
    status: wbsForm.status,
    remark: wbsForm.remark || undefined,
  });
  wbsDlg.value = false;
  ElMessage.success('WBS 已添加');
  await loadAll();
}

async function removeWbs(id?: string) {
  if (!id) return;
  try {
    await deleteProjectWbsApi(id);
    ElMessage.success('已删除');
    await loadAll();
  } catch (e: any) {
    ElMessage.error(e?.message || '删除失败（请先处理子节点或挂接的里程碑）');
  }
}

async function submitDep() {
  if (!depForm.predecessor_id || !depForm.successor_id) {
    ElMessage.warning('请选择前置与后续 WBS');
    return;
  }
  if (depForm.predecessor_id === depForm.successor_id) {
    ElMessage.warning('前置与后续不能相同');
    return;
  }
  await createProjectWbsDependencyApi(projectId.value, {
    predecessor_id: depForm.predecessor_id,
    successor_id: depForm.successor_id,
    lag_days: depForm.lag_days || 0,
    remark: depForm.remark || undefined,
  });
  depDlg.value = false;
  depForm.predecessor_id = '';
  depForm.successor_id = '';
  depForm.lag_days = 0;
  depForm.remark = '';
  ElMessage.success('依赖已添加');
  await loadAll();
}

async function removeDep(id?: string) {
  if (!id) return;
  await deleteProjectWbsDependencyApi(id);
  ElMessage.success('已删除依赖');
  await loadAll();
}

async function loadUserOptions() {
  try {
    const { getUserOptionsApi } = await import('#/api/core/user');
    const users: any = await getUserOptionsApi().catch(() => []);
    const list = Array.isArray(users) ? users : users?.items || [];
    userOptions.value = list.map((u: any) => ({
      label: `${u.name || u.username || ''} (${u.username || ''})`.trim(),
      value: String(u.id),
      name: u.name || u.username || '',
    }));
  } catch {
    userOptions.value = [];
  }
}

async function loadClientDeptOptions() {
  try {
    const { getAllClientApi } = await import('#/api/core/erp-base');
    const list: any = await getAllClientApi().catch(() => []);
    clientOptions.value = (list || []).map((c: any) => ({
      label: c.name,
      value: String(c.id),
    }));
  } catch {
    clientOptions.value = [];
  }
  try {
    const { getSimpleDeptListApi } = await import('#/api/core/dept');
    const list: any = await getSimpleDeptListApi().catch(() => []);
    deptOptions.value = (Array.isArray(list) ? list : []).map((d: any) => ({
      label: d.name,
      value: String(d.id),
    }));
  } catch {
    deptOptions.value = [];
  }
}

function openProfileEdit() {
  if (!project.value) return;
  profileForm.name = project.value.name || '';
  profileForm.project_type = project.value.project_type || 'other';
  profileForm.client_id = project.value.client_id || '';
  profileForm.dept_id = project.value.dept_id || '';
  profileForm.owner_id = project.value.owner_id || '';
  profileForm.owner_name = project.value.owner_name || '';
  profileForm.start_date = project.value.start_date || '';
  profileForm.end_date = project.value.end_date || '';
  profileForm.remark = project.value.remark || '';
  profileDlg.value = true;
}

function onProfileOwnerChange(id?: string) {
  profileForm.owner_id = id || '';
  const opt: any = userOptions.value.find((o) => o.value === id);
  profileForm.owner_name = opt?.name || '';
}

async function submitProfile() {
  if (!project.value) return;
  if (!profileForm.name) {
    ElMessage.warning('请填写项目名称');
    return;
  }
  await updateBusinessProjectApi(project.value.id, {
    name: profileForm.name,
    project_type: profileForm.project_type,
    client_id: profileForm.client_id || null,
    dept_id: profileForm.dept_id || null,
    owner_id: profileForm.owner_id || null,
    owner_name: profileForm.owner_name || null,
    start_date: profileForm.start_date || null,
    end_date: profileForm.end_date || null,
    remark: profileForm.remark || null,
  });
  profileDlg.value = false;
  ElMessage.success('项目档案已更新');
  await loadAll();
}

function onMemberUserChange(id?: string) {
  memberForm.user_id = id || '';
  const opt: any = userOptions.value.find((o) => o.value === id);
  memberForm.user_name = opt?.name || opt?.label || '';
}

async function submitMember() {
  if (!memberForm.user_id || !memberForm.user_name) {
    ElMessage.warning('请选择用户');
    return;
  }
  await createProjectMemberApi(projectId.value, { ...memberForm });
  memberDlg.value = false;
  memberForm.user_id = '';
  memberForm.user_name = '';
  memberForm.can_view = true;
  memberForm.can_budget = false;
  memberForm.can_cost = false;
  memberForm.can_close = false;
  memberForm.remark = '';
  ElMessage.success('成员已添加');
  await loadAll();
}

async function toggleMemberFlag(row: ProjectMember, key: keyof ProjectMember, val: boolean) {
  if (!row.id) return;
  try {
    await updateProjectMemberApi(row.id, {
      user_id: row.user_id,
      user_name: row.user_name,
      can_view: key === 'can_view' ? val : !!row.can_view,
      can_budget: key === 'can_budget' ? val : !!row.can_budget,
      can_cost: key === 'can_cost' ? val : !!row.can_cost,
      can_close: key === 'can_close' ? val : !!row.can_close,
      remark: row.remark,
    });
    ElMessage.success('权限已更新');
    await loadAll();
  } catch (e: any) {
    ElMessage.error(e?.message || '更新失败');
  }
}

async function removeMember(id?: string) {
  if (!id) return;
  await deleteProjectMemberApi(id);
  ElMessage.success('已移除');
  await loadAll();
}

async function submitRisk() {
  if (!riskForm.title) {
    ElMessage.warning('请填写风险标题');
    return;
  }
  await createProjectRiskApi(projectId.value, {
    ...riskForm,
    wbs_id: riskForm.wbs_id || undefined,
    due_date: riskForm.due_date || undefined,
  });
  riskDlg.value = false;
  riskForm.title = '';
  riskForm.description = '';
  riskForm.level = 'medium';
  riskForm.probability = 50;
  riskForm.impact = 50;
  riskForm.owner_name = '';
  riskForm.mitigation = '';
  riskForm.status = 'open';
  riskForm.wbs_id = '';
  riskForm.due_date = '';
  riskForm.remark = '';
  ElMessage.success('风险已登记');
  await loadAll();
}

async function closeRisk(row: ProjectRisk) {
  if (!row.id) return;
  await updateProjectRiskApi(row.id, {
    ...row,
    status: 'closed',
    title: row.title,
  } as ProjectRisk);
  ElMessage.success('已闭环');
  await loadAll();
}

async function removeRisk(id?: string) {
  if (!id) return;
  await deleteProjectRiskApi(id);
  ElMessage.success('已删除');
  await loadAll();
}

async function changeBudgetStage(stage: string) {
  await setProjectBudgetStageApi(projectId.value, stage);
  ElMessage.success('编制阶段已切换');
  await loadAll();
}

async function takeSnapshot(stage: string) {
  const label =
    stage === 'settlement'
      ? '决算'
      : stage === 'estimate'
        ? '估算'
        : stage === 'rough'
          ? '概算'
          : '预算';
  if (stage === 'settlement') {
    await ElMessageBox.confirm(
      '将固化当前预算行与核算实际为决算快照，确认继续？',
      '生成决算',
      { type: 'warning' },
    );
  }
  await createProjectSnapshotApi(projectId.value, { stage, remark: `${label}固化` });
  ElMessage.success(`${label}快照已生成`);
  await loadAll();
}

async function removeMilestone(id?: string) {
  if (!id) return;
  await deleteProjectMilestoneApi(id);
  ElMessage.success('已删除');
  await loadAll();
}

async function submitReceiptPlan() {
  if (!rpForm.name) {
    ElMessage.warning('请填写期次名称');
    return;
  }
  await createProjectReceiptPlanApi(projectId.value, {
    ...rpForm,
    contract_id: rpForm.contract_id || undefined,
    plan_date: rpForm.plan_date || undefined,
    sales_order_number: rpForm.sales_order_number || undefined,
  });
  rpDlg.value = false;
  rpForm.name = '';
  rpForm.contract_id = '';
  rpForm.sales_order_number = '';
  rpForm.plan_date = '';
  rpForm.plan_amount = 0;
  rpForm.received_amount = 0;
  rpForm.status = 'pending';
  rpForm.remark = '';
  ElMessage.success('收款计划已添加');
  await loadAll();
}

async function removeReceiptPlan(id?: string) {
  if (!id) return;
  await deleteProjectReceiptPlanApi(id);
  ElMessage.success('已删除');
  await loadAll();
}

async function submitRevenueConfirm() {
  if (!rcForm.contract_id) {
    ElMessage.warning('请选择关联销售合同');
    return;
  }
  if (!rcForm.confirm_date) {
    ElMessage.warning('请选择确认日期');
    return;
  }
  if (rcForm.method === 'milestone' && !rcForm.milestone_id) {
    ElMessage.warning('请选择里程碑');
    return;
  }
  const didPost = rcForm.auto_post;
  await createProjectRevenueConfirmApi(projectId.value, {
    method: rcForm.method,
    contract_id: rcForm.contract_id,
    milestone_id: rcForm.milestone_id || undefined,
    confirm_date: rcForm.confirm_date,
    progress_pct: rcForm.progress_pct,
    amount: rcForm.amount,
    contract_amount: rcForm.contract_amount,
    remark: rcForm.remark || undefined,
    auto_post: didPost,
  });
  rcDlg.value = false;
  rcForm.method = 'manual';
  rcForm.contract_id = '';
  rcForm.milestone_id = '';
  rcForm.progress_pct = 0;
  rcForm.amount = 0;
  rcForm.contract_amount = 0;
  rcForm.remark = '';
  rcForm.auto_post = true;
  ElMessage.success(didPost ? '收入确认已入账' : '收入确认已保存');
  await loadAll();
}

async function postRevenue(id?: string) {
  if (!id) return;
  await postProjectRevenueConfirmApi(id);
  ElMessage.success('已入账');
  await loadAll();
}

async function voidRevenue(id?: string) {
  if (!id) return;
  await ElMessageBox.confirm('确认作废该收入确认？将冲销关联凭证。', '作废确认', {
    type: 'warning',
  });
  await voidProjectRevenueConfirmApi(id);
  ElMessage.success('已作废');
  await loadAll();
}

watch(projectId, () => loadAll(), { immediate: false });

onMounted(() => {
  loadAll();
  loadUserOptions();
  loadClientDeptOptions();
});
</script>

<template>
  <Page auto-content-height>
    <div class="mb-3 flex items-center justify-between">
      <div>
        <ElButton link type="primary" @click="router.push('/project/list')">← 返回列表</ElButton>
        <span class="ml-2 text-lg font-medium">
          {{ project?.code }} {{ project?.name }}
        </span>
        <ElTag v-if="project" class="ml-2" size="small">
          {{ project.status_display || project.status }}
        </ElTag>
        <ElTag v-if="project?.is_archived" class="ml-1" size="small" type="warning">已归档</ElTag>
        <ElTag v-if="project?.project_type_display" class="ml-1" size="small" type="info">
          {{ project.project_type_display }}
        </ElTag>
      </div>
      <div class="flex gap-2">
        <template v-if="!isArchived">
          <ElButton size="small" @click="saveStatus('active')">设为执行</ElButton>
          <ElButton size="small" @click="saveStatus('completed')">设为完工</ElButton>
          <ElButton size="small" type="danger" plain @click="requestClose">结项关闭</ElButton>
          <ElButton
            v-if="project?.status === 'closed'"
            size="small"
            type="warning"
            plain
            @click="doArchive"
          >
            归档
          </ElButton>
        </template>
        <ElButton v-else size="small" type="primary" plain @click="doUnarchive">解档</ElButton>
        <ElButton size="small" @click="loadAll">刷新</ElButton>
      </div>
    </div>
    <div v-if="isArchived" class="mb-3 rounded border border-amber-200 bg-amber-50 px-3 py-2 text-sm text-amber-800">
      项目已归档（{{ project?.archived_at || '-' }}），仅可查看；解档后方可继续编辑。
    </div>

    <div class="mb-3 flex flex-wrap items-center gap-2">
      <span class="text-sm text-gray-500">期间过滤</span>
      <ElInputNumber
        v-model="filterYear"
        :min="2000"
        :max="2100"
        controls-position="right"
        placeholder="年度"
        style="width: 120px"
      />
      <ElInput v-model="filterPhase" clearable placeholder="阶段如 Q1/一期" style="width: 140px" />
      <ElButton size="small" type="primary" @click="loadAll">应用</ElButton>
      <ElButton
        size="small"
        @click="
          filterYear = undefined;
          filterPhase = '';
          loadAll();
        "
      >
        清除
      </ElButton>
    </div>

    <div class="mb-4 grid grid-cols-2 gap-3 md:grid-cols-4 lg:grid-cols-5">
      <ElCard shadow="never">
        <ElStatistic title="收入预算" :value="Number(dashboard?.budget_income || 0)" :precision="2" />
      </ElCard>
      <ElCard shadow="never">
        <ElStatistic
          title="支出预算"
          :value="Number(dashboard?.budget_expenditure || 0)"
          :precision="2"
        />
      </ElCard>
      <ElCard shadow="never">
        <ElStatistic title="实际收入" :value="Number(dashboard?.actual_revenue || 0)" :precision="2" />
      </ElCard>
      <ElCard shadow="never">
        <ElStatistic title="实际成本" :value="Number(dashboard?.actual_cost || 0)" :precision="2" />
      </ElCard>
      <ElCard shadow="never">
        <ElStatistic title="实际费用" :value="Number(dashboard?.actual_expense || 0)" :precision="2" />
      </ElCard>
      <ElCard shadow="never">
        <ElStatistic
          title="分摊费用"
          :value="Number(dashboard?.allocated_expense || 0)"
          :precision="2"
        />
      </ElCard>
      <ElCard shadow="never">
        <ElStatistic title="报工人工" :value="Number(dashboard?.labor_cost || 0)" :precision="2" />
        <div v-if="dashboard?.labor_posted_to_gl" class="mt-1 text-xs text-gray-400">
          已入账（不重复计入毛利）
        </div>
      </ElCard>
      <ElCard shadow="never">
        <ElStatistic title="简易毛利" :value="Number(dashboard?.gross_margin || 0)" :precision="2" />
      </ElCard>
      <ElCard shadow="never">
        <ElStatistic title="EAC预计总成本" :value="Number(dashboard?.eac || 0)" :precision="2" />
      </ElCard>
      <ElCard shadow="never">
        <ElStatistic title="ETC尚需成本" :value="Number(dashboard?.etc || 0)" :precision="2" />
      </ElCard>
    </div>
    <div class="mb-3 text-xs text-gray-400">
      简易毛利 = 收入 − 成本 − 费用 − 报工人工；EAC 算法
      {{
        dashboard?.eac_formula === 'budget_remain'
          ? '已发生+剩余预算'
          : dashboard?.eac_formula === 'max_ac_budget'
            ? 'max(已发生,支出预算)'
            : '已发生/进度%（无进度则 max）'
      }}（系统配置 erp_project.eac_formula）；分摊费用来自已过账费用分摊单。预算版本 v{{
        dashboard?.budget_version || project?.budget_version || 1
      }}。
    </div>

    <ElCard v-loading="loading" shadow="never">
      <ElTabs v-model="tab">
        <ElTabPane label="概览" name="overview">
          <div class="mb-3">
            <ElButton
              type="primary"
              size="small"
              :disabled="isArchived"
              @click="openProfileEdit"
            >
              编辑档案
            </ElButton>
            <span class="ml-2 text-xs text-gray-400">
              客户/部门/负责人可在此维护；新建项目时也可填写
            </span>
          </div>
          <div class="grid gap-2 text-sm text-gray-600">
            <div>类型：{{ project?.project_type_display || '-' }}</div>
            <div>客户：{{ project?.client_name || '-' }}</div>
            <div>部门：{{ project?.dept_name || '-' }}</div>
            <div>负责人：{{ project?.owner_name || '-' }}</div>
            <div>
              核算项目：{{ project?.accounting_project_code || '-' }}
              {{ project?.accounting_project_name ? `/ ${project.accounting_project_name}` : '' }}
            </div>
            <div>
              期间：{{ project?.start_date || '-' }} ~ {{ project?.end_date || '-' }}
            </div>
            <div>
              报工工时：{{ money(dashboard?.timesheet_hours) }} · 进度：{{
                money(dashboard?.progress_pct)
              }}%
            </div>
            <div>
              里程碑：{{ dashboard?.milestone_done || 0 }} / {{ dashboard?.milestone_count || 0 }} 已完成
            </div>
            <div>备注：{{ project?.remark || '-' }}</div>
          </div>
        </ElTabPane>

        <ElTabPane label="预算" name="budget">
          <div class="mb-2 flex flex-wrap items-center gap-3">
            <ElButton
              type="primary"
              size="small"
              :disabled="isArchived"
              @click="budgetDlg = true"
            >
              添加预算
            </ElButton>
            <ElButton size="small" :disabled="isArchived" @click="adjDlg = true">
              发起调整单
            </ElButton>
            <span class="text-xs text-gray-400">
              当前版本 v{{ dashboard?.budget_version || project?.budget_version || 1 }}
              · 调整单提交优先走工作流（业务类型
              project_budget_adjustment）；未绑定则自动通过
            </span>
          </div>
          <ElTable :data="budgets" border>
            <ElTableColumn label="方向" width="110">
              <template #default="{ row }">
                {{ row.direction_display || (row.direction === 'income' ? '收入预算' : '支出预算') }}
              </template>
            </ElTableColumn>
            <ElTableColumn prop="expense_type" label="类型" min-width="140" />
            <ElTableColumn label="年度" width="80" align="center">
              <template #default="{ row }">{{ row.budget_year || '全期' }}</template>
            </ElTableColumn>
            <ElTableColumn prop="phase" label="阶段" width="100">
              <template #default="{ row }">{{ row.phase || '-' }}</template>
            </ElTableColumn>
            <ElTableColumn label="WBS" min-width="140">
              <template #default="{ row }">
                <span v-if="row.wbs_code || row.wbs_name">
                  {{ row.wbs_code }} {{ row.wbs_name }}
                </span>
                <span v-else class="text-gray-400">未分配</span>
              </template>
            </ElTableColumn>
            <ElTableColumn prop="subject_code" label="科目编码" width="120" />
            <ElTableColumn label="预算金额" width="120" align="right">
              <template #default="{ row }">{{ money(row.budget_amount) }}</template>
            </ElTableColumn>
            <ElTableColumn prop="remark" label="备注" min-width="140" />
            <ElTableColumn label="操作" width="80">
              <template #default="{ row }">
                <ElButton
                  link
                  type="danger"
                  :disabled="isArchived"
                  @click="removeBudget(row.id)"
                >
                  删除
                </ElButton>
              </template>
            </ElTableColumn>
          </ElTable>
          <div class="mb-2 mt-4 text-sm font-medium">按 WBS 透视</div>
          <div class="mb-2 text-xs text-gray-400">
            收入合计 {{ money(budgetByWbs?.total_income) }} · 支出合计
            {{ money(budgetByWbs?.total_expenditure) }}
          </div>
          <ElTable :data="budgetByWbs?.groups || []" border size="small">
            <ElTableColumn label="WBS" min-width="160">
              <template #default="{ row }">
                <span v-if="row.wbs_code">{{ row.wbs_code }} {{ row.wbs_name }}</span>
                <span v-else>{{ row.wbs_name }}</span>
              </template>
            </ElTableColumn>
            <ElTableColumn label="收入" width="110" align="right">
              <template #default="{ row }">{{ money(row.income) }}</template>
            </ElTableColumn>
            <ElTableColumn label="支出" width="110" align="right">
              <template #default="{ row }">{{ money(row.expenditure) }}</template>
            </ElTableColumn>
            <ElTableColumn label="净额" width="110" align="right">
              <template #default="{ row }">{{ money(row.net) }}</template>
            </ElTableColumn>
            <ElTableColumn prop="line_count" label="行数" width="70" align="center" />
          </ElTable>
          <div class="mb-2 mt-4 text-sm font-medium">按成本要素透视</div>
          <div class="mb-2 text-xs text-gray-400">
            合计 {{ money(budgetByElement?.total) }}（按费用类型关键字归入人工/材料/外包/费用）
          </div>
          <ElTable :data="budgetByElement?.groups || []" border size="small" class="mb-2">
            <ElTableColumn prop="element_name" label="要素" width="100" />
            <ElTableColumn label="金额" width="120" align="right">
              <template #default="{ row }">{{ money(row.amount) }}</template>
            </ElTableColumn>
            <ElTableColumn prop="line_count" label="行数" width="70" align="center" />
            <ElTableColumn label="类型明细" min-width="220">
              <template #default="{ row }">
                <span class="text-xs text-gray-500">
                  {{
                    (row.type_rows || [])
                      .slice(0, 4)
                      .map((t: any) => `${t.expense_type} ${money(t.amount)}`)
                      .join(' · ')
                  }}
                </span>
              </template>
            </ElTableColumn>
          </ElTable>
          <div class="mb-2 mt-4 text-sm font-medium">调整单（审批）</div>
          <ElTable :data="budgetAdjustments" border size="small" class="mb-4">
            <ElTableColumn prop="title" label="标题" min-width="140" />
            <ElTableColumn prop="status_display" label="状态" width="90" />
            <ElTableColumn label="版本" width="110">
              <template #default="{ row }">
                v{{ row.before_version || '-' }}
                <span v-if="row.after_version">→ v{{ row.after_version }}</span>
              </template>
            </ElTableColumn>
            <ElTableColumn prop="approver_name" label="审批人" width="100" />
            <ElTableColumn prop="reject_reason" label="驳回原因" min-width="120" />
            <ElTableColumn label="操作" width="140">
              <template #default="{ row }">
                <ElButton
                  v-if="row.status === 'submitted'"
                  link
                  type="success"
                  :disabled="isArchived"
                  @click="approveAdj(row.id)"
                >
                  通过
                </ElButton>
                <ElButton
                  v-if="row.status === 'submitted'"
                  link
                  type="danger"
                  :disabled="isArchived"
                  @click="rejectAdj(row.id)"
                >
                  驳回
                </ElButton>
              </template>
            </ElTableColumn>
          </ElTable>

          <div class="mb-2 flex flex-wrap items-center gap-2 text-sm font-medium">
            版本对比
            <ElInputNumber v-model="compareV1" :min="1" controls-position="right" size="small" />
            vs
            <ElInputNumber v-model="compareV2" :min="1" controls-position="right" size="small" />
            <ElButton size="small" @click="doCompareVersions">对比</ElButton>
            <span v-if="budgetCompare" class="text-xs font-normal text-gray-400">
              差异 {{ budgetCompare.diff_count }} 项
            </span>
          </div>
          <ElTable
            v-if="budgetCompare"
            :data="budgetCompare.diffs || []"
            border
            size="small"
            class="mb-4"
          >
            <ElTableColumn prop="change" label="变更" width="90" />
            <ElTableColumn label="类型" min-width="120">
              <template #default="{ row }">
                {{ row.after?.expense_type || row.line?.expense_type || row.before?.expense_type }}
              </template>
            </ElTableColumn>
            <ElTableColumn label="前金额" width="110" align="right">
              <template #default="{ row }">
                {{
                  row.before
                    ? money(row.before.budget_amount)
                    : row.change === 'removed'
                      ? money(row.line?.budget_amount)
                      : '-'
                }}
              </template>
            </ElTableColumn>
            <ElTableColumn label="后金额" width="110" align="right">
              <template #default="{ row }">
                {{
                  row.after
                    ? money(row.after.budget_amount)
                    : row.change === 'added'
                      ? money(row.line?.budget_amount)
                      : '-'
                }}
              </template>
            </ElTableColumn>
          </ElTable>

          <div class="mb-2 mt-2 text-sm font-medium">变更记录</div>
          <ElTable :data="budgetLogs" border size="small">
            <ElTableColumn prop="version" label="版本" width="70" />
            <ElTableColumn prop="action_display" label="动作" width="80" />
            <ElTableColumn prop="summary" label="摘要" min-width="200" />
            <ElTableColumn label="变更前" width="100" align="right">
              <template #default="{ row }">{{ money(row.before_amount) }}</template>
            </ElTableColumn>
            <ElTableColumn label="变更后" width="100" align="right">
              <template #default="{ row }">{{ money(row.after_amount) }}</template>
            </ElTableColumn>
            <ElTableColumn prop="sys_create_datetime" label="时间" width="170" />
          </ElTable>
        </ElTabPane>

        <ElTabPane label="报工" name="timesheet">
          <div class="mb-2 flex items-center gap-3">
            <ElButton type="primary" size="small" @click="openTimesheetDlg">登记报工</ElButton>
            <span class="text-xs text-gray-400">
              开启「报工自动入账」后，登记/变更将生成凭证（系统配置 → 项目管理）
            </span>
          </div>
          <ElTable :data="timesheets" border>
            <ElTableColumn prop="user_name" label="人员" width="120" />
            <ElTableColumn prop="work_date" label="日期" width="120" />
            <ElTableColumn prop="hours" label="工时" width="90" align="right" />
            <ElTableColumn label="费率" width="100" align="right">
              <template #default="{ row }">{{ money(row.hourly_rate) }}</template>
            </ElTableColumn>
            <ElTableColumn prop="rate_source" label="费率来源" width="110" />
            <ElTableColumn label="人工成本" width="110" align="right">
              <template #default="{ row }">{{ money(row.labor_cost) }}</template>
            </ElTableColumn>
            <ElTableColumn prop="remark" label="备注" min-width="140" />
            <ElTableColumn label="操作" width="80">
              <template #default="{ row }">
                <ElButton link type="danger" @click="removeTimesheet(row.id)">删除</ElButton>
              </template>
            </ElTableColumn>
          </ElTable>
        </ElTabPane>

        <ElTabPane label="五算" name="fivecalc">
          <div class="mb-3 text-xs text-gray-400">
            估算 → 概算 → 预算（编制阶段）→ 核算（凭证实际）→ 决算（结项快照）。可随时固化各阶段快照对比。
          </div>
          <div class="mb-3 flex flex-wrap items-center gap-2">
            <span class="text-sm">当前编制阶段：</span>
            <ElSelect
              :model-value="fiveCalc?.budget_stage || project?.budget_stage || 'budget'"
              style="width: 140px"
              @change="changeBudgetStage"
            >
              <ElOption label="估算" value="estimate" />
              <ElOption label="概算" value="rough" />
              <ElOption label="预算" value="budget" />
            </ElSelect>
            <ElButton size="small" @click="takeSnapshot(fiveCalc?.budget_stage || 'budget')">
              固化当前阶段
            </ElButton>
            <ElButton size="small" type="warning" @click="takeSnapshot('settlement')">
              生成决算
            </ElButton>
            <ElTag v-if="fiveCalc?.has_settlement" type="success" size="small">已有决算</ElTag>
            <ElTag v-else type="info" size="small">尚无决算</ElTag>
          </div>
          <div class="mb-4 grid grid-cols-2 gap-2 md:grid-cols-4 text-sm">
            <div>核算·收入 {{ money(fiveCalc?.accounting?.actual_revenue) }}</div>
            <div>核算·成本 {{ money(fiveCalc?.accounting?.actual_cost) }}</div>
            <div>核算·费用 {{ money(fiveCalc?.accounting?.actual_expense) }}</div>
            <div>核算·毛利 {{ money(fiveCalc?.accounting?.gross_margin) }}</div>
          </div>
          <div class="mb-2 text-sm font-medium">各阶段最新快照</div>
          <ElTable
            :data="
              ['estimate', 'rough', 'budget', 'settlement'].map((k) => ({
                key: k,
                ...(fiveCalc?.latest?.[k] || { stage: k, version: 0 }),
              }))
            "
            border
            size="small"
          >
            <ElTableColumn label="阶段" width="100">
              <template #default="{ row }">
                {{
                  row.stage_display ||
                  ({ estimate: '估算', rough: '概算', budget: '预算', settlement: '决算' } as any)[
                    row.key || row.stage
                  ]
                }}
              </template>
            </ElTableColumn>
            <ElTableColumn label="版本" width="70">
              <template #default="{ row }">{{ row.version || '-' }}</template>
            </ElTableColumn>
            <ElTableColumn label="收入预算" width="110" align="right">
              <template #default="{ row }">{{ row.id ? money(row.budget_income) : '-' }}</template>
            </ElTableColumn>
            <ElTableColumn label="支出预算" width="110" align="right">
              <template #default="{ row }">
                {{ row.id ? money(row.budget_expenditure) : '-' }}
              </template>
            </ElTableColumn>
            <ElTableColumn label="实际收入" width="110" align="right">
              <template #default="{ row }">{{ row.id ? money(row.actual_revenue) : '-' }}</template>
            </ElTableColumn>
            <ElTableColumn label="毛利" width="110" align="right">
              <template #default="{ row }">{{ row.id ? money(row.gross_margin) : '-' }}</template>
            </ElTableColumn>
            <ElTableColumn prop="created_at" label="固化时间" min-width="160" />
          </ElTable>
          <div class="mb-2 mt-4 text-sm font-medium">历史快照</div>
          <ElTable :data="fiveCalc?.snapshots || []" border size="small">
            <ElTableColumn prop="stage_display" label="阶段" width="90" />
            <ElTableColumn prop="version" label="版本" width="70" />
            <ElTableColumn label="支出预算" width="110" align="right">
              <template #default="{ row }">{{ money(row.budget_expenditure) }}</template>
            </ElTableColumn>
            <ElTableColumn label="实际收入" width="110" align="right">
              <template #default="{ row }">{{ money(row.actual_revenue) }}</template>
            </ElTableColumn>
            <ElTableColumn label="毛利" width="110" align="right">
              <template #default="{ row }">{{ money(row.gross_margin) }}</template>
            </ElTableColumn>
            <ElTableColumn prop="remark" label="备注" min-width="120" />
            <ElTableColumn prop="created_at" label="时间" width="170" />
          </ElTable>
        </ElTabPane>

        <ElTabPane label="风险" name="risks">
          <div class="mb-2">
            <ElButton type="primary" size="small" @click="riskDlg = true">登记风险</ElButton>
          </div>
          <ElTable :data="risks" border>
            <ElTableColumn prop="title" label="标题" min-width="160" />
            <ElTableColumn prop="level_display" label="等级" width="90" />
            <ElTableColumn label="评分" width="80" align="right">
              <template #default="{ row }">{{ Number(row.score || 0).toFixed(0) }}</template>
            </ElTableColumn>
            <ElTableColumn label="WBS" min-width="120">
              <template #default="{ row }">
                <span v-if="row.wbs_code">{{ row.wbs_code }} {{ row.wbs_name }}</span>
                <span v-else class="text-gray-400">-</span>
              </template>
            </ElTableColumn>
            <ElTableColumn prop="owner_name" label="责任人" width="100" />
            <ElTableColumn prop="mitigation" label="应对措施" min-width="160" show-overflow-tooltip />
            <ElTableColumn prop="status_display" label="状态" width="90" />
            <ElTableColumn prop="due_date" label="计划闭环" width="110" />
            <ElTableColumn label="操作" width="140">
              <template #default="{ row }">
                <ElButton
                  v-if="row.status !== 'closed' && row.status !== 'accepted'"
                  link
                  type="primary"
                  @click="closeRisk(row)"
                >
                  闭环
                </ElButton>
                <ElButton link type="danger" @click="removeRisk(row.id)">删除</ElButton>
              </template>
            </ElTableColumn>
          </ElTable>
        </ElTabPane>

        <ElTabPane label="成员" name="members">
          <div class="mb-2 flex items-center gap-3">
            <ElButton type="primary" size="small" @click="memberDlg = true">添加成员</ElButton>
            <span class="text-xs text-gray-400">
              系统配置开启「启用项目成员权限」后生效；负责人/超管始终放行；无成员的项目仍开放
            </span>
          </div>
          <ElTable :data="members" border>
            <ElTableColumn prop="user_name" label="成员" min-width="140" />
            <ElTableColumn label="可见" width="80" align="center">
              <template #default="{ row }">
                <ElCheckbox
                  :model-value="!!row.can_view"
                  @change="(v: any) => toggleMemberFlag(row, 'can_view', !!v)"
                />
              </template>
            </ElTableColumn>
            <ElTableColumn label="编预算" width="90" align="center">
              <template #default="{ row }">
                <ElCheckbox
                  :model-value="!!row.can_budget"
                  @change="(v: any) => toggleMemberFlag(row, 'can_budget', !!v)"
                />
              </template>
            </ElTableColumn>
            <ElTableColumn label="归集成本" width="100" align="center">
              <template #default="{ row }">
                <ElCheckbox
                  :model-value="!!row.can_cost"
                  @change="(v: any) => toggleMemberFlag(row, 'can_cost', !!v)"
                />
              </template>
            </ElTableColumn>
            <ElTableColumn label="结项" width="80" align="center">
              <template #default="{ row }">
                <ElCheckbox
                  :model-value="!!row.can_close"
                  @change="(v: any) => toggleMemberFlag(row, 'can_close', !!v)"
                />
              </template>
            </ElTableColumn>
            <ElTableColumn prop="remark" label="备注" min-width="120" />
            <ElTableColumn label="操作" width="80">
              <template #default="{ row }">
                <ElButton link type="danger" @click="removeMember(row.id)">移除</ElButton>
              </template>
            </ElTableColumn>
          </ElTable>
        </ElTabPane>

        <ElTabPane label="WBS" name="wbs">
          <div class="mb-2 flex gap-2">
            <ElButton
              type="primary"
              size="small"
              :disabled="isArchived"
              @click="openWbsDlg()"
            >
              添加根节点
            </ElButton>
            <ElButton size="small" :disabled="isArchived" @click="depDlg = true">
              添加前置依赖
            </ElButton>
          </div>
          <ElTable
            :data="wbsTree"
            border
            row-key="id"
            default-expand-all
            :tree-props="{ children: 'children', hasChildren: 'hasChildren' }"
          >
            <ElTableColumn prop="code" label="编码" width="120" />
            <ElTableColumn prop="name" label="名称" min-width="160" />
            <ElTableColumn prop="owner_name" label="责任人" width="100" />
            <ElTableColumn prop="plan_start" label="计划开始" width="110" />
            <ElTableColumn prop="plan_end" label="计划结束" width="110" />
            <ElTableColumn label="完成%" width="80" align="right">
              <template #default="{ row }">{{ Number(row.progress_pct || 0) }}%</template>
            </ElTableColumn>
            <ElTableColumn prop="status_display" label="状态" width="90" />
            <ElTableColumn label="操作" width="160">
              <template #default="{ row }">
                <ElButton
                  link
                  type="primary"
                  :disabled="isArchived"
                  @click="openWbsDlg(row.id)"
                >
                  子节点
                </ElButton>
                <ElButton
                  link
                  type="danger"
                  :disabled="isArchived"
                  @click="removeWbs(row.id)"
                >
                  删除
                </ElButton>
              </template>
            </ElTableColumn>
          </ElTable>
          <div class="mb-2 mt-4 text-sm font-medium">前置依赖（FS）</div>
          <ElTable :data="wbsDeps" border size="small">
            <ElTableColumn label="前置" min-width="160">
              <template #default="{ row }">
                {{ row.predecessor_code }} {{ row.predecessor_name }}
              </template>
            </ElTableColumn>
            <ElTableColumn label="后续" min-width="160">
              <template #default="{ row }">
                {{ row.successor_code }} {{ row.successor_name }}
              </template>
            </ElTableColumn>
            <ElTableColumn prop="dep_type" label="类型" width="90" />
            <ElTableColumn prop="lag_days" label="滞后天" width="80" align="right" />
            <ElTableColumn prop="remark" label="备注" min-width="120" />
            <ElTableColumn label="操作" width="80">
              <template #default="{ row }">
                <ElButton
                  link
                  type="danger"
                  :disabled="isArchived"
                  @click="removeDep(row.id)"
                >
                  删除
                </ElButton>
              </template>
            </ElTableColumn>
          </ElTable>
        </ElTabPane>

        <ElTabPane label="甘特" name="gantt">
          <div class="mb-2 flex items-center justify-between text-xs text-gray-500">
            <span>
              {{ schedule?.range_start || '-' }} ~ {{ schedule?.range_end || '-' }} · 共
              {{ schedule?.bar_count || 0 }} 条 · 延期
              <span :class="(schedule?.overdue_count || 0) > 0 ? 'text-red-500' : ''">
                {{ schedule?.overdue_count || 0 }}
              </span>
            </span>
            <span>基准日 {{ schedule?.as_of || '-' }}</span>
          </div>
          <div v-if="!(schedule?.bars || []).length" class="py-8 text-center text-sm text-gray-400">
            暂无 WBS 计划日或里程碑，请先在 WBS / 进度页签维护计划日期
          </div>
          <div v-else class="space-y-2">
            <div
              v-for="bar in schedule?.bars || []"
              :key="`${bar.kind}-${bar.id}`"
              class="flex items-center gap-2"
            >
              <div class="w-44 shrink-0 truncate text-xs" :title="bar.label">
                <ElTag size="small" :type="bar.kind === 'milestone' ? 'warning' : 'info'" class="mr-1">
                  {{ bar.kind === 'milestone' ? '里程碑' : 'WBS' }}
                </ElTag>
                {{ bar.label }}
              </div>
              <div class="relative h-6 flex-1 overflow-hidden rounded bg-gray-100">
                <div
                  class="absolute top-0.5 h-5 rounded text-[10px] leading-5 text-white"
                  :class="
                    bar.overdue
                      ? 'bg-red-500'
                      : bar.kind === 'milestone'
                        ? 'bg-amber-500'
                        : 'bg-blue-500'
                  "
                  :style="{
                    left: `${bar.left_pct}%`,
                    width: `${Math.max(bar.width_pct, bar.kind === 'milestone' ? 1.2 : 2)}%`,
                  }"
                  :title="`${bar.plan_start || ''} ~ ${bar.plan_end || ''}${bar.overdue ? ` · 延期${bar.days_overdue}天` : ''}`"
                >
                  <span class="px-1">
                    {{ bar.overdue ? `延期${bar.days_overdue}d` : `${Math.round(bar.progress_pct || 0)}%` }}
                  </span>
                </div>
              </div>
              <div class="w-36 shrink-0 text-right text-xs text-gray-500">
                {{ bar.plan_start || '-' }}
                <span v-if="bar.kind !== 'milestone'"> ~ {{ bar.plan_end || '-' }}</span>
              </div>
            </div>
          </div>
        </ElTabPane>

        <ElTabPane label="进度" name="milestone">
          <div class="mb-2">
            <ElButton
              type="primary"
              size="small"
              :disabled="isArchived"
              @click="msDlg = true"
            >
              添加里程碑
            </ElButton>
          </div>
          <ElTable :data="milestones" border>
            <ElTableColumn prop="name" label="里程碑" min-width="160" />
            <ElTableColumn label="所属WBS" min-width="140">
              <template #default="{ row }">
                <span v-if="row.wbs_code || row.wbs_name">
                  {{ row.wbs_code }} {{ row.wbs_name }}
                </span>
                <span v-else class="text-gray-400">-</span>
              </template>
            </ElTableColumn>
            <ElTableColumn prop="plan_date" label="计划日" width="120" />
            <ElTableColumn label="完成%" width="90" align="right">
              <template #default="{ row }">{{ Number(row.progress_pct || 0) }}%</template>
            </ElTableColumn>
            <ElTableColumn prop="status_display" label="状态" width="100" />
            <ElTableColumn prop="remark" label="备注" min-width="140" />
            <ElTableColumn label="操作" width="80">
              <template #default="{ row }">
                <ElButton link type="danger" @click="removeMilestone(row.id)">删除</ElButton>
              </template>
            </ElTableColumn>
          </ElTable>
        </ElTabPane>

        <ElTabPane label="合同" name="contract">
          <div class="mb-2">
            <ElButton
              type="primary"
              size="small"
              :disabled="isArchived"
              @click="contractDlg = true"
            >
              新增合同
            </ElButton>
          </div>
          <ElTable :data="contracts" border>
            <ElTableColumn prop="number" label="编号" width="130" />
            <ElTableColumn prop="name" label="名称" min-width="160" />
            <ElTableColumn prop="client_name" label="客户" min-width="120" />
            <ElTableColumn prop="sign_date" label="签订日" width="110" />
            <ElTableColumn label="金额" width="120" align="right">
              <template #default="{ row }">{{ money(row.amount) }}</template>
            </ElTableColumn>
            <ElTableColumn prop="status_display" label="状态" width="90" />
            <ElTableColumn prop="sales_order_number" label="销售订单" width="130" />
            <ElTableColumn prop="payment_terms" label="付款条款" min-width="140" show-overflow-tooltip />
            <ElTableColumn label="操作" width="80">
              <template #default="{ row }">
                <ElButton
                  link
                  type="danger"
                  :disabled="isArchived"
                  @click="removeContract(row.id)"
                >
                  删除
                </ElButton>
              </template>
            </ElTableColumn>
          </ElTable>
        </ElTabPane>

        <ElTabPane label="收款计划" name="receipt">
          <div class="mb-3">
            <div class="mb-2 text-sm font-medium">关联销售订单</div>
            <ElTable :data="linkedSalesOrders" border size="small" empty-text="暂无绑定本项目的销售订单">
              <ElTableColumn prop="number" label="订单号" width="140" />
              <ElTableColumn prop="order_date" label="日期" width="110" />
              <ElTableColumn prop="client_name" label="客户" min-width="120" />
              <ElTableColumn label="订单额" width="110" align="right">
                <template #default="{ row }">{{ money(row.total_amount) }}</template>
              </ElTableColumn>
              <ElTableColumn label="已收" width="100" align="right">
                <template #default="{ row }">{{ money(row.received_amount) }}</template>
              </ElTableColumn>
              <ElTableColumn prop="status_display" label="状态" width="90" />
              <ElTableColumn label="操作" width="100">
                <template #default="{ row }">
                  <ElButton
                    link
                    type="primary"
                    @click="
                      rpForm.sales_order_number = row.number;
                      rpForm.plan_amount = Number(row.total_amount || 0) - Number(row.received_amount || 0);
                      rpDlg = true;
                    "
                  >
                    建计划
                  </ElButton>
                </template>
              </ElTableColumn>
            </ElTable>
          </div>
          <div class="mb-2 flex items-center gap-3">
            <ElButton type="primary" size="small" @click="rpDlg = true">添加期次</ElButton>
            <span class="text-xs text-gray-400">收款计划可填销售订单号，与进销存订单对齐</span>
          </div>
          <ElTable :data="receiptPlans" border>
            <ElTableColumn prop="name" label="期次" min-width="140" />
            <ElTableColumn label="合同" width="140">
              <template #default="{ row }">
                {{ row.contract_number || '-' }}
              </template>
            </ElTableColumn>
            <ElTableColumn prop="sales_order_number" label="销售订单号" width="140" />
            <ElTableColumn prop="plan_date" label="计划日" width="120" />
            <ElTableColumn label="计划金额" width="120" align="right">
              <template #default="{ row }">{{ money(row.plan_amount) }}</template>
            </ElTableColumn>
            <ElTableColumn label="已收" width="110" align="right">
              <template #default="{ row }">{{ money(row.received_amount) }}</template>
            </ElTableColumn>
            <ElTableColumn prop="status_display" label="状态" width="100" />
            <ElTableColumn prop="remark" label="备注" min-width="120" />
            <ElTableColumn label="操作" width="80">
              <template #default="{ row }">
                <ElButton link type="danger" @click="removeReceiptPlan(row.id)">删除</ElButton>
              </template>
            </ElTableColumn>
          </ElTable>
        </ElTabPane>

        <ElTabPane label="收入确认" name="revenue">
          <div class="mb-2">
            <ElButton type="primary" size="small" @click="rcDlg = true">新建确认</ElButton>
          </div>
          <ElTable :data="revenueConfirms" border>
            <ElTableColumn prop="confirm_date" label="确认日" width="120" />
            <ElTableColumn prop="method_display" label="方式" width="110" />
            <ElTableColumn prop="milestone_name" label="里程碑" min-width="120" />
            <ElTableColumn label="进度%" width="90" align="right">
              <template #default="{ row }">{{ Number(row.progress_pct || 0) }}%</template>
            </ElTableColumn>
            <ElTableColumn label="金额" width="120" align="right">
              <template #default="{ row }">{{ money(row.amount) }}</template>
            </ElTableColumn>
            <ElTableColumn prop="status_display" label="状态" width="90" />
            <ElTableColumn prop="remark" label="备注" min-width="120" />
            <ElTableColumn label="操作" width="140">
              <template #default="{ row }">
                <ElButton
                  v-if="row.status === 'draft'"
                  link
                  type="primary"
                  @click="postRevenue(row.id)"
                >
                  入账
                </ElButton>
                <ElButton
                  v-if="row.status === 'posted'"
                  link
                  type="danger"
                  @click="voidRevenue(row.id)"
                >
                  作废
                </ElButton>
              </template>
            </ElTableColumn>
          </ElTable>
        </ElTabPane>

        <ElTabPane label="四流联查" name="cashchain">
          <div class="mb-2 text-xs text-gray-400">
            按同一核算项目号联查：销售订单 → 收款计划 → 收款单 → 税务发票 → 收入确认
          </div>
          <div class="mb-4">
            <div class="mb-1 text-sm font-medium">销售订单（{{ cashChain?.sales_orders?.length || 0 }}）</div>
            <ElTable :data="cashChain?.sales_orders || []" border size="small">
              <ElTableColumn prop="number" label="单号" width="130" />
              <ElTableColumn prop="order_date" label="日期" width="110" />
              <ElTableColumn prop="client_name" label="客户" min-width="120" />
              <ElTableColumn label="订单额" width="100" align="right">
                <template #default="{ row }">{{ money(row.total_amount) }}</template>
              </ElTableColumn>
              <ElTableColumn label="已收" width="90" align="right">
                <template #default="{ row }">{{ money(row.received_amount) }}</template>
              </ElTableColumn>
              <ElTableColumn prop="status_display" label="状态" width="90" />
            </ElTable>
          </div>
          <div class="mb-4">
            <div class="mb-1 text-sm font-medium">收款单（{{ cashChain?.receipts?.length || 0 }}）</div>
            <ElTable :data="cashChain?.receipts || []" border size="small">
              <ElTableColumn prop="number" label="单号" width="130" />
              <ElTableColumn prop="receipt_date" label="日期" width="110" />
              <ElTableColumn prop="client_name" label="客户" min-width="120" />
              <ElTableColumn label="金额" width="100" align="right">
                <template #default="{ row }">{{ money(row.total_amount) }}</template>
              </ElTableColumn>
              <ElTableColumn prop="status_display" label="状态" width="90" />
            </ElTable>
          </div>
          <div class="mb-4">
            <div class="mb-1 text-sm font-medium">税务发票（{{ cashChain?.invoices?.length || 0 }}）</div>
            <ElTable :data="cashChain?.invoices || []" border size="small">
              <ElTableColumn prop="invoice_no" label="发票号" width="130" />
              <ElTableColumn prop="direction" label="方向" width="80" />
              <ElTableColumn prop="invoice_date" label="日期" width="110" />
              <ElTableColumn label="价税合计" width="110" align="right">
                <template #default="{ row }">{{ money(row.total_amount) }}</template>
              </ElTableColumn>
              <ElTableColumn prop="status_display" label="状态" width="90" />
            </ElTable>
          </div>
          <div>
            <div class="mb-1 text-sm font-medium">
              收入确认（{{ cashChain?.revenue_confirms?.length || 0 }}）
            </div>
            <ElTable :data="cashChain?.revenue_confirms || []" border size="small">
              <ElTableColumn prop="confirm_date" label="确认日" width="120" />
              <ElTableColumn prop="contract_number" label="合同号" width="130" />
              <ElTableColumn prop="method" label="方式" width="100" />
              <ElTableColumn label="金额" width="110" align="right">
                <template #default="{ row }">{{ money(row.amount) }}</template>
              </ElTableColumn>
              <ElTableColumn prop="status_display" label="状态" width="90" />
            </ElTable>
          </div>
        </ElTabPane>

        <ElTabPane label="业财对账" name="reconcile">
          <div class="mb-2 flex items-center justify-between">
            <span class="text-xs text-gray-400">
              年度 {{ reconcile?.year || filterYear || '本年' }} · 差异项
              {{ reconcile?.mismatch_count ?? 0 }}
            </span>
            <ElButton size="small" type="primary" plain @click="exportReconcile">
              导出 Excel
            </ElButton>
          </div>
          <ElTable :data="reconcile?.rows || []" border size="small">
            <ElTableColumn prop="category" label="分类" width="110" />
            <ElTableColumn prop="metric" label="指标" min-width="140" />
            <ElTableColumn label="项目侧" width="120" align="right">
              <template #default="{ row }">
                {{ row.project_side == null ? '-' : money(row.project_side) }}
              </template>
            </ElTableColumn>
            <ElTableColumn label="总账/对照" width="120" align="right">
              <template #default="{ row }">
                {{ row.gl_side == null ? '-' : money(row.gl_side) }}
              </template>
            </ElTableColumn>
            <ElTableColumn label="差异" width="110" align="right">
              <template #default="{ row }">
                <span
                  :class="
                    row.diff != null && Math.abs(Number(row.diff)) >= 0.01
                      ? 'text-red-500'
                      : ''
                  "
                >
                  {{ row.diff == null ? '-' : money(row.diff) }}
                </span>
              </template>
            </ElTableColumn>
            <ElTableColumn prop="note" label="说明" min-width="180" />
          </ElTable>
        </ElTabPane>

        <ElTabPane label="料工费穿透" name="costbreak">
          <div class="mb-3 grid grid-cols-2 gap-2 md:grid-cols-5">
            <ElCard shadow="never">
              <ElStatistic
                title="材料(入库)"
                :value="Number(costBreakdown?.summary?.material || 0)"
                :precision="2"
              />
            </ElCard>
            <ElCard shadow="never">
              <ElStatistic
                title="人工(报工)"
                :value="Number(costBreakdown?.summary?.labor || 0)"
                :precision="2"
              />
            </ElCard>
            <ElCard shadow="never">
              <ElStatistic
                title="费用"
                :value="Number(costBreakdown?.summary?.expense || 0)"
                :precision="2"
              />
            </ElCard>
            <ElCard shadow="never">
              <ElStatistic
                title="外包"
                :value="Number(costBreakdown?.summary?.outsourcing || 0)"
                :precision="2"
              />
            </ElCard>
            <ElCard shadow="never">
              <ElStatistic
                title="要素合计"
                :value="Number(costBreakdown?.summary?.total_elements || 0)"
                :precision="2"
              />
            </ElCard>
          </div>
          <ElTabs v-model="costSubTab" type="card">
            <ElTabPane label="材料" name="material">
              <ElTable :data="costBreakdown?.material?.lines || []" border size="small">
                <ElTableColumn prop="number" label="入库单" width="130" />
                <ElTableColumn prop="biz_date" label="日期" width="110" />
                <ElTableColumn prop="partner" label="供应商" min-width="120" />
                <ElTableColumn label="金额" width="110" align="right">
                  <template #default="{ row }">{{ money(row.amount) }}</template>
                </ElTableColumn>
                <ElTableColumn prop="status" label="状态" width="90" />
              </ElTable>
            </ElTabPane>
            <ElTabPane label="人工" name="labor">
              <div class="mb-1 text-xs text-gray-400">
                工时合计 {{ money(costBreakdown?.labor?.hours) }}
              </div>
              <ElTable :data="costBreakdown?.labor?.lines || []" border size="small">
                <ElTableColumn prop="user_name" label="人员" width="120" />
                <ElTableColumn prop="work_date" label="日期" width="110" />
                <ElTableColumn prop="hours" label="工时" width="80" align="right" />
                <ElTableColumn label="费率" width="90" align="right">
                  <template #default="{ row }">{{ money(row.hourly_rate) }}</template>
                </ElTableColumn>
                <ElTableColumn label="成本" width="110" align="right">
                  <template #default="{ row }">{{ money(row.amount) }}</template>
                </ElTableColumn>
                <ElTableColumn prop="remark" label="备注" min-width="120" />
              </ElTable>
            </ElTabPane>
            <ElTabPane label="费用" name="expense">
              <div class="mb-1 text-xs text-gray-400">
                凭证 {{ money(costBreakdown?.expense?.voucher_total) }} · 分摊
                {{ money(costBreakdown?.expense?.allocated) }}
              </div>
              <ElTable :data="costBreakdown?.expense?.lines || []" border size="small">
                <ElTableColumn prop="voucher_number" label="凭证号" width="120" />
                <ElTableColumn prop="biz_date" label="日期" width="110" />
                <ElTableColumn prop="subject_code" label="科目" width="100" />
                <ElTableColumn prop="subject_name" label="科目名" min-width="120" />
                <ElTableColumn label="金额" width="110" align="right">
                  <template #default="{ row }">{{ money(row.amount) }}</template>
                </ElTableColumn>
              </ElTable>
            </ElTabPane>
            <ElTabPane label="外包" name="outsourcing">
              <div class="mb-2 text-sm font-medium">采购入库（外包关键词）</div>
              <ElTable
                :data="costBreakdown?.outsourcing?.purchase_lines || []"
                border
                size="small"
                class="mb-4"
              >
                <ElTableColumn prop="number" label="入库单" width="130" />
                <ElTableColumn prop="biz_date" label="日期" width="110" />
                <ElTableColumn prop="partner" label="供应商" min-width="120" />
                <ElTableColumn label="金额" width="110" align="right">
                  <template #default="{ row }">{{ money(row.amount) }}</template>
                </ElTableColumn>
              </ElTable>
              <div class="mb-2 text-sm font-medium">成本凭证（外包关键词）</div>
              <ElTable :data="costBreakdown?.outsourcing?.voucher_lines || []" border size="small">
                <ElTableColumn prop="voucher_number" label="凭证号" width="120" />
                <ElTableColumn prop="biz_date" label="日期" width="110" />
                <ElTableColumn prop="subject_name" label="科目" min-width="140" />
                <ElTableColumn label="金额" width="110" align="right">
                  <template #default="{ row }">{{ money(row.amount) }}</template>
                </ElTableColumn>
              </ElTable>
            </ElTabPane>
          </ElTabs>
        </ElTabPane>
      </ElTabs>
    </ElCard>

    <ElDialog v-model="profileDlg" title="编辑项目档案" width="520px">
      <ElForm label-width="96px">
        <ElFormItem label="名称" required>
          <ElInput v-model="profileForm.name" />
        </ElFormItem>
        <ElFormItem label="类型">
          <ElSelect v-model="profileForm.project_type" class="w-full">
            <ElOption label="投资" value="investment" />
            <ElOption label="工程" value="engineering" />
            <ElOption label="IT服务" value="it_service" />
            <ElOption label="科研" value="research" />
            <ElOption label="其他" value="other" />
          </ElSelect>
        </ElFormItem>
        <ElFormItem label="客户">
          <ElSelect
            v-model="profileForm.client_id"
            clearable
            filterable
            class="w-full"
            placeholder="选择客户（CRM/进销存客户）"
          >
            <ElOption
              v-for="c in clientOptions"
              :key="c.value"
              :label="c.label"
              :value="c.value"
            />
          </ElSelect>
        </ElFormItem>
        <ElFormItem label="部门">
          <ElSelect
            v-model="profileForm.dept_id"
            clearable
            filterable
            class="w-full"
            placeholder="选择参与组织/部门"
          >
            <ElOption
              v-for="d in deptOptions"
              :key="d.value"
              :label="d.label"
              :value="d.value"
            />
          </ElSelect>
        </ElFormItem>
        <ElFormItem label="负责人">
          <ElSelect
            v-model="profileForm.owner_id"
            clearable
            filterable
            class="w-full"
            placeholder="选择系统用户"
            @change="onProfileOwnerChange"
          >
            <ElOption
              v-for="opt in userOptions"
              :key="opt.value"
              :label="opt.label"
              :value="opt.value"
            />
          </ElSelect>
        </ElFormItem>
        <ElFormItem label="起止日">
          <div class="flex w-full gap-2">
            <ElDatePicker
              v-model="profileForm.start_date"
              value-format="YYYY-MM-DD"
              class="flex-1"
              placeholder="开始"
            />
            <ElDatePicker
              v-model="profileForm.end_date"
              value-format="YYYY-MM-DD"
              class="flex-1"
              placeholder="结束"
            />
          </div>
        </ElFormItem>
        <ElFormItem label="备注">
          <ElInput v-model="profileForm.remark" type="textarea" :rows="2" />
        </ElFormItem>
      </ElForm>
      <template #footer>
        <ElButton @click="profileDlg = false">取消</ElButton>
        <ElButton type="primary" @click="submitProfile">保存</ElButton>
      </template>
    </ElDialog>

    <ElDialog v-model="budgetDlg" title="添加预算" width="440px">
      <ElForm label-width="96px">
        <ElFormItem label="方向" required>
          <ElSelect v-model="budgetForm.direction" class="w-full">
            <ElOption label="支出预算" value="expenditure" />
            <ElOption label="收入预算" value="income" />
          </ElSelect>
        </ElFormItem>
        <ElFormItem label="类型" required>
          <ElInput v-model="budgetForm.expense_type" placeholder="如：差旅/外包/材料/合同款" />
        </ElFormItem>
        <ElFormItem label="WBS">
          <ElSelect v-model="budgetForm.wbs_id" clearable filterable class="w-full" placeholder="可选">
            <ElOption
              v-for="n in wbsFlat"
              :key="n.id"
              :label="`${n.code} ${n.name}`"
              :value="n.id!"
            />
          </ElSelect>
        </ElFormItem>
        <ElFormItem label="预算年度">
          <ElInputNumber
            v-model="budgetForm.budget_year"
            :min="2000"
            :max="2100"
            controls-position="right"
            class="w-full"
            placeholder="空=全项目"
          />
        </ElFormItem>
        <ElFormItem label="阶段">
          <ElInput v-model="budgetForm.phase" placeholder="如 Q1 / 一期 / 设计" />
        </ElFormItem>
        <ElFormItem label="科目编码">
          <ElInput v-model="budgetForm.subject_code" />
        </ElFormItem>
        <ElFormItem label="预算金额">
          <ElInputNumber v-model="budgetForm.budget_amount" :min="0" :precision="2" class="w-full" />
        </ElFormItem>
        <ElFormItem label="备注">
          <ElInput v-model="budgetForm.remark" />
        </ElFormItem>
      </ElForm>
      <template #footer>
        <ElButton @click="budgetDlg = false">取消</ElButton>
        <ElButton type="primary" @click="submitBudget">确定</ElButton>
      </template>
    </ElDialog>

    <ElDialog v-model="adjDlg" title="发起预算调整" width="480px">
      <ElForm label-width="96px">
        <ElFormItem label="标题" required>
          <ElInput v-model="adjForm.title" placeholder="如：增补外包预算" />
        </ElFormItem>
        <ElFormItem label="原因">
          <ElInput v-model="adjForm.reason" type="textarea" :rows="2" />
        </ElFormItem>
        <ElFormItem label="方向" required>
          <ElSelect v-model="adjForm.direction" class="w-full">
            <ElOption label="支出预算" value="expenditure" />
            <ElOption label="收入预算" value="income" />
          </ElSelect>
        </ElFormItem>
        <ElFormItem label="类型" required>
          <ElInput v-model="adjForm.expense_type" />
        </ElFormItem>
        <ElFormItem label="WBS">
          <ElSelect v-model="adjForm.wbs_id" clearable filterable class="w-full">
            <ElOption
              v-for="n in wbsFlat"
              :key="n.id"
              :label="`${n.code} ${n.name}`"
              :value="n.id!"
            />
          </ElSelect>
        </ElFormItem>
        <ElFormItem label="预算年度">
          <ElInputNumber
            v-model="adjForm.budget_year"
            :min="2000"
            :max="2100"
            controls-position="right"
            class="w-full"
          />
        </ElFormItem>
        <ElFormItem label="阶段">
          <ElInput v-model="adjForm.phase" />
        </ElFormItem>
        <ElFormItem label="调整金额">
          <ElInputNumber v-model="adjForm.budget_amount" :min="0" :precision="2" class="w-full" />
        </ElFormItem>
        <ElFormItem label="备注">
          <ElInput v-model="adjForm.remark" />
        </ElFormItem>
      </ElForm>
      <template #footer>
        <ElButton @click="adjDlg = false">取消</ElButton>
        <ElButton type="primary" @click="submitAdjustment">创建并提交</ElButton>
      </template>
    </ElDialog>

    <ElDialog v-model="contractDlg" title="新增销售合同" width="520px">
      <ElForm label-width="96px">
        <ElFormItem label="编号" required>
          <ElInput v-model="contractForm.number" />
        </ElFormItem>
        <ElFormItem label="名称" required>
          <ElInput v-model="contractForm.name" />
        </ElFormItem>
        <ElFormItem label="签订日">
          <ElDatePicker v-model="contractForm.sign_date" value-format="YYYY-MM-DD" class="w-full" />
        </ElFormItem>
        <ElFormItem label="起止日">
          <div class="flex w-full gap-2">
            <ElDatePicker v-model="contractForm.start_date" value-format="YYYY-MM-DD" class="flex-1" />
            <ElDatePicker v-model="contractForm.end_date" value-format="YYYY-MM-DD" class="flex-1" />
          </div>
        </ElFormItem>
        <ElFormItem label="合同金额">
          <ElInputNumber v-model="contractForm.amount" :min="0" :precision="2" class="w-full" />
        </ElFormItem>
        <ElFormItem label="税额">
          <ElInputNumber v-model="contractForm.tax_amount" :min="0" :precision="2" class="w-full" />
        </ElFormItem>
        <ElFormItem label="状态">
          <ElSelect v-model="contractForm.status" class="w-full">
            <ElOption label="草稿" value="draft" />
            <ElOption label="履约中" value="active" />
            <ElOption label="已关闭" value="closed" />
            <ElOption label="已作废" value="cancelled" />
          </ElSelect>
        </ElFormItem>
        <ElFormItem label="销售订单号">
          <ElInput v-model="contractForm.sales_order_number" placeholder="可选，按号回填" />
        </ElFormItem>
        <ElFormItem label="付款条款">
          <ElInput v-model="contractForm.payment_terms" type="textarea" :rows="2" />
        </ElFormItem>
        <ElFormItem label="交付条款">
          <ElInput v-model="contractForm.delivery_terms" type="textarea" :rows="2" />
        </ElFormItem>
        <ElFormItem label="备注">
          <ElInput v-model="contractForm.remark" />
        </ElFormItem>
      </ElForm>
      <template #footer>
        <ElButton @click="contractDlg = false">取消</ElButton>
        <ElButton type="primary" @click="submitContract">确定</ElButton>
      </template>
    </ElDialog>

    <ElDialog v-model="tsDlg" title="登记报工" width="480px">
      <ElForm label-width="96px">
        <ElFormItem label="员工">
          <ElSelect
            v-model="tsForm.employee_id"
            filterable
            clearable
            class="w-full"
            placeholder="从 HR 档案选择（可选）"
            @change="onPickEmployee"
          >
            <ElOption
              v-for="e in hrOptions"
              :key="e.id"
              :label="`${e.code} ${e.name}`"
              :value="e.id"
            />
          </ElSelect>
        </ElFormItem>
        <ElFormItem label="人员" required>
          <ElInput v-model="tsForm.user_name" placeholder="姓名" />
        </ElFormItem>
        <ElFormItem label="日期" required>
          <ElDatePicker v-model="tsForm.work_date" value-format="YYYY-MM-DD" class="w-full" />
        </ElFormItem>
        <ElFormItem label="工时">
          <ElInputNumber v-model="tsForm.hours" :min="0" :precision="2" class="w-full" />
        </ElFormItem>
        <ElFormItem label="小时费率">
          <ElInputNumber
            v-model="tsForm.hourly_rate"
            :min="0"
            :precision="2"
            class="w-full"
            @change="tsForm.rate_source = 'manual'"
          />
        </ElFormItem>
        <ElFormItem label="备注">
          <ElInput v-model="tsForm.remark" />
        </ElFormItem>
      </ElForm>
      <template #footer>
        <ElButton @click="tsDlg = false">取消</ElButton>
        <ElButton type="primary" @click="submitTimesheet">确定</ElButton>
      </template>
    </ElDialog>

    <ElDialog v-model="riskDlg" title="登记风险" width="520px">
      <ElForm label-width="96px">
        <ElFormItem label="标题" required>
          <ElInput v-model="riskForm.title" />
        </ElFormItem>
        <ElFormItem label="描述">
          <ElInput v-model="riskForm.description" type="textarea" :rows="2" />
        </ElFormItem>
        <ElFormItem label="等级">
          <ElSelect v-model="riskForm.level" class="w-full">
            <ElOption label="低" value="low" />
            <ElOption label="中" value="medium" />
            <ElOption label="高" value="high" />
            <ElOption label="重大" value="critical" />
          </ElSelect>
        </ElFormItem>
        <ElFormItem label="概率%">
          <ElInputNumber v-model="riskForm.probability" :min="0" :max="100" class="w-full" />
        </ElFormItem>
        <ElFormItem label="影响%">
          <ElInputNumber v-model="riskForm.impact" :min="0" :max="100" class="w-full" />
        </ElFormItem>
        <ElFormItem label="关联WBS">
          <ElSelect v-model="riskForm.wbs_id" clearable filterable class="w-full">
            <ElOption
              v-for="n in wbsFlat"
              :key="n.id"
              :label="`${n.code} ${n.name}`"
              :value="n.id!"
            />
          </ElSelect>
        </ElFormItem>
        <ElFormItem label="责任人">
          <ElInput v-model="riskForm.owner_name" />
        </ElFormItem>
        <ElFormItem label="应对措施">
          <ElInput v-model="riskForm.mitigation" type="textarea" :rows="2" />
        </ElFormItem>
        <ElFormItem label="状态">
          <ElSelect v-model="riskForm.status" class="w-full">
            <ElOption label="开放" value="open" />
            <ElOption label="应对中" value="mitigating" />
            <ElOption label="已接受" value="accepted" />
          </ElSelect>
        </ElFormItem>
        <ElFormItem label="计划闭环">
          <ElDatePicker v-model="riskForm.due_date" value-format="YYYY-MM-DD" class="w-full" />
        </ElFormItem>
        <ElFormItem label="备注">
          <ElInput v-model="riskForm.remark" />
        </ElFormItem>
      </ElForm>
      <template #footer>
        <ElButton @click="riskDlg = false">取消</ElButton>
        <ElButton type="primary" @click="submitRisk">确定</ElButton>
      </template>
    </ElDialog>

    <ElDialog v-model="memberDlg" title="添加项目成员" width="460px">
      <ElForm label-width="96px">
        <ElFormItem label="用户" required>
          <ElSelect
            v-model="memberForm.user_id"
            filterable
            class="w-full"
            placeholder="选择系统用户"
            @change="onMemberUserChange"
          >
            <ElOption
              v-for="opt in userOptions"
              :key="opt.value"
              :label="opt.label"
              :value="opt.value"
            />
          </ElSelect>
        </ElFormItem>
        <ElFormItem label="可见">
          <ElCheckbox v-model="memberForm.can_view" />
        </ElFormItem>
        <ElFormItem label="编预算">
          <ElCheckbox v-model="memberForm.can_budget" />
        </ElFormItem>
        <ElFormItem label="归集成本">
          <ElCheckbox v-model="memberForm.can_cost" />
        </ElFormItem>
        <ElFormItem label="结项">
          <ElCheckbox v-model="memberForm.can_close" />
        </ElFormItem>
        <ElFormItem label="备注">
          <ElInput v-model="memberForm.remark" />
        </ElFormItem>
      </ElForm>
      <template #footer>
        <ElButton @click="memberDlg = false">取消</ElButton>
        <ElButton type="primary" @click="submitMember">确定</ElButton>
      </template>
    </ElDialog>

    <ElDialog v-model="wbsDlg" title="添加WBS节点" width="480px">
      <ElForm label-width="96px">
        <ElFormItem label="父节点">
          <ElSelect v-model="wbsForm.parent_id" clearable filterable class="w-full" placeholder="空=根节点">
            <ElOption
              v-for="n in wbsFlat"
              :key="n.id"
              :label="`${n.code} ${n.name}`"
              :value="n.id!"
            />
          </ElSelect>
        </ElFormItem>
        <ElFormItem label="编码" required>
          <ElInput v-model="wbsForm.code" placeholder="如 1 / 1.1" />
        </ElFormItem>
        <ElFormItem label="名称" required>
          <ElInput v-model="wbsForm.name" />
        </ElFormItem>
        <ElFormItem label="责任人">
          <ElInput v-model="wbsForm.owner_name" />
        </ElFormItem>
        <ElFormItem label="计划开始">
          <ElDatePicker v-model="wbsForm.plan_start" value-format="YYYY-MM-DD" class="w-full" />
        </ElFormItem>
        <ElFormItem label="计划结束">
          <ElDatePicker v-model="wbsForm.plan_end" value-format="YYYY-MM-DD" class="w-full" />
        </ElFormItem>
        <ElFormItem label="完成%">
          <ElInputNumber
            v-model="wbsForm.progress_pct"
            :min="0"
            :max="100"
            :precision="0"
            class="w-full"
          />
        </ElFormItem>
        <ElFormItem label="状态">
          <ElSelect v-model="wbsForm.status" class="w-full">
            <ElOption label="未开始" value="pending" />
            <ElOption label="进行中" value="doing" />
            <ElOption label="已完成" value="done" />
            <ElOption label="已取消" value="cancelled" />
          </ElSelect>
        </ElFormItem>
        <ElFormItem label="备注">
          <ElInput v-model="wbsForm.remark" />
        </ElFormItem>
      </ElForm>
      <template #footer>
        <ElButton @click="wbsDlg = false">取消</ElButton>
        <ElButton type="primary" @click="submitWbs">确定</ElButton>
      </template>
    </ElDialog>

    <ElDialog v-model="depDlg" title="添加WBS前置依赖" width="440px">
      <ElForm label-width="96px">
        <ElFormItem label="前置WBS" required>
          <ElSelect v-model="depForm.predecessor_id" filterable class="w-full">
            <ElOption
              v-for="n in wbsFlat"
              :key="n.id"
              :label="`${n.code} ${n.name}`"
              :value="n.id!"
            />
          </ElSelect>
        </ElFormItem>
        <ElFormItem label="后续WBS" required>
          <ElSelect v-model="depForm.successor_id" filterable class="w-full">
            <ElOption
              v-for="n in wbsFlat"
              :key="`s-${n.id}`"
              :label="`${n.code} ${n.name}`"
              :value="n.id!"
            />
          </ElSelect>
        </ElFormItem>
        <ElFormItem label="滞后天">
          <ElInputNumber v-model="depForm.lag_days" :min="0" class="w-full" />
        </ElFormItem>
        <ElFormItem label="备注">
          <ElInput v-model="depForm.remark" />
        </ElFormItem>
      </ElForm>
      <template #footer>
        <ElButton @click="depDlg = false">取消</ElButton>
        <ElButton type="primary" @click="submitDep">确定</ElButton>
      </template>
    </ElDialog>

    <ElDialog v-model="msDlg" title="添加里程碑" width="440px">
      <ElForm label-width="96px">
        <ElFormItem label="名称" required>
          <ElInput v-model="msForm.name" />
        </ElFormItem>
        <ElFormItem label="所属WBS">
          <ElSelect v-model="msForm.wbs_id" clearable filterable class="w-full" placeholder="可选">
            <ElOption
              v-for="n in wbsFlat"
              :key="n.id"
              :label="`${n.code} ${n.name}`"
              :value="n.id!"
            />
          </ElSelect>
        </ElFormItem>
        <ElFormItem label="计划日">
          <ElDatePicker v-model="msForm.plan_date" value-format="YYYY-MM-DD" class="w-full" />
        </ElFormItem>
        <ElFormItem label="完成%">
          <ElInputNumber v-model="msForm.progress_pct" :min="0" :max="100" :precision="0" class="w-full" />
        </ElFormItem>
        <ElFormItem label="状态">
          <ElSelect v-model="msForm.status" class="w-full">
            <ElOption label="未开始" value="pending" />
            <ElOption label="进行中" value="doing" />
            <ElOption label="已完成" value="done" />
          </ElSelect>
        </ElFormItem>
        <ElFormItem label="备注">
          <ElInput v-model="msForm.remark" />
        </ElFormItem>
      </ElForm>
      <template #footer>
        <ElButton @click="msDlg = false">取消</ElButton>
        <ElButton type="primary" @click="submitMilestone">确定</ElButton>
      </template>
    </ElDialog>

    <ElDialog v-model="rpDlg" title="添加收款计划" width="460px">
      <ElForm label-width="108px">
        <ElFormItem label="期次名称" required>
          <ElInput v-model="rpForm.name" placeholder="如：首付款/验收款" />
        </ElFormItem>
        <ElFormItem label="关联合同">
          <ElSelect v-model="rpForm.contract_id" clearable filterable class="w-full" placeholder="可选">
            <ElOption
              v-for="c in contracts"
              :key="c.id"
              :label="`${c.number} ${c.name}`"
              :value="c.id!"
            />
          </ElSelect>
        </ElFormItem>
        <ElFormItem label="销售订单号">
          <ElInput v-model="rpForm.sales_order_number" placeholder="可选，关联销售订单" />
        </ElFormItem>
        <ElFormItem label="计划收款日">
          <ElDatePicker v-model="rpForm.plan_date" value-format="YYYY-MM-DD" class="w-full" />
        </ElFormItem>
        <ElFormItem label="计划金额">
          <ElInputNumber v-model="rpForm.plan_amount" :min="0" :precision="2" class="w-full" />
        </ElFormItem>
        <ElFormItem label="已收金额">
          <ElInputNumber v-model="rpForm.received_amount" :min="0" :precision="2" class="w-full" />
        </ElFormItem>
        <ElFormItem label="状态">
          <ElSelect v-model="rpForm.status" class="w-full">
            <ElOption label="待收" value="pending" />
            <ElOption label="部分收款" value="partial" />
            <ElOption label="已收齐" value="received" />
            <ElOption label="已取消" value="cancelled" />
          </ElSelect>
        </ElFormItem>
        <ElFormItem label="备注">
          <ElInput v-model="rpForm.remark" />
        </ElFormItem>
      </ElForm>
      <template #footer>
        <ElButton @click="rpDlg = false">取消</ElButton>
        <ElButton type="primary" @click="submitReceiptPlan">确定</ElButton>
      </template>
    </ElDialog>

    <ElDialog v-model="rcDlg" title="新建收入确认" width="480px">
      <ElForm label-width="108px">
        <ElFormItem label="关联合同" required>
          <ElSelect
            v-model="rcForm.contract_id"
            class="w-full"
            filterable
            placeholder="请选择履约中或已关闭合同"
            @change="(id) => { const row = contracts.find((item) => item.id === id); rcForm.contract_amount = row ? Number(row.amount || 0) : 0; }"
          >
            <ElOption
              v-for="contract in contracts.filter((c) => c.status === 'active' || c.status === 'closed')"
              :key="contract.id"
              :label="`${contract.number} · ${contract.name}`"
              :value="contract.id!"
            />
          </ElSelect>
        </ElFormItem>
        <ElFormItem label="确认方式">
          <ElSelect v-model="rcForm.method" class="w-full">
            <ElOption label="手工金额" value="manual" />
            <ElOption label="完工百分比" value="percent" />
            <ElOption label="里程碑" value="milestone" />
          </ElSelect>
        </ElFormItem>
        <ElFormItem v-if="rcForm.method === 'milestone'" label="里程碑" required>
          <ElSelect v-model="rcForm.milestone_id" class="w-full" clearable>
            <ElOption
              v-for="m in milestones"
              :key="m.id"
              :label="m.name"
              :value="m.id!"
            />
          </ElSelect>
        </ElFormItem>
        <ElFormItem label="确认日期" required>
          <ElDatePicker v-model="rcForm.confirm_date" value-format="YYYY-MM-DD" class="w-full" />
        </ElFormItem>
        <ElFormItem v-if="rcForm.method === 'percent'" label="完工进度%">
          <ElInputNumber
            v-model="rcForm.progress_pct"
            :min="0"
            :max="100"
            :precision="2"
            class="w-full"
          />
        </ElFormItem>
        <ElFormItem
          v-if="rcForm.method !== 'manual'"
          label="合同总额"
        >
          <ElInputNumber
            v-model="rcForm.contract_amount"
            :min="0"
            :precision="2"
            class="w-full"
          />
        </ElFormItem>
        <ElFormItem label="确认金额">
          <ElInputNumber v-model="rcForm.amount" :min="0" :precision="2" class="w-full" />
          <div v-if="rcForm.method !== 'manual'" class="mt-1 text-xs text-gray-400">
            百分比/里程碑可留空金额，由后端按合同口径计算
          </div>
        </ElFormItem>
        <ElFormItem label="立即入账">
          <ElSwitch v-model="rcForm.auto_post" />
        </ElFormItem>
        <ElFormItem label="备注">
          <ElInput v-model="rcForm.remark" />
        </ElFormItem>
      </ElForm>
      <template #footer>
        <ElButton @click="rcDlg = false">取消</ElButton>
        <ElButton type="primary" @click="submitRevenueConfirm">确定</ElButton>
      </template>
    </ElDialog>
  </Page>
</template>
