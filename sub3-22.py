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
# 重心計算関数 (トーラス境界対応)
# ------------------------------------------
def calculate_center_of_mass(grid):
    """
    グリッド値の重み付き重心(i, j)を計算する。
    円環（トーラス）境界条件による端同士の引っ張り合いに対応するため、
    複素平面上の角度平均（ Circular Mean ）を用いて正確な位置を算出。
    """
    total_mass = np.sum(grid)
    if total_mass < 1e-6:
        return (N / 2.0, N / 2.0)

    rows, cols = grid.shape

    # 0 ~ 2*pi にマッピング
    theta_i = (np.arange(rows) / rows) * 2.0 * np.pi
    theta_j = (np.arange(cols) / cols) * 2.0 * np.pi

    # 行方向・列方向の各軸ごとの質量和
    mass_i = np.sum(grid, axis=1)
    mass_j = np.sum(grid, axis=0)

    # 複素平面上の重心角度を計算
    xi = np.sum(mass_i * np.cos(theta_i))
    zeta = np.sum(mass_i * np.sin(theta_i))
    mean_theta_i = np.arctan2(zeta, xi)

    xj = np.sum(mass_j * np.cos(theta_j))
    zeta_j = np.sum(mass_j * np.sin(theta_j))
    mean_theta_j = np.arctan2(zeta_j, xj)

    # 角度( -pi ~ pi ) をグリッドインデックス (0 ~ N) に戻す
    center_i = ((mean_theta_i % (2.0 * np.pi)) / (2.0 * np.pi)) * rows
    center_j = ((mean_theta_j % (2.0 * np.pi)) / (2.0 * np.pi)) * cols

    return (center_i, center_j)

# ------------------------------------------
# 時間グラデーション付き 軌道描画関数
# ------------------------------------------
def draw_gradient_trajectory(surface, trajectory, render_size, grid_count, color_mode="A"):
    if len(trajectory) < 2:
        return

    cell_size = render_size / grid_count

    points = []
    for i, j in trajectory:
        cx = (j + 0.5) * cell_size
        cy = (i + 0.5) * cell_size
        points.append((cx, cy))

    num_points = len(points)

    for idx in range(num_points - 1):
        p1 = points[idx]
        p2 = points[idx + 1]

        # トーラス移動（周期境界条件）時の画面を跨ぐ線描画をスキップ
        dx = abs(p1[0] - p2[0])
        dy = abs(p1[1] - p2[1])
        if dx > render_size * 0.5 or dy > render_size * 0.5:
            continue

        progress = (idx + 1) / num_points  # 0.0 (最古) 〜 1.0 (最新)

        if color_mode == "A":
            r = int(20 * (1.0 - progress))
            g = int(50 + 205 * progress)
            b = int(120 + 135 * progress)
            line_color = (r, g, b)
        else:
            r = int(120 + 135 * progress)
            g = int(20 * (1.0 - progress))
            b = int(60 + 140 * progress)
            line_color = (r, g, b)

        width = int(1 + progress * 2)
        pygame.draw.line(surface, line_color, p1, p2, width)

    # 最新位置のターゲットマーカー
    latest = (int(points[-1][0]), int(points[-1][1]))
    if color_mode == "A":
        pygame.draw.circle(surface, (0, 0, 0), latest, 5)
        pygame.draw.circle(surface, (0, 220, 255), latest, 3)
    else:
        pygame.draw.circle(surface, (0, 0, 0), latest, 5)
        pygame.draw.circle(surface, (255, 0, 150), latest, 3)

