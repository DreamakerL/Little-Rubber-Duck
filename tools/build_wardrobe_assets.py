"""Generate 21 layered PNG/GIF wardrobe assets, mobile sprite sheets, PWA icons, SFX, and QA sheet."""
import math
import shutil
import wave
from pathlib import Path

import cv2
import numpy as np
from PIL import Image, ImageDraw, ImageSequence
from scipy import signal

REPO_ROOT = Path(__file__).resolve().parent.parent
CODE_ASSETS = REPO_ROOT / "code" / "assets"
SRC_GIF = Path(r"C:\Users\30591\Downloads\bird-dance.gif")

OUT_PNG_DIR = CODE_ASSETS / "wardrobe" / "png"
OUT_GIF_DIR = CODE_ASSETS / "wardrobe" / "gif"
MOBILE_ASSETS = REPO_ROOT / "mobile" / "www" / "assets"
MOBILE_PNG_DIR = MOBILE_ASSETS / "wardrobe" / "png"
MOBILE_SHEET_DIR = MOBILE_ASSETS / "wardrobe" / "gif_sheets"
QA_SHEET_PATH = (
    REPO_ROOT / ".superpowers" / "sdd" / "2026-12-30-mobile-wardrobe-ai" / "task-2-qa-sheet.png"
)

# Uniform GIF canvas transform (matches existing duck_*.gif exactly)
CANVAS = 540
SHIFT_X = 21
SHIFT_Y = 44
OUT_SIZE = 300
GIF_SS = 2

# Static PNG supersampling
PNG_SIZE = 256
PNG_SS = 4

# Exact shared palette
COL_YELLOW = (255, 224, 71)          # #FFE047
COL_YELLOW_SHADE = (243, 195, 34)    # #F3C322
COL_YELLOW_BEAK_TOP = (255, 136, 62) # #FF883E
COL_YELLOW_BEAK_BOT = (232, 102, 34) # #E86622

COL_WHITE = (255, 253, 249)          # #FFFDF9
COL_WHITE_SHADE = (228, 234, 244)    # #E4EAF4
COL_WHITE_BEAK_TOP = (255, 146, 56)  # #FF9238
COL_WHITE_BEAK_BOT = (234, 106, 32)  # #EA6A20

COL_BLACK = (67, 78, 99)             # #434E63
COL_BLACK_SHADE = (46, 54, 71)       # #2E3647
COL_BLACK_BEAK_TOP = (255, 178, 56)  # #FFB238
COL_BLACK_BEAK_BOT = (228, 126, 26)  # #E47E1A
COL_BLACK_HIGHLIGHT = (175, 189, 214)

COL_OUTLINE = (18, 18, 18)           # #121212
COL_SHADOW = (68, 70, 78)

COAT_PALETTES = {
    "yellow": (COL_YELLOW, COL_YELLOW_SHADE, COL_YELLOW_BEAK_TOP, COL_YELLOW_BEAK_BOT),
    "white": (COL_WHITE, COL_WHITE_SHADE, COL_WHITE_BEAK_TOP, COL_WHITE_BEAK_BOT),
    "black": (COL_BLACK, COL_BLACK_SHADE, COL_BLACK_BEAK_TOP, COL_BLACK_BEAK_BOT),
}

# Verified 12-frame landmarks in original 498x498 bird-dance.gif coordinates
LANDMARKS = [
    dict(le=(303, 81), re=(355, 107), crown=(306, 53, 15, 1.00),
         neck=(252, 158, 351, 166, 22), sg=(323, 92, 20, 86, 33, 0.70),
         blush=((278, 105), (344, 125))),
    dict(le=(305, 79), re=(356, 106), crown=(308, 54, 15, 1.00),
         neck=(248, 158, 350, 167, 22), sg=(324, 90, 20, 86, 33, 0.70),
         blush=((279, 104), (345, 124))),
    dict(le=(305, 81), re=(354, 108), crown=(306, 55, 15, 1.00),
         neck=(247, 158, 349, 167, 22), sg=(323, 92, 20, 86, 33, 0.70),
         blush=((278, 106), (343, 126))),
    dict(le=(307, 80), re=(353, 111), crown=(306, 52, 17, 1.00),
         neck=(242, 158, 346, 167, 22), sg=(323, 93, 21, 85, 33, 0.72),
         blush=((278, 105), (343, 127))),
    dict(le=(287, 75), re=(340, 102), crown=(292, 48, 14, 1.00),
         neck=(232, 156, 337, 166, 22), sg=(308, 87, 19, 89, 33, 0.55),
         blush=((263, 99), (331, 121))),
    dict(le=(233, 76), re=(293, 76), crown=(258, 38, 0, 1.02),
         neck=(203, 152, 301, 154, 21), sg=(262, 76, 0, 100, 33, 0.0),
         blush=((216, 104), (298, 104))),
    dict(le=(201, 82), re=(261, 77), crown=(225, 45, -6, 1.02),
         neck=(187, 154, 283, 155, 21), sg=(230, 80, -6, 100, 33, -0.15),
         blush=((188, 110), (269, 103))),
    dict(le=(164, 104), re=(225, 84), crown=(187, 58, -18, 1.00),
         neck=(156, 165, 255, 158, 21), sg=(193, 94, -18, 98, 33, -0.35),
         blush=((158, 130), (235, 107))),
    dict(le=(163, 106), re=(223, 83), crown=(184, 60, -19, 1.00),
         neck=(154, 166, 255, 159, 21), sg=(191, 95, -19, 96, 33, -0.35),
         blush=((157, 132), (233, 107))),
    dict(le=(162, 107), re=(227, 82), crown=(190, 59, -19, 1.00),
         neck=(159, 166, 262, 158, 21), sg=(193, 95, -20, 98, 33, -0.32),
         blush=((158, 133), (238, 106))),
    dict(le=(195, 92), re=(265, 77), crown=(223, 51, -11, 1.02),
         neck=(188, 158, 288, 154, 21), sg=(229, 85, -12, 102, 33, -0.12),
         blush=((186, 118), (271, 103))),
    dict(le=(225, 81), re=(290, 75), crown=(253, 42, -5, 1.02),
         neck=(206, 154, 305, 153, 21), sg=(257, 78, -5, 102, 33, 0.0),
         blush=((212, 108), (294, 102))),
]


# ---------------------------------------------------------------------------
# Shared geometry & clean downsampling helpers
# ---------------------------------------------------------------------------

def rot_pts(pts, cx, cy, deg):
    rad = math.radians(deg)
    ca, sa = math.cos(rad), math.sin(rad)
    return [
        (cx + (x - cx) * ca - (y - cy) * sa, cy + (x - cx) * sa + (y - cy) * ca)
        for x, y in pts
    ]


def quad_bezier(p0, p1, p2, steps=24):
    pts = []
    for i in range(steps + 1):
        t = i / steps
        x = (1 - t) ** 2 * p0[0] + 2 * (1 - t) * t * p1[0] + t ** 2 * p2[0]
        y = (1 - t) ** 2 * p0[1] + 2 * (1 - t) * t * p1[1] + t ** 2 * p2[1]
        pts.append((x, y))
    return pts


def bezier_point_and_angle(p0, p1, p2, t):
    x = (1 - t) ** 2 * p0[0] + 2 * (1 - t) * t * p1[0] + t ** 2 * p2[0]
    y = (1 - t) ** 2 * p0[1] + 2 * (1 - t) * t * p1[1] + t ** 2 * p2[1]
    dx = 2 * (1 - t) * (p1[0] - p0[0]) + 2 * t * (p2[0] - p1[0])
    dy = 2 * (1 - t) * (p1[1] - p0[1]) + 2 * t * (p2[1] - p1[1])
    return x, y, math.degrees(math.atan2(dy, dx))


def stroke_closed_poly(d: ImageDraw.ImageDraw, pts, ow: float, col=(18, 18, 18, 255)):
    w = max(1, int(round(ow)))
    r = w / 2.0
    for i in range(len(pts)):
        p1, p2 = pts[i], pts[(i + 1) % len(pts)]
        d.line([p1, p2], fill=col, width=w)
        d.ellipse([p1[0] - r, p1[1] - r, p1[0] + r, p1[1] + r], fill=col)


def stroke_polyline(d: ImageDraw.ImageDraw, pts, ow: float, col=(18, 18, 18, 255)):
    w = max(1, int(round(ow)))
    r = w / 2.0
    d.line(pts, fill=col, width=w, joint="curve")
    for p in (pts[0], pts[-1]):
        d.ellipse([p[0] - r, p[1] - r, p[0] + r, p[1] + r], fill=col)


def premul_downscale_rgba(img_rgba: Image.Image, target_size: tuple[int, int]) -> np.ndarray:
    """Premultiplied alpha downscale producing clean un-premultiplied RGBA uint8 with zero halo."""
    arr = np.array(img_rgba, dtype=np.float32)
    alpha = arr[:, :, 3:4] / 255.0
    premul_rgb = arr[:, :, :3] * alpha
    tw, th = target_size
    rgb_sm = cv2.resize(premul_rgb, (tw, th), interpolation=cv2.INTER_AREA)
    a_sm = cv2.resize(alpha[:, :, 0], (tw, th), interpolation=cv2.INTER_AREA)

    out = np.zeros((th, tw, 4), dtype=np.uint8)
    valid = a_sm > 0.004
    safe_a = np.where(valid, np.maximum(a_sm, 0.004), 1.0)
    out[valid, :3] = np.clip(rgb_sm[valid] / safe_a[valid, None], 0, 255).astype(np.uint8)
    out[:, :, 3] = np.clip(a_sm * 255.0, 0, 255).astype(np.uint8)
    return out


def downscale_pair_for_gif_and_sheet(img_rgba: Image.Image) -> tuple[Image.Image, Image.Image]:
    """Produce frame-locked (GIF paletted frame, RGBA sprite sheet frame) from the same 540x540 frame."""
    rgba_arr = premul_downscale_rgba(img_rgba, (OUT_SIZE, OUT_SIZE))
    sheet_frame = Image.fromarray(rgba_arr, "RGBA")

    # Threshold matches >= 122 / 255 (0.478) used for smooth frame-locked sprite alpha
    opaque = rgba_arr[:, :, 3] >= 122
    out_rgb = np.zeros((OUT_SIZE, OUT_SIZE, 3), dtype=np.uint8)
    out_rgb[opaque] = rgba_arr[opaque, :3]

    # Quantize ONLY opaque colors into 254 palette slots (avoid transparent black dominating palette)
    opaque_pixels = out_rgb[opaque]
    if len(opaque_pixels) == 0:
        out_p = Image.fromarray(np.zeros((OUT_SIZE, OUT_SIZE), dtype=np.uint8), "P")
        out_p.putpalette([255, 0, 255] + [0] * (255 * 3))
        out_p.info["transparency"] = 0
        return out_p, sheet_frame

    # Pack opaque pixels into a compact 2D strip so FASTOCTREE ignores transparent background
    n_px = len(opaque_pixels)
    strip = Image.fromarray(opaque_pixels.reshape((1, n_px, 3)), "RGB")
    q_strip = strip.quantize(colors=254, method=Image.Quantize.FASTOCTREE, dither=Image.Dither.NONE)
    pal = q_strip.getpalette()
    idx_flat = np.array(q_strip, dtype=np.uint8).reshape((n_px,))

    new_idx = np.zeros((OUT_SIZE, OUT_SIZE), dtype=np.uint8)
    new_idx[opaque] = idx_flat + 1
    new_pal = [255, 0, 255] + pal[: 255 * 3]

    out_p = Image.fromarray(new_idx, "P")
    out_p.putpalette(new_pal)
    out_p.info["transparency"] = 0
    return out_p, sheet_frame


def save_gif_and_sheet(frames_rgba, gif_path: Path, sheet_path: Path, duration=50):
    p_frames = []
    sheet = Image.new("RGBA", (OUT_SIZE * len(frames_rgba), OUT_SIZE), (0, 0, 0, 0))
    for i, fr in enumerate(frames_rgba):
        pf, sf = downscale_pair_for_gif_and_sheet(fr)
        p_frames.append(pf)
        sheet.paste(sf, (i * OUT_SIZE, 0))

    p_frames[0].save(
        gif_path,
        save_all=True,
        append_images=p_frames[1:],
        duration=duration,
        loop=0,
        transparency=0,
        disposal=2,
        optimize=False,
    )
    sheet.save(sheet_path, "PNG", optimize=True)


# ---------------------------------------------------------------------------
# Reusable vector accessory drawers (parameterized by canvas scale & anchor)
# ---------------------------------------------------------------------------

def draw_star(d: ImageDraw.ImageDraw, cx, cy, outer_r, inner_r, fill, outline=None, ow=2):
    pts = []
    for i in range(8):
        ang = i * math.pi / 4.0 - math.pi / 2.0
        r = outer_r if i % 2 == 0 else inner_r
        pts.append((cx + r * math.cos(ang), cy + r * math.sin(ang)))
    d.polygon(pts, fill=fill)
    if outline:
        stroke_closed_poly(d, pts, ow, outline)


