import numpy as np
import time
import os
import sys

try:
    import pygame
except ImportError:
    import subprocess
    subprocess.check_call([sys.executable, "-m", "pip", "install", "pygame"])
    import pygame

N = 8  # グリッドのサイズ（8×8）

# ==========================================
# 永続カオス・連続変数パラメータ
# ==========================================
BIRTH_LOW, BIRTH_HIGH = 2.5, 3.5
SURVIVE_LOW, SURVIVE_HIGH = 2.0, 3.0

CHANGE_SPEED = 0.04   # ライフゲームのルールによる変化速度
DIFFUSION_RATE = 0.25  # 周囲の色と混ざり合う強さ

CELL_SIZE = 50
BORDER_WIDTH = 2

def get_cell_color(cell_val):
    """
    【色彩表現の限界へ拡張！】
    0.0 の時は完全な白。
    0.0 を超えて 1.0 に向かう数値を、一切の段階（段差）なしで
    1677万色のRGBフルカラー空間へシームレスにマッピングします。
    """
    val = max(0.0, min(1.0, float(cell_val)))

    # エネルギーが 0 の時は「白」を維持
    if val <= 0.0:
        return (255, 255, 255)

    # 0.0より大きい浮動小数点をそのまま使って3分割の虹色軌道を計算 (限界無段階)
    # 3つのフェーズに均等に分配する (0.0 から 1.0)
    if val < 1.0 / 3.0:
        # フェーズ1: 赤(255,0,0) から 黄(255,255,0) へ
        t = val / (1.0 / 3.0)
        r = 255
        g = int(t * 255)
        b = 0
    elif val < 2.0 / 3.0:
        # フェーズ2: 黄(255,255,0) から 青(0,255,255を経由して0,0,255) へ
        t = (val - 1.0 / 3.0) / (1.0 / 3.0)
        r = int((1.0 - t) * 255)
        g = 255
        b = int(t * 255)
    else:
        # フェーズ3: 青(0,0,255) から 紫・マゼンタ(148,0,211) へ
        t = (val - 2.0 / 3.0) / (1.0 / 3.0)
        r = int(t * 148)
        g = int((1.0 - t) * 255)
        b = 255

    return (max(0, min(255, r)), max(0, min(255, g)), max(0, min(255, b)))

def update_logic(grid, age_grid):
    """ライフゲーム＋熱拡散に加え、『誕生後5世代は強制的に+0.1する』ルールを追加"""
    new_grid = grid.copy()
    new_age_grid = age_grid.copy()

    for i in range(N):
        for j in range(N):
            current_val = grid[i, j]
            current_age = age_grid[i, j]

            # 誕生（0.5を超えた）している場合の世代カウント処理
            if current_val > 0.5:
                if current_age == 0:
                    current_age = 1
                else:
                    current_age += 1
            else:
                current_age = 0

            # 誕生して5世代目までは問答無用で0.1アップ
            if 1 <= current_age <= 5:
                next_val = current_val + 0.1
                new_grid[i, j] = min(1.0, next_val)
                new_age_grid[i, j] = current_age
                continue

            # 6世代目以降、または未誕生のセルは通常のロジックを適用
            total = (
                grid[i, (j-1)%N] + grid[i, (j+1)%N] +
                grid[(i-1)%N, j] + grid[(i+1)%N, j] +
                grid[(i-1)%N, (j-1)%N] + grid[(i-1)%N, (j+1)%N] +
                grid[(i+1)%N, (j-1)%N] + grid[(i+1)%N, (j+1)%N]
            )
            neighbor_avg = total / 8.0

            if current_val > 0.5:
                target = 1.0 if SURVIVE_LOW <= total <= SURVIVE_HIGH else 0.0
            else:
                target = 1.0 if BIRTH_LOW <= total <= BIRTH_HIGH else 0.0

            next_val = current_val + (target - current_val) * CHANGE_SPEED
            next_val += (neighbor_avg - current_val) * DIFFUSION_RATE

            new_grid[i, j] = np.clip(next_val, 0.0, 1.0)
            new_age_grid[i, j] = current_age

    return new_grid, new_age_grid

def main():
    os.environ['SDL_AUDIODRIVER'] = 'dummy'
    pygame.init()

    screen_size = N * CELL_SIZE
    screen = pygame.display.set_mode((screen_size, screen_size))
    pygame.display.set_caption("Chaos Life Game 8x8 - Infinite Color Fluid Mode")

    clock = pygame.time.Clock()

    grid = np.zeros((N, N))
    age_grid = np.zeros((N, N), dtype=int)
    is_paused = True

    print("-" * 50)
    print("【操作方法】")
    print("・マウス左ボタン（ドラッグ可） : エネルギーを注入 (1.0)")
    print("・マウス右ボタン（ドラッグ可） : エネルギーを消去 (0.0)")
    print("・スペースキー                 : 一時停止 / 再開")
    print("・C キー                       : クリアして一時停止")
    print("-" * 50)

    running = True
    while running:
        for event in pygame.event.get():
            if event.type == pygame.QUIT:
                running = False
            if event.type == pygame.KEYDOWN:
                if event.key == pygame.K_SPACE:
                    is_paused = not is_paused
                if event.key == pygame.K_c:
                    grid = np.zeros((N, N))
                    age_grid = np.zeros((N, N), dtype=int)
                    is_paused = True
                    print("盤面をクリアしました")

        mouse_buttons = pygame.mouse.get_pressed()
        if mouse_buttons[0] or mouse_buttons[2]:
            mouse_x, mouse_y = pygame.mouse.get_pos()
            grid_j = mouse_x // CELL_SIZE
            grid_i = mouse_y // CELL_SIZE
            if 0 <= grid_i < N and 0 <= grid_j < N:
                if mouse_buttons[0]:
                    grid[grid_i, grid_j] = 1.0
                    age_grid[grid_i, grid_j] = 1
                elif mouse_buttons[2]:
                    grid[grid_i, grid_j] = 0.0
                    age_grid[grid_i, grid_j] = 0

        if not is_paused:
            grid, age_grid = update_logic(grid, age_grid)

        screen.fill((30, 30, 30))
        for i in range(N):
            for j in range(N):
                val = grid[i, j]
                color = get_cell_color(val)
                rect = pygame.Rect(j * CELL_SIZE, i * CELL_SIZE, CELL_SIZE, CELL_SIZE)
                pygame.draw.rect(screen, color, rect)
                if BORDER_WIDTH > 0:
                    pygame.draw.rect(screen, (50, 50, 50), rect, BORDER_WIDTH)

        pygame.display.flip()
        clock.tick(30)  # 滑らかな色の液体変化を最大効率で体感するため30FPSを維持

    pygame.quit()

if __name__ == "__main__":
    main()
