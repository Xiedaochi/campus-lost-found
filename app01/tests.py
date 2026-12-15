# -*- coding: utf-8 -*-
"""
校园失物招领与二手交易平台 —— 标准 Django TestCase 测试体系。

对应《AI Agent 软件工程实战》六阶段：
- 阶段5 测试驱动 / 可追溯：正常、异常、边界、跨模块用例；
- 阶段6 测试与验收：安全专项（方法限制、开放重定向、上传校验、越权、封禁）。

运行：
    python manage.py test app01 -v 2
测试使用独立测试数据库，不影响 test_db.sqlite3 与 MySQL 演示库。
"""
import io

from django.core.files.uploadedfile import SimpleUploadedFile
from django.test import TestCase, Client
from django.urls import reverse

from .models import (Claim, ClaimStatus, Item, ItemStatus, ItemType, Order,
                     OrderStatus, Report, ReportStatus, User, UserStatus)


# ---------------------------------------------------------------------------
# 测试基类：统一造数
# ---------------------------------------------------------------------------
class BaseTestCase(TestCase):
    def setUp(self):
        self.client = Client()
        self.admin = User.objects.create_superuser(
            username="admin", password="admin123456", nickname="管理员",
            role="admin", status=UserStatus.ACTIVE)
        self.owner = User.objects.create_user(
            username="owner", password="123456", nickname="发布者",
            college="计算机学院", status=UserStatus.ACTIVE)
        self.buyer = User.objects.create_user(
            username="buyer", password="123456", nickname="买家",
            college="外国语学院", status=UserStatus.ACTIVE)
        self.other = User.objects.create_user(
            username="other", password="123456", nickname="路人",
            college="机械工程学院", status=UserStatus.ACTIVE)

        self.found_item = Item.objects.create(
            owner=self.owner, type=ItemType.FOUND, title="捡到黑色双肩包一个",
            category="生活用品", description="图书馆三楼捡到黑色双肩包，内有笔记本。",
            location="图书馆三楼", price=0, status=ItemStatus.OPEN)
        self.sale_item = Item.objects.create(
            owner=self.owner, type=ItemType.SALE, title="九成新机械键盘红轴",
            category="电子产品", description="自用机械键盘，功能完好无拆修，附赠键帽。",
            location="计算机学院宿舍", price=120, status=ItemStatus.ON_SALE)
        self.lost_item = Item.objects.create(
            owner=self.owner, type=ItemType.LOST, title="丢失白色耳机盒",
            category="电子产品", description="一食堂到教学楼路上丢失白色耳机盒。",
            location="一食堂", price=50, status=ItemStatus.OPEN)

    def login(self, user):
        self.client.force_login(user)

    def logout(self):
        self.client.logout()


# ---------------------------------------------------------------------------
# 1. 模型与状态机
# ---------------------------------------------------------------------------
class ModelTests(BaseTestCase):
    def test_password_is_hashed(self):
        """密码必须以哈希存储，不能明文。"""
        self.assertTrue(self.owner.check_password("123456"))
        self.assertNotEqual(self.owner.password, "123456")
        self.assertTrue(self.owner.password.startswith("pbkdf2_"))

    def test_status_label(self):
        self.assertEqual(self.found_item.status_label, "待认领")
        self.assertEqual(self.sale_item.status_label, "在售")
        self.found_item.status = ItemStatus.CLAIMED
        self.assertEqual(self.found_item.status_label, "已认领/找回")

    def test_admin_property(self):
        self.assertTrue(self.admin.is_admin)
        self.assertFalse(self.owner.is_admin)


