import { requestClient } from '#/api/request';

/**
 * S63：波次拣货——把一批未审核销售出库单合并成拣货任务。
 * 零侵入：波次不扣库存，扣库存仍发生在出库单审核。
 */

export interface WavePickBatchSuggestion {
  batch_id: string;
  batch_number: string;
  quantity: string;
  expiration_date?: null | string;
}

/** S80：仓+商品维度的库位存量提示（与批次无绑定） */
export interface WavePickLocationHint {
  location_code: string;
  location_id: string;
  location_name: string;
  quantity: string;
}

export interface WavePickLine {
  allocated_total: number | string;
  batch_suggestions: WavePickBatchSuggestion[];
  goods_id: string;
  goods_name: string;
  goods_number: string;
  id: string;
  locations?: WavePickLocationHint[];
  picked: boolean;
  picked_quantity: number | string;
  primary_location_code?: null | string;
  quantity: number | string;
  shortfall: number | string;
  unit_name?: null | string;
}

export interface WavePickOrderRow {
  client_name?: null | string;
  number: string;
  sales_out_id: string;
  status: string;
  status_display?: string;
  total_amount: number | string;
}

export interface WavePick {
  id: string;
  lines?: WavePickLine[];
  number: string;
  order_count: number;
  orders: WavePickOrderRow[];
  picked_lines: number;
  remark?: null | string;
  /** S80：详情行默认按库位编码排序 */
  sort_by?: string;
  status: string;
  status_display?: string;
  total_lines: number;
  warehouse_id: string;
  warehouse_name: string;
}

export interface WavePickListRow {
  id: string;
  number: string;
  order_count: number;
  picked_lines: number;
  remark?: null | string;
  status: string;
  status_display?: string;
  total_lines: number;
  warehouse_name: string;
}

export async function getWavePickListApi(params?: {
  keyword?: string;
  status?: string;
  warehouse_id?: string;
}) {
  return requestClient.get<WavePickListRow[]>('/api/core/wave-pick', { params });
}

export async function createWavePickApi(data: {
  remark?: string;
  sales_out_ids: string[];
  warehouse_id: string;
}) {
  return requestClient.post<WavePick>('/api/core/wave-pick', data);
}

export async function getWavePickDetailApi(waveId: string) {
  return requestClient.get<WavePick>(`/api/core/wave-pick/${waveId}`);
}

export async function releaseWavePickApi(waveId: string) {
  return requestClient.post<WavePick>(`/api/core/wave-pick/${waveId}/release`);
}

export async function cancelWavePickApi(waveId: string) {
  return requestClient.post<WavePick>(`/api/core/wave-pick/${waveId}/cancel`);
}

export interface WavePushResult {
  failed: number;
  pushed: number;
  results: {
    message?: string;
    number: string;
    ok: boolean;
    outcome: string;
    sales_out_id: string;
  }[];
  skipped: number;
  wave: WavePick;
}

/** S65：把波次内 pending 的成员出库单批量推到 approved（部分成功） */
export async function pushWaveOrdersApi(waveId: string) {
  return requestClient.post<WavePushResult>(
    `/api/core/wave-pick/${waveId}/push-approve`,
  );
}

export async function pickWaveLineApi(lineId: string, pickedQuantity: number) {
  return requestClient.post<WavePick>(`/api/core/wave-pick/line/${lineId}/pick`, {
    picked_quantity: pickedQuantity,
  });
}
