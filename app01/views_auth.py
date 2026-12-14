# -*- coding: utf-8 -*-
"""认证视图：注册 / 登录 / 退出。

安全要点（对应 PDF 阶段6 安全专项）：
- 密码一律 set_password 哈希存储，登录走 authenticate（PBKDF2）；
- 登录 next 仅允许本站同源地址，防开放重定向；
- 封禁账号（自定义 status 或 is_active=False）给出明确提示；
- 退出为 POST + CSRF，避免被 <img> 等方式诱导触发。
"""
from django.contrib import messages
from django.contrib.auth import authenticate, login as auth_login, logout as auth_logout
from django.shortcuts import redirect, render
from django.views.decorators.http import require_POST

from .models import User, UserStatus
from .utils import PHONE_RE, USERNAME_RE, safe_redirect, write_log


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
        if not USERNAME_RE.match(username):
            error = "用户名需为 3-20 位字母、数字、下划线或中文"
        elif len(password) < 6:
            error = "密码至少 6 位"
        elif password != password2:
            error = "两次输入的密码不一致"
        elif phone and not PHONE_RE.match(phone):
            error = "手机号格式不正确（选填，留空即可）"
        elif User.objects.filter(username=username).exists():
            error = "该用户名已被注册"

        if error:
            messages.error(request, error)
            return render(request, "register.html", {"form": request.POST})

        user = User(username=username, nickname=nickname, phone=phone,
                    college=college, role="user", status=UserStatus.ACTIVE,
                    is_active=True)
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
            # Django 对 is_active=False 的用户会返回 None；这里额外区分“被封禁”，
            # 以便给出明确提示（同时兼容自定义 status 封禁）。
            candidate = User.objects.filter(username=username).first()
            if candidate is not None and candidate.check_password(password) \
                    and candidate.status == UserStatus.BANNED:
                messages.error(request, "该账号已被封禁，请联系管理员")
            else:
                messages.error(request, "用户名或密码错误")
        elif user.status == UserStatus.BANNED or not user.is_active:
            messages.error(request, "该账号已被封禁，请联系管理员")
        else:
            auth_login(request, user)
            write_log(request, user, "login", "user", user.id, "用户登录")
            messages.success(request, f"欢迎回来，{user.nickname}")
            # 仅允许站内跳转，防止开放重定向
            return safe_redirect(request, "index")
    return render(request, "login.html", {"next": request.GET.get("next", "")})


@require_POST
def logout_view(request):
    if request.user.is_authenticated:
        write_log(request, request.user, "logout", "user", request.user.id, "用户退出")
    auth_logout(request)
    messages.info(request, "已退出登录")
    return redirect("index")
