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
    【21色に限界拡張！】
    0.0〜1.0 の値を21段階の超極細グラデーションに変換。
    色の密度を上げることで、変化のステップがほぼ完全な無段階（シームレス）に見えるようになります。
    """
    val = max(0.0, min(1.0, float(cell_val)))

    # 21色の超高解像度パレット
    colors = [
        (255, 255, 255), # 0: 白 (0.0)
        (255, 182, 193), # 1: ライトピンク
        (255, 105, 180), # 2: ホットピンク
        (255, 0, 0),     # 3: 赤
        (255, 69, 0),    # 4: 赤橙 (オレンジレッド)
        (255, 140, 0),   # 5: 橙 (ダークオレンジ)
        (255, 215, 0),   # 6: 金色 / 深い黄
        (255, 255, 0),   # 7: 黄
        (173, 255, 47),  # 8: 黄緑 (グリーンイエロー)
        (0, 255, 0),     # 9: 緑
        (0, 128, 0),     # 10: 深緑
        (0, 250, 154),   # 11: ミント (ミディアムスプリンググリーン)
        (0, 255, 255),   # 12: ターコイズ (シアン)
        (0, 191, 255),   # 13: 空色 (ディープスカイブルー)
        (0, 0, 255),     # 14: 青
        (0, 0, 139),     # 15: 紺 (ダークブルー)
        (75, 0, 130),    # 16: インディゴ (藍)
        (102, 0, 153),   # 17: ぶどう色
        (199, 21, 133),  # 18: マゼンタ (ミディアムバイオレットレッド)
        (218, 112, 214), # 19: オーキッド
        (148, 0, 211)    # 20: 紫 (1.0)
    ]

    num_segments = len(colors) - 1
    scaled_val = val * num_segments
    idx = int(scaled_val)

    if idx >= num_segments:
        return colors[-1]

    t = scaled_val - idx
    c1 = colors[idx]
    c2 = colors[idx + 1]

    r = int(c1[0] + (c2[0] - c1[0]) * t)
    g = int(c1[1] + (c2[1] - c1[1]) * t)
    b = int(c1[2] + (c2[2] - c1[2]) * t)
    return (r, g, b)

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
    try:
        os.environ['SDL_AUDIODRIVER'] = 'dummy'
        pygame.init()
    except pygame.error:
        pygame.display.init()

    screen_size = N * CELL_SIZE
    screen = pygame.display.set_mode((screen_size, screen_size))
    pygame.display.set_caption("Chaos Life Game 8x8 - 21 Colors Smooth Mode")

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
        clock.tick(30)  # ゆっくりじっくり楽しむ速度

    pygame.quit()

if __name__ == "__main__":
    main()