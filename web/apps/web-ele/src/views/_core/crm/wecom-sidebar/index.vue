<script lang="ts" setup>
import type { CrmWecomSidebar, CrmWecomSidebarMaterial } from '#/api/core/crm';

import { computed, onMounted, reactive, ref } from 'vue';
import { useRoute } from 'vue-router';

import { Page } from '@vben/common-ui';

import {
  ElButton,
  ElCard,
  ElDescriptions,
  ElDescriptionsItem,
  ElEmpty,
  ElForm,
  ElFormItem,
  ElInput,
  ElInputNumber,
  ElMessage,
  ElOption,
  ElSelect,
  ElTag,
  ElTimeline,
  ElTimelineItem,
} from 'element-plus';

import {
  bindCrmWecomExternalApi,
  createCrmWecomSidebarFollowApi,
  createCrmWecomSidebarOpportunityApi,
  createCrmWecomSidebarTicketApi,
  getCrmWecomSidebarApi,
} from '#/api/core/crm';
import { getWecomCurExternalUserid } from '#/utils/wecom-jssdk';

import CrmClientSelect from '../components/crm-client-select.vue';

defineOptions({ name: 'CrmWecomSidebar' });

const route = useRoute();
/** 企微工具栏独立入口 /wecom/sidebar：无后台菜单壳 */
const isEmbed = computed(
  () => route.path === '/wecom/sidebar' || route.query.embed === '1',
);
const loading = ref(false);
const detecting = ref(false);
const externalUserid = ref('');
const bindClientId = ref('');
const data = ref<CrmWecomSidebar | null>(null);
const detectHint = ref('');

const followForm = reactive({ content: '' });
const ticketForm = reactive({
  subject: '',
  ticket_type: 'consult',
  description: '',
});
const oppForm = reactive({
  name: '',
  amount: 0,
  remark: '',
});
const savingFollow = ref(false);
const savingTicket = ref(false);
const savingOpp = ref(false);
const binding = ref(false);

const clientName = computed(() => {
  const c = data.value?.client as { name?: string } | null | undefined;
  return c?.name || '-';
});
const clientPhone = computed(() => {
  const c = data.value?.client as { phone?: string } | null | undefined;
  return c?.phone || '-';
});

const friendStatus = computed(() => data.value?.wecom_friend_status || 'active');
const isLost = computed(() => friendStatus.value === 'lost');
const portrait = computed(() => data.value?.portrait || null);
const materials = computed(() => data.value?.materials || []);
const recentFollows = computed(() => data.value?.recent_follows || []);

function materialTypeLabel(t?: string) {
  if (t === 'link') return '链接';
  if (t === 'image') return '图片';
  return '文本';
}

function insertMaterial(m: CrmWecomSidebarMaterial) {
  const text = (m.insert_text || m.text || '').trim();
  if (!text) {
    ElMessage.warning('该素材无可插入文本');
    return;
  }
  const cur = followForm.content.trim();
  followForm.content = cur ? `${cur}\n${text}` : text;
  ElMessage.success(`已插入「${m.name}」`);
}

async function loadSidebar() {
  const uid = externalUserid.value.trim();
  if (!uid) {
    ElMessage.warning('请提供 external_userid');
    return;
  }
  try {
    loading.value = true;
    data.value = await getCrmWecomSidebarApi(uid);
  } catch {
    data.value = null;
    ElMessage.error('加载侧边栏失败');
  } finally {
    loading.value = false;
  }
}

async function handleBind() {
  if (!bindClientId.value || !externalUserid.value.trim()) {
    ElMessage.warning('请选择客户');
    return;
  }
  try {
    binding.value = true;
    await bindCrmWecomExternalApi({
      client_id: bindClientId.value,
      external_userid: externalUserid.value.trim(),
    });
    ElMessage.success('绑定成功');
    await loadSidebar();
  } catch {
    ElMessage.error('绑定失败');
  } finally {
    binding.value = false;
  }
}

async function handleFollow() {
  if (!followForm.content.trim()) {
    ElMessage.warning('请输入跟进内容');
    return;
  }
  try {
    savingFollow.value = true;
    await createCrmWecomSidebarFollowApi(externalUserid.value.trim(), {
      content: followForm.content.trim(),
    });
    ElMessage.success('跟进已保存');
    followForm.content = '';
    await loadSidebar();
  } catch {
    ElMessage.error('保存失败');
  } finally {
    savingFollow.value = false;
  }
}

