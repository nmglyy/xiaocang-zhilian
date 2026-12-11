# 产品介绍

**销仓智联** 是企业级综合管理系统（以批发商贸为核心场景），十大模块：

| 模块 | 一句话 | 文档入口 |
|------|--------|----------|
| **HCRM** | 线索 → 客户 → 商机报价 → 售后工单 | [HCRM 总览](/crm/overview) |
| **ERP** | 商品 · 采购 · 销售 · 出入库 · 报表 | [ERP 总览](/erp/overview) |
| **WMS** | 库位 · 波次拣货 · 账准对账 | [WMS 总览](/wms/overview) |
| **HR** | 员工合同 · 出勤 · 计提发放 | [HR 总览](/hr/overview) |
| **生产制造** | 计划 → 工单 → 领报工 → 完工成本 | [生产总览](/manufacture/overview) |
| **PLM** | 图文档 · ECN · BOM 生命周期 | [PLM 总览](/plm/overview) |
| **财务** | 出纳 · 往来 · 总账 · 发票 · 外推 | [财务总览](/finance/overview) |
| **门户** | 官网获客 · 租户入口 · 运营台 | [门户总览](/portal/overview) |
| **供应商协同** | 分级 · RFQ · 绩效 · 门户 | [SRM 总览](/srm/overview) |
| **POS** | 开单收款 · 挂单退货 · 团购核销 | [POS](/pos/overview) |

另有 [项目管理](/project/overview)、[审批集成](/system/workflow-notify)、[AI 助手](/system/ai-assistant)、[多租户](/system/tenant)。

## 业务如何串起来

```
CRM 商机/报价 ──► 销售订单 / 出库 ──► 应收收款（财务）
                         │
                         ├─► 库存扣减（进销存）
                         │
需求/订单 ──► MPS/MRP ──► 生产工单 ──► 领料/报工/缴库 ──► 成本凭证
                         │
业务项目（可选）◄────────┴── 单据挂项目号 ──► 总账辅助核算 / 项目看板
```

- **不挂项目**：进销存与生产主流程仍可跑通；项目看板不归集该笔。
- **挂项目**：销售 / 工单 / 收付款等写入核算项目，凭证带 `aux_project`，项目损益可追。

## 适合谁读

| 角色 | 建议章节 |
|------|----------|
| 首次使用的管理员 | [快速上手](./quick-start)、[登录与门户](./login)、[用户与权限](/system/users-roles) |
| 销售 / 客服 | [CRM](/crm/overview)、[销售](/erp/sales) |
| 仓管 / 采购 | [ERP](/erp/overview)、[WMS](/wms/overview)、[采购](/erp/purchase)、[SRM](/srm/overview) |
| 生产计划 / 车间 | [生产管理](/manufacture/overview)、[PLM](/plm/overview) |
| 人事 / HR | [HR](/hr/overview) |
| 财务 / 实施 | [财务管理](/finance/overview)、[税务发票](/finance/plugins)、[审批](/system/workflow-notify) |
| 项目经理 / PMO | [项目管理](/project/overview) |
| 收银员 | [POS](/pos/overview) |
| 市场 / 运营 | [门户](/portal/overview) |

## 入口地址（示例）

| 系统 | 说明 |
|------|------|
| 平台门户 | 管理租户，如 `https://admin.ld3.cc` |
| 租户后台 | 业务管理，如 `https://heyi.ld3.cc` |
| POS | 收银端，通常为租户域名下的 `/pos` |
| 文档站 | 本操作说明（当前站点） |

具体域名以你们部署环境为准。

## 模块阅读顺序建议

```
指南 → HCRM → ERP → WMS → HR → 生产 → PLM → 财务 → 门户 → SRM → 项目 → POS → 系统 → FAQ
```
