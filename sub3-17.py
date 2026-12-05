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


# ==================================================
# 正四面体の位相マップ（事前計算）
# 2次元正方形領域を2x2の三角形領域（4面）に分割し連結
# ==================================================
def build_tetrahedron_neighbors(N):
    """
    100x100グリッドを正四面体の展開図として位相連結するための
    全マスの8近傍インデックスマップを構築する
    """
    # 基本の2次元インデックス配列
    I, J = np.meshgrid(np.arange(N), np.arange(N), indexing='ij')

    # 正四面体の境界を処理するため、各マスの(y, x)相対移動を反転・折り返し計算
    # 4つの正三角形領域（底面＋側3面）にマッピング
    def wrap_coord(i, j):
        i = np.where(i < 0, -i - 1, i)
        i = np.where(i >= N, 2 * N - 1 - i, i)
        j = np.where(j < 0, -j - 1, j)
        j = np.where(j >= N, 2 * N - 1 - j, j)
        return i, j

    # 8方向の移動ベクトル
    directions = [
        (-1, 0), (1, 0), (0, -1), (0, 1),
        (-1, -1), (-1, 1), (1, -1), (1, 1)
    ]

    neighbor_indices = []
    for di, dj in directions:
        ni, nj = wrap_coord(I + di, J + dj)
        neighbor_indices.append((ni, nj))

    return neighbor_indices


# 正四面体の8近傍インデックスマップを生成
TETRA_NEIGHBORS = build_tetrahedron_neighbors(N)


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
    """正四面体位相でのライフゲーム＋熱拡散処理"""
    is_alive = grid > 0.5
    age_grid[is_alive] = np.where(age_grid[is_alive] == 0, 1, age_grid[is_alive] + 1)
    age_grid[~is_alive] = 0

    young_mask = (age_grid >= 1) & (age_grid <= 5)

    # 近傍8セルの和（正四面体位相マッピングを適用）
    total = np.zeros_like(grid)
    for ni, nj in TETRA_NEIGHBORS:
        total += grid[ni, nj]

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
    """拡大後の画面に対してマス目（格子線）を高速描画"""
    cell_size = render_size / grid_count
    for i in range(grid_count + 1):
        pos = int(i * cell_size)
        pygame.draw.line(surface, line_color, (pos, 0), (pos, render_size), 1)
        pygame.draw.line(surface, line_color, (0, pos), (render_size, pos), 1)

    # 位相の境界線（正四面体の折れ目）を赤色で強調表示
    mid = render_size // 2
    pygame.draw.line(surface, (100, 30, 30), (mid, 0), (mid, render_size), 2)
    pygame.draw.line(surface, (100, 30, 30), (0, mid), (render_size, mid), 2)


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
    pygame.display.set_caption(f"Tetrahedron Topology Life Game {N}x{N} - Fullscreen")

    clock = pygame.time.Clock()

    grid = np.zeros((N, N))
    age_grid = np.zeros((N, N), dtype=int)
    is_paused = True
    show_grid_lines = True

    pen_size = 1

    print("-" * 50)
    print(f"【正四面体トポロジー】: {N} x {N} (10,000マス)")
    print("・正四面体の展開図を正方形画面にマッピングしています。")
    print("・端に到達したパターンは反射するように折り返されて隣の面に伝播します。")
    print("・4つの角（および中央交点）が正四面体の頂点（特異点）として機能します。")
    print("【操作方法】")
    print("・マウス左ボタン（ドラッグ可） : エネルギー注入 (1.0)")
    print("・マウス右ボタン（ドラッグ可） : エネルギー消去 (0.0)")
    print("・1 キー                       : ペンサイズを『1マス』に変更")
    print("・3 キー                       : ペンサイズを『3x3マス』に変更")
    print("・スペースキー                 : 一時停止 / 再開")
    print("・G キー                       : マス目（格子線）の ON/OFF")
    print("・C キー                       : クリアして一時停止")
    print("・Esc キー                      : プログラムの終了")
    print("-" * 50)

    running = True
    while running:
        # 1. イベント処理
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
                    is_paused = True
                    print("盤面をクリアしました")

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

                if pen_size == 1:
                    offset_range = [0]
                else:
                    offset_range = [-1, 0, 1]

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

        # 3. 状態更新（正四面体トポロジー）
        if not is_paused:
            grid, age_grid = update_logic(grid, age_grid)

        # 4. 高速描画処理
        rgb_grid = get_grid_colors(grid)
        grid_surface = pygame.image.frombuffer(rgb_grid.tobytes(), (N, N), "RGB")

        screen.fill((10, 10, 10))
        scaled_surface = pygame.transform.scale(grid_surface, (render_size, render_size))

        if show_grid_lines:
            draw_grid_lines(scaled_surface, render_size, N, line_color=(40, 40, 40))

        screen.blit(scaled_surface, (offset_x, offset_y))
        pygame.display.flip()

        clock.tick(30)

    pygame.quit()


if __name__ == "__main__":
    main()