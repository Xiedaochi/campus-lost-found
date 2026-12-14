# -*- coding: utf-8 -*-
"""
数据模型（Django ORM）。
7 张表：User(扩展) / Item / Claim / Order / Report / OperationLog
状态机常量集中在此，供视图、模板、种子脚本统一引用。
"""
from django.contrib.auth.models import AbstractUser
from django.db import models


# ---------------------------------------------------------------------------
# 常量与状态机
# ---------------------------------------------------------------------------
class ItemType(models.TextChoices):
    LOST = "lost", "寻物启事"
    FOUND = "found", "招领启事"
    SALE = "sale", "二手交易"


class ItemStatus(models.TextChoices):
    OPEN = "open", "进行中"          # 寻物寻找中 / 招领待认领
    ON_SALE = "on_sale", "在售"
    CLAIMED = "claimed", "已认领/找回"
    SOLD = "sold", "已售出"
    REMOVED = "removed", "已下架"


class ClaimStatus(models.TextChoices):
    PENDING = "pending", "待审核"
    APPROVED = "approved", "已通过·待交接"
    REJECTED = "rejected", "已驳回"
    COMPLETED = "completed", "已完成认领"
    CANCELLED = "cancelled", "已取消"


class OrderStatus(models.TextChoices):
    PENDING = "pending", "待卖家确认"
    PAID = "paid", "买家已付款·待交货"
    DONE = "done", "交易完成"
    CANCELLED = "cancelled", "已取消"


class ReportStatus(models.TextChoices):
    PENDING = "pending", "待处理"
    RESOLVED = "resolved", "已处理"
    REJECTED = "rejected", "已驳回"


class UserStatus(models.TextChoices):
    ACTIVE = "active", "正常"
    BANNED = "banned", "已封禁"


CATEGORIES = [
    "电子产品", "证件卡片", "书籍文具", "生活用品", "衣物配饰",
    "钥匙水杯", "运动器材", "美妆服饰", "其他",
]

REPORT_REASONS = ["虚假信息", "违规物品", "欺诈/诈骗", "骚扰辱骂", "其他"]


# ---------------------------------------------------------------------------
# 用户：扩展 Django 内置 User（保留 username/password/is_staff 等）
# ---------------------------------------------------------------------------
class User(AbstractUser):
    nickname = models.CharField("昵称", max_length=30, blank=True)
    phone = models.CharField("手机号", max_length=20, blank=True, default="")
    college = models.CharField("学院", max_length=60, blank=True, default="")
    role = models.CharField("角色", max_length=10, default="user",
                            choices=[("user", "普通用户"), ("admin", "管理员")])
    status = models.CharField("账号状态", max_length=10, default=UserStatus.ACTIVE,
                              choices=UserStatus.choices)
    created_at = models.DateTimeField("注册时间", auto_now_add=True)

    class Meta:
        db_table = "users"
        verbose_name = "用户"
        verbose_name_plural = verbose_name

    def __str__(self):
        return self.nickname or self.username

    @property
    def is_admin(self):
        return self.role == "admin" or self.is_superuser


# ---------------------------------------------------------------------------
# 物品：寻物 / 招领 / 二手 三类统一表
# ---------------------------------------------------------------------------
class Item(models.Model):
    owner = models.ForeignKey(User, on_delete=models.CASCADE, related_name="items",
                              verbose_name="发布者")
    type = models.CharField("类型", max_length=10, choices=ItemType.choices,
                            default=ItemType.LOST)
    title = models.CharField("标题", max_length=80)
    category = models.CharField("分类", max_length=20, choices=[(c, c) for c in CATEGORIES])
    description = models.TextField("详细描述")
    location = models.CharField("地点", max_length=120, blank=True, default="")
    event_time = models.CharField("相关时间", max_length=30, blank=True, default="")
    price = models.DecimalField("价格/悬赏", max_digits=10, decimal_places=2, default=0)
    image = models.ImageField("图片", upload_to="uploads/%Y%m/", blank=True, null=True)
    status = models.CharField("状态", max_length=12, choices=ItemStatus.choices,
                              default=ItemStatus.OPEN)
    view_count = models.PositiveIntegerField("浏览量", default=0)
    created_at = models.DateTimeField("发布时间", auto_now_add=True)
    updated_at = models.DateTimeField("更新时间", auto_now=True)

    class Meta:
        db_table = "items"
        ordering = ["-created_at"]
        verbose_name = "物品信息"
        verbose_name_plural = verbose_name
        indexes = [
            models.Index(fields=["type", "status"]),
            models.Index(fields=["category"]),
            models.Index(fields=["created_at"]),
        ]

    def __str__(self):
        return f"[{self.get_type_display()}] {self.title}"

    @property
    def status_label(self):
        if self.status == ItemStatus.OPEN:
            if self.type == ItemType.LOST:
                return "寻找中"
            if self.type == ItemType.FOUND:
                return "待认领"
            return "在售"
        return self.get_status_display()

    @property
    def is_active(self):
        return self.status in (ItemStatus.OPEN, ItemStatus.ON_SALE)


