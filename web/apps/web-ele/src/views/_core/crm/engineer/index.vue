<script lang="ts" setup>
import type { CrmTicket } from '#/api/core/crm';

import { computed, onMounted, reactive, ref } from 'vue';
import { useRoute } from 'vue-router';

import { Page } from '@vben/common-ui';

import {
  ElButton,
  ElCard,
  ElEmpty,
  ElForm,
  ElFormItem,
  ElInput,
  ElMessage,
  ElOption,
  ElSelect,
  ElSwitch,
  ElTag,
} from 'element-plus';

import {
  acceptCrmTicketApi,
  checkinCrmTicketApi,
  completeCrmTicketVisitApi,
  getCrmEngineerPoolApi,
  getCrmTicketDetailApi,
  reportCrmTicketVisitExceptionApi,
  saveCrmTicketServiceNoteApi,
} from '#/api/core/crm';

defineOptions({ name: 'CrmEngineer' });

const TYPE_LABELS: Record<string, string> = {
  repair: '质保维修',
  install: '安装调试',
  maintenance: '保养巡检',
  pickup: '上门取送',
};

const STATUS_LABELS: Record<string, string> = {
  pending_visit: '待上门',
  visiting: '上门中',
  pending_confirm: '待确认',
  processing: '处理中',
};

const route = useRoute();
const loading = ref(false);
const todayOnly = ref(false);
const pool = ref<CrmTicket[]>([]);
const current = ref<CrmTicket | null>(null);
const acting = ref(false);

const noteForm = reactive({
  service_note: '',
  fault_phenomenon: '',
  treatment_measures: '',
  parts_replaced: '',
  close_directly: false,
});

const exceptionForm = reactive({
  exception_code: 'customer_absent',
  exception_note: '',
  reschedule_at: '',
});

const showException = ref(false);

const headerTitle = computed(() => {
  if (!current.value) return '工程师接单池';
  return `${current.value.ticket_no} · ${STATUS_LABELS[current.value.status] || current.value.status}`;
});

async function fetchPool() {
  try {
    loading.value = true;
    pool.value = (await getCrmEngineerPoolApi(todayOnly.value)) || [];
  } catch {
    pool.value = [];
    ElMessage.error('加载接单池失败');
  } finally {
    loading.value = false;
  }
}

async function openTicket(row: CrmTicket) {
  try {
    acting.value = true;
    current.value = await getCrmTicketDetailApi(row.id);
    noteForm.service_note = current.value.service_note || '';
    noteForm.fault_phenomenon = current.value.fault_phenomenon || '';
    noteForm.treatment_measures = current.value.treatment_measures || '';
    noteForm.parts_replaced = current.value.parts_replaced || '';
    noteForm.close_directly = false;
    showException.value = false;
  } catch {
    ElMessage.error('加载工单失败');
  } finally {
    acting.value = false;
  }
}

function backToPool() {
  current.value = null;
  fetchPool();
}

async function handleAccept() {
  if (!current.value) return;
  try {
    acting.value = true;
    current.value = await acceptCrmTicketApi(current.value.id);
    ElMessage.success('已接单');
  } catch (e: any) {
    ElMessage.error(e?.message || '接单失败');
  } finally {
    acting.value = false;
  }
}

function readGeo(): Promise<{ lat?: number; lng?: number; address?: string }> {
  return new Promise((resolve) => {
    if (!navigator.geolocation) {
      resolve({});
      return;
    }
    navigator.geolocation.getCurrentPosition(
      (pos) => {
        resolve({
          lat: Number(pos.coords.latitude.toFixed(6)),
          lng: Number(pos.coords.longitude.toFixed(6)),
        });
      },
      () => resolve({}),
      { enableHighAccuracy: true, timeout: 8000 },
    );
  });
}

