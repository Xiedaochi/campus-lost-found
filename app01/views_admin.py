# -*- coding: utf-8 -*-
"""后台管理视图：看板 / 信息 / 认领 / 订单 / 举报 / 用户 / 日志。

整改要点（对应 PDF 阶段6 安全专项与阶段5 可追溯）：
- 所有写操作（下架/举报处理/封禁）加 @require_POST；
- 封禁同时置 is_active=False（Django 认证层与自定义 status 双重生效），
  解封恢复；登录视图对“密码正确但被封禁”给出明确提示；
- 列表筛选参数走白名单，回跳用 urlencode，避免参数注入；
- 所有后台写操作写 OperationLog 审计日志；
- 附录B-2：六个管理列表统一 Paginator 分页，处理/封禁后回跳保留筛选与页码。
"""
from urllib.parse import urlencode

from django.contrib import messages
from django.db.models import Count, Q
from django.shortcuts import get_object_or_404, redirect, render
from django.utils import timezone
from django.views.decorators.http import require_POST

from .models import (Claim, ClaimStatus, Item, ItemStatus, ItemType, Order,
                     OrderStatus, OperationLog, Report, ReportStatus, User,
                     UserStatus)
from .utils import (ADMIN_PAGE_SIZE, LOG_PAGE_SIZE, admin_required,
                   paginate_queryset, safe_redirect, write_log)


@admin_required
def dashboard(request):
    context = {
        "user_count": User.objects.filter(role="user").count(),
        "item_count": Item.objects.count(),
        "claim_pending": Claim.objects.filter(status=ClaimStatus.PENDING).count(),
        "order_count": Order.objects.count(),
        "report_pending": Report.objects.filter(status=ReportStatus.PENDING).count(),
        "item_by_type": Item.objects.values("type").annotate(n=Count("id")),
        "recent_reports": Report.objects.select_related("item", "reporter")
        .order_by("-created_at")[:5],
        "recent_logs": OperationLog.objects.select_related("user").order_by("-created_at")[:8],
    }
    return render(request, "admin/dashboard.html", context)


@admin_required
def admin_items(request):
    typ = request.GET.get("type", "").strip()
    status = request.GET.get("status", "").strip()
    kw = request.GET.get("q", "").strip()
    qs = Item.objects.select_related("owner").order_by("-created_at")
    if typ in ItemType.values:
        qs = qs.filter(type=typ)
    if status in ItemStatus.values:
        qs = qs.filter(status=status)
    if kw:
        qs = qs.filter(Q(title__icontains=kw) | Q(description__icontains=kw)
                       | Q(owner__username__icontains=kw))
    page_obj = paginate_queryset(request, qs, ADMIN_PAGE_SIZE, "page")
    return render(request, "admin/items.html",
                 {"items": page_obj, "typ": typ, "status": status, "kw": kw,
                  "status_choices": ItemStatus.choices})


@admin_required
@require_POST
def takedown(request, item_id):
    item = get_object_or_404(Item, pk=item_id)
    reason = request.POST.get("reason", "").strip() or "违规内容"
    item.status = ItemStatus.REMOVED
    item.save(update_fields=["status", "updated_at"])
    write_log(request, request.user, "admin_takedown", "item", item.id,
              f"管理员下架：{item.title}；原因：{reason}")
    messages.success(request, f"已下架信息：{item.title}")
    return safe_redirect(request, "/admin/items/")


@admin_required
def admin_claims(request):
    status = request.GET.get("status", "").strip()
    qs = Claim.objects.select_related("item", "applicant", "item__owner").order_by("-created_at")
    if status in ClaimStatus.values:
        qs = qs.filter(status=status)
    page_obj = paginate_queryset(request, qs, ADMIN_PAGE_SIZE, "page")
    return render(request, "admin/claims.html",
                 {"claims": page_obj, "status": status})


@admin_required
def admin_orders(request):
    status = request.GET.get("status", "").strip()
    qs = Order.objects.select_related("item", "buyer", "seller").order_by("-created_at")
    if status in OrderStatus.values:
        qs = qs.filter(status=status)
    page_obj = paginate_queryset(request, qs, ADMIN_PAGE_SIZE, "page")
    return render(request, "admin/orders.html",
                 {"orders": page_obj, "status": status})


@admin_required
def admin_reports(request):
    status = request.GET.get("status", "pending").strip()
    if status not in ReportStatus.values:
        status = "pending"
    qs = Report.objects.select_related("item", "reporter", "target_user") \
        .order_by("-created_at")
    if status:
        qs = qs.filter(status=status)
    page_obj = paginate_queryset(request, qs, ADMIN_PAGE_SIZE, "page")
    return render(request, "admin/reports.html",
                 {"reports": page_obj, "status": status})


