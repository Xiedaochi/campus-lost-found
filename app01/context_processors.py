# -*- coding: utf-8 -*-
"""全局模板上下文：把状态字典、常量注入所有模板。"""
from .models import (CATEGORIES, ClaimStatus, ItemStatus, ItemType,
                     OrderStatus, REPORT_REASONS, ReportStatus)


def site_globals(request):
    return {
        "APP_NAME": "校园失物招领与二手交易平台",
        "item_types": ItemType.choices and dict(ItemType.choices),
        "item_status_map": dict(ItemStatus.choices),
        "claim_status_map": dict(ClaimStatus.choices),
        "order_status_map": dict(OrderStatus.choices),
        "report_status_map": dict(ReportStatus.choices),
        "categories": CATEGORIES,
        "report_reasons": REPORT_REASONS,
    }
