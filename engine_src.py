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


def choose(pos, legal):
    """Skeleton: first generated move (search comes in a later step)."""
    b, side = parse(pos)
    ms = [mstr(m) for m in gen(b, side)]
    return ms[0] if ms and ms[0] in legal else legal[0]


def main():
    if not ENV_URL:
        sys.exit("MAKEFUN_ENV_URL is not set")
    while True:
        g = post("/game", {})
        if g["status"] == "done":
            break
        while g["status"] == "your_move":
            g = post("/move", {"game": g["game"], "move": choose(g["position"], g["legal_moves"])})


if __name__ == "__main__":
    main()