@admin_required
@require_POST
def report_handle(request, report_id):
    report = get_object_or_404(Report, pk=report_id)
    action = request.POST.get("action", "")
    # 回跳状态白名单，避免把任意参数拼进 URL；页码仅接受纯数字
    back_status = request.GET.get("status", "pending")
    if back_status not in ReportStatus.values:
        back_status = "pending"
    back_page = request.GET.get("page", "").strip()

    if action == "resolve":
        report.status = ReportStatus.RESOLVED
        report.handler = request.user
        report.handle_note = request.POST.get("note", "").strip() or "管理员已核实处理"
        report.handled_at = timezone.now()
        report.save()

        # 可选：同时下架被举报物品（已成交/已认领的终态物品不覆盖状态）
        if request.POST.get("takedown") == "1" and report.item_id:
            Item.objects.filter(pk=report.item_id) \
                .exclude(status__in=[ItemStatus.SOLD, ItemStatus.CLAIMED]) \
                .update(status=ItemStatus.REMOVED)

        # 可选：同时封禁被举报用户（认证层 + 自定义状态双重失效）
        if request.POST.get("ban_user") == "1" and report.target_user_id:
            target = report.target_user
            target.status = UserStatus.BANNED
            target.is_active = False
            target.save(update_fields=["status", "is_active"])
            write_log(request, request.user, "admin_ban_from_report", "user",
                      target.id, f"处理举报 #{report.id} 时联动封禁：{target.username}")

        write_log(request, request.user, "report_resolve", "report", report.id,
                  f"处理举报 #{report.id}，下架={request.POST.get('takedown') == '1'}，"
                  f"封禁={request.POST.get('ban_user') == '1'}")
        messages.success(request, "举报已处理")
    elif action == "reject":
        report.status = ReportStatus.REJECTED
        report.handler = request.user
        report.handle_note = request.POST.get("note", "").strip() or "举报不成立"
        report.handled_at = timezone.now()
        report.save()
        write_log(request, request.user, "report_reject", "report", report.id,
                  f"驳回举报 #{report.id}")
        messages.info(request, "举报已驳回")
    else:
        messages.error(request, "无效操作")

    params = {"status": back_status}
    if back_page.isdigit():
        params["page"] = back_page
    return redirect(f"/admin/reports/?{urlencode(params)}")


@admin_required
def admin_users(request):
    kw = request.GET.get("q", "").strip()
    qs = User.objects.filter(role="user").annotate(
        item_count=Count("items"),
        claim_count=Count("claims"),
        order_count=Count("bought_orders"),
        report_count=Count("reports_received"))
    if kw:
        qs = qs.filter(Q(username__icontains=kw) | Q(nickname__icontains=kw)
                       | Q(college__icontains=kw))
    page_obj = paginate_queryset(request, qs.order_by("-date_joined"),
                                 ADMIN_PAGE_SIZE, "page")
    return render(request, "admin/users.html",
                 {"users": page_obj, "kw": kw})


@admin_required
@require_POST
def user_ban(request, user_id):
    target = get_object_or_404(User, pk=user_id, role="user")
    q = request.GET.get("q", "").strip()
    page = request.GET.get("page", "").strip()
    if target.status == UserStatus.BANNED:
        target.status = UserStatus.ACTIVE
        target.is_active = True
        msg = f"已解封用户：{target.nickname}"
        log_action = "user_unban"
    else:
        target.status = UserStatus.BANNED
        target.is_active = False  # 认证层同步失效，纵深防御
        msg = f"已封禁用户：{target.nickname}"
        log_action = "user_ban"
    target.save(update_fields=["status", "is_active"])
    write_log(request, request.user, log_action, "user", target.id, msg)
    messages.success(request, msg)
    # q 经 urlencode 编码，避免特殊字符破坏回跳地址；page 仅保留纯数字页码
    params = {"q": q}
    if page.isdigit():
        params["page"] = page
    return redirect(f"/admin/users/?{urlencode(params)}")


@admin_required
def admin_logs(request):
    qs = OperationLog.objects.select_related("user").order_by("-created_at")
    action = request.GET.get("action", "").strip()
    if action:
        qs = qs.filter(action__icontains=action)
    page_obj = paginate_queryset(request, qs, LOG_PAGE_SIZE, "page")
    return render(request, "admin/logs.html",
                 {"logs": page_obj, "action": action})
