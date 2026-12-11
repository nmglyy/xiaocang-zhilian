<script lang="ts" setup>
import type { FlowNode, RoleOption, UserOption } from './types';

import { computed, reactive, watch } from 'vue';

import {
  ElButton,
  ElDialog,
  ElForm,
  ElFormItem,
  ElInput,
  ElInputNumber,
  ElOption,
  ElSelect,
  ElSwitch,
} from 'element-plus';

const props = defineProps<{
  modelValue: boolean;
  node: FlowNode | null;
  roleOptions: RoleOption[];
  userOptions: UserOption[];
}>();

const emit = defineEmits<{
  'update:modelValue': [value: boolean];
  save: [patch: Partial<FlowNode>];
}>();

const form = reactive({
  nodeName: '',
  approvalMode: 1,
  approverTypeId: 1,
  approvers: '',
  passCondition: 100,
  allowTransfer: true,
  transferScope: '',
});

watch(
  () => [props.node, props.modelValue] as const,
  ([n, open]) => {
    if (!n || !open) return;
    form.nodeName = n.nodeName;
    form.approvalMode = n.approvalMode;
    form.approverTypeId = n.approverTypeId;
    form.approvers = n.approvers;
    form.passCondition = n.passCondition;
    form.allowTransfer = n.allowTransfer;
    form.transferScope = n.transferScope;
  },
  { immediate: true },
);

const visible = computed({
  get: () => props.modelValue,
  set: (v) => emit('update:modelValue', v),
});

const isStart = computed(() => props.node?.type === 'start');
const isUserType = computed(() => [1, 2].includes(form.approverTypeId));
const isRoleType = computed(() => form.approverTypeId === 4);
const autoApproverHint = computed(() => {
  if (form.approverTypeId === 5) return '系统自动取上一级部门经理';
  if (form.approverTypeId === 7) return '系统自动取发起人本级部门负责人';
  if (form.approverTypeId === 6) return '系统自动取发起人';
  return '系统自动解析';
});

const selectedUsers = computed({
  get: () =>
    form.approvers
      .split(',')
      .map((s) => s.trim())
      .filter(Boolean),
  set: (v: string[]) => {
    form.approvers = v.join(',');
  },
});

const selectedRoles = computed({
  get: () =>
    form.approvers
      .split(',')
      .map((s) => s.trim())
      .filter(Boolean),
  set: (v: string[]) => {
    form.approvers = v.join(',');
  },
});

const selectedTransfer = computed({
  get: () =>
    form.transferScope
      .split(',')
      .map((s) => s.trim())
      .filter(Boolean),
  set: (v: string[]) => {
    form.transferScope = v.join(',');
  },
});

function onTypeChange(value: number) {
  if (value === 4 || [5, 6, 7].includes(value)) {
    form.approvers = '';
  }
}

function handleSave() {
  emit('save', {
    nodeName: form.nodeName.trim() || (isStart.value ? '发起人' : '审批人'),
    approvalMode: form.approvalMode,
    approverTypeId: form.approverTypeId,
    approvers: form.approvers,
    passCondition: form.passCondition,
    allowTransfer: form.allowTransfer,
    transferScope: form.transferScope,
    error: false,
  });
  visible.value = false;
}
</script>

<template>
  <ElDialog
    v-model="visible"
    :title="isStart ? '发起人' : '审批人设置'"
    width="480px"
    append-to-body
    destroy-on-close
    align-center
  >
    <ElForm v-if="node" label-width="100px">
      <ElFormItem label="节点名称">
        <ElInput v-model="form.nodeName" maxlength="32" />
      </ElFormItem>

      <template v-if="!isStart">
        <ElFormItem label="审批方式">
          <ElSelect v-model="form.approvalMode" style="width: 100%">
            <ElOption :value="1" label="串行审批" />
            <ElOption :value="2" label="并行审批" />
          </ElSelect>
        </ElFormItem>
        <ElFormItem label="审批人类型">
          <ElSelect
            v-model="form.approverTypeId"
            style="width: 100%"
            @change="onTypeChange"
          >
            <ElOption :value="1" label="指定用户" />
            <ElOption :value="4" label="指定角色" />
            <ElOption :value="7" label="本级部门负责人" />
            <ElOption :value="5" label="上一级部门经理" />
            <ElOption :value="6" label="发起人" />
          </ElSelect>
        </ElFormItem>
        <ElFormItem label="审批人">
          <ElSelect
            v-if="isUserType"
            v-model="selectedUsers"
            multiple
            filterable
            collapse-tags
            collapse-tags-tooltip
            placeholder="请选择审批用户"
            style="width: 100%"
          >
            <ElOption
              v-for="user in userOptions"
              :key="user.username"
              :label="user.name"
              :value="user.username"
            />
          </ElSelect>
          <ElSelect
            v-else-if="isRoleType"
            v-model="selectedRoles"
            multiple
            filterable
            collapse-tags
            collapse-tags-tooltip
            placeholder="请选择审批角色"
            style="width: 100%"
          >
            <ElOption
              v-for="role in roleOptions"
              :key="role.id"
              :label="role.name"
              :value="role.id"
            />
          </ElSelect>
          <ElInput
            v-else
            :model-value="autoApproverHint"
            disabled
          />
        </ElFormItem>
        <ElFormItem v-if="form.approvalMode === 2" label="通过条件">
          <ElInputNumber v-model="form.passCondition" :min="1" :max="100" />
          <span style="margin-left: 8px; color: #909399; font-size: 12px">%</span>
        </ElFormItem>
        <ElFormItem label="允许转交">
          <ElSwitch v-model="form.allowTransfer" />
        </ElFormItem>
        <ElFormItem label="转交范围">
          <ElSelect
            v-model="selectedTransfer"
            multiple
            filterable
            collapse-tags
            collapse-tags-tooltip
            :disabled="!form.allowTransfer"
            placeholder="留空表示不限"
            style="width: 100%"
          >
            <ElOption
              v-for="user in userOptions"
              :key="user.username"
              :label="user.name"
              :value="user.username"
            />
          </ElSelect>
        </ElFormItem>
      </template>
      <template v-else>
        <ElFormItem label="说明">
          <div style="color: #909399; font-size: 13px; line-height: 1.6">
            发起节点由单据提交人触发，无需配置审批人。
          </div>
        </ElFormItem>
      </template>
    </ElForm>
    <template #footer>
      <ElButton @click="visible = false">取消</ElButton>
      <ElButton type="primary" @click="handleSave">确定</ElButton>
    </template>
  </ElDialog>
</template>
