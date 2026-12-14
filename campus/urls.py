# -*- coding: utf-8 -*-
"""项目根路由：前台 + 后台 + 媒体文件（开发环境）。"""
from django.conf import settings
from django.conf.urls.static import static
from django.contrib import admin
from django.urls import include, path

urlpatterns = [
    path("django-admin/", admin.site.urls),  # Django 自带后台（可选）
    path("", include("app01.urls")),
]

if settings.DEBUG:
    urlpatterns += static(settings.MEDIA_URL, document_root=settings.MEDIA_ROOT)
