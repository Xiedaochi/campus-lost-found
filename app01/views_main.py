# -*- coding: utf-8 -*-
"""前台业务视图：首页 / 检索 / 发布 / 详情 / 认领 / 订单 / 举报 / 个人中心。"""
from django.contrib import messages
from django.db.models import Q
from django.shortcuts import get_object_or_404, redirect, render
from django.utils import timezone

from .models import (CATEGORIES, Claim, ClaimStatus, Item, ItemStatus,
                     ItemType, Order, OrderStatus, Report, ReportStatus,
                     REPORT_REASONS, User)
from .utils import admin_required, login_required, write_log


# ---------------------------------------------------------------------------
# 首页
# ---------------------------------------------------------------------------
def index(request):
    latest = Item.objects.filter(status__in=[ItemStatus.OPEN, ItemStatus.ON_SALE]) \
        .select_related("owner")[:8]
    stats = {
        "items": Item.objects.count(),
        "claims_done": Claim.objects.filter(status=ClaimStatus.COMPLETED).count(),
        "orders_done": Order.objects.filter(status=OrderStatus.DONE).count(),
        "users": User.objects.filter(role="user").count(),
    }
    return render(request, "index.html", {"latest": latest, "stats": stats})


# ---------------------------------------------------------------------------
# 多条件组合检索
# ---------------------------------------------------------------------------
def item_list(request):
    qs = Item.objects.select_related("owner").filter(
        status__in=[ItemStatus.OPEN, ItemStatus.ON_SALE])
    g = request.GET

    typ = g.get("type", "").strip()
    if typ in ItemType.values:
        qs = qs.filter(type=typ)

    category = g.get("category", "").strip()
    if category in CATEGORIES:
        qs = qs.filter(category=category)

    kw = g.get("q", "").strip()
    if kw:
        qs = qs.filter(Q(title__icontains=kw) | Q(description__icontains=kw)
                       | Q(location__icontains=kw))

    location = g.get("location", "").strip()
    if location:
        qs = qs.filter(location__icontains=location)

    pmin = g.get("price_min", "").strip()
    pmax = g.get("price_max", "").strip()
    if pmin:
        try:
            qs = qs.filter(price__gte=float(pmin))
        except ValueError:
            pass
    if pmax:
        try:
            qs = qs.filter(price__lte=float(pmax))
        except ValueError:
            pass

    date_from = g.get("date_from", "").strip()
    date_to = g.get("date_to", "").strip()
    if date_from:
        qs = qs.filter(created_at__date__gte=date_from)
    if date_to:
        qs = qs.filter(created_at__date__lte=date_to)

    sort = g.get("sort", "new")
    if sort == "price_asc":
        qs = qs.order_by("price", "-created_at")
    elif sort == "price_desc":
        qs = qs.order_by("-price", "-created_at")
    elif sort == "hot":
        qs = qs.order_by("-view_count", "-created_at")
    else:
        qs = qs.order_by("-created_at")

    return render(request, "items.html", {"items": qs, "filters": g})


# ---------------------------------------------------------------------------
# 详情
# ---------------------------------------------------------------------------
def item_detail(request, item_id):
    item = get_object_or_404(Item.objects.select_related("owner"), pk=item_id)
    Item.objects.filter(pk=item.pk).update(view_count=item.view_count + 1)
    item.view_count += 1

    my_claim = my_order = None
    if request.user.is_authenticated:
        my_claim = Claim.objects.filter(item=item, applicant=request.user) \
            .order_by("-created_at").first()
        my_order = Order.objects.filter(item=item, buyer=request.user) \
            .order_by("-created_at").first()

    claims = item.claims.select_related("applicant").order_by("-created_at")
    return render(request, "item_detail.html", {
        "item": item, "my_claim": my_claim, "my_order": my_order, "claims": claims})


# ---------------------------------------------------------------------------
# 发布
# ---------------------------------------------------------------------------
@login_required
def publish(request):
    if request.method == "POST":
        f = request.POST
        typ = f.get("type", "")
        title = f.get("title", "").strip()
        category = f.get("category", "")
        description = f.get("description", "").strip()
        location = f.get("location", "").strip()
        event_time = f.get("event_time", "").strip()
        price_raw = f.get("price", "0").strip() or "0"
        image = request.FILES.get("image")

        error = None
        if typ not in ItemType.values:
            error = "请选择发布类型"
        elif len(title) < 4:
            error = "标题至少 4 个字"
        elif category not in CATEGORIES:
            error = "请选择分类"
        elif len(description) < 10:
            error = "详细描述至少 10 个字，便于对方核对"
        else:
            try:
                price = float(price_raw)
                if price < 0:
                    raise ValueError
            except ValueError:
                error = "价格需为不小于 0 的数字"

        if error:
            messages.error(request, error)
            return render(request, "publish.html", {"form": f})

        status = ItemStatus.OPEN if typ in (ItemType.LOST, ItemType.FOUND) else ItemStatus.ON_SALE
        item = Item.objects.create(
            owner=request.user, type=typ, title=title, category=category,
            description=description, location=location, event_time=event_time,
            price=price, status=status, image=image)
        write_log(request, request.user, "publish", "item", item.id,
                  f"发布{ItemType(typ).label}：{title}")
        messages.success(request, "发布成功，已进入信息列表")
        return redirect("item_detail", item_id=item.id)

    return render(request, "publish.html")