# ---------------------------------------------------------------------------
# 2. 注册 / 登录 / 退出 / 封禁
# ---------------------------------------------------------------------------
class AuthTests(BaseTestCase):
    def test_register_success(self):
        r = self.client.post(reverse("register"), {
            "username": "newstu", "nickname": "新同学", "password": "abc123",
            "password2": "abc123", "phone": "13800138000", "college": "软件工程学院"})
        self.assertEqual(r.status_code, 302)
        self.assertTrue(User.objects.filter(username="newstu").exists())

    def test_register_duplicate_username(self):
        r = self.client.post(reverse("register"), {
            "username": "owner", "password": "abc123", "password2": "abc123"})
        self.assertEqual(r.status_code, 200)
        self.assertContains(r, "已被注册")

    def test_register_weak_password(self):
        r = self.client.post(reverse("register"), {
            "username": "weakuser", "password": "123", "password2": "123"})
        self.assertContains(r, "密码至少 6 位")

    def test_register_password_mismatch(self):
        r = self.client.post(reverse("register"), {
            "username": "mismatch", "password": "abc123", "password2": "abc999"})
        self.assertContains(r, "两次输入的密码不一致")

    def test_register_bad_username(self):
        r = self.client.post(reverse("register"), {
            "username": "a", "password": "abc123", "password2": "abc123"})
        self.assertContains(r, "用户名需为")

    def test_register_bad_phone(self):
        r = self.client.post(reverse("register"), {
            "username": "phoneuser", "password": "abc123", "password2": "abc123",
            "phone": "12345"})
        self.assertContains(r, "手机号格式不正确")

    def test_login_wrong_password(self):
        r = self.client.post(reverse("login"),
                              {"username": "owner", "password": "wrong"})
        self.assertContains(r, "用户名或密码错误")

    def test_login_success_redirects(self):
        r = self.client.post(reverse("login"),
                             {"username": "owner", "password": "123456"})
        self.assertEqual(r.status_code, 302)
        self.assertEqual(r.url, reverse("index"))

    def test_login_open_redirect_blocked(self):
        """next 指向外部域名时必须被拦截，回退到站内首页。"""
        r = self.client.post(reverse("login"), {
            "username": "owner", "password": "123456", "next": "//evil.com/phish"})
        self.assertEqual(r.status_code, 302)
        self.assertEqual(r.url, reverse("index"))

    def test_login_internal_next_allowed(self):
        r = self.client.post(reverse("login"), {
            "username": "owner", "password": "123456", "next": "/me/"})
        self.assertEqual(r.url, "/me/")

    def test_logout_requires_post(self):
        self.login(self.owner)
        r = self.client.get(reverse("logout"))
        self.assertEqual(r.status_code, 405)  # GET 退出被拒绝
        r = self.client.post(reverse("logout"))
        self.assertEqual(r.status_code, 302)

    def test_banned_user_cannot_login(self):
        self.owner.status = UserStatus.BANNED
        self.owner.is_active = False
        self.owner.save()
        r = self.client.post(reverse("login"),
                             {"username": "owner", "password": "123456"})
        self.assertContains(r, "已被封禁")

    def test_banned_session_kicked_on_next_request(self):
        """已登录会话在被封禁后，下一次受保护请求应被登出并跳转登录。"""
        self.login(self.owner)
        self.owner.status = UserStatus.BANNED
        self.owner.is_active = False
        self.owner.save()
        r = self.client.get(reverse("me"))
        self.assertEqual(r.status_code, 302)
        self.assertIn("/login/", r.url)


# ---------------------------------------------------------------------------
# 3. 检索 / 列表 / 详情
# ---------------------------------------------------------------------------
class SearchTests(BaseTestCase):
    def test_list_filters_by_type(self):
        r = self.client.get(reverse("item_list"), {"type": "sale"})
        self.assertContains(r, "机械键盘")
        self.assertNotContains(r, "双肩包")

    def test_list_keyword(self):
        r = self.client.get(reverse("item_list"), {"q": "键盘"})
        self.assertContains(r, "机械键盘")

    def test_list_price_range(self):
        r = self.client.get(reverse("item_list"),
                            {"type": "sale", "price_min": "100", "price_max": "200"})
        self.assertContains(r, "机械键盘")

    def test_list_invalid_params_ignored(self):
        """非法价格/日期参数不应导致 500。"""
        r = self.client.get(reverse("item_list"),
                            {"price_min": "abc", "date_from": "not-a-date"})
        self.assertEqual(r.status_code, 200)

    def test_detail_increments_views(self):
        before = self.found_item.view_count
        self.client.get(reverse("item_detail", args=[self.found_item.id]))
        self.found_item.refresh_from_db()
        self.assertEqual(self.found_item.view_count, before + 1)

    def test_removed_item_hidden_from_others_but_visible_to_owner(self):
        self.found_item.status = ItemStatus.REMOVED
        self.found_item.save()
        # 路人访问 → 404
        self.login(self.other)
        r = self.client.get(reverse("item_detail", args=[self.found_item.id]))
        self.assertEqual(r.status_code, 404)
        # 发布者本人仍可查看
        self.login(self.owner)
        r = self.client.get(reverse("item_detail", args=[self.found_item.id]))
        self.assertEqual(r.status_code, 200)

    def test_detail_404_for_missing(self):
        r = self.client.get("/items/999999/")
        self.assertEqual(r.status_code, 404)


