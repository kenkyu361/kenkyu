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
SURVIVE_LOW, SURVIVE_HIGH = 2.0, 3.5
CHANGE_SPEED = 0.1
# ==========================================

CELL_SIZE = 50  
BORDER_WIDTH = 2 

def get_gradient_color(val):
    """
    0.0〜1.0の数値を、RGBの「赤 ➔ 橙 ➔ 黄 ➔ 白」グラデーションに変換する関数。
    """
    # 色の移り変わりを滑らかにするため、細かく定義した20段階のカラーパレット
    color_palette = [
        # ① 0.0付近：ベースとなる暗い赤から、鮮やかな赤へ
        (60, 0, 0), (90, 0, 0), (130, 0, 0), (170, 0, 0), (210, 0, 0), (255, 0, 0),
        # ② 活性化中：赤から温かみのある橙（オレンジ）へ
        (255, 45, 0), (255, 80, 0), (255, 115, 0), (255, 140, 0),
        # ③ 高エネルギー：橙から眩しい黄色へ
        (255, 175, 0), (255, 200, 0), (255, 220, 0), (255, 240, 0), (255, 255, 0),
        # ④ 1.0付近（最大活性）：黄から徐々に光り輝く白へ
        (255, 255, 80), (255, 255, 140), (255, 255, 190), (255, 255, 230), (255, 255, 255)
    ]
    max_idx = len(color_palette) - 1
    idx = int(val * max_idx)
    idx = max(0, min(idx, max_idx))
    return color_palette[idx]

def update_logic(grid):
    """カオスライフゲームの計算ロジック"""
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

            delta = (target - current_val) * CHANGE_SPEED
            next_val = (current_val + delta * 2) % 1.0
            new_grid[i, j] = np.clip(next_val, 0.0, 1.0)
    return new_grid

def main():
    # Pygameの初期化
    pygame.init()

    # 画面サイズの計算
    screen_size = N * CELL_SIZE

    # Replitの環境で画面を表示する設定
    screen = pygame.display.set_mode((screen_size, screen_size), pygame.SHOWN)
    pygame.display.set_caption("Chaos Life Game 8x8")

    grid = np.random.rand(N, N)
    clock = pygame.time.Clock()

    running = True
    while running:
        for event in pygame.event.get():
            if event.type == pygame.QUIT:
                running = False

        # 画面の土台を塗りつぶし（黒寄りの暗い赤グレー）
        screen.fill((20, 15, 15))

        for i in range(N):
            for j in range(N):
                val = grid[i, j]
                color = get_gradient_color(val)

                # 指定色でマスの中を完全に満たす
                rect = pygame.Rect(j * CELL_SIZE, i * CELL_SIZE, CELL_SIZE, CELL_SIZE)
                pygame.draw.rect(screen, color, rect)

                # 枠線を描画（BORDER_WIDTHが1以上のとき）
                if BORDER_WIDTH > 0:
                    # 枠線を暖色系の黒にして、新しいグラデーションに馴染ませます
                    pygame.draw.rect(screen, (35, 25, 25), rect, BORDER_WIDTH)

        pygame.display.flip()
        grid = update_logic(grid)
        clock.tick(10)

    pygame.quit()

if __name__ == "__main__":
    main()