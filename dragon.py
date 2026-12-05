# -*- coding: utf-8 -*-
import turtle as T
import sys, math

def dragoncurve(n, length, zig, zag):
    if n == 0:
        T.forward(length)
        return
    n -= 1
    length /= math.sqrt(2)
    zig(45)
    dragoncurve(n, length, T.right, T.left)
    zag(90)
    dragoncurve(n, length, T.left, T.right)
    zig(45)

if __name__ == "__main__":
    n = 0
    if len(sys.argv) >= 2:
        n = int(sys.argv[1])
    T.penup()
    T.setpos(-200, 0)
    T.pendown()
    dragoncurve(n, 400, T.right, T.left)
    T.done()