def render_crown(d: ImageDraw.ImageDraw, cx, cy, deg, S, ow):
    pts_local = [
        (-34 * S, 6 * S),
        (-42 * S, -36 * S),
        (-16 * S, -16 * S),
        (0 * S, -48 * S),
        (16 * S, -16 * S),
        (42 * S, -36 * S),
        (34 * S, 6 * S),
    ]
    pts = rot_pts([(cx + x, cy + y) for x, y in pts_local], cx, cy, deg)
    d.polygon(pts, fill=(255, 212, 59, 255))
    band_local = [
        (-35 * S, 6 * S),
        (-37 * S, -6 * S),
        (37 * S, -6 * S),
        (35 * S, 6 * S),
    ]
    d.polygon(rot_pts([(cx + x, cy + y) for x, y in band_local], cx, cy, deg), fill=(242, 178, 28, 255))
    stroke_closed_poly(d, pts, ow)
    gems = [
        (-21 * S, -11 * S, (66, 165, 245, 255), 5.2 * S),
        (0 * S, -15 * S, (239, 71, 111, 255), 6.2 * S),
        (21 * S, -11 * S, (66, 165, 245, 255), 5.2 * S),
    ]
    for gx, gy, gcol, gr in gems:
        px, py = rot_pts([(cx + gx, cy + gy)], cx, cy, deg)[0]
        d.ellipse([px - gr, py - gr, px + gr, py + gr], fill=gcol)


def render_beanie(d: ImageDraw.ImageDraw, cx, cy, deg, S, ow, pom_bob=0.0):
    """Cozy coral-red knit beanie with sky-teal folded cuff and cream pom-pom."""
    # 1. Pom-pom tucked snugly on top of dome
    p_x, p_y = rot_pts([(cx, cy - 47 * S + pom_bob * S)], cx, cy, deg)[0]
    pr = 12.5 * S
    d.ellipse([p_x - pr, p_y - pr, p_x + pr, p_y + pr], fill=(248, 232, 200, 255))
    # Subtle warm shade crescent on lower right of pom-pom
    sh_x, sh_y = rot_pts([(cx + 2.4 * S, cy - 44.6 * S + pom_bob * S)], cx, cy, deg)[0]
    d.ellipse([sh_x - pr * 0.72, sh_y - pr * 0.72, sh_x + pr * 0.72, sh_y + pr * 0.72],
              fill=(232, 210, 172, 255))
    pom_ring = [
        (p_x + pr * math.cos(a), p_y + pr * math.sin(a))
        for a in np.linspace(0, math.tau, 28, endpoint=False)
    ]
    stroke_closed_poly(d, pom_ring, ow * 0.90)

    # 2. Dome (cozy fitted half-oval hugging head curve)
    dome_local = []
    for k in range(25):
        a = math.pi + math.pi * (k / 24.0)  # left (-56) over top (-42) to right (+56)
        rx, ry = 56 * S, 38 * S
        dome_local.append((cx + rx * math.cos(a), cy - 4 * S + ry * math.sin(a)))
    dome_pts = rot_pts(dome_local, cx, cy, deg)
    d.polygon(dome_pts, fill=(235, 92, 84, 255))

    # Darker knit right-side shadow band
    shade_local = [
        (cx + 16 * S, cy - 40 * S),
        (cx + 32 * S, cy - 33 * S),
        (cx + 46 * S, cy - 22 * S),
        (cx + 55 * S, cy - 4 * S),
        (cx + 30 * S, cy - 4 * S),
        (cx + 26 * S, cy - 22 * S),
    ]
    d.polygon(rot_pts(shade_local, cx, cy, deg), fill=(204, 66, 60, 255))

    # Cozy vertical knit ribs
    for rx_off in (-30, -10, 10, 30):
        rib = rot_pts([
            (cx + rx_off * S, cy - 4 * S),
            (cx + rx_off * 0.78 * S, cy - 28 * S),
            (cx + rx_off * 0.45 * S, cy - 38 * S),
        ], cx, cy, deg)
        d.line(rib, fill=(182, 52, 48, 255), width=max(1, int(round(3.8 * S))), joint="curve")

    stroke_closed_poly(d, dome_pts, ow)

    # 3. Folded cuff band (sky-teal with bold outline, pops on yellow/white/black!)
    top_cuff = [(-62 * S, -10 * S), (0, -14 * S), (62 * S, -10 * S)]
    bot_cuff = [(64 * S, 10 * S), (0, 6 * S), (-64 * S, 10 * S)]
    cuff_poly = rot_pts([(cx + x, cy + y) for x, y in (top_cuff + bot_cuff)], cx, cy, deg)
    d.polygon(cuff_poly, fill=(64, 178, 174, 255))
    # Lower cuff shade
    cuff_shade = [(-63 * S, 2 * S), (0, -2 * S), (63 * S, 2 * S), (64 * S, 10 * S), (0, 6 * S), (-64 * S, 10 * S)]
    d.polygon(rot_pts([(cx + x, cy + y) for x, y in cuff_shade], cx, cy, deg), fill=(44, 146, 144, 255))
    # Subtle rib ticks on cuff
    for tx in range(-48, 52, 16):
        p1, p2 = rot_pts([(cx + tx * S, cy - 10 * S), (cx + tx * S, cy + 7 * S)], cx, cy, deg)
        d.line([p1, p2], fill=(34, 118, 118, 255), width=max(1, int(round(3.0 * S))))
    stroke_closed_poly(d, cuff_poly, ow)


def render_sprout(d: ImageDraw.ImageDraw, cx, cy, deg, S, ow, sway=0.0):
    """Adorable bright green two-leaf sprout perched on top of head."""
    # Stem curving softly up
    s0 = (cx, cy + 4 * S)
    s1 = (cx - 2 * S + sway * 0.4 * S, cy - 22 * S)
    s2 = (cx + 1 * S + sway * S, cy - 38 * S)
    stem = rot_pts(quad_bezier(s0, s1, s2, 16), cx, cy, deg)
    stroke_polyline(d, stem, ow * 1.45, (18, 18, 18, 255))
    stroke_polyline(d, stem, ow * 0.65, (61, 161, 70, 255))

    tip_x, tip_y = stem[-1]

    def draw_leaf(side: int, tilt_extra: float):
        # Teardrop leaf sprouting outward from stem tip
        ang = deg + tilt_extra
        pts_l = []
        for k in range(28):
            t = k / 28.0 * math.tau
            lx = side * (22 * S + 20 * S * math.cos(t))
            ly = 11 * S * math.sin(t) * (0.72 + 0.28 * math.cos(t))
            pts_l.append((tip_x + lx, tip_y - 4 * S + ly))
        pts_l = rot_pts(pts_l, tip_x, tip_y, ang)
        d.polygon(pts_l, fill=(88, 201, 90, 255))
        # Lower darker shade wedge
        shade_l = []
        for k in range(15):
            t = math.pi * (k / 14.0)
            lx = side * (22 * S + 19 * S * math.cos(t))
            ly = 10 * S * math.sin(t) * (0.72 + 0.28 * math.cos(t))
            shade_l.append((tip_x + lx, tip_y - 3 * S + ly))
        shade_l.append((tip_x + side * 4 * S, tip_y - 3 * S))
        d.polygon(rot_pts(shade_l, tip_x, tip_y, ang), fill=(61, 161, 70, 255))
        # Crisp mid-vein highlight
        v1, v2 = rot_pts([(tip_x + side * 8 * S, tip_y - 4 * S),
                          (tip_x + side * 28 * S, tip_y - 6 * S)], tip_x, tip_y, ang)
        d.line([v1, v2], fill=(165, 240, 148, 255), width=max(1, int(round(3.0 * S))))
        stroke_closed_poly(d, pts_l, ow * 0.92)

    draw_leaf(-1, -24 + sway * 1.4)
    draw_leaf(+1, +20 + sway * 1.4)


def render_halo(d: ImageDraw.ImageDraw, cx, cy, deg, S, ow, bob=0.0):
    """Floating golden angel halo ring with transparent center and tiny sparkles."""
    hy = cy - 30 * S + bob * S
    hx = cx
    rx_out, ry_out = 48 * S, 16.5 * S
    rx_in, ry_in = 33 * S, 8.5 * S

    # Build ring using a thick stroked ellipse polygon (keeps center 100% transparent!)
    outer_pts = rot_pts(
        [(hx + rx_out * math.cos(a), hy + ry_out * math.sin(a)) for a in np.linspace(0, math.tau, 48, endpoint=False)],
        hx, hy, deg,
    )
    mid_pts = rot_pts(
        [(hx + ((rx_out + rx_in) * 0.5) * math.cos(a), hy + ((ry_out + ry_in) * 0.5) * math.sin(a))
         for a in np.linspace(0, math.tau, 48, endpoint=False)],
        hx, hy, deg,
    )
    # Render onto a sub-mask so hollow ring is super crisp with dark outline + golden fill + shade
    ring_w = max(2, int(round(14.5 * S)))
    outline_w = int(round(ring_w + ow * 1.85))
    # Use closed polyline trick: append first two points so PIL joint closes cleanly
    closed_mid = mid_pts + [mid_pts[0], mid_pts[1]]
    d.line(closed_mid, fill=(18, 18, 18, 255), width=outline_w, joint="curve")
    d.line(closed_mid, fill=(255, 184, 28, 255), width=ring_w, joint="curve")
    # Bright golden upper highlight arc
    hi_pts = rot_pts(
        [(hx + ((rx_out + rx_in) * 0.5) * math.cos(a), hy + ((ry_out + ry_in) * 0.5) * math.sin(a) - 1.5 * S)
         for a in np.linspace(math.pi * 1.05, math.pi * 1.95, 24)],
        hx, hy, deg,
    )
    d.line(hi_pts, fill=(255, 232, 108, 255), width=max(1, int(round(ring_w * 0.55))), joint="curve")

    # Small golden sparkle stars beside halo
    for sx_o, sy_o, sr in ((-56 * S, -6 * S, 8.5 * S), (58 * S, -2 * S, 7.0 * S)):
        sx, sy = rot_pts([(hx + sx_o, hy + sy_o)], hx, hy, deg)[0]
        draw_star(d, sx, sy, sr, sr * 0.32, (255, 232, 108, 255), (18, 18, 18, 255), ow * 0.55)


