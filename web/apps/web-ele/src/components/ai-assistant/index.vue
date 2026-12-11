<script lang="ts" setup>
import type { AiMessage, AiSession } from '#/api/core/ai';

import { computed, nextTick, ref, watch } from 'vue';

import {
  ElButton,
  ElDrawer,
  ElEmpty,
  ElInput,
  ElMessage,
  ElScrollbar,
  ElTag,
} from 'element-plus';

import { createAiSessionApi, postAiMessageApi } from '#/api/core/ai';
import { createCrmActivityApi } from '#/api/core/crm';

const props = withDefaults(
  defineProps<{
    modelValue: boolean;
    agentKey?: string;
    businessType?: string;
    businessId?: string;
    businessNumber?: string;
    clientId?: string;
    ticketId?: string;
    title?: string;
  }>(),
  {
    agentKey: 'purchase',
    businessType: '',
    businessId: '',
    businessNumber: '',
    clientId: '',
    ticketId: '',
    title: '业务助手',
  },
);

const emit = defineEmits<{
  'update:modelValue': [boolean];
  'draft-applied': [];
  'apply-approve-draft': [comment: string];
  'apply-reject-draft': [comment: string];
}>();

const visible = computed({
  get: () => props.modelValue,
  set: (v: boolean) => emit('update:modelValue', v),
});

const loading = ref(false);
const sending = ref(false);
const applying = ref(false);
const session = ref<AiSession | null>(null);
const messages = ref<AiMessage[]>([]);
const input = ref('');
const mode = ref('');
const scrollRef = ref<InstanceType<typeof ElScrollbar>>();

const isCrm = computed(() => props.agentKey === 'crm');
const isApproval = computed(() => props.agentKey === 'approval');

const contextLabel = computed(() => {
  if (props.businessNumber) return props.businessNumber;
  if (props.businessId) return props.businessId.slice(0, 8);
  return '未绑定业务对象';
});

const presets = computed(() => {
  if (isCrm.value) {
    return [
      { label: '客户摘要', q: '帮我总结这个客户的现状和风险' },
      { label: '跟进建议', q: '根据最近跟进，给一份下次跟进草稿' },
      { label: '未完工单', q: '这个客户还有哪些未关闭的工单？' },
    ];
  }
  if (isApproval.value) {
    return [
      { label: '风险核对', q: '帮我核对这张待审单据的风险点' },
      { label: '通过意见', q: '给我一份建议通过的审批意见草稿' },
      { label: '驳回意见', q: '如果要驳回，理由该怎么写？' },
    ];
  }
  return [
    { label: '审批卡点', q: '这张单现在什么状态？审批卡在谁？' },
    { label: '风险总结', q: '帮我总结这张采购单的风险点' },
    { label: '价格对比', q: '单价有没有明显高于近期均价？' },
  ];
});

const emptyHint = computed(() => {
  if (isCrm.value) return '问我客户现状、风险或下次跟进建议';
  if (isApproval.value) return '问我风险点或生成通过/驳回意见草稿';
  return '问我采购单状态、审批人或价格风险';
});

const placeholder = computed(() => {
  if (isCrm.value) return '例如：根据最近跟进，给我一份跟进草稿';
  if (isApproval.value) return '例如：这张单建议通过还是驳回？请给意见草稿';
  return '例如：这张单为什么一直待审核？';
});

async function ensureSession() {
  if (session.value?.id) return session.value;
  loading.value = true;
  try {
    const data = await createAiSessionApi({
      agent_key: props.agentKey,
      business_type: props.businessType,
      business_id: props.businessId,
      title: props.title,
      context: {
        business_id: props.businessId,
        business_number: props.businessNumber,
        business_type: props.businessType,
        client_id: props.clientId || undefined,
        ticket_id: props.ticketId || undefined,
      },
    });
    session.value = data;
    messages.value = data.messages || [];
    return data;
  } finally {
    loading.value = false;
  }
}

async function scrollToBottom() {
  await nextTick();
  const wrap = scrollRef.value?.$el?.querySelector('.el-scrollbar__wrap') as
    | HTMLElement
    | undefined;
  if (wrap) wrap.scrollTop = wrap.scrollHeight;
}

