"""
 6 个彼此独立、职责单一的窗口类：
1. SpeechBubble     : 头顶无焦点悬浮气泡
2. ChatDialog       : 独立普通聊天窗口
3. DebugDialog      : 独立小黄鸭调试窗口
4. WardrobeDialog   : 自由换装衣橱窗口
5. AISettingsDialog : 多协议 AI 对话设置窗口
6. DuckWindow       : 透明置顶小黄鸭主窗
"""

import math
import random
import sys
import time
import weakref
from pathlib import Path

try:
    import winsound                                                                 # Windows 标准库自带，用来异步播放轻柔的 .wav 提示音，无需额外第三方依赖
except ImportError:
    winsound = None

from PySide6.QtCore import Qt, QThread, QTimer, Signal
"""
Qt是核心常量命名空间，存放窗口标志、鼠标按键、图片缩放模式等常量，涉及属性访问和按位或(|)多开关叠加
QTimer负责计时，单位是ms，涉及对象实例化、信号连接、一次性模式
Signal负责自定义广播，支持定义类属性广播以及传入类型参数，例如Signal(str)
"""
from PySide6.QtGui import QAction, QActionGroup, QFont, QGuiApplication, QIcon, QImageReader, QPainter, QPixmap
"""
QPixmap负责处理图片对象，涉及到类型转换和字典存储
QIcon负责加载程序和窗口图标，涉及嵌套函数调用
QFont负责设置程序内部的字体，涉及实例化传参（字体+字号）
QGuiApplication负责查询显示器等底层图形环境，例如获取屏幕可用区域，涉及类方法的链式调用
QAction负责菜单中的可点击动作，例如皮肤按钮、开启勿扰等，涉及关键字参数
QActionGroup负责单选互斥编组，例如五套皮肤只能选一套，选中一套自动取消旧皮肤的勾
"""
from PySide6.QtWidgets import (
    QApplication, QButtonGroup, QCheckBox, QComboBox, QDialog, QFormLayout,
    QHBoxLayout, QLabel, QLayout, QLineEdit, QMenu, QPushButton, QTextEdit,
    QVBoxLayout, QWidget,
)
"""
QApplication负责GUI总控，启动main函数事件循环
QWidget负责创建可视化界面，搭空白画布，SpeechBubble和DuckWindow是继承自QWidget的子类
QDialog专门用于做弹窗对话窗口，自带标题、关闭按钮和esc关闭等特性，是ChatDialog和DebugDialog的父类
QVBoxLayout、QHBoxLayout分别是垂直和水平布局管理器，可将排布好的控件装入self窗口
QLayout是布局基类，这里使用其常量QLayout.SetFixedSize让气泡大小随文字自动缩放
QLabel负责贴标签（展示牌），既可贴文字也可贴图片，气泡内贴文字，小黄鸭主窗贴png图片
QTextEdit负责多行文本展示框，即用于聊天窗口的聊天记录展示，用.append()添加记录
QLineEdit负责单行文本框，用于聊天窗口的底部打字框，支持.text()读取.clear()清空.setFocus()自动获取焦点
QPushButton负责创建可点击的按钮
QMenu创建右键弹出的菜单
"""

from ai_client import (
    MAX_HISTORY_MESSAGES,
    PROTOCOLS,
    PROVIDER_PRESETS,
    AIConfig,
    AIError,
    send_chat,
    test_connection,
)
from duck_audio import QuackPlayer
from duck_brain import INTERVALS, PET_RESPONSES, SKINS, DialogueEngine, LifeScheduler
from settings_store import load_settings, save_settings
from wardrobe import (
    COATS,
    DEFAULT_WARDROBE,
    FACEWEARS,
    HEADWEARS,
    NECKWEARS,
    WardrobeState,
    random_wardrobe,
)

DUCK_SIZE = 150
WARDROBE_PREVIEW_SIZE = 180
POMODORO_MINUTES = 25                                                               # 番茄钟默认专注时长（分钟）
APPEARANCE_MODES = {                                                                # 小黄鸭外观风格字典（静态 PNG / 摇摆 GIF）
    "png": "经典静态（PNG）",
    "gif": "摇摆动图（GIF）",
}
WARDROBE_MODE_LABELS = {
    "png": "经典静态 PNG",
    "gif": "摇摆动图 GIF",
}
LEFT_CLICK_ACTIONS = {
    "pet": "摸头（冒爱心）",
    "quack": "叫一声（嘎）",
}
DOUBLE_CLICK_ACTIONS = {
    "chat": "打开聊天窗口",
    "repeat": "跟随单击（连点不聊天）",
    "pet": "摸头一次",
}


def resource_path(rel_path):                                                        # 同时兼容纯源码运行与 PyInstaller 打包后的 .exe（打包后资源解压在 sys._MEIPASS 临时目录）
    base = Path(getattr(sys, "_MEIPASS", Path(__file__).resolve().parent))
    return base / rel_path


def load_gif_frames(gif_path, size=DUCK_SIZE):                                      # 使用 Qt 原生 QImageReader 预解码透明 GIF 每一帧并抗锯齿缩放，不额外增加第三方依赖
    reader = QImageReader(str(gif_path))
    frames = []
    delay = 50
    while True:
        img = reader.read()
        if img.isNull():
            break
        if len(frames) == 0 and reader.nextImageDelay() > 0:
            delay = reader.nextImageDelay()
        pix = QPixmap.fromImage(img).scaled(size, size, Qt.KeepAspectRatio, Qt.SmoothTransformation)
        frames.append(pix)
    return frames, delay


def compose_layers(layers, size=DUCK_SIZE):                                         # 按传入顺序叠加多层透明 QPixmap（毛色 → 颈饰 → 脸饰 → 头饰）
    canvas = QPixmap(size, size)
    canvas.fill(Qt.transparent)
    painter = QPainter(canvas)
    painter.setRenderHint(QPainter.SmoothPixmapTransform, True)
    for layer in layers:
        if layer is not None and not layer.isNull():
            painter.drawPixmap(0, 0, size, size, layer)
    painter.end()
    return canvas


def _wardrobe_layer_names():
    names = []
    for coat in COATS:
        names.append(f"coat_{coat}")
        names.append(f"coat_{coat}_happy")
        names.append(f"coat_{coat}_quack")
    for key in HEADWEARS:
        if key != "none":
            names.append(f"head_{key}")
    for key in FACEWEARS:
        if key != "none":
            names.append(f"face_{key}")
    for key in NECKWEARS:
        if key != "none":
            names.append(f"neck_{key}")
    return tuple(names)


class WardrobeRenderer:
    """预加载 21 张分层 PNG 与 21 份分层 GIF（含普通/开心/张嘴嘎），并按槽位顺序实时合成。"""

    def __init__(self, size=DUCK_SIZE):
        self.size = size
        self.png_layers = {}
        self.gif_layers = {}
        self.gif_delay_ms = 50
        for name in _wardrobe_layer_names():
            png_path = resource_path(f"assets/wardrobe/png/{name}.png")
            if png_path.exists():
                pix = QPixmap(str(png_path))
                if not pix.isNull():
                    self.png_layers[name] = pix.scaled(
                        size, size, Qt.KeepAspectRatio, Qt.SmoothTransformation
                    )
            gif_path = resource_path(f"assets/wardrobe/gif/{name}.gif")
            if gif_path.exists():
                frames, delay = load_gif_frames(gif_path, size)
                if frames:
                    self.gif_layers[name] = frames
                    if name == "coat_yellow":
                        self.gif_delay_ms = delay

    def _resolve_expression(self, is_happy: bool = False, expression: str | None = None) -> str:
        if expression in ("normal", "happy", "quack"):
            return expression
        return "happy" if is_happy else "normal"

    def _layer_keys(self, state: WardrobeState, is_happy: bool = False, expression: str | None = None):
        expr = self._resolve_expression(is_happy=is_happy, expression=expression)
        if expr == "happy":
            coat_key = f"coat_{state.coat}_happy"
        elif expr == "quack":
            coat_key = f"coat_{state.coat}_quack"
        else:
            coat_key = f"coat_{state.coat}"
        keys = [coat_key]
        if state.neckwear != "none":
            keys.append(f"neck_{state.neckwear}")
        vis_face = state.visible_facewear(expr == "happy")
        if vis_face != "none":
            keys.append(f"face_{vis_face}")
        if state.headwear != "none":
            keys.append(f"head_{state.headwear}")
        return keys

    def compose_state_png(self, state: WardrobeState, is_happy: bool = False, expression: str | None = None):
        layers = [
            self.png_layers.get(key)
            for key in self._layer_keys(state, is_happy=is_happy, expression=expression)
        ]
        return compose_layers(layers, size=self.size)

    def compose_state_gif(self, state: WardrobeState, is_happy: bool = False, expression: str | None = None):
        frame_lists = [
            self.gif_layers.get(key)
            for key in self._layer_keys(state, is_happy=is_happy, expression=expression)
        ]
        frame_lists = [frames for frames in frame_lists if frames]
        if not frame_lists:
            return []
        frame_count = len(frame_lists[0])
        return [
            compose_layers(
                [frames[idx % len(frames)] for frames in frame_lists],
                size=self.size,
            )
            for idx in range(frame_count)
        ]


def play_chime(filename="chime.wav"):                                               # 异步播放 assets/ 下轻柔的“叮~”提示音（SND_ASYNC 不阻塞主界面事件循环）
    if winsound is None:
        return
    wav_path = resource_path(f"assets/{filename}")
    try:
        if wav_path.exists():
            winsound.PlaySound(str(wav_path), winsound.SND_FILENAME | winsound.SND_ASYNC)
        else:
            winsound.MessageBeep(winsound.MB_OK)
    except RuntimeError:
        pass


    
