import itertools
import numpy as np
import os
import sys
import time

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

N = 60
# 少数セルでも生きたセル(grid > 0.5)が増え、拡散しすぎず外周へ広がりやすいパラメータ
BIRTH_LOW, BIRTH_HIGH = 1.2, 3.8
SURVIVE_LOW, SURVIVE_HIGH = 0.7, 3.6
CHANGE_SPEED = 0.10
DIFFUSION_RATE = 0.15
SAMPLE_INTERVAL = 5
FPS_LIMIT = 0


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
    norm_val = np.clip(signed_diff / 0.5, -1.0, 1.0)
    rgb = np.full((N, N, 3), 255, dtype=np.uint8)
    pos_mask = norm_val > 0
    rgb[pos_mask, 1] = ((1.0 - norm_val[pos_mask]) * 255).astype(np.uint8)
    rgb[pos_mask, 2] = ((1.0 - norm_val[pos_mask]) * 255).astype(np.uint8)
    neg_mask = norm_val < 0
    rgb[neg_mask, 0] = ((1.0 + norm_val[neg_mask]) * 255).astype(np.uint8)
    rgb[neg_mask, 1] = ((1.0 + norm_val[neg_mask]) * 255).astype(np.uint8)
    return rgb


def create_grid_overlay(render_size, grid_count, line_color=(40, 40, 40, 255)):
    overlay = pygame.Surface((render_size, render_size), pygame.SRCALPHA)
    cell_size = render_size / grid_count
    for i in range(grid_count + 1):
        pos = int(i * cell_size)
        pygame.draw.line(overlay, line_color, (pos, 0), (pos, render_size), 1)
        pygame.draw.line(overlay, line_color, (0, pos), (render_size, pos), 1)
    return overlay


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


