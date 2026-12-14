# -*- coding: utf-8 -*-
"""管理后台视图：数据看板 / 信息 / 认领 / 订单 / 举报 / 用户 / 日志。"""
from datetime import timedelta

from django.contrib import messages
from django.db.models import Count
from django.shortcuts import get_object_or_404, redirect, render
from django.utils import timezone

from .models import (Claim, ClaimStatus, Item, ItemStatus, ItemType,
                     OperationLog, Order, OrderStatus, Report, ReportStatus,
                     User, UserStatus)
from .utils import admin_required, write_log


@admin_required
def dashboard(request):
    cards = {
        "items_total": Item.objects.count(),
        "items_open": Item.objects.filter(status__in=[ItemStatus.OPEN, ItemStatus.ON_SALE]).count(),
        "claims_pending": Claim.objects.filter(status=ClaimStatus.PENDING).count(),
        "claims_done": Claim.objects.filter(status=ClaimStatus.COMPLETED).count(),
        "orders_done": Order.objects.filter(status=OrderStatus.DONE).count(),
        "reports_pending": Report.objects.filter(status=ReportStatus.PENDING).count(),
        "users": User.objects.filter(role="user").count(),
        "banned": User.objects.filter(status=UserStatus.BANNED).count(),
    }

    # 近 7 天发布趋势（后端算好柱高百分比，模板直接渲染）
    today = timezone.now().date()
    trend = []
    raw_vals = []
    for i in range(6, -1, -1):
        d = today - timedelta(days=i)
        c = Item.objects.filter(created_at__date=d).count()
        raw_vals.append(c)
        trend.append({"day": d.strftime("%m-%d"), "count": c, "height": 0})
    max_v = max(raw_vals) if raw_vals else 0
    for row in trend:
        row["height"] = round(row["count"] / max_v * 100) if max_v > 0 else 0

    # 分类分布
    cat_rows = Item.objects.values("category").annotate(c=Count("id")).order_by("-c")

    # 类型分布 + 环形图分段（后端算好百分比，模板直接渲染 conic-gradient）
    type_rows = {r["type"]: r["c"] for r in
                 Item.objects.values("type").annotate(c=Count("id"))}
    type_total = sum(type_rows.values())
    donut_colors = {"lost": "#f59e0b", "found": "#16a34a", "sale": "#2563eb"}
    type_segments, acc = [], 0.0
    for key, label in ItemType.choices:
        c = type_rows.get(key, 0)
        pct = round(c / type_total * 100, 2) if type_total else 0.0
        type_segments.append({"key": key, "label": label, "count": c, "pct": pct,
                              "color": donut_colors[key], "start": round(acc, 2),
                              "end": round(acc + pct, 2)})
        acc += pct
    donut_gradient = ", ".join(
        f"{s['color']} {s['start']}% {s['end']}%" for s in type_segments)

    claim_total = Claim.objects.filter(
        status__in=[ClaimStatus.COMPLETED, ClaimStatus.REJECTED]).count()
    claim_ok = Claim.objects.filter(status=ClaimStatus.COMPLETED).count()
    claim_rate = round(claim_ok / claim_total * 100, 1) if claim_total else 0.0

    pending_reports = Report.objects.filter(status=ReportStatus.PENDING) \
        .select_related("item", "reporter").order_by("-created_at")[:5]
    pending_claims = Claim.objects.filter(status=ClaimStatus.PENDING) \
        .select_related("item", "applicant").order_by("-created_at")[:5]

    return render(request, "admin/dashboard.html", {
        "cards": cards, "trend": trend,
        "cat_rows": cat_rows, "type_segments": type_segments,
        "donut_gradient": donut_gradient, "type_total": type_total,
        "claim_rate": claim_rate, "claim_total": claim_total,
        "pending_reports": pending_reports, "pending_claims": pending_claims})


@admin_required
def admin_items(request):
    status = request.GET.get("status", "")
    typ = request.GET.get("type", "")
    qs = Item.objects.select_related("owner").all()
    if status:
        qs = qs.filter(status=status)
    if typ in ItemType.values:
        qs = qs.filter(type=typ)
    qs = qs.order_by("-created_at")
    return render(request, "admin/items.html",
                 {"items": qs, "status": status, "typ": typ})


