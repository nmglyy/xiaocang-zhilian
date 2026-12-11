<script setup lang="ts">
import type {
  Workflow,
  WorkflowBusinessBinding,
  WorkflowCreate,
} from '#/api/workflow/simple';

import { computed, h, ref } from 'vue';

import { Page } from '@vben/common-ui';
import { Plus, Trash2 } from '@vben/icons';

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
  ElSwitch,
  ElTag,
} from 'element-plus';

import {
  createWorkflow,
  createWorkflowBusinessBinding,
  deleteWorkflow,
  deleteWorkflowBusinessBinding,
  listWorkflowBusinessBindings,
  listWorkflows,
  updateWorkflow,
  updateWorkflowBusinessBinding,
} from '#/api/workflow/simple';
import { useZqTable } from '#/components/zq-table';

import WorkflowConfigDrawer from './modules/workflow-config-drawer.vue';

defineOptions({ name: 'WorkflowList' });

const formVisible = ref(false);
const saving = ref(false);
const formRef = ref();
const drawerRef = ref<InstanceType<typeof WorkflowConfigDrawer>>();
const editingId = ref('');
const editingBindingId = ref('');

const isEdit = computed(() => !!editingId.value);
const dialogTitle = computed(() => (isEdit.value ? '编辑工作流' : '新建工作流'));

const businessTypeOptions = [
  { label: '采购订单', value: 'purchase_order' },
  { label: '采购入库单', value: 'purchase_in' },
  { label: '采购退货单', value: 'purchase_return' },
  { label: '销售订单', value: 'sales_order' },
  { label: '销售出库单', value: 'sales_out' },
  { label: '销售退货单', value: 'sales_return' },
  { label: '其他入库单', value: 'stock_in' },
  { label: '其他出库单', value: 'stock_out' },
  { label: '调拨单', value: 'stock_transfer' },
  { label: '盘点单', value: 'stock_check' },
  { label: '付款单', value: 'payment' },
  { label: '收款单', value: 'receipt' },
  { label: '收支记录', value: 'charge' },
  { label: '项目预算调整', value: 'project_budget_adjustment' },
  { label: '项目结项申请', value: 'project_close' },
];

type FormModel = WorkflowCreate & {
  business_type: string;
  binding_enabled: boolean;
  binding_priority: number;
  binding_remark: string;
};

const form = ref<FormModel>({
  name: '',
  description: '',
  notices: '',
  view_permission_check: true,
  limit_expression: '{}',
  display_form_str: '[]',
  title_template: '你有一个待办工单:{title}',
  content_template: '标题:{title}, 创建时间:{gmt_created}',
  business_type: '',
  binding_enabled: true,
  binding_priority: 100,
  binding_remark: '',
});

const rules = {
  name: [{ required: true, message: '请输入名称', trigger: 'blur' }],
};

const [Grid, gridApi] = useZqTable({
  gridOptions: {
    columns: [
      {
        key: 'name',
        title: '流程名称',
        minWidth: 180,
      },
      {
        key: 'description',
        title: '流程描述',
        minWidth: 240,
      },
      {
        key: 'view_permission_check',
        title: '查看校验',
        width: 110,
        align: 'center',
        cellRenderer: ({ row, rowData }: any) => {
          const currentRow = row || rowData;
          if (!currentRow) {
            return '-';
          }
          return h(
            ElTag,
            {
              type: currentRow.view_permission_check ? 'success' : 'info',
              size: 'small',
            },
            () => (currentRow.view_permission_check ? '开启' : '关闭'),
          );
        },
      },
      {
        key: 'actions',
        title: '操作',
        width: 200,
        fixed: 'right' as any,
        align: 'center',
        slots: { default: 'cell-actions' },
      },
    ],
    border: true,
    stripe: true,
    pagerConfig: {
      enabled: true,
      pageSize: 20,
    },
    proxyConfig: {
      autoLoad: true,
      ajax: {
        query: async (params: any) => {
          const res = await listWorkflows({
            page: params.page.currentPage,
            pageSize: params.page.pageSize,
            name: params.form?.name,
          });
          return {
            items: res.items,
            total: res.total,
          };
        },
      },
    },
    toolbarConfig: {
      search: true,
      refresh: true,
      zoom: true,
      custom: true,
    },
  },
  formOptions: {
    schema: [
      {
        fieldName: 'name',
        label: '流程名称',
        component: 'Input',
        componentProps: {
          placeholder: '请输入流程名称',
        },
      },
    ],
    showCollapseButton: false,
    submitOnChange: false,
  },
});

function resetForm() {
  editingId.value = '';
  editingBindingId.value = '';
  form.value = {
    name: '',
    description: '',
    notices: '',
    view_permission_check: true,
    limit_expression: '{}',
    display_form_str: '[]',
    title_template: '你有一个待办工单:{title}',
    content_template: '标题:{title}, 创建时间:{gmt_created}',
    business_type: '',
    binding_enabled: true,
    binding_priority: 100,
    binding_remark: '',
  };
}

function openCreate() {
  resetForm();
  formVisible.value = true;
}

async function openEdit(row: Workflow) {
  resetForm();
  editingId.value = row.id;
  form.value = {
    name: row.name || '',
    description: row.description || '',
    notices: (row as any).notices || '',
    view_permission_check: row.view_permission_check ?? true,
    limit_expression: row.limit_expression || '{}',
    display_form_str: row.display_form_str || '[]',
    title_template: row.title_template || '你有一个待办工单:{title}',
    content_template:
      row.content_template || '标题:{title}, 创建时间:{gmt_created}',
    business_type: '',
    binding_enabled: true,
    binding_priority: 100,
    binding_remark: '',
  };

  try {
    const bindings = (await listWorkflowBusinessBindings({
      workflow_id: row.id,
    })) as WorkflowBusinessBinding[];
    const first = bindings?.[0];
    if (first) {
      editingBindingId.value = first.id;
      form.value.business_type = first.business_type;
      form.value.binding_enabled = first.enabled;
      form.value.binding_priority = first.priority;
      form.value.binding_remark = first.remark || '';
    }
  } catch {
    // ignore binding load failure
  }

  formVisible.value = true;
}