class SpeechBubble(QWidget):                                                        # 不抢占键盘焦点的圆角悬浮气泡
    """
    作为子类，继承了QWidget的方法，包括show() hide() move()以及各种创建空白窗口的方法
    """

    clicked = Signal(str)                                                           # 设置clicked频道，在频道中每次对话需要附字符串

    def __init__(self):                                                             # __init__为初始化工作，创建实例时自动执行
        super().__init__()                                                          # super()调用父类QWidget的__init__完成底层窗口初始化；不传parent(默认None)表示独立顶层窗口
        self.setWindowFlags(
            Qt.Tool | Qt.FramelessWindowHint | Qt.WindowStaysOnTopHint | Qt.WindowDoesNotAcceptFocus
        )                                                                           # 设置窗口特性：作为工具、无边框、保持在窗口上方、不接受焦点(不影响当前光标)
        self.setAttribute(Qt.WA_TranslucentBackground, True)    
        self.setAttribute(Qt.WA_ShowWithoutActivating, True)                        # Attribute:属性，分别是透明背景和不激活窗口，确保不影响当前窗口
        self.current_text = ""
        self.clickable = True                                                       # 在创建实例时先设置两个实例属性，预设好初始类型
                
        layout = QVBoxLayout(self)                                                  # 用QVBoxLayout创建一个垂直布局盒子，传self指将盒子放于气泡窗口内部
        layout.setContentsMargins(4, 4, 4, 4)                                       # 设置盒子边距上下左右均为4，防止到气泡外边
        layout.setSizeConstraint(QLayout.SetFixedSize)                              # 盒子大小随字数变化，Constraint:约束，Fixed确保窗口大小无法更改
        """
    Attention：这里不用self.layout=是因为父类QWidget本身带.layout()方法，用来查询这个窗口装着哪个盒子
    但由于这里layout是局部变量，只存在于初始化过程中，后续调用盒子必须使用self.layout()方法
    存在self上的属性，在当前实例的各个方法里都能访问
        """

        self.label = QLabel()                                                       # 往self实例上挂一个展示牌，展示牌是QLabel的实例
        self.label.setWordWrap(True)                                                # 开启展示牌自动换行
        self.label.setMaximumWidth(250)                                             # 设置最大宽度250pixel，配合自动换行使用
        self.label.setStyleSheet(      
            "background:#FFFDF5; border:2px solid #F0C44B; border-radius:12px;""padding:9px 12px; color:#332A1E; font-size:13px;")
    #设置展示牌样式：背景颜色、边框、圆边角、上下/左右边距、字体颜色、字号
        
        
        layout.addWidget(self.label)                                                # 将展示牌嵌入layout盒子中从而使文字在盒子中显示，且label的大小随layout调整

        self.timer = QTimer(self)                                                   # 随self创建一个闹钟实例(属于self的实例属性)，传self让self窗口托管
        self.timer.setSingleShot(True)                                              # 允许设置一次性闹钟(QTimer闹钟默认循环)
        self.timer.timeout.connect(self.hide)                                       # 小知识：connect后必跟方法/函数本身，满足前置条件再执行
        """
    self.hide指这个方法本身，connect将方法本身连接到timeout信号，等timeout触发时自动执行方法；如果误写成self.hide()，Python会立刻先执行它，再把返回值None传给connect导致报错
    .timeout是QTimer类下的内置信号，用属性方法访问时，返回的是“信号插口对象”，可以在后面接.connect方法
        """

    def show_message(self, text, anchor, clickable=True):                   # 先预设三个形参：文本、锚点(在下文为小黄鸭主窗的位置)、可点击性(默认可)，后续调用方法时传入实参
        self.current_text = text        
        self.clickable = clickable                                                  # 将临时实参传给上文提前设好的实例属性储存起来,方便后续调用
        tip = "\n（点击接着聊 · 右键关闭）" if clickable else ""                      # 三元表达式，执行+条件+否则···
        self.label.setText(text + tip)                                              # 把拼接后的字符串再传给上文的label文字展示牌
        
        self.layout().invalidate()  
        self.layout().activate()
        size = self.sizeHint()      
        self.resize(size)                                                           # size是sizeHint()返回的QSize实例(带.width()/.height()方法)；self.resize()是窗口自身的方法，用来按该尺寸调整气泡大小
        """
    以上四行的意义在于，在移动self气泡窗口之前先把它身上的layout，即布局框的大小重新设置一遍
    作废→激活，然后调用QWidget自带的sizehint方法算最佳大小，最后重新调整气泡规格
        """
    
        sr = QGuiApplication.primaryScreen().availableGeometry()                    # sr=Screen Rect 屏幕可用范围(自动避开任务栏)，sr是QRect类的实例，带.left()/.right()/.top()等方法
        bx = max(sr.left() + 8, min(sr.right() - size.width() - 8, anchor.center().x() - size.width() // 2))  
        """
    下文 pet_duck / on_remind 等处会将 self.frameGeometry() 传给 anchor，它是一个 QRect 矩形框，anchor.center() 取小黄鸭中心点
    先算理想的气泡左上角 X 坐标（小黄鸭中轴 - 气泡宽度 // 2），再用 min/max 夹在屏幕左右 8 像素安全护栏之内
        """
        by = anchor.top() - size.height() - 8                                       # 屏幕Y轴越往下数字越大，默认贴在小黄鸭头顶上方8像素（减去气泡高度得到左上角Y）
        if by < sr.top() + 8:   
            by = anchor.bottom() + 8                                                # 如果气泡顶边离屏幕可用区顶部不足8像素（头顶放不下），就自动翻到小黄鸭脚底
        self.move(bx, by)                                                           # 在Qt里的move移动的是左上角的坐标
        self.show()             
        self.timer.start(8000)                                                      # 设置闹钟计时，8000ms后自动触发self.hide()  

    def mousePressEvent(self, event):
        """
    这里是重写(override)：父类QWidget自带一系列Event钩子方法，这里覆盖它来定制点击气泡后的行为
    程序运行在app.exec()事件循环里，鼠标点击屏幕后，Qt根据点击坐标找到对应窗口，
    自动把本次点击信息打包成一个QMouseEvent实例，作为实参传给mousePressEvent的形参event
    此处的event就是QtGui.QMouseEvent类的实例，因为不是由我们手动创建，所以开头无需import它，
    但可以直接对event调用QMouseEvent自带的方法.button()，得知此刻按下了鼠标哪个键
        """
        self.timer.stop()       
        self.hide()
        if event.button() == Qt.LeftButton and self.clickable and self.current_text:
            self.clicked.emit(self.current_text)                                    # 将上文的self.current_text字符串发送到clicked频道


_ACTIVE_WORKERS = set()
_WORKER_OWNERS = {}


def _track_worker(worker: QThread, owner_list: list):
    owner_list.append(worker)
    _ACTIVE_WORKERS.add(worker)
    _WORKER_OWNERS[id(worker)] = owner_list
    worker_ref = weakref.ref(worker)
    worker.finished.connect(
        lambda ref=worker_ref: _on_worker_finished(ref),
        Qt.QueuedConnection,
    )


def _on_worker_finished(worker_ref):
    worker = worker_ref()
    if worker is not None:
        _release_worker(worker)


def _release_worker(worker: QThread):
    try:
        if worker.isRunning():
            if not worker.wait(1000):
                worker_ref = weakref.ref(worker)
                QTimer.singleShot(50, lambda ref=worker_ref: _on_worker_finished(ref))
                return
    except RuntimeError:
        pass
    owner_list = _WORKER_OWNERS.pop(id(worker), None)
    if owner_list is not None and worker in owner_list:
        owner_list.remove(worker)
    _ACTIVE_WORKERS.discard(worker)
    try:
        worker.deleteLater()
    except RuntimeError:
        pass


def _drain_active_workers(timeout_ms: int = 1500):
    workers = list(_ACTIVE_WORKERS)
    if not workers:
        return
    for worker in workers:
        try:
            worker.requestInterruption()
            worker.quit()
        except RuntimeError:
            pass
    deadline = time.monotonic() + max(0, timeout_ms) / 1000.0
    for worker in workers:
        try:
            if worker.isRunning():
                remaining_ms = max(0, int((deadline - time.monotonic()) * 1000))
                if remaining_ms > 0:
                    worker.wait(remaining_ms)
        except RuntimeError:
            pass
        try:
            still_running = worker.isRunning()
        except RuntimeError:
            still_running = False
        if not still_running:
            _release_worker(worker)


def _format_mode_badge(cfg):
    if cfg is not None and cfg.is_ready():
        model_name = cfg.model.strip()
        if len(model_name) > 22:
            model_name = model_name[:21] + "…"
        return (
            f"AI · {model_name}",
            "QPushButton { background:#E6F7EE; border:1px solid #8CD1AF; border-radius:10px;"
            "  padding:2px 8px; color:#1E6B47; font-size:12px; }"
            "QPushButton:hover { background:#D6F0E3; }",
        )
    return (
        "离线语料 · 配置AI",
        "QPushButton { background:#F5F3EC; border:1px solid #D8D1C0; border-radius:10px;"
        "  padding:2px 8px; color:#665D4C; font-size:12px; }"
        "QPushButton:hover { background:#ECE7D8; }",
    )


class AIWorker(QThread):
    """后台异步对话线程，避免网络请求阻塞小黄鸭动画、拖拽与番茄钟。"""

    finished_reply = Signal(int, str, str)

    def __init__(
        self,
        request_id: int,
        cfg: AIConfig,
        history: list[dict],
        user_text: str,
        mode: str = "chat",
        parent=None,
    ):
        super().__init__(parent)
        self.request_id = request_id
        self.cfg = cfg
        self.history = history
        self.user_text = user_text
        self.mode = mode

    def run(self):
        try:
            reply = send_chat(self.cfg, self.history, self.user_text, mode=self.mode)
            if not self.isInterruptionRequested():
                self.finished_reply.emit(self.request_id, reply, "")
        except AIError as exc:
            if not self.isInterruptionRequested():
                self.finished_reply.emit(self.request_id, "", str(exc))
        except Exception as exc:
            if not self.isInterruptionRequested():
                self.finished_reply.emit(self.request_id, "", f"请求异常：{exc}")


class AITestWorker(QThread):
    """后台异步连接测试线程。"""

    finished_test = Signal(int, bool, str)

    def __init__(self, request_id: int, cfg: AIConfig, parent=None):
        super().__init__(parent)
        self.request_id = request_id
        self.cfg = cfg

    def run(self):
        try:
            reply = test_connection(self.cfg)
            if not self.isInterruptionRequested():
                self.finished_test.emit(self.request_id, True, reply)
        except AIError as exc:
            if not self.isInterruptionRequested():
                self.finished_test.emit(self.request_id, False, str(exc))
        except Exception as exc:
            if not self.isInterruptionRequested():
                self.finished_test.emit(self.request_id, False, f"请求异常：{exc}")


class AISettingsDialog(QDialog):
    """多协议 AI 对话设置窗口：支持 4 种协议、预设快速填充与连通性测试。"""

    def __init__(self, initial_config: AIConfig, on_save=None, parent=None):
        super().__init__(parent)
        self.on_save = on_save
        self._base_config = initial_config
        self._workers = []
        self._test_seq = 0
        self._pending_test_id = None
        self._active_test_worker = None

        self.setWindowTitle("小黄鸭 AI 对话设置")
        self.resize(500, 440)
        self.setStyleSheet(
            "QDialog { background:#FFFCF2; }"
            "QLabel { color:#332A1E; }"
            "QCheckBox { color:#332A1E; }"
            "QLineEdit, QComboBox, QTextEdit { background:#FFFFFF; border:1px solid #E5D4A6;"
            "  border-radius:6px; padding:4px 8px; color:#332A1E; }"
            "QPushButton { background:#FFFFFF; border:1px solid #E5D4A6; border-radius:8px;"
            "  padding:5px 12px; color:#332A1E; }"
            "QPushButton:hover { background:#FFF5D6; border-color:#E8B943; }"
            "QPushButton:disabled { background:#F4F1E8; color:#9C927E; }"
        )

        root = QVBoxLayout(self)
        root.setSpacing(12)
        root.setContentsMargins(18, 16, 18, 16)

        self.enabled_check = QCheckBox(
            "启用 AI 在线对话（关闭或未填 Key 时自动使用内置 321 条离线语料）"
        )
        root.addWidget(self.enabled_check)

        form = QFormLayout()
        form.setSpacing(10)

        self.preset_combo = QComboBox()
        for key, info in PROVIDER_PRESETS.items():
            self.preset_combo.addItem(info["name"], key)
        self.preset_combo.currentIndexChanged.connect(self._on_preset_changed)
        form.addRow("服务商预设：", self.preset_combo)

        self.protocol_combo = QComboBox()
        for key, label in PROTOCOLS.items():
            self.protocol_combo.addItem(label, key)
        form.addRow("接口协议：", self.protocol_combo)

        self.base_url_edit = QLineEdit()
        self.base_url_edit.setPlaceholderText("例如 https://api.deepseek.com/v1")
        form.addRow("接口地址：", self.base_url_edit)

        key_row = QHBoxLayout()
        key_row.setSpacing(6)
        self.api_key_edit = QLineEdit()
        self.api_key_edit.setEchoMode(QLineEdit.Password)
        self.api_key_edit.setPlaceholderText("本地 Ollama 可留空，其余服务商请填写 API Key")
        self.toggle_key_btn = QPushButton("显示")
        self.toggle_key_btn.setFixedWidth(56)
        self.toggle_key_btn.setAutoDefault(False)
        self.toggle_key_btn.clicked.connect(self._toggle_api_key_visibility)
        key_row.addWidget(self.api_key_edit, 1)
        key_row.addWidget(self.toggle_key_btn)
        form.addRow("API Key：", key_row)

        self.model_edit = QLineEdit()
        self.model_edit.setPlaceholderText("例如 deepseek-chat / gpt-4o-mini / gemini-2.5-flash")
        form.addRow("模型名称：", self.model_edit)

        prompt_col = QVBoxLayout()
        prompt_col.setSpacing(6)
        self.system_prompt_edit = QTextEdit()
        self.system_prompt_edit.setFixedHeight(80)
        self.system_prompt_edit.setPlaceholderText("留空则使用默认温柔治愈小黄鸭人设")
        reset_prompt_row = QHBoxLayout()
        reset_prompt_row.addStretch(1)
        reset_prompt_btn = QPushButton("恢复默认人设")
        reset_prompt_btn.setAutoDefault(False)
        reset_prompt_btn.clicked.connect(self.system_prompt_edit.clear)
        reset_prompt_row.addWidget(reset_prompt_btn)
        prompt_col.addWidget(self.system_prompt_edit)
        prompt_col.addLayout(reset_prompt_row)
        form.addRow("聊天人设：", prompt_col)

        root.addLayout(form)

        self.status_label = QLabel("")
        self.status_label.setWordWrap(True)
        root.addWidget(self.status_label)

        root.addStretch(1)

        btn_row = QHBoxLayout()
        btn_row.setSpacing(8)
        self.test_btn = QPushButton("测试连接")
        self.test_btn.setAutoDefault(False)
        self.test_btn.clicked.connect(self.on_test_connection)
        btn_row.addWidget(self.test_btn)
        btn_row.addStretch(1)
        cancel_btn = QPushButton("取消")
        cancel_btn.setAutoDefault(False)
        cancel_btn.clicked.connect(self.reject)
        self.save_btn = QPushButton("保存")
        self.save_btn.setDefault(True)
        self.save_btn.setStyleSheet(
            "QPushButton { background:#FFE28A; border:1px solid #D49B1A;"
            "  border-radius:8px; padding:5px 14px; color:#2B2112; font-weight:bold; }"
            "QPushButton:hover { background:#FFD86B; }"
        )
        self.save_btn.clicked.connect(self.on_save_clicked)
        btn_row.addWidget(cancel_btn)
        btn_row.addWidget(self.save_btn)
        root.addLayout(btn_row)

        self.sync_config(initial_config)

    def sync_config(self, cfg: AIConfig):
        self._cancel_pending_test()
        self._base_config = cfg
        self.enabled_check.setChecked(cfg.enabled)

        self.preset_combo.blockSignals(True)
        preset_idx = self.preset_combo.findData(cfg.provider_preset)
        self.preset_combo.setCurrentIndex(preset_idx if preset_idx >= 0 else 0)
        self.preset_combo.blockSignals(False)

        proto_idx = self.protocol_combo.findData(cfg.protocol)
        self.protocol_combo.setCurrentIndex(proto_idx if proto_idx >= 0 else 0)

        self.base_url_edit.setText(cfg.base_url)
        self.api_key_edit.setText(cfg.api_key)
        self.api_key_edit.setEchoMode(QLineEdit.Password)
        self.toggle_key_btn.setText("显示")
        self.model_edit.setText(cfg.model)
        self.system_prompt_edit.setPlainText(cfg.system_prompt)
        self.status_label.setText("")

    def _on_preset_changed(self):
        preset_key = self.preset_combo.currentData()
        if preset_key == "custom" or preset_key not in PROVIDER_PRESETS:
            return
        preset = PROVIDER_PRESETS[preset_key]
        proto_idx = self.protocol_combo.findData(preset["protocol"])
        if proto_idx >= 0:
            self.protocol_combo.setCurrentIndex(proto_idx)
        self.base_url_edit.setText(preset["base_url"])
        self.model_edit.setText(preset["model"])

    def _toggle_api_key_visibility(self):
        if self.api_key_edit.echoMode() == QLineEdit.Password:
            self.api_key_edit.setEchoMode(QLineEdit.Normal)
            self.toggle_key_btn.setText("隐藏")
        else:
            self.api_key_edit.setEchoMode(QLineEdit.Password)
            self.toggle_key_btn.setText("显示")

    def build_config(self) -> AIConfig:
        return AIConfig(
            enabled=self.enabled_check.isChecked(),
            provider_preset=self.preset_combo.currentData() or "custom",
            protocol=self.protocol_combo.currentData() or "openai_chat",
            base_url=self.base_url_edit.text().strip(),
            api_key=self.api_key_edit.text().strip(),
            model=self.model_edit.text().strip(),
            system_prompt=self.system_prompt_edit.toPlainText().strip(),
            temperature=self._base_config.temperature,
            timeout_sec=self._base_config.timeout_sec,
        )

    def on_test_connection(self):
        if self._pending_test_id is not None:
            return
        cfg = self.build_config()
        self._test_seq += 1
        req_id = self._test_seq
        self._pending_test_id = req_id
        self.test_btn.setEnabled(False)
        self.test_btn.setText("测试中…")
        self.status_label.setStyleSheet("color:#6B5B3E;")
        self.status_label.setText("正在测试连接…")

        worker = AITestWorker(req_id, cfg)
        self._active_test_worker = worker
        worker.finished_test.connect(self._on_test_finished, Qt.QueuedConnection)
        _track_worker(worker, self._workers)
        worker.start()

    def _on_test_finished(self, req_id: int, ok: bool, message: str):
        if req_id != self._pending_test_id:
            return
        self._pending_test_id = None
        self._active_test_worker = None
        self.test_btn.setEnabled(True)
        self.test_btn.setText("测试连接")
        if ok:
            self.status_label.setStyleSheet("color:#2E7D32;")
            self.status_label.setText(f"连接成功：{message}")
        else:
            self.status_label.setStyleSheet("color:#C94A38;")
            self.status_label.setText(f"连接失败：{message}")

    def _cancel_pending_test(self):
        self._test_seq += 1
        self._pending_test_id = None
        worker = self._active_test_worker
        self._active_test_worker = None
        if worker is not None:
            try:
                worker.requestInterruption()
                worker.finished_test.disconnect(self._on_test_finished)
            except (RuntimeError, TypeError):
                pass
        self.test_btn.setEnabled(True)
        self.test_btn.setText("测试连接")

    def on_save_clicked(self):
        cfg = self.build_config()
        if self.on_save is not None:
            self.on_save(cfg)
        self.accept()

    def done(self, result):
        self._cancel_pending_test()
        super().done(result)

    def closeEvent(self, event):
        self._cancel_pending_test()
        super().closeEvent(event)


class ChatDialog(QDialog):
    """独立普通聊天窗口：只管日常闲聊和生活陪伴。"""

    def __init__(self, engine, get_ai_config=None, on_open_ai_settings=None):
        super().__init__()
        self.engine = engine
        self.get_ai_config = get_ai_config
        self.on_open_ai_settings = on_open_ai_settings
        self.history = []
        self._request_seq = 0
        self._pending_request_id = None
        self._pending_user_text = ""
        self._active_reply_worker = None
        self._workers = []

        self.setWindowTitle("和鸭鸭聊聊生活")
        self.resize(460, 440)                                                       # 先设定一个大小，但是支持用户更改

        root = QVBoxLayout(self)                                                    # 与上一个class中的layout类似，初始化一个跟随self的垂直布局盒子
        top = QHBoxLayout()
        top.addWidget(QLabel("和鸭鸭聊聊今天的心情或日常："))
        top.addStretch(1)
        self.mode_btn = QPushButton()
        self.mode_btn.clicked.connect(self._open_ai_settings)
        clear_btn = QPushButton("清空记录")
        clear_btn.clicked.connect(self.clear_history)
        top.addWidget(self.mode_btn)
        top.addWidget(clear_btn)
        root.addLayout(top)

        self.box = QTextEdit()                                                      # 创建多行文本框作为实例属性(后续open_chat和on_send都要读写它)，下文addWidget会自动把它归入self管理
        self.box.setReadOnly(True)
        root.addWidget(self.box)                                                    # 把多行显示框塞入root盒子里

        bottom = QHBoxLayout()                                                      # 准备塞入root底部的水平排布子盒子，后续不再访问，所以设局部变量即可
        self.input = QLineEdit()                                                    # 初始化一个单行文本框作为输入框，由于后续还要读写和聚焦，故存为实例属性
        self.input.setPlaceholderText("说说今天的心情或琐事，按回车发送……")            # 输入框为空时的灰字提示
        self.input.returnPressed.connect(self.on_send)                              # returnPressed是QLineEdit自带的内置信号，按下回车时自动触发self.on_send
        self.send_btn = QPushButton("发送")                                         # 创建带文字"发送"的QPushButton按钮实例
        self.send_btn.clicked.connect(self.on_send)                                 # clicked是QPushButton自带的内置信号，被点击时同样触发self.on_send

        bottom.addWidget(self.input)
        bottom.addWidget(self.send_btn)
        root.addLayout(bottom)                                                      # 将这两个控件塞入bottom盒子，再将bottom盒子作为子盒子塞入root
        for btn in (self.mode_btn, clear_btn, self.send_btn):
            btn.setAutoDefault(False)                                               # 禁止 QDialog 默认按钮劫持回车键（避免按 Enter 误触 mode_btn 弹出 AI 配置窗或重复发送）
            btn.setDefault(False)
        self.refresh_mode_badge()
        """
        注意区分addLayout和addWidget：塞入布局盒子用前者，塞入控件用后者
        """

    def refresh_mode_badge(self):
        cfg = self.get_ai_config() if self.get_ai_config else None
        text, style = _format_mode_badge(cfg)
        self.mode_btn.setText(text)
        self.mode_btn.setStyleSheet(style)

    def _open_ai_settings(self):
        if self.on_open_ai_settings is not None:
            self.on_open_ai_settings()

    def open_chat(self, opening_topic=None):
        self.refresh_mode_badge()
        if opening_topic:
            self.box.append("小黄鸭：" + opening_topic + "\n")                               # 如果传了参数(点击气泡)触发方法→则在聊天记录框后添加“小黄鸭：···”
        elif not self.box.toPlainText():
            self.box.append("小黄鸭：咕嘎~ 想吐槽作业、聊聊日常，还是随便发发呆？我都在听！\n")   # 如果未传参数触发方法→且聊天记录框还是空白(用toPlainText取纯文本，not取反)，则“小黄鸭：···”
        self.show()
        self.raise_()
        self.activateWindow()
        self.input.setFocus()                                                       # 四个常用指令，显示、升起、激活、设置焦点到输入框

    def on_send(self):
        if self._pending_request_id is not None:
            return
        text = self.input.text().strip()
        self.input.clear()
        if not text:
            return
        self.box.append("我：" + text)
        cfg = self.get_ai_config() if self.get_ai_config else None
        if cfg is None or not cfg.is_ready():
            self.box.append("小黄鸭：" + self.engine.reply_chat(text) + "\n")        # 离线模式或未就绪时直接走内置语料，零网络请求
            return
        self._start_ai_request(cfg, text)

    def _start_ai_request(self, cfg: AIConfig, user_text: str):
        self._request_seq += 1
        req_id = self._request_seq
        self._pending_request_id = req_id
        self._pending_user_text = user_text
        self.send_btn.setEnabled(False)
        self.send_btn.setText("思考中…")

        worker = AIWorker(req_id, cfg, list(self.history), user_text, mode="chat")
        self._active_reply_worker = worker
        worker.finished_reply.connect(self._on_ai_reply, Qt.QueuedConnection)
        _track_worker(worker, self._workers)
        worker.start()

    def _on_ai_reply(self, req_id: int, reply: str, error_msg: str):
        if req_id != self._pending_request_id:
            return
        user_text = self._pending_user_text
        self._pending_request_id = None
        self._pending_user_text = ""
        self._active_reply_worker = None
        self.send_btn.setEnabled(True)
        self.send_btn.setText("发送")
        if error_msg:
            self.box.append(f"（提示：{error_msg}，已自动切回离线语料回应~）")
            fallback = self.engine.reply_chat(user_text)
            self.box.append("小黄鸭：" + fallback + "\n")
            return
        self.box.append("小黄鸭：" + reply + "\n")
        self.history.append({"role": "user", "content": user_text})
        self.history.append({"role": "assistant", "content": reply})
        self.history = self.history[-MAX_HISTORY_MESSAGES:]

    def _cancel_pending_request(self):
        self._request_seq += 1
        self._pending_request_id = None
        self._pending_user_text = ""
        worker = self._active_reply_worker
        self._active_reply_worker = None
        if worker is not None:
            try:
                worker.requestInterruption()
                worker.finished_reply.disconnect(self._on_ai_reply)
            except (RuntimeError, TypeError):
                pass
        self.send_btn.setEnabled(True)
        self.send_btn.setText("发送")

    def clear_history(self):
        self._cancel_pending_request()
        self.history.clear()
        self.box.clear()
        self.input.setFocus()                                                       # 手动清空聊天记录，并把焦点交回输入框方便继续输入

    def done(self, result):
        self._cancel_pending_request()
        super().done(result)

    def closeEvent(self, event):
        self._cancel_pending_request()
        super().closeEvent(event)


class DebugDialog(QDialog):
    """独立小黄鸭调试窗口：专注 5 步理清卡壳思路，可与聊天窗同时打开。"""

    aha_triggered = Signal()                                                        # 这里信号不需要传参数，因为只需要触发小黄鸭的换装，只需要存在信号即可

    def __init__(self, engine, get_ai_config=None, on_open_ai_settings=None):
        super().__init__()
        self.engine = engine
        self.get_ai_config = get_ai_config
        self.on_open_ai_settings = on_open_ai_settings
        self.history = []
        self._request_seq = 0
        self._pending_request_id = None
        self._pending_user_text = ""
        self._active_reply_worker = None
        self._workers = []

        self.setWindowTitle("小黄鸭调试台（5 步理思路）")
        self.resize(480, 470)

        root = QVBoxLayout(self)
        top_title = QHBoxLayout()
        top_title.addWidget(QLabel("把卡壳的问题一步步讲给小黄鸭听："))                # 静态文字标题
        top_title.addStretch(1)
        self.mode_btn = QPushButton()
        self.mode_btn.clicked.connect(self._open_ai_settings)
        top_title.addWidget(self.mode_btn)
        root.addLayout(top_title)

        top_actions = QHBoxLayout()
        top_actions.addStretch(1)
        aha_btn = QPushButton("我顿悟啦！")
        reset_btn = QPushButton("换个问题")
        clear_btn = QPushButton("清空记录")
        aha_btn.clicked.connect(self.on_aha)
        reset_btn.clicked.connect(self.on_reset)
        clear_btn.clicked.connect(self.clear_history)
        top_actions.addWidget(aha_btn)
        top_actions.addWidget(reset_btn)
        top_actions.addWidget(clear_btn)
        root.addLayout(top_actions)

        self.box = QTextEdit()
        self.box.setReadOnly(True)
        root.addWidget(self.box)

        bottom = QHBoxLayout()
        self.input = QLineEdit()
        self.input.setPlaceholderText("输入当前卡住的地方，按回车继续下一步……")
        self.input.returnPressed.connect(self.on_send)
        self.send_btn = QPushButton("发送")
        self.send_btn.clicked.connect(self.on_send)
        bottom.addWidget(self.input)
        bottom.addWidget(self.send_btn)
        root.addLayout(bottom)
        for btn in (self.mode_btn, aha_btn, reset_btn, clear_btn, self.send_btn):
            btn.setAutoDefault(False)                                               # 禁止 QDialog 默认按钮劫持回车键（确保按 Enter 只触发输入框发送消息）
            btn.setDefault(False)
        self.refresh_mode_badge()

    def refresh_mode_badge(self):
        cfg = self.get_ai_config() if self.get_ai_config else None
        text, style = _format_mode_badge(cfg)
        self.mode_btn.setText(text)
        self.mode_btn.setStyleSheet(style)

    def _open_ai_settings(self):
        if self.on_open_ai_settings is not None:
            self.on_open_ai_settings()

    def open_debug(self):
        self.refresh_mode_badge()
        if not self.box.toPlainText():
            self.box.append("小黄鸭：" + self.engine.start_debug() + "\n")
        self.show()
        self.raise_()
        self.activateWindow()
        self.input.setFocus()                                                       # 与上文open_chat的不同是调用.start_debug()，把第一步引导语DEBUG_STEPS[0]追加进文本框，且无需参数topic

    def on_send(self):
        if self._pending_request_id is not None:
            return
        text = self.input.text().strip()
        self.input.clear()
        if not text:
            return
        self.box.append("我：" + text)
        cfg = self.get_ai_config() if self.get_ai_config else None
        if cfg is None or not cfg.is_ready():
            self.box.append("小黄鸭：" + self.engine.reply_debug(text) + "\n")       # 只将调用的方法从chat换成debug
            return
        self._start_ai_request(cfg, text)

    def _start_ai_request(self, cfg: AIConfig, user_text: str):
        self._request_seq += 1
        req_id = self._request_seq
        self._pending_request_id = req_id
        self._pending_user_text = user_text
        self.send_btn.setEnabled(False)
        self.send_btn.setText("思考中…")

        worker = AIWorker(req_id, cfg, list(self.history), user_text, mode="debug")
        self._active_reply_worker = worker
        worker.finished_reply.connect(self._on_ai_reply, Qt.QueuedConnection)
        _track_worker(worker, self._workers)
        worker.start()

    def _on_ai_reply(self, req_id: int, reply: str, error_msg: str):
        if req_id != self._pending_request_id:
            return
        user_text = self._pending_user_text
        self._pending_request_id = None
        self._pending_user_text = ""
        self._active_reply_worker = None
        self.send_btn.setEnabled(True)
        self.send_btn.setText("发送")
        if error_msg:
            self.box.append(f"（提示：{error_msg}，已自动切回离线语料回应~）")
            fallback = self.engine.reply_debug(user_text)
            self.box.append("小黄鸭：" + fallback + "\n")
            return
        self.box.append("小黄鸭：" + reply + "\n")
        self.history.append({"role": "user", "content": user_text})
        self.history.append({"role": "assistant", "content": reply})
        self.history = self.history[-MAX_HISTORY_MESSAGES:]

    def _cancel_pending_request(self):
        self._request_seq += 1
        self._pending_request_id = None
        self._pending_user_text = ""
        worker = self._active_reply_worker
        self._active_reply_worker = None
        if worker is not None:
            try:
                worker.requestInterruption()
                worker.finished_reply.disconnect(self._on_ai_reply)
            except (RuntimeError, TypeError):
                pass
        self.send_btn.setEnabled(True)
        self.send_btn.setText("发送")

    def on_aha(self):
        self._cancel_pending_request()
        self.history.clear()
        self.box.append("小黄鸭：" + self.engine.celebrate_aha() + "\n")
        self.aha_triggered.emit()                                                   # 将庆祝返回值接入文本框，并发送庆祝信号，与下文小黄鸭换装联动

    def on_reset(self):
        self._cancel_pending_request()
        self.history.clear()
        self.box.append("小黄鸭：好呀，我们重新开始！\n" + self.engine.start_debug() + "\n")    # 重新开始，回到第一步

    def clear_history(self):
        self._cancel_pending_request()
        self.history.clear()
        self.box.clear()
        self.input.setFocus()                                                       # 手动清空调试消息记录（保留当前调试步骤，不打断思路）

    def done(self, result):
        self._cancel_pending_request()
        super().done(result)

    def closeEvent(self, event):
        self._cancel_pending_request()
        super().closeEvent(event)


class WardrobeDialog(QDialog):
    """自由换装衣橱窗口：支持 3 种毛色 + 4 层饰品实时混搭与动图预览。"""

    def __init__(
        self,
        initial_state: WardrobeState,
        appearance_mode: str,
        renderer: WardrobeRenderer,
        on_state_changed=None,
        on_mode_changed=None,
        parent=None,
    ):
        super().__init__(parent)
        self.renderer = renderer
        self.on_state_changed = on_state_changed
        self.on_mode_changed = on_mode_changed
        self._state = None
        self._appearance_mode = "png"
        self._preview_png = QPixmap()
        self._preview_gif_frames = []
        self._preview_frame_idx = 0

        self.setWindowTitle("小黄鸭自由换装衣橱")
        self.setStyleSheet(
            "QDialog { background:#FFFCF2; }"
            "QLabel { color:#332A1E; }"
            "QPushButton { background:#FFFFFF; border:1px solid #E5D4A6; border-radius:8px;"
            "  padding:5px 10px; color:#332A1E; }"
            "QPushButton:hover { background:#FFF5D6; border-color:#E8B943; }"
            "QPushButton:checked { background:#FFE28A; border:1px solid #D49B1A;"
            "  color:#2B2112; font-weight:bold; }"
        )

        self.preview_timer = QTimer(self)
        self.preview_timer.timeout.connect(self._advance_preview_frame)

        root = QHBoxLayout(self)
        root.setSpacing(16)
        root.setContentsMargins(16, 16, 16, 16)

        # 左侧实时预览栏
        left = QVBoxLayout()
        left.setSpacing(10)
        self.preview_label = QLabel()
        self.preview_label.setFixedSize(WARDROBE_PREVIEW_SIZE, WARDROBE_PREVIEW_SIZE)
        self.preview_label.setAlignment(Qt.AlignCenter)
        self.preview_label.setStyleSheet(
            "background:#FFFDF5; border:2px solid #F0C44B; border-radius:16px;"
        )
        left.addWidget(self.preview_label, alignment=Qt.AlignHCenter)

        mode_row = QHBoxLayout()
        mode_row.setSpacing(6)
        self.mode_group = QButtonGroup(self)
        self.mode_group.setExclusive(True)
        self.mode_buttons = {}
        for mode_key, mode_label in WARDROBE_MODE_LABELS.items():
            btn = QPushButton(mode_label)
            btn.setCheckable(True)
            btn.clicked.connect(lambda _c=False, m=mode_key: self._apply_mode(m))
            self.mode_group.addButton(btn)
            self.mode_buttons[mode_key] = btn
            mode_row.addWidget(btn)
        left.addLayout(mode_row)

        action_row = QHBoxLayout()
        action_row.setSpacing(6)
        random_btn = QPushButton("随机搭配")
        random_btn.clicked.connect(lambda: self._apply_state(random_wardrobe()))
        default_btn = QPushButton("恢复默认")
        default_btn.clicked.connect(lambda: self._apply_state(DEFAULT_WARDROBE))
        action_row.addWidget(random_btn)
        action_row.addWidget(default_btn)
        left.addLayout(action_row)
        left.addStretch(1)
        root.addLayout(left)

        # 右侧预设与 4 层槽位按钮区
        right = QVBoxLayout()
        right.setSpacing(10)

        preset_row = QHBoxLayout()
        preset_row.setSpacing(6)
        preset_label = QLabel("5 套经典预设")
        preset_label.setFixedWidth(78)
        preset_row.addWidget(preset_label)
        self.preset_group = QButtonGroup(self)
        self.preset_group.setExclusive(True)
        self.preset_buttons = {}
        for key, label in SKINS.items():
            btn = QPushButton(label)
            btn.setCheckable(True)
            btn.clicked.connect(
                lambda _c=False, k=key: self._apply_state(WardrobeState.from_preset(k))
            )
            self.preset_group.addButton(btn)
            self.preset_buttons[key] = btn
            preset_row.addWidget(btn)
        preset_row.addStretch(1)
        right.addLayout(preset_row)

        self.slot_groups = {}
        self.slot_buttons = {}
        slot_defs = (
            ("coat", "毛色", COATS),
            ("headwear", "头饰", HEADWEARS),
            ("facewear", "脸部配饰", FACEWEARS),
            ("neckwear", "颈部服饰", NECKWEARS),
        )
        for slot_name, title, options in slot_defs:
            row = QHBoxLayout()
            row.setSpacing(6)
            lbl = QLabel(title)
            lbl.setFixedWidth(78)
            row.addWidget(lbl)
            group = QButtonGroup(self)
            group.setExclusive(True)
            buttons = {}
            for opt_key, opt_label in options.items():
                btn = QPushButton(opt_label)
                btn.setCheckable(True)
                btn.clicked.connect(
                    lambda _c=False, s=slot_name, v=opt_key: self._apply_slot(s, v)
                )
                group.addButton(btn)
                buttons[opt_key] = btn
                row.addWidget(btn)
            row.addStretch(1)
            self.slot_groups[slot_name] = group
            self.slot_buttons[slot_name] = buttons
            right.addLayout(row)

        right.addStretch(1)
        root.addLayout(right)

        self.sync_state(initial_state, appearance_mode)

    def _set_group_checked(self, group, buttons, active_key):
        was_exclusive = group.exclusive()
        group.setExclusive(False)
        for key, btn in buttons.items():
            btn.blockSignals(True)
            btn.setChecked(key == active_key)
            btn.blockSignals(False)
        group.setExclusive(was_exclusive)

    def _refresh_preview(self):
        if self._appearance_mode == "gif" and self._preview_gif_frames:
            pix = self._preview_gif_frames[
                self._preview_frame_idx % len(self._preview_gif_frames)
            ]
        else:
            pix = self._preview_png
        self.preview_label.setPixmap(pix)

    def _sync_preview_timer(self):
        if (
            self.isVisible()
            and self._appearance_mode == "gif"
            and self._preview_gif_frames
        ):
            if not self.preview_timer.isActive():
                self.preview_timer.start(self.renderer.gif_delay_ms)
        else:
            self.preview_timer.stop()

    def _advance_preview_frame(self):
        if not self._preview_gif_frames:
            return
        self._preview_frame_idx = (self._preview_frame_idx + 1) % len(
            self._preview_gif_frames
        )
        self.preview_label.setPixmap(self._preview_gif_frames[self._preview_frame_idx])

    def sync_state(self, state: WardrobeState, appearance_mode: str):
        state_changed = self._state != state
        self._state = state
        self._appearance_mode = (
            appearance_mode if appearance_mode in WARDROBE_MODE_LABELS else "png"
        )
        if state_changed:
            self._preview_png = self.renderer.compose_state_png(state, is_happy=False)
            self._preview_gif_frames = self.renderer.compose_state_gif(
                state, is_happy=False
            )
            self._preview_frame_idx = 0

        self._set_group_checked(self.mode_group, self.mode_buttons, self._appearance_mode)
        self._set_group_checked(
            self.preset_group, self.preset_buttons, state.matching_preset()
        )
        for slot_name in ("coat", "headwear", "facewear", "neckwear"):
            self._set_group_checked(
                self.slot_groups[slot_name],
                self.slot_buttons[slot_name],
                getattr(state, slot_name),
            )
        self._refresh_preview()
        self._sync_preview_timer()

    def _apply_state(self, state: WardrobeState):
        if self.on_state_changed is not None:
            self.on_state_changed(state)
        self.sync_state(state, self._appearance_mode)

    def _apply_slot(self, slot_name: str, value: str):
        data = self._state.to_dict()
        data[slot_name] = value
        self._apply_state(WardrobeState.from_dict(data))

    def _apply_mode(self, mode: str):
        if self.on_mode_changed is not None:
            self.on_mode_changed(mode)
        self.sync_state(self._state, mode)

    def showEvent(self, event):
        super().showEvent(event)
        self._sync_preview_timer()

    def hideEvent(self, event):
        self.preview_timer.stop()
        super().hideEvent(event)

    def closeEvent(self, event):
        self.preview_timer.stop()
        super().closeEvent(event)


class DuckWindow(QWidget):
    """桌面透明置顶小黄鸭主窗口。"""

    closed = Signal()                                                               # 无参频道，退出时发送

    def __init__(self, settings_path=None):
        super().__init__()
        self.settings_path = settings_path
        cfg = load_settings(self.settings_path)
        self.wardrobe = WardrobeState.from_dict(cfg["wardrobe"])
        self.skin = self.wardrobe.matching_preset() or "custom"
        self.appearance_mode = cfg["appearance_mode"]                               # 外观模式："png"（默认静态皮肤）或 "gif"（摇摆动图皮肤）
        self._set_expression("normal")
        self.interval = cfg["interval"]
        self.dnd = cfg["dnd"]
        self.sound_enabled = cfg["sound_enabled"]                                   # 是否开启轻柔提示音效（默认开启，右键可随时关闭）
        self.left_click_action = cfg["left_click_action"]
        self.double_click_action = cfg["double_click_action"]
        self.quack_player = QuackPlayer(resource_path("assets/quack.wav"))
        self._sync_quack_audio()
        self.ai_config = AIConfig.from_dict(cfg["ai"])                              # 加载多协议 AI 配置，默认关闭并安全使用离线语料
        self.engine = DialogueEngine()
        self.scheduler = LifeScheduler(rest_minutes=45)                             # 初始化实例属性：皮肤、主动对话间隔(秒)、勿扰(默认关)、对话引擎(创建对话类实例)、作息提醒间隔(创建日程类实例)

        self.setWindowTitle("桌面小黄鸭")
        self.setFixedSize(DUCK_SIZE, DUCK_SIZE)
        self.setWindowFlags(Qt.FramelessWindowHint | Qt.WindowStaysOnTopHint | Qt.Tool)
        self.setAttribute(Qt.WA_TranslucentBackground, True)                        # 设置标题、固定的大小、特性(无边框、置顶、工具)、属性(透明背景)

        self.wardrobe_renderer = WardrobeRenderer(DUCK_SIZE)
        self.pixmaps = {}                                                           # 预合成并缓存 5 套经典预设 + 黄色 happy，保证切换瞬间完成且向后兼容
        self.gif_frames = {}                                                        # 同步预合成 5 套经典预设 + 黄色 happy 的 12 帧透明 GIF 序列
        self.gif_delay_ms = self.wardrobe_renderer.gif_delay_ms
        self.gif_frame_idx = 0
        for key in SKINS.keys():
            preset_state = WardrobeState.from_preset(key)
            self.pixmaps[key] = self.wardrobe_renderer.compose_state_png(
                preset_state, is_happy=False
            )
            frames = self.wardrobe_renderer.compose_state_gif(
                preset_state, is_happy=False
            )
            if frames:
                self.gif_frames[key] = frames
        self.pixmaps["happy"] = self.wardrobe_renderer.compose_state_png(
            DEFAULT_WARDROBE, is_happy=True
        )
        happy_frames = self.wardrobe_renderer.compose_state_gif(
            DEFAULT_WARDROBE, is_happy=True
        )
        if happy_frames:
            self.gif_frames["happy"] = happy_frames

        self.active_png_normal = self.pixmaps["classic"]
        self.active_png_happy = self.pixmaps["happy"]
        self.active_gif_normal = self.gif_frames.get("classic", [])
        self.active_gif_happy = self.gif_frames.get("happy", [])
        self._rebuild_active_composites()

        self.label = QLabel(self)                                                   # 将self直接传入QLabel，再传入照片后直接让小黄鸭图片铺满窗口本身，setPixmap方法设置像素图
        self.label.setFixedSize(DUCK_SIZE, DUCK_SIZE)
        self._refresh_duck_display()
    
        self._reset_press()
        self.single_click_timer = QTimer(self)
        self.single_click_timer.setSingleShot(True)
        self.single_click_timer.setTimerType(Qt.PreciseTimer)
        self.single_click_timer.timeout.connect(self.trigger_left_click)

        self.bubble = SpeechBubble()                                                
        self.bubble.clicked.connect(self.open_chat_window)                          # 随实例创建一个SpeechBubble类实例，并将.open_chat_window方法与clicked频道关联，当bubble触发emit时自动将参数传入此方法
        self.chat_win = None
        self.debug_win = None
        self.wardrobe_win = None
        self.ai_win = None
    # Attention:connect只起关联作用，将一个方法(动作)和一个信号(signal)联系起来，区别在于Qt内置的signal达成时自动执行emit()，从而调用信号connect的方法
    

        self.happy_timer = QTimer(self)
        self.happy_timer.setSingleShot(True)                                        # 设置单次计时
        self.happy_timer.timeout.connect(self._end_happy)                           # 摸头或顿悟后展示 2 秒开心爱心图/动图，再自动切回当前装扮

        self.quack_timer = QTimer(self)
        self.quack_timer.setSingleShot(True)
        self.quack_timer.timeout.connect(self._end_quack)

        self.gif_timer = QTimer(self)                                               # 仅在 GIF 外观模式下启动的逐帧刷新闹钟，PNG 模式下关闭以节省资源
        self.gif_timer.timeout.connect(self._advance_gif_frame)
        if self.appearance_mode == "gif" and self.active_gif_normal:
            self.gif_timer.start(self.gif_delay_ms)

        self.remind_timer = QTimer(self)
        self.remind_timer.timeout.connect(self.on_remind)
        self.remind_timer.start(self.interval * 1000)           
    # 定时弹出生活话题或 45 分钟休息关怀，每30分钟循环触发一次on_remind，由scheduler调度器检测：1.是否连续盯屏满45分钟 2.未满则按当前时段挑话题

        self.pomodoro_timer = QTimer(self)                                          # 25 分钟番茄钟单次倒计时闹钟
        self.pomodoro_timer.setSingleShot(True)
        self.pomodoro_timer.timeout.connect(self.on_pomodoro_done)

        sr = QGuiApplication.primaryScreen().availableGeometry()
        self.move(sr.right() - DUCK_SIZE - 28, sr.bottom() - DUCK_SIZE - 28)        # 初始化窗口位置

    def _rebuild_active_composites(self):
        preset = self.wardrobe.matching_preset()
        if preset and preset in self.pixmaps:
            self.active_png_normal = self.pixmaps[preset]
            self.active_gif_normal = self.gif_frames.get(preset, [])
        else:
            self.active_png_normal = self.wardrobe_renderer.compose_state_png(
                self.wardrobe, is_happy=False
            )
            self.active_gif_normal = self.wardrobe_renderer.compose_state_gif(
                self.wardrobe, is_happy=False
            )

        is_bare_yellow_happy = (
            self.wardrobe.coat == "yellow"
            and self.wardrobe.headwear == "none"
            and self.wardrobe.neckwear == "none"
            and self.wardrobe.visible_facewear(True) == "none"
        )
        if is_bare_yellow_happy and "happy" in self.pixmaps:
            self.active_png_happy = self.pixmaps["happy"]
            self.active_gif_happy = self.gif_frames.get("happy", [])
        else:
            self.active_png_happy = self.wardrobe_renderer.compose_state_png(
                self.wardrobe, expression="happy"
            )
            self.active_gif_happy = self.wardrobe_renderer.compose_state_gif(
                self.wardrobe, expression="happy"
            )

        self.active_png_quack = self.wardrobe_renderer.compose_state_png(
            self.wardrobe, expression="quack"
        )
        self.active_gif_quack = self.wardrobe_renderer.compose_state_gif(
            self.wardrobe, expression="quack"
        )

    def _save_settings(self):
        save_settings(
            {
                "skin": self.wardrobe.matching_preset() or "classic",
                "wardrobe": self.wardrobe.to_dict(),
                "appearance_mode": self.appearance_mode,
                "interval": self.interval,
                "dnd": self.dnd,
                "sound_enabled": self.sound_enabled,
                "left_click_action": self.left_click_action,
                "double_click_action": self.double_click_action,
                "ai": self.ai_config.to_dict(),
            },
            self.settings_path,
        )

    def _set_expression(self, expression: str):
        self.expression = expression if expression in ("normal", "happy", "quack") else "normal"
        self.is_happy = self.expression == "happy"

    def _current_gif_frames(self):
        if self.expression == "happy":
            return self.active_gif_happy
        if self.expression == "quack":
            return self.active_gif_quack
        return self.active_gif_normal

    def _current_png_pixmap(self):
        if self.expression == "happy":
            return self.active_png_happy
        if self.expression == "quack":
            return self.active_png_quack
        return self.active_png_normal

    def _refresh_duck_display(self):                                                # 根据当前外观模式（PNG/GIF）和装扮表情统一刷新小黄鸭画面
        frames = self._current_gif_frames()
        if self.appearance_mode == "gif" and frames:
            self.label.setPixmap(frames[self.gif_frame_idx % len(frames)])
        else:
            self.label.setPixmap(self._current_png_pixmap())

    def _advance_gif_frame(self):                                                   # GIF 模式下推进到下一帧
        frames = self._current_gif_frames()
        if not frames:
            return
        self.gif_frame_idx = (self.gif_frame_idx + 1) % len(frames)
        self.label.setPixmap(frames[self.gif_frame_idx])

    def set_appearance_mode(self, mode):                                            # 在静态 PNG 与摇摆 GIF 外观之间手动切换，保持当前装扮不变
        if mode not in APPEARANCE_MODES:
            return
        self.appearance_mode = mode
        if mode == "gif" and self.active_gif_normal:
            if not self.gif_timer.isActive():
                self.gif_timer.start(self.gif_delay_ms)
        else:
            self.gif_timer.stop()
        self._refresh_duck_display()
        if self.wardrobe_win is not None:
            self.wardrobe_win.sync_state(self.wardrobe, self.appearance_mode)
        self._save_settings()

    def set_wardrobe(self, state: WardrobeState):
        self.wardrobe = state
        self.skin = state.matching_preset() or "custom"
        self._set_expression("normal")
        self.happy_timer.stop()
        self.quack_timer.stop()
        self._rebuild_active_composites()
        self._refresh_duck_display()
        if self.wardrobe_win is not None:
            self.wardrobe_win.sync_state(self.wardrobe, self.appearance_mode)
        self._save_settings()

    def set_skin(self, key):
        self.set_wardrobe(WardrobeState.from_preset(key))                           # 切换经典预设装扮（委托给自由换装状态，保留 GIF 节拍）

    def _sync_quack_audio(self):
        if self.sound_enabled and self.left_click_action == "quack":
            self.quack_player.prepare()
        elif self.quack_player.sample is not None:
            self.quack_player.close()

    def set_left_click_action(self, action: str):
        if action not in LEFT_CLICK_ACTIONS:
            return
        self.single_click_timer.stop()
        self.left_click_action = action
        self._sync_quack_audio()
        self._save_settings()
        if action == "quack" and self.double_click_action != "repeat":
            self.bubble.show_message(
                "想连点嘎嘎叫？右键「左键双击反馈」，选「跟随单击（连点不聊天）」。",
                self.frameGeometry(), clickable=False,
            )

    def set_double_click_action(self, action: str):
        if action not in DOUBLE_CLICK_ACTIONS:
            return
        self.single_click_timer.stop()
        self.double_click_action = action
        self._save_settings()

    def show_happy(self):
        self.quack_timer.stop()
        self._set_expression("happy")
        self._refresh_duck_display()
        self.happy_timer.start(2000)                                                # 切换 happy 表情 2 秒（跟随当前 PNG/GIF 模式）

    def _end_happy(self):
        if self.is_happy:
            self._set_expression("normal")
            self._refresh_duck_display()

    def quack_duck(self):
        # 音频立即进入混音器，定时器只控制表情，绝不延后或合并播放。
        if self.sound_enabled and not self.quack_player.play():
            play_chime("quack.wav")
        self.happy_timer.stop()
        self._set_expression("quack")
        self._refresh_duck_display()
        self.quack_timer.start(150)

    def _end_quack(self):
        if self.expression == "quack":
            self.quack_timer.stop()
            self._set_expression("normal")
            self._refresh_duck_display()

    def trigger_left_click(self):
        self._trigger_action(self.left_click_action)

    def _trigger_action(self, action):
        if action == "chat":
            self.open_chat_window()
        elif action == "quack":
            self.quack_duck()
        elif action == "pet":
            self.pet_duck()

    def pet_duck(self):
        self.show_happy()
        self.bubble.show_message(random.choice(PET_RESPONSES), self.frameGeometry(), clickable=False)  # 摸头切皮肤+显示消息(此处为摸头触发，另有debug触发)
    # .frameGeometry()方法获取self所在矩形框，传入anchor参数，下同

    def play_sound(self, filename="chime.wav"):
        if self.sound_enabled:
            play_chime(filename)

    def on_remind(self):
        topic = self.scheduler.pick_topic(dnd=self.dnd)
        if topic:
            self.play_sound("chime.wav")                                            # 定时提醒或 45 分钟护眼休息到点时，轻柔“叮~”一声
            self.bubble.show_message(topic, self.frameGeometry(), clickable=True)   # 做判断是因为如果此时处于勿扰模式，pick_topic会返回None，此时不弹气泡也不响铃直接结束

    def trigger_life_now(self):
        topic = self.scheduler.pick_topic(dnd=self.dnd, force=True)
        self.bubble.show_message(topic, self.frameGeometry(), clickable=True)       # (对应“立即聊点生活”)事实上这里是必定会有topic的，因为force=True .pick_topic必返回一个topic
    
    def set_ai_config(self, cfg: AIConfig):
        self.ai_config = cfg
        self._save_settings()
        if self.chat_win is not None:
            self.chat_win.refresh_mode_badge()
        if self.debug_win is not None:
            self.debug_win.refresh_mode_badge()

    def open_chat_window(self, topic=None):
        if self.chat_win is None:
            self.chat_win = ChatDialog(
                self.engine,
                get_ai_config=lambda: self.ai_config,
                on_open_ai_settings=self.open_ai_settings_dialog,
            )
        self.chat_win.refresh_mode_badge()
        self.chat_win.open_chat(topic)
        return self.chat_win                                                        # 仅初次触发时新建，后续只重复升起

    def open_debug_window(self):
        if self.debug_win is None:
            self.debug_win = DebugDialog(
                self.engine,
                get_ai_config=lambda: self.ai_config,
                on_open_ai_settings=self.open_ai_settings_dialog,
            )
            self.debug_win.aha_triggered.connect(self.show_happy)
        self.debug_win.refresh_mode_badge()
        self.debug_win.open_debug()
        return self.debug_win                                                       # 只初次触发时新建并连接一次show_happy
    # aha_btn被click，自动发送信号触发.on_aha方法，进而发送aha_triggered触发.show_happy换皮肤

    def open_ai_settings_dialog(self):
        if self.ai_win is None:
            self.ai_win = AISettingsDialog(
                self.ai_config,
                on_save=self.set_ai_config,
            )
        self.ai_win.sync_config(self.ai_config)
        self.ai_win.show()
        self.ai_win.raise_()
        self.ai_win.activateWindow()
        return self.ai_win

    def open_wardrobe_dialog(self):
        if self.wardrobe_win is None:
            self.wardrobe_win = WardrobeDialog(
                self.wardrobe,
                self.appearance_mode,
                self.wardrobe_renderer,
                on_state_changed=self.set_wardrobe,
                on_mode_changed=self.set_appearance_mode,
            )
        self.wardrobe_win.sync_state(self.wardrobe, self.appearance_mode)
        self.wardrobe_win.show()
        self.wardrobe_win.raise_()
        self.wardrobe_win.activateWindow()
        return self.wardrobe_win

    """
    下面为鼠标与窗口事件回调，与上文业务方法区分：
    Attention：下文共重写(Override)了 6 个 QWidget 内置事件方法（5 个鼠标/右键事件 + 底部 closeEvent）：
    - 按下/移动/释放/双击：任意鼠标操作触发，Qt自动打包QMouseEvent传给event（.button()/.buttons()/.globalPosition()均为QMouseEvent的方法），内部再用Qt.LeftButton筛选左键；
    - contextMenuEvent：右键请求菜单时触发，Qt自动传入QContextMenuEvent（提供event.globalPos()获取整数坐标）。
    """
    
    def _reset_press(self):
        self.press_pos = None
        self.press_timestamp = 0
        self.drag_offset = None
        self.dragging = False
        self.double_press = False

    def _begin_press(self, event, *, double=False):
        self._end_quack()  # 快速连点时先合嘴，松手再张嘴，上一声继续播放
        self.press_pos = event.globalPosition().toPoint()
        self.press_timestamp = event.timestamp()
        self.drag_offset = self.press_pos - self.frameGeometry().topLeft()
        self.dragging = False
        self.double_press = double

    def mousePressEvent(self, event):
        if event.button() == Qt.LeftButton:
            # Qt 判为两次独立单击（例如点在不同位置）时，先执行上一次单击。
            if self.single_click_timer.isActive():
                self.single_click_timer.stop()
                self.trigger_left_click()
            self._begin_press(event)

    def mouseDoubleClickEvent(self, event):
        if event.button() == Qt.LeftButton:
            if self.double_click_action == "repeat":
                self._begin_press(event)
                return
            # Qt 用双击事件表示第二次按下。只有第一下确实点过，才可能组成双击。
            self._begin_press(event, double=self.single_click_timer.isActive())
            self.single_click_timer.stop()

    def _update_drag(self, pos):
        if not self.dragging:
            delta = pos - self.press_pos
            if math.hypot(delta.x(), delta.y()) < max(1, QApplication.startDragDistance()):
                return
            self.dragging = True
            self.bubble.hide()
        self.move(pos - self.drag_offset)

    def mouseMoveEvent(self, event):
        if self.press_pos is not None and event.buttons() & Qt.LeftButton:
            self._update_drag(event.globalPosition().toPoint())

    def mouseReleaseEvent(self, event):
        if event.button() != Qt.LeftButton or self.press_pos is None:
            return
        # 快速甩动时系统可能合并移动事件，松手也要检查位移、更新落点。
        self._update_drag(event.globalPosition().toPoint())
        dragged, double = self.dragging, self.double_press
        held_ms = max(0, event.timestamp() - self.press_timestamp)
        self._reset_press()
        if dragged:
            return
        if self.double_click_action == "repeat":
            self.trigger_left_click()
            return
        if double:
            self._trigger_action(self.double_click_action)
            return

        # 系统从第一次按下开始计时。跟随单击时无须等，松手就响应。
        wait_ms = QApplication.doubleClickInterval() - held_ms
        if wait_ms <= 0:
            self.trigger_left_click()
        else:
            self.single_click_timer.start(wait_ms)

    def build_context_menu(self):                                                   # 构建右键菜单（独立拆分方便复用与单元测试）
        menu = QMenu(self)
        menu.addAction("聊聊生活", self.open_chat_window)
        menu.addAction("小黄鸭调试", self.open_debug_window)
        menu.addAction("立刻聊点生活", self.trigger_life_now)                        # 右键时创建一个QMenu实例，并托管给self，并先创建三个快捷方式
        if self.pomodoro_timer.isActive():
            left_min = max(1, math.ceil(self.pomodoro_timer.remainingTime() / 60000))
            pomo_label = f"取消番茄钟（剩余约 {left_min} 分钟）"
        else:
            pomo_label = f"开启番茄钟（{POMODORO_MINUTES} 分钟）"
        menu.addAction(pomo_label, self.toggle_pomodoro)

        menu.addAction("自由换装衣橱…", self.open_wardrobe_dialog)
        menu.addAction("AI 对话设置…", self.open_ai_settings_dialog)

        for title, choices, selected, setter in (
            ("左键单击反馈", LEFT_CLICK_ACTIONS, self.left_click_action, self.set_left_click_action),
            ("左键双击反馈", DOUBLE_CLICK_ACTIONS, self.double_click_action, self.set_double_click_action),
        ):
            submenu = menu.addMenu(title)
            group = QActionGroup(submenu)
            for key, label in choices.items():
                act = QAction(label, submenu, checkable=True)
                act.setChecked(selected == key)
                act.triggered.connect(lambda _c=False, k=key, change=setter: change(k))
                group.addAction(act)
                submenu.addAction(act)

        remind_menu = menu.addMenu("主动提醒设置")
        interval_group = QActionGroup(remind_menu)
        for sec, name in INTERVALS.items():
            act = QAction(name, remind_menu, checkable=True)
            act.setChecked(self.interval == sec)
            act.triggered.connect(lambda _c=False, s=sec: self.set_interval(s))
            interval_group.addAction(act)
            remind_menu.addAction(act)                                              # 与上文是同构的

        remind_menu.addSeparator()                                                  # .addSeparator()方法创建分隔符
        dnd_act = QAction("勿扰模式", remind_menu, checkable=True)
        dnd_act.setChecked(self.dnd)                                                # 这里由于self.dnd本身就是bool类型，故不用判断直接传入即可
        dnd_act.toggled.connect(self.set_dnd)                                       # 将内置扳机连接到.set_dnd，切换时自动emit相应的bool值然后执行，故不需要lambda
        remind_menu.addAction(dnd_act)

        sound_act = QAction("提示音效", remind_menu, checkable=True)
        sound_act.setChecked(self.sound_enabled)
        sound_act.toggled.connect(self.set_sound_enabled)
        remind_menu.addAction(sound_act)

        menu.addSeparator()
        menu.addAction("退出小黄鸭", self.close)                                     # Qt规范：不直接手动调closeEvent，而是调self.close()让Qt打包QCloseEvent后再自动回调closeEvent（像先按门铃而不是破门）
        return menu

    def contextMenuEvent(self, event):
        self.single_click_timer.stop()
        self._reset_press()
        menu = self.build_context_menu()
        menu.exec(event.globalPos())                                                # 获取触发右键菜单瞬间的屏幕整数坐标并弹出菜单；.exec()开启局部事件循环，等用户选完或点外部取消后再返回
        menu.deleteLater()

    def set_interval(self, seconds):
        self.interval = seconds
        self.remind_timer.start(seconds * 1000)
        self._save_settings()

    def set_dnd(self, dnd):
        self.dnd = dnd
        if dnd:
            self.bubble.hide()
        self._save_settings()

    def set_sound_enabled(self, enabled):
        self.sound_enabled = enabled
        self._sync_quack_audio()
        self._save_settings()

    def toggle_pomodoro(self):                                                      # 开启或取消 25 分钟番茄钟
        if self.pomodoro_timer.isActive():
            self.pomodoro_timer.stop()
            self.bubble.show_message("已取消番茄钟，随时可以重新开始~", self.frameGeometry(), clickable=False)
        else:
            self.pomodoro_timer.start(POMODORO_MINUTES * 60 * 1000)
            self.play_sound("pomodoro_start.wav")
            self.bubble.show_message(f"🍅 番茄钟开始！专注 {POMODORO_MINUTES} 分钟，到点我会叮一声叫你~", self.frameGeometry(), clickable=False)

    def on_pomodoro_done(self):                                                     # 番茄钟到点：冒爱心 + 轻柔双音“叮咚~” + 弹出休息气泡
        self.show_happy()
        self.play_sound("chime_done.wav")
        self.bubble.show_message(f"🍅 {POMODORO_MINUTES} 分钟番茄钟完成啦！起身喝杯水、远眺放松一下眼睛吧~", self.frameGeometry(), clickable=True)

    def closeEvent(self, event):                                            # Override .closeEvent()方法
        self.single_click_timer.stop()
        self._reset_press()
        self.happy_timer.stop()
        self.quack_timer.stop()
        self.quack_player.close()
        self.gif_timer.stop()
        self.remind_timer.stop()
        self.pomodoro_timer.stop()
        self.bubble.close()
        if self.chat_win is not None:
            self.chat_win.close()
        if self.debug_win is not None:
            self.debug_win.close()
        if self.wardrobe_win is not None:
            self.wardrobe_win.close()
        if self.ai_win is not None:
            self.ai_win.close()
        _drain_active_workers()
        self.closed.emit()
        super().closeEvent(event)                                                  # 先停闹钟、关气泡和已打开的子窗、发射closed信号触发app.quit，最后交给父类QWidget完成窗口关闭收尾

def main():
    app = QApplication([])
    app.setQuitOnLastWindowClosed(False)
    app.setFont(QFont("Microsoft YaHei UI", 10))
    app.setWindowIcon(QIcon(str(resource_path("assets/duck.ico"))))

    win = DuckWindow()
    win.closed.connect(app.quit)
    win.show()
    QTimer.singleShot(400, lambda: win.bubble.show_message(
        "咕嘎~ 右键可以换装、设置摸头或鸭叫，还能选择双击反应哦~", win.frameGeometry()
    ))
    return app.exec()                                                              # 直到app.quit触发app.exec才return 0 然后main return 0交给SystemExit 退出所有程序


if __name__ == "__main__":
    raise SystemExit(main())