# ---------------------------------------------------------------------------
# 4. 发布与上传校验
# ---------------------------------------------------------------------------
class PublishTests(BaseTestCase):
    def _post_valid(self, **overrides):
        data = {
            "type": "lost", "title": "测试丢失的蓝色雨伞一把", "category": "生活用品",
            "description": "今天下午在教学楼门口丢失一把蓝色折叠伞，伞柄有挂绳。",
            "location": "教学楼A座", "event_time": "2026-12-13 17:00", "price": "20",
        }
        data.update(overrides)
        return self.client.post(reverse("publish"), data)

    def test_publish_requires_login(self):
        r = self.client.get(reverse("publish"))
        self.assertEqual(r.status_code, 302)
        self.assertIn("/login/", r.url)

    def test_publish_success(self):
        self.login(self.owner)
        r = self._post_valid()
        self.assertEqual(r.status_code, 302)
        self.assertTrue(Item.objects.filter(title__contains="蓝色雨伞").exists())

    def test_publish_title_too_short(self):
        self.login(self.owner)
        r = self._post_valid(title="短")
        self.assertEqual(r.status_code, 200)
        self.assertContains(r, "标题至少 4 个字")

    def test_publish_description_too_short(self):
        self.login(self.owner)
        r = self._post_valid(description="太短")
        self.assertContains(r, "详细描述至少 10 个字")

    def test_publish_bad_price(self):
        self.login(self.owner)
        r = self._post_valid(price="abc")
        self.assertContains(r, "价格需为不小于 0 的数字")

    def test_upload_non_image_rejected(self):
        """伪造 .png 扩展名但内容是脚本，必须被内容校验拒绝。"""
        self.login(self.owner)
        fake = SimpleUploadedFile("evil.png", b"<script>alert(1)</script>",
                                  content_type="image/png")
        r = self._post_valid(image=fake)
        self.assertEqual(r.status_code, 200)
        self.assertContains(r, "不是有效的图片")
        self.assertFalse(Item.objects.filter(title__contains="蓝色雨伞").exists())

    def test_upload_bad_extension_rejected(self):
        self.login(self.owner)
        bad = SimpleUploadedFile("shell.exe", b"MZ\x90\x00",
                                 content_type="application/octet-stream")
        r = self._post_valid(image=bad)
        self.assertContains(r, "仅支持")

    def test_upload_oversize_rejected(self):
        self.login(self.owner)
        big = SimpleUploadedFile("big.png", b"\x89PNG\r\n\x1a\n" + b"0" * (8 * 1024 * 1024 + 10),
                                  content_type="image/png")
        r = self._post_valid(image=big)
        self.assertContains(r, "不能超过 8MB")


