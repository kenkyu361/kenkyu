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
    白 ➔ 紫 ➔ 藍 ➔ 青 ➔ 緑 ➔ 黄 ➔ 橙 ➔ 赤 へ滑らかに補間変化させる
    """
    val = max(0.0, min(1.0, float(cell_val)))

    if val > 0.857:  # 橙から赤への補間 (0.857 〜 1.0)
        t = (val - 0.857) / 0.143
        return (255, int(127 * (1 - t)), 0)

    elif val > 0.714:  # 黄から橙への補間 (0.714 〜 0.857)
        t = (val - 0.714) / 0.143
        return (255, int(255 - 128 * t), 0)

    elif val > 0.571:  # 緑から黄への補間 (0.571 〜 0.714)
        t = (val - 0.571) / 0.143
        return (int(255 * t), 255, 0)

    elif val > 0.429:  # 青から緑への補間 (0.429 〜 0.571)
        t = (val - 0.429) / 0.142
        return (0, int(255 * t), int(255 * (1 - t)))

    elif val > 0.286:  # 藍から青への補間 (0.286 〜 0.429)
        t = (val - 0.286) / 0.143
        return (int(75 * (1 - t)), 0, int(130 + 125 * t))

    elif val > 0.143:  # 紫から藍への補間 (0.143 〜 0.286)
        t = (val - 0.143) / 0.143
        return (int(148 - 73 * t), 0, int(211 - 81 * t))

    else:  # 白から紫への補間 (0.0 〜 0.143)
        t = val / 0.143
        r = int(255 - 107 * t)
        g = int(255 * (1 - t))
        b = int(255 - 44 * t)
        return (r, g, b)

def update_logic(grid):
    """連続変数のルールを適用して盤面を更新（誕生時に周囲の色をブレンドして引き継ぐ）"""
    new_grid = grid.copy()
    for i in range(N):
        for j in range(N):
            # 周囲8マスのセル値をリスト化（トーラス構造対応）
            neighbors = [
                grid[i, (j-1)%N], grid[i, (j+1)%N],
                grid[(i-1)%N, j], grid[(i+1)%N, j],
                grid[(i-1)%N, (j-1)%N], grid[(i-1)%N, (j+1)%N],
                grid[(i+1)%N, (j-1)%N], grid[(i+1)%N, (j+1)%N]
            ]

            total = sum(neighbors)
            current_val = grid[i, j]

            if current_val > 0.5:
                # 【生存判定】
                target = 1.0 if SURVIVE_LOW <= total <= SURVIVE_HIGH else 0.0
                next_val = current_val + (target - current_val) * CHANGE_SPEED
            else:
                # 【誕生判定】
                if BIRTH_LOW <= total <= BIRTH_HIGH:
                    # 周囲のセルのうち、エネルギーを持っている（値が0.1以上）セルの値を集める
                    active_neighbors = [v for v in neighbors if v > 0.1]

                    if active_neighbors:
                        # 周囲の平均値を誕生時のベース色（初期値）にする
                        birth_base = sum(active_neighbors) / len(active_neighbors)
                    else:
                        birth_base = 0.6 # 万が一誰もいなければ中庸な値（緑〜黄付近）

                    # 誕生した瞬間は、周囲の平均色からスタート（さらに少し強めに発色させるためtarget=1.0方向へ変化）
                    target = 1.0
                    next_val = birth_base + (target - birth_base) * CHANGE_SPEED
                else:
                    target = 0.0
                    next_val = current_val + (target - current_val) * CHANGE_SPEED

            new_grid[i, j] = np.clip(next_val, 0.0, 1.0)

    return new_grid

def main():
    os.environ['SDL_AUDIODRIVER'] = 'dummy'
    pygame.init()

    screen_size = N * CELL_SIZE
    screen = pygame.display.set_mode((screen_size, screen_size))
    pygame.display.set_caption("Chaos Life Game 8x8 - Color Inherit Mode")

    clock = pygame.time.Clock()

    # マウスで好きな色（数値）を配置して試せるよう、初期は一時停止スタート
    grid = np.zeros((N, N))
    is_paused = True

    print("-" * 50)
    print("【操作方法】")
    print("・マウス左クリック : セルを赤く塗る (1.0)")
    print("・マウスホイールクリック（真ん中）: セルを青く塗る (0.4)")
    print("・マウス右クリック : セルを白（消灯）にする (0.0)")
    print("・スペースキー     : 一時停止 / 再開")
    print("・C キー           : 全セルをクリアして一時停止")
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
                    is_paused = True
                    print("盤面をクリアしました（一時停止中）")

        # --- マウス入力の処理（色遺伝をテストしやすいよう青も塗れるように拡張） ---
        mouse_buttons = pygame.mouse.get_pressed()
        if mouse_buttons[0] or mouse_buttons[1] or mouse_buttons[2]:
            mouse_x, mouse_y = pygame.mouse.get_pos()
            grid_j = mouse_x // CELL_SIZE
            grid_i = mouse_y // CELL_SIZE
            if 0 <= grid_i < N and 0 <= grid_j < N:
                if mouse_buttons[0]:
                    grid[grid_i, grid_j] = 1.0  # 左クリックで赤
                elif mouse_buttons[1]:
                    grid[grid_i, grid_j] = 0.4  # ホイールクリックで青
                elif mouse_buttons[2]:
                    grid[grid_i, grid_j] = 0.0  # 右クリックで白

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