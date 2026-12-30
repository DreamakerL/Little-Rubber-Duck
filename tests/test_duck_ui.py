"""Automated PySide6 UI tests for clear-history and PNG/GIF appearance switching."""
import os
import sys
import tempfile
import unittest
from pathlib import Path

os.environ.setdefault("QT_QPA_PLATFORM", "offscreen")

CODE_DIR = Path(__file__).resolve().parent.parent / "code"
if str(CODE_DIR) not in sys.path:
    sys.path.insert(0, str(CODE_DIR))

from PySide6.QtGui import QImage, QPixmap
from PySide6.QtWidgets import QApplication, QPushButton

import main as duck_main
from duck_brain import SKINS, DialogueEngine
from settings_store import default_settings, load_settings, save_settings
from wardrobe import COATS, DEFAULT_WARDROBE, FACEWEARS, HEADWEARS, NECKWEARS, WardrobeState


def _image_bytes(pix):
    img = pix.toImage().convertToFormat(QImage.Format_RGBA8888)
    return bytes(img.constBits())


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
            skin_idx = next(
                i for i, a in enumerate(actions) if a.menu() and a.text() == "切换装扮"
            )
            self.assertEqual(actions[skin_idx + 1].text(), "自由换装衣橱…")
            actions[skin_idx + 1].trigger()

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

            # Context menu preset checkmarks stay clear for custom combinations
            menu_after = win.build_context_menu()
            skin_menu = next(
                a.menu() for a in menu_after.actions() if a.menu() and a.text() == "切换装扮"
            )
            self.assertFalse(any(a.isChecked() for a in skin_menu.actions()))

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
        finally:
            win1.close()

        saved_raw = load_settings(self._settings_path)
        self.assertEqual(saved_raw["wardrobe"], custom.to_dict())
        self.assertEqual(saved_raw["appearance_mode"], "gif")
        self.assertEqual(saved_raw["interval"], 900)
        self.assertTrue(saved_raw["dnd"])
        self.assertFalse(saved_raw["sound_enabled"])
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
            self.assertEqual(win2.ai_raw_config, seeded["ai"])
            self.assertEqual(
                win2.label.pixmap().cacheKey(),
                win2.active_gif_normal[win2.gif_frame_idx].cacheKey(),
            )
        finally:
            win2.close()


if __name__ == "__main__":
    unittest.main(verbosity=2)