def render_sunglasses(canvas: Image.Image, d: ImageDraw.ImageDraw, cx, cy, deg, total_w, lens_h, yaw, sc):
    """Chunky cartoon black wayfarer sunglasses matching duck_sunglasses.png."""
    W = total_w * sc
    H = lens_h * sc
    bridge = 10 * sc
    half = (W - bridge) / 2.0
    lw = half * (1.0 + 0.14 * yaw)
    rw = half * (1.0 - 0.16 * yaw)
    lx0 = cx - bridge / 2 - lw
    lx1 = cx - bridge / 2
    rx0 = cx + bridge / 2
    rx1 = cx + bridge / 2 + rw

    def lens_poly(x0, x1, h_top, h_bot, inset_bot=0.14):
        w = x1 - x0
        return rot_pts([
            (x0, cy - h_top),
            (x1, cy - h_top),
            (x1 - w * inset_bot, cy + h_bot),
            (x0 + w * inset_bot, cy + h_bot),
        ], cx, cy, deg)

    if yaw > 0.25:
        arm_pts = rot_pts([
            (lx0 + 2 * sc, cy - H * 0.44),
            (lx0 - 18 * sc, cy - H * 0.34),
            (lx0 - 25 * sc, cy - H * 0.02),
            (lx0 - 16 * sc, cy + H * 0.06),
            (lx0 - 12 * sc, cy - H * 0.14),
            (lx0 + 2 * sc, cy - H * 0.16),
        ], cx, cy, deg)
        d.polygon(arm_pts, fill=(18, 20, 26, 255))
    elif yaw < -0.25:
        arm_pts = rot_pts([
            (rx1 - 2 * sc, cy - H * 0.44),
            (rx1 + 22 * sc, cy - H * 0.32),
            (rx1 + 32 * sc, cy + H * 0.06),
            (rx1 + 21 * sc, cy + H * 0.12),
            (rx1 + 16 * sc, cy - H * 0.10),
            (rx1 - 2 * sc, cy - H * 0.16),
        ], cx, cy, deg)
        d.polygon(arm_pts, fill=(18, 20, 26, 255))
    else:
        for s_pts in [
            [(lx0 + 2 * sc, cy - H * 0.44), (lx0 - 7 * sc, cy - H * 0.36),
             (lx0 - 6 * sc, cy - H * 0.14), (lx0 + 2 * sc, cy - H * 0.16)],
            [(rx1 - 2 * sc, cy - H * 0.44), (rx1 + 7 * sc, cy - H * 0.36),
             (rx1 + 6 * sc, cy - H * 0.14), (rx1 - 2 * sc, cy - H * 0.16)],
        ]:
            d.polygon(rot_pts(s_pts, cx, cy, deg), fill=(18, 20, 26, 255))

    bar = rot_pts([
        (lx0 - 4 * sc, cy - H * 0.56),
        (rx1 + 4 * sc, cy - H * 0.56),
        (rx1 + 3 * sc, cy - H * 0.18),
        (lx0 - 3 * sc, cy - H * 0.18),
    ], cx, cy, deg)
    d.polygon(bar, fill=(16, 18, 24, 255))

    pad = 5.5 * sc
    cw, ch = canvas.size
    for x0, x1 in ((lx0, lx1), (rx0, rx1)):
        d.polygon(lens_poly(x0 - pad, x1 + pad, H * 0.54 + pad * 0.6, H * 0.52 + pad, 0.16),
                  fill=(16, 18, 24, 255))
        inner = lens_poly(x0, x1, H * 0.44, H * 0.44, 0.15)
        d.polygon(inner, fill=(32, 37, 46, 255))

        # Clip diagonal shine stripes strictly inside the inner lens trapezoid mask
        ix0 = max(0, int(math.floor(min(p[0] for p in inner))) - 2)
        iy0 = max(0, int(math.floor(min(p[1] for p in inner))) - 2)
        ix1 = min(cw, int(math.ceil(max(p[0] for p in inner))) + 2)
        iy1 = min(ch, int(math.ceil(max(p[1] for p in inner))) + 2)
        bw, bh = max(1, ix1 - ix0), max(1, iy1 - iy0)

        lens_mask = Image.new("L", (bw, bh), 0)
        ImageDraw.Draw(lens_mask).polygon([(p[0] - ix0, p[1] - iy0) for p in inner], fill=255)
        shine_crop = Image.new("RGBA", (bw, bh), (0, 0, 0, 0))
        sd = ImageDraw.Draw(shine_crop)
        w_l = x1 - x0
        for off, sw in ((0.26, 0.15), (0.52, 0.08)):
            sx = x0 + w_l * off
            stripe = rot_pts([
                (sx + w_l * 0.10, cy - H * 0.48),
                (sx + w_l * (0.10 + sw), cy - H * 0.48),
                (sx - w_l * 0.08, cy + H * 0.48),
                (sx - w_l * (0.08 + sw), cy + H * 0.48),
            ], cx, cy, deg)
            sd.polygon([(p[0] - ix0, p[1] - iy0) for p in stripe], fill=(215, 224, 236, 255))

        shine_arr = np.array(shine_crop)
        shine_arr[:, :, 3] = np.minimum(shine_arr[:, :, 3], np.array(lens_mask))
        canvas.alpha_composite(Image.fromarray(shine_arr, "RGBA"), (ix0, iy0))

        rx_dot = x0 + 2 * sc if x0 == lx0 else x1 - 2 * sc
        dx_d, dy_d = rot_pts([(rx_dot, cy - H * 0.39)], cx, cy, deg)[0]
        r_dot = 2.6 * sc
        d.ellipse([dx_d - r_dot, dy_d - r_dot, dx_d + r_dot, dy_d + r_dot], fill=(205, 215, 228, 255))


def render_round_glasses(d: ImageDraw.ImageDraw, cx, cy, deg, total_w, lens_h, yaw, sc):
    """Scholar round thin-gold/dark-rimmed glasses with translucent lens tint and diagonal shine."""
    W = total_w * sc
    bridge = 14 * sc
    half = (W - bridge) / 2.0
    rx_l = half * 0.56 * (1.0 + 0.12 * yaw)
    rx_r = half * 0.56 * (1.0 - 0.12 * yaw)
    ry = lens_h * 0.58 * sc

    clx = cx - bridge * 0.5 - rx_l
    crx = cx + bridge * 0.5 + rx_r

    # Side temple arm hugging head contour snugly
    if yaw > 0.25:
        arm = rot_pts([(clx - rx_l, cy - 2 * sc), (clx - rx_l - 15 * sc, cy - 1 * sc)], cx, cy, deg)
        stroke_polyline(d, arm, 5.2 * sc, (44, 49, 66, 255))
    elif yaw < -0.25:
        arm = rot_pts([(crx + rx_r, cy - 2 * sc), (crx + rx_r + 16 * sc, cy + 4 * sc)], cx, cy, deg)
        stroke_polyline(d, arm, 5.2 * sc, (44, 49, 66, 255))

    # Curved nose bridge
    b_pts = rot_pts(
        quad_bezier((clx + rx_l - 1 * sc, cy - 2 * sc), (cx, cy - 10 * sc), (crx - rx_r + 1 * sc, cy - 2 * sc), 12),
        cx, cy, deg,
    )
    stroke_polyline(d, b_pts, 6.2 * sc, (18, 18, 18, 255))
    stroke_polyline(d, b_pts, 3.0 * sc, (201, 151, 44, 255))

    for lx, rx_i in ((clx, rx_l), (crx, rx_r)):
        ring = rot_pts(
            [(lx + rx_i * math.cos(a), cy + ry * math.sin(a)) for a in np.linspace(0, math.tau, 36, endpoint=False)],
            cx, cy, deg,
        )
        # Translucent sky-blue lens tint (shows cute eyes cleanly!)
        d.polygon(ring, fill=(195, 230, 255, 95))
        # Crisp diagonal glassy silver-ice shine (avoids >235 pure-white edge artifact on transparent GIF lenses)
        shine = rot_pts([
            (lx - rx_i * 0.42, cy + ry * 0.36),
            (lx - rx_i * 0.14, cy - ry * 0.42),
            (lx + rx_i * 0.08, cy - ry * 0.42),
            (lx - rx_i * 0.22, cy + ry * 0.36),
        ], cx, cy, deg)
        d.polygon(shine, fill=(212, 230, 248, 190))
        # Outer dark rim + inner gold rim (crisp on yellow, white, AND black coats!)
        closed = ring + [ring[0], ring[1]]
        d.line(closed, fill=(28, 32, 44, 255), width=max(2, int(round(6.8 * sc))), joint="curve")
        d.line(closed, fill=(208, 160, 52, 255), width=max(1, int(round(3.0 * sc))), joint="curve")


def render_pixel_shades(d: ImageDraw.ImageDraw, cx, cy, deg, total_w, lens_h, yaw, sc):
    """Iconic 8-bit 'Deal With It' black pixel sunglasses with crisp white stepped glints."""
    # Grid: 22 cols x 7 rows (0 = empty, 1 = black frame, 2 = white glint)
    grid = [
        "1111111111111111111111",
        "1122111111111122111111",
        "1112211111111112211111",
        "1111221111001111221111",
        "0111111110000111111110",
        "0011111100000011111100",
        "0001111000000001111000",
    ]
    rows = len(grid)
    cols = len(grid[0])
    pw = (total_w * 1.12 * sc) / cols
    ph = (lens_h * 1.10 * sc) / rows
    x0 = cx - (cols * pw) / 2.0
    y0 = cy - (rows * ph) / 2.0

    # Pixel side arm on visible profile side
    arm_cells = []
    if yaw > 0.25:
        arm_cells = [(-1, 0), (-2, 0), (-3, 0), (-4, 1), (-5, 1)]
    elif yaw < -0.25:
        arm_cells = [(cols, 0), (cols + 1, 0), (cols + 2, 0), (cols + 3, 1), (cols + 4, 1)]
    for gc, gr in arm_cells:
        rx0, ry0 = x0 + gc * pw, y0 + gr * ph
        pts = rot_pts([(rx0, ry0), (rx0 + pw + 0.5, ry0), (rx0 + pw + 0.5, ry0 + ph + 0.5), (rx0, ry0 + ph + 0.5)],
                      cx, cy, deg)
        d.polygon(pts, fill=(16, 18, 22, 255))

    # Slight 3/4 horizontal scaling per side
    for gr, line in enumerate(grid):
        for gc, ch in enumerate(line):
            if ch == "0":
                continue
            rx0, ry0 = x0 + gc * pw, y0 + gr * ph
            pts = rot_pts([
                (rx0, ry0),
                (rx0 + pw + 0.6, ry0),
                (rx0 + pw + 0.6, ry0 + ph + 0.6),
                (rx0, ry0 + ph + 0.6),
            ], cx, cy, deg)
            col = (16, 18, 22, 255) if ch == "1" else (240, 244, 248, 255)
            d.polygon(pts, fill=col)


def render_blush(d: ImageDraw.ImageDraw, cheeks, deg, rw, rh, S):
    """Cute rosy-pink oval cheeks with 3 tiny blush hash lines each."""
    for bx, by in cheeks:
        oval = rot_pts(
            [(bx + rw * S * math.cos(a), by + rh * S * math.sin(a)) for a in np.linspace(0, math.tau, 28, endpoint=False)],
            bx, by, deg,
        )
        d.polygon(oval, fill=(255, 126, 142, 185))
        for off in (-0.42, 0.0, 0.42):
            sx = bx + off * rw * S
            p1, p2 = rot_pts(
                [(sx - 2.0 * S, by + rh * 0.45 * S), (sx + 2.0 * S, by - rh * 0.45 * S)],
                bx, by, deg,
            )
            stroke_polyline(d, [p1, p2], max(1.0, 2.2 * S), (235, 86, 112, 215))


def render_scarf(d: ImageDraw.ImageDraw, p0, p1, p2, band_h, ow, S, t_tail=0.44, sway=0.0):
    """Cozy red scarf wrapping neck curve with front hanging tail and cream stripe."""
    dx, dy = p2[0] - p0[0], p2[1] - p0[1]
    L = max(1e-3, math.hypot(dx, dy))
    ux, uy = dx / L, dy / L
    p0 = (p0[0] - ux * 6 * S, p0[1] - uy * 6 * S)
    p2 = (p2[0] + ux * 6 * S, p2[1] + uy * 6 * S)
    mid_pts = quad_bezier(p0, p1, p2, 22)
    top_pts = [(x, y - band_h * 0.45) for x, y in mid_pts]
    bot_pts = [(x, y + band_h * 0.55) for x, y in mid_pts]

    tx, ty, _ = bezier_point_and_angle(p0, p1, p2, t_tail)
    ty += 4 * S
    tw, th = 28 * S, 58 * S
    tail_poly = [
        (tx - tw * 0.48, ty),
        (tx + tw * 0.48, ty),
        (tx + tw * 0.58 + sway, ty + th),
        (tx - tw * 0.46 + sway, ty + th + 3 * S),
    ]
    d.polygon(tail_poly, fill=(224, 62, 62, 255))
    d.polygon([
        (tx + tw * 0.22, ty),
        (tx + tw * 0.48, ty),
        (tx + tw * 0.58 + sway, ty + th),
        (tx + tw * 0.30 + sway, ty + th),
    ], fill=(190, 42, 46, 255))
    st_y0, st_y1 = 0.72, 0.84
    d.polygon([
        (tx - tw * 0.46 + sway * st_y0, ty + th * st_y0),
        (tx + tw * 0.54 + sway * st_y0, ty + th * st_y0 - 2 * S),
        (tx + tw * 0.56 + sway * st_y1, ty + th * st_y1 - 2 * S),
        (tx - tw * 0.46 + sway * st_y1, ty + th * st_y1),
    ], fill=(255, 240, 198, 255))
    stroke_closed_poly(d, tail_poly, ow)

    band_poly = top_pts + list(reversed(bot_pts))
    d.polygon(band_poly, fill=(224, 62, 62, 255))
    shade_top = [(p[0], p[1] + band_h * 0.65) for p in top_pts]
    d.polygon(shade_top + list(reversed(bot_pts)), fill=(192, 42, 46, 255))
    stroke_polyline(d, top_pts, ow)
    stroke_polyline(d, bot_pts, ow)
    for ep in ((top_pts[0], bot_pts[0]), (top_pts[-1], bot_pts[-1])):
        stroke_polyline(d, list(ep), ow)


def render_bowtie(d: ImageDraw.ImageDraw, cx, cy, deg, S, ow):
    """Dapper crimson cartoon bowtie with center knot."""
    for side in (-1, 1):
        wing = rot_pts([
            (cx, cy),
            (cx + side * 34 * S, cy - 20 * S),
            (cx + side * 37 * S, cy - 6 * S),
            (cx + side * 37 * S, cy + 6 * S),
            (cx + side * 34 * S, cy + 20 * S),
        ], cx, cy, deg)
        d.polygon(wing, fill=(224, 62, 62, 255))
        # Lower shadow fold
        wing_sh = rot_pts([
            (cx, cy + 2 * S),
            (cx + side * 36 * S, cy + 4 * S),
            (cx + side * 34 * S, cy + 20 * S),
        ], cx, cy, deg)
        d.polygon(wing_sh, fill=(188, 38, 44, 255))
        stroke_closed_poly(d, wing, ow)
        # Inner crease line
        c1, c2 = rot_pts([(cx + side * 10 * S, cy), (cx + side * 24 * S, cy - 4 * S)], cx, cy, deg)
        stroke_polyline(d, [c1, c2], ow * 0.48)

    kr = 11 * S
    knot = rot_pts([
        (cx - kr * 0.9, cy - kr * 1.05),
        (cx + kr * 0.9, cy - kr * 1.05),
        (cx + kr, cy + kr * 1.05),
        (cx - kr, cy + kr * 1.05),
    ], cx, cy, deg)
    d.polygon(knot, fill=(238, 78, 78, 255))
    stroke_closed_poly(d, knot, ow)


