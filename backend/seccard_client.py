#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
长龙航空 · 畅飞卡接口核心客户端模块
封装对 https://www.loongair.cn/webhandler.ashx 的调用
包含：余量查询、45天日历查询、官方可达航线反查
"""
from __future__ import annotations
import gzip, json, time, urllib.request, urllib.error
from datetime import datetime
from pathlib import Path
from urllib.parse import quote, unquote
import zipfile
import requests

API = "https://www.loongair.cn/webhandler.ashx"
BACKEND_DIR = Path(__file__).resolve().parent
PROJECT_DIR = BACKEND_DIR.parent

# 全局复用 HTTP Keep-Alive 连接池 + 畅飞卡乘机人档案内存预缓存 (减少频繁新建TLS握手与锁单前置RTT)
_SHARED_HTTP_SESSION = requests.Session()
_SHARED_HTTP_SESSION.proxies = {"http": None, "https": None}
_CARD_PASSENGER_CACHE: dict[str, dict] = {}


class WafRateLimitError(RuntimeError):
    """长龙网关 / 易盾 WAF / 业务查询次数超限拦截异常 (非账号退登，需自动冷却退避而非踢出登录)"""
    def __init__(self, message: str, cooldown_seconds: int = 0):
        super().__init__(message)
        self.cooldown_seconds = int(cooldown_seconds or 0)

CITY_IATA = {
 '阿勒泰':'AAT','阿拉尔':'ACF','阿克苏':'AKU','巴中':'BZX','广州':'CAN','郑州':'CGO',
 '长春':'CGQ','重庆':'CKG','长沙':'CSX','成都天府':'TFU','成都双流':'CTU','大连':'DLC','东营':'DOY',
 '张家界':'DYG','达州':'DZH','恩施':'ENH','海口':'HAK','邯郸':'HDG','呼和浩特':'HET',
 '杭州':'HGH','海拉尔':'HLD','衡阳':'HNY','哈尔滨':'HRB','菏泽':'HZA','银川':'INC',
 '西双版纳':'JHG','泉州':'JJN','嘉兴':'JNH','鸡西':'JXA','喀什':'KHG','昆明':'KMG',
 '赣州':'KOW','克拉玛依':'KRY','贵阳':'KWE','兰州':'LHW','丽江':'LJG','芒市':'LUM',
 '临沂':'LYI','泸州':'LZO','宁波':'NGB','北京':'PEK','北京大兴':'PKX','上海':'PVG','上海虹桥':'SHA','沈阳':'SHE',
 '荆州':'SHS','三亚':'SYX','深圳':'SZX','青岛':'TAO','通化':'TNH','图木舒克':'TWC',
 '太原':'TYN','乌鲁木齐':'URC','潍坊':'WEF','威海':'WEH','茅台':'WMT','温州':'WNZ',
 '武汉':'WUH','无锡':'WUX','襄阳':'XFN','西安':'XIY','西宁':'XNN','徐州':'XUZ',
 '烟台':'YNT','珠海':'ZUH','遵义':'ZYI','包头':'BAV','南京':'NKG','南宁':'NNG',
 '常州':'CZX','柳州':'LZH','济南':'TNA','福州':'FOC','赤峰':'CIF',
}
IATA_CITY = {v: k for k, v in CITY_IATA.items()}

def _split(raw: bytes):
    p = raw.split(b"\r\n\r\n", 1)
    return p[0].decode("utf-8", "replace"), (p[1] if len(p) > 1 else b"")

def _dechunk(b: bytes) -> bytes:
    out = bytearray(); i = 0
    while True:
        j = b.find(b"\r\n", i)
        if j < 0: break
        try: size = int(b[i:j].split(b";")[0].strip(), 16)
        except Exception: break
        if size == 0: break
        out += b[j+2:j+2+size]; i = j+2+size+2
    return bytes(out)

def _resp_json_from(raw: bytes):
    head, b = _split(raw)
    if "chunked" in head.lower(): b = _dechunk(b)
    if b[:2] == b"\x1f\x8b": b = gzip.decompress(b)
    return json.loads(b.decode("utf-8", "replace"))

class SecCardClient:
    def __init__(self, saz_path: Path | None = None):
        self.explicit_saz_path = saz_path
        self.saz_path = saz_path
        self.last_mtime = 0
        self.headers: dict = {}
        self.template: dict = {}
        self.demo: dict = {}
        self._explicit_profile_bound: bool = False
        self.http_session: requests.Session = _SHARED_HTTP_SESSION
        self.check_and_reload(force=True)

    def detect_saz_path(self) -> Path | None:
        if self.explicit_saz_path and self.explicit_saz_path.exists():
            return self.explicit_saz_path
        candidates = [
            BACKEND_DIR / "data" / "cl.saz",
            BACKEND_DIR / "data" / "changlong.saz",
            PROJECT_DIR / "cl.saz",
            PROJECT_DIR / "changlong.saz",
            Path.home() / "Desktop" / "cl.saz",
            Path.home() / "Desktop" / "changlong.saz"
        ]
        for c in candidates:
            if c.exists():
                return c
        return None

    def detect_credentials_source(self) -> tuple[str, Path] | None:
        """优先检测 credentials.json（mitmproxy 自动嗅探生成），其次检测 cl.saz"""
        try:
            import db
            db_data_dir = getattr(db, "DATA_DIR", None)
        except Exception:
            db_data_dir = None

        candidates = []
        if db_data_dir:
            candidates.append(db_data_dir / "credentials.json")
        candidates.append(BACKEND_DIR / "data" / "credentials.json")
        candidates.append(PROJECT_DIR / "credentials.json")

        for c in candidates:
            if c.exists():
                return ("json", c)

        saz = self.detect_saz_path()
        if saz:
            return ("saz", saz)
        return None

    def load_from_profile(self, prof: dict | None, explicit: bool = False):
        """
        根据指定用户的专属 profile 载入会员凭证与畅飞卡模板 (多用户完全隔离)
        """
        self._explicit_profile_bound = explicit
        self.user_profile = prof or {}
        if not prof or not isinstance(prof, dict):
            self.headers = {}
            self.template = {}
            return

        token = prof.get("token") or ""
        cookie = prof.get("cookie") or ""
        if not token and not cookie:
            self.headers = {}
            self.template = {}
            return

        custom_headers = prof.get("headers") or {}
        is_app = True
        if custom_headers and isinstance(custom_headers, dict):
            ua = str(custom_headers.get("User-Agent") or custom_headers.get("user-agent") or "")
            if "micromessenger" in ua.lower() or "servicewechat" in str(custom_headers.get("Referer") or ""):
                is_app = False

        if custom_headers and isinstance(custom_headers, dict) and len(custom_headers) >= 3:
            self.headers = dict(custom_headers)
            if is_app:
                # 对齐官方 iOS App 5.1.2/1.0.256：App 通道仅靠 Cookie SESSION 鉴权，Authorization 必须置空
                # 否则长龙网关易误判为微信/H5 渠道而在下单时返回 100005（请先进行微信认证）
                self.headers["Authorization"] = ""
                self.headers.pop("authorization", None)
                self.headers["AppVersion"] = "5.1.2"
                self.headers["SubVersion"] = "1.0.256"
            elif token and "Authorization" not in self.headers:
                self.headers["Authorization"] = token
            if token and "Cookie" not in self.headers:
                self.headers["Cookie"] = f"SESSION={token}"
        else:
            self.headers = {
                "Host": "www.loongair.cn",
                "Accept": "*/*",
                "AppVersion": "5.1.2",
                "SubVersion": "1.0.256",
                "Accept-Language": "zh-CN,zh-Hans;q=0.9",
                "User-Agent": "Mozilla/5.0 (iPhone; CPU iPhone OS 18_7 like Mac OS X) AppleWebKit/605.1.15 (KHTML, like Gecko) Mobile/15E148 Provider/finogeeks (iPhone; miniprogram; FinChat; runtimeSdkVersion/2.51.11)",
                "Content-Type": "application/x-www-form-urlencoded; charset=UTF-8",
                "Cookie": f"SESSION={token}" if token else cookie,
                "Authorization": ""
            }

        channel_id = 8 if is_app else 76

        template = dict(prof.get("template") or {})
        if prof.get("sec_card_grant_tid"):
            template["secCardGrantTid"] = str(prof["sec_card_grant_tid"])
        if prof.get("encrypted_user_id"):
            template["encryptedUserId"] = str(prof["encrypted_user_id"])
        if prof.get("cert_number"):
            template["certNumber"] = str(prof["cert_number"])
        if prof.get("mobile"):
            template["mobile"] = str(prof["mobile"])
        template.setdefault("disabilityIDType", 1)
        template.setdefault("ifNonCompany", False)
        template.setdefault("tripType", 1)
        template.setdefault("directionType", "")
        template.setdefault("bookingScenario", 1)
        template["SaleChannel"] = channel_id
        template["saleChannel"] = channel_id
        template.setdefault("language", "zh-cn")
        self.template = template

    def check_and_reload(self, force: bool = False):
        """
        从数据库载入会员凭据 (若原绑定账号已退出清空，自动无缝切换至最新活跃登录账号)
        """
        if self._explicit_profile_bound and self.headers and not force:
            return
        try:
            import db
            uid = (getattr(self, "user_profile", None) or {}).get("user_id")
            prof = db.get_user_profile(uid) if uid else None
            if not prof or not (prof.get("token") or prof.get("cookie")):
                if not self._explicit_profile_bound:
                    prof = db.get_any_active_user_profile() or db.get_user_profile('default')
            if prof or force or not self.headers:
                self.load_from_profile(prof, explicit=self._explicit_profile_bound)
        except Exception as e:
            print(f"[!] 加载会员凭据异常: {e}")
            self.headers = {}
            self.template = {}

    def load_from_json(self, json_path: Path):
        try:
            with open(json_path, "r", encoding="utf-8") as f:
                data = json.load(f)

            # 凭据有效性统一交由长龙服务端真实 100001/403 探针判定，不再盲目跨天本地清空
            up_time = data.get("update_time", "")

            headers = data.get("headers", {})
            params = data.get("search_template") or data.get("template", {})
            if headers:
                keep = ("Authorization", "NESign", "Cookie", "X-App-Version", "User-Agent", "Referer", "xweb_xhr", "Accept", "Accept-Encoding", "Accept-Language")
                lower_map = {k.lower(): v for k, v in headers.items()}
                self.headers = {}
                for k in keep:
                    if k in headers:
                        self.headers[k] = headers[k]
                    elif k.lower() in lower_map:
                        self.headers[k] = lower_map[k.lower()]
                
                prof = data.get("profile", {})
                if not prof:
                    try:
                        import db
                        prof = db.get_any_active_user_profile() or db.get_user_profile('default') or {}
                    except Exception:
                        prof = {}

                # 核心机制：自动从会员档案中绑定 secCardGrantTid 与身份字段
                for k_param, k_prof in [
                    ("secCardGrantTid", "sec_card_grant_tid"),
                    ("encryptedUserId", "encrypted_user_id"),
                    ("certNumber", "cert_number"),
                    ("mobile", "mobile")
                ]:
                    if not params.get(k_param) and prof.get(k_prof):
                        params[k_param] = prof[k_prof]

                # 若缺少 encryptedUserId（如仅浏览了日历），从历史 saz 模板继承永久身份字段
                if not params.get("encryptedUserId") or not params.get("secCardGrantTid"):
                    saz_cand = self.detect_saz_path()
                    if saz_cand and saz_cand.exists():
                        try:
                            z = zipfile.ZipFile(saz_cand)
                            for n in z.namelist():
                                if n.endswith("_c.txt") and "secCardSearchFlights" in z.read(n).decode("utf-8", "ignore"):
                                    raw = z.read(n)
                                    head, body = _split(raw)
                                    btxt = body.decode("utf-8", "replace")
                                    pj = json.loads(unquote(btxt[len("paras="):]))
                                    saz_p = json.loads(pj["Parameters"])
                                    for k in ("certNumber", "encryptedUserId", "secCardGrantTid", "disabilityIDType", "bookingScenario"):
                                        if k in saz_p and k not in params:
                                            params[k] = saz_p[k]
                                    break
                        except Exception:
                            pass
                self.template = params
                print(f"[{datetime.now().strftime('%H:%M:%S')}] 🔑 成功装载最新登录凭据 (来自 credentials.json，抓取于: {data.get('update_time', '未知')})")
        except Exception as e:
            print(f"⚠️ 解析 credentials.json 失败: {e}")

    def load_credentials(self):
        if not self.saz_path or not self.saz_path.exists():
            print("⚠️ 未找到 cl.saz 或 changlong.saz 文件，请将抓包文件放入 backend/data/ 目录下")
            return
        z = zipfile.ZipFile(self.saz_path)
        names = sorted(n for n in z.namelist() if n.endswith("_c.txt"))
        headers = params = None
        for n in names:
            raw = z.read(n)
            head, body = _split(raw)
            if "webhandler" not in head.split("\r\n")[0]: continue
            btxt = body.decode("utf-8", "replace")
            if not btxt.startswith("paras="): continue
            try: pj = json.loads(unquote(btxt[len("paras="):]))
            except Exception: continue
            method = pj.get("MethodName", "")
            sname = n.replace("_c.txt", "_s.txt")
            if method == "secCardSearchFlights":
                cur_headers = {}
                for ln in head.split("\r\n")[1:]:
                    if ":" in ln:
                        k, v = ln.split(":", 1); cur_headers[k.strip()] = v.strip()
                # 优先提取含有有效 Authorization 的最新会话 (支持多次覆盖)
                if cur_headers.get("Authorization"):
                    headers = cur_headers
                    params = json.loads(pj["Parameters"])
                if sname in z.namelist(): self.demo["flights"] = _resp_json_from(z.read(sname))
            if method == "getSecCardRedeemedCalendar" and sname in z.namelist():
                try: self.demo["calendar"] = _resp_json_from(z.read(sname))
                except Exception: pass
        if headers and params:
            # 关键：必须保留 Accept-Encoding，长龙 WAF 靠此识别合法请求，并在响应时 gzip 解压
            keep = ("Authorization", "NESign", "Cookie", "X-App-Version", "User-Agent", "Referer", "xweb_xhr", "Accept", "Accept-Encoding", "Accept-Language")
            self.headers = {k: headers[k] for k in keep if k in headers}
            self.template = params
            print(f"[{datetime.now().strftime('%H:%M:%S')}] 🔑 成功装载最新登录凭据 (来自 {self.saz_path.name})")

    def _sync_rotated_session_if_present(self, resp: requests.Response):
        """若长龙网关通过 Set-Cookie 轮换了 SESSION，立即同步至内存与 SQLite，防止后续请求凭旧号被踢(100001)"""
        try:
            new_sess = resp.cookies.get("SESSION")
            if not new_sess:
                sc_hdr = resp.headers.get("Set-Cookie") or ""
                if "SESSION=" in sc_hdr:
                    for part in sc_hdr.split(";"):
                        part = part.strip()
                        if part.startswith("SESSION="):
                            new_sess = part.split("=", 1)[1].strip()
                            break
            if not new_sess or len(new_sess) < 8:
                return
            curr_token = (getattr(self, "user_profile", None) or {}).get("token") or ""
            if new_sess != curr_token:
                self.headers["Cookie"] = f"SESSION={new_sess}"
                is_app = int(self.template.get("SaleChannel") or 8) == 8
                if is_app:
                    self.headers["Authorization"] = ""
                elif "Authorization" in self.headers and self.headers["Authorization"]:
                    self.headers["Authorization"] = new_sess
                import db
                prof = getattr(self, "user_profile", None) or {}
                uid = prof.get("user_id")
                if uid:
                    prof["token"] = new_sess
                    prof["cookie"] = f"SESSION={new_sess}"
                    prof["headers"] = dict(self.headers)
                    db.save_user_profile(prof, user_id=uid)
        except Exception:
            pass

    def call_api_raw(self, method: str, params: dict, retry_on_auth_err: bool = True) -> dict:
        """底层原始 RPC 调用，复用 Keep-Alive Session 并严格区分 WAF 限流(403/429)与真退登(100001)"""
        self.check_and_reload()
        if not self.headers:
            raise RuntimeError("长龙会员未登录：请点击右上角【手机验证码登录】完成绑定！")
        body_obj = {
            "AppID": "ClientService",
            "MethodName": method,
            "Parameters": json.dumps(params, ensure_ascii=False)
        }
        data = {"paras": json.dumps(body_obj, ensure_ascii=False)}

        try:
            # 使用手动拷贝 headers 传入复用连接池，不混染全局默认 cookie jar
            resp = self.http_session.post(API, data=data, headers=self.headers, timeout=12)
            self._sync_rotated_session_if_present(resp)
            # 清空 session 级别隐式 cookie，统一由每个用户的 self.headers["Cookie"] 精确控制
            self.http_session.cookies.clear()

            if resp.status_code in (403, 429, 503):
                # 关键修复：HTTP 403/429 是易盾 WAF 高频限流拦截，绝不能误判为账号退登或再去刷 refreshToken 加重封禁！
                raise WafRateLimitError(
                    f"触发长龙网关频率保护 (HTTP {resp.status_code})，请适当调大请求间隔或等待自动冷却恢复"
                )

            resp.raise_for_status()
            payload = resp.json()
        except WafRateLimitError:
            raise
        except requests.exceptions.RequestException as e:
            raise RuntimeError(f"网络请求失败: {e}")
        except Exception as e:
            raise RuntimeError(f"长龙接口异常: {e}")

        if payload.get("ErrorCode") == 100001:
            # 真正的服务端 Session 失效 (100001)：尝试一次 refreshToken 无感换票
            if retry_on_auth_err:
                try:
                    from loongair_client import refresh_access_token
                    uid = (getattr(self, "user_profile", None) or {}).get("user_id") or ""
                    ref_res = refresh_access_token(user_id=uid)
                    if ref_res.get("ok"):
                        print("[*] 捕捉到 100001，已成功通过 refreshToken 自动续期并重试请求！")
                        self.check_and_reload(force=True)
                        return self.call_api_raw(method, params, retry_on_auth_err=False)
                except Exception as ex:
                    print(f"[!] 自动续期异常: {ex}")
            raise RuntimeError("长龙会员登录凭据已过期 (100001)，请点击右上角【手机验证码登录】重新登录！")

        if payload.get("ErrorCode") == 1 and "产品不存在" in str(payload.get("message") or payload.get("ErrorMsg") or "") and retry_on_auth_err:
            try:
                from loongair_client import refresh_user_seccard
                uid = (getattr(self, "user_profile", None) or {}).get("user_id") or ""
                fix_res = refresh_user_seccard(user_id=uid)
                new_scg = str(fix_res.get("sec_card_grant_tid") or "").strip()
                if fix_res.get("ok") and new_scg and new_scg not in (str(params.get("secCardGrantTid") or ""), str(params.get("scgTid") or "")):
                    print(f"[*] 捕捉到“产品不存在”，已自动纠正畅飞卡授权 ID -> {new_scg} ({fix_res.get('card_name')}) 并重试！")
                    self.check_and_reload(force=True)
                    retry_params = dict(params)
                    if "secCardGrantTid" in retry_params:
                        retry_params["secCardGrantTid"] = new_scg
                    if "scgTid" in retry_params:
                        retry_params["scgTid"] = new_scg
                    return self.call_api_raw(method, retry_params, retry_on_auth_err=False)
                if fix_res.get("card_list_checked") and not new_scg:
                    raise RuntimeError("当前账号未检测到可用畅飞卡（请确认已购买并激活长龙畅飞卡，航文旅护照等非兑票权益卡不可用于查票）")
            except RuntimeError:
                raise
            except Exception as ex:
                print(f"[!] 自动重新选卡异常: {ex}")

        return payload

    def call_api(self, method: str, params: dict, retry_on_auth_err: bool = True):
        payload = self.call_api_raw(method, params, retry_on_auth_err=retry_on_auth_err)
        if payload.get("ErrorCode") != 0:
            err_msg = str(payload.get("message") or payload.get("ErrorMsg") or "")
            # 识别长龙业务层频控（如「查询次数超限，请稍后再查询」），自动进入 12 分钟静默冷却而不误判登录异常
            if any(k in err_msg for k in ("查询次数超限", "次数超限", "查询过于频繁", "请求过于频繁", "访问过于频繁", "请稍后再查")):
                raise WafRateLimitError(
                    f"触发长龙查询次数超限 ({payload.get('ErrorCode')}): {err_msg}",
                    cooldown_seconds=720,
                )
            raise RuntimeError(f"长龙接口错误 ({payload.get('ErrorCode')}): {err_msg}")
        res_str = payload.get("Result", "{}")
        return json.loads(res_str) if isinstance(res_str, str) else res_str

    def load_routes_index(self, frm_code: str, to_code: str) -> list[dict]:
        """从 SQLite 数据库表 flight_routes 读取真实航班班次列表（兼容全量扩展机场与新增航线）"""
        try:
            import db
            fc = db.normalize_city(frm_code)
            tc = db.normalize_city(to_code)
            conn = db.get_connection()
            cur = conn.cursor()
            cur.execute("""
                SELECT flight_no, dep_time, arr_time, aircraft, stopover 
                FROM flight_routes 
                WHERE (from_city = ? AND to_city = ?)
                   OR (from_iata = ? AND to_iata = ?)
            """, (fc, tc, str(frm_code or "").upper(), str(to_code or "").upper()))
            rows = [dict(r) for r in cur.fetchall()]
            conn.close()
            return rows
        except Exception:
            return []

    def _resolve_iata(self, city_or_code: str, explicit_iata: str = "") -> str:
        exp = str(explicit_iata or "").strip().upper()
        if len(exp) == 3 and exp.isalpha():
            return exp
        clean = str(city_or_code or "").strip()
        if clean in CITY_IATA:
            return CITY_IATA[clean]
        try:
            import db
            _, resolved = db.resolve_city_iata(clean)
            if resolved:
                return resolved
        except Exception:
            pass
        return clean.upper()

    def search_flights(self, frm: str, to: str, date_str: str) -> list[dict]:
        """查询某航线某日航班与真实余量，具备高精度智能航班号反查算法"""
        self.check_and_reload()
        frm_code = self._resolve_iata(frm)
        to_code = self._resolve_iata(to)
        p = dict(self.template)
        p["departureAirportCode"] = frm_code
        p["arriveAirportCode"] = to_code
        p["departureTime"] = f"{date_str}T00:00:00"
        
        res = self.call_api("secCardSearchFlights", p)
        route_rows = self.load_routes_index(frm_code, to_code)
        
        def parse_minutes(t_str):
            try:
                parts = t_str.split(":")
                return int(parts[0]) * 60 + int(parts[1])
            except Exception:
                return 0

        def decode_official_field(val, fp_val: int = 0) -> str:
            """还原长龙接口混淆字段 (flightNum / cabinName)"""
            if not val:
                return ""
            s = str(val).strip()
            if "&" not in s and not s.isdigit():
                return s
            try:
                fp_int = int(fp_val or 0)
                parts = s.split("&")
                decoded = "".join(chr((int(x) - 7 - fp_int) // (2 + i)) for i, x in enumerate(parts))
                if decoded and all(32 <= ord(ch) <= 126 for ch in decoded):
                    return decoded
            except Exception:
                pass
            return s

        flight_items = []
        for fi in res.get("flightInfos", []):
            dep = fi["departureTime"][11:16]
            arr = fi["arriveTime"][11:16]
            fp = fi.get("floatPrice", 0)
            is_via = bool(fi.get("stopOver"))
            via_info = fi.get("stopOverInfo") or {}
            via_city = via_info.get("cityName", "") if isinstance(via_info, dict) else ""
            aircraft_official = fi.get("aircraftType", "A320")
            adult_tax = float(fi.get("adultTaxRMBTotal") or 50.0)
            dep_min = parse_minutes(dep)

            # 0. 优先直接从官方响应解码真实航班号 (杜绝换季微调导致拼凑假航班号如 GJ0655)
            f_no = decode_official_field(fi.get("flightNum"), fp)
            if f_no and not f_no.startswith("GJ") and f_no.isdigit():
                f_no = None

            matched_aircraft = aircraft_official
            matched_stopover = (f"经停{via_city}" if via_city else "经停") if is_via else "直飞"

            # 匹配本地航线库补充机型/经停展示细节 (若官方已解码出航班号则只补展示信息)
            for r in route_rows:
                if (f_no and r["flight_no"] == f_no) or (r["dep_time"] == dep and r["arr_time"][:5] == arr):
                    if not f_no:
                        f_no = r["flight_no"]
                    matched_aircraft = aircraft_official or r.get("aircraft") or "A320"
                    if is_via and not via_city and r.get("stopover"):
                        matched_stopover = r["stopover"]
                    break

            if not f_no:
                for r in route_rows:
                    if r["dep_time"] == dep:
                        f_no = r["flight_no"]
                        break

            if not f_no:
                best_r = None
                min_diff = 9999
                for r in route_rows:
                    diff = abs(dep_min - parse_minutes(r["dep_time"]))
                    if diff <= 90 and diff < min_diff:
                        min_diff = diff
                        best_r = r
                if best_r:
                    f_no = best_r["flight_no"]

            if not f_no:
                f_no = f"GJ{dep.replace(':', '')}"

            for c in fi.get("cabinInfos") or []:
                real_cabin = decode_official_field(c.get("cabinName"), fp) or c.get("cabinCode") or "M"
                child_info = c.get("childCabinInfo") or {}
                raw_ccn = str(child_info.get("cabinName") or "")
                child_cabin = decode_official_field(raw_ccn, fp) if raw_ccn else real_cabin
                child_flag = int(child_info.get("baseCabinFlag") or 2)
                price_base = c.get("priceBase") or ""
                cabin_prod_codes = c.get("cabinProductCode") or []
                flight_items.append({
                    "flightNo": f_no,
                    "departureAirportCode": frm_code,
                    "arriveAirportCode": to_code,
                    "depTime": dep,
                    "arrTime": arr,
                    "departureTimeISO": fi.get("departureTime", ""),
                    "arriveTimeISO": fi.get("arriveTime", ""),
                    "aircraft": matched_aircraft,
                    "stopover": matched_stopover,
                    "redeemPrice": c.get("ticketPrice", 0),
                    "adultTax": adult_tax,
                    "totalPayAmount": round(float(c.get("ticketPrice") or 0) + adult_tax, 2),
                    "secCardLeft": c.get("secCardBaseLeftCount", 0),
                    "normalLeft": c.get("leftCount", 0),
                    "cabinCode": real_cabin,
                    "childCabinName": child_cabin or real_cabin,
                    "childBaseCabinFlag": child_flag,
                    "priceBase": price_base,
                    "cabinProductCode": cabin_prod_codes[0] if cabin_prod_codes else price_base
                })
        return flight_items

    def get_calendar(self, frm: str, to: str, from_iata: str = "", to_iata: str = "") -> dict:
        """查询整条航线近 60 天官方兑换日历 (1=有可兑, 0=已兑完, -1=未开放, -2=不适用, -3=已截止, -4=无航班)"""
        self.check_and_reload()
        frm_code = self._resolve_iata(frm, from_iata)
        to_code = self._resolve_iata(to, to_iata)
        ch = self.template.get("SaleChannel", 8)
        p = {
            "scgTid": str(self.template.get("secCardGrantTid", "")),
            "departureCode": frm_code,
            "arriveCode": to_code,
            "SaleChannel": ch,
            "saleChannel": ch,
            "language": "zh-cn"
        }
        res = self.call_api("getSecCardRedeemedCalendar", p)
        raw_map = res.get("calenderMap", {})

        # 严格只保留【北京时间当天 + 60 天】窗口，丢弃之后 300 多天的未开放占位符
        from datetime import timedelta, timezone
        today = datetime.now(timezone(timedelta(hours=8))).replace(tzinfo=None)
        if today.year < 2026: today = datetime(2026, 10, 22)
        today_str = today.strftime("%Y-%m-%d")
        max_date_str = (today + timedelta(days=60)).strftime("%Y-%m-%d")
        return {d: s for d, s in raw_map.items() if today_str <= d <= max_date_str}

    def get_official_destinations(self, frm: str, from_iata: str = "") -> list[str]:
        """从长龙官方直接拉取某出发地允许兑换的官方目的地城市列表"""
        self.check_and_reload()
        frm_code = self._resolve_iata(frm, from_iata)
        ch = self.template.get("SaleChannel", 8)
        p = {
            "scgTid": str(self.template.get("secCardGrantTid", "")),
            "fromCode": frm_code,
            "SaleChannel": ch,
            "saleChannel": ch,
            "language": "zh-cn"
        }
        res = self.call_api("/coupon/client/getSecCardArriveAirport", p)
        dom = res.get("domAirports", {})
        cities = set()
        for letter, airports in dom.items():
            for a in airports:
                code = str(a.get("airportCode") or a.get("code") or "").strip().upper()
                c = a.get("cityName", "")
                if code == "CTU" or "双流" in c:
                    c = "成都双流"
                elif code == "TFU" or "天府" in c or "成都" in c:
                    c = "成都天府"
                elif code == "SHA" or "虹桥" in c:
                    c = "上海虹桥"
                elif code == "PKX" or "大兴" in c:
                    c = "北京大兴"
                elif "北京" in c:
                    c = "北京"
                elif "遵义" in c:
                    c = "遵义"
                cities.add(c)
        return sorted(cities)

    def get_official_destination_codes(self, frm: str, from_iata: str = "") -> set[str]:
        """从长龙官方拉取某出发地允许兑换的目的地机场三字码集合"""
        self.check_and_reload()
        frm_code = self._resolve_iata(frm, from_iata)
        ch = self.template.get("SaleChannel", 8)
        p = {
            "scgTid": str(self.template.get("secCardGrantTid", "")),
            "fromCode": frm_code,
            "SaleChannel": ch,
            "saleChannel": ch,
            "language": "zh-cn"
        }
        res = self.call_api("/coupon/client/getSecCardArriveAirport", p)
        dom = res.get("domAirports", {})
        codes = set()
        for _, airports in dom.items():
            if not isinstance(airports, list):
                continue
            for a in airports:
                if not isinstance(a, dict):
                    continue
                for k in ("airportCode", "code", "cityCode", "threeCode"):
                    val = str(a.get(k) or "").strip().upper()
                    if len(val) == 3 and val.isalpha():
                        codes.add(val)
        return codes

    def verify_route_exists(self, frm: str, to: str, from_iata: str = "", to_iata: str = "") -> dict:
        """
        调用长龙官方接口实时校验该航线是否存在有效畅飞卡航班。
        规则：仅当近 60 天官方日历存在有效执飞/开放状态（排除全 -4 无航班）或官方可达目的机场列表命中时，才允许入库。
        """
        frm_code = self._resolve_iata(frm, from_iata)
        to_code = self._resolve_iata(to, to_iata)
        if len(frm_code) != 3 or not frm_code.isalpha() or len(to_code) != 3 or not to_code.isalpha():
            return {"exists": False, "error": f"无效的机场三字码（出发: {frm_code or '空'}，到达: {to_code or '空'}），请补充 3 位大写字母三字码"}
        if frm_code == to_code:
            return {"exists": False, "error": "出发地与目的地机场不能相同"}

        cal_map = self.get_calendar(frm, to, from_iata=frm_code, to_iata=to_code)
        available_dates = sorted([d for d, s in cal_map.items() if s == 1])
        active_dates = sorted([d for d, s in cal_map.items() if s in (1, 0, -1, -2, -3)])

        in_official_list = False
        if not active_dates:
            try:
                dest_codes = self.get_official_destination_codes(frm, from_iata=frm_code)
                in_official_list = to_code in dest_codes
            except Exception:
                in_official_list = False

        if not active_dates and not in_official_list:
            return {
                "exists": False,
                "error": f"查询失败：长龙官方接口未查到【{frm}({frm_code}) ➔ {to}({to_code})】的畅飞卡航线或近期执飞航班，无法添加！",
                "fromIata": frm_code,
                "toIata": to_code,
            }

        sample_flights = []
        probe_date = available_dates[0] if available_dates else (active_dates[0] if active_dates else "")
        if probe_date:
            try:
                p = dict(self.template)
                p["departureAirportCode"] = frm_code
                p["arriveAirportCode"] = to_code
                p["departureTime"] = f"{probe_date}T00:00:00"
                raw_res = self.call_api("secCardSearchFlights", p)
                for fi in (raw_res.get("flightInfos") or []):
                    dep_t = str(fi.get("departureTime") or "")[11:16]
                    arr_t = str(fi.get("arriveTime") or "")[11:16]
                    f_no = str(fi.get("flightNo") or fi.get("flightNumber") or fi.get("carrierFlightNo") or "").strip()
                    if not f_no:
                        f_no = f"GJ-{dep_t.replace(':', '')}" if dep_t else "OFFICIAL"
                    sample_flights.append({
                        "flightNo": f_no,
                        "depTime": dep_t,
                        "arrTime": arr_t,
                        "aircraft": str(fi.get("aircraftType") or "A320"),
                        "stopover": "经停" if fi.get("stopOver") else "直飞",
                    })
            except Exception:
                pass

        return {
            "exists": True,
            "fromIata": frm_code,
            "toIata": to_code,
            "availableDates": available_dates,
            "activeDays": len(active_dates),
            "calendarMap": cal_map,
            "flights": sample_flights,
        }

    def preload_card_and_passenger(self, force: bool = False) -> tuple[int, dict | None]:
        """
        预加载并缓存畅飞卡类型 (secCardType) 与绑定乘机人档案 (有效期 30 分钟)
        使秒级抢票命中余位瞬间无需再发 2 次前置查询，实现 0.2s 单次请求极速直锁！
        """
        self.check_and_reload()
        import db
        prof = getattr(self, "user_profile", None) or db.get_any_active_user_profile() or db.get_user_profile("default") or {}
        scg_tid = str(self.template.get("secCardGrantTid") or prof.get("sec_card_grant_tid") or "").strip()
        if not scg_tid:
            return 1, None

        cache_key = f"{prof.get('user_id', 'default')}:{scg_tid}"
        cached = _CARD_PASSENGER_CACHE.get(cache_key)
        if cached and not force and (time.time() - cached.get("ts", 0) < 1800):
            return cached["sec_card_type"], cached["official_psg"]

        channel = int(self.template.get("SaleChannel") or 8)
        if channel not in (76, 8):
            channel = 8

        sec_card_type = cached["sec_card_type"] if cached else 1
        official_psg = cached["official_psg"] if cached else None

        try:
            detail_res = self.call_api_raw("detailSecCardGrant", {
                "secCardGrantDto": {"tid": scg_tid},
                "SaleChannel": channel,
                "saleChannel": channel,
                "language": "zh-cn"
            })
            if detail_res.get("ErrorCode") == 0:
                d_obj = detail_res.get("Result", {})
                if isinstance(d_obj, str):
                    d_obj = json.loads(d_obj)
                dto = (d_obj or {}).get("secCardGrantDto") or {}
                if dto.get("cardType") is not None:
                    sec_card_type = int(dto["cardType"])
        except Exception as e:
            print(f"[!] 查询 detailSecCardGrant 提示: {e}")

        try:
            psg_res = self.call_api_raw("secCardPassengerList", {
                "secCardGrantDto": {"tid": scg_tid},
                "SaleChannel": channel,
                "saleChannel": channel,
                "language": "zh-cn"
            })
            if psg_res.get("ErrorCode") == 0:
                p_obj = psg_res.get("Result", {})
                if isinstance(p_obj, str):
                    p_obj = json.loads(p_obj)
                p_list = (p_obj or {}).get("secCardPassengerList") or []
                if p_list:
                    official_psg = p_list[0]
        except Exception as e:
            print(f"[!] 查询 secCardPassengerList 提示: {e}")

        if official_psg:
            _CARD_PASSENGER_CACHE[cache_key] = {
                "ts": time.time(),
                "sec_card_type": sec_card_type,
                "official_psg": official_psg,
            }
        return sec_card_type, official_psg

    def create_sec_card_order(self, flight: dict, passenger: dict | None = None, fast_lock: bool = False) -> dict:
        """
        长龙航空 · 畅飞卡锁单占座 (生成未支付订单，锁定物理机位约 30 分钟，不代扣款)
        - fast_lock=True (秒级抢票直锁模式)：直接复用预缓存乘机人与刚核验的航班参数，省去 3 次前置请求，耗时 ~0.2s！
        - fast_lock=False (手动点击占座模式)：提单前实时二次核准航班号与税费，防止页面旧缓存过期。
        """
        self.check_and_reload()

        import db
        prof = getattr(self, "user_profile", None) or db.get_any_active_user_profile() or db.get_user_profile('default') or {}

        # 1. 畅飞卡资产凭据解析
        scg_tid = str(self.template.get("secCardGrantTid") or prof.get("sec_card_grant_tid") or "").strip()
        if not scg_tid:
            return {
                "ok": False,
                "code": -1,
                "errorMsg": "当前账号未绑定有效的畅飞卡 (缺少 secCardGrantTid)，请重新登录授权"
            }

        channel = int(self.template.get("SaleChannel") or 8)
        if channel not in (76, 8):
            channel = 8

        # 2. 获取畅飞卡类型与绑定乘机人真实档案 (优先命中 30 分钟内存预缓存，0 额外请求！)
        sec_card_type, official_psg = self.preload_card_and_passenger(force=False)

        # 组装乘机人信息 (优先官方卡绑定乘机人，确保姓名/证件/生日格式 100% 匹配)
        if passenger and isinstance(passenger, dict) and (passenger.get("certNumber") or passenger.get("foid")):
            psg_name = passenger.get("name") or passenger.get("passengerName") or "会员本人"
            cert_no = passenger.get("certNumber") or passenger.get("foid") or ""
            mobile = passenger.get("mobile") or prof.get("mobile") or prof.get("user_id") or ""
            foid_type = int(passenger.get("foidType") or 1)
            from_country = passenger.get("fromCountryCode") or "CHN"
            issue_country = passenger.get("issueCountryCode") or ""
            expire_date = passenger.get("expireDate") or "1900-01-01T00:00:00"
            birthday_iso = ""
            sex_type = 1
        elif official_psg:
            psg_name = official_psg.get("flierName") or official_psg.get("lastName") or prof.get("user_name") or "会员本人"
            cert_no = official_psg.get("credentialNumber") or prof.get("cert_number") or ""
            mobile = official_psg.get("mobile") or prof.get("mobile") or prof.get("user_id") or ""
            foid_type = int(official_psg.get("credentialType") or 1)
            from_country = official_psg.get("fromCountry") or "CHN"
            issue_country = official_psg.get("issueCountry") or ""
            expire_date = official_psg.get("expireDate") or "1900-01-01T00:00:00"
            birthday_iso = official_psg.get("birthday") or ""
            sex_type = int(official_psg.get("sexType") or 1)
        else:
            psg_name = prof.get("user_name") or "会员本人"
            cert_no = prof.get("cert_number") or self.template.get("certNumber") or ""
            mobile = prof.get("mobile") or prof.get("user_id") or self.template.get("mobile") or ""
            foid_type = 1
            from_country = "CHN"
            issue_country = ""
            expire_date = "1900-01-01T00:00:00"
            birthday_iso = ""
            sex_type = 1

        if not birthday_iso and len(cert_no) == 18:
            try:
                birthday_iso = f"{cert_no[6:10]}-{cert_no[10:12]}-{cert_no[12:14]}T00:00:00"
                sex_type = 1 if int(cert_no[16]) % 2 == 1 else 2
            except Exception:
                birthday_iso = "1990-01-01T00:00:00"
        elif birthday_iso and "T" not in birthday_iso:
            birthday_iso = f"{birthday_iso[:10]}T00:00:00"
        elif not birthday_iso:
            birthday_iso = "1990-01-01T00:00:00"

        # 3. 航段与实时票价/税费精准对齐（使用全量 _resolve_iata 兼容 193+ 全国机场与自定义新增航线，彻底杜绝中文城市名传入）
        from_city = flight.get("from_city") or flight.get("from") or ""
        to_city = flight.get("to_city") or flight.get("to") or ""
        dep_code = self._resolve_iata(from_city, flight.get("departureAirportCode") or flight.get("departureAirport") or "")
        arr_code = self._resolve_iata(to_city, flight.get("arriveAirportCode") or flight.get("arriveAirport") or "")
        if len(dep_code) != 3 or not dep_code.isalpha() or len(arr_code) != 3 or not arr_code.isalpha():
            return {
                "ok": False,
                "code": -1,
                "errorMsg": f"航段机场三字码解析失败 (出发: {from_city}->{dep_code}, 到达: {to_city}->{arr_code})，请检查航线库配置"
            }
        flight_num = (flight.get("flightNum") or flight.get("flight_no") or flight.get("flightNo") or "").strip()

        raw_dep_time = (flight.get("departureTimeISO") or flight.get("departureTime") or "").strip()
        dep_hm = (flight.get("dep_time") or flight.get("depTime") or (raw_dep_time[11:16] if len(raw_dep_time) >= 16 else "")).strip()
        arr_hm = (flight.get("arr_time") or flight.get("arrTime") or "").strip()
        flight_date = (flight.get("flightDate") or flight.get("flight_date") or raw_dep_time[:10]).strip()

        # 实时核准真实航班号、跨天到达时间、舱位与精确应付总额 (fast_lock=True 且参数已齐全时直接跳过二次查询！)
        has_fresh_live_fields = bool(
            fast_lock
            and flight.get("departureTimeISO")
            and flight.get("arriveTimeISO")
            and flight.get("cabinCode")
            and flight.get("totalPayAmount") is not None
            and flight_num.startswith("GJ")
        )
        dep_time_iso = flight.get("departureTimeISO") or "" if has_fresh_live_fields else ""
        arr_time_iso = flight.get("arriveTimeISO") or ""
        cabin_name = flight.get("cabinName") or flight.get("cabinCode") or "M"
        child_cabin_name = flight.get("childCabinName") or cabin_name
        child_base_flag = int(flight.get("childBaseCabinFlag") or 2)
        total_amount = float(flight["totalPayAmount"]) if has_fresh_live_fields else None

        if not has_fresh_live_fields and flight_date and dep_code and arr_code:
            try:
                q_params = dict(self.template)
                q_params.update({
                    "departureAirportCode": dep_code,
                    "arriveAirportCode": arr_code,
                    "departureTime": f"{flight_date}T00:00:00",
                    "secCardGrantTid": scg_tid,
                    "SaleChannel": channel,
                    "saleChannel": channel,
                    "language": "zh-cn"
                })
                live_res = self.call_api("secCardSearchFlights", q_params)
                for fi in (live_res or {}).get("flightInfos") or []:
                    fp = int(fi.get("floatPrice") or 0)
                    raw_fn = str(fi.get("flightNum") or "")
                    real_fn = "".join(chr((int(x) - 7 - fp) // (2 + i)) for i, x in enumerate(raw_fn.split("&"))) if "&" in raw_fn else raw_fn
                    fi_dep_hm = (fi.get("departureTime") or "")[11:16]

                    # 匹配航班号或起飞时刻 (兼容旧缓存里误存的 GJ0655 等假航班号自动纠正为真实航班号!)
                    if (flight_num and real_fn == flight_num) or (dep_hm and fi_dep_hm == dep_hm):
                        flight_num = real_fn
                        dep_time_iso = fi.get("departureTime") or ""
                        arr_time_iso = fi.get("arriveTime") or ""
                        adult_tax = float(fi.get("adultTaxRMBTotal") or 0.0)
                        cabins = fi.get("cabinInfos") or []
                        # 优先挑选有畅飞卡余位的舱位
                        chosen_c = next((c for c in cabins if (c.get("secCardBaseLeftCount") or 0) > 0), cabins[0] if cabins else None)
                        if chosen_c:
                            raw_cn = str(chosen_c.get("cabinName") or "")
                            cabin_name = "".join(chr((int(x) - 7 - fp) // (2 + i)) for i, x in enumerate(raw_cn.split("&"))) if ("&" in raw_cn or raw_cn.isdigit()) else (raw_cn or "M")
                            child_info = chosen_c.get("childCabinInfo") or {}
                            raw_ccn = str(child_info.get("cabinName") or "")
                            if raw_ccn:
                                child_cabin_name = "".join(chr((int(x) - 7 - fp) // (2 + i)) for i, x in enumerate(raw_ccn.split("&"))) if ("&" in raw_ccn or raw_ccn.isdigit()) else raw_ccn
                            else:
                                child_cabin_name = cabin_name
                            child_base_flag = int(child_info.get("baseCabinFlag") or 2)
                            tkt_price = float(chosen_c.get("ticketPrice") or 0.0)
                            total_amount = round(tkt_price + adult_tax, 2)
                        break
            except Exception as e:
                print(f"[!] 提单前实时核准航班信息提示: {e}")

        # 兜底格式化起降 ISO 时间与金额
        if not dep_time_iso:
            if raw_dep_time:
                t_clean = raw_dep_time.replace(" ", "T")
                dep_time_iso = t_clean if len(t_clean) == 19 else (f"{t_clean}:00" if len(t_clean) == 16 else f"{flight_date}T{dep_hm or '08:00'}:00")
            else:
                dep_time_iso = f"{flight_date}T{dep_hm or '08:00'}:00"

        if not arr_time_iso:
            from datetime import timedelta
            arr_date = flight_date
            if dep_hm and arr_hm and arr_hm[:5] < dep_hm[:5]:
                try:
                    arr_date = (datetime.strptime(flight_date, "%Y-%m-%d") + timedelta(days=1)).strftime("%Y-%m-%d")
                except Exception:
                    pass
            arr_time_iso = f"{arr_date}T{(arr_hm[:5] if arr_hm else '10:00')}:00"

        if total_amount is None:
            tkt_p = float(flight.get("ticketPrice") or flight.get("redeemPrice") or 266.0)
            tax_p = float(flight.get("adultTax") or 190.0)
            total_amount = round(tkt_p + tax_p, 2)

        # 若金额是整数浮点数 (如 456.0)，转为 int 或保留数值均可，对齐小程序原生的数值样式
        amt_param = int(total_amount) if float(total_amount).is_integer() else total_amount

        order_params = {
            "reservePassengers": [
                {
                    "birthday": birthday_iso,
                    "passengerName": psg_name,
                    "lastName": psg_name,
                    "firstName": "",
                    "foidType": foid_type,
                    "foid": cert_no,
                    "mobile": mobile,
                    "email": "",
                    "travellerType": 1,
                    "fromCountryCode": from_country,
                    "issueCountryCode": issue_country,
                    "expireDate": expire_date,
                    "sexType": sex_type,
                    "disabilityId": ""
                }
            ],
            "reserveFlights": [
                {
                    "departureAirportCode": dep_code,
                    "arriveAirportCode": arr_code,
                    "arriveTime": arr_time_iso,
                    "departureAirport": dep_code,
                    "arriveAirport": arr_code,
                    "cabinName": cabin_name,
                    "childCabinName": child_cabin_name,
                    "departureTime": dep_time_iso,
                    "flightNum": flight_num,
                    "priceProductFareCode": flight.get("priceProductFareCode", ""),
                    "productFareCodeChild": flight.get("productFareCodeChild", ""),
                    "childBaseCabinFlag": child_base_flag
                }
            ],
            "contacts": {
                "mobile": mobile,
                "name": psg_name,
                "eMail": ""
            },
            "tripType": 1,
            "orderAddress": {},
            "Invoice": None,
            "IsPostageInvoice": False,
            "couponInfos": [],
            "disabilityIDType": 1,
            "totalAmount": amt_param,
            "ifNonCompany": False,
            "secCardGrantTid": scg_tid,
            "electronicItineraryInvoice": None,
            "ifIntlRoundTrip": False,
            "ifIntegralRedeemOrder": False,
            "secCardType": sec_card_type,
            "deductibleIntegral": 0,
            "deductibleAmount": 0,
            "SaleChannel": channel,
            "saleChannel": channel,
            "language": "zh-cn",
            "HotelMarkPara": [],
            "createTicketMealOrderPara": [],
            "dragonpassInfos": [],
            "prepaidLuggageInfos": [],
            "insuranceCode": ""
        }

        print(f"[*] 正在向长龙提交畅飞卡锁单占座请求: {dep_code} ➔ {arr_code} {flight_num} ({cabin_name}舱) {dep_time_iso} 乘机人: {psg_name} 卡券TID: {scg_tid} 应付总额: ¥{total_amount} (SaleChannel={channel})...")

        # 对齐长龙官方 iOS App 5.1.2 全链路协议：提单前必先调用 OrderService_ReserveValidateHandler 完成前置校验
        # 避免服务端因未走前置校验直接拦截返回 100005（请先进行微信认证后再提交订票订单）
        if channel == 8:
            try:
                val_res = self.call_api_raw("OrderService_ReserveValidateHandler", order_params)
                val_code = val_res.get("ErrorCode", -1)
                val_obj = val_res.get("Result")
                if isinstance(val_obj, str):
                    try:
                        val_obj = json.loads(val_obj)
                    except Exception:
                        val_obj = {}
                if val_code == 0 and isinstance(val_obj, dict):
                    need_val = bool(val_obj.get("IsNeedValidate"))
                    print(f"[*] 下单前置校验 OrderService_ReserveValidateHandler 通过 (IsNeedValidate={need_val})")
                else:
                    print(f"[!] 下单前置校验提示 (code={val_code}): {val_res.get('ErrorMsg') or val_res}")
            except Exception as val_ex:
                print(f"[!] 下单前置校验异常(将继续尝试提单): {val_ex}")

        # 针对 10:00 放票高峰期长龙网关并发排队返回 "下单人数较多，请稍后重试" (ErrorCode=1)，自动微退避连狙最多 4 次！
        raw_res = {}
        err_code = -1
        err_msg = ""
        retry_delays = (0.28, 0.50, 0.78)
        for attempt in range(len(retry_delays) + 1):
            raw_res = self.call_api_raw("OrderCreate/createTicketOrderBySecCard", order_params)
            err_code = raw_res.get("ErrorCode", -1)
            err_msg = str(raw_res.get("ErrorMsg") or raw_res.get("message") or "")
            if err_code == 0:
                break
            is_busy_queue = any(k in err_msg for k in ("人数较多", "稍后重试", "系统繁忙", "繁忙", "频繁"))
            if is_busy_queue and attempt < len(retry_delays):
                wait_s = retry_delays[attempt]
                print(f"⚡ [高峰连狙 {attempt + 1}/{len(retry_delays)}] 遇到长龙排队『{err_msg}』，{wait_s:.2f}s 后自动极速重提锁单...")
                time.sleep(wait_s)
                continue
            break

        if err_code == 0:
            res_obj = raw_res.get("Result", {})
            if isinstance(res_obj, str):
                try:
                    res_obj = json.loads(res_obj)
                except Exception:
                    pass

            inner = res_obj.get("result", {}) if isinstance(res_obj, dict) else {}
            order_id = str(inner.get("orderId") or res_obj.get("orderId") or "")
            real_amount = float(inner.get("amount") or total_amount)
            print(f"🎉 锁单占座成功！订单号: {order_id}，待付总额: ¥{real_amount}")
            return {
                "ok": True,
                "code": 0,
                "orderId": order_id,
                "flightNum": flight_num,
                "fromCity": from_city or db.normalize_city(dep_code),
                "toCity": to_city or db.normalize_city(arr_code),
                "departureTime": dep_time_iso.replace("T", " "),
                "passengerName": psg_name,
                "totalAmount": real_amount,
                "expireMinutes": 30,
                "message": "占座成功！机位已锁定，请在30分钟内完成扫码支付"
            }
        elif err_code == 100048:
            return {
                "ok": False,
                "code": 100048,
                "errorMsg": "您存在未支付订单，请前往订单列表支付或取消后再订票"
            }
        elif err_code in (100013, 100016) or "未查询到航班信息" in err_msg or "售罄" in err_msg or "无可利用" in err_msg:
            print(f"⚠️ 长龙接口返回余位已空 ({err_code}): {raw_res}")
            return {
                "ok": False,
                "code": err_code,
                "errorMsg": f"手慢一步，该航班畅飞卡名额刚刚已被抢完 ({err_code}: {err_msg})"
            }
        else:
            print(f"⚠️ 长龙接口返回锁单失败: {raw_res}")
            return {
                "ok": False,
                "code": err_code,
                "errorMsg": f"锁单失败 ({err_code}): {err_msg}"
            }

    def cancel_sec_card_order(self, order_id: str) -> dict:
        """取消未支付的占座订单，立即释放机位与畅飞卡额度"""
        self.check_and_reload()
        channel = int(self.template.get("SaleChannel") or 76)
        raw_res = self.call_api_raw("OrderService_OrderCancelHandler", {
            "OrderId": str(order_id),
            "SaleChannel": channel,
            "saleChannel": channel,
            "language": "zh-cn"
        })
        if raw_res.get("ErrorCode") == 0:
            return {"ok": True, "orderId": str(order_id), "message": "订单已成功取消，机位已释放"}
        return {
            "ok": False,
            "code": raw_res.get("ErrorCode", -1),
            "errorMsg": raw_res.get("message") or raw_res.get("ErrorMsg") or "取消订单失败"
        }

    def get_order_pay_info(self, order_id: str) -> dict:
        """
        获取订单支付信息与实时原生付款二维码 (优先获取微信原生扫码付 WeiXinQRMall 与支付宝收银台)
        """
        order_id_str = str(order_id)
        channel = int(self.template.get("SaleChannel") or 76)
        left_amount = None
        remain_seconds = 1800

        # 1. 查询订单详情获取精确应付金额与官方剩余支付倒计时
        try:
            detail_raw = self.call_api_raw("getMyAnonymOrderDetail", {
                "OrderId": order_id_str,
                "SaleChannel": channel,
                "saleChannel": channel,
                "language": "zh-cn"
            })
            if detail_raw.get("ErrorCode") == 0:
                d_res = detail_raw.get("Result", {})
                if isinstance(d_res, str):
                    d_res = json.loads(d_res)
                d_inner = (d_res or {}).get("result") or {}
                if d_inner.get("leftPayAmount") is not None:
                    left_amount = float(d_inner["leftPayAmount"])
                elif d_inner.get("totalAmount") is not None:
                    left_amount = float(d_inner["totalAmount"])
                if d_inner.get("second"):
                    sec_val = int(float(d_inner["second"]) / 1000)
                    if sec_val > 0:
                        remain_seconds = sec_val
        except Exception as e:
            print(f"[!] 查询订单详情 getMyAnonymOrderDetail 提示: {e}")

        # 2. 获取微信原生扫码支付链接 (WeiXinQRMall -> weixin://wxpay/bizpayurl?pr=...)
        wechat_native_url = ""
        for pay_type in (11, 1):
            try:
                wx_res = self.call_api_raw("OrderService_GetPayUrlHandler", {
                    "OrderId": order_id_str,
                    "PayPlatCode": "WeiXinQRMall",
                    "PayUrlType": pay_type,
                    "SaleChannel": channel,
                    "saleChannel": channel,
                    "language": "zh-cn"
                })
                if wx_res.get("ErrorCode") == 0:
                    w_data = wx_res.get("Result", {})
                    if isinstance(w_data, str):
                        w_data = json.loads(w_data)
                    w_inner = (w_data or {}).get("Result") or w_data or {}
                    p_info = w_inner.get("PayUrlInfo") or ""
                    p_data = w_inner.get("payData") or {}
                    cand = p_info if (isinstance(p_info, str) and p_info.startswith(("weixin://", "http"))) else (p_data.get("code_url") or p_data.get("payUrl") or "")
                    if cand:
                        wechat_native_url = cand
                        break
            except Exception as e:
                print(f"[!] 获取微信原生扫码链接提示: {e}")

        wechat_h5_url = f"https://weixin.loongair.cn/#/payorder?orderId={order_id_str}"
        wechat_final_url = wechat_native_url or wechat_h5_url
        wechat_qr = generate_qr_data_url(wechat_final_url)

        # 3. 尝试获取支付宝 H5 / 扫码收银台链接
        alipay_url = ""
        alipay_qr = ""
        for ali_ch in (82, 7, channel):
            try:
                res = self.call_api_raw("OrderService_GetPayUrlHandler", {
                    "PayUrlType": 1,
                    "OrderId": order_id_str,
                    "PayPlatCode": "AliPayUnifyWap",
                    "SaleChannel": ali_ch,
                    "saleChannel": ali_ch,
                    "language": "zh-cn"
                })
                if res.get("ErrorCode") == 0:
                    pay_data = res.get("Result", {})
                    if isinstance(pay_data, str):
                        pay_data = json.loads(pay_data)
                    inner = (pay_data or {}).get("Result") or pay_data or {}
                    pay_info = inner.get("PayUrlInfo") or ""
                    if isinstance(pay_info, str) and pay_info.startswith("http"):
                        alipay_url = pay_info
                        alipay_qr = generate_qr_data_url(alipay_url)
                        break
            except Exception:
                pass

        return {
            "orderId": order_id_str,
            "totalAmount": left_amount if left_amount is not None else 456.0,
            "remainSeconds": remain_seconds,
            "isWechatNative": bool(wechat_native_url),
            "wechat_url": wechat_final_url,
            "wechat_qr": wechat_qr,
            "alipay_url": alipay_url,
            "alipay_qr": alipay_qr
        }


def generate_qr_data_url(text: str) -> str:
    """将文本/URL生成为前端可直接展示的 base64 PNG 图片 Data URL"""
    if not text:
        return ""
    try:
        import qrcode, io, base64
        qr = qrcode.QRCode(version=1, box_size=6, border=2)
        qr.add_data(text)
        qr.make(fit=True)
        img = qr.make_image(fill_color="black", back_color="white")
        buf = io.BytesIO()
        img.save(buf, format="PNG")
        b64 = base64.b64encode(buf.getvalue()).decode("utf-8")
        return f"data:image/png;base64,{b64}"
    except Exception as e:
        print(f"[!] 生成二维码失败: {e}")
        return ""

def create_user_client(user_profile: dict | None) -> SecCardClient | None:
    """为特定请求用户创建专属的 SecCardClient，隔离凭据与 Token"""
    if not user_profile:
        return None
    token = user_profile.get("token") or ""
    cookie = user_profile.get("cookie") or ""
    if not token and not cookie:
        return None
    c = SecCardClient()
    c.load_from_profile(user_profile, explicit=True)
    return c

