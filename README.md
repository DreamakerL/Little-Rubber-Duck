<p align="center">
  <img src="code/assets/wardrobe/gif/coat_black.gif" width="82" alt="夜黑小鸭">
  <img src="code/assets/wardrobe/gif/coat_yellow_quack.gif" width="112" alt="张嘴的小黄鸭">
  <img src="code/assets/wardrobe/gif/coat_white_happy.gif" width="82" alt="开心的奶白小鸭">
</p>

<h1 align="center">桌面小黄鸭 · Desktop Rubber Duck</h1>

<p align="center">卡在一个 bug 上？讲给小鸭听。想歇一会儿？点它几下，听它嘎嘎叫。</p>

<p align="center">
  <a href="https://github.com/DreamakerL/Little-Rubber-Duck/releases/download/v2.0.1/DesktopRubberDuckv2.0.1.exe"><b>下载 Windows 版</b></a>　·　
  <a href="https://dreamakerl.github.io/Little-Rubber-Duck/"><b>手机网页版</b></a>　·　
  <a href="https://github.com/DreamakerL/Little-Rubber-Duck/releases/latest/download/LittleRubberDuck-Android.apk"><b>下载安卓 APK</b></a>
</p>

<p align="center">
  <a href="https://github.com/DreamakerL/Little-Rubber-Duck/releases/tag/v2.0.1">v2.0.1 更新说明</a>　·　
  <a href="https://github.com/user-attachments/assets/9c6a65b6-7edf-4bcb-8df0-eda1ed69809c">观看宣传片</a>　·　
  <a href="LICENSE">MIT 许可</a>
</p>

## 🦆 让小鸭连续嘎嘎叫

Windows 版默认单击摸头、双击聊天。想让每次点击都叫一声，改两项就好。

1. 右键小鸭，打开 **左键单击反馈**，选 **叫一声（嘎）**。
2. 再次右键，打开 **左键双击反馈**，选 **跟随单击（连点不聊天）**。

每次松手立即响一声，上一声可以自然收尾。想连续摸头，只要把第一项切回「摸头（冒爱心）」。重启后会保留选择。

手机端在 **设置 → 轻点小鸭反馈** 里选「叫一声（嘎）」，回到首页轻点小鸭。静音时仍会张嘴。

## 📱 让小鸭住到安卓桌面

