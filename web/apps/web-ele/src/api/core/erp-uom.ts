import { requestClient } from '#/api/request';

export interface UomConversion {
  id: string;
  goods_id: string;
  goods_number?: string | null;
  goods_name?: string | null;
  from_unit_id: string;
  from_unit_name?: string | null;
  to_unit_id: string;
  to_unit_name?: string | null;
  factor: number;
  is_active: boolean;
  remark?: string | null;
}

export async function getUomConversionListApi(params?: { goods_id?: string }) {
  return requestClient.get<UomConversion[]>('/api/core/uom-conversion', {
    params,
  });
}

export async function createUomConversionApi(data: {
  goods_id: string;
  from_unit_id: string;
  to_unit_id: string;
  factor: number;
  is_active?: boolean;
  remark?: string;
}) {
  return requestClient.post<UomConversion>('/api/core/uom-conversion', data);
}

export async function updateUomConversionApi(
  id: string,
  data: Parameters<typeof createUomConversionApi>[0],
) {
  return requestClient.put<UomConversion>(`/api/core/uom-conversion/${id}`, data);
}

export async function deleteUomConversionApi(id: string) {
  return requestClient.delete(`/api/core/uom-conversion/${id}`);
}

export async function convertUomApi(data: {
  goods_id: string;
  quantity: number;
  from_unit_id: string;
  to_unit_id?: string;
}) {
  return requestClient.post<{ quantity: number }>(
    '/api/core/uom-conversion/convert',
    data,
  );
}
