# 🦆 桌面小黄鸭（Desktop Rubber Duck）

> 一款基于 **Python 3 + PySide6 (Qt 6)** 开发的轻量级 Windows 桌面陪伴与「5 步小黄鸭调试法」助手。  
> 透明置顶、不抢键盘焦点、零联网延迟、开箱即用，陪你写代码、解 Bug、按时护眼休息！

![Python](https://img.shields.io/badge/Python-3.10%2B-3776AB?logo=python&logoColor=white)
![PySide6](https://img.shields.io/badge/GUI-PySide6%20(Qt%206)-41CD52?logo=qt&logoColor=white)
![Platform](https://img.shields.io/badge/Platform-Windows-0078D6?logo=windows&logoColor=white)
![License](https://img.shields.io/badge/License-MIT-F59E0B)

---

## 🎬 官方宣传片（2 分 08 秒正式版）

https://github.com/user-attachments/assets/9c6a65b6-7edf-4bcb-8df0-eda1ed69809c

> 📺 在线无法加载或想收藏原画？可前往 **[v1.0.0 Release](https://github.com/DreamakerL/Little-Rubber-Duck/releases/tag/v1.0.0)** 直接下载 **[1080p 高码率原画母版（27.7 MB）](https://github.com/DreamakerL/Little-Rubber-Duck/releases/download/v1.0.0/Little-Rubber-Duck-Promo-1080p.mp4)**。

---

## ✨ 核心功能

- **🎨 PNG / 摇摆动图 GIF 双外观风格 + 全套 5 皮肤 & 摸头爱心彩蛋**
  - 右键 **「外观风格」** 一键在 **经典静态（PNG）** 与 **摇摆动图（GIF）** 之间切换，切换时自动保留当前装扮
  - PNG 与透明黄鸭 GIF 均完整配齐 **5 套皮肤**（经典小黄鸭 / 酷炫黑墨镜 / 金色小皇冠 / 温暖红围巾 / 星空夜猫鸭）与 **摸头开心态**，GIF 模式下换装不断拍
  - 轻点小黄鸭触发摸头反馈（冒 3 颗小红心 2 秒 + 20 句随机治愈语）
- **🧲 丝滑防抖左键拖拽**
  - 6 像素曼哈顿距离防误触，区分「轻点摸头」与「拖动搬家」，松手位置零瞬移
- **💬 不抢焦点的智能悬浮气泡**
  - 弹出时绝不打断你正在敲的代码或文档；自动计算屏幕可用区（避开任务栏），边缘自动夹逼防出界、贴顶自动翻转到脚底
  - 左键点击话题气泡，直接带着当前话题进入独立聊天窗无缝续聊；右键气泡秒关
- **🧠 321 条离线语料 + 5 步小黄鸭调试台 + 一键清空记录**
  - **独立日常聊天窗**：26 类校园与生活场景优先级匹配，不依赖网络 API、零隐私泄露；顶部支持 **「清空记录」**，随时保持界面清爽
  - **独立 5 步小黄鸭调试窗**：按「明确目标 → 描述现状 → 缩小范围 → 检验假设 → 最小验证」引导你理清卡壳思路；点击 **「我顿悟啦！」** 可跨窗口遥控桌角小黄鸭冒爱心庆祝；同样支持 **「换个问题」** 与 **「清空记录」**（清空记录时保留当前调试进度）
- **⏰ 5 时段陪伴 + 45 分钟护眼休息提醒 + 🍅 25 分钟番茄钟**
  - 持续盯屏满 45 分钟优先温柔提醒起身远眺；支持 4 档提醒频率与一键勿扰模式
  - 右键一键开启/取消 **25 分钟专注番茄钟**（菜单实时显示剩余分钟数）
  - **🔔 轻柔不吵的提示音效**：定时/护眼提醒到点轻柔“叮~”一声，番茄钟完成温暖“叮咚~”双音提示，右键可随时关闭音效

---

## 🚀 两种使用方式

### 方式一：普通用户直接下载 `.exe`（免安装 Python！）
1. 点击本页面右侧的 **[Releases](../../releases)**（发行版）。
2. 下载最新版本的 `DesktopRubberDuck.exe`（独立单文件版，已打包全部运行环境与 PNG / GIF 全套皮肤）。
3. 双击即可直接运行！
   > 💡 首次运行若 Windows Defender 弹出“未知发布者”提示，点击 **「更多信息 → 仍要运行」** 即可（开源独立打包软件未购买商业签名均会触发此提示）。

### 方式二：开发者从源码运行 & 二次开发
```bash
# 1. 克隆本仓库
git clone https://github.com/DreamakerL/Little-Rubber-Duck.git
cd Little-Rubber-Duck

# 2. 安装唯一第三方依赖
pip install -r code/requirements.txt

# 3. 直接启动小黄鸭
python code/main.py
```

### 运行自动化界面测试
```bash
python -m unittest discover -s tests -v
```

### 自己动手重新打包 `.exe`
双击根目录下的 `build_exe.bat`（会自动检测并安装 PyInstaller），打包完成后成品会生成在 `release/DesktopRubberDuck.exe`。

---

## 🎮 快捷操作一览

| 操作 | 效果 |
|---|---|
| **左键轻点**小黄鸭 | 摸头冒爱心 2 秒（跟随当前 PNG / GIF 模式）+ 随机撒娇回应 |
| **左键按住拖动** | 自由移动小黄鸭位置（自动隐藏旧气泡） |
| **左键双击**小黄鸭 | 打开独立日常聊天窗口 |
| **右键**小黄鸭 | 聊天 / 调试台 / 立刻聊 / **25 分钟番茄钟** / **外观风格（PNG/GIF）** / 5 套皮肤 / 提醒频率 / 勿扰 / **提示音效** / 退出 |
| **左键点气泡** | 带着气泡里的话题进入聊天窗续聊 |
| **右键点气泡** | 立即关闭当前气泡 |

---

## 📁 项目结构

```text
Little-Rubber-Duck/
├── code/
│   ├── main.py              # PySide6 图形界面主程序（4 个独立窗口类 + 超详尽逐行新手注释）
│   ├── duck_brain.py        # 纯 Python 幕后大脑（DialogueEngine + LifeScheduler + 321 条离线语料）
│   ├── requirements.txt     # 唯一依赖：PySide6-Essentials
│   └── assets/              # 6 张高清透明 PNG + 6 套透明摇摆黄鸭 GIF + 提示音效 + duck.ico 图标
├── tests/
│   └── test_duck_ui.py      # PySide6 自动化界面单元测试（清空记录、PNG/GIF 切换与装扮验证）
├── build_exe.bat            # 一键打包独立免依赖 .exe 脚本
├── .gitignore               # Git 忽略规则（防止把临时缓存和大体积 .exe 误推入代码库）
├── LICENSE                  # MIT 开源协议
└── README.md                # 项目主页说明
```

---

## 🛠️ 后续计划（Roadmap）

- [x] 25 分钟迷你番茄钟倒计时 + 轻柔叮咚提示音效
- [x] 聊天窗与调试台手动清理聊天记录
- [x] PNG / 透明摇摆黄鸭 GIF 双外观风格切换与全套 6 款装扮 GIF
- [ ] 半透明隐身模式与锁定位置开关
- [ ] 本地 `settings.json` 配置持久化（重启记住皮肤、外观风格与勿扰设置）
- [ ] 右下角系统托盘图标与一键归位

欢迎提交 **Issue** 提需求，或者点个右上角的 **⭐ Star** 支持一下！
