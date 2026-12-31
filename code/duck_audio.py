"""预载鸭叫，连点时每一次都从头播放，保留上一声的尾音。"""

import os
from pathlib import Path

os.environ.setdefault("PYGAME_HIDE_SUPPORT_PROMPT", "1")
from pygame import error as AudioError, mixer


class QuackPlayer:
    def __init__(self, path: Path):
        self.path = path
        self.sample = None

    def prepare(self):
        """在切换模式时打开设备并读取一次音效，点击时只分配声道。"""
        if self.sample is not None:
            return
        try:
            mixer.init(frequency=44100, size=-16, channels=2, buffer=512)
            mixer.set_num_channels(12)
            self.sample = mixer.Sound(str(self.path))
            self.sample.set_volume(0.5)  # 为相邻几声重叠留出余量
        except (AudioError, OSError):
            # 没有可用设备时仍保留张嘴动作。重新开启声音时再尝试初始化。
            self.close()

    def play(self):
        if self.sample is None:
            return False
        try:
            # 优先空闲声道。全部占满时仅替换最早的一声，不排队补播。
            mixer.find_channel(force=True).play(self.sample)
            return True
        except AudioError:
            return False

    def close(self):
        self.sample = None
        mixer.quit()
