<script lang="ts" setup>
import type { OrgDeptNode } from '#/api/core/org-chart';

import { ElTag } from 'element-plus';

import { UserAvatar } from '#/components/user-avatar';

defineOptions({
  name: 'DeptOrgNode',
});

defineProps<{
  node: OrgDeptNode;
}>();
</script>

<template>
  <div class="dept-org-node">
    <div class="dept-card">
      <div class="dept-head">
        <div class="dept-name">{{ node.name }}</div>
        <ElTag size="small" round type="info">{{ node.member_count }}人</ElTag>
      </div>
      <div v-if="node.members.length" class="member-list">
        <div v-for="member in node.members" :key="member.id" class="member">
          <UserAvatar
            :user-id="member.id"
            :name="member.name || member.username"
            :avatar="member.avatar"
            :size="36"
            :font-size="14"
            :shadow="false"
            :show-popover="true"
            :auto-load="false"
          />
          <div class="member-text">
            <div class="member-name">
              {{ member.name || member.username }}
              <ElTag v-if="member.is_lead" size="small" type="warning" effect="plain">
                负责人
              </ElTag>
            </div>
            <div v-if="member.post_name" class="member-post">
              {{ member.post_name }}
            </div>
          </div>
        </div>
      </div>
      <div v-else class="member-empty">暂无成员</div>
    </div>

    <div v-if="node.children.length" class="dept-children-wrap">
      <div class="connector-down"></div>
      <div class="dept-children">
        <div
          v-for="child in node.children"
          :key="child.id"
          class="dept-branch"
        >
          <DeptOrgNode :node="child" />
        </div>
      </div>
    </div>
  </div>
</template>

<style lang="scss" scoped>
.dept-org-node {
  display: flex;
  flex-direction: column;
  align-items: center;
}

.dept-card {
  min-width: 220px;
  max-width: 360px;
  padding: 12px;
  background: var(--el-bg-color);
  border: 1px solid var(--el-border-color-lighter);
  border-radius: 12px;
  box-shadow: 0 2px 8px rgb(0 0 0 / 4%);
}

.dept-head {
  display: flex;
  gap: 8px;
  align-items: center;
  justify-content: space-between;
  margin-bottom: 10px;
}

.dept-name {
  font-size: 15px;
  font-weight: 600;
  color: var(--el-text-color-primary);
}

.member-list {
  display: flex;
  flex-direction: column;
  gap: 8px;
}

.member {
  display: flex;
  gap: 8px;
  align-items: center;
  padding: 6px 8px;
  background: var(--el-fill-color-lighter);
  border-radius: 8px;
}

.member-text {
  min-width: 0;
}

.member-name {
  display: flex;
  gap: 6px;
  align-items: center;
  font-size: 13px;
  font-weight: 500;
  color: var(--el-text-color-primary);
}

.member-post {
  font-size: 12px;
  color: var(--el-text-color-secondary);
}

.member-empty {
  font-size: 12px;
  color: var(--el-text-color-placeholder);
}

.dept-children-wrap {
  display: flex;
  flex-direction: column;
  align-items: center;
  width: 100%;
}

.connector-down {
  width: 2px;
  height: 24px;
  background: var(--el-border-color);
}

.dept-children {
  display: flex;
  align-items: flex-start;
  justify-content: center;
}

.dept-branch {
  position: relative;
  display: flex;
  flex-direction: column;
  align-items: center;
  padding: 24px 16px 0;

  &::before {
    position: absolute;
    top: 0;
    left: 50%;
    width: 2px;
    height: 24px;
    content: '';
    background: var(--el-border-color);
    transform: translateX(-50%);
  }

  &::after {
    position: absolute;
    top: 0;
    right: 0;
    left: 0;
    height: 2px;
    content: '';
    background: var(--el-border-color);
  }

  &:first-child::after {
    left: 50%;
  }

  &:last-child::after {
    right: 50%;
  }

  &:only-child::after {
    display: none;
  }
}
</style>
