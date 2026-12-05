# -*- coding: utf-8 -*-
import turtle as T

#亀のペンの色(red)と塗りつぶし色(黄)を指定
T.color('red', 'yellow')
#塗りつぶし領域の開始
T.begin_fill()
while True:
    #亀が200前に進む
    T.forward(200)
    #亀が左に170度回転(引数はラジアン)
    T.left(170)
    #亀の位置の絶対値が1より小さくなったら止まる
    print(T.pos()) #追加する
    print(abs(T.pos()))
    if abs(T.pos()) < 1:
        break
#begin_fill()から初めて囲まれた領域を塗りつぶす
T.end_fill()
#亀の活動終了
T.done()
