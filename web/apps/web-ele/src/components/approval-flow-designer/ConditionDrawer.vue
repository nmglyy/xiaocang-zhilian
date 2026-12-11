<script lang="ts" setup>
import type { FlowNode } from './types';

import { computed, reactive, watch } from 'vue';

import { ElButton, ElDialog, ElForm, ElFormItem, ElInput } from 'element-plus';

const props = defineProps<{
  modelValue: boolean;
  node: FlowNode | null;
}>();

const emit = defineEmits<{
  'update:modelValue': [value: boolean];
  save: [patch: Partial<FlowNode>];
}>();

const form = reactive({
  nodeName: '',
  conditionExpression: '',
});

watch(
  () => [props.node, props.modelValue] as const,
  ([n, open]) => {
    if (!n || !open) return;
    form.nodeName = n.nodeName;
    form.conditionExpression = n.conditionExpression || '';
  },
  { immediate: true },
);

const visible = computed({
  get: () => props.modelValue,
  set: (v) => emit('update:modelValue', v),
});

function handleSave() {
  emit('save', {
    nodeName: form.nodeName.trim() || '条件',
    conditionExpression: form.conditionExpression.trim(),
    error: false,
  });
  visible.value = false;
}
</script>

<template>
  <ElDialog
    v-model="visible"
    title="条件设置"
    width="520px"
    append-to-body
    destroy-on-close
    align-center
  >
    <ElForm v-if="node" label-width="100px">
      <ElFormItem label="条件名称">
        <ElInput v-model="form.nodeName" maxlength="32" placeholder="例如：金额大于1万" />
      </ElFormItem>
      <ElFormItem label="条件表达式">
        <ElInput
          v-model="form.conditionExpression"
          type="textarea"
          :rows="4"
          placeholder="留空表示默认分支。示例：{amount} > 10000"
        />
      </ElFormItem>
      <div style="margin-left: 100px; color: #909399; font-size: 12px; line-height: 1.7">
        使用单据字段占位，如 <code>{amount}</code>、<code>{days}</code>。<br />
        最后一个分支建议留空作为「默认/其他」。
      </div>
    </ElForm>
    <template #footer>
      <ElButton @click="visible = false">取消</ElButton>
      <ElButton type="primary" @click="handleSave">确定</ElButton>
    </template>
  </ElDialog>
</template>
