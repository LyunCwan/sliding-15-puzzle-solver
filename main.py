"""Exact 15-puzzle solver: bucket A* (deepest first inside each f bucket)
guided by six readings of additive pattern databases, with a Manhattan
IDA* shortcut for files whose boards are all near the goal.

Three partitions of the tiles into groups of five are used,
(1,5,6,9,13)/(2,3,4,7,8)/(10,11,12,14,15),
(1,2,5,6,9)/(3,4,7,8,12)/(10,11,13,14,15) and
(1,2,5,9,10)/(3,4,6,7,8)/(11,12,13,14,15), each read both as-is and
transposed (the transpose of the board with tiles relabelled so the goal
maps to itself).  For one group, table.txt holds, indexed by the five
tiles' cells p1+16*p2+256*p3+4096*p4+65536*p5, the residual
(pattern-database value - group Manhattan sum) // 2 minimised over the
blank's cell.  A reading's bound is Manhattan total + 2 * (sum of its
three residuals): minimising over the blank can only lower each group's
exact pattern-database value, the three groups are disjoint so their
values add without double-counting a move, and the transposed reading
is the same argument on the transposed board.  Hence every reading, and
their maximum, never overshoots the true number of moves.

The search expands boards in increasing f = moves made + bound (a child
whose f drops below the current bucket, possible because the
blank-minimised bound is not consistent, sends the scan back to that
bucket), deepest first within an f bucket, and never expands a board
reached in more moves than a previous visit.  The solved board is
therefore first opened with the fewest possible moves: any shorter
solution would have a board on it with f below that count, which would
have been expanded, and would have produced the solved board with the
shorter count, first.  Each printed number is proven fewest.

When every board of a file has Manhattan distance at most 22, the file
is first tried with plain Manhattan IDA* under a node cap, which needs
no tables at all; if the cap is hit, the tables are loaded and the
remaining boards go through the A* above.  IDA* with the admissible
Manhattan bound is exact by the usual threshold argument.

Tables are zlib-compressed and base64-encoded text, unpacked once a run
and only when a file actually needs them.
"""

import binascii
import os
import sys
import zlib

sys.setrecursionlimit(10000)

PARTS = (((1, 5, 6, 9, 13), (2, 3, 4, 7, 8), (10, 11, 12, 14, 15)),
         ((1, 2, 5, 6, 9), (3, 4, 7, 8, 12), (10, 11, 13, 14, 15)),
         ((1, 2, 5, 9, 10), (3, 4, 6, 7, 8), (11, 12, 13, 14, 15)))
