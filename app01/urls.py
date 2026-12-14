# -*- coding: utf-8 -*-
"""app01 路由：前台 + 后台。"""
from django.shortcuts import redirect
from django.urls import path

from . import views_admin as va
from . import views_auth as auth_views
from . import views_main as vm


def _redirect_claims(request):
    return redirect("/me/?tab=claims")


def _redirect_orders(request):
    return redirect("/me/?tab=orders")

urlpatterns = [
    # ---------- 认证 ----------
    path("login/", auth_views.login_view, name="login"),
    path("register/", auth_views.register, name="register"),
    path("logout/", auth_views.logout_view, name="logout"),

    # ---------- 前台 ----------
    path("", vm.index, name="index"),
    path("items/", vm.item_list, name="item_list"),
    path("items/<int:item_id>/", vm.item_detail, name="item_detail"),
    path("publish/", vm.publish, name="publish"),

    # 认领
    path("items/<int:item_id>/claim/", vm.claim_apply, name="claim_apply"),
    path("claims/<int:claim_id>/review/", vm.claim_review, name="claim_review"),
    path("claims/<int:claim_id>/complete/", vm.claim_complete, name="claim_complete"),

    # 交易
    path("items/<int:item_id>/order/", vm.order_create, name="order_create"),
    path("orders/<int:order_id>/<str:action>/", vm.order_action, name="order_action"),

    # 举报 / 下架
    path("items/<int:item_id>/report/", vm.report_create, name="report_create"),
    path("items/<int:item_id>/remove/", vm.item_remove, name="item_remove"),

    # 个人中心
    path("me/", vm.me, name="me"),
    path("my/claims/", _redirect_claims, name="my_claims"),
    path("my/orders/", _redirect_orders, name="my_orders"),

    # ---------- 管理后台 ----------
    path("admin/", va.dashboard, name="admin_dashboard"),
    path("admin/items/", va.admin_items, name="admin_items"),
    path("admin/items/<int:item_id>/takedown/", va.takedown, name="admin_takedown"),
    path("admin/claims/", va.admin_claims, name="admin_claims"),
    path("admin/orders/", va.admin_orders, name="admin_orders"),
    path("admin/reports/", va.admin_reports, name="admin_reports"),
    path("admin/reports/<int:report_id>/handle/", va.report_handle, name="admin_report_handle"),
    path("admin/users/", va.admin_users, name="admin_users"),
    path("admin/users/<int:user_id>/ban/", va.user_ban, name="admin_user_ban"),
    path("admin/logs/", va.admin_logs, name="admin_logs"),
]
