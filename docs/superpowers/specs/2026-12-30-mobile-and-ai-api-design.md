# 桌面小黄鸭 · 跨平台移动端（PWA + 安卓 APK）与双端多协议 AI 对话设计规范

- **日期**：2026-12-30
- **项目**：`DreamakerL/Little-Rubber-Duck`
- **范围**：Windows 桌面端多协议 AI 对话与自由换装衣橱升级 + 跨平台移动端（Android & iOS PWA + GitHub Actions 自动打包 Android APK）+ 共享离线语料与分层换装系统 + 自动化部署。

---

## 1. 目标与非目标

### 目标
1. **覆盖安卓与 iPhone 手机用户**：
   - 构建一套专为单手触控设计的移动端 PWA 应用（`mobile/www/`），通过 **GitHub Pages**（`https://dreamakerl.github.io/Little-Rubber-Duck/`）免费 HTTPS 分发，iPhone Safari 与安卓 Chrome 扫码/点链接即用，支持「添加到主屏幕」独立全屏体验与 Service Worker 断网离线运行。
   - 配套 **Capacitor 封装工程**（`mobile/`）与 **GitHub Actions 自动构建流水线**，云端自动编译可直接安装的安卓 `LittleRubberDuck-Android.apk`（在 APK 中启用 Capacitor 原生 HTTP 层以消除 CORS 限制）。
2. **双端一致的多协议 AI 在线对话（带无感离线兜底）**：
   - 移动端与 Windows 桌面端均支持手动填写 API 接入在线 AI 对话，统一支持 4 种主流协议：`openai_chat`、`openai_responses`、`anthropic`、`gemini`，并内置常见厂商预设与完全自定义能力。
   - **未启用 AI 或未填写 API Key 时**：两端完全静默使用内置 321 条离线语料库与 5 步小黄鸭调试法，零网络请求、零报错打扰。
   - **请求异常时**（断网、401/403、超时、限流、CORS 拦截）：不卡死界面，展示清晰轻量提示并自动回退内置离线语料回应。
3. **双端一致的分层时装自由混搭系统（PNG 静态图 & GIF 动图双同步）**：
   - 支持 **白 / 黄 / 黑** 3 种毛色、**头饰**、**脸部配饰**、**颈部服饰** 4 个维度自由组合搭配（共 `3 × 5 × 5 × 5 = 375` 种组合），并保留原有 5 套经典一键预设与「随机穿搭」。
   - PNG 静态外观与 12 帧摇摆 GIF 动图均完整支持全部自由搭配，且摸头 / 顿悟 2 秒开心态自动保留当前毛色与服饰装扮（仅变为弯弯笑眼 + 腮红 + 头顶 3 颗跳动小红心）。
4. **单源离线语料与资产同步**：
   - 以 [code/duck_brain.py](../../../code/duck_brain.py) 为唯一真相源，通过 `tools/export_corpus.py` 导出 `mobile/www/data/corpus.json`；通过 `tools/build_wardrobe_assets.py` 统一生成桌面端与移动端的全部 PNG/GIF 分层换装素材，保证双端表现 100% 一致。

### 非目标
- 不搭建云端中转后端或数据库；所有用户 API Key 仅存储在本地设备（Windows `%APPDATA%\DesktopRubberDuck\settings.json` / 手机端 `localStorage`），绝不进入 Git 仓库。
- 不强行实现 iOS 全局桌面悬浮窗（受 iOS 系统安全沙盒限制，原生 App 亦无法悬浮于其他 App 上层）；手机端提供独立全屏互动陪伴空间。
- 不给 Windows 桌面端引入重型网络第三方包（仅使用 Python 标准库 `urllib.request` + `json` + `PySide6.QtCore.QThread`）。

---

## 2. 架构与目录划分

