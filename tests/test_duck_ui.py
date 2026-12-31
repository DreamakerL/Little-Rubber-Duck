"""Automated PySide6 UI tests for clear-history, PNG/GIF appearance, wardrobe, and AI chat."""
import json
import os
import sys
import tempfile
import threading
import time
import unittest
import wave
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from pathlib import Path
from unittest import mock

import numpy as np

os.environ.setdefault("QT_QPA_PLATFORM", "offscreen")
os.environ.setdefault("SDL_AUDIODRIVER", "dummy")

CODE_DIR = Path(__file__).resolve().parent.parent / "code"
if str(CODE_DIR) not in sys.path:
    sys.path.insert(0, str(CODE_DIR))

from PySide6.QtCore import QEvent, QPoint, QPointF, Qt
from PySide6.QtGui import QImage, QMouseEvent, QPixmap
from PySide6.QtTest import QTest
from PySide6.QtWidgets import QApplication, QLineEdit, QPushButton

import main as duck_main
from ai_client import PROVIDER_PRESETS, AIConfig
from duck_brain import SKINS, DialogueEngine
from settings_store import default_settings, load_settings, save_settings
from wardrobe import COATS, DEFAULT_WARDROBE, FACEWEARS, HEADWEARS, NECKWEARS, WardrobeState


def _image_bytes(pix):
    img = pix.toImage().convertToFormat(QImage.Format_RGBA8888)
    return bytes(img.constBits())


def _wait_until(predicate, timeout=3.0):
    deadline = time.monotonic() + timeout
    app = QApplication.instance()
    while time.monotonic() < deadline:
        if app is not None:
            app.processEvents()
        if predicate():
            return True
        time.sleep(0.01)
    if app is not None:
        app.processEvents()
    return bool(predicate())


def _send_left_mouse(win, kind, pos):
    """Send absolute coordinates even when the duck moves during the gesture."""
    button = Qt.NoButton if kind == QEvent.MouseMove else Qt.LeftButton
    buttons = Qt.NoButton if kind == QEvent.MouseButtonRelease else Qt.LeftButton
    event = QMouseEvent(
        kind, QPointF(win.mapFromGlobal(pos)), QPointF(pos), button, buttons, Qt.NoModifier
    )
    QApplication.sendEvent(win, event)


class _MockAIServer:
    def __init__(self):
        self.requests = []
        self.status_code = 200
        self.reply_text = "模拟小黄鸭 AI 回复"
        self.delay_sec = 0.0
        self._lock = threading.Lock()
        parent = self

        class Handler(BaseHTTPRequestHandler):
            def log_message(self, format, *args):
                return

            def do_POST(self):
                length = int(self.headers.get("Content-Length", "0"))
                raw = self.rfile.read(length)
                body = json.loads(raw.decode("utf-8")) if raw else {}
                with parent._lock:
                    parent.requests.append(
                        {
                            "path": self.path,
                            "headers": dict(self.headers),
                            "body": body,
                        }
                    )
                    status = parent.status_code
                    reply = parent.reply_text
                    delay = parent.delay_sec
                if delay > 0:
                    time.sleep(delay)
                try:
                    if status == 200:
                        payload = {"choices": [{"message": {"content": reply}}]}
                    else:
                        payload = {"error": {"message": f"mock error {status}"}}
                    encoded = json.dumps(payload, ensure_ascii=False).encode("utf-8")
                    self.send_response(status)
                    self.send_header("Content-Type", "application/json; charset=utf-8")
                    self.send_header("Content-Length", str(len(encoded)))
                    self.end_headers()
                    self.wfile.write(encoded)
                except (BrokenPipeError, ConnectionResetError, OSError):
                    return

        self.server = ThreadingHTTPServer(("127.0.0.1", 0), Handler)
        self.server.daemon_threads = True
        self.base_url = f"http://127.0.0.1:{self.server.server_port}/v1"
        self._thread = threading.Thread(target=self.server.serve_forever, daemon=True)
        self._thread.start()

    def close(self):
        self.server.shutdown()
        self.server.server_close()
        self._thread.join(timeout=2.0)


