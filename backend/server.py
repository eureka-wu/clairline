#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
长龙航空 · 畅飞卡综合后端服务
1. 托管前端静态网站 (frontend/ 静态文件)
2. 提供 RESTful JSON API (/api/flights, /api/calendar, /api/monitor/*)
3. 挂载后台自动化轮询引擎
"""
from __future__ import annotations
import http.server, json, mimetypes, os, sys, time, urllib.parse
from datetime import datetime
from pathlib import Path

if hasattr(sys.stdout, "reconfigure"):
    try:
        sys.stdout.reconfigure(encoding="utf-8")
        sys.stderr.reconfigure(encoding="utf-8")
    except Exception: pass

if getattr(sys, "frozen", False):
    BUNDLE_DIR = Path(sys._MEIPASS).resolve()
    BACKEND_DIR = BUNDLE_DIR / "backend"
    PROJECT_DIR = BUNDLE_DIR
    FRONTEND_DIR = BUNDLE_DIR / "frontend"
    DIST_DIR = FRONTEND_DIR / "dist"
else:
    BACKEND_DIR = Path(__file__).resolve().parent
    PROJECT_DIR = BACKEND_DIR.parent
    FRONTEND_DIR = PROJECT_DIR / "frontend"
    DIST_DIR = FRONTEND_DIR / "dist"

STATIC_DIR = DIST_DIR if DIST_DIR.exists() else FRONTEND_DIR
if str(BACKEND_DIR) not in sys.path:
    sys.path.insert(0, str(BACKEND_DIR))

import auto_patrol
import threading
import db
import seccard_client
import webhook_notifier
from seccard_client import SecCardClient, CITY_IATA, IATA_CITY, create_user_client
from scheduler import MonitorScheduler

AUTH_EXPIRED = False

def mark_auth_expired():
    global AUTH_EXPIRED
    AUTH_EXPIRED = True

def clear_auth_expired():
    global AUTH_EXPIRED
    AUTH_EXPIRED = False

def extract_request_token(handler) -> str:
    """从请求头 Authorization、Cookie 或 URL query 中安全提取平台 Session Token"""
    auth_header = handler.headers.get("Authorization") or handler.headers.get("authorization") or ""
    if auth_header:
        if auth_header.startswith("Bearer "):
            return auth_header[7:].strip()
        return auth_header.strip()

    cookie_str = handler.headers.get("Cookie") or handler.headers.get("cookie") or ""
    if cookie_str:
        for item in cookie_str.split(";"):
            item = item.strip()
            if item.startswith("clairline_token="):
                return item.split("=", 1)[1].strip()

    try:
        parsed = urllib.parse.urlparse(handler.path)
        qs = urllib.parse.parse_qs(parsed.query)
        if "token" in qs and qs["token"]:
            return qs["token"][0].strip()
    except Exception:
        pass

    return ""

def get_current_user_from_request(handler) -> tuple[dict | None, str]:
    """根据请求上下文获取当前登录用户 profile 以及对应 token (支持桌面单机端智能免密保活)"""
    token = extract_request_token(handler)
    if token:
        user = db.get_user_by_session_token(token)
        if user:
            return user, token

    # 桌面单机端极速保活：若客户端未带 Token (如重启、端口切换或缓存重置)，自动回退至本地 SQLite 数据库中最新已登录会员！
    try:
        latest_session = db.get_latest_active_session()
        if latest_session:
            user = db.get_user_profile(latest_session["user_id"])
            if user and (user.get("token") or user.get("cookie")):
                return user, latest_session["token"]
                
        active_user = db.get_any_active_user_profile()
        if active_user and (active_user.get("token") or active_user.get("cookie")):
            session_token = db.create_user_session(active_user.get("user_id", "default"))
            return active_user, session_token
    except Exception:
        pass

    return None, token

def get_auth_status(user: dict | None = None, session_token: str = "") -> dict:
    """获取当前请求用户的会员认证与畅飞卡登录态 (多用户隔离)"""
    if not user:
        return {
            "ok": True,
            "is_logged_in": False,
            "is_expired": False,
            "token": "",
            "user_name": "未登录",
            "mobile": "",
            "raw_mobile": "",
            "cert_number": "",
            "member_level": "普通会员",
            "card_name": "",
            "is_verified": 0,
            "update_time": "",
            "auth_preview": "未登录"
        }

    prof = user
    user_id = prof.get("user_id") or "default"
    token = prof.get("token") or ""
    update_time = prof.get("updated_at") or ""
    auth_preview = f"{token[:8]}...{token[-4:]}" if len(token) > 12 else (token or "无凭证")
    
    mobile = prof.get("mobile", "")
    masked_mobile = f"{mobile[:3]}****{mobile[-4:]}" if len(mobile) == 11 else (mobile or "")
    
    cert = prof.get("cert_number", "")
    masked_cert = f"{cert[:6]}********{cert[-4:]}" if len(cert) > 10 else (cert or "")
    
    has_profile = bool(mobile or prof.get("user_name"))
    
    is_expired = False
    if AUTH_EXPIRED and has_profile:
        is_expired = True
    elif token and update_time:
        try:
            dt = datetime.strptime(update_time, "%Y-%m-%d %H:%M:%S")
            diff_minutes = (datetime.now() - dt).total_seconds() / 60.0
            if diff_minutes >= 120.0:
                from loongair_client import keepalive_session
                ka_res = keepalive_session(user_id=user_id)
                if ka_res.get("ok"):
                    clear_auth_expired()
                    prof = db.get_user_profile(user_id) or prof
                    update_time = prof.get("updated_at") or update_time
                elif ka_res.get("expired"):
                    mark_auth_expired()
                    is_expired = True
        except Exception:
            pass

    is_logged_in = bool(token and len(token) > 10 and not is_expired)

    return {
        "ok": True,
        "is_logged_in": is_logged_in,
        "is_expired": is_expired,
        "token": session_token or "",
        "user_id": user_id,
        "user_name": prof.get("user_name", "长龙会员"),
        "mobile": masked_mobile,
        "raw_mobile": mobile,
        "cert_number": masked_cert,
        "member_level": prof.get("member_level", "乘云会员"),
        "card_name": prof.get("card_name", "长龙畅飞卡"),
        "is_verified": prof.get("is_verified", 0),
        "update_time": update_time,
        "auth_preview": auth_preview
    }

def reset_user_auth(user: dict | None = None, token: str = "") -> dict:
    """重置并注销当前用户的平台与长龙会话凭证 (不影响其他用户)"""
    clear_auth_expired()
    if token:
        db.delete_user_session(token)
    target_user_id = (user.get("user_id") if user else "") or "default"
    db.save_user_profile({
        "user_name": "长龙会员",
        "mobile": "",
        "member_level": "普通会员",
        "cert_number": "",
        "token": "",
        "cookie": "",
        "card_name": "长龙畅飞卡",
        "encrypted_user_id": "",
        "sec_card_grant_tid": "",
        "coupons_count": 0,
        "cards_count": 0,
        "points": 0,
        "is_verified": 0,
        "headers_json": "{}",
        "template_json": "{}",
        "updated_at": ""
    }, user_id=target_user_id)
    return {"ok": True, "message": "已成功退出并清空当前会员凭证"}


# 初始化本地 SQLite 数据库
db.init_db()

PORT = 3000
APP_VERSION = "v2.1.12"
GITHUB_REPO = "eureka-wu/clairline"
client = SecCardClient()
scheduler = MonitorScheduler(client)

def start_daily_first_patrol_if_needed(user_profile: dict) -> bool:
    """
    业务新特性：每天第一个会员登录成功时，借力其全新鲜活凭证在后台异步执行一次全网全量普查 (397条)
    - 每日严格仅触发 1 次；
    - 纯后台异步守护线程执行，零阻塞用户登录与浏览；
    - 普查结果增量落库至 SQLite/MySQL 数据库，全平台所有用户共享最新放票日历。
    """
    if not user_profile or not user_profile.get("token"):
        return False

    # 抢票黄金通道礼让保护：若有活跃抢票航线，或当前处于每日滚动放票前20分钟~后15分钟(如北京时间09:40~10:15)，
    # 严禁自动启动 397 条全网并发大普查，避免挤占 10:00 查票与锁单网关配额！
    try:
        if db.get_active_auto_grab_routes():
            return False
        sw = db.get_patrol_switches()
        cur_bjt = auto_patrol.now_bjt()
        rel_h, rel_m = auto_patrol._parse_release_hm(sw.get("sec_release_time", "10:00"))
        cur_mins = cur_bjt.hour * 60 + cur_bjt.minute
        rel_mins = rel_h * 60 + rel_m
        if -20 <= (cur_mins - rel_mins) <= 15:
            return False
    except Exception:
        pass

    today_str = auto_patrol.now_bjt().strftime("%Y-%m-%d")
    if not db.can_claim_daily_first_patrol(today_str):
        return False

    if auto_patrol.PATROL_STATE.get("running"):
        return False

    user_client = create_user_client(user_profile)
    if not user_client or not user_client.headers:
        return False

    # 轻量健康自检探针：确保其长龙官方 Token 真实有效存活
    try:
        user_client.get_calendar("杭州", "深圳")
    except Exception as e:
        err_text = str(e)
        if "100001" in err_text or "403" in err_text or "未登录" in err_text:
            mark_auth_expired()
        return False

    # 探针通过，原子登记今日已触发
    db.record_daily_first_patrol(today_str)

    user_name = user_profile.get("user_name") or user_profile.get("mobile") or "会员"
    print("\n" + "=" * 65)
    print(f"🎉 捕获今日首位登录会员 [{user_name}]！")
    print(f"🚀 系统已自动借力其全新鲜活凭证，在后台启动今日全网全量普查 (约397条)...")
    print("=" * 65 + "\n")

    def daily_patrol_worker():
        try:
            auto_patrol.run_patrol_cycle(user_client, mode="all")
            print(f"[{datetime.now().strftime('%H:%M:%S')}] ✅ 今日首登全网全量普查顺利完成！全网最新放票日历已全量覆写落库。")
        except Exception as ex:
            print(f"⚠️ 今日首登全网全量普查异常中断: {ex}")
            auto_patrol.PATROL_STATE["running"] = False
            auto_patrol.PATROL_STATE["status_text"] = f"今日首登全网普查中断: {ex}"

    t = threading.Thread(target=daily_patrol_worker, daemon=True)
    t.start()
    return True

QUARK_SHARE_PWD_ID = "bb609cfbd1a8"
QUARK_SHARE_URL = f"https://pan.quark.cn/s/{QUARK_SHARE_PWD_ID}"


def _parse_semver(v_str: str) -> list[int]:
    import re
    nums = re.findall(r"\d+", str(v_str or ""))
    return [int(x) for x in nums] if nums else [0]


def _check_quark_share_update(target_ext: str) -> dict | None:
    """
    通过夸克网盘公开分享只读接口扫描最新安装包文件名（国内直连毫秒级，无需登录）。
    自动遍历分享目录（最多 2 层），按当前系统后缀（.exe / .dmg）提取最高版本号。
    """
    import urllib.request, urllib.parse, re
    try:
        headers = {
            "User-Agent": "Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36",
            "Accept": "application/json, text/plain, */*",
            "Referer": QUARK_SHARE_URL,
        }
        tok_req = urllib.request.Request(
            "https://drive-pc.quark.cn/1/clouddrive/share/sharepage/token?pr=ucpro&fr=pc",
            data=json.dumps({"pwd_id": QUARK_SHARE_PWD_ID, "passcode": ""}).encode("utf-8"),
            headers={**headers, "Content-Type": "application/json"},
        )
        with urllib.request.urlopen(tok_req, timeout=5) as resp:
            tok_data = json.loads(resp.read().decode("utf-8"))
        stoken = (tok_data.get("data") or {}).get("stoken")
        if not stoken:
            return None

        best = None
        pat = re.compile(r"LoongAirHelper-v(\d+(?:\.\d+)+)\.(exe|dmg)$", re.IGNORECASE)

        def scan_dir(pdir_fid: str = "0", depth: int = 0):
            nonlocal best
            detail_url = (
                f"https://drive-pc.quark.cn/1/clouddrive/share/sharepage/detail"
                f"?pr=ucpro&fr=pc&pwd_id={QUARK_SHARE_PWD_ID}&stoken={urllib.parse.quote(stoken)}"
                f"&pdir_fid={urllib.parse.quote(str(pdir_fid))}&force=0&_page=1&_size=50"
            )
            req = urllib.request.Request(detail_url, headers=headers)
            with urllib.request.urlopen(req, timeout=5) as r2:
                d2 = json.loads(r2.read().decode("utf-8"))
            items = (d2.get("data") or {}).get("list") or []
            for item in items:
                if item.get("dir") and depth < 2 and item.get("fid"):
                    scan_dir(item["fid"], depth + 1)
                    continue
                fname = str(item.get("file_name") or "").strip()
                m = pat.search(fname)
                if not m:
                    continue
                ver_num, ext = m.group(1), "." + m.group(2).lower()
                if ext != target_ext:
                    continue
                ver_tag = f"v{ver_num}"
                ver_tuple = _parse_semver(ver_tag)
                if best is None or ver_tuple > best["ver_tuple"]:
                    best = {
                        "version": ver_tag,
                        "ver_tuple": ver_tuple,
                        "file_name": fname,
                        "file_size": int(item.get("size") or 0),
                    }

        scan_dir("0", 0)
        return best
    except Exception:
        return None