# ---------------------------------------------------------------------------
# 5. 认领流程（正常 / 异常 / 越权 / 状态一致性）
# ---------------------------------------------------------------------------
class ClaimFlowTests(BaseTestCase):
    def _apply(self, item, user, proof="校园卡尾号2046，学号20240002", contact="wx_1"):
        self.login(user)
        return self.client.post(reverse("claim_apply", args=[item.id]),
                                {"contact": contact, "proof": proof, "message": ""})

    def test_apply_success(self):
        r = self._apply(self.found_item, self.buyer)
        self.assertEqual(r.status_code, 302)
        self.assertTrue(Claim.objects.filter(item=self.found_item,
                                            applicant=self.buyer,
                                            status=ClaimStatus.PENDING).exists())

    def test_apply_own_item_rejected(self):
        r = self._apply(self.found_item, self.owner)
        self.assertEqual(r.status_code, 302)
        self.assertFalse(Claim.objects.filter(applicant=self.owner).exists())

    def test_apply_duplicate_blocked(self):
        self._apply(self.found_item, self.buyer)
        # 第二次提交应被拦截，且不产生第二条
        r = self._apply(self.found_item, self.buyer)
        self.assertEqual(Claim.objects.filter(item=self.found_item,
                                           applicant=self.buyer).count(), 1)

    def test_apply_to_sale_item_ignored(self):
        r = self._apply(self.sale_item, self.buyer)
        self.assertEqual(r.status_code, 302)
        self.assertFalse(Claim.objects.filter(item=self.sale_item).exists())

    def test_review_permission_denied_for_non_owner(self):
        claim = Claim.objects.create(item=self.found_item, applicant=self.buyer,
                                    contact="x", proof="凭证内容足够长",
                                    status=ClaimStatus.PENDING)
        self.login(self.other)  # 既非发布者也非管理员
        r = self.client.post(reverse("claim_review", args=[claim.id]),
                             {"action": "approve"})
        self.assertEqual(r.status_code, 302)
        claim.refresh_from_db()
        self.assertEqual(claim.status, ClaimStatus.PENDING)

    def test_approve_rejects_other_pending_claims(self):
        """同一物品多条待审核，通过一条时其余应自动驳回，保证唯一通过。"""
        c1 = Claim.objects.create(item=self.found_item, applicant=self.buyer,
                                 contact="x", proof="凭证一足够长",
                                 status=ClaimStatus.PENDING)
        c2 = Claim.objects.create(item=self.found_item, applicant=self.other,
                                 contact="y", proof="凭证二足够长",
                                 status=ClaimStatus.PENDING)
        self.login(self.owner)
        self.client.post(reverse("claim_review", args=[c1.id]),
                         {"action": "approve", "note": "核对一致"})
        c1.refresh_from_db(); c2.refresh_from_db()
        self.assertEqual(c1.status, ClaimStatus.APPROVED)
        self.assertEqual(c2.status, ClaimStatus.REJECTED)

    def test_complete_claim_marks_item_claimed(self):
        claim = Claim.objects.create(item=self.found_item, applicant=self.buyer,
                                    contact="x", proof="凭证内容足够长",
                                    status=ClaimStatus.APPROVED)
        self.login(self.owner)
        r = self.client.post(reverse("claim_complete", args=[claim.id]))
        self.assertEqual(r.status_code, 302)
        claim.refresh_from_db(); self.found_item.refresh_from_db()
        self.assertEqual(claim.status, ClaimStatus.COMPLETED)
        self.assertEqual(self.found_item.status, ItemStatus.CLAIMED)

    def test_complete_twice_blocked(self):
        claim = Claim.objects.create(item=self.found_item, applicant=self.buyer,
                                    contact="x", proof="凭证内容足够长",
                                    status=ClaimStatus.COMPLETED)
        self.login(self.owner)
        r = self.client.post(reverse("claim_complete", args=[claim.id]))
        self.assertEqual(r.status_code, 302)
        # 物品已是 claimed，重复完成不应改变状态
        self.found_item.refresh_from_db()
        self.assertEqual(self.found_item.status, ItemStatus.OPEN)

    def test_review_get_not_allowed(self):
        claim = Claim.objects.create(item=self.found_item, applicant=self.buyer,
                                    contact="x", proof="凭证内容足够长",
                                    status=ClaimStatus.PENDING)
        self.login(self.owner)
        r = self.client.get(reverse("claim_review", args=[claim.id]))
        self.assertEqual(r.status_code, 405)


