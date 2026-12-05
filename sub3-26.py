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

    return np.clip(next_val, 0.0, 1.02), age_grid

# ------------------------------------------
# 指定サイズの正方形をグリッド中央にセットする補助関数 (A: 1.00, B: 1.01)
# ------------------------------------------
def setup_square_pattern(size):
    gA = np.zeros((N, N), dtype=float)
    aA = np.zeros((N, N), dtype=int)
    center = N // 2
    half = size // 2
    r1 = max(0, center - half)
    r2 = min(N, center - half + size)
    c1 = max(0, center - half)
    c2 = min(N, center - half + size)

    # Grid A は 1.00
    gA[r1:r2, c1:c2] = 1.00
    aA[r1:r2, c1:c2] = 1

    # Grid B は背景 0.0 のまま、図形部分だけ 1.01 に設定
    gB = np.zeros((N, N), dtype=float)
    gB[r1:r2, c1:c2] = 1.01
    aB = aA.copy()
    
    return gA, aA, gB, aB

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
    pygame.display.set_caption("Visual Auto-Sweep (Slow Motion & A:1.00, B:1.01)")
    clock = pygame.time.Clock()
    font = pygame.font.SysFont("arial", 14)
    big_font = pygame.font.SysFont("arial", 20, bold=True)

    GRID_DISP_SIZE = 280
    MARGIN_X = 35
    TOP_Y = 50

    LEFT_X_A = 30
    LEFT_X_B = LEFT_X_A + GRID_DISP_SIZE + MARGIN_X
    LEFT_X_DIFF = LEFT_X_B + GRID_DISP_SIZE + MARGIN_X

    GRAPH_X, GRAPH_Y = 30, 390
    GRAPH_W, GRAPH_H = 940, 250

    gridA = np.zeros((N, N), dtype=float)
    gridB = np.zeros((N, N), dtype=float)
    ageA = np.zeros((N, N), dtype=int)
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
                    auto_sweep_active = False
                    gridA.fill(0)
                    gridB.fill(0)
                    ageA.fill(0)
                    ageB.fill(0)
                    d_history.clear()
                    slope_history.clear()
                    generation = 0
                    is_paused = True
                if event.key == pygame.K_b:
                    auto_sweep_active = not auto_sweep_active
                    if auto_sweep_active:
                        sweep_size = 1
                        sweep_results.clear()
                        gridA, ageA, gridB, ageB = setup_square_pattern(sweep_size)
                        d_history.clear()
                        slope_history.clear()
                        generation = 0
                        sweep_max_slope = 0.0
                        pause_timer = 0
                        is_paused = False

        mouse_b = pygame.mouse.get_pressed()
        if (mouse_b[0] or mouse_b[2]) and not auto_sweep_active:
            mx, my = pygame.mouse.get_pos()
            if LEFT_X_A <= mx < LEFT_X_A + GRID_DISP_SIZE and TOP_Y <= my < TOP_Y + GRID_DISP_SIZE:
                gi = int((my - TOP_Y) / GRID_DISP_SIZE * N)
                gj = int((mx - LEFT_X_A) / GRID_DISP_SIZE * N)
                val = 1.0 if mouse_b[0] else 0.0
                
                if val > 0.5:
                    gridA[gi, gj] = 1.00
                    gridB[gi, gj] = 1.01
                    ageA[gi, gj] = 1
                    ageB[gi, gj] = 1
                else:
                    gridA[gi, gj] = 0.0
                    gridB[gi, gj] = 0.0
                    ageA[gi, gj] = 0
                    ageB[gi, gj] = 0

                d_history.clear()
                slope_history.clear()

        # ロジック更新
        if not is_paused:
            if pause_timer > 0:
                pause_timer -= 1
                if pause_timer == 0:
                    sweep_size += 1
                    if sweep_size <= N:
                        gridA, ageA, gridB, ageB = setup_square_pattern(sweep_size)
                        d_history.clear()
                        slope_history.clear()
                        generation = 0
                        sweep_max_slope = 0.0
                    else:
                        auto_sweep_active = False
                        is_paused = True
                        print("=== ALL 1x1 to 60x60 SLOW-MOTION SWEEP COMPLETED ===")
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

                    if len(d_history) > GRAPH_W:
                        d_history.pop(0)
                        slope_history.pop(0)

                if auto_sweep_active:
                    is_dead = (np.max(gridA) < 0.01) and (generation > 15)
                    is_saturated = (np.min(gridA) > 0.001) and (generation > 10)
                    is_timeout = (generation >= 200)

                    if is_dead or is_saturated or is_timeout:
                        status_label = "SATURATED (CHAOS)" if is_saturated else ("DIED" if is_dead else "TIMEOUT")
                        res_str = f"{sweep_size}x{sweep_size}: {status_label} (MaxSlope:{sweep_max_slope:+.3f})"
                        sweep_results.append(res_str)
                        print(res_str)
                        pause_timer = 12

        signed_diff = gridA - gridB
        screen.fill((20, 20, 25))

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

        screen.blit(font.render("Grid A (Base: 1.00)", True, (200, 200, 200)), (LEFT_X_A, TOP_Y - 20))
        screen.blit(font.render("Grid B (Base: 1.01)", True, (200, 200, 200)), (LEFT_X_B, TOP_Y - 20))
        screen.blit(font.render("Difference A - B", True, (255, 180, 180)), (LEFT_X_DIFF, TOP_Y - 20))

        if auto_sweep_active:
            status_word = "PAUSED (WAITING)" if pause_timer > 0 else "RUNNING"
            banner = big_font.render(f"[SLOW-MOTION SWEEP] Size: {sweep_size}x{sweep_size} | Status: {status_word}", True, (0, 255, 180))
            screen.blit(banner, (LEFT_X_A, 10))
        else:
            banner = font.render("Press [B] to Start Slow-Motion Sweep | [Space]: Play/Pause | [C]: Clear", True, (220, 220, 220))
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
            screen.blit(res_surf, (GRAPH_X + GRAPH_W - 430, GRAPH_Y + 10 + i * 20))

        pygame.display.flip()
        clock.tick(6)

    pygame.quit()

if __name__ == "__main__":
    main()