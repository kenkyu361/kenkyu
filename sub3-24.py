import numpy as np
import time
import os
import sys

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

# 時間軸の圧縮設定（アプローチ2: 3ステップで1ピクセル進む）
SAMPLE_INTERVAL = 10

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
    indices = scaled_vals.astype(int)
    indices = np.clip(indices, 0, 254)
    t = (scaled_vals - indices)[..., np.newaxis]
    c1 = BASE_256_COLORS[indices]
    c2 = BASE_256_COLORS[indices + 1]
    return (c1 + (c2 - c1) * t).astype(np.uint8)

def get_diff_colors(signed_diff):
    norm_val = np.clip(signed_diff / 0.5, -1.0, 1.0)
    rgb = np.full((N, N, 3), 255, dtype=np.uint8)

    pos_mask = norm_val > 0
    pos_intensity = norm_val[pos_mask]
    rgb[pos_mask, 1] = ((1.0 - pos_intensity) * 255).astype(np.uint8)
    rgb[pos_mask, 2] = ((1.0 - pos_intensity) * 255).astype(np.uint8)

    neg_mask = norm_val < 0
    neg_intensity = -norm_val[neg_mask]
    rgb[neg_mask, 0] = ((1.0 - neg_intensity) * 255).astype(np.uint8)
    rgb[neg_mask, 1] = ((1.0 - neg_intensity) * 255).astype(np.uint8)

    return rgb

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

    return np.clip(next_val, 0.0, 1.0), age_grid

