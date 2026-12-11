<script lang="ts" setup>
import type { LoadView, ScheduleRun } from '#/api/core/erp-schedule';
import type { WorkOrder } from '#/api/core/erp-manufacture';

import { computed, onMounted, reactive, ref } from 'vue';

import { Page } from '@vben/common-ui';
import { Refresh } from '@vben/icons';

import {
  ElButton,
  ElDatePicker,
  ElForm,
  ElFormItem,
  ElInputNumber,
  ElMessage,
  ElOption,
  ElSelect,
  ElTable,
  ElTableColumn,
  ElTabPane,
  ElTabs,
  ElTag,
} from 'element-plus';

import {
  getScheduleLoadApi,
  getScheduleRunsApi,
  runScheduleApi,
} from '#/api/core/erp-schedule';
import { postOverloadHintsApi } from '#/api/core/erp-mfg-ext';
import { getWorkOrderListApi } from '#/api/core/erp-manufacture';

defineOptions({ name: 'ErpSchedule' });

const loading = ref(false);
const loadView = ref<LoadView | null>(null);
const runs = ref<ScheduleRun[]>([]);
const workOrders = ref<WorkOrder[]>([]);
const activeTab = ref('load');

const range = reactive({
  start: new Date() as Date | null,
  end: (() => {
    const d = new Date();
    d.setDate(d.getDate() + 6);
    return d as Date | null;
  })(),
});

const scheduleForm = reactive({
  mode: 'forward' as 'forward' | 'backward' | 'insert',
  start_date: new Date() as Date | null,
  due_date: (() => {
    const d = new Date();
    d.setDate(d.getDate() + 14);
    return d as Date | null;
  })(),
  insert_work_order_id: '',
  insert_priority: 1,
});

function formatDate(d: Date | null | undefined) {
  if (!d) return undefined;
  return `${d.getFullYear()}-${String(d.getMonth() + 1).padStart(2, '0')}-${String(d.getDate()).padStart(2, '0')}`;
}

const dayColumns = computed(
  () => loadView.value?.centers?.[0]?.days?.map((d) => d.date) || [],
);

function rateClass(rate: number, overloaded: boolean) {
  if (overloaded || rate > 1) return 'text-red-600 font-semibold';
  if (rate >= 0.85) return 'text-amber-600';
  return '';
}

async function load() {
  loading.value = true;
  try {
    const [lv, rs, wos] = await Promise.all([
      getScheduleLoadApi({
        start_date: formatDate(range.start),
        end_date: formatDate(range.end),
      }),
      getScheduleRunsApi(),
      getWorkOrderListApi({ page: 1, size: 100 }),
    ]);
    loadView.value = lv;
    runs.value = rs || [];
    workOrders.value = ((wos as any) || []).filter((w: WorkOrder) =>
      ['draft', 'released', 'processing'].includes(w.status),
    );
  } catch (error) {
    console.error(error);
    ElMessage.error('加载失败');
  } finally {
    loading.value = false;
  }
}

async function doRun() {
  try {
    const res = await runScheduleApi({
      mode: scheduleForm.mode,
      start_date:
        scheduleForm.mode !== 'backward'
          ? formatDate(scheduleForm.start_date)
          : undefined,
      due_date:
        scheduleForm.mode === 'backward'
          ? formatDate(scheduleForm.due_date)
          : undefined,
      insert_work_order_id:
        scheduleForm.mode === 'insert'
          ? scheduleForm.insert_work_order_id || undefined
          : undefined,
      insert_priority: scheduleForm.insert_priority,
    });
    ElMessage.success(res?.message || '排程完成');
    await load();
    activeTab.value = 'runs';
  } catch (error: any) {
    ElMessage.error(error?.message || '排程失败');
  }
}

async function doOverloadHints() {
  try {
    const hints = await postOverloadHintsApi({
      start_date: formatDate(range.start),
      end_date: formatDate(range.end),
    });
    const n = Array.isArray(hints) ? hints.length : 0;
    ElMessage.success(n ? `已回写 ${n} 个超载中心` : '当前无超载');
  } catch (error: any) {
    ElMessage.error(error?.message || '回写失败');
  }
}

onMounted(load);
</script>