# ---------------------------------------------------------------------------
# 6. 订单状态机（正常 / 异常 / 越权 / 跨模块）
# ---------------------------------------------------------------------------
class OrderFlowTests(BaseTestCase):
    def _create_order(self, buyer=None, item=None):
        buyer = buyer or self.buyer
        item = item or self.sale_item
        self.login(buyer)
        r = self.client.post(reverse("order_create", args=[item.id]),
                             {"contact": "13900000000", "remark": "当面交易"})
        self.assertEqual(r.status_code, 302)
        return Order.objects.get(item=item, buyer=buyer)

    def test_create_order_success(self):
        order = self._create_order()
        self.assertEqual(order.status, OrderStatus.PENDING)
        self.assertEqual(order.seller_id, self.owner.id)

    def test_cannot_buy_own_item(self):
        self.login(self.owner)
        r = self.client.post(reverse("order_create", args=[self.sale_item.id]),
                             {"contact": "x"})
        self.assertEqual(r.status_code, 302)
        self.assertFalse(Order.objects.filter(buyer=self.owner).exists())

    def test_duplicate_active_order_blocked(self):
        self._create_order()
        self.login(self.buyer)
        r = self.client.post(reverse("order_create", args=[self.sale_item.id]),
                             {"contact": "x"})
        self.assertEqual(Order.objects.filter(item=self.sale_item,
                                              buyer=self.buyer).count(), 1)

    def test_seller_confirm_then_done_marks_sold(self):
        order = self._create_order()
        # 卖家确认
        self.login(self.owner)
        self.client.post(reverse("order_action", args=[order.id, "confirm"]))
        order.refresh_from_db()
        self.assertEqual(order.status, OrderStatus.PAID)
        # 完成
        self.client.post(reverse("order_action", args=[order.id, "done"]))
        order.refresh_from_db(); self.sale_item.refresh_from_db()
        self.assertEqual(order.status, OrderStatus.DONE)
        self.assertEqual(self.sale_item.status, ItemStatus.SOLD)

    def test_buyer_pay_path(self):
        order = self._create_order()
        self.login(self.buyer)
        self.client.post(reverse("order_action", args=[order.id, "pay"]))
        order.refresh_from_db()
        self.assertEqual(order.status, OrderStatus.PAID)

    def test_done_from_pending_rejected(self):
        """状态机收紧：未进入 PAID 不允许直接完成。"""
        order = self._create_order()
        self.login(self.owner)
        self.client.post(reverse("order_action", args=[order.id, "done"]))
        order.refresh_from_db()
        self.assertEqual(order.status, OrderStatus.PENDING)

    def test_cancel_from_pending(self):
        order = self._create_order()
        self.login(self.buyer)
        self.client.post(reverse("order_action", args=[order.id, "cancel"]))
        order.refresh_from_db()
        self.assertEqual(order.status, OrderStatus.CANCELLED)

    def test_order_action_denied_for_stranger(self):
        order = self._create_order()
        self.login(self.other)
        r = self.client.post(reverse("order_action", args=[order.id, "confirm"]))
        self.assertEqual(r.status_code, 302)
        order.refresh_from_db()
        self.assertEqual(order.status, OrderStatus.PENDING)

    def test_order_action_get_not_allowed(self):
        order = self._create_order()
        self.login(self.owner)
        r = self.client.get(reverse("order_action", args=[order.id, "confirm"]))
        self.assertEqual(r.status_code, 405)


