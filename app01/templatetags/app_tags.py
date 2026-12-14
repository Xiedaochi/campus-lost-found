# -*- coding: utf-8 -*-
"""自定义模板标签/过滤器。"""
from django import template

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