async function sendMessage(text?: string) {
  const content = (text ?? input.value).trim();
  if (!content || sending.value) return;
  sending.value = true;
  try {
    const s = await ensureSession();
    messages.value.push({
      id: `local-${Date.now()}`,
      role: 'user',
      content,
    });
    input.value = '';
    await scrollToBottom();
    const res = await postAiMessageApi(s.id, content);
    mode.value = res.mode || '';
    messages.value.push(res.reply);
    await scrollToBottom();
  } catch (error: any) {
    ElMessage.error(error?.message || '助手暂时不可用');
  } finally {
    sending.value = false;
  }
}

function askPreset(q: string) {
  void sendMessage(q);
}

async function applyDraft(msg: AiMessage) {
  const draft = msg.structured?.draft_follow_up;
  if (!draft?.related_id || !draft?.content) {
    ElMessage.warning('没有可写入的跟进草稿');
    return;
  }
  applying.value = true;
  try {
    await createCrmActivityApi({
      activity_type: draft.activity_type || 'follow',
      related_type: draft.related_type || 'client',
      related_id: draft.related_id,
      title: (draft.title || draft.content.slice(0, 64) || '跟进').slice(0, 64),
      content: draft.content,
      status: draft.status || 'done',
      channel: draft.channel || 'ai_draft',
      next_follow_at: draft.next_follow_at || undefined,
    });
    ElMessage.success('跟进已写入');
    emit('draft-applied');
  } catch (error: any) {
    ElMessage.error(error?.message || '写入跟进失败');
  } finally {
    applying.value = false;
  }
}

function applyApproveDraft(msg: AiMessage) {
  const comment = msg.structured?.draft_approval?.approve_comment || '';
  if (!comment) {
    ElMessage.warning('没有可用的通过意见草稿');
    return;
  }
  emit('apply-approve-draft', comment);
}

function applyRejectDraft(msg: AiMessage) {
  const comment = msg.structured?.draft_approval?.reject_comment || '';
  if (!comment) {
    ElMessage.warning('没有可用的驳回意见草稿');
    return;
  }
  emit('apply-reject-draft', comment);
}

watch(
  () => props.modelValue,
  async (open) => {
    if (!open) return;
    session.value = null;
    messages.value = [];
    mode.value = '';
    input.value = '';
    try {
      await ensureSession();
    } catch (error: any) {
      ElMessage.error(error?.message || '无法创建助手会话');
    }
  },
);
</script>

<template>
  <ElDrawer
    v-model="visible"
    :title="title"
    size="420px"
    append-to-body
    class="ai-assistant-drawer"
  >
    <div class="ai-assistant">
      <div class="ai-assistant__meta">
        <span>上下文：{{ contextLabel }}</span>
        <ElTag v-if="mode" size="small" type="info">
          {{ mode === 'offline' ? '离线分析' : '大模型' }}
        </ElTag>
      </div>

      <div class="ai-assistant__presets">
        <ElButton
          v-for="item in presets"
          :key="item.label"
          size="small"
          :disabled="sending || loading"
          @click="askPreset(item.q)"
        >
          {{ item.label }}
        </ElButton>
      </div>

      <ElScrollbar ref="scrollRef" class="ai-assistant__scroll">
        <div v-if="!messages.length" class="ai-assistant__empty">
          <ElEmpty :description="emptyHint" :image-size="72" />
        </div>
        <div
          v-for="msg in messages"
          :key="msg.id"
          class="ai-assistant__msg"
          :class="msg.role === 'user' ? 'is-user' : 'is-bot'"
        >
          <div class="ai-assistant__bubble">
            <div class="ai-assistant__text" v-text="msg.content" />
            <div
              v-if="msg.structured?.risks?.length"
              class="ai-assistant__risks"
            >
              <div
                v-for="(risk, idx) in msg.structured.risks"
                :key="idx"
                class="ai-assistant__risk"
              >
                <ElTag
                  size="small"
                  :type="
                    risk.level === 'high'
                      ? 'danger'
                      : risk.level === 'medium'
                        ? 'warning'
                        : 'info'
                  "
                >
                  {{ risk.title || '风险' }}
                </ElTag>
                <span>{{ risk.detail }}</span>
              </div>
            </div>
            <div
              v-if="msg.role === 'assistant' && msg.structured?.draft_follow_up?.content"
              class="ai-assistant__draft"
            >
              <div class="ai-assistant__draft-label">跟进草稿（确认后写入）</div>
              <div class="ai-assistant__draft-body">
                {{ msg.structured.draft_follow_up.content }}
              </div>
              <ElButton
                type="primary"
                size="small"
                :loading="applying"
                @click="applyDraft(msg)"
              >
                采用并写入跟进
              </ElButton>
            </div>
            <div
              v-if="msg.role === 'assistant' && msg.structured?.draft_approval"
              class="ai-assistant__draft"
            >
              <div class="ai-assistant__draft-label">
                审批意见草稿（不会自动审批，需你确认）
              </div>
              <div class="ai-assistant__draft-body">
                <div>
                  倾向：
                  {{
                    msg.structured.draft_approval.suggestion === 'reject'
                      ? '驳回'
                      : msg.structured.draft_approval.suggestion === 'review'
                        ? '再核对'
                        : '通过'
                  }}
                </div>
                <div v-if="msg.structured.draft_approval.approve_comment">
                  通过：{{ msg.structured.draft_approval.approve_comment }}
                </div>
                <div v-if="msg.structured.draft_approval.reject_comment">
                  驳回：{{ msg.structured.draft_approval.reject_comment }}
                </div>
              </div>
              <div class="ai-assistant__draft-actions">
                <ElButton
                  type="success"
                  size="small"
                  @click="applyApproveDraft(msg)"
                >
                  填入并通过
                </ElButton>
                <ElButton
                  type="danger"
                  size="small"
                  plain
                  @click="applyRejectDraft(msg)"
                >
                  填入并驳回
                </ElButton>
              </div>
            </div>
          </div>
        </div>
      </ElScrollbar>

      <div class="ai-assistant__composer">
        <ElInput
          v-model="input"
          type="textarea"
          :rows="3"
          maxlength="2000"
          show-word-limit
          :placeholder="placeholder"
          :disabled="sending || loading"
          @keydown.ctrl.enter.prevent="sendMessage()"
        />
        <div class="ai-assistant__actions">
          <span class="ai-assistant__hint">Ctrl + Enter 发送</span>
          <ElButton
            type="primary"
            :loading="sending"
            :disabled="loading"
            @click="sendMessage()"
          >
            发送
          </ElButton>
        </div>
      </div>
    </div>
  </ElDrawer>
