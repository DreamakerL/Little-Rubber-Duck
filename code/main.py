"""
 4 个彼此独立、职责单一的窗口类：
1. SpeechBubble : 头顶无焦点悬浮气泡
2. ChatDialog   : 独立普通聊天窗口
3. DebugDialog  : 独立小黄鸭调试窗口
4. DuckWindow   : 透明置顶小黄鸭主窗
"""

import math
import random
import sys
from pathlib import Path

try:
    import winsound                                                                 # Windows 标准库自带，用来异步播放轻柔的 .wav 提示音，无需额外第三方依赖
except ImportError:
    winsound = None

from PySide6.QtCore import Qt, QTimer, Signal  
"""
Qt是核心常量命名空间，存放窗口标志、鼠标按键、图片缩放模式等常量，涉及属性访问和按位或(|)多开关叠加
QTimer负责计时，单位是ms，涉及对象实例化、信号连接、一次性模式
Signal负责自定义广播，支持定义类属性广播以及传入类型参数，例如Signal(str)
"""
from PySide6.QtGui import QAction, QActionGroup, QFont, QGuiApplication, QIcon, QImageReader, QPixmap
"""
QPixmap负责处理图片对象，涉及到类型转换和字典存储
QIcon负责加载程序和窗口图标，涉及嵌套函数调用
QFont负责设置程序内部的字体，涉及实例化传参（字体+字号）
QGuiApplication负责查询显示器等底层图形环境，例如获取屏幕可用区域，涉及类方法的链式调用
QAction负责菜单中的可点击动作，例如皮肤按钮、开启勿扰等，涉及关键字参数
QActionGroup负责单选互斥编组，例如五套皮肤只能选一套，选中一套自动取消旧皮肤的勾
"""
from PySide6.QtWidgets import (
    QApplication, QDialog, QHBoxLayout, QLabel, QLayout,
    QLineEdit, QMenu, QPushButton, QTextEdit, QVBoxLayout, QWidget,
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

from duck_brain import INTERVALS, PET_RESPONSES, SKINS, DialogueEngine, LifeScheduler

DUCK_SIZE = 150
POMODORO_MINUTES = 25                                                               # 番茄钟默认专注时长（分钟）
APPEARANCE_MODES = {                                                                # 小黄鸭外观风格字典（静态 PNG / 摇摆 GIF）
    "png": "经典静态（PNG）",
    "gif": "摇摆动图（GIF）",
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


class ChatDialog(QDialog):
    """独立普通聊天窗口：只管日常闲聊和生活陪伴。"""

    def __init__(self, engine):
        super().__init__()
        self.engine = engine
        self.setWindowTitle("和鸭鸭聊聊生活")
        self.resize(410, 440)                                                       # 先设定一个大小，但是支持用户更改

        root = QVBoxLayout(self)                                                    # 与上一个class中的layout类似，初始化一个跟随self的垂直布局盒子
        top = QHBoxLayout()
        top.addWidget(QLabel("和鸭鸭聊聊今天的心情或日常："))
        top.addStretch(1)
        clear_btn = QPushButton("清空记录")
        clear_btn.clicked.connect(self.clear_history)
        top.addWidget(clear_btn)
        root.addLayout(top)

        self.box = QTextEdit()                                                      # 创建多行文本框作为实例属性(后续open_chat和on_send都要读写它)，下文addWidget会自动把它归入self管理
        self.box.setReadOnly(True)
        root.addWidget(self.box)                                                    # 把多行显示框塞入root盒子里

        bottom = QHBoxLayout()                                                      # 准备塞入root底部的水平排布子盒子，后续不再访问，所以设局部变量即可
        self.input = QLineEdit()                                                    # 初始化一个单行文本框作为输入框，由于后续还要读写和聚焦，故存为实例属性
        self.input.setPlaceholderText("说说今天的心情或琐事，按回车发送……")            # 输入框为空时的灰字提示
        self.input.returnPressed.connect(self.on_send)                              # returnPressed是QLineEdit自带的内置信号，按下回车时自动触发self.on_send
        send_btn = QPushButton("发送")                                              # 创建带文字"发送"的QPushButton按钮实例，同样是局部变量
        send_btn.clicked.connect(self.on_send)                                      # clicked是QPushButton自带的内置信号，被点击时同样触发self.on_send
        
        bottom.addWidget(self.input)    
        bottom.addWidget(send_btn)  
        root.addLayout(bottom)                                                      # 将这两个控件塞入bottom盒子，再将bottom盒子作为子盒子塞入root
        """
        注意区分addLayout和addWidget：塞入布局盒子用前者，塞入控件用后者
        """

    def open_chat(self, opening_topic=None):
        if opening_topic:               
            self.box.append("小黄鸭：" + opening_topic + "\n")                               # 如果传了参数(点击气泡)触发方法→则在聊天记录框后添加“小黄鸭：···”
        elif not self.box.toPlainText():
            self.box.append("小黄鸭：咕嘎~ 想吐槽作业、聊聊日常，还是随便发发呆？我都在听！\n")   # 如果未传参数触发方法→且聊天记录框还是空白(用toPlainText取纯文本，not取反)，则“小黄鸭：···”
        self.show()
        self.raise_()
        self.activateWindow()
        self.input.setFocus()                                                       # 四个常用指令，显示、升起、激活、设置焦点到输入框

    def on_send(self):
        text = self.input.text().strip()    
        self.input.clear()      
        if not text:
            return
        self.box.append("我：" + text)
        self.box.append("小黄鸭：" + self.engine.reply_chat(text) + "\n")            # 触发时：读取用户输入并清空输入框，若为空则直接return结束，不为空则追加对话并让引擎回复

    def clear_history(self):
        self.box.clear()
        self.input.setFocus()                                                       # 手动清空聊天记录，并把焦点交回输入框方便继续输入

class DebugDialog(QDialog):
    """独立小黄鸭调试窗口：专注 5 步理清卡壳思路，可与聊天窗同时打开。"""

    aha_triggered = Signal()                                                        # 这里信号不需要传参数，因为只需要触发小黄鸭的换装，只需要存在信号即可

    def __init__(self, engine):
        super().__init__()
        self.engine = engine
        self.setWindowTitle("小黄鸭调试台（5 步理思路）")
        self.resize(430, 460)

        root = QVBoxLayout(self)
        top = QHBoxLayout()
        top.addWidget(QLabel("把卡壳的问题一步步讲给小黄鸭听："))                      # 由于这个控件只是文字标题、静态装饰，不另起变量，现造现塞即可
        top.addStretch(1)                                                           # 在上面的控件和下面的两个按钮之间设置弹簧，确保一个贴在最左，另外两个贴在最右
        aha_btn = QPushButton("我顿悟啦！")
        reset_btn = QPushButton("换个问题")
        clear_btn = QPushButton("清空记录")
        aha_btn.clicked.connect(self.on_aha)
        reset_btn.clicked.connect(self.on_reset)
        clear_btn.clicked.connect(self.clear_history)
        top.addWidget(aha_btn)
        top.addWidget(reset_btn)
        top.addWidget(clear_btn)
        root.addLayout(top)

        self.box = QTextEdit()
        self.box.setReadOnly(True)
        root.addWidget(self.box)

        bottom = QHBoxLayout()
        self.input = QLineEdit()
        self.input.setPlaceholderText("输入当前卡住的地方，按回车继续下一步……")
        self.input.returnPressed.connect(self.on_send)
        send_btn = QPushButton("发送")
        send_btn.clicked.connect(self.on_send)
        bottom.addWidget(self.input)
        bottom.addWidget(send_btn)
        root.addLayout(bottom)

    def open_debug(self):
        if not self.box.toPlainText():
            self.box.append("小黄鸭：" + self.engine.start_debug() + "\n")
        self.show()
        self.raise_()
        self.activateWindow()
        self.input.setFocus()                                                       # 与上文open_chat的不同是调用.start_debug()，把第一步引导语DEBUG_STEPS[0]追加进文本框，且无需参数topic

    def on_send(self):
        text = self.input.text().strip()
        self.input.clear()
        if not text:
            return
        self.box.append("我：" + text)
        self.box.append("小黄鸭：" + self.engine.reply_debug(text) + "\n")           # 只将调用的方法从chat换成debug

    def on_aha(self):
        self.box.append("小黄鸭：" + self.engine.celebrate_aha() + "\n")
        self.aha_triggered.emit()                                                   # 将庆祝返回值接入文本框，并发送庆祝信号，与下文小黄鸭换装联动

    def on_reset(self):
        self.box.append("小黄鸭：好呀，我们重新开始！\n" + self.engine.start_debug() + "\n")    # 重新开始，回到第一步

    def clear_history(self):
        self.box.clear()
        self.input.setFocus()                                                       # 手动清空调试消息记录（保留当前调试步骤，不打断思路）

class DuckWindow(QWidget):
    """桌面透明置顶小黄鸭主窗口。"""

    closed = Signal()                                                               # 无参频道，退出时发送

    def __init__(self):
        super().__init__()
        self.skin = "classic"
        self.appearance_mode = "png"                                                # 外观模式："png"（默认静态皮肤）或 "gif"（摇摆动图皮肤）
        self.is_happy = False                                                       # 当前是否处于摸头/顿悟的 2 秒开心状态
        self.interval = 1800
        self.dnd = False
        self.sound_enabled = True                                                   # 是否开启轻柔提示音效（默认开启，右键可随时关闭）
        self.engine = DialogueEngine()
        self.scheduler = LifeScheduler(rest_minutes=45)                             # 初始化实例属性：皮肤、主动对话间隔(秒)、勿扰(默认关)、对话引擎(创建对话类实例)、作息提醒间隔(创建日程类实例)

        self.setWindowTitle("桌面小黄鸭")
        self.setFixedSize(DUCK_SIZE, DUCK_SIZE)
        self.setWindowFlags(Qt.FramelessWindowHint | Qt.WindowStaysOnTopHint | Qt.Tool)
        self.setAttribute(Qt.WA_TranslucentBackground, True)                        # 设置标题、固定的大小、特性(无边框、置顶、工具)、属性(透明背景)

        self.pixmaps = {}                                                           # 意义在于启动时把 6 张透明 PNG 读进字典，换装和摸头瞬间切换，先存入内存，调用起来更快
        self.gif_frames = {}                                                        # 同步预解码 6 套透明 GIF 装扮帧序列，GIF 模式下换装不断拍、无白边闪烁
        self.gif_delay_ms = 50
        self.gif_frame_idx = 0
        for key in (*SKINS.keys(), "happy"):                                        # *拆包，拿到SKINS字典中的所有键，
            pix = QPixmap(str(resource_path(f"assets/duck_{key}.png")))             # 对每个key拿到相应的图片并成对添入字典，pix是一个QPixmap(像素图)实例，传入图片路径，自带.scaled缩放方法
            self.pixmaps[key] = pix.scaled(DUCK_SIZE, DUCK_SIZE, Qt.KeepAspectRatio, Qt.SmoothTransformation) # scaled方法传入四个参数，X、Y、保持比例、平滑转换(抗锯齿)
            gif_path = resource_path(f"assets/duck_{key}.gif")
            if gif_path.exists():
                frames, delay = load_gif_frames(gif_path, DUCK_SIZE)
                if frames:
                    self.gif_frames[key] = frames
                    if key == "classic":
                        self.gif_delay_ms = delay

        self.label = QLabel(self)                                                   # 将self直接传入QLabel，再传入照片后直接让小黄鸭图片铺满窗口本身，setPixmap方法设置像素图
        self.label.setFixedSize(DUCK_SIZE, DUCK_SIZE)
        self.label.setPixmap(self.pixmaps[self.skin])                               # label自身是空白展示框，塞文本显示文本，塞图片显示图片，且设置成与图片同样大小，确保图片完全占满
    
        self.press_pos = None
        self.drag_offset = None
        self.dragging = False                                                       # 先预设三个实例属性，按下坐标、偏移、拖拽

        self.bubble = SpeechBubble()                                                
        self.bubble.clicked.connect(self.open_chat_window)                          # 随实例创建一个SpeechBubble类实例，并将.open_chat_window方法与clicked频道关联，当bubble触发emit时自动将参数传入此方法
        self.chat_win = None
        self.debug_win = None                             
    # Attention:connect只起关联作用，将一个方法(动作)和一个信号(signal)联系起来，区别在于Qt内置的signal达成时自动执行emit()，从而调用信号connect的方法
    

        self.happy_timer = QTimer(self)
        self.happy_timer.setSingleShot(True)                                        #设置单次计时
        self.happy_timer.timeout.connect(self._end_happy)                           # 摸头或顿悟后展示 2 秒开心爱心图/动图，再自动切回当前装扮

        self.gif_timer = QTimer(self)                                               # 仅在 GIF 外观模式下启动的逐帧刷新闹钟，PNG 模式下关闭以节省资源
        self.gif_timer.timeout.connect(self._advance_gif_frame)

        self.remind_timer = QTimer(self)
        self.remind_timer.timeout.connect(self.on_remind)
        self.remind_timer.start(self.interval * 1000)           
    # 定时弹出生活话题或 45 分钟休息关怀，每30分钟循环触发一次on_remind，由scheduler调度器检测：1.是否连续盯屏满45分钟 2.未满则按当前时段挑话题

        self.pomodoro_timer = QTimer(self)                                          # 25 分钟番茄钟单次倒计时闹钟
        self.pomodoro_timer.setSingleShot(True)
        self.pomodoro_timer.timeout.connect(self.on_pomodoro_done)

        sr = QGuiApplication.primaryScreen().availableGeometry()
        self.move(sr.right() - DUCK_SIZE - 28, sr.bottom() - DUCK_SIZE - 28)        # 初始化窗口位置

    def _active_skin_key(self):
        return "happy" if self.is_happy else self.skin

    def _refresh_duck_display(self):                                                # 根据当前外观模式（PNG/GIF）和装扮统一刷新小黄鸭画面
        key = self._active_skin_key()
        if self.appearance_mode == "gif" and key in self.gif_frames:
            frames = self.gif_frames[key]
            self.label.setPixmap(frames[self.gif_frame_idx % len(frames)])
        else:
            self.label.setPixmap(self.pixmaps[key])

    def _advance_gif_frame(self):                                                   # GIF 模式下推进到下一帧
        key = self._active_skin_key()
        frames = self.gif_frames.get(key)
        if not frames:
            return
        self.gif_frame_idx = (self.gif_frame_idx + 1) % len(frames)
        self.label.setPixmap(frames[self.gif_frame_idx])

    def set_appearance_mode(self, mode):                                            # 在静态 PNG 与摇摆 GIF 外观之间手动切换，保持当前装扮不变
        if mode not in APPEARANCE_MODES:
            return
        self.appearance_mode = mode
        if mode == "gif" and self.gif_frames:
            if not self.gif_timer.isActive():
                self.gif_timer.start(self.gif_delay_ms)
        else:
            self.gif_timer.stop()
        self._refresh_duck_display()

    def set_skin(self, key):
        self.skin = key
        self.is_happy = False
        self.happy_timer.stop()
        self._refresh_duck_display()                                                # 切换皮肤方法（PNG/GIF 模式通用，GIF 下保留当前帧不断拍）

    def show_happy(self):
        self.is_happy = True
        self._refresh_duck_display()
        self.happy_timer.start(2000)                                                # 切换 happy 表情 2 秒（跟随当前 PNG/GIF 模式）

    def _end_happy(self):
        self.is_happy = False
        self._refresh_duck_display()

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
    
    def open_chat_window(self, topic=None):
        if self.chat_win is None:
            self.chat_win = ChatDialog(self.engine)
        self.chat_win.open_chat(topic)
        return self.chat_win                                                        # 仅初次触发时新建，后续只重复升起

    def open_debug_window(self):
        if self.debug_win is None:
            self.debug_win = DebugDialog(self.engine)
            self.debug_win.aha_triggered.connect(self.show_happy)
        self.debug_win.open_debug()
        return self.debug_win                                                       # 只初次触发时新建并连接一次show_happy
    # aha_btn被click，自动发送信号触发.on_aha方法，进而发送aha_triggered触发.show_happy换皮肤

    """
    下面为鼠标与窗口事件回调，与上文业务方法区分：
    Attention：下文共重写(Override)了 6 个 QWidget 内置事件方法（5 个鼠标/右键事件 + 底部 closeEvent）：
    - 按下/移动/释放/双击：任意鼠标操作触发，Qt自动打包QMouseEvent传给event（.button()/.buttons()/.globalPosition()均为QMouseEvent的方法），内部再用Qt.LeftButton筛选左键；
    - contextMenuEvent：右键请求菜单时触发，Qt自动传入QContextMenuEvent（提供event.globalPos()获取整数坐标）。
    """
    
    def mousePressEvent(self, event):
        if event.button() == Qt.LeftButton:                                         # 仅在按左键瞬间触发
            self.press_pos = event.globalPosition().toPoint()                       # 记录下此刻的鼠标全局位置,toPoint将浮点数转整数，方便后续移动，下同
            self.drag_offset = self.press_pos - self.frameGeometry().topLeft()      # 算出鼠标坐标和窗口左上角坐标之差|相对距离，作为后续移动的修正项
            self.dragging = False                                                   # 初始化一个默认假的拖拽实例属性，方便后续判断调用

    def mouseMoveEvent(self, event):
        if event.buttons() & Qt.LeftButton and self.press_pos:                      # 此前有被左键点击过，且左键未松开(持续检测)
            pos = event.globalPosition().toPoint()                                  # 记录下此刻的鼠标位置（移动后，局部变量），与上文的实例属性区分
            if not self.dragging and (pos - self.press_pos).manhattanLength() >= 6: # 配合上文的初始化，且移动后位置与上文实例位置的曼哈顿距离大于等于6
                self.dragging = True                                                # 判断为确实在拖拽
                self.bubble.hide()                                                  # 隐藏聊天气泡
            if self.dragging:
                self.move(pos - self.drag_offset)                                   # 如果被拖拽了，把小黄鸭窗口左上角设为新的鼠标所在位置-上述偏移量

    def mouseReleaseEvent(self, event):
        if event.button() == Qt.LeftButton:
            if not self.dragging:
                self.pet_duck()
            self.press_pos = None
            self.dragging = False                                                   # 松开按键且未拖拽→显示摸头反馈并将属性返回默认

    def mouseDoubleClickEvent(self, event):
        if event.button() == Qt.LeftButton:
            self.open_chat_window()                                                 # 仅左键双击打开聊天窗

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

        mode_menu = menu.addMenu("外观风格")
        mode_group = QActionGroup(mode_menu)
        for mode_key, mode_name in APPEARANCE_MODES.items():
            act = QAction(mode_name, mode_menu, checkable=True)
            act.setChecked(self.appearance_mode == mode_key)
            act.triggered.connect(lambda _c=False, m=mode_key: self.set_appearance_mode(m))
            mode_group.addAction(act)
            mode_menu.addAction(act)

        skin_menu = menu.addMenu("切换装扮")
        skin_group = QActionGroup(skin_menu)                                        # 在创建Qt实例时传其他实例是将内存托管给后者，后者存在与否与前者直接关联
        for key, name in SKINS.items():
            act = QAction(name, skin_menu, checkable=True)                          # 这里传skin_menu理由同上，仅用作生死捆绑
            act.setChecked(self.skin == key)                                        # 检测到当前装扮对应的key自动在相应的act后打勾
            act.triggered.connect(lambda _c=False, k=key: self.set_skin(k))         # 把点击信号连到单行lambda，点击该项时才执行set_skin(k) lambda是匿名单行小函数：_c=False用来接住triggered信号自带的bool勾选值，k=key用来在循环当场锁定本轮的装扮名（防止lambda延迟绑定导致全变成最后一套）
            skin_group.addAction(act)
            skin_menu.addAction(act)                                                # 先把选项传给skin_group作为互斥组，再传skin_menu确保在子菜单中显示出来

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
        menu = self.build_context_menu()
        menu.exec(event.globalPos())                                                # 获取触发右键菜单瞬间的屏幕整数坐标并弹出菜单；.exec()开启局部事件循环，等用户选完或点外部取消后再返回

    def set_interval(self, seconds):
        self.interval = seconds
        self.remind_timer.start(seconds * 1000)

    def set_dnd(self, dnd):
        self.dnd = dnd
        if dnd:
            self.bubble.hide()

    def set_sound_enabled(self, enabled):
        self.sound_enabled = enabled

    def toggle_pomodoro(self):                                                      # 开启或取消 25 分钟番茄钟
        if self.pomodoro_timer.isActive():
            self.pomodoro_timer.stop()
            self.bubble.show_message("已取消番茄钟，随时可以重新开始~", self.frameGeometry(), clickable=False)
        else:
            self.pomodoro_timer.start(POMODORO_MINUTES * 60 * 1000)
            self.bubble.show_message(f"🍅 番茄钟开始！专注 {POMODORO_MINUTES} 分钟，到点我会叮一声叫你~", self.frameGeometry(), clickable=False)

    def on_pomodoro_done(self):                                                     # 番茄钟到点：冒爱心 + 轻柔双音“叮咚~” + 弹出休息气泡
        self.show_happy()
        self.play_sound("chime_done.wav")
        self.bubble.show_message(f"🍅 {POMODORO_MINUTES} 分钟番茄钟完成啦！起身喝杯水、远眺放松一下眼睛吧~", self.frameGeometry(), clickable=True)

    def closeEvent(self, event):                                            # Override .closeEvent()方法
        self.happy_timer.stop()
        self.gif_timer.stop()
        self.remind_timer.stop()
        self.pomodoro_timer.stop()
        self.bubble.close()
        if self.chat_win is not None:
            self.chat_win.close()
        if self.debug_win is not None:
            self.debug_win.close()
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
    QTimer.singleShot( 400, lambda: win.bubble.show_message("咕嘎~ 我来陪你啦！轻点摸摸我，双击聊天，右键可以换墨镜哦~" , win.frameGeometry() , clickable=True ))
    return app.exec()                                                              # 直到app.quit触发app.exec才return 0 然后main return 0交给SystemExit 退出所有程序


if __name__ == "__main__":
    raise SystemExit(main())