# ---------------------------------------------------------------------------
# 7. 举报与后台处置（含跨模块联动）
# ---------------------------------------------------------------------------
class ReportAdminTests(BaseTestCase):
    def test_report_create_and_dedup(self):
        self.login(self.buyer)
        r = self.client.post(reverse("report_create", args=[self.sale_item.id]),
                             {"reason": "虚假信息", "detail": "疑似欺诈"})
        self.assertEqual(r.status_code, 302)
        # 重复举报被去重
        self.client.post(reverse("report_create", args=[self.sale_item.id]),
                         {"reason": "其他", "detail": "再报一次"})
        self.assertEqual(Report.objects.filter(reporter=self.buyer,
                                               item=self.sale_item).count(), 1)

    def test_report_requires_valid_reason(self):
        self.login(self.buyer)
        r = self.client.post(reverse("report_create", args=[self.sale_item.id]),
                             {"reason": "不存在的原因"})
        self.assertEqual(r.status_code, 302)
        self.assertFalse(Report.objects.exists())

    def test_admin_resolve_with_takedown(self):
        report = Report.objects.create(reporter=self.buyer, item=self.sale_item,
                                        target_user=self.owner, reason="虚假信息",
                                        status=ReportStatus.PENDING)
        self.login(self.admin)
        r = self.client.post(
            reverse("admin_report_handle", args=[report.id]) + "?status=pending",
            {"action": "resolve", "note": "核实违规", "takedown": "1"})
        self.assertEqual(r.status_code, 302)
        report.refresh_from_db(); self.sale_item.refresh_from_db()
        self.assertEqual(report.status, ReportStatus.RESOLVED)
        self.assertEqual(self.sale_item.status, ItemStatus.REMOVED)

    def test_admin_resolve_with_ban_user(self):
        report = Report.objects.create(reporter=self.buyer, item=self.sale_item,
                                        target_user=self.owner, reason="欺诈/诈骗",
                                        status=ReportStatus.PENDING)
        self.login(self.admin)
        self.client.post(
            reverse("admin_report_handle", args=[report.id]) + "?status=pending",
            {"action": "resolve", "ban_user": "1"})
        self.owner.refresh_from_db()
        self.assertEqual(self.owner.status, UserStatus.BANNED)
        self.assertFalse(self.owner.is_active)

    def test_admin_reject_report(self):
        report = Report.objects.create(reporter=self.buyer, item=self.sale_item,
                                        target_user=self.owner, reason="其他",
                                        status=ReportStatus.PENDING)
        self.login(self.admin)
        self.client.post(
            reverse("admin_report_handle", args=[report.id]) + "?status=pending",
            {"action": "reject", "note": "不成立"})
        report.refresh_from_db()
        self.assertEqual(report.status, ReportStatus.REJECTED)

    def test_admin_ban_and_unban(self):
        self.login(self.admin)
        r = self.client.post(reverse("admin_user_ban", args=[self.buyer.id]))
        self.assertEqual(r.status_code, 302)
        self.buyer.refresh_from_db()
        self.assertEqual(self.buyer.status, UserStatus.BANNED)
        self.assertFalse(self.buyer.is_active)
        # 解封
        self.client.post(reverse("admin_user_ban", args=[self.buyer.id]))
        self.buyer.refresh_from_db()
        self.assertEqual(self.buyer.status, UserStatus.ACTIVE)
        self.assertTrue(self.buyer.is_active)

    def test_non_admin_cannot_access_admin(self):
        self.login(self.owner)
        r = self.client.get(reverse("admin_dashboard"))
        self.assertEqual(r.status_code, 302)
        self.assertNotIn("/admin/", r.url)  # 被回退到前台首页

    def test_admin_pages_render(self):
        self.login(self.admin)
        for name in ["admin_dashboard", "admin_items", "admin_claims",
                     "admin_orders", "admin_reports", "admin_users", "admin_logs"]:
            r = self.client.get(reverse(name))
            self.assertEqual(r.status_code, 200, f"{name} 应返回 200")


# ---------------------------------------------------------------------------
# 8. 写操作 HTTP 方法限制（安全专项：GET 不得触发写操作）
# ---------------------------------------------------------------------------
class HttpMethodGuardTests(BaseTestCase):
    def _assert_get_405(self, url, user=None):
        if user:
            self.login(user)
        r = self.client.get(url)
        self.assertEqual(r.status_code, 405, f"GET {url} 应被拒绝(405)")

    def test_write_views_reject_get(self):
        self._assert_get_405(reverse("claim_apply", args=[self.found_item.id]), self.buyer)
        self._assert_get_405(reverse("order_create", args=[self.sale_item.id]), self.buyer)
        self._assert_get_405(reverse("report_create", args=[self.sale_item.id]), self.buyer)
        self._assert_get_405(reverse("item_remove", args=[self.found_item.id]), self.owner)
        self._assert_get_405(reverse("admin_takedown", args=[self.found_item.id]), self.admin)
        self._assert_get_405(reverse("admin_user_ban", args=[self.buyer.id]), self.admin)

    def test_admin_report_handle_rejects_get(self):
        report = Report.objects.create(reporter=self.buyer, item=self.sale_item,
                                        target_user=self.owner, reason="其他",
                                        status=ReportStatus.PENDING)
        self._assert_get_405(reverse("admin_report_handle", args=[report.id]), self.admin)