```text
Little-Rubber-Duck/
├── code/
│   ├── main.py                  # 桌面端 UI：新增 WardrobeDialog、AISettingsDialog、模式徽标、异步 QThread 对话、设置持久化
│   ├── duck_brain.py            # 321 条离线语料与 5 步调试法（保持唯一真相源）
│   ├── wardrobe.py              # 分层换装数据模型（毛色/头饰/脸饰/颈饰定义、5 套预设映射、随机搭配、状态规范化）
│   ├── ai_client.py             # 纯标准库多协议 AI 客户端（4 协议 + 厂商预设 + System Prompts + 测试连接）
│   ├── settings_store.py        # 本地用户配置持久化（默认 %APPDATA%/DesktopRubberDuck/settings.json）
│   └── assets/                  # 原有 6 PNG + 6 GIF + chime*.wav + duck.ico + wardrobe/{png,gif}/ 分层素材
├── tools/
│   ├── build_wardrobe_assets.py # 统一生成 PNG 分层图（256x256）、GIF 分层动图（300x300×12帧）与移动端帧锁定雪碧图
│   └── export_corpus.py         # 从 code/duck_brain.py 与 wardrobe.py 导出 mobile/www/data/corpus.json 并同步静态资源
├── mobile/
│   ├── package.json             # Capacitor 依赖与脚本（sync / build）
│   ├── capacitor.config.json    # appId: com.dreamakerl.littlerubberduck，启用 CapacitorHttp
│   └── www/                     # GitHub Pages 与 Android APK 共用的纯 ES Modules 移动端源码
│       ├── index.html           # 移动端主入口（iPhone safe-area、PWA meta）
│       ├── manifest.json        # PWA 清单（icons、display: standalone、theme_color）
│       ├── sw.js                # Service Worker 离线缓存（静态资源 + 分层时装 + 语料 + 音效，API 请求直通不缓存）
│       ├── css/app.css          # 奶白温暖治愈风 + 紫绿渐变标题 + 深色星空番茄/夜间视觉 + 触控安全区
│       ├── data/corpus.json     # 由 tools/export_corpus.py 自动导出的 321 条离线语料 + 衣橱元数据
│       ├── assets/              # 提示音效 + PWA 图标 + wardrobe/{png,gif_sheets}/ 分层素材
│       └── js/
│           ├── duck_brain.js    # 与 Python duck_brain.py 同构的离线大脑 + 5 时段/45 分钟护眼调度
│           ├── wardrobe.js      # 移动端 Canvas 分层实时合成器（支持 PNG 静态与 12 帧帧锁定 GIF 动画，零错拍）
│           ├── ai_client.js     # 与 Python ai_client.py 对称的 4 协议前端客户端（自动兼容 CapacitorHttp / fetch）
│           └── app.js           # 移动端状态管理、3 标签交互、摸头/自由换装/气泡/聊天/调试/番茄钟/AI 设置
├── tests/
│   ├── test_duck_ui.py          # 扩展覆盖桌面端 AI 设置、模式徽标、异步回退
│   ├── test_ai_client.py        # 本地 Mock HTTP Server 测试 Python 4 种协议、鉴权头、解析与异常
│   └── test_mobile_core.mjs     # Node.js 测试 mobile/www/js/duck_brain.js 与 ai_client.js 全协议与离线回退
└── .github/workflows/
    ├── deploy-pages.yml         # 推送 main 自动部署 mobile/www/ 到 GitHub Pages
    └── build-android-apk.yml    # 云端 Ubuntu + Android SDK 自动构建 LittleRubberDuck-Android.apk
```

---

## 3. 多协议 AI 统一规格（Desktop & Mobile 完全对称）

### 3.1 配置数据结构（`AIConfig`）

| 字段 | 类型 | 默认值 | 说明 |
|---|---|---|---|
| `enabled` | `bool` | `false` | AI 总开关；`false` 或 `api_key` 为空时强制走离线语料 |
| `provider_preset` | `str` | `"deepseek"` | 预设标识，便于 UI 展示与一键填充 |
| `protocol` | `str` | `"openai_chat"` | 协议：`openai_chat` \| `openai_responses` \| `anthropic` \| `gemini` |
| `base_url` | `str` | `"https://api.deepseek.com/v1"` | 接口根地址（自动去除末尾 `/` 并做路径去重） |
| `api_key` | `str` | `""` | 用户手动填写的密钥（本地保存，支持 Ollama 等本地服务无 Key 时通过 `allow_empty_key` 或自定义填写 `"ollama"`） |
| `model` | `str` | `"deepseek-chat"` | 模型名称 |
| `system_prompt` | `str` | 内置治愈小黄鸭提示词 | 日常聊天人设（留空自动回退默认） |
| `temperature` | `float` | `0.7` | 生成温度（0.0–1.5） |
| `timeout_sec` | `int` | `30` | 单次请求超时秒数 |

> **空 Key 规则**：若 `enabled=true` 且 `api_key` 为空，仅当 `provider_preset == "ollama"`（本地服务）时允许发起无鉴权请求；其他任何厂商在 `api_key` 为空时一律视为「未接入 API」，直接走离线语料库，避免无谓报错。

