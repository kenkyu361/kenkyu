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
# 設定パラメータ
# ==========================================
N = 60                   # 各グリッドのサイズ (60x60)
BIRTH_LOW, BIRTH_HIGH = 2.5, 3.5
SURVIVE_LOW, SURVIVE_HIGH = 2.0, 3.0
CHANGE_SPEED = 0.04
DIFFUSION_RATE = 0.25

# ------------------------------------------
# カラー変換関数
# ------------------------------------------
def create_256_base_colors():
    """0.0〜1.0 の値を256色のRGBに変換する基準テーブル（背景白）"""
    colors = []
    for i in range(256):
        p = i / 255.0
        if i == 0:
            colors.append((255, 255, 255))  # 背景は白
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
    """グリッド状態(0.0~1.0)をRGB配列に変換"""
    vals = np.clip(grid, 0.0, 1.0)
    scaled_vals = vals * 255.0
    indices = scaled_vals.astype(int)
    indices = np.clip(indices, 0, 254)
    t = (scaled_vals - indices)[..., np.newaxis]
    c1 = BASE_256_COLORS[indices]
    c2 = BASE_256_COLORS[indices + 1]
    return (c1 + (c2 - c1) * t).astype(np.uint8)

# ------------------------------------------
# マス目（格子線）の描画関数
# ------------------------------------------
def draw_grid_lines(surface, render_size, grid_count, line_color=(40, 40, 40)):
    cell_size = render_size / grid_count
    for i in range(grid_count + 1):
        pos = int(i * cell_size)
        pygame.draw.line(surface, line_color, (pos, 0), (pos, render_size), 1)
        pygame.draw.line(surface, line_color, (0, pos), (render_size, pos), 1)

# ------------------------------------------
# 位相空間（Phase Space）上の軌跡を描画する関数
# ------------------------------------------
def draw_phase_space_trajectory(surface, trajectory, render_size):
    surface.fill((15, 15, 20))

    # 枠線と対角線 (y = x ライン) の描画
    pygame.draw.rect(surface, (60, 60, 80), (0, 0, render_size, render_size), 1)
    pygame.draw.line(surface, (40, 40, 60), (0, render_size), (render_size, 0), 1) # y = x

    if len(trajectory) < 2:
        return

    points = []
    for val_a, val_b in trajectory:
        px = int(np.clip(val_a, 0.0, 1.0) * render_size)
        py = int(render_size - np.clip(val_b, 0.0, 1.0) * render_size)
        points.append((px, py))

    num_points = len(points)
    for idx in range(num_points - 1):
        p1 = points[idx]
        p2 = points[idx + 1]

        progress = (idx + 1) / num_points  # 0.0 (古) 〜 1.0 (最新)

        r = int(100 * (1.0 - progress))
        g = int(100 + 155 * progress)
        b = int(200 + 55 * progress)
        line_color = (r, g, b)

        width = int(1 + progress * 2)
        pygame.draw.line(surface, line_color, p1, p2, width)

    # 最新位置のマーカー
    latest = points[-1]
    pygame.draw.circle(surface, (0, 0, 0), latest, 5)
    pygame.draw.circle(surface, (0, 255, 200), latest, 3)

# ------------------------------------------
# ロジック更新処理（上限を 1.02 に拡張して 1.01 を保持）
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

    # 上限を 1.02 にすることで 1.01 の差が維持される
    next_grid = np.clip(next_val, 0.0, 1.02)
    return next_grid, age_grid

