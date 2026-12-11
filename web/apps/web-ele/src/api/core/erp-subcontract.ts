import { requestClient } from '#/api/request';

export interface SubcontractOrder {
  id: string;
  number: string;
  work_order_id?: string | null;
  work_order_number?: string | null;
  work_order_op_id?: string | null;
  work_order_op_name?: string | null;
  is_op_subcontract?: boolean;
  supplier_id: string;
  supplier_name?: string;
  product_id: string;
  product_number?: string;
  product_name?: string;
  warehouse_id: string;
  warehouse_name?: string;
  plan_qty: number;
  received_qty: number;
  scrap_qty: number;
  process_unit_price: number;
  process_amount: number;
  material_cost: number;
  payable_amount: number;
  settled_amount: number;
  due_date?: string | null;
  status: string;
  status_display?: string;
  project_id?: string | null;
  project_name?: string | null;
  purchase_order_id?: string | null;
  purchase_order_number?: string | null;
  remark?: string | null;
  issues?: SubcontractIssue[];
  receipts?: SubcontractReceipt[];
}

export interface SubcontractIssueLine {
  material_id: string;
  material_number?: string;
  material_name?: string;
  unit_id: string;
  quantity: number;
  unit_cost: number;
  amount: number;
}

export interface SubcontractIssue {
  id: string;
  number: string;
  order_id: string;
  issue_date: string;
  total_quantity: number;
  total_amount: number;
  other_out_number?: string | null;
  remark?: string | null;
  lines?: SubcontractIssueLine[];
}

export interface SubcontractReceipt {
  id: string;
  number: string;
  order_id: string;
  receipt_date: string;
  good_qty: number;
  scrap_qty: number;
  process_unit_price: number;
  process_amount: number;
  material_cost: number;
  unit_cost: number;
  remark?: string | null;
}

export interface PayableStatementRow {
  receipt_id: string;
  receipt_number: string;
  receipt_date: string;
  order_number: string;
  supplier_name?: string;
  product_number?: string;
  product_name?: string;
  good_qty: number;
  process_unit_price: number;
  process_amount: number;
  open_amount: number;
}

export async function getSubcontractListApi(params?: {
  status?: string;
  supplier_id?: string;
}) {
  return requestClient.get<SubcontractOrder[]>('/api/core/subcontract', { params });
}

export async function getSubcontractApi(id: string) {
  return requestClient.get<SubcontractOrder>(`/api/core/subcontract/${id}`);
}

export async function createSubcontractApi(data: {
  supplier_id: string;
  product_id: string;
  warehouse_id: string;
  plan_qty: number;
  process_unit_price?: number;
  due_date?: string;
  work_order_id?: string;
  remark?: string;
}) {
  return requestClient.post<SubcontractOrder>('/api/core/subcontract', data);
}

export async function confirmSubcontractApi(id: string) {
  return requestClient.post<SubcontractOrder>(`/api/core/subcontract/${id}/confirm`);
}

export async function cancelSubcontractApi(id: string) {
  return requestClient.post(`/api/core/subcontract/${id}/cancel`);
}

export async function issueSubcontractApi(
  id: string,
  data: {
    lines: { material_id: string; unit_id?: string; quantity: number }[];
    issue_date?: string;
    remark?: string;
  },
) {
  return requestClient.post<SubcontractIssue>(`/api/core/subcontract/${id}/issue`, data);
}

export async function receiveSubcontractApi(
  id: string,
  data: {
    good_qty: number;
    scrap_qty?: number;
    process_unit_price?: number;
    receipt_date?: string;
    remark?: string;
  },
) {
  return requestClient.post<SubcontractReceipt>(`/api/core/subcontract/${id}/receive`, data);
}

export async function closeSubcontractApi(id: string, remark?: string) {
  return requestClient.post<SubcontractOrder>(`/api/core/subcontract/${id}/close`, {
    remark,
  });
}

export async function convertSubcontractToPurchaseApi(id: string) {
  return requestClient.post<SubcontractOrder>(
    `/api/core/subcontract/${id}/to-purchase`,
  );
}

export async function getPayableStatementApi(supplier_id?: string) {
  return requestClient.get<PayableStatementRow[]>(
    '/api/core/subcontract/payable-statement',
    { params: supplier_id ? { supplier_id } : undefined },
  );
}

export async function registerSubcontractLossApi(
  id: string,
  data: {
    loss_qty: number;
    material_id?: string;
    threshold_rate?: number;
    remark?: string;
  },
) {
  return requestClient.post(`/api/core/subcontract/${id}/loss`, data);
}

export async function registerSubcontractByproductApi(
  id: string,
  data: {
    goods_id: string;
    quantity: number;
    warehouse_id?: string;
    unit_cost?: number;
    remark?: string;
  },
) {
  return requestClient.post(`/api/core/subcontract/${id}/byproduct`, data);
}