def render_necktie(d: ImageDraw.ImageDraw, cx, cy, deg, S, ow, sway=0.0):
    """Crisp navy-blue striped college/office necktie with knot."""
    # Hanging blade
    blade = rot_pts([
        (cx - 10 * S, cy + 6 * S),
        (cx + 10 * S, cy + 6 * S),
        (cx + 17 * S + sway, cy + 62 * S),
        (cx + sway * 1.15, cy + 80 * S),
        (cx - 17 * S + sway, cy + 62 * S),
    ], cx, cy, deg)
    d.polygon(blade, fill=(59, 102, 176, 255))

    # Diagonal sky-blue stripes clipped cleanly by constructing stripe segments inside blade width
    def blade_half_w(y_off):
        if y_off <= 62 * S:
            return 10 * S + (y_off - 6 * S) / (56 * S) * 7 * S
        return max(0.0, 17 * S * (1.0 - (y_off - 62 * S) / (18 * S)))

    for sy0 in (18 * S, 36 * S, 54 * S):
        sy1 = sy0 + 7 * S
        t0, t1 = sy0 / (70 * S), sy1 / (70 * S)
        w0, w1 = blade_half_w(sy0), blade_half_w(sy1 + 3 * S)
        st = rot_pts([
            (cx - w0 + sway * t0, cy + sy0 + 3 * S),
            (cx + w0 + sway * t0, cy + sy0 - 4 * S),
            (cx + w1 + sway * t1, cy + sy1 - 4 * S),
            (cx - w1 + sway * t1, cy + sy1 + 3 * S),
        ], cx, cy, deg)
        d.polygon(st, fill=(126, 168, 240, 255))

    stroke_closed_poly(d, blade, ow)

    # Top knot
    knot = rot_pts([
        (cx - 13 * S, cy - 8 * S),
        (cx + 13 * S, cy - 8 * S),
        (cx + 9 * S, cy + 10 * S),
        (cx - 9 * S, cy + 10 * S),
    ], cx, cy, deg)
    d.polygon(knot, fill=(46, 84, 152, 255))
    stroke_closed_poly(d, knot, ow)


def render_bell_collar(d: ImageDraw.ImageDraw, p0, p1, p2, band_h, ow, S, t_bell=0.5, sway=0.0):
    """Cozy red collar strap across the neck with gleaming golden bell at front."""
    mid_pts = quad_bezier(p0, p1, p2, 22)
    top_pts = [(x, y - band_h * 0.48) for x, y in mid_pts]
    bot_pts = [(x, y + band_h * 0.52) for x, y in mid_pts]
    band_poly = top_pts + list(reversed(bot_pts))
    d.polygon(band_poly, fill=(224, 62, 62, 255))
    shade_top = [(p[0], p[1] + band_h * 0.55) for p in top_pts]
    d.polygon(shade_top + list(reversed(bot_pts)), fill=(190, 42, 46, 255))
    stroke_polyline(d, top_pts, ow)
    stroke_polyline(d, bot_pts, ow)
    for ep in ((top_pts[0], bot_pts[0]), (top_pts[-1], bot_pts[-1])):
        stroke_polyline(d, list(ep), ow)

    bx, by, _ = bezier_point_and_angle(p0, p1, p2, t_bell)
    bx += sway * 0.35
    by += 19 * S
    br = 18.5 * S

    # Little hanging clasp loop
    d.ellipse([bx - 5 * S, by - br - 6 * S, bx + 5 * S, by - br + 4 * S],
              fill=(232, 178, 32, 255), outline=(18, 18, 18, 255), width=max(1, int(round(ow * 0.65))))

    # Golden bell body
    d.ellipse([bx - br, by - br, bx + br, by + br], fill=(255, 210, 63, 255))
    # Lower crescent shade
    d.chord([bx - br, by - br, bx + br, by + br], start=10, end=170, fill=(226, 168, 24, 255))
    # Glossy white highlight dot
    d.ellipse([bx - br * 0.58, by - br * 0.58, bx - br * 0.22, by - br * 0.22], fill=(255, 248, 200, 255))
    # Horizontal band line
    d.line([(bx - br * 0.96, by - 1 * S), (bx + br * 0.96, by - 1 * S)],
           fill=(18, 18, 18, 255), width=max(1, int(round(ow * 0.6))))
    # Dark keyhole slit
    kr = 4.5 * S
    d.ellipse([bx - kr, by + 3 * S - kr, bx + kr, by + 3 * S + kr], fill=(18, 18, 18, 255))
    d.line([(bx, by + 3 * S), (bx, by + 13 * S)], fill=(18, 18, 18, 255), width=max(1, int(round(ow * 0.55))))
    # Bold outer rim
    rim = [(bx + br * math.cos(a), by + br * math.sin(a)) for a in np.linspace(0, math.tau, 32, endpoint=False)]
    stroke_closed_poly(d, rim, ow)


# ---------------------------------------------------------------------------
# Static 256x256 PNG layer generation
# ---------------------------------------------------------------------------

def recolor_duck_png(src_img: Image.Image, target: str) -> Image.Image:
    """Smooth luminance-aware recolor of duck_classic.png / duck_happy.png to white or black coat."""
    if target == "yellow":
        return src_img.convert("RGBA").copy()

    main_col, shade_col, beak_top, beak_bot = COAT_PALETTES[target]
    arr = np.array(src_img.convert("RGBA"), dtype=np.float32)
    rgb = arr[:, :, :3]
    alpha = arr[:, :, 3]
    r, g, b = rgb[:, :, 0], rgb[:, :, 1], rgb[:, :, 2]

    max_c = np.maximum(np.maximum(r, g), b)
    min_c = np.minimum(np.minimum(r, g), b)
    delta = max_c - min_c

    # Hue in degrees [0, 360)
    hue = np.zeros_like(max_c)
    nz = delta > 1e-3
    rm = nz & (max_c == r)
    gm = nz & (max_c == g)
    bm = nz & (max_c == b)
    hue[rm] = (60.0 * ((g[rm] - b[rm]) / delta[rm])) % 360.0
    hue[gm] = 60.0 * ((b[gm] - r[gm]) / delta[gm] + 2.0)
    hue[bm] = 60.0 * ((r[bm] - g[bm]) / delta[bm] + 4.0)

    sat = np.where(max_c > 1e-3, delta / np.maximum(max_c, 1.0), 0.0)
    lum = 0.299 * r + 0.587 * g + 0.114 * b

    def smoothstep(edge0, edge1, x):
        t = np.clip((x - edge0) / (edge1 - edge0), 0.0, 1.0)
        return t * t * (3.0 - 2.0 * t)

    # 1. Yellow body & lower shade (hue ~46..50°; beak is ~21..23°; hearts ~343°; cheek ~12°)
    w_yellow = (
        (alpha > 0)
        & (r > g)
        & (g > b)
    ).astype(np.float32)
    w_yellow *= smoothstep(32.0, 39.0, hue) * (1.0 - smoothstep(58.0, 66.0, hue))
    w_yellow *= smoothstep(0.08, 0.20, sat)

    # Interpolate main vs shade using G/R ratio (yellow main: 0.878, yellow shade: 0.802)
    gr = g / np.maximum(r, 1.0)
    t_main = np.clip((gr - 0.802) / (0.878 - 0.802), 0.0, 1.0)
    target_body = (
        t_main[:, :, None] * np.array(main_col, dtype=np.float32)
        + (1.0 - t_main[:, :, None]) * np.array(shade_col, dtype=np.float32)
    )
    # Luminance ratio preserves smooth anti-aliased edge blending into #121212 outline
    expected_yel_lum = t_main * (0.299 * 255 + 0.587 * 224 + 0.114 * 71) + (1.0 - t_main) * (
        0.299 * 243 + 0.587 * 195 + 0.114 * 34
    )
    lum_ratio = np.clip((lum - 18.0) / np.maximum(expected_yel_lum - 18.0, 1.0), 0.0, 1.0)
    recolored_body = (
        lum_ratio[:, :, None] * target_body
        + (1.0 - lum_ratio[:, :, None]) * np.array(COL_OUTLINE, dtype=np.float32)
    )
    out_rgb = rgb * (1.0 - w_yellow[:, :, None]) + recolored_body * w_yellow[:, :, None]

    # 2. Beak recolor (spatially restricted to beak region so happy cheek oval is never touched!)
    yy, xx = np.mgrid[: arr.shape[0], : arr.shape[1]]
    in_beak_roi = (xx <= 104) & (yy >= 88) & (yy <= 136)
    w_beak = ((alpha > 0) & in_beak_roi).astype(np.float32)
    w_beak *= smoothstep(16.0, 20.0, hue) * (1.0 - smoothstep(28.0, 34.0, hue))
    w_beak *= smoothstep(0.50, 0.65, sat)
    # Upper beak lum ~ 163 vs lower beak lum ~ 124
    t_top = smoothstep(125.0, 158.0, lum)
    target_beak = (
        t_top[:, :, None] * np.array(beak_top, dtype=np.float32)
        + (1.0 - t_top[:, :, None]) * np.array(beak_bot, dtype=np.float32)
    )
    expected_beak_lum = t_top * (0.299 * 255 + 0.587 * 136 + 0.114 * 62) + (1.0 - t_top) * (
        0.299 * 222 + 0.587 * 94 + 0.114 * 24
    )
    b_ratio = np.clip((lum - 18.0) / np.maximum(expected_beak_lum - 18.0, 1.0), 0.0, 1.0)
    recolored_beak = (
        b_ratio[:, :, None] * target_beak
        + (1.0 - b_ratio[:, :, None]) * np.array(COL_OUTLINE, dtype=np.float32)
    )
    out_rgb = out_rgb * (1.0 - w_beak[:, :, None]) + recolored_beak * w_beak[:, :, None]

    # 3. Forehead glossy highlight on black coat -> cool blue-white sheen matching duck_midnight.png
    if target == "black":
        in_forehead = (yy >= 44) & (yy <= 80) & (xx >= 62) & (xx <= 104)
        w_hi = (in_forehead & (alpha > 200)).astype(np.float32) * smoothstep(236.0, 250.0, lum) * (
            1.0 - smoothstep(0.10, 0.25, sat)
        )
        out_rgb = out_rgb * (1.0 - w_hi[:, :, None]) + np.array(COL_BLACK_HIGHLIGHT, dtype=np.float32) * w_hi[:, :, None]

    # 4. On black happy coat, brighten the two ^ ^ happy eye arcs to warm cream & tint cheek rosy pink matching GIF
    if target == "black":
        has_hearts = int(((r > 235) & (g > 70) & (g < 120) & (b > 110) & (yy < 65)).sum()) > 100
        if has_hearts:
            # Tint happy cheek oval (x=112..142, y=103..122) to rosy pink (255, 130, 150) matching coat_black_happy.gif
            in_cheek_roi = (xx >= 112) & (xx <= 142) & (yy >= 103) & (yy <= 122)
            w_cheek = (in_cheek_roi & (alpha > 180)).astype(np.float32)
            w_cheek *= smoothstep(14.0, 20.0, hue) * (1.0 - smoothstep(31.0, 38.0, hue))
            w_cheek *= smoothstep(0.42, 0.55, sat)
            out_rgb = out_rgb * (1.0 - w_cheek[:, :, None]) + np.array((255, 130, 150), dtype=np.float32) * w_cheek[:, :, None]

            classic_ref = np.array(Image.open(CODE_ASSETS / "duck_classic.png").convert("RGBA"), dtype=np.float32)
            src_alpha = alpha > 200
            eroded = cv2.erode(src_alpha.astype(np.uint8), np.ones((15, 15), np.uint8), iterations=1).astype(bool)
            # Exclude dilated beak interior & upper beak border strictly
            beak_src = (
                src_alpha
                & in_beak_roi
                & (r > 180)
                & (g < 165)
                & (b < 90)
            )
            near_beak = cv2.dilate(beak_src.astype(np.uint8), np.ones((15, 15), np.uint8), iterations=1).astype(bool)
            # Strictly constrain to the two curved ^ ^ eye arcs above the beak border
            in_eye_zones = (
                ((xx >= 55) & (xx <= 79) & (yy >= 74) & (yy <= 86))
                | ((xx >= 97) & (xx <= 125) & (yy >= 80) & (yy <= 93))
            )
            is_dark_src = (lum < 65.0) & src_alpha & in_eye_zones & eroded & (~near_beak)
            classic_lum = 0.299 * classic_ref[:, :, 0] + 0.587 * classic_ref[:, :, 1] + 0.114 * classic_ref[:, :, 2]
            is_happy_only = (np.abs(rgb - classic_ref[:, :, :3]).max(axis=2) > 40) | (classic_lum > 150)
            eye_mask = is_dark_src & is_happy_only
            if eye_mask.any():
                w_eye = np.clip((65.0 - lum) / 45.0, 0.0, 1.0) * eye_mask.astype(np.float32)
                out_rgb = out_rgb * (1.0 - w_eye[:, :, None]) + np.array((255, 245, 224), dtype=np.float32) * w_eye[:, :, None]

    # 5. On white coat, add faint cool-grey inner forehead highlight contrast so it stays crisp
    if target == "white":
        in_forehead = (yy >= 44) & (yy <= 80) & (xx >= 62) & (xx <= 104)
        w_hi = (in_forehead & (alpha > 200)).astype(np.float32) * smoothstep(236.0, 250.0, lum) * (
            1.0 - smoothstep(0.10, 0.25, sat)
        )
        out_rgb = out_rgb * (1.0 - w_hi[:, :, None]) + np.array((255, 255, 255), dtype=np.float32) * w_hi[:, :, None]

    out = np.zeros_like(arr, dtype=np.uint8)
    out[:, :, :3] = np.clip(out_rgb, 0, 255).astype(np.uint8)
    out[:, :, 3] = np.clip(alpha, 0, 255).astype(np.uint8)
    return Image.fromarray(out, "RGBA")