# ------------------------------------------
# メイン処理
# ------------------------------------------
def main():
    try:
        os.environ['SDL_AUDIODRIVER'] = 'dummy'
        pygame.init()
    except pygame.error:
        pygame.display.init()

    WIN_W, WIN_H = 1000, 680
    screen = pygame.display.set_mode((WIN_W, WIN_H))
    pygame.display.set_caption("Lyapunov Exponent & Slope Visualizer")
    clock = pygame.time.Clock()
    font = pygame.font.SysFont("arial", 14)

    GRID_DISP_SIZE = 280
    MARGIN_X = 35
    TOP_Y = 40

    LEFT_X_A = 30
    LEFT_X_B = LEFT_X_A + GRID_DISP_SIZE + MARGIN_X
    LEFT_X_DIFF = LEFT_X_B + GRID_DISP_SIZE + MARGIN_X

    GRAPH_X, GRAPH_Y = 30, 380
    GRAPH_W, GRAPH_H = 940, 260

    gridA = np.zeros((N, N), dtype=float)
    gridB = np.zeros((N, N), dtype=float)
    ageA = np.zeros((N, N), dtype=int)
    ageB = np.zeros((N, N), dtype=int)

    d_history = []
    slope_history = []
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
                    d_history.clear()
                    slope_history.clear()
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

                if mouse_b[0]:
                    gridB[gi, gj] += 0.01

        # ロジック更新
        if not is_paused:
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

                if len(d_history) > GRAPH_W:
                    d_history.pop(0)
                    slope_history.pop(0)

        signed_diff = gridA - gridB

        screen.fill((20, 20, 25))

        # 1. 3つの盤面描画
        surfA = pygame.transform.scale(pygame.image.frombuffer(get_grid_colors(gridA).tobytes(), (N, N), "RGB"), (GRID_DISP_SIZE, GRID_DISP_SIZE))
        surfB = pygame.transform.scale(pygame.image.frombuffer(get_grid_colors(gridB).tobytes(), (N, N), "RGB"), (GRID_DISP_SIZE, GRID_DISP_SIZE))
        surfDiff = pygame.transform.scale(pygame.image.frombuffer(get_diff_colors(signed_diff).tobytes(), (N, N), "RGB"), (GRID_DISP_SIZE, GRID_DISP_SIZE))

        if show_grid_lines:
            draw_grid_lines(surfA, GRID_DISP_SIZE, N, line_color=(40, 40, 40))
            draw_grid_lines(surfB, GRID_DISP_SIZE, N, line_color=(40, 40, 40))
            draw_grid_lines(surfDiff, GRID_DISP_SIZE, N, line_color=(200, 200, 200))

        screen.blit(surfA, (LEFT_X_A, TOP_Y))
        screen.blit(surfB, (LEFT_X_B, TOP_Y))
        screen.blit(surfDiff, (LEFT_X_DIFF, TOP_Y))

        txtA = font.render("Grid A (Base)", True, (200, 200, 200))
        txtB = font.render("Grid B (Base + 0.01)", True, (200, 200, 200))
        txtDiff = font.render("Difference A - B (Red: +, Blue: -)", True, (255, 180, 180))
        screen.blit(txtA, (LEFT_X_A, TOP_Y - 22))
        screen.blit(txtB, (LEFT_X_B, TOP_Y - 22))
        screen.blit(txtDiff, (LEFT_X_DIFF, TOP_Y - 22))

        # 2. 対数グラフ & 傾きグラフの描画
        pygame.draw.rect(screen, (10, 10, 15), (GRAPH_X, GRAPH_Y, GRAPH_W, GRAPH_H))
        pygame.draw.rect(screen, (80, 80, 100), (GRAPH_X, GRAPH_Y, GRAPH_W, GRAPH_H), 1)

        # 2-A. 対数距離 D(t) の通常のグリッド線（10^-6 〜 10^4）
        min_log, max_log = -6.0, 4.0
        for p in range(int(min_log), int(max_log) + 1):
            y_norm = (p - min_log) / (max_log - min_log)
            gy = GRAPH_Y + GRAPH_H - int(y_norm * GRAPH_H)
            if GRAPH_Y <= gy <= GRAPH_Y + GRAPH_H:
                pygame.draw.line(screen, (40, 40, 60), (GRAPH_X, gy), (GRAPH_X + GRAPH_W, gy), 1)
                lbl = font.render(f"10^{p}", True, (100, 100, 120))
                screen.blit(lbl, (GRAPH_X + 5, gy - 8))

        # ※※ ここにあった zero_y の描画処理（旧・真ん中の黄色基準線）を完全削除 ※※

        # 2-B. 対数距離 D(t) のプロット（シアン色）
        if len(d_history) > 1:
            pts_d = []
            for idx, val in enumerate(d_history):
                gx = GRAPH_X + idx
                val_log = np.log10(max(val, 1e-10))
                y_norm = (val_log - min_log) / (max_log - min_log)
                gy = GRAPH_Y + GRAPH_H - int(y_norm * GRAPH_H)
                gy = np.clip(gy, GRAPH_Y, GRAPH_Y + GRAPH_H)
                pts_d.append((gx, gy))

            if len(pts_d) >= 2:
                pygame.draw.lines(screen, (0, 255, 200), False, pts_d, 2)

        # 2-C. 傾き d/dt log10 D(t) のプロット（黄色折れ線のみ）
        min_s, max_s = -0.2, 0.2
        if len(slope_history) > 1:
            pts_slope = []
            for idx, s_val in enumerate(slope_history):
                gx = GRAPH_X + idx
                s_norm = (s_val - min_s) / (max_s - min_s)
                gy = GRAPH_Y + GRAPH_H - int(s_norm * GRAPH_H)
                gy = np.clip(gy, GRAPH_Y, GRAPH_Y + GRAPH_H)
                pts_slope.append((gx, gy))

            if len(pts_slope) >= 2:
                pygame.draw.lines(screen, (255, 220, 0), False, pts_slope, 1)

        cur_d = d_history[-1] if d_history else 0.0
        cur_slope = slope_history[-1] if slope_history else 0.0

        status_txt = font.render(
            f"Gen: {generation} | D(t): {cur_d:.4f} | Slope: {cur_slope:+.4f} | [Compression: {SAMPLE_INTERVAL}x] [Cyan: log10 D(t), Yellow: Slope]",
            True, (255, 255, 255)
        )
        screen.blit(status_txt, (GRAPH_X, GRAPH_Y - 20))

        pygame.display.flip()
        clock.tick(30)

    pygame.quit()

if __name__ == "__main__":
    main()