</template>

<style scoped>
.ai-assistant {
  display: flex;
  flex-direction: column;
  height: 100%;
  gap: 12px;
}

.ai-assistant__meta {
  display: flex;
  align-items: center;
  justify-content: space-between;
  gap: 8px;
  color: var(--el-text-color-secondary);
  font-size: 12px;
}

.ai-assistant__presets {
  display: flex;
  flex-wrap: wrap;
  gap: 8px;
}

.ai-assistant__scroll {
  flex: 1;
  min-height: 240px;
  padding-right: 4px;
}

.ai-assistant__empty {
  padding-top: 48px;
}

.ai-assistant__msg {
  display: flex;
  margin-bottom: 12px;
}

.ai-assistant__msg.is-user {
  justify-content: flex-end;
}

.ai-assistant__bubble {
  max-width: 92%;
  padding: 10px 12px;
  border-radius: 12px;
  background: var(--el-fill-color-light);
  white-space: pre-wrap;
  word-break: break-word;
  font-size: 13px;
  line-height: 1.55;
}

.ai-assistant__msg.is-user .ai-assistant__bubble {
  background: color-mix(in srgb, var(--el-color-primary) 14%, white);
}

.ai-assistant__risks {
  margin-top: 8px;
  display: flex;
  flex-direction: column;
  gap: 6px;
}

.ai-assistant__risk {
  display: flex;
  gap: 8px;
  align-items: flex-start;
  font-size: 12px;
  color: var(--el-text-color-regular);
}

.ai-assistant__draft {
  margin-top: 10px;
  padding-top: 8px;
  border-top: 1px dashed var(--el-border-color);
}

.ai-assistant__draft-label {
  font-size: 12px;
  color: var(--el-text-color-secondary);
  margin-bottom: 4px;
}

.ai-assistant__draft-body {
  font-size: 12px;
  margin-bottom: 8px;
  color: var(--el-text-color-regular);
}

.ai-assistant__draft-actions {
  display: flex;
  flex-wrap: wrap;
  gap: 8px;
}

.ai-assistant__composer {
  border-top: 1px solid var(--el-border-color-lighter);
  padding-top: 10px;
}

.ai-assistant__actions {
  margin-top: 8px;
  display: flex;
  align-items: center;
  justify-content: space-between;
}

.ai-assistant__hint {
  font-size: 12px;
  color: var(--el-text-color-placeholder);
}
</style>