async function handleTicket() {
  if (!ticketForm.subject.trim()) {
    ElMessage.warning('请填写工单主题');
    return;
  }
  try {
    savingTicket.value = true;
    const res = await createCrmWecomSidebarTicketApi(externalUserid.value.trim(), {
      subject: ticketForm.subject.trim(),
      ticket_type: ticketForm.ticket_type,
      description: ticketForm.description || undefined,
    });
    ElMessage.success(`工单已创建 ${res.ticket_no}`);
    ticketForm.subject = '';
    ticketForm.description = '';
    await loadSidebar();
  } catch {
    ElMessage.error('建单失败');
  } finally {
    savingTicket.value = false;
  }
}

async function handleOpportunity() {
  if (!oppForm.name.trim()) {
    ElMessage.warning('请填写商机名称');
    return;
  }
  try {
    savingOpp.value = true;
    const res = await createCrmWecomSidebarOpportunityApi(externalUserid.value.trim(), {
      name: oppForm.name.trim(),
      amount: oppForm.amount || 0,
      remark: oppForm.remark || undefined,
    });
    ElMessage.success(`商机已创建：${res.name}`);
    oppForm.name = '';
    oppForm.amount = 0;
    oppForm.remark = '';
    await loadSidebar();
  } catch {
    ElMessage.error('创建商机失败');
  } finally {
    savingOpp.value = false;
  }
}

function formatTime(val?: string | null) {
  if (!val) return '-';
  return String(val).replace('T', ' ').slice(0, 16);
}

async function detectFromWecom() {
  detecting.value = true;
  detectHint.value = '正在识别当前企微客户…';
  try {
    const uid = await getWecomCurExternalUserid();
    if (uid) {
      externalUserid.value = uid;
      detectHint.value = '已自动识别外部联系人';
      await loadSidebar();
      return true;
    }
    detectHint.value = '未识别到外部联系人（请从客户会话打开侧边栏）';
    return false;
  } catch (e: any) {
    detectHint.value =
      e?.msg || e?.message || '自动识别失败，请手动填写 external_userid';
    return false;
  } finally {
    detecting.value = false;
  }
}

onMounted(async () => {
  const q = (route.query.external_userid ||
    route.query.externalUserId ||
    route.query.userid ||
    '') as string;
  if (q) {
    externalUserid.value = String(q);
    await loadSidebar();
    return;
  }
  // 企微聊天工具栏内：JS-SDK 自动取当前客户
  await detectFromWecom();
});
</script>

