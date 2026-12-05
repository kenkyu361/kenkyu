import numpy as np
import time
import os
import sys
from collections import deque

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
# グリッドサイズの設定（100x100）
# ==========================================
N = 20  # 100x100 (10,000マス)

# ==========================================
# 永続カオス・連続変数パラメータ
# ==========================================
BIRTH_LOW, BIRTH_HIGH = 2.5, 3.5
SURVIVE_LOW, SURVIVE_HIGH = 2.0, 3.0

CHANGE_SPEED = 0.04   # ライフゲームのルールによる変化速度
DIFFUSION_RATE = 0.25  # 周囲の色と混ざり合う強さ


def create_256_base_colors():
    """0.0〜1.0 の間を分ける『256個の基準色』リストを生成 (RGBのNumPy配列化)"""
    colors = []
    for i in range(256):
        p = i / 255.0
        if i == 0:
            colors.append((255, 255, 255))
            continue

        hue_pos = p * 5.0

        if hue_pos < 1.0:      # 赤 -> 黄
            r, g, b = 255, int(255 * hue_pos), 0
        elif hue_pos < 2.0:    # 黄 -> 緑
            r, g, b = int(255 * (2.0 - hue_pos)), 255, 0
        elif hue_pos < 3.0:    # 緑 -> 水色
            r, g, b = 0, 255, int(255 * (hue_pos - 2.0))
        elif hue_pos < 4.0:    # 水色 -> 青
            r, g, b = 0, int(255 * (4.0 - hue_pos)), 255
        else:                  # 青 -> 紫/マゼンタ
            r, g, b = int(255 * (hue_pos - 4.0)), 0, 255

        colors.append((r, g, b))

    return np.array(colors, dtype=np.uint8)


BASE_256_COLORS = create_256_base_colors()


def get_grid_colors(grid):
    """10,000マスの色を一度に一括計算"""
    vals = np.clip(grid, 0.0, 1.0)
    scaled_vals = vals * 255.0

    indices = scaled_vals.astype(int)
    indices = np.clip(indices, 0, 254)

    t = (scaled_vals - indices)[..., np.newaxis]

    c1 = BASE_256_COLORS[indices]
    c2 = BASE_256_COLORS[indices + 1]

    # 線形補間
    rgb_grid = (c1 + (c2 - c1) * t).astype(np.uint8)
    return rgb_grid


def update_logic(grid, age_grid):
    """ライフゲーム＋熱拡散処理"""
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

    # 周囲合計(total)が最も大きいセルの座標 (row, col) を取得
    max_idx = np.unravel_index(np.argmax(total), total.shape)

    target = np.zeros_like(grid)
    survive_mask = is_alive & (total >= SURVIVE_LOW) & (total <= SURVIVE_HIGH)
    birth_mask = (~is_alive) & (total >= BIRTH_LOW) & (total <= BIRTH_HIGH)
    target[survive_mask | birth_mask] = 1.0

    next_val = grid + (target - grid) * CHANGE_SPEED
    next_val += (neighbor_avg - grid) * DIFFUSION_RATE
    next_val[young_mask] = np.minimum(1.0, grid[young_mask] + 0.1)

    return np.clip(next_val, 0.0, 1.0), age_grid, max_idx


def draw_grid_lines(surface, render_size, grid_count, line_color=(40, 40, 40)):
    """拡大後の画面に対してマス目（格子線）を高速描画"""
    cell_size = render_size / grid_count
    for i in range(grid_count + 1):
        pos = int(i * cell_size)
        pygame.draw.line(surface, line_color, (pos, 0), (pos, render_size), 1)
        pygame.draw.line(surface, line_color, (0, pos), (render_size, pos), 1)


def draw_trajectory(surface, trajectory, render_size, grid_count):
    """周囲合計が最大のセルの推移（軌道）を黒色で描画"""
    if len(trajectory) < 1:
        return

    cell_size = render_size / grid_count

    # グリッド座標 (i, j) を画面のピクセル中心座標 (x, y) に変換
    points = []
    for i, j in trajectory:
        cx = int((j + 0.5) * cell_size)
        cy = int((i + 0.5) * cell_size)
        points.append((cx, cy))

    num_points = len(points)

    # 軌道の線（黒色）を描画
    for idx in range(num_points - 1):
        p1 = points[idx]
        p2 = points[idx + 1]

        # 画面端をまたぐ移動（トーラス移動）の時は線を接続しない
        dx = abs(p1[0] - p2[0])
        dy = abs(p1[1] - p2[1])
        if dx > render_size * 0.5 or dy > render_size * 0.5:
            continue

        progress = (idx + 1) / num_points
        width = 3 if progress > 0.7 else (2 if progress > 0.3 else 1)

        # 黒色の線で描画
        pygame.draw.line(surface, (0, 0, 0), p1, p2, width)

    # 最新の最大セル位置に黒いターゲットマーカーを描画（背景が暗い時用に白い縁取り付き）
    latest = points[-1]
    pygame.draw.circle(surface, (255, 255, 255), latest, 7)  # 下地に白い丸（くっきり見せる用）
    pygame.draw.circle(surface, (0, 0, 0), latest, 5)        # 中心に黒い丸