<template>
  <Page auto-content-height>
    <div class="flex flex-col gap-3 p-3">
      <ElTabs v-model="activeTab">
        <ElTabPane label="负荷视图" name="load">
          <div class="mb-3 flex flex-wrap items-center gap-2">
            <ElDatePicker
              v-model="range.start"
              type="date"
              placeholder="开始"
            />
            <ElDatePicker v-model="range.end" type="date" placeholder="结束" />
            <ElButton :icon="Refresh" @click="load">查询</ElButton>
            <ElButton type="primary" @click="doOverloadHints"
              >超载回写工单</ElButton
            >
          </div>
          <ElTable
            v-loading="loading"
            :data="loadView?.centers || []"
            border
            stripe
            style="width: 100%"
          >
            <ElTableColumn label="工作中心" min-width="140" fixed>
              <template #default="{ row }">
                {{ row.work_center_number }} {{ row.work_center_name }}
              </template>
            </ElTableColumn>
            <ElTableColumn
              v-for="d in dayColumns"
              :key="d"
              :label="d.slice(5)"
              width="88"
              align="center"
            >
              <template #default="{ row }">
                <span
                  :class="
                    rateClass(
                      Number(
                        row.days.find((x: any) => x.date === d)?.load_rate || 0,
                      ),
                      !!row.days.find((x: any) => x.date === d)?.overloaded,
                    )
                  "
                >
                  {{
                    (
                      Number(
                        row.days.find((x: any) => x.date === d)?.load_rate || 0,
                      ) * 100
                    ).toFixed(0)
                  }}%
                </span>
              </template>
            </ElTableColumn>
          </ElTable>
        </ElTabPane>

        <ElTabPane label="执行排程" name="run">
          <ElForm label-width="110px" class="max-w-lg">
            <ElFormItem label="模式">
              <ElSelect v-model="scheduleForm.mode" class="w-full">
                <ElOption label="正排（从开工日往后）" value="forward" />
                <ElOption label="倒排（按交期往前）" value="backward" />
                <ElOption label="插单重排" value="insert" />
              </ElSelect>
            </ElFormItem>
            <ElFormItem v-if="scheduleForm.mode !== 'backward'" label="开工日">
              <ElDatePicker
                v-model="scheduleForm.start_date"
                type="date"
                class="w-full"
              />
            </ElFormItem>
            <ElFormItem v-if="scheduleForm.mode === 'backward'" label="交期">
              <ElDatePicker
                v-model="scheduleForm.due_date"
                type="date"
                class="w-full"
              />
            </ElFormItem>
            <ElFormItem v-if="scheduleForm.mode === 'insert'" label="插单工单">
              <ElSelect
                v-model="scheduleForm.insert_work_order_id"
                filterable
                class="w-full"
              >
                <ElOption
                  v-for="w in workOrders"
                  :key="w.id"
                  :label="`${w.number} ${w.product_name || ''}`"
                  :value="w.id"
                />
              </ElSelect>
            </ElFormItem>
            <ElFormItem v-if="scheduleForm.mode === 'insert'" label="优先级">
              <ElInputNumber
                v-model="scheduleForm.insert_priority"
                :min="1"
                class="w-full"
              />
            </ElFormItem>
            <ElFormItem>
              <ElButton type="primary" @click="doRun">执行</ElButton>
            </ElFormItem>
          </ElForm>
        </ElTabPane>

        <ElTabPane label="运行记录" name="runs">
          <ElTable v-loading="loading" :data="runs" border stripe>
            <ElTableColumn prop="number" label="编号" width="110" />
            <ElTableColumn label="模式" width="90">
              <template #default="{ row }">{{
                row.mode_display || row.mode
              }}</template>
            </ElTableColumn>
            <ElTableColumn label="状态" width="90">
              <template #default="{ row }">
                <ElTag size="small">{{
                  row.status_display || row.status
                }}</ElTag>
              </template>
            </ElTableColumn>
            <ElTableColumn
              prop="work_order_count"
              label="工单"
              width="70"
              align="right"
            />
            <ElTableColumn
              prop="op_count"
              label="工序"
              width="70"
              align="right"
            />
            <ElTableColumn
              prop="delayed_count"
              label="冲突"
              width="70"
              align="right"
            />
            <ElTableColumn
              prop="earliest_feasible_date"
              label="最早可行交期"
              width="120"
            />
            <ElTableColumn prop="message" label="摘要" min-width="220" />
          </ElTable>
        </ElTabPane>
      </ElTabs>
    </div>
  </Page>
</template>
