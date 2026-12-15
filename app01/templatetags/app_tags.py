# -*- coding: utf-8 -*-
"""自定义模板标签/过滤器。"""
from django import template

from ..utils import pagination_context

register = template.Library()


@register.filter
def get_item(mapping, key):
    """字典取值：{{ mydict|get_item:key }}，key 不存在返回空字符串。"""
    if mapping is None:
        return ""
    try:
        return mapping.get(key, "")
    except AttributeError:
        return ""


@register.inclusion_tag("_tags/item_card.html")
def item_card(item):
    return {"it": item}


@register.inclusion_tag("_tags/empty_state.html")
def empty_state(icon, text, btn_text="", btn_url=""):
    return {"icon": icon, "text": text, "btn_text": btn_text, "btn_url": btn_url}


@register.inclusion_tag("_tags/pagination.html", takes_context=True)
def pagination(context, page_obj, page_param="page"):
    """渲染通用分页导航：{% pagination page_obj "page" %}。

    page_obj 为 utils.paginate_queryset 返回的 Page；page_param 用于个人中心
    同一页面多个列表时区分各自的页码参数（page_items / page_claims ...）。
    """
    return pagination_context(context["request"], page_obj, page_param)
