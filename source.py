# Tiny checkers, rewritten from scratch: 32-square bitboards, negamax PVS +
# TT + killers + history + LMR + capture-only quiescence, fixed 10k nodes/move.
# Eval mirrors the house eval (man 100, king 130, piece-square, trade term).
# Board i: rank i>>2, file (i&3)*2+(rank&1). Black (side 0) goes rank+1.
import json, os, sys, urllib.request
NODES = 10000; MATE = 100000; FILES = "abcdefgh"
DR = (1, 1, -1, -1); DF = (-1, 1, -1, 1); CR = (0xF0000000, 0xF)
ADV = [0, 0, 2, 4, 7, 11, 16, 0]
STEP = [-1] * 128; JUMP = [-1] * 128; MID = [-1] * 128
MP = [0] * 32; KP = [0] * 32
for _s in range(32):
    _r = _s >> 2; _f = (_s & 3) * 2 + (_r & 1)
    for _d in range(4):
        _r1 = _r + DR[_d]; _f1 = _f + DF[_d]
        if 0 <= _r1 < 8 and 0 <= _f1 < 8:
            _t = _r1 * 4 + ((_f1 - (_r1 & 1)) // 2)
            STEP[_s * 4 + _d] = _t; MID[_s * 4 + _d] = _t
            _r2 = _r1 + DR[_d]; _f2 = _f1 + DF[_d]
            if 0 <= _r2 < 8 and 0 <= _f2 < 8:
                JUMP[_s * 4 + _d] = _r2 * 4 + ((_f2 - (_r2 & 1)) // 2)
    _v = ADV[_r]
    if 2 <= _r <= 5 and 2 <= _f <= 5: _v += 3
    if _f == 0 or _f == 7: _v -= 1
    if _r == 0: _v += 8 if _f in (2, 6) else (4 if _f == 4 else 0)
    MP[_s] = _v
    _c = min(_f, 7 - _f) + min(_r, 7 - _r)
    KP[_s] = 3 * _c - 6
NM = [FILES[(i & 3) * 2 + ((i >> 2) & 1)] + str((i >> 2) + 1) for i in range(32)]
IX = {n: i for i, n in enumerate(NM)}
def ev(P, side):
    mat = pos = 0
    for c in (0, 1):
        m = P[c * 2] | P[c * 2 + 1]
        kg = P[c * 2 + 1]
        sgn = 1 if c == 0 else -1
        while m:
            l = m & -m; s = l.bit_length() - 1; m ^= l
            if (kg >> s) & 1:
                mat += sgn * 130; pos += sgn * KP[s if c == 0 else 31 - s]
            else:
                mat += sgn * 100; pos += sgn * MP[s if c == 0 else 31 - s]
    n = (P[0] | P[1] | P[2] | P[3]).bit_count()
    t = mat * (24 - n)
    tr = t // 96 if t >= 0 else -((-t) // 96)
    sc = mat + pos + tr
    return sc if side == 0 else -sc
def _add(path, cap, cr, out, seen):
    k = (path[0], path[-1], cap)
    if k not in seen:
        seen.add(k); out.append((path, cap, cr))
def _jmp(sq, king, fw, occ, them, cap, path, out, seen, side):
    ds = (0, 1, 2, 3) if king else fw
    anyj = False
    for d in ds:
        land = JUMP[sq * 4 + d]
        if land < 0 or (occ >> land) & 1: continue
        mid = MID[sq * 4 + d]
        if not (them >> mid) & 1: continue
        anyj = True
        nc = cap | (1 << mid)
        if (not king) and ((CR[side] >> land) & 1):
            _add(path + (land,), nc, 1, out, seen)
        else:
            _jmp(land, king, fw, occ ^ (1 << mid), them ^ (1 << mid), nc, path + (land,), out, seen, side)
    if (not anyj) and cap:
        _add(path, cap, 0, out, seen)
def gen(P, side):
    mi = side * 2
    us = P[mi] | P[mi + 1]
    them = P[(1 - side) * 2] | P[(1 - side) * 2 + 1]
    fw = (0, 1) if side == 0 else (2, 3)
    occ = us | them
    kg = P[1] | P[3]
    out = []; seen = set()
    p = us
    while p:
        l = p & -p; s = l.bit_length() - 1; p ^= l
        _jmp(s, (kg >> s) & 1, fw, occ ^ l, them, 0, (s,), out, seen, side)
    if out: return out
    p = us
    while p:
        l = p & -p; s = l.bit_length() - 1; p ^= l
        king = (kg >> s) & 1
        ds = (0, 1, 2, 3) if king else fw
        for d in ds:
            t = STEP[s * 4 + d]
            if t >= 0 and not (occ >> t) & 1:
                cr = (not king) and ((CR[side] >> t) & 1)
                out.append(((s, t), 0, 1 if cr else 0))
    return out
def make(P, side, m):
    path, cap, cr = m
    f = path[0]; t = path[-1]
    Q = list(P)
    mi = side * 2; ki = mi + 1
    if (Q[ki] >> f) & 1:
        Q[ki] ^= 1 << f; king = 1
    else:
        Q[mi] ^= 1 << f; king = 0
    for i in range(4): Q[i] &= ~cap
    if king or cr: Q[ki] |= 1 << t
    else: Q[mi] |= 1 << t
    return tuple(Q)
def capval(cap, kg):
    v = 0; c = cap
    while c:
        l = c & -c; s = l.bit_length() - 1; c ^= l
        v += 130 if (kg >> s) & 1 else 100
    return v
TT = {}
KILL = [[0, 0] for _ in range(128)]
HIST = {}
nodes = 0
ROOTBEST = None
class TO(Exception): pass
def search(P, side, depth, alpha, beta, ply):
    global nodes, ROOTBEST
    nodes += 1
    if nodes > NODES: raise TO
    key = (P, side)
    tt = TT.get(key)
    ttm = None
    if tt:
        if tt[0] >= depth:
            if tt[1] == 0: return tt[2]
            if tt[1] == 1 and tt[2] >= beta: return tt[2]
            if tt[1] == 2 and tt[2] <= alpha: return tt[2]
        ttm = tt[3]
    if depth <= 0: return qs(P, side, alpha, beta, ply)
    ms = gen(P, side)
    if not ms: return -MATE + ply
    ao = alpha
    kg = P[1] | P[3]
    # Order: TT move first, then captures by value, killers, history.
    ordered = []
    for m in ms:
        s = capval(m[1], kg) * 16 + (30 if m[2] else 0)
        pk = m[0][0] | (m[0][-1] << 5)
        if ttm is not None and pk == ttm: s += 10000000
        elif pk == KILL[ply][0] or pk == KILL[ply][1]: s += 100000
        else: s += HIST.get((side, m[0][0], m[0][-1]), 0)
        ordered.append((s, m))
    ordered.sort(key=lambda x: x[0], reverse=True)
    best = -10 ** 9; bestm = None; a = alpha
    # PVS: first move full window; later moves null window, re-search if
    # it looks better; quiet late moves get one less ply first (LMR).
    for i, (_, m) in enumerate(ordered):
        nb = make(P, side, m)
        if i == 0:
            sc = -search(nb, 1 - side, depth - 1, -beta, -a, ply + 1)
        elif (not m[1]) and depth >= 3 and i >= 3:
            sc = -search(nb, 1 - side, depth - 2, -a - 1, -a, ply + 1)
            if sc > a: sc = -search(nb, 1 - side, depth - 1, -beta, -a, ply + 1)
        else:
            sc = -search(nb, 1 - side, depth - 1, -a - 1, -a, ply + 1)
            if a < sc < beta: sc = -search(nb, 1 - side, depth - 1, -beta, -a, ply + 1)
        if sc > best:
            best = sc; bestm = m
            if ply == 0: ROOTBEST = m
        if sc > a: a = sc
        if a >= beta:
            if not m[1]:
                pk = m[0][0] | (m[0][-1] << 5)
                kl = KILL[ply]
                if kl[0] != pk: kl[1] = kl[0]; kl[0] = pk
                hk = (side, m[0][0], m[0][-1])
                HIST[hk] = HIST.get(hk, 0) + depth * depth
            break
    if best <= ao: fl = 2
    elif best >= beta: fl = 1
    else: fl = 0
    if len(TT) > 300000: TT.clear()
    TT[key] = (depth, fl, best, (bestm[0][0] | (bestm[0][-1] << 5)) if bestm else 0)
    return best
def qs(P, side, alpha, beta, ply):
    global nodes
    nodes += 1
    if nodes > NODES: raise TO
    ms = gen(P, side)
    if not ms: return -MATE + ply
    st = ev(P, side)
    if st >= beta: return beta
    if st > alpha: alpha = st
    if ply >= 64: return alpha
    kg = P[1] | P[3]
    caps = [m for m in ms if m[1]]
    if not caps: return alpha
    caps.sort(key=lambda m: capval(m[1], kg) + (30 if m[2] else 0), reverse=True)
    for m in caps:
        nb = make(P, side, m)
        sc = -qs(nb, 1 - side, -beta, -alpha, ply + 1)
        if sc >= beta: return beta
        if sc > alpha: alpha = sc
    return alpha
def root_search(P, side, ms):
    global nodes, ROOTBEST
    nodes = 0
    best = ms[0]
    for d in range(1, 64):
        try:
            ROOTBEST = None
            search(P, side, d, -10 ** 9, 10 ** 9, 0)
            if ROOTBEST is not None: best = ROOTBEST
        except TO:
            break
    return best
def parse(pos):
    a = pos.split()
    P = [0, 0, 0, 0]
    for i, ch in enumerate(a[0]):
        if ch == 'b': P[0] |= 1 << i
        elif ch == 'B': P[1] |= 1 << i
        elif ch == 'w': P[2] |= 1 << i
        elif ch == 'W': P[3] |= 1 << i
    return tuple(P), 0 if a[1] == 'b' else 1
def capath(sq):
    c = 0
    for j in range(len(sq) - 1):
        r1 = sq[j] >> 2; f1 = (sq[j] & 3) * 2 + (r1 & 1)
        r2 = sq[j + 1] >> 2; f2 = (sq[j + 1] & 3) * 2 + (r2 & 1)
        mr = (r1 + r2) // 2; mf = (f1 + f2) // 2
        c |= 1 << (mr * 4 + ((mf - (mr & 1)) // 2))
    return c
def envmatch(legal, m):
    f = m[0][0]; t = m[0][-1]; cap = m[1]
    for s in legal:
        sq = [IX[s[i:i + 2]] for i in range(0, len(s), 2)]
        if sq[0] == f and sq[-1] == t and capath(sq) == cap: return s
    return None
def pick(pos, legal):
    P, side = parse(pos)
    ms = gen(P, side)
    if not ms: return legal[0]
    m = ms[0] if len(ms) == 1 else root_search(P, side, ms)
    s = envmatch(legal, m)
    if s is None:
        print('WARN nomatch', m, file=sys.stderr)
        return legal[0]
    return s
def call(url, path, body):
    req = urllib.request.Request(url + path, data=json.dumps(body).encode(), headers={'content-type': 'application/json'})
    try:
        with urllib.request.urlopen(req) as r: return json.load(r)
    except urllib.error.HTTPError as e:
        raise RuntimeError(path + ' HTTP ' + str(e.code))
def main():
    url = os.environ.get('MAKEFUN_ENV_URL')
    if not url: sys.exit('MAKEFUN_ENV_URL is not set')
    while True:
        g = call(url, '/game', {})
        if g.get('status') == 'done': break
        while g.get('status') == 'your_move':
            mv = pick(g['position'], g['legal_moves'])
            try:
                g = call(url, '/move', {'game': g['game'], 'move': mv})
            except RuntimeError as e:
                print('WARN', e, mv, file=sys.stderr)
                g = call(url, '/move', {'game': g['game'], 'move': g['legal_moves'][0]})
        print('game', g.get('game'), g.get('outcome'), file=sys.stderr)
    print('done', g.get('wins'), g.get('draws'), g.get('losses'), file=sys.stderr)
if __name__ == '__main__':
    main()