def make_png_canvas():
    img = Image.new("RGBA", (PNG_SIZE * PNG_SS, PNG_SIZE * PNG_SS), (0, 0, 0, 0))
    return img, ImageDraw.Draw(img)


def finish_png_layer(img: Image.Image) -> Image.Image:
    arr = premul_downscale_rgba(img, (PNG_SIZE, PNG_SIZE))
    return Image.fromarray(arr, "RGBA")


def make_quack_duck_png(base_img: Image.Image, coat: str) -> Image.Image:
    """Create open-mouth 'GA!' static 256x256 PNG coat preserving exact duck style & palette."""
    main_col, shade_col, beak_top, beak_bot = COAT_PALETTES[coat]
    arr = np.array(base_img.convert("RGBA"))
    h, w, _ = arr.shape
    yy, xx = np.mgrid[:h, :w]

    # 1. Remove original closed beak cleanly:
    # Detect beak pixels + surrounding dark beak outline left of the cheek hinge (x <= 102, y in 92..143)
    # Restore pixels inside the circular head dome to main_col, and pixels outside the head dome to transparent.
    # On duck_classic.png (256x256), the head circle is centered near (111, 93) with radius ~56.5px
    # and the body contour below starts around (112, 166), radius ~65px.
    head_dist = np.hypot((xx - 111.5) / 57.5, (yy - 93.0) / 56.0)
    body_dist = np.hypot((xx - 114.0) / 64.5, (yy - 167.0) / 57.0)

    # Identify closed beak interior (orange/amber) and its thick dark outline in beak box
    r = arr[:, :, 0].astype(np.int32)
    g = arr[:, :, 1].astype(np.int32)
    b = arr[:, :, 2].astype(np.int32)
    a = arr[:, :, 3]
    in_beak_box = (xx >= 18) & (xx <= 103) & (yy >= 92) & (yy <= 143)
    beak_fill = in_beak_box & (a > 60) & (r > 165) & (g > 60) & (g < 185) & (b < 105)
    # Dilate beak fill to capture the thick black border of the closed beak
    beak_region = cv2.dilate(beak_fill.astype(np.uint8), np.ones((15, 15), np.uint8), iterations=1).astype(bool)
    beak_region &= (xx <= 104) & (yy >= 91) & (yy <= 144)

    # Protect left eye (centered around x=66, y=89, rx=9, ry=12) and right eye (x=108, y=97)
    near_left_eye = ((xx - 65.5) ** 2) / (10.5 ** 2) + ((yy - 89.5) ** 2) / (12.5 ** 2) <= 1.0
    beak_region &= ~near_left_eye

    # Clear exterior protrusion of old closed beak; refill interior cheek area with coat color
    ext_clear = beak_region & (head_dist > 1.03) & (body_dist > 1.01)
    arr[ext_clear] = (0, 0, 0, 0)

    # Rebuild the crisp head left outline arc where old beak crossed it (0.93 <= head_dist <= 1.04)
    head_arc = beak_region & (head_dist >= 0.92) & (head_dist <= 1.04) & (yy <= 136)
    arr[head_arc] = (*COL_OUTLINE, 255)

    # Refill interior head cheek area behind old beak with main coat color
    int_fill = beak_region & (head_dist < 0.92)
    arr[int_fill] = (*main_col, 255)

    cleaned_base = Image.fromarray(arr, "RGBA")

    # 2. Draw crisp 4x-supersampled wide-open quacking beak + tongue + comic 'GA!' burst arcs
    overlay, d = make_png_canvas()
    S = float(PNG_SS)
    ow = 5.6 * S

    # Mouth hinge sits at the natural corner (96, 117)
    hx, hy = 96.0 * S, 117.0 * S

    # Wide-open mouth interior cavity (deep crimson)
    cavity_pts = [
        (hx, hy - 1.5 * S),
        (56.0 * S, 102.0 * S),
        (36.0 * S, 104.0 * S),
        (42.0 * S, 126.0 * S),
        (55.0 * S, 138.0 * S),
        (88.0 * S, 131.0 * S),
        (hx, hy + 4.5 * S),
    ]
    d.polygon(cavity_pts, fill=(138, 28, 44, 255))

    # Cute rosy-pink tongue nestled inside lower jaw
    tongue_pts = quad_bezier((51.0 * S, 134.0 * S), (68.0 * S, 117.0 * S), (88.0 * S, 127.5 * S), 18)
    tongue_pts += [(84.0 * S, 135.0 * S), (58.0 * S, 139.0 * S)]
    d.polygon(tongue_pts, fill=(244, 114, 132, 255))
    # Subtle tongue center crease
    crease = quad_bezier((60.0 * S, 128.0 * S), (72.0 * S, 125.0 * S), (82.0 * S, 129.0 * S), 10)
    stroke_polyline(d, crease, 2.2 * S, (186, 62, 82, 255))
    stroke_closed_poly(d, cavity_pts, ow * 0.72)

    # Upper bill (hinged UP ~14° clockwise, plump rubber-duck silhouette)
    upper_top = quad_bezier((98.0 * S, 113.0 * S), (66.0 * S, 86.0 * S), (24.0 * S, 92.0 * S), 22)
    upper_tip = quad_bezier((24.0 * S, 92.0 * S), (18.5 * S, 97.5 * S), (27.5 * S, 103.5 * S), 10)
    upper_bot = quad_bezier((27.5 * S, 103.5 * S), (62.0 * S, 104.5 * S), (96.0 * S, 117.0 * S), 22)
    upper_poly = upper_top + upper_tip[1:] + upper_bot[1:]
    d.polygon(upper_poly, fill=(*beak_top, 255))
    # Subtle warm highlight along top ridge of upper bill
    hi_arc = quad_bezier((34.0 * S, 94.0 * S), (56.0 * S, 91.5 * S), (74.0 * S, 98.5 * S), 12)
    stroke_polyline(d, hi_arc, 2.6 * S, (255, 198, 128, 180))
    stroke_closed_poly(d, upper_poly, ow)
    # Little curved nostril U-mark matching duck_classic.png
    nostril = quad_bezier((62.0 * S, 99.0 * S), (66.0 * S, 103.5 * S), (71.0 * S, 98.0 * S), 10)
    stroke_polyline(d, nostril, 3.0 * S, (*COL_OUTLINE, 255))

    # Lower bill (hinged OPEN DOWNWARD, compact enough to stay clean above neck_scarf!)
    lower_top = quad_bezier((96.0 * S, 118.5 * S), (69.0 * S, 130.0 * S), (42.0 * S, 129.0 * S), 18)
    lower_tip = quad_bezier((42.0 * S, 129.0 * S), (35.0 * S, 134.0 * S), (43.0 * S, 140.5 * S), 10)
    lower_bot = quad_bezier((43.0 * S, 140.5 * S), (70.0 * S, 147.0 * S), (98.5 * S, 127.0 * S), 20)
    lower_poly = lower_top + lower_tip[1:] + lower_bot[1:]
    d.polygon(lower_poly, fill=(*beak_bot, 255))
    stroke_closed_poly(d, lower_poly, ow)

    # Corner mouth cheek tuck dot
    d.ellipse([93.5 * S, 114.5 * S, 100.5 * S, 121.5 * S], fill=(*COL_OUTLINE, 255))

    # 3 punchy comic 'GA!' sound-burst strokes radiating left of open mouth (keeps >=6px margin!)
    bursts = [
        ((21.0 * S, 109.0 * S), (10.5 * S, 102.0 * S)),
        ((19.5 * S, 119.5 * S), (7.5 * S, 119.5 * S)),
        ((23.0 * S, 129.5 * S), (12.0 * S, 136.5 * S)),
    ]
    for p0, p1 in bursts:
        stroke_polyline(d, [p0, p1], 6.4 * S, (*COL_OUTLINE, 255))
        stroke_polyline(d, [p0, p1], 2.8 * S, (255, 196, 56, 255))

    quack_overlay = finish_png_layer(overlay)
    return Image.alpha_composite(cleaned_base, quack_overlay)


def build_static_png_layers():
    OUT_PNG_DIR.mkdir(parents=True, exist_ok=True)
    MOBILE_PNG_DIR.mkdir(parents=True, exist_ok=True)

    classic = Image.open(CODE_ASSETS / "duck_classic.png").convert("RGBA")
    happy = Image.open(CODE_ASSETS / "duck_happy.png").convert("RGBA")

    # 9 coats (normal, happy, quack x 3 coats; yellow normal/happy are byte-identical to masters)
    for coat in ("yellow", "white", "black"):
        if coat == "yellow":
            shutil.copy2(CODE_ASSETS / "duck_classic.png", OUT_PNG_DIR / "coat_yellow.png")
            shutil.copy2(CODE_ASSETS / "duck_happy.png", OUT_PNG_DIR / "coat_yellow_happy.png")
            base_for_quack = classic
        else:
            recolored = recolor_duck_png(classic, coat)
            recolored.save(OUT_PNG_DIR / f"coat_{coat}.png", "PNG")
            recolor_duck_png(happy, coat).save(OUT_PNG_DIR / f"coat_{coat}_happy.png", "PNG")
            base_for_quack = recolored
        make_quack_duck_png(base_for_quack, coat).save(OUT_PNG_DIR / f"coat_{coat}_quack.png", "PNG")

    S = float(PNG_SS)
    ow = 5.4 * S

    # Head anchor on 256x256 duck_classic.png (dome top y=32, centered x=113, slight clockwise tilt ~4°)
    hx, hy, hdeg = 114 * S, 39 * S, 6.0

    # head_crown
    img, d = make_png_canvas()
    render_crown(d, 116 * S, 44 * S, 7.0, 0.72 * S, ow)
    finish_png_layer(img).save(OUT_PNG_DIR / "head_crown.png", "PNG")

    # head_beanie
    img, d = make_png_canvas()
    render_beanie(d, hx, 49 * S, hdeg, 0.66 * S, ow * 0.90)
    finish_png_layer(img).save(OUT_PNG_DIR / "head_beanie.png", "PNG")

    # head_sprout
    img, d = make_png_canvas()
    render_sprout(d, hx - 1 * S, 39 * S, 4.0, 0.64 * S, ow * 0.80)
    finish_png_layer(img).save(OUT_PNG_DIR / "head_sprout.png", "PNG")

    # head_halo
    img, d = make_png_canvas()
    render_halo(d, hx + 1 * S, 45 * S, 3.0, 0.72 * S, ow * 0.70)
    finish_png_layer(img).save(OUT_PNG_DIR / "head_halo.png", "PNG")

    # Eye anchor on 256x256 duck_classic.png: left eye ~(66, 90), right eye ~(108, 97)
    ecx, ecy, edeg = 87 * S, 87 * S, 6.0

    # face_sunglasses
    img, d = make_png_canvas()
    render_sunglasses(img, d, 87 * S, 86 * S, 5.0, 96, 30, -0.38, 1.03 * S)
    finish_png_layer(img).save(OUT_PNG_DIR / "face_sunglasses.png", "PNG")

    # face_glasses
    img, d = make_png_canvas()
    render_round_glasses(d, ecx, ecy, edeg, 94, 29, -0.38, 1.00 * S)
    finish_png_layer(img).save(OUT_PNG_DIR / "face_glasses.png", "PNG")

    # face_pixel_shades
    img, d = make_png_canvas()
    render_pixel_shades(d, 87 * S, 86 * S, 5.0, 96, 29, -0.38, 1.02 * S)
    finish_png_layer(img).save(OUT_PNG_DIR / "face_pixel_shades.png", "PNG")

    # face_blush (visible right cheek matching duck_happy.png — avoids overlapping left beak!)
    img, d = make_png_canvas()
    render_blush(d, ((126 * S, 112 * S),), 4.0, 13.5, 7.5, S)
    finish_png_layer(img).save(OUT_PNG_DIR / "face_blush.png", "PNG")

    # Neck curve on 256x256 duck_classic.png: left (52, 134), control (112, 155), right (170, 131)
    np0, np1, np2 = (56 * S, 136 * S), (112 * S, 157 * S), (168 * S, 133 * S)

    # neck_scarf
    img, d = make_png_canvas()
    render_scarf(d, np0, np1, np2, 20 * S, ow * 0.90, 0.80 * S, t_tail=0.33, sway=-3 * S)
    finish_png_layer(img).save(OUT_PNG_DIR / "neck_scarf.png", "PNG")

    # neck_bowtie
    img, d = make_png_canvas()
    bx, by, bang = bezier_point_and_angle(np0, np1, np2, 0.38)
    render_bowtie(d, bx, by + 5 * S, bang, 0.82 * S, ow * 0.88)
    finish_png_layer(img).save(OUT_PNG_DIR / "neck_bowtie.png", "PNG")

    # neck_tie
    img, d = make_png_canvas()
    tx, ty, tang = bezier_point_and_angle(np0, np1, np2, 0.38)
    render_necktie(d, tx, ty + 4 * S, tang * 0.5, 0.78 * S, ow * 0.85, sway=-3 * S)
    finish_png_layer(img).save(OUT_PNG_DIR / "neck_tie.png", "PNG")

    # neck_bell
    img, d = make_png_canvas()
    render_bell_collar(d, np0, np1, np2, 13.5 * S, ow * 0.85, 0.78 * S, t_bell=0.38)
    finish_png_layer(img).save(OUT_PNG_DIR / "neck_bell.png", "PNG")

    # Sync identical copies into mobile/www/assets/wardrobe/png/
    for png_file in sorted(OUT_PNG_DIR.glob("*.png")):
        shutil.copy2(png_file, MOBILE_PNG_DIR / png_file.name)


