from datetime import date, datetime
from decimal import Decimal
from typing import List, Optional

from ninja import Schema


class DashboardOverviewSchema(Schema):
    today_sales_amount: Decimal = Decimal("0")
    today_purchase_amount: Decimal = Decimal("0")
    today_receipt_amount: Decimal = Decimal("0")
    today_payment_amount: Decimal = Decimal("0")
    inventory_amount: Decimal = Decimal("0")
    inventory_quantity: float = 0
    receivable_amount: Decimal = Decimal("0")
    payable_amount: Decimal = Decimal("0")
    todo_count: int = 0
    sales_order_count: int = 0
    purchase_order_count: int = 0


class DashboardWarningCardSchema(Schema):
    key: str
    title: str
    count: int = 0
    description: str = ""


class DashboardWarningItemSchema(Schema):
    key: str
    title: str
    business_number: Optional[str] = None
    business_name: str
    secondary_text: Optional[str] = None
    value: str


class DashboardWarningsSchema(Schema):
    cards: List[DashboardWarningCardSchema]
    items: List[DashboardWarningItemSchema]


class DashboardWarningDetailSchema(Schema):
    key: str
    title: str
    business_number: Optional[str] = None
    business_name: str
    warehouse_name: Optional[str] = None
    secondary_text: Optional[str] = None
    value: str
    threshold: Optional[str] = None
    status_text: Optional[str] = None


class DashboardTodoItemSchema(Schema):
    ticket_id: str
    title: str
    workflow_name: str = ""
    state_name: str = ""
    business_type: Optional[str] = None
    business_id: Optional[str] = None
    business_number: Optional[str] = None
    business_status: Optional[str] = None
    applicant: Optional[str] = None
    created_at: Optional[datetime] = None


class DashboardTodosSchema(Schema):
    items: List[DashboardTodoItemSchema]


class DashboardTrendPointSchema(Schema):
    date: date
    sales_amount: Decimal = Decimal("0")
    purchase_amount: Decimal = Decimal("0")
    receipt_amount: Decimal = Decimal("0")
    payment_amount: Decimal = Decimal("0")


class DashboardTrendsSchema(Schema):
    days: int
    points: List[DashboardTrendPointSchema]


class DashboardRankingItemSchema(Schema):
    label: str
    amount: Decimal = Decimal("0")
    quantity: float = 0


class DashboardRankingsSchema(Schema):
    top_goods: List[DashboardRankingItemSchema]
    top_clients: List[DashboardRankingItemSchema]
    top_suppliers: List[DashboardRankingItemSchema]