class DuckUITests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.app = QApplication.instance() or QApplication([])

    def setUp(self):
        self._prev_settings_env = os.environ.get("DUCK_SETTINGS_PATH")
        self._tmpdir = tempfile.TemporaryDirectory()
        self._settings_path = Path(self._tmpdir.name) / "settings.json"
        os.environ["DUCK_SETTINGS_PATH"] = str(self._settings_path)

    def tearDown(self):
        if self._prev_settings_env is None:
            os.environ.pop("DUCK_SETTINGS_PATH", None)
        else:
            os.environ["DUCK_SETTINGS_PATH"] = self._prev_settings_env
        self._tmpdir.cleanup()

    def _find_button(self, widget, label):
        for btn in widget.findChildren(QPushButton):
            if btn.text() == label:
                return btn
        return None

    def test_chat_dialog_clear_history(self):
        dlg = duck_main.ChatDialog(DialogueEngine())
        try:
            dlg.open_chat()
            dlg.input.setText("今天骑车过东吴桥好累")
            dlg.on_send()
            self.assertIn("我：今天骑车过东吴桥好累", dlg.box.toPlainText())
            self.assertIn("小黄鸭：", dlg.box.toPlainText())

            clear_btn = self._find_button(dlg, "清空记录")
            self.assertIsNotNone(clear_btn, "ChatDialog 缺少「清空记录」按钮")
            clear_btn.click()
            self.assertEqual(dlg.box.toPlainText(), "")

            # Can continue chatting normally after clearing
            dlg.input.setText("你好鸭")
            dlg.on_send()
            self.assertIn("我：你好鸭", dlg.box.toPlainText())
        finally:
            dlg.close()

    def test_enter_key_in_chat_and_debug_sends_once_without_opening_ai_settings(self):
        server = self._start_mock_server()
        server.reply_text = "回车发送成功"
        win = duck_main.DuckWindow(settings_path=self._settings_path)
        self.addCleanup(win.close)

        for label, opener, key in (
            ("chat-return", win.open_chat_window, Qt.Key_Return),
            ("chat-enter", win.open_chat_window, Qt.Key_Enter),
            ("debug-return", win.open_debug_window, Qt.Key_Return),
            ("debug-enter", win.open_debug_window, Qt.Key_Enter),
        ):
            with self.subTest(case=label):
                dlg = opener()
                self.app.processEvents()

                # Reproduce user flow: click mode_btn to configure & save API, then press Enter in input
                dlg.mode_btn.click()
                self.app.processEvents()
                ai_dlg = win.ai_win
                self.assertIsNotNone(ai_dlg)
                self.assertTrue(ai_dlg.isVisible())
                ai_dlg.preset_combo.setCurrentIndex(ai_dlg.preset_combo.findData("custom"))
                ai_dlg.protocol_combo.setCurrentIndex(ai_dlg.protocol_combo.findData("openai_chat"))
                ai_dlg.base_url_edit.setText(server.base_url)
                ai_dlg.api_key_edit.setText("sk-enter-test")
                ai_dlg.model_edit.setText("mock-model")
                ai_dlg.enabled_check.setChecked(True)
                ai_dlg.save_btn.click()
                self.app.processEvents()
                self.assertFalse(ai_dlg.isVisible())

                req_before = len(server.requests)
                dlg.input.setFocus()
                dlg.input.setText(f"测试消息-{label}")
                self.app.processEvents()
                QTest.keyClick(dlg.input, key)
                self.app.processEvents()

                self.assertFalse(
                    ai_dlg.isVisible(),
                    f"{label}: pressing Enter in input unexpectedly re-opened AISettingsDialog!",
                )
                self.assertTrue(
                    _wait_until(lambda: dlg._pending_request_id is None and not dlg._workers)
                )
                self.assertEqual(
                    len(server.requests),
                    req_before + 1,
                    f"{label}: pressing Enter should send exactly once",
                )
                self.assertIn(f"我：测试消息-{label}", dlg.box.toPlainText())
                self.assertIn("小黄鸭：回车发送成功", dlg.box.toPlainText())

                # Pressing Enter on empty input must also never trigger mode_btn or other toolbar buttons
                QTest.keyClick(dlg.input, key)
                self.app.processEvents()
                self.assertFalse(ai_dlg.isVisible())
                self.assertEqual(len(server.requests), req_before + 1)

    def test_debug_dialog_clear_history_preserves_step(self):
        engine = DialogueEngine()
        dlg = duck_main.DebugDialog(engine)
        try:
            dlg.open_debug()
            dlg.input.setText("我想算 1+1")
            dlg.on_send()
            dlg.input.setText("结果变成了 11")
            dlg.on_send()
            self.assertEqual(engine.debug_step, 2)
            self.assertNotEqual(dlg.box.toPlainText(), "")

            clear_btn = self._find_button(dlg, "清空记录")
            self.assertIsNotNone(clear_btn, "DebugDialog 缺少「清空记录」按钮")
            clear_btn.click()
            self.assertEqual(dlg.box.toPlainText(), "")
            self.assertEqual(engine.debug_step, 2)

            dlg.input.setText("刚改了字符串拼接")
            dlg.on_send()
            self.assertEqual(engine.debug_step, 3)
            self.assertIn("我：刚改了字符串拼接", dlg.box.toPlainText())
        finally:
            dlg.close()

    def test_duck_window_default_png_and_gif_assets_loaded(self):
        win = duck_main.DuckWindow()
        try:
            self.assertEqual(win.appearance_mode, "png")
            self.assertFalse(win.gif_timer.isActive())
            expected_keys = (*SKINS.keys(), "happy")
            for key in expected_keys:
                self.assertIn(key, win.gif_frames)
                frames = win.gif_frames[key]
                self.assertEqual(len(frames), 12, f"GIF {key} 应包含 12 帧")
                for pix in frames:
                    self.assertFalse(pix.isNull())
                    self.assertEqual(pix.width(), duck_main.DUCK_SIZE)
                    self.assertEqual(pix.height(), duck_main.DUCK_SIZE)
        finally:
            win.close()

    def test_duck_window_switch_png_gif_and_skins(self):
        win = duck_main.DuckWindow()
        try:
            win.set_skin("sunglasses")
            win.set_appearance_mode("gif")
            self.assertEqual(win.appearance_mode, "gif")
            self.assertEqual(win.skin, "sunglasses")
            self.assertTrue(win.gif_timer.isActive())

            idx0 = win.gif_frame_idx
            win._advance_gif_frame()
            self.assertEqual(win.gif_frame_idx, (idx0 + 1) % 12)
            self.assertEqual(
                win.label.pixmap().cacheKey(),
                win.gif_frames["sunglasses"][win.gif_frame_idx].cacheKey(),
            )

            # Switching skin in GIF mode preserves frame beat and updates immediately
            saved_idx = win.gif_frame_idx
            win.set_skin("midnight")
            self.assertEqual(win.skin, "midnight")
            self.assertEqual(win.gif_frame_idx, saved_idx)
            self.assertEqual(
                win.label.pixmap().cacheKey(),
                win.gif_frames["midnight"][saved_idx].cacheKey(),
            )

            # Switching back to PNG stops GIF timer and restores static skin
            win.set_appearance_mode("png")
            self.assertEqual(win.appearance_mode, "png")
            self.assertFalse(win.gif_timer.isActive())
            self.assertEqual(
                win.label.pixmap().cacheKey(),
                win.pixmaps["midnight"].cacheKey(),
            )
        finally:
            win.close()

    def test_duck_window_happy_in_gif_mode_and_restore(self):
        win = duck_main.DuckWindow()
        try:
            win.set_skin("crown")
            win.set_appearance_mode("gif")
            win.show_happy()
            self.assertTrue(win.is_happy)
            self.assertTrue(win.happy_timer.isActive())
            self.assertEqual(
                win.label.pixmap().cacheKey(),
                win.active_gif_happy[win.gif_frame_idx].cacheKey(),
            )
            self.assertNotEqual(
                _image_bytes(win.label.pixmap()),
                _image_bytes(win.gif_frames["happy"][win.gif_frame_idx]),
            )
            self.assertNotEqual(
                _image_bytes(win.label.pixmap()),
                _image_bytes(win.gif_frames["crown"][win.gif_frame_idx]),
            )

            win._advance_gif_frame()
            self.assertEqual(
                win.label.pixmap().cacheKey(),
                win.active_gif_happy[win.gif_frame_idx].cacheKey(),
            )

            win._end_happy()
            self.assertFalse(win.is_happy)
            self.assertTrue(win.gif_timer.isActive())
            self.assertEqual(
                win.label.pixmap().cacheKey(),
                win.gif_frames["crown"][win.gif_frame_idx].cacheKey(),
            )

            # Bare classic happy state still maps directly to gif_frames["happy"]
            win.set_skin("classic")
            win.show_happy()
            self.assertEqual(
                win.label.pixmap().cacheKey(),
                win.gif_frames["happy"][win.gif_frame_idx].cacheKey(),
            )
        finally:
            win.close()

    def test_set_skin_during_happy_shows_new_skin_immediately(self):
        win = duck_main.DuckWindow()
        try:
            win.set_appearance_mode("gif")
            win.show_happy()
            self.assertTrue(win.is_happy)
            win.set_skin("scarf")
            self.assertFalse(win.is_happy)
            self.assertFalse(win.happy_timer.isActive())
            self.assertEqual(
                win.label.pixmap().cacheKey(),
                win.gif_frames["scarf"][win.gif_frame_idx].cacheKey(),
            )
        finally:
            win.close()

    def test_context_menu_simplified_and_double_click_feedback_menu(self):
        win = duck_main.DuckWindow(settings_path=self._settings_path)
        try:
            menu = win.build_context_menu()
            submenu_titles = [a.text() for a in menu.actions() if a.menu()]
            action_titles = [a.text() for a in menu.actions()]

            self.assertNotIn("外观风格", submenu_titles)
            self.assertNotIn("切换装扮", submenu_titles)
            self.assertIn("左键单击反馈", submenu_titles)
            self.assertIn("自由换装衣橱…", action_titles)
            self.assertIn("AI 对话设置…", action_titles)

            double_menu = next(a.menu() for a in menu.actions() if a.text() == "左键双击反馈")
            double_actions = {a.text(): a for a in double_menu.actions()}
            self.assertEqual(
                set(double_actions.keys()),
                {"打开聊天窗口", "跟随单击（连点不聊天）", "摸头一次"},
            )
            self.assertTrue(double_actions["打开聊天窗口"].isChecked())
            double_actions["跟随单击（连点不聊天）"].trigger()
            self.assertFalse(double_actions["打开聊天窗口"].isChecked())
            self.assertEqual(win.double_click_action, "repeat")
            self.assertEqual(load_settings(self._settings_path)["double_click_action"], "repeat")
            single_menu = next(a.menu() for a in menu.actions() if a.text() == "左键单击反馈")
            single_actions = {a.text(): a for a in single_menu.actions()}
            self.assertTrue(single_actions["摸头（冒爱心）"].isChecked())
            single_actions["叫一声（嘎）"].trigger()
            self.assertFalse(single_actions["摸头（冒爱心）"].isChecked())
            self.assertEqual(load_settings(self._settings_path)["left_click_action"], "quack")
            self.assertEqual(win.double_click_action, "repeat")
        finally:
            win.close()

    def test_native_double_click_fires_only_the_selected_action(self):
        win = duck_main.DuckWindow()
        self.addCleanup(win.close)
        win.show()
        self.app.processEvents()
        for mode in ("chat", "pet"):
            with self.subTest(mode=mode), mock.patch.object(win, "_trigger_action") as trigger:
                win.set_double_click_action(mode)
                # QWindow delivers the full press, release, double-click, release sequence.
                QTest.mouseDClick(win.windowHandle(), Qt.LeftButton)
                trigger.assert_called_once_with(mode)
                self.assertFalse(win.single_click_timer.isActive())
                self.assertIsNone(win.press_pos)

    def test_repeat_mode_responds_immediately_to_every_click(self):
        win = duck_main.DuckWindow()
        self.addCleanup(win.close)
        win.set_double_click_action("repeat")
        win.show()
        self.app.processEvents()
        with mock.patch.object(win, "pet_duck") as pet:
            QTest.mouseClick(win.windowHandle(), Qt.LeftButton)
            pet.assert_called_once()
            QTest.mouseDClick(win.windowHandle(), Qt.LeftButton)
            self.assertEqual(pet.call_count, 3)
            self.assertIsNone(win.chat_win)
            self.assertFalse(win.single_click_timer.isActive())

    def test_rapid_quacks_reach_mixed_output_without_truncation(self):
        # SDL writes real mixer output to a file without using the user's speakers.
        output = Path(self._tmpdir.name) / "mix.raw"
        with mock.patch.dict(os.environ, SDL_AUDIODRIVER="disk", SDL_DISKAUDIOFILE=str(output)):
            win = duck_main.DuckWindow()
            try:
                win.set_double_click_action("repeat")
                win.set_left_click_action("quack")
                win.show()
                self.app.processEvents()
                sample = win.quack_player.sample
                self.assertIsNotNone(sample)
                start = win.pos() + QPoint(70, 70)
                for _ in range(4):
                    for kind in (QEvent.MouseButtonPress, QEvent.MouseButtonDblClick):
                        _send_left_mouse(win, kind, start)
                        _send_left_mouse(win, QEvent.MouseButtonRelease, start)
                        self.assertEqual(win.expression, "quack")
                        self.assertFalse(win.single_click_timer.isActive())
                        QTest.qWait(75)
                self.assertIsNone(win.chat_win)
                self.assertTrue(_wait_until(lambda: sample.get_num_channels() == 0))
            finally:
                win.close()

        with wave.open(str(CODE_DIR / "assets/quack.wav"), "rb") as wav:
            pcm = wav.readframes(wav.getnframes())
        original = np.frombuffer(pcm, dtype="<i2")[::2].astype(float)
        mixed = np.fromfile(output, dtype="<i2")[::2].astype(float)
        # Locate each copy of the original in the mix, then verify the entire tail of each.
        corr = np.correlate(mixed, original, mode="valid") / (original @ original)
        matches = np.flatnonzero(corr > 0.35)
        groups = np.split(matches, np.where(np.diff(matches) > 100)[0] + 1)
        self.assertEqual(len(groups), 8)
        expected = np.zeros_like(mixed)
        for group in groups:
            start = group[np.argmax(corr[group])]
            expected[start:start + len(original)] += original * 0.5
        self.assertLess(np.max(np.abs(mixed - expected)), 5)

    def test_quack_preserves_outfit_mute_and_drag_behavior(self):
        win = duck_main.DuckWindow()
        self.addCleanup(win.close)
        win.set_wardrobe(WardrobeState(coat="black", facewear="sunglasses", neckwear="scarf"))
        win.set_double_click_action("repeat")
        win.set_left_click_action("quack")
        win.show()
        self.app.processEvents()
        with mock.patch.object(win.quack_player, "play", return_value=True) as play:
            QTest.mouseDClick(win.windowHandle(), Qt.LeftButton)
            self.assertEqual(play.call_count, 2)
            self.assertEqual(win.label.pixmap().cacheKey(), win.active_png_quack.cacheKey())
            win.set_appearance_mode("gif")
            self.assertEqual(win.label.pixmap().cacheKey(), win.active_gif_quack[win.gif_frame_idx].cacheKey())
            pos = win.pos() + QPoint(70, 70)
            _send_left_mouse(win, QEvent.MouseButtonDblClick, pos)
            _send_left_mouse(win, QEvent.MouseButtonRelease, pos + QPoint(45, 0))
            self.assertEqual(play.call_count, 2)
            win.set_sound_enabled(False)
            win.trigger_left_click()
            self.assertEqual(play.call_count, 2)
            self.assertEqual(win.expression, "quack")
            self.assertTrue(_wait_until(lambda: win.expression == "normal"))
            win.set_left_click_action("pet")
            win.trigger_left_click()
            self.assertTrue(win.is_happy)
            self.assertFalse(win.quack_timer.isActive())

    def test_small_diagonal_jitter_is_one_click_and_orphan_release_is_ignored(self):
        win = duck_main.DuckWindow()
        self.addCleanup(win.close)
        origin = win.pos()
        start = origin + QPoint(70, 70)
        jitter = QApplication.startDragDistance() // 2
        end = start + QPoint(jitter, jitter)
        with mock.patch.object(win, "pet_duck") as pet:
            _send_left_mouse(win, QEvent.MouseButtonRelease, start)
            self.assertFalse(win.single_click_timer.isActive())
            _send_left_mouse(win, QEvent.MouseButtonPress, start)
            _send_left_mouse(win, QEvent.MouseMove, end)
            _send_left_mouse(win, QEvent.MouseButtonRelease, end)
            self.assertEqual(win.pos(), origin)
            self.assertTrue(win.single_click_timer.isActive())
            pet.assert_not_called()
            self.assertTrue(_wait_until(lambda: pet.called))
            pet.assert_called_once()

    def test_drag_tracks_release_even_when_moves_are_coalesced_or_reversed(self):
        win = duck_main.DuckWindow()
        self.addCleanup(win.close)
        win.set_double_click_action("repeat")
        origin = win.pos()
        start = origin + QPoint(60, 80)
        delta = QPoint(QApplication.startDragDistance() + 10, -25)
        with mock.patch.object(win, "_trigger_action") as trigger:
            _send_left_mouse(win, QEvent.MouseButtonPress, start)
            _send_left_mouse(win, QEvent.MouseMove, start + delta)
            self.assertEqual(win.pos(), origin + delta)
            _send_left_mouse(win, QEvent.MouseButtonRelease, start)
            self.assertEqual(win.pos(), origin)
            _send_left_mouse(win, QEvent.MouseButtonPress, start)
            _send_left_mouse(win, QEvent.MouseButtonRelease, start + delta)
            self.assertEqual(win.pos(), origin + delta)
            self.assertIsNone(win.press_pos)
            self.assertFalse(win.dragging)
            trigger.assert_not_called()

    def test_drag_on_second_press_cancels_both_click_actions(self):
        win = duck_main.DuckWindow()
        self.addCleanup(win.close)
        origin = win.pos()
        start = origin + QPoint(75, 75)
        delta = QPoint(-50, -45)
        with mock.patch.object(win, "_trigger_action") as trigger:
            _send_left_mouse(win, QEvent.MouseButtonPress, start)
            _send_left_mouse(win, QEvent.MouseButtonRelease, start)
            _send_left_mouse(win, QEvent.MouseButtonDblClick, start)
            trigger.assert_not_called()
            _send_left_mouse(win, QEvent.MouseButtonRelease, start + delta)
            self.assertEqual(win.pos(), origin + delta)
            self.assertFalse(win.single_click_timer.isActive())
            trigger.assert_not_called()

    def test_pomodoro_start_and_done_sfx_and_mute_respect(self):
        win = duck_main.DuckWindow(settings_path=self._settings_path)
        try:
            with mock.patch.object(duck_main, "play_chime") as mock_play:
                win.toggle_pomodoro()  # Start
                mock_play.assert_called_once_with("pomodoro_start.wav")

                mock_play.reset_mock()
                win.toggle_pomodoro()  # Cancel -> silent
                mock_play.assert_not_called()

                win.set_sound_enabled(False)
                win.toggle_pomodoro()  # Start while muted -> silent
                mock_play.assert_not_called()

                win.set_sound_enabled(True)
                win.on_pomodoro_done()
                mock_play.assert_called_once_with("chime_done.wav")
        finally:
            win.close()

    def test_compose_layers_skips_null_and_creates_transparent_pixmap(self):
        base = QPixmap(duck_main.DUCK_SIZE, duck_main.DUCK_SIZE)
        base.fill(duck_main.Qt.transparent)
        out = duck_main.compose_layers([QPixmap(), base, None], size=duck_main.DUCK_SIZE)
        self.assertFalse(out.isNull())
        self.assertEqual(out.width(), duck_main.DUCK_SIZE)
        self.assertEqual(out.height(), duck_main.DUCK_SIZE)

    def test_custom_wardrobe_updates_png_and_gif_composites(self):
        win = duck_main.DuckWindow()
        try:
            custom = WardrobeState(
                coat="white",
                headwear="crown",
                facewear="glasses",
                neckwear="bowtie",
            )
            win.set_wardrobe(custom)
            self.assertEqual(win.wardrobe, custom)
            self.assertEqual(win.skin, "custom")
            self.assertFalse(win.active_png_normal.isNull())
            self.assertEqual(win.active_png_normal.width(), duck_main.DUCK_SIZE)
            self.assertEqual(win.active_png_normal.height(), duck_main.DUCK_SIZE)
            self.assertEqual(
                win.label.pixmap().cacheKey(),
                win.active_png_normal.cacheKey(),
            )
            self.assertNotEqual(
                _image_bytes(win.label.pixmap()),
                _image_bytes(win.pixmaps["classic"]),
            )

            win.set_appearance_mode("gif")
            self.assertEqual(len(win.active_gif_normal), 12)
            for idx, frame in enumerate(win.active_gif_normal):
                self.assertFalse(frame.isNull())
                self.assertEqual(frame.width(), duck_main.DUCK_SIZE)
                self.assertEqual(frame.height(), duck_main.DUCK_SIZE)
                self.assertNotEqual(
                    _image_bytes(frame),
                    _image_bytes(win.gif_frames["classic"][idx]),
                )
            win._advance_gif_frame()
            self.assertEqual(
                win.label.pixmap().cacheKey(),
                win.active_gif_normal[win.gif_frame_idx].cacheKey(),
            )
        finally:
            win.close()

    def test_happy_midnight_keeps_coat_and_neckwear_hides_opaque_sunglasses(self):
        win = duck_main.DuckWindow()
        try:
            win.set_skin("midnight")
            expected_png = duck_main.compose_layers(
                [
                    win.wardrobe_renderer.png_layers["coat_black_happy"],
                    win.wardrobe_renderer.png_layers["neck_scarf"],
                ],
                size=duck_main.DUCK_SIZE,
            )
            win.show_happy()
            self.assertEqual(_image_bytes(win.label.pixmap()), _image_bytes(expected_png))
            self.assertNotEqual(
                _image_bytes(win.label.pixmap()),
                _image_bytes(win.pixmaps["happy"]),
            )
            self.assertNotEqual(
                _image_bytes(win.label.pixmap()),
                _image_bytes(win.pixmaps["midnight"]),
            )

            win.set_appearance_mode("gif")
            expected_gif0 = duck_main.compose_layers(
                [
                    win.wardrobe_renderer.gif_layers["coat_black_happy"][0],
                    win.wardrobe_renderer.gif_layers["neck_scarf"][0],
                ],
                size=duck_main.DUCK_SIZE,
            )
            self.assertEqual(_image_bytes(win.active_gif_happy[0]), _image_bytes(expected_gif0))

            win._end_happy()
            self.assertEqual(
                win.label.pixmap().cacheKey(),
                win.gif_frames["midnight"][win.gif_frame_idx].cacheKey(),
            )
            win.set_appearance_mode("png")
            self.assertEqual(
                win.label.pixmap().cacheKey(),
                win.pixmaps["midnight"].cacheKey(),
            )
        finally:
            win.close()

    def test_happy_keeps_transparent_glasses_visible(self):
        win = duck_main.DuckWindow()
        try:
            state = WardrobeState(
                coat="white",
                headwear="none",
                facewear="glasses",
                neckwear="bowtie",
            )
            win.set_wardrobe(state)
            self.assertEqual(state.visible_facewear(True), "glasses")
            expected_with_glasses = duck_main.compose_layers(
                [
                    win.wardrobe_renderer.png_layers["coat_white_happy"],
                    win.wardrobe_renderer.png_layers["neck_bowtie"],
                    win.wardrobe_renderer.png_layers["face_glasses"],
                ],
                size=duck_main.DUCK_SIZE,
            )
            without_glasses = duck_main.compose_layers(
                [
                    win.wardrobe_renderer.png_layers["coat_white_happy"],
                    win.wardrobe_renderer.png_layers["neck_bowtie"],
                ],
                size=duck_main.DUCK_SIZE,
            )
            win.show_happy()
            self.assertEqual(
                _image_bytes(win.label.pixmap()),
                _image_bytes(expected_with_glasses),
            )
            self.assertNotEqual(
                _image_bytes(win.label.pixmap()),
                _image_bytes(without_glasses),
            )
        finally:
            win.close()

    def test_wardrobe_dialog_live_updates_random_and_context_menu(self):
        win = duck_main.DuckWindow()
        try:
            menu = win.build_context_menu()
            actions = menu.actions()
            wardrobe_act = next(a for a in actions if a.text() == "自由换装衣橱…")
            wardrobe_act.trigger()

            dlg = win.wardrobe_win
            self.assertIsNotNone(dlg)
            self.assertIsInstance(dlg, duck_main.WardrobeDialog)
            self.assertEqual(dlg.windowTitle(), "小黄鸭自由换装衣橱")

            self._find_button(dlg, COATS["white"]).click()
            self._find_button(dlg, HEADWEARS["beanie"]).click()
            self._find_button(dlg, FACEWEARS["blush"]).click()
            self._find_button(dlg, NECKWEARS["tie"]).click()

            expected = WardrobeState(
                coat="white",
                headwear="beanie",
                facewear="blush",
                neckwear="tie",
            )
            self.assertEqual(win.wardrobe, expected)
            self.assertEqual(win.skin, "custom")
            for preset_btn in dlg.preset_buttons.values():
                self.assertFalse(preset_btn.isChecked())

            self._find_button(dlg, "摇摆动图 GIF").click()
            self.assertEqual(win.appearance_mode, "gif")
            self.assertTrue(dlg.preview_timer.isActive())

            self._find_button(dlg, "随机搭配").click()
            self.assertIn(win.wardrobe.coat, COATS)
            self.assertIn(win.wardrobe.headwear, HEADWEARS)
            self.assertIn(win.wardrobe.facewear, FACEWEARS)
            self.assertIn(win.wardrobe.neckwear, NECKWEARS)
            self.assertTrue(dlg.slot_buttons["coat"][win.wardrobe.coat].isChecked())
            self.assertTrue(
                dlg.slot_buttons["headwear"][win.wardrobe.headwear].isChecked()
            )
            self.assertTrue(
                dlg.slot_buttons["facewear"][win.wardrobe.facewear].isChecked()
            )
            self.assertTrue(
                dlg.slot_buttons["neckwear"][win.wardrobe.neckwear].isChecked()
            )

            self._find_button(dlg, "恢复默认").click()
            self.assertEqual(win.wardrobe, DEFAULT_WARDROBE)
            self.assertEqual(win.skin, "classic")
            self.assertTrue(dlg.preset_buttons["classic"].isChecked())

            dlg.close()
            self.assertFalse(dlg.preview_timer.isActive())
        finally:
            win.close()

    def test_settings_persistence_round_trip_and_preserves_ai(self):
        seeded = default_settings()
        seeded["ai"] = {
            **seeded["ai"],
            "enabled": True,
            "provider_preset": "custom",
            "protocol": "anthropic",
            "base_url": "https://example.com",
            "api_key": "sk-test-preserve",
            "model": "claude-test",
        }
        save_settings(seeded, self._settings_path)

        custom = WardrobeState(
            coat="black",
            headwear="halo",
            facewear="pixel_shades",
            neckwear="bell",
        )
        win1 = duck_main.DuckWindow(settings_path=self._settings_path)
        try:
            win1.set_wardrobe(custom)
            win1.set_appearance_mode("gif")
            win1.set_interval(900)
            win1.set_dnd(True)
            win1.set_sound_enabled(False)
            win1.set_double_click_action("repeat")
            win1.set_left_click_action("quack")
        finally:
            win1.close()

        saved_raw = load_settings(self._settings_path)
        self.assertEqual(saved_raw["wardrobe"], custom.to_dict())
        self.assertEqual(saved_raw["appearance_mode"], "gif")
        self.assertEqual(saved_raw["interval"], 900)
        self.assertTrue(saved_raw["dnd"])
        self.assertFalse(saved_raw["sound_enabled"])
        self.assertEqual(saved_raw["double_click_action"], "repeat")
        self.assertEqual(saved_raw["left_click_action"], "quack")
        self.assertEqual(saved_raw["ai"], seeded["ai"])

        win2 = duck_main.DuckWindow(settings_path=self._settings_path)
        try:
            self.assertEqual(win2.wardrobe, custom)
            self.assertEqual(win2.skin, "custom")
            self.assertEqual(win2.appearance_mode, "gif")
            self.assertTrue(win2.gif_timer.isActive())
            self.assertEqual(win2.interval, 900)
            self.assertTrue(win2.dnd)
            self.assertFalse(win2.sound_enabled)
            self.assertEqual(win2.double_click_action, "repeat")
            self.assertEqual(win2.left_click_action, "quack")
            self.assertEqual(win2.ai_config.to_dict(), seeded["ai"])
            self.assertEqual(
                win2.label.pixmap().cacheKey(),
                win2.active_gif_normal[win2.gif_frame_idx].cacheKey(),
            )
        finally:
            win2.close()

    def _start_mock_server(self):
        server = _MockAIServer()
        self.addCleanup(server.close)
        return server

    def _make_ready_cfg(self, base_url, model="mock-model", api_key="sk-mock"):
        return AIConfig(
            enabled=True,
            provider_preset="custom",
            protocol="openai_chat",
            base_url=base_url,
            api_key=api_key,
            model=model,
        )

    def test_chat_and_debug_offline_mode_badge_and_zero_http_calls(self):
        server = self._start_mock_server()
        disabled_cfg = AIConfig(
            enabled=False,
            provider_preset="deepseek",
            protocol="openai_chat",
            base_url=server.base_url,
            api_key="sk-unused",
            model="mock-model",
        )
        missing_key_cfg = AIConfig(
            enabled=True,
            provider_preset="deepseek",
            protocol="openai_chat",
            base_url=server.base_url,
            api_key="",
            model="mock-model",
        )

        opened = []
        chat_dlg = duck_main.ChatDialog(
            DialogueEngine(),
            get_ai_config=lambda: disabled_cfg,
            on_open_ai_settings=lambda: opened.append("chat"),
        )
        debug_dlg = duck_main.DebugDialog(
            DialogueEngine(),
            get_ai_config=lambda: missing_key_cfg,
            on_open_ai_settings=lambda: opened.append("debug"),
        )
        try:
            self.assertEqual(chat_dlg.mode_btn.text(), "离线语料 · 配置AI")
            self.assertEqual(debug_dlg.mode_btn.text(), "离线语料 · 配置AI")
            chat_dlg.mode_btn.click()
            debug_dlg.mode_btn.click()
            self.assertEqual(opened, ["chat", "debug"])

            chat_dlg.input.setText("今天有点累")
            chat_dlg.on_send()
            self.assertIn("小黄鸭：", chat_dlg.box.toPlainText())

            debug_dlg.input.setText("程序报 KeyError")
            debug_dlg.on_send()
            self.assertIn("小黄鸭：", debug_dlg.box.toPlainText())
            self.assertEqual(len(server.requests), 0)
        finally:
            chat_dlg.close()
            debug_dlg.close()

    def test_chat_dialog_async_ai_reply_and_clear_history(self):
        server = self._start_mock_server()
        server.delay_sec = 0.08
        server.reply_text = "异步聊天回复来啦"
        cfg = self._make_ready_cfg(server.base_url)
        dlg = duck_main.ChatDialog(DialogueEngine(), get_ai_config=lambda: cfg)
        try:
            self.assertEqual(dlg.mode_btn.text(), "AI · mock-model")
            dlg.input.setText("第一句你好")
            dlg.on_send()
            self.assertIsNotNone(dlg._pending_request_id)
            self.assertFalse(dlg.send_btn.isEnabled())
            self.assertEqual(dlg.send_btn.text(), "思考中…")

            # Duplicate submit while in-flight is ignored without clearing input
            dlg.input.setText("不应被发出的草稿")
            dlg.on_send()
            self.assertEqual(dlg.input.text(), "不应被发出的草稿")
            dlg.input.clear()

            self.assertTrue(
                _wait_until(lambda: dlg._pending_request_id is None and not dlg._workers)
            )
            self.assertTrue(dlg.send_btn.isEnabled())
            self.assertEqual(dlg.send_btn.text(), "发送")
            self.assertIn("小黄鸭：异步聊天回复来啦", dlg.box.toPlainText())
            self.assertEqual(
                dlg.history,
                [
                    {"role": "user", "content": "第一句你好"},
                    {"role": "assistant", "content": "异步聊天回复来啦"},
                ],
            )
            self.assertEqual(len(server.requests), 1)
            self.assertEqual(server.requests[0]["headers"].get("Authorization"), "Bearer sk-mock")

            # Second turn sends prior history
            server.reply_text = "第二句也收到啦"
            dlg.input.setText("继续聊聊")
            dlg.on_send()
            self.assertTrue(
                _wait_until(lambda: dlg._pending_request_id is None and not dlg._workers)
            )
            self.assertEqual(len(server.requests), 2)
            sent_messages = server.requests[1]["body"]["messages"]
            self.assertEqual(
                sent_messages[1:],
                [
                    {"role": "user", "content": "第一句你好"},
                    {"role": "assistant", "content": "异步聊天回复来啦"},
                    {"role": "user", "content": "继续聊聊"},
                ],
            )

            self._find_button(dlg, "清空记录").click()
            self.assertEqual(dlg.box.toPlainText(), "")
            self.assertEqual(dlg.history, [])
        finally:
            dlg.close()

    def test_debug_dialog_async_ai_reply_and_reset_clears_history(self):
        server = self._start_mock_server()
        server.reply_text = "你期望这个函数返回什么呢？"
        cfg = self._make_ready_cfg(server.base_url)
        dlg = duck_main.DebugDialog(DialogueEngine(), get_ai_config=lambda: cfg)
        try:
            self.assertEqual(dlg.mode_btn.text(), "AI · mock-model")
            dlg.input.setText("循环下标越界了")
            dlg.on_send()
            self.assertTrue(
                _wait_until(lambda: dlg._pending_request_id is None and not dlg._workers)
            )
            self.assertIn("小黄鸭：你期望这个函数返回什么呢？", dlg.box.toPlainText())
            self.assertEqual(len(dlg.history), 2)
            sys_msg = server.requests[0]["body"]["messages"][0]["content"]
            self.assertIn("小黄鸭调试", sys_msg)

            self._find_button(dlg, "换个问题").click()
            self.assertEqual(dlg.history, [])
            self.assertIn("重新开始", dlg.box.toPlainText())
        finally:
            dlg.close()

    def test_chat_and_debug_http_401_displays_hint_and_offline_fallback(self):
        server = self._start_mock_server()
        server.status_code = 401
        cfg = self._make_ready_cfg(server.base_url)

        chat_dlg = duck_main.ChatDialog(DialogueEngine(), get_ai_config=lambda: cfg)
        debug_dlg = duck_main.DebugDialog(DialogueEngine(), get_ai_config=lambda: cfg)
        try:
            chat_dlg.input.setText("写论文卡住了")
            chat_dlg.on_send()
            self.assertTrue(
                _wait_until(
                    lambda: chat_dlg._pending_request_id is None and not chat_dlg._workers
                )
            )
            chat_text = chat_dlg.box.toPlainText()
            self.assertIn("401", chat_text)
            self.assertIn("离线语料", chat_text)
            self.assertIn("小黄鸭：", chat_text)
            self.assertEqual(chat_dlg.history, [])
            self.assertTrue(chat_dlg.send_btn.isEnabled())

            debug_dlg.input.setText("接口报 401")
            debug_dlg.on_send()
            self.assertTrue(
                _wait_until(
                    lambda: debug_dlg._pending_request_id is None and not debug_dlg._workers
                )
            )
            debug_text = debug_dlg.box.toPlainText()
            self.assertIn("401", debug_text)
            self.assertIn("离线语料", debug_text)
            self.assertIn("小黄鸭：", debug_text)
            self.assertEqual(debug_dlg.history, [])
            self.assertTrue(debug_dlg.send_btn.isEnabled())
        finally:
            chat_dlg.close()
            debug_dlg.close()

    def test_stale_ai_reply_discarded_on_clear_reset_aha_and_close(self):
        server = self._start_mock_server()
        server.delay_sec = 0.25
        server.reply_text = "LATE_SECRET_REPLY"
        cfg = self._make_ready_cfg(server.base_url)

        # 1. ChatDialog clear_history while in-flight
        chat_dlg = duck_main.ChatDialog(DialogueEngine(), get_ai_config=lambda: cfg)
        chat_dlg.input.setText("在途聊天")
        chat_dlg.on_send()
        self.assertTrue(_wait_until(lambda: len(server.requests) >= 1))
        time.sleep(0.05)
        self._find_button(chat_dlg, "清空记录").click()
        self.assertEqual(chat_dlg.box.toPlainText(), "")
        self.assertTrue(chat_dlg.send_btn.isEnabled())
        self.assertTrue(_wait_until(lambda: not chat_dlg._workers, timeout=2.0))
        self.assertEqual(chat_dlg.box.toPlainText(), "")
        self.assertEqual(chat_dlg.history, [])
        chat_dlg.close()

        # 2. DebugDialog on_reset while in-flight
        prev_count = len(server.requests)
        debug_dlg = duck_main.DebugDialog(DialogueEngine(), get_ai_config=lambda: cfg)
        debug_dlg.input.setText("在途调试1")
        debug_dlg.on_send()
        self.assertTrue(_wait_until(lambda: len(server.requests) > prev_count))
        time.sleep(0.05)
        self._find_button(debug_dlg, "换个问题").click()
        self.assertTrue(_wait_until(lambda: not debug_dlg._workers, timeout=2.0))
        self.assertNotIn("LATE_SECRET_REPLY", debug_dlg.box.toPlainText())
        self.assertEqual(debug_dlg.history, [])

        # 3. DebugDialog on_aha while in-flight
        prev_count = len(server.requests)
        debug_dlg.input.setText("在途调试2")
        debug_dlg.on_send()
        self.assertTrue(_wait_until(lambda: len(server.requests) > prev_count))
        time.sleep(0.05)
        self._find_button(debug_dlg, "我顿悟啦！").click()
        self.assertTrue(_wait_until(lambda: not debug_dlg._workers, timeout=2.0))
        self.assertNotIn("LATE_SECRET_REPLY", debug_dlg.box.toPlainText())
        self.assertEqual(debug_dlg.history, [])
        debug_dlg.close()

        # 4. ChatDialog close() while in-flight
        prev_count = len(server.requests)
        chat_dlg2 = duck_main.ChatDialog(DialogueEngine(), get_ai_config=lambda: cfg)
        chat_dlg2.input.setText("关闭前消息")
        chat_dlg2.on_send()
        self.assertTrue(_wait_until(lambda: len(server.requests) > prev_count))
        time.sleep(0.05)
        chat_dlg2.close()
        self.assertTrue(_wait_until(lambda: not chat_dlg2._workers, timeout=2.0))
        self.assertNotIn("LATE_SECRET_REPLY", chat_dlg2.box.toPlainText())
        self.assertEqual(chat_dlg2.history, [])

    def test_ai_settings_dialog_preset_test_connection_and_persistence(self):
        server = self._start_mock_server()
        server.reply_text = "连接成功"
        win = duck_main.DuckWindow(settings_path=self._settings_path)
        try:
            menu = win.build_context_menu()
            actions = menu.actions()
            wardrobe_idx = next(i for i, a in enumerate(actions) if a.text() == "自由换装衣橱…")
            self.assertEqual(actions[wardrobe_idx + 1].text(), "AI 对话设置…")

            chat_win = win.open_chat_window()
            debug_win = win.open_debug_window()
            self.assertEqual(chat_win.mode_btn.text(), "离线语料 · 配置AI")
            self.assertEqual(debug_win.mode_btn.text(), "离线语料 · 配置AI")

            actions[wardrobe_idx + 1].trigger()
            dlg = win.ai_win
            self.assertIsNotNone(dlg)
            self.assertIsInstance(dlg, duck_main.AISettingsDialog)
            self.assertEqual(dlg.windowTitle(), "小黄鸭 AI 对话设置")

            dlg.api_key_edit.setText("sk-keep-me")
            self.assertEqual(dlg.api_key_edit.echoMode(), QLineEdit.Password)
            dlg.toggle_key_btn.click()
            self.assertEqual(dlg.api_key_edit.echoMode(), QLineEdit.Normal)
            self.assertEqual(dlg.toggle_key_btn.text(), "隐藏")
            dlg.toggle_key_btn.click()
            self.assertEqual(dlg.api_key_edit.echoMode(), QLineEdit.Password)
            self.assertEqual(dlg.toggle_key_btn.text(), "显示")

            for preset_key in ("anthropic", "gemini", "ollama"):
                idx = dlg.preset_combo.findData(preset_key)
                self.assertGreaterEqual(idx, 0)
                dlg.preset_combo.setCurrentIndex(idx)
                preset = PROVIDER_PRESETS[preset_key]
                self.assertEqual(dlg.protocol_combo.currentData(), preset["protocol"])
                self.assertEqual(dlg.base_url_edit.text(), preset["base_url"])
                self.assertEqual(dlg.model_edit.text(), preset["model"])
                self.assertEqual(dlg.api_key_edit.text(), "sk-keep-me")

            dlg.system_prompt_edit.setPlainText("自定义人设")
            self._find_button(dlg, "恢复默认人设").click()
            self.assertEqual(dlg.system_prompt_edit.toPlainText(), "")

            dlg.preset_combo.setCurrentIndex(dlg.preset_combo.findData("custom"))
            dlg.protocol_combo.setCurrentIndex(dlg.protocol_combo.findData("openai_chat"))
            dlg.base_url_edit.setText(server.base_url)
            dlg.model_edit.setText("mock-model")
            dlg.enabled_check.setChecked(True)

            # Failure status check (401)
            server.status_code = 401
            dlg.test_btn.click()
            self.assertFalse(dlg.test_btn.isEnabled())
            self.assertTrue(_wait_until(lambda: dlg.test_btn.isEnabled() and not dlg._workers))
            self.assertIn("401", dlg.status_label.text())

            # Success status check (200)
            server.status_code = 200
            dlg.test_btn.click()
            self.assertTrue(_wait_until(lambda: dlg.test_btn.isEnabled() and not dlg._workers))
            self.assertIn("连接成功", dlg.status_label.text())

            expected_cfg = dlg.build_config()
            dlg.save_btn.click()

            self.assertEqual(win.ai_config, expected_cfg)
            self.assertEqual(load_settings(self._settings_path)["ai"], expected_cfg.to_dict())
            self.assertEqual(chat_win.mode_btn.text(), "AI · mock-model")
            self.assertEqual(debug_win.mode_btn.text(), "AI · mock-model")
        finally:
            win.close()

    def test_duck_window_close_drains_in_flight_ai_worker(self):
        server = self._start_mock_server()
        server.delay_sec = 0.15
        server.reply_text = "SHOULD_NOT_LEAK_ON_QUIT"
        win = duck_main.DuckWindow(settings_path=self._settings_path)
        win.set_ai_config(self._make_ready_cfg(server.base_url))

        chat_win = win.open_chat_window()
        chat_win.input.setText("退出前还在飞的消息")
        chat_win.on_send()
        self.assertTrue(_wait_until(lambda: len(server.requests) >= 1))
        self.assertEqual(len(duck_main._ACTIVE_WORKERS), 1)

        win.close()
        self.assertFalse(duck_main._ACTIVE_WORKERS)
        self.assertFalse(chat_win._workers)
        self.assertNotIn("SHOULD_NOT_LEAK_ON_QUIT", chat_win.box.toPlainText())


if __name__ == "__main__":
    unittest.main(verbosity=2)