# ---------------------------------------------------------------------------
# Animated 300x300 GIF + 3600x300 Sprite Sheet generation
# ---------------------------------------------------------------------------

def segment_frame(rgb: np.ndarray):
    """Segment a 498x498 bird-dance.gif frame cleanly (verified against duck_*.gif)."""
    r = rgb[:, :, 0].astype(np.int32)
    g = rgb[:, :, 1].astype(np.int32)
    b = rgb[:, :, 2].astype(np.int32)
    lum = 0.299 * r + 0.587 * g + 0.114 * b
    sat = np.maximum(np.maximum(r, g), b) - np.minimum(np.minimum(r, g), b)

    white = (r > 200) & (g > 200) & (b > 200) & (sat < 35)
    num_w, labels_w, stats_w, _ = cv2.connectedComponentsWithStats(white.astype(np.uint8), connectivity=4)
    bg_label = labels_w[0, 0]

    bg_mask = labels_w == bg_label
    body_mask = np.zeros_like(bg_mask)
    for lbl in range(1, num_w):
        if lbl == bg_label:
            continue
        area = stats_w[lbl, cv2.CC_STAT_AREA]
        y_top = stats_w[lbl, cv2.CC_STAT_TOP]
        if y_top >= 335:
            bg_mask |= labels_w == lbl
        elif area >= 15:
            body_mask |= labels_w == lbl

    near_white_aa = (lum > 155) & (sat < 35) & (~body_mask)
    bg_dil = cv2.dilate(bg_mask.astype(np.uint8), np.ones((5, 5), np.uint8), iterations=1).astype(bool)
    bg_mask |= near_white_aa & bg_dil

    fg = ~bg_mask
    yy = np.arange(rgb.shape[0])[:, None]
    beak_mask = fg & (yy < 200) & (r > 110) & (g > 100) & (b < 115) & ((r + g - 2 * b) > 95)
    feet_mask = fg & (yy > 240) & (r > 140) & (b < 110) & ((r - b) > 70)
    shadow_mask = fg & (yy > 320) & (sat < 30) & (lum >= 42) & (lum <= 165) & (~feet_mask)
    outline_mask = fg & (~body_mask) & (~beak_mask) & (~feet_mask) & (~shadow_mask)

    body_dil = cv2.dilate(body_mask.astype(np.uint8), np.ones((3, 3), np.uint8), iterations=1).astype(bool)
    inner_aa = outline_mask & body_dil & (lum > 115) & (sat < 35)
    body_mask |= inner_aa
    outline_mask &= ~inner_aa

    return bg_mask, body_mask, beak_mask, feet_mask, shadow_mask, outline_mask


def make_base_duck_frame(rgb: np.ndarray, coat: str) -> Image.Image:
    _, body_mask, beak_mask, feet_mask, shadow_mask, outline_mask = segment_frame(rgb)
    h, w, _ = rgb.shape
    rgba = np.zeros((h, w, 4), dtype=np.uint8)
    main_col, shade_col, beak_top, beak_bot = COAT_PALETTES[coat]

    rgba[shadow_mask, :3] = COL_SHADOW
    rgba[shadow_mask, 3] = 255

    if body_mask.any():
        ys, xs = np.where(body_mask)
        y_min, y_max = ys.min(), ys.max()
        x_min, x_max = xs.min(), xs.max()
        dist_in = cv2.distanceTransform(body_mask.astype(np.uint8), cv2.DIST_L2, 5)
        ynorm = (np.arange(h)[:, None] - y_min) / max(1.0, y_max - y_min)
        xnorm = (np.arange(w)[None, :] - x_min) / max(1.0, x_max - x_min)
        shade_zone = body_mask & (
            ((ynorm > 0.72) & (dist_in < 36))
            | (ynorm > 0.84)
            | ((ynorm > 0.55) & (xnorm > 0.72) & (dist_in < 24))
        )
        rgba[body_mask, :3] = main_col
        rgba[shade_zone, :3] = shade_col
        rgba[body_mask, 3] = 255

    if beak_mask.any():
        orig_r = rgb[:, :, 0].astype(np.float32)
        ys_b = np.where(beak_mask)[0]
        mid_y = np.percentile(ys_b, 55)
        yy = np.arange(h)[:, None]
        is_bot = beak_mask & ((yy > mid_y) | (orig_r < 210))
        rgba[beak_mask, :3] = beak_top
        rgba[is_bot, :3] = beak_bot
        rgba[beak_mask, 3] = 255

    if feet_mask.any():
        rgba[feet_mask, :3] = rgb[feet_mask]
        rgba[feet_mask, 3] = 255

    if outline_mask.any():
        rgba[outline_mask, :3] = COL_OUTLINE
        rgba[outline_mask, 3] = 255

    canvas = Image.new("RGBA", (CANVAS, CANVAS), (0, 0, 0, 0))
    canvas.paste(Image.fromarray(rgba, "RGBA"), (SHIFT_X, SHIFT_Y))
    return canvas


def draw_heart(d: ImageDraw.ImageDraw, cx, cy, size, deg, col):
    pts = []
    for k in range(36):
        t = k / 36.0 * math.tau
        hx = 16 * (math.sin(t) ** 3)
        hy = -(13 * math.cos(t) - 5 * math.cos(2 * t) - 2 * math.cos(3 * t) - math.cos(4 * t))
        pts.append((cx + hx / 16.0 * size, cy + hy / 16.0 * size))
    d.polygon(rot_pts(pts, cx, cy, deg), fill=col)


def make_happy_coat_frame(base_canvas: Image.Image, coat: str, lm: dict, frame_idx: int) -> Image.Image:
    base_col = COAT_PALETTES[coat][0]
    arr = np.array(base_canvas)
    is_opaque = arr[:, :, 3] > 200
    eroded = cv2.erode(is_opaque.astype(np.uint8), np.ones((11, 11), np.uint8), iterations=1).astype(bool)
    is_dark = (arr[:, :, 0] < 60) & (arr[:, :, 1] < 60) & (arr[:, :, 2] < 60)
    yy, xx = np.ogrid[:CANVAS, :CANVAS]

    for ex, ey in (lm["le"], lm["re"]):
        ex_c = int(round(ex + SHIFT_X))
        ey_c = int(round(ey + SHIFT_Y))
        disk = ((xx - ex_c) ** 2 + (yy - ey_c) ** 2) <= 11 ** 2
        arr[disk & is_dark & eroded, :3] = base_col
    canvas = Image.fromarray(arr, "RGBA")

    layer = Image.new("RGBA", (CANVAS * GIF_SS, CANVAS * GIF_SS), (0, 0, 0, 0))
    d = ImageDraw.Draw(layer)
    deg = lm["crown"][2]
    yaw = lm["sg"][5]

    cheek_col = (255, 130, 150, 255) if coat == "black" else (255, 145, 118, 255)
    for bx, by in lm["blush"]:
        px, py = (bx + SHIFT_X) * GIF_SS, (by + SHIFT_Y) * GIF_SS
        rw, rh = 14 * GIF_SS, 8.5 * GIF_SS
        pts = [(px + rw * math.cos(a), py + rh * math.sin(a))
               for a in np.linspace(0, math.tau, 24, endpoint=False)]
        d.polygon(rot_pts(pts, px, py, deg), fill=cheek_col)

    eye_col = (255, 245, 224, 255) if coat == "black" else (18, 18, 18, 255)
    eye_list = [lm["le"]] if yaw > 0.5 else [lm["le"], lm["re"]]
    for ex, ey in eye_list:
        px, py = (ex + SHIFT_X) * GIF_SS, (ey + SHIFT_Y) * GIF_SS
        ew, eh = 13 * GIF_SS, 9 * GIF_SS
        arc_pts = [
            (px + (-1.0 + 2.0 * k / 12.0) * ew, py - eh * (1.0 - (-1.0 + 2.0 * k / 12.0) ** 2) + 3 * GIF_SS)
            for k in range(13)
        ]
        arc_pts = rot_pts(arc_pts, px, py, deg)
        stroke_polyline(d, arc_pts, 7.5 * GIF_SS, eye_col)

    hx, hy, hdeg, _ = lm["crown"]
    hx = (hx + SHIFT_X) * GIF_SS
    hy = (hy + SHIFT_Y) * GIF_SS
    phase = frame_idx * math.tau / 12.0
    bob_c = math.sin(phase) * 7 * GIF_SS
    bob_s = math.sin(phase - 1.2) * 6 * GIF_SS
    heart_col = (255, 92, 138, 255)
    for dx_h, dy_h, sz, rdeg in (
        (-44 * GIF_SS, -20 * GIF_SS + bob_s, 17 * GIF_SS, hdeg - 16),
        (0 * GIF_SS, -40 * GIF_SS + bob_c, 22 * GIF_SS, hdeg),
        (44 * GIF_SS, -20 * GIF_SS + bob_s, 17 * GIF_SS, hdeg + 16),
    ):
        cx_h, cy_h = rot_pts([(hx + dx_h, hy + dy_h)], hx, hy, hdeg * 0.5)[0]
        draw_heart(d, cx_h, cy_h, sz, rdeg, heart_col)

    layer = layer.resize((CANVAS, CANVAS), Image.Resampling.LANCZOS)
    return Image.alpha_composite(canvas, layer)


def make_gif_acc_canvas():
    img = Image.new("RGBA", (CANVAS * GIF_SS, CANVAS * GIF_SS), (0, 0, 0, 0))
    return img, ImageDraw.Draw(img)


def finish_gif_acc(img: Image.Image) -> Image.Image:
    arr = premul_downscale_rgba(img, (CANVAS, CANVAS))
    return Image.fromarray(arr, "RGBA")


def measure_skull_dome(rgb: np.ndarray, lm: dict):
    """Measure exact top-of-head dome (cx, y_top, width) from raw 498x498 frame pixels."""
    _, body_mask, beak_mask, _, _, outline_mask = segment_frame(rgb)
    nx1, ny1, nx2, ny2, _ = lm["neck"]
    head_fg = (body_mask | outline_mask | beak_mask).copy()
    head_fg[int(min(ny1, ny2) - 10) :, :] = False
    num, labels, stats, _ = cv2.connectedComponentsWithStats(head_fg.astype(np.uint8))
    emx = 0.5 * (lm["le"][0] + lm["re"][0])
    best_lbl, best_area = 0, 0
    for lbl in range(1, num):
        cx = stats[lbl, cv2.CC_STAT_LEFT] + stats[lbl, cv2.CC_STAT_WIDTH] / 2.0
        if abs(cx - emx) < 95 and stats[lbl, cv2.CC_STAT_AREA] > best_area:
            best_area = stats[lbl, cv2.CC_STAT_AREA]
            best_lbl = lbl
    skull = (labels == best_lbl) & (~beak_mask)
    ys, _ = np.where(skull)
    y_top = int(ys.min())
    # Exact band corresponding to [skull_top + 10, skull_top + 28] in 300x300 coordinates (1.8x)
    band = skull[y_top + 18 : y_top + 50, :]
    _, bxs = np.where(band)
    dome_l, dome_r = int(bxs.min()), int(bxs.max())
    dome_cx = 0.5 * (dome_l + dome_r)
    dome_w = dome_r - dome_l
    return dome_cx, float(y_top), float(dome_w)


