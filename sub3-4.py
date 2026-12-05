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
    青 ➔ アズール ➔ 水色 ➔ 黄色 ➔ 橙 ➔ 赤 へ滑らかに補間変化させる
    """
    # 値が0.0未満や1.0より大きくならないよう安全にクリップ
    val = max(0.0, min(1.0, float(cell_val)))

    # 6つの基準色の間を5つの区間（幅0.2）に等分して手動ブレンド
    if val > 0.8:  # 橙から赤への補間 (0.8 〜 1.0)
        t = (val - 0.8) / 0.2
        # 橙 (255, 128, 0) ➔ 赤 (255, 0, 0)
        return (255, int(128 * (1 - t)), 0)

    elif val > 0.6:  # 黄色から橙への補間 (0.6 〜 0.8)
        t = (val - 0.6) / 0.2
        # 黄色 (255, 255, 0) ➔ 橙 (255, 128, 0)
        return (255, int(255 - 127 * t), 0)

    elif val > 0.4:  # 水色から黄色への補間 (0.4 〜 0.6)
        t = (val - 0.4) / 0.2
        # 水色 (0, 255, 255) ➔ 黄色 (255, 255, 0)
        return (int(255 * t), 255, int(255 * (1 - t)))

    elif val > 0.2:  # アズールから水色への補間 (0.2 〜 0.4)
        t = (val - 0.2) / 0.2
        # アズール (0, 128, 255) ➔ 水色 (0, 255, 255)
        return (0, int(128 + 127 * t), 255)

    else:  # 青からアズールへの補間 (0.0 〜 0.2)
        t = val / 0.2
        # 青 (0, 0, 255) ➔ アズール (0, 128, 255)
        return (0, int(128 * t), 255)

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
    pygame.display.set_caption("Chaos Life Game 8x8 - Blue to Red (6 Colors)")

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

    # 操作説明をコンソールに表示
    print("-" * 50)
    print("【操作方法】")
    print("・マウス左クリック : セルを赤く塗る (1.0)")
    print("・マウス右クリック : セルを青（消灯）にする (0.0)")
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
                    grid[grid_i, grid_j] = 0.0  # 右クリックで青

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

        if not is_paused:
            grid = update_logic(grid)

        clock.tick(20)

    pygame.quit()

if __name__ == "__main__":
    main()