def _check_github_grab_release(target_ext: str) -> dict | None:
    """向 GitHub Releases API 检索最新抢票专版 (*-grab) 及详细更新日志与备选直链"""
    import urllib.request
    try:
        url = f"https://api.github.com/repos/{GITHUB_REPO}/releases?per_page=10"
        req = urllib.request.Request(url, headers={
            "User-Agent": "Clairline-Desktop",
            "Accept": "application/vnd.github+json",
        })
        with urllib.request.urlopen(req, timeout=4) as resp:
            releases = json.loads(resp.read().decode("utf-8"))
        if not isinstance(releases, list):
            return None

        best = None
        for rel in releases:
            if not isinstance(rel, dict) or rel.get("draft"):
                continue
            tag = str(rel.get("tag_name") or "").strip()
            if not tag:
                continue
            # 抢票桌面版优先匹配 -grab 后缀，其次兼容普通 v* 版本
            is_grab = "-grab" in tag.lower()
            ver_tuple = _parse_semver(tag)
            score = (1 if is_grab else 0, ver_tuple)
            if best is None or score > best["score"]:
                dl_url = rel.get("html_url") or f"https://github.com/{GITHUB_REPO}/releases"
                for asset in rel.get("assets") or []:
                    name = str(asset.get("name") or "").lower()
                    if name.endswith(target_ext) and "-v" in name:
                        dl_url = asset.get("browser_download_url") or dl_url
                        break
                else:
                    for asset in rel.get("assets") or []:
                        name = str(asset.get("name") or "").lower()
                        if name.endswith(target_ext):
                            dl_url = asset.get("browser_download_url") or dl_url
                            break
                best = {
                    "score": score,
                    "version": tag,
                    "ver_tuple": ver_tuple,
                    "release_name": rel.get("name") or tag,
                    "release_notes": rel.get("body") or "",
                    "page_url": rel.get("html_url") or f"https://github.com/{GITHUB_REPO}/releases",
                    "download_url": dl_url,
                }
        return best
    except Exception:
        return None