def main():
    try:
        os.environ['SDL_AUDIODRIVER'] = 'dummy'
        pygame.init()
    except pygame.error:
        pygame.display.init()

    info = pygame.display.Info()
    screen_width, screen_height = info.current_w, info.current_h

    render_size = min(screen_width, screen_height)
    offset_x = (screen_width - render_size) // 2
    offset_y = (screen_height - render_size) // 2

    screen = pygame.display.set_mode((screen_width, screen_height), pygame.FULLSCREEN)
    pygame.display.set_caption(f"Chaos Life Game {N}x{N} - Fullscreen")

    clock = pygame.time.Clock()

    grid = np.zeros((N, N))
    age_grid = np.zeros((N, N), dtype=int)
    is_paused = True
    show_grid_lines = True
    show_trajectory = True  # 軌道表示フラグ

    # 軌道履歴の保持（直近200ステップ分）
    trajectory = deque(maxlen=200)

    # ペンサイズ（1: 1マス指定, 3: 3x3指定）
    pen_size = 1

    print("-" * 50)
    print(f"【超高密度】: {N} x {N} (10,000マス)")
    print("【操作方法】")
    print("・マウス左ボタン（ドラッグ可） : エネルギー注入 (1.0)")
    print("・マウス右ボタン（ドラッグ可） : エネルギー消去 (0.0)")
    print("・1 キー                        : ペンサイズを『1マス』に変更")
    print("・3 キー                        : ペンサイズを『3x3マス』に変更")
    print("・スペースキー                  : 一時停止 / 再開")
    print("・G キー                        : マス目（格子線）の ON/OFF")
    print("・T キー                        : 最大セル軌道描画の ON/OFF")
    print("・C キー                        : クリアして一時停止（軌道もリセット）")
    print("・Esc キー                      : プログラムの終了")
    print("-" * 50)

    running = True
    while running:
        # 1. イベント処理（キー入力の受け取り）
        for event in pygame.event.get():
            if event.type == pygame.QUIT:
                running = False
            if event.type == pygame.KEYDOWN:
                if event.key == pygame.K_ESCAPE:
                    running = False
                if event.key == pygame.K_SPACE:
                    is_paused = not is_paused
                if event.key == pygame.K_g:
                    show_grid_lines = not show_grid_lines
                if event.key == pygame.K_t:
                    show_trajectory = not show_trajectory
                    print(f"軌道表示: {'ON' if show_trajectory else 'OFF'}")
                if event.key == pygame.K_c:
                    grid = np.zeros((N, N))
                    age_grid = np.zeros((N, N), dtype=int)
                    trajectory.clear()
                    is_paused = True
                    print("盤面および軌道をクリアしました")

                # 数字キーでペンサイズの切り替え
                if event.key == pygame.K_1 or event.key == pygame.K_KP1:
                    pen_size = 1
                    print("ペンサイズ: 1マスモード")
                if event.key == pygame.K_3 or event.key == pygame.K_KP3:
                    pen_size = 3
                    print("ペンサイズ: 3x3マスモード")

        # 2. マウス入力
        mouse_buttons = pygame.mouse.get_pressed()
        if mouse_buttons[0] or mouse_buttons[2]:
            mouse_x, mouse_y = pygame.mouse.get_pos()
            rel_x = mouse_x - offset_x
            rel_y = mouse_y - offset_y

            if 0 <= rel_x < render_size and 0 <= rel_y < render_size:
                grid_j = int(rel_x / render_size * N)
                grid_i = int(rel_y / render_size * N)

                # ペンサイズに応じた塗りの範囲設定
                if pen_size == 1:
                    offset_range = [0]  # 自身のみ（1マス）
                else:
                    offset_range = [-1, 0, 1]  # 周囲含む（3x3マス）

                for di in offset_range:
                    for dj in offset_range:
                        ni, nj = grid_i + di, grid_j + dj
                        if 0 <= ni < N and 0 <= nj < N:
                            if mouse_buttons[0]:
                                grid[ni, nj] = 1.0
                                age_grid[ni, nj] = 1
                            elif mouse_buttons[2]:
                                grid[ni, nj] = 0.0
                                age_grid[ni, nj] = 0

        # 3. 状態更新（一時停止中はスキップ）
        if not is_paused:
            grid, age_grid, max_pos = update_logic(grid, age_grid)
            trajectory.append(max_pos)

        # 4. 超高速描画処理（C言語バッファ転送）
        rgb_grid = get_grid_colors(grid)
        grid_surface = pygame.image.frombuffer(rgb_grid.tobytes(), (N, N), "RGB")

        screen.fill((10, 10, 10))
        scaled_surface = pygame.transform.scale(grid_surface, (render_size, render_size))

        if show_grid_lines:
            draw_grid_lines(scaled_surface, render_size, N, line_color=(40, 40, 40))

        if show_trajectory:
            draw_trajectory(scaled_surface, trajectory, render_size, N)

        screen.blit(scaled_surface, (offset_x, offset_y))
        pygame.display.flip()

        clock.tick(30)

    pygame.quit()


if __name__ == "__main__":
    main()