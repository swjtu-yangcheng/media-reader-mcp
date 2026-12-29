---
name: media-reader-mcp
description: 多平台媒体读取 MCP 套件的运维与使用手册（2026-12-29 搭建实测）。覆盖微信公众号全文抓取、小红书搜索/详情/评论、X(Twitter) 帖子读取、YouTube 字幕提取、Facebook/Instagram（预留）。当用户要求读公众号文章、搜小红书、读推文、取 YouTube 字幕，或这些 MCP 报错需要排障时使用。包含安装路径、启动方式、探针脚本与踩坑清单。
metadata:
  author: agent
  version: "1.0.0"
  category: mcp
agent_created: true
---

# media-reader-mcp —— 多平台媒体读取能力

为 WorkBuddy 提供五个平台的信息读取能力，全部基于本地部署的开源 MCP 服务（2026-12-29 搭建并逐项实测通过）。

## 能力与工具映射

| 平台 | MCP 服务 | 传输方式 | 核心工具 | 适用场景 |
|---|---|---|---|---|
| 微信公众号 | `web_to_readable` | stdio | `web_to_readable(url)` | 给文章链接 → 一次调用返回全文 Markdown + 图片本地化 |
| 微信公众号（搜索发现） | WorkBuddy 内置 WebSearch | - | `result_type="article"` | 按主题搜公众号文章（链接可能被隐藏，需再从普通网页搜索补直链） |
| 小红书 | `xiaohongshu-mcp` | HTTP `localhost:18060/mcp` | `search_feeds` / `get_feed_detail` / `user_profile` / `get_note_stats` 等 20 个 | 搜笔记、读详情+评论、查博主主页与数据 |
| X / Twitter | `x-reader` | HTTP `localhost:8787/mcp` | `read_x_post(url)` | 免登录读任意公开推文（走 FxTwitter） |
| 通用网页 | `x-reader` 的 `read_web_page` | HTTP 8787 | 同上 | 备用网页正文提取（**单页限 4MB**，大图公众号文章会失败→改用 web_to_readable） |
| YouTube | `youtube-transcript` | stdio (npx) | `get_transcripts` / `get_timed_transcript` / `get_video_info` / `get_available_languages` | 字幕/转录提取，多语言，免 key |
| Facebook + Instagram | `socialapis`（**disabled**） | stdio (npx) | 47 个只读工具 | 已预留配置，填 key 即启用（见下） |

## 安装位置（全部在本地盘，勿动）

```text
C:\Users\yangc\.workbuddy\binaries\
├── xiaohongshu-mcp\
│   ├── xiaohongshu-mcp.exe          # 主服务（端口 18060，Streamable HTTP）
│   └── xiaohongshu-login.exe        # 扫码登录工具（Cookie 过期时重跑）
└── mcp-servers\
    ├── web-to-readable-main\.venv\Scripts\python.exe   # stdio 入口：python -m web_to_readable
    └── x-reader-mcp-main\          # npm start 启动（端口 8787）

启动器：C:\Users\yangc\.workbuddy\binaries\媒体读取服务启动.bat
MCP 注册：C:\Users\yangc\.workbuddy\mcp.json
```

## 启动顺序

1. 双击 `媒体读取服务启动.bat`（起 18060 + 8787 两个后台窗口）。
2. 读 X 前确认 VPN 已开（bat 已为 x-reader 设 `HTTPS_PROXY=127.0.0.1:7890`）。
3. 公众号 / YouTube 是 stdio MCP，WorkBuddy 按需自动拉起，无需手动启动。
4. Cookie 过期（小红书工具报未登录）：重跑 `xiaohongshu-login.exe` 扫码，登录成功后再重启主服务。

## 探针脚本（验证服务是否活着）

```bash
# 只列工具（确认服务存活）
python scripts/probe_mcp_http.py --url http://localhost:18060/mcp
python scripts/probe_mcp_http.py --url http://localhost:8787/mcp

# 连工具调用一起测
python scripts/probe_mcp_http.py --url http://localhost:18060/mcp \
    --call search_feeds --args '{"keyword":"结构抗震"}'
```

公众号 stdio 冒烟（CLI 直跑，非 MCP 模式）：

```bash
C:/Users/yangc/.workbuddy/binaries/mcp-servers/web-to-readable-main/.venv/Scripts/python.exe \
    -m web_to_readable "https://mp.weixin.qq.com/s/xxxx"
```

## 踩坑清单（实测换来的，别再踩）

1. **MCP Streamable HTTP 必须带 `Accept: application/json, text/event-stream`**，否则 406。响应可能是 SSE 格式（`data:` 行），探针脚本已兼容。
2. **Node fetch 默认不走 HTTP_PROXY**：YouTube/推特类 stdio MCP 若直连失败，检查 Clash 是否 TUN 模式；x-reader 实测走 7890 代理可达 FxTwitter。
3. **x-reader 单页 4MB 上限**：公众号大图文章直接改用 web_to_readable，不要在 x-reader 上重试。
4. **web_to_readable 输出目录**默认 `~/Downloads/web-to-readable/`，可用环境变量 `WEB_READABLE_OUTPUT_DIR` 改；返回 JSON 里 `markdown_path`/`images[].read_path` 可直接 Read。
5. **小红书账号纪律**：登录 MCP 后不要再在其他网页端登录同一账号（互踢）；高频爬取可能触发风控，读取式调研没问题，勿批量采集。
6. **npx 拉包用 `--registry=https://registry.npmmirror.com`**；GitHub 下载走 `env -u http_proxy ... curl -x http://127.0.0.1:7890`（Clash 端口）。
7. **微信公众号文章直链获取**：WebSearch 的 article 结果链接常被隐藏；用普通网页搜索 `\"mp.weixin.qq.com/s\" 关键词` 从第三方转载页拿直链。
8. 公众号偶发"环境异常"验证页：web_to_readable 用独立无登录浏览器，遇到时换时段重试或换文章链接。

## 启用 Facebook / Instagram（将来）

1. https://socialapis.io 注册（免费 200 次/月，无需信用卡）→ Dashboard 复制 key。
2. 编辑 `C:\Users\yangc\.workbuddy\mcp.json`：把 `socialapis.env.SOCIALAPIS_API_KEY` 的占位符换成真 key，删掉 `"disabled": true`。
3. 在 WorkBuddy 连接器管理页重新信任该 MCP。

## 新增/更换 MCP 的一般流程（本次验证过的路径）

1. 广泛搜索 GitHub（关键词：`<平台> mcp server`，看 star 数与最近提交）。
2. 优先选：有 Windows 预编译二进制 / 纯 stdio npx / 免登录或明确登录方案。
3. 装到 `~/.workbuddy/binaries/` 下，隔离环境（venv / 独立目录），不污染全局。
4. 写入 `~/.workbuddy/mcp.json`（stdio 用 command/args；本地 HTTP 服务用 url 字段）。
5. 用探针脚本逐项验证后交付。
