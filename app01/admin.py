# -*- coding: utf-8 -*-
"""Django 自带 admin 后台注册（可选的原生管理入口，主后台在 /admin/ 自定义页面）。"""
from django.contrib import admin
from django.contrib.auth.admin import UserAdmin

from .models import (Claim, Item, OperationLog, Order, Report, User)


@admin.register(User)
class CustomUserAdmin(UserAdmin):
    list_display = ("username", "nickname", "college", "role", "status", "is_staff", "date_joined")
    list_filter = ("role", "status", "is_staff")
    search_fields = ("username", "nickname", "college", "phone")
    fieldsets = UserAdmin.fieldsets + (
        ("校园平台信息", {"fields": ("nickname", "phone", "college", "role", "status")}),
    )
    add_fieldsets = UserAdmin.add_fieldsets + (
        ("校园平台信息", {"fields": ("nickname", "phone", "college", "role", "status")}),
    )


@admin.register(Item)
class ItemAdmin(admin.ModelAdmin):
    list_display = ("id", "title", "type", "category", "owner", "price", "status", "view_count", "created_at")
    list_filter = ("type", "status", "category")
    search_fields = ("title", "description", "location")
    list_per_page = 20


@admin.register(Claim)
class ClaimAdmin(admin.ModelAdmin):
    list_display = ("id", "item", "applicant", "status", "reviewer", "created_at")
    list_filter = ("status",)
    search_fields = ("proof", "contact")


@admin.register(Order)
class OrderAdmin(admin.ModelAdmin):
    list_display = ("id", "item", "buyer", "seller", "price", "status", "created_at")
    list_filter = ("status",)


@admin.register(Report)
class ReportAdmin(admin.ModelAdmin):
    list_display = ("id", "reporter", "item", "reason", "status", "handler", "created_at")
    list_filter = ("status", "reason")


@admin.register(OperationLog)
class OperationLogAdmin(admin.ModelAdmin):
    list_display = ("id", "user", "action", "target_type", "target_id", "ip", "created_at")
    list_filter = ("action",)
    search_fields = ("detail",)
    readonly_fields = ("user", "action", "target_type", "target_id", "detail", "ip", "created_at")