def make_quack_coat_frame(
    rgb: np.ndarray, base_canvas: Image.Image, coat: str, lm: dict, frame_idx: int
) -> Image.Image:
    """Create open-mouth 'GA!' 540x540 animated frame preserving head motion & perspective."""
    main_col, _, beak_top, beak_bot = COAT_PALETTES[coat]
    _, body_mask, beak_mask, _, _, outline_mask = segment_frame(rgb)
    bys, bxs = np.where(beak_mask)
    bx0, bx1, by0, by1 = int(bxs.min()), int(bxs.max()), int(bys.min()), int(bys.max())
    bcx = 0.5 * (bx0 + bx1)
    bcy = 0.5 * (by0 + by1)
    bw = max(46.0, float(bx1 - bx0))
    bh = max(24.0, float(by1 - by0))

    # Erase closed beak interior cleanly while keeping head silhouette solid
    arr = np.array(base_canvas)
    beak_canvas = np.zeros((CANVAS, CANVAS), dtype=bool)
    h_copy = min(rgb.shape[0], CANVAS - SHIFT_Y)
    w_copy = min(rgb.shape[1], CANVAS - SHIFT_X)
    beak_canvas[SHIFT_Y : SHIFT_Y + h_copy, SHIFT_X : SHIFT_X + w_copy] = beak_mask[:h_copy, :w_copy]
    is_opaque = arr[:, :, 3] > 200
    eroded = cv2.erode(is_opaque.astype(np.uint8), np.ones((15, 15), np.uint8), iterations=1).astype(bool)
    beak_dil = cv2.dilate(beak_canvas.astype(np.uint8), np.ones((15, 15), np.uint8), iterations=1).astype(bool)
    # Paint over old closed beak & its interior outline with coat color; keep outer head border safe
    erase_mask = (beak_canvas | (beak_dil & eroded)) & is_opaque
    arr[erase_mask, :3] = main_col
    canvas = Image.fromarray(arr, "RGBA")

    layer = Image.new("RGBA", (CANVAS * GIF_SS, CANVAS * GIF_SS), (0, 0, 0, 0))
    d = ImageDraw.Draw(layer)
    S = float(GIF_SS)
    ow = 8.4 * S

    cx = (bcx + SHIFT_X) * S
    cy = (bcy + SHIFT_Y) * S
    deg = lm["crown"][2]
    yaw = lm["sg"][5]

    # Slightly exaggerate beak width & vertical gape for unmistakable comedic 'GA!' silhouette
    hw = bw * 0.58 * S
    gape = max(bh * 0.72, 22.0) * S
    # Asymmetric extension toward the direction the duck faces (right when yaw>0, left when yaw<0)
    tip_shift = yaw * 14.0 * S

    # 1. Wide-open crimson mouth interior cavity
    cavity_local = [
        (cx - hw * 0.88 + tip_shift * 0.15, cy - gape * 0.10),
        (cx + tip_shift * 0.55, cy - gape * 0.55),
        (cx + hw * 0.88 + tip_shift * 0.85, cy - gape * 0.08),
        (cx + hw * 0.70 + tip_shift * 0.60, cy + gape * 0.62),
        (cx + tip_shift * 0.35, cy + gape * 0.82),
        (cx - hw * 0.70 + tip_shift * 0.15, cy + gape * 0.58),
    ]
    cavity_pts = rot_pts(cavity_local, cx, cy, deg)
    d.polygon(cavity_pts, fill=(138, 28, 44, 255))

    # Rosy pink tongue nestled in lower half of open mouth
    tongue_local = [
        (cx - hw * 0.48 + tip_shift * 0.25, cy + gape * 0.48),
        (cx - hw * 0.20 + tip_shift * 0.35, cy + gape * 0.16),
        (cx + hw * 0.22 + tip_shift * 0.45, cy + gape * 0.16),
        (cx + hw * 0.48 + tip_shift * 0.50, cy + gape * 0.48),
        (cx + tip_shift * 0.38, cy + gape * 0.74),
    ]
    d.polygon(rot_pts(tongue_local, cx, cy, deg), fill=(244, 114, 132, 255))
    stroke_closed_poly(d, cavity_pts, ow * 0.75)

    # 2. Upper bill lifted high
    up_p0 = (cx - hw * 0.98 + tip_shift * 0.10, cy - gape * 0.14)
    up_p1 = (cx + tip_shift * 0.55, cy - gape * 1.12)
    up_p2 = (cx + hw * 0.98 + tip_shift * 0.95, cy - gape * 0.12)
    up_in1 = (cx + tip_shift * 0.50, cy - gape * 0.46)
    upper_pts = rot_pts(
        quad_bezier(up_p0, up_p1, up_p2, 16) + quad_bezier(up_p2, up_in1, up_p0, 14)[1:],
        cx, cy, deg,
    )
    d.polygon(upper_pts, fill=(*beak_top, 255))
    stroke_closed_poly(d, upper_pts, ow)

    # 3. Lower bill dropped open downward
    lo_p0 = (cx - hw * 0.84 + tip_shift * 0.12, cy + gape * 0.38)
    lo_p1 = (cx + tip_shift * 0.38, cy + gape * 1.14)
    lo_p2 = (cx + hw * 0.84 + tip_shift * 0.72, cy + gape * 0.40)
    lo_in1 = (cx + tip_shift * 0.38, cy + gape * 0.68)
    lower_pts = rot_pts(
        quad_bezier(lo_p0, lo_p1, lo_p2, 16) + quad_bezier(lo_p2, lo_in1, lo_p0, 14)[1:],
        cx, cy, deg,
    )
    d.polygon(lower_pts, fill=(*beak_bot, 255))
    stroke_closed_poly(d, lower_pts, ow)

    # 4. Crisp comic 'GA!' sound-burst dashes cleanly OUTSIDE the head silhouette & below glasses
    pulse = 1.0 + 0.12 * math.sin(frame_idx * math.tau / 12.0)
    side = 1.0 if yaw >= 0.0 else -1.0
    # Find the actual horizontal outer edge of the head at beak height so bursts never cross glasses/cheek
    by_mid = int(np.clip(round(bcy), 0, rgb.shape[0] - 1))
    head_row_xs = np.where((body_mask | outline_mask | beak_mask)[max(0, by_mid - 10) : min(rgb.shape[0], by_mid + 11), :].any(axis=0))[0]
    if len(head_row_xs):
        edge_x = float(head_row_xs.max() + 10) if side > 0 else float(head_row_xs.min() - 10)
        bx_start = (edge_x + SHIFT_X) * S
    else:
        bx_start = cx + side * (hw * 1.28) + tip_shift * 0.85
    burst_cy = cy + 10.0 * S
    for dy_rel, ang_off, length in ((-14.0, -22.0, 17.0), (2.0, 0.0, 21.0), (18.0, 22.0, 17.0)):
        rad = math.radians(ang_off)
        p0 = (bx_start, burst_cy + dy_rel * S)
        p1 = (
            bx_start + side * math.cos(rad) * length * pulse * S,
            burst_cy + dy_rel * S + math.sin(rad) * length * pulse * S,
        )
        pts = rot_pts([p0, p1], bx_start, burst_cy, deg * 0.4)
        stroke_polyline(d, pts, 9.0 * S, (*COL_OUTLINE, 255))
        stroke_polyline(d, pts, 4.0 * S, (255, 196, 56, 255))

    layer = finish_gif_acc(layer)
    return Image.alpha_composite(canvas, layer)


def build_animated_layers():
    OUT_GIF_DIR.mkdir(parents=True, exist_ok=True)
    MOBILE_SHEET_DIR.mkdir(parents=True, exist_ok=True)

    gif = Image.open(SRC_GIF)
    raw_frames = [np.array(fr.convert("RGB")) for fr in ImageSequence.Iterator(gif)]
    assert len(raw_frames) == 12, f"Expected 12 frames in {SRC_GIF}, got {len(raw_frames)}"

    # Measure exact skull dome center & top edge on all 12 frames so headwear never slides
    skull_domes = [measure_skull_dome(raw_frames[i], LANDMARKS[i]) for i in range(12)]

    layers = {}
    for coat in ("yellow", "white", "black"):
        base = [make_base_duck_frame(rgb, coat) for rgb in raw_frames]
        layers[f"coat_{coat}"] = base
        layers[f"coat_{coat}_happy"] = [
            make_happy_coat_frame(base[i], coat, LANDMARKS[i], i) for i in range(12)
        ]
        layers[f"coat_{coat}_quack"] = [
            make_quack_coat_frame(raw_frames[i], base[i], coat, LANDMARKS[i], i) for i in range(12)
        ]

    S = float(GIF_SS)
    ow = 9.5 * S

    def _neck_pts(lm):
        x1, y1, x2, y2, sag = lm["neck"]
        p0 = ((x1 + SHIFT_X) * S, (y1 + SHIFT_Y) * S)
        p2 = ((x2 + SHIFT_X) * S, (y2 + SHIFT_Y) * S)
        p1 = ((p0[0] + p2[0]) / 2.0, (p0[1] + p2[1]) / 2.0 + sag * S)
        return p0, p1, p2

    # Headwear layers (beanie locked directly to exact per-frame skull dome top-center!)
    for key in ("head_crown", "head_beanie", "head_sprout", "head_halo"):
        frames = []
        for i, lm in enumerate(LANDMARKS):
            img, d = make_gif_acc_canvas()
            cx, cy, deg, sc = lm["crown"]
            dome_cx, y_top, dome_w = skull_domes[i]
            cx_s = (cx + SHIFT_X) * S
            cy_s = (cy + SHIFT_Y) * S
            phase = i * math.tau / 12.0
            if key == "head_crown":
                render_crown(d, (dome_cx + SHIFT_X) * S, (y_top + 10.5 + SHIFT_Y) * S, deg * 0.80, sc * S, 10.0 * sc * S)
            elif key == "head_beanie":
                # Lock cuff center exactly onto upper skull dome centerline & constant depth from y_top
                b_deg = deg * 0.58
                b_sc = max(0.90, min(1.00, (dome_w / 116.0) * 0.94))
                b_cx = (dome_cx + SHIFT_X) * S
                b_cy = (y_top + 11.5 + SHIFT_Y) * S
                render_beanie(d, b_cx, b_cy, b_deg, b_sc * S, ow * 0.94, pom_bob=math.sin(phase) * 1.2)
            elif key == "head_sprout":
                render_sprout(d, (dome_cx + SHIFT_X) * S, (y_top + 6.5 + SHIFT_Y) * S, deg * 0.78, sc * 0.98 * S, ow * 0.85, sway=math.sin(phase) * 6.0)
            elif key == "head_halo":
                render_halo(d, (dome_cx + SHIFT_X) * S, (y_top + 9.0 + SHIFT_Y) * S, deg * 0.55, sc * 0.98 * S, ow * 0.78, bob=math.sin(phase) * 5.0)
            frames.append(finish_gif_acc(img))
        layers[key] = frames

    # Facewear layers
    for key in ("face_sunglasses", "face_glasses", "face_pixel_shades", "face_blush"):
        frames = []
        for i, lm in enumerate(LANDMARKS):
            img, d = make_gif_acc_canvas()
            scx, scy, deg, total_w, lens_h, yaw = lm["sg"]
            cx_s = (scx + SHIFT_X) * S
            cy_s = (scy + SHIFT_Y) * S
            if key == "face_sunglasses":
                render_sunglasses(img, d, cx_s, cy_s, deg, total_w, lens_h, yaw, S)
            elif key == "face_glasses":
                render_round_glasses(d, cx_s, cy_s, deg, total_w * 1.04, lens_h, yaw, S)
            elif key == "face_pixel_shades":
                render_pixel_shades(d, cx_s, cy_s, deg, total_w, lens_h, yaw, S)
            elif key == "face_blush":
                cheeks = tuple(((bx + SHIFT_X) * S, (by + SHIFT_Y) * S) for bx, by in lm["blush"])
                render_blush(d, cheeks, lm["crown"][2], 14.0, 8.5, S)
            frames.append(finish_gif_acc(img))
        layers[key] = frames

    # Neckwear layers
    for key in ("neck_scarf", "neck_bowtie", "neck_tie", "neck_bell"):
        frames = []
        for i, lm in enumerate(LANDMARKS):
            img, d = make_gif_acc_canvas()
            p0, p1, p2 = _neck_pts(lm)
            yaw = lm["sg"][5]
            phase = i * math.tau / 12.0
            sway = math.sin(phase) * 6.0 * S
            t_front = 0.56 if yaw > 0.2 else (0.44 if yaw < -0.15 else 0.50)
            if key == "neck_scarf":
                render_scarf(d, p0, p1, p2, 25 * S, ow, S, t_tail=t_front, sway=sway)
            elif key == "neck_bowtie":
                bx, by, bang = bezier_point_and_angle(p0, p1, p2, t_front)
                render_bowtie(d, bx, by + 6 * S, bang, 0.94 * S, ow * 0.92)
            elif key == "neck_tie":
                tx, ty, tang = bezier_point_and_angle(p0, p1, p2, t_front)
                render_necktie(d, tx, ty + 4 * S, tang * 0.4, 0.92 * S, ow * 0.88, sway=sway)
            elif key == "neck_bell":
                render_bell_collar(d, p0, p1, p2, 16 * S, ow * 0.88, 0.96 * S, t_bell=t_front, sway=sway)
            frames.append(finish_gif_acc(img))
        layers[key] = frames

    for name, frames in layers.items():
        gif_path = OUT_GIF_DIR / f"{name}.gif"
        sheet_path = MOBILE_SHEET_DIR / f"{name}_sheet.png"
        save_gif_and_sheet(frames, gif_path, sheet_path, duration=50)
        print(f"Saved {name}: gif={gif_path.stat().st_size:,}B, sheet={sheet_path.stat().st_size:,}B")


