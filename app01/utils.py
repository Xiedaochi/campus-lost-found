# -*- coding: utf-8 -*-
"""通用工具：操作日志、权限装饰器、安全跳转、上传校验、列表分页。

对应《AI Agent 软件工程实战》六阶段要求：
- 阶段3 架构与工程设计：统一横切能力（日志/权限/安全/分页），避免散落在视图；
- 阶段6 测试与交付（安全专项）：开放重定向防护、上传校验、封禁会话失效。
"""
import os
import re
from functools import wraps

from django.core.exceptions import ValidationError
from django.core.paginator import Paginator
from django.shortcuts import redirect
from django.urls import reverse
from django.utils.http import url_has_allowed_host_and_scheme

from .models import OperationLog, UserStatus

# 允许上传的图片扩展名 / 单文件大小上限（与前端提示、settings 上传上限保持一致）
ALLOWED_IMAGE_EXT = {".jpg", ".jpeg", ".png", ".gif", ".webp"}
MAX_IMAGE_BYTES = 8 * 1024 * 1024  # 8MB

# 列表分页每页条数（集中管理，便于答辩说明与测试引用）
FRONT_PAGE_SIZE = 9    # 前台信息卡片网格（约 3 列 × 3 行）
ME_PAGE_SIZE = 10      # 个人中心各标签表格
ADMIN_PAGE_SIZE = 15   # 后台管理表格
LOG_PAGE_SIZE = 20     # 审计日志表格

# 用户名：3-20 位字母/数字/下划线/中文（中文按 1 个字符计）
USERNAME_RE = re.compile(r"^[\w\u4e00-\u9fa5]{3,20}$")
# 手机号（选填，填写时需为 11 位大陆手机号）
PHONE_RE = re.compile(r"^1[3-9]\d{9}$")


def write_log(request, user, action, target_type="", target_id=None, detail=""):
    """写一条操作日志（审计留痕）。日志失败不应阻断主业务。"""
    try:
        ip = request.META.get("REMOTE_ADDR", "")
        xff = request.META.get("HTTP_X_FORWARDED_FOR")
        if xff:
            # 只取第一个（最原始客户端），避免整串写入
            ip = xff.split(",")[0].strip()
        OperationLog.objects.create(
            user=user if getattr(user, "is_authenticated", False) else None,
            action=action, target_type=target_type, target_id=target_id,
            detail=str(detail)[:300], ip=ip or None,
        )
    except Exception:
        pass


def is_banned(user):
    """统一的封禁判断：自定义 status 或 Django 内置 is_active=False 任一成立即视为封禁。"""
    if not getattr(user, "is_authenticated", False):
        return False
    if getattr(user, "status", None) == UserStatus.BANNED:
        return True
    if getattr(user, "is_active", True) is False:
        return True
    return False


def login_required(view_func):
    """未登录跳登录页并携带 next；已封禁用户立即登出并回到登录页。"""
    @wraps(view_func)
    def wrapper(request, *args, **kwargs):
        if not request.user.is_authenticated:
            return redirect(f"{reverse('login')}?next={request.path}")
        if is_banned(request.user):
            from django.contrib.auth import logout
            logout(request)
            return redirect(reverse("login"))
        return view_func(request, *args, **kwargs)
    return wrapper


def admin_required(view_func):
    """仅管理员可访问；未登录跳登录页，非管理员回首页。"""
    @wraps(view_func)
    def wrapper(request, *args, **kwargs):
        if not request.user.is_authenticated:
            return redirect(f"{reverse('login')}?next={request.path}")
        if is_banned(request.user):
            from django.contrib.auth import logout
            logout(request)
            return redirect(reverse("login"))
        if not request.user.is_admin:
            from django.contrib import messages
            messages.error(request, "需要管理员权限")
            return redirect(reverse("index"))
        return view_func(request, *args, **kwargs)
    return wrapper


def safe_redirect(request, fallback):
    """安全跳转：只允许跳转到本站同源地址，防止开放重定向（如 //evil.com）。

    优先使用请求中的 next / HTTP_REFERER；若不可信则回退到 fallback（内部路径）。
    """
    candidate = request.POST.get("next") or request.GET.get("next") \
        or request.META.get("HTTP_REFERER") or ""
    if candidate:
        if url_has_allowed_host_and_scheme(
                url=candidate,
                allowed_hosts={request.get_host()},
                require_https=request.is_secure()):
            return redirect(candidate)
    return redirect(fallback)


def validate_image_upload(uploaded):
    """校验上传图片：扩展名白名单 + 大小 + 真实图片内容（Pillow 解码）。

    返回 (ok, error_message)。不合法时调用方应拒绝保存并提示。
    """
    if not uploaded:
        return True, ""
    ext = os.path.splitext(uploaded.name)[1].lower()
    if ext not in ALLOWED_IMAGE_EXT:
        return False, "仅支持 jpg / jpeg / png / gif / webp 格式的图片"
    if uploaded.size > MAX_IMAGE_BYTES:
        return False, "图片大小不能超过 8MB"
    try:
        from PIL import Image
        uploaded.seek(0)
        img = Image.open(uploaded)
        img.verify()  # 校验文件确实是可解码的图片
        uploaded.seek(0)  # verify 后指针位置变化，复位以便后续保存
    except Exception:
        return False, "图片文件已损坏或不是有效的图片，请重新选择"
    return True, ""


# ---------------------------------------------------------------------------
# 列表分页（附录 B-2）：统一入口，保留筛选参数，非法/越界页码自动兜底
# ---------------------------------------------------------------------------
def paginate_queryset(request, qs, per_page, page_param="page"):
    """对 QuerySet 分页，返回 Django Page 对象。

    使用 Paginator.get_page：页码非法（如 page=abc）回到第 1 页，
    越界（如 page=9999）回到最后一页，均不抛 404 / 异常，保证列表页稳健。
    """
    paginator = Paginator(qs, per_page)
    return paginator.get_page(request.GET.get(page_param, 1))


def _page_url(request, page_param, number):
    """生成保留其余查询参数、仅替换分页参数的链接（如 ?type=sale&page=2）。"""
    qd = request.GET.copy()
    qd[page_param] = number
    return "?" + qd.urlencode()


def pagination_context(request, page_obj, page_param="page", span=2):
    """构造分页导航上下文：页码窗口（首尾页 + 当前页前后 span 页，带省略号）。

    返回供 _tags/pagination.html 使用的 page_links / prev_url / next_url，
    所有链接均保留当前筛选 / 标签参数，翻页不丢条件。
    """
    total_pages = page_obj.paginator.num_pages
    current = page_obj.number

    candidates = {1, total_pages}
    for n in range(max(1, current - span), min(total_pages, current + span) + 1):
        candidates.add(n)
    nums = sorted(n for n in candidates if 1 <= n <= total_pages)

    links = []
    prev_num = 0
    for n in nums:
        if prev_num and n - prev_num > 1:
            links.append({"ellipsis": True})
        links.append({
            "num": n,
            "url": _page_url(request, page_param, n),
            "active": n == current,
        })
        prev_num = n

    return {
        "page_obj": page_obj,
        "page_links": links,
        "page_param": page_param,
        "prev_url": _page_url(request, page_param, current - 1) if page_obj.has_previous() else "",
        "next_url": _page_url(request, page_param, current + 1) if page_obj.has_next() else "",
    }
