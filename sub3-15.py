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
        else:                 # 青 -> 紫/マゼンタ
            r, g, b = int(255 * (hue_pos - 4.0)), 0, 255

        colors.append((r, g, b))

    return np.array(colors, dtype=np.uint8)


# 256色の「基準色リスト」をNumPy配列で保持
BASE_256_COLORS = create_256_base_colors()


def get_grid_colors(grid):
    """【高速化処理】10,000マスの色を一度に一括計算"""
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
    new_grid = grid.copy()
    new_age_grid = age_grid.copy()

    # 世代カウントの更新
    is_alive = grid > 0.5
    age_grid[is_alive] = np.where(age_grid[is_alive] == 0, 1, age_grid[is_alive] + 1)
    age_grid[~is_alive] = 0

    # 5世代目までの強制的+0.1アップの判定マスク
    young_mask = (age_grid >= 1) & (age_grid <= 5)

    # 近傍8セルの和（ トーラス構造/周期境界条件 ）
    total = (
        np.roll(grid, 1, axis=0) + np.roll(grid, -1, axis=0) +
        np.roll(grid, 1, axis=1) + np.roll(grid, -1, axis=1) +
        np.roll(np.roll(grid, 1, axis=0), 1, axis=1) +
        np.roll(np.roll(grid, 1, axis=0), -1, axis=1) +
        np.roll(np.roll(grid, -1, axis=0), 1, axis=1) +
        np.roll(np.roll(grid, -1, axis=0), -1, axis=1)
    )
    neighbor_avg = total / 8.0

    # 生存・誕生のルールターゲット
    target = np.zeros_like(grid)
    survive_mask = is_alive & (total >= SURVIVE_LOW) & (total <= SURVIVE_HIGH)
    birth_mask = (~is_alive) & (total >= BIRTH_LOW) & (total <= BIRTH_HIGH)
    target[survive_mask | birth_mask] = 1.0

    # 値の更新
    next_val = grid + (target - grid) * CHANGE_SPEED
    next_val += (neighbor_avg - grid) * DIFFUSION_RATE

    # 誕生後5世代目までのセルを上書き
    next_val[young_mask] = np.minimum(1.0, grid[young_mask] + 0.1)

    new_grid = np.clip(next_val, 0.0, 1.0)
    return new_grid, age_grid


def draw_grid_lines(surface, render_size, grid_count, line_color=(40, 40, 40)):
    """拡大後の画面に対してマス目（格子線）を高速描画"""
    cell_size = render_size / grid_count

    # 縦線と横線の描画
    for i in range(grid_count + 1):
        pos = int(i * cell_size)
        # 縦線
        pygame.draw.line(surface, line_color, (pos, 0), (pos, render_size), 1)
        # 横線
        pygame.draw.line(surface, line_color, (0, pos), (render_size, pos), 1)


def main():
    try:
        os.environ['SDL_AUDIODRIVER'] = 'dummy'
        pygame.init()
    except pygame.error:
        pygame.display.init()

    # モニターの最高解像度を取得してフルスクリーン化
    info = pygame.display.Info()
    screen_width, screen_height = info.current_w, info.current_h

    # グリッドが正方形で収まる領域を計算
    render_size = min(screen_width, screen_height)
    offset_x = (screen_width - render_size) // 2
    offset_y = (screen_height - render_size) // 2

    screen = pygame.display.set_mode((screen_width, screen_height), pygame.FULLSCREEN)
    pygame.display.set_caption(f"Chaos Life Game {N}x{N} - Fullscreen")

    # 内部サーフェス（N x N ピクセル）
    grid_surface = pygame.Surface((N, N))

    clock = pygame.time.Clock()

    grid = np.zeros((N, N))
    age_grid = np.zeros((N, N), dtype=int)
    is_paused = True
    show_grid_lines = True  # マス目表示フラグ

    print("-" * 50)
    print(f"【超高密度】: {N} x {N} (10,000マス)")
    print("【操作方法】")
    print("・マウス左ボタン（ドラッグ可） : エネルギー注入 (1.0)")
    print("・マウス右ボタン（ドラッグ可） : エネルギー消去 (0.0)")
    print("・スペースキー                 : 一時停止 / 再開")
    print("・G キー                       : マス目（格子線）のON / OFF 切替")
    print("・C キー                       : クリアして一時停止")
    print("・Esc キー                      : プログラムの終了")
    print("-" * 50)

    running = True
    while running:
        for event in pygame.event.get():
            if event.type == pygame.QUIT:
                running = False
            if event.type == pygame.KEYDOWN:
                if event.key == pygame.K_ESCAPE:  # ESCで終了
                    running = False
                if event.key == pygame.K_SPACE:
                    is_paused = not is_paused
                if event.key == pygame.K_g:       # Gキーでマス目の切り替え
                    show_grid_lines = not show_grid_lines
                if event.key == pygame.K_c:
                    grid = np.zeros((N, N))
                    age_grid = np.zeros((N, N), dtype=int)
                    is_paused = True
                    print("盤面をクリアしました")

        mouse_buttons = pygame.mouse.get_pressed()
        if mouse_buttons[0] or mouse_buttons[2]:
            mouse_x, mouse_y = pygame.mouse.get_pos()

            # マウス座標をグリッド領域内に変換
            rel_x = mouse_x - offset_x
            rel_y = mouse_y - offset_y

            if 0 <= rel_x < render_size and 0 <= rel_y < render_size:
                grid_j = int(rel_x / render_size * N)
                grid_i = int(rel_y / render_size * N)

                # ドラッグ時に周辺もまとめて塗る
                for di in [-1, 0, 1]:
                    for dj in [-1, 0, 1]:
                        ni, nj = grid_i + di, grid_j + dj
                        if 0 <= ni < N and 0 <= nj < N:
                            if mouse_buttons[0]:
                                grid[ni, nj] = 1.0
                                age_grid[ni, nj] = 1
                            elif mouse_buttons[2]:
                                grid[ni, nj] = 0.0
                                age_grid[ni, nj] = 0

        if not is_paused:
            grid, age_grid = update_logic(grid, age_grid)

        # 10,000マスの色を一括計算して転送
        rgb_grid = get_grid_colors(grid)

        px_array = pygame.PixelArray(grid_surface)
        for i in range(N):
            for j in range(N):
                r, g, b = rgb_grid[i, j]
                px_array[j, i] = (r, g, b)
        del px_array

        # 背景（黒）を塗りつぶし
        screen.fill((10, 10, 10))

        # 画面中央にピクセルを拡大表示
        scaled_surface = pygame.transform.scale(grid_surface, (render_size, render_size))

        # --------------------------------------------------
        # マス目（格子線）の描画処理
        # --------------------------------------------------
        if show_grid_lines:
            # 暗めのグレー (40, 40, 40) で主張しすぎない格子線を引く
            draw_grid_lines(scaled_surface, render_size, N, line_color=(40, 40, 40))

        screen.blit(scaled_surface, (offset_x, offset_y))

        pygame.display.flip()
        clock.tick(30)

    pygame.quit()


if __name__ == "__main__":
    main()