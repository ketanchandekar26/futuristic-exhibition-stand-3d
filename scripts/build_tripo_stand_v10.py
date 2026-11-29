import bpy
import bmesh
import math
import os
import numpy as np
from mathutils import Vector, Euler, Matrix

# ==============================================================================
# TEXTURE SYNTHESIS ENGINE (HIGH-RES CRISP UI & WATERFALL TEXTURES VIA NUMPY)
# ==============================================================================

def _draw_line(img, x0, y0, x1, y1, color, thickness=1):
    """Vectorized fast anti-aliased line rasterizer on float32 RGBA numpy image (H, W, 4)."""
    H, W, _ = img.shape
    steps = int(max(abs(x1 - x0), abs(y1 - y0)) * 2 + 2)
    t = np.linspace(0.0, 1.0, steps)
    xs = np.round(x0 + (x1 - x0) * t).astype(np.int32)
    ys = np.round(y0 + (y1 - y0) * t).astype(np.int32)
    r = max(0, thickness // 2)
    for dx in range(-r, r + 1):
        for dy in range(-r, r + 1):
            xx = np.clip(xs + dx, 0, W - 1)
            yy = np.clip(ys + dy, 0, H - 1)
            img[yy, xx] = color


def _draw_rect_outline(img, x0, y0, x1, y1, color, thickness=2):
    _draw_line(img, x0, y0, x1, y0, color, thickness)
    _draw_line(img, x0, y1, x1, y1, color, thickness)
    _draw_line(img, x0, y0, x0, y1, color, thickness)
    _draw_line(img, x1, y0, x1, y1, color, thickness)


def _draw_circle_ring(img, cx, cy, rad, color, thick=1.8, angle_start=0.0, angle_end=2*math.pi):
    H, W, _ = img.shape
    yy, xx = np.mgrid[0:H, 0:W]
    dx = xx - cx
    dy = yy - cy
    dist = np.sqrt(dx * dx + dy * dy)
    ang = (np.arctan2(dy, dx) + 2 * math.pi) % (2 * math.pi)
    mask = np.abs(dist - rad) <= thick * 0.5
    if abs(angle_end - angle_start) < 2 * math.pi - 0.01:
        a0 = angle_start % (2 * math.pi)
        a1 = angle_end % (2 * math.pi)
        if a0 < a1:
            mask &= (ang >= a0) & (ang <= a1)
        else:
            mask &= (ang >= a0) | (ang <= a1)
    img[mask] = color


def _draw_disc(img, cx, cy, rad, color):
    H, W, _ = img.shape
    yy, xx = np.mgrid[0:H, 0:W]
    mask = (xx - cx) ** 2 + (yy - cy) ** 2 <= rad ** 2
    img[mask] = color


def _periodic_noise(h, w, gh, gw, seed):
    rng = np.random.default_rng(seed)
    grid = rng.random((gh, gw), dtype=np.float32)
    gy = np.linspace(0, gh, h, endpoint=False)
    gx = np.linspace(0, gw, w, endpoint=False)
    y0 = np.floor(gy).astype(np.int32) % gh
    y1 = (y0 + 1) % gh
    fy = (gy - np.floor(gy))[:, None]
    fy = fy * fy * (3.0 - 2.0 * fy)
    x0 = np.floor(gx).astype(np.int32) % gw
    x1 = (x0 + 1) % gw
    fx = (gx - np.floor(gx))[None, :]
    fx = fx * fx * (3.0 - 2.0 * fx)
    n00 = grid[y0[:, None], x0[None, :]]
    n10 = grid[y0[:, None], x1[None, :]]
    n01 = grid[y1[:, None], x0[None, :]]
    n11 = grid[y1[:, None], x1[None, :]]
    return (n00 * (1.0 - fx) + n10 * fx) * (1.0 - fy) + (n01 * (1.0 - fx) + n11 * fx) * fy


def _save_and_pack_numpy_image(name, arr_rgba, out_dir):
    H, W, _ = arr_rgba.shape
    img = bpy.data.images.new(name=name, width=W, height=H, alpha=True)
    # Blender expects flat float array bottom-to-top
    flipped = np.flipud(np.clip(arr_rgba, 0.0, 1.0)).astype(np.float32)
    img.pixels.foreach_set(flipped.ravel())
    os.makedirs(out_dir, exist_ok=True)
    fpath = os.path.join(out_dir, f"{name}.png")
    img.filepath_raw = fpath
    img.file_format = 'PNG'
    img.save()
    img.pack()
    return img


def generate_all_ui_textures(tex_dir):
    """Generates crisp procedural digital screens & branding PNGs packed in Blender."""
    imgs = {}

    # 1. Cyber Radar HUD Texture (1024x512)
    W, H = 1024, 512
    rad_img = np.zeros((H, W, 4), dtype=np.float32)
    rad_img[:, :] = [0.008, 0.025, 0.065, 1.0]
    # Subtle coordinate grid
    rad_img[::32, :, :3] = [0.02, 0.09, 0.18]
    rad_img[:, ::32, :3] = [0.02, 0.09, 0.18]

    cx, cy = 330, 256
    # Concentric cyber radar rings
    for r, thk in [(48, 2.0), (92, 1.8), (138, 2.2), (182, 1.8), (218, 3.0)]:
        _draw_circle_ring(rad_img, cx, cy, r, [0.05, 0.78, 0.98, 1.0], thick=thk)
    # Radial sweep sector gradient on radar
    yy, xx = np.mgrid[0:H, 0:W]
    dist_r = np.sqrt((xx - cx) ** 2 + (yy - cy) ** 2)
    ang_r = (np.arctan2(yy - cy, xx - cx) + 2 * math.pi) % (2 * math.pi)
    wedge = (dist_r < 216) & (ang_r > 0.4) & (ang_r < 1.25)
    sweep_i = np.clip((ang_r - 0.4) / 0.85, 0.0, 1.0)
    rad_img[wedge, 1] += 0.35 * sweep_i[wedge]
    rad_img[wedge, 2] += 0.48 * sweep_i[wedge]
    # Axis lines & ticks
    _draw_line(rad_img, cx - 228, cy, cx + 228, cy, [0.06, 0.55, 0.80, 1.0], 1)
    _draw_line(rad_img, cx, cy - 228, cx, cy + 228, [0.06, 0.55, 0.80, 1.0], 1)
    for k in range(12):
        a = k * math.pi / 6.0
        _draw_line(rad_img, cx + math.cos(a) * 206, cy + math.sin(a) * 206, cx + math.cos(a) * 226, cy + math.sin(a) * 226, [0.25, 0.92, 1.0, 1.0], 2)
    # Threat target blips & connecting vectors
    blips = [(240, 165, True), (415, 195, False), (370, 345, True), (255, 330, False), (445, 290, True), (295, 115, False)]
    for i, (bx, by, is_warn) in enumerate(blips):
        col = [1.0, 0.72, 0.18, 1.0] if is_warn else [0.15, 0.95, 1.0, 1.0]
        _draw_disc(rad_img, bx, by, 6.0, col)
        _draw_circle_ring(rad_img, bx, by, 13.0, col, thick=1.8)
        _draw_line(rad_img, cx, cy, bx, by, [0.06, 0.50, 0.75, 1.0], 1)

    # Right-side UI Dashboard Panels
    _draw_rect_outline(rad_img, 600, 36, 988, 175, [0.06, 0.76, 0.96, 1.0], 2)
    _draw_rect_outline(rad_img, 600, 195, 988, 340, [0.06, 0.76, 0.96, 1.0], 2)
    _draw_rect_outline(rad_img, 600, 360, 988, 476, [0.06, 0.76, 0.96, 1.0], 2)
    # Spectrum waveform lines in box 1
    xs_w = np.linspace(615, 975, 240)
    ys_w1 = 105 + 36 * np.sin(xs_w * 0.045) * np.cos(xs_w * 0.013)
    ys_w2 = 110 + 28 * np.cos(xs_w * 0.065)
    for k in range(len(xs_w) - 1):
        _draw_line(rad_img, xs_w[k], ys_w1[k], xs_w[k+1], ys_w1[k+1], [0.12, 0.95, 1.0, 1.0], 2)
        _draw_line(rad_img, xs_w[k], ys_w2[k], xs_w[k+1], ys_w2[k+1], [0.15, 0.95, 0.58, 1.0], 1)
    # Horizontal bar meters in box 2
    for b_i, b_frac in enumerate([0.85, 0.62, 0.92, 0.48, 0.76, 0.88]):
        by0 = 212 + b_i * 20
        rad_img[by0:by0 + 10, 620:965, :3] = [0.03, 0.14, 0.25]
        bw = int(620 + (965 - 620) * b_frac)
        c_bar = [0.95, 0.68, 0.15] if b_i == 2 else [0.05, 0.85, 1.0]
        rad_img[by0:by0 + 10, 620:bw, :3] = c_bar
    # Gauge dials in box 3
    for g_i, (gx, prog, gc) in enumerate([(675, 4.6, [0.08, 0.92, 1.0, 1.0]), (795, 3.8, [0.15, 0.95, 0.62, 1.0]), (915, 5.2, [0.98, 0.72, 0.22, 1.0])]):
        _draw_circle_ring(rad_img, gx, 418, 36, [0.04, 0.16, 0.28, 1.0], thick=6.0)
        _draw_circle_ring(rad_img, gx, 418, 36, gc, thick=6.0, angle_start=-1.57, angle_end=-1.57 + prog)

    # Outer screen border & corner brackets
    _draw_rect_outline(rad_img, 14, 14, W - 15, H - 15, [0.05, 0.65, 0.90, 1.0], 2)
    imgs["Tex_Screen_CyberRadar"] = _save_and_pack_numpy_image("Tex_Screen_CyberRadar", rad_img, tex_dir)

    # 2. SCADA / OT Command Center Multi-Pane Texture (1024x512)
    sc_img = np.zeros((H, W, 4), dtype=np.float32)
    sc_img[:, :] = [0.006, 0.018, 0.048, 1.0]
    sc_img[::28, :, :3] = [0.016, 0.06, 0.12]
    sc_img[:, ::28, :3] = [0.016, 0.06, 0.12]
    # Header bar
    sc_img[14:42, 18:W-18, :3] = [0.02, 0.16, 0.30]
    _draw_rect_outline(sc_img, 18, 14, W - 18, 42, [0.05, 0.80, 1.0, 1.0], 2)
    for h_i in range(6):
        sc_img[22:34, 34 + h_i * 150:145 + h_i * 150, :3] = [0.15, 0.92, 1.0] if h_i != 4 else [0.98, 0.72, 0.18]
    # 3 Main Columns
    _draw_rect_outline(sc_img, 18, 56, 336, 492, [0.05, 0.72, 0.95, 1.0], 2)
    _draw_rect_outline(sc_img, 352, 56, 686, 492, [0.05, 0.72, 0.95, 1.0], 2)
    _draw_rect_outline(sc_img, 702, 56, 1006, 492, [0.05, 0.72, 0.95, 1.0], 2)
    # Left Col: Network Topology Grid
    nodes = [(95, 145), (185, 115), (275, 155), (85, 255), (178, 240), (268, 275), (110, 385), (205, 365), (285, 410), (175, 445)]
    edges = [(0,1),(1,2),(0,3),(1,4),(2,5),(3,4),(4,5),(3,6),(4,7),(5,8),(6,7),(7,8),(6,9),(7,9),(8,9)]
    for u, v in edges:
        _draw_line(sc_img, nodes[u][0], nodes[u][1], nodes[v][0], nodes[v][1], [0.04, 0.62, 0.88, 1.0], 2)
    for idx, (nx, ny) in enumerate(nodes):
        nc = [0.98, 0.72, 0.20, 1.0] if idx in (4, 8) else [0.15, 0.95, 1.0, 1.0]
        _draw_disc(sc_img, nx, ny, 9.0, nc)
        _draw_circle_ring(sc_img, nx, ny, 15.0, nc, thick=1.6)
    # Center Col Top: 3 Ring Gauges + Middle Waveforms + Bottom Stacked Bar Graph
    for gx, pr, gc in [(420, 4.9, [0.08, 0.90, 1.0, 1.0]), (520, 3.6, [0.15, 0.95, 0.62, 1.0]), (620, 5.4, [0.98, 0.75, 0.20, 1.0])]:
        _draw_circle_ring(sc_img, gx, 128, 38, [0.03, 0.14, 0.25, 1.0], thick=7.0)
        _draw_circle_ring(sc_img, gx, 128, 38, gc, thick=7.0, angle_start=-1.57, angle_end=-1.57 + pr)
    xs_c = np.linspace(366, 672, 180)
    ys_c1 = 265 + 42 * np.sin(xs_c * 0.055)
    ys_c2 = 272 + 30 * np.cos(xs_c * 0.085)
    for k in range(len(xs_c) - 1):
        _draw_line(sc_img, xs_c[k], ys_c1[k], xs_c[k+1], ys_c1[k+1], [0.10, 0.92, 1.0, 1.0], 2)
        _draw_line(sc_img, xs_c[k], ys_c2[k], xs_c[k+1], ys_c2[k+1], [0.20, 0.95, 0.60, 1.0], 2)
    for hb_i in range(12):
        bh = int(28 + 95 * abs(math.sin(hb_i * 0.8 + 0.4)))
        x_b0 = 370 + hb_i * 25
        sc_img[475 - bh:475, x_b0:x_b0 + 16, :3] = [0.05, 0.82, 1.0] if hb_i % 4 != 2 else [0.18, 0.95, 0.68]
    # Right Col: Log telemetry rows & Threat status matrix
    for row in range(16):
        ry = 76 + row * 25
        rw = int(120 + 150 * abs(math.cos(row * 1.1)))
        rc = [0.96, 0.68, 0.18] if row in (3, 11) else ([0.20, 0.95, 0.62] if row % 4 == 0 else [0.10, 0.78, 0.98])
        sc_img[ry:ry + 9, 720:720 + rw, :3] = rc
        sc_img[ry:ry + 9, 720 + rw + 10:720 + rw + 36, :3] = [0.75, 0.92, 1.0]
    imgs["Tex_Screen_SCADA_Telemetry"] = _save_and_pack_numpy_image("Tex_Screen_SCADA_Telemetry", sc_img, tex_dir)

    # 3. Translucent Holographic Glass HUD Overlay (1024x512 widescreen upper-pane HUD matching ref)
    HW, HH = 1024, 512
    holo = np.zeros((HH, HW, 4), dtype=np.float32)
    holo[:, :] = [0.008, 0.06, 0.12, 0.58]
    _draw_rect_outline(holo, 10, 10, HW - 11, HH - 11, [0.10, 0.90, 1.0, 0.98], 4)
    # Left radial holographic emitter rings
    for r_g, thk_g in [(42, 3.0), (88, 3.2), (138, 3.8), (178, 2.5)]:
        _draw_circle_ring(holo, 270, 256, r_g, [0.16, 0.95, 1.0, 0.98], thick=thk_g)
    _draw_disc(holo, 270, 256, 18.0, [0.55, 0.98, 1.0, 0.98])
    _draw_line(holo, 80, 256, 460, 256, [0.08, 0.88, 1.0, 0.85], 2)
    _draw_line(holo, 270, 66, 270, 446, [0.08, 0.88, 1.0, 0.85], 2)
    # Right telemetry graphs & crisp metric bars
    _draw_rect_outline(holo, 505, 42, 974, 215, [0.08, 0.80, 1.0, 0.80], 2)
    hx_w = np.linspace(525, 954, 160)
    hy_w = 128 + 38 * np.sin(hx_w * 0.048) * np.cos(hx_w * 0.015)
    for k in range(len(hx_w) - 1):
        _draw_line(holo, hx_w[k], hy_w[k], hx_w[k + 1], hy_w[k + 1], [0.20, 0.96, 1.0, 0.98], 4)
    for b_i, frac in enumerate([0.84, 0.95, 0.62, 0.88, 0.74]):
        by0 = 252 + b_i * 44
        holo[by0:by0 + 20, 510:970] = [0.01, 0.20, 0.34, 0.48]
        bc = [0.98, 0.72, 0.18, 0.98] if b_i == 2 else [0.12, 0.94, 1.0, 0.98]
        holo[by0:by0 + 20, 510:510 + int(455 * frac)] = bc
    imgs["Tex_Screen_Holo_Overlay"] = _save_and_pack_numpy_image("Tex_Screen_Holo_Overlay", holo, tex_dir)

    # 4. Seamless 360-Degree Cascading Digital Waterfall LED Wall (1024x512 high-contrast vertical streaks)
    yy_f, xx_f = np.mgrid[0:H, 0:W].astype(np.float32)
    u = xx_f / float(W)
    v = yy_f / float(H)
    # High-aspect vertical falling light streaks + deep midnight navy voids (matching Image 1)
    n1 = _periodic_noise(H, W, 3, 28, 11)
    n2 = _periodic_noise(H, W, 6, 72, 23)
    n3 = _periodic_noise(H, W, 14, 160, 37)
    n4 = _periodic_noise(H, W, 32, 256, 53)
    stream = 0.40 * n1 + 0.30 * n2 + 0.20 * n3 + 0.10 * n4
    column_envelope = (0.5 + 0.5 * np.sin(2.0 * math.pi * u * 6.0 + n1 * 4.5)) ** 1.35
    column_core = (0.35 + 0.65 * column_envelope) * np.clip((stream - 0.34) * 1.95, 0.0, 1.0)
    fine_rain = np.clip(_periodic_noise(H, W, 48, 320, 79) - 0.66, 0.0, 1.0) * 3.4
    intensity = np.clip((column_core ** 1.35) * 0.96 + fine_rain * (0.25 + 0.75 * column_envelope) * 0.48, 0.0, 1.0)

    wf = np.zeros((H, W, 4), dtype=np.float32)
    wf[:, :, 0] = np.clip((intensity - 0.52) * 1.65, 0.0, 0.90)
    wf[:, :, 1] = 0.012 + 0.90 * (intensity ** 1.18)
    wf[:, :, 2] = 0.032 + 0.96 * (intensity ** 0.75)
    wf[:, :, 3] = 1.0
    imgs["Tex_Core_Waterfall_LED"] = _save_and_pack_numpy_image("Tex_Core_Waterfall_LED", wf, tex_dir)

    # 5. Futuristic Brand Signage Panel (512x128)
    BW, BH = 512, 128
    br_img = np.zeros((BH, BW, 4), dtype=np.float32)
    br_img[:, :] = [0.015, 0.022, 0.042, 1.0]
    _draw_rect_outline(br_img, 4, 4, BW - 5, BH - 5, [0.78, 0.64, 0.42, 1.0], 3)
    for rr in [16, 28, 40]:
        _draw_circle_ring(br_img, 76, 64, rr, [0.05, 0.85, 1.0, 1.0], thick=2.6)
    _draw_disc(br_img, 76, 64, 7.0, [0.45, 0.96, 1.0, 1.0])
    # Geometric tech wordmark bars
    br_img[42:58, 145:465, :3] = [0.85, 0.94, 0.98]
    br_img[68:78, 145:375, :3] = [0.06, 0.82, 0.98]
    br_img[68:78, 390:465, :3] = [0.82, 0.68, 0.44]
    imgs["Tex_Brand_Signage"] = _save_and_pack_numpy_image("Tex_Brand_Signage", br_img, tex_dir)

    # 6. Executive Threat Brief & Global Network Map Screen (1024x512)
    ex_img = np.zeros((H, W, 4), dtype=np.float32)
    ex_img[:, :] = [0.008, 0.020, 0.048, 1.0]
    ex_img[::32, :, :3] = [0.02, 0.08, 0.16]
    ex_img[:, ::32, :3] = [0.02, 0.08, 0.16]
    # Header Bar
    ex_img[14:44, 18:W - 18, :3] = [0.02, 0.14, 0.28]
    _draw_rect_outline(ex_img, 18, 14, W - 18, 44, [0.10, 0.78, 0.98, 1.0], 2)
    for hx_i, (hx0, hcol) in enumerate([(36, [0.20, 0.96, 0.72]), (220, [0.10, 0.86, 1.0]), (410, [0.98, 0.72, 0.20]), (620, [0.10, 0.86, 1.0])]):
        ex_img[23:35, hx0:hx0 + 135, :3] = hcol
    # Left Global Defense Map Pane
    _draw_rect_outline(ex_img, 24, 60, 620, 340, [0.08, 0.72, 0.96, 1.0], 2)
    continent_blocks = [(70, 120, 175, 210), (145, 225, 225, 310), (295, 110, 440, 195), (335, 200, 425, 295), (455, 125, 575, 225), (495, 250, 580, 310)]
    for x0, y0, x1, y1 in continent_blocks:
        ex_img[y0:y1:6, x0:x1:6, :3] = [0.06, 0.42, 0.65]
        _draw_rect_outline(ex_img, x0, y0, x1, y1, [0.06, 0.55, 0.82, 1.0], 1)
    hubs = [(130, 165, False), (355, 155, True), (385, 235, False), (520, 175, True), (540, 275, False), (185, 260, False)]
    for a_i, b_i in [(0, 1), (1, 2), (1, 3), (3, 4), (0, 5), (2, 5)]:
        _draw_line(ex_img, hubs[a_i][0], hubs[a_i][1], hubs[b_i][0], hubs[b_i][1], [0.10, 0.82, 1.0, 1.0], 2)
    for hx_p, hy_p, is_w in hubs:
        hc = [0.98, 0.72, 0.20, 1.0] if is_w else [0.18, 0.96, 1.0, 1.0]
        _draw_disc(ex_img, hx_p, hy_p, 7.0, hc)
        _draw_circle_ring(ex_img, hx_p, hy_p, 15.0, hc, thick=2.0)
    # Bottom Left KPI Ribbon
    _draw_rect_outline(ex_img, 24, 356, 620, 492, [0.08, 0.72, 0.96, 1.0], 2)
    for k_i, (kx, kcol, kprog) in enumerate([(105, [0.10, 0.92, 1.0, 1.0], 5.1), (255, [0.18, 0.95, 0.68, 1.0], 4.4), (405, [0.98, 0.74, 0.22, 1.0], 3.7), (545, [0.10, 0.92, 1.0, 1.0], 5.5)]):
        _draw_circle_ring(ex_img, kx, 424, 40, [0.04, 0.16, 0.28, 1.0], thick=7.0)
        _draw_circle_ring(ex_img, kx, 424, 40, kcol, thick=7.0, angle_start=-1.57, angle_end=-1.57 + kprog)
    # Right Briefing Analytics Column
    _draw_rect_outline(ex_img, 640, 60, 1000, 492, [0.08, 0.72, 0.96, 1.0], 2)
    for card_i in range(4):
        cy0 = 78 + card_i * 100
        _draw_rect_outline(ex_img, 658, cy0, 982, cy0 + 82, [0.04, 0.45, 0.68, 1.0], 1)
        ex_img[cy0 + 14:cy0 + 28, 676:676 + int(220 * (0.65 + 0.1 * card_i)), :3] = [0.85, 0.95, 1.0]
        ex_img[cy0 + 42:cy0 + 54, 676:960, :3] = [0.03, 0.14, 0.26]
        cc_f = [0.98, 0.72, 0.20] if card_i == 1 else ([0.20, 0.95, 0.65] if card_i % 2 == 0 else [0.10, 0.88, 1.0])
        ex_img[cy0 + 42:cy0 + 54, 676:676 + int(270 * (0.92 - 0.14 * card_i)), :3] = cc_f
    imgs["Tex_Screen_Executive_Brief"] = _save_and_pack_numpy_image("Tex_Screen_Executive_Brief", ex_img, tex_dir)

    # 7. Seamless Troweled Architectural Concrete (512x512)
    CS = 512
    c_n1 = _periodic_noise(CS, CS, 6, 6, 101)
    c_n2 = _periodic_noise(CS, CS, 16, 16, 102)
    c_n3 = _periodic_noise(CS, CS, 48, 48, 103)
    c_n4 = _periodic_noise(CS, CS, 128, 128, 104)
    c_val = 0.42 * c_n1 + 0.28 * c_n2 + 0.18 * c_n3 + 0.12 * c_n4
    conc = np.ones((CS, CS, 4), dtype=np.float32)
    base_c = 0.36 + 0.14 * c_val
    conc[:, :, 0] = base_c * 0.99
    conc[:, :, 1] = base_c * 1.00
    conc[:, :, 2] = base_c * 1.015
    # Subtle expansion joint hairline seams every tile repeat
    conc[0:2, :, :3] *= 0.72
    conc[:, 0:2, :3] *= 0.72
    imgs["Tex_Concrete_Hall"] = _save_and_pack_numpy_image("Tex_Concrete_Hall", conc, tex_dir)

    # 8. Seamless Dark Walnut Wood Grain (512x512)
    wn1 = _periodic_noise(CS, CS, 4, 32, 201)
    wn2 = _periodic_noise(CS, CS, 12, 96, 202)
    wy_g, wx_g = np.mgrid[0:CS, 0:CS].astype(np.float32)
    grain_w = np.sin((wx_g / float(CS)) * 2.0 * math.pi * 18.0 + wn1 * 5.2 + wn2 * 1.6) * 0.5 + 0.5
    grain_fine = _periodic_noise(CS, CS, 64, 256, 203)
    w_t = np.clip(0.68 * (grain_w ** 1.35) + 0.32 * grain_fine, 0.0, 1.0)
    wal = np.ones((CS, CS, 4), dtype=np.float32)
    wal[:, :, 0] = 0.10 + 0.14 * w_t
    wal[:, :, 1] = 0.055 + 0.075 * w_t
    wal[:, :, 2] = 0.028 + 0.038 * w_t
    imgs["Tex_Wood_Walnut"] = _save_and_pack_numpy_image("Tex_Wood_Walnut", wal, tex_dir)

    # 9. Seamless Warm Architectural Oak Wood (512x512)
    on1 = _periodic_noise(CS, CS, 6, 28, 301)
    grain_o = np.sin((wx_g / float(CS)) * 2.0 * math.pi * 22.0 + on1 * 4.4) * 0.5 + 0.5
    o_fine = _periodic_noise(CS, CS, 48, 220, 302)
    o_t = np.clip(0.65 * grain_o + 0.35 * o_fine, 0.0, 1.0)
    oak = np.ones((CS, CS, 4), dtype=np.float32)
    oak[:, :, 0] = 0.44 + 0.20 * o_t
    oak[:, :, 1] = 0.28 + 0.16 * o_t
    oak[:, :, 2] = 0.15 + 0.11 * o_t
    imgs["Tex_Wood_OakSlats"] = _save_and_pack_numpy_image("Tex_Wood_OakSlats", oak, tex_dir)

    # 10. Seamless Luxury Calacatta Marble Veining (512x512)
    mn1 = _periodic_noise(CS, CS, 5, 5, 401)
    mn2 = _periodic_noise(CS, CS, 14, 14, 402)
    mn3 = _periodic_noise(CS, CS, 36, 36, 403)
    u_m = (wx_g + wy_g * 0.75) / float(CS)
    turb = 0.55 * mn1 + 0.30 * mn2 + 0.15 * mn3
    vein = np.abs(np.sin(2.0 * math.pi * (u_m * 3.0 + turb * 2.2)))
    vein_mask = np.clip((1.0 - vein) ** 5.5, 0.0, 1.0)
    mar = np.ones((CS, CS, 4), dtype=np.float32)
    mar[:, :, 0] = 0.93 - 0.18 * vein_mask - 0.04 * mn2
    mar[:, :, 1] = 0.925 - 0.20 * vein_mask - 0.04 * mn2
    mar[:, :, 2] = 0.92 - 0.23 * vein_mask - 0.03 * mn2
    imgs["Tex_Marble_Calacatta"] = _save_and_pack_numpy_image("Tex_Marble_Calacatta", mar, tex_dir)

    # 11. Seamless Cream Full-Grain Leather Upholstery (512x512)
    ln1 = _periodic_noise(CS, CS, 64, 64, 501)
    ln2 = _periodic_noise(CS, CS, 140, 140, 502)
    l_t = 0.6 * ln1 + 0.4 * ln2
    lth = np.ones((CS, CS, 4), dtype=np.float32)
    lth[:, :, 0] = 0.81 + 0.08 * l_t
    lth[:, :, 1] = 0.74 + 0.08 * l_t
    lth[:, :, 2] = 0.63 + 0.07 * l_t
    imgs["Tex_Leather_CreamGrain"] = _save_and_pack_numpy_image("Tex_Leather_CreamGrain", lth, tex_dir)

    # 12. Seamless Boucle Woven Lounge Carpet (512x512)
    weave = 0.5 + 0.25 * np.sin(wx_g * 0.65) + 0.25 * np.cos(wy_g * 0.65)
    rn1 = _periodic_noise(CS, CS, 32, 32, 601)
    r_t = 0.55 * weave + 0.45 * rn1
    rug = np.ones((CS, CS, 4), dtype=np.float32)
    rug[:, :, 0] = 0.70 + 0.13 * r_t
    rug[:, :, 1] = 0.64 + 0.12 * r_t
    rug[:, :, 2] = 0.56 + 0.11 * r_t
    imgs["Tex_Rug_Woven"] = _save_and_pack_numpy_image("Tex_Rug_Woven", rug, tex_dir)

    return imgs


# ==============================================================================
# PROCEDURAL MESH HELPERS
# ==============================================================================

def set_collection(obj, coll):
    for c in list(obj.users_collection):
        c.objects.unlink(obj)
    coll.objects.link(obj)


def arc_points(cx, cy, r, a0, a1, steps=16):
    return [(cx + math.cos(a0 + (a1 - a0) * (i / steps)) * r, cy + math.sin(a0 + (a1 - a0) * (i / steps)) * r) for i in range(steps + 1)]


def build_rounded_corner_points(pts, radii, closed=True, arc_steps=10):
    n = len(pts)
    result = []
    for i in range(n):
        if not closed and (i == 0 or i == n - 1):
            result.append(pts[i])
            continue
        p_prev, p_curr, p_next = Vector(pts[(i - 1) % n]), Vector(pts[i]), Vector(pts[(i + 1) % n])
        r = radii[i] if isinstance(radii, (list, tuple)) else radii
        if r <= 1e-5:
            result.append((p_curr.x, p_curr.y))
            continue
        v1, v2 = p_prev - p_curr, p_next - p_curr
        l1, l2 = v1.length, v2.length
        if l1 < 1e-6 or l2 < 1e-6:
            result.append((p_curr.x, p_curr.y))
            continue
        u1, u2 = v1 / l1, v2 / l2
        angle = math.acos(max(-0.9999, min(0.9999, u1.dot(u2))))
        if angle < 1e-3 or abs(angle - math.pi) < 1e-3:
            result.append((p_curr.x, p_curr.y))
            continue
        tan_half = math.tan(angle / 2.0)
        dist = r / tan_half
        max_d = min(l1, l2) * 0.48
        if dist > max_d:
            dist = max_d
            r = dist * tan_half
        t1, t2 = p_curr + u1 * dist, p_curr + u2 * dist
        center = p_curr + (u1 + u2).normalized() * (r / math.sin(angle / 2.0))
        a1, a2 = math.atan2(t1.y - center.y, t1.x - center.x), math.atan2(t2.y - center.y, t2.x - center.x)
        da = a2 - a1
        while da > math.pi:
            da -= 2 * math.pi
        while da < -math.pi:
            da += 2 * math.pi
        for k in range(arc_steps + 1):
            ang = a1 + da * (k / arc_steps)
            result.append((center.x + math.cos(ang) * r, center.y + math.sin(ang) * r))
    return result


def compute_polyline_arc_lengths(pts):
    lengths = [0.0]
    total = 0.0
    for i in range(1, len(pts)):
        total += math.hypot(pts[i][0] - pts[i - 1][0], pts[i][1] - pts[i - 1][1])
        lengths.append(total)
    return lengths, total


def resample_polyline(pts, max_step=0.14):
    if len(pts) < 2:
        return list(pts)
    out = [pts[0]]
    for i in range(1, len(pts)):
        x0, y0 = pts[i - 1]
        x1, y1 = pts[i]
        seg_len = math.hypot(x1 - x0, y1 - y0)
        if seg_len < 1e-5:
            continue
        steps = max(1, int(math.ceil(seg_len / max_step)))
        for k in range(1, steps + 1):
            f = k / steps
            out.append((x0 + (x1 - x0) * f, y0 + (y1 - y0) * f))
    return out


def extrude_closed_2d_slab(name, pts_2d, z_bot, z_top, mat, coll, bevel_top=0.0):
    clean_pts = []
    for p in pts_2d:
        if not clean_pts or math.hypot(p[0] - clean_pts[-1][0], p[1] - clean_pts[-1][1]) > 1e-4:
            clean_pts.append(p)
    if len(clean_pts) > 2 and math.hypot(clean_pts[0][0] - clean_pts[-1][0], clean_pts[0][1] - clean_pts[-1][1]) <= 1e-4:
        clean_pts.pop()
    pts_2d = clean_pts

    mesh = bpy.data.meshes.new(f"{name}_Mesh")
    obj = bpy.data.objects.new(name, mesh)
    set_collection(obj, coll)

    bm = bmesh.new()
    bot_verts = [bm.verts.new((x, y, z_bot)) for (x, y) in pts_2d]
    top_verts = [bm.verts.new((x, y, z_top)) for (x, y) in pts_2d]
    bm.verts.ensure_lookup_table()
    n = len(pts_2d)
    for i in range(n):
        j = (i + 1) % n
        bm.faces.new((bot_verts[i], bot_verts[j], top_verts[j], top_verts[i]))
    bm.faces.new(list(reversed(bot_verts)))
    top_face = bm.faces.new(top_verts)
    bmesh.ops.recalc_face_normals(bm, faces=bm.faces)
    if bevel_top > 0.0:
        bmesh.ops.bevel(bm, geom=list(top_face.edges), offset=bevel_top, segments=2, affect='EDGES', clamp_overlap=True)
    bm.to_mesh(mesh)
    bm.free()
    for p in mesh.polygons:
        p.use_smooth = (abs(p.normal.z) < 0.85)
    if mat:
        obj.data.materials.append(mat)
    return obj


def extrude_2d_ribbon_strip(name, pts_2d, half_w, z_bot, z_top, mat, coll):
    pts = resample_polyline(pts_2d, max_step=0.22)
    n = len(pts)
    bm = bmesh.new()
    rows = []
    for i in range(n):
        if i == 0:
            tx, ty = pts[1][0] - pts[0][0], pts[1][1] - pts[0][1]
        elif i == n - 1:
            tx, ty = pts[-1][0] - pts[-2][0], pts[-1][1] - pts[-2][1]
        else:
            tx, ty = pts[i + 1][0] - pts[i - 1][0], pts[i + 1][1] - pts[i - 1][1]
        tl = math.hypot(tx, ty) or 1.0
        nx, ny = -ty / tl, tx / tl
        cx, cy = pts[i]
        rows.append((
            bm.verts.new((cx + nx * half_w, cy + ny * half_w, z_bot)),
            bm.verts.new((cx - nx * half_w, cy - ny * half_w, z_bot)),
            bm.verts.new((cx + nx * half_w, cy + ny * half_w, z_top)),
            bm.verts.new((cx - nx * half_w, cy - ny * half_w, z_top)),
        ))
    for i in range(n - 1):
        a0, a1, a2, a3 = rows[i]
        b0, b1, b2, b3 = rows[i + 1]
        bm.faces.new((a2, b2, b3, a3))
        bm.faces.new((a0, b0, b2, a2))
        bm.faces.new((a1, a3, b3, b1))
        bm.faces.new((a0, a1, b1, b0))
    bm.faces.new((rows[0][0], rows[0][2], rows[0][3], rows[0][1]))
    bm.faces.new((rows[-1][0], rows[-1][1], rows[-1][3], rows[-1][2]))
    bmesh.ops.recalc_face_normals(bm, faces=bm.faces)
    m = bpy.data.meshes.new(f"{name}_Mesh")
    bm.to_mesh(m)
    bm.free()
    for p in m.polygons:
        p.use_smooth = (abs(p.normal.z) < 0.85)
    o = bpy.data.objects.new(name, m)
    o.data.materials.append(mat)
    set_collection(o, coll)
    return o


def create_annular_ring(name, cx, cy, r_in, r_out, z_bot, z_top, mat, coll, segs=72, bevel_outer=0.0):
    bm = bmesh.new()
    po = [(cx + math.cos(2 * math.pi * k / segs) * r_out, cy + math.sin(2 * math.pi * k / segs) * r_out) for k in range(segs)]
    pi_ = [(cx + math.cos(2 * math.pi * k / segs) * r_in, cy + math.sin(2 * math.pi * k / segs) * r_in) for k in range(segs)]
    bo = [bm.verts.new((x, y, z_bot)) for (x, y) in po]
    to = [bm.verts.new((x, y, z_top)) for (x, y) in po]
    bi = [bm.verts.new((x, y, z_bot)) for (x, y) in pi_]
    ti = [bm.verts.new((x, y, z_top)) for (x, y) in pi_]
    for k in range(segs):
        nk = (k + 1) % segs
        bm.faces.new((bo[k], bo[nk], to[nk], to[k]))
        bm.faces.new((bi[nk], bi[k], ti[k], ti[nk]))
        bm.faces.new((to[k], to[nk], ti[nk], ti[k]))
        bm.faces.new((bi[k], bi[nk], bo[nk], bo[k]))
    bmesh.ops.recalc_face_normals(bm, faces=bm.faces)
    if bevel_outer > 0.0:
        bmesh.ops.bevel(bm, geom=list(bm.edges), offset=bevel_outer, segments=1, affect='EDGES', clamp_overlap=True)
    mesh = bpy.data.meshes.new(f"{name}_Mesh")
    bm.to_mesh(mesh)
    bm.free()
    for p in mesh.polygons:
        p.use_smooth = (abs(p.normal.z) < 0.85)
    obj = bpy.data.objects.new(name, mesh)
    obj.data.materials.append(mat)
    set_collection(obj, coll)
    return obj


def create_curved_arc_extrusion(name, cx, cy, r_in, r_out, a_start_deg, a_end_deg, z_bot, z_top, mat, coll, steps=28, bevel=0.02, add_uv=False, flip_u=False):
    a0, a1 = math.radians(a_start_deg), math.radians(a_end_deg)
    pts = [(cx + math.cos(a0 + (a1 - a0) * (i / steps)) * r_out, cy + math.sin(a0 + (a1 - a0) * (i / steps)) * r_out) for i in range(steps + 1)]
    pts += [(cx + math.cos(a0 + (a1 - a0) * (i / steps)) * r_in, cy + math.sin(a0 + (a1 - a0) * (i / steps)) * r_in) for i in range(steps, -1, -1)]
    obj = extrude_closed_2d_slab(name, pts, z_bot, z_top, mat, coll, bevel_top=bevel)
    if add_uv:
        mesh = obj.data
        bm = bmesh.new()
        bm.from_mesh(mesh)
        uv_layer = bm.loops.layers.uv.verify()
        z_span = max(1e-4, z_top - z_bot)
        a_span = max(1e-4, abs(a1 - a0))
        a_min = min(a0, a1)
        for f in bm.faces:
            for l in f.loops:
                v = l.vert.co
                ang = math.atan2(v.y - cy, v.x - cx)
                while ang < a_min - 0.1:
                    ang += 2 * math.pi
                while ang > a_min + a_span + 0.1:
                    ang -= 2 * math.pi
                u = max(0.0, min(1.0, (ang - a_min) / a_span))
                if flip_u:
                    u = 1.0 - u
                vv = max(0.0, min(1.0, (v.z - z_bot) / z_span))
                l[uv_layer].uv = (u, vv)
        bm.to_mesh(mesh)
        bm.free()
    return obj


def create_uv_flat_panel(name, loc, scale_xyz, rot_euler, mat, coll, uv_face="X_Z"):
    """Creates a clean upright quad box with exact 0..1 planar UVs on all main display faces."""
    sx, sy, sz = scale_xyz
    hx, hy, hz = sx * 0.5, sy * 0.5, sz * 0.5
    bm = bmesh.new()
    uv_layer = bm.loops.layers.uv.verify()
    v = [
        bm.verts.new((-hx, -hy, -hz)), bm.verts.new(( hx, -hy, -hz)),
        bm.verts.new(( hx,  hy, -hz)), bm.verts.new((-hx,  hy, -hz)),
        bm.verts.new((-hx, -hy,  hz)), bm.verts.new(( hx, -hy,  hz)),
        bm.verts.new(( hx,  hy,  hz)), bm.verts.new((-hx,  hy,  hz)),
    ]
    faces_defs = [
        ((v[0], v[1], v[5], v[4]), [(0,0),(1,0),(1,1),(0,1)]),  # -Y front
        ((v[2], v[3], v[7], v[6]), [(0,0),(1,0),(1,1),(0,1)]),  # +Y back
        ((v[1], v[2], v[6], v[5]), [(0,0),(1,0),(1,1),(0,1)] if uv_face == "Y_Z" else [(0,0),(0,0),(0,0),(0,0)]),  # +X side
        ((v[3], v[0], v[4], v[7]), [(0,0),(1,0),(1,1),(0,1)] if uv_face == "Y_Z" else [(0,0),(0,0),(0,0),(0,0)]),  # -X side
        ((v[4], v[5], v[6], v[7]), [(0,0),(1,0),(1,1),(0,1)] if uv_face == "TOP" else [(0,0),(0,0),(0,0),(0,0)]),
        ((v[3], v[2], v[1], v[0]), [(0,0),(0,0),(0,0),(0,0)]),
    ]
    for f_verts, uvs in faces_defs:
        f = bm.faces.new(f_verts)
        for loop, uv_co in zip(f.loops, uvs):
            loop[uv_layer].uv = uv_co
    bmesh.ops.recalc_face_normals(bm, faces=bm.faces)
    mesh = bpy.data.meshes.new(f"{name}_Mesh")
    bm.to_mesh(mesh)
    bm.free()
    obj = bpy.data.objects.new(name, mesh)
    obj.location = loc
    obj.rotation_euler = rot_euler
    obj.data.materials.append(mat)
    set_collection(obj, coll)
    return obj


def create_profiled_ribbon_wall(
    name, pts_center, wall_thick, z_base, height_fn,
    mat_wall, mat_gold, mat_neon, mat_dark, coll, add_neon=True, neon_min_h=1.80
):
    clean_c = []
    for p in pts_center:
        if not clean_c or math.hypot(p[0] - clean_c[-1][0], p[1] - clean_c[-1][1]) > 1e-4:
            clean_c.append(p)
    pts_center = resample_polyline(clean_c, max_step=0.14)
    n = len(pts_center)
    arc_lens, total_len = compute_polyline_arc_lengths(pts_center)

    normals = []
    for i in range(n):
        if i == 0:
            tx, ty = pts_center[1][0] - pts_center[0][0], pts_center[1][1] - pts_center[0][1]
        elif i == n - 1:
            tx, ty = pts_center[-1][0] - pts_center[-2][0], pts_center[-1][1] - pts_center[-2][1]
        else:
            tx, ty = pts_center[i + 1][0] - pts_center[i - 1][0], pts_center[i + 1][1] - pts_center[i - 1][1]
        tl = math.hypot(tx, ty) or 1.0
        normals.append((-ty / tl, tx / tl))

    half_t = wall_thick * 0.5
    heights = [height_fn(pts_center[i][0], pts_center[i][1], arc_lens[i], total_len) for i in range(n)]

    extrude_2d_ribbon_strip(f"{name}_ShadowBase", pts_center, half_t - 0.02, z_base, z_base + 0.05, mat_dark, coll)
    extrude_2d_ribbon_strip(f"{name}_LowerGoldPlinth", pts_center, half_t + 0.005, z_base + 0.05, z_base + 0.09, mat_gold, coll)

    z_wall_bot = z_base + 0.09
    bm = bmesh.new()
    rows = []
    for i in range(n):
        cx, cy = pts_center[i]
        nx, ny = normals[i]
        h = max(0.28, heights[i])
        zt = z_base + h - 0.08
        rows.append((
            bm.verts.new((cx + nx * half_t, cy + ny * half_t, z_wall_bot)),
            bm.verts.new((cx - nx * half_t, cy - ny * half_t, z_wall_bot)),
            bm.verts.new((cx + nx * half_t, cy + ny * half_t, zt)),
            bm.verts.new((cx - nx * half_t, cy - ny * half_t, zt)),
        ))
    for i in range(n - 1):
        a0, a1, a2, a3 = rows[i]
        b0, b1, b2, b3 = rows[i + 1]
        bm.faces.new((a0, b0, b2, a2))
        bm.faces.new((a1, a3, b3, b1))
        bm.faces.new((a2, b2, b3, a3))
        bm.faces.new((a0, a1, b1, b0))
    bm.faces.new((rows[0][0], rows[0][2], rows[0][3], rows[0][1]))
    bm.faces.new((rows[-1][0], rows[-1][1], rows[-1][3], rows[-1][2]))
    bmesh.ops.recalc_face_normals(bm, faces=bm.faces)
    wall_mesh = bpy.data.meshes.new(f"{name}_Mesh")
    bm.to_mesh(wall_mesh)
    bm.free()
    for p in wall_mesh.polygons:
        p.use_smooth = (abs(p.normal.z) < 0.85)
    wall_obj = bpy.data.objects.new(name, wall_mesh)
    wall_obj.data.materials.append(mat_wall)
    set_collection(wall_obj, coll)

    mid_i = n // 2
    mx, my = pts_center[mid_i]
    mnx, mny = normals[mid_i]
    out_sign = 1.0 if (mx * mnx + my * mny) > 0 else -1.0
    in_sign = -out_sign

    bm_belt = bmesh.new()
    belt_span = []
    for i in range(n):
        if heights[i] >= 0.72:
            cx, cy = pts_center[i]
            nx, ny = normals[i]
            o0, o1 = (half_t - 0.005) * out_sign, (half_t + 0.016) * out_sign
            zb, zt = z_base + 0.36, z_base + 0.395
            belt_span.append((
                bm_belt.verts.new((cx + nx * o0, cy + ny * o0, zb)),
                bm_belt.verts.new((cx + nx * o1, cy + ny * o1, zb)),
                bm_belt.verts.new((cx + nx * o0, cy + ny * o0, zt)),
                bm_belt.verts.new((cx + nx * o1, cy + ny * o1, zt)),
            ))
        else:
            if len(belt_span) >= 2:
                for k in range(len(belt_span) - 1):
                    a0, a1, a2, a3 = belt_span[k]
                    b0, b1, b2, b3 = belt_span[k + 1]
                    bm_belt.faces.new((a0, b0, b2, a2))
                    bm_belt.faces.new((a1, a3, b3, b1))
                    bm_belt.faces.new((a2, b2, b3, a3))
                    bm_belt.faces.new((a0, a1, b1, b0))
                bm_belt.faces.new((belt_span[0][0], belt_span[0][2], belt_span[0][3], belt_span[0][1]))
                bm_belt.faces.new((belt_span[-1][0], belt_span[-1][1], belt_span[-1][3], belt_span[-1][2]))
            belt_span = []
    if len(belt_span) >= 2:
        for k in range(len(belt_span) - 1):
            a0, a1, a2, a3 = belt_span[k]
            b0, b1, b2, b3 = belt_span[k + 1]
            bm_belt.faces.new((a0, b0, b2, a2))
            bm_belt.faces.new((a1, a3, b3, b1))
            bm_belt.faces.new((a2, b2, b3, a3))
            bm_belt.faces.new((a0, a1, b1, b0))
        bm_belt.faces.new((belt_span[0][0], belt_span[0][2], belt_span[0][3], belt_span[0][1]))
        bm_belt.faces.new((belt_span[-1][0], belt_span[-1][1], belt_span[-1][3], belt_span[-1][2]))
    if len(bm_belt.verts) > 0:
        bmesh.ops.recalc_face_normals(bm_belt, faces=bm_belt.faces)
        bm_m = bpy.data.meshes.new(f"{name}_GoldBelt_Mesh")
        bm_belt.to_mesh(bm_m)
        bm_belt.free()
        bo = bpy.data.objects.new(f"{name}_GoldBelt", bm_m)
        bo.data.materials.append(mat_gold)
        set_collection(bo, coll)
    else:
        bm_belt.free()

    for f_idx, t_norm in enumerate([0.43, 0.465, 0.50, 0.535, 0.57]):
        target_s = t_norm * total_len
        best_i = min(range(n), key=lambda idx: abs(arc_lens[idx] - target_s))
        if heights[best_i] >= 1.85:
            cx, cy = pts_center[best_i]
            nx, ny = normals[best_i]
            fx, fy = cx + nx * (half_t + 0.015) * out_sign, cy + ny * (half_t + 0.015) * out_sign
            rot_z = math.atan2(ny * out_sign, nx * out_sign)
            bpy.ops.mesh.primitive_cube_add(size=1.0, location=(fx, fy, z_base + 1.18))
            fin_g = bpy.context.active_object
            fin_g.name = f"{name}_CornerFinGold_{f_idx+1}"
            fin_g.scale = (0.04, 0.055, 1.56)
            fin_g.rotation_euler = (0, 0, rot_z)
            fin_g.data.materials.append(mat_gold)
            set_collection(fin_g, coll)

            bpy.ops.mesh.primitive_cube_add(size=1.0, location=(fx + nx * 0.022 * out_sign, fy + ny * 0.022 * out_sign, z_base + 1.18))
            fin_l = bpy.context.active_object
            fin_l.name = f"{name}_CornerFinLED_{f_idx+1}"
            fin_l.scale = (0.014, 0.018, 1.48)
            fin_l.rotation_euler = (0, 0, rot_z)
            fin_l.data.materials.append(mat_neon)
            set_collection(fin_l, coll)

    seam_step, next_seam = 1.9, 1.6
    bm_s = bmesh.new()
    for i in range(n):
        if arc_lens[i] >= next_seam and arc_lens[i] < total_len - 0.7:
            next_seam += seam_step
            h = heights[i]
            if h >= 1.65:
                cx, cy = pts_center[i]
                nx, ny = normals[i]
                tx, ty = -ny, nx
                ht, hw = half_t + 0.008, 0.011
                zt = z_base + h - 0.08
                p_list = [(cx + nx * ht - tx * hw, cy + ny * ht - ty * hw), (cx + nx * ht + tx * hw, cy + ny * ht + ty * hw), (cx - nx * ht + tx * hw, cy - ny * ht + ty * hw), (cx - nx * ht - tx * hw, cy - ny * ht - ty * hw)]
                bv = [bm_s.verts.new((px, py, z_wall_bot)) for (px, py) in p_list]
                tv = [bm_s.verts.new((px, py, zt)) for (px, py) in p_list]
                for k in range(4):
                    nk = (k + 1) % 4
                    bm_s.faces.new((bv[k], bv[nk], tv[nk], tv[k]))
                bm_s.faces.new(tv)
    if len(bm_s.verts) > 0:
        bmesh.ops.recalc_face_normals(bm_s, faces=bm_s.faces)
        sm = bpy.data.meshes.new(f"{name}_PanelSeams_Mesh")
        bm_s.to_mesh(sm)
        bm_s.free()
        so = bpy.data.objects.new(f"{name}_PanelSeams", sm)
        so.data.materials.append(mat_dark)
        set_collection(so, coll)
    else:
        bm_s.free()

    for end_idx, end_label in [(0, "StartCap"), (-1, "EndCap")]:
        ex, ey = pts_center[end_idx]
        enx, eny = normals[end_idx]
        eh = max(0.30, heights[end_idx])
        bpy.ops.mesh.primitive_cube_add(size=1.0, location=(ex, ey, z_base + eh * 0.5))
        cap = bpy.context.active_object
        cap.name = f"{name}_{end_label}_Gold"
        cap.scale = (wall_thick + 0.04, 0.06, eh)
        cap.rotation_euler = (0, 0, math.atan2(eny, enx))
        cap.data.materials.append(mat_gold)
        set_collection(cap, coll)

    gold_half = half_t + 0.022
    bm_g = bmesh.new()
    g_rows = []
    for i in range(n):
        cx, cy = pts_center[i]
        nx, ny = normals[i]
        h = max(0.28, heights[i])
        zb, zt = z_base + h - 0.08, z_base + h
        g_rows.append((bm_g.verts.new((cx + nx * gold_half, cy + ny * gold_half, zb)), bm_g.verts.new((cx - nx * gold_half, cy - ny * gold_half, zb)), bm_g.verts.new((cx + nx * gold_half, cy + ny * gold_half, zt)), bm_g.verts.new((cx - nx * gold_half, cy - ny * gold_half, zt))))
    for i in range(n - 1):
        a0, a1, a2, a3 = g_rows[i]
        b0, b1, b2, b3 = g_rows[i + 1]
        bm_g.faces.new((a0, b0, b2, a2))
        bm_g.faces.new((a1, a3, b3, b1))
        bm_g.faces.new((a2, b2, b3, a3))
        bm_g.faces.new((a0, a1, b1, b0))
    bm_g.faces.new((g_rows[0][0], g_rows[0][2], g_rows[0][3], g_rows[0][1]))
    bm_g.faces.new((g_rows[-1][0], g_rows[-1][1], g_rows[-1][3], g_rows[-1][2]))
    bmesh.ops.recalc_face_normals(bm_g, faces=bm_g.faces)
    gold_mesh = bpy.data.meshes.new(f"{name}_GoldCap_Mesh")
    bm_g.to_mesh(gold_mesh)
    bm_g.free()
    for p in gold_mesh.polygons:
        p.use_smooth = (abs(p.normal.z) < 0.85)
    gold_obj = bpy.data.objects.new(f"{name}_GoldCap", gold_mesh)
    gold_obj.data.materials.append(mat_gold)
    set_collection(gold_obj, coll)

    if add_neon:
        bm_n = bmesh.new()
        active_span = []
        for i in range(n):
            if heights[i] >= neon_min_h:
                cx, cy = pts_center[i]
                nx, ny = normals[i]
                off0, off1 = (half_t - 0.005) * in_sign, (half_t + 0.025) * in_sign
                zb, zt = z_base + heights[i] - 0.135, z_base + heights[i] - 0.095
                active_span.append((bm_n.verts.new((cx + nx * off0, cy + ny * off0, zb)), bm_n.verts.new((cx + nx * off1, cy + ny * off1, zb)), bm_n.verts.new((cx + nx * off0, cy + ny * off0, zt)), bm_n.verts.new((cx + nx * off1, cy + ny * off1, zt))))
            else:
                if len(active_span) >= 2:
                    for k in range(len(active_span) - 1):
                        a0, a1, a2, a3 = active_span[k]
                        b0, b1, b2, b3 = active_span[k + 1]
                        bm_n.faces.new((a0, b0, b2, a2))
                        bm_n.faces.new((a1, a3, b3, b1))
                        bm_n.faces.new((a2, b2, b3, a3))
                        bm_n.faces.new((a0, a1, b1, b0))
                    bm_n.faces.new((active_span[0][0], active_span[0][2], active_span[0][3], active_span[0][1]))
                    bm_n.faces.new((active_span[-1][0], active_span[-1][1], active_span[-1][3], active_span[-1][2]))
                active_span = []
        if len(active_span) >= 2:
            for k in range(len(active_span) - 1):
                a0, a1, a2, a3 = active_span[k]
                b0, b1, b2, b3 = active_span[k + 1]
                bm_n.faces.new((a0, b0, b2, a2))
                bm_n.faces.new((a1, a3, b3, b1))
                bm_n.faces.new((a2, b2, b3, a3))
                bm_n.faces.new((a0, a1, b1, b0))
            bm_n.faces.new((active_span[0][0], active_span[0][2], active_span[0][3], active_span[0][1]))
            bm_n.faces.new((active_span[-1][0], active_span[-1][1], active_span[-1][3], active_span[-1][2]))
        if len(bm_n.verts) > 0:
            bmesh.ops.recalc_face_normals(bm_n, faces=bm_n.faces)
            neon_mesh = bpy.data.meshes.new(f"{name}_NeonStrip_Mesh")
            bm_n.to_mesh(neon_mesh)
            bm_n.free()
            neon_obj = bpy.data.objects.new(f"{name}_NeonStrip", neon_mesh)
            neon_obj.data.materials.append(mat_neon)
            set_collection(neon_obj, coll)
        else:
            bm_n.free()

    return wall_obj


def create_hollow_cylinder_core(name, cx, cy, r_out, r_in, z_bot, z_top, mat_outer, mat_inner, mat_frame, mat_gold, coll, segs=72):
    bm = bmesh.new()
    uv_layer = bm.loops.layers.uv.verify()
    outer_b = [bm.verts.new((cx + math.cos(2 * math.pi * i / segs) * r_out, cy + math.sin(2 * math.pi * i / segs) * r_out, z_bot)) for i in range(segs)]
    outer_t = [bm.verts.new((cx + math.cos(2 * math.pi * i / segs) * r_out, cy + math.sin(2 * math.pi * i / segs) * r_out, z_top)) for i in range(segs)]
    for i in range(segs):
        j = (i + 1) % segs
        u0, u1 = i / segs, (i + 1) / segs
        f = bm.faces.new((outer_b[i], outer_b[j], outer_t[j], outer_t[i]))
        f.loops[0][uv_layer].uv = (u0, 0.0)
        f.loops[1][uv_layer].uv = (u1, 0.0)
        f.loops[2][uv_layer].uv = (u1, 1.0)
        f.loops[3][uv_layer].uv = (u0, 1.0)
    bmesh.ops.recalc_face_normals(bm, faces=bm.faces)
    m_out = bpy.data.meshes.new(f"{name}_Outer_Mesh")
    bm.to_mesh(m_out)
    bm.free()
    for p in m_out.polygons:
        p.use_smooth = True
    obj_out = bpy.data.objects.new(f"{name}_LED_Shell", m_out)
    obj_out.data.materials.append(mat_outer)
    set_collection(obj_out, coll)

    bm_i = bmesh.new()
    in_b = [bm_i.verts.new((cx + math.cos(2 * math.pi * i / segs) * r_in, cy + math.sin(2 * math.pi * i / segs) * r_in, z_bot + 0.05)) for i in range(segs)]
    in_t = [bm_i.verts.new((cx + math.cos(2 * math.pi * i / segs) * r_in, cy + math.sin(2 * math.pi * i / segs) * r_in, z_top)) for i in range(segs)]
    out_t2 = [bm_i.verts.new((cx + math.cos(2 * math.pi * i / segs) * r_out, cy + math.sin(2 * math.pi * i / segs) * r_out, z_top)) for i in range(segs)]
    for i in range(segs):
        j = (i + 1) % segs
        bm_i.faces.new((in_b[j], in_b[i], in_t[i], in_t[j]))
        bm_i.faces.new((in_t[i], out_t2[i], out_t2[j], in_t[j]))
    bm_i.faces.new(in_b)
    bmesh.ops.recalc_face_normals(bm_i, faces=bm_i.faces)
    m_in = bpy.data.meshes.new(f"{name}_Inner_Mesh")
    bm_i.to_mesh(m_in)
    bm_i.free()
    for p in m_in.polygons:
        p.use_smooth = (abs(p.normal.z) < 0.85)
    obj_in = bpy.data.objects.new(f"{name}_InnerVoid", m_in)
    obj_in.data.materials.append(mat_inner)
    set_collection(obj_in, coll)

    for r_i in range(16):
        ang = 2 * math.pi * r_i / 16.0
        rx, ry = cx + math.cos(ang) * (r_out + 0.005), cy + math.sin(ang) * (r_out + 0.005)
        bpy.ops.mesh.primitive_cube_add(size=1.0, location=(rx, ry, (z_bot + z_top) * 0.5))
        rib = bpy.context.active_object
        rib.name = f"{name}_LED_Seam_{r_i+1}"
        rib.scale = (0.014, 0.014, z_top - z_bot)
        rib.rotation_euler = (0, 0, ang)
        rib.data.materials.append(mat_frame)
        set_collection(rib, coll)

        # Top & Bottom Brushed Gold Cabinet Clamping Brackets
        for bz in [z_bot + 0.06, z_top - 0.06]:
            bpy.ops.mesh.primitive_cube_add(size=1.0, location=(cx + math.cos(ang) * (r_out + 0.014), cy + math.sin(ang) * (r_out + 0.014), bz))
            br = bpy.context.active_object
            br.name = f"{name}_Bracket_{r_i+1}_{bz:.1f}"
            br.scale = (0.03, 0.032, 0.09)
            br.rotation_euler = (0, 0, ang)
            br.data.materials.append(mat_gold)
            set_collection(br, coll)

    return obj_out, obj_in


def create_mashrabiya_curved_lattice(name, pts_2d, z_bot, z_top, thick, mat_gold, coll, n_diag_u=34, n_diag_v=9, vault_overhang=0.0, add_stars=True):
    bm = bmesh.new()
    n_pts = len(pts_2d)
    arc_lens, total_len = compute_polyline_arc_lengths(pts_2d)

    def sample_pt(u):
        target = max(0.0, min(1.0, u)) * total_len
        for k in range(n_pts - 1):
            if arc_lens[k + 1] >= target or k == n_pts - 2:
                seg_l = max(1e-6, arc_lens[k + 1] - arc_lens[k])
                f = (target - arc_lens[k]) / seg_l
                x = pts_2d[k][0] + (pts_2d[k + 1][0] - pts_2d[k][0]) * f
                y = pts_2d[k][1] + (pts_2d[k + 1][1] - pts_2d[k][1]) * f
                tx = pts_2d[k + 1][0] - pts_2d[k][0]
                ty = pts_2d[k + 1][1] - pts_2d[k][1]
                tl = math.hypot(tx, ty) or 1.0
                return x, y, -ty / tl, tx / tl
        return pts_2d[-1][0], pts_2d[-1][1], 0.0, 1.0

    def add_bar_3d(p0, p1, n_avg, bar_w=0.018, bar_t=thick):
        d = p1 - p0
        if d.length < 1e-4:
            return
        mid = (p0 + p1) * 0.5
        n_v = Vector((n_avg.x, n_avg.y, n_avg.z)).normalized()
        tangent = d.normalized()
        if abs(tangent.dot(n_v)) > 0.98:
            up_perp = tangent.cross(Vector((0, 0, 1))).normalized()
            n_v = up_perp.cross(tangent).normalized()
        else:
            up_perp = tangent.cross(n_v).normalized()
        ht, hw = bar_t * 0.5, bar_w * 0.5
        offsets = [
            -d * 0.5 - n_v * ht - up_perp * hw, -d * 0.5 + n_v * ht - up_perp * hw,
            -d * 0.5 + n_v * ht + up_perp * hw, -d * 0.5 - n_v * ht + up_perp * hw,
             d * 0.5 - n_v * ht - up_perp * hw,  d * 0.5 + n_v * ht - up_perp * hw,
             d * 0.5 + n_v * ht + up_perp * hw,  d * 0.5 - n_v * ht + up_perp * hw,
        ]
        vs = [bm.verts.new(mid + off) for off in offsets]
        bm.faces.new((vs[0], vs[1], vs[2], vs[3]))
        bm.faces.new((vs[4], vs[7], vs[6], vs[5]))
        bm.faces.new((vs[0], vs[4], vs[5], vs[1]))
        bm.faces.new((vs[1], vs[5], vs[6], vs[2]))
        bm.faces.new((vs[2], vs[6], vs[7], vs[3]))
        bm.faces.new((vs[3], vs[7], vs[4], vs[0]))

    def add_bar(u0, z0, u1, z1, bar_w=0.018, bar_t=thick, in0=0.0, in1=0.0):
        x0, y0, nx0, ny0 = sample_pt(u0)
        x1, y1, nx1, ny1 = sample_pt(u1)
        p0 = Vector((x0 + nx0 * in0, y0 + ny0 * in0, z0))
        p1 = Vector((x1 + nx1 * in1, y1 + ny1 * in1, z1))
        n_avg = Vector(((nx0 + nx1) * 0.5, (ny0 + ny1) * 0.5, 0.0))
        add_bar_3d(p0, p1, n_avg, bar_w=bar_w, bar_t=bar_t)

    rail_steps = max(20, n_pts)
    for k in range(rail_steps):
        u0, u1 = k / rail_steps, (k + 1) / rail_steps
        add_bar(u0, z_top - 0.032, u1, z_top - 0.032, bar_w=0.068, bar_t=thick + 0.03)
        add_bar(u0, z_top - 0.092, u1, z_top - 0.092, bar_w=0.022, bar_t=thick * 0.9)
        add_bar(u0, z_bot + 0.032, u1, z_bot + 0.032, bar_w=0.068, bar_t=thick + 0.03)
        add_bar(u0, z_bot + 0.092, u1, z_bot + 0.092, bar_w=0.022, bar_t=thick * 0.9)
    n_bays = max(4, n_diag_u // 6)
    for b_k in range(n_bays + 1):
        add_bar(b_k / n_bays, z_bot, b_k / n_bays, z_top, bar_w=0.048, bar_t=thick + 0.025)

    h_span = max(0.25, z_top - z_bot - 0.184)
    z0_b = z_bot + 0.092
    for iu in range(n_diag_u):
        u_a, u_b = iu / n_diag_u, (iu + 1) / n_diag_u
        u_m = (u_a + u_b) * 0.5
        for iv in range(n_diag_v):
            za, zb = z0_b + h_span * (iv / n_diag_v), z0_b + h_span * ((iv + 1) / n_diag_v)
            zm = (za + zb) * 0.5
            # Primary & counter diagonal diamond weave
            add_bar(u_a, za, u_b, zb, bar_w=0.015, bar_t=thick * 0.68)
            add_bar(u_a, zb, u_b, za, bar_w=0.015, bar_t=thick * 0.68)
            # Fine geometric Islamic star/octagram filigree insert per alternating cell
            if add_stars:
                du = (u_b - u_a) * 0.34
                dz = (zb - za) * 0.34
                add_bar(u_m - du, zm, u_m, zm + dz, bar_w=0.011, bar_t=thick * 0.52)
                add_bar(u_m, zm + dz, u_m + du, zm, bar_w=0.011, bar_t=thick * 0.52)
                add_bar(u_m + du, zm, u_m, zm - dz, bar_w=0.011, bar_t=thick * 0.52)
                add_bar(u_m, zm - dz, u_m - du, zm, bar_w=0.011, bar_t=thick * 0.52)
                if (iu + iv) % 2 == 0:
                    add_bar(u_m - du, zm, u_m + du, zm, bar_w=0.009, bar_t=thick * 0.45)
                    add_bar(u_m, zm - dz, u_m, zm + dz, bar_w=0.009, bar_t=thick * 0.45)

    for iv in range(1, n_diag_v):
        zh = z0_b + h_span * (iv / n_diag_v)
        for iu in range(0, rail_steps, 2):
            add_bar(iu / rail_steps, zh, min(1.0, (iu + 2) / rail_steps), zh, bar_w=0.013, bar_t=thick * 0.55)

    # Optional arched quarter-vault Mashrabiya canopy overhang (matches reference VIP canopy)
    if vault_overhang > 0.05:
        v_rings = 4
        z_vault_rise = 0.22
        for vr in range(v_rings):
            s0 = vr / v_rings
            s1 = (vr + 1) / v_rings
            in0 = vault_overhang * (1.0 - math.cos(s0 * math.pi * 0.5))
            in1 = vault_overhang * (1.0 - math.cos(s1 * math.pi * 0.5))
            zv0 = z_top + z_vault_rise * math.sin(s0 * math.pi * 0.5)
            zv1 = z_top + z_vault_rise * math.sin(s1 * math.pi * 0.5)
            for k in range(rail_steps):
                u0, u1 = k / rail_steps, (k + 1) / rail_steps
                add_bar(u0, zv1, u1, zv1, bar_w=0.036 if vr == v_rings - 1 else 0.016, bar_t=thick * 0.65, in0=in1, in1=in1)
            for iu in range(n_diag_u):
                ua, ub = iu / n_diag_u, (iu + 1) / n_diag_u
                add_bar(ua, zv0, ub, zv1, bar_w=0.014, bar_t=thick * 0.60, in0=in0, in1=in1)
                add_bar(ua, zv1, ub, zv0, bar_w=0.014, bar_t=thick * 0.60, in0=in1, in1=in0)

    bmesh.ops.recalc_face_normals(bm, faces=bm.faces)
    mesh = bpy.data.meshes.new(f"{name}_Mesh")
    bm.to_mesh(mesh)
    bm.free()
    obj = bpy.data.objects.new(name, mesh)
    obj.data.materials.append(mat_gold)
    set_collection(obj, coll)
    return obj


def apply_smooth_and_metric_uvs():
    """Applies angle-aware smooth shading everywhere and metric Box UVs on architectural/furniture meshes."""
    ui_mats = {"Mat_Cylinder_Waterfall", "Mat_Radar_UI", "Mat_SCADA_UI", "Mat_Glass_Holo", "Mat_Brand_Signage", "Mat_Executive_UI"}
    soft_keys = ("Sofa", "Pillow", "Pouf", "Cush", "Bolster", "Leaf", "Leaves", "Branches", "Trunk", "Foliage", "Pebble", "Cloche", "Lantern", "Hourglass", "SculptedShell", "CharcoalCore", "TopShell", "ArchPylon", "IslandPod", "Seat", "Back", "Shade", "Bottle", "Mouse", "Hub", "Spire", "Carafe", "Pitcher", "Grinder")
    bpy.context.view_layer.update()
    for obj in bpy.data.objects:
        if obj.type != 'MESH':
            continue
        me = obj.data
        mat_names = {m.name for m in me.materials if m}
        is_ui = bool(mat_names & ui_mats)
        is_soft = any(k in obj.name for k in soft_keys)
        thresh = math.radians(52.0 if is_soft else 36.0)

        bm = bmesh.new()
        bm.from_mesh(me)
        if not is_ui:
            uv_scale = 0.28 if "Expo_Hall_Concrete_Floor" in obj.name else (1.35 if is_soft or "Rug" in obj.name else 0.65)
            uv_lay = bm.loops.layers.uv.verify()
            mat_w = obj.matrix_world
            for f in bm.faces:
                n = (mat_w.to_3x3() @ f.normal).normalized()
                ax, ay, az = abs(n.x), abs(n.y), abs(n.z)
                for l in f.loops:
                    wp = mat_w @ l.vert.co
                    if az >= ax and az >= ay:
                        l[uv_lay].uv = (wp.x * uv_scale, wp.y * uv_scale)
                    elif ax >= ay:
                        l[uv_lay].uv = (wp.y * uv_scale, wp.z * uv_scale)
                    else:
                        l[uv_lay].uv = (wp.x * uv_scale, wp.z * uv_scale)

        sharp_edges = [e for e in bm.edges if e.is_manifold and e.calc_face_angle(0.0) > thresh]
        if sharp_edges:
            bmesh.ops.split_edges(bm, edges=sharp_edges)
        for f in bm.faces:
            f.smooth = True
        bm.normal_update()
        bm.to_mesh(me)
        bm.free()
        me.update()


def create_fluted_cylinder_drum(name, cx, cy, r_base, z_bot, z_top, num_flutes, flute_depth, mat, coll):
    segs = num_flutes * 4
    pts = [(cx + math.cos(2 * math.pi * k / segs) * (r_base - flute_depth * (0.5 - 0.5 * math.cos(num_flutes * 2 * math.pi * k / segs))), cy + math.sin(2 * math.pi * k / segs) * (r_base - flute_depth * (0.5 - 0.5 * math.cos(num_flutes * 2 * math.pi * k / segs)))) for k in range(segs)]
    return extrude_closed_2d_slab(name, pts, z_bot, z_top, mat, coll, bevel_top=0.010)


def create_sculpted_planter(name, cx, cy, z_floor, mat_pot, mat_gold, mat_soil, mat_bark, mat_leaf, coll, scale_f=1.0, mat_leaf_young=None):
    create_annular_ring(f"{name}_GoldBaseRing", cx, cy, 0.22 * scale_f, 0.262 * scale_f, z_floor, z_floor + 0.020 * scale_f, mat_gold, coll, segs=36)
    create_fluted_cylinder_drum(f"{name}_Pot", cx, cy, 0.245 * scale_f, z_floor + 0.015 * scale_f, z_floor + 0.48 * scale_f, 28, 0.008 * scale_f, mat_pot, coll)
    create_annular_ring(f"{name}_GoldRim", cx, cy, 0.21 * scale_f, 0.258 * scale_f, z_floor + 0.46 * scale_f, z_floor + 0.505 * scale_f, mat_gold, coll, segs=36)

    bpy.ops.mesh.primitive_cylinder_add(radius=0.215 * scale_f, depth=0.03 * scale_f, location=(cx, cy, z_floor + 0.465 * scale_f), vertices=32)
    soil = bpy.context.active_object
    soil.name = f"{name}_Soil"
    soil.data.materials.append(mat_soil)
    set_collection(soil, coll)

    # Smooth decorative river stones on potting soil bed
    for pb_i in range(12):
        pa = 2.0 * math.pi * pb_i / 12.0 + (pb_i % 3) * 0.14
        pr = (0.075 + 0.045 * (pb_i % 3)) * scale_f
        ps = (0.024 + 0.008 * (pb_i % 2)) * scale_f
        bpy.ops.mesh.primitive_uv_sphere_add(radius=ps, location=(cx + math.cos(pa) * pr, cy + math.sin(pa) * pr, z_floor + 0.482 * scale_f), segments=16, ring_count=10)
        peb = bpy.context.active_object
        peb.name = f"{name}_Pebble_{pb_i+1}"
        peb.scale = (1.35, 0.92, 0.45)
        peb.rotation_euler = (0, 0, pa + 0.4)
        peb.data.materials.append(mat_pot)
        set_collection(peb, coll)

    # Gnarled multi-tier organic trunk + 5 primary limbs + 15 delicate sub-twigs
    bm_b = bmesh.new()

    def _add_limb(p0, p1, r0, r1, segs=12):
        d_vec = p1 - p0
        if d_vec.length < 1e-4:
            return
        d = d_vec.normalized()
        ref = Vector((0, 0, 1)) if abs(d.z) < 0.92 else Vector((1, 0, 0))
        u = d.cross(ref).normalized()
        v = d.cross(u).normalized()
        r0s = [bm_b.verts.new(p0 + (u * math.cos(2 * math.pi * k / segs) + v * math.sin(2 * math.pi * k / segs)) * r0) for k in range(segs)]
        r1s = [bm_b.verts.new(p1 + (u * math.cos(2 * math.pi * k / segs) + v * math.sin(2 * math.pi * k / segs)) * r1) for k in range(segs)]
        for k in range(segs):
            nk = (k + 1) % segs
            bm_b.faces.new((r0s[k], r0s[nk], r1s[nk], r1s[k]))
        bm_b.faces.new(r1s)

    base = Vector((cx, cy, z_floor + 0.46 * scale_f))
    t_pts = [
        base,
        base + Vector((0.020 * scale_f, -0.014 * scale_f, 0.16 * scale_f)),
        base + Vector((-0.016 * scale_f, 0.022 * scale_f, 0.34 * scale_f)),
        base + Vector((0.008 * scale_f, -0.006 * scale_f, 0.50 * scale_f)),
    ]
    t_rads = [0.032 * scale_f, 0.025 * scale_f, 0.019 * scale_f, 0.013 * scale_f]
    for ti in range(len(t_pts) - 1):
        _add_limb(t_pts[ti], t_pts[ti + 1], t_rads[ti], t_rads[ti + 1], segs=14)

    twig_clusters = []
    for b_i in range(5):
        ba = math.radians(b_i * 72.0 + 18.0)
        b_start = t_pts[2] if b_i % 2 == 0 else t_pts[3]
        b_len = (0.24 + 0.05 * (b_i % 2)) * scale_f
        b_rise = (0.19 + 0.06 * ((b_i + 1) % 3)) * scale_f
        b_mid = b_start + Vector((math.cos(ba) * b_len * 0.55, math.sin(ba) * b_len * 0.55, b_rise * 0.55))
        b_end = b_start + Vector((math.cos(ba) * b_len, math.sin(ba) * b_len, b_rise))
        _add_limb(b_start, b_mid, 0.013 * scale_f, 0.009 * scale_f, segs=10)
        _add_limb(b_mid, b_end, 0.009 * scale_f, 0.005 * scale_f, segs=8)
        twig_clusters.append((b_end, ba, b_i % 2 == 0))
        for tw_s in (-1, 1):
            t_ang = ba + tw_s * 0.58
            t_start = b_mid if tw_s < 0 else b_end
            t_end = t_start + Vector((math.cos(t_ang) * 0.14 * scale_f, math.sin(t_ang) * 0.14 * scale_f, (0.10 + 0.04 * (tw_s + 1)) * scale_f))
            _add_limb(t_start, t_end, 0.006 * scale_f, 0.0028 * scale_f, segs=8)
            twig_clusters.append((t_end, t_ang, (b_i + tw_s) % 3 == 0))

    # Apex crown shoot
    apex = t_pts[3] + Vector((-0.01 * scale_f, 0.015 * scale_f, 0.24 * scale_f))
    _add_limb(t_pts[3], apex, 0.012 * scale_f, 0.004 * scale_f, segs=10)
    twig_clusters.append((apex, 0.5, True))

    bmesh.ops.recalc_face_normals(bm_b, faces=bm_b.faces)
    m_bark = bpy.data.meshes.new(f"{name}_Branches_Mesh")
    bm_b.to_mesh(m_bark)
    bm_b.free()
    o_bark = bpy.data.objects.new(f"{name}_Branches", m_bark)
    o_bark.data.materials.append(mat_bark)
    set_collection(o_bark, coll)

    # 180+ multi-quad arched botanical Ficus leaves fanned naturally around every twig cluster
    bm_lf = bmesh.new()
    leaf_faces_young = []
    for cl_idx, (c_pos, base_ang, is_young_tip) in enumerate(twig_clusters):
        n_leaves = 12
        for l_i in range(n_leaves):
            tier = l_i // 4
            la = base_ang + (2.0 * math.pi * (l_i % 4) / 4.0) + tier * 0.55 + cl_idx * 0.3
            r_off = (0.015 + 0.032 * tier) * scale_f
            l_len = (0.125 + 0.025 * ((l_i + cl_idx) % 3)) * scale_f
            l_wid = l_len * 0.38
            dz_arch = (0.022 - 0.016 * tier) * scale_f
            droop = (-0.018 - 0.012 * tier) * scale_f
            org = c_pos + Vector((math.cos(la) * r_off * 0.6, math.sin(la) * r_off * 0.6, (tier - 0.7) * 0.032 * scale_f))
            d_xy = Vector((math.cos(la), math.sin(la), 0.0)).normalized()
            s_xy = Vector((-math.sin(la), math.cos(la), 0.0)).normalized()

            p_stem = org + d_xy * (0.010 * scale_f)
            p_mid = org + d_xy * (l_len * 0.50) + Vector((0, 0, dz_arch))
            p_tip = org + d_xy * l_len + Vector((0, 0, droop))
            p_l = org + d_xy * (l_len * 0.46) + s_xy * (l_wid * 0.5) + Vector((0, 0, dz_arch + 0.009 * scale_f))
            p_r = org + d_xy * (l_len * 0.46) - s_xy * (l_wid * 0.5) + Vector((0, 0, dz_arch + 0.009 * scale_f))

            v_st = bm_lf.verts.new(p_stem)
            v_md = bm_lf.verts.new(p_mid)
            v_tp = bm_lf.verts.new(p_tip)
            v_lf = bm_lf.verts.new(p_l)
            v_rt = bm_lf.verts.new(p_r)
            f1 = bm_lf.faces.new((v_st, v_lf, v_tp, v_md))
            f2 = bm_lf.faces.new((v_st, v_md, v_tp, v_rt))
            if is_young_tip and tier == 0:
                leaf_faces_young.extend([f1, f2])

    bmesh.ops.recalc_face_normals(bm_lf, faces=bm_lf.faces)
    for f_y in leaf_faces_young:
        f_y.material_index = 1
    m_lf = bpy.data.meshes.new(f"{name}_Leaves_Mesh")
    bm_lf.to_mesh(m_lf)
    bm_lf.free()
    o_lf = bpy.data.objects.new(f"{name}_Leaves", m_lf)
    o_lf.data.materials.append(mat_leaf)
    o_lf.data.materials.append(mat_leaf_young if mat_leaf_young else mat_leaf)
    set_collection(o_lf, coll)


def create_segmented_curved_sofa(name, cx, cy, r_in, r_out, a0_deg, a1_deg, z_floor, n_segments, mat_plinth, mat_leather, mat_pillow_a, mat_pillow_b, coll):
    create_curved_arc_extrusion(f"{name}_Plinth", cx, cy, r_in + 0.05, r_out - 0.03, a0_deg + 1, a1_deg - 1, z_floor, z_floor + 0.095, mat_plinth, coll, steps=44, bevel=0.012)
    span = (a1_deg - a0_deg) / n_segments
    gap = 1.4
    for k in range(n_segments):
        sa0, sa1 = a0_deg + k * span + gap * 0.5, a0_deg + (k + 1) * span - gap * 0.5
        create_curved_arc_extrusion(f"{name}_SeatBase_{k+1}", cx, cy, r_in + 0.02, r_out - 0.02, sa0, sa1, z_floor + 0.095, z_floor + 0.25, mat_leather, coll, steps=18, bevel=0.025)
        create_curved_arc_extrusion(f"{name}_SeatCushion_{k+1}", cx, cy, r_in, r_out - 0.015, sa0, sa1, z_floor + 0.23, z_floor + 0.40, mat_leather, coll, steps=20, bevel=0.055)
        create_curved_arc_extrusion(f"{name}_BackCushion_{k+1}", cx, cy, r_out - 0.30, r_out, sa0, sa1, z_floor + 0.36, z_floor + 0.82, mat_leather, coll, steps=20, bevel=0.055)
        if k < n_segments - 1:
            p_ang = math.radians(a0_deg + (k + 1) * span)
            pr = r_out - 0.40
            bpy.ops.mesh.primitive_uv_sphere_add(radius=0.22, location=(cx + math.cos(p_ang) * pr, cy + math.sin(p_ang) * pr, z_floor + 0.53), segments=28, ring_count=18)
            pil = bpy.context.active_object
            pil.name = f"{name}_Pillow_{k+1}"
            pil.scale = (0.36, 0.82, 0.72)
            pil.rotation_euler = (0, math.radians(-22), p_ang + math.radians(14 if k % 2 == 0 else -14))
            pil.data.materials.append(mat_pillow_a if k % 2 == 0 else mat_pillow_b)
            set_collection(pil, coll)

    for a_deg, a_lbl in [(a0_deg + 2.2, "Arm_Start"), (a1_deg - 2.2, "Arm_End")]:
        a = math.radians(a_deg)
        r_mid = (r_in + r_out) * 0.5
        bpy.ops.mesh.primitive_cube_add(size=1.0, location=(cx + math.cos(a) * r_mid, cy + math.sin(a) * r_mid, z_floor + 0.34))
        arm = bpy.context.active_object
        arm.name = f"{name}_{a_lbl}"
        arm.scale = (r_out - r_in - 0.05, 0.16, 0.44)
        arm.rotation_euler = (0, 0, a)
        arm.data.materials.append(mat_leather)
        set_collection(arm, coll)
        bpy.ops.mesh.primitive_cylinder_add(radius=0.085, depth=r_out - r_in - 0.06, location=(cx + math.cos(a) * r_mid, cy + math.sin(a) * r_mid, z_floor + 0.56), vertices=28)
        bol = bpy.context.active_object
        bol.name = f"{name}_{a_lbl}_Bolster"
        bol.rotation_euler = (0, math.pi * 0.5, a)
        bol.data.materials.append(mat_leather)
        set_collection(bol, coll)


def create_detailed_chair(name, loc, rot_z, mat_seat, mat_chrome, mat_dark, coll, style="office"):
    x, y, z = loc
    if style == "stool":
        bpy.ops.mesh.primitive_cylinder_add(radius=0.22, depth=0.028, location=(x, y, z + 0.014), vertices=44)
        base = bpy.context.active_object
        base.name = f"{name}_Base"
        base.data.materials.append(mat_chrome)
        set_collection(base, coll)
        bpy.ops.mesh.primitive_cylinder_add(radius=0.025, depth=0.68, location=(x, y, z + 0.35), vertices=24)
        stem = bpy.context.active_object
        stem.name = f"{name}_Stem"
        stem.data.materials.append(mat_chrome)
        set_collection(stem, coll)
        bpy.ops.mesh.primitive_torus_add(major_radius=0.17, minor_radius=0.013, location=(x, y, z + 0.28), major_segments=36, minor_segments=14)
        f_ring = bpy.context.active_object
        f_ring.name = f"{name}_Footring"
        f_ring.data.materials.append(mat_chrome)
        set_collection(f_ring, coll)
        bpy.ops.mesh.primitive_cylinder_add(radius=0.21, depth=0.078, location=(x, y, z + 0.71), vertices=44)
        seat = bpy.context.active_object
        seat.name = f"{name}_Seat"
        seat.data.materials.append(mat_seat)
        set_collection(seat, coll)
        bpy.ops.mesh.primitive_torus_add(major_radius=0.195, minor_radius=0.022, location=(x, y, z + 0.735), major_segments=44, minor_segments=14)
        rim_s = bpy.context.active_object
        rim_s.name = f"{name}_SeatRim"
        rim_s.data.materials.append(mat_seat)
        set_collection(rim_s, coll)
        create_curved_arc_extrusion(f"{name}_Back", x, y, 0.165, 0.22, math.degrees(rot_z) + 115, math.degrees(rot_z) + 245, z + 0.74, z + 0.94, mat_seat, coll, steps=24, bevel=0.022)
    else:
        for k in range(5):
            sa = rot_z + 2 * math.pi * k / 5.0
            bpy.ops.mesh.primitive_cube_add(size=1.0, location=(x + math.cos(sa) * 0.14, y + math.sin(sa) * 0.14, z + 0.04))
            sp = bpy.context.active_object
            sp.name = f"{name}_StarLeg_{k+1}"
            sp.scale = (0.28, 0.032, 0.025)
            sp.rotation_euler = (0, 0, sa)
            sp.data.materials.append(mat_chrome)
            set_collection(sp, coll)
            bpy.ops.mesh.primitive_cylinder_add(radius=0.022, depth=0.028, location=(x + math.cos(sa) * 0.26, y + math.sin(sa) * 0.26, z + 0.015), vertices=14)
            wh = bpy.context.active_object
            wh.name = f"{name}_Caster_{k+1}"
            wh.data.materials.append(mat_dark)
            set_collection(wh, coll)
        bpy.ops.mesh.primitive_cylinder_add(radius=0.028, depth=0.38, location=(x, y, z + 0.23), vertices=18)
        stem = bpy.context.active_object
        stem.name = f"{name}_Lift"
        stem.data.materials.append(mat_chrome)
        set_collection(stem, coll)
        seat_pts = build_rounded_corner_points([(-0.22, -0.225), (0.22, -0.225), (0.22, 0.225), (-0.22, 0.225)], 0.09, closed=True, arc_steps=8)
        extrude_closed_2d_slab(f"{name}_Seat", [(x + px * math.cos(rot_z) - py * math.sin(rot_z), y + px * math.sin(rot_z) + py * math.cos(rot_z)) for (px, py) in seat_pts], z + 0.40, z + 0.48, mat_seat, coll, bevel_top=0.025)
        create_curved_arc_extrusion(f"{name}_Back", x + math.cos(rot_z) * 0.18, y + math.sin(rot_z) * 0.18, 0.36, 0.425, math.degrees(rot_z) + 148, math.degrees(rot_z) + 212, z + 0.48, z + 0.96, mat_seat, coll, steps=14, bevel=0.022)
        bpy.ops.mesh.primitive_cube_add(size=1.0, location=(x - math.cos(rot_z) * 0.24, y - math.sin(rot_z) * 0.24, z + 0.66))
        spine = bpy.context.active_object
        spine.name = f"{name}_ChromeSpine"
        spine.scale = (0.026, 0.055, 0.42)
        spine.rotation_euler = (0, 0, rot_z)
        spine.data.materials.append(mat_chrome)
        set_collection(spine, coll)
        for side_s in [-0.245, 0.245]:
            ax, ay = x - math.sin(rot_z) * side_s, y + math.cos(rot_z) * side_s
            bpy.ops.mesh.primitive_cube_add(size=1.0, location=(ax, ay, z + 0.56))
            av = bpy.context.active_object
            av.name = f"{name}_Arm_{side_s:.1f}"
            av.scale = (0.03, 0.03, 0.20)
            av.rotation_euler = (0, 0, rot_z)
            av.data.materials.append(mat_chrome)
            set_collection(av, coll)
            bpy.ops.mesh.primitive_cube_add(size=1.0, location=(ax, ay, z + 0.65))
            ap = bpy.context.active_object
            ap.name = f"{name}_ArmPad_{side_s:.1f}"
            ap.scale = (0.28, 0.055, 0.026)
            ap.rotation_euler = (0, 0, rot_z)
            ap.data.materials.append(mat_dark)
            set_collection(ap, coll)


def create_detailed_console_station(name, cx, cy, r_mid, a0_deg, a1_deg, z_floor, mat_body, mat_top, mat_gold, mat_neon, mat_screen, mat_dark, mat_chrome, mat_seat, coll, num_screens=2, add_stools=True, mat_led_ok=None):
    if mat_led_ok is None:
        mat_led_ok = mat_neon
    create_curved_arc_extrusion(f"{name}_Kick", cx, cy, r_mid - 0.22, r_mid + 0.22, a0_deg + 2, a1_deg - 2, z_floor, z_floor + 0.06, mat_gold, coll, steps=28, bevel=0.0)
    create_curved_arc_extrusion(f"{name}_UnderGlow", cx, cy, r_mid - 0.24, r_mid + 0.24, a0_deg + 3, a1_deg - 3, z_floor + 0.06, z_floor + 0.085, mat_neon, coll, steps=28, bevel=0.0)
    create_curved_arc_extrusion(f"{name}_Body", cx, cy, r_mid - 0.26, r_mid + 0.26, a0_deg + 1, a1_deg - 1, z_floor + 0.085, z_floor + 0.88, mat_body, coll, steps=32, bevel=0.015)
    create_curved_arc_extrusion(f"{name}_CounterTop", cx, cy, r_mid - 0.31, r_mid + 0.31, a0_deg, a1_deg, z_floor + 0.88, z_floor + 0.94, mat_top, coll, steps=32, bevel=0.02)

    # Under-desk recessed telemetry server rack / controller plate with status LEDs
    ang_mid_k = math.radians((a0_deg + a1_deg) * 0.5)
    rx_s, ry_s = cx + math.cos(ang_mid_k) * (r_mid + 0.265), cy + math.sin(ang_mid_k) * (r_mid + 0.265)
    bpy.ops.mesh.primitive_cube_add(size=1.0, location=(rx_s, ry_s, z_floor + 0.44))
    rack_p = bpy.context.active_object
    rack_p.name = f"{name}_RackPanel"
    rack_p.scale = (0.016, 0.44, 0.32)
    rack_p.rotation_euler = (0, 0, ang_mid_k)
    rack_p.data.materials.append(mat_dark)
    set_collection(rack_p, coll)
    for l_off in [-0.14, 0.0, 0.14]:
        bpy.ops.mesh.primitive_cube_add(size=1.0, location=(rx_s - math.sin(ang_mid_k) * l_off + math.cos(ang_mid_k) * 0.009, ry_s + math.cos(ang_mid_k) * l_off + math.sin(ang_mid_k) * 0.009, z_floor + 0.54))
        rled = bpy.context.active_object
        rled.name = f"{name}_RackLED_{l_off:.2f}"
        rled.scale = (0.008, 0.06, 0.010)
        rled.rotation_euler = (0, 0, ang_mid_k)
        rled.data.materials.append(mat_led_ok if l_off == 0.0 else mat_neon)
        set_collection(rled, coll)

    # Interactive Desktop Smart Control Tablet Kiosk (replacing plain block rack)
    end_a = math.radians(a0_deg + 8)
    tx_k, ty_k = cx + math.cos(end_a) * r_mid, cy + math.sin(end_a) * r_mid
    bpy.ops.mesh.primitive_cube_add(size=1.0, location=(tx_k, ty_k, z_floor + 0.965))
    tdock = bpy.context.active_object
    tdock.name = f"{name}_TabletDock"
    tdock.scale = (0.11, 0.15, 0.05)
    tdock.rotation_euler = (0, 0, end_a)
    tdock.data.materials.append(mat_chrome)
    set_collection(tdock, coll)
    bpy.ops.mesh.primitive_cube_add(size=1.0, location=(tx_k, ty_k, z_floor + 1.03))
    tbez = bpy.context.active_object
    tbez.name = f"{name}_TabletHousing"
    tbez.scale = (0.014, 0.21, 0.14)
    tbez.rotation_euler = (0, math.radians(32), end_a)
    tbez.data.materials.append(mat_dark)
    set_collection(tbez, coll)
    create_uv_flat_panel(
        f"{name}_TabletScreen", (tx_k - math.cos(end_a) * 0.010, ty_k - math.sin(end_a) * 0.010, z_floor + 1.033),
        (0.006, 0.19, 0.12), (0.0, math.radians(32), end_a), mat_screen, coll, uv_face="Y_Z"
    )

    for m_i in range(num_screens):
        frac = (m_i + 1) / (num_screens + 1)
        ang = math.radians(a0_deg + (a1_deg - a0_deg) * frac)
        mx, my = cx + math.cos(ang) * r_mid, cy + math.sin(ang) * r_mid
        ca, sa = math.cos(ang), math.sin(ang)

        # Articulated two-stage ergonomic chrome monitor arm (post + collar + cantilever VESA boom)
        px_b, py_b = mx + ca * 0.11, my + sa * 0.11
        bpy.ops.mesh.primitive_cylinder_add(radius=0.022, depth=0.22, location=(px_b, py_b, z_floor + 1.05), vertices=20)
        arm = bpy.context.active_object
        arm.name = f"{name}_ArmPost_{m_i+1}"
        arm.data.materials.append(mat_chrome)
        set_collection(arm, coll)
        bpy.ops.mesh.primitive_cylinder_add(radius=0.036, depth=0.018, location=(px_b, py_b, z_floor + 0.949), vertices=24)
        grom = bpy.context.active_object
        grom.name = f"{name}_ArmGrommet_{m_i+1}"
        grom.data.materials.append(mat_dark)
        set_collection(grom, coll)
        bpy.ops.mesh.primitive_cube_add(size=1.0, location=(mx + ca * 0.072, my + sa * 0.072, z_floor + 1.145))
        boom = bpy.context.active_object
        boom.name = f"{name}_ArmBoom_{m_i+1}"
        boom.scale = (0.095, 0.032, 0.028)
        boom.rotation_euler = (0, math.radians(-16), ang)
        boom.data.materials.append(mat_chrome)
        set_collection(boom, coll)

        # Ultra-slim Display Housing + Stepped Rear Electronic Backpack + VESA Spine + Heat Louvers
        bpy.ops.mesh.primitive_cube_add(size=1.0, location=(mx, my, z_floor + 1.15))
        bez = bpy.context.active_object
        bez.name = f"{name}_Bezel_{m_i+1}"
        bez.scale = (0.024, 0.58, 0.34)
        bez.rotation_euler = (0, math.radians(-18), ang)
        bez.data.materials.append(mat_dark)
        set_collection(bez, coll)

        bpy.ops.mesh.primitive_cube_add(size=1.0, location=(mx + ca * 0.020, my + sa * 0.020, z_floor + 1.145))
        bpack = bpy.context.active_object
        bpack.name = f"{name}_RearElectronicsPod_{m_i+1}"
        bpack.scale = (0.026, 0.36, 0.21)
        bpack.rotation_euler = (0, math.radians(-18), ang)
        bpack.data.materials.append(mat_dark)
        set_collection(bpack, coll)

        bpy.ops.mesh.primitive_cube_add(size=1.0, location=(mx + ca * 0.036, my + sa * 0.036, z_floor + 1.15))
        vesa = bpy.context.active_object
        vesa.name = f"{name}_VESAHinge_{m_i+1}"
        vesa.scale = (0.020, 0.11, 0.11)
        vesa.rotation_euler = (0, math.radians(-18), ang)
        vesa.data.materials.append(mat_chrome)
        set_collection(vesa, coll)

        bpy.ops.mesh.primitive_cube_add(size=1.0, location=(mx + ca * 0.035, my + sa * 0.035, z_floor + 1.22))
        spine_l = bpy.context.active_object
        spine_l.name = f"{name}_RearStatusLight_{m_i+1}"
        spine_l.scale = (0.008, 0.012, 0.08)
        spine_l.rotation_euler = (0, math.radians(-18), ang)
        spine_l.data.materials.append(mat_neon)
        set_collection(spine_l, coll)

        for vent_z in [1.20, 1.218]:
            bpy.ops.mesh.primitive_cube_add(size=1.0, location=(mx + ca * 0.032, my + sa * 0.032, z_floor + vent_z))
            vl = bpy.context.active_object
            vl.name = f"{name}_VentLouver_{m_i+1}_{vent_z:.3f}"
            vl.scale = (0.010, 0.26, 0.008)
            vl.rotation_euler = (0, math.radians(-18), ang)
            vl.data.materials.append(mat_chrome)
            set_collection(vl, coll)

        # UV-mapped crisp display screen right on front of tilted monitor housing
        fx, fy = mx - ca * 0.014, my - sa * 0.014
        create_uv_flat_panel(
            f"{name}_Screen_{m_i+1}", (fx, fy, z_floor + 1.155), (0.008, 0.54, 0.30),
            (0.0, math.radians(-18), ang), mat_screen, coll, uv_face="Y_Z"
        )

        # Precision Optical Webcam + Lens Barrel + Emerald Status LED atop Bezel
        cam_cx, cam_cy = mx - ca * 0.048, my - sa * 0.048
        bpy.ops.mesh.primitive_cube_add(size=1.0, location=(cam_cx, cam_cy, z_floor + 1.328))
        cam_b = bpy.context.active_object
        cam_b.name = f"{name}_WebcamBody_{m_i+1}"
        cam_b.scale = (0.026, 0.115, 0.022)
        cam_b.rotation_euler = (0, math.radians(-18), ang)
        cam_b.data.materials.append(mat_dark)
        set_collection(cam_b, coll)
        bpy.ops.mesh.primitive_cylinder_add(radius=0.009, depth=0.016, location=(cam_cx - ca * 0.014, cam_cy - sa * 0.014, z_floor + 1.326), vertices=16)
        lens_c = bpy.context.active_object
        lens_c.name = f"{name}_WebcamLens_{m_i+1}"
        lens_c.rotation_euler = (0, math.pi * 0.5 - math.radians(18), ang)
        lens_c.data.materials.append(mat_chrome)
        set_collection(lens_c, coll)
        bpy.ops.mesh.primitive_uv_sphere_add(radius=0.0038, location=(cam_cx - ca * 0.014 - sa * 0.024, cam_cy - sa * 0.014 + ca * 0.024, z_floor + 1.328), segments=10, ring_count=6)
        wled = bpy.context.active_object
        wled.name = f"{name}_WebcamLED_{m_i+1}"
        wled.data.materials.append(mat_led_ok)
        set_collection(wled, coll)

        # Desktop Workpad + Backlit Mechanical Keybank Keyboard + Contoured Wireless Mouse
        kx, ky = cx + ca * (r_mid - 0.14), cy + sa * (r_mid - 0.14)
        bpy.ops.mesh.primitive_cube_add(size=1.0, location=(kx - sa * 0.06, ky + ca * 0.06, z_floor + 0.942))
        mat_p = bpy.context.active_object
        mat_p.name = f"{name}_DeskPad_{m_i+1}"
        mat_p.scale = (0.20, 0.54, 0.004)
        mat_p.rotation_euler = (0, 0, ang)
        mat_p.data.materials.append(mat_dark)
        set_collection(mat_p, coll)

        bpy.ops.mesh.primitive_cube_add(size=1.0, location=(kx, ky, z_floor + 0.948))
        kb = bpy.context.active_object
        kb.name = f"{name}_KeyboardChassis_{m_i+1}"
        kb.scale = (0.128, 0.33, 0.010)
        kb.rotation_euler = (0, 0, ang)
        kb.data.materials.append(mat_chrome)
        set_collection(kb, coll)
        bpy.ops.mesh.primitive_cube_add(size=1.0, location=(kx, ky, z_floor + 0.945))
        kbl = bpy.context.active_object
        kbl.name = f"{name}_KeyboardBacklight_{m_i+1}"
        kbl.scale = (0.132, 0.334, 0.004)
        kbl.rotation_euler = (0, 0, ang)
        kbl.data.materials.append(mat_neon)
        set_collection(kbl, coll)
        for kr_off, kr_w in [(-0.042, 0.018), (-0.018, 0.020), (0.008, 0.020), (0.036, 0.022)]:
            bpy.ops.mesh.primitive_cube_add(size=1.0, location=(kx + ca * kr_off, ky + sa * kr_off, z_floor + 0.955))
            krow = bpy.context.active_object
            krow.name = f"{name}_KeyRow_{m_i+1}_{kr_off:.3f}"
            krow.scale = (kr_w, 0.305, 0.008)
            krow.rotation_euler = (0, 0, ang)
            krow.data.materials.append(mat_dark)
            set_collection(krow, coll)

        msx, msy = kx - sa * 0.23, ky + ca * 0.23
        bpy.ops.mesh.primitive_uv_sphere_add(radius=0.048, location=(msx, msy, z_floor + 0.944), segments=20, ring_count=12)
        mouse = bpy.context.active_object
        mouse.name = f"{name}_MouseBody_{m_i+1}"
        mouse.scale = (1.15, 0.65, 0.42)
        mouse.rotation_euler = (0, 0, ang)
        mouse.data.materials.append(mat_dark)
        set_collection(mouse, coll)
        bpy.ops.mesh.primitive_cylinder_add(radius=0.008, depth=0.012, location=(msx - ca * 0.018, msy - sa * 0.018, z_floor + 0.958), vertices=14)
        mwhl = bpy.context.active_object
        mwhl.name = f"{name}_MouseWheel_{m_i+1}"
        mwhl.rotation_euler = (math.pi * 0.5, 0, ang)
        mwhl.data.materials.append(mat_neon)
        set_collection(mwhl, coll)

        if add_stools:
            sx, sy = cx + math.cos(ang) * (r_mid - 0.62), cy + math.sin(ang) * (r_mid - 0.62)
            create_detailed_chair(f"{name}_Stool_{m_i+1}", (sx, sy, z_floor), ang, mat_seat, mat_chrome, mat_dark, coll, style="stool")


def create_curved_video_wall_segments(name, cx, cy, r_in, a0_deg, a1_deg, z_bot, z_top, num_panels, mat_bezel, mat_screen, mat_chrome, mat_neon, coll):
    span = (a1_deg - a0_deg) / num_panels
    gap = 0.9
    create_curved_arc_extrusion(f"{name}_RearFrame", cx, cy, r_in + 0.04, r_in + 0.095, a0_deg, a1_deg, z_bot - 0.04, z_top + 0.04, mat_bezel, coll, steps=28, bevel=0.01)
    create_curved_arc_extrusion(f"{name}_RearGlow", cx, cy, r_in + 0.09, r_in + 0.11, a0_deg + 1, a1_deg - 1, z_bot + 0.04, z_top - 0.04, mat_neon, coll, steps=24, bevel=0.0)
    # Center VESA rear controller unit + cable conduits behind curved panoramic wall
    a_mid = (a0_deg + a1_deg) * 0.5
    create_curved_arc_extrusion(f"{name}_TopAlertBar", cx, cy, r_in + 0.005, r_in + 0.06, a_mid - 11, a_mid + 11, z_top + 0.05, z_top + 0.10, mat_bezel, coll, steps=16, bevel=0.004)
    create_curved_arc_extrusion(f"{name}_TopAlertOpticsGlow", cx, cy, r_in - 0.004, r_in + 0.010, a_mid - 7, a_mid + 7, z_top + 0.068, z_top + 0.082, mat_neon, coll, steps=12, bevel=0.0)
    for p_i in range(num_panels):
        pa0, pa1 = a0_deg + p_i * span + gap * 0.5, a0_deg + (p_i + 1) * span - gap * 0.5
        create_curved_arc_extrusion(f"{name}_PanelScreen_{p_i+1}", cx, cy, r_in, r_in + 0.045, pa0, pa1, z_bot, z_top, mat_screen, coll, steps=16, bevel=0.005, add_uv=True, flip_u=True)
        # Rear VESA Electronics Controller Box behind each curved video panel
        pm_a = math.radians((pa0 + pa1) * 0.5)
        bpy.ops.mesh.primitive_cube_add(size=1.0, location=(cx + math.cos(pm_a) * (r_in + 0.115), cy + math.sin(pm_a) * (r_in + 0.115), (z_bot + z_top) * 0.5))
        cbox = bpy.context.active_object
        cbox.name = f"{name}_RearControllerBox_{p_i+1}"
        cbox.scale = (0.045, 0.34, 0.38)
        cbox.rotation_euler = (0, 0, pm_a)
        cbox.data.materials.append(mat_bezel)
        set_collection(cbox, coll)
    for f_i in [0.15, 0.5, 0.85]:
        a = math.radians(a0_deg + (a1_deg - a0_deg) * f_i)
        bpy.ops.mesh.primitive_cylinder_add(radius=0.025, depth=z_bot - 0.14, location=(cx + math.cos(a) * (r_in + 0.07), cy + math.sin(a) * (r_in + 0.07), 0.14 + (z_bot - 0.14) * 0.5), vertices=24)
        st = bpy.context.active_object
        st.name = f"{name}_Strut_{f_i:.2f}"
        st.data.materials.append(mat_chrome)
        set_collection(st, coll)


# ==============================================================================
# MAIN SCENE CONSTRUCTION (V10 PHOTOREALISTIC PBR + REF-MATCHED 1080P ARCHVIZ)
# ==============================================================================

def create_tripo_stand_v10():
    bpy.ops.wm.read_factory_settings(use_empty=True)
    scene = bpy.context.scene
    scene.unit_settings.system = 'METRIC'
    scene.unit_settings.length_unit = 'METERS'

    def get_coll(name):
        if name in bpy.data.collections:
            return bpy.data.collections[name]
        c = bpy.data.collections.new(name)
        scene.collection.children.link(c)
        return c

    coll_platform = get_coll("00_Platform_and_Boulevard")
    coll_core     = get_coll("01_Central_LED_Core_and_Halos")
    coll_nw       = get_coll("02_NW_IT_Command_Bay")
    coll_ne       = get_coll("03_NE_OT_Diorama_Bay")
    coll_sw       = get_coll("04_SW_Visitor_Lounge_Bar")
    coll_se       = get_coll("05_SE_Boardroom_VIP_Majlis")
    coll_lights   = get_coll("06_Cameras_and_Lighting")

    # --------------------------------------------------------------------------
    # 1. SYNTHESIZE & PACK HIGH-RES UI + SURFACE PBR TEXTURES
    # --------------------------------------------------------------------------
    out_dir = os.environ.get("TRIPO_OUT_DIR", r"C:\Users\KetanChandekar\Downloads\github")
    os.makedirs(out_dir, exist_ok=True)
    tex_dir = os.path.join(out_dir, "tripo_stand_v10_textures")
    imgs = generate_all_ui_textures(tex_dir)

    mats = {}

    def make_pbr(name, base_color=(0.9, 0.9, 0.9, 1.0), roughness=0.25, metallic=0.0, alpha=1.0, transmission=0.0, emit_col=None, emit_str=1.0, coat=0.0, sheen=0.0, bump_scale=0.0, bump_str=0.04):
        mat = bpy.data.materials.new(name=name)
        mat.use_nodes = True
        nt = mat.node_tree
        nodes, links = nt.nodes, nt.links
        bsdf = nodes.get("Principled BSDF")
        bsdf.inputs["Base Color"].default_value = base_color
        bsdf.inputs["Roughness"].default_value = roughness
        bsdf.inputs["Metallic"].default_value = metallic
        if "Alpha" in bsdf.inputs:
            bsdf.inputs["Alpha"].default_value = alpha
        if "Transmission Weight" in bsdf.inputs:
            bsdf.inputs["Transmission Weight"].default_value = transmission
        if "Coat Weight" in bsdf.inputs and coat > 0.0:
            bsdf.inputs["Coat Weight"].default_value = coat
        if "Sheen Weight" in bsdf.inputs and sheen > 0.0:
            bsdf.inputs["Sheen Weight"].default_value = sheen
        if emit_col and "Emission Color" in bsdf.inputs:
            bsdf.inputs["Emission Color"].default_value = emit_col
            bsdf.inputs["Emission Strength"].default_value = emit_str
        if bump_scale > 0.0:
            tc = nodes.new("ShaderNodeTexCoord")
            ns = nodes.new("ShaderNodeTexNoise")
            ns.inputs["Scale"].default_value = bump_scale
            ns.inputs["Detail"].default_value = 6.0
            ns.inputs["Roughness"].default_value = 0.65
            links.new(tc.outputs["Object"], ns.inputs["Vector"])
            bmp = nodes.new("ShaderNodeBump")
            bmp.inputs["Strength"].default_value = bump_str
            bmp.inputs["Distance"].default_value = 0.004
            links.new(ns.outputs["Fac"], bmp.inputs["Height"])
            links.new(bmp.outputs["Normal"], bsdf.inputs["Normal"])
        if alpha < 0.99:
            if hasattr(mat, "surface_render_method"):
                mat.surface_render_method = 'BLENDED'
            elif hasattr(mat, "blend_method"):
                mat.blend_method = 'BLEND'
        mats[name] = mat
        return mat

    def make_textured_pbr(name, image_obj, roughness=0.35, metallic=0.0, coat=0.0, sheen=0.0, bump_str=0.08, bump_dist=0.004):
        """Creates a photorealistic PBR material with UV-mapped PNG color + Cycles bump/roughness detail."""
        mat = bpy.data.materials.new(name=name)
        mat.use_nodes = True
        nt = mat.node_tree
        nodes, links = nt.nodes, nt.links
        bsdf = nodes.get("Principled BSDF")
        bsdf.inputs["Metallic"].default_value = metallic
        if "Coat Weight" in bsdf.inputs and coat > 0.0:
            bsdf.inputs["Coat Weight"].default_value = coat
        if "Sheen Weight" in bsdf.inputs and sheen > 0.0:
            bsdf.inputs["Sheen Weight"].default_value = sheen

        tex_node = nodes.new("ShaderNodeTexImage")
        tex_node.image = image_obj
        links.new(tex_node.outputs["Color"], bsdf.inputs["Base Color"])

        if bump_str > 0.0:
            bmp = nodes.new("ShaderNodeBump")
            bmp.inputs["Strength"].default_value = bump_str
            bmp.inputs["Distance"].default_value = bump_dist
            links.new(tex_node.outputs["Color"], bmp.inputs["Height"])
            links.new(bmp.outputs["Normal"], bsdf.inputs["Normal"])

        rmp = nodes.new("ShaderNodeMapRange")
        rmp.inputs["From Min"].default_value = 0.0
        rmp.inputs["From Max"].default_value = 1.0
        rmp.inputs["To Min"].default_value = max(0.05, roughness - 0.10)
        rmp.inputs["To Max"].default_value = min(0.98, roughness + 0.10)
        links.new(tex_node.outputs["Color"], rmp.inputs["Value"])
        links.new(rmp.outputs["Result"], bsdf.inputs["Roughness"])

        mats[name] = mat
        return mat

    def make_emissive_image_mat(name, image_obj, emit_strength=2.2, roughness=0.08, is_transparent=False):
        """Creates a UV-mapped crisp digital UI display shader compatible with Cycles, EEVEE, and glTF/GLB."""
        mat = bpy.data.materials.new(name=name)
        mat.use_nodes = True
        nt = mat.node_tree
        nodes, links = nt.nodes, nt.links
        bsdf = nodes.get("Principled BSDF")
        bsdf.inputs["Roughness"].default_value = roughness
        bsdf.inputs["Metallic"].default_value = 0.05

        tex_node = nodes.new("ShaderNodeTexImage")
        tex_node.image = image_obj
        links.new(tex_node.outputs["Color"], bsdf.inputs["Base Color"])
        if "Emission Color" in bsdf.inputs:
            links.new(tex_node.outputs["Color"], bsdf.inputs["Emission Color"])
            if is_transparent:
                pw = nodes.new("ShaderNodeMath")
                pw.operation = 'POWER'
                pw.inputs[1].default_value = 2.4
                links.new(tex_node.outputs["Alpha"], pw.inputs[0])
                mul = nodes.new("ShaderNodeMath")
                mul.operation = 'MULTIPLY'
                mul.inputs[1].default_value = emit_strength * 2.2
                links.new(pw.outputs["Value"], mul.inputs[0])
                links.new(mul.outputs["Value"], bsdf.inputs["Emission Strength"])
            else:
                bsdf.inputs["Emission Strength"].default_value = emit_strength
        if is_transparent:
            if "Alpha" in bsdf.inputs:
                links.new(tex_node.outputs["Alpha"], bsdf.inputs["Alpha"])
            if hasattr(mat, "surface_render_method"):
                mat.surface_render_method = 'BLENDED'
            elif hasattr(mat, "blend_method"):
                mat.blend_method = 'BLEND'
        mats[name] = mat
        return mat

    make_textured_pbr("Mat_Concrete_Hall", imgs["Tex_Concrete_Hall"], roughness=0.80, bump_str=0.14, bump_dist=0.005)
    make_pbr("Mat_Obsidian_Boulevard", (0.010, 0.012, 0.016, 1.0), roughness=0.11, metallic=0.08, coat=0.65, bump_scale=28.0, bump_str=0.015)
    make_pbr("Mat_Void_Black", (0.004, 0.004, 0.005, 1.0), roughness=0.96, metallic=0.0)
    make_pbr("Mat_Deck_White_Resin", (0.92, 0.925, 0.935, 1.0), roughness=0.15, metallic=0.02, coat=0.35, bump_scale=24.0, bump_str=0.012)
    make_pbr("Mat_Corian_White", (0.945, 0.95, 0.955, 1.0), roughness=0.20, coat=0.20, bump_scale=35.0, bump_str=0.012)
    make_pbr("Mat_Champagne_Gold", (0.78, 0.64, 0.42, 1.0), roughness=0.22, metallic=0.94, bump_scale=120.0, bump_str=0.018)
    make_pbr("Mat_Mashrabiya_Gold", (0.82, 0.67, 0.40, 1.0), roughness=0.23, metallic=0.93, bump_scale=90.0, bump_str=0.02)
    make_pbr("Mat_Halo_Metallic", (0.24, 0.27, 0.30, 1.0), roughness=0.20, metallic=0.90, coat=0.25, bump_scale=110.0, bump_str=0.015)
    make_pbr("Mat_Dark_Metal", (0.065, 0.075, 0.088, 1.0), roughness=0.26, metallic=0.86, bump_scale=85.0, bump_str=0.02)
    make_pbr("Mat_TouchTable_Charcoal", (0.035, 0.040, 0.048, 1.0), roughness=0.42, metallic=0.12, coat=0.08, bump_scale=65.0, bump_str=0.015)
    make_pbr("Mat_Chrome", (0.92, 0.93, 0.95, 1.0), roughness=0.07, metallic=0.98)
    make_pbr("Mat_Glass_Boardroom", (0.30, 0.44, 0.46, 1.0), roughness=0.03, metallic=0.05, alpha=0.24, transmission=0.74, coat=0.40)
    make_pbr("Mat_Glass_Diorama", (0.75, 0.90, 0.92, 1.0), roughness=0.02, alpha=0.18, transmission=0.84, coat=0.35)
    make_pbr("Mat_Holo_Glass_Cyan", (0.42, 0.78, 0.86, 1.0), roughness=0.03, alpha=0.28, transmission=0.82, coat=0.50)
    make_pbr("Mat_Glass_Diorama_Tint", (0.14, 0.56, 0.68, 1.0), roughness=0.06, metallic=0.15, alpha=0.58, transmission=0.55, emit_col=(0.04, 0.35, 0.45, 1.0), emit_str=0.4)
    make_pbr("Mat_City_HoloCenter", (0.12, 0.84, 0.96, 1.0), roughness=0.04, metallic=0.10, alpha=0.86, transmission=0.35, emit_col=(0.14, 0.88, 1.0, 1.0), emit_str=1.65)
    make_pbr("Mat_Champagne_Pad", (0.62, 0.54, 0.40, 1.0), roughness=0.32, metallic=0.62, bump_scale=95.0, bump_str=0.012)
    make_textured_pbr("Mat_Leather_Cream", imgs["Tex_Leather_CreamGrain"], roughness=0.48, sheen=0.35, bump_str=0.08, bump_dist=0.002)
    make_pbr("Mat_Leather_Taupe", (0.22, 0.18, 0.16, 1.0), roughness=0.46, sheen=0.35, bump_scale=80.0, bump_str=0.05)
    make_pbr("Mat_Pillow_Gold", (0.72, 0.58, 0.36, 1.0), roughness=0.60, sheen=0.55, bump_scale=110.0, bump_str=0.06)
    make_textured_pbr("Mat_Wood_Walnut", imgs["Tex_Wood_Walnut"], roughness=0.32, coat=0.25, bump_str=0.08, bump_dist=0.003)
    make_textured_pbr("Mat_Wood_Majlis", imgs["Tex_Wood_OakSlats"], roughness=0.36, coat=0.15, bump_str=0.07, bump_dist=0.003)
    make_textured_pbr("Mat_Wood_Slats", imgs["Tex_Wood_OakSlats"], roughness=0.38, bump_str=0.08, bump_dist=0.003)
    make_pbr("Mat_Soil_Dark", (0.09, 0.06, 0.04, 1.0), roughness=0.95, bump_scale=45.0, bump_str=0.18)
    make_pbr("Mat_Botanical_Leaf", (0.11, 0.34, 0.14, 1.0), roughness=0.36, coat=0.28, sheen=0.22, bump_scale=60.0, bump_str=0.05)
    make_pbr("Mat_Botanical_Leaf_Young", (0.24, 0.48, 0.16, 1.0), roughness=0.32, coat=0.32, sheen=0.25, bump_scale=70.0, bump_str=0.04)
    make_textured_pbr("Mat_Rug_Sand", imgs["Tex_Rug_Woven"], roughness=0.84, sheen=0.75, bump_str=0.14, bump_dist=0.003)
    make_textured_pbr("Mat_Marble_White", imgs["Tex_Marble_Calacatta"], roughness=0.10, coat=0.45, bump_str=0.03, bump_dist=0.002)
    make_pbr("Mat_Diorama_Green", (0.10, 0.34, 0.12, 1.0), roughness=0.68, bump_scale=60.0, bump_str=0.06)
    make_pbr("Mat_Diorama_Tree", (0.07, 0.25, 0.10, 1.0), roughness=0.65, bump_scale=45.0, bump_str=0.08)
    make_pbr("Mat_City_Building", (0.12, 0.16, 0.21, 1.0), roughness=0.24, metallic=0.72, coat=0.25)
    make_pbr("Mat_City_SmokedGlass", (0.05, 0.24, 0.32, 1.0), roughness=0.06, metallic=0.38, coat=0.85)
    make_pbr("Mat_Porcelain", (0.96, 0.96, 0.97, 1.0), roughness=0.08, coat=0.45)
    make_pbr("Mat_Amber_Bottle", (0.45, 0.18, 0.04, 1.0), roughness=0.05, alpha=0.75, transmission=0.65, coat=0.35)
    make_pbr("Mat_Neon_Cyan", (0.0, 0.74, 0.95, 1.0), roughness=0.10, emit_col=(0.0, 0.78, 0.98, 1.0), emit_str=3.2)
    make_pbr("Mat_Neon_Turquoise", (0.0, 0.84, 0.76, 1.0), roughness=0.10, emit_col=(0.0, 0.86, 0.78, 1.0), emit_str=2.8)
    make_pbr("Mat_Emerald_LED", (0.10, 0.96, 0.42, 1.0), roughness=0.10, emit_col=(0.10, 0.96, 0.42, 1.0), emit_str=3.5)
    make_pbr("Mat_Warm_Lamp", (1.0, 0.75, 0.38, 1.0), roughness=0.20, emit_col=(1.0, 0.72, 0.34, 1.0), emit_str=5.2)

    # Crisp Texture-Mapped UI Screen & Waterfall Materials
    make_emissive_image_mat("Mat_Cylinder_Waterfall", imgs["Tex_Core_Waterfall_LED"], emit_strength=2.6, roughness=0.14)
    make_emissive_image_mat("Mat_Radar_UI", imgs["Tex_Screen_CyberRadar"], emit_strength=2.2, roughness=0.06)
    make_emissive_image_mat("Mat_SCADA_UI", imgs["Tex_Screen_SCADA_Telemetry"], emit_strength=2.0, roughness=0.06)
    make_emissive_image_mat("Mat_Glass_Holo", imgs["Tex_Screen_Holo_Overlay"], emit_strength=2.0, roughness=0.04, is_transparent=True)
    make_emissive_image_mat("Mat_Brand_Signage", imgs["Tex_Brand_Signage"], emit_strength=1.7, roughness=0.10)
    make_emissive_image_mat("Mat_Executive_UI", imgs["Tex_Screen_Executive_Brief"], emit_strength=2.0, roughness=0.06)

    # --------------------------------------------------------------------------
    # 2. PLATFORM BASE, BOULEVARD, DECKS, UPLIGHTS & THRESHOLDS
    # --------------------------------------------------------------------------
    bpy.ops.mesh.primitive_cube_add(size=1.0, location=(0, 0, 0.015))
    edge_glow = bpy.context.active_object
    edge_glow.name = "Stand_Perimeter_Cyan_Glow"
    edge_glow.scale = (20.14, 20.14, 0.03)
    edge_glow.data.materials.append(mats["Mat_Neon_Cyan"])
    set_collection(edge_glow, coll_platform)

    bpy.ops.mesh.primitive_cube_add(size=1.0, location=(0, 0, 0.065))
    obsidian_base = bpy.context.active_object
    obsidian_base.name = "Boulevard_Obsidian_Base_20x20m"
    obsidian_base.scale = (20.0, 20.0, 0.07)
    obsidian_base.data.materials.append(mats["Mat_Obsidian_Boulevard"])
    set_collection(obsidian_base, coll_platform)

    for idx, (rad, r_scl) in enumerate([(1.94, 1.0), (2.22, 1.0), (2.50, 0.9735), (2.78, 0.9636)]):
        create_annular_ring(f"Center_Floor_Ring_{idx+1}", 0, 0, rad - 0.008, rad + 0.008, 0.099, 0.104, mats["Mat_Neon_Cyan"], coll_platform, segs=96)
        if r_scl != 1.0:
            bpy.data.objects[f"Center_Floor_Ring_{idx+1}"].scale = (r_scl, r_scl, r_scl)

    for sx, sy in [(-1, 1), (1, 1), (1, -1), (-1, -1)]:
        for t_idx, offset in enumerate([1.28, 0.92]):
            r_fil = 4.60 - offset
            pts_track = [(offset, 9.96), (offset, 4.60)]
            pts_track.extend(arc_points(4.60, 4.60, r_fil, math.pi, 1.5 * math.pi, steps=22)[1:-1])
            pts_track.extend([(4.60, offset), (9.96, offset)])
            pts_mirrored = [(sx * x, sy * y) for (x, y) in pts_track]
            extrude_2d_ribbon_strip(f"Boulevard_Swept_Track_{sx}_{sy}_{t_idx}", pts_mirrored, 0.011, 0.099, 0.104, mats["Mat_Neon_Cyan"], coll_platform)

    for e_i, (ux, uy) in enumerate([(-1.45, 9.65), (1.45, 9.65), (-1.45, -9.65), (1.45, -9.65), (9.65, -1.45), (9.65, 1.45), (-9.65, -1.45), (-9.65, 1.45)]):
        bpy.ops.mesh.primitive_cylinder_add(radius=0.095, depth=0.015, location=(ux, uy, 0.102), vertices=18)
        bz = bpy.context.active_object
        bz.name = f"Entry_Floor_UplightBezel_{e_i+1}"
        bz.data.materials.append(mats["Mat_Champagne_Gold"])
        set_collection(bz, coll_platform)
        bpy.ops.mesh.primitive_cylinder_add(radius=0.068, depth=0.018, location=(ux, uy, 0.103), vertices=16)
        gl = bpy.context.active_object
        gl.name = f"Entry_Floor_UplightGlow_{e_i+1}"
        gl.data.materials.append(mats["Mat_Neon_Cyan"])
        set_collection(gl, coll_platform)

    # Anodized Aluminum Threshold Bars across all 4 Boulevard Entrances
    for th_name, loc, rot_z in [
        ("Threshold_North", (0.0, 9.94, 0.101), 0.0),
        ("Threshold_South", (0.0, -9.94, 0.101), 0.0),
        ("Threshold_East",  (9.94, 0.0, 0.101), math.pi * 0.5),
        ("Threshold_West",  (-9.94, 0.0, 0.101), math.pi * 0.5),
    ]:
        bpy.ops.mesh.primitive_cube_add(size=1.0, location=loc)
        thr = bpy.context.active_object
        thr.name = th_name
        thr.scale = (3.30, 0.14, 0.012)
        thr.rotation_euler = (0, 0, rot_z)
        thr.data.materials.append(mats["Mat_Champagne_Gold"])
        set_collection(thr, coll_platform)

    deck_ne_raw = [(1.65, 4.60), (1.65, 10.0), (10.0, 10.0), (10.0, 1.65), (4.60, 1.65)]
    deck_ne_rounded = build_rounded_corner_points(deck_ne_raw, [0.0, 0.65, 1.85, 0.65, 0.0], closed=False, arc_steps=14)
    deck_ne_loop = deck_ne_rounded + arc_points(4.60, 4.60, 2.95, 1.5 * math.pi, math.pi, steps=24)[1:-1]

    deck_ne_glow_raw = [(1.71, 4.62), (1.71, 9.94), (9.94, 9.94), (9.94, 1.71), (4.62, 1.71)]
    deck_ne_glow_r = build_rounded_corner_points(deck_ne_glow_raw, [0.0, 0.60, 1.80, 0.60, 0.0], closed=False, arc_steps=12)
    deck_ne_glow_loop = deck_ne_glow_r + arc_points(4.62, 4.62, 2.91, 1.5 * math.pi, math.pi, steps=20)[1:-1]

    z_deck = 0.155
    for q_name, sx, sy, q_coll in [
        ("Deck_NW_IT_Security", -1,  1, coll_nw), ("Deck_NE_OT_Security",  1,  1, coll_ne),
        ("Deck_SW_Visitor_Lounge", -1, -1, coll_sw), ("Deck_SE_Executive_Haven", 1, -1, coll_se),
    ]:
        q_pts = [(sx * x, sy * y) for (x, y) in deck_ne_loop]
        qg_pts = [(sx * x, sy * y) for (x, y) in deck_ne_glow_loop]
        if sx * sy < 0:
            q_pts = list(reversed(q_pts))
            qg_pts = list(reversed(qg_pts))
        extrude_closed_2d_slab(f"{q_name}_UnderGlow", qg_pts, 0.098, 0.118, mats["Mat_Neon_Cyan"], q_coll, bevel_top=0.0)
        extrude_closed_2d_slab(q_name, q_pts, 0.115, z_deck, mats["Mat_Deck_White_Resin"], q_coll, bevel_top=0.012)
        inlay_pts = [(sx * x, sy * y) for (x, y) in arc_points(4.60, 4.60, 2.70, math.pi + 0.15, 1.5 * math.pi - 0.15, steps=18)]
        extrude_2d_ribbon_strip(f"{q_name}_ThresholdInlay", inlay_pts, 0.018, z_deck - 0.002, z_deck + 0.003, mats["Mat_Champagne_Gold"], q_coll)

    # --------------------------------------------------------------------------
    # 3. CENTRAL 360° FOUNTAIN CORE, WATERFALL TOWER & HALO CHANDELIER
    # --------------------------------------------------------------------------
    create_annular_ring("Core_Base_Step1_Dark", 0, 0, 1.70, 2.02, 0.10, 0.18, mats["Mat_Dark_Metal"], coll_core, segs=72)
    create_annular_ring("Core_Base_Step2_Gold", 0, 0, 1.65, 1.92, 0.18, 0.28, mats["Mat_Champagne_Gold"], coll_core, segs=72)
    create_annular_ring("Core_Base_WaterTrough_Glow", 0, 0, 1.68, 1.85, 0.28, 0.34, mats["Mat_Neon_Cyan"], coll_core, segs=72)
    create_annular_ring("Core_Base_LowerClampingRing", 0, 0, 1.68, 1.77, 0.34, 0.42, mats["Mat_Dark_Metal"], coll_core, segs=72)

    create_hollow_cylinder_core("Core_Tower", 0.0, 0.0, 1.72, 1.48, 0.42, 5.12, mats["Mat_Cylinder_Waterfall"], mats["Mat_Void_Black"], mats["Mat_Dark_Metal"], mats["Mat_Champagne_Gold"], coll_core, segs=72)
    create_annular_ring("Core_Base_WaterRipple_Outer", 0, 0, 1.85, 1.98, 0.14, 0.19, mats["Mat_Glass_Diorama_Tint"], coll_core, segs=72)
    create_annular_ring("Core_Top_Rim_Dark", 0, 0, 1.47, 1.77, 5.08, 5.16, mats["Mat_Halo_Metallic"], coll_core, segs=72, bevel_outer=0.008)
    create_annular_ring("Core_Top_Rim_CyanLED", 0, 0, 1.74, 1.78, 5.10, 5.14, mats["Mat_Neon_Cyan"], coll_core, segs=72)
    create_annular_ring("Core_Inner_Top_CoveGlow", 0, 0, 1.45, 1.48, 4.92, 4.96, mats["Mat_Neon_Cyan"], coll_core, segs=64)

    # 8 Illuminated Boulevard Entrance Edge Wayfinding Bollards
    for eb_i, (ex_b, ey_b, erot) in enumerate([
        (-1.62, 9.76, 0.0), (1.62, 9.76, 0.0), (-1.62, -9.76, 0.0), (1.62, -9.76, 0.0),
        (9.76, -1.62, math.pi * 0.5), (9.76, 1.62, math.pi * 0.5), (-9.76, -1.62, math.pi * 0.5), (-9.76, 1.62, math.pi * 0.5),
    ]):
        bpy.ops.mesh.primitive_cube_add(size=1.0, location=(ex_b, ey_b, 0.36))
        eb = bpy.context.active_object
        eb.name = f"Entry_Wayfinding_Pylon_{eb_i+1}"
        eb.scale = (0.08, 0.08, 0.52)
        eb.rotation_euler = (0, 0, erot)
        eb.data.materials.append(mats["Mat_Dark_Metal"])
        set_collection(eb, coll_platform)
        bpy.ops.mesh.primitive_cube_add(size=1.0, location=(ex_b, ey_b, 0.59))
        eb_cap = bpy.context.active_object
        eb_cap.name = f"Entry_Wayfinding_Cap_{eb_i+1}"
        eb_cap.scale = (0.09, 0.09, 0.04)
        eb_cap.rotation_euler = (0, 0, erot)
        eb_cap.data.materials.append(mats["Mat_Neon_Cyan"])
        set_collection(eb_cap, coll_platform)

    for h_i, (r_in, r_out) in enumerate([(2.00, 2.24), (2.42, 2.66), (2.84, 3.08), (3.26, 3.50)]):
        z_h = 5.42 + h_i * 0.035
        create_annular_ring(f"Halo_Titanium_Body_{h_i+1}", 0, 0, r_in, r_out, z_h + 0.035, z_h + 0.145, mats["Mat_Halo_Metallic"], coll_core, segs=72, bevel_outer=0.01)
        create_annular_ring(f"Halo_Gold_Accent_{h_i+1}", 0, 0, r_out - 0.025, r_out + 0.005, z_h + 0.135, z_h + 0.155, mats["Mat_Champagne_Gold"], coll_core, segs=72)
        create_annular_ring(f"Halo_Cyan_Diffuser_{h_i+1}", 0, 0, r_in + 0.025, r_out - 0.025, z_h, z_h + 0.038, mats["Mat_Neon_Cyan"], coll_core, segs=72)

    for a_deg in [22.5, 67.5, 112.5, 157.5, 202.5, 247.5, 292.5, 337.5]:
        a = math.radians(a_deg)
        bpy.ops.mesh.primitive_cube_add(size=1.0, location=(math.cos(a) * 2.75, math.sin(a) * 2.75, 5.56))
        st = bpy.context.active_object
        st.name = f"Halo_Radial_Truss_{a_deg:.1f}"
        st.scale = (1.65, 0.055, 0.055)
        st.rotation_euler = (0, 0, a)
        st.data.materials.append(mats["Mat_Dark_Metal"])
        set_collection(st, coll_core)
        bpy.ops.mesh.primitive_cube_add(size=1.0, location=(math.cos(a) * 2.75, math.sin(a) * 2.75, 5.595))
        st_g = bpy.context.active_object
        st_g.name = f"Halo_Radial_TrussGold_{a_deg:.1f}"
        st_g.scale = (1.62, 0.028, 0.018)
        st_g.rotation_euler = (0, 0, a)
        st_g.data.materials.append(mats["Mat_Champagne_Gold"])
        set_collection(st_g, coll_core)
        for r_spot in [2.12, 2.96]:
            bpy.ops.mesh.primitive_cylinder_add(radius=0.045, depth=0.09, location=(math.cos(a) * r_spot, math.sin(a) * r_spot, 5.38), vertices=14)
            sp_can = bpy.context.active_object
            sp_can.name = f"Halo_Spotlight_{a_deg:.1f}_{r_spot:.1f}"
            sp_can.data.materials.append(mats["Mat_Dark_Metal"])
            set_collection(sp_can, coll_core)
            bpy.ops.mesh.primitive_cylinder_add(radius=0.028, depth=0.012, location=(math.cos(a) * r_spot, math.sin(a) * r_spot, 5.332), vertices=12)
            sp_led = bpy.context.active_object
            sp_led.name = f"Halo_SpotlightLED_{a_deg:.1f}_{r_spot:.1f}"
            sp_led.data.materials.append(mats["Mat_Warm_Lamp"])
            set_collection(sp_led, coll_core)

    for c_i, (cx, cy, c_len) in enumerate([
        (2.40, 1.80, 5.8), (-2.40, 1.80, 5.8), (2.40, -1.80, 5.8), (-2.40, -1.80, 5.8),
        (0.0, 3.38, 5.2), (0.0, -3.38, 5.2), (3.38, 0.0, 5.2), (-3.38, 0.0, 5.2),
    ]):
        bpy.ops.mesh.primitive_cylinder_add(radius=0.011, depth=c_len, location=(cx, cy, 5.56 + c_len * 0.5), vertices=10)
        cab = bpy.context.active_object
        cab.name = f"Ceiling_Rigging_Cable_{c_i+1}"
        cab.data.materials.append(mats["Mat_Dark_Metal"])
        set_collection(cab, coll_core)
        bpy.ops.mesh.primitive_cylinder_add(radius=0.028, depth=0.14, location=(cx, cy, 5.66), vertices=12)
        cpl = bpy.context.active_object
        cpl.name = f"Cable_Turnbuckle_{c_i+1}"
        cpl.data.materials.append(mats["Mat_Chrome"])
        set_collection(cpl, coll_core)

    # --------------------------------------------------------------------------
    # 4. 4 QUADRANT PERIMETER WALLS, BRANDING PLAQUES, MASHRABIYA & TOTEMS
    # --------------------------------------------------------------------------
    wall_ne_raw = [(1.94, 4.75), (1.94, 9.70), (9.70, 9.70), (9.70, 1.94), (4.75, 1.94)]
    wall_ne_path = build_rounded_corner_points(wall_ne_raw, [0.0, 0.55, 1.65, 0.55, 0.0], closed=False, arc_steps=16)

    def smooth_taper_end(arc_s, total_s, base_h=2.20, end_h=1.25, taper_m=0.55):
        if arc_s < taper_m:
            t = arc_s / taper_m
            return end_h + (base_h - end_h) * (t * t * (3 - 2 * t))
        if (total_s - arc_s) < taper_m:
            t = (total_s - arc_s) / taper_m
            return end_h + (base_h - end_h) * (t * t * (3 - 2 * t))
        return base_h

    def smooth_dip_interval(val, start_lo, start_hi, end_lo, end_hi, high_h, low_h):
        if val <= start_lo or val >= end_hi:
            return high_h
        if val < start_hi:
            t = (val - start_lo) / (start_hi - start_lo)
            return high_h - (high_h - low_h) * (t * t * (3 - 2 * t))
        if val <= end_lo:
            return low_h
        t = (val - end_lo) / (end_hi - end_lo)
        return low_h + (high_h - low_h) * (t * t * (3 - 2 * t))

    create_profiled_ribbon_wall("NW_Perimeter_Wall", [(-x, y) for (x, y) in wall_ne_path], 0.24, z_deck, lambda x, y, s, ts: smooth_taper_end(s, ts, 2.20, 1.38), mats["Mat_Corian_White"], mats["Mat_Champagne_Gold"], mats["Mat_Neon_Cyan"], mats["Mat_Dark_Metal"], coll_nw)
    create_profiled_ribbon_wall("NE_Perimeter_Wall", wall_ne_path, 0.24, z_deck, lambda x, y, s, ts: smooth_taper_end(s, ts, 2.20, 1.38), mats["Mat_Corian_White"], mats["Mat_Champagne_Gold"], mats["Mat_Neon_Cyan"], mats["Mat_Dark_Metal"], coll_ne)

    sw_raw = [(-4.75, -1.94), (-9.70, -1.94), (-9.70, -9.70), (-1.94, -9.70), (-1.94, -4.75)]
    sw_path = build_rounded_corner_points(sw_raw, [0.0, 0.55, 1.65, 0.55, 0.0], closed=False, arc_steps=16)
    create_profiled_ribbon_wall("SW_Perimeter_Wall", sw_path, 0.24, z_deck, lambda x, y, s, ts: smooth_dip_interval(x, -7.75, -7.15, -3.95, -3.35, smooth_taper_end(s, ts, 2.20, 1.20), 0.56) if y < -9.20 else smooth_taper_end(s, ts, 2.20, 1.20), mats["Mat_Corian_White"], mats["Mat_Champagne_Gold"], mats["Mat_Neon_Cyan"], mats["Mat_Dark_Metal"], coll_sw)

    se_raw = [(4.75, -1.94), (9.70, -1.94), (9.70, -9.70), (1.94, -9.70), (1.94, -4.75)]
    se_path = build_rounded_corner_points(se_raw, [0.0, 0.55, 1.65, 0.55, 0.0], closed=False, arc_steps=16)
    create_profiled_ribbon_wall("SE_Perimeter_Wall", se_path, 0.24, z_deck, lambda x, y, s, ts: smooth_dip_interval(x, 2.95, 3.55, 7.35, 7.95, smooth_taper_end(s, ts, 2.20, 1.25), 0.42) if y < -9.20 else smooth_taper_end(s, ts, 2.20, 1.25), mats["Mat_Corian_White"], mats["Mat_Champagne_Gold"], mats["Mat_Neon_Cyan"], mats["Mat_Dark_Metal"], coll_se)

    se_south_mash_pts = [(3.35 + (7.55 - 3.35) * (k / 16), -9.70) for k in range(17)]
    se_mash = create_mashrabiya_curved_lattice("SE_South_Window_Mashrabiya", se_south_mash_pts, z_deck + 0.42, z_deck + 2.20, 0.08, mats["Mat_Mashrabiya_Gold"], coll_se, n_diag_u=30, n_diag_v=8, add_stars=True)
    se_mash.location.x = -1.9093
    se_mash.scale.x = 1.334

    # Matching intricate gold filigree mesh in symmetrical SW South facade window cutout!
    sw_south_mash_pts = [(-7.35 + (-3.75 - (-7.35)) * (k / 16), -9.70) for k in range(17)]
    sw_mash = create_mashrabiya_curved_lattice("SW_South_Window_Mashrabiya", sw_south_mash_pts, z_deck + 0.56, z_deck + 2.20, 0.08, mats["Mat_Mashrabiya_Gold"], coll_sw, n_diag_u=28, n_diag_v=7, add_stars=True)
    sw_mash.location.x = 3.1197
    sw_mash.scale.x = 1.5536

    # Matching interior boulevard portal filigree accent screens across all 4 quadrants
    for pf_name, pf_pts, pf_coll in [
        ("NW_Portal_Filigree_Screen", [(-2.12, 4.95), (-2.12, 6.15)], coll_nw),
        ("NE_Portal_Filigree_Screen", [( 2.12, 6.15), ( 2.12, 4.95)], coll_ne),
        ("SW_Portal_Filigree_Screen", [(-2.12, -6.15), (-2.12, -4.95)], coll_sw),
        ("SE_Portal_Filigree_Screen", [( 2.12, -4.95), ( 2.12, -6.15)], coll_se),
    ]:
        create_mashrabiya_curved_lattice(pf_name, pf_pts, z_deck + 0.06, z_deck + 2.08, 0.045, mats["Mat_Mashrabiya_Gold"], pf_coll, n_diag_u=12, n_diag_v=8, add_stars=True)

    # Illuminated Exterior Architectural Brand Header Plaques on Outer Pavilion Walls
    brand_plaques = [
        ("BrandPlaque_NW_N", (-5.80,  9.83, z_deck + 1.52), (0, 0, math.pi), coll_nw),
        ("BrandPlaque_NE_N", ( 5.80,  9.83, z_deck + 1.52), (0, 0, math.pi), coll_ne),
        ("BrandPlaque_SW_W", (-9.83, -5.50, z_deck + 1.52), (0, 0, math.pi * 0.5), coll_sw),
        ("BrandPlaque_SE_E", ( 9.83, -5.50, z_deck + 1.52), (0, 0, -math.pi * 0.5), coll_se),
    ]
    for b_name, bloc, brot, bcoll in brand_plaques:
        create_uv_flat_panel(b_name, bloc, (1.85, 0.03, 0.46), brot, mats["Mat_Brand_Signage"], bcoll, uv_face="X_Z")

    # 4 Interactive Zone Entry Totem Signs (with UV holographic overlay screen + biometric NFC scanner hardware)
    for t_name, (tx, ty), trot, tcoll in [
        ("Totem_NW_IT", (-2.35, 4.45), math.radians(45), coll_nw),
        ("Totem_NE_OT", ( 2.35, 4.45), math.radians(-45), coll_ne),
        ("Totem_SW_Lounge", (-2.35, -4.45), math.radians(135), coll_sw),
        ("Totem_SE_VIP", ( 2.35, -4.45), math.radians(-135), coll_se),
    ]:
        dx_f, dy_f = math.cos(trot), math.sin(trot)
        dx_s, dy_s = -dy_f, dx_f
        bpy.ops.mesh.primitive_cube_add(size=1.0, location=(tx, ty, z_deck + 0.018))
        t_base = bpy.context.active_object
        t_base.name = f"{t_name}_BaseFoot"
        t_base.scale = (0.20, 0.44, 0.036)
        t_base.rotation_euler = (0, 0, trot)
        t_base.data.materials.append(mats["Mat_Champagne_Gold"])
        set_collection(t_base, tcoll)

        bpy.ops.mesh.primitive_cube_add(size=1.0, location=(tx, ty, z_deck + 0.66))
        tb = bpy.context.active_object
        tb.name = f"{t_name}_Plinth"
        tb.scale = (0.14, 0.38, 1.28)
        tb.rotation_euler = (0, 0, trot)
        tb.data.materials.append(mats["Mat_Dark_Metal"])
        set_collection(tb, tcoll)

        for side_s in [-1, 1]:
            bpy.ops.mesh.primitive_cube_add(size=1.0, location=(tx + dx_s * side_s * 0.195, ty + dy_s * side_s * 0.195, z_deck + 0.72))
            rail = bpy.context.active_object
            rail.name = f"{t_name}_ChromeBlade_{'L' if side_s < 0 else 'R'}"
            rail.scale = (0.15, 0.016, 1.26)
            rail.rotation_euler = (0, 0, trot)
            rail.data.materials.append(mats["Mat_Chrome"])
            set_collection(rail, tcoll)

        # Tilted top NFC/RFID reader + optical sensor pod
        bpy.ops.mesh.primitive_cube_add(size=1.0, location=(tx + dx_f * 0.03, ty + dy_f * 0.03, z_deck + 1.32))
        cap_pod = bpy.context.active_object
        cap_pod.name = f"{t_name}_ScannerPod"
        cap_pod.scale = (0.18, 0.36, 0.055)
        cap_pod.rotation_euler = (0, math.radians(16), trot)
        cap_pod.data.materials.append(mats["Mat_Dark_Metal"])
        set_collection(cap_pod, tcoll)

        bpy.ops.mesh.primitive_cube_add(size=1.0, location=(tx + dx_f * 0.042, ty + dy_f * 0.042, z_deck + 1.348))
        nfc_pad = bpy.context.active_object
        nfc_pad.name = f"{t_name}_NFC_GlowRing"
        nfc_pad.scale = (0.11, 0.24, 0.012)
        nfc_pad.rotation_euler = (0, math.radians(16), trot)
        nfc_pad.data.materials.append(mats["Mat_Neon_Cyan"])
        set_collection(nfc_pad, tcoll)

        # Front status LED + Rear perforated cooling louvers
        bpy.ops.mesh.primitive_cylinder_add(radius=0.010, depth=0.018, location=(tx + dx_f * 0.072, ty + dy_f * 0.072, z_deck + 1.18), vertices=12)
        t_led = bpy.context.active_object
        t_led.name = f"{t_name}_StatusLED"
        t_led.rotation_euler = (0, math.pi * 0.5, trot)
        t_led.data.materials.append(mats["Mat_Emerald_LED"])
        set_collection(t_led, tcoll)

        for v_i in range(4):
            bpy.ops.mesh.primitive_cube_add(size=1.0, location=(tx - dx_f * 0.073, ty - dy_f * 0.073, z_deck + 0.34 + v_i * 0.045))
            lvr = bpy.context.active_object
            lvr.name = f"{t_name}_RearVent_{v_i+1}"
            lvr.scale = (0.012, 0.24, 0.012)
            lvr.rotation_euler = (0, 0, trot)
            lvr.data.materials.append(mats["Mat_Chrome"])
            set_collection(lvr, tcoll)

        create_uv_flat_panel(f"{t_name}_HoloBlade", (tx, ty, z_deck + 0.72), (0.04, 0.32, 1.15), (0, 0, trot), mats["Mat_Glass_Holo"], tcoll, uv_face="Y_Z")

    # --------------------------------------------------------------------------
    # 5. QUADRANT NW: SCULPTED SADDLE TOUCH TABLE & FLOOR-MOUNTED GLASS STELES (IMAGE 2 MATCH)
    # --------------------------------------------------------------------------
    ang_nw = math.radians(48)
    c_nw, s_nw = math.cos(ang_nw), math.sin(ang_nw)

    # Slim cyan cove light line along interior curved wall floor seam behind NW steles
    nw_cove_pts = [(-x * 0.985 - 0.04, y * 0.985 - 0.04) for (x, y) in wall_ne_path[6:-6]]
    extrude_2d_ribbon_strip("NW_Wall_BaseboardCyanCove", nw_cove_pts, 0.012, z_deck + 0.012, z_deck + 0.036, mats["Mat_Neon_Cyan"], coll_nw)

    def _hourglass_pts(rx_s, ry_s, pinch=0.18, n_pts=72):
        res = []
        for k in range(n_pts):
            t = 2.0 * math.pi * k / n_pts
            px = math.cos(t) * rx_s
            waist = 1.0 - pinch * math.exp(-((px / (rx_s * 0.40)) ** 2))
            py = math.sin(t) * ry_s * waist
            res.append((-5.6 + px * c_nw - py * s_nw, 5.6 + px * s_nw + py * c_nw))
        return res

    # Continuous sculpted white Corian saddle body with arched side knee-recesses & end pedestals
    bm_tt = bmesh.new()
    n_u_tt = 80
    rings_tt = []
    # Build vertical profile from bottom arch-skirt up to beveled tabletop rim
    # z_prof normalized 0..1 -> (z, inset_xy)
    z_prof_pts = [
        (0.00, 0.045),
        (0.18, 0.015),
        (0.50, 0.000),
        (0.76, 0.000),
        (0.88, 0.010),
        (0.96, 0.030),
        (1.00, 0.065),
    ]
    rx_top, ry_top, pinch_tt = 1.24, 0.63, 0.18
    for frac_z, ins_xy in z_prof_pts:
        ring = []
        for k in range(n_u_tt):
            t = 2.0 * math.pi * k / n_u_tt
            cx_n = math.cos(t)
            sy_n = math.sin(t)
            # Bottom curve: sweeps to floor z_deck at both ends (|cx_n| >= 0.68), arches high over middle waist (|cx_n| < 0.68)
            arch_u = min(1.0, abs(cx_n) / 0.68)
            z_bot_u = z_deck + 0.56 * (math.cos(arch_u * math.pi * 0.5) ** 1.25)
            z_cur = z_bot_u + (z_deck + 0.77 - z_bot_u) * frac_z
            px = cx_n * max(0.20, rx_top - ins_xy)
            waist = 1.0 - pinch_tt * math.exp(-((px / (rx_top * 0.40)) ** 2))
            py = sy_n * max(0.12, ry_top - ins_xy) * waist
            wx = -5.6 + px * c_nw - py * s_nw
            wy = 5.6 + px * s_nw + py * c_nw
            ring.append(bm_tt.verts.new((wx, wy, z_cur)))
        rings_tt.append(ring)
    for r_i in range(len(rings_tt) - 1):
        ra, rb = rings_tt[r_i], rings_tt[r_i + 1]
        for k in range(n_u_tt):
            nk = (k + 1) % n_u_tt
            bm_tt.faces.new((ra[k], ra[nk], rb[nk], rb[k]))
    bm_tt.faces.new(list(reversed(rings_tt[0])))
    bm_tt.faces.new(rings_tt[-1])
    bmesh.ops.recalc_face_normals(bm_tt, faces=bm_tt.faces)
    m_tt = bpy.data.meshes.new("NW_TouchTable_SculptedShell_Mesh")
    bm_tt.to_mesh(m_tt)
    bm_tt.free()
    for p in m_tt.polygons:
        p.use_smooth = True
    tt_obj = bpy.data.objects.new("NW_TouchTable_SculptedShell", m_tt)
    tt_obj.data.materials.append(mats["Mat_Corian_White"])
    set_collection(tt_obj, coll_nw)

    # Flush-carved dark charcoal arched underbelly pocket along the waist sides (Image 2 match)
    bm_tc = bmesh.new()
    rings_tc = []
    for frac_tc in [0.0, 0.35, 0.70, 1.0]:
        ring_tc = []
        for k in range(n_u_tt):
            t = 2.0 * math.pi * k / n_u_tt
            cx_n = math.cos(t)
            sy_n = math.sin(t)
            arch_tc = min(1.0, abs(cx_n) / 0.78)
            z_bot_tc = z_deck + 0.01 + 0.14 * (math.cos(arch_tc * math.pi * 0.5) ** 1.25)
            z_cur_tc = z_bot_tc + (z_deck + 0.65 - z_bot_tc) * frac_tc
            px = cx_n * 1.12
            waist = 1.0 - 0.18 * math.exp(-((px / (1.12 * 0.40)) ** 2))
            py = sy_n * 0.612 * waist
            wx = -5.6 + px * c_nw - py * s_nw
            wy = 5.6 + px * s_nw + py * c_nw
            ring_tc.append(bm_tc.verts.new((wx, wy, z_cur_tc)))
        rings_tc.append(ring_tc)
    for r_i in range(len(rings_tc) - 1):
        ra, rb = rings_tc[r_i], rings_tc[r_i + 1]
        for k in range(n_u_tt):
            nk = (k + 1) % n_u_tt
            bm_tc.faces.new((ra[k], ra[nk], rb[nk], rb[k]))
    bm_tc.faces.new(list(reversed(rings_tc[0])))
    bm_tc.faces.new(rings_tc[-1])
    bmesh.ops.recalc_face_normals(bm_tc, faces=bm_tc.faces)
    m_tc = bpy.data.meshes.new("NW_TouchTable_CharcoalCore_Mesh")
    bm_tc.to_mesh(m_tc)
    bm_tc.free()
    for p in m_tc.polygons:
        p.use_smooth = True
    tc_obj = bpy.data.objects.new("NW_TouchTable_CharcoalCore", m_tc)
    tc_obj.data.materials.append(mats["Mat_TouchTable_Charcoal"])
    set_collection(tc_obj, coll_nw)

    # Flush glossy black glass bezel + recessed curved-capsule Radar UI tabletop screen
    extrude_closed_2d_slab("NW_TouchTable_BlackBezel", _hourglass_pts(1.06, 0.51, 0.17), z_deck + 0.752, z_deck + 0.776, mats["Mat_Dark_Metal"], coll_nw, bevel_top=0.006)
    scr_raw = [(-0.68, -0.37), (0.68, -0.37), (0.92, 0.0), (0.68, 0.37), (-0.68, 0.37), (-0.92, 0.0)]
    scr_rounded = build_rounded_corner_points(scr_raw, [0.22, 0.22, 0.28, 0.22, 0.22, 0.28], closed=True, arc_steps=10)
    scr_obj = extrude_closed_2d_slab("NW_TouchTable_RadarUI", [(-5.6 + x * c_nw - y * s_nw, 5.6 + x * s_nw + y * c_nw) for (x, y) in scr_rounded], z_deck + 0.772, z_deck + 0.784, mats["Mat_Radar_UI"], coll_nw, bevel_top=0.002)
    bm_u = bmesh.new()
    bm_u.from_mesh(scr_obj.data)
    uv_l = bm_u.loops.layers.uv.verify()
    for f in bm_u.faces:
        for l in f.loops:
            dx, dy = l.vert.co.x - (-5.6), l.vert.co.y - 5.6
            lx = dx * c_nw + dy * s_nw
            ly = -dx * s_nw + dy * c_nw
            l[uv_l].uv = ((lx + 0.92) / 1.84, (ly + 0.37) / 0.74)
    bm_u.to_mesh(scr_obj.data)
    bm_u.free()

    # 3 Monolithic Floor-Mounted Architectural Glass Steles (NO leg poles, clear lower glass, crisp upper HUD)
    nw_screens = [
        ("NW_Holo_Wall_Left",   (-8.35, 6.25), 1.44, 0.028, 1.84, mats["Mat_Glass_Holo"], False),
        ("NW_Holo_Wall_Center", (-7.15, 7.95), 2.28, 0.032, 1.92, mats["Mat_Radar_UI"],   True),
        ("NW_Holo_Wall_Right",  (-4.75, 8.65), 1.44, 0.028, 1.84, mats["Mat_Glass_Holo"], False),
    ]
    for s_name, (sx, sy), sw, st, full_h, s_mat, is_center_hero in nw_screens:
        rot_z = math.atan2(5.6 - sy, -5.6 - sx) + math.pi * 0.5
        nx_b, ny_b = -math.cos(rot_z - math.pi * 0.5), -math.sin(rot_z - math.pi * 0.5)
        tx_b, ty_b = math.cos(rot_z), math.sin(rot_z)

        # Heavy brushed bronze/titanium floor mounting channel shoe
        bpy.ops.mesh.primitive_cube_add(size=1.0, location=(sx, sy, z_deck + 0.036))
        shoe = bpy.context.active_object
        shoe.name = f"{s_name}_FloorShoe"
        shoe.scale = (sw + 0.06, 0.13, 0.072)
        shoe.rotation_euler = (0, 0, rot_z)
        shoe.data.materials.append(mats["Mat_Champagne_Gold"] if not is_center_hero else mats["Mat_Halo_Metallic"])
        set_collection(shoe, coll_nw)

        # Full-height clear architectural tempered glass stele rising from floor channel
        bpy.ops.mesh.primitive_cube_add(size=1.0, location=(sx, sy, z_deck + 0.070 + (full_h - 0.070) * 0.5))
        g_slab = bpy.context.active_object
        g_slab.name = f"{s_name}_GlassStele"
        g_slab.scale = (sw, st, full_h - 0.070)
        g_slab.rotation_euler = (0, 0, rot_z)
        g_slab.data.materials.append(mats["Mat_Holo_Glass_Cyan"])
        set_collection(g_slab, coll_nw)

        # Ultra-slim brushed metallic vertical edge beadings so glass stele outlines read crisply down to floor shoe
        for side_s in [-1, 1]:
            bpy.ops.mesh.primitive_cube_add(size=1.0, location=(sx + tx_b * side_s * (sw * 0.5 + 0.006), sy + ty_b * side_s * (sw * 0.5 + 0.006), z_deck + 0.070 + (full_h - 0.070) * 0.5))
            s_rail = bpy.context.active_object
            s_rail.name = f"{s_name}_EdgeTrim_{'L' if side_s < 0 else 'R'}"
            s_rail.scale = (0.014, st + 0.006, full_h - 0.070)
            s_rail.rotation_euler = (0, 0, rot_z)
            s_rail.data.materials.append(mats["Mat_Halo_Metallic"])
            set_collection(s_rail, coll_nw)

        if is_center_hero:
            # Panoramic upper frameless OLED bonded on upper 48% of wide floor glass stele
            pan_h = 0.92
            pan_z = z_deck + full_h - pan_h * 0.5 - 0.04
            create_uv_flat_panel(s_name, (sx - nx_b * 0.018, sy - ny_b * 0.018, pan_z), (sw - 0.06, 0.014, pan_h), (0, 0, rot_z), s_mat, coll_nw, uv_face="X_Z")
            bpy.ops.mesh.primitive_cube_add(size=1.0, location=(sx + nx_b * 0.008, sy + ny_b * 0.008, pan_z))
            bez = bpy.context.active_object
            bez.name = f"{s_name}_Bezel"
            bez.scale = (sw - 0.02, 0.024, pan_h + 0.03)
            bez.rotation_euler = (0, 0, rot_z)
            bez.data.materials.append(mats["Mat_Dark_Metal"])
            set_collection(bez, coll_nw)
            # Sleek flush rear controller spine behind center display
            bpy.ops.mesh.primitive_cube_add(size=1.0, location=(sx + nx_b * 0.032, sy + ny_b * 0.032, pan_z))
            pod = bpy.context.active_object
            pod.name = f"{s_name}_RearElectronicsPod"
            pod.scale = (sw * 0.36, 0.030, pan_h * 0.42)
            pod.rotation_euler = (0, 0, rot_z)
            pod.data.materials.append(mats["Mat_Dark_Metal"])
            set_collection(pod, coll_nw)
        else:
            # Upper-only translucent holographic display window + slim metallic top edge trim (Image 2)
            hud_h = 0.56
            hud_z = z_deck + full_h - hud_h * 0.5 - 0.06
            create_uv_flat_panel(s_name, (sx - nx_b * 0.016, sy - ny_b * 0.016, hud_z), (sw - 0.08, 0.010, hud_h), (0, 0, rot_z), s_mat, coll_nw, uv_face="X_Z")
            bpy.ops.mesh.primitive_cube_add(size=1.0, location=(sx, sy, z_deck + full_h + 0.008))
            tcap = bpy.context.active_object
            tcap.name = f"{s_name}_TopEdgeTrim"
            tcap.scale = (sw + 0.026, st + 0.006, 0.018)
            tcap.rotation_euler = (0, 0, rot_z)
            tcap.data.materials.append(mats["Mat_Halo_Metallic"])
            set_collection(tcap, coll_nw)

    create_detailed_console_station("NW_Demo_Console_North", -5.2, 6.0, 2.40, -10, 35, z_deck, mats["Mat_Corian_White"], mats["Mat_Corian_White"], mats["Mat_Champagne_Gold"], mats["Mat_Neon_Cyan"], mats["Mat_Radar_UI"], mats["Mat_Dark_Metal"], mats["Mat_Chrome"], mats["Mat_Leather_Cream"], coll_nw, num_screens=2, mat_led_ok=mats["Mat_Emerald_LED"])
    create_detailed_console_station("NW_Demo_Console_West", -5.8, 5.4, 2.55, 205, 255, z_deck, mats["Mat_Corian_White"], mats["Mat_Corian_White"], mats["Mat_Champagne_Gold"], mats["Mat_Neon_Cyan"], mats["Mat_Radar_UI"], mats["Mat_Dark_Metal"], mats["Mat_Chrome"], mats["Mat_Leather_Cream"], coll_nw, num_screens=2, mat_led_ok=mats["Mat_Emerald_LED"])

    create_sculpted_planter("NW_Corner_Planter_Far", -8.95, 2.55, z_deck, mats["Mat_Corian_White"], mats["Mat_Champagne_Gold"], mats["Mat_Soil_Dark"], mats["Mat_Wood_Walnut"], mats["Mat_Botanical_Leaf"], coll_nw, scale_f=0.95, mat_leaf_young=mats["Mat_Botanical_Leaf_Young"])
    create_sculpted_planter("NW_Corner_Planter_Corridor", -2.55, 8.95, z_deck, mats["Mat_Corian_White"], mats["Mat_Champagne_Gold"], mats["Mat_Soil_Dark"], mats["Mat_Wood_Walnut"], mats["Mat_Botanical_Leaf"], coll_nw, scale_f=0.95, mat_leaf_young=mats["Mat_Botanical_Leaf_Young"])

    # --------------------------------------------------------------------------
    # 6. QUADRANT NE: HIGH-CONTRAST SMART CITY DIORAMA (IMAGE 3 MATCH)
    # --------------------------------------------------------------------------
    # Brushed bronze-champagne circular floor pad + crisp dark perimeter reveal grooves
    bpy.ops.mesh.primitive_cylinder_add(radius=1.84, depth=0.016, location=(5.6, 5.6, z_deck + 0.008), vertices=72)
    ne_pad = bpy.context.active_object
    ne_pad.name = "NE_Diorama_Circular_Pad"
    ne_pad.data.materials.append(mats["Mat_Champagne_Pad"])
    set_collection(ne_pad, coll_ne)
    create_annular_ring("NE_Diorama_GoldFloorRing", 5.6, 5.6, 1.835, 1.875, z_deck, z_deck + 0.019, mats["Mat_Dark_Metal"], coll_ne, segs=72)
    create_annular_ring("NE_Diorama_OuterDeckInlay", 5.6, 5.6, 2.38, 2.405, z_deck - 0.001, z_deck + 0.003, mats["Mat_Dark_Metal"], coll_ne, segs=72)

    # Bottom cyan floor-foot underglow + cantilevered white Corian plinth + thin top reveal seam
    dio_glow_pts = build_rounded_corner_points([(4.54, 4.54), (6.66, 4.54), (6.66, 6.66), (4.54, 6.66)], 0.22, closed=True, arc_steps=10)
    extrude_closed_2d_slab("NE_Diorama_FloorFoot_Glow", dio_glow_pts, z_deck + 0.014, z_deck + 0.068, mats["Mat_Neon_Turquoise"], coll_ne, bevel_top=0.0)
    dio_pts = build_rounded_corner_points([(4.50, 4.50), (6.70, 4.50), (6.70, 6.70), (4.50, 6.70)], 0.24, closed=True, arc_steps=10)
    extrude_closed_2d_slab("NE_Diorama_White_Podium", dio_pts, z_deck + 0.052, z_deck + 0.67, mats["Mat_Corian_White"], coll_ne, bevel_top=0.028)
    dio_seam_pts = build_rounded_corner_points([(4.492, 4.492), (6.708, 4.492), (6.708, 6.708), (4.492, 6.708)], 0.242, closed=True, arc_steps=10)
    extrude_closed_2d_slab("NE_Diorama_RevealGroove", dio_seam_pts, z_deck + 0.56, z_deck + 0.576, mats["Mat_Halo_Metallic"], coll_ne, bevel_top=0.0)
    dio_rim_pts = build_rounded_corner_points([(4.56, 4.56), (6.64, 4.56), (6.64, 6.64), (4.56, 6.64)], 0.20, closed=True, arc_steps=10)
    extrude_closed_2d_slab("NE_Diorama_TrayBezel", dio_rim_pts, z_deck + 0.668, z_deck + 0.705, mats["Mat_Halo_Metallic"], coll_ne, bevel_top=0.006)
    dio_tray_pts = build_rounded_corner_points([(4.60, 4.60), (6.60, 4.60), (6.60, 6.60), (4.60, 6.60)], 0.16, closed=True, arc_steps=10)
    extrude_closed_2d_slab("NE_Diorama_Terrain_Bed", dio_tray_pts, z_deck + 0.70, z_deck + 0.74, mats["Mat_Diorama_Green"], coll_ne, bevel_top=0.0)

    z_t = z_deck + 0.74
    # Low beveled architectural glass curb around diorama edge (clean mitered silhouette per Image 3)
    for gw_name, (gx, gy), gsc in [("NE_DioGlass_N",(5.60,6.58),(1.98,0.028,0.14)),("NE_DioGlass_S",(5.60,4.62),(1.98,0.028,0.14)),("NE_DioGlass_E",(6.58,5.60),(0.028,1.94,0.14)),("NE_DioGlass_W",(4.62,5.60),(0.028,1.94,0.14))]:
        bpy.ops.mesh.primitive_cube_add(size=1.0, location=(gx, gy, z_t + 0.065))
        gg = bpy.context.active_object
        gg.name = gw_name
        gg.scale = gsc
        gg.data.materials.append(mats["Mat_Glass_Diorama"])
        set_collection(gg, coll_ne)

    for r_axis, loc, sc in [
        ("Road_X", (5.6, 5.6, z_t + 0.005), (1.90, 0.16, 0.010)),
        ("Road_Y", (5.6, 5.6, z_t + 0.006), (0.16, 1.90, 0.010)),
        ("RingPlaza", (5.6, 5.6, z_t + 0.004), (0.58, 0.58, 0.008)),
    ]:
        bpy.ops.mesh.primitive_cube_add(size=1.0, location=loc)
        rd = bpy.context.active_object
        rd.name = f"NE_Dio_{r_axis}"
        rd.scale = sc
        rd.data.materials.append(mats["Mat_Dark_Metal"])
        set_collection(rd, coll_ne)

    # 4 Stylised Micro Vehicles on Dark Asphalt Avenues
    for ev_i, (vx, vy, vrot) in enumerate([(5.08, 5.60, 0.0), (6.12, 5.60, 0.0), (5.60, 5.08, math.pi*0.5), (5.60, 6.20, math.pi*0.5)]):
        bpy.ops.mesh.primitive_cube_add(size=1.0, location=(vx, vy, z_t + 0.022))
        ev = bpy.context.active_object
        ev.name = f"NE_City_Vehicle_{ev_i+1}"
        ev.scale = (0.075, 0.038, 0.024)
        ev.rotation_euler = (0, 0, vrot)
        ev.data.materials.append(mats["Mat_Chrome"] if ev_i % 2 == 0 else mats["Mat_Corian_White"])
        set_collection(ev, coll_ne)

    # Hero Glowing Ice-Cyan Futuristic Atrium Complex in Diorama Center (Image 3 centerpiece)
    for h_c_name, (hx_c, hy_c), (hw_c, hd_c, hh_c), h_rot, h_mat in [
        ("HeroCrystal_Plinth", (5.60, 5.62), (0.34, 0.34, 0.08), math.radians(15), mats["Mat_City_HoloCenter"]),
        ("HeroCrystal_Core",   (5.60, 5.62), (0.22, 0.24, 0.22), math.radians(15), mats["Mat_City_HoloCenter"]),
        ("HeroCrystal_Apex",   (5.58, 5.64), (0.14, 0.14, 0.32), math.radians(30), mats["Mat_Glass_Diorama_Tint"]),
        ("HeroCanal_Strip",    (5.26, 5.18), (0.28, 0.10, 0.03), math.radians(-28), mats["Mat_City_HoloCenter"]),
    ]:
        bpy.ops.mesh.primitive_cube_add(size=1.0, location=(hx_c, hy_c, z_t + hh_c * 0.5))
        hc = bpy.context.active_object
        hc.name = f"NE_City_{h_c_name}"
        hc.scale = (hw_c, hd_c, hh_c)
        hc.rotation_euler = (0, 0, h_rot)
        hc.data.materials.append(h_mat)
        set_collection(hc, coll_ne)

    # High-Contrast Dark Steel & Smoked-Glass Skyscrapers (Image 3 dramatic tall back skyscraper + urban blocks)
    for b_name, (bx, by), (bw, bd, bh), b_mat, add_crown in [
        ("Tower_HQ_Tier1", (5.62, 6.24), (0.26, 0.26, 0.58), mats["Mat_City_Building"], False),
        ("Tower_HQ_Tier2", (5.62, 6.24), (0.17, 0.17, 0.88), mats["Mat_City_SmokedGlass"], True),
        ("Tower_North_A",  (6.14, 6.18), (0.24, 0.20, 0.44), mats["Mat_City_SmokedGlass"], False),
        ("Tower_North_B",  (6.28, 5.92), (0.18, 0.18, 0.30), mats["Mat_City_Building"], False),
        ("Tower_West_A",   (5.02, 6.12), (0.24, 0.22, 0.48), mats["Mat_City_Building"], True),
        ("Tower_West_B",   (4.84, 5.88), (0.18, 0.16, 0.30), mats["Mat_City_SmokedGlass"], False),
        ("Plant_Hall_E",   (6.16, 5.10), (0.36, 0.24, 0.20), mats["Mat_City_Building"], False),
        ("Plant_Wing_S",   (6.02, 4.86), (0.28, 0.18, 0.14), mats["Mat_City_SmokedGlass"], False),
        ("Substation_SW",  (4.96, 4.94), (0.28, 0.24, 0.18), mats["Mat_City_Building"], True),
        ("DataCampus_SE",  (5.52, 4.90), (0.22, 0.24, 0.22), mats["Mat_City_SmokedGlass"], True),
        ("SolarArray_1",   (6.20, 5.42), (0.24, 0.16, 0.05), mats["Mat_City_SmokedGlass"], False),
        ("SolarArray_2",   (6.20, 5.65), (0.24, 0.16, 0.05), mats["Mat_City_SmokedGlass"], False),
    ]:
        bpy.ops.mesh.primitive_cube_add(size=1.0, location=(bx, by, z_t + bh * 0.5))
        bo = bpy.context.active_object
        bo.name = f"NE_City_{b_name}"
        bo.scale = (bw, bd, bh)
        bo.data.materials.append(b_mat)
        set_collection(bo, coll_ne)
        if add_crown:
            bpy.ops.mesh.primitive_cube_add(size=1.0, location=(bx, by, z_t + bh + 0.012))
            cr = bpy.context.active_object
            cr.name = f"NE_City_{b_name}_CyanCrown"
            cr.scale = (bw * 0.88, bd * 0.88, 0.018)
            cr.data.materials.append(mats["Mat_Neon_Cyan"])
            set_collection(cr, coll_ne)

    # Rooftop Helipad + Tall Antenna Spires atop HQ Hero Skyscraper
    create_annular_ring("NE_City_Helipad_Ring", 6.28, 5.92, 0.038, 0.056, z_t + 0.30, z_t + 0.31, mats["Mat_Neon_Cyan"], coll_ne, segs=18)
    for sp_ox, sp_oy, sp_h in [(0.0, 0.0, 0.28), (0.04, -0.04, 0.20)]:
        bpy.ops.mesh.primitive_cylinder_add(radius=0.012, depth=sp_h, location=(5.62 + sp_ox, 6.24 + sp_oy, z_t + 0.88 + sp_h * 0.5), vertices=8)
        spire = bpy.context.active_object
        spire.name = f"NE_City_HQ_Spire_{sp_h:.2f}"
        spire.data.materials.append(mats["Mat_Chrome"])
        set_collection(spire, coll_ne)

    # Dark Titanium Industrial Cones & Water Basin
    for ct_i, (cx_t, cy_t) in enumerate([(6.34, 4.82), (6.10, 4.78)]):
        bpy.ops.mesh.primitive_cone_add(radius1=0.088, radius2=0.060, depth=0.26, location=(cx_t, cy_t, z_t + 0.13), vertices=18)
        ct = bpy.context.active_object
        ct.name = f"NE_City_CoolingTower_{ct_i+1}"
        ct.data.materials.append(mats["Mat_Halo_Metallic"])
        set_collection(ct, coll_ne)

    create_annular_ring("NE_City_Clarifier_BasinRing", 5.20, 4.86, 0.10, 0.135, z_t, z_t + 0.045, mats["Mat_Halo_Metallic"], coll_ne, segs=20)
    bpy.ops.mesh.primitive_cylinder_add(radius=0.10, depth=0.032, location=(5.20, 4.86, z_t + 0.020), vertices=18)
    w_pool = bpy.context.active_object
    w_pool.name = "NE_City_Clarifier_Water"
    w_pool.data.materials.append(mats["Mat_City_HoloCenter"])
    set_collection(w_pool, coll_ne)

    for wt_i, (wx, wy) in enumerate([(4.76, 5.02), (4.76, 5.46)]):
        bpy.ops.mesh.primitive_cylinder_add(radius=0.010, depth=0.32, location=(wx, wy, z_t + 0.16), vertices=10)
        mast = bpy.context.active_object
        mast.name = f"NE_City_WindMast_{wt_i+1}"
        mast.data.materials.append(mats["Mat_Chrome"])
        set_collection(mast, coll_ne)
        for bl_k in range(3):
            ba = math.radians(bl_k * 120 + wt_i * 25)
            bpy.ops.mesh.primitive_cube_add(size=1.0, location=(wx + 0.018, wy + math.cos(ba) * 0.055, z_t + 0.32 + math.sin(ba) * 0.055))
            bl = bpy.context.active_object
            bl.name = f"NE_City_WindBlade_{wt_i+1}_{bl_k+1}"
            bl.scale = (0.007, 0.11, 0.016)
            bl.rotation_euler = (ba, 0, 0)
            bl.data.materials.append(mats["Mat_Corian_White"])
            set_collection(bl, coll_ne)

    for t_i, (tx, ty, tr, th) in enumerate([(4.98, 5.36, 0.095, 0.30), (5.86, 4.88, 0.10, 0.24)]):
        bpy.ops.mesh.primitive_cylinder_add(radius=tr, depth=th, location=(tx, ty, z_t + th * 0.5), vertices=20)
        tk = bpy.context.active_object
        tk.name = f"NE_City_Silo_{t_i+1}"
        tk.data.materials.append(mats["Mat_Halo_Metallic"])
        set_collection(tk, coll_ne)

    for tr_i, (trx, try_) in enumerate([(4.82, 5.66), (4.84, 6.26), (5.34, 6.26), (5.86, 6.32), (6.36, 5.92), (5.38, 4.78), (5.92, 5.26)]):
        bpy.ops.mesh.primitive_cylinder_add(radius=0.010, depth=0.05, location=(trx, try_, z_t + 0.03), vertices=10)
        tr_trunk = bpy.context.active_object
        tr_trunk.name = f"NE_City_Tree_{tr_i+1}_Trunk"
        tr_trunk.data.materials.append(mats["Mat_Wood_Walnut"])
        set_collection(tr_trunk, coll_ne)
        for cl_j, (ox, oy, oz, rad, leaf_m) in enumerate([
            (0.0, 0.0, 0.068, 0.042, mats["Mat_Diorama_Tree"]),
            (0.022, 0.014, 0.082, 0.032, mats["Mat_Botanical_Leaf"]),
            (-0.020, 0.012, 0.086, 0.028, mats["Mat_Diorama_Tree"]),
        ]):
            bpy.ops.mesh.primitive_uv_sphere_add(radius=rad, location=(trx + ox, try_ + oy, z_t + oz), segments=10, ring_count=8)
            lobe = bpy.context.active_object
            lobe.name = f"NE_City_Tree_{tr_i+1}_Leaves_{cl_j+1}"
            lobe.scale = (1.12, 1.04, 0.88)
            lobe.data.materials.append(leaf_m)
            set_collection(lobe, coll_ne)

    # Aerial pipe gantries + micro streetlamps
    for p_i, (px, py, pz, p_len, p_rot) in enumerate([
        (6.22, 4.92, z_t + 0.20, 0.28, math.radians(15)),
        (5.98, 4.86, z_t + 0.18, 0.34, math.radians(-10)),
        (5.04, 5.15, z_t + 0.16, 0.42, math.radians(82)),
    ]):
        bpy.ops.mesh.primitive_cylinder_add(radius=0.012, depth=p_len, location=(px, py, pz), vertices=10)
        pipe = bpy.context.active_object
        pipe.name = f"NE_City_PipeBridge_{p_i+1}"
        pipe.rotation_euler = (0, math.pi * 0.5, p_rot)
        pipe.data.materials.append(mats["Mat_Chrome"])
        set_collection(pipe, coll_ne)

    for sl_i, (slx, sly) in enumerate([
        (4.88, 5.52), (5.32, 5.52), (5.88, 5.52), (6.32, 5.52),
        (5.52, 4.88), (5.52, 5.32), (5.52, 5.88), (5.52, 6.32),
    ]):
        bpy.ops.mesh.primitive_cylinder_add(radius=0.006, depth=0.12, location=(slx, sly, z_t + 0.06), vertices=8)
        lp = bpy.context.active_object
        lp.name = f"NE_City_StreetLamp_{sl_i+1}"
        lp.data.materials.append(mats["Mat_Chrome"])
        set_collection(lp, coll_ne)
        bpy.ops.mesh.primitive_uv_sphere_add(radius=0.013, location=(slx, sly, z_t + 0.125), segments=8, ring_count=6)
        lh = bpy.context.active_object
        lh.name = f"NE_City_StreetLampHead_{sl_i+1}"
        lh.data.materials.append(mats["Mat_Neon_Cyan"])
        set_collection(lh, coll_ne)

    create_curved_video_wall_segments("NE_VideoWall_UpperLeft", 4.6, 5.8, 3.30, 65, 118, z_deck + 1.15, z_deck + 2.15, 2, mats["Mat_Dark_Metal"], mats["Mat_SCADA_UI"], mats["Mat_Chrome"], mats["Mat_Neon_Cyan"], coll_ne)
    create_detailed_console_station("NE_Operator_Desk_UpperLeft", 4.6, 5.8, 2.65, 68, 118, z_deck, mats["Mat_Corian_White"], mats["Mat_Corian_White"], mats["Mat_Champagne_Gold"], mats["Mat_Neon_Cyan"], mats["Mat_SCADA_UI"], mats["Mat_Dark_Metal"], mats["Mat_Chrome"], mats["Mat_Leather_Cream"], coll_ne, num_screens=2, mat_led_ok=mats["Mat_Emerald_LED"])

    create_curved_video_wall_segments("NE_VideoWall_Panoramic_Main", 5.6, 5.6, 3.62, 5, 72, z_deck + 1.15, z_deck + 2.18, 3, mats["Mat_Dark_Metal"], mats["Mat_SCADA_UI"], mats["Mat_Chrome"], mats["Mat_Neon_Cyan"], coll_ne)
    create_detailed_console_station("NE_Operator_Desk_Main", 5.6, 5.6, 2.95, 10, 68, z_deck, mats["Mat_Corian_White"], mats["Mat_Corian_White"], mats["Mat_Champagne_Gold"], mats["Mat_Neon_Cyan"], mats["Mat_SCADA_UI"], mats["Mat_Dark_Metal"], mats["Mat_Chrome"], mats["Mat_Leather_Cream"], coll_ne, num_screens=3, mat_led_ok=mats["Mat_Emerald_LED"])
    create_detailed_console_station("NE_Operator_Desk_EastEntrance", 6.2, 5.0, 2.55, -80, -25, z_deck, mats["Mat_Corian_White"], mats["Mat_Corian_White"], mats["Mat_Champagne_Gold"], mats["Mat_Neon_Cyan"], mats["Mat_SCADA_UI"], mats["Mat_Dark_Metal"], mats["Mat_Chrome"], mats["Mat_Leather_Cream"], coll_ne, num_screens=3, mat_led_ok=mats["Mat_Emerald_LED"])

    create_sculpted_planter("NE_Corner_Planter_N", 2.55, 8.95, z_deck, mats["Mat_Corian_White"], mats["Mat_Champagne_Gold"], mats["Mat_Soil_Dark"], mats["Mat_Wood_Walnut"], mats["Mat_Botanical_Leaf"], coll_ne, scale_f=0.95, mat_leaf_young=mats["Mat_Botanical_Leaf_Young"])
    create_sculpted_planter("NE_Corner_Planter_E", 8.95, 2.55, z_deck, mats["Mat_Corian_White"], mats["Mat_Champagne_Gold"], mats["Mat_Soil_Dark"], mats["Mat_Wood_Walnut"], mats["Mat_Botanical_Leaf"], coll_ne, scale_f=0.95, mat_leaf_young=mats["Mat_Botanical_Leaf_Young"])

    # --------------------------------------------------------------------------
    # 7. QUADRANT SW: VISITOR LOUNGE, OAK WALL SLATS, ESPRESSO BAR & SCREENS
    # --------------------------------------------------------------------------
    rug_sw_pts = arc_points(-7.20, -3.85, 1.70, 0.0, 2 * math.pi, steps=40)[:-1]
    extrude_closed_2d_slab("SW_Lounge_Area_Rug", rug_sw_pts, z_deck, z_deck + 0.015, mats["Mat_Rug_Sand"], coll_sw, bevel_top=0.004)
    # Matching curved filigree architectural mesh screen & vaulted gallery crown in SW Lounge (mirrors SE Majlis craft)
    sw_mash_pts = arc_points(-7.35, -3.85, 1.84, math.radians(138), math.radians(244), steps=24)
    create_mashrabiya_curved_lattice("SW_Lounge_Curved_MeshScreen", sw_mash_pts, z_deck + 0.01, z_deck + 2.24, 0.065, mats["Mat_Mashrabiya_Gold"], coll_sw, n_diag_u=28, n_diag_v=8, vault_overhang=0.36, add_stars=True)
    create_curved_arc_extrusion("SW_Lounge_Mesh_WarmGlow", -7.35, -3.85, 1.80, 1.83, 140, 242, z_deck + 0.012, z_deck + 0.042, mats["Mat_Warm_Lamp"], coll_sw, steps=20, bevel=0.0)
    create_curved_arc_extrusion("SW_Lounge_Mesh_CrownCap", -7.35, -3.85, 1.79, 1.89, 137, 245, z_deck + 2.24, z_deck + 2.29, mats["Mat_Champagne_Gold"], coll_sw, steps=22, bevel=0.01)

    create_segmented_curved_sofa("SW_Lounge_Sofa", -7.35, -3.85, 0.85, 1.56, 105, 255, z_deck + 0.015, 5, mats["Mat_Champagne_Gold"], mats["Mat_Leather_Cream"], mats["Mat_Pillow_Gold"], mats["Mat_Leather_Taupe"], coll_sw)

    bpy.ops.mesh.primitive_cube_add(size=1.0, location=(-9.555, -4.02, z_deck + 1.02))
    sl_back = bpy.context.active_object
    sl_back.name = "SW_AcousticWall_Backing"
    sl_back.scale = (0.018, 3.16, 1.88)
    sl_back.data.materials.append(mats["Mat_Dark_Metal"])
    set_collection(sl_back, coll_sw)

    for sl_k in range(16):
        bpy.ops.mesh.primitive_cube_add(size=1.0, location=(-9.52, -5.45 + sl_k * 0.19, z_deck + 1.02))
        wsl = bpy.context.active_object
        wsl.name = f"SW_Wall_AcousticSlat_{sl_k+1}"
        wsl.scale = (0.04, 0.06, 1.90)
        wsl.data.materials.append(mats["Mat_Wood_Slats"])
        set_collection(wsl, coll_sw)

    bpy.ops.mesh.primitive_cylinder_add(radius=0.18, depth=0.04, location=(-7.05, -2.28, z_deck + 0.02), vertices=36)
    arc_b = bpy.context.active_object
    arc_b.name = "SW_ArcLamp_Base"
    arc_b.data.materials.append(mats["Mat_Champagne_Gold"])
    set_collection(arc_b, coll_sw)
    bpy.ops.mesh.primitive_cylinder_add(radius=0.02, depth=1.95, location=(-7.05, -2.28, z_deck + 1.00), vertices=20)
    arc_p = bpy.context.active_object
    arc_p.name = "SW_ArcLamp_Stem"
    arc_p.data.materials.append(mats["Mat_Champagne_Gold"])
    set_collection(arc_p, coll_sw)
    bpy.ops.mesh.primitive_cube_add(size=1.0, location=(-6.95, -3.05, z_deck + 1.95))
    arc_arm = bpy.context.active_object
    arc_arm.name = "SW_ArcLamp_Arm"
    arc_arm.scale = (1.56, 0.025, 0.025)
    arc_arm.rotation_euler = (0, 0, math.atan2(-1.54, 0.20))
    arc_arm.data.materials.append(mats["Mat_Champagne_Gold"])
    set_collection(arc_arm, coll_sw)
    bpy.ops.mesh.primitive_cylinder_add(radius=0.19, depth=0.22, location=(-6.85, -3.82, z_deck + 1.82), vertices=40)
    arc_sh = bpy.context.active_object
    arc_sh.name = "SW_ArcLamp_WarmShade"
    arc_sh.data.materials.append(mats["Mat_Warm_Lamp"])
    set_collection(arc_sh, coll_sw)

    bpy.ops.mesh.primitive_cylinder_add(radius=0.50, depth=0.045, location=(-6.75, -3.85, z_deck + 0.34), vertices=48)
    sw_tbl = bpy.context.active_object
    sw_tbl.name = "SW_Coffee_Table_Top"
    sw_tbl.scale = (1.15, 0.68, 1.0)
    sw_tbl.rotation_euler = (0, 0, math.radians(-20))
    sw_tbl.data.materials.append(mats["Mat_Wood_Walnut"])
    set_collection(sw_tbl, coll_sw)
    for leg_x in [-0.24, 0.24]:
        bpy.ops.mesh.primitive_cylinder_add(radius=0.068, depth=0.31, location=(-6.75 + leg_x, -3.85, z_deck + 0.17), vertices=28)
        tl = bpy.context.active_object
        tl.name = f"SW_Coffee_Table_Leg_{leg_x:.2f}"
        tl.data.materials.append(mats["Mat_Champagne_Gold"])
        set_collection(tl, coll_sw)

    bpy.ops.mesh.primitive_cylinder_add(radius=0.15, depth=0.02, location=(-6.77, -3.85, z_deck + 0.375), vertices=36)
    tray_sw = bpy.context.active_object
    tray_sw.name = "SW_Coffee_Tray"
    tray_sw.data.materials.append(mats["Mat_Champagne_Gold"])
    set_collection(tray_sw, coll_sw)
    for c_off in [(-0.05, 0.03), (0.05, -0.03)]:
        bpy.ops.mesh.primitive_cylinder_add(radius=0.032, depth=0.055, location=(-6.77 + c_off[0], -3.85 + c_off[1], z_deck + 0.415), vertices=24)
        cup = bpy.context.active_object
        cup.name = f"SW_Lounge_Cup_{c_off[0]:.2f}"
        cup.data.materials.append(mats["Mat_Porcelain"])
        set_collection(cup, coll_sw)

    bpy.ops.mesh.primitive_cube_add(size=1.0, location=(-6.46, -3.70, z_deck + 0.38))
    bk = bpy.context.active_object
    bk.name = "SW_CoffeeTable_BookStack"
    bk.scale = (0.20, 0.26, 0.035)
    bk.rotation_euler = (0, 0, math.radians(18))
    bk.data.materials.append(mats["Mat_Dark_Metal"])
    set_collection(bk, coll_sw)

    # Interactive Smart Lounge Tablet Dock + Wireless Qi Charger Puck on Coffee Table
    bpy.ops.mesh.primitive_cube_add(size=1.0, location=(-6.22, -3.88, z_deck + 0.372))
    c_dock = bpy.context.active_object
    c_dock.name = "SW_CoffeeTable_TabletStand"
    c_dock.scale = (0.11, 0.16, 0.014)
    c_dock.rotation_euler = (0, 0, math.radians(-22))
    c_dock.data.materials.append(mats["Mat_Chrome"])
    set_collection(c_dock, coll_sw)
    bpy.ops.mesh.primitive_cube_add(size=1.0, location=(-6.22, -3.88, z_deck + 0.435))
    c_tbez = bpy.context.active_object
    c_tbez.name = "SW_CoffeeTable_TabletChassis"
    c_tbez.scale = (0.012, 0.24, 0.16)
    c_tbez.rotation_euler = (0, math.radians(26), math.radians(-22))
    c_tbez.data.materials.append(mats["Mat_Dark_Metal"])
    set_collection(c_tbez, coll_sw)
    create_uv_flat_panel("SW_CoffeeTable_TabletScreen", (-6.212, -3.883, z_deck + 0.439), (0.008, 0.22, 0.142), (0, math.radians(26), math.radians(-22)), mats["Mat_Executive_UI"], coll_sw, uv_face="Y_Z")
    bpy.ops.mesh.primitive_cylinder_add(radius=0.052, depth=0.012, location=(-6.52, -3.96, z_deck + 0.370), vertices=20)
    qi_puck = bpy.context.active_object
    qi_puck.name = "SW_CoffeeTable_QiCharger"
    qi_puck.data.materials.append(mats["Mat_Dark_Metal"])
    set_collection(qi_puck, coll_sw)
    bpy.ops.mesh.primitive_torus_add(major_radius=0.044, minor_radius=0.004, location=(-6.52, -3.96, z_deck + 0.376), major_segments=24, minor_segments=8)
    qi_glow = bpy.context.active_object
    qi_glow.name = "SW_CoffeeTable_QiGlow"
    qi_glow.data.materials.append(mats["Mat_Neon_Cyan"])
    set_collection(qi_glow, coll_sw)

    for p_i, (px, py) in enumerate([(-6.20, -4.55), (-5.65, -4.05)]):
        create_fluted_cylinder_drum(f"SW_Pouf_Base_{p_i+1}", px, py, 0.25, z_deck + 0.015, z_deck + 0.06, 28, 0.006, mats["Mat_Champagne_Gold"], coll_sw)
        bpy.ops.mesh.primitive_cylinder_add(radius=0.255, depth=0.24, location=(px, py, z_deck + 0.18), vertices=40)
        pouf = bpy.context.active_object
        pouf.name = f"SW_Lounge_Pouf_{p_i+1}"
        pouf.data.materials.append(mats["Mat_Leather_Cream"])
        set_collection(pouf, coll_sw)
        bpy.ops.mesh.primitive_uv_sphere_add(radius=0.245, location=(px, py, z_deck + 0.295), segments=32, ring_count=16)
        pcup = bpy.context.active_object
        pcup.name = f"SW_Lounge_PoufTop_{p_i+1}"
        pcup.scale = (1.0, 1.0, 0.18)
        pcup.data.materials.append(mats["Mat_Leather_Cream"])
        set_collection(pcup, coll_sw)

    create_curved_arc_extrusion("SW_Barista_Kickplate", -7.35, -7.55, 1.18, 1.66, -55, 110, z_deck, z_deck + 0.08, mats["Mat_Champagne_Gold"], coll_sw, steps=40, bevel=0.0)
    create_curved_arc_extrusion("SW_Barista_Counter_Body", -7.35, -7.55, 1.16, 1.68, -55, 110, z_deck + 0.08, z_deck + 0.92, mats["Mat_Corian_White"], coll_sw, steps=40, bevel=0.015)
    for sl_i in range(26):
        s_a = math.radians(-52 + 159 * (sl_i / 25))
        bpy.ops.mesh.primitive_cube_add(size=1.0, location=(-7.35 + math.cos(s_a) * 1.685, -7.55 + math.sin(s_a) * 1.685, z_deck + 0.50))
        sl = bpy.context.active_object
        sl.name = f"SW_Bar_Flute_{sl_i+1}"
        sl.scale = (0.025, 0.035, 0.84)
        sl.rotation_euler = (0, 0, s_a)
        sl.data.materials.append(mats["Mat_Wood_Slats"])
        set_collection(sl, coll_sw)
    create_curved_arc_extrusion("SW_Barista_Counter_Top", -7.35, -7.55, 1.10, 1.76, -57, 112, z_deck + 0.92, z_deck + 1.00, mats["Mat_Marble_White"], coll_sw, steps=40, bevel=0.02)

    # POS Terminal with Crisp UI Screen + Served Coffee Cups + Brushed Milk Pitcher
    pos_a = math.radians(15)
    px_pos, py_pos = -7.35 + math.cos(pos_a) * 1.44, -7.55 + math.sin(pos_a) * 1.44
    bpy.ops.mesh.primitive_cylinder_add(radius=0.055, depth=0.012, location=(px_pos, py_pos, z_deck + 0.955), vertices=18)
    pos_foot = bpy.context.active_object
    pos_foot.name = "SW_Barista_POS_StandBase"
    pos_foot.data.materials.append(mats["Mat_Chrome"])
    set_collection(pos_foot, coll_sw)
    bpy.ops.mesh.primitive_cylinder_add(radius=0.014, depth=0.14, location=(px_pos - math.cos(pos_a) * 0.02, py_pos - math.sin(pos_a) * 0.02, z_deck + 1.02), vertices=14)
    pos_neck = bpy.context.active_object
    pos_neck.name = "SW_Barista_POS_StandNeck"
    pos_neck.data.materials.append(mats["Mat_Chrome"])
    set_collection(pos_neck, coll_sw)
    bpy.ops.mesh.primitive_cube_add(size=1.0, location=(px_pos - math.cos(pos_a) * 0.01, py_pos - math.sin(pos_a) * 0.01, z_deck + 1.09))
    pos_bez = bpy.context.active_object
    pos_bez.name = "SW_Barista_POS_Chassis"
    pos_bez.scale = (0.022, 0.305, 0.215)
    pos_bez.rotation_euler = (0, math.radians(28), pos_a)
    pos_bez.data.materials.append(mats["Mat_Dark_Metal"])
    set_collection(pos_bez, coll_sw)
    create_uv_flat_panel("SW_Barista_POS_Screen", (px_pos, py_pos, z_deck + 1.09), (0.014, 0.28, 0.19), (0, math.radians(28), pos_a), mats["Mat_Executive_UI"], coll_sw, uv_face="Y_Z")

    # Contactless NFC Card Reader Terminal next to Barista POS
    tap_a = math.radians(23)
    tx_tap, ty_tap = -7.35 + math.cos(tap_a) * 1.42, -7.55 + math.sin(tap_a) * 1.42
    bpy.ops.mesh.primitive_cube_add(size=1.0, location=(tx_tap, ty_tap, z_deck + 0.995))
    tap_pod = bpy.context.active_object
    tap_pod.name = "SW_Barista_NFCTerminal"
    tap_pod.scale = (0.08, 0.065, 0.095)
    tap_pod.rotation_euler = (0, math.radians(24), tap_a)
    tap_pod.data.materials.append(mats["Mat_Dark_Metal"])
    set_collection(tap_pod, coll_sw)
    bpy.ops.mesh.primitive_cube_add(size=1.0, location=(tx_tap + math.cos(tap_a) * 0.036, ty_tap + math.sin(tap_a) * 0.036, z_deck + 1.015))
    tap_scr = bpy.context.active_object
    tap_scr.name = "SW_Barista_NFCScreen"
    tap_scr.scale = (0.008, 0.048, 0.045)
    tap_scr.rotation_euler = (0, math.radians(24), tap_a)
    tap_scr.data.materials.append(mats["Mat_Neon_Cyan"])
    set_collection(tap_scr, coll_sw)
    bpy.ops.mesh.primitive_uv_sphere_add(radius=0.005, location=(tx_tap + math.cos(tap_a) * 0.042, ty_tap + math.sin(tap_a) * 0.042, z_deck + 1.045), segments=10, ring_count=6)
    tap_led = bpy.context.active_object
    tap_led.name = "SW_Barista_NFCReadyLED"
    tap_led.data.materials.append(mats["Mat_Emerald_LED"])
    set_collection(tap_led, coll_sw)
    bpy.ops.mesh.primitive_cylinder_add(radius=0.045, depth=0.11, location=(-7.35 + math.cos(math.radians(-8)) * 1.38, -7.55 + math.sin(math.radians(-8)) * 1.38, z_deck + 1.055), vertices=28)
    pitch = bpy.context.active_object
    pitch.name = "SW_Bar_MilkPitcher_Chrome"
    pitch.data.materials.append(mats["Mat_Chrome"])
    set_collection(pitch, coll_sw)
    for sc_deg in [-30, 46]:
        sca = math.radians(sc_deg)
        bpy.ops.mesh.primitive_cylinder_add(radius=0.035, depth=0.06, location=(-7.35 + math.cos(sca) * 1.60, -7.55 + math.sin(sca) * 1.60, z_deck + 1.03), vertices=24)
        scup = bpy.context.active_object
        scup.name = f"SW_ServedCup_{sc_deg}"
        scup.data.materials.append(mats["Mat_Porcelain"])
        set_collection(scup, coll_sw)

    bpy.ops.mesh.primitive_cube_add(size=1.0, location=(-8.95, -7.45, z_deck + 0.46))
    esp_desk = bpy.context.active_object
    esp_desk.name = "SW_Espresso_BackCounter"
    esp_desk.scale = (0.68, 1.75, 0.92)
    esp_desk.data.materials.append(mats["Mat_Corian_White"])
    set_collection(esp_desk, coll_sw)

    for sh_i, sh_z in enumerate([z_deck + 1.45, z_deck + 1.78]):
        bpy.ops.mesh.primitive_cube_add(size=1.0, location=(-9.42, -7.45, sh_z))
        shlf = bpy.context.active_object
        shlf.name = f"SW_Bar_WallShelf_{sh_i+1}"
        shlf.scale = (0.26, 1.50, 0.032)
        shlf.data.materials.append(mats["Mat_Wood_Slats"])
        set_collection(shlf, coll_sw)
        # Warm under-shelf LED bar
        bpy.ops.mesh.primitive_cube_add(size=1.0, location=(-9.40, -7.45, sh_z - 0.02))
        sh_g = bpy.context.active_object
        sh_g.name = f"SW_Bar_ShelfLED_{sh_i+1}"
        sh_g.scale = (0.04, 1.42, 0.012)
        sh_g.data.materials.append(mats["Mat_Warm_Lamp"])
        set_collection(sh_g, coll_sw)
        for pr_j in range(5):
            py_s = -8.0 + pr_j * 0.28
            if sh_i == 0:
                bpy.ops.mesh.primitive_cylinder_add(radius=0.042, depth=0.22, location=(-9.40, py_s, sh_z + 0.125), vertices=24)
                btl = bpy.context.active_object
                btl.name = f"SW_SyrupBottle_{pr_j+1}"
                btl.data.materials.append(mats["Mat_Amber_Bottle"])
                set_collection(btl, coll_sw)
            else:
                bpy.ops.mesh.primitive_cylinder_add(radius=0.045, depth=0.09, location=(-9.40, py_s, sh_z + 0.06), vertices=24)
                cp_s = bpy.context.active_object
                cp_s.name = f"SW_ShelfCupStack_{pr_j+1}"
                cp_s.data.materials.append(mats["Mat_Porcelain"])
                set_collection(cp_s, coll_sw)

    bpy.ops.mesh.primitive_cube_add(size=1.0, location=(-9.00, -7.45, z_deck + 1.14))
    esp_mach = bpy.context.active_object
    esp_mach.name = "SW_Espresso_Machine_Chrome"
    esp_mach.scale = (0.44, 0.80, 0.44)
    esp_mach.data.materials.append(mats["Mat_Chrome"])
    set_collection(esp_mach, coll_sw)

    # Sculpted champagne-gold side panels + upper cup warming guardrail
    for s_side in [-1, 1]:
        bpy.ops.mesh.primitive_cube_add(size=1.0, location=(-9.00, -7.45 + s_side * 0.412, z_deck + 1.13))
        cheek = bpy.context.active_object
        cheek.name = f"SW_Espresso_SideCheek_{'L' if s_side < 0 else 'R'}"
        cheek.scale = (0.42, 0.022, 0.42)
        cheek.data.materials.append(mats["Mat_Champagne_Gold"])
        set_collection(cheek, coll_sw)

    bpy.ops.mesh.primitive_cube_add(size=1.0, location=(-8.78, -7.45, z_deck + 1.385))
    wrail = bpy.context.active_object
    wrail.name = "SW_Espresso_WarmingRail"
    wrail.scale = (0.012, 0.78, 0.04)
    wrail.data.materials.append(mats["Mat_Champagne_Gold"])
    set_collection(wrail, coll_sw)

    # Center PID Digital Temperature & Shot-Timer OLED Display + Dual Boiler Gauges
    bpy.ops.mesh.primitive_cube_add(size=1.0, location=(-8.774, -7.45, z_deck + 1.285))
    pid_bez = bpy.context.active_object
    pid_bez.name = "SW_Espresso_PID_Bezel"
    pid_bez.scale = (0.018, 0.14, 0.068)
    pid_bez.data.materials.append(mats["Mat_Dark_Metal"])
    set_collection(pid_bez, coll_sw)
    bpy.ops.mesh.primitive_cube_add(size=1.0, location=(-8.763, -7.45, z_deck + 1.285))
    pid_oled = bpy.context.active_object
    pid_oled.name = "SW_Espresso_PID_OLED"
    pid_oled.scale = (0.008, 0.115, 0.044)
    pid_oled.data.materials.append(mats["Mat_Neon_Cyan"])
    set_collection(pid_oled, coll_sw)
    bpy.ops.mesh.primitive_uv_sphere_add(radius=0.006, location=(-8.762, -7.365, z_deck + 1.285), segments=10, ring_count=6)
    esp_led = bpy.context.active_object
    esp_led.name = "SW_Espresso_ReadyLED"
    esp_led.data.materials.append(mats["Mat_Emerald_LED"])
    set_collection(esp_led, coll_sw)

    for g_idx, gy_pos in enumerate([-7.75, -7.15]):
        bpy.ops.mesh.primitive_cylinder_add(radius=0.036, depth=0.018, location=(-8.774, gy_pos, z_deck + 1.28), vertices=20)
        g_rim = bpy.context.active_object
        g_rim.name = f"SW_Espresso_GaugeRim_{g_idx+1}"
        g_rim.rotation_euler = (0, math.pi * 0.5, 0)
        g_rim.data.materials.append(mats["Mat_Chrome"])
        set_collection(g_rim, coll_sw)
        bpy.ops.mesh.primitive_cylinder_add(radius=0.028, depth=0.008, location=(-8.763, gy_pos, z_deck + 1.28), vertices=20)
        g_dial = bpy.context.active_object
        g_dial.name = f"SW_Espresso_GaugeDial_{g_idx+1}"
        g_dial.rotation_euler = (0, math.pi * 0.5, 0)
        g_dial.data.materials.append(mats["Mat_Dark_Metal"])
        set_collection(g_dial, coll_sw)

        # Articulated Chrome Steam Wand + Anti-Burn Grip Sleeve
        bpy.ops.mesh.primitive_cylinder_add(radius=0.007, depth=0.16, location=(-8.73, gy_pos, z_deck + 1.11), vertices=12)
        wand = bpy.context.active_object
        wand.name = f"SW_Espresso_SteamWand_{g_idx+1}"
        wand.rotation_euler = (0, math.radians(-22), 0)
        wand.data.materials.append(mats["Mat_Chrome"])
        set_collection(wand, coll_sw)
        bpy.ops.mesh.primitive_cylinder_add(radius=0.011, depth=0.055, location=(-8.75, gy_pos, z_deck + 1.16), vertices=12)
        wgrip = bpy.context.active_object
        wgrip.name = f"SW_Espresso_WandGrip_{g_idx+1}"
        wgrip.rotation_euler = (0, math.radians(-22), 0)
        wgrip.data.materials.append(mats["Mat_Dark_Metal"])
        set_collection(wgrip, coll_sw)

    # Espresso machine top warming rail & cup stack
    for e_i, e_y in enumerate([-7.65, -7.45, -7.25]):
        bpy.ops.mesh.primitive_cylinder_add(radius=0.038, depth=0.065, location=(-9.00, e_y, z_deck + 1.39), vertices=20)
        ecup = bpy.context.active_object
        ecup.name = f"SW_EspressoTopCup_{e_i+1}"
        ecup.data.materials.append(mats["Mat_Porcelain"])
        set_collection(ecup, coll_sw)

    bpy.ops.mesh.primitive_cube_add(size=1.0, location=(-8.73, -7.45, z_deck + 0.96))
    drip = bpy.context.active_object
    drip.name = "SW_Espresso_DripTray"
    drip.scale = (0.14, 0.76, 0.06)
    drip.data.materials.append(mats["Mat_Dark_Metal"])
    set_collection(drip, coll_sw)
    for g_y in [-7.62, -7.28]:
        bpy.ops.mesh.primitive_cylinder_add(radius=0.048, depth=0.06, location=(-8.73, g_y, z_deck + 1.15), vertices=20)
        gh = bpy.context.active_object
        gh.name = f"SW_Espresso_GroupHead_{g_y:.2f}"
        gh.data.materials.append(mats["Mat_Chrome"])
        set_collection(gh, coll_sw)
        bpy.ops.mesh.primitive_cylinder_add(radius=0.015, depth=0.14, location=(-8.63, g_y, z_deck + 1.12), vertices=14)
        pf = bpy.context.active_object
        pf.name = f"SW_Espresso_Portafilter_{g_y:.2f}"
        pf.rotation_euler = (0, math.pi * 0.5, 0)
        pf.data.materials.append(mats["Mat_Dark_Metal"])
        set_collection(pf, coll_sw)

    bpy.ops.mesh.primitive_cylinder_add(radius=0.085, depth=0.22, location=(-8.95, -6.85, z_deck + 1.03), vertices=24)
    gr_b = bpy.context.active_object
    gr_b.name = "SW_Coffee_Grinder_Body"
    gr_b.data.materials.append(mats["Mat_Dark_Metal"])
    set_collection(gr_b, coll_sw)
    bpy.ops.mesh.primitive_cube_add(size=1.0, location=(-8.862, -6.85, z_deck + 1.08))
    gr_disp = bpy.context.active_object
    gr_disp.name = "SW_Coffee_Grinder_DigitalDisplay"
    gr_disp.scale = (0.014, 0.065, 0.045)
    gr_disp.data.materials.append(mats["Mat_Neon_Cyan"])
    set_collection(gr_disp, coll_sw)
    bpy.ops.mesh.primitive_cylinder_add(radius=0.012, depth=0.055, location=(-8.84, -6.85, z_deck + 1.02), vertices=12)
    gr_chute = bpy.context.active_object
    gr_chute.name = "SW_Coffee_Grinder_Chute"
    gr_chute.rotation_euler = (0, math.radians(52), 0)
    gr_chute.data.materials.append(mats["Mat_Chrome"])
    set_collection(gr_chute, coll_sw)
    bpy.ops.mesh.primitive_cone_add(radius1=0.055, radius2=0.105, depth=0.16, location=(-8.95, -6.85, z_deck + 1.22), vertices=24)
    gr_h = bpy.context.active_object
    gr_h.name = "SW_Coffee_Grinder_Hopper"
    gr_h.data.materials.append(mats["Mat_Glass_Boardroom"])
    set_collection(gr_h, coll_sw)

    create_fluted_cylinder_drum("SW_Bar_Center_Display_Island", -7.52, -7.55, 0.38, z_deck, z_deck + 0.88, 28, 0.012, mats["Mat_Champagne_Gold"], coll_sw)
    bpy.ops.mesh.primitive_cylinder_add(radius=0.40, depth=0.04, location=(-7.52, -7.55, z_deck + 0.90), vertices=32)
    bar_isl_top = bpy.context.active_object
    bar_isl_top.name = "SW_Bar_Display_MarbleTop"
    bar_isl_top.data.materials.append(mats["Mat_Marble_White"])
    set_collection(bar_isl_top, coll_sw)
    bpy.ops.mesh.primitive_uv_sphere_add(radius=0.16, location=(-7.52, -7.55, z_deck + 0.94), segments=20, ring_count=12)
    cloche = bpy.context.active_object
    cloche.name = "SW_Bar_Pastry_Cloche"
    cloche.data.materials.append(mats["Mat_Glass_Diorama"])
    set_collection(cloche, coll_sw)

    for st_i, s_ang_deg in enumerate([-40, -10, 20, 50, 82]):
        sa = math.radians(s_ang_deg)
        create_detailed_chair(f"SW_BarStool_{st_i+1}", (-7.35 + math.cos(sa) * 2.02, -7.55 + math.sin(sa) * 2.02, z_deck), sa + math.pi, mats["Mat_Leather_Cream"], mats["Mat_Chrome"], mats["Mat_Dark_Metal"], coll_sw, style="stool")

    create_detailed_console_station("SW_Demo_Pod_North", -4.6, -5.2, 2.25, 50, 108, z_deck, mats["Mat_Corian_White"], mats["Mat_Corian_White"], mats["Mat_Champagne_Gold"], mats["Mat_Neon_Cyan"], mats["Mat_Executive_UI"], mats["Mat_Dark_Metal"], mats["Mat_Chrome"], mats["Mat_Leather_Cream"], coll_sw, num_screens=2, add_stools=False, mat_led_ok=mats["Mat_Emerald_LED"])
    create_detailed_console_station("SW_Demo_Pod_East", -4.8, -5.8, 2.35, -35, 18, z_deck, mats["Mat_Corian_White"], mats["Mat_Corian_White"], mats["Mat_Champagne_Gold"], mats["Mat_Neon_Cyan"], mats["Mat_Executive_UI"], mats["Mat_Dark_Metal"], mats["Mat_Chrome"], mats["Mat_Leather_Cream"], coll_sw, num_screens=2, add_stools=False, mat_led_ok=mats["Mat_Emerald_LED"])

    # Sculpted curved Corian/bronze oval island tables/seating pedestals matching smooth reference silhouette
    for b_idx, (bcx, bcy, br0, br1, ba0, ba1) in enumerate([(-5.2, -5.2, 1.06, 1.56, 54, 110), (-5.0, -5.8, 1.16, 1.66, -40, 12)]):
        create_curved_arc_extrusion(f"SW_IslandPod_Glow_{b_idx+1}", bcx, bcy, br0 + 0.04, br1 - 0.04, ba0 + 2, ba1 - 2, z_deck, z_deck + 0.032, mats["Mat_Neon_Cyan"], coll_sw, steps=22, bevel=0.0)
        create_curved_arc_extrusion(f"SW_IslandPod_Plinth_{b_idx+1}", bcx, bcy, br0 + 0.02, br1 - 0.02, ba0 + 1, ba1 - 1, z_deck + 0.032, z_deck + 0.09, mats["Mat_Champagne_Gold"], coll_sw, steps=24, bevel=0.008)
        create_curved_arc_extrusion(f"SW_IslandPod_Shell_{b_idx+1}", bcx, bcy, br0, br1, ba0, ba1, z_deck + 0.09, z_deck + 0.44, mats["Mat_Corian_White"], coll_sw, steps=26, bevel=0.035)
        create_curved_arc_extrusion(f"SW_IslandPod_BronzeTray_{b_idx+1}", bcx, bcy, br0 + 0.05, br1 - 0.05, ba0 + 3, ba1 - 3, z_deck + 0.44, z_deck + 0.48, mats["Mat_Leather_Taupe"], coll_sw, steps=24, bevel=0.015)

        # Smart Wireless Qi Charging Puck + Tilted Visitor Tablet Dock on Island Pod
        pm_r = (br0 + br1) * 0.5
        pm_a = math.radians((ba0 + ba1) * 0.5)
        tx_pod, ty_pod = bcx + math.cos(pm_a) * pm_r, bcy + math.sin(pm_a) * pm_r
        t_tang = pm_a + math.pi * 0.5
        bpy.ops.mesh.primitive_cylinder_add(radius=0.045, depth=0.010, location=(tx_pod - math.cos(t_tang) * 0.24, ty_pod - math.sin(t_tang) * 0.24, z_deck + 0.484), vertices=18)
        p_qi = bpy.context.active_object
        p_qi.name = f"SW_IslandPod_QiPad_{b_idx+1}"
        p_qi.data.materials.append(mats["Mat_Dark_Metal"])
        set_collection(p_qi, coll_sw)
        bpy.ops.mesh.primitive_torus_add(major_radius=0.038, minor_radius=0.0035, location=(tx_pod - math.cos(t_tang) * 0.24, ty_pod - math.sin(t_tang) * 0.24, z_deck + 0.489), major_segments=22, minor_segments=8)
        p_qig = bpy.context.active_object
        p_qig.name = f"SW_IslandPod_QiGlow_{b_idx+1}"
        p_qig.data.materials.append(mats["Mat_Neon_Cyan"])
        set_collection(p_qig, coll_sw)

        kbx, kby = tx_pod + math.cos(t_tang) * 0.14, ty_pod + math.sin(t_tang) * 0.14
        bpy.ops.mesh.primitive_cube_add(size=1.0, location=(kbx, kby, z_deck + 0.486))
        p_tbase = bpy.context.active_object
        p_tbase.name = f"SW_IslandPod_TabletDock_{b_idx+1}"
        p_tbase.scale = (0.09, 0.14, 0.012)
        p_tbase.rotation_euler = (0, 0, pm_a + math.pi)
        p_tbase.data.materials.append(mats["Mat_Chrome"])
        set_collection(p_tbase, coll_sw)
        bpy.ops.mesh.primitive_cube_add(size=1.0, location=(kbx, kby, z_deck + 0.542))
        p_tchs = bpy.context.active_object
        p_tchs.name = f"SW_IslandPod_TabletChassis_{b_idx+1}"
        p_tchs.scale = (0.012, 0.22, 0.15)
        p_tchs.rotation_euler = (0, math.radians(24), pm_a + math.pi)
        p_tchs.data.materials.append(mats["Mat_Dark_Metal"])
        set_collection(p_tchs, coll_sw)
        create_uv_flat_panel(f"SW_IslandPod_TabletScreen_{b_idx+1}", (kbx - math.cos(pm_a) * 0.008, kby - math.sin(pm_a) * 0.008, z_deck + 0.545), (0.008, 0.20, 0.134), (0, math.radians(24), pm_a + math.pi), mats["Mat_Executive_UI"], coll_sw, uv_face="Y_Z")

    bpy.context.view_layer.update()
    m_pod1 = Matrix.Translation((0.6266, 0.1466, 0.0))
    m_pod2 = Matrix.Translation((-0.0276, 0.2293, 0.0)) @ Matrix.Rotation(0.0511, 4, 'Z')
    for obj in bpy.data.objects:
        if obj.name.startswith("SW_IslandPod_") and obj.name.endswith("_1"):
            obj.matrix_world = m_pod1 @ obj.matrix_world
        elif obj.name.startswith("SW_IslandPod_") and obj.name.endswith("_2"):
            obj.matrix_world = m_pod2 @ obj.matrix_world

    create_sculpted_planter("SW_Lounge_Planter", -2.75, -8.85, z_deck, mats["Mat_Corian_White"], mats["Mat_Champagne_Gold"], mats["Mat_Soil_Dark"], mats["Mat_Wood_Walnut"], mats["Mat_Botanical_Leaf"], coll_sw, scale_f=0.95, mat_leaf_young=mats["Mat_Botanical_Leaf_Young"])

    # --------------------------------------------------------------------------
    # 8. QUADRANT SE: BOARDROOM (UV 4K DISPLAY, LAPTOPS) & VIP MAJLIS
    # --------------------------------------------------------------------------
    br_cx, br_cy = 4.45, -6.35
    br_rot = math.radians(-28)
    cb, sb = math.cos(br_rot), math.sin(br_rot)

    def to_br_world(lx, ly):
        return (br_cx + lx * cb - ly * sb, br_cy + lx * sb + ly * cb)

    for w_name, (lx, ly), (w_len, w_thk) in [
        ("SE_BR_Wall_Back",   (0.0, -1.35), (2.52, 0.04)),
        ("SE_BR_Wall_Right",  (1.68, 0.0),  (0.04, 1.86)),
        ("SE_BR_Wall_Left",   (-1.68, 0.0), (0.04, 1.86)),
        ("SE_BR_Wall_FrontL", (-0.92, 1.35), (0.68, 0.04)),
        ("SE_BR_Wall_FrontR", (0.92, 1.35),  (0.68, 0.04)),
    ]:
        wx, wy = to_br_world(lx, ly)
        bpy.ops.mesh.primitive_cube_add(size=1.0, location=(wx, wy, z_deck + 1.08))
        gw = bpy.context.active_object
        gw.name = w_name
        gw.scale = (w_len, w_thk, 2.12)
        gw.rotation_euler = (0, 0, br_rot)
        gw.data.materials.append(mats["Mat_Glass_Boardroom"])
        set_collection(gw, coll_se)
        for ch_i, cz in enumerate([z_deck + 0.025, z_deck + 2.15]):
            bpy.ops.mesh.primitive_cube_add(size=1.0, location=(wx, wy, cz))
            ch = bpy.context.active_object
            ch.name = f"{w_name}_GoldChannel_{ch_i}"
            ch.scale = (w_len + 0.01, w_thk + 0.03, 0.05)
            ch.rotation_euler = (0, 0, br_rot)
            ch.data.materials.append(mats["Mat_Champagne_Gold"])
            set_collection(ch, coll_se)

    # Seamless curved bent-glass boardroom corners (R=0.42m matching reference architectural wrap)
    br_deg = math.degrees(br_rot)
    for c_idx, (clx, cly, a0_c, a1_c) in enumerate([
        ( 1.26, -0.93, -90,   0),
        ( 1.26,  0.93,   0,  90),
        (-1.26,  0.93,  90, 180),
        (-1.26, -0.93, 180, 270),
    ]):
        cwx, cwy = to_br_world(clx, cly)
        create_curved_arc_extrusion(f"SE_BR_CurvedCornerGlass_{c_idx+1}", cwx, cwy, 0.40, 0.44, br_deg + a0_c, br_deg + a1_c, z_deck + 0.02, z_deck + 2.14, mats["Mat_Glass_Boardroom"], coll_se, steps=12, bevel=0.0)
        create_curved_arc_extrusion(f"SE_BR_CurvedCornerBot_{c_idx+1}", cwx, cwy, 0.39, 0.45, br_deg + a0_c, br_deg + a1_c, z_deck, z_deck + 0.05, mats["Mat_Champagne_Gold"], coll_se, steps=12, bevel=0.005)
        create_curved_arc_extrusion(f"SE_BR_CurvedCornerTop_{c_idx+1}", cwx, cwy, 0.39, 0.45, br_deg + a0_c, br_deg + a1_c, z_deck + 2.125, z_deck + 2.175, mats["Mat_Champagne_Gold"], coll_se, steps=12, bevel=0.005)

    for mp_i, (mx_l, my_l) in enumerate([(0.0, -1.35), (-1.68, 0.0), (1.68, 0.0), (-0.58, 1.35), (0.58, 1.35)]):
        mpx, mpy = to_br_world(mx_l, my_l)
        bpy.ops.mesh.primitive_cube_add(size=1.0, location=(mpx, mpy, z_deck + 1.09))
        mp = bpy.context.active_object
        mp.name = f"SE_BR_Mullion_{mp_i+1}"
        mp.scale = (0.032, 0.052, 2.12)
        mp.rotation_euler = (0, 0, br_rot)
        mp.data.materials.append(mats["Mat_Champagne_Gold"])
        set_collection(mp, coll_se)

    hx, hy = to_br_world(0.0, 1.35)
    bpy.ops.mesh.primitive_cube_add(size=1.0, location=(hx, hy, z_deck + 2.15))
    hdr = bpy.context.active_object
    hdr.name = "SE_BR_Door_Gold_Header"
    hdr.scale = (1.16, 0.07, 0.05)
    hdr.rotation_euler = (0, 0, br_rot)
    hdr.data.materials.append(mats["Mat_Champagne_Gold"])
    set_collection(hdr, coll_se)

    dx_d, dy_d = to_br_world(-0.14, 1.70)
    bpy.ops.mesh.primitive_cube_add(size=1.0, location=(dx_d, dy_d, z_deck + 1.06))
    door = bpy.context.active_object
    door.name = "SE_BR_Open_Glass_Door"
    door.scale = (1.02, 0.03, 2.08)
    door.rotation_euler = (0, 0, br_rot + math.radians(38))
    door.data.materials.append(mats["Mat_Glass_Boardroom"])
    set_collection(door, coll_se)

    dhx, dhy = to_br_world(0.18, 1.94)
    bpy.ops.mesh.primitive_cylinder_add(radius=0.015, depth=0.65, location=(dhx, dhy, z_deck + 1.05), vertices=12)
    dh = bpy.context.active_object
    dh.name = "SE_BR_Door_PullHandle"
    dh.data.materials.append(mats["Mat_Champagne_Gold"])
    set_collection(dh, coll_se)

    # 4K Boardroom Presentation TV with Crisp UV-Mapped SCADA Dashboard UI + Conference Soundbar & Rear Pod!
    tvx, tvy = to_br_world(-1.50, 0.0)
    bpy.ops.mesh.primitive_cube_add(size=1.0, location=(tvx, tvy, z_deck + 1.28))
    tv_bez = bpy.context.active_object
    tv_bez.name = "SE_BR_Presentation_TV_Frame"
    tv_bez.scale = (0.045, 1.35, 0.80)
    tv_bez.rotation_euler = (0, 0, br_rot)
    tv_bez.data.materials.append(mats["Mat_Dark_Metal"])
    set_collection(tv_bez, coll_se)

    tvbx, tvby = to_br_world(-1.545, 0.0)
    bpy.ops.mesh.primitive_cube_add(size=1.0, location=(tvbx, tvby, z_deck + 1.25))
    tv_pod = bpy.context.active_object
    tv_pod.name = "SE_BR_Presentation_TV_Backpack"
    tv_pod.scale = (0.048, 0.60, 0.42)
    tv_pod.rotation_euler = (0, 0, br_rot)
    tv_pod.data.materials.append(mats["Mat_Dark_Metal"])
    set_collection(tv_pod, coll_se)
    for tfin_y in [-0.20, 0.20]:
        tfx, tfy = to_br_world(-1.572, tfin_y)
        bpy.ops.mesh.primitive_cube_add(size=1.0, location=(tfx, tfy, z_deck + 1.25))
        tfin = bpy.context.active_object
        tfin.name = f"SE_BR_TV_CoolingLouver_{tfin_y:.2f}"
        tfin.scale = (0.012, 0.042, 0.34)
        tfin.rotation_euler = (0, 0, br_rot)
        tfin.data.materials.append(mats["Mat_Chrome"])
        set_collection(tfin, coll_se)

    tvcx, tvcy = to_br_world(-1.485, 0.0)
    bpy.ops.mesh.primitive_cube_add(size=1.0, location=(tvcx, tvcy, z_deck + 1.715))
    tv_sb = bpy.context.active_object
    tv_sb.name = "SE_BR_TV_AICameraBar"
    tv_sb.scale = (0.065, 0.46, 0.048)
    tv_sb.rotation_euler = (0, 0, br_rot)
    tv_sb.data.materials.append(mats["Mat_Dark_Metal"])
    set_collection(tv_sb, coll_se)
    tvlx, tvly = to_br_world(-1.448, 0.0)
    bpy.ops.mesh.primitive_cylinder_add(radius=0.016, depth=0.024, location=(tvlx, tvly, z_deck + 1.715), vertices=16)
    tv_lens = bpy.context.active_object
    tv_lens.name = "SE_BR_TV_AICameraLens"
    tv_lens.rotation_euler = (0, math.pi * 0.5, br_rot)
    tv_lens.data.materials.append(mats["Mat_Chrome"])
    set_collection(tv_lens, coll_se)
    tvledx, tvledy = to_br_world(-1.45, 0.14)
    bpy.ops.mesh.primitive_uv_sphere_add(radius=0.0055, location=(tvledx, tvledy, z_deck + 1.715), segments=10, ring_count=6)
    tv_led = bpy.context.active_object
    tv_led.name = "SE_BR_TV_CameraLED"
    tv_led.data.materials.append(mats["Mat_Emerald_LED"])
    set_collection(tv_led, coll_se)

    tvfx, tvfy = to_br_world(-1.47, 0.0)
    create_uv_flat_panel("SE_BR_Presentation_TV_Screen", (tvfx, tvfy, z_deck + 1.28), (0.012, 1.28, 0.74), (0, 0, br_rot), mats["Mat_Executive_UI"], coll_se, uv_face="Y_Z")
    bpy.ops.mesh.primitive_cylinder_add(radius=0.03, depth=0.92, location=(tvx, tvy, z_deck + 0.46), vertices=18)
    tv_st = bpy.context.active_object
    tv_st.name = "SE_BR_Presentation_TV_Stand"
    tv_st.data.materials.append(mats["Mat_Champagne_Gold"])
    set_collection(tv_st, coll_se)
    bpy.ops.mesh.primitive_cylinder_add(radius=0.22, depth=0.025, location=(tvx, tvy, z_deck + 0.014), vertices=24)
    tv_base = bpy.context.active_object
    tv_base.name = "SE_BR_Presentation_TV_BasePlate"
    tv_base.data.materials.append(mats["Mat_Champagne_Gold"])
    set_collection(tv_base, coll_se)

    tbl_pts = build_rounded_corner_points([(-1.22, -0.52), (1.22, -0.52), (1.22, 0.52), (-1.22, 0.52)], 0.22, closed=True, arc_steps=10)
    extrude_closed_2d_slab("SE_BR_Conference_TableTop", [to_br_world(x, y) for (x, y) in tbl_pts], z_deck + 0.70, z_deck + 0.755, mats["Mat_Wood_Walnut"], coll_se, bevel_top=0.015)
    ax_t, ay_t = to_br_world(0.0, 0.0)
    bpy.ops.mesh.primitive_cube_add(size=1.0, location=(ax_t, ay_t, z_deck + 0.758))
    av_bar = bpy.context.active_object
    av_bar.name = "SE_BR_Table_AV_Tray"
    av_bar.scale = (1.35, 0.14, 0.012)
    av_bar.rotation_euler = (0, 0, br_rot)
    av_bar.data.materials.append(mats["Mat_Dark_Metal"])
    set_collection(av_bar, coll_se)

    # 360-Degree Conference Smart Speakerphone & Camera Hub + Dual Connectivity Hubs on AV Tray
    hx_av, hy_av = to_br_world(-0.14, 0.0)
    bpy.ops.mesh.primitive_cylinder_add(radius=0.088, depth=0.024, location=(hx_av, hy_av, z_deck + 0.774), vertices=24)
    hub_b = bpy.context.active_object
    hub_b.name = "SE_BR_Table_360SpeakerHub"
    hub_b.data.materials.append(mats["Mat_Dark_Metal"])
    set_collection(hub_b, coll_se)
    bpy.ops.mesh.primitive_cylinder_add(radius=0.068, depth=0.036, location=(hx_av, hy_av, z_deck + 0.794), vertices=24)
    hub_m = bpy.context.active_object
    hub_m.name = "SE_BR_Table_360SpeakerMesh"
    hub_m.data.materials.append(mats["Mat_Chrome"])
    set_collection(hub_m, coll_se)
    bpy.ops.mesh.primitive_torus_add(major_radius=0.064, minor_radius=0.0045, location=(hx_av, hy_av, z_deck + 0.810), major_segments=24, minor_segments=8)
    hub_g = bpy.context.active_object
    hub_g.name = "SE_BR_Table_360HubGlowRing"
    hub_g.data.materials.append(mats["Mat_Neon_Cyan"])
    set_collection(hub_g, coll_se)
    bpy.ops.mesh.primitive_uv_sphere_add(radius=0.028, location=(hx_av, hy_av, z_deck + 0.822), segments=16, ring_count=10)
    hub_cam = bpy.context.active_object
    hub_cam.name = "SE_BR_Table_360CameraDome"
    hub_cam.data.materials.append(mats["Mat_Dark_Metal"])
    set_collection(hub_cam, coll_se)

    for px_o in [-0.52, 0.52]:
        px_av, py_av = to_br_world(px_o, 0.0)
        bpy.ops.mesh.primitive_cube_add(size=1.0, location=(px_av, py_av, z_deck + 0.768))
        pwr = bpy.context.active_object
        pwr.name = f"SE_BR_Table_PowerDataPort_{px_o:.2f}"
        pwr.scale = (0.14, 0.085, 0.012)
        pwr.rotation_euler = (0, 0, br_rot)
        pwr.data.materials.append(mats["Mat_Chrome"])
        set_collection(pwr, coll_se)

    cx_w, cy_w = to_br_world(0.25, 0.0)
    bpy.ops.mesh.primitive_cylinder_add(radius=0.045, depth=0.22, location=(cx_w, cy_w, z_deck + 0.87), vertices=14)
    carafe = bpy.context.active_object
    carafe.name = "SE_BR_Water_Carafe"
    carafe.data.materials.append(mats["Mat_Glass_Diorama"])
    set_collection(carafe, coll_se)

    for gx_o in [-0.75, 0.75]:
        gx_w, gy_w = to_br_world(gx_o, 0.0)
        bpy.ops.mesh.primitive_cylinder_add(radius=0.14, depth=0.70, location=(gx_w, gy_w, z_deck + 0.35), vertices=20)
        leg = bpy.context.active_object
        leg.name = f"SE_BR_Table_Pedestal_{gx_o:.2f}"
        leg.data.materials.append(mats["Mat_Dark_Metal"])
        set_collection(leg, coll_se)

    px_l, py_l = to_br_world(0.0, 0.0)
    bpy.ops.mesh.primitive_cube_add(size=1.0, location=(px_l, py_l, z_deck + 1.86))
    pend = bpy.context.active_object
    pend.name = "SE_BR_Linear_Gold_Pendant"
    pend.scale = (1.65, 0.085, 0.055)
    pend.rotation_euler = (0, 0, br_rot)
    pend.data.materials.append(mats["Mat_Champagne_Gold"])
    set_collection(pend, coll_se)
    bpy.ops.mesh.primitive_cube_add(size=1.0, location=(px_l, py_l, z_deck + 1.83))
    pend_g = bpy.context.active_object
    pend_g.name = "SE_BR_Linear_Pendant_LED"
    pend_g.scale = (1.58, 0.06, 0.015)
    pend_g.rotation_euler = (0, 0, br_rot)
    pend_g.data.materials.append(mats["Mat_Warm_Lamp"])
    set_collection(pend_g, coll_se)

    for ch_i, (cx_l, cy_l, ang_l) in enumerate([(-0.74,-0.82,math.pi*0.5),(0.0,-0.82,math.pi*0.5),(0.74,-0.82,math.pi*0.5),(-0.74,0.82,-math.pi*0.5),(0.0,0.82,-math.pi*0.5),(0.74,0.82,-math.pi*0.5)]):
        wx, wy = to_br_world(cx_l, cy_l)
        create_detailed_chair(f"SE_BR_Chair_{ch_i+1}", (wx, wy, z_deck), br_rot + ang_l, mats["Mat_Leather_Cream"], mats["Mat_Chrome"], mats["Mat_Dark_Metal"], coll_se, style="office")

        # Open 110-degree Ultra-Thin Executive Laptop (Anodized Base + Recessed Keyboard/Trackpad + Glowing UI Screen)
        dx_lap, dy_lap = math.cos(ang_l), math.sin(ang_l)
        lap_rot = br_rot + ang_l
        lx_f, ly_f = to_br_world(cx_l, cy_l * 0.44)
        bpy.ops.mesh.primitive_cube_add(size=1.0, location=(lx_f, ly_f, z_deck + 0.761))
        lap = bpy.context.active_object
        lap.name = f"SE_BR_LaptopBase_{ch_i+1}"
        lap.scale = (0.21, 0.30, 0.010)
        lap.rotation_euler = (0, 0, lap_rot)
        lap.data.materials.append(mats["Mat_Chrome"] if ch_i % 2 == 0 else mats["Mat_Dark_Metal"])
        set_collection(lap, coll_se)

        kx_w, ky_w = to_br_world(cx_l + dx_lap * 0.025, cy_l * 0.44 + dy_lap * 0.025)
        bpy.ops.mesh.primitive_cube_add(size=1.0, location=(kx_w, ky_w, z_deck + 0.767))
        kbd = bpy.context.active_object
        kbd.name = f"SE_BR_LaptopKeyboard_{ch_i+1}"
        kbd.scale = (0.105, 0.255, 0.003)
        kbd.rotation_euler = (0, 0, lap_rot)
        kbd.data.materials.append(mats["Mat_Dark_Metal"])
        set_collection(kbd, coll_se)

        tx_w, ty_w = to_br_world(cx_l - dx_lap * 0.056, cy_l * 0.44 - dy_lap * 0.056)
        bpy.ops.mesh.primitive_cube_add(size=1.0, location=(tx_w, ty_w, z_deck + 0.767))
        tpad = bpy.context.active_object
        tpad.name = f"SE_BR_LaptopTrackpad_{ch_i+1}"
        tpad.scale = (0.055, 0.105, 0.0025)
        tpad.rotation_euler = (0, 0, lap_rot)
        tpad.data.materials.append(mats["Mat_Dark_Metal"] if ch_i % 2 == 0 else mats["Mat_Chrome"])
        set_collection(tpad, coll_se)

        hx_l, hy_l = to_br_world(cx_l + dx_lap * 0.102, cy_l * 0.44 + dy_lap * 0.102)
        bpy.ops.mesh.primitive_cube_add(size=1.0, location=(hx_l, hy_l, z_deck + 0.768))
        hinge = bpy.context.active_object
        hinge.name = f"SE_BR_LaptopHinge_{ch_i+1}"
        hinge.scale = (0.012, 0.22, 0.010)
        hinge.rotation_euler = (0, 0, lap_rot)
        hinge.data.materials.append(mats["Mat_Dark_Metal"])
        set_collection(hinge, coll_se)

        lx_lid, ly_lid = to_br_world(cx_l + dx_lap * 0.134, cy_l * 0.44 + dy_lap * 0.134)
        bpy.ops.mesh.primitive_cube_add(size=1.0, location=(lx_lid, ly_lid, z_deck + 0.854))
        lid = bpy.context.active_object
        lid.name = f"SE_BR_LaptopLid_{ch_i+1}"
        lid.scale = (0.009, 0.30, 0.19)
        lid.rotation_euler = (0, math.radians(20), lap_rot)
        lid.data.materials.append(mats["Mat_Chrome"] if ch_i % 2 == 0 else mats["Mat_Dark_Metal"])
        set_collection(lid, coll_se)

        lx_scr, ly_scr = to_br_world(cx_l + dx_lap * 0.128, cy_l * 0.44 + dy_lap * 0.128)
        lap_mat = mats["Mat_Executive_UI"] if ch_i % 2 == 0 else mats["Mat_Radar_UI"]
        create_uv_flat_panel(f"SE_BR_LaptopScreen_{ch_i+1}", (lx_scr, ly_scr, z_deck + 0.852), (0.006, 0.276, 0.166), (0, math.radians(20), lap_rot), lap_mat, coll_se, uv_face="Y_Z")

        # Water tumbler right next to each laptop
        gx_t, gy_t = to_br_world(cx_l + 0.21, cy_l * 0.36)
        bpy.ops.mesh.primitive_cylinder_add(radius=0.025, depth=0.075, location=(gx_t, gy_t, z_deck + 0.79), vertices=24)
        tum = bpy.context.active_object
        tum.name = f"SE_BR_GlassTumbler_{ch_i+1}"
        tum.data.materials.append(mats["Mat_Glass_Diorama"])
        set_collection(tum, coll_se)

    bpy.context.view_layer.update()
    m_br = (
        Matrix.Translation((-4.3383, -3.3233, -0.059))
        @ Matrix.Rotation(0.4852, 4, 'Z')
        @ Matrix.Diagonal((1.2503, 1.2503, 1.05, 1.0))
    )
    for obj in bpy.data.objects:
        if obj.name.startswith("SE_BR_"):
            obj.matrix_world = m_br @ obj.matrix_world

    maj_floor_pts = arc_points(7.42, -4.18, 2.04, 0.0, 2 * math.pi, steps=40)[:-1]
    extrude_closed_2d_slab("SE_VIP_Majlis_Wood_Floor", maj_floor_pts, z_deck, z_deck + 0.018, mats["Mat_Wood_Majlis"], coll_se, bevel_top=0.006)
    maj_rug_pts = arc_points(7.42, -4.18, 1.72, 0.0, 2 * math.pi, steps=36)[:-1]
    extrude_closed_2d_slab("SE_VIP_Majlis_Plush_Rug", maj_rug_pts, z_deck + 0.015, z_deck + 0.030, mats["Mat_Rug_Sand"], coll_se, bevel_top=0.005)
    create_annular_ring("SE_VIP_Majlis_Rug_GoldBorder", 7.42, -4.18, 1.62, 1.67, z_deck + 0.028, z_deck + 0.033, mats["Mat_Pillow_Gold"], coll_se, segs=48)

    mash_arc_pts = arc_points(7.42, -4.18, 2.06, math.radians(-42), math.radians(142), steps=32)
    create_mashrabiya_curved_lattice("SE_VIP_Majlis_Curved_Mashrabiya", mash_arc_pts, z_deck + 0.01, z_deck + 2.24, 0.075, mats["Mat_Mashrabiya_Gold"], coll_se, n_diag_u=38, n_diag_v=9, vault_overhang=0.46, add_stars=True)
    create_curved_arc_extrusion("SE_Majlis_Mashrabiya_WarmGlow", 7.42, -4.18, 2.02, 2.05, -40, 140, z_deck + 0.015, z_deck + 0.045, mats["Mat_Warm_Lamp"], coll_se, steps=28, bevel=0.0)
    create_curved_arc_extrusion("SE_Majlis_Mashrabiya_Crown", 7.42, -4.18, 2.00, 2.11, -43, 143, z_deck + 2.24, z_deck + 2.30, mats["Mat_Champagne_Gold"], coll_se, steps=28, bevel=0.01)

    create_segmented_curved_sofa("SE_Majlis_Sofa", 7.42, -4.18, 1.04, 1.85, -40, 140, z_deck + 0.030, 6, mats["Mat_Champagne_Gold"], mats["Mat_Leather_Cream"], mats["Mat_Pillow_Gold"], mats["Mat_Rug_Sand"], coll_se)

    for mt_i, (mx, my, mr, mh) in enumerate([(7.12, -4.28, 0.40, 0.34), (7.62, -3.78, 0.31, 0.28), (6.78, -3.84, 0.24, 0.24)]):
        create_fluted_cylinder_drum(f"SE_Majlis_TableFluted_{mt_i+1}", mx, my, mr * 0.72, z_deck + 0.03, z_deck + mh - 0.01, 28, 0.014, mats["Mat_Champagne_Gold"], coll_se)
        bpy.ops.mesh.primitive_cylinder_add(radius=mr, depth=0.045, location=(mx, my, z_deck + mh + 0.01), vertices=48)
        mtop = bpy.context.active_object
        mtop.name = f"SE_Majlis_TableTop_{mt_i+1}"
        mtop.data.materials.append(mats["Mat_Marble_White"])
        set_collection(mtop, coll_se)

    tz = z_deck + 0.375
    bpy.ops.mesh.primitive_cylinder_add(radius=0.18, depth=0.015, location=(7.12, -4.28, tz), vertices=36)
    m_tray = bpy.context.active_object
    m_tray.name = "SE_Majlis_Serving_Tray"
    m_tray.data.materials.append(mats["Mat_Champagne_Gold"])
    set_collection(m_tray, coll_se)
    bpy.ops.mesh.primitive_cylinder_add(radius=0.045, depth=0.14, location=(7.10, -4.26, tz + 0.075), vertices=32)
    dallah = bpy.context.active_object
    dallah.name = "SE_Majlis_Gold_Dallah_Body"
    dallah.data.materials.append(mats["Mat_Champagne_Gold"])
    set_collection(dallah, coll_se)
    bpy.ops.mesh.primitive_cone_add(radius1=0.045, radius2=0.008, depth=0.08, location=(7.10, -4.26, tz + 0.18), vertices=32)
    d_lid = bpy.context.active_object
    d_lid.name = "SE_Majlis_Gold_Dallah_Lid"
    d_lid.data.materials.append(mats["Mat_Champagne_Gold"])
    set_collection(d_lid, coll_se)
    for f_i, f_ang in enumerate([30, 150, 270]):
        fa = math.radians(f_ang)
        bpy.ops.mesh.primitive_cylinder_add(radius=0.022, depth=0.038, location=(7.12 + math.cos(fa) * 0.10, -4.28 + math.sin(fa) * 0.10, tz + 0.025), vertices=24)
        fin = bpy.context.active_object
        fin.name = f"SE_Majlis_Finjan_{f_i+1}"
        fin.data.materials.append(mats["Mat_Porcelain"])
        set_collection(fin, coll_se)

    # 3 Ornate Multi-Tier Brass Cage Hanging Lanterns inside Vaulted Majlis Alcove
    for lan_i, la_deg in enumerate([-8, 48, 102]):
        la = math.radians(la_deg)
        lx, ly = 7.42 + math.cos(la) * 1.62, -4.18 + math.sin(la) * 1.62
        bpy.ops.mesh.primitive_cylinder_add(radius=0.008, depth=0.44, location=(lx, ly, z_deck + 2.02), vertices=16)
        l_rod = bpy.context.active_object
        l_rod.name = f"SE_Majlis_LanternRod_{lan_i+1}"
        l_rod.data.materials.append(mats["Mat_Champagne_Gold"])
        set_collection(l_rod, coll_se)
        bpy.ops.mesh.primitive_cone_add(radius1=0.095, radius2=0.015, depth=0.07, location=(lx, ly, z_deck + 1.815), vertices=24)
        l_cap = bpy.context.active_object
        l_cap.name = f"SE_Majlis_LanternCap_{lan_i+1}"
        l_cap.data.materials.append(mats["Mat_Champagne_Gold"])
        set_collection(l_cap, coll_se)
        bpy.ops.mesh.primitive_uv_sphere_add(radius=0.068, location=(lx, ly, z_deck + 1.69), segments=24, ring_count=16)
        l_g = bpy.context.active_object
        l_g.name = f"SE_Majlis_LanternBody_{lan_i+1}"
        l_g.scale = (1.0, 1.0, 1.45)
        l_g.data.materials.append(mats["Mat_Warm_Lamp"])
        set_collection(l_g, coll_se)
        for cg_i in range(8):
            ca = 2.0 * math.pi * cg_i / 8.0
            bpy.ops.mesh.primitive_cylinder_add(radius=0.006, depth=0.22, location=(lx + math.cos(ca) * 0.088, ly + math.sin(ca) * 0.088, z_deck + 1.69), vertices=10)
            cg = bpy.context.active_object
            cg.name = f"SE_Majlis_LanternRib_{lan_i+1}_{cg_i+1}"
            cg.data.materials.append(mats["Mat_Mashrabiya_Gold"])
            set_collection(cg, coll_se)
        bpy.ops.mesh.primitive_cone_add(radius1=0.06, radius2=0.004, depth=0.075, location=(lx, ly, z_deck + 1.56), vertices=20)
        l_bot = bpy.context.active_object
        l_bot.name = f"SE_Majlis_LanternFinial_{lan_i+1}"
        l_bot.rotation_euler = (math.pi, 0, 0)
        l_bot.data.materials.append(mats["Mat_Champagne_Gold"])
        set_collection(l_bot, coll_se)

    for ac_i, (ax, ay, a_rot) in enumerate([(7.05, -7.85, math.radians(35)), (8.45, -7.10, math.radians(150))]):
        bpy.ops.mesh.primitive_cylinder_add(radius=0.44, depth=0.34, location=(ax, ay, z_deck + 0.18), vertices=44)
        ac_seat = bpy.context.active_object
        ac_seat.name = f"SE_Corner_Armchair_{ac_i+1}_Seat"
        ac_seat.data.materials.append(mats["Mat_Leather_Cream"])
        set_collection(ac_seat, coll_se)
        bpy.ops.mesh.primitive_uv_sphere_add(radius=0.42, location=(ax, ay, z_deck + 0.345), segments=36, ring_count=18)
        ac_pad = bpy.context.active_object
        ac_pad.name = f"SE_Corner_Armchair_{ac_i+1}_SeatPad"
        ac_pad.scale = (1.0, 1.0, 0.16)
        ac_pad.data.materials.append(mats["Mat_Leather_Cream"])
        set_collection(ac_pad, coll_se)
        create_curved_arc_extrusion(f"SE_Corner_Armchair_{ac_i+1}_Back", ax, ay, 0.32, 0.46, math.degrees(a_rot) + 115, math.degrees(a_rot) + 245, z_deck + 0.34, z_deck + 0.72, mats["Mat_Leather_Cream"], coll_se, steps=28, bevel=0.04)

    create_fluted_cylinder_drum("SE_Corner_SideTable_Base", 7.75, -7.65, 0.20, z_deck, z_deck + 0.36, 28, 0.01, mats["Mat_Champagne_Gold"], coll_se)
    bpy.ops.mesh.primitive_cylinder_add(radius=0.28, depth=0.04, location=(7.75, -7.65, z_deck + 0.38), vertices=44)
    c_tbl = bpy.context.active_object
    c_tbl.name = "SE_Corner_SideTable_Top"
    c_tbl.data.materials.append(mats["Mat_Marble_White"])
    set_collection(c_tbl, coll_se)

    bpy.ops.mesh.primitive_cylinder_add(radius=0.14, depth=0.035, location=(9.05, -6.15, z_deck + 0.018), vertices=36)
    lbase = bpy.context.active_object
    lbase.name = "SE_Majlis_Lamp_Base"
    lbase.data.materials.append(mats["Mat_Champagne_Gold"])
    set_collection(lbase, coll_se)
    bpy.ops.mesh.primitive_cylinder_add(radius=0.022, depth=1.35, location=(9.05, -6.15, z_deck + 0.70), vertices=20)
    lpole = bpy.context.active_object
    lpole.name = "SE_Majlis_Lamp_Pole"
    lpole.data.materials.append(mats["Mat_Champagne_Gold"])
    set_collection(lpole, coll_se)
    bpy.ops.mesh.primitive_cylinder_add(radius=0.20, depth=0.38, location=(9.05, -6.15, z_deck + 1.44), vertices=40)
    lshade = bpy.context.active_object
    lshade.name = "SE_Majlis_Lamp_Shade"
    lshade.data.materials.append(mats["Mat_Warm_Lamp"])
    set_collection(lshade, coll_se)

    pt_data = bpy.data.lights.new("SE_Majlis_Warm_Accent_Light", type='POINT')
    pt_data.energy = 260.0
    pt_data.shadow_soft_size = 0.65
    pt_data.color = (1.0, 0.78, 0.45)
    pt_obj = bpy.data.objects.new("SE_Majlis_Warm_Accent_Light", pt_data)
    pt_obj.location = (7.45, -4.35, 2.05)
    coll_lights.objects.link(pt_obj)

    for ln_n, lloc, lcol, lpow in [
        ("SW_Barista_Warm_Accent", (-7.35, -6.40, 2.35), (1.0, 0.80, 0.52), 210.0),
        ("NW_Holo_Cool_Fill", (-6.20, 6.20, 2.40), (0.68, 0.94, 1.0), 170.0),
        ("NE_Diorama_Spot_Accent", (5.60, 5.60, 2.60), (0.88, 0.96, 1.0), 220.0),
    ]:
        pl_d = bpy.data.lights.new(ln_n, type='POINT')
        pl_d.energy = lpow
        pl_d.shadow_soft_size = 0.85
        pl_d.color = lcol
        pl_o = bpy.data.objects.new(ln_n, pl_d)
        pl_o.location = lloc
        coll_lights.objects.link(pl_o)

    create_sculpted_planter("SE_Planter_NorthNook", 4.95, -2.55, z_deck, mats["Mat_Corian_White"], mats["Mat_Champagne_Gold"], mats["Mat_Soil_Dark"], mats["Mat_Wood_Walnut"], mats["Mat_Botanical_Leaf"], coll_se, scale_f=0.95, mat_leaf_young=mats["Mat_Botanical_Leaf_Young"])
    create_sculpted_planter("SE_Planter_FarCorner", 8.72, -8.72, z_deck, mats["Mat_Corian_White"], mats["Mat_Champagne_Gold"], mats["Mat_Soil_Dark"], mats["Mat_Wood_Walnut"], mats["Mat_Botanical_Leaf"], coll_se, scale_f=1.0, mat_leaf_young=mats["Mat_Botanical_Leaf_Young"])

    # --------------------------------------------------------------------------
    # 9. CAMERAS, PHOTOREALISTIC LIGHTING & AGX COLOR MANAGEMENT
    # --------------------------------------------------------------------------
    def add_aimed_camera(name, loc, target=(0, 0, 1.0), lens=42, rot=None):
        cam_data = bpy.data.cameras.new(name)
        cam_data.lens = lens
        cam_data.clip_end = 500.0
        cam_obj = bpy.data.objects.new(name, cam_data)
        cam_obj.location = loc
        cam_obj.rotation_euler = rot if rot is not None else (Vector(target) - Vector(loc)).to_track_quat('-Z', 'Y').to_euler()
        coll_lights.objects.link(cam_obj)
        return cam_obj

    cam_main = add_aimed_camera("Cam_01_Input_Isometric", (0.0151, -28.2054, 22.1019), lens=38.0, rot=(0.905, 0.0, 0.0))
    add_aimed_camera("Cam_02_Tripo_Elevated_Front", (-7.4585, -26.672, 10.4809), lens=34.0, rot=(1.2383, -0.0084, -0.2931))
    add_aimed_camera("Cam_03_TopDown_Plan", (0.0, -0.01, 34.0), lens=32.0, rot=(0.0, 0.0, 0.0))
    add_aimed_camera("Cam_04_SE_Majlis_Side", (21.9531, -13.3893, 8.2291), lens=32.0, rot=(1.2562, 0.0, 0.9889))
    add_aimed_camera("Cam_05_Closeup_Diorama_Core", (-3.5784, -10.9322, 6.4059), lens=28.0, rot=(1.235, 0.0, -0.4201))
    add_aimed_camera("Cam_06_Closeup_NW_IT_Screens", (-2.0, 2.0, 2.8595), lens=22.0, rot=(1.2763, 0.0, 0.7854))
    add_aimed_camera("Cam_07_Closeup_SW_Bar", (-2.1, -2.1, 3.1), lens=22.0, rot=(1.2594, -0.008, 2.3144))
    add_aimed_camera("Cam_08_Closeup_SE_Boardroom_Majlis", (1.894, -1.8073, 3.3023), lens=21.0, rot=(1.1929, 0.0, -2.3574))
    scene.camera = cam_main
    scene.render.resolution_x = 1920
    scene.render.resolution_y = 1080
    scene.render.resolution_percentage = 100

    # Configure Cycles GPU (prefer OptiX, fallback CUDA) with OpenImageDenoise & 1000 adaptive samples
    scene.render.engine = 'CYCLES'
    try:
        c_prefs = bpy.context.preferences.addons['cycles'].preferences
        for gpu_backend in ('OPTIX', 'CUDA'):
            try:
                c_prefs.compute_device_type = gpu_backend
                c_prefs.get_devices()
                gpu_devs = [d for d in c_prefs.devices if d.type == gpu_backend]
                if gpu_devs:
                    for d in c_prefs.devices:
                        d.use = (d.type == gpu_backend)
                    scene.cycles.device = 'GPU'
                    break
            except Exception:
                pass
    except Exception:
        pass
    scene.cycles.samples = 1000
    scene.cycles.use_adaptive_sampling = True
    scene.cycles.adaptive_threshold = 0.01
    scene.cycles.use_denoising = True

    # AgX Color Management for filmic highlights without clipped whites or washed-out emissives
    try:
        scene.view_settings.view_transform = 'AgX'
        scene.view_settings.look = 'AgX - Medium High Contrast'
        scene.view_settings.exposure = 0.15
    except Exception:
        pass

    # Seamless Studio Sky Dome Gradient World Shader (eliminates harsh horizon cut)
    world = bpy.data.worlds.new("Studio_World")
    scene.world = world
    world.use_nodes = True
    wt_nodes, wt_links = world.node_tree.nodes, world.node_tree.links
    bg = wt_nodes.get("Background")
    bg.inputs["Strength"].default_value = 0.38
    w_tc = wt_nodes.new("ShaderNodeTexCoord")
    w_sep = wt_nodes.new("ShaderNodeSeparateXYZ")
    wt_links.new(w_tc.outputs["Generated"], w_sep.inputs["Vector"])
    w_ramp = wt_nodes.new("ShaderNodeValToRGB")
    w_ramp.color_ramp.elements[0].position = 0.02
    w_ramp.color_ramp.elements[0].color = (0.28, 0.29, 0.31, 1.0)
    w_ramp.color_ramp.elements[1].position = 0.52
    w_ramp.color_ramp.elements[1].color = (0.10, 0.12, 0.15, 1.0)
    wt_links.new(w_sep.outputs["Z"], w_ramp.inputs["Fac"])
    wt_links.new(w_ramp.outputs["Color"], bg.inputs["Color"])

    sun1_d = bpy.data.lights.new("Key_Exhibition_Sun", type='SUN')
    sun1_d.energy = 2.6
    sun1_d.angle = math.radians(3.5)
    sun1_d.color = (1.0, 0.96, 0.90)
    sun1 = bpy.data.objects.new("Key_Exhibition_Sun", sun1_d)
    sun1.location = (18, -20, 22)
    sun1.rotation_euler = (Vector((0, 0, 0)) - sun1.location).to_track_quat('-Z', 'Y').to_euler()
    coll_lights.objects.link(sun1)

    area_d = bpy.data.lights.new("Soft_Overhead_Softbox", type='AREA')
    area_d.energy = 3400.0
    area_d.size = 22.0
    area_d.color = (0.94, 0.97, 1.0)
    area_o = bpy.data.objects.new("Soft_Overhead_Softbox", area_d)
    area_o.location = (0.0, 0.0, 22.0)
    coll_lights.objects.link(area_o)

    rim_d = bpy.data.lights.new("Cool_Side_Fill_Softbox", type='AREA')
    rim_d.energy = 1100.0
    rim_d.size = 16.0
    rim_d.color = (0.84, 0.93, 1.0)
    rim_o = bpy.data.objects.new("Cool_Side_Fill_Softbox", rim_d)
    rim_o.location = (-22.0, -14.0, 14.0)
    rim_o.rotation_euler = (Vector((0, 0, 1.0)) - rim_o.location).to_track_quat('-Z', 'Y').to_euler()
    coll_lights.objects.link(rim_o)

    # Apply global angle-aware smooth shading & clean metric Box UVs across all non-UI meshes
    apply_smooth_and_metric_uvs()

    # --------------------------------------------------------------------------
    # 10. SAVE .BLEND & EXPORT GLB / OBJ
    # --------------------------------------------------------------------------
    blend_path = os.path.join(out_dir, "tripo_stand_v10.blend")
    glb_path   = os.path.join(out_dir, "tripo_stand_v10.glb")
    obj_path   = os.path.join(out_dir, "tripo_stand_v10.obj")

    bpy.ops.wm.save_as_mainfile(filepath=blend_path)
    print(f"--> Saved Blender scene (packed textures): {blend_path}")

    bpy.ops.export_scene.gltf(filepath=glb_path, export_format='GLB', export_materials='EXPORT', use_selection=False)
    print(f"--> Exported GLB (embedded textures): {glb_path}")

    bpy.ops.wm.obj_export(filepath=obj_path)
    mtl_path = os.path.splitext(obj_path)[0] + ".mtl"
    if os.path.exists(mtl_path):
        import re
        with open(mtl_path, "r", encoding="utf-8") as mf:
            mtl_txt = mf.read()
        mtl_txt = re.sub(r"^(map_\w+\s+).*[/\\](Tex_[^/\r\n]+\.png)", r"\1tripo_stand_v10_textures/\2", mtl_txt, flags=re.MULTILINE)
        with open(mtl_path, "w", encoding="utf-8") as mf:
            mf.write(mtl_txt)
    print(f"--> Exported OBJ: {obj_path}")


if __name__ == "__main__":
    create_tripo_stand_v10()
