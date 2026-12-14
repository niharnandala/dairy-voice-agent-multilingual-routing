# one shared stopwatch..every file adds its steps here, and loop.py prints them at the end
import time
from contextlib import contextmanager

steps = []      # [label, seconds, depth]
_depth = 0      # how deep we are, so inner steps print indented under their tool


@contextmanager
def timer(label):
    global _depth
    t = time.perf_counter()
    index = len(steps)
    steps.append([label, 0.0, _depth])   # i add it first so it prints above its inner steps
    _depth += 1
    try:
        yield
    finally:
        _depth -= 1
        steps[index][1] = time.perf_counter() - t


def add(label, seconds):
    # for when i measure something myself, like the ai call with its token count
    steps.append([label, seconds, _depth])
