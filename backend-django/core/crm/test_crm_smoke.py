#!/usr/bin/env python
# -*- coding: utf-8 -*-
"""CRM P0 smoke tests (service-level, no HTTP)."""
from datetime import timedelta
from decimal import Decimal

from django.test import SimpleTestCase
from django.utils import timezone

from core.crm.crm_model import CrmAccountProfile, CrmActivity, CrmLead, CrmOpportunity
from core.crm import crm_service as svc
from core.erp.base_model import Client
from core.tests.tenant_test_base import TenantTestBase
from core.user.user_model import User


class _Req:
    """
    模拟 ninja 请求：request.auth 直接就是 User 实例。

    之前这里传的是只带 id/is_superuser 的桩对象，统一数据权限
    （resolve_data_scope）要读 user.core_roles 时会直接 AttributeError，
    测的其实是桩而不是真实权限链路。
    """

    def __init__(self, user):
        self.auth = user


class CrmP0SmokeTests(TenantTestBase):
    def setUp(self):
        self.user = User.objects.create(
            username="crm_smoke_user",
            password="x",
            name="CRM测试",
            is_superuser=True,
            is_active=True,
        )
        self.req = _Req(self.user)
        svc.ensure_default_stages(self.req)

    def test_lead_convert_creates_client_and_opportunity(self):
        lead = CrmLead.objects.create(
            name="张三",
            phone="13800001111",
            company="测试公司",
            owner_id=self.user.id,
            budget=Decimal("1000"),
            sys_creator_id=self.user.id,
        )

        class Data:
            create_opportunity = True
            opportunity_name = None
            amount = None
            stage_id = None
            client_id = None

        result = svc.convert_lead(self.req, lead, Data())
        self.assertEqual(result["lead"].status, "converted")
        self.assertIsNotNone(result["client"].id)
        self.assertIsNotNone(result["profile"].id)
        self.assertIsNotNone(result["opportunity"])
        self.assertEqual(result["opportunity"].client_id, result["client"].id)
        self.assertIsNotNone(result.get("contact"))
        self.assertEqual(result["contact"].name, "张三")
        self.assertTrue(result["contact"].is_primary)
        result["client"].refresh_from_db()
        self.assertEqual(result["client"].contact, "张三")

    def test_multi_contacts_and_primary_sync(self):
        from core.crm.crm_model import CrmContact

        client = Client.objects.create(
            number=Client.get_number(),
            name="联系人客户",
            phone="13700003333",
            sys_creator_id=self.user.id,
        )

        class C1:
            client_id = str(client.id)
            name = "决策人甲"
            phone = "13700003333"
            email = None
            title = "总经理"
            role = "decision"
            is_primary = True
            wecom_external_userid = None
            remark = None

        class C2:
            client_id = str(client.id)
            name = "采购乙"
            phone = "13700004444"
            email = "b@test.com"
            title = "采购"
            role = "buyer"
            is_primary = False
            wecom_external_userid = None
            remark = None

        a = svc.create_contact(self.req, C1())
        b = svc.create_contact(self.req, C2())
        self.assertTrue(a.is_primary)
        self.assertFalse(b.is_primary)
        svc.set_primary_contact(self.req, b)
        a.refresh_from_db()
        b.refresh_from_db()
        client.refresh_from_db()
        self.assertFalse(a.is_primary)
        self.assertTrue(b.is_primary)
        self.assertEqual(client.contact, "采购乙")
        self.assertEqual(client.phone, "13700004444")
        data = svc.build_customer_360(str(client.id))
        self.assertEqual(len(data["contacts"]), 2)
        self.assertEqual(CrmContact.objects.filter(client_id=client.id, is_deleted=False).count(), 2)

    def test_activity_syncs_follow_time(self):
        client = Client.objects.create(
            number=Client.get_number(),
            name="跟进客户",
            phone="13900002222",
            sys_creator_id=self.user.id,
        )
        profile = svc.get_or_create_profile(client, owner_id=self.user.id)
        now = timezone.now()
        act = CrmActivity.objects.create(
            activity_type="follow",
            related_type="client",
            related_id=str(client.id),
            title="电话跟进",
            status="done",
            done_at=now,
            next_follow_at=now,
            owner_id=self.user.id,
            sys_creator_id=self.user.id,
        )
        svc.sync_related_follow_times("client", str(client.id), last_follow_at=now, next_follow_at=now)
        profile.refresh_from_db()
        self.assertIsNotNone(profile.last_follow_at)
        self.assertEqual(act.related_id, str(client.id))

    def test_customer_360_shape(self):
        client = Client.objects.create(
            number=Client.get_number(),
            name="360客户",
            phone="13700003333",
            sys_creator_id=self.user.id,
        )
        svc.get_or_create_profile(client, owner_id=self.user.id)
        data = svc.build_customer_360(str(client.id))
        self.assertEqual(data["client"]["name"], "360客户")
        self.assertIn("timeline", data)
        self.assertIn("opportunities", data)
        self.assertIn("tickets", data)
        self.assertIn("contacts", data)
        self.assertIn("journey_phases", data)
        self.assertIn("phase_summary", data)
        self.assertIsInstance(data["contacts"], list)

    def test_pool_reclaim_claim_assign(self):
        from datetime import timedelta

        client = Client.objects.create(
            number=Client.get_number(),
            name="公海客户",
            phone="13600004444",
            level="normal",
            sys_creator_id=self.user.id,
        )
        profile = svc.get_or_create_profile(client, owner_id=self.user.id)
        old = timezone.now() - timedelta(days=45)
        CrmAccountProfile.objects.filter(id=profile.id).update(
            last_follow_at=old,
            pool_protected_until=None,
            pool_status="private",
        )
        result = svc.reclaim_stale_accounts(dry_run=False)
        self.assertGreaterEqual(result["count"], 1)
        profile.refresh_from_db()
        self.assertEqual(profile.pool_status, "public")
        self.assertIsNone(profile.owner_id)

        claimed = svc.claim_account(self.req, str(profile.id))
        self.assertEqual(claimed.pool_status, "private")
        self.assertEqual(str(claimed.owner_id), str(self.user.id))
        self.assertIsNotNone(claimed.pool_protected_until)

        svc.release_account(self.req, str(profile.id), reason="test")
        profile.refresh_from_db()
        self.assertEqual(profile.pool_status, "public")

        other = User.objects.create(
            username="crm_assignee",
            password="x",
            name="被分配人",
            is_superuser=False,
            is_active=True,
        )
        assigned = svc.assign_accounts(self.req, [str(profile.id)], str(other.id))
        self.assertEqual(assigned["count"], 1)
        profile.refresh_from_db()
        self.assertEqual(str(profile.owner_id), str(other.id))
        self.assertEqual(profile.pool_status, "private")

    def test_ticket_create_and_sla_transition(self):
        client = Client.objects.create(
            number=Client.get_number(),
            name="售后客户",
            phone="13500005555",
            sys_creator_id=self.user.id,
        )

        class Data:
            client_id = str(client.id)
            subject = "屏幕故障"
            ticket_type = "repair"
            priority = "high"
            channel = "manual"
            contact_name = None
            contact_phone = None
            description = "无法开机"
            order_ref_type = "none"
            order_ref_id = None
            order_ref_no = None
            goods_name = None
            serial_no = None
            warranty_status = "unknown"
            assignee_id = str(self.user.id)
            appointment_at = None
            address = None
            remark = None

        ticket = svc.create_ticket(self.req, Data())
        self.assertTrue(ticket.ticket_no.startswith("SV"))
        self.assertEqual(ticket.status, "assigned")
        self.assertIsNotNone(ticket.sla_first_response_at)
        self.assertIsNotNone(ticket.sla_resolve_at)

        ticket = svc.transition_ticket(self.req, ticket, "processing")
        self.assertEqual(ticket.status, "processing")
        self.assertIsNotNone(ticket.first_responded_at)

        ticket = svc.transition_ticket(self.req, ticket, "closed", note="已换屏")
        self.assertEqual(ticket.status, "closed")
        self.assertIsNotNone(ticket.resolved_at)

        data = svc.build_customer_360(str(client.id))
        self.assertTrue(any(t["ticket_no"] == ticket.ticket_no for t in data["tickets"]))

    def test_ticket_link_erp_return_and_sync(self):
        from datetime import date

        from core.erp.base_model import Warehouse
        from core.erp.sales_model import SalesReturn

        client = Client.objects.create(
            number=Client.get_number(),
            name="退货客户",
            phone="13600006666",
            sys_creator_id=self.user.id,
        )
        warehouse = Warehouse.objects.create(number=Warehouse.get_number(), name="CRM退货仓")

        class Data:
            client_id = str(client.id)
            subject = "要求退货"
            ticket_type = "return"
            priority = "medium"
            channel = "manual"
            contact_name = None
            contact_phone = None
            description = None
            order_ref_type = "none"
            order_ref_id = None
            order_ref_no = None
            goods_name = None
            serial_no = None
            warranty_status = "unknown"
            assignee_id = str(self.user.id)
            appointment_at = None
            address = None
            remark = None

        ticket = svc.create_ticket(self.req, Data())
        ticket = svc.transition_ticket(self.req, ticket, "processing")

        sret = SalesReturn.objects.create(
            number=SalesReturn.get_number(),
            client_id=client.id,
            warehouse_id=warehouse.id,
            return_date=date.today(),
            total_amount=Decimal("100.00"),
            status="pending",
            sys_creator_id=self.user.id,
        )

        class LinkData:
            related_erp_return_id = str(sret.id)
            related_erp_return_no = None
            related_pos_refund_id = None
            related_pos_refund_no = None

        ticket = svc.link_ticket_return(self.req, ticket, LinkData())
        self.assertEqual(ticket.status, "pending_return")
        self.assertEqual(ticket.related_erp_return_id, str(sret.id))

        candidates = svc.list_ticket_return_candidates(ticket)
        self.assertTrue(any(c["id"] == str(sret.id) for c in candidates))

        result = svc.sync_ticket_return_status(self.req, ticket)
        self.assertFalse(result["changed"])

        sret.status = "completed"
        sret.save(update_fields=["status", "sys_update_datetime"])
        ticket.refresh_from_db()
        result = svc.sync_ticket_return_status(self.req, ticket)
        self.assertTrue(result["changed"])
        ticket.refresh_from_db()
        self.assertEqual(ticket.status, "pending_confirm")

    def test_overdue_notify_marks_activity(self):
        from datetime import timedelta
        from unittest.mock import patch

        act = CrmActivity.objects.create(
            activity_type="task",
            related_type="lead",
            related_id="00000000-0000-0000-0000-000000000001",
            title="逾期测试",
            status="open",
            due_at=timezone.now() - timedelta(hours=2),
            owner_id=self.user.id,
            sys_creator_id=self.user.id,
        )
        with patch("core.message.message_service.NotifyService.send", return_value={"site": True}):
            result = svc.notify_overdue_activities(channels=["site"])
        self.assertEqual(result["notified"], 1)
        act.refresh_from_db()
        self.assertIsNotNone(act.overdue_notified_at)

    def test_wecom_bind_lookup_and_event_lead(self):
        from core.crm import wecom_contact_service as wecom_svc

        client = Client.objects.create(
            number=Client.get_number(),
            name="企微客户",
            phone="13900001111",
            sys_creator_id=self.user.id,
        )
        profile = wecom_svc.bind_external_userid(
            self.req, client_id=str(client.id), external_userid="ext_user_001"
        )
        self.assertEqual(profile.wecom_external_userid, "ext_user_001")
        looked = wecom_svc.lookup_by_external_userid("ext_user_001")
        self.assertTrue(looked["bound"])
        self.assertEqual(looked["client_id"], str(client.id))

        sidebar = wecom_svc.get_sidebar_payload(self.req, "ext_user_001")
        self.assertEqual(sidebar["mode"], "bound")
        self.assertEqual(sidebar["client_id"], str(client.id))
        self.assertIn("portrait", sidebar)
        self.assertIn("materials", sidebar)
        self.assertIsInstance(sidebar["recent_follows"], list)

        event = wecom_svc.handle_external_contact_event(
            self.req,
            {
                "ChangeType": "add_external_contact",
                "ExternalUserID": "ext_user_002",
                "Name": "新好友",
                "Phone": "13800002222",
            },
        )
        self.assertEqual(event["action"], "lead_created")
        self.assertIsNotNone(event["lead_id"])
        lead = CrmLead.objects.get(id=event["lead_id"])
        self.assertEqual(lead.source, "wecom")
        self.assertIn("wecom:ext_user_002", lead.remark or "")

    def test_contact_way_state_creates_tagged_lead(self):
        from core.crm import wecom_contact_service as wecom_svc
        from core.crm.crm_model import CrmWecomContactWay

        way = CrmWecomContactWay.objects.create(
            name="门店A活码",
            code="store_a",
            state="store_a",
            lead_source="wecom",
            lead_tag="门店A",
            owner_id=self.user.id,
            is_active=True,
            sys_creator_id=self.user.id,
        )
        event = wecom_svc.handle_external_contact_event(
            self.req,
            {
                "ChangeType": "add_external_contact",
                "ExternalUserID": "ext_way_001",
                "Name": "企微客户",
                "State": "store_a",
            },
        )
        self.assertEqual(event["action"], "lead_created")
        self.assertEqual(event.get("contact_way_code"), "store_a")
        lead = CrmLead.objects.get(id=event["lead_id"])
        self.assertEqual(lead.intent_category, "门店A")
        self.assertIn("contact_way:store_a", lead.remark or "")
        way.refresh_from_db()
        self.assertEqual(way.lead_count, 1)
        self.assertIsNotNone(way.last_lead_at)

    def test_assign_rule_resolve_round_robin(self):
        from core.crm.crm_assign_service import resolve_assign
        from core.crm.crm_model import CrmAssignRule
        from core.user.user_model import User

        u2 = User.objects.create(
            username="assign_rr_b",
            password="x",
            name="轮询B",
            is_superuser=False,
            is_active=True,
        )
        rule = CrmAssignRule.objects.create(
            name="企微轮询",
            priority=10,
            is_active=True,
            match_source="wecom",
            strategy=CrmAssignRule.STRATEGY_ROUND_ROBIN,
            assignee_user_ids=[str(self.user.id), str(u2.id)],
            rr_cursor=0,
            sys_creator_id=self.user.id,
        )
        first = resolve_assign(source="wecom", fallback_owner_id=None)
        second = resolve_assign(source="wecom", fallback_owner_id=None)
        self.assertTrue(first["matched"])
        self.assertEqual(first["owner_id"], str(self.user.id))
        self.assertEqual(second["owner_id"], str(u2.id))
        rule.refresh_from_db()
        self.assertEqual(rule.rr_cursor, 0)

        pub = CrmAssignRule.objects.create(
            name="特定活码进公海",
            priority=1,
            is_active=True,
            match_source="wecom",
            match_contact_way_code="store_x",
            strategy=CrmAssignRule.STRATEGY_TO_PUBLIC,
            sys_creator_id=self.user.id,
        )
        got = resolve_assign(
            source="wecom",
            contact_way_code="store_x",
            fallback_owner_id=str(self.user.id),
        )
        self.assertEqual(got["rule_id"], str(pub.id))
        self.assertIsNone(got["owner_id"])
        self.assertEqual(got["pool_status"], "public")

    def test_contact_way_welcome_and_round_robin_helpers(self):
        from core.crm import wecom_contact_service as wecom_svc
        from core.crm.crm_model import CrmWecomContactWay

        way = CrmWecomContactWay.objects.create(
            name="轮询活码",
            code="rr_01",
            state="rr_01",
            wecom_userids=["u1", "u2", "u3"],
            reception_strategy=CrmWecomContactWay.RECEPTION_ROUND_ROBIN,
            reception_daily_limit=1,
            rr_cursor=0,
            welcome_enabled=True,
            welcome_text="你好，欢迎咨询",
            welcome_link_title="官网",
            welcome_link_url="https://example.com",
            owner_id=self.user.id,
            is_active=True,
            sys_creator_id=self.user.id,
        )
        self.assertEqual(wecom_svc.resolve_sync_userids(way), ["u1"])
        payload = wecom_svc.build_welcome_payload(way, "WELCOME_CODE_X")
        self.assertEqual(payload["welcome_code"], "WELCOME_CODE_X")
        self.assertEqual(payload["text"]["content"], "你好，欢迎咨询")
        self.assertEqual(payload["attachments"][0]["msgtype"], "link")

        from core.crm.crm_model import CrmWecomMaterial

        img = CrmWecomMaterial.objects.create(
            name="欢迎图",
            msg_type=CrmWecomMaterial.TYPE_IMAGE,
            text="看图了解",
            image_url="https://example.com/a.jpg",
            image_pic_url="https://wework.qpic.cn/cached.jpg",
            is_active=True,
            sys_creator_id=self.user.id,
        )
        way.welcome_material_id = img.id
        way.save(update_fields=["welcome_material_id"])
        img_payload = wecom_svc.build_welcome_payload(way, "WELCOME_CODE_IMG")
        self.assertEqual(img_payload["text"]["content"], "看图了解")
        self.assertEqual(img_payload["attachments"][0]["msgtype"], "image")
        self.assertEqual(
            img_payload["attachments"][0]["image"]["pic_url"],
            "https://wework.qpic.cn/cached.jpg",
        )

        way.reception_daily_stats = {"date": wecom_svc._today_str(), "counts": {"u1": 1}}
        way.save(update_fields=["reception_daily_stats"])
        self.assertEqual(wecom_svc.resolve_sync_userids(way), ["u2"])

        wecom_svc.advance_round_robin(way, resync=False)
        way.refresh_from_db()
        self.assertEqual(way.rr_cursor, 1)

    def test_crm_report_summary_shape(self):
        report = svc.build_crm_report_summary(self.req, days=30)
        self.assertIn("funnel", report)
        self.assertIn("activity", report)
        self.assertIn("ticket", report)
        self.assertIn("wecom", report)
        self.assertIn("leads", report["funnel"])
        self.assertIn("stages", report["funnel"])
        self.assertIn("by_owner", report["activity"])

    def test_crm_dashboard_reconcile_shape(self):
        dash = svc.build_crm_dashboard(self.req, days=30)
        self.assertIn("customer", dash)
        self.assertIn("by_stage", dash["customer"])
        self.assertIn("service", dash)
        self.assertIn("engineer_stats", dash["service"])
        self.assertIn("reconcile", dash)
        self.assertIn("crm_won_amount", dash["reconcile"])
        self.assertIn("erp_sales_amount", dash["reconcile"])
        self.assertIn("pos_sales_amount", dash["reconcile"])
        self.assertIn("contact_ways", dash["wecom"])
        self.assertFalse(dash["outbound"]["enabled"])

    def test_visit_dispatch_checkin_complete(self):
        from datetime import timedelta
        from unittest.mock import patch

        client = Client.objects.create(
            number=Client.get_number(),
            name="上门客户",
            phone="13400007777",
            sys_creator_id=self.user.id,
        )

        class Data:
            client_id = str(client.id)
            subject = "上门安装"
            ticket_type = "install"
            priority = "medium"
            channel = "manual"
            contact_name = None
            contact_phone = None
            description = None
            order_ref_type = "none"
            order_ref_id = None
            order_ref_no = None
            goods_name = None
            serial_no = None
            warranty_status = "unknown"
            assignee_id = None
            appointment_at = None
            address = None
            remark = None

        with patch("core.message.message_service.NotifyService.send", return_value={"site": True}):
            ticket = svc.create_ticket(self.req, Data())
            ticket = svc.dispatch_visit(
                self.req,
                ticket,
                assignee_id=str(self.user.id),
                appointment_at=timezone.now() + timedelta(hours=2),
                address="测试路 1 号",
            )
            self.assertEqual(ticket.status, "pending_visit")
            self.assertEqual(str(ticket.assignee_id), str(self.user.id))

            ticket = svc.accept_visit(self.req, ticket)
            self.assertIsNotNone(ticket.accepted_at)

            ticket = svc.checkin_visit(self.req, ticket, lat=31.2, lng=121.5, address="现场")
            self.assertEqual(ticket.status, "visiting")
            self.assertIsNotNone(ticket.checkin_at)

            pool = svc.list_engineer_pool(self.req)
            self.assertTrue(any(str(t.id) == str(ticket.id) for t in pool))

            ticket = svc.complete_visit(
                self.req,
                ticket,
                service_note="安装完成，调试正常",
                fault_phenomenon="新机安装",
                treatment_measures="安装并培训",
                parts_replaced="支架x1",
            )
            self.assertEqual(ticket.status, "pending_confirm")
            self.assertIsNotNone(ticket.checkout_at)
            self.assertIn("安装完成", ticket.service_note)

    def test_warranty_evaluate_and_parts_register(self):
        from datetime import date, timedelta

        from core.erp.base_model import Warehouse
        from core.erp.sales_model import SalesOut

        client = Client.objects.create(
            number=Client.get_number(),
            name="质保客户",
            phone="13300008888",
            sys_creator_id=self.user.id,
        )
        warehouse = Warehouse.objects.create(number=Warehouse.get_number(), name="CRM质保仓")
        so = SalesOut.objects.create(
            number=SalesOut.get_number(),
            client_id=client.id,
            warehouse_id=warehouse.id,
            out_date=date.today() - timedelta(days=30),
            total_amount=Decimal("1000"),
            status="completed",
            sys_creator_id=self.user.id,
        )

        class Data:
            client_id = str(client.id)
            subject = "保修"
            ticket_type = "repair"
            priority = "medium"
            channel = "manual"
            contact_name = None
            contact_phone = None
            description = None
            order_ref_type = "sales_out"
            order_ref_id = str(so.id)
            order_ref_no = so.number
            goods_name = "空调"
            serial_no = None
            warranty_status = "unknown"
            assignee_id = str(self.user.id)
            appointment_at = None
            address = None
            remark = None

        ticket = svc.create_ticket(self.req, Data())
        result = svc.evaluate_warranty(self.req, ticket, warranty_months=12)
        self.assertEqual(result["warranty_status"], "in")
        self.assertEqual(result["warranty_start_date"], so.out_date.isoformat())
        ticket.refresh_from_db()
        self.assertEqual(ticket.warranty_status, "in")

        ticket = svc.register_ticket_parts(
            self.req,
            ticket,
            items=[{"name": "电容", "qty": 2}],
            hang_pending_parts=True,
        )
        self.assertEqual(ticket.status, "pending_parts")
        self.assertEqual(len(ticket.parts_items), 1)
        ticket = svc.resume_from_parts(self.req, ticket, to_status="processing")
        self.assertEqual(ticket.status, "processing")

    def test_tag_rules_and_segment_coupon(self):
        from datetime import timedelta
        from unittest.mock import patch

        from core.crm import crm_segment_service as seg_svc
        from core.crm.crm_model import CrmSegment
        from core.pos.pos_model import PosCoupon, PosCustomer

        client = Client.objects.create(
            number=Client.get_number(),
            name="分群客户",
            phone="13200009999",
            sys_creator_id=self.user.id,
        )
        profile = svc.get_or_create_profile(client, owner_id=self.user.id)
        PosCustomer.objects.create(
            client_id=client.id,
            total_consumption=Decimal("6000"),
            total_orders=6,
            last_purchase_date=timezone.now() - timedelta(days=90),
            sys_creator_id=self.user.id,
        )
        seg_svc.ensure_default_tag_rules(self.req)
        result = seg_svc.apply_tag_rules(dry_run=False, limit=100)
        self.assertGreaterEqual(result["scanned"], 1)
        profile.refresh_from_db()
        self.assertTrue(any(t in (profile.tags or []) for t in ("高价值", "忠诚客户", "沉睡")))

        segment = CrmSegment.objects.create(
            name="高价值沉睡",
            code="hv_dormant",
            filters={"tags_any": ["高价值"], "min_consumption": 1000},
            sys_creator_id=self.user.id,
        )
        preview = seg_svc.preview_segment_by_id(str(segment.id), limit=50)
        self.assertGreaterEqual(preview["count"], 1)

        start = timezone.now()
        end = start + timedelta(days=7)
        with patch("core.message.message_service.NotifyService.send", return_value={}):
            issued = seg_svc.issue_segment_coupons(
                self.req,
                str(segment.id),
                {
                    "name": "唤醒券",
                    "coupon_type": "cash",
                    "discount_value": 20,
                    "min_amount": 0,
                    "start_date": start,
                    "end_date": end,
                    "max_usage": 1,
                },
                limit=50,
            )
        self.assertGreaterEqual(issued["count"], 1)
        self.assertTrue(PosCoupon.objects.filter(name="唤醒券", client_id=client.id, is_deleted=False).exists())

    def test_notify_orchestration_intent_and_policy(self):
        from unittest.mock import patch

        from core.crm import crm_notify_service as notify_svc
        from core.crm.crm_model import CrmNotifyLog, CrmNotifyPolicy

        policies = notify_svc.ensure_default_notify_policies(self.req)
        self.assertGreaterEqual(len(policies), 5)
        self.assertTrue(CrmNotifyPolicy.objects.filter(intent="crm_ticket_event").exists())

        with patch("core.message.message_service.NotifyService.send", return_value={"wechat": True}) as mocked:
            result = notify_svc.notify_by_intent(
                "crm_ticket_event",
                recipient_ids=[str(self.user.id)],
                title="工单测试通知",
                content="编排中心测试",
                link_type="crm_ticket",
                link_id="test-ticket",
            )
        self.assertTrue(result["success"])
        self.assertTrue(mocked.called)
        # voice 不得出现在通道中
        for call in mocked.call_args_list:
            channels = call.kwargs.get("channels") or (call.args[3] if len(call.args) > 3 else [])
            self.assertNotIn("voice", channels)
        self.assertTrue(
            CrmNotifyLog.objects.filter(
                intent="crm_ticket_event",
                recipient_id=str(self.user.id),
                success=True,
                is_deleted=False,
            ).exists()
        )

        # 频控：短时间内再次成功发送应被跳过
        with patch("core.message.message_service.NotifyService.send", return_value={"site": True}) as mocked2:
            result2 = notify_svc.notify_by_intent(
                "crm_ticket_event",
                recipient_ids=[str(self.user.id)],
                title="工单测试通知2",
                content="应被频控",
            )
        self.assertFalse(result2["success"])
        self.assertFalse(mocked2.called)
        self.assertTrue(
            CrmNotifyLog.objects.filter(
                intent="crm_ticket_event",
                recipient_id=str(self.user.id),
                skipped_reason="rate_limited",
            ).exists()
        )

    def test_wecom_external_event_lost_and_ops_summary(self):
        from unittest.mock import patch

        from core.crm import wecom_contact_service as wecom_svc
        from core.crm.crm_model import CrmWecomContactWay
        from core.crm.crm_notify_service import ensure_default_notify_policies

        ensure_default_notify_policies(self.req)
        client = Client.objects.create(
            number=Client.get_number(),
            name="企微流失客户",
            phone="13700003333",
            sys_creator_id=self.user.id,
        )
        profile = svc.get_or_create_profile(client, owner_id=self.user.id, source="wecom")
        way = CrmWecomContactWay.objects.create(
            name="门店活码A",
            code="STORE_A",
            state="st_store_a",
            lead_source="wecom",
            owner_id=self.user.id,
            sys_creator_id=self.user.id,
        )
        profile.wecom_external_userid = "ext_lost_001"
        profile.wecom_friend_status = "active"
        profile.wecom_contact_way_code = way.code
        profile.save(
            update_fields=[
                "wecom_external_userid",
                "wecom_friend_status",
                "wecom_contact_way_code",
                "sys_update_datetime",
            ]
        )

        with patch("core.crm.wecom_contact_service._notify_wecom_ops"):
            result = wecom_svc.handle_external_contact_event(
                self.req,
                {
                    "ChangeType": "del_external_contact",
                    "ExternalUserID": "ext_lost_001",
                    "UserID": "emp_001",
                },
            )
        self.assertEqual(result["action"], "marked_lost")
        profile.refresh_from_db()
        self.assertEqual(profile.wecom_friend_status, "lost")
        self.assertIsNotNone(profile.wecom_lost_at)
        self.assertEqual(profile.wecom_external_userid, "ext_lost_001")
        way.refresh_from_db()
        self.assertGreaterEqual(way.lost_count, 1)

        summary = wecom_svc.build_wecom_ops_summary(self.req, days=30)
        self.assertGreaterEqual(summary["summary"]["bound_accounts"], 1)
        self.assertGreaterEqual(summary["summary"]["lost_friends"], 1)
        self.assertTrue(any(x["code"] == "STORE_A" for x in summary["contact_ways"]))

    def test_wecom_add_event_creates_lead_with_contact_way(self):
        from unittest.mock import patch

        from core.crm import wecom_contact_service as wecom_svc
        from core.crm.crm_model import CrmWecomContactWay

        way = CrmWecomContactWay.objects.create(
            name="展会活码",
            code="EXPO_01",
            state="st_expo_01",
            lead_tag="展会",
            lead_source="wecom",
            owner_id=self.user.id,
            sys_creator_id=self.user.id,
        )
        with patch("core.crm.wecom_contact_service._notify_wecom_ops"):
            result = wecom_svc.handle_external_contact_event(
                self.req,
                {
                    "ChangeType": "add_external_contact",
                    "ExternalUserID": "ext_new_002",
                    "UserID": self.user.wecom_userid or "",
                    "State": way.state,
                    "Name": "展会访客",
                },
            )
        self.assertEqual(result["action"], "lead_created")
        self.assertEqual(result.get("contact_way_code"), "EXPO_01")
        lead = CrmLead.objects.filter(id=result["lead_id"], is_deleted=False).first()
        self.assertIsNotNone(lead)
        self.assertEqual(lead.source, "wecom")
        self.assertEqual(lead.intent_category, "展会")
        way.refresh_from_db()
        self.assertGreaterEqual(way.lead_count, 1)

    def test_collaborator_can_see_account(self):
        peer = User.objects.create(
            username="crm_collab_peer",
            password="x",
            name="协作人",
            is_superuser=False,
            is_active=True,
        )
        outsider = User.objects.create(
            username="crm_outsider",
            password="x",
            name="外人",
            is_superuser=False,
            is_active=True,
        )
        client = Client.objects.create(
            number=Client.get_number(),
            name="协作客户",
            phone="13600004444",
            sys_creator_id=self.user.id,
        )
        profile = svc.get_or_create_profile(client, owner_id=self.user.id)
        svc.set_profile_collaborators(profile, [str(peer.id)])

        peer_req = _Req(peer)
        qs = CrmAccountProfile.objects.filter(is_deleted=False)
        scoped = svc.apply_owner_scope(qs, peer_req)
        self.assertTrue(scoped.filter(id=profile.id).exists())
        self.assertTrue(svc.user_can_access_profile(peer, profile))

        outsider_req = _Req(outsider)
        scoped2 = svc.apply_owner_scope(qs, outsider_req)
        self.assertFalse(scoped2.filter(id=profile.id).exists())
        self.assertFalse(svc.user_can_access_profile(outsider, profile))

    def test_workbench_and_promise_task(self):
        client = Client.objects.create(
            number=Client.get_number(),
            name="工作台客户",
            phone="13600005555",
            initial_arrears_amount=1200,
            arrears_amount=1200,
            credit_limit=1000,
            sys_creator_id=self.user.id,
        )
        profile = svc.get_or_create_profile(client, owner_id=self.user.id)
        fin = svc._client_finance_summary(client)
        self.assertTrue(fin["over_credit"])
        self.assertIn("finance", svc.build_customer_360(str(client.id)))

        due = timezone.now() + timedelta(hours=2)
        promise = svc.create_promise_task_from_follow(
            self.req,
            related_type="client",
            related_id=str(client.id),
            owner_id=self.user.id,
            promise_type="payment",
            promise_due_at=due,
            promise_note="周五前回款",
            follow_title="电话沟通",
        )
        self.assertEqual(promise.channel, "promise")
        self.assertEqual(promise.status, "open")
        self.assertEqual(promise.activity_type, "task")

        profile.next_follow_at = timezone.now()
        profile.save(update_fields=["next_follow_at", "sys_update_datetime"])
        wb = svc.build_workbench_today(self.req)
        self.assertIn("summary", wb)
        self.assertGreaterEqual(wb["summary"]["ar_alert"], 1)
        self.assertTrue(any(x.get("channel") == "promise" for x in wb.get("collection") or []))

    def test_collection_board_and_scan(self):
        from core.crm import crm_collection_service as coll_svc

        client = Client.objects.create(
            number=Client.get_number(),
            name="催收客户",
            phone="13600006666",
            initial_arrears_amount=Decimal("5000"),
            arrears_amount=Decimal("5000"),
            credit_limit=Decimal("1000"),
            sys_creator_id=self.user.id,
        )
        svc.get_or_create_profile(client, owner_id=self.user.id)
        aging = coll_svc.compute_client_aging(client)
        self.assertGreater(aging["arrears_amount"], 0)
        self.assertTrue(coll_svc.client_credit_warning(client)["over_credit"])

        board = coll_svc.build_collection_board(self.req, page=1, page_size=20, min_arrears=0.01)
        self.assertGreaterEqual(board["total"], 1)
        self.assertTrue(any(r["client_id"] == str(client.id) for r in board["items"]))

        dry = coll_svc.scan_collection_tasks(
            self.req, dry_run=True, min_aging_days=1, min_arrears=Decimal("0.01")
        )
        self.assertGreaterEqual(dry["will_create_count"] + dry["will_update_count"], 1)

        # superuser for formal scan
        self.user.is_superuser = True
        self.user.save(update_fields=["is_superuser"])
        self.req = _Req(self.user)
        result = coll_svc.scan_collection_tasks(
            self.req, dry_run=False, min_aging_days=1, min_arrears=Decimal("0.01")
        )
        self.assertGreaterEqual(result["created"] + result["updated"], 1)
        open_act = CrmActivity.objects.filter(
            activity_type="collection", related_id=str(client.id), status="open", is_deleted=False
        ).first()
        self.assertIsNotNone(open_act)

        # 清零后关闭
        client.initial_arrears_amount = Decimal("0")
        client.save(update_fields=["initial_arrears_amount", "sys_update_datetime"])
        synced = coll_svc.sync_collection_after_receipt(str(client.id), receipt_no="R-TEST")
        self.assertGreaterEqual(synced["closed"], 1)
        open_act.refresh_from_db()
        self.assertEqual(open_act.status, "done")

    def test_merge_duplicate_accounts_moves_opportunity(self):
        from core.crm import crm_dedupe_service as dedupe
        from core.crm.crm_model import CrmOpportunity

        master = Client.objects.create(
            number=Client.get_number(),
            name="重复客户甲",
            phone="13100001111",
            sys_creator_id=self.user.id,
        )
        slave = Client.objects.create(
            number=Client.get_number(),
            name="重复客户乙",
            phone="13100001111",
            sys_creator_id=self.user.id,
        )
        svc.get_or_create_profile(master, owner_id=self.user.id)
        svc.get_or_create_profile(slave, owner_id=self.user.id)
        stage = svc.get_default_open_stage()
        opp = CrmOpportunity.objects.create(
            name="从客户商机",
            client=slave,
            stage=stage,
            owner_id=self.user.id,
            amount=Decimal("88"),
            status="open",
            sys_creator_id=self.user.id,
        )
        groups = dedupe.find_account_candidates()
        self.assertTrue(any(g["key"] == "13100001111" for g in groups))
        result = dedupe.merge_accounts(self.req, str(master.id), [str(slave.id)])
        opp.refresh_from_db()
        slave.refresh_from_db()
        self.assertEqual(str(opp.client_id), str(master.id))
        self.assertTrue(slave.is_deleted)
        self.assertIn(str(slave.id), result["merged"])

    def test_sync_tags_from_wecom_merge_and_align(self):
        from unittest.mock import patch

        from core.crm import wecom_tag_service as tag_svc
        from core.crm.crm_model import CrmWecomCorpTag

        client = Client.objects.create(
            number=Client.get_number(),
            name="标签回流客户",
            phone="13000008881",
            sys_creator_id=self.user.id,
        )
        profile = svc.get_or_create_profile(client, owner_id=self.user.id)
        profile.wecom_external_userid = "ext_tag_sync_01"
        profile.tags = ["高价值", "本地专属"]
        profile.save(update_fields=["wecom_external_userid", "tags", "sys_update_datetime"])

        CrmWecomCorpTag.objects.create(
            wecom_group_id="g1",
            wecom_group_name="运营",
            wecom_tag_id="tid_vip",
            wecom_tag_name="高价值",
            local_name="高价值",
            is_active=True,
            sys_creator_id=self.user.id,
        )
        CrmWecomCorpTag.objects.create(
            wecom_group_id="g1",
            wecom_group_name="运营",
            wecom_tag_id="tid_xy",
            wecom_tag_name="闲鱼",
            local_name="闲鱼",
            is_active=True,
            sys_creator_id=self.user.id,
        )

        with patch(
            "core.crm.wecom_tag_service.fetch_wecom_follow_tag_ids",
            return_value={
                "ok": True,
                "tag_ids": ["tid_xy"],
                "follow_userids": ["u_sales"],
                "external_userid": "ext_tag_sync_01",
            },
        ):
            r1 = tag_svc.sync_tags_from_wecom(profile, mode="merge_add")
        self.assertTrue(r1.get("ok"))
        profile.refresh_from_db()
        self.assertIn("闲鱼", profile.tags)
        self.assertIn("高价值", profile.tags)
        self.assertIn("本地专属", profile.tags)

        # 规则来源的「高价值」在 align 时受保护，即使企微没有也不删
        from core.crm.crm_tag_meta import ORIGIN_RULE, mark_tags_origin

        profile.tag_meta = mark_tags_origin(profile.tag_meta, ["高价值"], origin=ORIGIN_RULE)
        profile.save(update_fields=["tag_meta", "sys_update_datetime"])

        with patch(
            "core.crm.wecom_tag_service.fetch_wecom_follow_tag_ids",
            return_value={
                "ok": True,
                "tag_ids": ["tid_xy"],
                "follow_userids": ["u_sales"],
                "external_userid": "ext_tag_sync_01",
            },
        ):
            r2 = tag_svc.sync_tags_from_wecom(profile, mode="align_mapped")
        self.assertTrue(r2.get("ok"))
        profile.refresh_from_db()
        self.assertIn("闲鱼", profile.tags)
        self.assertIn("高价值", profile.tags)  # rule 来源受保护
        self.assertIn("高价值", r2.get("protected_kept") or [])
        self.assertIn("本地专属", profile.tags)  # 无映射保留

    def test_edit_external_contact_syncs_tags(self):
        from unittest.mock import patch

        from core.crm import wecom_contact_service as wecom_svc

        client = Client.objects.create(
            number=Client.get_number(),
            name="编辑回流客户",
            phone="13000008882",
            sys_creator_id=self.user.id,
        )
        profile = svc.get_or_create_profile(client, owner_id=self.user.id)
        profile.wecom_external_userid = "ext_edit_01"
        profile.tags = []
        profile.save(update_fields=["wecom_external_userid", "tags", "sys_update_datetime"])

        with patch(
            "core.crm.wecom_tag_service.sync_tags_from_wecom",
            return_value={"ok": True, "changed": True, "added": ["闲鱼"]},
        ) as mocked:
            result = wecom_svc.handle_external_contact_event(
                self.req,
                {
                    "ChangeType": "edit_external_contact",
                    "ExternalUserID": "ext_edit_01",
                    "UserID": "u1",
                },
            )
        self.assertEqual(result["action"], "tags_synced_from_wecom")
        self.assertTrue(mocked.called)

    def test_apply_tag_rules_sync_wecom_enqueues_push(self):
        from datetime import timedelta
        from unittest.mock import patch

        from core.crm import crm_segment_service as seg_svc
        from core.crm.crm_model import CrmWecomCorpTag
        from core.pos.pos_model import PosCustomer

        client = Client.objects.create(
            number=Client.get_number(),
            name="规则出站客户",
            phone="13000008883",
            sys_creator_id=self.user.id,
        )
        profile = svc.get_or_create_profile(client, owner_id=self.user.id)
        profile.wecom_external_userid = "ext_rule_push"
        profile.wecom_follow_userids = ["u1"]
        profile.tags = []
        profile.save(
            update_fields=[
                "wecom_external_userid",
                "wecom_follow_userids",
                "tags",
                "sys_update_datetime",
            ]
        )
        PosCustomer.objects.create(
            client_id=client.id,
            total_consumption=Decimal("6000"),
            total_orders=6,
            last_purchase_date=timezone.now() - timedelta(days=10),
            sys_creator_id=self.user.id,
        )
        CrmWecomCorpTag.objects.create(
            wecom_group_id="g1",
            wecom_group_name="运营",
            wecom_tag_id="tid_hv",
            wecom_tag_name="高价值",
            local_name="高价值",
            is_active=True,
            sys_creator_id=self.user.id,
        )
        seg_svc.ensure_default_tag_rules(self.req)

        with patch(
            "core.crm.wecom_tag_service.push_profile_tags_best_effort",
            return_value={"ok": True},
        ) as mocked_push:
            result = seg_svc.apply_tag_rules(dry_run=False, limit=100, sync_wecom=True)
        self.assertFalse(result["dry_run"])
        self.assertTrue(result["sync_wecom"])
        profile.refresh_from_db()
        self.assertIn("高价值", profile.tags or [])
        self.assertGreaterEqual(result["wecom"].get("pushed", 0), 1)
        self.assertTrue(mocked_push.called)
        self.assertEqual((profile.tag_meta or {}).get("高价值", {}).get("origin"), "rule")

    def test_compensate_tags_from_wecom_batch(self):
        from unittest.mock import patch

        from core.crm import wecom_tag_service as tag_svc

        client = Client.objects.create(
            number=Client.get_number(),
            name="补偿客户",
            phone="13000008884",
            sys_creator_id=self.user.id,
        )
        profile = svc.get_or_create_profile(client, owner_id=self.user.id)
        profile.wecom_external_userid = "ext_comp_01"
        profile.wecom_tags_synced_at = None
        profile.save(update_fields=["wecom_external_userid", "wecom_tags_synced_at", "sys_update_datetime"])

        with patch(
            "core.crm.wecom_tag_service.sync_tags_from_wecom",
            return_value={"ok": True, "changed": True, "added": ["闲鱼"]},
        ) as mocked:
            result = tag_svc.compensate_tags_from_wecom(
                mode="merge_add", limit=50, stale_hours=24, only_stale=True
            )
        self.assertGreaterEqual(result["scanned"], 1)
        self.assertGreaterEqual(result["changed"], 1)
        self.assertTrue(mocked.called)