def apply_offsets(offsets, center=(N // 2, N // 2)):
    ci, cj = center
    gA = np.zeros((N, N), dtype=float)
    aA = np.zeros((N, N), dtype=int)
    gB = np.zeros((N, N), dtype=float)
    aB = np.zeros((N, N), dtype=int)
    for dr, dc in offsets:
        r = (ci + dr) % N
        c = (cj + dc) % N
        gA[r, c] = 1.00
        aA[r, c] = 1
        gB[r, c] = 1.01
        aB[r, c] = 1
    return gA, aA, gB, aB


def math_comb(n, r):
    if r < 0 or r > n:
        return 0
    r = min(r, n - r)
    num = 1
    den = 1
    for i in range(1, r + 1):
        num *= (n - r + i)
        den *= i
    return num // den


def build_candidates(k, coords, max_samples, seed):
    n_coords = len(coords)
    k_eff = min(max(1, int(k)), n_coords)
    exact_count = math_comb(n_coords, k_eff)
    if exact_count <= max_samples:
        return [list(c) for c in itertools.combinations(coords, k_eff)], k_eff

    rng = np.random.default_rng(seed)
    seen = set()
    candidates = []
    guard = 0
    limit = min(max_samples, exact_count)
    while len(candidates) < limit and guard < limit * 10:
        guard += 1
        idxs = tuple(sorted(rng.choice(n_coords, size=k_eff, replace=False).tolist()))
        if idxs not in seen:
            seen.add(idxs)
            candidates.append([coords[i] for i in idxs])
    return candidates, k_eff


def measure_max_d(offsets, target_step, sample_interval=SAMPLE_INTERVAL):
    """全面飽和した候補だけ Grid A と Grid B を回して max_D を計測"""
    gA, aA, gB, aB = apply_offsets(offsets)
    max_d = 0.0
    steps = max(1, int(target_step))
    for step in range(1, steps + 1):
        gA, aA = update_logic(gA, aA)
        gB, aB = update_logic(gB, aB)
        if step % sample_interval == 0 or step == steps:
            d_t = float(np.sum((gA - gB) ** 2))
            if d_t > max_d:
                max_d = d_t
    return max_d


def find_saturated_fast(k, window_radius=7, max_samples=1200, max_steps=160, seed=42, progress_cb=None):
    """全面飽和 (np.min(gA) > 0.001) に到達する配置のみを高速抽出"""
    coords = [
        (dr, dc)
        for dr in range(-window_radius, window_radius + 1)
        for dc in range(-window_radius, window_radius + 1)
    ]
    candidates, k_eff = build_candidates(k, coords, max_samples, seed + k * 131 + window_radius * 29)

    ci, cj = N // 2, N // 2
    hits = []
    total_c = len(candidates)

    for idx, offsets in enumerate(candidates):
        if progress_cb and (idx % 100 == 0 or idx == total_c - 1):
            progress_cb(idx + 1, total_c)

        gA = np.zeros((N, N), dtype=float)
        aA = np.zeros((N, N), dtype=int)
        for dr, dc in offsets:
            r = (ci + dr) % N
            c = (cj + dc) % N
            gA[r, c] = 1.00
            aA[r, c] = 1

        sat_step = None
        for step in range(1, max_steps + 1):
            gA, aA = update_logic(gA, aA)

            # 消滅判定を早めに実施して無駄なステップを削減
            if step > 6 and np.max(gA) < 0.02:
                break

            if step > 10 and np.min(gA) > 0.001:
                sat_step = step
                break

        if sat_step is not None:
            max_d = measure_max_d(offsets, sat_step)
            hits.append((k_eff, offsets, sat_step, max_d))

    hits.sort(key=lambda x: (x[2], -x[3]))
    return hits


def main():
    try:
        os.environ["SDL_AUDIODRIVER"] = "dummy"
        pygame.init()
    except pygame.error:
        pygame.display.init()

    WIN_W, WIN_H = 1000, 700
    screen = pygame.display.set_mode((WIN_W, WIN_H))
    pygame.display.set_caption("Turbo Minimal Saturation (sat=True) Finder")
    clock = pygame.time.Clock()
    font = pygame.font.SysFont("arial", 13)
    big_font = pygame.font.SysFont("arial", 16, bold=True)

    GRID_DISP_SIZE = 280
    MARGIN_X = 35
    TOP_Y = 55
    LEFT_X_A = 30
    LEFT_X_B = LEFT_X_A + GRID_DISP_SIZE + MARGIN_X
    LEFT_X_DIFF = LEFT_X_B + GRID_DISP_SIZE + MARGIN_X

    GRAPH_X, GRAPH_Y = 30, 370
    GRAPH_W, GRAPH_H = 940, 225

    dark_overlay = create_grid_overlay(GRID_DISP_SIZE, N, (40, 40, 40, 255))
    light_overlay = create_grid_overlay(GRID_DISP_SIZE, N, (200, 200, 200, 255))

    current_k = 1
    # 5x5(25), 7x7(49), 9x9(81), 15x15(225), 21x21(441), 31x31(961), 59x59(3481)
    window_radii = [2, 3, 4, 7, 10, 15, 29]
    win_idx = 3  # デフォルト 15x15 (最大225)
    found_candidates = []
    cand_idx = -1
    current_sat_info = "Ready ([A]: Auto Min-k, [B]: Search Target k, [Shift/Ctrl+Up/Dn]: +/-10 or +/-50)"

    gridA, ageA, gridB, ageB = apply_offsets([(0, 0)])
    d_history = []
    generation = 0
    is_paused = True

    def draw_status_overlay(msg):
        pygame.draw.rect(screen, (20, 20, 25), (0, 0, WIN_W, 45))
        surf = big_font.render(msg, True, (255, 220, 80))
        screen.blit(surf, (LEFT_X_A, 12))
        pygame.display.flip()
        pygame.event.pump()

    def load_candidate(entry):
        nonlocal current_sat_info, gridA, ageA, gridB, ageB, d_history, generation
        k_val, offsets, sat_step, max_d = entry
        preview = str(offsets[:6]) + ("..." if len(offsets) > 6 else "")
        current_sat_info = f"k={k_val} | sat_step={sat_step} | max_D={max_d:.4f} | offsets={preview}"
        gridA, ageA, gridB, ageB = apply_offsets(offsets)
        d_history.clear()
        generation = 0

    def run_search_for_k(k_val, samples=1600, steps=180):
        nonlocal found_candidates, cand_idx, is_paused, current_sat_info
        r = window_radii[win_idx]
        win_dim = 2 * r + 1
        t0 = time.perf_counter()

        def on_prog(done, total):
            draw_status_overlay(f"Searching k={k_val} ({win_dim}x{win_dim}): {done}/{total}...")

        on_prog(0, 1)
        hits = find_saturated_fast(
            k_val,
            window_radius=r,
            max_samples=samples,
            max_steps=steps,
            progress_cb=on_prog,
        )
        dt = time.perf_counter() - t0
        print(f"[RESULT sat=True] k={k_val} ({win_dim}x{win_dim}) in {dt:.2f}s: {len(hits)} hits")
        found_candidates = hits
        if hits:
            cand_idx = 0
            load_candidate(hits[0])
            is_paused = False
            for h in hits[:5]:
                print(f"  k={h[0]} sat_step={h[2]} max_D={h[3]:.4f} offsets={h[1]}")
            return True
        else:
            cand_idx = -1
            current_sat_info = f"No saturation for k={k_val} ({win_dim}x{win_dim}) in {dt:.2f}s"
            is_paused = True
            return False

    def auto_find_minimal_k():
        nonlocal current_k
        r = window_radii[win_idx]
        win_dim = 2 * r + 1
        max_win_cells = win_dim * win_dim
        print(f"=== TURBO AUTO SCAN (1..{max_win_cells}, window={win_dim}x{win_dim}) ===")
        for k_try in range(1, max_win_cells + 1):
            current_k = k_try
            if run_search_for_k(k_try, samples=1000, steps=140):
                print(f"=== MINIMAL SATURATING k FOUND: k={k_try} ===")
                return
        print(f"=== NO SATURATION FOUND UP TO k={max_win_cells} ===")

    running = True
    while running:
        for event in pygame.event.get():
            if event.type == pygame.QUIT:
                running = False
            if event.type == pygame.KEYDOWN:
                if event.key == pygame.K_ESCAPE:
                    running = False
                elif event.key == pygame.K_SPACE:
                    is_paused = not is_paused
                elif event.key == pygame.K_b:
                    run_search_for_k(current_k, samples=2000, steps=200)
                elif event.key == pygame.K_a:
                    auto_find_minimal_k()
                elif event.key == pygame.K_w:
                    win_idx = (win_idx + 1) % len(window_radii)
                    max_win_cells = (2 * window_radii[win_idx] + 1) ** 2
                    current_k = min(current_k, max_win_cells)
                elif event.key == pygame.K_UP:
                    mods = pygame.key.get_mods()
                    step_k = 50 if (mods & pygame.KMOD_CTRL) else (10 if (mods & pygame.KMOD_SHIFT) else 1)
                    max_win_cells = (2 * window_radii[win_idx] + 1) ** 2
                    current_k = min(max_win_cells, current_k + step_k)
                elif event.key == pygame.K_DOWN:
                    mods = pygame.key.get_mods()
                    step_k = 50 if (mods & pygame.KMOD_CTRL) else (10 if (mods & pygame.KMOD_SHIFT) else 1)
                    current_k = max(1, current_k - step_k)
                elif event.key == pygame.K_n and found_candidates:
                    cand_idx = (cand_idx + 1) % len(found_candidates)
                    load_candidate(found_candidates[cand_idx])
                    is_paused = False
                elif event.key == pygame.K_c:
                    gridA.fill(0)
                    gridB.fill(0)
                    ageA.fill(0)
                    ageB.fill(0)
                    d_history.clear()
                    generation = 0
                    current_sat_info = "Cleared"
                    is_paused = True

        if not is_paused:
            gridA, ageA = update_logic(gridA, ageA)
            gridB, ageB = update_logic(gridB, ageB)
            generation += 1
            if generation % SAMPLE_INTERVAL == 0:
                d_t = float(np.sum((gridA - gridB) ** 2))
                d_history.append(d_t)
                if len(d_history) > GRAPH_W // 2:
                    d_history.pop(0)

        signed_diff = gridA - gridB
        screen.fill((20, 20, 25))

        surfA = pygame.transform.scale(pygame.image.frombuffer(get_grid_colors(gridA).tobytes(), (N, N), "RGB"), (GRID_DISP_SIZE, GRID_DISP_SIZE))
        surfB = pygame.transform.scale(pygame.image.frombuffer(get_grid_colors(gridB).tobytes(), (N, N), "RGB"), (GRID_DISP_SIZE, GRID_DISP_SIZE))
        surfDiff = pygame.transform.scale(pygame.image.frombuffer(get_diff_colors(signed_diff).tobytes(), (N, N), "RGB"), (GRID_DISP_SIZE, GRID_DISP_SIZE))

        surfA.blit(dark_overlay, (0, 0))
        surfB.blit(dark_overlay, (0, 0))
        surfDiff.blit(light_overlay, (0, 0))

        screen.blit(surfA, (LEFT_X_A, TOP_Y))
        screen.blit(surfB, (LEFT_X_B, TOP_Y))
        screen.blit(surfDiff, (LEFT_X_DIFF, TOP_Y))

        screen.blit(font.render("Grid A (1.00)", True, (200, 200, 200)), (LEFT_X_A, TOP_Y - 22))
        screen.blit(font.render("Grid B (1.01)", True, (200, 200, 200)), (LEFT_X_B, TOP_Y - 22))
        screen.blit(font.render("Difference A - B", True, (255, 180, 180)), (LEFT_X_DIFF, TOP_Y - 22))

        win_dim = 2 * window_radii[win_idx] + 1
        max_win_cells = win_dim * win_dim
        cand_info = f"{cand_idx + 1}/{len(found_candidates)}" if found_candidates else "0/0"
        banner = big_font.render(
            f"[TURBO SAT] k:{current_k}/{max_win_cells}([Up/Dn]) Win:{win_dim}x{win_dim}([W]) | [A]:AutoMinK [B]:SearchK [N]:Next({cand_info}) [Space]:Run",
            True, (0, 255, 180)
        )
        screen.blit(banner, (LEFT_X_A, 12))

        sub_info = font.render(
            f"Gen:{generation} | min(A)={np.min(gridA):.5f} | {current_sat_info[:95]}",
            True, (220, 220, 220)
        )
        screen.blit(sub_info, (LEFT_X_A, TOP_Y + GRID_DISP_SIZE + 8))

        pygame.draw.rect(screen, (10, 10, 15), (GRAPH_X, GRAPH_Y, GRAPH_W, GRAPH_H))
        pygame.draw.rect(screen, (80, 80, 100), (GRAPH_X, GRAPH_Y, GRAPH_W, GRAPH_H), 1)

        min_log, max_log = -6.0, 4.0
        for p in range(int(min_log), int(max_log) + 1):
            y_norm = (p - min_log) / (max_log - min_log)
            gy = GRAPH_Y + GRAPH_H - int(y_norm * GRAPH_H)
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

        pygame.display.flip()
        clock.tick(FPS_LIMIT)

    pygame.quit()


if __name__ == "__main__":
    main()