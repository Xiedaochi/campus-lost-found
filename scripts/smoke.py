# -*- coding: utf-8 -*-
"""
端到端冒烟测试（Django test client，不占端口）。
运行：
  set DJANGO_SETTINGS_MODULE=campus.settings_test
  python scripts\smoke.py
会自动用内存/测试库，不影响 test_db.sqlite3。
"""
import os
import sys

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
os.environ.setdefault("DJANGO_SETTINGS_MODULE", "campus.settings_test")

import django  # noqa: E402

django.setup()

from django.test.utils import setup_test_environment, teardown_test_environment  # noqa: E402
from django.test.runner import DiscoverRunner  # noqa: E402

from app01.models import (Claim, ClaimStatus, Item, ItemStatus, Order,  # noqa: E402
                          OrderStatus, Report, User)

passed, failed = [], []


def check(name, cond, extra=""):
    (passed if cond else failed).append(name)
    print(f"[{'PASS' if cond else 'FAIL'}] {name}" + (f"  {extra}" if extra and not cond else ""))


def main():
    runner = DiscoverRunner(verbosity=0)
    old_config = runner.setup_databases()
    setup_test_environment()
    try:
        # 先灌演示数据到测试库
        import importlib.util
        spec = importlib.util.spec_from_file_location(
            "init_demo", os.path.join(os.path.dirname(__file__), "init_demo.py"))
        mod = importlib.util.module_from_spec(spec)
        spec.loader.exec_module(mod)
        mod.run()

        from django.test import Client
        c = Client()

        # 1. 公开页面
        r = c.get("/")
        check("首页 200", r.status_code == 200 and "校园失物招领" in r.content.decode())
        r = c.get("/items/")
        check("列表页 200", r.status_code == 200 and "共找到" in r.content.decode())
        r = c.get("/items/?type=sale&category=电子产品&price_min=50&price_max=200&q=键盘")
        check("组合筛选", r.status_code == 200 and "机械键盘" in r.content.decode())
        r = c.get("/items/1/")
        check("详情页", r.status_code == 200 and "黑色双肩包" in r.content.decode())
        r = c.get("/items/9999/")
        check("404", r.status_code == 404)
        r = c.get("/login/")
        check("登录页", r.status_code == 200 and "欢迎回来" in r.content.decode())

        # 2. 未登录保护
        r = c.get("/publish/")
        check("未登录发布跳转", r.status_code == 302 and "/login/" in r.url)

        # 3. xiaoming 登录
        r = c.post("/login/", {"username": "xiaoming", "password": "123456"})
        check("用户登录", r.status_code == 302)
        r = c.get("/publish/")
        check("发布页", r.status_code == 200 and "发布信息" in r.content.decode())
        r = c.get("/me/?tab=claims")
        check("个人中心-认领", r.status_code == 200)
        r = c.get("/me/?tab=orders")
        check("个人中心-订单", r.status_code == 200)

        # 4. 发布寻物
        r = c.post("/publish/", {
            "type": "lost", "title": "测试丢失的蓝色雨伞一把", "category": "生活用品",
            "description": "今天下午在教学楼门口丢失一把蓝色折叠伞，伞柄有挂绳。",
            "location": "教学楼A座门口", "event_time": "2026-12-13 17:00", "price": "20"})
        check("发布寻物跳转", r.status_code == 302 and "/items/" in r.url)
        new_id = int(r.url.rstrip("/").split("/")[-1])
        check("新物品可见", "蓝色雨伞" in c.get(f"/items/{new_id}/").content.decode())

        # 5. 发布校验
        r = c.post("/publish/", {"type": "lost", "title": "短", "category": "其他",
                                 "description": "x" * 20})
        check("发布校验拦截", r.status_code == 200 and "标题至少 4 个字" in r.content.decode())

        # 6. xiaohong 认领 item3（校园卡，agou 发布）
        c.logout()
        c.post("/login/", {"username": "xiaohong", "password": "123456"})
        r = c.post("/items/3/claim/", {"contact": "wx_xh",
                                        "proof": "校园卡尾号2046，学号20240002", "message": ""})
        check("提交认领", r.status_code == 302)
        claim3 = Claim.objects.filter(item_id=3, applicant__username="xiaohong").first()
        check("认领记录已建", claim3 is not None and claim3.status == ClaimStatus.PENDING)

        # 重复认领拦截
        r = c.post("/items/1/claim/", {"contact": "x", "proof": "重复提交测试凭证", "message": ""})
        check("重复认领拦截", "已提交过认领申请" in c.get("/items/1/").content.decode())

        # 7. xiaohong 下单 item4（键盘，xiaoming 发布）
        r = c.post("/items/4/order/", {"contact": "13911110002", "remark": "明天交易"})
        check("买家下单", r.status_code == 302)
        order = Order.objects.filter(item_id=4, buyer__username="xiaohong").first()
        check("订单已建", order is not None and order.status == OrderStatus.PENDING)

        # 8. 举报
        r = c.post("/items/4/report/", {"reason": "虚假信息", "detail": "测试举报"})
        check("提交举报", r.status_code == 302)
        check("举报记录", Report.objects.filter(item_id=4, status="pending").exists())

        # 9. agou 审核 item3 的认领并完成
        c.logout()
        c.post("/login/", {"username": "agou", "password": "123456"})
        r = c.post(f"/claims/{claim3.id}/review/", {"action": "approve", "note": "凭证一致"})
        check("卖家通过认领", r.status_code == 302)
        claim3.refresh_from_db()
        check("认领状态 approved", claim3.status == ClaimStatus.APPROVED)
        r = c.post(f"/claims/{claim3.id}/complete/")
        check("确认完成", r.status_code == 302)
        claim3.refresh_from_db()
        item3 = Item.objects.get(pk=3)
        check("物品变 claimed", claim3.status == ClaimStatus.COMPLETED and item3.status == ItemStatus.CLAIMED)

        # 10. xiaoming 确认订单并完成
        c.logout()
        c.post("/login/", {"username": "xiaoming", "password": "123456"})
        r = c.post(f"/orders/{order.id}/confirm/")
        check("卖家确认订单", r.status_code == 302)
        order.refresh_from_db()
        check("订单 paid", order.status == OrderStatus.PAID)
        r = c.post(f"/orders/{order.id}/done/")
        check("完成交易", r.status_code == 302)
        order.refresh_from_db()
        item4 = Item.objects.get(pk=4)
        check("商品变 sold", order.status == OrderStatus.DONE and item4.status == ItemStatus.SOLD)

        # 11. 管理员后台
        c.logout()
        c.post("/login/", {"username": "admin", "password": "admin123456"})
        for url, kw in [("/admin/", "数据看板"), ("/admin/items/", "信息管理"),
                        ("/admin/claims/", "认领监管"), ("/admin/orders/", "交易监管"),
                        ("/admin/reports/?status=pending", "举报处理"),
                        ("/admin/users/", "用户管理"), ("/admin/logs/", "操作日志")]:
            r = c.get(url)
            check(f"后台 {url}", r.status_code == 200 and kw in r.content.decode())

        # 12. 处理举报（resolve + 下架）
        rep = Report.objects.filter(status="pending").first()
        r = c.post(f"/admin/reports/{rep.id}/handle/?status=pending",
                   {"action": "resolve", "note": "核实处理", "takedown": "1"})
        check("处理举报", r.status_code == 302)
        rep.refresh_from_db()
        check("举报 resolved", rep.status == "resolved")

        # 13. 普通用户不能进后台
        c.logout()
        c.post("/login/", {"username": "agou", "password": "123456"})
        r = c.get("/admin/")
        check("普通用户后台被拒", r.status_code == 302 and "/login/" in r.url or r.status_code == 302)

        # 14. 封禁 xiaohong 后无法登录
        c.logout()
        c.post("/login/", {"username": "admin", "password": "admin123456"})
        xh = User.objects.get(username="xiaohong")
        r = c.post(f"/admin/users/{xh.id}/ban/")
        check("封禁用户", r.status_code == 302)
        c.logout()
        r = c.post("/login/", {"username": "xiaohong", "password": "123456"})
        check("被封用户无法登录", "已被封禁" in r.content.decode())

    finally:
        teardown_test_environment()
        runner.teardown_databases(old_config)

    print("\n" + "=" * 50)
    print(f"通过 {len(passed)} 项，失败 {len(failed)} 项")
    if failed:
        print("失败项:", failed)
        sys.exit(1)
    print("全部冒烟测试通过 ✅")


if __name__ == "__main__":
    main()
