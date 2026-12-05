import numpy as np  # 配列（行列）計算を効率的に行うためのNumPyライブラリをインポート
import time         # 画面の更新間隔（一時停止）を制御するためのtimeライブラリをインポート
import os           # 画面クリアなどのOS依存のコマンドを実行するためのosライブラリをインポート

N = 8  # シミュレーションを行う正方形グリッドのサイズを 8×8 に設定

# ==========================================
# 永続カオス・連続変数パラメータ
# ==========================================
BIRTH_LOW, BIRTH_HIGH = 2.5, 3.5      # セルが誕生するために必要な、周囲の活性度合計の範囲
SURVIVE_LOW, SURVIVE_HIGH = 2.0, 3.5  # セルが生存するために必要な、周囲の活性度合計の範囲
CHANGE_SPEED = 0.1                    # 1世代ごとの変化の速さ（スローモーション設定）
# ==========================================

RESET = "\033[0m"  # 色設定をリセットするコード

def random_grid(N):
    """初期状態として、0.0から1.0の間のランダムな小数の要素を持つ8×8の配列を生成する関数"""
    return np.random.rand(N, N)

def get_gradient_color(val):
    """0.0〜1.0の数値を、256色パレットの紺・青グラデーションの背景色コードに変換する関数"""
    color_palette = [
        18, 19,                   # 0.0付近（深い紺色・ベースカラー）
        20, 21,                   # 紺から少し明るい青へ
        27, 33, 39, 45,           # 鮮やかな青から水色へ
        51, 87, 123, 159,         # 明るいシアン（水色）
        195, 213, 231             # 白に近い青から完全な白へ
    ]

    max_idx = len(color_palette) - 1
    idx = int(val * max_idx)
    idx = max(0, min(idx, max_idx))

    color_code = color_palette[idx]
    return f"\033[48;5;{color_code}m"

def print_grid(grid):
    """縦横の隙間を完全に埋め尽くして、美しいタイル状のマス目にする関数"""
    os.system('cls' if os.name == 'nt' else 'clear')  # 画面消去

    # 縦横の隙間をなくすための特殊な太線パーツ
    # ━ (太い横線), ┃ (太い縦線), ╋ (交差点)
    row_divider = "╋" + "━━━━╋" * N  

    for row in grid:
        print(row_divider)  # 上の太枠線を描画

        line = ["┃"]  # 左端の太縦線
        for cell in row:
            bg_color = get_gradient_color(cell)

            # 【重要】中身を半角スペースではなく、完全塗りつぶし文字「█」を2つ並べ、
            # さらに背景色（bg_color）と文字色（\033[38;5;...）の両方を同じ色にします。
            # これにより、文字の上下左右にある隙間（フォントの行間）が自身のカラーで完全に上書きされます。
            color_num = bg_color.split(';')[-1][:-1]  # カラーコードから番号を抽出
            text_color = f"\033[38;5;{color_num}m"

            line.append(f"{bg_color}{text_color}████{RESET}┃")

        print("".join(line))

    print(row_divider)  # 最下部の太枠線を描画

def update(grid):
    """チェンジスピードを落とし、スローモーションで永続的なカオスを計算する関数"""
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
    """プログラムのメイン処理を制御する関数"""
    grid = random_grid(N)
    try:
        while True:
            print_grid(grid)
            grid = update(grid)
            time.sleep(0.1)
    except KeyboardInterrupt:
        print("\nプログラムを終了します。")

if __name__ == "__main__":
    main()