### 3.2 四种协议请求与响应映射

1. **`openai_chat`（OpenAI Chat Completions 兼容协议）**
   - **Endpoint**：若 `base_url` 已以 `/chat/completions` 结尾则直接使用；若 `base_url` 路径为空（仅填域名如 `https://api.openai.com`）则拼接 `/v1/chat/completions`；否则直接拼接 `{base_url}/chat/completions`（完美兼容智谱 `/api/paas/v4`、通义千问 `/compatible-mode/v1` 等非 `/v1` 路径）。
   - **Headers**：`Content-Type: application/json`；若 `api_key` 非空则加 `Authorization: Bearer {api_key}`。
   - **Body**：`{ model, messages: [{role:"system", content}, ...history, {role:"user", content}], temperature }`。
   - **解析**：`choices[0].message.content`（兼容字符串或内容块数组）。
2. **`openai_responses`（OpenAI Responses 协议）**
   - **Endpoint**：若已以 `/responses` 结尾则直接使用，否则拼接 `{base_url}/responses`。
   - **Headers**：`Content-Type: application/json`、`Authorization: Bearer {api_key}`。
   - **Body**：`{ model, instructions: system_prompt, input: [{role, content}, ...], temperature }`。
   - **解析**：优先读取 `output_text`，其次遍历 `output[].content[].text` 拼接。
3. **`anthropic`（Anthropic Claude Messages 协议）**
   - **Endpoint**：若已以 `/messages` 结尾则直接使用；若以 `/v1` 结尾拼接 `/messages`；否则拼接 `/v1/messages`。
   - **Headers**：`Content-Type: application/json`、`x-api-key: {api_key}`、`anthropic-version: 2023-06-01`；前端浏览器环境额外加 `anthropic-dangerous-direct-browser-access: true`。
   - **Body**：`{ model, max_tokens: 1024, system: system_prompt, messages: [{role:"user"|"assistant", content}, ...], temperature }`。
   - **解析**：拼接 `content` 数组中 `type === "text"` 的 `text` 字段。
4. **`gemini`（Google Gemini 原生协议）**
   - **Endpoint**：若已包含 `:generateContent` 直接使用；若 `base_url` 已以 `/v1beta` 或 `/v1` 结尾则拼接 `/models/{model}:generateContent`；否则拼接 `{base_url}/v1beta/models/{model}:generateContent`。
   - **Headers**：`Content-Type: application/json`、`x-goog-api-key: {api_key}`（不把 Key 拼接在 URL Query 里）。
   - **Body**：`{ systemInstruction: { parts: [{ text: system_prompt }] }, contents: [{ role: "user"|"model", parts: [{ text }] }], generationConfig: { temperature } }`。
   - **解析**：拼接 `candidates[0].content.parts[].text`。

### 3.3 内置厂商快捷预设

| 预设 ID | 显示名称 | 协议 | 默认 Base URL | 默认模型 |
|---|---|---|---|---|
| `deepseek` | DeepSeek | `openai_chat` | `https://api.deepseek.com/v1` | `deepseek-chat` |
| `openai` | OpenAI | `openai_chat` | `https://api.openai.com/v1` | `gpt-4o-mini` |
| `openai_responses` | OpenAI（Responses 协议） | `openai_responses` | `https://api.openai.com/v1` | `gpt-4.1-mini` |
| `anthropic` | Anthropic Claude | `anthropic` | `https://api.anthropic.com` | `claude-3-5-haiku-latest` |
| `gemini` | Google Gemini | `gemini` | `https://generativelanguage.googleapis.com` | `gemini-2.5-flash` |
| `siliconflow` | 硅基流动 SiliconFlow | `openai_chat` | `https://api.siliconflow.cn/v1` | `Qwen/Qwen2.5-7B-Instruct` |
| `dashscope` | 通义千问 DashScope | `openai_chat` | `https://dashscope.aliyuncs.com/compatible-mode/v1` | `qwen-plus` |
| `moonshot` | Kimi / Moonshot | `openai_chat` | `https://api.moonshot.cn/v1` | `moonshot-v1-8k` |
| `zhipu` | 智谱 GLM | `openai_chat` | `https://open.bigmodel.cn/api/paas/v4` | `glm-4-flash` |
| `ollama` | 本地 Ollama（免 Key） | `openai_chat` | `http://127.0.0.1:11434/v1` | `qwen2.5:7b` |
| `custom` | 自定义接口 | 用户自选 | 留空由用户填写 | 留空由用户填写 |

