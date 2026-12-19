#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
长龙航空 · 畅飞助手 Webhook 多平台推送通知模块
支持平台：
1. 自动识别 (auto)：根据 URL 域名自动适配 企业微信 / 飞书 / 钉钉 / Bark / 通用 JSON
2. 企业微信群机器人 (wecom)：qyapi.weixin.qq.com
3. 飞书群机器人 (feishu)：open.feishu.cn / open.larksuite.com (支持可选加签密钥 Secret)
4. 钉钉群机器人 (dingtalk)：oapi.dingtalk.com (支持可选加签密钥 Secret)
5. Bark 苹果推送 (bark)：api.day.app 或自建 Bark 服务
6. 通用自定义 JSON Webhook (custom)：兼容 n8n / HomeAssistant / PushPlus / Server酱 / 自建接口
"""
from __future__ import annotations
import base64
import hashlib
import hmac
import time
import urllib.parse
from datetime import datetime
from typing import Any

import requests


def detect_webhook_platform(url: str, configured_type: str = "auto") -> str:
    """根据配置的平台类型或 URL 特征自动识别目标推送平台"""
    ctype = (configured_type or "auto").strip().lower()
    if ctype in ("wecom", "feishu", "dingtalk", "bark", "custom"):
        return ctype

    u_low = (url or "").strip().lower()
    if "qyapi.weixin.qq.com" in u_low:
        return "wecom"
    if "open.feishu.cn" in u_low or "open.larksuite.com" in u_low:
        return "feishu"
    if "oapi.dingtalk.com" in u_low or "api.dingtalk.com" in u_low:
        return "dingtalk"
    if "api.day.app" in u_low or "/bark/" in u_low:
        return "bark"
    return "custom"


def _build_dingtalk_signed_url(url: str, secret: str) -> str:
    if not secret:
        return url
    timestamp = str(round(time.time() * 1000))
    string_to_sign = f"{timestamp}\n{secret}"
    hmac_code = hmac.new(
        secret.encode("utf-8"),
        string_to_sign.encode("utf-8"),
        digestmod=hashlib.sha256,
    ).digest()
    sign = urllib.parse.quote_plus(base64.b64encode(hmac_code))
    sep = "&" if "?" in url else "?"
    return f"{url}{sep}timestamp={timestamp}&sign={sign}"


def _build_feishu_sign(secret: str) -> tuple[str, str]:
    timestamp = str(int(time.time()))
    string_to_sign = f"{timestamp}\n{secret}"
    hmac_code = hmac.new(
        string_to_sign.encode("utf-8"),
        b"",
        digestmod=hashlib.sha256,
    ).digest()
    sign = base64.b64encode(hmac_code).decode("utf-8")
    return timestamp, sign


def send_single_webhook(
    url: str,
    platform: str,
    title: str,
    lines: list[str],
    event: str = "order_locked",
    secret: str = "",
    extra_data: dict[str, Any] | None = None,
    timeout: int = 8,
) -> dict[str, Any]:
    """向单个 Webhook 地址发送推送并校验各平台返回码"""
    clean_url = (url or "").strip()
    if not clean_url.startswith(("http://", "https://")):
        return {"ok": False, "error": "Webhook URL 必须以 http:// 或 https:// 开头"}

    plat = detect_webhook_platform(clean_url, platform)
    now_str = datetime.now().strftime("%Y-%m-%d %H:%M:%S")
    plain_text = f"{title}\n" + "\n".join(lines)
    md_text = f"### {title}\n" + "\n".join(f"- {ln}" for ln in lines)

    target_url = clean_url
    headers = {"Content-Type": "application/json; charset=utf-8"}

    if plat == "wecom":
        payload: dict[str, Any] = {
            "msgtype": "markdown",
            "markdown": {"content": md_text},
        }
    elif plat == "feishu":
        header_color = "green" if event == "order_locked" else ("blue" if event == "test" else "orange")
        payload = {
            "msg_type": "interactive",
            "card": {
                "header": {
                    "title": {"tag": "plain_text", "content": title},
                    "template": header_color,
                },
                "elements": [
                    {
                        "tag": "div",
                        "text": {"tag": "lark_md", "content": "\n".join(lines)},
                    }
                ],
            },
        }
        if secret:
            ts, sign = _build_feishu_sign(secret)
            payload["timestamp"] = ts
            payload["sign"] = sign
    elif plat == "dingtalk":
        target_url = _build_dingtalk_signed_url(clean_url, secret)
        payload = {
            "msgtype": "markdown",
            "markdown": {
                "title": title,
                "text": md_text,
            },
        }
    elif plat == "bark":
        # 兼容 https://api.day.app/<key> 或 https://api.day.app/<key>/
        payload = {
            "title": title,
            "body": "\n".join(lines),
            "group": "长龙畅飞助手",
            "sound": "calypso",
        }
        if extra_data and extra_data.get("payUrl"):
            payload["url"] = extra_data["payUrl"]
    else:
        payload = {
            "event": event,
            "title": title,
            "message": plain_text,
            "markdown": md_text,
            "text": plain_text,
            "content": plain_text,
            "timestamp": now_str,
            "data": extra_data or {},
        }

    try:
        resp = requests.post(target_url, json=payload, headers=headers, timeout=timeout)
        status_code = resp.status_code
        resp_json: dict[str, Any] = {}
        try:
            resp_json = resp.json()
        except Exception:
            pass

        if status_code >= 400:
            return {
                "ok": False,
                "platform": plat,
                "error": f"HTTP {status_code}: {resp.text[:200]}",
            }

        # 校验企业微信 / 钉钉 / 飞书的业务返回码
        if plat in ("wecom", "dingtalk") and "errcode" in resp_json and int(resp_json["errcode"]) != 0:
            return {
                "ok": False,
                "platform": plat,
                "error": f"{plat} 返回错误 ({resp_json.get('errcode')}): {resp_json.get('errmsg')}",
            }
        if plat == "feishu":
            code_val = resp_json.get("code", resp_json.get("StatusCode", 0))
            if int(code_val) != 0:
                return {
                    "ok": False,
                    "platform": plat,
                    "error": f"飞书返回错误 ({code_val}): {resp_json.get('msg') or resp_json.get('StatusMessage')}",
                }

        return {
            "ok": True,
            "platform": plat,
            "statusCode": status_code,
            "response": resp_json or resp.text[:120],
        }
    except Exception as ex:
        return {"ok": False, "platform": plat, "error": f"Webhook 请求异常: {ex}"}


def dispatch_webhook(
    webhook_cfg: dict[str, Any],
    title: str,
    lines: list[str],
    event: str = "order_locked",
    extra_data: dict[str, Any] | None = None,
    force: bool = False,
) -> dict[str, Any]:
    """根据 Webhook 配置批量分发通知（支持换行或逗号分隔多个 Webhook URL）"""
    enabled = str(webhook_cfg.get("enabled", "0")) in ("1", "true", "True")
    if not force and not enabled:
        return {"ok": False, "skipped": True, "error": "Webhook 通知开关未开启"}

    raw_urls = str(webhook_cfg.get("url") or "").strip()
    if not raw_urls:
        return {"ok": False, "skipped": True, "error": "未配置 Webhook URL 地址"}

    urls = [
        u.strip()
        for chunk in raw_urls.replace("\r", "\n").split("\n")
        for u in chunk.split(",")
        if u.strip()
    ]
    if not urls:
        return {"ok": False, "skipped": True, "error": "Webhook URL 为空"}

    w_type = str(webhook_cfg.get("type") or "auto").strip()
    secret = str(webhook_cfg.get("secret") or "").strip()

    results = []
    any_ok = False
    errors = []
    for u in urls:
        r = send_single_webhook(
            url=u,
            platform=w_type,
            title=title,
            lines=lines,
            event=event,
            secret=secret,
            extra_data=extra_data,
        )
        results.append(r)
        if r.get("ok"):
            any_ok = True
        elif r.get("error"):
            errors.append(str(r["error"]))

    return {
        "ok": any_ok,
        "results": results,
        "error": "; ".join(errors) if not any_ok else "",
    }


def notify_seat_locked(order_data: dict[str, Any], webhook_cfg: dict[str, Any] | None = None) -> dict[str, Any]:
    """当监控核验并成功锁单占座后，发送结构化 Webhook 通知"""
    if webhook_cfg is None:
        import db
        webhook_cfg = db.get_webhook_config()

    frm = order_data.get("from_city") or order_data.get("fromCity") or ""
    to = order_data.get("to_city") or order_data.get("toCity") or ""
    f_date = order_data.get("flight_date") or order_data.get("flightDate") or ""
    f_num = order_data.get("flight_num") or order_data.get("flightNum") or ""
    dep_t = order_data.get("dep_time") or order_data.get("depTime") or ""
    arr_t = order_data.get("arr_time") or order_data.get("arrTime") or ""
    psg = order_data.get("passenger_name") or order_data.get("passengerName") or "会员本人"
    order_id = order_data.get("order_id") or order_data.get("orderId") or ""
    amount = order_data.get("amount") or order_data.get("totalAmount") or 50
    source_label = order_data.get("source") or "秒级监控自动占座"
    locked_at = order_data.get("locked_at") or datetime.now().strftime("%Y-%m-%d %H:%M:%S")
    h5_pay_url = f"https://weixin.loongair.cn/#/payorder?orderId={order_id}" if order_id else ""

    time_span = f" ({dep_t} ➔ {arr_t})" if (dep_t and arr_t) else (f" ({dep_t}起飞)" if dep_t else "")
    title = f"🎉 [长龙畅飞助手] 占座成功：{frm} ➔ {to} ({f_date} {f_num})"
    lines = [
        f"**触发来源**：{source_label}",
        f"**监控航线**：{frm} ➔ {to}",
        f"**出行日期**：{f_date}",
        f"**锁定航班**：{f_num}{time_span}",
        f"**乘机人员**：{psg}",
        f"**订单编号**：`{order_id}`",
        f"**待付税费**：¥{amount}",
        f"**锁单时间**：{locked_at}",
        "**支付提醒**：机位已锁定约 30 分钟，请立即打开「长龙航空小程序/App -> 待支付订单」或畅飞助手扫码完成支付！",
    ]
    if h5_pay_url:
        lines.append(f"**收银台链接**：{h5_pay_url}")

    extra = {
        "orderId": order_id,
        "fromCity": frm,
        "toCity": to,
        "flightDate": f_date,
        "flightNum": f_num,
        "depTime": dep_t,
        "arrTime": arr_t,
        "passengerName": psg,
        "amount": amount,
        "lockedAt": locked_at,
        "payUrl": h5_pay_url,
    }
    return dispatch_webhook(webhook_cfg, title=title, lines=lines, event="order_locked", extra_data=extra)


def notify_grab_warning(
    from_city: str,
    to_city: str,
    flight_date: str,
    flight_num: str,
    reason: str,
    webhook_cfg: dict[str, Any] | None = None,
    custom_title: str = "",
    reason_label: str = "受阻原因",
    suggestion: str = "",
    event_name: str = "grab_warning",
) -> dict[str, Any]:
    """发送监控异常告警（支持自定义标题与事件类型，区分余票占座受阻、登录过期熔断与查询限流冷却）"""
    if webhook_cfg is None:
        import db
        webhook_cfg = db.get_webhook_config()

    if str(webhook_cfg.get("notify_fail", "1")) not in ("1", "true", "True"):
        return {"ok": False, "skipped": True}

    now_str = datetime.now().strftime("%Y-%m-%d %H:%M:%S")
    title = custom_title or f"⚠️ [长龙畅飞助手] 核验到余票但占座受阻：{from_city} ➔ {to_city}"
    advice = suggestion or "请打开长龙航空小程序或畅飞助手处理未支付订单或检查登录状态！"
    lines = [
        f"**监控航线**：{from_city} ➔ {to_city}",
        f"**目标航班**：{flight_date} {flight_num}".strip(),
        f"**{reason_label}**：{reason}",
        f"**告警时间**：{now_str}",
        f"**处理建议**：{advice}",
    ]
    return dispatch_webhook(
        webhook_cfg,
        title=title,
        lines=lines,
        event=event_name,
        extra_data={
            "fromCity": from_city,
            "toCity": to_city,
            "flightDate": flight_date,
            "flightNum": flight_num,
            "reason": reason,
        },
    )