async function handleCheckin() {
  if (!current.value) return;
  try {
    acting.value = true;
    const geo = await readGeo();
    current.value = await checkinCrmTicketApi(current.value.id, geo);
    ElMessage.success('签到成功');
  } catch (e: any) {
    ElMessage.error(e?.message || '签到失败');
  } finally {
    acting.value = false;
  }
}

async function handleSaveNote() {
  if (!current.value) return;
  try {
    acting.value = true;
    current.value = await saveCrmTicketServiceNoteApi(current.value.id, { ...noteForm });
    ElMessage.success('纪要已保存');
  } catch (e: any) {
    ElMessage.error(e?.message || '保存失败');
  } finally {
    acting.value = false;
  }
}

async function handleComplete() {
  if (!current.value) return;
  if (!noteForm.service_note.trim()) {
    ElMessage.warning('请填写服务纪要');
    return;
  }
  try {
    acting.value = true;
    current.value = await completeCrmTicketVisitApi(current.value.id, {
      service_note: noteForm.service_note.trim(),
      fault_phenomenon: noteForm.fault_phenomenon || undefined,
      treatment_measures: noteForm.treatment_measures || undefined,
      parts_replaced: noteForm.parts_replaced || undefined,
      close_directly: noteForm.close_directly,
    });
    ElMessage.success(noteForm.close_directly ? '已结案' : '上门完成，待确认');
  } catch (e: any) {
    ElMessage.error(e?.message || '完成失败');
  } finally {
    acting.value = false;
  }
}

async function handleException() {
  if (!current.value) return;
  try {
    acting.value = true;
    current.value = await reportCrmTicketVisitExceptionApi(current.value.id, {
      exception_code: exceptionForm.exception_code,
      exception_note: exceptionForm.exception_note || undefined,
      reschedule_at: exceptionForm.reschedule_at || undefined,
    });
    ElMessage.success('异常已回写');
    showException.value = false;
  } catch (e: any) {
    ElMessage.error(e?.message || '回写失败');
  } finally {
    acting.value = false;
  }
}

function formatTime(val?: string | null) {
  if (!val) return '-';
  return String(val).replace('T', ' ').slice(0, 16);
}

onMounted(async () => {
  await fetchPool();
  const tid = (route.query.ticket_id || route.query.id || '') as string;
  if (tid) {
    const hit = pool.value.find((t) => t.id === tid);
    if (hit) {
      await openTicket(hit);
    } else {
      try {
        current.value = await getCrmTicketDetailApi(tid);
      } catch {
        /* ignore */
      }
    }
  }
});
</script>