@admin_required
def takedown(request, item_id):
    item = get_object_or_404(Item, pk=item_id)
    reason = request.POST.get("reason", "违规下架").strip() or "违规下架"
    item.status = ItemStatus.REMOVED
    item.save(update_fields=["status", "updated_at"])
    write_log(request, request.user, "admin_takedown", "item", item.id,
              f"后台下架：{item.title}，原因：{reason}")
    messages.success(request, f"已下架违规信息：{item.title}")
    return redirect(request.META.get("HTTP_REFERER") or "/admin/items/")


@admin_required
def admin_claims(request):
    status = request.GET.get("status", "")
    qs = Claim.objects.select_related("item", "applicant", "item__owner").all()
    if status:
        qs = qs.filter(status=status)
    qs = qs.order_by("-created_at")
    return render(request, "admin/claims.html", {"claims": qs, "status": status})


@admin_required
def admin_orders(request):
    status = request.GET.get("status", "")
    qs = Order.objects.select_related("item", "buyer", "seller").all()
    if status:
        qs = qs.filter(status=status)
    qs = qs.order_by("-created_at")
    return render(request, "admin/orders.html", {"orders": qs, "status": status})


@admin_required
def admin_reports(request):
    status = request.GET.get("status", ReportStatus.PENDING)
    qs = Report.objects.select_related("item", "reporter", "target_user").all()
    if status:
        qs = qs.filter(status=status)
    qs = qs.order_by("-created_at")
    return render(request, "admin/reports.html", {"reports": qs, "status": status})


@admin_required
def report_handle(request, report_id):
    report = get_object_or_404(Report, pk=report_id)
    action = request.POST.get("action", "")
    note = request.POST.get("note", "").strip()
    now = timezone.now()

    if action == "resolve":
        report.status = ReportStatus.RESOLVED
        report.handler = request.user
        report.handle_note = note or "已核实并处理"
        report.handled_at = now
        report.save()
        if request.POST.get("takedown") == "1" and report.item_id:
            Item.objects.filter(pk=report.item_id).update(status=ItemStatus.REMOVED)
        if request.POST.get("ban_user") == "1" and report.target_user_id:
            User.objects.filter(pk=report.target_user_id).update(status=UserStatus.BANNED)
        write_log(request, request.user, "report_resolve", "report", report.id,
                  f"处理举报 #{report.id}：{note}")
        messages.success(request, "举报已处理")
    elif action == "reject":
        report.status = ReportStatus.REJECTED
        report.handler = request.user
        report.handle_note = note or "举报不成立"
        report.handled_at = now
        report.save()
        write_log(request, request.user, "report_reject", "report", report.id,
                  f"驳回举报 #{report.id}")
        messages.info(request, "举报已驳回")
    else:
        messages.error(request, "无效操作")
    return redirect(f"/admin/reports/?status={request.GET.get('status', 'pending')}")


@admin_required
def admin_users(request):
    kw = request.GET.get("q", "").strip()
    qs = User.objects.filter(role="user").annotate(
        item_count=Count("items"), report_count=Count("reports_received"))
    if kw:
        qs = qs.filter(username__icontains=kw) | qs.filter(nickname__icontains=kw) \
            | qs.filter(college__icontains=kw)
    qs = qs.order_by("-date_joined")
    return render(request, "admin/users.html", {"users": qs, "kw": kw})


@admin_required
def user_ban(request, user_id):
    user = get_object_or_404(User, pk=user_id, role="user")
    if user.status == UserStatus.BANNED:
        user.status = UserStatus.ACTIVE
        action, msg = "user_unban", f"已解封用户：{user.nickname}"
    else:
        user.status = UserStatus.BANNED
        action, msg = "user_ban", f"已封禁用户：{user.nickname}"
    user.save(update_fields=["status"])
    write_log(request, request.user, action, "user", user.id, msg)
    messages.success(request, msg)
    return redirect(f"/admin/users/?q={request.GET.get('q', '')}")


@admin_required
def admin_logs(request):
    logs = OperationLog.objects.select_related("user").all()[:300]
    return render(request, "admin/logs.html", {"logs": logs})
