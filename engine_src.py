# Readable source of the engine. build.py packs it into main.py (<= 4096 bytes).
# Board: list of 32 ints, 0 empty, 1/2 black man/king, 3/4 white man/king.
# Square i = rank i//4 (0 = rank 1), file (i%4)*2 + rank%2. Black moves up.
import json
import os
import sys
import urllib.request

FILES = "abcdefgh"
LET = ".bBwW"


def sqname(i):
    r = i // 4
    return FILES[(i % 4) * 2 + r % 2] + str(r + 1)


def parse(pos):
    """'bbbb... b 0' -> (board list, side 0=black/1=white)."""
    f = pos.split()
    return [LET.index(c) for c in f[0]], 0 if f[1] == "b" else 1


def tables():
    # STEP[p][sq] -> destinations; JMP[p][sq] -> (jumped square, landing square)
    step = [[[] for _ in range(32)] for _ in range(5)]
    jmp = [[[] for _ in range(32)] for _ in range(5)]
    for i in range(32):
        r, f = i // 4, (i % 4) * 2 + (i // 4) % 2
        for dr in (1, -1):
            for df in (1, -1):
                r1, f1, r2, f2 = r + dr, f + df, r + 2 * dr, f + 2 * df
                if not (0 <= r1 < 8 and 0 <= f1 < 8):
                    continue
                s = r1 * 4 + f1 // 2
                j = (s, r2 * 4 + f2 // 2) if 0 <= r2 < 8 and 0 <= f2 < 8 else None
                for p in (1, 2, 3, 4):
                    if p in (2, 4) or (p == 1 and dr == 1) or (p == 3 and dr == -1):
                        step[p][i].append(s)
                        if j:
                            jmp[p][i].append(j)
    return step, jmp


STEP, JMP = tables()


def gen(b, side):
    """Legal moves as tuples of squares. Captures are compulsory and only
    maximal continuations are produced; crowning ends a move."""
    mine = (1, 2) if side == 0 else (3, 4)
    caps = []
    for sq in range(32):
        p = b[sq]
        if p in mine:
            b[sq] = 0
            _jump(b, p, sq, (sq,), caps)
            b[sq] = p
    if caps:
        return caps
    moves = []
    for sq in range(32):
        p = b[sq]
        if p in mine:
            for d in STEP[p][sq]:
                if not b[d]:
                    moves.append((sq, d))
    return moves


def _jump(b, p, sq, path, out):
    """Origin square is already lifted from b. Appends maximal jump paths."""
    went = False
    foe = (3, 4) if p < 3 else (1, 2)
    for mid, land in JMP[p][sq]:
        if b[mid] in foe and not b[land]:
            went = True
            c = b[mid]
            b[mid] = 0
            q = p
            if p == 1 and land >= 28:
                q = 2
            elif p == 3 and land < 4:
                q = 4
            if q != p:  # crowned: move ends here
                out.append(path + (land,))
            else:
                _jump(b, p, land, path + (land,), out)
            b[mid] = c
    if not went and len(path) > 1:
        out.append(path)


def mstr(path):
    return "".join(sqname(s) for s in path)


# ---- evaluation: material + PST, black-positive, incremental ----


def _val():
    v = [[0] * 32 for _ in range(5)]
    for i in range(32):
        r, f = i // 4, (i % 4) * 2 + (i // 4) % 2
        cen = 3 if 2 <= f <= 5 and 2 <= r <= 5 else (-3 if f in (0, 7) else 0)
        man = 100 + 3 * r + cen + (5 if i in (1, 2) else 0)  # advance, centre, home guard
        king = 300 + 3 * (min(r, 7 - r) + min(f, 7 - f))  # centralisation
        v[1][i], v[2][i] = man, king
        v[3][31 - i], v[4][31 - i] = -man, -king  # white = rotated, negated
    return v


VAL = _val()
MID = {(i, l): m for p in (2, 4) for i in range(32) for m, l in JMP[p][i]}


def eval_full(b):
    """Black-positive score of a whole board (reference for the incremental one)."""
    return sum(VAL[p][i] for i, p in enumerate(b))


# ---- state with make/unmake ----
B = [0] * 32  # the board being searched
EV = 0  # its incremental score, black-positive
ST = []  # undo stack
NB = 20000  # node budget per move
nodes = 0
TT = {}
WIN = 30000
INF = 10**6


class Abort(Exception):
    pass


def set_state(b):
    global EV
    B[:] = b
    EV = eval_full(B)
    ST.clear()


def do(path):
    global EV
    s = path[0]
    p = q = B[s]
    last = path[-1]
    ev = EV - VAL[p][s]
    B[s] = 0
    caps = []
    if abs(path[1] - s) > 5:
        for a, c in zip(path, path[1:]):
            m = MID[(a, c)]
            caps.append((m, B[m]))
            ev -= VAL[B[m]][m]
            B[m] = 0
    if p == 1 and last >= 28:
        q = 2
    elif p == 3 and last < 4:
        q = 4
    B[last] = q
    ST.append((path, p, caps, EV))
    EV = ev + VAL[q][last]


def undo():
    global EV
    path, p, caps, EV = ST.pop()
    B[path[-1]] = 0
    for m, c in caps:
        B[m] = c
    B[path[0]] = p


def search(side, d, alpha, beta, ply):
    """Negamax alpha-beta + TT. At d<=0 only a position with a capture goes on
    (its legal moves are all captures): no stand-pat there."""
    global nodes
    nodes += 1
    if nodes > NB:
        raise Abort
    ms = gen(B, side)
    if not ms:
        return ply - WIN
    if d <= 0 and abs(ms[0][1] - ms[0][0]) < 6:
        return EV if side == 0 else -EV
    key = bytes(B) + bytes((side,))
    e = TT.get(key)
    tm = None
    a0 = alpha
    if e:
        ed, ev, fl, tm = e
        if ed >= d:
            if fl == 0:
                return ev
            if fl == 1:
                alpha = max(alpha, ev)
            else:
                beta = min(beta, ev)
            if alpha >= beta:
                return ev
        if tm in ms:
            ms.remove(tm)
            ms.insert(0, tm)
    best, bm = -INF, None
    for m in ms:
        do(m)
        v = -search(1 - side, d - 1, -beta, -alpha, ply + 1)
        undo()
        if v > best:
            best, bm = v, m
            if v > alpha:
                alpha = v
                if alpha >= beta:
                    break
    TT[key] = (max(d, 0), best, 2 if best <= a0 else 1 if best >= beta else 0, bm)
    return best


def best_move(b, side):
    """Iterative deepening under the node budget NB; returns a move path.
    Abort-safe: on budget exhaustion the board and score are restored from the
    snapshot taken here and the last completed depth's move is returned."""
    global nodes, TT, EV
    set_state(b)
    ms = gen(B, side)
    if len(ms) == 1:
        return ms[0]
    snap = (list(B), EV)
    nodes, TT = 0, {}
    best = cur = ms[0]
    try:
        for d in range(1, 17):
            bv, cur = -INF, None
            for m in [best] + [x for x in ms if x != best]:
                do(m)
                v = -search(1 - side, d - 1, -INF, -max(bv, -INF), 1)
                undo()
                if v > bv:
                    bv, cur = v, m
            best = cur
            if abs(bv) > WIN - 100:
                break
    except Abort:
        B[:] = snap[0]
        EV = snap[1]
        ST.clear()
        # The previous depth's best is searched first, so a partly finished
        # depth with at least one scored move has a cur at least as good.
        best = cur or best
    return best


def choose(pos, legal):
    try:
        b, side = parse(pos)
        return mstr(best_move(b, side))
    except Exception:  # never let one bad position end the whole trial
        return legal[0]


# ---- env client ----

ENV_URL = os.environ.get("MAKEFUN_ENV_URL", "")


def post(path, body):
    req = urllib.request.Request(
        ENV_URL + path,
        data=json.dumps(body).encode(),
        headers={"content-type": "application/json"},
    )
    with urllib.request.urlopen(req) as res:
        return json.load(res)


def main():
    if not ENV_URL:
        sys.exit("MAKEFUN_ENV_URL is not set")
    while True:
        g = post("/game", {})
        if g["status"] == "done":
            break
        while g["status"] == "your_move":
            m = choose(g["position"], g["legal_moves"])
            g = post("/move", {"game": g["game"], "move": m if m in g["legal_moves"] else g["legal_moves"][0]})


if __name__ == "__main__":
    main()
