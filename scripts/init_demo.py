# -*- coding: utf-8 -*-
"""
演示数据初始化（幂等：已存在则先清空业务表再重建）。

用法：
  # SQLite 演示模式（默认）
  python manage.py shell -c "exec(open('scripts/init_demo.py',encoding='utf-8').read())"
  # 或直接：
  python scripts/init_demo.py

  # MySQL 正式模式
  set DJANGO_SETTINGS_MODULE=campus.settings
  python scripts/init_demo.py

账号：
  管理员  admin / admin123456
  学生    谢道驰 / 123456   （学号 24071120525）
  演示用户 xiaoming / xiaohong / agou，密码均为 123456
"""
import os
import sys
from datetime import timedelta

# 允许直接 python scripts/init_demo.py 运行
sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
os.environ.setdefault("DJANGO_SETTINGS_MODULE", "campus.settings_test")

import django  # noqa: E402

django.setup()

from django.utils import timezone  # noqa: E402

from app01.models import (Claim, Item, ItemStatus, ItemType, OperationLog,  # noqa: E402
                          Order, OrderStatus, Report, ReportStatus, User,
                          UserStatus)


def dt(hours_ago):
    return timezone.now() - timedelta(hours=hours_ago)


def run():
    print("==> 清空旧业务数据 ...")
    OperationLog.objects.all().delete()
    Report.objects.all().delete()
    Order.objects.all().delete()
    Claim.objects.all().delete()
    Item.objects.all().delete()
    User.objects.filter(is_superuser=False).delete()

    print("==> 创建账号 ...")
    admin, _ = User.objects.get_or_create(
        username="admin",
        defaults={"nickname": "平台管理员", "role": "admin", "status": UserStatus.ACTIVE,
                  "is_staff": True, "is_superuser": True, "college": "学生工作处",
                  "phone": "13800000000"})
    admin.set_password("admin123456")
    admin.save()

    students = [
        ("xiedaochi", "谢道驰", "24071120525", "软件工程学院", "13900000001"),
        ("xiaoming", "小明", "20240001", "计算机学院", "13911110001"),
        ("xiaohong", "小红", "20240002", "外国语学院", "13911110002"),
        ("agou", "阿狗", "20240003", "机械工程学院", "13911110003"),
    ]
    users = {}
    for uname, nick, sno, college, phone in students:
        u = User(username=uname, nickname=nick, college=college, phone=phone,
                 role="user", status=UserStatus.ACTIVE)
        u.set_password("123456")
        u.save()
        users[uname] = u

    print("==> 创建物品 ...")
    # (owner, type, title, category, desc, location, event_time, price, status, hours)
    items_data = [
        ("xiaoming", ItemType.FOUND, "捡到黑色双肩包一个（内有笔记本）", "生活用品",
         "今天下午在图书馆三楼自习区捡到黑色双肩包，内有笔记本和水杯，无明显证件。请失主描述包内物品特征后联系。",
         "图书馆三楼", "2026-12-13 15:20", 0, ItemStatus.OPEN, 2),
        ("xiaohong", ItemType.LOST, "丢失白色 AirPods Pro 耳机盒", "电子产品",
         "在一食堂到教学楼A座路上丢失白色 AirPods Pro 充电盒，盒身有轻微划痕，刻有字母 L。拾到者请联系，必有感谢！",
         "一食堂—教学楼A座", "2026-12-13 12:00", 50, ItemStatus.OPEN, 5),
        ("agou", ItemType.FOUND, "拾到校园卡一张（尾号 2046）", "证件卡片",
         "在篮球场边捡到校园卡一张，姓名隐去，尾号2046。请报出学号后四位认领。",
         "东区篮球场", "2026-12-12 18:30", 0, ItemStatus.OPEN, 20),
        ("xiaoming", ItemType.SALE, "九成新 机械键盘 红轴 87键", "电子产品",
         "自用机械键盘，雷柏红轴87键，使用一年，功能完好无拆修，换了静音轴所以出。附赠拔键器和备用键帽。",
         "计算机学院宿舍楼", "2026-12-11 20:00", 120, ItemStatus.ON_SALE, 30),
        ("xiaohong", ItemType.SALE, "考研英语真题集（黄皮书）全套", "书籍文具",
         "考研结束出清，英语一历年真题黄皮书全套，部分有铅笔笔记可擦除，另有作文范文一本。打包出，可小刀。",
         "外国语学院楼下", "2026-12-10 16:00", 35, ItemStatus.ON_SALE, 50),
        ("agou", ItemType.SALE, "捷安特山地自行车 26寸", "运动器材",
         "捷安特ATX系列山地车，26寸，变速正常，刹车刚换过，适合通勤。毕业带不走，诚心要可看车。",
         "东区车棚", "2026-12-09 10:00", 480, ItemStatus.ON_SALE, 70),
        ("xiaoming", ItemType.LOST, "丢失一串钥匙（带小熊挂件）", "钥匙水杯",
         "昨晚在操场跑步后丢失一串钥匙，共三把，带棕色小熊挂件和校园卡套。非常着急，麻烦好心人联系。",
         "学校操场", "2026-12-11 21:00", 30, ItemStatus.CLAIMED, 40),
        ("xiaohong", ItemType.FOUND, "捡到粉色保温杯一个", "钥匙水杯",
         "在二教203教室捡到粉色保温杯，杯底有名字缩写，已交至一楼门卫处也可联系我。",
         "第二教学楼203", "2026-12-08 14:00", 0, ItemStatus.CLAIMED, 90),
        ("agou", ItemType.SALE, "闲置宿舍小冰箱 50L", "生活用品",
         "50L单门小冰箱，制冷正常，宿舍限电可使用，毕业出。需自提，可帮忙搬到楼下。",
         "东区6栋", "2026-12-07 09:00", 260, ItemStatus.SOLD, 120),
        ("xiaoming", ItemType.SALE, "高数同济第七版教材（上下册）", "书籍文具",
         "高数教材上下册，几乎全新，无笔记，适合大一新生。两本一起出。",
         "图书馆门口", "2026-12-12 09:30", 25, ItemStatus.ON_SALE, 12),
    ]
    items = []
    for (owner, typ, title, cat, desc, loc, etime, price, status, hrs) in items_data:
        it = Item.objects.create(
            owner=users[owner], type=typ, title=title, category=cat,
            description=desc, location=loc, event_time=etime, price=price,
            status=status, view_count=10 + (hrs % 40))
        # 把创建时间回拨到对应小时前，保证“最新发布”排序自然
        Item.objects.filter(pk=it.pk).update(created_at=dt(hrs), updated_at=dt(hrs))
        it.created_at = dt(hrs)
        items.append(it)

    print("==> 创建认领 / 订单 / 举报 / 日志 ...")
    # 已完成认领：钥匙(item7)，申请人 xiaohong
    c1 = Claim.objects.create(
        item=items[6], applicant=users["xiaohong"], contact="13911110002",
        proof="钥匙共三把，棕色小熊挂件，卡套里有我写的名字缩写 XH",
        message="应该是我的，昨晚跑步丢的", status="completed",
        reviewer=admin, review_note="凭证核对一致，已交接")
    Claim.objects.filter(pk=c1.pk).update(
        created_at=dt(38), reviewed_at=dt(36), completed_at=dt(35))

    # 待审核认领：双肩包(item1)，申请人 xiaohong
    c2 = Claim.objects.create(
        item=items[0], applicant=users["xiaohong"], contact="13911110002",
        proof="黑色双肩包，内有一本《数据结构》教材、蓝色水杯，包侧有破损",
        message="我今天下午在图书馆丢的包", status="pending")
    Claim.objects.filter(pk=c2.pk).update(created_at=dt(1))

    # 进行中订单：键盘(item4)，买家 agou
    o1 = Order.objects.create(
        item=items[3], buyer=users["agou"], seller=users["xiaoming"],
        price=120, contact="13911110003", remark="今晚七点宿舍楼下交易可以吗",
        status=OrderStatus.PENDING)
    Order.objects.filter(pk=o1.pk).update(created_at=dt(3))

    # 已完成订单：小冰箱(item9)，买家 xiaohong
    o2 = Order.objects.create(
        item=items[8], buyer=users["xiaohong"], seller=users["agou"],
        price=260, contact="13911110002", remark="已自提", status=OrderStatus.DONE)
    Order.objects.filter(pk=o2.pk).update(
        created_at=dt(118), paid_at=dt(117), done_at=dt(110))

    # 待处理举报：键盘(item4)
    Report.objects.create(
        reporter=users["xiaohong"], item=items[3], target_user=users["xiaoming"],
        reason="其他", detail="怀疑是赃物，价格明显低于市价，希望平台核实",
        status=ReportStatus.PENDING)

    OperationLog.objects.create(
        user=users["xiaoming"], action="publish", target_type="item",
        target_id=items[3].id, detail="发布二手：机械键盘", ip="127.0.0.1")
    OperationLog.objects.create(
        user=admin, action="claim_approve", target_type="claim", target_id=c1.id,
        detail="审核通过认领申请", ip="127.0.0.1")

    print("=" * 56)
    print("演示数据初始化完成 ✅")
    print(f"  用户 {User.objects.count()} 个，物品 {Item.objects.count()} 条，"
          f"认领 {Claim.objects.count()} 条，订单 {Order.objects.count()} 笔，"
          f"举报 {Report.objects.count()} 条")
    print("  管理员 admin / admin123456")
    print("  学生   xiedaochi / 123456（谢道驰 24071120525）")
    print("  演示   xiaoming / xiaohong / agou，密码均为 123456")
    print("=" * 56)


if __name__ == "__main__":
    run()