# ---------------------------------------------------------------------------
# 认领申请
# ---------------------------------------------------------------------------
class Claim(models.Model):
    item = models.ForeignKey(Item, on_delete=models.CASCADE, related_name="claims",
                            verbose_name="物品")
    applicant = models.ForeignKey(User, on_delete=models.CASCADE,
                                  related_name="claims", verbose_name="申请人")
    contact = models.CharField("联系方式", max_length=60)
    proof = models.TextField("认领凭证（物品特征）")
    message = models.TextField("留言", blank=True, default="")
    status = models.CharField("状态", max_length=12, choices=ClaimStatus.choices,
                              default=ClaimStatus.PENDING)
    reviewer = models.ForeignKey(User, on_delete=models.SET_NULL, null=True, blank=True,
                                 related_name="reviewed_claims", verbose_name="审核人")
    review_note = models.CharField("审核备注", max_length=200, blank=True, default="")
    created_at = models.DateTimeField("申请时间", auto_now_add=True)
    reviewed_at = models.DateTimeField("审核时间", null=True, blank=True)
    completed_at = models.DateTimeField("完成时间", null=True, blank=True)

    class Meta:
        db_table = "claims"
        ordering = ["-created_at"]
        verbose_name = "认领申请"
        verbose_name_plural = verbose_name

    def __str__(self):
        return f"认领#{self.id} {self.item.title} - {self.applicant}"


# ---------------------------------------------------------------------------
# 二手交易订单
# ---------------------------------------------------------------------------
class Order(models.Model):
    item = models.ForeignKey(Item, on_delete=models.CASCADE, related_name="orders",
                             verbose_name="商品")
    buyer = models.ForeignKey(User, on_delete=models.CASCADE, related_name="bought_orders",
                              verbose_name="买家")
    seller = models.ForeignKey(User, on_delete=models.CASCADE, related_name="sold_orders",
                               verbose_name="卖家")
    price = models.DecimalField("成交价格", max_digits=10, decimal_places=2)
    contact = models.CharField("联系方式", max_length=60)
    remark = models.TextField("留言", blank=True, default="")
    status = models.CharField("状态", max_length=12, choices=OrderStatus.choices,
                              default=OrderStatus.PENDING)
    created_at = models.DateTimeField("下单时间", auto_now_add=True)
    paid_at = models.DateTimeField("付款时间", null=True, blank=True)
    done_at = models.DateTimeField("完成时间", null=True, blank=True)
    cancelled_at = models.DateTimeField("取消时间", null=True, blank=True)

    class Meta:
        db_table = "orders"
        ordering = ["-created_at"]
        verbose_name = "交易订单"
        verbose_name_plural = verbose_name

    def __str__(self):
        return f"订单#{self.id} {self.item.title}"


# ---------------------------------------------------------------------------
# 举报
# ---------------------------------------------------------------------------
class Report(models.Model):
    reporter = models.ForeignKey(User, on_delete=models.CASCADE, related_name="reports_made",
                                 verbose_name="举报人")
    item = models.ForeignKey(Item, on_delete=models.SET_NULL, null=True, blank=True,
                            related_name="reports", verbose_name="被举报物品")
    target_user = models.ForeignKey(User, on_delete=models.SET_NULL, null=True, blank=True,
                                    related_name="reports_received", verbose_name="被举报用户")
    reason = models.CharField("举报原因", max_length=30,
                             choices=[(r, r) for r in REPORT_REASONS])
    detail = models.TextField("详细说明", blank=True, default="")
    status = models.CharField("状态", max_length=12, choices=ReportStatus.choices,
                              default=ReportStatus.PENDING)
    handler = models.ForeignKey(User, on_delete=models.SET_NULL, null=True, blank=True,
                                related_name="handled_reports", verbose_name="处理人")
    handle_note = models.CharField("处理备注", max_length=200, blank=True, default="")
    created_at = models.DateTimeField("举报时间", auto_now_add=True)
    handled_at = models.DateTimeField("处理时间", null=True, blank=True)

    class Meta:
        db_table = "reports"
        ordering = ["-created_at"]
        verbose_name = "举报"
        verbose_name_plural = verbose_name

    def __str__(self):
        return f"举报#{self.id} {self.reason}"


# ---------------------------------------------------------------------------
# 操作日志（审计留痕）
# ---------------------------------------------------------------------------
class OperationLog(models.Model):
    user = models.ForeignKey(User, on_delete=models.SET_NULL, null=True, blank=True,
                            related_name="logs", verbose_name="操作人")
    action = models.CharField("动作", max_length=40)
    target_type = models.CharField("对象类型", max_length=30, blank=True, default="")
    target_id = models.IntegerField("对象ID", null=True, blank=True)
    detail = models.CharField("详情", max_length=300, blank=True, default="")
    ip = models.GenericIPAddressField("IP", null=True, blank=True)
    created_at = models.DateTimeField("时间", auto_now_add=True)

    class Meta:
        db_table = "operation_logs"
        ordering = ["-created_at"]
        verbose_name = "操作日志"
        verbose_name_plural = verbose_name

    def __str__(self):
        return f"{self.action} @ {self.created_at:%Y-%m-%d %H:%M}"
