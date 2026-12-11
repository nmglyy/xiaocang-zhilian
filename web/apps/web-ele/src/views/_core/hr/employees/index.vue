<script lang="ts" setup>
import type { HrEmployee } from '#/api/core/hr-employee';

import { onMounted, reactive, ref } from 'vue';

import { Page } from '@vben/common-ui';

import {
  ElButton,
  ElCard,
  ElDialog,
  ElForm,
  ElFormItem,
  ElInput,
  ElInputNumber,
  ElMessage,
  ElMessageBox,
  ElOption,
  ElSelect,
  ElSwitch,
  ElTable,
  ElTableColumn,
  ElTag,
} from 'element-plus';

import {
  createHrEmployeeApi,
  deleteHrEmployeeApi,
  getHrEmployeeListApi,
  syncHrEmployeesFromOaApi,
  updateHrEmployeeApi,
} from '#/api/core/hr-employee';

defineOptions({ name: 'HrEmployee' });

const loading = ref(false);
const rows = ref<HrEmployee[]>([]);
const total = ref(0);
const keyword = ref('');
const statusFilter = ref<string>();
const page = ref(1);
const pageSize = ref(20);
const dlg = ref(false);
const editingId = ref<string | null>(null);
const form = reactive({
  code: '',
  name: '',
  status: 'active',
  grade_code: '',
  grade_name: '',
  hourly_rate: 0,
  can_timesheet: true,
  mobile: '',
  remark: '',
});

const statusLabel: Record<string, string> = {
  active: '在职',
  probation: '试用',
  left: '离职',
};

async function load() {
  loading.value = true;
  try {
    const res = await getHrEmployeeListApi({
      page: page.value,
      pageSize: pageSize.value,
      keyword: keyword.value || undefined,
      status: statusFilter.value || undefined,
    });
    rows.value = res.items || [];
    total.value = res.total || 0;
  } catch {
    ElMessage.error('加载员工失败');
  } finally {
    loading.value = false;
  }
}

function openCreate() {
  editingId.value = null;
  Object.assign(form, {
    code: '',
    name: '',
    status: 'active',
    grade_code: '',
    grade_name: '',
    hourly_rate: 0,
    can_timesheet: true,
    mobile: '',
    remark: '',
  });
  dlg.value = true;
}

function openEdit(row: HrEmployee) {
  editingId.value = row.id || null;
  Object.assign(form, {
    code: row.code || '',
    name: row.name || '',
    status: row.status || 'active',
    grade_code: row.grade_code || '',
    grade_name: row.grade_name || '',
    hourly_rate: Number(row.hourly_rate || 0),
    can_timesheet: row.can_timesheet !== false,
    mobile: row.mobile || '',
    remark: row.remark || '',
  });
  dlg.value = true;
}

async function submit() {
  if (!form.name.trim()) {
    ElMessage.warning('请填写姓名');
    return;
  }
  const payload = {
    code: form.code || undefined,
    name: form.name.trim(),
    status: form.status,
    grade_code: form.grade_code,
    grade_name: form.grade_name,
    hourly_rate: form.hourly_rate,
    can_timesheet: form.can_timesheet,
    mobile: form.mobile,
    remark: form.remark || null,
  };
  try {
    if (editingId.value) {
      await updateHrEmployeeApi(editingId.value, payload);
      ElMessage.success('已更新');
    } else {
      await createHrEmployeeApi(payload);
      ElMessage.success('已创建');
    }
    dlg.value = false;
    await load();
  } catch {
    ElMessage.error('保存失败');
  }
}

async function onDelete(row: HrEmployee) {
  await ElMessageBox.confirm(`确定删除员工「${row.name}」？`, '提示', {
    type: 'warning',
  });
  await deleteHrEmployeeApi(String(row.id));
  ElMessage.success('已删除');
  await load();
}

const oaDlg = ref(false);
const oaProvider = ref<'wecom' | 'dingtalk' | 'both'>('both');
const oaSyncing = ref(false);

async function runOaSync(dryRun: boolean) {
  oaSyncing.value = true;
  try {
    const r = await syncHrEmployeesFromOaApi({
      provider: oaProvider.value,
      update_existing: true,
      dry_run: dryRun,
    });
    ElMessage.success(
      `${dryRun ? '预览' : '同步'}完成：扫描 ${r.scanned}，新建 ${r.created}，更新 ${r.updated}，跳过 ${r.skipped}`,
    );
    if (!dryRun) {
      oaDlg.value = false;
      await load();
    }
  } catch {
    ElMessage.error(dryRun ? '预览失败' : '同步失败');
  } finally {
    oaSyncing.value = false;
  }
}

onMounted(load);
</script>

