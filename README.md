# 🦆 桌面小黄鸭（Desktop Rubber Duck）

> 一款基于 **Python 3 + PySide6 (Qt 6)** 与 **跨平台 Web/PWA + Capacitor** 开发的轻量级陪伴与「5 步小黄鸭调试法」助手。  
> Windows 透明置顶不抢焦点、手机端打开即用免安装；零联网即可离线陪伴，也可手动配置多协议 API Key 接入在线大模型！

![Python](https://img.shields.io/badge/Python-3.10%2B-3776AB?logo=python&logoColor=white)
![PySide6](https://img.shields.io/badge/GUI-PySide6%20(Qt%206)-41CD52?logo=qt&logoColor=white)
![Platform](https://img.shields.io/badge/Platform-Windows%20%C2%B7%20Android%20%C2%B7%20iOS%20(PWA)-0078D6?logo=windows&logoColor=white)
![License](https://img.shields.io/badge/License-MIT-F59E0B)

---

## 🎬 官方宣传片

https://github.com/user-attachments/assets/9c6a65b6-7edf-4bcb-8df0-eda1ed69809c


---

## ✨ 核心功能（v2.0.0 重大更新）

- **🎨 375 种分层自由换装衣橱（双端 · PNG & GIF 双同步）**
  - 支持 **经典明黄 / 软萌奶白 / 星空夜黑** 3 种毛色、5 款头饰（无 / 小皇冠 / 暖冬毛线帽 / 呆萌小草芽 / 天使小光环）、5 款脸部配饰（无 / 黑墨镜 / 学霸圆框眼镜 / 像素墨镜 / 元气腮红）、5 款颈部服饰（无 / 红围巾 / 绅士蝴蝶结 / 早八小领带 / 金色小铃铛）自由混搭，内置 5 套经典预设与「随机搭配」；修复了 GIF 模式下毛线帽在头顶滑动的问题，全 12 帧精准贴合头顶正中
  - 桌面端右键菜单已精简，统一通过 **「自由换装衣橱…」** 一站式完成 **经典静态（PNG） / 摇摆动图（GIF）** 切换与全套自由搭配，换装不断拍
- **📢 左键 / 轻点反馈自由切换：摸头 ❤️ 或 叫一声「噶！」（全 375 套服饰专属张嘴造型）**
  - 右键 **「左键点击反馈」**（手机端在「设置」页）可随时切换轻点小鸭是 **「摸头（冒爱心 2 秒 + 20 句随机治愈语）」** 还是 **「叫一声（短促直白喜感的单声『噶！』）」**
  - 鸭子叫时自动切换为对应当前毛色与全部配饰（含墨镜、帽子、围巾等）的**张嘴鸭子形象**（PNG 静态图与 12 帧 GIF 全面适配），音效遵循静音开关
- **🤖 多协议 AI 在线对话 + 离线兜底（双端支持）**
  - 支持手动添加 API Key 接入在线大模型，统一兼容 **OpenAI Chat Completions**、**OpenAI Responses**、**Anthropic Claude**、**Google Gemini** 四大协议与 11 个常用厂商预设（DeepSeek / OpenAI / Claude / Gemini / 硅基流动 / 通义千问 / Kimi / 智谱 / 本地 Ollama / 自定义）
  - **不配置 API 时 100% 静默走内置 321 条离线语料与 5 步调试法**，请求出错自动兜底回退，API Key 仅存本机
- **📱 手机端（安卓 & iPhone 苹果手机通用）**
  - 无需电脑，手机打开链接即可使用全部核心功能（摸头/叫一声、PNG/GIF 375 种自由穿搭、离线/AI 对话、5 步调试台、25 分钟番茄钟），支持添加到主屏幕与断网离线使用，并同步提供原生安卓 `.apk` 安装包（无浏览器跨域限制）
- **🧲 丝滑防抖左键拖拽**
  - 6 像素曼哈顿距离防误触，区分「轻点摸头 / 叫一声」与「拖动搬家」，松手位置零瞬移
- **💬 不抢焦点的智能悬浮气泡**
  - 弹出时绝不打断你正在敲的代码或文档；自动计算屏幕可用区（避开任务栏），边缘自动夹逼防出界、贴顶自动翻转到脚底
  - 左键点击话题气泡，直接带着当前话题进入独立聊天窗无缝续聊；右键气泡秒关
- **🧠 321 条离线语料 + 5 步小黄鸭调试台 + 一键清空记录**
  - **独立日常聊天窗**：26 类校园与生活场景优先级匹配，不依赖网络 API、零隐私泄露；顶部支持 **「清空记录」**，随时保持界面清爽
  - **独立 5 步小黄鸭调试窗**：按「明确目标 → 描述现状 → 缩小范围 → 检验假设 → 最小验证」引导你理清卡壳思路；点击 **「我顿悟啦！」** 可跨窗口遥控桌角小黄鸭冒爱心庆祝；同样支持 **「换个问题」** 与 **「清空记录」**（清空记录时保留当前调试进度）
- **⏰ 5 时段陪伴 + 45 分钟护眼休息提醒 + 🍅 25 分钟番茄钟**
  - 持续盯屏满 45 分钟优先温柔提醒起身远眺；支持 4 档提醒频率与一键勿扰模式
  - 右键一键开启/取消 **25 分钟专注番茄钟**（菜单实时显示剩余分钟数）
  - **🔔 完整专属提示音效**：开启番茄钟清脆上升提示音、番茄钟完成温暖“叮咚~”、定时/护眼提醒轻柔“叮~”、左键鸭叫短促喜感“噶！”，支持随时一键关闭音效

---

## 🚀 使用方式

### 方式一：手机端直达（安卓 & iPhone 免安装即用 / 原生 APK）
1. 手机浏览器打开：`https://dreamakerl.github.io/Little-Rubber-Duck/`
2. 添加到桌面像 App 一样使用（支持离线）：
   - **iPhone（Safari）**：点底部「分享」→「添加到主屏幕」
   - **安卓（Chrome / Edge）**：点右上角菜单 →「安装应用 / 添加到主屏幕」
3. 或前往 **[Releases (v2.0.0)](../../releases)** 直接下载原生安卓安装包 `LittleRubberDuck-Android.apk`（支持无 CORS 限制调用任意第三方 AI 中转接口）。

### 方式二：Windows 普通用户直接下载 `.exe`（免安装 Python！）
1. 点击本页面右侧的 **[Releases (v2.0.0)](../../releases)**（发行版）。
2. 下载最新版本的 `DesktopRubberDuck.exe`（独立单文件版，已打包全部运行环境、21 层 PNG / GIF 衣橱素材与全套音效）。
3. 双击即可直接运行！
   > 💡 首次运行若 Windows Defender 弹出“未知发布者”提示，点击 **「更多信息 → 仍要运行」** 即可（开源独立打包软件未购买商业签名均会触发此提示）。

### 方式三：开发者源码运行、测试与二次开发
```bash
# 1. 克隆本仓库
git clone https://github.com/DreamakerL/Little-Rubber-Duck.git
cd Little-Rubber-Duck

# 2. 安装唯一第三方依赖
pip install -r code/requirements.txt

# 3. 直接启动 Windows 桌面版小黄鸭
python code/main.py
```

#### 运行自动化测试（Python 桌面端 + Node 移动端）
```bash
# Python 桌面端 / 衣橱 / AI 客户端 / CI 配置测试
python -m unittest discover -s tests -v

# Node.js 移动端核心逻辑与 PWA 测试
node --test tests/test_mobile_core.mjs tests/test_mobile_pwa.mjs
```

#### 自己动手重新打包 `.exe`
双击根目录下的 `build_exe.bat`（会自动检测并安装 PyInstaller），打包完成后成品会生成在 `release/DesktopRubberDuck.exe`。

---

## 🎮 快捷操作一览

| 操作 | 效果 |
|---|---|
| **左键轻点**小黄鸭 | 默认摸头冒爱心 2 秒 + 随机撒娇回应；切为「叫一声（噶）」后，全服饰同步张嘴 + 短促喜感“噶！”音效 |
| **左键按住拖动** | 自由移动小黄鸭位置（自动隐藏旧气泡） |
| **左键双击**小黄鸭 | 打开独立日常聊天窗口 |
| **右键**小黄鸭 | 聊天 / 调试台 / 立刻聊 / **25 分钟番茄钟** / **自由换装衣橱…**（含 PNG/GIF 与 375 种混搭）/ **AI 对话设置…** / **左键点击反馈（摸头/叫一声）** / 提醒频率 / 勿扰 / **提示音效** / 退出 |
| **左键点气泡** | 带着气泡里的话题进入聊天窗续聊 |
| **右键点气泡** | 立即关闭当前气泡 |

---

## 📁 项目结构

```text
Little-Rubber-Duck/
├── code/
│   ├── main.py              # PySide6 图形界面主程序（桌面鸭、聊天窗、调试台、衣橱窗、AI 设置窗）
│   ├── duck_brain.py        # 纯 Python 幕后大脑（DialogueEngine + LifeScheduler + 321 条离线语料）
│   ├── wardrobe.py          # 共享 4 层自由换装数据模型（375 种组合 + 5 套预设 + 开心遮挡规则）
│   ├── ai_client.py         # 多协议 AI 客户端（4 种协议 + 11 个厂商预设 + 离线安全回退）
│   ├── settings_store.py    # 本地 settings.json 配置持久化（衣橱、AI 配置、偏好设置）
│   ├── requirements.txt     # 唯一依赖：PySide6-Essentials
│   └── assets/              # 母版底图、4 段提示/鸭叫音效、duck.ico 与 wardrobe/ 21 层透明 PNG/GIF 素材
├── mobile/
│   ├── package.json         # Capacitor 安卓工程配置与打包脚本
│   ├── capacitor.config.json# Capacitor 应用元数据（com.dreamakerl.littlerubberduck）
│   └── www/                 # 跨平台 PWA 与安卓 WebView 核心（HTML/CSS/JS、离线语料、精灵图、Service Worker）
├── tools/
│   ├── build_wardrobe_assets.py # 分层衣橱透明 PNG/GIF 与移动端精灵图生成脚本
│   └── export_corpus.py     # 将桌面端离线语料同步导出为 mobile/www/data/corpus.json
├── tests/
│   ├── test_duck_ui.py      # PySide6 自动化界面测试（衣橱、AI 设置、清空记录、PNG/GIF 切换）
│   ├── test_wardrobe_assets.py # 衣橱素材完整性与 375 组合测试
│   ├── test_ai_client.py    # 多协议 AI 客户端与错误回退单元测试
│   ├── test_ci_config.py    # GitHub Actions 工作流配置校验测试
│   ├── test_mobile_core.mjs # 移动端大脑、衣橱与 AI 客户端测试
│   └── test_mobile_pwa.mjs  # 移动端 PWA manifest、Service Worker 与离线缓存清单测试
├── .github/workflows/
│   ├── deploy-pages.yml     # 自动发布移动端 PWA 到 GitHub Pages
│   └── build-android-apk.yml# 自动通过 Capacitor + Gradle 构建原生安卓 APK
├── build_exe.bat            # 一键打包独立免依赖 Windows .exe 脚本
├── .gitignore               # Git 忽略规则（防止临时缓存、settings.json 与大体积产物误推入仓库）
├── LICENSE                  # MIT 开源协议
└── README.md                # 项目主页说明
```

---

## 🛠️ 后续计划（Roadmap）

- [x] 25 分钟迷你番茄钟倒计时 + 轻柔叮咚提示音效
- [x] 聊天窗与调试台手动清理聊天记录
- [x] PNG / 透明摇摆黄鸭 GIF 双外观风格切换与全套 6 款装扮 GIF
- [x] 本地 `settings.json` 配置持久化（重启记住皮肤、外观风格与勿扰设置）
- [x] 375 种自由换装衣橱（3 毛色 × 5 头饰 × 5 脸饰 × 5 颈饰，PNG/GIF 双同步）
- [x] 多协议 AI 在线对话（4 大协议 + 11 厂商预设 + 无 Key 静默离线兜底）
- [x] 安卓 & iPhone 跨平台移动端（GitHub Pages PWA 离线安装 + Actions 原生 APK）
- [x] 左键/轻点「摸头 / 叫一声（噶）」自由切换 + 全 375 套服饰张嘴造型 + 鸭叫/番茄钟启动音效 + GIF 毛线帽精准居中修复
- [ ] 半透明隐身模式与锁定位置开关
- [ ] 右下角系统托盘图标与一键归位

欢迎提交 **Issue** 提需求，或者点个右上角的 **⭐ Star** 支持一下！
