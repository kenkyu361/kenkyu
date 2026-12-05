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
    """
    数値（0.0 〜 1.0）に応じて、手動の if-elif 分岐で
    紫 ➔ 藍 ➔ 青 ➔ 緑 ➔ 黄 ➔ 橙 ➔ 赤 へ滑らかに補間変化させる
    """
    # 値が0.0未満や1.0より大きくならないよう安全にクリップ
    val = max(0.0, min(1.0, float(cell_val)))

    # 7つの色を6つの区間に分けて手動でブレンドする
    if val > 0.833:  # 橙から赤への補間 (0.833 〜 1.0)
        t = (val - 0.833) / 0.167
        # 橙 (255, 127, 0) ➔ 赤 (255, 0, 0)
        return (255, int(127 * (1 - t)), 0)

    elif val > 0.667:  # 黄から橙への補間 (0.667 〜 0.833)
        t = (val - 0.667) / 0.166
        # 黄 (255, 255, 0) ➔ 橙 (255, 127, 0)
        return (255, int(255 - 128 * t), 0)

    elif val > 0.500:  # 緑から黄への補間 (0.500 〜 0.667)
        t = (val - 0.500) / 0.167
        # 緑 (0, 255, 0) ➔ 黄 (255, 255, 0)
        return (int(255 * t), 255, 0)

    elif val > 0.333:  # 青から緑への補間 (0.333 〜 0.500)
        t = (val - 0.333) / 0.167
        # 青 (0, 0, 255) ➔ 緑 (0, 255, 0)
        return (0, int(255 * t), int(255 * (1 - t)))

    elif val > 0.167:  # 藍から青への補間 (0.167 〜 0.333)
        t = (val - 0.167) / 0.166
        # 藍 (75, 0, 130) ➔ 青 (0, 0, 255)
        return (int(75 * (1 - t)), 0, int(130 + 125 * t))

    else:  # 紫から藍への補間 (0.0 〜 0.167)
        t = val / 0.167
        # 紫 (148, 0, 211) ➔ 藍 (75, 0, 130)
        return (int(148 - 73 * t), 0, int(211 - 81 * t))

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
    # Replitのダミーオーディオドライバ設定（音声エラー回避）
    os.environ['SDL_AUDIODRIVER'] = 'dummy'

    pygame.init()

    screen_size = N * CELL_SIZE
    screen = pygame.display.set_mode((screen_size, screen_size))
    pygame.display.set_caption("Chaos Life Game 8x8 - 7 Colors (if-elif)")

    clock = pygame.time.Clock()

    # 初期状態モード（3: 手動配置スタート）
    MODE = 3  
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

    print("-" * 50)
    print("【操作方法】")
    print("・マウス左クリック : セルを赤く塗る (1.0)")
    print("・マウス右クリック : セルを紫（消灯）にする (0.0)")
    print("・スペースキー     : 一時停止 / 再開")
    print("・C キー           : 全セルをクリアして一時停止")
    print("-" * 50)

    running = True
    while running:
        # --- イベント処理 ---
        for event in pygame.event.get():
            if event.type == pygame.QUIT:
                running = False

            if event.type == pygame.KEYDOWN:
                if event.key == pygame.K_SPACE:
                    is_paused = not is_paused
                if event.key == pygame.K_c:
                    grid = np.zeros((N, N))
                    is_paused = True
                    print("盤面をクリアしました（一時停止中）")

        # --- マウス入力の処理 ---
        mouse_buttons = pygame.mouse.get_pressed()
        if mouse_buttons[0] or mouse_buttons[2]:
            mouse_x, mouse_y = pygame.mouse.get_pos()
            grid_j = mouse_x // CELL_SIZE
            grid_i = mouse_y // CELL_SIZE
            if 0 <= grid_i < N and 0 <= grid_j < N:
                if mouse_buttons[0]:
                    grid[grid_i, grid_j] = 1.0  # 左クリックで赤
                elif mouse_buttons[2]:
                    grid[grid_i, grid_j] = 0.0  # 右クリックで紫

        # --- 描画処理 ---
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

        # 盤面のロジック更新
        if not is_paused:
            grid = update_logic(grid)

        clock.tick(20)

    pygame.quit()

if __name__ == "__main__":
    main()