# ------------------------------------------
# メイン処理
# ------------------------------------------
def main():
    try:
        os.environ['SDL_AUDIODRIVER'] = 'dummy'
        pygame.init()
    except pygame.error:
        pygame.display.init()

    WIN_W, WIN_H = 1000, 380
    screen = pygame.display.set_mode((WIN_W, WIN_H))
    pygame.display.set_caption("Phase Space Trajectory (A: 1.00, B: 1.01)")
    clock = pygame.time.Clock()
    font = pygame.font.SysFont("arial", 14)

    GRID_DISP_SIZE = 280
    MARGIN_X = 35
    TOP_Y = 50

    LEFT_X_A = 30
    LEFT_X_B = LEFT_X_A + GRID_DISP_SIZE + MARGIN_X        # 345px
    LEFT_X_PS = LEFT_X_B + GRID_DISP_SIZE + MARGIN_X       # 660px (位相空間パネル)

    gridA = np.zeros((N, N), dtype=float)
    gridB = np.zeros((N, N), dtype=float)
    ageA = np.zeros((N, N), dtype=int)
    ageB = np.zeros((N, N), dtype=int)

    # 監視する特定のセル座標（中央セル）
    target_cell = (N // 2, N // 2)

    # 軌道追跡用のキュー（直近200ステップ分）
    cell_trajectory = deque(maxlen=200)

    is_paused = True
    show_grid_lines = True
    generation = 0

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
                    gridA.fill(0)
                    gridB.fill(0)
                    ageA.fill(0)
                    ageB.fill(0)
                    cell_trajectory.clear()
                    generation = 0
                    is_paused = True

        mouse_b = pygame.mouse.get_pressed()
        if mouse_b[0] or mouse_b[2]:
            mx, my = pygame.mouse.get_pos()
            if LEFT_X_A <= mx < LEFT_X_A + GRID_DISP_SIZE and TOP_Y <= my < TOP_Y + GRID_DISP_SIZE:
                gi = int((my - TOP_Y) / GRID_DISP_SIZE * N)
                gj = int((mx - LEFT_X_A) / GRID_DISP_SIZE * N)
                val = 1.0 if mouse_b[0] else 0.0

                if val > 0.5:
                    # 左クリック時：Aは 1.00、Bは 1.01（背景を汚さない綺麗な差）
                    gridA[gi, gj] = 1.00
                    gridB[gi, gj] = 1.01
                    ageA[gi, gj] = 1
                    ageB[gi, gj] = 1
                else:
                    # 右クリック時：消去
                    gridA[gi, gj] = 0.0
                    gridB[gi, gj] = 0.0
                    ageA[gi, gj] = 0
                    ageB[gi, gj] = 0

                cell_trajectory.clear()

        # ロジック更新
        if not is_paused:
            gridA, ageA = update_logic(gridA, ageA)
            gridB, ageB = update_logic(gridB, ageB)

            # 指定セルの値を記録 (Grid A の値, Grid B の値)
            val_a_target = gridA[target_cell]
            val_b_target = gridB[target_cell]
            cell_trajectory.append((val_a_target, val_b_target))

            generation += 1

        screen.fill((20, 20, 25))

        # 1. 盤面描画
        surfA = pygame.transform.scale(pygame.image.frombuffer(get_grid_colors(gridA).tobytes(), (N, N), "RGB"), (GRID_DISP_SIZE, GRID_DISP_SIZE))
        surfB = pygame.transform.scale(pygame.image.frombuffer(get_grid_colors(gridB).tobytes(), (N, N), "RGB"), (GRID_DISP_SIZE, GRID_DISP_SIZE))

        # 3つ目の盤面（位相空間プロット用サーフェス）
        surfPhaseSpace = pygame.Surface((GRID_DISP_SIZE, GRID_DISP_SIZE))
        draw_phase_space_trajectory(surfPhaseSpace, cell_trajectory, GRID_DISP_SIZE)

        # マス目の描画
        if show_grid_lines:
            draw_grid_lines(surfA, GRID_DISP_SIZE, N, line_color=(40, 40, 40))
            draw_grid_lines(surfB, GRID_DISP_SIZE, N, line_color=(40, 40, 40))

        screen.blit(surfA, (LEFT_X_A, TOP_Y))
        screen.blit(surfB, (LEFT_X_B, TOP_Y))
        screen.blit(surfPhaseSpace, (LEFT_X_PS, TOP_Y))

        # テキストラベル
        txtA = font.render("Grid A (Base: 1.00)", True, (220, 220, 220))
        txtB = font.render("Grid B (Base: 1.01)", True, (220, 220, 220))
        txtPS = font.render(f"Phase Space: Cell {target_cell} (A vs B)", True, (220, 220, 220))

        screen.blit(txtA, (LEFT_X_A, TOP_Y - 22))
        screen.blit(txtB, (LEFT_X_B, TOP_Y - 22))
        screen.blit(txtPS, (LEFT_X_PS, TOP_Y - 22))

        # ステータス表示
        status_txt = font.render(
            f"Gen: {generation} | [Space]: Play/Pause | [G]: Grid | [Left-Click]: Draw | [C]: Clear",
            True, (200, 200, 210)
        )
        screen.blit(status_txt, (LEFT_X_A, 15))

        pygame.display.flip()
        clock.tick(30)

    pygame.quit()

if __name__ == "__main__":
    main()