# ---------------------------------------------------------------------------
# 9. 跨模块业务闭环（端到端状态流转）
# ---------------------------------------------------------------------------
class EndToEndFlowTests(BaseTestCase):
    def test_full_claim_closed_loop(self):
        """发布→申请→通过→交接完成→物品认领，全链路状态一致。"""
        # buyer 申请
        self.login(self.buyer)
        self.client.post(reverse("claim_apply", args=[self.found_item.id]),
                         {"contact": "wx", "proof": "尾号2046 学号20240002"})
        claim = Claim.objects.get(item=self.found_item, applicant=self.buyer)
        self.assertEqual(claim.status, ClaimStatus.PENDING)
        # owner 通过并完成
        self.login(self.owner)
        self.client.post(reverse("claim_review", args=[claim.id]),
                         {"action": "approve"})
        self.client.post(reverse("claim_complete", args=[claim.id]))
        claim.refresh_from_db(); self.found_item.refresh_from_db()
        self.assertEqual(claim.status, ClaimStatus.COMPLETED)
        self.assertEqual(self.found_item.status, ItemStatus.CLAIMED)

    def test_full_trade_closed_loop(self):
        """下单→卖家确认→完成→商品售出，全链路状态一致。"""
        self.login(self.buyer)
        self.client.post(reverse("order_create", args=[self.sale_item.id]),
                         {"contact": "139", "remark": "当面交易"})
        order = Order.objects.get(item=self.sale_item, buyer=self.buyer)
        self.login(self.owner)
        self.client.post(reverse("order_action", args=[order.id, "confirm"]))
        self.client.post(reverse("order_action", args=[order.id, "done"]))
        order.refresh_from_db(); self.sale_item.refresh_from_db()
        self.assertEqual(order.status, OrderStatus.DONE)
        self.assertEqual(self.sale_item.status, ItemStatus.SOLD)

    def test_operation_log_written(self):
        """关键写操作必须留痕（审计可追溯）。"""
        from .models import OperationLog
        self.login(self.owner)
        self.client.post(reverse("item_remove", args=[self.lost_item.id]))
        self.assertTrue(OperationLog.objects.filter(
            action="item_remove", target_id=self.lost_item.id).exists())


# ---------------------------------------------------------------------------
# 10. 认领审核 UI 渲染（补齐前端闭环，防止只有后端接口、页面无入口）
# ---------------------------------------------------------------------------
class ClaimUiRenderTests(BaseTestCase):
    def _make_pending_claim(self):
        return Claim.objects.create(
            item=self.found_item, applicant=self.buyer, contact="wx_1",
            proof="校园卡尾号2046，学号20240002", status=ClaimStatus.PENDING)

    def test_owner_sees_review_controls_on_detail(self):
        claim = self._make_pending_claim()
        self.login(self.owner)
        r = self.client.get(reverse("item_detail", args=[self.found_item.id]))
        self.assertEqual(r.status_code, 200)
        self.assertContains(r, f"/claims/{claim.id}/review/")
        self.assertContains(r, "通过")
        self.assertContains(r, "驳回")

    def test_owner_received_tab_renders_review_form(self):
        claim = self._make_pending_claim()
        self.login(self.owner)
        r = self.client.get(reverse("me"), {"tab": "received"})
        self.assertEqual(r.status_code, 200)
        self.assertContains(r, "收到的认领")
        self.assertContains(r, f"/claims/{claim.id}/review/")

    def test_anonymous_does_not_see_review_controls(self):
        claim = self._make_pending_claim()
        r = self.client.get(reverse("item_detail", args=[self.found_item.id]))
        self.assertEqual(r.status_code, 200)
        self.assertNotContains(r, f"/claims/{claim.id}/review/")

    def test_approved_claim_shows_complete_button(self):
        claim = Claim.objects.create(
            item=self.found_item, applicant=self.buyer, contact="wx_1",
            proof="凭证内容足够长", status=ClaimStatus.APPROVED)
        self.login(self.owner)
        r = self.client.get(reverse("item_detail", args=[self.found_item.id]))
        self.assertContains(r, f"/claims/{claim.id}/complete/")
        self.assertContains(r, "确认交接完成")