GOAL = sum(t << (4 * i) for i, t in enumerate(list(range(1, 16)) + [0]))
TR = [(p % 4) * 4 + p // 4 for p in range(16)]  # transposed cell
ORIG = [0] * 16  # tile whose transposed label is the index
for _t in range(1, 16):
    ORIG[TR[_t - 1] + 1] = _t
MD = [[0] * 16 for _ in range(16)]
for _t in range(1, 16):
    for _p in range(16):
        MD[_t][_p] = abs(_p // 4 - (_t - 1) // 4) + abs(_p % 4 - (_t - 1) % 4)
ADJ = []
for _b in range(16):
    _r, _c = _b // 4, _b % 4
    ADJ.append(tuple(_nb for _nb in (_b - 4, _b + 4, _b - 1, _b + 1)
                     if 0 <= _nb < 16
                     and abs(_nb // 4 - _r) + abs(_nb % 4 - _c) == 1))

# Buckets indexed by f * 96 + g; reused across boards of a file.
# Answers here need at most 60 moves, so f and g stay well inside this.
BUCKETS = [[] for _ in range(192 * 96)]
MAXG = [-1] * 192
SEEN = bytearray(192 * 96)
MOVES = None  # MOVES[blank] = ((nb, 4*nb, move_row), ...)
TABS = None


def load_tables():
    """Unpack the nine group tables and build per-move update rows.

    A move row for (blank, nb, tile) is a flat tuple
    (dmanh, tab, didx, dpack, s20, ...) with one group of four per
    reading: the table of the group the tile belongs to in that
    reading, the change to that group's table index, the change to the
    reading's packed index (three 20-bit group indices in one int) and
    the shift of that group inside the packed index.  Only the moved
    tile's group changes in each reading, because the tables do not
    depend on the blank's cell.
    """
    global MOVES, TABS
    path = os.path.join(os.path.dirname(os.path.abspath(__file__)),
                        "table.txt")
    with open(path, "rb") as fh:
        lines = fh.read().split()
    tabs = [zlib.decompress(binascii.a2b_base64(line)) for line in lines]
    # info[tile][reading] = (table, index shift of tile in its group,
    #                       shift of the group in the packed index)
    info = [[None] * 6 for _ in range(16)]
    for part_i, part in enumerate(PARTS):
        for tr in (0, 1):
            reading = 2 * part_i + tr
            for gi, group in enumerate(part):
                for i, tt in enumerate(group):
                    tile = ORIG[tt] if tr else tt
                    info[tile][reading] = (tabs[3 * part_i + gi], 4 * i,
                                           20 * gi)
    info[0] = [(tabs[0], 0, 0)] * 6
    moves = []
    for blank in range(16):
        entries = []
        for nb in ADJ[blank]:
            row = []
            d_id = blank - nb
            d_tr = TR[blank] - TR[nb]
            for tile in range(16):
                vals = [MD[tile][blank] - MD[tile][nb]]
                for reading in range(6):
                    tab, sh, s20 = info[tile][reading]
                    didx = (d_tr if reading % 2 else d_id) << sh
                    vals += [tab, didx, didx << s20, s20]
                row.append(tuple(vals))
            entries.append((nb, 4 * nb, row))
        moves.append(tuple(entries))
    MOVES = moves
    TABS = tabs


def solve(board):
    pos = [0] * 16
    state = 0
    manh = 0
    for i, t in enumerate(board):
        pos[t] = i
        state |= t << (4 * i)
        if t:
            manh += MD[t][i]
    hs = []
    packs = []
    for part_i, part in enumerate(PARTS):
        for tr in (0, 1):
            s = 0
            pack = 0
            for gi, group in enumerate(part):
                v = 0
                if tr:
                    for i, tt in enumerate(group):
                        v += TR[pos[ORIG[tt]]] << (4 * i)
                else:
                    for i, tt in enumerate(group):
                        v += pos[tt] << (4 * i)
                s += TABS[3 * part_i + gi][v]
                pack |= v << (20 * gi)
            hs.append(manh + 2 * s)
            packs.append(pack)
    h0, h1, h2, h3, h4, h5 = hs
    p0, p1, p2, p3, p4, p5 = packs
    h = h0
    if h1 > h:
        h = h1
    if h2 > h:
        h = h2
    if h3 > h:
        h = h3
    if h4 > h:
        h = h4
    if h5 > h:
        h = h5
    buckets = BUCKETS
    maxg = MAXG
    seen = SEEN
    touched = []
    idx = h * 96
    buckets[idx].append((state, pos[0], -1, h0, h1, h2, h3, h4, h5,
                         p0, p1, p2, p3, p4, p5))
    seen[idx] = 1
    touched.append(idx)
    maxg[h] = 0
    best = {state: 0}
    best_get = best.get
    moves = MOVES
    f = h
    answer = None
    while f < 192:
        if maxg[f] < 0:
            f += 1
            continue
        base = f * 96
        while maxg[f] >= 0 and not buckets[base + maxg[f]]:
            maxg[f] -= 1
        if maxg[f] < 0:
            continue
        (state, blank, prev, h0, h1, h2, h3, h4, h5,
         p0, p1, p2, p3, p4, p5) = buckets[base + maxg[f]].pop()
        h = h0
        if h1 > h:
            h = h1
        if h2 > h:
            h = h2
        if h3 > h:
            h = h3
        if h4 > h:
            h = h4
        if h5 > h:
            h = h5
        g = f - h
        if best_get(state, 999) < g:
            continue
        if state == GOAL:
            answer = g
            break
        ng = g + 1
        bshift = 4 * blank
        for nb, nshift, mrow in moves[blank]:
            if nb == prev:
                continue
            tile = (state >> nshift) & 15
            ns = state ^ (tile << nshift) ^ (tile << bshift)
            if best_get(ns, 999) <= ng:
                continue
            (dmanh, t0, di0, dp0, s200, t1, di1, dp1, s201,
             t2, di2, dp2, s202, t3, di3, dp3, s203,
             t4, di4, dp4, s204, t5, di5, dp5, s205) = mrow[tile]
            o = (p0 >> s200) & 0xFFFFF
            nh0 = h0 + dmanh + ((t0[o + di0] - t0[o]) << 1)
            np0 = p0 + dp0
            o = (p1 >> s201) & 0xFFFFF
            nh1 = h1 + dmanh + ((t1[o + di1] - t1[o]) << 1)
            np1 = p1 + dp1
            o = (p2 >> s202) & 0xFFFFF
            nh2 = h2 + dmanh + ((t2[o + di2] - t2[o]) << 1)
            np2 = p2 + dp2
            o = (p3 >> s203) & 0xFFFFF
            nh3 = h3 + dmanh + ((t3[o + di3] - t3[o]) << 1)
            np3 = p3 + dp3
            o = (p4 >> s204) & 0xFFFFF
            nh4 = h4 + dmanh + ((t4[o + di4] - t4[o]) << 1)
            np4 = p4 + dp4
            o = (p5 >> s205) & 0xFFFFF
            nh5 = h5 + dmanh + ((t5[o + di5] - t5[o]) << 1)
            np5 = p5 + dp5
            nh = nh0
            if nh1 > nh:
                nh = nh1
            if nh2 > nh:
                nh = nh2
            if nh3 > nh:
                nh = nh3
            if nh4 > nh:
                nh = nh4
            if nh5 > nh:
                nh = nh5
            bf2 = ng + nh
            best[ns] = ng
            idx = bf2 * 96 + ng
            if not seen[idx]:
                seen[idx] = 1
                touched.append(idx)
            buckets[idx].append((ns, nb, blank, nh0, nh1, nh2, nh3,
                                 nh4, nh5, np0, np1, np2, np3, np4, np5))
            if ng > maxg[bf2]:
                maxg[bf2] = ng
            if bf2 < f:
                f = bf2
    for idx in touched:
        buckets[idx].clear()
        seen[idx] = 0
    for ff in range(192):
        maxg[ff] = -1
    return answer


def solve_easy(board, manh, cap=30000):
    """Manhattan IDA* under a node cap; None if the cap is hit."""
    state = 0
    blank = 0
    for i, t in enumerate(board):
        state |= t << (4 * i)
        if not t:
            blank = i
    bound = manh
    nodes = [0]
    while True:
        next_bound = [999]
        found = [None]

        def dfs(state, blank, prev, g, manh):
            nodes[0] += 1
            if nodes[0] > cap:
                return True
            if state == GOAL:
                found[0] = g
                return True
            for nb in ADJ[blank]:
                if nb == prev:
                    continue
                tile = (state >> (4 * nb)) & 15
                nm = manh + MD[tile][blank] - MD[tile][nb]
                f = g + 1 + nm
                if f > bound:
                    if f < next_bound[0]:
                        next_bound[0] = f
                    continue
                if dfs(state ^ (tile << (4 * nb)) ^ (tile << (4 * blank)),
                       nb, blank, g + 1, nm):
                    return True
            return False

        dfs(state, blank, -1, 0, manh)
        if found[0] is not None:
            return found[0]
        if nodes[0] > cap:
            return None
        bound = next_bound[0]


def main():
    in_dir = os.environ.get("MAKEFUN_INPUT_DIR", "/input")
    out_dir = os.environ.get("MAKEFUN_OUTPUT_DIR", "/output")
    name = os.listdir(in_dir)[0]
    with open(os.path.join(in_dir, name), "rb") as fh:
        nums = list(map(int, fh.read().split()))
    boards = [nums[i:i + 16] for i in range(0, len(nums), 16)]
    manhs = [sum(MD[t][i] for i, t in enumerate(board) if t)
             for board in boards]
    answers = [None] * len(boards)
    if manhs and max(manhs) <= 22:
        for i, board in enumerate(boards):
            answers[i] = solve_easy(board, manhs[i])
            if answers[i] is None:
                break
    if any(a is None for a in answers):
        load_tables()
        for i, board in enumerate(boards):
            if answers[i] is None:
                answers[i] = solve(board)
    os.makedirs(out_dir, exist_ok=True)
    out = os.path.join(out_dir, name.rsplit(".", 1)[0] + ".out")
    with open(out, "w", encoding="utf-8") as fh:
        fh.write("\n".join(str(a) for a in answers) + "\n")


if __name__ == "__main__":
    main()
