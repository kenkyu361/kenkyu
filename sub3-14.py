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


def create_256_base_colors():
    """
    0.0〜1.0 の間を分ける『256個の基準色』リストを生成。
    赤・緑・青（RGB）を均等に移り変わらせることで、
    白 -> ピンク -> 赤 -> 黄 -> 緑 -> 水色 -> 青 -> 紫 へとつながる256色の目盛りを作ります。
    """
    colors = []
    # 256個の基準点を計算
    for i in range(256):
        # 0.0 〜 1.0 の正規化された位置
        p = i / 255.0

        # 0.0 は特別な「白」として配置
        if i == 0:
            colors.append((255, 255, 255))
            continue

        # 色相環に沿ってRGBの強度を決定 (0.0〜1.0 -> 6つのフェーズ)
        hue_pos = p * 5.0  # 5区間に分割

        if hue_pos < 1.0:      # 赤 -> 黄
            r, g, b = 255, int(255 * hue_pos), 0
        elif hue_pos < 2.0:    # 黄 -> 緑
            r, g, b = int(255 * (2.0 - hue_pos)), 255, 0
        elif hue_pos < 3.0:    # 緑 -> 水色
            r, g, b = 0, 255, int(255 * (hue_pos - 2.0))
        elif hue_pos < 4.0:    # 水色 -> 青
            r, g, b = 0, int(255 * (4.0 - hue_pos)), 255
        else:                 # 青 -> 紫/マゼンタ
            r, g, b = int(255 * (hue_pos - 4.0)), 0, 255

        colors.append((r, g, b))

    return colors


# 256色の「基準色リスト」を一度だけ作成（グローバルに保持）
BASE_256_COLORS = create_256_base_colors()


def get_cell_color(cell_val):
    """
    【256色の基準色による線形補間】
    256個の基準色の中から、cell_val の位置に応じた「手前の色(c1)」と「次の色(c2)」を特定し、
    その間(t)を正確にブレンド（線形補間）して最終的な色を決定します。
    """
    val = max(0.0, min(1.0, float(cell_val)))

    # 256色の基準色リスト
    colors = BASE_256_COLORS

    num_segments = len(colors) - 1  # 255区間
    scaled_val = val * num_segments
    idx = int(scaled_val)

    # 1.0 に到達した場合は最後の色を返す
    if idx >= num_segments:
        return colors[-1]

    # 手前の色と次の色の間での割合 (0.0 〜 1.0)
    t = scaled_val - idx

    # 手前の基準色(c1) と 次の基準色(c2)
    c1 = colors[idx]
    c2 = colors[idx + 1]

    # c1 と c2 を割合 t でブレンド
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
    pygame.display.set_caption("Chaos Life Game 8x8 - 256 Base Colors Linear Interpolation")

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