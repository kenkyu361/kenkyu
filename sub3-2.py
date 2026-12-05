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
# 永続カオス・連続変数パラメータ（滑らかシミュレーション版）
# ==========================================
BIRTH_LOW, BIRTH_HIGH = 2.5, 3.5      # セルが誕生するために必要な、周囲 of 活性度合計の範囲
SURVIVE_LOW, SURVIVE_HIGH = 2.0, 3.5  # セルが生存するために必要な、周囲 of 活性度合計の範囲

# 【修正】変化を滑らかに目で追えるように、現実的なスピード（0.05）に調整
CHANGE_SPEED = 0.05                  
# ==========================================

CELL_SIZE = 50   # 1マスのピクセルサイズ
BORDER_WIDTH = 2 # マス目の枠線の太さ

def get_cell_color(cell_val):
    """
    【修正】4段階のパキッとした色分けをやめ、
    数値（0.0 〜 1.0）に応じて 白 ➔ 黄 ➔ 橙 ➔ 赤 へと滑らかに変化させる関数。
    """
    if cell_val > 0.6:
        # 0.6 〜 1.0：橙(255, 128, 0) から 赤(255, 0, 0) へ滑らかに変化
        t = (cell_val - 0.6) / 0.4
        return (255, int(128 * (1 - t)), 0)
    elif cell_val > 0.3:
        # 0.3 〜 0.6：黄(255, 255, 0) から 橙(255, 128, 0) へ滑らかに変化
        t = (cell_val - 0.3) / 0.3
        return (255, int(255 - 127 * t), 0)
    else:
        # 0.0 〜 0.3：白(255, 255, 255) から 黄(255, 255, 0) へ滑らかに変化
        t = cell_val / 0.3
        return (255, 255, int(255 * (1 - t)))

def update_logic(grid):
    """連続変数のルールを適用し、不連続なワープ（カオス破綻）を取り除いて滑らかにする関数"""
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
                if SURVIVE_LOW <= total <= SURVIVE_HIGH:
                    target = 1.0
                else:
                    target = 0.0
            else:
                if BIRTH_LOW <= total <= BIRTH_HIGH:
                    target = 1.0
                else:
                    target = 0.0

            # 現在の値から目標値（0.0 または 1.0）へ、CHANGE_SPEEDの歩幅で近づける
            next_val = current_val + (target - current_val) * CHANGE_SPEED

            # 【修正】数値を突如0付近にワープさせていた「ベルヌーイ写像（next_val * 2 % 1.0）」を削除。
            # これにより、数値の急激な「飛び（チカチカ）」が消滅します。

            # 0.0 〜 1.0 の範囲に安全に収める
            new_grid[i, j] = np.clip(next_val, 0.0, 1.0)

    return new_grid

def main():
    # Pygame（VNCグラフィック）の初期化
    pygame.init()

    screen_size = N * CELL_SIZE
    screen = pygame.display.set_mode((screen_size, screen_size), pygame.SHOWN)
    pygame.display.set_caption("Chaos Life Game 8x8 - Smooth Gradient")

    grid = np.random.rand(N, N)
    clock = pygame.time.Clock()

    running = True
    while running:
        for event in pygame.event.get():
            if event.type == pygame.QUIT:
                running = False

        # 背景を塗りつぶし（枠線の土台となる暗い色）
        screen.fill((30, 30, 30))

        # 各マスをグラデーション描写
        for i in range(N):
            for j in range(N):
                val = grid[i, j]
                color = get_cell_color(val) # 数値に応じた滑らかな色を取得

                # 計算された色でマスを描画
                rect = pygame.Rect(j * CELL_SIZE, i * CELL_SIZE, CELL_SIZE, CELL_SIZE)
                pygame.draw.rect(screen, color, rect)

                # 枠線の描画（格子をハッキリさせる）
                if BORDER_WIDTH > 0:
                    pygame.draw.rect(screen, (50, 50, 50), rect, BORDER_WIDTH)

        pygame.display.flip()
        grid = update_logic(grid)

        # 【調整】滑らかなアニメーションを見やすくするため、描画速度を1秒間に20回（20FPS）に向上
        clock.tick(20) 

    pygame.quit()

if __name__ == "__main__":
    main()