1. 安装 [安卓 APK](https://github.com/DreamakerL/Little-Rubber-Duck/releases/latest/download/LittleRubberDuck-Android.apk)，打开 **设置 → 桌面小鸭**。
2. 在系统设置里找到「桌面小黄鸭」，允许 **显示在其他应用上层**，再返回应用。
3. 选好大小并确认开关已开启，然后回到手机主屏幕。

轻点小鸭可以摸头或嘎嘎叫，拖动能换位置，长按会回到应用。悬浮小鸭会记住位置，跟随应用里的穿搭、动图和静音设置。回到应用时会自动隐藏，避免挡住操作。

随时可以在设置里关掉悬浮窗。允许通知后，也可以直接点通知里的「收起小鸭」。部分系统界面会暂时隐藏悬浮窗。

> 跨应用悬浮仅适用于支持悬浮窗权限的 Android 6.0 及以上原生 APK。iPhone、iPad 和手机浏览器使用应用内陪伴。

## 📦 选一个版本

| 平台 | 使用方法 |
| --- | --- |
| Windows | 下载 [DesktopRubberDuckv2.0.1.exe](https://github.com/DreamakerL/Little-Rubber-Duck/releases/download/v2.0.1/DesktopRubberDuckv2.0.1.exe)，双击运行，无需安装 Python。 |
| iPhone / iPad | 用 Safari 打开[手机网页版](https://dreamakerl.github.io/Little-Rubber-Duck/)，轻点「分享 → 添加到主屏幕」。 |
| Android | 打开[手机网页版](https://dreamakerl.github.io/Little-Rubber-Duck/)，或下载 [安卓 APK](https://github.com/DreamakerL/Little-Rubber-Duck/releases/latest/download/LittleRubberDuck-Android.apk)。APK 由 GitHub Actions 构建，使用调试签名。 |

## 🎮 桌面操作

| 操作 | 小鸭的反应 |
| --- | --- |
| 左键单击 | 摸头冒爱心，或张嘴叫一声。 |
| 左键双击 | 可选打开聊天窗口、跟随单击或摸头一次。设为独立双击动作时，单击会等待系统双击判定。 |
| 按住左键拖动 | 移动小鸭，松手不触发点击。第二下按住也能拖动。 |
| 右键小鸭 | 打开聊天、调试台、衣橱和番茄钟。音效开关在「主动提醒设置」里。 |
| 点击话题气泡 | 左键接着聊，右键关闭。 |

## ✨ 还能怎么玩

![新版衣橱搭配，第一排为透明圆框眼镜与不同毛色、头饰和颈饰的组合](docs/wardrobe.png)

- **自由换装**　3 种毛色与头饰、脸饰、颈饰可组合出 375 套装扮，支持静态 PNG 和摇摆 GIF。
- **小黄鸭调试法**　说清目标、描述现状、缩小范围、检验假设，最后做一次最小验证。点「我顿悟啦！」让小鸭陪你庆祝。
- **专注与休息**　开启 25 分钟番茄钟，设置提醒频率，或切到勿扰模式。
- **离线陪伴**　内置 321 条语料，无需 API Key。需要在线对话时，可配置 OpenAI Chat Completions、OpenAI Responses、Anthropic Claude 或 Google Gemini。

> 设置和 API Key 保存在本机。启用在线对话后，消息会发送给你配置的服务商。请勿分享自己的设置文件。

<details>
<summary><b>🛠️ 从源码运行、测试和打包</b></summary>

### 桌面版

安装 Python 3.10 或更高版本，在仓库根目录运行以下命令。

```bash
python -m pip install -r code/requirements.txt
python code/main.py
```

界面使用 PySide6，鸭叫使用 [pygame-ce](https://pyga.me/) 混音。Windows 下双击 `build_exe.bat` 可生成 `release/DesktopRubberDuck.exe`。

### 手机网页版

```bash
python -m http.server 8000 --directory mobile/www
```

浏览器打开 [localhost:8000](http://localhost:8000/)。静态内容位于 `mobile/www/`，安卓项目由 [构建流程](.github/workflows/build-android-apk.yml) 生成。

本地构建安卓应用时，在 `mobile/` 下运行 `npm ci` 和 `npm run cap:add:android`。已有安卓工程时，改用 `npm run cap:sync` 同步代码和素材。这两个脚本会把悬浮窗插件写入 Capacitor 生成的工程，需安装 Python。

悬浮窗使用 Android 的 [TYPE_APPLICATION_OVERLAY](https://github.com/aosp-mirror/platform_frameworks_base/blob/android-14.0.0_r1/core/java/android/view/WindowManager.java#L2190-L2204) 和[前台服务](https://github.com/aosp-mirror/platform_frameworks_base/blob/android-14.0.0_r1/core/java/android/content/pm/ServiceInfo.java#L479-L525)，需要用户主动授权。

### 自动化测试

```bash
python -m pip install numpy Pillow PyYAML
python -m unittest discover -s tests -v
node --test tests/test_mobile_core.mjs tests/test_mobile_pwa.mjs
```

桌面测试会把连点时的混音写入临时文件，与原始鸭叫逐声比对。手机端测试需要 Node.js 20 或更高版本。

</details>

<details>
<summary><b>📁 项目结构</b></summary>

| 路径 | 内容 |
| --- | --- |
| `code/` | 桌面窗口、混音播放、对话与调试、衣橱、本地设置 |
| `code/assets/` | 图标、音效、PNG 和 GIF 分层素材 |
| `mobile/` | 手机网页、离线缓存与 Capacitor 配置 |
| `mobile/overlay/` | 安卓悬浮窗、原生动画和触控、模拟器测试 |
| `tools/` | 素材生成、语料导出与 Windows 版本信息 |
| `tests/` | Python 和 Node.js 测试 |
| `.github/workflows/` | 部署 GitHub Pages，构建并上传安卓 APK |

</details>
