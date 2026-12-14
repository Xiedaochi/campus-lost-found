# -*- coding: utf-8 -*-
"""认证视图：注册 / 登录 / 退出。"""
from django.contrib import messages
from django.contrib.auth import authenticate, login as auth_login, logout as auth_logout
from django.shortcuts import redirect, render
from django.urls import reverse

from .models import User, UserStatus
from .utils import write_log


def register(request):
    if request.user.is_authenticated:
        return redirect("index")
    if request.method == "POST":
        username = request.POST.get("username", "").strip()
        nickname = request.POST.get("nickname", "").strip() or username
        password = request.POST.get("password", "")
        password2 = request.POST.get("password2", "")
        phone = request.POST.get("phone", "").strip()
        college = request.POST.get("college", "").strip()

        error = None
        if len(username) < 3:
            error = "用户名至少 3 个字符"
        elif len(password) < 6:
            error = "密码至少 6 位"
        elif password != password2:
            error = "两次输入的密码不一致"
        elif User.objects.filter(username=username).exists():
            error = "该用户名已被注册"

        if error:
            messages.error(request, error)
            return render(request, "register.html", {"form": request.POST})

        user = User(username=username, nickname=nickname, phone=phone,
                    college=college, role="user", status=UserStatus.ACTIVE)
        user.set_password(password)
        user.save()
        auth_login(request, user)
        write_log(request, user, "register", "user", user.id, f"新用户注册：{username}")
        messages.success(request, "注册成功，欢迎加入校园失物招领与二手交易平台")
        return redirect("index")

    return render(request, "register.html")


def login_view(request):
    if request.user.is_authenticated:
        return redirect("index")
    if request.method == "POST":
        username = request.POST.get("username", "").strip()
        password = request.POST.get("password", "")
        nxt = request.POST.get("next") or request.GET.get("next") or ""
        user = authenticate(request, username=username, password=password)
        if user is None:
            messages.error(request, "用户名或密码错误")
        elif user.status == UserStatus.BANNED:
            messages.error(request, "该账号已被封禁，请联系管理员")
        else:
            auth_login(request, user)
            write_log(request, user, "login", "user", user.id, "用户登录")
            messages.success(request, f"欢迎回来，{user.nickname}")
            if nxt.startswith("/"):
                return redirect(nxt)
            return redirect("index")
    return render(request, "login.html", {"next": request.GET.get("next", "")})


def logout_view(request):
    if request.user.is_authenticated:
        write_log(request, request.user, "logout", "user", request.user.id, "用户退出")
    auth_logout(request)
    messages.info(request, "已退出登录")
    return redirect("index")