# ------------------------------------------
# ロジック更新処理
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
    next_val[young_mask] = np.minimum(1.0, grid[young_mask] + 0.1)

    next_grid = np.clip(next_val, 0.0, 1.0)

    # 重心の計算
    center_pos = calculate_center_of_mass(next_grid)

    return next_grid, age_grid, center_pos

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
    pygame.display.set_caption("Trajectory Overlay Visualizer (Center of Mass)")
    clock = pygame.time.Clock()
    font = pygame.font.SysFont("arial", 14)

    GRID_DISP_SIZE = 280
    MARGIN_X = 35
    TOP_Y = 50

    LEFT_X_A = 30
    LEFT_X_B = LEFT_X_A + GRID_DISP_SIZE + MARGIN_X       # 345px
    LEFT_X_TRAJ = LEFT_X_B + GRID_DISP_SIZE + MARGIN_X    # 660px

    gridA = np.zeros((N, N), dtype=float)
    gridB = np.zeros((N, N), dtype=float)
    ageA = np.zeros((N, N), dtype=int)
    ageB = np.zeros((N, N), dtype=int)

    # 軌道追跡用のキュー（直近150ステップ分）
    trajectory_a = deque(maxlen=150)
    trajectory_b = deque(maxlen=150)

    is_paused = True
    show_grid_lines = True
    show_trajectory = True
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
                if event.key == pygame.K_t:
                    show_trajectory = not show_trajectory
                if event.key == pygame.K_c:
                    gridA.fill(0)
                    gridB.fill(0)
                    ageA.fill(0)
                    ageB.fill(0)
                    trajectory_a.clear()
                    trajectory_b.clear()
                    generation = 0
                    is_paused = True

        mouse_b = pygame.mouse.get_pressed()
        if mouse_b[0] or mouse_b[2]:
            mx, my = pygame.mouse.get_pos()
            if LEFT_X_A <= mx < LEFT_X_A + GRID_DISP_SIZE and TOP_Y <= my < TOP_Y + GRID_DISP_SIZE:
                gi = int((my - TOP_Y) / GRID_DISP_SIZE * N)
                gj = int((mx - LEFT_X_A) / GRID_DISP_SIZE * N)
                val = 1.0 if mouse_b[0] else 0.0

                gridA[gi, gj] = val
                gridB[gi, gj] = val
                ageA[gi, gj] = 1 if val > 0.5 else 0
                ageB[gi, gj] = 1 if val > 0.5 else 0

                # 左クリック時、Grid B に微小な摂動 (+0.01) を与える
                if mouse_b[0]:
                    gridB[gi, gj] += 0.01

                trajectory_a.clear()
                trajectory_b.clear()

        # ロジック更新
        if not is_paused:
            gridA, ageA, com_a = update_logic(gridA, ageA)
            gridB, ageB, com_b = update_logic(gridB, ageB)

            trajectory_a.append(com_a)
            trajectory_b.append(com_b)

            generation += 1

        screen.fill((20, 20, 25))

        # 1. Base Surfaces の作成
        surfA = pygame.transform.scale(pygame.image.frombuffer(get_grid_colors(gridA).tobytes(), (N, N), "RGB"), (GRID_DISP_SIZE, GRID_DISP_SIZE))
        surfB = pygame.transform.scale(pygame.image.frombuffer(get_grid_colors(gridB).tobytes(), (N, N), "RGB"), (GRID_DISP_SIZE, GRID_DISP_SIZE))

        # 3つ目の盤面（軌道オーバーレイ用の黒キャンバス）
        surfTraj = pygame.Surface((GRID_DISP_SIZE, GRID_DISP_SIZE))
        surfTraj.fill((15, 15, 20))

        # マス目の描画
        if show_grid_lines:
            draw_grid_lines(surfA, GRID_DISP_SIZE, N, line_color=(40, 40, 40))
            draw_grid_lines(surfB, GRID_DISP_SIZE, N, line_color=(40, 40, 40))
            draw_grid_lines(surfTraj, GRID_DISP_SIZE, N, line_color=(40, 40, 40))

        # 軌道の描画（3つ目の盤面にのみ A:シアン と B:マゼンタ を重ねて描画）
        if show_trajectory:
            draw_gradient_trajectory(surfTraj, trajectory_a, GRID_DISP_SIZE, N, color_mode="A")
            draw_gradient_trajectory(surfTraj, trajectory_b, GRID_DISP_SIZE, N, color_mode="B")

        screen.blit(surfA, (LEFT_X_A, TOP_Y))
        screen.blit(surfB, (LEFT_X_B, TOP_Y))
        screen.blit(surfTraj, (LEFT_X_TRAJ, TOP_Y))

        # テキストラベル
        txtA = font.render("Grid A (Base)", True, (220, 220, 220))
        txtB = font.render("Grid B (Base + 0.01)", True, (220, 220, 220))
        txtTraj = font.render("Center of Mass: Grid A (Cyan) vs Grid B (Magenta)", True, (220, 220, 220))
        screen.blit(txtA, (LEFT_X_A, TOP_Y - 22))
        screen.blit(txtB, (LEFT_X_B, TOP_Y - 22))
        screen.blit(txtTraj, (LEFT_X_TRAJ, TOP_Y - 22))

        # ステータス表示
        status_txt = font.render(
            f"Gen: {generation} | [Space]: Play/Pause | [G]: Grid | [T]: Trajectory | [Left-Click]: Draw | [C]: Clear",
            True, (200, 200, 210)
        )
        screen.blit(status_txt, (LEFT_X_A, 15))

        pygame.display.flip()
        clock.tick(30)

    pygame.quit()

if __name__ == "__main__":
    main()