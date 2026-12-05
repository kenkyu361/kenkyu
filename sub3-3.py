import numpy as np
import time
import os
import sys

# Replit環境で確実にグラフィック画面（VNC）を出すためのライブラリ連携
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
BIRTH_LOW, BIRTH_HIGH = 2.5, 3.5      # セルが誕生するために必要な、周囲の活性度合計の範囲
SURVIVE_LOW, SURVIVE_HIGH = 2.0, 3.5  # セルが生存するために必要な、周囲の活性度合計の範囲
CHANGE_SPEED = 0.05                   # 変化のスピード

CELL_SIZE = 50   # 1マスのピクセルサイズ
BORDER_WIDTH = 2 # マス目の枠線の太さ

def get_cell_color(cell_val):
    """数値（0.0 〜 1.0）に応じて 白 ➔ 黄 ➔ 橙 ➔ 赤 へ変化"""
    if cell_val > 0.6:
        t = (cell_val - 0.6) / 0.4
        return (255, int(128 * (1 - t)), 0)
    elif cell_val > 0.3:
        t = (cell_val - 0.3) / 0.3
        return (255, int(255 - 127 * t), 0)
    else:
        t = cell_val / 0.3
        return (255, 255, int(255 * (1 - t)))

def update_logic(grid):
    """連続変数のルールを適用して盤面を更新"""
    new_grid = grid.copy()
    for i in range(N):
        for j in range(N):
            total = (
                grid[i, (j-1)%N] + grid[i, (j+1)%N] +
                grid[(i-1)%N, j] + grid[(i+1)%N, j] +
                grid[(i-1)%N, (j-1)%N] + grid[(i-1)%N, (j+1)%N] +
                grid[(i+1)%N, (j-1)%N] + grid[(i+1)%N, (j+1)%N]
            )

            current_val = grid[i, j]

            if current_val > 0.5:
                target = 1.0 if SURVIVE_LOW <= total <= SURVIVE_HIGH else 0.0
            else:
                target = 1.0 if BIRTH_LOW <= total <= BIRTH_HIGH else 0.0

            next_val = current_val + (target - current_val) * CHANGE_SPEED
            new_grid[i, j] = np.clip(next_val, 0.0, 1.0)

    return new_grid

def main():
    pygame.init()

    screen_size = N * CELL_SIZE
    screen = pygame.display.set_mode((screen_size, screen_size), pygame.SHOWN)
    pygame.display.set_caption("Chaos Life Game 8x8 - Smooth Gradient")

    clock = pygame.time.Clock()

    # ==========================================================
    # 初期状態モード設定 (1: ランダム / 2: 中央塊 / 3: 手動配置)
    # ==========================================================
    MODE = 3  # 最初から自由に描けるモード

    if MODE == 1:
        grid = np.random.rand(N, N)
        is_paused = False
    elif MODE == 2:
        grid = np.zeros((N, N))
        grid[3:5, 3:5] = 1.0
        is_paused = False
    elif MODE == 3:
        grid = np.zeros((N, N))
        is_paused = True

    # 操作説明をコンソールに表示
    print("-" * 50)
    print("【操作方法】")
    print("・マウス左クリック : セルを赤く塗る (1.0)")
    print("・マウス右クリック : セルを白く消す (0.0) ★追加")
    print("・スペースキー     : 一時停止 / 再開")
    print("・C キー           : 全セルをクリアして一時停止")
    print("-" * 50)

    running = True
    while running:
        for event in pygame.event.get():
            if event.type == pygame.QUIT:
                running = False

            if event.type == pygame.KEYDOWN:
                # スペースキー：一時停止 / 再開
                if event.key == pygame.K_SPACE:
                    is_paused = not is_paused

                # Cキー：画面をクリア
                if event.key == pygame.K_c:
                    grid = np.zeros((N, N))  # すべての数値を 0.0 にリセット
                    is_paused = True         # 一時停止
                    print("盤面をクリアしました（一時停止中）")

        # --- マウス入力の処理 ---
        mouse_buttons = pygame.mouse.get_pressed()

        # 左クリック（[0]）なら赤（1.0）にする
        if mouse_buttons[0]:
            mouse_x, mouse_y = pygame.mouse.get_pos()
            grid_j = mouse_x // CELL_SIZE
            grid_i = mouse_y // CELL_SIZE
            if 0 <= grid_i < N and 0 <= grid_j < N:
                grid[grid_i, grid_j] = 1.0

        # 【追加】右クリック（[2]）なら白（0.0）にする
        if mouse_buttons[2]:
            mouse_x, mouse_y = pygame.mouse.get_pos()
            grid_j = mouse_x // CELL_SIZE
            grid_i = mouse_y // CELL_SIZE
            if 0 <= grid_i < N and 0 <= grid_j < N:
                grid[grid_i, grid_j] = 0.0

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

        if not is_paused:
            grid = update_logic(grid)

        clock.tick(20)

    pygame.quit()

if __name__ == "__main__":
    main()