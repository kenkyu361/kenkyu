import numpy as np #numpy を np という名前でインポート：配列（行列）計算をするため。
import time #matplotlib.pyplot を plt としてインポート：画像表示のため。
import os #matplotlib.animation をインポート：アニメーション機能を使うため。

N = 20 #グリッドのサイズを 20×20 に設定。


def random_grid(N):
    return np.random.choice([0, 1], size=(N, N)) #0か1（死または生）をランダムに選んで、N×N の配列を生成。ライフゲームの初期状態を作る関数。

def print_grid(grid):
    os.system('cls' if os.name == 'nt' else 'clear') # 画面クリア
    for row in grid:
        print("".join(['■' if cell else ' ' for cell in row])) #グリッドの各行を表示。cell が 1（生）なら ■ を、0（死）なら空白を表示する

def update(grid):
    new_grid = grid.copy() #()次の世代用に、現在の grid をコピー。元のグリッドを壊さずに新しい状態を構築する。
    for i in range(N):
        for j in range(N): #グリッド全体（20×20）を走査。
            total = int((
                grid[i, (j-1)%N] + grid[i, (j+1)%N] +
                grid[(i-1)%N, j] + grid[(i+1)%N, j] +
                grid[(i-1)%N, (j-1)%N] + grid[(i-1)%N, (j+1)%N] +
                grid[(i+1)%N, (j-1)%N] + grid[(i+1)%N, (j+1)%N]
            )) #周囲8セルの合計を計算。%N により「端のラップアラウンド（トーラス）」を実現。
            if grid[i, j] == 1:
                if total < 2 or total > 3:
                    new_grid[i, j] = 0 #セルが「生きている」場合：生存条件（2か3の隣人）を満たさないなら死亡（過疎または過密)

            else:
                if total == 3:
                    new_grid[i, j] = 1 #セルが「死んでいる」場合：隣人がちょうど3なら誕生。

            for _ in range(5):
                if grid[i, j] == 1:
                    new_grid[i, j] = 0


    return new_grid #次世代のグリッドを返す。

def main():
    grid = random_grid(N) #メイン関数で、まず初期グリッドをランダムに生成。
    while True: #ライフゲームのシミュレーションを 無限に繰り返す。
        print_grid(grid) #現在のグリッドをコンソールに描画（■と空白で可視化）。
        grid = update(grid) #次の世代の状態に更新。


        time.sleep(0.2) #0.2秒停止。アニメーションとして見やすくするため。



main() #メイン関数を実行して、プログラムをスタート。





