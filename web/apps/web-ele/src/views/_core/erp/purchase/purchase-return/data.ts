import { z } from '#/adapter/form';
import type { VbenFormSchema } from '#/adapter/form';

/**
 * 采购退货单搜索表单 Schema
 */
export function usePurchaseReturnSearchSchema(): VbenFormSchema[] {
  return [
    {
      fieldName: 'number',
      label: '单据编号',
      component: 'Input',
      componentProps: {
        placeholder: '请输入单据编号',
        clearable: true,
      },
    },
    {
      fieldName: 'supplier_id',
      label: '供应商',
      component: 'Select',
      componentProps: {
        placeholder: '请选择供应商',
        clearable: true,
      },
    },
    {
      fieldName: 'warehouse_id',
      label: '仓库',
      component: 'Select',
      componentProps: {
        placeholder: '请选择仓库',
        clearable: true,
      },
    },
    {
      fieldName: 'purchase_in_id',
      label: '来源入库单',
      component: 'Select',
      componentProps: {
        placeholder: '请选择来源入库单',
        clearable: true,
      },
    },
    {
      fieldName: 'status',
      label: '状态',
      component: 'Select',
      componentProps: {
        placeholder: '请选择状态',
        options: [
          { label: '草稿', value: 'draft' },
          { label: '待审核', value: 'pending' },
          { label: '已审核', value: 'approved' },
          { label: '已出库', value: 'completed' },
          { label: '已取消', value: 'cancelled' },
        ],
        clearable: true,
      },
    },
    {
      fieldName: 'dateRange',
      label: '日期范围',
      component: 'DatePicker',
      componentProps: {
        type: 'daterange',
        'range-separator': '至',
        'start-placeholder': '开始日期',
        'end-placeholder': '结束日期',
        format: 'YYYY-MM-DD',
        'value-format': 'YYYY-MM-DD',
      },
    },
  ];
}

/**
 * 采购退货单表单 Schema
 */
export function usePurchaseReturnFormSchema(): VbenFormSchema[] {
  return [
    {
      fieldName: 'number',
      label: '单据编号',
      component: 'Input',
      componentProps: {
        disabled: true,
        placeholder: '自动生成',
      },
    },
    {
      fieldName: 'return_date',
      label: '退货日期',
      component: 'DatePicker',
      rules: z.string().min(1, '请选择处理日期'),
      componentProps: {
        valueFormat: 'YYYY-MM-DD',
        placeholder: '请选择退货日期',
      },
    },
    {
      fieldName: 'warehouse_id',
      label: '仓库',
      component: 'Select',
      rules: z.string().min(1, '请选择仓库'),
      componentProps: {
        options: [],
        placeholder: '请选择仓库',
        clearable: true,
      },
    },
    {
      fieldName: 'supplier_id',
      label: '供应商',
      component: 'Select',
      rules: z.string().min(1, '请选择供应商'),
      componentProps: {
        options: [],
        placeholder: '请选择供应商',
        clearable: true,
      },
    },
    {
      fieldName: 'purchase_in_id',
      label: '来源入库单',
      component: 'Select',
      componentProps: {
        options: [],
        placeholder: '请选择来源入库单（无来源须勾选例外）',
        clearable: true,
      },
    },
    {
      fieldName: 'orphan_allowed',
      label: '无来源例外',
      component: 'Switch',
      defaultValue: false,
      componentProps: {
        activeText: '允许',
        inactiveText: '否',
      },
    },
    {
      fieldName: 'orphan_reason',
      label: '例外原因',
      component: 'Input',
      componentProps: {
        placeholder: '无来源退货时必填',
      },
    },
    {
      fieldName: 'project_id',
      label: '项目',
      component: 'Select',
      componentProps: {
        options: [],
        placeholder: '请选择项目',
        clearable: true,
        filterable: true,
      },
    },
    {
      fieldName: 'project_name',
      label: '项目名称',
      component: 'Input',
      dependencies: {
        show: () => false,
        triggerFields: ['project_id'],
      },
    },
    {
      fieldName: 'remark',
      label: '备注',
      component: 'Textarea',
      componentProps: {
        placeholder: '请输入备注',
        rows: 3,
      },
    },
  ];
}

/**
 * 获取状态标签类型
 */
export function getStatusType(status: string): 'success' | 'warning' | 'danger' | 'info' | 'primary' {
  const typeMap: Record<string, 'success' | 'warning' | 'danger' | 'info' | 'primary'> = {
    draft: 'info',
    pending: 'warning',
    approved: 'success',
    completed: 'success',
    cancelled: 'danger',
  };
  return typeMap[status] || 'info';
}

/**
 * 获取状态显示文本
 */
export function getStatusLabel(status: string): string {
  const labelMap: Record<string, string> = {
    draft: '草稿',
    pending: '待审核',
    approved: '已审核',
    completed: '已完成',
    cancelled: '已取消',
  };
  return labelMap[status] || status;
}

/**
 * 格式化金额
 */
export function formatAmount(amount: number | string): string {
  const num = typeof amount === 'string' ? parseFloat(amount) : amount;
  return num?.toFixed(2) || '0.00';
}

/**
 * 格式化日期
 */
export function formatDate(date: string | Date | undefined): string {
  if (!date) return '-';
  const d = new Date(date);
  return d.toLocaleDateString('zh-CN');
}
