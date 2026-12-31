"""Asset integrity, beanie head-tracking, quack layers, SFX, and corpus export tests."""
import hashlib
import json
import sys
import unittest
import wave
from pathlib import Path

import numpy as np
from PIL import Image, ImageSequence

REPO_ROOT = Path(__file__).resolve().parent.parent
CODE_DIR = REPO_ROOT / "code"
CODE_ASSETS_DIR = CODE_DIR / "assets"
if str(CODE_DIR) not in sys.path:
    sys.path.insert(0, str(CODE_DIR))

import duck_brain
import wardrobe

COAT_LAYERS = (
    "coat_yellow",
    "coat_white",
    "coat_black",
    "coat_yellow_happy",
    "coat_white_happy",
    "coat_black_happy",
    "coat_yellow_quack",
    "coat_white_quack",
    "coat_black_quack",
)
HEAD_LAYERS = ("head_crown", "head_beanie", "head_sprout", "head_halo")
FACE_LAYERS = ("face_sunglasses", "face_glasses", "face_pixel_shades", "face_blush")
NECK_LAYERS = ("neck_scarf", "neck_bowtie", "neck_tie", "neck_bell")
ACCESSORY_LAYERS = HEAD_LAYERS + FACE_LAYERS + NECK_LAYERS
ALL_LAYERS = COAT_LAYERS + ACCESSORY_LAYERS

PNG_DIR = CODE_DIR / "assets" / "wardrobe" / "png"
GIF_DIR = CODE_DIR / "assets" / "wardrobe" / "gif"
MOBILE_ASSETS = REPO_ROOT / "mobile" / "www" / "assets"
MOBILE_PNG_DIR = MOBILE_ASSETS / "wardrobe" / "png"
MOBILE_SHEET_DIR = MOBILE_ASSETS / "wardrobe" / "gif_sheets"
CORPUS_PATH = REPO_ROOT / "mobile" / "www" / "data" / "corpus.json"


def _outer_boundary_mask(opaque: np.ndarray) -> np.ndarray:
    """Return pixels in `opaque` that are 4-connected to a transparent pixel."""
    padded = np.pad(opaque, 1, mode="constant", constant_values=False)
    neighbor_trans = (
        ~padded[:-2, 1:-1]
        | ~padded[2:, 1:-1]
        | ~padded[1:-1, :-2]
        | ~padded[1:-1, 2:]
    )
    return opaque & neighbor_trans