# ---------------------------------------------------------------------------
# 认领申请
# ---------------------------------------------------------------------------
@login_required
def claim_apply(request, item_id):
    item = get_object_or_404(Item, pk=item_id)
    if item.type not in (ItemType.LOST, ItemType.FOUND):
        return redirect("item_detail", item_id=item_id)
    if item.owner_id == request.user.id:
        messages.error(request, "不能认领自己发布的信息")
        return redirect("item_detail", item_id=item_id)
    if item.status != ItemStatus.OPEN:
        messages.warning(request, "该信息已结束，无法再提交认领")
        return redirect("item_detail", item_id=item_id)

    contact = request.POST.get("contact", "").strip()
    proof = request.POST.get("proof", "").strip()
    message = request.POST.get("message", "").strip()
    if not contact or len(proof) < 5:
        messages.error(request, "请填写联系方式和至少 5 个字的认领凭证（物品特征）")
        return redirect("item_detail", item_id=item_id)

    dup = Claim.objects.filter(item=item, applicant=request.user,
                               status__in=[ClaimStatus.PENDING, ClaimStatus.APPROVED]).exists()
    if dup:
        messages.warning(request, "你已提交过认领申请，请勿重复提交")
        return redirect("item_detail", item_id=item_id)

    claim = Claim.objects.create(item=item, applicant=request.user, contact=contact,
                                 proof=proof, message=message, status=ClaimStatus.PENDING)
    write_log(request, request.user, "claim_apply", "claim", claim.id,
              f"提交认领申请：{item.title}")
    messages.success(request, "认领申请已提交，等待发布者审核")
    return redirect("item_detail", item_id=item_id)


@login_required
def claim_review(request, claim_id):
    claim = get_object_or_404(Claim, pk=claim_id)
    item = claim.item
    if item.owner_id != request.user.id and not request.user.is_admin:
        messages.error(request, "只有发布者或管理员可以审核该申请")
        return redirect("my_claims")
    if claim.status != ClaimStatus.PENDING:
        messages.warning(request, "该申请已处理")
        return redirect("my_claims")

    action = request.POST.get("action", "")
    note = request.POST.get("note", "").strip()
    now = timezone.now()
    if action == "approve":
        claim.status = ClaimStatus.APPROVED
        claim.reviewer = request.user
        claim.review_note = note or "凭证核对通过"
        claim.reviewed_at = now
        claim.save()
        write_log(request, request.user, "claim_approve", "claim", claim.id,
                  f"通过认领申请：{item.title}")
        messages.success(request, "已通过认领申请，请与对方线下交接后点击“确认完成”")
    elif action == "reject":
        claim.status = ClaimStatus.REJECTED
        claim.reviewer = request.user
        claim.review_note = note or "凭证不符"
        claim.reviewed_at = now
        claim.save()
        write_log(request, request.user, "claim_reject", "claim", claim.id,
                  f"驳回认领申请：{item.title}")
        messages.info(request, "已驳回该认领申请")
    else:
        messages.error(request, "无效操作")
    return redirect(request.META.get("HTTP_REFERER") or "/me/?tab=claims")


@login_required
def claim_complete(request, claim_id):
    claim = get_object_or_404(Claim, pk=claim_id)
    item = claim.item
    if item.owner_id != request.user.id and not request.user.is_admin:
        messages.error(request, "只有发布者或管理员可以确认完成")
        return redirect("my_claims")
    if claim.status != ClaimStatus.APPROVED:
        messages.warning(request, "仅“已通过·待交接”的申请可以确认完成")
        return redirect("my_claims")

    claim.status = ClaimStatus.COMPLETED
    claim.completed_at = timezone.now()
    claim.save()
    item.status = ItemStatus.CLAIMED
    item.save(update_fields=["status", "updated_at"])
    write_log(request, request.user, "claim_complete", "claim", claim.id,
              f"认领完成，物品闭环：{item.title}")
    messages.success(request, "已确认交接完成，物品状态更新为“已认领/已找回”")
    return redirect("my_claims")


