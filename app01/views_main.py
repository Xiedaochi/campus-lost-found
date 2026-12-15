# -*- coding: utf-8 -*-
"""前台业务视图：首页 / 检索 / 发布 / 详情 / 认领 / 订单 / 举报 / 个人中心。

整改要点（对应 PDF 六阶段）：
- 阶段6 安全专项：写操作一律 @require_POST（防 GET 型 CSRF）、跳转同源校验、
  上传图片类型/大小/内容校验、下架物品对非相关人不可见；
- 阶段5 状态机一致性：认领通过时联动驳回同物品其他申请、完成时防重复闭环、
  订单“完成”仅允许在已进入履约(PAID)状态后操作；
- 附录B-2：列表与个人中心接入 Paginator 分页，翻页保留筛选参数；
- 阶段6 测试与验收：所有分支均可被 scripts/smoke.py 与 app01/tests.py 覆盖。
"""
from django.contrib import messages
from django.db.models import F, Q
from django.http import Http404
from django.shortcuts import get_object_or_404, redirect, render
from django.utils import timezone
from django.utils.dateparse import parse_date
from django.views.decorators.http import require_POST

from .models import (CATEGORIES, Claim, ClaimStatus, Item, ItemStatus,
                     ItemType, Order, OrderStatus, Report, ReportStatus,
                     REPORT_REASONS, User)
from .utils import (FRONT_PAGE_SIZE, ME_PAGE_SIZE, admin_required,
                   login_required, paginate_queryset, safe_redirect,
                   validate_image_upload, write_log)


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
    # 日期必须是合法 YYYY-MM-DD，非法值忽略，避免 ValidationError 导致 500
    d_from = parse_date(date_from) if date_from else None
    d_to = parse_date(date_to) if date_to else None
    if d_from:
        qs = qs.filter(created_at__date__gte=d_from)
    if d_to:
        qs = qs.filter(created_at__date__lte=d_to)

    sort = g.get("sort", "new")
    if sort == "price_asc":
        qs = qs.order_by("price", "-created_at")
    elif sort == "price_desc":
        qs = qs.order_by("-price", "-created_at")
    elif sort == "hot":
        qs = qs.order_by("-view_count", "-created_at")
    else:
        qs = qs.order_by("-created_at")

    # 分页：每页 FRONT_PAGE_SIZE 条，非法/越界页码由 get_page 自动兜底
    page_obj = paginate_queryset(request, qs, FRONT_PAGE_SIZE, "page")
    return render(request, "items.html", {"items": page_obj, "filters": g})


# ---------------------------------------------------------------------------
# 详情
# ---------------------------------------------------------------------------
def item_detail(request, item_id):
    item = get_object_or_404(Item.objects.select_related("owner"), pk=item_id)

    # 已下架物品仅发布者本人 / 管理员可查看，避免下架信息仍被公开访问
    if item.status == ItemStatus.REMOVED:
        is_owner_or_admin = request.user.is_authenticated and (
            item.owner_id == request.user.id or request.user.is_admin)
        if not is_owner_or_admin:
            raise Http404("该信息已下架")

    # 浏览量用 F 表达式在数据库端自增，避免并发下丢失更新
    Item.objects.filter(pk=item.pk).update(view_count=F("view_count") + 1)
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

        # 图片安全校验：扩展名白名单 + 大小 + 真实图片内容
        if not error and image:
            ok, img_error = validate_image_upload(image)
            if not ok:
                error = img_error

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
@require_POST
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
@require_POST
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
        # 同一物品最多一个申请进入“已通过”：其余待审核申请自动驳回，保证状态一致
        Claim.objects.filter(item=item, status=ClaimStatus.PENDING) \
            .exclude(pk=claim.pk).update(
                status=ClaimStatus.REJECTED, reviewer=request.user, reviewed_at=now,
                review_note="该物品已有通过的认领申请，系统自动驳回")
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
    return safe_redirect(request, "/me/?tab=received")


