"""Exact 15-puzzle solver: bucket A* (deepest first inside each f bucket)
guided by two readings (identity and transpose) of an additive pattern
database over the tile groups (1,5,6,9,12), (2,3,4,7,8), (10,11,13,14,15).

Each table in table.txt is one group's pattern database stored as the
residual (table value - group Manhattan sum) // 2, indexed by
blank + 16*p1 + 256*p2 + 4096*p3 + 65536*p4 + 1048576*p5 where p1..p5 are
the group tiles' cells, lzma-compressed and base85-encoded.  The heuristic
of a reading is Manhattan total + 2 * (sum of the three residuals); the
search uses the larger of the two readings, which never overshoots the
true number of moves, so the first time the solved board is opened its
move count is proven fewest.
"""

import base64
import lzma
import os

ADJ = [[(q, 4 * q) for q in (p - 4 if p > 3 else -1, p + 4 if p < 12 else -1,
                              p - 1 if p % 4 else -1, p + 1 if p % 4 < 3 else -1)
        if q >= 0] for p in range(16)]
GOAL = sum(t << (4 * i) for i, t in enumerate(list(range(1, 16)) + [0]))
GROUPS = [(1, 5, 6, 9, 12), (2, 3, 4, 7, 8), (10, 11, 13, 14, 15)]


def _transp(p):
    return (p % 4) * 4 + p // 4


TR = [_transp(p) for p in range(16)]

# INFO[tile] = (group, shift) in the identity reading and in the transpose
# reading; a group's index keeps the blank in its lowest digit, so a move
# updates every index by the blank's step plus one tile-digit correction.
INFO = [[0, 0, 0, 0] for _ in range(16)]
for _gi, _g in enumerate(GROUPS):
    for _i, _tt in enumerate(_g):
        INFO[_tt][0] = _gi
        INFO[_tt][1] = 4 * (_i + 1)
        _orig = [t for t in range(1, 16) if _transp(t - 1) + 1 == _tt][0]
        INFO[_orig][2] = _gi
        INFO[_orig][3] = 4 * (_i + 1)
INFO = [tuple(e) for e in INFO]

MD = [[0] * 16 for _ in range(16)]
for _t in range(1, 16):
    for _p in range(16):
        MD[_t][_p] = abs(_p // 4 - (_t - 1) // 4) + abs(_p % 4 - (_t - 1) % 4)
DELTA = [[0] * 256 for _ in range(16)]
for _t in range(1, 16):
    for _blank in range(16):
        for _nb in range(16):
            DELTA[_t][_blank * 16 + _nb] = MD[_t][_blank] - MD[_t][_nb]

BUCKETS = [[[] for _ in range(96)] for _ in range(160)]
MAXG = [-1] * 160
TAB = None


def load_tables():
    global TAB
    path = os.path.join(os.path.dirname(os.path.abspath(__file__)), "table.txt")
    with open(path, "rb") as fh:
        lines = fh.read().split()
    TAB = [lzma.decompress(base64.b85decode(line)) for line in lines]


def solve(board):
    pos = [0] * 16
    state = 0
    manh = 0
    for i, t in enumerate(board):
        pos[t] = i
        state |= t << (4 * i)
        if t:
            manh += MD[t][i]
    a = [0, 0, 0]
    b = [0, 0, 0]
    for gi, g in enumerate(GROUPS):
        v = pos[0]
        for i, tt in enumerate(g):
            v += pos[tt] << (4 * (i + 1))
        a[gi] = v
        v = TR[pos[0]]
        for i, tt in enumerate(g):
            orig = [t for t in range(1, 16) if _transp(t - 1) + 1 == tt][0]
            v += TR[pos[orig]] << (4 * (i + 1))
        b[gi] = v
    T0, T1, T2 = TAB
    sa = T0[a[0]] + T1[a[1]] + T2[a[2]]
    sb = T0[b[0]] + T1[b[1]] + T2[b[2]]
    h = manh + 2 * (sa if sa > sb else sb)
    buckets = BUCKETS
    maxg = MAXG
    buckets[h][0].append((state, pos[0], 0, manh, a[0], a[1], a[2],
                           b[0], b[1], b[2]))
    maxg[h] = 0
    best = {state: 0}
    best_get = best.get
    f = h
    adj = ADJ
    info = INFO
    tr = TR
    delta = DELTA
    answer = None
    while f < 160:
        if maxg[f] < 0:
            f += 1
            continue
        bf = buckets[f]
        while maxg[f] >= 0 and not bf[maxg[f]]:
            maxg[f] -= 1
        if maxg[f] < 0:
            continue
        state, blank, g, manh, a0, a1, a2, b0, b1, b2 = bf[maxg[f]].pop()
        if best_get(state, 999) < g:
            continue
        if state == GOAL:
            answer = g
            break
        ng = g + 1
        tb = tr[blank]
        bshift = 4 * blank
        for nb, nshift in adj[blank]:
            tile = (state >> nshift) & 15
            ns = state ^ (tile << nshift) ^ (tile << bshift)
            if best_get(ns, 999) <= ng:
                continue
            d = nb - blank
            gi, sh, gi1, sh1 = info[tile]
            na0 = a0 + d
            na1 = a1 + d
            na2 = a2 + d
            if gi == 0:
                na0 += (-d) << sh
            elif gi == 1:
                na1 += (-d) << sh
            else:
                na2 += (-d) << sh
            sa = T0[na0] + T1[na1] + T2[na2]
            td = tr[nb] - tb
            nb0 = b0 + td
            nb1 = b1 + td
            nb2 = b2 + td
            if gi1 == 0:
                nb0 += (-td) << sh1
            elif gi1 == 1:
                nb1 += (-td) << sh1
            else:
                nb2 += (-td) << sh1
            sb = T0[nb0] + T1[nb1] + T2[nb2]
            nmanh = manh + delta[tile][blank * 16 + nb]
            nh = nmanh + 2 * (sa if sa > sb else sb)
            best[ns] = ng
            bf2 = ng + nh
            buckets[bf2][ng].append((ns, nb, ng, nmanh, na0, na1, na2,
                                      nb0, nb1, nb2))
            if ng > maxg[bf2]:
                maxg[bf2] = ng
    for ff in range(h, 160):
        row = buckets[ff]
        for gg in range(96):
            if row[gg]:
                row[gg].clear()
        maxg[ff] = -1
    return answer


def main():
    load_tables()
    name = os.listdir("/input")[0]
    with open(os.path.join("/input", name), "rb") as fh:
        nums = list(map(int, fh.read().split()))
    answers = []
    for i in range(0, len(nums), 16):
        answers.append(str(solve(nums[i:i + 16])))
    os.makedirs("/output", exist_ok=True)
    out = os.path.join("/output", name.rsplit(".", 1)[0] + ".out")
    with open(out, "w", encoding="utf-8") as fh:
        fh.write("\n".join(answers) + "\n")


if __name__ == "__main__":
    main()