# ---------------------------------------------------------------------------
# PWA icons & audio assets
# ---------------------------------------------------------------------------

def _write_mono_wav16(path: Path, samples: np.ndarray, sr: int = 44100):
    pcm = np.int16(np.clip(samples, -0.9999, 0.9999) * 32767.0)
    with wave.open(str(path), "wb") as wf:
        wf.setnchannels(1)
        wf.setsampwidth(2)
        wf.setframerate(sr)
        wf.writeframes(pcm.tobytes())


def _smooth_step(x, edge0, edge1):
    q = np.clip((x - edge0) / max(edge1 - edge0, 1e-6), 0.0, 1.0)
    return q * q * (3.0 - 2.0 * q)


def _time_varying_resonator(x: np.ndarray, freqs: np.ndarray, qs: np.ndarray, sr: int) -> np.ndarray:
    """Two-pole time-varying formant resonator for realistic opening/closing duck bill sweep."""
    y = np.zeros_like(x, dtype=np.float64)
    y1 = 0.0
    y2 = 0.0
    two_pi_inv_sr = 2.0 * math.pi / sr
    for n in range(len(x)):
        f = freqs[n]
        q = qs[n]
        bw = f / max(q, 0.5)
        r = math.exp(-math.pi * bw / sr)
        a1 = -2.0 * r * math.cos(two_pi_inv_sr * f)
        a2 = r * r
        g = (1.0 - r) * 1.35
        yn = g * x[n] - a1 * y1 - a2 * y2
        y[n] = yn
        y2 = y1
        y1 = yn
    return y


def build_sfx_assets():
    """Synthesize blunt comical single 'GA!' quack.wav and crisp rising pomodoro_start.wav."""
    sr = 44100
    rng = np.random.default_rng(20261230)

    # 1. quack.wav — single, short, deadpan, comical '噶!' (~0.195s total)
    # Uses glottal pulse train + duck vocal rattle + time-varying nasal bill-opening formants!
    dur_q = 0.195
    n_q = int(round(sr * dur_q))
    u = np.arange(n_q, dtype=np.float64) / sr
    # Comical flat-drop mallard/rubber-duck pitch: pops quickly to ~345Hz, drops blunt to ~230Hz
    f0 = (
        285.0
        + 68.0 * _smooth_step(u, 0.002, 0.022)
        - 125.0 * _smooth_step(u, 0.032, 0.155)
    )
    phase = np.cumsum(2.0 * math.pi * f0 / sr)
    # Reedy, brassy duck glottal pulse (sharp harmonic-rich waveform + raspy duck rattle)
    saw = signal.sawtooth(phase, 0.08)
    rattle = 1.0 + 0.24 * np.sin(2.0 * math.pi * 58.0 * u)
    breath = signal.sosfilt(
        signal.butter(2, [700, 3400], btype="bandpass", fs=sr, output="sos"),
        rng.normal(size=n_q),
    )
    glottal = (saw * rattle + 0.18 * breath)
    # Time-varying nasal 'G-AA-k' bill-opening formant sweep:
    # Opening fast (0..38ms) -> wide 'A' -> closing blunt (45..160ms)
    open_curve = _smooth_step(u, 0.003, 0.034) * (1.0 - 0.62 * _smooth_step(u, 0.055, 0.160))
    f1_track = 620.0 + 460.0 * open_curve      # 620 -> 1080 -> 795 Hz (open nasal 'a')
    f2_track = 1320.0 + 980.0 * open_curve     # 1320 -> 2300 -> 1690 Hz (unmistakable duck honk!)
    f3_track = 2450.0 + 650.0 * open_curve     # 2450 -> 3100 -> 2700 Hz (reedy bill bite)
    r1 = _time_varying_resonator(glottal, f1_track, np.full(n_q, 4.2), sr)
    r2 = _time_varying_resonator(glottal, f2_track, np.full(n_q, 5.5), sr)
    r3 = _time_varying_resonator(glottal, f3_track, np.full(n_q, 6.0), sr)

    # Short crisp 'G-' plosive transient in first 14ms
    snap = signal.sosfilt(
        signal.butter(2, [900, 2900], btype="bandpass", fs=sr, output="sos"),
        rng.normal(size=n_q),
    ) * _smooth_step(u, 0.0, 0.0025) * np.exp(-u / 0.008)

    # Punchy blunt envelope: rapid 8ms attack, solid deadpan body, abrupt dry cutoff at ~165ms
    env_q = _smooth_step(u, 0.002, 0.010) * (1.0 - _smooth_step(u, 0.138, 0.172))
    quack = (0.95 * r1 + 1.25 * r2 + 0.45 * r3) * env_q + 0.28 * snap
    # Gentle warm saturation for deadpan comedic punch, normalized to -7.0 dBFS peak
    quack = np.tanh(1.5 * quack / max(1e-6, np.max(np.abs(quack))))
    quack = quack / max(1e-6, np.max(np.abs(quack))) * (10.0 ** (-7.0 / 20.0))
    _write_mono_wav16(CODE_ASSETS / "quack.wav", quack, sr)

    # 2. pomodoro_start.wav — crisp rising two-note focus-start bell (E5 -> A5, ~0.48s)
    dur_p = 0.48
    n_p = int(round(sr * dur_p))
    tp = np.arange(n_p, dtype=np.float64) / sr
    pomo = np.zeros(n_p, dtype=np.float64)

    def _add_bell(start_s: float, freq: float, amp: float, decay: float):
        s0 = int(round(start_s * sr))
        if s0 >= n_p:
            return
        ut = np.arange(n_p - s0, dtype=np.float64) / sr
        tone = (
            1.00 * np.sin(2.0 * math.pi * freq * ut) * np.exp(-ut / decay)
            + 0.34 * np.sin(2.0 * math.pi * (freq * 2.0) * ut) * np.exp(-ut / (decay * 0.48))
            + 0.12 * np.sin(2.0 * math.pi * (freq * 3.01) * ut) * np.exp(-ut / (decay * 0.25))
        )
        tone *= _smooth_step(ut, 0.0, 0.005)
        pomo[s0:] += amp * tone

    # Soft wooden timer click at t=0 + bright ascending fifth-like fourth (E5 -> A5)
    tick_n = signal.sosfilt(
        signal.butter(2, [1400, 4200], btype="bandpass", fs=sr, output="sos"),
        rng.normal(size=n_p),
    )
    pomo += 0.18 * tick_n * _smooth_step(tp, 0.0, 0.0015) * np.exp(-tp / 0.008)
    _add_bell(0.015, 659.25, 0.72, 0.14)  # E5
    _add_bell(0.115, 880.00, 0.92, 0.21)  # A5
    # Clean fade-out last 25ms
    pomo *= 1.0 - _smooth_step(tp, dur_p - 0.025, dur_p)
    pomo = pomo / max(1e-6, np.max(np.abs(pomo))) * (10.0 ** (-10.5 / 20.0))
    _write_mono_wav16(CODE_ASSETS / "pomodoro_start.wav", pomo, sr)
    print("Saved SFX: quack.wav, pomodoro_start.wav")


def build_pwa_icons_and_audio():
    MOBILE_ASSETS.mkdir(parents=True, exist_ok=True)
    classic = Image.open(CODE_ASSETS / "duck_classic.png").convert("RGBA")

    for size in (192, 512):
        ss = 2
        big = size * ss
        canvas = Image.new("RGBA", (big, big), (0, 0, 0, 0))
        d = ImageDraw.Draw(canvas)
        pad = int(big * 0.02)
        radius = int(big * 0.22)
        d.rounded_rectangle(
            [pad, pad, big - pad, big - pad],
            radius=radius,
            fill=(255, 253, 245, 255),
            outline=(245, 226, 178, 255),
            width=max(2, int(big * 0.016)),
        )
        duck_size = int(big * 0.82)
        duck_resized = classic.resize((duck_size, duck_size), Image.Resampling.LANCZOS)
        off = (big - duck_size) // 2
        canvas.alpha_composite(duck_resized, (off, off + int(big * 0.02)))
        out = canvas.resize((size, size), Image.Resampling.LANCZOS)
        out_path = MOBILE_ASSETS / f"icon-{size}.png"
        out.save(out_path, "PNG")
        print(f"Saved {out_path.name} ({out_path.stat().st_size:,}B)")

    build_sfx_assets()
    for wav in ("chime.wav", "chime_done.wav", "quack.wav", "pomodoro_start.wav"):
        shutil.copy2(CODE_ASSETS / wav, MOBILE_ASSETS / wav)


# ---------------------------------------------------------------------------
# Composite visual QA sheet
# ---------------------------------------------------------------------------

def composite_combo_png(coat: str, head: str, face: str, neck: str, happy: bool = False) -> Image.Image:
    base_name = f"coat_{coat}_happy" if happy else f"coat_{coat}"
    comp = Image.open(OUT_PNG_DIR / f"{base_name}.png").convert("RGBA")
    for slot_prefix, val in (("neck", neck), ("face", face), ("head", head)):
        if val != "none":
            layer = Image.open(OUT_PNG_DIR / f"{slot_prefix}_{val}.png").convert("RGBA")
            comp = Image.alpha_composite(comp, layer)
    return comp


def composite_combo_gif_frame(coat: str, head: str, face: str, neck: str, frame_idx: int, happy: bool = False) -> Image.Image:
    base_name = f"coat_{coat}_happy" if happy else f"coat_{coat}"

    def _get_gif_frame(layer_name):
        with Image.open(OUT_GIF_DIR / f"{layer_name}.gif") as g:
            g.seek(frame_idx)
            return g.convert("RGBA")

    comp = _get_gif_frame(base_name)
    for slot_prefix, val in (("neck", neck), ("face", face), ("head", head)):
        if val != "none":
            comp = Image.alpha_composite(comp, _get_gif_frame(f"{slot_prefix}_{val}"))
    return comp


def build_qa_sheet():
    combos = [
        ("yellow", "crown", "sunglasses", "scarf", False, "Classic mix"),
        ("white", "beanie", "glasses", "bowtie", False, "White scholar"),
        ("black", "halo", "pixel_shades", "tie", False, "Night hacker"),
        ("yellow", "sprout", "blush", "bell", False, "Spring bell"),
        ("white", "sprout", "glasses", "scarf", True, "White happy"),
        ("black", "crown", "blush", "bell", True, "Black happy"),
    ]
    cell = 172
    label_h = 18
    row_h = cell + label_h
    cols = 4  # PNG, GIF F0, GIF F5, GIF F8
    rows = len(combos)
    header_h = 28
    # Side-by-side: Light bg on left half, Dark bg on right half
    half_w = cols * cell
    sheet = Image.new("RGBA", (half_w * 2, header_h + rows * row_h), (240, 242, 246, 255))
    d = ImageDraw.Draw(sheet)

    for r, (coat, head, face, neck, happy, label) in enumerate(combos):
        y0 = header_h + r * row_h
        frames = [
            composite_combo_png(coat, head, face, neck, happy),
            composite_combo_gif_frame(coat, head, face, neck, 0, happy),
            composite_combo_gif_frame(coat, head, face, neck, 5, happy),
            composite_combo_gif_frame(coat, head, face, neck, 8, happy),
        ]
        for side_idx, (bg_col, txt_col) in enumerate((
            ((250, 250, 252, 255), (60, 68, 86, 255)),
            ((28, 32, 46, 255), (205, 214, 232, 255)),
        )):
            x_base = side_idx * half_w
            d.rectangle([x_base, y0, x_base + half_w - 1, y0 + row_h - 1], fill=bg_col)
            d.text((x_base + 8, y0 + 4), label, fill=txt_col)
            for c, fr in enumerate(frames):
                x0 = x_base + c * cell
                thumb = fr.resize((cell - 12, cell - 12), Image.Resampling.LANCZOS)
                sheet.alpha_composite(thumb, (x0 + 6, y0 + label_h + 6))

    for side_idx, bg_label in enumerate(("LIGHT BG: PNG | GIF F0 | GIF F5 | GIF F8", "DARK BG: PNG | GIF F0 | GIF F5 | GIF F8")):
        d.text((side_idx * half_w + 10, 8), bg_label, fill=(30, 34, 46, 255))

    QA_SHEET_PATH.parent.mkdir(parents=True, exist_ok=True)
    sheet.convert("RGB").save(QA_SHEET_PATH, "PNG")
    print(f"Saved QA sheet: {QA_SHEET_PATH}")


def main():
    build_static_png_layers()
    build_animated_layers()
    build_pwa_icons_and_audio()
    build_qa_sheet()


if __name__ == "__main__":
    main()