### 3.4 两种对话模式与离线兜底逻辑
- **日常聊天模式（`chat`）**：保留最近 10 轮对话历史；`clear_history` 同时清空界面文本和内存上下文。
- **5 步小黄鸭调试模式（`debug`）**：离线模式走原有 `DEBUG_STEPS` 状态机；在线 AI 模式携带专用「苏格拉底 5 步小黄鸭调试法」System Prompt（温和共情、每次只抛 1 个关键引导问题帮助理清思路、不直接长篇代写代码）；点「换个问题」或「我顿悟啦！」均重置调试上下文。
- **统一错误处理**：定义明确异常类型（鉴权失败 401/403、地址或模型不存在 404、限流 429、超时、网络/CORS 受限），对话窗显示简短灰色系统提示并立刻用离线语料补发回应，保证对话永不中断。

---

## 3.5 分层时装自由搭配系统（Desktop & Mobile · PNG & GIF 双同步）

为避免预渲染 `3 × 5 × 5 × 5 = 375` 套静态/动图导致安装包膨胀，采用**透明分层实时合成架构**：

### 1. 四个自由搭配槽位（`WardrobeState`）

| 槽位 | 字段名 | 可选值与显示名 |
|---|---|---|
| **毛色（3 种）** | `coat` | `yellow` 经典明黄（`#FFE047`/`#F3C322`）、`white` 软萌奶白（`#FFFDF9`/`#E5E9F2`）、`black` 星空夜黑（`#434E63`/`#2E3647`） |
| **头饰（5 选 1）** | `headwear` | `none` 无、`crown` 金色小皇冠、`beanie` 暖冬毛线帽、`sprout` 呆萌小草芽、`halo` 天使小光环 |
| **脸部配饰（5 选 1）** | `facewear` | `none` 无、`sunglasses` 酷炫黑墨镜、`glasses` 学霸圆框眼镜、`pixel_shades` 像素墨镜、`blush` 元气腮红 |
| **颈部服饰（5 选 1）** | `neckwear` | `none` 无、`scarf` 温暖红围巾、`bowtie` 绅士蝴蝶结、`tie` 早八小领带、`bell` 金色小铃铛 |

### 2. 经典 5 套装扮向后兼容映射（Presets）
保留原有 5 套一键套装快捷键，并直接映射为 `WardrobeState` 组合：
- `classic` → `{ coat: "yellow", headwear: "none", facewear: "none", neckwear: "none" }`
- `sunglasses` → `{ coat: "yellow", headwear: "none", facewear: "sunglasses", neckwear: "none" }`
- `crown` → `{ coat: "yellow", headwear: "crown", facewear: "none", neckwear: "none" }`
- `scarf` → `{ coat: "yellow", headwear: "none", facewear: "none", neckwear: "scarf" }`
- `midnight` → `{ coat: "black", headwear: "none", facewear: "sunglasses", neckwear: "scarf" }`

### 3. 图层叠加顺序与开心态（Happy）规则
- **叠加顺序（自底向上）**：`coat（本体底图，或 coat_happy 开心底图）` → `neckwear（颈部服饰）` → `facewear（脸部配饰）` → `headwear（头饰）`。
- **摸头 / 顿悟开心态（2 秒）**：底图切换为同毛色的 `coat_{yellow|white|black}_happy`（保留当前白/黄/黑毛色 + 弯弯笑眼 + 腮红 + 头顶 3 颗跳动粉红小红心），继续叠加当前 `neckwear` 与 `headwear`；为避免遮挡弯弯笑眼，开心态期间自动暂隐不透明墨镜（`sunglasses` / `pixel_shades`），2 秒后无缝恢复。
- **双端合成实现**：
  - **资产数量极简**：仅需 `6 个底图（3 毛色 × 普通/开心）+ 12 个透明配饰层 = 18 个分层文件`（PNG 版 256×256 存于 `code/assets/wardrobe/png/`；12 帧动图版 300×300×12 存于 `code/assets/wardrobe/gif/*.gif` 供桌面端 `QImageReader` 读取，并同步导出 12 帧横向透明雪碧图至 `mobile/www/assets/wardrobe/gif_sheets/*.png` 供移动端 Canvas 帧锁定合成）。
  - **桌面端（PySide6）**：切换任一槽位时使用 `QPainter` 一次性合成出 1 张静态 `QPixmap` 与 12 帧 `list[QPixmap]`（含 normal 与 happy），动画播放期零重复合成开销，且 100% 保持原 `set_skin(preset_key)` API 兼容。
  - **移动端（HTML5 Canvas）**：使用 `mobile/www/js/wardrobe.js` 在 `<canvas>` 上按同一帧序号 `frameIdx = floor(t * 20) % 12` 同步绘制 4 个图层，彻底杜绝多 `<img>` 叠放 GIF 时不同步错拍的问题！