class WardrobeAssetTests(unittest.TestCase):
    def test_png_source_masters_preserved(self):
        for skin in ("classic", "happy"):
            png_path = CODE_DIR / "assets" / f"duck_{skin}.png"
            self.assertTrue(png_path.is_file(), f"Missing PNG source master: {png_path}")
            self.assertGreater(png_path.stat().st_size, 1000)

    def test_all_21_png_layers_exist_and_match_mobile_copies(self):
        self.assertEqual(len(ALL_LAYERS), 21)
        for name in ALL_LAYERS:
            code_png = PNG_DIR / f"{name}.png"
            mobile_png = MOBILE_PNG_DIR / f"{name}.png"
            self.assertTrue(code_png.is_file(), f"Missing PNG layer: {code_png}")
            self.assertTrue(mobile_png.is_file(), f"Missing mobile PNG layer: {mobile_png}")
            self.assertEqual(
                code_png.read_bytes(),
                mobile_png.read_bytes(),
                f"Mobile copy differs from code PNG: {name}",
            )
            with Image.open(code_png) as img:
                self.assertEqual(img.size, (256, 256), f"Bad PNG size for {name}")
                self.assertEqual(img.mode, "RGBA", f"Bad PNG mode for {name}")
                arr = np.array(img)
                opaque_count = int((arr[:, :, 3] > 20).sum())
                self.assertGreater(opaque_count, 50, f"PNG layer appears empty: {name}")
                if name in ACCESSORY_LAYERS:
                    # Accessories must keep transparent background, not overwrite whole duck
                    self.assertLess(
                        opaque_count,
                        15000,
                        f"Accessory PNG layer too large (background leak?): {name} ({opaque_count})",
                    )

    def test_accessory_pngs_have_canvas_margins_no_clipping(self):
        for name in ACCESSORY_LAYERS:
            with Image.open(PNG_DIR / f"{name}.png") as img:
                alpha = np.array(img)[:, :, 3] > 20
                ys, xs = np.where(alpha)
                self.assertGreaterEqual(int(ys.min()), 4, f"Accessory PNG {name} clips/crowds top edge: y_min={int(ys.min())}")
                self.assertLessEqual(int(ys.max()), 251, f"Accessory PNG {name} clips/crowds bottom edge: y_max={int(ys.max())}")
                self.assertGreaterEqual(int(xs.min()), 4, f"Accessory PNG {name} clips/crowds left edge: x_min={int(xs.min())}")
                self.assertLessEqual(int(xs.max()), 251, f"Accessory PNG {name} clips/crowds right edge: x_max={int(xs.max())}")

    def test_glasses_leave_pupils_clear_and_headwear_clear_of_lenses(self):
        # Eye centres in the 256 px static art, then the 12 original dance poses.
        eyes = [
            ((64, 87), (109, 96)),
            ((303, 81), (355, 107)), ((305, 79), (356, 106)), ((305, 81), (354, 108)),
            ((307, 80), (353, 111)), ((287, 75), (340, 102)), ((233, 76), (293, 76)),
            ((201, 82), (261, 77)), ((164, 104), (225, 84)), ((163, 106), (223, 83)),
            ((162, 107), (227, 82)), ((195, 92), (265, 77)), ((225, 81), (290, 75)),
        ]
        names = ("coat_yellow", *FACE_LAYERS, *HEAD_LAYERS)
        sheets = {n: np.asarray(Image.open(MOBILE_SHEET_DIR / f"{n}_sheet.png").convert("RGBA")) for n in names}
        for index, pair in enumerate(eyes):
            layers = {}
            for name in names:
                if index == 0:
                    layers[name] = np.asarray(Image.open(PNG_DIR / f"{name}.png").convert("RGBA"))
                else:
                    layers[name] = sheets[name][:, (index-1)*300:index*300]
            for x, y in pair:
                if index:
                    x, y = round((x+21)/1.8), round((y+44)/1.8)
                self.assertLess(layers["face_glasses"][y-2:y+3, x-2:x+3, 3].max(), 128, index)
            base = layers["coat_yellow"]
            bill = (base[..., 0] > 209) & (base[..., 1] < 176) & (base[..., 2] < 100) & (base[..., 3] > 128)
            bill[143:] = False  # ignore feet
            for face in FACE_LAYERS:
                mask = layers[face][..., 3] > 128
                self.assertFalse(np.any(mask & bill), (face, index))
                for head in HEAD_LAYERS:
                    overlap = mask & (layers[head][..., 3] > 128)
                    self.assertLessEqual(np.count_nonzero(overlap), 5, (head, face, index))

    def test_coat_black_happy_beak_border_stays_dark(self):
        arr = np.array(Image.open(PNG_DIR / "coat_black_happy.png").convert("RGBA"))
        happy_src = np.array(Image.open(CODE_ASSETS_DIR / "duck_happy.png").convert("RGBA"))
        # Upper beak border in duck_happy.png is solid dark outline at y=88..93, x=50..84
        src_border = (
            (happy_src[88:94, 50:85, 0] < 50)
            & (happy_src[88:94, 50:85, 1] < 50)
            & (happy_src[88:94, 50:85, 2] < 50)
        )
        out_sub = arr[88:94, 50:85, :3].astype(np.float32)
        out_lum = 0.299 * out_sub[:, :, 0] + 0.587 * out_sub[:, :, 1] + 0.114 * out_sub[:, :, 2]
        leaked = int((src_border & (out_lum > 100)).sum())
        self.assertEqual(leaked, 0, f"coat_black_happy.png overwrote upper beak outline with {leaked} bright pixels")

        # Both happy ^ ^ eye arcs must still be bright warm cream on black coat
        left_eye = arr[75:86, 55:78, :3]
        right_eye = arr[81:93, 98:124, :3]
        self.assertGreater(int(((left_eye[:, :, 0] > 220) & (left_eye[:, :, 1] > 210)).sum()), 40)
        self.assertGreater(int(((right_eye[:, :, 0] > 220) & (right_eye[:, :, 1] > 210)).sum()), 40)

    def test_happy_coat_cheek_blush_preserved(self):
        white_arr = np.array(Image.open(PNG_DIR / "coat_white_happy.png").convert("RGBA"))
        black_arr = np.array(Image.open(PNG_DIR / "coat_black_happy.png").convert("RGBA"))

        # Cheek oval interior on duck_happy.png is at x=119..134, y=109..116
        w_cheek = white_arr[109:116, 119:134, :3]
        b_cheek = black_arr[109:116, 119:134, :3]
        # Distinct from beak orange/gold (beak has B ~ 24..62)
        self.assertGreater(float(w_cheek[:, :, 2].mean()), 95.0, "coat_white_happy.png cheek recolored to beak orange")
        self.assertLess(float(w_cheek[:, :, 1].mean()), 175.0, "coat_white_happy.png cheek washed out")
        self.assertGreater(float(b_cheek[:, :, 2].mean()), 130.0, "coat_black_happy.png cheek recolored to beak gold")
        self.assertGreater(
            float(b_cheek[:, :, 2].mean()),
            float(b_cheek[:, :, 1].mean()),
            "coat_black_happy.png cheek should stay rosy pink (B > G)",
        )

    def test_sunglasses_shine_clipped_inside_lens(self):
        arr = np.array(Image.open(PNG_DIR / "face_sunglasses.png").convert("RGBA"))
        opaque = arr[:, :, 3] > 200
        # Shine stripes (bright bluish-silver) must stay well inside the dark frame, >= 4px from outer lens edge
        shine = opaque & (arr[:, :, 0] > 180) & (arr[:, :, 1] > 190) & (arr[:, :, 2] > 200)
        # Exclude the two small corner rivet dots near the top bar (y < 76)
        shine[:76, :] = False
        ys, xs = np.where(shine)
        self.assertGreater(len(ys), 50, "Expected diagonal shine stripes inside sunglasses lenses")
        # Check every shine pixel has at least 4 opaque dark-frame pixels or lens pixels within radius below/left
        padded_alpha = np.pad(arr[:, :, 3] > 120, 4, mode="constant", constant_values=False)
        for y, x in zip(ys, xs):
            # Must stay inside thick lens frame (bottom-left 4px away must still be opaque frame)
            self.assertTrue(
                bool(padded_alpha[y + 4 + 4, x + 4]),
                f"Sunglasses shine overflows bottom frame at ({x},{y})",
            )
            self.assertTrue(
                bool(padded_alpha[y + 4, x - 4 + 4]),
                f"Sunglasses shine overflows left frame at ({x},{y})",
            )

    def test_png_coat_palettes_and_yellow_identity(self):
        classic_arr = np.array(Image.open(CODE_DIR / "assets" / "duck_classic.png").convert("RGBA"))
        happy_arr = np.array(Image.open(CODE_DIR / "assets" / "duck_happy.png").convert("RGBA"))
        cy_arr = np.array(Image.open(PNG_DIR / "coat_yellow.png").convert("RGBA"))
        cyh_arr = np.array(Image.open(PNG_DIR / "coat_yellow_happy.png").convert("RGBA"))
        np.testing.assert_array_equal(cy_arr, classic_arr)
        np.testing.assert_array_equal(cyh_arr, happy_arr)

        for name in ("coat_white", "coat_white_happy", "coat_white_quack"):
            arr = np.array(Image.open(PNG_DIR / f"{name}.png").convert("RGBA"))
            opaque = arr[:, :, 3] > 240
            # Pure yellow body pixels should be gone
            yellow_body = opaque & (arr[:, :, 0] > 235) & (arr[:, :, 1] > 205) & (arr[:, :, 2] < 95)
            self.assertLess(int(yellow_body.sum()), 20, f"{name} still has yellow body pixels")
            white_body = opaque & (arr[:, :, 0] >= 245) & (arr[:, :, 1] >= 243) & (arr[:, :, 2] >= 238)
            self.assertGreater(int(white_body.sum()), 6000, f"{name} lacks white coat fill")

        for name in ("coat_black", "coat_black_happy", "coat_black_quack"):
            arr = np.array(Image.open(PNG_DIR / f"{name}.png").convert("RGBA"))
            opaque = arr[:, :, 3] > 240
            yellow_body = opaque & (arr[:, :, 0] > 235) & (arr[:, :, 1] > 205) & (arr[:, :, 2] < 95)
            self.assertLess(int(yellow_body.sum()), 20, f"{name} still has yellow body pixels")
            dark_body = (
                opaque
                & (arr[:, :, 0] >= 55) & (arr[:, :, 0] <= 80)
                & (arr[:, :, 1] >= 66) & (arr[:, :, 1] <= 90)
                & (arr[:, :, 2] >= 86) & (arr[:, :, 2] <= 112)
            )
            self.assertGreater(int(dark_body.sum()), 5000, f"{name} lacks midnight coat fill")

    def test_quack_coats_have_open_mouth_interior_in_png_and_gif(self):
        for coat in ("yellow", "white", "black"):
            normal_png = np.array(Image.open(PNG_DIR / f"coat_{coat}.png").convert("RGBA"))
            quack_png = np.array(Image.open(PNG_DIR / f"coat_{coat}_quack.png").convert("RGBA"))
            self.assertFalse(
                np.array_equal(normal_png, quack_png),
                f"coat_{coat}_quack.png must differ visually from coat_{coat}.png",
            )
            # Open mouth interior (crimson cavity + pink tongue) in beak area x=20..102, y=95..148
            roi = quack_png[95:148, 20:102]
            mouth_px = (
                (roi[:, :, 3] > 200)
                & (roi[:, :, 0].astype(int) > 120)
                & (roi[:, :, 0].astype(int) - roi[:, :, 1].astype(int) > 55)
                & (roi[:, :, 2].astype(int) > 30)
            )
            self.assertGreater(
                int(mouth_px.sum()),
                120,
                f"coat_{coat}_quack.png missing visible open-mouth interior: {int(mouth_px.sum())}",
            )

            with Image.open(GIF_DIR / f"coat_{coat}.gif") as g_norm, Image.open(
                GIF_DIR / f"coat_{coat}_quack.gif"
            ) as g_quack:
                norm_frames = [np.array(fr.convert("RGBA")) for fr in ImageSequence.Iterator(g_norm)]
                quack_frames = [np.array(fr.convert("RGBA")) for fr in ImageSequence.Iterator(g_quack)]
                self.assertEqual(len(quack_frames), 12)
                for idx in range(12):
                    self.assertFalse(
                        np.array_equal(norm_frames[idx], quack_frames[idx]),
                        f"coat_{coat}_quack.gif frame {idx} identical to normal",
                    )
                    fr = quack_frames[idx]
                    # Open mouth interior (crimson cavity + rosy tongue) in upper head/beak region y=50..130
                    head_roi = fr[50:130, 80:235]
                    mouth_gif_px = (
                        (head_roi[:, :, 3] > 200)
                        & (head_roi[:, :, 0].astype(int) > 120)
                        & (head_roi[:, :, 0].astype(int) - head_roi[:, :, 1].astype(int) > 55)
                        & (head_roi[:, :, 2].astype(int) > 30)
                    )
                    self.assertGreater(
                        int(mouth_gif_px.sum()),
                        40,
                        f"coat_{coat}_quack.gif frame {idx} missing visible open mouth: {int(mouth_gif_px.sum())}",
                    )

    def test_gif_beanie_stays_centered_on_head_across_all_12_frames(self):
        with Image.open(GIF_DIR / "coat_yellow.gif") as base_g, Image.open(
            GIF_DIR / "head_beanie.gif"
        ) as hat_g:
            depths = []
            for i in range(12):
                base_g.seek(i)
                hat_g.seek(i)
                b_arr = np.array(base_g.convert("RGBA"))
                h_arr = np.array(hat_g.convert("RGBA"))
                b_op = b_arr[:, :, 3] > 0
                h_op = h_arr[:, :, 3] > 0

                bys, _ = np.where(b_op[:100, :])
                skull_top = int(bys.min())

                cuff = h_op & (h_arr[:, :, 1] > 110) & (h_arr[:, :, 2] > 110) & (h_arr[:, :, 0] < 95)
                cys, cxs = np.where(cuff)
                self.assertGreater(len(cxs), 40, f"Beanie cuff missing on frame {i}")
                cuff_cx = 0.5 * (int(cxs.min()) + int(cxs.max()))
                cuff_mid_y = float(cys.mean())
                depths.append(cuff_mid_y - skull_top)

                dome_band = b_op[skull_top + 10 : skull_top + 28, :].copy()
                dome_band &= np.abs(np.arange(300)[None, :] - cuff_cx) < 55
                _, dxs = np.where(dome_band)
                head_l, head_r = int(dxs.min()), int(dxs.max())
                dome_cx = 0.5 * (head_l + head_r)
                dx = abs(cuff_cx - dome_cx)
                self.assertLessEqual(
                    dx,
                    1.5,
                    f"Beanie drifts off head top-center on frame {i}: dx={cuff_cx - dome_cx:+.1f}px",
                )
                l_over = head_l - int(cxs.min())
                r_over = int(cxs.max()) - head_r
                self.assertLessEqual(
                    abs(r_over - l_over),
                    3,
                    f"Beanie overhangs asymmetrically on frame {i}: L={l_over:+d}, R={r_over:+d}",
                )

            depth_span = max(depths) - min(depths)
            self.assertLessEqual(
                depth_span,
                2.0,
                f"Beanie vertical seating bobs across frames: span={depth_span:.2f}px ({depths})",
            )

    def test_all_21_gif_layers_specs_and_transparency(self):
        for name in ALL_LAYERS:
            gif_path = GIF_DIR / f"{name}.gif"
            self.assertTrue(gif_path.is_file(), f"Missing GIF layer: {gif_path}")
            raw_header = gif_path.read_bytes()[:6]
            self.assertEqual(raw_header, b"GIF89a", f"GIF not GIF89a: {name}")

            with Image.open(gif_path) as gif:
                self.assertEqual(gif.size, (300, 300), f"Bad GIF size for {name}")
                self.assertEqual(gif.info.get("loop"), 0, f"GIF loop != 0 for {name}")
                self.assertEqual(gif.info.get("transparency"), 0, f"GIF transparency index != 0 for {name}")

                frames = []
                for idx, fr in enumerate(ImageSequence.Iterator(gif)):
                    self.assertEqual(fr.info.get("duration"), 50, f"GIF {name} frame {idx} duration != 50")
                    self.assertEqual(getattr(fr, "disposal_method", None), 2, f"GIF {name} frame {idx} disposal != 2")
                    rgba = np.array(fr.convert("RGBA"))
                    frames.append(rgba)
                    opaque = rgba[:, :, 3] > 0
                    cnt = int(opaque.sum())
                    self.assertGreater(cnt, 30, f"GIF {name} frame {idx} empty")
                    if name in ACCESSORY_LAYERS:
                        self.assertLess(cnt, 20000, f"Accessory GIF {name} frame {idx} too large: {cnt}")
                    # Top-left corner must always stay transparent
                    self.assertEqual(int(rgba[0, 0, 3]), 0, f"GIF {name} frame {idx} top-left not transparent")
                self.assertEqual(len(frames), 12, f"GIF {name} frame count != 12")

    def test_all_21_sprite_sheets_frame_locked_to_gifs(self):
        for name in ALL_LAYERS:
            sheet_path = MOBILE_SHEET_DIR / f"{name}_sheet.png"
            gif_path = GIF_DIR / f"{name}.gif"
            self.assertTrue(sheet_path.is_file(), f"Missing sprite sheet: {sheet_path}")

            with Image.open(sheet_path) as sheet, Image.open(gif_path) as gif:
                self.assertEqual(sheet.size, (3600, 300), f"Bad sheet size for {name}")
                self.assertEqual(sheet.mode, "RGBA", f"Bad sheet mode for {name}")
                sheet_arr = np.array(sheet)
                gif_frames = [np.array(fr.convert("RGBA")) for fr in ImageSequence.Iterator(gif)]
                self.assertEqual(len(gif_frames), 12)

                for i in range(12):
                    sf = sheet_arr[:, i * 300 : (i + 1) * 300]
                    gf = gif_frames[i]
                    s_mask = sf[:, :, 3] >= 122
                    g_mask = gf[:, :, 3] > 0
                    inter = int((s_mask & g_mask).sum())
                    union = int((s_mask | g_mask).sum())
                    iou = inter / max(1, union)
                    self.assertGreaterEqual(
                        iou,
                        0.98,
                        f"Sprite sheet not frame-locked to GIF for {name} frame {i}: IoU={iou:.4f}",
                    )
                    # Check bounding boxes match within 1px
                    sy, sx = np.where(s_mask)
                    gy, gx = np.where(g_mask)
                    for a, b, axis in ((sy, gy, "y"), (sx, gx, "x")):
                        self.assertLessEqual(abs(int(a.min()) - int(b.min())), 1, f"{name} f{i} {axis}min drift")
                        self.assertLessEqual(abs(int(a.max()) - int(b.max())), 1, f"{name} f{i} {axis}max drift")

    def test_zero_white_halo_on_dark_background(self):
        # For non-white coats and opaque-edged accessories, outer boundary pixels must not be near-white halo
        check_gifs = (
            "coat_yellow",
            "coat_yellow_happy",
            "coat_yellow_quack",
            "coat_black",
            "coat_black_happy",
            "coat_black_quack",
            "head_crown",
            "head_beanie",
            "head_sprout",
            "face_sunglasses",
            "face_glasses",
            "face_pixel_shades",
            "face_blush",
            "neck_scarf",
            "neck_bowtie",
            "neck_tie",
            "neck_bell",
        )
        for name in check_gifs:
            with Image.open(GIF_DIR / f"{name}.gif") as gif:
                for i, fr in enumerate(ImageSequence.Iterator(gif)):
                    rgba = np.array(fr.convert("RGBA"))
                    boundary = _outer_boundary_mask(rgba[:, :, 3] > 0)
                    white_halo = (
                        boundary
                        & (rgba[:, :, 0] > 235)
                        & (rgba[:, :, 1] > 235)
                        & (rgba[:, :, 2] > 235)
                    )
                    self.assertEqual(
                        int(white_halo.sum()),
                        0,
                        f"White halo pixels found on GIF {name} frame {i}: {int(white_halo.sum())}",
                    )

        # Check ALL 18 sprite sheets (excluding intentional bright white/cream layers coat_white*, head_halo)
        # and ALL matching static PNG layers have zero semi-transparent white halo contamination
        light_layers = {"coat_white", "coat_white_happy", "coat_white_quack", "head_halo"}
        for name in ALL_LAYERS:
            if name in light_layers:
                continue
            sheet_arr = np.array(Image.open(MOBILE_SHEET_DIR / f"{name}_sheet.png").convert("RGBA"))
            semi = (sheet_arr[:, :, 3] > 0) & (sheet_arr[:, :, 3] < 180)
            white_semi = semi & (sheet_arr[:, :, 0] > 240) & (sheet_arr[:, :, 1] > 240) & (sheet_arr[:, :, 2] > 240)
            self.assertEqual(
                int(white_semi.sum()),
                0,
                f"Semi-transparent white halo found on sheet {name}: {int(white_semi.sum())}",
            )

            png_arr = np.array(Image.open(PNG_DIR / f"{name}.png").convert("RGBA"))
            p_semi = (png_arr[:, :, 3] > 0) & (png_arr[:, :, 3] < 180)
            p_white_semi = p_semi & (png_arr[:, :, 0] > 240) & (png_arr[:, :, 1] > 240) & (png_arr[:, :, 2] > 240)
            self.assertEqual(
                int(p_white_semi.sum()),
                0,
                f"Semi-transparent white halo found on PNG {name}: {int(p_white_semi.sum())}",
            )

    def test_gif_coat_palettes_distinct_and_accurate(self):
        for name, expected_rgb, tol in (
            ("coat_yellow", (255, 224, 71), 12),
            ("coat_white", (255, 253, 249), 12),
            ("coat_black", (67, 78, 99), 12),
        ):
            with Image.open(GIF_DIR / f"{name}.gif") as gif:
                fr = np.array(gif.convert("RGBA"))
                opaque = fr[:, :, 3] > 0
                diff = np.abs(fr[:, :, :3].astype(int) - np.array(expected_rgb)).max(axis=2)
                matched = int((opaque & (diff <= tol)).sum())
                self.assertGreater(matched, 5000, f"GIF {name} missing primary coat color {expected_rgb}")

    def test_pwa_icons_and_audio_copied(self):
        for fname, size in (("icon-192.png", (192, 192)), ("icon-512.png", (512, 512))):
            path = MOBILE_ASSETS / fname
            self.assertTrue(path.is_file(), f"Missing PWA icon: {path}")
            with Image.open(path) as img:
                self.assertEqual(img.size, size)

        for wav in ("chime.wav", "chime_done.wav", "quack.wav", "pomodoro_start.wav"):
            src = CODE_DIR / "assets" / wav
            dst = MOBILE_ASSETS / wav
            self.assertTrue(src.is_file(), f"Missing desktop audio: {src}")
            self.assertTrue(dst.is_file(), f"Missing mobile audio: {dst}")
            self.assertEqual(src.read_bytes(), dst.read_bytes(), f"Audio mismatch: {wav}")

    def test_quack_is_the_original_decoded_meme(self):
        with wave.open(str(CODE_ASSETS_DIR / "quack.wav"), "rb") as wav:
            self.assertEqual((wav.getframerate(), wav.getnchannels(), wav.getsampwidth()), (44100, 2, 2))
            self.assertEqual(wav.getnframes(), 7466)
            pcm = wav.readframes(wav.getnframes())
        self.assertEqual(hashlib.sha256(pcm).hexdigest(),
                         "0ebf4d4be7955a7a960391d397b75c528a08144e627538287b4c72c17bf3034e")

    def test_pomodoro_start_sfx_wav_specs_and_distinctness(self):
        pomo_path = CODE_DIR / "assets" / "pomodoro_start.wav"
        self.assertTrue(pomo_path.is_file())

        with wave.open(str(pomo_path), "rb") as w:
            sr = w.getframerate()
            ch = w.getnchannels()
            sw = w.getsampwidth()
            nf = w.getnframes()
            raw = np.frombuffer(w.readframes(nf), dtype=np.int16).astype(np.float64) / 32768.0
        dur = nf / sr
        rms_db = 20.0 * np.log10(max(float(np.sqrt(np.mean(raw ** 2))), 1e-9))
        peak_db = 20.0 * np.log10(max(float(np.max(np.abs(raw))), 1e-9))

        self.assertEqual((sr, ch, sw), (44100, 1, 2))
        self.assertGreaterEqual(dur, 0.25)
        self.assertLessEqual(dur, 0.80)
        self.assertGreater(rms_db, -30.0)
        self.assertLess(peak_db, -1.5)

        self.assertNotEqual(pomo_path.read_bytes(), (CODE_DIR / "assets" / "chime.wav").read_bytes())
        self.assertNotEqual(pomo_path.read_bytes(), (CODE_DIR / "assets" / "chime_done.wav").read_bytes())

    def test_corpus_json_matches_live_python_sources(self):
        self.assertTrue(CORPUS_PATH.is_file(), f"Missing corpus.json: {CORPUS_PATH}")
        data = json.loads(CORPUS_PATH.read_text(encoding="utf-8"))

        self.assertEqual(data["skins"], duck_brain.SKINS)
        self.assertEqual(data["intervals"], {str(k): v for k, v in duck_brain.INTERVALS.items()})
        self.assertEqual(data["pet_responses"], list(duck_brain.PET_RESPONSES))
        self.assertEqual(data["stuck_keywords"], list(duck_brain.STUCK_KEYWORDS))
        self.assertEqual(data["empathy_prefixes"], list(duck_brain.EMPATHY_PREFIXES))
        self.assertEqual(data["debug_steps"], list(duck_brain.DEBUG_STEPS))
        self.assertEqual(data["debug_loop"], list(duck_brain.DEBUG_LOOP))
        self.assertEqual(data["aha_celebrations"], list(duck_brain.AHA_CELEBRATIONS))
        expected_intents = [
            {"keywords": list(kws), "replies": list(reps)}
            for kws, reps in duck_brain.CHAT_INTENTS
        ]
        self.assertEqual(data["chat_intents"], expected_intents)
        self.assertEqual(len(data["chat_intents"]), len(duck_brain.CHAT_INTENTS))
        self.assertEqual(data["fallback_replies"], list(duck_brain.FALLBACK_REPLIES))
        self.assertEqual(
            data["period_topics"],
            {k: list(v) for k, v in duck_brain.PERIOD_TOPICS.items()},
        )
        self.assertEqual(data["rest_care"], list(duck_brain.REST_CARE))

        expected_wardrobe = {
            "coats": wardrobe.COATS,
            "headwears": wardrobe.HEADWEARS,
            "facewears": wardrobe.FACEWEARS,
            "neckwears": wardrobe.NECKWEARS,
            "opaque_facewears": list(wardrobe.OPAQUE_FACEWEARS),
            "presets": wardrobe.PRESET_WARDROBES,
        }
        self.assertEqual(data["wardrobe"], expected_wardrobe)


if __name__ == "__main__":
    unittest.main()
