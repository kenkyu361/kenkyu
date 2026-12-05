import numpy as np
import time
import os

N = 20  # グリッドのサイズ

# ==========================================
# ルールの設定 (B/S形式)
# B (Birth): 誕生に必要な隣人の数
# S (Survive): 生存に必要な隣人の数
# ==========================================
#B = [3]       # 標準ルール：3で誕生　
#S = [2, 3]    # 標準ルール：2か3で生存

# 他のルール例（コメントを外して試してみてください）
#B, S = [3], [1, 2, 3, 4, 5]    # 迷路 (Maze)
#B, S = [3, 6], [2, 3]          # ハイライフ (HighLife)
#B, S = [4, 5, 6, 7, 8], [2, 3, 4, 5] # 要塞 (Walled Cities)
# ==========================================

def random_grid(N):
    return np.random.choice([0, 1], size=(N, N))

def print_grid(grid):
    os.system('cls' if os.name == 'nt' else 'clear')
    for row in grid:
        # 見やすさのため、死細胞は全角スペース2つ分にしています
        print("".join(['■' if cell else '  ' for cell in row]))

def update(grid):
    new_grid = grid.copy()
    for i in range(N):
        for j in range(N):
            # 周囲8マスの合計を計算
            total = int((
                grid[i, (j-1)%N] + grid[i, (j+1)%N] +
                grid[(i-1)%N, j] + grid[(i+1)%N, j] +
                grid[(i-1)%N, (j-1)%N] + grid[(i-1)%N, (j+1)%N] +
                grid[(i+1)%N, (j-1)%N] + grid[(i+1)%N, (j+1)%N]
            ))

            # --- ルール判定部分 ---
            if grid[i, j] == 1:
                if total not in S:
                    new_grid[i, j] = 0  # 生存条件に合わなければ死亡
            else:
                if total in B:
                    new_grid[i, j] = 1  # 誕生条件に合えば誕生
    return new_grid

def main():
    grid = random_grid(N)
    try:
        while True:
            print_grid(grid)
            grid = update(grid)
            time.sleep(0.1)  # 少し速めに設定
    except KeyboardInterrupt:
        print("\nプログラムを終了します。")

if __name__ == "__main__":
    main()
    