function openConfig(row?: Workflow) {
  if (row) {
    drawerRef.value?.open(row);
  }
}

async function handleDelete(row: Workflow) {
  try {
    await ElMessageBox.confirm(
      `确定删除工作流“${row.name}”吗？删除后将无法恢复。`,
      '删除工作流',
      {
        confirmButtonText: '确定',
        cancelButtonText: '取消',
        type: 'warning',
      },
    );
    await deleteWorkflow(row.id);
    ElMessage.success('工作流删除成功');
    gridApi.reload();
  } catch {
    // ignore cancel
  }
}

async function syncBusinessBinding(workflowId: string) {
  const payload = {
    workflow_id: workflowId,
    business_type: form.value.business_type,
    enabled: form.value.binding_enabled,
    priority: form.value.binding_priority,
    remark: form.value.binding_remark,
  };

  if (!form.value.business_type) {
    if (editingBindingId.value) {
      await deleteWorkflowBusinessBinding(editingBindingId.value);
      editingBindingId.value = '';
    }
    return;
  }

  if (editingBindingId.value) {
    await updateWorkflowBusinessBinding(editingBindingId.value, payload);
  } else {
    const created = (await createWorkflowBusinessBinding(
      payload,
    )) as WorkflowBusinessBinding;
    editingBindingId.value = created.id;
  }
}

async function submitForm() {
  try {
    saving.value = true;
    await formRef.value?.validate();
    const basePayload: WorkflowCreate = {
      name: form.value.name,
      description: form.value.description,
      notices: form.value.notices,
      view_permission_check: form.value.view_permission_check,
      limit_expression: form.value.limit_expression,
      display_form_str: form.value.display_form_str,
      title_template: form.value.title_template,
      content_template: form.value.content_template,
    };

    if (isEdit.value) {
      const updated = (await updateWorkflow(
        editingId.value,
        basePayload,
      )) as Workflow;
      await syncBusinessBinding(updated.id);
      ElMessage.success('工作流已更新');
      formVisible.value = false;
      resetForm();
      gridApi.reload();
      return;
    }

    const created = (await createWorkflow(basePayload)) as Workflow;
    await syncBusinessBinding(created.id);
    ElMessage.success('工作流创建成功');
    formVisible.value = false;
    resetForm();
    gridApi.reload();
    drawerRef.value?.open(created);
  } finally {
    saving.value = false;
  }
}
</script>

<template>
  <Page auto-content-height>
    <Grid>
      <template #toolbar-actions>
        <ElButton type="primary" :icon="Plus" @click="openCreate">
          新建工作流
        </ElButton>
      </template>

      <template #cell-actions="{ row }">
        <div class="flex items-center justify-center gap-2">
          <ElButton link type="primary" @click="openEdit(row)">编辑</ElButton>
          <ElButton link type="primary" @click="openConfig(row)">
            可视化
          </ElButton>
          <ElButton
            link
            type="danger"
            :icon="Trash2"
            @click="handleDelete(row)"
          >
            删除
          </ElButton>
        </div>
      </template>
    </Grid>

    <ElDialog
      v-model="formVisible"
      :title="dialogTitle"
      width="560px"
      @closed="resetForm"
    >
      <ElForm
        ref="formRef"
        :model="form"
        :rules="rules"
        label-width="110px"
      >
        <ElFormItem label="名称" prop="name">
          <ElInput v-model="form.name" placeholder="例如：采购审批" />
        </ElFormItem>
        <ElFormItem label="描述">
          <ElInput v-model="form.description" placeholder="流程说明" />
        </ElFormItem>
        <ElFormItem label="业务绑定">
          <ElSelect
            v-model="form.business_type"
            clearable
            placeholder="可选，绑定到业务单据"
            style="width: 100%"
          >
            <ElOption
              v-for="item in businessTypeOptions"
              :key="item.value"
              :label="item.label"
              :value="item.value"
            />
          </ElSelect>
        </ElFormItem>
        <template v-if="form.business_type">
          <ElFormItem label="启用绑定">
            <ElSwitch v-model="form.binding_enabled" />
          </ElFormItem>
          <ElFormItem label="绑定优先级">
            <ElInputNumber v-model="form.binding_priority" :min="1" />
          </ElFormItem>
          <ElFormItem label="绑定备注">
            <ElInput
              v-model="form.binding_remark"
              placeholder="例如：默认采购审批流程"
            />
          </ElFormItem>
        </template>
        <ElFormItem label="查看校验">
          <ElSwitch v-model="form.view_permission_check" />
        </ElFormItem>
        <ElFormItem label="标题模板">
          <ElInput v-model="form.title_template" />
        </ElFormItem>
        <ElFormItem label="内容模板">
          <ElInput v-model="form.content_template" type="textarea" />
        </ElFormItem>
      </ElForm>
      <template #footer>
        <ElButton @click="formVisible = false">取消</ElButton>
        <ElButton type="primary" :loading="saving" @click="submitForm">
          {{ isEdit ? '保存' : '创建并配置' }}
        </ElButton>
      </template>
    </ElDialog>

    <WorkflowConfigDrawer ref="drawerRef" />
  </Page>
</template>