# ---------------------------------------------------------------------------
# 11. 列表分页（附录 B-2）：前台 / 个人中心 / 后台，参数保留与越界兜底
# ---------------------------------------------------------------------------
class PaginationTests(BaseTestCase):
    def _make_items(self, n, owner=None, typ=ItemType.SALE, status=ItemStatus.ON_SALE):
        owner = owner or self.owner
        for i in range(n):
            Item.objects.create(
                owner=owner, type=typ, title=f"分页测试商品{i:02d}号",
                category="电子产品", description="用于分页测试的足够长描述内容。",
                location="测试地点", price=10 + i, status=status)

    def test_front_list_paginates_and_counts(self):
        from .utils import FRONT_PAGE_SIZE
        self._make_items(FRONT_PAGE_SIZE + 4)  # 叠加 setUp 的 3 条，共 16 条
        r = self.client.get(reverse("item_list"))
        page = r.context["items"]
        self.assertEqual(page.number, 1)
        self.assertEqual(len(page.object_list), FRONT_PAGE_SIZE)
        self.assertEqual(page.paginator.count, FRONT_PAGE_SIZE + 7)
        self.assertEqual(page.paginator.num_pages, 2)
        self.assertContains(r, "pagination")  # 页数>1 时渲染分页导航

    def test_front_list_page2_and_out_of_range(self):
        from .utils import FRONT_PAGE_SIZE
        self._make_items(FRONT_PAGE_SIZE + 4)
        r2 = self.client.get(reverse("item_list"), {"page": 2})
        self.assertEqual(r2.context["items"].number, 2)
        self.assertEqual(len(r2.context["items"].object_list),
                         FRONT_PAGE_SIZE + 7 - FRONT_PAGE_SIZE)
        # 越界页码由 get_page 兜底到最后一页，不返回 404
        r_bad = self.client.get(reverse("item_list"), {"page": 9999})
        self.assertEqual(r_bad.status_code, 200)
        self.assertEqual(r_bad.context["items"].number,
                         r_bad.context["items"].paginator.num_pages)
        # 非法页码兜底到第 1 页
        r_abc = self.client.get(reverse("item_list"), {"page": "abc"})
        self.assertEqual(r_abc.status_code, 200)
        self.assertEqual(r_abc.context["items"].number, 1)

    def test_pagination_keeps_filters_in_links(self):
        from .utils import FRONT_PAGE_SIZE
        self._make_items(FRONT_PAGE_SIZE + 4, typ=ItemType.SALE)
        r = self.client.get(reverse("item_list"), {"type": "sale"})
        # 分页链接必须保留 type=sale 筛选条件
        self.assertContains(r, "type=sale")
        self.assertContains(r, "page=2")

    def test_me_tabs_use_independent_page_params(self):
        from .utils import ME_PAGE_SIZE
        self.login(self.owner)
        self._make_items(ME_PAGE_SIZE + 3)  # 叠加 setUp 3 条，共 16 条
        r = self.client.get(reverse("me"), {"tab": "items"})
        self.assertEqual(r.context["my_items"].number, 1)
        self.assertEqual(len(r.context["my_items"].object_list), ME_PAGE_SIZE)
        r2 = self.client.get(reverse("me"),
                               {"tab": "items", "page_items": 2})
        self.assertEqual(r2.context["my_items"].number, 2)
        # 其他标签的页码参数不得影响当前标签
        r3 = self.client.get(reverse("me"),
                             {"tab": "items", "page_claims": 2})
        self.assertEqual(r3.context["my_items"].number, 1)

    def test_admin_lists_paginate(self):
        from .utils import ADMIN_PAGE_SIZE
        self.login(self.admin)
        self._make_items(ADMIN_PAGE_SIZE + 3)  # 叠加 setUp 3 条，共 21 条
        r = self.client.get(reverse("admin_items"))
        self.assertEqual(r.status_code, 200)
        self.assertEqual(len(r.context["items"].object_list), ADMIN_PAGE_SIZE)
        self.assertEqual(r.context["items"].paginator.count, ADMIN_PAGE_SIZE + 6)
        # 其余后台列表页正常渲染，且上下文均为 Page 对象
        for name, key in [("admin_claims", "claims"), ("admin_orders", "orders"),
                          ("admin_reports", "reports"), ("admin_users", "users"),
                          ("admin_logs", "logs")]:
            rr = self.client.get(reverse(name))
            self.assertEqual(rr.status_code, 200, f"{name} 应返回 200")
            self.assertTrue(hasattr(rr.context[key], "paginator"), name)

    def test_admin_user_ban_keeps_page(self):
        """后台封禁后回跳必须保留页码，避免在第 2 页操作后被弹回第 1 页。"""
        self.login(self.admin)
        r = self.client.post(
            reverse("admin_user_ban", args=[self.buyer.id]) + "?q=&page=2")
        self.assertEqual(r.status_code, 302)
        self.assertIn("page=2", r.url)