<template>
  <component :is="isEmbed ? 'div' : Page" v-bind="isEmbed ? { class: 'wecom-sidebar-embed' } : { autoContentHeight: true }">
    <div class="mx-auto max-w-[480px] space-y-3 p-2" :class="{ 'wecom-sidebar-embed__inner': isEmbed }">
      <ElCard shadow="never" body-style="padding: 12px">
        <div class="mb-2 flex gap-2">
          <ElInput
            v-model="externalUserid"
            clearable
            placeholder="external_userid"
            @keyup.enter="loadSidebar"
          />
          <ElButton :loading="detecting" @click="detectFromWecom">识别</ElButton>
          <ElButton type="primary" :loading="loading" @click="loadSidebar">加载</ElButton>
        </div>
        <div v-if="detectHint" class="mb-2 text-xs text-gray-500">{{ detectHint }}</div>
        <div v-if="data" class="flex flex-wrap items-center gap-2 text-xs text-gray-500">
          <span>模式：</span>
          <ElTag size="small" :type="data.mode === 'bound' ? 'success' : 'warning'">
            {{ data.mode === 'bound' ? '已绑定' : '未绑定' }}
          </ElTag>
          <template v-if="data.mode === 'bound'">
            <ElTag size="small" :type="isLost ? 'danger' : 'success'">
              {{ isLost ? '好友已流失' : '好友正常' }}
            </ElTag>
            <ElTag v-if="data.wecom_contact_way_code" size="small" type="info">
              渠道 {{ data.wecom_contact_way_code }}
            </ElTag>
          </template>
        </div>
      </ElCard>

      <ElEmpty
        v-if="!data && !loading && !detecting"
        :description="isEmbed ? '正在识别客户，或手动填写后点加载' : '输入企微外部联系人 ID 加载客户'"
      />

      <template v-if="data?.mode === 'bound'">
        <ElCard v-if="isLost" shadow="never" class="border border-red-200">
          <div class="text-sm text-red-600">
            客户已删除企微好友（{{ formatTime(data.wecom_lost_at) }}）。建议电话回访或更换触达方式。
          </div>
        </ElCard>

        <ElCard shadow="never" header="客户画像">
          <ElDescriptions :column="1" size="small" border>
            <ElDescriptionsItem label="客户">{{ clientName }}</ElDescriptionsItem>
            <ElDescriptionsItem label="手机">{{ clientPhone }}</ElDescriptionsItem>
            <ElDescriptionsItem label="生命周期">
              {{ portrait?.stage_label || (data.profile as any)?.stage || '-' }}
            </ElDescriptionsItem>
            <ElDescriptionsItem label="来源">
              {{ portrait?.source_label || (data.profile as any)?.source || '-' }}
            </ElDescriptionsItem>
            <ElDescriptionsItem label="公私海">
              {{ portrait?.pool_label || (data.profile as any)?.pool_status || '-' }}
            </ElDescriptionsItem>
            <ElDescriptionsItem label="负责人">
              {{ portrait?.owner_name || (data.profile as any)?.owner_name || '-' }}
            </ElDescriptionsItem>
            <ElDescriptionsItem label="下次跟进">
              {{ formatTime(data.next_follow_at) }}
            </ElDescriptionsItem>
            <ElDescriptionsItem label="最近跟进">
              {{ formatTime(data.last_follow_at) }}
            </ElDescriptionsItem>
            <ElDescriptionsItem label="商机/工单">
              {{ portrait?.open_opp_count ?? 0 }} 进行中商机 ·
              {{ portrait?.open_ticket_count ?? data.open_ticket_count ?? 0 }} 进行中工单
            </ElDescriptionsItem>
            <ElDescriptionsItem label="积分/储值">
              {{ (data.pos_customer as any)?.total_points ?? '-' }}
              /
              {{ (data.pos_customer as any)?.balance ?? '-' }}
            </ElDescriptionsItem>
            <ElDescriptionsItem v-if="portrait?.remark" label="备注">
              {{ portrait.remark }}
            </ElDescriptionsItem>
          </ElDescriptions>
          <div v-if="(portrait?.tags || []).length" class="mt-2 flex flex-wrap gap-1">
            <ElTag v-for="t in portrait!.tags" :key="t" size="small" type="info">{{ t }}</ElTag>
          </div>
        </ElCard>

        <ElCard shadow="never" header="话术素材">
          <div v-if="!materials.length" class="text-xs text-gray-400">
            暂无启用素材，可在「企微素材」维护文本话术
          </div>
          <div v-else class="flex flex-wrap gap-1">
            <ElButton
              v-for="m in materials"
              :key="m.id"
              size="small"
              plain
              @click="insertMaterial(m)"
            >
              {{ m.name }}
              <span class="ml-1 text-xs opacity-60">{{ materialTypeLabel(m.msg_type) }}</span>
            </ElButton>
          </div>
          <div class="mt-1 text-xs text-gray-400">点击插入到下方跟进内容（会话内可复制发送）</div>
        </ElCard>

        <ElCard shadow="never" header="快捷跟进">
          <ElInput
            v-model="followForm.content"
            type="textarea"
            :rows="3"
            placeholder="会话内一键写跟进；可先点上方话术插入"
          />
          <div class="mt-2 text-right">
            <ElButton type="primary" :loading="savingFollow" @click="handleFollow">
              保存跟进
            </ElButton>
          </div>
        </ElCard>

        <ElCard v-if="recentFollows.length" shadow="never" header="最近跟进">
          <div
            v-for="item in recentFollows"
            :key="(item as any).id"
            class="mb-2 border-b border-gray-100 pb-2 text-sm last:mb-0 last:border-0"
          >
            <div class="mb-0.5 flex items-center justify-between gap-2 text-xs text-gray-500">
              <span>
                {{ (item as any).owner_name || '-' }} ·
                {{ (item as any).activity_type || 'follow' }}
                <template v-if="(item as any).channel"> · {{ (item as any).channel }}</template>
              </span>
              <span>{{ formatTime((item as any).sys_create_datetime) }}</span>
            </div>
            <div class="font-medium">{{ (item as any).title || '跟进' }}</div>
            <div class="whitespace-pre-wrap text-gray-700">
              {{ (item as any).content || '-' }}
            </div>
          </div>
        </ElCard>

        <ElCard shadow="never" header="快捷建商机">
          <ElForm label-width="72px" size="small">
            <ElFormItem label="名称">
              <ElInput v-model="oppForm.name" placeholder="商机名称" />
            </ElFormItem>
            <ElFormItem label="金额">
              <ElInputNumber v-model="oppForm.amount" :min="0" :precision="2" class="!w-full" />
            </ElFormItem>
            <ElFormItem label="备注">
              <ElInput v-model="oppForm.remark" />
            </ElFormItem>
          </ElForm>
          <div class="text-right">
            <ElButton type="success" :loading="savingOpp" @click="handleOpportunity">
              创建商机
            </ElButton>
          </div>
        </ElCard>

        <ElCard shadow="never" header="快捷建工单">
          <ElForm label-width="72px" size="small">
            <ElFormItem label="类型">
              <ElSelect v-model="ticketForm.ticket_type" style="width: 100%">
                <ElOption label="咨询" value="consult" />
                <ElOption label="投诉" value="complaint" />
                <ElOption label="退货退款" value="return" />
                <ElOption label="换货" value="exchange" />
                <ElOption label="维修" value="repair" />
              </ElSelect>
            </ElFormItem>
            <ElFormItem label="主题">
              <ElInput v-model="ticketForm.subject" placeholder="工单主题" />
            </ElFormItem>
            <ElFormItem label="描述">
              <ElInput v-model="ticketForm.description" type="textarea" :rows="2" />
            </ElFormItem>
          </ElForm>
          <div class="text-right">
            <ElButton type="warning" :loading="savingTicket" @click="handleTicket">
              创建工单
            </ElButton>
          </div>
        </ElCard>

        <ElCard v-if="(data.opportunities || []).length" shadow="never" header="进行中商机">
          <div
            v-for="op in data.opportunities"
            :key="(op as any).id"
            class="mb-2 border-b border-gray-100 pb-2 text-sm last:mb-0 last:border-0"
          >
            <div class="font-medium">{{ (op as any).name }}</div>
            <div class="text-xs text-gray-500">
              ¥{{ (op as any).amount ?? 0 }} · {{ (op as any).stage_name || (op as any).status || '-' }}
            </div>
          </div>
        </ElCard>

        <ElCard v-if="(data.tickets || []).length" shadow="never" header="进行中工单">
          <div
            v-for="tk in data.tickets"
            :key="(tk as any).id"
            class="mb-2 border-b border-gray-100 pb-2 text-sm last:mb-0 last:border-0"
          >
            <div class="font-medium">{{ (tk as any).ticket_no }} {{ (tk as any).subject }}</div>
            <div class="text-xs text-gray-500">{{ (tk as any).status }}</div>
          </div>
        </ElCard>

        <ElCard v-if="(data.timeline || []).length" shadow="never" header="最近动态">
          <ElTimeline>
            <ElTimelineItem
              v-for="(item, idx) in data.timeline"
              :key="idx"
              :timestamp="formatTime((item as any).occurred_at)"
            >
              {{ (item as any).title || (item as any).type }}
            </ElTimelineItem>
          </ElTimeline>
        </ElCard>
      </template>

      <template v-else-if="data?.mode === 'unbound'">
        <ElCard v-if="materials.length" shadow="never" header="话术素材">
          <div class="flex flex-wrap gap-1">
            <ElButton
              v-for="m in materials"
              :key="m.id"
              size="small"
              plain
              @click="insertMaterial(m)"
            >
              {{ m.name }}
            </ElButton>
          </div>
          <div class="mt-1 text-xs text-gray-400">未绑定客户时可先复制话术；绑定后写入跟进</div>
          <ElInput
            v-model="followForm.content"
            class="mt-2"
            type="textarea"
            :rows="2"
            placeholder="话术草稿（绑定后可一键保存跟进）"
          />
        </ElCard>
        <ElCard shadow="never" header="未绑定客户">
          <div v-if="data.lead" class="mb-3 text-sm">
            已有企微线索：{{ data.lead.name }}
            <span v-if="data.lead.phone">（{{ data.lead.phone }}）</span>
          </div>
          <CrmClientSelect v-model="bindClientId" class="mb-2" placeholder="选择要绑定的 ERP 客户" />
          <ElButton type="primary" :loading="binding" @click="handleBind">绑定到客户</ElButton>
        </ElCard>
      </template>
    </div>
  </component>
</template>

<style scoped>
.wecom-sidebar-embed {
  min-height: 100vh;
  background: #f5f7fa;
}
.wecom-sidebar-embed__inner {
  padding-bottom: 24px;
}
</style>