<template>
  <Page auto-content-height>
    <ElCard shadow="never" class="mb-3">
      <div class="flex flex-wrap items-center gap-3">
        <ElInput
          v-model="keyword"
          clearable
          placeholder="工号/姓名"
          style="width: 160px"
          @keyup.enter="load"
        />
        <ElSelect v-model="statusFilter" clearable placeholder="状态" style="width: 120px">
          <ElOption label="在职" value="active" />
          <ElOption label="试用" value="probation" />
          <ElOption label="离职" value="left" />
        </ElSelect>
        <ElButton type="primary" @click="load">查询</ElButton>
        <ElButton type="success" @click="openCreate">新建</ElButton>
        <ElButton @click="oaDlg = true">企微/钉钉同步</ElButton>
      </div>
    </ElCard>
    <ElCard shadow="never">
      <ElTable v-loading="loading" :data="rows" border>
        <ElTableColumn prop="code" label="工号" width="110" />
        <ElTableColumn prop="name" label="姓名" width="120" />
        <ElTableColumn label="状态" width="90">
          <template #default="{ row }">
            <ElTag :type="row.status === 'left' ? 'info' : 'success'" size="small">
              {{ statusLabel[row.status] || row.status }}
            </ElTag>
          </template>
        </ElTableColumn>
        <ElTableColumn prop="grade_name" label="职级" width="120" />
        <ElTableColumn label="小时费率" width="110" align="right">
          <template #default="{ row }">
            {{ Number(row.hourly_rate || 0).toFixed(2) }}
          </template>
        </ElTableColumn>
        <ElTableColumn label="可报工" width="80" align="center">
          <template #default="{ row }">
            {{ row.can_timesheet === false ? '否' : '是' }}
          </template>
        </ElTableColumn>
        <ElTableColumn prop="dept_name" label="部门" min-width="120" />
        <ElTableColumn prop="mobile" label="手机" width="130" />
        <ElTableColumn label="操作" width="140" fixed="right">
          <template #default="{ row }">
            <ElButton link type="primary" @click="openEdit(row)">编辑</ElButton>
            <ElButton link type="danger" @click="onDelete(row)">删除</ElButton>
          </template>
        </ElTableColumn>
      </ElTable>
      <div class="mt-3 text-sm text-gray-500">共 {{ total }} 条</div>
    </ElCard>

    <ElDialog
      v-model="dlg"
      :title="editingId ? '编辑员工' : '新建员工'"
      width="520px"
      destroy-on-close
    >
      <ElForm label-width="96px">
        <ElFormItem label="工号">
          <ElInput v-model="form.code" placeholder="留空自动生成" />
        </ElFormItem>
        <ElFormItem label="姓名" required>
          <ElInput v-model="form.name" />
        </ElFormItem>
        <ElFormItem label="状态">
          <ElSelect v-model="form.status" class="w-full">
            <ElOption label="在职" value="active" />
            <ElOption label="试用" value="probation" />
            <ElOption label="离职" value="left" />
          </ElSelect>
        </ElFormItem>
        <ElFormItem label="职级编码">
          <ElInput v-model="form.grade_code" />
        </ElFormItem>
        <ElFormItem label="职级名称">
          <ElInput v-model="form.grade_name" />
        </ElFormItem>
        <ElFormItem label="小时费率">
          <ElInputNumber v-model="form.hourly_rate" :min="0" :precision="2" class="w-full" />
        </ElFormItem>
        <ElFormItem label="允许报工">
          <ElSwitch v-model="form.can_timesheet" />
        </ElFormItem>
        <ElFormItem label="手机">
          <ElInput v-model="form.mobile" />
        </ElFormItem>
        <ElFormItem label="备注">
          <ElInput v-model="form.remark" type="textarea" :rows="2" />
        </ElFormItem>
      </ElForm>
      <template #footer>
        <ElButton @click="dlg = false">取消</ElButton>
        <ElButton type="primary" @click="submit">保存</ElButton>
      </template>
    </ElDialog>

    <ElDialog v-model="oaDlg" title="从企微/钉钉账号生成员工" width="480px">
      <p class="mb-3 text-sm text-gray-500">
        使用组织同步已写入的企微/钉钉账号，生成或对齐员工档案（不重复拉通讯录）。
      </p>
      <ElForm label-width="96px">
        <ElFormItem label="来源">
          <ElSelect v-model="oaProvider" class="w-full">
            <ElOption label="企微 + 钉钉" value="both" />
            <ElOption label="仅企微" value="wecom" />
            <ElOption label="仅钉钉" value="dingtalk" />
          </ElSelect>
        </ElFormItem>
      </ElForm>
      <template #footer>
        <ElButton :loading="oaSyncing" @click="runOaSync(true)">预览</ElButton>
        <ElButton type="primary" :loading="oaSyncing" @click="runOaSync(false)">
          同步
        </ElButton>
      </template>
    </ElDialog>
  </Page>
</template>
