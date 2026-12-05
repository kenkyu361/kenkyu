import random
import time

l = list(range(100000))
random.shuffle(l)

def qsort(l):
  if len(l) <= 1:
    return l
  pivot = l[int(len(l)/2)]
  return qsort ([ i for i in l if i < pivot]) + [pivot] + qsort([ i for i in l if i> pivot]) 

def ssort(l):
  s = []
  for i in range(len(l)):
    m = min(l)
    l.remove(m)
    s.append(m)
  return s



now = time.perf_counter()
qsort(l) 
print(time.perf_counter() - now)

now = time.perf_counter()
ssort(l)
print(time.perf_counter() - now)