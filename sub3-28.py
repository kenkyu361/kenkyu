import numpy as np
import time
import os
import sys

# --------------------------------------------------
# OSの拡大設定（DPIスケーリング）を完全に無効化
# --------------------------------------------------
if sys.platform == "win32":
    try:
        import ctypes
        ctypes.windll.shcore.SetProcessDpiAwareness(2)
    except Exception:
        pass

try:
    import pygame
except ImportError:
    import subprocess
    subprocess.check_call([sys.executable, "-m", "pip", "install", "pygame"])
    import pygame

# ==========================================
# 設定パラメータ
# ==========================================
N = 60                   # 各グリッドのサイズ (60x60)
BIRTH_LOW, BIRTH_HIGH = 2.5, 3.5
SURVIVE_LOW, SURVIVE_HIGH = 2.0, 3.0
CHANGE_SPEED = 0.04
DIFFUSION_RATE = 0.25
SAMPLE_INTERVAL = 5
DIFF_SCALE = 0.5         # 0.02 にすると初期差(0.01)から色がつく

FPS_LIMIT = 0            # 0 でフレーム待機なし（描画テンポのみ最大化。例: 60 にも可能）

POSITION_PRESETS = [
    ("Center", (N // 2, N // 2)),
    ("Top-Left", (N // 4, N // 4)),
    ("Top-Right", (N // 4, 3 * N // 4)),
    ("Bottom-Left", (3 * N // 4, N // 4)),
    ("Bottom-Right", (3 * N // 4, 3 * N // 4)),
    ("Random", None),
]

# 写真のカテゴリ順（ランダム / 振動子 / 移動物体）に合わせたプリセット一覧
PATTERN_PRESETS = [
    "Random-1/2",
    "Random-1/4",
    "Random-1/8",
    "Pulsar",
    "Pentadecathlon",
    "Galaxy",
    "Octagon",
    "Figure-8",
    "Tumbler",
    "Flip-Flop",
    "Barberpole",
    "Clock",
    "Glider",
    "LWSS",
    "MWSS",
    "HWSS",
    "Shuttle",
    "B-Heptomino",
    "Glider-Gun",
    "Puffer-Train",
]

# ==========================================
# 定番パターン定義（1=ON, 0=OFF）
# ==========================================
PULSAR_13x13 = np.array([
    [0,0,1,1,1,0,0,0,1,1,1,0,0],
    [0,0,0,0,0,0,0,0,0,0,0,0,0],
    [1,0,0,0,0,1,0,1,0,0,0,0,1],
    [1,0,0,0,0,1,0,1,0,0,0,0,1],
    [1,0,0,0,0,1,0,1,0,0,0,0,1],
    [0,0,1,1,1,0,0,0,1,1,1,0,0],
    [0,0,0,0,0,0,0,0,0,0,0,0,0],
    [0,0,1,1,1,0,0,0,1,1,1,0,0],
    [1,0,0,0,0,1,0,1,0,0,0,0,1],
    [1,0,0,0,0,1,0,1,0,0,0,0,1],
    [1,0,0,0,0,1,0,1,0,0,0,0,1],
    [0,0,0,0,0,0,0,0,0,0,0,0,0],
    [0,0,1,1,1,0,0,0,1,1,1,0,0],
], dtype=bool)

# ペンタデカスロン（周期15）
PENTADECATHLON_18x11 = np.array([
    [0,0,0,0,0,0,0,0,0,0,0],
    [0,0,0,0,0,0,0,0,0,0,0],
    [0,0,0,0,0,0,0,0,0,0,0],
    [0,0,0,0,0,0,0,0,0,0,0],
    [0,0,0,0,1,0,1,0,0,0,0],
    [0,0,0,1,1,0,1,1,0,0,0],
    [0,0,0,0,1,0,1,0,0,0,0],
    [0,0,0,0,0,0,0,0,0,0,0],
    [0,0,0,0,1,1,1,0,0,0,0],
    [0,0,0,0,1,1,1,0,0,0,0],
    [0,0,0,0,0,0,0,0,0,0,0],
    [0,0,0,0,1,0,1,0,0,0,0],
    [0,0,0,1,1,0,1,1,0,0,0],
    [0,0,0,0,1,0,1,0,0,0,0],
    [0,0,0,0,0,0,0,0,0,0,0],
    [0,0,0,0,0,0,0,0,0,0,0],
    [0,0,0,0,0,0,0,0,0,0,0],
    [0,0,0,0,0,0,0,0,0,0,0],
], dtype=bool)

# 銀河（Kok's galaxy, 周期8, 15x15）
GALAXY_15x15 = np.array([
    [1,1,1,1,1,1,0,1,1,0,0,0,0,0,0],
    [1,1,1,1,1,1,0,1,1,0,0,0,0,0,0],
    [1,1,0,0,0,0,0,1,1,0,0,0,0,0,0],
    [1,1,0,0,0,0,0,1,1,0,0,0,0,0,0],
    [1,1,0,0,0,0,0,1,1,0,0,0,0,0,0],
    [1,1,0,0,0,0,0,0,0,0,0,0,0,0,0],
    [0,0,0,0,0,0,0,0,0,1,1,1,1,1,1],
    [1,1,1,1,1,1,0,0,0,0,0,0,0,1,1],
    [0,0,0,0,0,0,0,1,1,0,0,0,0,1,1],
    [0,0,0,0,0,0,1,1,0,0,0,0,0,1,1],
    [0,0,0,0,0,0,1,1,0,0,0,0,0,1,1],
    [0,0,0,0,0,0,1,1,0,0,0,0,0,1,1],
    [0,0,0,0,0,0,1,1,0,1,1,1,1,1,1],
    [0,0,0,0,0,0,1,1,0,1,1,1,1,1,1],
    [0,0,0,0,0,0,0,0,0,0,0,0,0,0,0],
], dtype=bool)

# 八角形（Octagon, 周期5, 8x8）
OCTAGON_8x8 = np.array([
    [0,0,0,1,1,0,0,0],
    [0,0,1,0,0,1,0,0],
    [0,1,0,0,0,0,1,0],
    [1,0,0,0,0,0,0,1],
    [1,0,0,0,0,0,0,1],
    [0,1,0,0,0,0,1,0],
    [0,0,1,0,0,1,0,0],
    [0,0,0,1,1,0,0,0],
], dtype=bool)

# 8の字（Figure eight, 周期8, 6x6）
FIGURE8_6x6 = np.array([
    [1,1,1,0,0,0],
    [1,1,1,0,0,0],
    [1,1,1,0,0,0],
    [0,0,0,1,1,1],
    [0,0,0,1,1,1],
    [0,0,0,1,1,1],
], dtype=bool)

# タンブラー（Tumbler, 周期14, 9x7）
TUMBLER_9x7 = np.array([
    [0,1,1,0,1,1,0],
    [0,1,1,0,1,1,0],
    [0,0,1,0,1,0,0],
    [1,0,1,0,1,0,1],
    [1,0,1,0,1,0,1],
    [1,1,0,0,0,1,1],
    [0,0,0,0,0,0,0],
    [0,0,0,0,0,0,0],
    [0,0,0,0,0,0,0],
], dtype=bool)

# フリップフロップ（Flip-flop, 周期2, 6x6）
FLIPFLOP_6x6 = np.array([
    [0,0,1,1,0,0],
    [0,0,1,0,1,0],
    [1,1,0,0,1,0],
    [0,1,0,0,1,1],
    [0,1,0,1,0,0],
    [0,0,1,1,0,0],
], dtype=bool)

# 床屋の看板（Barberpole, 周期2, 7x5）
BARBERPOLE_7x5 = np.array([
    [1,1,0,0,0],
    [1,0,1,0,0],
    [0,0,0,0,0],
    [0,1,0,1,0],
    [0,0,0,0,0],
    [0,0,1,0,1],
    [0,0,0,1,1],
], dtype=bool)

# 時計（Clock, 周期4, 6x6）
CLOCK_6x6 = np.array([
    [0,0,1,0,0,0],
    [0,0,0,1,1,0],
    [0,1,0,1,0,0],
    [0,0,1,0,1,0],
    [0,1,1,0,0,0],
    [0,0,0,1,0,0],
], dtype=bool)

# グライダー（周期4, 3x3）
GLIDER_3x3 = np.array([
    [0, 1, 0],
    [0, 0, 1],
    [1, 1, 1],
], dtype=bool)

# 軽量級宇宙船（LWSS, 周期4, 4x5）
LWSS_4x5 = np.array([
    [0,1,0,0,1],
    [1,0,0,0,0],
    [1,0,0,0,1],
    [1,1,1,1,0],
], dtype=bool)

# 中量級宇宙船（MWSS, 周期4, 5x6）
MWSS_5x6 = np.array([
    [0,0,0,1,0,0],
    [0,1,0,0,0,1],
    [1,0,0,0,0,0],
    [1,0,0,0,0,1],
    [1,1,1,1,1,0],
], dtype=bool)

# 重量級宇宙船（HWSS, 周期4, 5x7）
HWSS_5x7 = np.array([
    [0,0,0,1,1,0,0],
    [0,1,0,0,0,0,1],
    [1,0,0,0,0,0,0],
    [1,0,0,0,0,0,1],
    [1,1,1,1,1,1,0],
], dtype=bool)

# シャトル（Queen bee shuttle, 周期30, 7x22）
SHUTTLE_7x22 = np.array([
    [0,0,0,0,0,0,0,0,0,1,0,0,0,0,0,0,0,0,0,0,0,0],
    [0,0,0,0,0,0,0,1,0,1,0,0,0,0,0,0,0,0,0,0,0,0],
    [0,0,0,0,0,0,1,1,0,0,1,1,0,0,0,0,0,0,0,0,1,1],
    [1,1,0,0,0,0,1,1,0,0,1,1,0,0,0,0,0,0,0,0,1,1],
    [1,1,0,0,0,0,1,1,0,0,1,1,0,0,0,0,0,0,0,0,0,0],
    [0,0,0,0,0,0,0,1,0,1,0,0,0,0,0,0,0,0,0,0,0,0],
    [0,0,0,0,0,0,0,0,0,1,0,0,0,0,0,0,0,0,0,0,0,0],
], dtype=bool)

# Bヘプトミノ（7セル）
B_HEPTOMINO_3x3 = np.array([
    [1,1,1],
    [1,0,1],
    [0,1,0],
], dtype=bool)

# ゴスパーのグライダー銃（周期30, 9x36）
GLIDER_GUN_9x36 = np.array([
    [0,0,0,0,0,0,0,0,0,0,0,0,0,0,0,0,0,0,0,0,0,0,0,0,1,0,0,0,0,0,0,0,0,0,0,0],
    [0,0,0,0,0,0,0,0,0,0,0,0,0,0,0,0,0,0,0,0,0,0,1,0,1,0,0,0,0,0,0,0,0,0,0,0],
    [0,0,0,0,0,0,0,0,0,0,0,0,1,1,0,0,0,0,0,0,1,1,0,0,0,0,0,0,0,0,0,0,0,0,1,1],
    [0,0,0,0,0,0,0,0,0,0,0,1,0,0,0,1,0,0,0,0,1,1,0,0,0,0,0,0,0,0,0,0,0,0,1,1],
    [1,1,0,0,0,0,0,0,0,0,1,0,0,0,0,0,1,0,0,0,1,1,0,0,0,0,0,0,0,0,0,0,0,0,0,0],
    [1,1,0,0,0,0,0,0,0,0,1,0,0,0,1,0,1,1,0,0,0,0,1,0,1,0,0,0,0,0,0,0,0,0,0,0],
    [0,0,0,0,0,0,0,0,0,0,1,0,0,0,0,0,1,0,0,0,0,0,0,0,1,0,0,0,0,0,0,0,0,0,0,0],
    [0,0,0,0,0,0,0,0,0,0,0,1,0,0,0,1,0,0,0,0,0,0,0,0,0,0,0,0,0,0,0,0,0,0,0,0],
    [0,0,0,0,0,0,0,0,0,0,0,0,1,1,0,0,0,0,0,0,0,0,0,0,0,0,0,0,0,0,0,0,0,0,0,0],
], dtype=bool)

# シュシュポッポ列車（Bヘプトミノベースの代表例, 7x11）
PUFFER_TRAIN_7x11 = np.array([
    [0,0,0,1,0,0,0,1,0,0,0],
    [0,0,0,1,0,0,0,1,0,0,0],
    [0,0,0,1,1,0,1,1,0,0,0],
    [0,0,0,0,0,0,0,0,0,0,0],
    [1,1,1,0,0,0,0,0,1,1,1],
    [1,0,1,0,0,0,0,0,1,0,1],
    [0,1,0,0,0,0,0,0,0,1,0],
], dtype=bool)

PATTERN_TEMPLATES = {
    "Pulsar": PULSAR_13x13,
    "Pentadecathlon": PENTADECATHLON_18x11,
    "Galaxy": GALAXY_15x15,
    "Octagon": OCTAGON_8x8,
    "Figure-8": FIGURE8_6x6,
    "Tumbler": TUMBLER_9x7,
    "Flip-Flop": FLIPFLOP_6x6,
    "Barberpole": BARBERPOLE_7x5,
    "Clock": CLOCK_6x6,
    "Glider": GLIDER_3x3,
    "LWSS": LWSS_4x5,
    "MWSS": MWSS_5x6,
    "HWSS": HWSS_5x7,
    "Shuttle": SHUTTLE_7x22,
    "B-Heptomino": B_HEPTOMINO_3x3,
    "Glider-Gun": GLIDER_GUN_9x36,
    "Puffer-Train": PUFFER_TRAIN_7x11,
}

# ------------------------------------------
# カラー変換関数
# ------------------------------------------
def create_256_base_colors():
    colors = []
    for i in range(256):
        p = i / 255.0
        if i == 0:
            colors.append((255, 255, 255))
            continue
        hue_pos = p * 5.0
        if hue_pos < 1.0:
            r, g, b = 255, int(255 * hue_pos), 0
        elif hue_pos < 2.0:
            r, g, b = int(255 * (2.0 - hue_pos)), 255, 0
        elif hue_pos < 3.0:
            r, g, b = 0, 255, int(255 * (hue_pos - 2.0))
        elif hue_pos < 4.0:
            r, g, b = 0, int(255 * (4.0 - hue_pos)), 255
        else:
            r, g, b = int(255 * (hue_pos - 4.0)), 0, 255
        colors.append((r, g, b))
    return np.array(colors, dtype=np.uint8)

BASE_256_COLORS = create_256_base_colors()

def get_grid_colors(grid):
    vals = np.clip(grid, 0.0, 1.0)
    scaled_vals = vals * 255.0
    indices = np.clip(scaled_vals.astype(int), 0, 254)
    t = (scaled_vals - indices)[..., np.newaxis]
    c1 = BASE_256_COLORS[indices]
    c2 = BASE_256_COLORS[indices + 1]
    return (c1 + (c2 - c1) * t).astype(np.uint8)

def get_diff_colors(signed_diff):
    norm_val = np.clip(signed_diff / DIFF_SCALE, -1.0, 1.0)
    rgb = np.full((N, N, 3), 255, dtype=np.uint8)

    pos_mask = norm_val > 0
    pos_intensity = norm_val[pos_mask]
    inv_pos = ((1.0 - pos_intensity) * 255).astype(np.uint8)
    rgb[pos_mask, 1] = inv_pos
    rgb[pos_mask, 2] = inv_pos

    neg_mask = norm_val < 0
    neg_intensity = -norm_val[neg_mask]
    inv_neg = ((1.0 - neg_intensity) * 255).astype(np.uint8)
    rgb[neg_mask, 0] = inv_neg
    rgb[neg_mask, 1] = inv_neg

    return rgb

# ------------------------------------------
# 格子線オーバーレイSurfaceを事前生成（描画高速化）
# ------------------------------------------
def create_grid_overlay(render_size, grid_count, line_color=(40, 40, 40, 255)):
    overlay = pygame.Surface((render_size, render_size), pygame.SRCALPHA)
    cell_size = render_size / grid_count
    for i in range(grid_count + 1):
        pos = int(i * cell_size)
        pygame.draw.line(overlay, line_color, (pos, 0), (pos, render_size), 1)
        pygame.draw.line(overlay, line_color, (0, pos), (render_size, pos), 1)
    return overlay

# ------------------------------------------
# ロジック更新処理（計算式・丸め順は元のまま維持）
# ------------------------------------------
def update_logic(grid, age_grid):
    is_alive = grid > 0.5
    age_grid[is_alive] = np.where(age_grid[is_alive] == 0, 1, age_grid[is_alive] + 1)
    age_grid[~is_alive] = 0
    young_mask = (age_grid >= 1) & (age_grid <= 5)

    total = (
        np.roll(grid, 1, axis=0) + np.roll(grid, -1, axis=0) +
        np.roll(grid, 1, axis=1) + np.roll(grid, -1, axis=1) +
        np.roll(np.roll(grid, 1, axis=0), 1, axis=1) +
        np.roll(np.roll(grid, 1, axis=0), -1, axis=1) +
        np.roll(np.roll(grid, -1, axis=0), 1, axis=1) +
        np.roll(np.roll(grid, -1, axis=0), -1, axis=1)
    )
    neighbor_avg = total / 8.0

    target = np.zeros_like(grid)
    survive_mask = is_alive & (total >= SURVIVE_LOW) & (total <= SURVIVE_HIGH)
    birth_mask = (~is_alive) & (total >= BIRTH_LOW) & (total <= BIRTH_HIGH)
    target[survive_mask | birth_mask] = 1.0

    next_val = grid + (target - grid) * CHANGE_SPEED
    next_val += (neighbor_avg - grid) * DIFFUSION_RATE
    next_val[young_mask] = np.minimum(1.02, grid[young_mask] + 0.1)

    return np.clip(next_val, 0.0, 1.02), age_grid

# ------------------------------------------
# テンプレート配列を指定サイズへ拡大/縮小する補助関数
# ------------------------------------------
def scale_template_to_size(template_bool, target_size):
    target_size = max(1, int(target_size))
    th, tw = template_bool.shape
    rows = np.clip((np.arange(target_size) * th) // target_size, 0, th - 1)
    cols = np.clip((np.arange(target_size) * tw) // target_size, 0, tw - 1)
    return template_bool[np.ix_(rows, cols)]

# ------------------------------------------
# 各種パターンマスクを生成 (size x size)
# ------------------------------------------
def build_pattern_mask(pattern_name, size, rng):
    size = max(1, int(size))
    mask = np.zeros((size, size), dtype=bool)

    random_probs = {
        "Random-1/2": 0.5,
        "Random-1/4": 0.25,
        "Random-1/8": 0.125,
    }

    if pattern_name in random_probs:
        prob = random_probs[pattern_name]
        mask = rng.random((size, size)) < prob
        if not np.any(mask):
            mask[size // 2, size // 2] = True
        return mask

    tpl = PATTERN_TEMPLATES.get(pattern_name, PULSAR_13x13)
    th, tw = tpl.shape
    if size >= th and size >= tw:
        sr = (size - th) // 2
        sc = (size - tw) // 2
        mask[sr:sr + th, sc:sc + tw] = tpl
    else:
        mask[:, :] = scale_template_to_size(tpl, size)

    return mask

# ------------------------------------------
# グリッドへパターンを配置（overlay=True で既存配置に重ね置き）
# ------------------------------------------
def apply_pattern(gA, aA, gB, aB, size, pattern_name="Pulsar", center_pos=None, rng=None, overlay=False):
    if rng is None:
        rng = np.random.default_rng()

    if not overlay:
        gA.fill(0.0)
        aA.fill(0)
        gB.fill(0.0)
        aB.fill(0)

    if center_pos is None:
        ci = int(rng.integers(0, N))
        cj = int(rng.integers(0, N))
    else:
        ci, cj = center_pos

    half = size // 2
    r1 = max(0, ci - half)
    r2 = min(N, ci - half + size)
    c1 = max(0, cj - half)
    c2 = min(N, cj - half + size)

    sub_h = max(0, r2 - r1)
    sub_w = max(0, c2 - c1)

    if sub_h > 0 and sub_w > 0:
        full_mask = build_pattern_mask(pattern_name, size, rng)
        sub_r1 = r1 - (ci - half)
        sub_c1 = c1 - (cj - half)
        sub_mask = full_mask[sub_r1:sub_r1 + sub_h, sub_c1:sub_c1 + sub_w]

        region_gA = gA[r1:r2, c1:c2]
        region_aA = aA[r1:r2, c1:c2]
        region_gB = gB[r1:r2, c1:c2]
        region_aB = aB[r1:r2, c1:c2]

        region_gA[sub_mask] = 1.00
        region_aA[sub_mask] = 1
        region_gB[sub_mask] = 1.01
        region_aB[sub_mask] = 1

    return (ci, cj)

# ------------------------------------------
# 現在の生存領域にランダム摂動を加えて非対称化する
# ------------------------------------------
def perturb_asymmetry(gA, aA, gB, aB, rng, flip_prob=0.15):
    active_mask = (gA > 0.5) | (gB > 0.5)
    if not np.any(active_mask):
        return
    flip_mask = active_mask & (rng.random((N, N)) < flip_prob)
    turn_off = flip_mask & (gA > 0.5)
    turn_on = flip_mask & (~turn_off)

    gA[turn_off] = 0.0
    gB[turn_off] = 0.0
    aA[turn_off] = 0
    aB[turn_off] = 0

    gA[turn_on] = 1.00
    gB[turn_on] = 1.01
    aA[turn_on] = 1
    aB[turn_on] = 1

# ------------------------------------------
# メイン処理
# ------------------------------------------
def main():
    try:
        os.environ['SDL_AUDIODRIVER'] = 'dummy'
        pygame.init()
    except pygame.error:
        pygame.display.init()

    WIN_W, WIN_H = 1000, 700
    screen = pygame.display.set_mode((WIN_W, WIN_H))
    pygame.display.set_caption("Pattern & Asymmetry Explorer (Photo Presets)")
    clock = pygame.time.Clock()
    font = pygame.font.SysFont("arial", 13)
    big_font = pygame.font.SysFont("arial", 19, bold=True)

    GRID_DISP_SIZE = 280
    MARGIN_X = 35
    TOP_Y = 55

    LEFT_X_A = 30
    LEFT_X_B = LEFT_X_A + GRID_DISP_SIZE + MARGIN_X
    LEFT_X_DIFF = LEFT_X_B + GRID_DISP_SIZE + MARGIN_X

    GRAPH_X, GRAPH_Y = 30, 370
    GRAPH_W, GRAPH_H = 940, 225

    dark_grid_overlay = create_grid_overlay(GRID_DISP_SIZE, N, line_color=(40, 40, 40, 255))
    light_grid_overlay = create_grid_overlay(GRID_DISP_SIZE, N, line_color=(200, 200, 200, 255))

    rng = np.random.default_rng()
    pos_idx = 0
    pat_idx = PATTERN_PRESETS.index("Pulsar")
    active_center = POSITION_PRESETS[pos_idx][1]
    actual_center = active_center if active_center is not None else (N // 2, N // 2)
    current_size = 20
    overlay_mode = False

    gridA = np.zeros((N, N), dtype=float)
    ageA = np.zeros((N, N), dtype=int)
    gridB = np.zeros((N, N), dtype=float)
    ageB = np.zeros((N, N), dtype=int)

    d_history = []
    slope_history = []
    is_paused = True
    show_grid_lines = True
    generation = 0

    auto_sweep_active = False
    sweep_size = 1
    sweep_max_slope = 0.0
    sweep_results = []
    pause_timer = 0

    def reset_metrics():
        nonlocal d_history, slope_history, generation, sweep_max_slope
        d_history.clear()
        slope_history.clear()
        generation = 0
        sweep_max_slope = 0.0

    def place_current(sz, pat_name, c_preset, force_clear=False):
        nonlocal actual_center
        use_overlay = overlay_mode and (not force_clear)
        actual_center = apply_pattern(
            gridA, ageA, gridB, ageB,
            sz, pat_name, c_preset, rng, overlay=use_overlay
        )
        reset_metrics()

    def adjust_size(delta):
        nonlocal current_size, sweep_size, pause_timer
        if auto_sweep_active:
            sweep_size = int(np.clip(sweep_size + delta, 1, N))
            pause_timer = 0
            place_current(sweep_size, PATTERN_PRESETS[pat_idx], active_center, force_clear=True)
        else:
            current_size = int(np.clip(current_size + delta, 1, N))
            place_current(current_size, PATTERN_PRESETS[pat_idx], active_center, force_clear=False)

    place_current(current_size, PATTERN_PRESETS[pat_idx], active_center, force_clear=True)

    running = True
    while running:
        for event in pygame.event.get():
            if event.type == pygame.QUIT:
                running = False
            if event.type == pygame.MOUSEWHEEL:
                step = 5 if (pygame.key.get_mods() & pygame.KMOD_SHIFT) else 1
                adjust_size(event.y * step)
            if event.type == pygame.KEYDOWN:
                if event.key == pygame.K_ESCAPE:
                    running = False
                if event.key == pygame.K_SPACE:
                    is_paused = not is_paused
                if event.key == pygame.K_g:
                    show_grid_lines = not show_grid_lines
                if event.key == pygame.K_o:
                    overlay_mode = not overlay_mode
                if event.key == pygame.K_a:
                    perturb_asymmetry(gridA, ageA, gridB, ageB, rng, flip_prob=0.15)
                    reset_metrics()
                if event.key == pygame.K_c:
                    auto_sweep_active = False
                    pause_timer = 0
                    gridA.fill(0)
                    gridB.fill(0)
                    ageA.fill(0)
                    ageB.fill(0)
                    reset_metrics()
                    is_paused = True

                large_step = 5 if (event.mod & pygame.KMOD_SHIFT) else 1
                if event.key in (pygame.K_LEFTBRACKET, pygame.K_MINUS, pygame.K_DOWN):
                    adjust_size(-large_step)
                elif event.key in (pygame.K_RIGHTBRACKET, pygame.K_EQUALS, pygame.K_UP):
                    adjust_size(large_step)
                elif event.key == pygame.K_PAGEDOWN:
                    adjust_size(-5)
                elif event.key == pygame.K_PAGEUP:
                    adjust_size(5)

                if event.key == pygame.K_t:
                    pat_idx = (pat_idx + 1) % len(PATTERN_PRESETS)
                    sz = sweep_size if auto_sweep_active else current_size
                    place_current(sz, PATTERN_PRESETS[pat_idx], active_center, force_clear=auto_sweep_active)

                if event.key == pygame.K_p:
                    pos_idx = (pos_idx + 1) % len(POSITION_PRESETS)
                    active_center = POSITION_PRESETS[pos_idx][1]
                    sz = sweep_size if auto_sweep_active else current_size
                    place_current(sz, PATTERN_PRESETS[pat_idx], active_center, force_clear=auto_sweep_active)

                num_keys = {
                    pygame.K_1: 0,
                    pygame.K_2: 1,
                    pygame.K_3: 2,
                    pygame.K_4: 3,
                    pygame.K_5: 4,
                }
                if event.key in num_keys:
                    pos_idx = num_keys[event.key]
                    active_center = POSITION_PRESETS[pos_idx][1]
                    sz = sweep_size if auto_sweep_active else current_size
                    place_current(sz, PATTERN_PRESETS[pat_idx], active_center, force_clear=auto_sweep_active)

                if event.key == pygame.K_b:
                    auto_sweep_active = not auto_sweep_active
                    if auto_sweep_active:
                        sweep_size = 1
                        sweep_results.clear()
                        pause_timer = 0
                        place_current(sweep_size, PATTERN_PRESETS[pat_idx], active_center, force_clear=True)
                        is_paused = False

        mouse_b = pygame.mouse.get_pressed()
        if (mouse_b[0] or mouse_b[2]) and not auto_sweep_active:
            mx, my = pygame.mouse.get_pos()
            if LEFT_X_A <= mx < LEFT_X_A + GRID_DISP_SIZE and TOP_Y <= my < TOP_Y + GRID_DISP_SIZE:
                gi = int((my - TOP_Y) / GRID_DISP_SIZE * N)
                gj = int((mx - LEFT_X_A) / GRID_DISP_SIZE * N)
                if mouse_b[0]:
                    active_center = (gi, gj)
                    actual_center = apply_pattern(
                        gridA, ageA, gridB, ageB,
                        current_size, PATTERN_PRESETS[pat_idx], active_center, rng,
                        overlay=True
                    )
                    reset_metrics()
                else:
                    gridA.fill(0)
                    gridB.fill(0)
                    ageA.fill(0)
                    ageB.fill(0)
                    reset_metrics()

        # ロジック更新（1フレームあたり1ステップそのまま実行）
        if not is_paused:
            if pause_timer > 0:
                pause_timer -= 1
                if pause_timer == 0:
                    sweep_size += 1
                    if sweep_size <= N:
                        place_current(sweep_size, PATTERN_PRESETS[pat_idx], active_center, force_clear=True)
                    else:
                        auto_sweep_active = False
                        is_paused = True
                        print("=== ALL 1x1 to 60x60 SWEEP COMPLETED ===")
            else:
                gridA, ageA = update_logic(gridA, ageA)
                gridB, ageB = update_logic(gridB, ageB)
                generation += 1

                if generation % SAMPLE_INTERVAL == 0:
                    diff_sq = (gridA - gridB) ** 2
                    d_t = np.sum(diff_sq)
                    d_history.append(d_t)

                    window = 5
                    if len(d_history) >= window:
                        y_now = np.log10(max(d_history[-1], 1e-10))
                        y_prev = np.log10(max(d_history[-window], 1e-10))
                        slope = (y_now - y_prev) / ((window - 1) * SAMPLE_INTERVAL)
                    else:
                        slope = 0.0

                    slope_history.append(slope)
                    if slope > sweep_max_slope:
                        sweep_max_slope = slope

                    if len(d_history) > GRAPH_W // 2:
                        d_history.pop(0)
                        slope_history.pop(0)

                if auto_sweep_active:
                    is_dead = (np.max(gridA) < 0.01) and (generation > 15)
                    is_saturated = (np.min(gridA) > 0.001) and (generation > 10)
                    is_timeout = (generation >= 200)

                    if is_dead or is_saturated or is_timeout:
                        status_label = "SATURATED (CHAOS)" if is_saturated else ("DIED" if is_dead else "TIMEOUT")
                        pos_name = POSITION_PRESETS[pos_idx][0]
                        pat_name = PATTERN_PRESETS[pat_idx]
                        res_str = f"[{pat_name}/{pos_name}] {sweep_size}x{sweep_size}: {status_label} (MaxSlope:{sweep_max_slope:+.3f})"
                        sweep_results.append(res_str)
                        print(res_str)
                        pause_timer = 6

        signed_diff = gridA - gridB
        screen.fill((20, 20, 25))

        surfA = pygame.transform.scale(pygame.image.frombuffer(get_grid_colors(gridA).tobytes(), (N, N), "RGB"), (GRID_DISP_SIZE, GRID_DISP_SIZE))
        surfB = pygame.transform.scale(pygame.image.frombuffer(get_grid_colors(gridB).tobytes(), (N, N), "RGB"), (GRID_DISP_SIZE, GRID_DISP_SIZE))
        surfDiff = pygame.transform.scale(pygame.image.frombuffer(get_diff_colors(signed_diff).tobytes(), (N, N), "RGB"), (GRID_DISP_SIZE, GRID_DISP_SIZE))

        if show_grid_lines:
            surfA.blit(dark_grid_overlay, (0, 0))
            surfB.blit(dark_grid_overlay, (0, 0))
            surfDiff.blit(light_grid_overlay, (0, 0))

        screen.blit(surfA, (LEFT_X_A, TOP_Y))
        screen.blit(surfB, (LEFT_X_B, TOP_Y))
        screen.blit(surfDiff, (LEFT_X_DIFF, TOP_Y))

        screen.blit(font.render("Grid A (Base: 1.00)", True, (200, 200, 200)), (LEFT_X_A, TOP_Y - 22))
        screen.blit(font.render("Grid B (Base: 1.01)", True, (200, 200, 200)), (LEFT_X_B, TOP_Y - 22))
        screen.blit(font.render("Difference A - B", True, (255, 180, 180)), (LEFT_X_DIFF, TOP_Y - 22))

        pos_label = POSITION_PRESETS[pos_idx][0]
        pat_label = PATTERN_PRESETS[pat_idx]
        disp_size = sweep_size if auto_sweep_active else current_size
        ov_str = "ON" if overlay_mode else "OFF"

        if auto_sweep_active:
            status_word = "PAUSED (WAITING)" if pause_timer > 0 else "RUNNING"
            banner = big_font.render(
                f"[SWEEP] Pat:{pat_label} | Size:{disp_size}x{disp_size} | Pos:{pos_label}{actual_center} | {status_word}",
                True, (0, 255, 180)
            )
            screen.blit(banner, (LEFT_X_A, 10))
        else:
            banner = font.render(
                f"Pat:{pat_label}([T]) Sz:{disp_size}([/],Wheel) Pos:{pos_label}{actual_center}([P],[1-5],Click) | [A]:Asym [O]:Ov={ov_str} | [B]:Sweep [Space]:Run",
                True, (220, 220, 220)
            )
            screen.blit(banner, (LEFT_X_A, 14))

        pygame.draw.rect(screen, (10, 10, 15), (GRAPH_X, GRAPH_Y, GRAPH_W, GRAPH_H))
        pygame.draw.rect(screen, (80, 80, 100), (GRAPH_X, GRAPH_Y, GRAPH_W, GRAPH_H), 1)

        min_log, max_log = -6.0, 4.0
        for p in range(int(min_log), int(max_log) + 1):
            y_norm = (p - min_log) / (max_log - min_log)
            gy = GRAPH_Y + GRAPH_H - int(y_norm * GRAPH_H)
            if GRAPH_Y <= gy <= GRAPH_Y + GRAPH_H:
                pygame.draw.line(screen, (40, 40, 60), (GRAPH_X, gy), (GRAPH_X + GRAPH_W, gy), 1)
                screen.blit(font.render(f"10^{p}", True, (100, 100, 120)), (GRAPH_X + 5, gy - 8))

        if len(d_history) > 1:
            pts_d = []
            for idx, val in enumerate(d_history):
                gx = GRAPH_X + idx * 2
                if gx > GRAPH_X + GRAPH_W:
                    break
                val_log = np.log10(max(val, 1e-10))
                y_norm = (val_log - min_log) / (max_log - min_log)
                gy = np.clip(GRAPH_Y + GRAPH_H - int(y_norm * GRAPH_H), GRAPH_Y, GRAPH_Y + GRAPH_H)
                pts_d.append((gx, gy))
            if len(pts_d) >= 2:
                pygame.draw.lines(screen, (0, 255, 200), False, pts_d, 2)

        min_s, max_s = -0.2, 0.2
        if len(slope_history) > 1:
            pts_slope = []
            for idx, s_val in enumerate(slope_history):
                gx = GRAPH_X + idx * 2
                if gx > GRAPH_X + GRAPH_W:
                    break
                s_norm = (s_val - min_s) / (max_s - min_s)
                gy = np.clip(GRAPH_Y + GRAPH_H - int(s_norm * GRAPH_H), GRAPH_Y, GRAPH_Y + GRAPH_H)
                pts_slope.append((gx, gy))
            if len(pts_slope) >= 2:
                pygame.draw.lines(screen, (255, 220, 0), False, pts_slope, 1)

        for i, res in enumerate(sweep_results[-6:]):
            color = (100, 255, 150) if "SATURATED" in res else (255, 120, 120)
            res_surf = font.render(res, True, color)
            screen.blit(res_surf, (GRAPH_X + GRAPH_W - 510, GRAPH_Y + 10 + i * 20))

        pygame.display.flip()
        clock.tick(FPS_LIMIT)

    pygame.quit()

if __name__ == "__main__":
    main()