# ---------------------------------------------------------------------------
# 二手交易
# ---------------------------------------------------------------------------
@login_required
def order_create(request, item_id):
    item = get_object_or_404(Item, pk=item_id)
    if item.type != ItemType.SALE:
        return redirect("item_detail", item_id=item_id)
    if item.owner_id == request.user.id:
        messages.error(request, "不能购买自己发布的商品")
        return redirect("item_detail", item_id=item_id)
    if item.status != ItemStatus.ON_SALE:
        messages.warning(request, "该商品已不在售")
        return redirect("item_detail", item_id=item_id)

    contact = request.POST.get("contact", "").strip()
    remark = request.POST.get("remark", "").strip()
    if not contact:
        messages.error(request, "请填写联系方式")
        return redirect("item_detail", item_id=item_id)

    exists = Order.objects.filter(item=item, buyer=request.user,
                                  status__in=[OrderStatus.PENDING, OrderStatus.PAID]).exists()
    if exists:
        messages.warning(request, "你已有该商品的进行中订单")
        return redirect("item_detail", item_id=item_id)

    order = Order.objects.create(item=item, buyer=request.user, seller=item.owner,
                                 price=item.price, contact=contact, remark=remark,
                                 status=OrderStatus.PENDING)
    write_log(request, request.user, "order_create", "order", order.id,
              f"下单：{item.title} ¥{item.price}")
    messages.success(request, "下单成功，等待卖家确认")
    return redirect("my_orders")


@login_required
def order_action(request, order_id, action):
    order = get_object_or_404(Order, pk=order_id)
    if request.user.id not in (order.buyer_id, order.seller_id) and not request.user.is_admin:
        messages.error(request, "无权操作该订单")
        return redirect("my_orders")

    item = order.item
    now = timezone.now()
    status = order.status
    ok = False

    if action == "confirm" and order.seller_id == request.user.id and status == OrderStatus.PENDING:
        order.status = OrderStatus.PAID
        order.paid_at = now
        ok, msg = True, "卖家已确认，请线下完成交货与付款"
    elif action == "pay" and order.buyer_id == request.user.id and status == OrderStatus.PENDING:
        order.status = OrderStatus.PAID
        order.paid_at = now
        ok, msg = True, "已标记付款，等待卖家交货"
    elif action == "done" and status in (OrderStatus.PAID, OrderStatus.PENDING):
        order.status = OrderStatus.DONE
        order.done_at = now
        order.save()
        item.status = ItemStatus.SOLD
        item.save(update_fields=["status", "updated_at"])
        ok, msg = True, "交易完成，商品已标记售出"
    elif action == "cancel" and status in (OrderStatus.PENDING, OrderStatus.PAID):
        order.status = OrderStatus.CANCELLED
        order.cancelled_at = now
        ok, msg = True, "订单已取消"
    else:
        messages.warning(request, "当前状态不允许该操作")
        return redirect(request.META.get("HTTP_REFERER") or "/me/?tab=orders")

    if ok:
        order.save()
        write_log(request, request.user, f"order_{action}", "order", order.id,
                  f"订单{action}：{item.title}")
        messages.success(request, msg)
    return redirect(request.META.get("HTTP_REFERER") or "/me/?tab=orders")


# ---------------------------------------------------------------------------
# 举报
# ---------------------------------------------------------------------------
@login_required
def report_create(request, item_id):
    item = get_object_or_404(Item, pk=item_id)
    reason = request.POST.get("reason", "").strip()
    detail = request.POST.get("detail", "").strip()
    if reason not in REPORT_REASONS:
        messages.error(request, "请选择举报原因")
        return redirect("item_detail", item_id=item_id)
    report = Report.objects.create(reporter=request.user, item=item,
                                   target_user=item.owner, reason=reason, detail=detail,
                                   status=ReportStatus.PENDING)
    write_log(request, request.user, "report", "report", report.id,
              f"举报物品：{item.title}（{reason}）")
    messages.success(request, "举报已提交，平台管理员将尽快审核处理")
    return redirect("item_detail", item_id=item_id)


# ---------------------------------------------------------------------------
# 个人中心
# ---------------------------------------------------------------------------
@login_required
def me(request):
    tab = request.GET.get("tab", "items")
    my_items = Item.objects.filter(owner=request.user).order_by("-created_at")
    my_claims = Claim.objects.filter(applicant=request.user).select_related(
        "item", "item__owner").order_by("-created_at")
    my_orders = Order.objects.filter(
        Q(buyer=request.user) | Q(seller=request.user)
    ).select_related("item", "buyer", "seller").order_by("-created_at")
    return render(request, "me.html", {
        "tab": tab, "my_items": my_items, "my_claims": my_claims, "my_orders": my_orders})


@login_required
def item_remove(request, item_id):
    item = get_object_or_404(Item, pk=item_id)
    if item.owner_id != request.user.id and not request.user.is_admin:
        messages.error(request, "无权下架该信息")
        return redirect("me")
    if item.status in (ItemStatus.REMOVED, ItemStatus.SOLD, ItemStatus.CLAIMED):
        messages.warning(request, "该信息已处于终态，无需下架")
        return redirect("/me/?tab=items")
    item.status = ItemStatus.REMOVED
    item.save(update_fields=["status", "updated_at"])
    write_log(request, request.user, "item_remove", "item", item.id, f"下架信息：{item.title}")
    messages.info(request, "信息已下架")
    return redirect(request.META.get("HTTP_REFERER") or "/me/?tab=items")
