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
# グリッドサイズの設定（100x100）
# ==========================================
N = 100  # 100x100 (10,000マス)

# ==========================================
# 自動停止設定
# ==========================================
MAX_GENERATIONS = 0  # 0に設定すると無制限（手動で止めるまで動く）

# ==========================================
# 永続カオス・連続変数パラメータ
# ==========================================
BIRTH_LOW, BIRTH_HIGH = 2.5, 3.5
SURVIVE_LOW, SURVIVE_HIGH = 2.0, 3.0

CHANGE_SPEED = 0.04   # ライフゲームのルールによる変化速度
DIFFUSION_RATE = 0.25 # 周囲の色と混ざり合う強さ


def create_256_base_colors():
    """0.0〜1.0 の値を256色のグラデーション(RGB)に変換するテーブル"""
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
    """10,000マスの色を一括計算"""
    vals = np.clip(grid, 0.0, 1.0)
    scaled_vals = vals * 255.0

    indices = scaled_vals.astype(int)
    indices = np.clip(indices, 0, 254)

    t = (scaled_vals - indices)[..., np.newaxis]

    c1 = BASE_256_COLORS[indices]
    c2 = BASE_256_COLORS[indices + 1]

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

    target = np.zeros_like(grid)
    survive_mask = is_alive & (total >= SURVIVE_LOW) & (total <= SURVIVE_HIGH)
    birth_mask = (~is_alive) & (total >= BIRTH_LOW) & (total <= BIRTH_HIGH)
    target[survive_mask | birth_mask] = 1.0

    next_val = grid + (target - grid) * CHANGE_SPEED
    next_val += (neighbor_avg - grid) * DIFFUSION_RATE
    next_val[young_mask] = np.minimum(1.0, grid[young_mask] + 0.1)

    return np.clip(next_val, 0.0, 1.0), age_grid


def draw_grid_lines(surface, render_size, grid_count, line_color=(40, 40, 40)):
    cell_size = render_size / grid_count
    for i in range(grid_count + 1):
        pos = int(i * cell_size)
        pygame.draw.line(surface, line_color, (pos, 0), (pos, render_size), 1)
        pygame.draw.line(surface, line_color, (0, pos), (render_size, pos), 1)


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

    clock = pygame.time.Clock()

    # 空白の盤面でスタート
    grid = np.zeros((N, N), dtype=float)
    age_grid = np.zeros((N, N), dtype=int)

    generation = 0
    is_paused = True
    show_grid_lines = True

    pen_size = 1      # ペンサイズ (1: 1マス, 3: 3x3マス)
    pen_value = 1.0   # ペン濃度 (0.1 〜 1.0)

    print("=" * 50)
    print(" 【直感お絵描きモード】")
    print("=" * 50)
    print("・マウス左ドラッグ : 設定した濃さでセルを塗る")
    print("・マウス右ドラッグ : セルを消去 (0.0)")
    print("--------------------------------------------------")
    print("【ペン濃度の変更】")
    print("・1 〜 9 キー      : 濃度を 0.1 〜 0.9 に設定")
    print("・0 キー           : 濃度を 1.0 に設定")
    print("・↑ / ↓ キー      : 濃度を ±0.1 ずつ微調整")
    print("--------------------------------------------------")
    print("【ペンサイズの変更】")
    print("・S キー           : ペンサイズを『1マス』に")
    print("・L キー           : ペンサイズを『3x3マス』に")
    print("--------------------------------------------------")
    print("【シミュレーション操作】")
    print("・スペースキー     : スタート / 一時停止")
    print("・C キー           : 全消去 (クリア)")
    print("・G キー           : 格子線の ON/OFF")
    print("・Esc キー         : 終了")
    print("=" * 50)

    running = True
    while running:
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
                if event.key == pygame.K_c:
                    grid = np.zeros((N, N))
                    age_grid = np.zeros((N, N), dtype=int)
                    generation = 0
                    is_paused = True

                # ペンサイズの切り替え (S: Small=1マス, L: Large=3x3)
                if event.key == pygame.K_s:
                    pen_size = 1
                if event.key == pygame.K_l:
                    pen_size = 3

                # ペン濃度の直接切り替え (1~9, 0)
                if pygame.K_1 <= event.key <= pygame.K_9:
                    pen_value = round((event.key - pygame.K_0) * 0.1, 1)
                if event.key == pygame.K_0:
                    pen_value = 1.0

                # ペン濃度の微調整 (↑ / ↓)
                if event.key == pygame.K_UP:
                    pen_value = min(1.0, round(pen_value + 0.1, 1))
                if event.key == pygame.K_DOWN:
                    pen_value = max(0.1, round(pen_value - 0.1, 1))

        # マウス入力処理
        mouse_buttons = pygame.mouse.get_pressed()
        if mouse_buttons[0] or mouse_buttons[2]:
            mouse_x, mouse_y = pygame.mouse.get_pos()
            rel_x = mouse_x - offset_x
            rel_y = mouse_y - offset_y

            if 0 <= rel_x < render_size and 0 <= rel_y < render_size:
                grid_j = int(rel_x / render_size * N)
                grid_i = int(rel_y / render_size * N)

                offset_range = [0] if pen_size == 1 else [-1, 0, 1]

                for di in offset_range:
                    for dj in offset_range:
                        ni, nj = grid_i + di, grid_j + dj
                        if 0 <= ni < N and 0 <= nj < N:
                            if mouse_buttons[0]:
                                grid[ni, nj] = pen_value
                                age_grid[ni, nj] = 1 if pen_value > 0.5 else 0
                            elif mouse_buttons[2]:
                                grid[ni, nj] = 0.0
                                age_grid[ni, nj] = 0

        # シミュレーション更新
        if not is_paused:
            grid, age_grid = update_logic(grid, age_grid)
            generation += 1

            if MAX_GENERATIONS > 0 and generation >= MAX_GENERATIONS:
                is_paused = True

        # 描画処理
        rgb_grid = get_grid_colors(grid)
        grid_surface = pygame.image.frombuffer(rgb_grid.tobytes(), (N, N), "RGB")

        screen.fill((10, 10, 10))
        scaled_surface = pygame.transform.scale(grid_surface, (render_size, render_size))

        if show_grid_lines:
            draw_grid_lines(scaled_surface, render_size, N, line_color=(40, 40, 40))

        screen.blit(scaled_surface, (offset_x, offset_y))

        # タイトルバーに現在の状態を表示
        pygame.display.set_caption(
            f"Chaos Life Game | Pen Val: {pen_value} | Pen Size: {pen_size}x{pen_size} | Gen: {generation}"
        )

        pygame.display.flip()
        clock.tick(30)

    pygame.quit()


if __name__ == "__main__":
    main()