# -*- coding: utf-8 -*-
import turtle as T
import sys

def kochcurve(n, length):
    if n == 0:
        T.forward(length)
        return
    n -= 1
    length /= 3.0
    kochcurve(n, length)
    T.left(60)
    kochcurve(n, length)
    T.right(120)
    kochcurve(n, length)
    T.left(60)
    kochcurve(n, length)

if __name__ == "__main__":
    n = 0
    if len(sys.argv) >= 2:
        n = int(sys.argv[1])
    # 亀のペンを上げる
    T.penup()
    # 亀の位置を x=-200, y=0に設定
    # (ペンは上がっているのでこの移動は描かれない)
    T.setpos(-200, 0)
    # ペンを下げる(ここから亀の移動が描かれる)
    T.pendown()
    # Koch曲線を描く(kochcurveは再帰関数)
    for _ in range(3):
        kochcurve(n, 400)
        T.right(120)
    T.done()
