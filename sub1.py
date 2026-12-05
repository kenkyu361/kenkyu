import numpy as np
import time
import os

N = 20 # グリッドのサイズ

def random_grid(N):
    return np.random.choice([0, 1], size=(N, N))

def print_grid(grid):
    os.system('cls' if os.name == 'nt' else 'clear')
    for row in grid:
        print("".join(['■' if cell else '  ' for cell in row]))

def update(grid):
    new_grid = grid.copy()
    for i in range(N):
        for j in range(N):
            # 周囲8マスの合計を計算（トーラス構造：端がつながっている）
            total = int((
                grid[i, (j-1)%N] + grid[i, (j+1)%N] +
                grid[(i-1)%N, j] + grid[(i+1)%N, j] +
                grid[(i-1)%N, (j-1)%N] + grid[(i-1)%N, (j+1)%N] +
                grid[(i+1)%N, (j-1)%N] + grid[(i+1)%N, (j+1)%N]
            ))

            # ライフゲームの基本ルール
            if grid[i, j] == 1:
                if total < 2 or total > 3:
                    new_grid[i, j] = 0  # 過疎または過密で死亡
            else:
                if total == 3:
                    new_grid[i, j] = 1  # 誕生
    return new_grid

def main():
    grid = random_grid(N)
    try:
        while True:
            print_grid(grid)
            grid = update(grid)
            time.sleep(0.2)
    except KeyboardInterrupt:
        print("終了します。")

if __name__ == "__main__":
    main()