---

## 4. Windows 桌面端改造详情

1. **`code/settings_store.py`**：
   - 默认读写 `%APPDATA%\DesktopRubberDuck\settings.json`（测试时支持通过参数或环境变量覆盖路径，不污染真实用户配置）。
   - 持久化项：`skin`（向后兼容）、`wardrobe`（`{coat, headwear, facewear, neckwear}`）、`appearance_mode`、`interval`、`dnd`、`sound_enabled`、`ai`（`AIConfig` 字典）。
2. **`code/wardrobe.py`**：
   - 集中定义 `COATS`、`HEADWEARS`、`FACEWEARS`、`NECKWEARS`、`PRESET_WARDROBES`、`WardrobeState`、随机搭配 `random_wardrobe()` 与兼容旧皮肤名的归一化函数。
3. **`code/ai_client.py`**：
   - `AIConfig` dataclass、`PROVIDER_PRESETS`、`build_request(cfg, messages, system_prompt)`、`parse_response(protocol, payload)`、`send_chat(cfg, history, user_text, mode)`、`test_connection(cfg)`。
   - 纯 Python 标准库实现，100% 单元测试可测。
4. **`code/main.py`**：
   - 新增 `WardrobeDialog(QDialog)`（「自由换装衣橱」弹窗）：左侧带 PNG/GIF 实时动画预览框，右侧提供 4 组单选按钮行（毛色 / 头饰 / 脸部配饰 / 颈部服饰）+ 5 套经典预设 + 「随机搭配」按钮，点选实时生效到桌面小黄鸭并自动持久化。
   - 新增 `AIWorker(QThread)` 后台执行在线请求，返回 `(reply, error_msg)`；请求期间禁用发送按钮并显示「思考中…」，避免重复发送，且不阻塞主窗口 GIF 动画与拖拽。
   - 新增 `AISettingsDialog(QDialog)`：启用开关、预设下拉、协议下拉、Base URL、API Key（带「显示/隐藏」按钮）、模型名、自定义人设提示词（带「恢复默认」）、异步「测试连接」按钮与「保存」按钮。
   - `ChatDialog` / `DebugDialog` 顶部新增模式指示按钮（如 `离线语料 · 配置AI` 或 `AI · deepseek-chat`），点击直接打开 `AISettingsDialog`；右键菜单新增 `自由换装衣橱…` 与 `AI 对话设置…`（保留「切换装扮」经典 5 套装快捷子菜单）。

---

## 5. 移动端（PWA + Capacitor Android APK）详情

