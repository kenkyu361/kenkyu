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
    【エネルギー範囲 0.01 〜 2.55 対応：256色シームレスグラデーション】
    0.0 の時は完全な白。
    0.01 から 2.55 に向かうにつれて、256段階（インデックス1〜255）の
    シームレスな虹色グラデーションに変化します。
    """
    val = float(cell_val)

    # エネルギーが 0.0（またはそれ以下）の時は「白」を維持
    if val <= 0.00:
        return (255, 255, 255)

    # 0.01〜2.55 の値を 100倍 して、1〜255 の整数インデックスに変換
    idx = int(max(1, min(255, round(val * 100.0))))

    # 3分割したRGBレインボー軌道で256色（1〜255）を動的生成
    if idx < 85:
        # 赤 から 黄 (緑成分が増える)
        r = 255
        g = int((idx / 85.0) * 255)
        b = 0
    elif idx < 170:
        # 黄 から 青 (赤成分が減り、青成分が増える)
        r = int(255 - ((idx - 85) / 85.0) * 255)
        g = 255
        b = int(((idx - 85) / 85.0) * 255)
    else:
        # 青 から 紫 (緑成分が減り、赤成分が少し戻って紫へ)
        r = int(((idx - 170) / 85.0) * 148)
        g = int(255 - ((idx - 170) / 85.0) * 255)
        b = 255

    return (max(0, min(255, r)), max(0, min(255, g)), max(0, min(255, b)))

def update_logic(grid, age_grid):
    """
    ライフゲーム＋熱拡散に加え、誕生後5世代は強制的に値を追加するルール
    最大値が 2.55 に拡張されたため、誕生時の強制アップ量を調整（+0.25）
    """
    new_grid = grid.copy()
    new_age_grid = age_grid.copy()

    for i in range(N):
        for j in range(N):
            current_val = grid[i, j]
            current_age = age_grid[i, j]

            # 誕生（0.5を超えた、またはエネルギー上限2.55に基づく閾値調整）している場合の世代カウント処理
            # 2.55スケールに合わせて、誕生の判定基準はそのまま（0.5超）維持します
            if current_val > 0.5:
                if current_age == 0:
                    current_age = 1
                else:
                    current_age += 1
            else:
                current_age = 0

            # 誕生して5世代目までは強制的にエネルギーを上昇（上限は 2.55）
            if 1 <= current_age <= 5:
                next_val = current_val + 0.25  # 2.55スケールに合わせて増加量を +0.25 に調整
                new_grid[i, j] = min(2.55, next_val)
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
                # 生存・誕生ルールに用いるtotal値の判定は変更せずそのまま
                target = 2.55 if SURVIVE_LOW <= total <= SURVIVE_HIGH else 0.0
            else:
                target = 2.55 if BIRTH_LOW <= total <= BIRTH_HIGH else 0.0

            # カオス変化と拡散（上限は 2.55 にクリップ）
            next_val = current_val + (target - current_val) * CHANGE_SPEED
            next_val += (neighbor_avg - current_val) * DIFFUSION_RATE

            new_grid[i, j] = np.clip(next_val, 0.0, 2.55)
            new_age_grid[i, j] = current_age

    return new_grid, new_age_grid

def main():
    # クラッシュ対策としてダミーオーディオの設定は残しつつ、安全に起動
    try:
        os.environ['SDL_AUDIODRIVER'] = 'dummy'
        pygame.init()
    except pygame.error:
        pygame.display.init()

    screen_size = N * CELL_SIZE
    screen = pygame.display.set_mode((screen_size, screen_size))
    pygame.display.set_caption("Chaos Life Game 8x8 - 2.55 Scale Fluid Mode")

    clock = pygame.time.Clock()

    grid = np.zeros((N, N))
    age_grid = np.zeros((N, N), dtype=int)
    is_paused = True

    print("-" * 50)
    print("【操作方法】")
    print("・マウス左ボタン（ドラッグ可） : エネルギーを注入 (最大値 2.55)")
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
                    grid[grid_i, grid_j] = 2.55  # 左クリックで最大値 2.55 を注入
                    age_grid[grid_i, grid_j] = 1
                elif mouse_buttons[2]:
                    grid[grid_i, grid_j] = 0.0   # 右クリックで 0.0 に消去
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
        clock.tick(30)

    pygame.quit()

if __name__ == "__main__":
    main()