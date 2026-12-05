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
BIRTH_LOW, BIRTH_HIGH = 2.5, 3.5      # セルが誕生するために必要な、周囲 of 活性度合計の範囲
SURVIVE_LOW, SURVIVE_HIGH = 2.0, 3.5  # セルが生存するために必要な、周囲 of 活性度合計の範囲
CHANGE_SPEED = 0.00000000001          # 1世代ごとの変化の速さ（ご提示の超スロー設定）
# ==========================================

CELL_SIZE = 50   # 1マスのピクセルサイズ
BORDER_WIDTH = 2 # マス目の枠線の太さ

def get_cell_color(cell_val):
    """
    【修正】コンソール版の4段階の閾値（●, ○, ◦, 空白）と完全に連動し、
    マス目全体を「赤・橙・黄・白」で完全に塗りつぶすための色を返す関数。
    """
    if cell_val > 0.7:
        return (255, 0, 0)      # ① ● のマス ➔ 鮮やかな「赤」
    elif cell_val > 0.4:
        return (255, 128, 0)    # ② ○ のマス ➔ 鮮やかな「橙」
    elif cell_val > 0.1:
        return (255, 255, 0)    # ③ ◦ のマス ➔ 鮮やかな「黄」
    else:
        return (255, 255, 255)  # ④ 空白のマス ➔ ベースとなる「白」

def update_logic(grid):
    """連続変数のルールにベルヌーイ写像を施して永続的なカオスを作る関数"""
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

            # 変化量をプラス
            next_val = current_val + (target - current_val) * CHANGE_SPEED

            # ベルヌーイ写像（カオス化）
            next_val = (next_val * 2) % 1.0

            new_grid[i, j] = np.clip(next_val, 0.0, 1.0)

    return new_grid

def main():
    # Pygame（VNCグラフィック）の初期化
    pygame.init()

    screen_size = N * CELL_SIZE
    screen = pygame.display.set_mode((screen_size, screen_size), pygame.SHOWN)
    pygame.display.set_caption("Chaos Life Game 8x8 - Solid Color")

    grid = np.random.rand(N, N)
    clock = pygame.time.Clock()

    running = True
    while running:
        for event in pygame.event.get():
            if event.type == pygame.QUIT:
                running = False

        # 背景を塗りつぶし（枠線の土台となる暗い色）
        screen.fill((30, 30, 30))

        # 各マスを完全塗りつぶしで描写
        for i in range(N):
            for j in range(N):
                val = grid[i, j]
                color = get_cell_color(val) # 判定した4色のどれかを取得

                # 指定した色でマスの中を1ミリの隙間もなく100%満たす
                rect = pygame.Rect(j * CELL_SIZE, i * CELL_SIZE, CELL_SIZE, CELL_SIZE)
                pygame.draw.rect(screen, color, rect)

                # 枠線の描画（格子をハッキリさせる）
                if BORDER_WIDTH > 0:
                    pygame.draw.rect(screen, (50, 50, 50), rect, BORDER_WIDTH)

        pygame.display.flip()
        grid = update_logic(grid)
        clock.tick(10) # 速度調整

    pygame.quit()

if __name__ == "__main__":
    main()