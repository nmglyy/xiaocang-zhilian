<script lang="ts" setup>
import { ref } from 'vue';

import { ElPopover } from 'element-plus';

defineProps<{
  disabled?: boolean;
}>();

const emit = defineEmits<{
  addApprover: [];
  addRoute: [];
}>();

const visible = ref(false);

function pick(kind: 'approver' | 'route') {
  visible.value = false;
  if (kind === 'approver') emit('addApprover');
  else emit('addRoute');
}
</script>

<template>
  <div class="afd-add-box">
    <el-popover
      v-if="!disabled"
      v-model:visible="visible"
      placement="right"
      :width="168"
      trigger="click"
    >
      <template #reference>
        <button class="afd-add-btn" type="button" title="添加节点">+</button>
      </template>
      <div class="afd-add-menu">
        <button type="button" class="afd-add-menu__item" @click="pick('approver')">
          <span class="dot approver" />
          审批人
        </button>
        <button type="button" class="afd-add-menu__item" @click="pick('route')">
          <span class="dot condition" />
          条件分支
        </button>
      </div>
    </el-popover>
    <span v-else class="afd-add-btn" style="visibility: hidden">+</span>
  </div>
</template>

<style scoped>
.afd-add-menu {
  display: flex;
  flex-direction: column;
  gap: 4px;
}
.afd-add-menu__item {
  display: flex;
  align-items: center;
  gap: 8px;
  width: 100%;
  padding: 8px 10px;
  border: none;
  border-radius: 6px;
  background: transparent;
  color: #303133;
  font-size: 13px;
  cursor: pointer;
  text-align: left;
}
.afd-add-menu__item:hover {
  background: #f2f3f5;
}
.dot {
  width: 8px;
  height: 8px;
  border-radius: 50%;
}
.dot.approver {
  background: #ff943e;
}
.dot.condition {
  background: #15bc83;
}
</style>