def check_github_update():
    """
    抢票桌面版双源智能检查更新：
    1. 主源（国内高速首选）：自动扫描夸克网盘公开分享目录中的最新安装包（支持按 Win/Mac 自动识别 .exe/.dmg）；
    2. 辅源（详情补充/兜底）：检索 GitHub Releases 最新 *-grab 版本，补充详细更新日志与 GitHub 备选直链。
    """
    is_mac = sys.platform == "darwin"
    target_ext = ".dmg" if is_mac else ".exe"
    platform_label = "macOS (Apple Silicon)" if is_mac else "Windows (x64)"
    curr_v = _parse_semver(APP_VERSION)

    quark_info = _check_quark_share_update(target_ext)
    gh_info = _check_github_grab_release(target_ext)

    if not quark_info and not gh_info:
        return {
            "ok": True,
            "current_version": APP_VERSION,
            "latest_version": APP_VERSION,
            "has_update": False,
            "platform": "macos" if is_mac else "windows",
            "platform_label": platform_label,
            "source": "offline",
            "release_name": f"长龙畅飞助手 · 抢票专版 {APP_VERSION}",
            "release_notes": "当前网络暂未连接上更新源（夸克网盘 / GitHub），请稍后重试或手动前往网盘查看。",
            "quark_url": QUARK_SHARE_URL,
            "page_url": f"https://github.com/{GITHUB_REPO}/releases",
            "download_url": QUARK_SHARE_URL,
        }

    # 融合双源：谁版本号高以谁为准；版本一致时夸克作高速下载主源 + GitHub 补充更新日志
    q_ver = quark_info["ver_tuple"] if quark_info else [0]
    g_ver = gh_info["ver_tuple"] if gh_info else [0]

    if quark_info and q_ver >= g_ver:
        latest_ver = quark_info["version"]
        latest_tuple = q_ver
        source = "quark+github" if (gh_info and q_ver == g_ver) else "quark"
        notes = (
            gh_info["release_notes"]
            if (gh_info and q_ver == g_ver and gh_info.get("release_notes"))
            else f"检测到夸克网盘已发布新版安装包：{quark_info['file_name']}（国内网盘高速直达，下载覆盖即可，历史账号与配置自动保留）。"
        )
        rel_name = (
            gh_info["release_name"]
            if (gh_info and q_ver == g_ver and gh_info.get("release_name"))
            else f"长龙畅飞助手 · 极速抢票专版 {latest_ver}"
        )
        page_url = (gh_info["page_url"] if gh_info else f"https://github.com/{GITHUB_REPO}/releases")
        gh_dl_url = (gh_info["download_url"] if (gh_info and q_ver == g_ver) else page_url)
    else:
        latest_ver = gh_info["version"]
        latest_tuple = g_ver
        source = "github"
        notes = gh_info.get("release_notes") or ""
        rel_name = gh_info.get("release_name") or f"长龙畅飞助手 · 极速抢票专版 {latest_ver}"
        page_url = gh_info.get("page_url") or f"https://github.com/{GITHUB_REPO}/releases"
        gh_dl_url = gh_info.get("download_url") or page_url

    has_update = latest_tuple > curr_v

    return {
        "ok": True,
        "current_version": APP_VERSION,
        "latest_version": latest_ver,
        "has_update": has_update,
        "platform": "macos" if is_mac else "windows",
        "platform_label": platform_label,
        "source": source,
        "quark_file_name": quark_info["file_name"] if quark_info else "",
        "release_name": rel_name,
        "release_notes": notes,
        "quark_url": QUARK_SHARE_URL,
        "page_url": page_url,
        "download_url": QUARK_SHARE_URL,
        "github_download_url": gh_dl_url,
    }


