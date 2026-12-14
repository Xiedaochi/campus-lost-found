# -*- coding: utf-8 -*-
"""通用工具：操作日志、权限装饰器、状态中文。"""
from functools import wraps

from django.shortcuts import redirect
from django.urls import reverse

from .models import OperationLog


def write_log(request, user, action, target_type="", target_id=None, detail=""):
    """写一条操作日志（审计留痕）。"""
    try:
        ip = request.META.get("REMOTE_ADDR", "")
        xff = request.META.get("HTTP_X_FORWARDED_FOR")
        if xff:
            ip = xff.split(",")[0].strip()
        OperationLog.objects.create(
            user=user if getattr(user, "is_authenticated", False) else None,
            action=action, target_type=target_type, target_id=target_id,
            detail=detail[:300], ip=ip,
        )
    except Exception:
        # 日志失败不应阻断主业务
        pass


def login_required(view_func):
    """未登录跳登录页并携带 next。"""
    @wraps(view_func)
    def wrapper(request, *args, **kwargs):
        if not request.user.is_authenticated:
            return redirect(f"{reverse('login')}?next={request.path}")
        if request.user.status == "banned":
            from django.contrib.auth import logout
            logout(request)
            return redirect(reverse("login"))
        return view_func(request, *args, **kwargs)
    return wrapper


def admin_required(view_func):
    """仅管理员可访问。"""
    @wraps(view_func)
    def wrapper(request, *args, **kwargs):
        if not request.user.is_authenticated:
            return redirect(f"{reverse('login')}?next={request.path}")
        if not request.user.is_admin:
            from django.contrib import messages
            messages.error(request, "需要管理员权限")
            return redirect(reverse("index"))
        return view_func(request, *args, **kwargs)
    return wrapper
