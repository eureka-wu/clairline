# 长龙航线 · 智能大盘与航网规划助手

[![GitHub Release](https://img.shields.io/github/v/release/eureka-wu/clairline?color=blue&logo=github)](https://github.com/eureka-wu/clairline/releases/latest)
[![Vue 3](https://img.shields.io/badge/Frontend-Vue%203%20%2B%20Vite-42b883?logo=vuedotjs)](https://vuejs.org/)
[![Python 3](https://img.shields.io/badge/Backend-Python%203%20%2B%20SQLite3-3776ab?logo=python)](https://www.python.org/)
[![Platform](https://img.shields.io/badge/Platform-Windows%20%7C%20macOS%20%7C%20Web-0078d4?logo=windows)](https://github.com/eureka-wu/clairline/releases)
[![License](https://img.shields.io/badge/License-MIT-green)](LICENSE)

> 一款专为长龙航空旅客与常旅客打造的**纯本地、零抓包、数据私有、高颜值全景航网探索与智能兑换决策平台**。  
> 支持**官方手机号短信验证码一键直登**（免代理、免证书），实时全景可视化全国 397+ 条直飞拓扑、未来 60 天放票日历、余票毫秒微气泡、官方接口验真航线库管理、全网普查停飞航线自动清理、高铁周边延伸接驳漫游与 SQLite 本地持久化。
>
- 🌐 **在线网页端体验**：[https://cl.nilook.com/](https://cl.nilook.com/)（手机 / 电脑浏览器免安装直达大盘）
- 📥 **桌面版高速下载（夸克网盘）**：[https://pan.quark.cn/s/bb609cfbd1a8](https://pan.quark.cn/s/bb609cfbd1a8)
- 🚀 **GitHub Releases 最新版**：[https://github.com/eureka-wu/clairline/releases/latest](https://github.com/eureka-wu/clairline/releases/latest)
- 📦 **官方开源仓库**：[https://github.com/eureka-wu/clairline](https://github.com/eureka-wu/clairline)

---

## 🧭 使用方式速览（按场景选择）

| 使用场景 | 推荐形态 | 入口 / 获取方式 | 核心特点 |
| :--- | :--- | :--- | :--- |
| **手机 / 电脑随时查大盘** | **在线网页端 (`main`)** | [cl.nilook.com](https://cl.nilook.com/) | 免安装打开即查，精简顶栏 + 移动端适配，支持全网普查、地图探索与官方验真航线库管理 |
| **本地单机 / 高效抢票** | **桌面绿色客户端 (`Releases`)** | [夸克网盘](https://pan.quark.cn/s/bb609cfbd1a8) / [GitHub Latest](https://github.com/eureka-wu/clairline/releases/latest) | Windows EXE + macOS (M芯片) DMG，纯本地单机，含 10:00 滚动放票卡点、秒级余票占座、Webhook 推送与自动检查更新 |
| **NAS / 私有云自托管** | **Docker 镜像** | `ghcr.io/eureka-wu/clairline:latest` | 单容器 ~100MB，支持 x86_64 & ARM64，数据落盘私有化，手机可添加到主屏幕当 App 用 |

---

## 🎬 30 秒核心功能实机演示

> 💡 **嫌看长文太累？** 30 秒带你沉浸式体验全景航网漫游、毫秒级余票微气泡、动态航线库与全网后台普查：

<div align="center">
  <video src="https://github.com/eureka-wu/clairline/releases/download/v2.0.0/LoongAirHelper_Promo.mp4" controls="controls" width="100%" style="max-width: 720px; border-radius: 14px; box-shadow: 0 10px 30px rgba(0,0,0,0.3);"></video>
  <p><sub>（若浏览器未加载原生播放器，可点击下方链接直接下载/观看 1080P 高清版）</sub></p>
</div>

| 时间戳 | 对应镜头 | 核心功能亮点 |
| :---: | :--- | :--- |
| **00:00** | 🗺️ **航网大屏** | 397 条全国直飞拓扑，绿线代表近期可兑充裕，滚轮丝滑缩放漫游 |
| **00:05** | ✈️ **列表大盘** | 60 天放票日历，点击绿色胶囊就地弹出班次余票微气泡（首末班时刻/余票数） |
| **00:11** | 🧭 **航线管理** | 官方接口实时验真添加新航线，全网普查自动清理无航班停飞航线 |
| **00:16** | 📡 **全网普查** | 筛选栏右侧一键启动发光动态雷达，转入后台时左下角微雷达常驻监控 |
| **00:22** | 🛡️ **本地安全** | 100% 本地 SQLite 数据私有化，手机验证码免抓包直登，绝不上传个人敏感凭据 |

👉 **[下载 1080P 超清演示视频 (LoongAirHelper_Promo.mp4)](https://github.com/eureka-wu/clairline/releases/download/v2.0.0/LoongAirHelper_Promo.mp4)**

---

## 📸 2K 超清界面预览 (官方实机界面)

### ✈️ 航线探索（列表大盘 · 居中 1280px · 桌面/移动端自适应）
极简顶栏（会员 / 航线管理 / GitHub）+ 吸顶智能筛选栏（右侧集成「全网普查」按钮）+ 航线卡片：展示首末班时刻跨度、60 天放票日期胶囊，已查验日期以绿色微标回显余票（如 `余16 · 12:59查`），点击日期就地弹出班次明细气泡；后台普查时左下角常驻微雷达进度监控卡片。

![航线探索列表](frontend/src/assets/table-view.png)

### 🗺️ 航网地图探索（全屏沉浸大屏 · 3.2K 超清）
以指定城市（如杭州、广州）为出发地的全屏暗黑航网：绿线为近 7 天有票 / 20+ 天充裕可兑，灰线为紧俏散票；悬停航线即显示可兑出行日天数，支持滚轮缩放与平移漫游，带右侧航线抽屉弹窗自适应。

![航网地图探索](frontend/src/assets/map-view.png)

---

## 🐳 Docker 一键部署（NAS / 私有云自托管推荐）

> 💡 **无需安装 Python / Node.js，无需克隆代码，官方全架构镜像秒级启动！**  
> 前后端同处于单个极轻量一体化镜像中（体积仅约 100MB），内存占用仅 ~40MB，支持 x86_64 与 ARM64（群晖/树莓派/Apple Silicon/VPS）。

### 方式 A：Docker Compose 一键启动（最推荐 ⭐⭐⭐⭐⭐）

在服务器任意目录新建 `docker-compose.yml`：

```yaml
version: '3.8'

services:
  clairline:
    image: ghcr.io/eureka-wu/clairline:latest
    container_name: clairline
    restart: unless-stopped
    ports:
      - "3000:3000"
    volumes:
      - ./data:/app/backend/data  # 挂载数据卷，持久化个人凭证、放票日历与巡检航线
    environment:
      - TZ=Asia/Shanghai
```

后台启动容器：
```bash
docker compose up -d
```
启动后在手机/电脑浏览器直接访问 `http://服务器IP:3000` 即可！

### 方式 B：单行 Docker 运行命令
```bash
docker run -d \
  --name clairline \
  --restart unless-stopped \
  -p 3000:3000 \
  -v $(pwd)/data:/app/backend/data \
  -e TZ=Asia/Shanghai \
  ghcr.io/eureka-wu/clairline:latest
```

> 📱 **手机端 App 体验**：在手机浏览器（Safari / Chrome / 微信）打开 `http://服务器IP:3000`，点击浏览器菜单「**添加到主屏幕**」，即刻拥有全屏独立 App 体验！

---

## ⚡ 极速上手：下载绿色桌面客户端 (Windows / macOS)

> **零环境依赖！无需安装 Python、无需配置 Node.js/npm，开箱即用，数据 100% 本地私有！**

### 📥 1. 下载预编译客户端

提供**国内夸克网盘高速通道**与 **GitHub Releases 官方发布页** 双渠道下载（桌面客户端支持自动检查更新）：

- 👉 **[夸克网盘高速下载（国内推荐）](https://pan.quark.cn/s/bb609cfbd1a8)**
- 👉 **[GitHub Releases 最新版下载 (Windows EXE / macOS DMG)](https://github.com/eureka-wu/clairline/releases/latest)**

| 平台 | 架构 | 文件形态 | 说明 |
| :--- | :--- | :--- | :--- |
| **Windows** | x64 (Win 10 / 11) | `LoongAirHelper-vX.Y.Z.exe` | 绿色单文件免安装版，基于系统内置 Edge WebView2，双击即用 |
| **macOS** | Apple Silicon (M1–M4) | `LoongAirHelper-vX.Y.Z.dmg` | 原生 arm64 镜像，拖入「应用程序」即可使用 |

> **macOS 首次启动提示**：由于未接入付费 Apple Developer 公证证书，首次打开若系统提示「无法验证开发者」，请右键点击 `LoongAirHelper.app` 选择「打开」，或在终端执行 `xattr -cr /Applications/LoongAirHelper.app` 即可正常启动。

### 🚀 2. 使用步骤（免抓包 · 手机验证码 3 秒直登）
1. 下载对应系统的最新客户端并直接运行，程序将自动启动本地服务并打开现代桌面窗口；
2. 点击界面右上角「**手机验证码登录**」：
   - 输入您在长龙航空注册绑定的 **11 位手机号**；
   - 点击「获取验证码」，完成网易易盾官方安全拼图滑块；
   - 输入手机收到的 **6 位短信验证码**，点击「立即登录」；
3. 系统将自动直连长龙官方换取会话凭证（多卡用户自动精准识别并自愈绑定畅飞卡），立即呈现您的**乘云会员身份与畅飞卡资产**；
4. 点击筛选栏右侧「**全网普查**」即可同步全国 397+ 条直飞航线放票日历，自由探索大盘、矢量地图与动态航线库！

---

## 🛡️ 纯本地开源理念 (100% Local & Privacy-First)

本项目坚守**纯本地单机运行**与**用户隐私绝对安全**红线：

1. **零第三方云端上报**：
   - 您的手机号、Token、乘云会员身份、畅飞卡资产以及所有放票日历数据 **100% 仅保存在您本地电脑的 SQLite 数据库（`changlong.db`）中**；
   - 没有任何中间云服务器收集您的账号信息，无任何外部遥测或第三方数据回传，不承担任何集中泄露风险。
2. **彻底摒弃抓包与系统代理**：
   - 告别复杂的 mitmproxy/Fiddler 证书安装与系统代理配置；
   - 纯原生 HTTP/HTTPS 直连长龙官方网关，不修改操作系统网络设置，绝不影响您的日常办公、微信与其他网络软件。
3. **端到端完全开源可审计**：
   - 前后端所有源代码公开透明在 [GitHub 仓库](https://github.com/eureka-wu/clairline)，任何开发者均可自由审计每一行代码，绝无后门，安全可靠。
4. **敏感凭据物理隔离**：
   - 个人数据库 `changlong.db` 已严格配置 `.gitignore`，绝不随代码提交；新用户冷启动自动植入官方直飞航线种子，开箱立用。

---

## 💻 开发者指南：源码拉取与本地开发

如果你希望进行二次开发、定制功能、调优 UI 或贡献代码，可以按以下方式在本地运行：

### 方式一：极速协同开发模式 (推荐 · 毫秒级热更)

> **单终端并发托管 Python 后端 (端口 `3000`) 与 Vite 前端开发服务器 (端口 `8173`)**

```bash
# 1. 克隆代码仓库
git clone https://github.com/eureka-wu/clairline.git
cd clairline

# 2. 安装前端依赖
cd frontend
npm install
cd ..

# 3. 安装后端基础依赖
python -m pip install -r requirements.txt
# (若未安装 requests / pywebview，执行: pip install requests bottle pywebview)

# 4. 一键启动前后端协同热重载 (两种方式任选其一)
# 方式 A: 双击根目录下的 dev.bat
# 方式 B: 在终端中执行:
python dev_runner.py
```
- 前端修改代码支持 Vite 毫秒级 HMR 局部热刷新；
- 后端 Python 业务逻辑与 API 修改支持自动重启热重载；
- 在浏览器中打开 `http://localhost:8173` 即可实时联调。

---

### 方式二：纯 Python 本地服务 (免 Node.js · 浏览器访问)

> **适合轻量本地跑服务，前端生产产物已编译固化分发！**

```bash
# 1. 克隆开源仓库
git clone https://github.com/eureka-wu/clairline.git
cd clairline

# 2. 直接启动后端一体化托管服务
python backend/server.py
```
终端将提示服务在 `http://127.0.0.1:3000` 监听，打开浏览器访问即可享受完整功能。

---

### 方式三：开发者自行封包桌面客户端

若你对前端界面或后端接口进行了二次开发，并希望自行打包客户端：

```bash
# 1. 编译生成最新前端静态产物
cd frontend
npm run build
cd ..

# 2. 安装桌面封装与打包依赖
python -m pip install pywebview PyInstaller requests

# 3. 运行一键打包脚本
# Windows:
python build_exe.py
# macOS (Apple Silicon):
python scripts/build_mac.py
```
打包成功后，对应产物将生成在 `dist/` 目录下（如 `dist/LoongAirHelper-vX.Y.Z.exe` 或 `dist/LoongAirHelper-vX.Y.Z.dmg`）。

---

## 🌟 核心特性与架构亮点

- 📱 **长龙官方手机短信快捷直登**：
  - 彻底告别传统代理抓包与证书困扰，手机验证码直接调取官方接口秒级登录；
  - **自动换票自愈机制**：遇 403 / 100001 会话超期自动通过官方 `refresh_access_token` 透明续期，无需反复重登；
  - **清空凭据一键重置**：随时自主注销或切换登录账号，本地数据随心管理。
- ✈️ **全网 397+ 条直飞航线大盘 (1280px 居中 · 吸顶筛选)**：
  - 内置全国 71+ 座通航城市、397+ 条长龙直飞航线与 490 个定期航班基础拓扑（并支持官方验真动态扩充）；
  - **筛选栏 Sticky 粘性吸顶**：长列表滚动时出发地/目的地/排序工具栏紧贴顶部，随时随地切换筛选。
- 🧭 **长龙航线库管理与官方接口实时验真闭环**：
  - 公开浏览全国已收录长龙航线与收录规则，支持与筛选栏一致的 `el-select` 拼音/中文/省份检索添加新航线（支持双向添加）；
  - **官方强校验防脏数据**：添加前实时调用长龙官方接口验真，仅确认真实存在执飞航班的航线方可入库并自动拉取近 60 天日历；
  - **停飞航线自动清理**：取消高危手动删除入口，全网普查时对连续 60 天全无航班且经长龙官方可达航网二次核验不存在的停飞航线自动清理下架。
- 📡 **筛选栏集成全网普查与后台微雷达**：
  - 登录后在筛选栏右侧一键发起全网 397+ 条直飞航线多线程普查，支持最小化至左下角半透明微雷达卡片，浏览大盘与地图互不干扰；
  - **桌面 & 移动端全适配**：顶栏精简为「会员 / 航线管理 / GitHub」三项，375px 小屏同样清爽不溢出；网页端桌面版引导浮窗在移动端自动变为右侧贴边竖排书签，不遮挡航线卡片。
- 🗺️ **原生轻量矢量 SVG 动态航网大屏**：
  - **两档纯净色阶**：绿线（充裕）vs 灰线（紧俏），自带近期可兑航线流动光效粒子动画；
  - **一键全屏沉浸大屏**：支持城市聚焦筛选下拉搜索，点击航线右侧抽屉弹窗自适应滑出，带一键“恢复全貌”。
- ⏱️ **SQLite 在库持久化与智能保活微气泡**：
  - 本地 SQLite WAL 高性能模式存储，任何日期点击查验后，各班次剩余张数、时刻、机型永久落库到本地；
  - 再次点击 **0 毫秒直接从数据库弹窗**，零网络请求、零风控；气泡内部滚动流畅放行，外部滚动平稳关闭。

---

## 📁 目录结构

```text
clairline/
├── app_desktop.py            # 基于 pywebview 的轻量跨平台桌面客户端入口
├── build_exe.py              # Windows PyInstaller 一键封包绿色 Exe 脚本
├── scripts/build_mac.py      # macOS Apple Silicon (.app / .dmg) 打包与签名脚本
├── dev_runner.py             # 开发者单终端前后端并发与自动热重载调度器
├── dev.bat                   # Windows 极速一键协同开发启动脚本
├── backend/                  # Python 后端服务与 SQLite3 数据库引擎
│   ├── data/                 # 本地数据存储目录 (除种子外已严格配置 .gitignore)
│   │   ├── routes_seed.json  # 全网 490 个航班直飞航网种子 (开箱免配置初始化)
│   │   └── changlong.db      # 本地私有 SQLite 数据库 (自动建表，不上传)
│   ├── db.py                 # SQLite3 WAL 模式连接池、CRUD、190+ 城市三字码与种子注入层
│   ├── loongair_client.py    # 长龙官方核心接口客户端 (手机短信直登与多卡资产自愈解析)
│   ├── seccard_client.py     # 官方查票、日历与航线验真客户端 (WAF 请求头与自动续期)
│   ├── auto_patrol.py        # 自动化全网普查引擎 (受控并发 + 停飞航线双重核验自动清理)
│   ├── scheduler.py          # 定时调度核心模块
│   └── server.py             # 前后端一体化 HTTP 托管服务 (端口 3000)
├── frontend/                 # Vue 3 + Vite 单页应用工程
│   ├── dist/                 # 固化生产编译产物 (供 Python 直接高并发分发)
│   ├── src/
│   │   ├── api/              # API 接口通信模块 (auth.js, flights.js, patrol.js, routes.js, system.js)
│   │   ├── assets/           # 统一设计系统 main.css 与高清实机截图
│   │   │   ├── table-view.png # 航线探索大盘列表截图
│   │   │   └── map-view.png   # 全屏暗黑航网地图截图
│   │   ├── components/       # 业务组件
│   │   │   ├── AppHeader.vue         # 精简顶栏 (会员 / 航线管理 / GitHub，全端适配)
│   │   │   ├── AuthModal.vue         # 手机验证码直登、网易易盾安全滑块、清空凭据确认
│   │   │   ├── RouteFilterBar.vue    # 出发/目的地级联、互换、排序与右侧全网普查入口 (Sticky 吸顶)
│   │   │   ├── RouteManageModal.vue  # 长龙航线库管理弹窗 (el-select 拼音检索 + 官方验真入库)
│   │   │   ├── GrabPromoFloat.vue    # 右下角 / 移动端竖排桌面版下载引导浮窗
│   │   │   ├── RouteCard.vue         # 航线卡片 (时刻跨度、日期胶囊、纯粹接驳按钮)
│   │   │   ├── SeatPopover.vue       # 就地轻量微气泡 (抗塌缩平稳蒙层、智能悬停保活)
│   │   │   ├── RouteDetailDrawer.vue # 60天日期流、落地周边游与高铁接驳
│   │   │   ├── FullPatrolProgress.vue# 全网 397+ 条直飞普查动态雷达仪表盘大图
│   │   │   ├── FlightMap.vue         # 原生矢量 SVG 航网漫游、两档纯净色阶与一键全屏
│   │   │   ├── AppDialog.vue         # 替换浏览器原生 alert/confirm 的现代高质感模态框
│   │   │   └── UpdateModal.vue       # 软件检查更新与版本发布模态框
│   │   ├── data/             # 元数据与纯矢量 SVG 图标集 (icons.js, city-meta.js)
│   │   ├── App.vue           # 根组件 (含左下角常驻微雷达卡片)
│   │   └── main.js           # Vue 入口脚本
│   ├── index.html            # Vite 现代 HTML 入口
│   ├── package.json          # 前端依赖配置
│   └── vite.config.js        # Vite 构建与开发代理配置
├── .gitignore                # 严格的隐私凭据、本地数据库与构建忽略规则
└── README.md                 # 项目完整文档
```

---

## 📄 开源协议与免责声明 (License & Disclaimer)

### ⚖️ 开源协议 (License)
本项目采用 [MIT 许可证](LICENSE) 开源。你可以在遵守 MIT 许可条款的前提下自由使用、修改、分发本项目的源代码与衍生作品。

### ⚠️ 免责与合规声明 (Disclaimer)
在使用本项目（包括但不限于源代码、二进制可执行程序及衍生脚本）之前，请务必仔细阅读并理解以下条款。任何使用本项目的行为均将被视为对本声明全部内容的无条件认可与接受：

1. **非官方与无关联声明**：本项目由开发者独立开发与维护，**与浙江长龙航空有限公司（LoongAir）无任何官方关联、雇佣关系或商业合作**。“长龙航空”、“乘云会员”、“畅飞卡”等所有相关商标、标识及知识产权均依法归属于长龙航空官方所有；
2. **仅限学习与研究用途**：本项目仅供个人技术研究、前端现代化工程架构探索及自用行程规划参考，**严禁将本项目及其衍生版本用于任何商业牟利、付费代刷代查、黑产变现或其他营利性商业行为**；
3. **数据权威性与时效性**：项目中展示的航网拓扑、时刻跨度、放票日历与余票动态均来源于本地离线缓存及网络响应，不构成任何最终出行或购票承诺。**所有航班时刻、兑换规则及最终可用席位 100% 以长龙航空官方微信小程序、官方 APP 及官网最新发布数据为准**；
4. **有限责任与风险自担**：
   - 本软件按“现状”（AS-IS）提供，作者与贡献者不提供任何明示或暗示的可用性或稳定性担保；
   - 使用者需自行规范请求频次与使用行为，因使用者高频扫描或不当操作引发的任何账号风控（如接口频控限制、验证码校验等）或连带损失，**项目作者及贡献者概不承担任何法律责任**；
5. **网络安全与合规底线**：严禁利用本项目对民航系统或长龙航空服务器发起任何形式的恶意攻击、高并发破坏或漏洞利用，请自觉遵守《中华人民共和国网络安全法》及相关法律法规。