<template>
  <Page auto-content-height>
    <div class="mx-auto max-w-[520px] space-y-3 p-2">
      <ElCard shadow="never" body-style="padding: 12px">
        <div class="flex items-center justify-between gap-2">
          <div class="font-medium">{{ headerTitle }}</div>
          <ElButton v-if="current" link type="primary" @click="backToPool">返回列表</ElButton>
        </div>
      </ElCard>

      <template v-if="!current">
        <ElCard shadow="never" body-style="padding: 12px">
          <div class="mb-3 flex items-center justify-between">
            <span class="text-sm text-gray-500">仅看今日预约</span>
            <ElSwitch v-model="todayOnly" @change="fetchPool" />
          </div>
          <ElButton type="primary" class="mb-3 w-full" :loading="loading" @click="fetchPool">
            刷新接单池
          </ElButton>
          <ElEmpty v-if="!pool.length && !loading" description="暂无待上门工单" />
          <div
            v-for="row in pool"
            :key="row.id"
            class="mb-2 cursor-pointer rounded border border-gray-100 p-3 last:mb-0 hover:border-blue-300"
            @click="openTicket(row)"
          >
            <div class="flex items-center justify-between gap-2">
              <span class="font-medium">{{ row.ticket_no }}</span>
              <ElTag size="small">{{ STATUS_LABELS[row.status] || row.status }}</ElTag>
            </div>
            <div class="mt-1 text-sm">{{ row.subject }}</div>
            <div class="mt-1 text-xs text-gray-500">
              {{ row.client_name || row.contact_name || '-' }}
              ·
              {{ TYPE_LABELS[row.ticket_type] || row.ticket_type }}
            </div>
            <div class="mt-1 text-xs text-gray-500">
              预约 {{ formatTime(row.appointment_at) }} · {{ row.address || '无地址' }}
            </div>
          </div>
        </ElCard>
      </template>

      <template v-else>
        <ElCard shadow="never" header="工单信息">
          <div class="space-y-1 text-sm">
            <div>客户：{{ current.client_name || current.contact_name || '-' }}</div>
            <div>电话：{{ current.contact_phone || '-' }}</div>
            <div>类型：{{ TYPE_LABELS[current.ticket_type] || current.ticket_type }}</div>
            <div>预约：{{ formatTime(current.appointment_at) }}</div>
            <div>地址：{{ current.address || '-' }}</div>
            <div>签到：{{ formatTime(current.checkin_at) }}</div>
            <div v-if="current.description" class="text-gray-500">{{ current.description }}</div>
          </div>
          <div class="mt-3 flex flex-wrap gap-2">
            <ElButton
              v-if="!current.accepted_at && current.status === 'pending_visit'"
              type="primary"
              :loading="acting"
              @click="handleAccept"
            >
              接单
            </ElButton>
            <ElButton
              v-if="current.status !== 'visiting' && current.status !== 'closed'"
              type="success"
              :loading="acting"
              @click="handleCheckin"
            >
              定位签到
            </ElButton>
            <ElButton :loading="acting" @click="showException = !showException">异常</ElButton>
          </div>
        </ElCard>

        <ElCard v-if="showException" shadow="never" header="上门异常">
          <ElForm label-width="88px" size="small">
            <ElFormItem label="类型">
              <ElSelect v-model="exceptionForm.exception_code" style="width: 100%">
                <ElOption label="客户不在" value="customer_absent" />
                <ElOption label="拒修" value="refuse_repair" />
                <ElOption label="改约" value="reschedule" />
                <ElOption label="其他" value="other" />
              </ElSelect>
            </ElFormItem>
            <ElFormItem v-if="exceptionForm.exception_code === 'reschedule'" label="改约时间">
              <ElInput v-model="exceptionForm.reschedule_at" placeholder="YYYY-MM-DDTHH:mm:ss" />
            </ElFormItem>
            <ElFormItem label="说明">
              <ElInput v-model="exceptionForm.exception_note" type="textarea" :rows="2" />
            </ElFormItem>
          </ElForm>
          <ElButton type="warning" :loading="acting" @click="handleException">提交异常</ElButton>
        </ElCard>

        <ElCard shadow="never" header="服务纪要">
          <ElForm label-width="88px" size="small">
            <ElFormItem label="故障现象">
              <ElInput v-model="noteForm.fault_phenomenon" />
            </ElFormItem>
            <ElFormItem label="处理措施">
              <ElInput v-model="noteForm.treatment_measures" />
            </ElFormItem>
            <ElFormItem label="更换配件">
              <ElInput v-model="noteForm.parts_replaced" placeholder="名称/数量（登记，不改库存）" />
            </ElFormItem>
            <ElFormItem label="服务纪要" required>
              <ElInput v-model="noteForm.service_note" type="textarea" :rows="4" />
            </ElFormItem>
            <ElFormItem label="直接结案">
              <ElSwitch v-model="noteForm.close_directly" />
            </ElFormItem>
          </ElForm>
          <div class="flex gap-2">
            <ElButton :loading="acting" @click="handleSaveNote">保存纪要</ElButton>
            <ElButton type="primary" :loading="acting" @click="handleComplete">完成上门</ElButton>
          </div>
        </ElCard>
      </template>
    </div>
  </Page>
</template>