### 5.1 界面与视觉语言
- 延续桌面端与宣传片的统一审美：温暖奶白底色 `#FFFDF7`、柔和紫绿渐变标题（`#695986 → #60789A → #498377`）、圆润卡片与 `#F0C44B` 金边奶白气泡。
- 严格支持 iOS 安全区（`viewport-fit=cover` + `env(safe-area-inset-top/bottom)`）、防双击缩放与高刷触控响应。
- 3 个主页面通过底部固定导航切换：
  1. **陪伴（主舞台）**：
     - 顶部状态条：当前对话引擎徽标（点击跳转 AI 设置）、PNG / GIF 切换按钮、音效开关。
     - 中央互动舞台：基于 Canvas 分层合成的大号小黄鸭（轻点摸头触发同毛色 2 秒 `happy` 表情 + 飘心动画 + 轻震动 + 悬浮圆角气泡，点气泡直接带话题跳到聊天页）。
     - 快捷搭配栏：上方一键选 5 套经典预设或点「自由衣橱」展开完整 4 维穿搭面板（白/黄/黑毛色 × 头饰 × 脸部配饰 × 颈部服饰 +「随机穿搭」），PNG 与 GIF 实时同步生效。
     - 底部轻量功能卡：**25 分钟番茄钟**（SVG 环状倒计时 + 开始/取消按钮 + 到点播放 `chime_done.wav` 或 Web Audio 柔和合成音）与 **主动聊聊生活** 快捷按钮。
  2. **对话（聊生活 / 5 步调试台）**：
     - 顶部 Segmented Control 切换「聊聊生活」与「5 步调试台」；右侧「清空记录」按钮；调试模式下显示「我顿悟啦！」（触发全屏彩纸+开心气泡庆祝）与「换个问题」。
     - 气泡流采用微信式左右气泡 + 思考中三点跳动动画 + 离线兜底提示条。
  3. **设置**：
     - **自由换装衣橱**（也可从陪伴页直达）：完整 4 槽位自由组合 + 经典预设 + 随机穿搭。
     - **AI 在线对话配置区**：启用开关、服务商预设、4 协议切换、Base URL、API Key（显隐切换）、模型名、自定义人设、「测试连接」与「保存配置」（持久化到 `localStorage`）。
     - **陪伴提醒设置**：主动气泡提醒频率（演示 20 秒 / 15 / 30 / 60 分钟）、45 分钟护眼休息提醒、提示音效、勿扰模式。
     - **添加到主屏幕指南**：浏览器模式自动识别 iOS Safari / Android Chrome 给出 2 步安装引导；以 PWA 独立运行或 Capacitor APK 内运行时自动隐藏。

### 5.2 PWA 与 Capacitor 封装
- `mobile/www/manifest.json`：配置应用名称「桌面小黄鸭」、主题色 `#FFFDF7`、`display: "standalone"`、192px & 512px PNG 图标（由 `duck_classic.png` 生成高质圆角图标）。
- `mobile/www/sw.js`：缓存版本化，预缓存全部 HTML/CSS/JS/JSON/6 PNG/6 GIF/WAV 音效；对非同源请求（所有 AI API 请求）直接走网络不拦截缓存。
- `mobile/capacitor.config.json`：指向 `webDir: "www"`，启用 `plugins.CapacitorHttp.enabled = true`，在 Android APK 中自动将 `fetch` 桥接到原生 OkHttp 网络栈，彻底消除任何第三方 AI 接口的 CORS 限制。

---

## 6. 部署与测试验证计划

1. **GitHub Actions 自动流水线**：
   - `.github/workflows/deploy-pages.yml`：使用官方 `actions/upload-pages-artifact` + `actions/deploy-pages`，推送 `main` 时自动部署 `mobile/www` 到 GitHub Pages。
   - `.github/workflows/build-android-apk.yml`：在 `ubuntu-latest` 上安装 Node 20 + Java 17 + Android SDK，`npx cap add android` + `npx cap sync android` + `./gradlew assembleDebug` 产出可直接安装的 `LittleRubberDuck-Android.apk` 并上传为 Workflow Artifact（打 `v*` tag 时同步附到 Release）。
2. **自动化测试覆盖**：
   - `tests/test_ai_client.py`：本地 `http.server` 真实模拟 4 种协议服务端（校验 URL、Header、请求体 JSON、响应解析、401/500/超时错误和离线回退）+ `settings_store.py` 读写测试。
   - `tests/test_duck_ui.py`：原有 7 项测试 + 新增桌面端 `AISettingsDialog`、离线/AI 模式切换、AI 失败自动回退离线语料测试。
   - `tests/test_mobile_core.mjs`：Node.js 测试 `duck_brain.js` 与 `ai_client.js`（校验 321 条语料完整导入、关键词优先级、5 步调试、4 种协议请求构造与响应解析、未配 Key / 请求失败自动回退离线语料）。
3. **移动端真机视口验收**：
   - 启动本地静态服务并用内置浏览器以手机视口（390×844）完整操作陪伴页、换装 PNG/GIF、摸头冒心、番茄钟、聊天/清空记录、5 步调试与 AI 设置页，截图目检零布局错位与零控制台错误。
4. **文档、忽略规则与打包更新**：
   - 更新 `.gitignore`（忽略 `mobile/node_modules/`、`mobile/android/` 与构建缓存，防止大体积依赖污染仓库）。
   - 更新根目录 [README.md](../../../README.md)（加入手机端直达链接、安卓 APK 下载入口、多协议 AI API 使用指南）。
   - 重新打包 Windows 正式版 `.exe` 并推送所有改动到 GitHub，验证 GitHub Pages 在线访问与 GitHub Actions APK 构建绿灯。