@login_required
@require_POST
def claim_complete(request, claim_id):
    claim = get_object_or_404(Claim, pk=claim_id)
    item = claim.item
    if item.owner_id != request.user.id and not request.user.is_admin:
        messages.error(request, "只有发布者或管理员可以确认完成")
        return redirect("my_claims")
    if claim.status != ClaimStatus.APPROVED:
        messages.warning(request, "仅“已通过·待交接”的申请可以确认完成")
        return redirect("my_claims")
    if item.status == ItemStatus.CLAIMED:
        messages.warning(request, "该物品已完成认领，无需重复操作")
        return safe_redirect(request, "/me/?tab=received")

    claim.status = ClaimStatus.COMPLETED
    claim.completed_at = timezone.now()
    claim.save()
    item.status = ItemStatus.CLAIMED
    item.save(update_fields=["status", "updated_at"])
    write_log(request, request.user, "claim_complete", "claim", claim.id,
              f"认领完成，物品闭环：{item.title}")
    messages.success(request, "已确认交接完成，物品状态更新为“已认领/已找回”")
    return safe_redirect(request, "/me/?tab=received")


# ---------------------------------------------------------------------------
# 二手交易
# ---------------------------------------------------------------------------
@login_required
@require_POST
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
@require_POST
def order_action(request, order_id, action):
    order = get_object_or_404(Order, pk=order_id)
    if request.user.id not in (order.buyer_id, order.seller_id) and not request.user.is_admin:
        messages.error(request, "无权操作该订单")
        return redirect("my_orders")

    item = order.item
    now = timezone.now()
    status = order.status
    ok = False

    # 状态机：PENDING 下卖家 confirm 或买家 pay 都可推进到 PAID（进入履约/待交货）；
    # 仅 PAID 可 done；PENDING/PAID 可 cancel。先到先得，重复推进由状态判断拦截。
    if action == "confirm" and order.seller_id == request.user.id and status == OrderStatus.PENDING:
        order.status = OrderStatus.PAID
        order.paid_at = now
        ok, msg = True, "卖家已确认，请线下完成交货与付款"
    elif action == "pay" and order.buyer_id == request.user.id and status == OrderStatus.PENDING:
        order.status = OrderStatus.PAID
        order.paid_at = now
        ok, msg = True, "已标记付款，等待卖家交货"
    elif action == "done" and status == OrderStatus.PAID:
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
        return safe_redirect(request, "/me/?tab=orders")

    if ok:
        order.save()
        write_log(request, request.user, f"order_{action}", "order", order.id,
                  f"订单{action}：{item.title}")
        messages.success(request, msg)
    return safe_redirect(request, "/me/?tab=orders")


# ---------------------------------------------------------------------------
# 举报
# ---------------------------------------------------------------------------
@login_required
@require_POST
def report_create(request, item_id):
    item = get_object_or_404(Item, pk=item_id)
    reason = request.POST.get("reason", "").strip()
    detail = request.POST.get("detail", "").strip()
    if reason not in REPORT_REASONS:
        messages.error(request, "请选择举报原因")
        return redirect("item_detail", item_id=item_id)

    # 同一用户对同一物品存在待处理举报时不重复建单
    dup = Report.objects.filter(reporter=request.user, item=item,
                                status=ReportStatus.PENDING).exists()
    if dup:
        messages.warning(request, "你已举报过该信息，平台正在处理，请勿重复提交")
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
    if tab not in ("items", "claims", "received", "orders"):
        tab = "items"

    # 四个标签各自使用独立分页参数（page_items / page_claims / ...），
    # 避免同一页面多个列表共用 page 时互相干扰；翻页链接保留 tab 等其余参数。
    my_items = paginate_queryset(
        request, Item.objects.filter(owner=request.user).order_by("-created_at"),
        ME_PAGE_SIZE, "page_items")
    my_claims = paginate_queryset(
        request, Claim.objects.filter(applicant=request.user).select_related(
            "item", "item__owner").order_by("-created_at"),
        ME_PAGE_SIZE, "page_claims")
    # 我发布的物品收到的认领申请（发布者审核入口）
    received_claims = paginate_queryset(
        request, Claim.objects.filter(item__owner=request.user).select_related(
            "item", "applicant").order_by("-created_at"),
        ME_PAGE_SIZE, "page_received")
    my_orders = paginate_queryset(
        request, Order.objects.filter(
            Q(buyer=request.user) | Q(seller=request.user)
        ).select_related("item", "buyer", "seller").order_by("-created_at"),
        ME_PAGE_SIZE, "page_orders")

    return render(request, "me.html", {
        "tab": tab, "my_items": my_items, "my_claims": my_claims,
        "received_claims": received_claims, "my_orders": my_orders})


@login_required
@require_POST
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
    return safe_redirect(request, "/me/?tab=items")