class AppHandler(http.server.SimpleHTTPRequestHandler):
    def __init__(self, *args, **kwargs):
        # 优先分发 Vite 构建生成的现代单页应用产物 (dist)
        target_dir = DIST_DIR if DIST_DIR.exists() else FRONTEND_DIR
        super().__init__(*args, directory=str(target_dir), **kwargs)

    def handle_one_request(self):
        try:
            return super().handle_one_request()
        except Exception:
            import traceback
            traceback.print_exc()
            try:
                self.send_error(500, "Internal Server Error")
            except Exception:
                pass
            if sys.stdout and hasattr(sys.stdout, "flush"):
                try: sys.stdout.flush()
                except Exception: pass

    def address_string(self):
        try:
            return self.client_address[0]
        except Exception:
            return "127.0.0.1"

    def log_message(self, format, *args):
        try:
            msg = format % args
        except Exception:
            msg = " ".join(str(a) for a in args) if args else format
        # 静音高频的心跳状态轮询日志，避免控制台刷屏打扰用户
        if "/api/patrol/status" in msg or "/api/status" in msg:
            return
        if sys.stdout and hasattr(sys.stdout, "write"):
            try:
                sys.stdout.write(f"[{datetime.now().strftime('%H:%M:%S')}] {msg}\n")
                if hasattr(sys.stdout, "flush"):
                    sys.stdout.flush()
            except Exception:
                pass

    def end_headers(self):
        self.send_header("Access-Control-Allow-Origin", "*")
        self.send_header("Access-Control-Allow-Methods", "GET, POST, DELETE, OPTIONS")
        self.send_header("Access-Control-Allow-Headers", "Content-Type")
        super().end_headers()

    def do_OPTIONS(self):
        self.send_response(204)
        self.end_headers()

    def send_json(self, data: dict, status: int = 200, extra_headers: dict = None):
        body = json.dumps(data, ensure_ascii=False).encode("utf-8")
        self.send_response(status)
        self.send_header("Content-Type", "application/json; charset=utf-8")
        self.send_header("Content-Length", str(len(body)))
        if extra_headers and isinstance(extra_headers, dict):
            for hk, hv in extra_headers.items():
                self.send_header(hk, hv)
        self.end_headers()
        self.wfile.write(body)

    def do_GET(self):
        parsed = urllib.parse.urlparse(self.path)
        path = parsed.path
        qs = urllib.parse.parse_qs(parsed.query)

        # ----------------------------- API 路由
        if path == "/api/status":
            self.send_json({
                "ok": True,
                "serverTime": datetime.now().strftime("%Y-%m-%d %H:%M:%S"),
                "hasCredentials": bool(client.headers),
                "lastSyncTime": scheduler.last_sync_time or "未开始",
                "lastSyncStatus": scheduler.last_sync_status,
                "intervalSeconds": scheduler.interval,
                "taskCount": len(scheduler.tasks)
            })
            return

        elif path == "/api/flights":
            # 兼容中文城市名与三字码 (如 杭州 / HGH)
            raw_from = qs.get("from", [""])[0]
            raw_to = qs.get("to", [""])[0]
            date_str = qs.get("date", [""])[0] or datetime.now().strftime("%Y-%m-%d")
            force_refresh = qs.get("refresh", ["0"])[0] in ("1", "true", "True") or qs.get("force", ["0"])[0] in ("1", "true", "True")

            frm = db.normalize_city(raw_from)
            to = db.normalize_city(raw_to)
            from_code = db.normalize_iata(raw_from)
            to_code = db.normalize_iata(raw_to)

            if not frm or not to:
                self.send_json({"ok": False, "error": "缺少 from 或 to 参数"}, 400)
                return

            # 用户核心诉求：存储不存 localStorage 存数据库！优先从数据库读取已查验的记录
            if not force_refresh:
                try:
                    saved_flights = db.get_saved_flight_details(frm, to, date_str)
                    if saved_flights:
                        self.send_json({
                            "ok": True, 
                            "from": frm, 
                            "to": to, 
                            "fromCode": from_code,
                            "toCode": to_code,
                            "date": date_str, 
                            "flights": saved_flights,
                            "count": len(saved_flights),
                            "fromDb": True,
                            "queryTime": saved_flights[0].get("queryTime", ""),
                            "savedToDb": True
                        })
                        return
                except Exception as ex:
                    print(f"⚠️ 读取数据库查验记录提示: {ex}")

            # 2. 若库中无记录，或用户点击强制刷新 (需要实时调用长龙官方接口查验最新具体余票)
            # 安全核心：必须登录后才可以使用自己的 Token 查验！严禁用管理员/后台 Token 兜底给匿名游客查验！
            user, token = get_current_user_from_request(self)
            if not user or not (user.get("token") or user.get("cookie")):
                self.send_json({
                    "ok": False,
                    "needLogin": True,
                    "error": "实时查验具体机位余票需要登录长龙航空会员账号，请先登录！(数据库暂无该日历史快照)"
                }, 401)
                return

            user_client = create_user_client(user)
            if not user_client or not user_client.headers:
                self.send_json({
                    "ok": False,
                    "needLogin": True,
                    "error": "当前账号登录凭据已失效，请重新获取验证码登录！"
                }, 401)
                return

            try:
                flights = user_client.search_flights(from_code, to_code, date_str)
                # 异步预热乘机人档案缓存，使接下来用户手动点击【锁单占座】也能 0.2s 单请求直锁！
                threading.Thread(
                    target=lambda: user_client.preload_card_and_passenger(force=False),
                    daemon=True,
                ).start()
                now_str = auto_patrol.now_bjt().strftime("%Y-%m-%d %H:%M:%S")
                # 核心功能：每次查验结果自动持久化落库 (公共共享)
                try:
                    db.save_seat_query_result(frm, to, date_str, flights)
                except Exception as ex:
                    print(f"⚠️ 查验记录落库提示: {ex}")

                self.send_json({
                    "ok": True, 
                    "from": frm, 
                    "to": to, 
                    "fromCode": from_code,
                    "toCode": to_code,
                    "date": date_str, 
                    "flights": flights,
                    "count": len(flights),
                    "fromDb": False,
                    "queryTime": now_str,
                    "savedToDb": True
                })
            except Exception as e:
                print(f"[!] API Error: {e}"); self.send_json({"ok": False, "error": "服务处理异常，请稍后重试！"}, 500)
            return

        elif path == "/api/seat-cache":
            # 从数据库读取已持久化的查验记录缓存 (支持单航线或全库拉取)
            raw_from = qs.get("from", [""])[0]
            raw_to = qs.get("to", [""])[0]
            frm = db.normalize_city(raw_from)
            to = db.normalize_city(raw_to)
            if frm and to:
                records = db.get_seat_queries_for_route(frm, to)
                self.send_json({
                    "ok": True, 
                    "from": frm, 
                    "to": to, 
                    "fromCode": db.normalize_iata(raw_from),
                    "toCode": db.normalize_iata(raw_to),
                    "cache": records
                })
            else:
                all_records = db.get_all_seat_cache()
                self.send_json({"ok": True, "cache": all_records})
            return

        elif path == "/api/calendar":
            # 用户核心需求：接口返回时候 这些如 14、21号没票的彻底不用返回，只返回纯净有票出行日
            raw_from = qs.get("from", [""])[0]
            raw_to = qs.get("to", [""])[0]
            force_refresh = qs.get("refresh", ["0"])[0] in ("1", "true", "True")

            frm = db.normalize_city(raw_from)
            to = db.normalize_city(raw_to)
            from_code = db.normalize_iata(raw_from)
            to_code = db.normalize_iata(raw_to)

            if not frm or not to:
                self.send_json({"ok": False, "error": "缺少 from 或 to 参数"}, 400)
                return

            # 用户新需求：支持单条航线点击即刻向长龙官方刷新最新可兑日历
            if force_refresh:
                user, token = get_current_user_from_request(self)
                user_client = create_user_client(user) if user else None
                if not user_client or not user_client.headers:
                    self.send_json({
                        "ok": False,
                        "needLogin": True,
                        "error": "实时向长龙官方刷新航线日历需要登录会员账号，请先在右上角使用【手机验证码登录】！"
                    }, 401)
                    return
                try:
                    cal = user_client.get_calendar(from_code, to_code)
                    db.save_route_calendar(frm, to, cal)
                except Exception as ex:
                    err_msg = str(ex)
                    if "100001" in err_msg or "未登录" in err_msg or "未登入" in err_msg or "凭据已过期" in err_msg:
                        mark_auth_expired()
                        self.send_json({"ok": False, "error": "长龙会员登录凭据已过期 (100001)，请重新登录", "needLogin": True}, 401)
                    elif "频率保护" in err_msg or "403" in err_msg or "429" in err_msg:
                        self.send_json({"ok": False, "error": "请求过快触发长龙网关临时限流保护，账号未掉线，请稍等30~60秒后再试"}, 429)
                    else:
                        self.send_json({"ok": False, "error": f"长龙接口请求异常: {err_msg}"}, 500)
                    return

            # 从公共数据库读取纯净有效放票日 (无需任何会员登录，纯粹大盘共享)
            dates = db.get_available_dates(frm, to)

            self.send_json({
                "ok": True, 
                "from": frm, 
                "to": to, 
                "fromCode": from_code,
                "toCode": to_code,
                "availableDates": dates,  # 仅包含有票出行日，无票日已被数据库严格过滤
                "count": len(dates),
                "refreshed": force_refresh
            })
            return

        elif path == "/api/destinations":
            frm = qs.get("from", ["HGH"])[0]
            try:
                dests = client.get_official_destinations(frm)
                self.send_json({"ok": True, "from": frm, "destinations": dests, "count": len(dests)})
            except Exception as e:
                print(f"[!] API Error: {e}"); self.send_json({"ok": False, "error": "服务处理异常，请稍后重试！"}, 500)
            return

        elif path in ("/api/monitor/tasks", "/api/monitor/history"):
            user, _ = get_current_user_from_request(self)
            if not user or not user.get("token"):
                self.send_json({"ok": False, "error": "请先登录会员账号后查看监控任务！", "needLogin": True}, 401)
                return
            if path == "/api/monitor/tasks":
                self.send_json({
                    "ok": True,
                    "tasks": scheduler.tasks,
                    "lastSyncTime": scheduler.last_sync_time,
                    "lastSyncStatus": scheduler.last_sync_status
                })
            else:
                self.send_json({"ok": True, "history": scheduler.history})
            return

        elif path == "/api/patrol/hot-routes":
            user, _ = get_current_user_from_request(self)
            if not user or not user.get("token"):
                self.send_json({"ok": False, "error": "请先登录会员账号后查看重点航线！", "needLogin": True}, 401)
                return
            user_id = user.get("user_id") if user else "default"
            routes = db.get_patrol_routes_detailed(user_id=user_id)
            cfg = db.get_patrol_config()
            interval = int(cfg.get("hot_interval_minutes", "25"))
            self.send_json({"ok": True, "routes": routes, "count": len(routes), "interval": interval})
            return

        elif path == "/api/patrol/status":
            self.send_json({
                "ok": True,
                "state": auto_patrol.PATROL_STATE,
                "sniper": auto_patrol.SNIPER_STATE,
            })
            return

        elif path == "/api/patrol/webhook":
            user, _ = get_current_user_from_request(self)
            if not user or not user.get("token"):
                self.send_json({"ok": False, "error": "请先登录会员账号后查看 Webhook 配置！", "needLogin": True}, 401)
                return
            self.send_json({"ok": True, "webhook": db.get_webhook_config()})
            return

        elif path == "/api/order/pay-info":
            user, _ = get_current_user_from_request(self)
            qs = urllib.parse.parse_qs(parsed.query)
            order_id = qs.get("orderId", [""])[0]
            if not order_id:
                self.send_json({"ok": False, "error": "缺少 orderId 参数"}, 400)
                return
            user_client = create_user_client(user) or client
            pay_info = user_client.get_order_pay_info(order_id)
            self.send_json({"ok": True, "payInfo": pay_info})
            return

        elif path == "/api/order/list":
            user, _ = get_current_user_from_request(self)
            user_id = user.get("user_id") if user else "default"
            orders = db.get_recent_orders(limit=30, user_id=user_id)
            self.send_json({"ok": True, "orders": orders, "count": len(orders)})
            return

        elif path == "/api/available-routes":
            # 用户核心需求：彻底由数据库动态返回大盘数据，替换前端原本读取静态 json 的方案
            dto = db.get_available_routes_dto()
            dto["seatCache"] = db.get_all_seat_cache()
            self.send_json(dto)
            return

        elif path == "/api/routes/manage":
            # 公开只读接口：所有人均可查看已收录航线、城市目录与收录规则
            kw = qs.get("q", [""])[0]
            routes = db.list_managed_routes(kw)
            custom_cnt = sum(1 for r in routes if r.get("source") == "custom")
            seed_cnt = len(routes) - custom_cnt
            cities = db.get_supported_cities_catalog()
            self.send_json({
                "ok": True,
                "total": len(routes),
                "customCount": custom_cnt,
                "seedCount": seed_cnt,
                "routes": routes,
                "cities": cities,
            })
            return

        elif path in ("/api/patrol/config", "/api/patrol/times", "/api/patrol/switches", "/api/patrol/logs"):
            user, _ = get_current_user_from_request(self)
            if not user or not user.get("token"):
                self.send_json({"ok": False, "error": "请先登录会员账号后查看巡检配置与流水！", "needLogin": True}, 401)
                return
            if path == "/api/patrol/config":
                configs = db.get_patrol_config()
                self.send_json({"ok": True, "config": configs})
            elif path == "/api/patrol/times":
                times = db.get_full_patrol_times()
                self.send_json({"ok": True, "times": times})
            elif path == "/api/patrol/switches":
                switches = db.get_patrol_switches()
                self.send_json({"ok": True, "switches": switches})
            elif path == "/api/patrol/logs":
                logs = db.get_recent_patrol_logs(50)
                self.send_json({"ok": True, "logs": logs, "count": len(logs)})
            return

        elif path == "/api/auth/status":
            user, token = get_current_user_from_request(self)
            status_data = get_auth_status(user, session_token=token)
            if user and user.get("token") and not status_data.get("is_expired"):
                try:
                    start_daily_first_patrol_if_needed(user)
                except Exception:
                    pass
            self.send_json(status_data)
            return

        elif path == "/api/system/check-update":
            update_info = check_github_update()
            self.send_json(update_info)
            return

        elif path == "/api/system/info":
            self.send_json({
                "ok": True,
                "github": f"https://github.com/{GITHUB_REPO}",
                "repo": GITHUB_REPO
            })
            return

        # 针对未匹配的 API 请求，直接返回标准 404 JSON，避免落入 SPA 静态 fallback
        if path.startswith("/api/"):
            self.send_json({"ok": False, "error": f"404 API Not Found: {path}"}, 404)
            return

        # ----------------------------- 静态资源分发 (支持 Vite 构建产物与 SPA 路由)
        self.serve_static(path)

    def serve_static(self, rel_path: str):
        target_dir = DIST_DIR if DIST_DIR.exists() else FRONTEND_DIR
        clean_rel = rel_path.lstrip("/").split("?")[0].split("#")[0]
        
        file_path = (target_dir / clean_rel).resolve()
        
        # 安全防御：防止目录穿越
        try:
            file_path.relative_to(target_dir.resolve())
        except ValueError:
            self.send_error(403, "Forbidden")
            return

        # 若请求的是根路径或文件不存在（SPA 路由），fallback 至 index.html
        if not clean_rel or not file_path.exists() or file_path.is_dir():
            file_path = target_dir / "index.html"

        if not file_path.exists():
            self.send_error(404, "index.html not found. Please build frontend first.")
            return

        mime_type, _ = mimetypes.guess_type(str(file_path))
        if not mime_type:
            if file_path.suffix == ".js": mime_type = "application/javascript"
            elif file_path.suffix == ".css": mime_type = "text/css"
            elif file_path.suffix == ".svg": mime_type = "image/svg+xml"
            elif file_path.suffix == ".html": mime_type = "text/html"
            else: mime_type = "application/octet-stream"

        if "text" in mime_type or mime_type in ("application/javascript", "application/json"):
            mime_type += "; charset=utf-8"

        try:
            with open(file_path, "rb") as f:
                content = f.read()
            self.send_response(200)
            self.send_header("Content-Type", mime_type)
            self.send_header("Content-Length", str(len(content)))
            self.end_headers()
            self.wfile.write(content)
        except Exception as e:
            self.log_message(f"Error serving {file_path}: {e}")

    def do_POST(self):
        parsed = urllib.parse.urlparse(self.path)
        path = parsed.path
        length = int(self.headers.get("Content-Length", 0))
        post_data = self.rfile.read(length) if length > 0 else b"{}"

        try:
            body = json.loads(post_data.decode("utf-8")) if post_data else {}
        except Exception:
            body = {}

        if path == "/api/monitor/tasks":
            user, _ = get_current_user_from_request(self)
            if not user or not user.get("token"):
                self.send_json({"ok": False, "error": "请先登录会员账号后管理监控任务！", "needLogin": True}, 401)
                return
            frm = body.get("from")
            to = body.get("to")
            date_str = body.get("date")
            if not frm or not to or not date_str:
                self.send_json({"ok": False, "error": "缺少 from、to 或 date 字段"}, 400)
                return
            new_task = scheduler.add_task(frm, to, date_str)
            self.send_json({"ok": True, "task": new_task})
            return

        elif path == "/api/monitor/sync":
            user, _ = get_current_user_from_request(self)
            if not user or not user.get("token"):
                self.send_json({"ok": False, "error": "请先登录会员账号后触发同步！", "needLogin": True}, 401)
                return
            # 立即触发一轮同步
            scheduler.sync_once()
            self.send_json({
                "ok": True,
                "message": "已完成即时同步",
                "lastSyncTime": scheduler.last_sync_time,
                "tasks": scheduler.tasks
            })
            return

        elif path == "/api/patrol/hot-routes":
            user, _ = get_current_user_from_request(self)
            if not user or not user.get("token"):
                self.send_json({"ok": False, "error": "请先登录会员账号后配置监控航线！", "needLogin": True}, 401)
                return
            user_id = user.get("user_id") if user else "default"
            routes = body.get("routes", [])
            interval = body.get("interval")
            if interval:
                try:
                    db.update_patrol_config({"hot_interval_minutes": str(int(interval))})
                except Exception:
                    pass
            count = db.set_patrol_routes(routes, user_id=user_id)
            detailed = db.get_patrol_routes_detailed(user_id=user_id)
            self.send_json({"ok": True, "routes": detailed, "count": count})
            return

        elif path == "/api/patrol/config":
            user, _ = get_current_user_from_request(self)
            if not user or not user.get("token"):
                self.send_json({"ok": False, "error": "请先登录会员账号后修改巡检规则！", "needLogin": True}, 401)
                return
            cfg = body.get("config", {})
            if isinstance(cfg, dict) and cfg:
                db.update_patrol_config(cfg)
                self.send_json({"ok": True, "message": "巡检规则已成功落库更新", "config": db.get_patrol_config()})
            else:
                self.send_json({"ok": False, "error": "config 必须为非空键值对对象"}, 400)
            return

        elif path == "/api/patrol/times":
            user, _ = get_current_user_from_request(self)
            if not user or not user.get("token"):
                self.send_json({"ok": False, "error": "请先登录会员账号后配置定时普查时间！", "needLogin": True}, 401)
                return
            times = body.get("times", [])
            if isinstance(times, list):
                saved = db.set_full_patrol_times(times)
                self.send_json({"ok": True, "times": saved})
            else:
                self.send_json({"ok": False, "error": "times 必须是数组"}, 400)
            return

        elif path == "/api/patrol/switches":
            user, _ = get_current_user_from_request(self)
            if not user or not user.get("token"):
                self.send_json({"ok": False, "error": "请先登录会员账号后修改定时开关！", "needLogin": True}, 401)
                return
            hot_enabled = body.get("hot_enabled")
            all_enabled = body.get("all_enabled")
            sec_enabled = body.get("sec_enabled")
            sec_interval = body.get("sec_interval")
            sec_release_time = body.get("sec_release_time")
            sec_night_pause = body.get("sec_night_pause")
            switches = db.set_patrol_switches(
                hot_enabled=hot_enabled,
                all_enabled=all_enabled,
                sec_enabled=sec_enabled,
                sec_interval=sec_interval,
                sec_release_time=sec_release_time,
                sec_night_pause=sec_night_pause,
            )
            self.send_json({"ok": True, "switches": switches})
            return

        elif path == "/api/patrol/webhook":
            user, _ = get_current_user_from_request(self)
            if not user or not user.get("token"):
                self.send_json({"ok": False, "error": "请先登录会员账号后保存 Webhook 配置！", "needLogin": True}, 401)
                return
            w_cfg = body.get("webhook") if isinstance(body.get("webhook"), dict) else body
            saved = db.save_webhook_config(w_cfg)
            self.send_json({"ok": True, "webhook": saved, "message": "Webhook 通知配置已保存"})
            return

        elif path == "/api/patrol/webhook/test":
            user, _ = get_current_user_from_request(self)
            if not user or not user.get("token"):
                self.send_json({"ok": False, "error": "请先登录会员账号后测试 Webhook！", "needLogin": True}, 401)
                return
            w_cfg = body.get("webhook") if isinstance(body.get("webhook"), dict) else body
            merged_cfg = db.get_webhook_config()
            if isinstance(w_cfg, dict):
                merged_cfg.update({k: v for k, v in w_cfg.items() if v is not None})
            now_str = datetime.now().strftime("%Y-%m-%d %H:%M:%S")
            test_res = webhook_notifier.dispatch_webhook(
                merged_cfg,
                title="🔔 [长龙畅飞助手] Webhook 连通性测试成功",
                lines=[
                    "**通知状态**：Webhook 通道配置验证通过",
                    f"**当前会员**：{user.get('user_name') or '长龙会员'}",
                    f"**测试时间**：{now_str}",
                    "**生效场景**：当秒级监控或重点巡检核验到余票并成功占座锁单后，将第一时间向此通道推送航班与付款提醒！",
                ],
                event="test",
                extra_data={"test": True, "timestamp": now_str},
                force=True,
            )
            self.send_json(test_res, 200 if test_res.get("ok") else 400)
            return

        elif path == "/api/patrol/trigger":
            user, token = get_current_user_from_request(self)
            if not user or not user.get("token"):
                self.send_json({
                    "ok": False,
                    "error": "未登录会员账号！全网普查与巡检需要登录长龙会员账号后方可操作，请先登录。",
                    "needLogin": True
                }, 401)
                return

            qs = urllib.parse.parse_qs(parsed.query)
            query_mode = qs.get("mode", [""])[0]
            mode = body.get("mode") or query_mode or "hot"
            if mode not in ["hot", "all"]:
                mode = "hot"
            if auto_patrol.PATROL_STATE.get("running"):
                current_mode = auto_patrol.PATROL_STATE.get("mode", "hot")
                self.send_json({
                    "ok": True, 
                    "already_running": True, 
                    "mode": current_mode,
                    "message": f"当前已有{'全网普查' if current_mode == 'all' else '热门巡检'}正在进行中，已自动连接实时进度！"
                }, 200)
                return
            
            # 使用当前登录用户的专属凭证创建客户端，绝不滥用全局默认 Token
            user_client = create_user_client(user)
            if not user_client or not user_client.headers:
                self.send_json({
                    "ok": False,
                    "error": "当前账号未检测到有效会员 Token，请点击右上角重新获取验证码登录！",
                    "needLogin": True
                }, 401)
                return

            # 启动前健康探针：同步检测登录态是否依然存活
            try:
                user_client.get_calendar("杭州", "深圳")
            except Exception as auth_err:
                err_text = str(auth_err)
                if "100001" in err_text or "未登录" in err_text or "未登入" in err_text or "凭据已过期" in err_text:
                    mark_auth_expired()
                    self.send_json({
                        "ok": False,
                        "error": "长龙会员登录凭据已失效，请在右上角使用【手机验证码登录】重新续期！",
                        "authExpired": True,
                        "needLogin": True
                    }, 401)
                    return
                elif "频率保护" in err_text or "403" in err_text or "429" in err_text:
                    self.send_json({
                        "ok": False,
                        "error": "触发长龙网关临时频率保护，账号登录态依然有效，请静候1分钟冷却后再试！"
                    }, 429)
                    return
                elif "scgtid" in err_text.lower() or not user_client.template.get("secCardGrantTid"):
                    self.send_json({
                        "ok": False,
                        "error": "已获取会员身份，但尚未获取到有效的长龙畅飞卡资产授权！"
                    }, 400)
                    return
                else:
                    self.send_json({"ok": False, "error": f"长龙接口提示: {err_text}"}, 400)
                    return

            auto_patrol.PATROL_STATE["running"] = True
            auto_patrol.PATROL_STATE["mode"] = mode
            auto_patrol.PATROL_STATE["total"] = len(auto_patrol.load_all_routes()) if mode == "all" else len(auto_patrol.load_hot_routes())
            auto_patrol.PATROL_STATE["completed"] = 0
            auto_patrol.PATROL_STATE["percent"] = 0
            auto_patrol.PATROL_STATE["status_text"] = "正在初始化巡检队列..."

            def patrol_worker():
                try:
                    auto_patrol.run_patrol_cycle(user_client, mode=mode)
                except Exception as ex:
                    print(f"⚠️ 手动巡检异常: {ex}")
                    auto_patrol.PATROL_STATE["running"] = False
                    auto_patrol.PATROL_STATE["status_text"] = f"巡检中断: {ex}"

            t = threading.Thread(target=patrol_worker, daemon=True)
            t.start()
            msg = "已成功启动全网全量普查 (约397条)，请查看实时进度" if mode == "all" else "已成功启动 Top 30 慢速拟人巡检 (耗时约2~3分钟)，请查看实时进度"
            self.send_json({"ok": True, "mode": mode, "message": msg})
            return

        elif path == "/api/order/create":
            user, _ = get_current_user_from_request(self)
            if not user or not user.get("token"):
                self.send_json({"ok": False, "error": "未登录会员账号！请先登录长龙航空会员", "needLogin": True}, 401)
                return
            user_client = create_user_client(user) or client
            flight = dict(body.get("flight") or body)
            if not flight.get("ticketPrice") and flight.get("redeemPrice"):
                flight["ticketPrice"] = flight["redeemPrice"]
            passenger = body.get("passenger")
            try:
                use_fast_lock = bool(flight.get("departureTimeISO") and flight.get("arriveTimeISO"))
                order_res = user_client.create_sec_card_order(flight, passenger=passenger, fast_lock=use_fast_lock)
                if order_res.get("ok"):
                    order_id = order_res["orderId"]
                    pay_info = user_client.get_order_pay_info(order_id)
                    order_res["payInfo"] = pay_info
                    now_str = datetime.now().strftime("%Y-%m-%d %H:%M:%S")
                    real_amt = order_res.get("totalAmount") or pay_info.get("totalAmount") or 456.0
                    order_record = {
                        "order_id": order_id,
                        "user_id": user.get("user_id", "default") if user else "default",
                        "from_city": order_res.get("fromCity", ""),
                        "to_city": order_res.get("toCity", ""),
                        "flight_date": str(order_res.get("departureTime", ""))[:10],
                        "flight_num": order_res.get("flightNum", ""),
                        "dep_time": flight.get("depTime", ""),
                        "arr_time": flight.get("arrTime", ""),
                        "passenger_name": order_res.get("passengerName", ""),
                        "amount": real_amt,
                        "status": "LOCKED_WAIT_PAY",
                        "pay_url": pay_info.get("wechat_url") or pay_info.get("alipay_url", ""),
                        "wechat_url": pay_info.get("wechat_url", ""),
                        "locked_at": now_str,
                        "source": "手动点击占座",
                    }
                    db.save_order_record(order_record)
                    threading.Thread(
                        target=webhook_notifier.notify_seat_locked,
                        args=(order_record,),
                        daemon=True,
                    ).start()
                self.send_json(order_res)
            except Exception as e:
                self.send_json({"ok": False, "error": str(e)}, 500)
            return

        elif path == "/api/order/cancel":
            user, _ = get_current_user_from_request(self)
            order_id = str(body.get("orderId") or "").strip()
            frm = str(body.get("from") or "").strip()
            to = str(body.get("to") or "").strip()
            if not order_id:
                self.send_json({"ok": False, "error": "缺少 orderId 参数"}, 400)
                return
            user_client = create_user_client(user) or client
            try:
                cancel_res = user_client.cancel_sec_card_order(order_id)
                if cancel_res.get("ok") and frm and to:
                    uid = user.get("user_id", "default") if user else "default"
                    db.update_patrol_route_grab_status(frm, to, grab_status="idle", order_id="", pay_url="", user_id=uid)
                self.send_json(cancel_res)
            except Exception as e:
                self.send_json({"ok": False, "error": str(e)}, 500)
            return

        elif path == "/api/order/reset-grab":
            user, _ = get_current_user_from_request(self)
            frm = body.get("from", "").strip()
            to = body.get("to", "").strip()
            route_id = body.get("routeId")
            target_date = body.get("targetDate")
            user_id = user.get("user_id", "default") if user else "default"
            if frm and to:
                db.update_patrol_route_grab_status(
                    frm, to, grab_status="idle", order_id="", pay_url="",
                    user_id=user_id, route_id=route_id, target_date=target_date,
                    last_check_info="已重置待命",
                )
                self.send_json({"ok": True, "message": f"已重置【{frm} ➔ {to}】的抢票状态为待命"})
            else:
                self.send_json({"ok": False, "error": "缺少 from / to 参数"}, 400)
            return

        elif path == "/api/routes/add":
            # 需登录会员凭据：实时调用长龙官方接口校验航线真实存在后才允许入库
            user, _ = get_current_user_from_request(self)
            if not user or not user.get("token"):
                self.send_json({"ok": False, "error": "添加航线需先登录长龙会员账号（用于实时向长龙官方验真该航线是否存在）！", "needLogin": True}, 401)
                return
            raw_from = str(body.get("fromCity") or body.get("from") or "").strip()
            raw_to = str(body.get("toCity") or body.get("to") or "").strip()
            raw_from_iata = str(body.get("fromIata") or "").strip().upper()
            raw_to_iata = str(body.get("toIata") or "").strip().upper()
            include_return = bool(body.get("includeReturn", False))

            if not raw_from or not raw_to:
                self.send_json({"ok": False, "error": "出发城市与目的城市不能为空"}, 400)
                return

            frm_city, frm_iata = db.resolve_city_iata(raw_from, raw_from_iata)
            to_city, to_iata = db.resolve_city_iata(raw_to, raw_to_iata)
            if not frm_iata or len(frm_iata) != 3:
                self.send_json({"ok": False, "error": f"未自动识别出发城市【{frm_city}】的机场三字码，请手动填写 3 位大写字母三字码（如 HGH）"}, 400)
                return
            if not to_iata or len(to_iata) != 3:
                self.send_json({"ok": False, "error": f"未自动识别目的城市【{to_city}】的机场三字码，请手动填写 3 位大写字母三字码（如 XMN）"}, 400)
                return
            if frm_city == to_city or frm_iata == to_iata:
                self.send_json({"ok": False, "error": "出发城市与目的城市不能相同"}, 400)
                return

            try:
                user_client = create_user_client(user)
                if not user_client:
                    self.send_json({"ok": False, "error": "当前登录凭据不可用，请重新登录长龙会员账号", "needLogin": True}, 401)
                    return

                v_go = user_client.verify_route_exists(frm_city, to_city, from_iata=frm_iata, to_iata=to_iata)
                if not v_go.get("exists"):
                    self.send_json({"ok": False, "error": v_go.get("error") or f"查询失败：长龙官方未查到【{frm_city} ➔ {to_city}】有效航线"}, 400)
                    return

                add_go = db.add_custom_flight_route(
                    frm_city, to_city, frm_iata, to_iata,
                    flights=v_go.get("flights") or [],
                    source="custom"
                )
                if v_go.get("calendarMap"):
                    db.save_route_calendar(frm_city, to_city, v_go["calendarMap"])

                added_routes = [{
                    "from": frm_city,
                    "to": to_city,
                    "fromIata": frm_iata,
                    "toIata": to_iata,
                    "availableDaysCount": len(v_go.get("availableDates") or []),
                    "activeDays": v_go.get("activeDays", 0),
                    "existed": add_go.get("existed", False),
                }]
                return_note = ""
                if include_return:
                    try:
                        v_ret = user_client.verify_route_exists(to_city, frm_city, from_iata=to_iata, to_iata=frm_iata)
                        if v_ret.get("exists"):
                            add_ret = db.add_custom_flight_route(
                                to_city, frm_city, to_iata, frm_iata,
                                flights=v_ret.get("flights") or [],
                                source="custom"
                            )
                            if v_ret.get("calendarMap"):
                                db.save_route_calendar(to_city, frm_city, v_ret["calendarMap"])
                            added_routes.append({
                                "from": to_city,
                                "to": frm_city,
                                "fromIata": to_iata,
                                "toIata": frm_iata,
                                "availableDaysCount": len(v_ret.get("availableDates") or []),
                                "activeDays": v_ret.get("activeDays", 0),
                                "existed": add_ret.get("existed", False),
                            })
                            return_note = f"；返程【{to_city} ➔ {frm_city}】亦已验真入库（{len(v_ret.get('availableDates') or [])} 天可兑）"
                        else:
                            return_note = f"；但返程【{to_city} ➔ {frm_city}】未查到长龙官方航线，未添加返程"
                    except Exception as re_ex:
                        return_note = f"；返程校验未通过({re_ex})"

                msg = f"校验通过！已收录【{frm_city}({frm_iata}) ➔ {to_city}({to_iata})】（近期 {len(v_go.get('availableDates') or [])} 天有票 / {v_go.get('activeDays', 0)} 天有排班）{return_note}"
                self.send_json({"ok": True, "message": msg, "added": added_routes})
            except Exception as e:
                err_msg = str(e)
                if "100001" in err_msg or "过期" in err_msg or "未登录" in err_msg:
                    self.send_json({"ok": False, "error": err_msg, "authExpired": True}, 401)
                else:
                    self.send_json({"ok": False, "error": f"长龙官方航线校验失败：{err_msg}"}, 400)
            return

        elif path == "/api/routes/delete":
            user, _ = get_current_user_from_request(self)
            if not user or not user.get("token"):
                self.send_json({"ok": False, "error": "删除航线需先登录长龙会员账号！", "needLogin": True}, 401)
                return
            frm = str(body.get("from") or body.get("fromCity") or "").strip()
            to = str(body.get("to") or body.get("toCity") or "").strip()
            if not frm or not to:
                self.send_json({"ok": False, "error": "缺少出发或目的城市参数"}, 400)
                return
            res = db.delete_flight_route(frm, to)
            self.send_json({
                "ok": True,
                "deleted": res.get("deleted", 0),
                "message": f"已删除航线【{frm} ➔ {to}】并同步清理对应日历缓存"
            })
            return

        elif path == "/api/auth/reset":
            user, token = get_current_user_from_request(self)
            res = reset_user_auth(user, token)
            client.check_and_reload()
            self.send_json(
                res, 
                200 if res.get("ok") else 500,
                extra_headers={"Set-Cookie": "clairline_token=; Path=/; Max-Age=0; HttpOnly; SameSite=Lax"}
            )
            return

        elif path == "/api/auth/send-code":
            mobile = str(body.get("mobile") or "").strip()
            check_param = str(body.get("checkParam") or "").strip()
            import re
            if not re.match(r"^1[3-9]\d{9}$", mobile):
                self.send_json({"ok": False, "error": "请输入合法的 11 位中国大陆手机号码！"}, 400)
                return
            from loongair_client import send_sms_verify_code
            res = send_sms_verify_code(mobile, check_param)
            self.send_json(res, 200 if res.get("ok") else 400)
            return

        elif path == "/api/auth/login-code":
            mobile = str(body.get("mobile") or "").strip()
            code = str(body.get("code") or "").strip()
            verify_id = str(body.get("verifyId") or "").strip()
            import re
            if not re.match(r"^1[3-9]\d{9}$", mobile):
                self.send_json({"ok": False, "error": "请输入合法的 11 位手机号码！"}, 400)
                return
            if not re.match(r"^\d{4,6}$", code):
                self.send_json({"ok": False, "error": "验证码格式不正确，请输入 4~6 位纯数字！"}, 400)
                return
            try:
                from loongair_client import login_by_mobile_code
                res = login_by_mobile_code(mobile, code, verify_id)
                if res.get("ok"):
                    clear_auth_expired()
                    client.check_and_reload()
                    new_token = res.get("token") or ""
                    extra = {}
                    if new_token:
                        extra["Set-Cookie"] = f"clairline_token={new_token}; Path=/; Max-Age=2592000; SameSite=Lax"

                    user_id = res.get("user", {}).get("user_id") or mobile
                    user_profile = db.get_user_profile(user_id) or res.get("user") or {}
                    if not user_profile.get("token") and res.get("user", {}).get("token"):
                        user_profile["token"] = res["user"]["token"]
                    if not user_profile.get("headers") and res.get("user", {}).get("headers"):
                        user_profile["headers"] = res["user"]["headers"]

                    triggered = start_daily_first_patrol_if_needed(user_profile)
                    if triggered:
                        res["daily_patrol_triggered"] = True
                        res["message"] = f"欢迎回来，{user_profile.get('user_name', '会员')}！您是今日首位登录会员，后台已自动开启今日全网全量普查与最新放票同步。"

                    self.send_json(res, 200, extra_headers=extra)
                    return
                self.send_json(res, 400)
            except Exception as e:
                import traceback
                traceback.print_exc()
                print(f"[!] Login Error: {e}"); self.send_json({"ok": False, "error": "登录服务异常，请稍后重试！"}, 500)
            return

        self.send_json({"ok": False, "error": f"404 Not Found: {path}"}, 404)

    def do_DELETE(self):
        parsed = urllib.parse.urlparse(self.path)
        path = parsed.path
        qs = urllib.parse.parse_qs(parsed.query)

        if path == "/api/monitor/tasks":
            user, _ = get_current_user_from_request(self)
            if not user or not user.get("token"):
                self.send_json({"ok": False, "error": "请先登录会员账号后操作！", "needLogin": True}, 401)
                return
            task_id = qs.get("id", [""])[0]
            if not task_id:
                self.send_json({"ok": False, "error": "缺少 id 参数"}, 400)
                return
            success = scheduler.remove_task(task_id)
            self.send_json({"ok": success})
            return

        elif path == "/api/routes/manage":
            user, _ = get_current_user_from_request(self)
            if not user or not user.get("token"):
                self.send_json({"ok": False, "error": "删除航线需先登录长龙会员账号！", "needLogin": True}, 401)
                return
            frm = qs.get("from", [""])[0].strip()
            to = qs.get("to", [""])[0].strip()
            if not frm or not to:
                self.send_json({"ok": False, "error": "缺少 from 或 to 参数"}, 400)
                return
            res = db.delete_flight_route(frm, to)
            self.send_json({"ok": True, "deleted": res.get("deleted", 0), "message": f"已删除航线【{frm} ➔ {to}】"})
            return

        self.send_json({"ok": False, "error": f"404 Not Found: {path}"}, 404)

def run():
    host = os.environ.get("CLAIRLINE_HOST", "0.0.0.0")
    port = int(os.environ.get("CLAIRLINE_PORT", PORT))
    auto_patrol.start_background_daemons(client)
    server = http.server.ThreadingHTTPServer((host, port), AppHandler)
    display_host = "localhost" if host == "0.0.0.0" else host
    print("\n=======================================================")
    print(f"✈️ 长龙航空畅飞卡前后端统一服务已启动 ({APP_VERSION})！")
    print(f"🌐 本地 Web 访问: http://{display_host}:{port}")
    print(f"📡 实时 API 就绪: http://{display_host}:{port}/api/status")
    print(f"⚡ 秒级航线监控与核验占座守护引擎: 已就绪 (按前端开关动态生效)")
    print("=======================================================\n")
    if sys.stdout and hasattr(sys.stdout, "flush"):
        try:
            sys.stdout.flush()
        except Exception:
            pass
    try:
        server.serve_forever()
    except KeyboardInterrupt:
        if scheduler.running:
            scheduler.stop()
        print("\n服务已平稳关闭。")

if __name__ == "__main__":
    run()
