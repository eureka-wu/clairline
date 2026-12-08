## ⚡ 长龙畅飞助手 · 极速抢票桌面版 (v2.2.1)

1. **🔧 根治锁单报错 `100005（请先进行微信认证后再提交订票订单）`**：
   - 完整对齐最新长龙官方 iOS App（`5.1.2 / 1.0.256`）下单协议链，在提交 `createTicketOrderBySecCard` 前自动调用 `OrderService_ReserveValidateHandler` 完成前置校验；
   - 修复 App 通道误填 `Authorization` 请求头导致网关误判为微信/H5 渠道的问题，并支持对旧版数据库已登录凭据自动自愈清洗（升级后无需重新登录即可生效）。
2. **🐛 Windows 启动闪屏 & 跨平台体验优化**：包含 PyInstaller Windows 启动闪屏自动关闭修复、macOS Apple Silicon 原生打包与真实版本号支持。
3. **🧭 航线库管理与全网普查升级**：官方接口实时验真入库（`el-select` 拼音检索）、全网普查停飞航线双重核验自动清理、筛选栏右侧一键发起全网普查。
4. **🔔 夸克网盘优先 + GitHub 双源自动检查更新**：自动按 Windows / macOS 识别最新正式版并一键引导下载升级。
5. **🎯 10:00 滚动放票卡点 & 0.2s 极速锁单**：未开闸零发包蹲守、09:57 自动预热乘机人缓存、命中自动锁单出码并推送企微 / 飞书 / 钉钉 / Bark Webhook。

---

## 📥 高速网盘下载（国内推荐）

👉 **[点击前往夸克网盘高速下载桌面版](https://pan.quark.cn/s/bb609cfbd1a8)**

---

## 📦 GitHub Releases 附件下载

| 平台 | 架构 | 文件名 | 说明 |
| :--- | :--- | :--- | :--- |
| **Windows** | x64 | `LoongAirHelper-v2.2.1.exe` | 绿色单文件免安装版，双击即用，数据 100% 纯本地存储 |
| **macOS** | Apple Silicon (M1/M2/M3/M4) | `LoongAirHelper-v2.2.1.dmg` | 原生 arm64 架构拖拽安装镜像（含 `pyi_splash` 闪退修复与真实版本号） |

> **macOS 首次启动提示**：由于当前尚未接入付费 Apple Developer 证书公证，首次打开若系统提示「无法验证开发者」，请右键点击 `LoongAirHelper.app` 选择「打开」，或在终端执行 `xattr -cr /Applications/LoongAirHelper.app` 即可正常启动。
