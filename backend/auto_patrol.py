#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
长龙航空 · 畅飞卡 7x24h 自动化分级巡检与防风控机器人 (SQLite 本地数据库直通驱动)
======================================================
策略架构：
1. 🌙 夜间静默避让 (默认 00:00 ~ 07:00，读取数据库配置)：全线休眠，避开长龙易盾 WAF 夜间反爬捕获；
2. ⚡ 日间热门高频巡检 (默认每 25 分钟，单条约 4.5 秒拟人间隔)：从数据库动态读取 30 条核心航线；
3. 🎯 黄金放票节点全网普查 (早 09:00 与 晚 20:00)：受控双并发遍历全量直飞拓扑；
4. 💾 实时覆盖落库：每次巡检拉取到最新放票日历，立即实时覆写入 SQLite 数据库并记录监控流水！

CLI 参数支持：
- python backend/auto_patrol.py              # 启动 7x24h 守护进程（根据数据库规则自动分级）
- python backend/auto_patrol.py --once-hot   # 立即执行一次 Top 30 热门巡检 (测试落库)
- python backend/auto_patrol.py --once-all   # 立即执行一次全网航线全量普查
"""
from __future__ import annotations
import argparse, json, queue, random, sys, threading, time
from datetime import datetime, timedelta, timezone
from pathlib import Path

# 强制统一使用北京时间 (UTC+8)，彻底免疫用户电脑处于 UTC+9 / 海外时区导致的跨天与10点放票偏差
BJT = timezone(timedelta(hours=8))

def now_bjt() -> datetime:
    """获取当前精确北京时间 (无时区修饰 datetime，便于统一比较与格式化)"""
    return datetime.now(BJT).replace(tzinfo=None)

if hasattr(sys.stdout, "reconfigure"):
    try:
        sys.stdout.reconfigure(encoding="utf-8")
        sys.stderr.reconfigure(encoding="utf-8")
    except Exception: pass

import db

BACKEND_DIR = Path(__file__).resolve().parent
PROJECT_DIR = BACKEND_DIR.parent
DATA_DIR = db.DATA_DIR
import webhook_notifier
from seccard_client import SecCardClient, CITY_IATA, WafRateLimitError, create_user_client
# 默认 Top 30 核心热门抢兑航线 (机位流动最快，优先巡检)
DEFAULT_TOP_30_HOT_ROUTES: list[tuple[str, str]] = [
    ("杭州", "阿勒泰"), ("杭州", "喀什"), ("杭州", "克拉玛依"), ("杭州", "西双版纳"),
    ("杭州", "丽江"), ("杭州", "三亚"), ("杭州", "海口"), ("杭州", "哈尔滨"),
    ("杭州", "长春"), ("杭州", "成都天府"), ("杭州", "成都双流"), ("杭州", "重庆"), ("杭州", "广州"),
    ("杭州", "深圳"), ("杭州", "珠海"), ("杭州", "贵阳"), ("杭州", "昆明"),
    ("杭州", "乌鲁木齐"), ("杭州", "西宁"), ("杭州", "银川"), ("杭州", "大连"),
    ("杭州", "沈阳"), ("杭州", "海拉尔"),
    ("银川", "杭州"), ("银川", "乌鲁木齐"), ("银川", "喀什"), ("银川", "三亚"), ("银川", "广州"),
    ("长春", "杭州"), ("长春", "三亚"), ("长春", "成都天府")
]

def load_hot_routes() -> list[tuple[str, str]]:
    """从 SQLite 数据库聚合所有用户配置的重点巡检航线 (全员去重，统一巡检并入公共库)"""
    try:
        routes = db.get_all_unique_patrol_routes()
        return routes or []
    except Exception:
        return []

class RateLimiter:
    """发包间隔控制器：确保两请求间严格遵守最小间隔并增加微抖动，模拟真人访问"""
    def __init__(self, min_interval: float = 4.2):
        self.min_interval = min_interval
        self.lock = threading.Lock()
        self.last_call = 0.0

    def wait(self):
        with self.lock:
            now = time.time()
            elapsed = now - self.last_call
            delay = self.min_interval + random.uniform(0.1, 0.4)
            if elapsed < delay:
                time.sleep(delay - elapsed)
            self.last_call = time.time()

def load_all_routes() -> list[tuple[str, str]]:
    """从本地 SQLite/MySQL 数据库 flight_routes 表加载全国直飞航线 (若空则自动补种 397 条)"""
    try:
        routes = db.get_all_flight_routes()
        if not routes:
            db.seed_flight_routes_if_empty()
            routes = db.get_all_flight_routes()
        return routes
    except Exception:
        return []

# 全局巡检实时状态与进度记录
PATROL_STATE = {
    "running": False,
    "mode": "idle",
    "total": 0,
    "completed": 0,
    "percent": 0,
    "success": 0,
    "failed": 0,
    "current_route": "",
    "started_at": "",
    "finished_at": "",
    "status_text": "待命状态 (无正在运行的巡检任务)"
}

# 特定航线秒级高频监控与核验占座实时状态
SNIPER_STATE = {
    "running": False,
    "enabled": False,
    "interval_seconds": 30.0,
    "release_time": "10:00",
    "night_pause": True,
    "bjt_time": "",
    "active_count": 0,
    "total_checks": 0,
    "last_check_at": "",
    "current_target": "",
    "last_summary": "秒级监控待命中",
    "last_locked_order": None,
}

_LAST_WARN_TS: dict[str, float] = {}
_LAST_WAIT_DB_WRITE_TS: dict[int | str, float] = {}
_PREWARMED_GATE_KEYS: set[str] = set()
_MELTDOWN_TOKENS: set[str] = set()
_DAEMONS_LOCK = threading.Lock()
_DAEMONS_STARTED = False


def _parse_release_hm(release_hm: str | None) -> tuple[int, int]:
    raw = str(release_hm or "10:00").strip()
    try:
        parts = raw.split(":")
        hh, mm = int(parts[0]), int(parts[1])
        if 0 <= hh <= 23 and 0 <= mm <= 59:
            return hh, mm
    except Exception:
        pass
    return 10, 0


def evaluate_booking_window(
    target_date_str: str,
    now_dt: datetime | None = None,
    release_hm: str = "10:00",
) -> dict:
    """
    本地前置计算长龙畅飞卡【北京时间 每天 10:00 提前 30 天滚动放票】窗口：
    - 核心规则：航班起飞前 30 天的上午 10:00 (北京时间，支持配置微调) 滚动开放兑换，起飞前 3 天截止。
    - 彻底杜绝两类致命风控：
      1) 在第 31 天或第 30 天 10:00 之前提前高频发包，撞“仅能预约提前3到30天的航班”或凌晨空刷被踢；
      2) 用户电脑时区非 UTC+8 (如 UTC+9) 导致早 1 小时误判开闸。
    - 返回 status:
      - 'open': 已到达或超过 (target_date - 30天) 10:00 北京时间，且未满提前3天截止期
      - 'expired': 早于北京时间今天+3天，已截止预约
      - 'waiting_gate': 尚未到达该日期的滚动放票时刻 open_dt，返回精确剩余秒数 wait_seconds
    """
    now = now_dt if now_dt is not None else now_bjt()
    rel_h, rel_m = _parse_release_hm(release_hm)
    rel_label = f"{rel_h:02d}:{rel_m:02d}"

    if not target_date_str:
        return {"status": "open", "wait_seconds": 0.0, "since_open_seconds": 999999.0, "release_hm": rel_label}
    try:
        t_date = datetime.strptime(target_date_str.strip(), "%Y-%m-%d").date()
    except Exception:
        return {"status": "open", "wait_seconds": 0.0, "since_open_seconds": 999999.0, "release_hm": rel_label}

    today = now.date()
    min_book_date = today + timedelta(days=3)
    if t_date < min_book_date:
        return {"status": "expired", "wait_seconds": 0.0, "release_hm": rel_label}

    open_date = t_date - timedelta(days=30)
    open_dt = datetime(open_date.year, open_date.month, open_date.day, rel_h, rel_m, 0)

    if now < open_dt:
        wait_sec = max(0.0, (open_dt - now).total_seconds())
        return {
            "status": "waiting_gate",
            "open_dt": open_dt,
            "wait_seconds": wait_sec,
            "release_hm": rel_label,
        }

    since_open_sec = (now - open_dt).total_seconds()
    return {
        "status": "open",
        "open_dt": open_dt,
        "wait_seconds": 0.0,
        "since_open_seconds": since_open_sec,
        "release_hm": rel_label,
    }


def _format_countdown(seconds: float) -> str:
    sec = max(0, int(seconds))
    days, rem = divmod(sec, 86400)
    hrs, rem = divmod(rem, 3600)
    mins, s = divmod(rem, 60)
    if days > 0:
        return f"{days}天 {hrs:02d}:{mins:02d}:{s:02d}"
    return f"{hrs:02d}:{mins:02d}:{s:02d}"


def verify_and_lock_target_route(
    user_client: SecCardClient,
    gr: dict,
    source_label: str = "秒级监控自动占座",
    release_hm: str = "10:00",
) -> dict:
    """
    针对单条目标监控航线执行：
    0. 本地前置校验【北京时间 10:00 提前30天滚动放票】窗口：
       未到放票时刻保持 100% 零发包防风控倒计时蹲守；放票前 3 分钟预热保活与乘机人缓存；10:00:00.05 精准卡点首枪查询！
    1. 秒级实时余票请求与真实航班号核验 (secCardSearchFlights / get_calendar)
    2. 核验发现可用畅飞卡机位 (secCardLeft > 0) 后，启用 fast_lock=True 极速单次请求直锁 (~0.2s)
    3. 占座成功后持久化订单、更新航线状态并立即发送 Webhook 通知
    """
    frm = gr["from"]
    to = gr["to"]
    route_id = gr.get("id")
    target_date = (gr.get("target_date") or "").strip()
    target_fnum = (gr.get("flight_num") or "").strip().upper()
    user_id = gr.get("user_id") or "default"
    cur_bjt = now_bjt()
    hm_now = cur_bjt.strftime("%H:%M:%S")
    just_opened_sprint = False
    since_open_sec = 999999.0

    # 0. 本地滚动放票窗口防风控拦截与北京时间 10:00:00 精准卡点开抢
    if target_date:
        win = evaluate_booking_window(target_date, now_dt=cur_bjt, release_hm=release_hm)
        rel_label = win.get("release_hm", "10:00")

        if win["status"] == "expired":
            exp_msg = f"⛔ {target_date} 已不足提前3天预约期，自动跳过请求"
            if route_id is not None and (time.time() - _LAST_WAIT_DB_WRITE_TS.get(route_id, 0) > 15):
                _LAST_WAIT_DB_WRITE_TS[route_id] = time.time()
                db.update_patrol_route_check_info(route_id, exp_msg)
            return {"locked": False, "waiting": True, "wait_seconds": 30.0, "summary": exp_msg}

        if win["status"] == "waiting_gate":
            wait_sec = float(win["wait_seconds"])
            open_dt: datetime = win["open_dt"]

            # 距离放票开抢前 3 分钟 (如 09:57:00) 自动预热一次 Session 保活与乘机人档案，确保 10:00:00 一枪直锁！
            warm_key = f"{user_id}:{target_date}:{rel_label}"
            if wait_sec <= 180.0 and warm_key not in _PREWARMED_GATE_KEYS:
                _PREWARMED_GATE_KEYS.add(warm_key)
                try:
                    from loongair_client import keepalive_session
                    keepalive_session(user_id=user_id)
                    user_client.check_and_reload(force=True)
                    if hasattr(user_client, "preload_card_and_passenger"):
                        user_client.preload_card_and_passenger(force=True)
                    print(f"🔥 [放票前预热] 已提前保活 Session 并缓存【{frm}➔{to} {target_date}】乘机人档案，静待北京时间 {open_dt.strftime('%H:%M:%S')} 滚动放票秒锁！")
                except Exception as warm_err:
                    print(f"[!] 放票前预热提示: {warm_err}")

            # 距离放票时刻 > 2 秒：完全零发包静默倒计时，绝不在凌晨或未开闸前白刷风控！
            if wait_sec > 2.0:
                cd_str = _format_countdown(wait_sec)
                wait_msg = f"⏳ 待放票 (北京时间 {open_dt.strftime('%m-%d %H:%M')} 滚动放票 · 倒计时 {cd_str} · 零发包蹲守)"
                write_gap = 1.0 if wait_sec <= 90 else 5.0
                if route_id is not None and (time.time() - _LAST_WAIT_DB_WRITE_TS.get(route_id, 0) >= write_gap):
                    _LAST_WAIT_DB_WRITE_TS[route_id] = time.time()
                    db.update_patrol_route_check_info(route_id, wait_msg)
                return {"locked": False, "waiting": True, "wait_seconds": wait_sec, "summary": wait_msg}

            # 距离放票时刻 <= 2 秒：毫秒级卡点等待至 10:00:00.05 准时发出第一枪！
            if wait_sec > 0:
                print(f"⏱️ [10点精准卡点] 距离 {target_date} 滚动放票仅剩 {wait_sec:.2f}s，精准卡点开抢...")
                time.sleep(wait_sec + 0.05)
                cur_bjt = now_bjt()
                hm_now = cur_bjt.strftime("%H:%M:%S")
            just_opened_sprint = True
            since_open_sec = 0.0
        else:
            since_open_sec = float(win.get("since_open_seconds") or 999999.0)
            if 0.0 <= since_open_sec <= 180.0:
                just_opened_sprint = True

    # 预加载乘机人缓存 (30分钟内存命中，0额外网络开销，保证命中余票瞬间 ~0.2s 单次请求直锁)
    if hasattr(user_client, "preload_card_and_passenger"):
        user_client.preload_card_and_passenger(force=False)

    candidates: list[tuple[str, dict]] = []
    stock_summary = ""

    if target_date:
        try:
            day_flights = user_client.search_flights(frm, to, target_date)
        except Exception as search_ex:
            s_err = str(search_ex)
            # 若 10:00:00 刚到但官方滚动批次脚本慢几秒仍返回“3到30天”：前65秒内每1.2s快探，超过65秒自动降为25s慢探防踢号！
            if "3到30天" in s_err or "提前3" in s_err:
                retry_wait = 1.2 if since_open_sec <= 65.0 else 25.0
                wait_tip = (
                    f"⏳ {hm_now} 官方放票批次同步中，{retry_wait:.1f}s 后重探..."
                    if retry_wait < 5.0
                    else f"⏳ {hm_now} 官方暂未解锁该日预约，已切入 {int(retry_wait)}s 慢速安全探测防踢"
                )
                if route_id is not None:
                    db.update_patrol_route_check_info(route_id, wait_tip)
                return {"locked": False, "waiting": True, "wait_seconds": retry_wait, "sprint": retry_wait < 5.0, "summary": wait_tip}
            raise

        db.save_seat_query_result(frm, to, target_date, day_flights)
        has_any_avail = any(int(fl.get("secCardLeft") or 0) > 0 for fl in (day_flights or []))
        db.save_route_calendar(frm, to, {target_date: 1 if has_any_avail else 0})

        stock_summary = " / ".join(
            f"{fl.get('flightNo')}余{fl.get('secCardLeft', 0)}" for fl in (day_flights or [])
        ) or "当日无航班"

        for fl in (day_flights or []):
            if int(fl.get("secCardLeft") or 0) > 0:
                if not target_fnum or target_fnum in str(fl.get("flightNo", "")).upper():
                    candidates.append((target_date, fl))
    else:
        cal_map = user_client.get_calendar(frm, to)
        db.save_route_calendar(frm, to, cal_map)
        min_bookable = db.get_min_bookable_date()
        avail_dates = sorted(
            d for d, s in (cal_map or {}).items()
            if (s == 1 or s is True) and d >= min_bookable
        )
        stock_summary = f"可兑{len(avail_dates)}天" if avail_dates else "暂无可兑日"
        for d in avail_dates:
            day_flights = user_client.search_flights(frm, to, d)
            db.save_seat_query_result(frm, to, d, day_flights)
            for fl in (day_flights or []):
                if int(fl.get("secCardLeft") or 0) > 0:
                    if not target_fnum or target_fnum in str(fl.get("flightNo", "")).upper():
                        candidates.append((d, fl))

    if not candidates:
        prefix = "🔥 放票冲刺核验" if just_opened_sprint else "核验"
        check_msg = f"{hm_now} {prefix}: {stock_summary}"
        if route_id is not None:
            db.update_patrol_route_check_info(route_id, check_msg)
        return {"locked": False, "waiting": False, "sprint": just_opened_sprint, "summary": check_msg}

    last_fail_msg = ""
    for grab_date, target_flight in candidates:
        f_no_hint = target_flight.get("flightNo", "")
        print(
            f"🎯 [{source_label}] 核验命中余位！【{frm} ➔ {to}】{grab_date} {f_no_hint} "
            f"(余{target_flight.get('secCardLeft')}张)，0.2s 极速直锁占座中..."
        )
        order_flight = dict(target_flight)
        order_flight["from_city"] = frm
        order_flight["to_city"] = to
        order_flight["flightDate"] = grab_date
        order_flight["departureTime"] = f"{grab_date} {target_flight.get('depTime')}:00"
        order_flight["ticketPrice"] = target_flight.get("redeemPrice") or 266.0

        order_res = user_client.create_sec_card_order(order_flight, fast_lock=True)
        if order_res.get("ok"):
            order_id = order_res["orderId"]
            real_fnum = order_res.get("flightNum") or f_no_hint
            pay_info = user_client.get_order_pay_info(order_id)
            real_amt = order_res.get("totalAmount") or pay_info.get("totalAmount") or 50.0
            now_str = now_bjt().strftime("%Y-%m-%d %H:%M:%S")
            pay_url = pay_info.get("wechat_url") or pay_info.get("alipay_url") or ""
            psg_name = order_res.get("passengerName", "")
            dep_t = target_flight.get("depTime", "")
            arr_t = target_flight.get("arrTime", "")

            order_record = {
                "order_id": order_id,
                "user_id": user_id,
                "from_city": frm,
                "to_city": to,
                "flight_date": grab_date,
                "flight_num": real_fnum,
                "dep_time": dep_t,
                "arr_time": arr_t,
                "passenger_name": psg_name,
                "amount": real_amt,
                "status": "LOCKED_WAIT_PAY",
                "pay_url": pay_url,
                "wechat_url": pay_info.get("wechat_url", ""),
                "locked_at": now_str,
                "source": source_label,
            }
            db.save_order_record(order_record)

            lock_summary = f"🎉 {hm_now} 已占座 {real_fnum} (订单 {order_id})"
            db.update_patrol_route_grab_status(
                from_city=frm,
                to_city=to,
                grab_status="locked",
                order_id=order_id,
                pay_url=pay_url,
                locked_at=now_str,
                user_id=user_id,
                route_id=route_id,
                target_date=target_date,
                last_check_info=lock_summary,
            )
            try:
                db.add_monitor_history(
                    now_str,
                    "占座成功",
                    f"[{frm}➔{to} {grab_date} {real_fnum}] 订单号:{order_id} 待付:¥{real_amt}",
                )
            except Exception:
                pass

            # 占座成功后立即发送 Webhook 推送通知
            wh_res = webhook_notifier.notify_seat_locked(order_record)
            if wh_res.get("ok"):
                print(f"📨 [Webhook] 占座成功通知已推送送达！(订单: {order_id})")
            elif not wh_res.get("skipped"):
                print(f"⚠️ [Webhook] 推送返回提示: {wh_res.get('error')}")

            return {
                "locked": True,
                "order": {
                    "orderId": order_id,
                    "fromCity": frm,
                    "toCity": to,
                    "flightDate": grab_date,
                    "flightNum": real_fnum,
                    "depTime": dep_t,
                    "arrTime": arr_t,
                    "passengerName": psg_name,
                    "totalAmount": real_amt,
                    "lockedAt": now_str,
                },
                "webhook": wh_res,
                "summary": lock_summary,
            }
        else:
            err_msg = order_res.get("errorMsg") or "锁单未成功"
            err_code = order_res.get("code")
            last_fail_msg = f"⚠️ {hm_now} 核验有余票但占座受阻: {err_msg}"
            print(f"⚠️ [{source_label}] {frm}➔{to} {grab_date} {f_no_hint} 提单未锁定: {err_msg}")
            if route_id is not None:
                db.update_patrol_route_check_info(route_id, last_fail_msg)

            warn_key = f"{frm}-{to}-{grab_date}-{err_code}"
            if time.time() - _LAST_WARN_TS.get(warn_key, 0.0) >= 600:
                _LAST_WARN_TS[warn_key] = time.time()
                try:
                    webhook_notifier.notify_grab_warning(frm, to, grab_date, f_no_hint, err_msg)
                except Exception:
                    pass

            # 若账号已存在未支付订单 (100048)，同账号其他航班也会受阻，跳出本轮候选尝试
            if err_code == 100048:
                break

    return {"locked": False, "summary": last_fail_msg or f"{hm_now} 核验完成"}

def scan_routes_pool(client: SecCardClient, route_list: list[tuple[str, str]], pool_name: str, batch_id: str, prune_missing: bool | None = None) -> dict:
    """受控扫描航线池，拉取放票日历并实时覆盖写入本地 SQLite 数据库"""
    total = len(route_list)
    # 动态从数据库读取巡检拟人延迟规则
    cfg = db.get_patrol_config()
    default_delay = float(cfg.get("hot_min_delay_seconds", "4.2"))
    is_hot_pool = total <= 35
    should_prune = (not is_hot_pool) if prune_missing is None else bool(prune_missing)
    min_interval = default_delay if is_hot_pool else 1.1

    rate_limiter = RateLimiter(min_interval=min_interval) if is_hot_pool else None
    if is_hot_pool:
        print(f"  ⏱️ 节奏控制：慢速拟人巡检模式 (~{min_interval:.1f}秒/条)，安全无感，实时落库...")
    else:
        print(f"  🚀 全网普查模式：采用 4 线程受控并发池，预计 60~90 秒平滑完成全网 397 条航线普查并实时落库...")
    results = {}
    lock = threading.Lock()
    q = queue.Queue()
    for item in route_list:
        q.put(item)

    success_count = 0
    fail_count = 0
    pruned_count = 0
    official_dest_cache: dict[str, set[str] | None] = {}
    official_dest_lock = threading.Lock()

    def get_official_dests_cached(frm_city: str) -> set[str] | None:
        with official_dest_lock:
            if frm_city in official_dest_cache:
                return official_dest_cache[frm_city]
        codes = None
        try:
            if hasattr(client, "get_official_destination_codes"):
                res_codes = client.get_official_destination_codes(frm_city)
                if isinstance(res_codes, set) and len(res_codes) > 0:
                    codes = res_codes
        except Exception:
            codes = None
        with official_dest_lock:
            official_dest_cache[frm_city] = codes
        return codes

    PATROL_STATE["total"] = total
    PATROL_STATE["completed"] = 0
    PATROL_STATE["percent"] = 0
    PATROL_STATE["success"] = 0
    PATROL_STATE["failed"] = 0

    consecutive_auth_fails = 0
    abort_event = threading.Event()

    def worker():
        nonlocal success_count, fail_count, pruned_count, consecutive_auth_fails
        while not q.empty() and not abort_event.is_set():
            try:
                frm, to = q.get_nowait()
            except queue.Empty:
                break
            
            with lock:
                PATROL_STATE["current_route"] = [frm, to]
                mode_label = "正在慢速巡检" if is_hot_pool else "正在全网普查"
                PATROL_STATE["status_text"] = f"{mode_label}: {frm} ➔ {to} ({PATROL_STATE['completed'] + 1}/{total})"

            if rate_limiter:
                rate_limiter.wait()
            else:
                # 全量 397 条并发错峰，微延时 0.25~0.45s 既高效又稳定
                time.sleep(random.uniform(0.25, 0.45))

            t_start = time.perf_counter()
            cal_map = None
            last_err = None
            try:
                for attempt in range(2):
                    try:
                        cal_map = client.get_calendar(frm, to)
                        break
                    except Exception as e:
                        last_err = e
                        err_txt = str(e)
                        if "100001" in err_txt or "403" in err_txt or "未登录" in err_txt or "失效" in err_txt:
                            break
                        # 遭遇偶发网络超时/波动时，拟人避让 1.2 秒后自动重试一次
                        time.sleep(1.2)

                if cal_map is not None:
                    duration_ms = int((time.perf_counter() - t_start) * 1000)
                    consecutive_auth_fails = 0

                    # 全网普查自动淘汰机制：若近 60 天日历完整返回且全部为 -4（无航班），
                    # 再经官方可达目的地接口二次核验确认不在航网内，则自动移除停飞/无效航线（双重保险防误删）
                    has_active_day = any(v in (1, 0, -1, -2, -3) or v is True for v in cal_map.values())
                    is_pruned = False
                    if should_prune and len(cal_map) >= 30 and (not has_active_day):
                        dest_codes = get_official_dests_cached(frm)
                        _, to_iata = db.resolve_city_iata(to)
                        if dest_codes and to_iata and (to_iata not in dest_codes):
                            try:
                                db.delete_flight_route(frm, to)
                                is_pruned = True
                                print(f"  🧹 [自动清理] 检测到无航班停飞航线【{frm} ➔ {to}({to_iata})】，已从航线库自动移除")
                            except Exception as prune_ex:
                                print(f"  [!] 自动清理航线 {frm}->{to} 提示: {prune_ex}")

                    if is_pruned:
                        avail_days = 0
                        db.record_patrol_log(
                            batch_id=batch_id,
                            patrol_mode="all",
                            from_city=frm,
                            to_city=to,
                            avail_count=0,
                            status="PRUNED",
                            error_msg="全网普查60天无航班且不在长龙官方可达航网，已自动清理",
                            duration_ms=duration_ms
                        )
                        with lock:
                            pruned_count += 1
                            success_count += 1
                            PATROL_STATE["success"] = success_count
                            PATROL_STATE["completed"] = success_count + fail_count
                            PATROL_STATE["percent"] = round((PATROL_STATE["completed"] / total) * 100, 1) if total > 0 else 0
                    else:
                        # 核心功能：数据更新实时覆盖数据库对应的数据！
                        db.save_route_calendar(frm, to, cal_map)

                        # ==================== 巡检具体航线自动抢票锁单逻辑 ====================
                        if is_hot_pool:
                            try:
                                client_uid = (getattr(client, "user_profile", None) or {}).get("user_id") or None
                                active_grab_routes = [
                                    r for r in db.get_active_auto_grab_routes(user_id=client_uid)
                                    if r["from"] == frm and r["to"] == to
                                ]
                                for gr in active_grab_routes:
                                    target_date = gr.get("target_date")
                                    target_flight_num = gr.get("flight_num")
                                    
                                    grab_date = None
                                    # 1. 优先检查官方放票日历是否已开闸放票
                                    if target_date and (cal_map.get(target_date) == 1 or cal_map.get(target_date) is True):
                                        grab_date = target_date
                                    elif not target_date:
                                        for d, s in sorted(cal_map.items()):
                                            if s == 1 or s is True:
                                                grab_date = d
                                                break
                                    
                                    # 2. 如果指定了未来日期且已过北京时间 10:00 滚动放票时刻，执行智能穿透探测查验（未到放票时刻则零发包保护）
                                    probe_flights = None
                                    if not grab_date and target_date:
                                        rel_hm_cfg = db.get_patrol_switches().get("sec_release_time", "10:00")
                                        win_chk = evaluate_booking_window(target_date, release_hm=rel_hm_cfg)
                                        if win_chk["status"] == "open":
                                            try:
                                                probe_flights = client.search_flights(frm, to, target_date)
                                                has_avail = any(fl.get("secCardLeft", 0) > 0 for fl in (probe_flights or []))
                                                if has_avail:
                                                    print(f"🔥 [穿透截获] 官方日历虽未同步，但长龙底层已释放 {target_date} 余票！立即抢票锁单！")
                                                    grab_date = target_date
                                                else:
                                                    avail_dates = [d for d, s in cal_map.items() if (s == 1 or s is True)]
                                                    max_official = max(avail_dates) if avail_dates else "近期"
                                                    print(f"👀 [抢票死守] 【{frm} ➔ {to}】锁定目标日 {target_date} (长龙官方大盘放票至 {max_official})，巡检持续严密盯盘中...")
                                            except Exception as probe_err:
                                                print(f"⚠️ 穿透查验目标日 {target_date} 提示: {probe_err}")
                                        elif win_chk["status"] == "waiting_gate" and gr.get("id") is not None:
                                            open_dt = win_chk["open_dt"]
                                            cd_str = _format_countdown(win_chk["wait_seconds"])
                                            db.update_patrol_route_check_info(
                                                gr["id"],
                                                f"⏳ 待放票 (北京时间 {open_dt.strftime('%m-%d %H:%M')} 滚动放票 · 倒计时 {cd_str} · 零发包蹲守)"
                                            )

                                    if grab_date:
                                        print(f"🎯 [巡检抢票] 命中放票！【{frm} ➔ {to}】于 {grab_date} 开放兑换，正在实时查询具体航班并占座...")
                                        day_flights = probe_flights if (probe_flights and grab_date == target_date) else client.search_flights(frm, to, grab_date)
                                        
                                        target_flight = None
                                        for fl in (day_flights or []):
                                            if fl.get("secCardLeft", 0) > 0:
                                                if not target_flight_num or target_flight_num.upper() in fl.get("flightNo", "").upper():
                                                    target_flight = fl
                                                    break
                                        
                                        if target_flight:
                                            print(f"🚀 [巡检抢票] 找到目标可用航班 {target_flight.get('flightNo')} (余位: {target_flight.get('secCardLeft')})，立即执行锁单占座！")
                                            # 组装完整的航段与价格参数
                                            target_flight["from_city"] = frm
                                            target_flight["to_city"] = to
                                            target_flight["flightDate"] = grab_date
                                            target_flight["departureTime"] = f"{grab_date} {target_flight.get('depTime')}:00"
                                            target_flight["ticketPrice"] = target_flight.get("redeemPrice") or 266.0
                                            
                                            order_res = client.create_sec_card_order(target_flight, fast_lock=True)
                                            if order_res.get("ok"):
                                                order_id = order_res["orderId"]
                                                pay_info = client.get_order_pay_info(order_id)
                                                real_amt = order_res.get("totalAmount") or pay_info.get("totalAmount") or 456.0
                                                now_str = datetime.now().strftime("%Y-%m-%d %H:%M:%S")
                                                
                                                db.save_order_record({
                                                    "order_id": order_id,
                                                    "user_id": gr.get("user_id", "default"),
                                                    "from_city": frm,
                                                    "to_city": to,
                                                    "flight_date": grab_date,
                                                    "flight_num": target_flight.get("flightNo", ""),
                                                    "passenger_name": order_res.get("passengerName", ""),
                                                    "amount": real_amt,
                                                    "status": "LOCKED_WAIT_PAY",
                                                    "pay_url": pay_info.get("wechat_url") or pay_info.get("alipay_url", ""),
                                                    "wechat_url": pay_info.get("wechat_url", "")
                                                })
                                                
                                                db.update_patrol_route_grab_status(
                                                    from_city=frm,
                                                    to_city=to,
                                                    grab_status="locked",
                                                    order_id=order_id,
                                                    pay_url=pay_info.get("wechat_url") or pay_info.get("alipay_url"),
                                                    locked_at=now_str,
                                                    user_id=gr.get("user_id", "default"),
                                                    route_id=gr.get("id"),
                                                    target_date=target_date,
                                                    last_check_info=f"🎉 {datetime.now().strftime('%H:%M:%S')} 已占座 {target_flight.get('flightNo')} (订单 {order_id})",
                                                )
                                                try:
                                                    webhook_notifier.notify_seat_locked({
                                                        "order_id": order_id,
                                                        "from_city": frm,
                                                        "to_city": to,
                                                        "flight_date": grab_date,
                                                        "flight_num": order_res.get("flightNum") or target_flight.get("flightNo", ""),
                                                        "dep_time": target_flight.get("depTime", ""),
                                                        "arr_time": target_flight.get("arrTime", ""),
                                                        "passenger_name": order_res.get("passengerName", ""),
                                                        "amount": real_amt,
                                                        "locked_at": now_str,
                                                        "source": "重点巡检自动占座",
                                                    })
                                                except Exception as wh_err:
                                                    print(f"⚠️ [Webhook] 推送提示: {wh_err}")
                                                print(f"🎉🎉 [抢票成功] 已为您锁定航班 {target_flight.get('flightNo')} 机位！订单号: {order_id}，待付总额: ¥{real_amt}，请于30分钟内扫码支付！")
                                            else:
                                                print(f"⚠️ [巡检抢票] 提单未能锁定: {order_res.get('errorMsg')}")
                            except Exception as grab_err:
                                print(f"⚠️ [巡检抢票异常]: {grab_err}")
                        
                        # 统计有效有票出行日数量
                        avail_days = sum(1 for v in cal_map.values() if (v == 1 or v is True))
                        
                        # 巡检记录写入数据库流水表 patrol_logs
                        db.record_patrol_log(
                            batch_id=batch_id,
                            patrol_mode="hot" if is_hot_pool else "all",
                            from_city=frm,
                            to_city=to,
                            avail_count=avail_days,
                            status="SUCCESS",
                            error_msg="",
                            duration_ms=duration_ms
                        )

                        with lock:
                            key = f"{frm}-{to}"
                            results[key] = {
                                "from": frm,
                                "to": to,
                                "calendar": cal_map,
                                "updatedAt": datetime.now().strftime("%Y-%m-%d %H:%M:%S")
                            }
                            success_count += 1
                            PATROL_STATE["success"] = success_count
                            PATROL_STATE["completed"] = success_count + fail_count
                            PATROL_STATE["percent"] = round((PATROL_STATE["completed"] / total) * 100, 1) if total > 0 else 0
                            if success_count % 5 == 0 or success_count == total:
                                print(f"  ⚡ [{pool_name}] 进度: {success_count}/{total} ({PATROL_STATE['percent']}%) 已实时落库")
                else:
                    raise last_err or Exception("未知网络异常")
            except Exception as e:
                duration_ms = int((time.perf_counter() - t_start) * 1000)
                err_msg = str(e)
                db.record_patrol_log(
                    batch_id=batch_id,
                    patrol_mode="hot" if is_hot_pool else "all",
                    from_city=frm,
                    to_city=to,
                    avail_count=0,
                    status="FAILED",
                    error_msg=err_msg,
                    duration_ms=duration_ms
                )
                with lock:
                    fail_count += 1
                    PATROL_STATE["failed"] = fail_count
                    PATROL_STATE["completed"] = success_count + fail_count
                    PATROL_STATE["percent"] = round((PATROL_STATE["completed"] / total) * 100, 1) if total > 0 else 0

                # 核心安全机制：若为登录态失效 (100001)，进行自动熔断，绝不无效狂刷长龙接口！
                if "100001" in err_msg or "403" in err_msg or "未登录" in err_msg or "失效" in err_msg:
                    consecutive_auth_fails += 1
                    if consecutive_auth_fails >= 2:
                        print(f"🛑 [安全熔断] 长龙会员登录凭据已失效 (100001)，自动终止本次巡检队列，防止无效请求！")
                        PATROL_STATE["status_text"] = "已自动安全熔断：会员登录凭据已过期，请点击右上角【手机验证码登录】重新登录！"
                        abort_event.set()
                        # 清空剩余队列
                        while not q.empty():
                            try:
                                q.get_nowait()
                                q.task_done()
                            except Exception:
                                break
            finally:
                try:
                    q.task_done()
                except Exception:
                    pass

    threads = []
    # 核心热门用单线程极速温和跑 (拟人避让)；全网 397 条用 4 并发受控并发池跑 (约60~90秒)
    worker_num = 1 if is_hot_pool else 4
    for _ in range(worker_num):
        t = threading.Thread(target=worker, daemon=True)
        t.start()
        threads.append(t)

    for t in threads:
        t.join()

    PATROL_STATE["percent"] = 100
    print(f"[{datetime.now().strftime('%H:%M:%S')}] ✅ 【{pool_name}】巡检完成！有效拉取: {len(results)} 条，失败: {fail_count} 条，数据已实时落库")
    return results

def run_patrol_cycle(client: SecCardClient, mode: str = "hot"):
    """执行单次巡检并自动增量编译同步至数据库与前端大盘"""
    batch_id = datetime.now().strftime("B%Y%m%d%H%M%S")
    PATROL_STATE["running"] = True
    PATROL_STATE["mode"] = mode
    PATROL_STATE["started_at"] = datetime.now().strftime("%Y-%m-%d %H:%M:%S")
    PATROL_STATE["completed"] = 0
    PATROL_STATE["total"] = len(load_hot_routes()) if mode == "hot" else len(load_all_routes())
    PATROL_STATE["percent"] = 0
    PATROL_STATE["success"] = 0
    PATROL_STATE["failed"] = 0

    # 1. 发车前健康自检：强制重载最新活跃会员凭据后再探测，防止切号后沿用旧空账号
    print(f"[{now_bjt().strftime('%H:%M:%S')}] 🔍 执行发车前凭据健康自检...")
    try:
        client.check_and_reload(force=True)
        test_cal = client.get_calendar("杭州", "深圳")
        print(f"[{now_bjt().strftime('%H:%M:%S')}] 🟢 凭据健康自检通过，官方返回 {len(test_cal)} 天日历数据，正式启动巡检！")
    except Exception as preflight_err:
        err_msg = str(preflight_err)
        print(f"[{datetime.now().strftime('%H:%M:%S')}] 🛑 凭据自检失败: {err_msg}")
        PATROL_STATE["running"] = False
        PATROL_STATE["status_text"] = "巡检启动拦截：会员登录凭据已失效 (100001)，请点击右上角【手机验证码登录】重新登录！"
        PATROL_STATE["failed"] = 1
        raise RuntimeError("长龙会员登录凭据已失效 (100001)！请点击右上角【手机验证码登录】重新登录！")

    try:
        if mode == "hot":
            hot_routes = load_hot_routes()
            if not hot_routes:
                PATROL_STATE["running"] = False
                PATROL_STATE["status_text"] = "当前未添加任何重点监控航线，请先在设置中添加关注的航线！"
                raise RuntimeError("当前未添加任何重点监控航线，请先在右上角【航线监控】设置中添加您关注的航线！")
            new_data = scan_routes_pool(client, hot_routes, f"重点监控航线 ({len(hot_routes)}条)", batch_id)
        else:
            all_routes = load_all_routes()
            new_data = scan_routes_pool(client, all_routes, "Tier 2 全网直飞拓扑", batch_id)

        PATROL_STATE["status_text"] = f"巡检完成！成功刷新并实时覆写 {len(new_data)} 条航线至 SQLite 数据库"
        PATROL_STATE["finished_at"] = datetime.now().strftime("%Y-%m-%d %H:%M:%S")
    finally:
        PATROL_STATE["running"] = False

def run_daemon_loop(client: SecCardClient):
    """7x24h 分级守护巡检主循环 (全面遵守数据库 patrol_config 规则)"""
    print("\n" + "=" * 65)
    print("🛡️ 长龙航空 · 畅飞卡 7x24h 自动化分级巡检守护进程已启动 (SQLite 数据中枢驱动)")
    print("=" * 65)

    last_hot_time = time.time()
    last_full_dates = set()

    while True:
        try:
            # 动态实时从数据库读取规则与开关
            switches = db.get_patrol_switches()
            hot_enabled = switches.get("hot_enabled", False)
            all_enabled = switches.get("all_enabled", False)

            cfg = db.get_patrol_config()
            hot_interval = int(cfg.get("hot_interval_minutes", "25")) * 60
            night_silent = (cfg.get("night_silent_enabled", "1") == "1")
            night_start = int(cfg.get("night_start_hour", "0"))
            night_end = int(cfg.get("night_end_hour", "7"))
            full_times = db.get_full_patrol_times()

            now = now_bjt()
            hour = now.hour
            today_str = now.strftime("%Y-%m-%d")
            curr_hm = now.strftime("%H:%M")

            # 1. 判断是否处于夜间静默时段 (北京时间)
            if night_silent and (night_start <= hour < night_end):
                print(f"[{now.strftime('%H:%M:%S')}] 🌙 当前处于北京时间夜间静默时段 ({night_start:02d}:00~{night_end:02d}:00)，休眠避让中...")
                time.sleep(300)
                continue

            # 2. 判断是否触发自定义定时全网全量普查 (至多3个时间点，仅在启用开关时按照规则执行)
            triggered_full = False
            if all_enabled:
                for t_hm in full_times:
                    slot_key = f"{today_str}-{t_hm}"
                    if curr_hm == t_hm and slot_key not in last_full_dates:
                        print(f"\n🔔 [{now.strftime('%H:%M:%S')}] 触发自定义全量普查时间点 ({t_hm})！")
                        run_patrol_cycle(client, mode="all")
                        last_full_dates.add(slot_key)
                        last_hot_time = time.time()
                        time.sleep(60)
                        triggered_full = True
                        break
            if triggered_full:
                continue

            time.sleep(30)

        except KeyboardInterrupt:
            print("\n👋 用户手动中断，巡检守护进程安全退出。")
            break
        except Exception as ex:
            ex_txt = str(ex)
            if "100001" in ex_txt or "未登录" in ex_txt or "凭据已失效" in ex_txt:
                time.sleep(60)
            else:
                print(f"⚠️ 巡检守护循环发生异常: {ex}，15秒后重试...")
                time.sleep(15)

def run_sniper_daemon_loop():
    """
    特定航线秒级高频监控、北京时间 10:00 滚动放票精准卡点与防风控核验占座守护线程 (v2.1.9 极简全自动版)
    - 零总开关设计：列表中只要存在【抢票中】的航线即自动运行；全部暂停或已占座则自动待命休眠！
    - 强制锁定北京时间 (UTC+8)：未到 (target_date - 30天) 10:00 保持 100% 零发包倒计时蹲守，09:57 自动预热，10:00:00.05 准点首枪
    - 双档智能变速：10:00 滚动放票黄金3分钟内自动切入 ~1.6s 高频冲刺；日常时段叠加拟人随机抖动；凌晨 00:30~07:00 默认休眠养号防封
    - 若遇易盾 WAF 403/429 自动阶梯退避冷却 (45s~180s)，绝不误踢用户登录态
    """
    print("⚡ 长龙畅飞助手 · 秒级自动抢票引擎已就绪 (有抢票航线自动运行 · 零总开关极简模式)")
    consecutive_auth_errors = 0
    waf_streak = 0
    rr_cursor = 0
    last_keepalive_ts = time.time()
    last_night_db_ts = 0.0

    while True:
        try:
            switches = db.get_patrol_switches()
            interval_sec = max(30.0, float(switches.get("sec_interval", 30.0) or 30.0))
            release_hm = switches.get("sec_release_time", "10:00") or "10:00"
            night_pause = switches.get("sec_night_pause", True)
            raw_active_routes = db.get_active_auto_grab_routes()
            cur_bjt = now_bjt()

            # 过滤掉已触发 100001 过期熔断的旧 Token 航线（一旦用户重登获取新 Token 则立即自动恢复运行！）
            active_routes = []
            has_meltdown_route = False
            for r in raw_active_routes:
                r_uid = r.get("user_id") or ""
                r_prof = db.get_user_profile(r_uid) if r_uid else None
                r_tok = (r_prof or {}).get("token") or (r_prof or {}).get("cookie") or ""
                if r_tok and r_tok in _MELTDOWN_TOKENS:
                    has_meltdown_route = True
                    continue
                active_routes.append(r)

            is_auto_active = len(active_routes) > 0
            SNIPER_STATE["enabled"] = is_auto_active
            SNIPER_STATE["interval_seconds"] = interval_sec
            SNIPER_STATE["release_time"] = release_hm
            SNIPER_STATE["night_pause"] = night_pause
            SNIPER_STATE["bjt_time"] = cur_bjt.strftime("%H:%M:%S")
            SNIPER_STATE["active_count"] = len(active_routes)

            if not active_routes:
                SNIPER_STATE["running"] = False
                SNIPER_STATE["current_target"] = ""
                if has_meltdown_route:
                    SNIPER_STATE["last_summary"] = "会员登录凭据已过期(100001)，重新登录后自动恢复抢票"
                elif "已占座" not in SNIPER_STATE.get("last_summary", ""):
                    SNIPER_STATE["last_summary"] = "待命中 · 添加航线或开启【抢票中】即自动秒级盯盘"
                time.sleep(0.8)
                continue

            SNIPER_STATE["running"] = True

            # 长时间挂机蹲守期间，每 20 分钟自动发 1 次轻量级合法心跳保活 Session
            if time.time() - last_keepalive_ts >= 1200:
                last_keepalive_ts = time.time()
                try:
                    from loongair_client import keepalive_session
                    keepalive_session()
                except Exception:
                    pass

            # 凌晨无放票高危时段保护 (北京时间 00:30 ~ 07:00，除非用户自定义放票点恰好设在凌晨附近)
            rel_h, rel_m = _parse_release_hm(release_hm)
            bjt_mins = cur_bjt.hour * 60 + cur_bjt.minute
            rel_mins = rel_h * 60 + rel_m
            if night_pause and (30 <= bjt_mins < 420) and abs(bjt_mins - rel_mins) > 10:
                night_msg = f"🌙 凌晨防封休眠中 (北京时间 {cur_bjt.strftime('%H:%M')} · 00:30~07:00 零查票养号，07:00 自动恢复)"
                SNIPER_STATE["current_target"] = "凌晨护航休眠"
                SNIPER_STATE["last_summary"] = night_msg
                if time.time() - last_night_db_ts >= 60.0:
                    last_night_db_ts = time.time()
                    for gr in active_routes:
                        if gr.get("id") is not None:
                            db.update_patrol_route_check_info(gr["id"], night_msg)
                for _ in range(10):
                    time.sleep(0.5)
                    sw_now = db.get_patrol_switches()
                    if not db.get_active_auto_grab_routes() or not sw_now.get("sec_night_pause", True):
                        break
                continue

            tick_start = time.perf_counter()
            made_network_check = False
            any_route_sprint = False
            min_gate_wait = None
            hit_waf_cooldown = 0

            # 判断当前是否处于每日 10:00 滚动放票冲刺窗口（前 3 秒 ~ 后 3 分钟）
            today_rel_dt_pre = datetime(cur_bjt.year, cur_bjt.month, cur_bjt.day, rel_h, rel_m, 0)
            sec_since_rel_pre = (cur_bjt - today_rel_dt_pre).total_seconds()
            in_daily_sprint_window = (-3.0 <= sec_since_rel_pre <= 180.0)

            # 日常巡航采用「单条错峰轮询间隔」：第 1 条 + 间隔 -> 第 2 条 + 间隔，杜绝多条航线连轰导致单账号查询超限；
            # 10:00 滚动放票黄金窗口则全航线冲刺核验
            n_routes = len(active_routes)
            start_idx = rr_cursor % n_routes if n_routes > 0 else 0
            ordered_indices = [(start_idx + offset) % n_routes for offset in range(n_routes)]

            for step_pos, route_idx in enumerate(ordered_indices):
                gr = active_routes[route_idx]
                # 若用户在弹窗中实时暂停或删除了该航线，立即响应中断当前轮
                still_ids = {x.get("id") for x in db.get_active_auto_grab_routes()}
                if gr.get("id") is not None and gr.get("id") not in still_ids:
                    continue

                uid = gr.get("user_id") or ""
                # 严格绑定该监控项所属本人的会员凭据，绝不回退拿其他手机号的畅飞卡跨账号代锁！
                prof = db.get_user_profile(uid) if uid else None
                user_client = create_user_client(prof) if prof else None
                if not user_client or not user_client.headers:
                    continue

                date_tag = gr.get("target_date") or "全日期"
                fnum_tag = f" {gr['flight_num']}" if gr.get("flight_num") else ""
                target_desc = f"{gr['from']}➔{gr['to']} ({date_tag}{fnum_tag})"
                SNIPER_STATE["current_target"] = target_desc

                try:
                    res = verify_and_lock_target_route(
                        user_client,
                        gr,
                        source_label="秒级监控自动占座",
                        release_hm=release_hm,
                    )
                    consecutive_auth_errors = 0
                    if res.get("sprint"):
                        any_route_sprint = True

                    if res.get("waiting"):
                        w_s = float(res.get("wait_seconds") or 5.0)
                        min_gate_wait = w_s if min_gate_wait is None else min(min_gate_wait, w_s)
                        SNIPER_STATE["last_summary"] = f"[{target_desc}] {res.get('summary', '')}"
                    else:
                        made_network_check = True
                        waf_streak = 0
                        rr_cursor = (route_idx + 1) % max(1, n_routes)
                        SNIPER_STATE["total_checks"] = int(SNIPER_STATE.get("total_checks") or 0) + 1
                        SNIPER_STATE["last_check_at"] = now_bjt().strftime("%H:%M:%S")
                        SNIPER_STATE["last_summary"] = f"[{target_desc}] {res.get('summary', '')}"

                    if res.get("locked") and res.get("order"):
                        SNIPER_STATE["last_locked_order"] = res["order"]

                    # 非 10:00 放票冲刺期：每发出 1 次真实查票后立即结束本轮并等待设定间隔，下次再查下一条航线
                    if made_network_check and not in_daily_sprint_window and not any_route_sprint:
                        break

                except WafRateLimitError as waf_err:
                    waf_streak += 1
                    explicit_cd = int(getattr(waf_err, "cooldown_seconds", 0) or 0)
                    if explicit_cd > 0:
                        hit_waf_cooldown = min(1800, explicit_cd + max(0, waf_streak - 1) * 180)
                    else:
                        hit_waf_cooldown = min(300, 60 * waf_streak)
                    hm = now_bjt().strftime("%H:%M:%S")
                    cool_mins = max(1, round(hit_waf_cooldown / 60))
                    is_query_limit = explicit_cd >= 600 or "查询次数超限" in str(waf_err) or "次数超限" in str(waf_err)
                    cool_label = f"触发长龙查询次数超限，自动静默冷却 {cool_mins} 分钟后恢复盯盘（账号未掉线）" if is_query_limit else f"触发网关限流保护，自动静默冷却 {hit_waf_cooldown}s 后恢复盯盘（账号未掉线）"
                    cool_msg = f"🛡️ {hm} {cool_label}"
                    print(f"[WAF/频控退避] {cool_msg} | {waf_err}")
                    SNIPER_STATE["last_check_at"] = hm
                    SNIPER_STATE["last_summary"] = cool_msg
                    for r_upd in active_routes:
                        if r_upd.get("id") is not None:
                            db.update_patrol_route_check_info(r_upd["id"], cool_msg)
                    if is_query_limit:
                        warn_key = f"rate_limit-{uid}"
                        if time.time() - _LAST_WARN_TS.get(warn_key, 0.0) >= 1800:
                            _LAST_WARN_TS[warn_key] = time.time()
                            try:
                                webhook_notifier.notify_grab_warning(
                                    gr["from"],
                                    gr["to"],
                                    date_tag,
                                    gr.get("flight_num", ""),
                                    f"触发长龙查询次数超限，系统已自动进入 {cool_mins} 分钟静默冷却，结束后将自动恢复盯盘（无需重新登录）。",
                                    custom_title=f"🛡️ [长龙畅飞助手] 触发查询次数超限，已自动冷却 {cool_mins} 分钟",
                                    reason_label="限流保护",
                                    suggestion="如经常触发超限，建议将查票间隔适当调大至 60s~300s，减少同时挂机航线数。",
                                    event_name="rate_limit_cooldown",
                                )
                            except Exception:
                                pass
                    break

                except Exception as req_err:
                    err_str = str(req_err)
                    hm = now_bjt().strftime("%H:%M:%S")
                    SNIPER_STATE["last_check_at"] = hm
                    SNIPER_STATE["last_summary"] = f"[{target_desc}] 核验异常: {err_str[:80]}"
                    if gr.get("id") is not None:
                        db.update_patrol_route_check_info(gr["id"], f"⚠️ {hm} 请求提示: {err_str[:65]}")

                    # 严格仅在真实 100001 登录凭据过期时计数熔断（标记该失效 Token，用户重登获取新 Token 后自动无感恢复！）
                    if "100001" in err_str or "凭据已过期" in err_str or "未登录" in err_str:
                        consecutive_auth_errors += 1
                        if consecutive_auth_errors >= 2:
                            bad_tok = (prof or {}).get("token") or (prof or {}).get("cookie") or ""
                            if bad_tok:
                                _MELTDOWN_TOKENS.add(bad_tok)
                            SNIPER_STATE["running"] = False
                            SNIPER_STATE["enabled"] = False
                            SNIPER_STATE["last_summary"] = "会员登录凭据已过期(100001)，重新登录后自动恢复抢票"
                            if gr.get("id") is not None:
                                db.update_patrol_route_check_info(gr["id"], "🛑 登录凭据已过期，请重新获取短信验证码登录（登录后自动恢复）")
                            try:
                                webhook_notifier.notify_grab_warning(
                                    gr["from"],
                                    gr["to"],
                                    date_tag,
                                    gr.get("flight_num", ""),
                                    "长龙会员登录凭据已过期 (100001)，抢票监控已自动暂停，重新登录后将自动恢复！",
                                    custom_title="🛑 [长龙畅飞助手] 登录凭据已过期，抢票监控已暂停",
                                    reason_label="暂停原因",
                                    suggestion="请打开畅飞助手点击右上角【手机验证码登录】重新登录，登录后监控会自动恢复。",
                                    event_name="auth_expired",
                                )
                            except Exception:
                                pass
                            break

                # 10:00 放票冲刺窗口多条航线连查时的短错峰 (0.3~0.55s)
                if made_network_check and step_pos + 1 < n_routes:
                    time.sleep(random.uniform(0.3, 0.55) if any_route_sprint else random.uniform(0.6, 1.1))

            elapsed = time.perf_counter() - tick_start
            now_after = now_bjt()
            today_rel_dt = datetime(now_after.year, now_after.month, now_after.day, rel_h, rel_m, 0)
            sec_since_daily_rel = (now_after - today_rel_dt).total_seconds()
            is_release_sprint = any_route_sprint or (-3.0 <= sec_since_daily_rel <= 180.0)

            if hit_waf_cooldown > 0:
                target_sleep = float(hit_waf_cooldown)
            elif not made_network_check and min_gate_wait is not None:
                target_sleep = 0.2 if min_gate_wait <= 5.0 else 1.0
            elif is_release_sprint:
                sprint_base = min(interval_sec, 1.8)
                jitter_iv = max(1.0, sprint_base * random.uniform(0.92, 1.08))
                target_sleep = max(0.2, jitter_iv - elapsed)
            else:
                extra_jitter = min(interval_sec * 0.25, 12.0) * random.uniform(0.35, 1.0) + random.uniform(0.12, 0.42)
                jitter_iv = interval_sec + extra_jitter
                target_sleep = max(0.35, jitter_iv - elapsed)

            slept = 0.0
            prev_count = len(active_routes)
            while slept < target_sleep:
                step = min(0.25, target_sleep - slept)
                time.sleep(step)
                slept += step
                cur_routes_now = db.get_active_auto_grab_routes()
                if not cur_routes_now:
                    break
                # 若用户刚新加了抢票航线，立即提前结束睡眠秒级响应开查！
                if hit_waf_cooldown == 0 and len(cur_routes_now) > prev_count:
                    break
                if hit_waf_cooldown == 0 and made_network_check:
                    latest_sw = db.get_patrol_switches()
                    new_iv = max(30.0, float(latest_sw.get("sec_interval", interval_sec) or interval_sec))
                    if new_iv < interval_sec and slept >= max(0.35, new_iv - elapsed):
                        break

        except Exception as loop_err:
            print(f"⚠️ 秒级监控守护循环异常: {loop_err}")
            time.sleep(2.0)


def start_background_daemons(default_client: SecCardClient):
    """在 Web / 桌面服务启动时挂载常驻后台巡检与秒级抢票守护线程 (幂等防重)"""
    global _DAEMONS_STARTED
    with _DAEMONS_LOCK:
        if _DAEMONS_STARTED:
            return
        _DAEMONS_STARTED = True

        t_sniper = threading.Thread(target=run_sniper_daemon_loop, name="SniperMonitorDaemon", daemon=True)
        t_sniper.start()

        t_patrol = threading.Thread(target=run_daemon_loop, args=(default_client,), name="ScheduledPatrolDaemon", daemon=True)
        t_patrol.start()


def main():
    parser = argparse.ArgumentParser(description="长龙航空畅飞卡自动化分级巡检脚本")
    parser.add_argument("--once-hot", action="store_true", help="立即执行单次 Top 30 核心热门巡检并退出")
    parser.add_argument("--once-all", action="store_true", help="立即执行单次全网航线全量普查并退出")
    args = parser.parse_args()

    db.init_db()
    client = SecCardClient()
    if not client.headers:
        print("=" * 65)
        print("⚠️ 未能在本地检测到有效的长龙登录凭证 (cl.saz 或 changlong.saz)")
        print("💡 请将抓包文件命名为 cl.saz，放入 backend/data/ 目录下！")
        print("=" * 65)
        sys.exit(1)

    if args.once_hot:
        run_patrol_cycle(client, mode="hot")
    elif args.once_all:
        run_patrol_cycle(client, mode="all")
    else:
        run_daemon_loop(client)

if __name__ == "__main__":
    main()
