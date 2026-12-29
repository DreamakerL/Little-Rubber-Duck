"""Automated PySide6 UI tests for clear-history and PNG/GIF appearance switching."""
import os
import sys
import unittest
from pathlib import Path

os.environ.setdefault("QT_QPA_PLATFORM", "offscreen")

CODE_DIR = Path(__file__).resolve().parent.parent / "code"
if str(CODE_DIR) not in sys.path:
    sys.path.insert(0, str(CODE_DIR))

from PySide6.QtWidgets import QApplication, QPushButton

import main as duck_main
from duck_brain import SKINS, DialogueEngine


class DuckUITests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.app = QApplication.instance() or QApplication([])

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
                win.gif_frames["happy"][win.gif_frame_idx].cacheKey(),
            )

            win._advance_gif_frame()
            self.assertEqual(
                win.label.pixmap().cacheKey(),
                win.gif_frames["happy"][win.gif_frame_idx].cacheKey(),
            )

            win._end_happy()
            self.assertFalse(win.is_happy)
            self.assertTrue(win.gif_timer.isActive())
            self.assertEqual(
                win.label.pixmap().cacheKey(),
                win.gif_frames["crown"][win.gif_frame_idx].cacheKey(),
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

    def test_context_menu_appearance_and_skin_actions(self):
        win = duck_main.DuckWindow()
        try:
            menu = win.build_context_menu()
            mode_menu = next(
                (a.menu() for a in menu.actions() if a.menu() and a.text() == "外观风格"),
                None,
            )
            self.assertIsNotNone(mode_menu, "右键菜单缺少「外观风格」子菜单")
            mode_actions = {a.text(): a for a in mode_menu.actions()}
            self.assertIn("经典静态（PNG）", mode_actions)
            self.assertIn("摇摆动图（GIF）", mode_actions)
            self.assertTrue(mode_actions["经典静态（PNG）"].isChecked())
            self.assertFalse(mode_actions["摇摆动图（GIF）"].isChecked())

            mode_actions["摇摆动图（GIF）"].trigger()
            self.assertEqual(win.appearance_mode, "gif")

            skin_menu = next(
                (a.menu() for a in menu.actions() if a.menu() and a.text() == "切换装扮"),
                None,
            )
            self.assertIsNotNone(skin_menu)
            crown_act = next(a for a in skin_menu.actions() if a.text() == "金色小皇冠")
            crown_act.trigger()
            self.assertEqual(win.skin, "crown")
            self.assertEqual(
                win.label.pixmap().cacheKey(),
                win.gif_frames["crown"][win.gif_frame_idx].cacheKey(),
            )
        finally:
            win.close()


if __name__ == "__main__":
    unittest.main(verbosity=2)
