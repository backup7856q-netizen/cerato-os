"""Gera o Kia Cerato 2012 SX3 sedã (2ª geração, "Forte" TD) em 3D para a Cerato OS.

Uso:  python3 tools/mkcerato.py web/cerato-model.json

Só numpy (sem trimesh). Carroceria lisa feita por seções ao longo do carro (loft), com perfis
interpolados por curvas suaves, a partir das medidas oficiais e das fotos do carro (PFD3G95):
comprimento 4530 mm, largura 1775 mm, altura 1460 mm, entre-eixos 2650 mm, rodas 17" 215/45 R17.
Detalhes "colados" na lataria por projeção (raio contra a malha): faróis puxados para trás,
grade larga com moldura cromada, entrada de ar e faróis de neblina, lanternas em duas partes
(para-lama + tampa), friso cromado do porta-malas, maçanetas, vincos das portas, coluna B preta,
retrovisores, antena, escape, rodas de 10 raios (5 pares) e um interior escuro com bancos.

Convenções: metros, y para cima, chão em y=0, frente para -z, direita do carro em +x.
Os nomes de material são os que a página troca pelos materiais dela (Carro_Pintura etc.).
Saída: {"data": base64 do .glb, "plates": [[x,y,z,rotX,rotY], ...], "scale": ...}
"""
import numpy as np, json, base64, sys, math, struct

L, W, H, WB = 4.53, 1.775, 1.46, 2.65
ZF, ZR = -L / 2, L / 2
WF, WR = -1.375, 1.275                # centro das rodas (z)
RT, TW, RIM = 0.3127, 0.215, 0.216    # raio do pneu, largura, raio do aro 17"
TRACK = 1.545 / 2

# ---------------- interpolação suave (PCHIP, sem oscilar) ----------------
def pchip(tab):
    xs = np.array([t[0] for t in tab], float); ys = np.array([t[1] for t in tab], float)
    h = np.diff(xs); d = np.diff(ys) / h
    m = np.zeros_like(ys)
    for i in range(1, len(xs) - 1):
        if d[i - 1] * d[i] > 0:
            w1, w2 = 2 * h[i] + h[i - 1], h[i] + 2 * h[i - 1]
            m[i] = (w1 + w2) / (w1 / d[i - 1] + w2 / d[i])
    m[0], m[-1] = d[0], d[-1]
    def f(x):
        x = float(np.clip(x, xs[0], xs[-1])); i = min(np.searchsorted(xs, x) - 1, len(xs) - 2); i = max(i, 0)
        t = (x - xs[i]) / h[i]; t2, t3 = t * t, t * t * t
        return (2 * t3 - 3 * t2 + 1) * ys[i] + (t3 - 2 * t2 + t) * h[i] * m[i] + (-2 * t3 + 3 * t2) * ys[i + 1] + (t3 - t2) * h[i] * m[i + 1]
    return f

# ---------------- perfis (tirados das fotos, em escala com as medidas oficiais) ----------------
HALFW = pchip([(ZF, 0.50), (ZF + 0.045, 0.66), (ZF + 0.14, 0.775), (-1.95, 0.85), (-1.6, 0.882), (-1.0, 0.887), (1.0, 0.887),
               (1.70, 0.880), (2.00, 0.852), (2.16, 0.80), (ZR - 0.025, 0.70), (ZR, 0.60)])
BELT = pchip([(ZF, 0.70), (-2.15, 0.765), (-1.9, 0.82), (-1.4, 0.872), (-0.92, 0.922), (0.0, 0.958), (0.8, 0.995),
              (1.35, 1.03), (2.0, 1.038), (2.2, 1.02), (ZR, 0.975)])
TOP = pchip([(ZF, 0.715), (-2.17, 0.795), (-1.9, 0.852), (-1.4, 0.905), (-0.95, 0.948), (-0.82, 1.0), (-0.55, 1.19),
             (-0.25, 1.375), (0.05, 1.448), (0.45, 1.46), (0.75, 1.425), (1.0, 1.33), (1.25, 1.18), (1.42, 1.075),
             (1.6, 1.06), (2.05, 1.065), (2.22, 1.045), (ZR, 0.995)])
BOTTOM = pchip([(ZF, 0.33), (ZF + 0.10, 0.22), (-1.85, 0.185), (1.85, 0.19), (ZR - 0.12, 0.25), (ZR, 0.43)])
ZCAB0, ZCAB1 = -0.95, 1.43

def cabin(z):
    return float(np.clip((TOP(z) - BELT(z) - 0.06) / 0.22, 0, 1))

def arch_y(z, yb):
    for wz in (WF, WR):
        dz = abs(z - wz); R = RT + 0.075
        if dz < R: yb = max(yb, RT + 0.02 + math.sqrt(R * R - dz * dz))
    return yb

THETA = np.radians([0, 4, 10, 18, 26, 34, 42, 50, 57, 63, 69, 75, 80, 85, 90])
LOW_F = [0.0, 0.0, 0.0, 0.03, 0.12, 0.33, 0.62, 1.0]   # frações entre o fundo e o vinco da lateral
LOW_X = [0.0, 0.5, 0.80, 0.93, 0.972, 0.99, 1.0, 1.0]

def section(z):
    w = HALFW(z); belt = BELT(z); top = max(TOP(z), belt + 0.012)
    yb0 = BOTTOM(z); yb = arch_y(z, yb0); ys = belt - 0.15
    if yb > ys - 0.03: ys = yb + 0.03
    pts = []
    for f, xf in zip(LOW_F, LOW_X):
        y = yb + f * (ys - yb)
        if f == 0.0 and xf > 0.6: y += 0.004
        pts.append((xf * w, y))
    pts += [(0.985 * w, belt - 0.06), (0.945 * w, belt)]
    c = cabin(z); a = 0.945 * w * (1 - 0.06 * c); b = top - belt
    n = 3.8 * c + 6.0 * (1 - c); p = 2.0 / n
    for th in THETA[1:]:
        cx, sy = math.cos(th) ** p, math.sin(th) ** p
        x = a * cx - 0.07 * c * (sy * b) * cx; y = belt + b * sy
        pts.append((x, y))
    pts[-1] = (0.0, top)
    return pts

NLOW = len(LOW_F) + 2          # pontos até o friso (P0..P9)
ZS = np.concatenate([np.linspace(ZF, ZF + 0.30, 9), np.linspace(ZF + 0.34, ZR - 0.34, 46), np.linspace(ZR - 0.30, ZR, 9),
                     np.linspace(WF - 0.40, WF + 0.40, 17), np.linspace(WR - 0.40, WR + 0.40, 17), [ZCAB0, -0.82, 0.18, 0.27, 0.78, 1.08]])
ZS = np.unique(np.round(ZS, 4))

# ---------------- acumulador de malhas por material ----------------
parts = {}
def add(mat, V, N, F):
    p = parts.setdefault(mat, [[], [], [], 0])
    p[0].append(np.asarray(V, np.float32)); p[1].append(np.asarray(N, np.float32)); p[2].append(np.asarray(F, np.int64) + p[3]); p[3] += len(V)

def normals(V, F):
    V = np.asarray(V, float); F = np.asarray(F)
    fn = np.cross(V[F[:, 1]] - V[F[:, 0]], V[F[:, 2]] - V[F[:, 0]])
    N = np.zeros_like(V)
    for k in range(3): np.add.at(N, F[:, k], fn)
    ln = np.linalg.norm(N, axis=1, keepdims=True); ln[ln == 0] = 1
    return N / ln

def grid_faces(nu, nv, flip=False):
    F = []
    for i in range(nu - 1):
        for j in range(nv - 1):
            a, b, c, d = i * nv + j, i * nv + j + 1, (i + 1) * nv + j + 1, (i + 1) * nv + j
            F += [[a, c, b], [a, d, c]] if not flip else [[a, b, c], [a, c, d]]
    return np.array(F)

def add_grid(mat, P, flip=False):
    P = np.asarray(P, float); nu, nv = P.shape[:2]; V = P.reshape(-1, 3); F = grid_faces(nu, nv, flip)
    add(mat, V, normals(V, F), F)

def add_flat(mat, V, F):
    V = np.asarray(V, float); F = np.asarray(F)
    VV = V[F.reshape(-1)]; FF = np.arange(len(VV)).reshape(-1, 3)
    fn = np.cross(VV[1::3] - VV[0::3], VV[2::3] - VV[0::3]); fn /= np.maximum(np.linalg.norm(fn, axis=1, keepdims=True), 1e-9)
    add(mat, VV, np.repeat(fn, 3, axis=0), FF)

# ---------------- carroceria ----------------
secs = [section(z) for z in ZS]; NP = len(secs[0])
ring = lambda pts, s: [(s * x, y) for x, y in pts]
BODY_V = []; BODY_F = []; BODY_M = []
def matfor(k, zm, c):
    if k <= 1: return 'Carro_Plastico'                                  # fundo
    u = k - (NLOW - 1)                                                  # 0 = friso, 1.. = parte de cima
    if c < 0.5 or u < 0: return 'Carro_Pintura'
    win = -0.82 < zm < 1.08
    if u == 0: return 'Carro_Plastico' if win else 'Carro_Pintura'      # friso preto das janelas
    if 1 <= u <= 7:
        if 0.18 < zm < 0.27 and win: return 'Carro_Plastico'            # coluna B preta
        return 'Carro_Vidros' if win else 'Carro_Pintura'
    if u == 8: return 'Carro_Pintura'                                   # coluna A / calha do teto
    if zm < -0.20 or zm > 0.80: return 'Carro_Vidros'                   # para-brisa / vigia
    return 'Carro_Pintura'
for side in (1, -1):
    P = np.array([[(side * x, y, z) for (x, y) in pts] for pts, z in zip(secs, ZS)])
    nz, nr = P.shape[:2]; V = P.reshape(-1, 3); F = grid_faces(nz, nr, flip=side < 0)
    N = normals(V, F)
    for mat in set(matfor(k, 0, 1) for k in range(nr)) | {'Carro_Pintura', 'Carro_Vidros', 'Carro_Cromado', 'Carro_Plastico'}:
        pass
    # separa por material mantendo as normais lisas
    fm = []
    for i in range(nz - 1):
        zm = (ZS[i] + ZS[i + 1]) / 2; c = min(cabin(ZS[i]), cabin(ZS[i + 1]))
        for k in range(nr - 1): fm += [matfor(k, zm, c)] * 2
    fm = np.array(fm)
    for mat in np.unique(fm):
        sel = F[fm == mat]; used = np.unique(sel); remap = -np.ones(len(V), int); remap[used] = np.arange(len(used))
        nn = N[used].copy()
        add(mat, V[used], nn, remap[sel])
    BODY_V.append(V); BODY_F.append(F + sum(len(v) for v in BODY_V[:-1]))
# tampas da frente e de trás (painel quase plano no centro)
for i, sgn in ((0, -1), (len(ZS) - 1, 1)):
    pts = secs[i]; z = ZS[i]; rr = ring(pts, 1) + ring(pts[::-1], -1)[1:]
    cy = sum(y for _, y in rr) / len(rr)
    V = [(0.0, cy, z)] + [(x, y, z) for x, y in rr]
    F = [[0, j + 1, j] if sgn < 0 else [0, j, j + 1] for j in range(1, len(rr))]
    add_flat('Carro_Pintura', V, F); BODY_V.append(np.array(V)); BODY_F.append(np.array(F) + sum(len(v) for v in BODY_V[:-1]))
BV = np.vstack(BODY_V); BF = np.vstack(BODY_F)
T0, T1, T2 = BV[BF[:, 0]], BV[BF[:, 1]], BV[BF[:, 2]]
TN = np.cross(T1 - T0, T2 - T0); TN /= np.maximum(np.linalg.norm(TN, axis=1, keepdims=True), 1e-12)

def raycast(O, D):
    """Primeiro ponto da lataria a partir de O na direção D (Möller–Trumbore em numpy)."""
    O = np.atleast_2d(O).astype(float); D = np.atleast_2d(D).astype(float)
    e1, e2 = T1 - T0, T2 - T0; out = np.full((len(O), 3), np.nan); nrm = np.zeros((len(O), 3))
    for r in range(len(O)):
        d = D[r if len(D) > 1 else 0]; pv = np.cross(d, e2); det = np.einsum('ij,ij->i', e1, pv)
        ok = np.abs(det) > 1e-12; inv = np.where(ok, 1 / np.where(ok, det, 1), 0)
        tv = O[r] - T0; u = np.einsum('ij,ij->i', tv, pv) * inv
        qv = np.cross(tv, e1); v = (qv @ d) * inv; t = np.einsum('ij,ij->i', e2, qv) * inv
        hit = ok & (u >= 0) & (v >= 0) & (u + v <= 1) & (t > 0)
        if hit.any():
            i = np.where(hit)[0][np.argmin(t[hit])]; out[r] = O[r] + d * t[i]; nn = TN[i]
            nrm[r] = nn if nn @ d < 0 else -nn
    return out, nrm

def decal(mat, u0, u1, fbot, ftop, axis, nu=10, nv=4, off=0.006, sign=1):
    """Peça colada na lataria. axis 'f' (frente, raio +z), 'r' (traseira, raio -z), 's' (lateral, raio -x no lado sign).
    u percorre x (frente/trás) ou z (lateral); v vai de fbot(u) a ftop(u) em y."""
    us = np.linspace(u0, u1, nu); P = np.zeros((nu, nv, 3))
    for i, u in enumerate(us):
        ys = np.linspace(fbot(u), ftop(u), nv)
        if axis == 'f': O = [(u, y, ZF - 1.0) for y in ys]; D = (0, 0, 1)
        elif axis == 'r': O = [(u, y, ZR + 1.0) for y in ys]; D = (0, 0, -1)
        else: O = [(sign * 1.5, y, u) for y in ys]; D = (-sign, 0, 0)
        hit, nrm = raycast(np.array(O), np.array([D]))
        bad = np.isnan(hit[:, 0])
        if bad.any(): hit[bad] = hit[~bad][0] if (~bad).any() else 0
        P[i] = hit + nrm * off
    flip = (axis == 'f') ^ (u1 < u0)
    if axis == 'r': flip = not flip ^ (u1 < u0)
    if axis == 's': flip = (sign > 0) ^ (u1 < u0)
    add_grid(mat, P, flip=not flip)
    return P

lin = lambda a, b: (lambda u, a=a, b=b: a)
def curve(pts):
    f = pchip(pts); return lambda u: f(u)

# ---------------- frente ----------------
for s in (1, -1):
    sg = lambda x: s * x
    # farol grande puxado para trás, subindo pela borda do capô
    xa, xb = (0.40, 0.82) if s > 0 else (-0.82, -0.40)
    top = curve([(0.40, 0.712), (0.60, 0.748), (0.76, 0.788), (0.82, 0.80)]); bot = curve([(0.40, 0.598), (0.60, 0.610), (0.76, 0.648), (0.82, 0.69)])
    T = lambda u, f=top: f(abs(u)); B = lambda u, f=bot: f(abs(u))
    decal('Carro_Plastico', xa, xb, B, T, 'f', 14, 5, 0.004)                       # carcaça
    ia, ib = (0.42, 0.80) if s > 0 else (-0.80, -0.42)
    decal('Carro_Vidro_Ré', ia, ib, lambda u: B(u) + 0.008, lambda u: T(u) - 0.006, 'f', 12, 4, 0.008)   # lente
    for cx in (0.50, 0.64):                                                         # dois refletores/projetores
        r = 0.032; y0 = (top(cx) + bot(cx)) / 2
        decal('Carro_Emissive', s * (cx - r), s * (cx + r), lambda u, y0=y0, r=r, cx=cx: y0 - math.sqrt(max(r * r - (abs(u) - cx) ** 2, 0)) * 0.9,
              lambda u, y0=y0, r=r, cx=cx: y0 + math.sqrt(max(r * r - (abs(u) - cx) ** 2, 0)) * 0.9, 'f', 7, 3, 0.011)
    decal('Carro_Vidro_Laranja', s * 0.74, s * 0.81, lambda u: B(u) + 0.012, lambda u: B(u) + 0.03, 'f', 4, 2, 0.011)   # pisca
    # farol de neblina no canto do para-choque
    decal('Carro_Plastico', s * 0.58, s * 0.80, curve([(0.58, 0.29), (0.80, 0.31)]) if s > 0 else (lambda u: 0.29 + (abs(u) - 0.58) / 0.22 * 0.02),
          lambda u: 0.42 - (abs(u) - 0.58) * 0.1, 'f', 8, 3, 0.004)
    r = 0.04; cx, cy = 0.68, 0.36
    decal('Carro_Vidro_Ré', s * (cx - r), s * (cx + r), lambda u, r=r, cx=cx, cy=cy: cy - math.sqrt(max(r * r - (abs(u) - cx) ** 2, 0)),
          lambda u, r=r, cx=cx, cy=cy: cy + math.sqrt(max(r * r - (abs(u) - cx) ** 2, 0)), 'f', 7, 3, 0.008)
# grade larga: moldura cromada, colmeia preta, logo KIA
decal('Carro_Cromado', -0.405, 0.405, lambda u: 0.565 + 0.03 * (abs(u) / 0.405) ** 2, lambda u: 0.705 - 0.012 * (abs(u) / 0.405) ** 2, 'f', 16, 3, 0.007)
decal('Carro_Plastico', -0.375, 0.375, lambda u: 0.58 + 0.03 * (abs(u) / 0.375) ** 2, lambda u: 0.685 - 0.012 * (abs(u) / 0.375) ** 2, 'f', 16, 3, 0.010)
for k in range(5):   # filetes horizontais da colmeia
    y = 0.595 + k * 0.019
    decal('Carro_Roda', -0.36, 0.36, lambda u, y=y: y + 0.03 * (abs(u) / 0.375) ** 2, lambda u, y=y: y + 0.006 + 0.03 * (abs(u) / 0.375) ** 2, 'f', 10, 2, 0.012)
el = lambda cx, cy, a, b: (lambda u: cy - b * math.sqrt(max(1 - ((u - cx) / a) ** 2, 0)), lambda u: cy + b * math.sqrt(max(1 - ((u - cx) / a) ** 2, 0)))
decal('Carro_Cromado', -0.075, 0.075, *el(0, 0.636, 0.075, 0.036), 'f', 11, 3, 0.016)
decal('Carro_Plastico', -0.062, 0.062, *el(0, 0.636, 0.062, 0.027), 'f', 9, 3, 0.019)
# entrada de ar inferior larga
decal('Carro_Plastico', -0.47, 0.47, lambda u: 0.245 + 0.03 * (abs(u) / 0.47) ** 2, lambda u: 0.43 - 0.05 * (abs(u) / 0.47) ** 2, 'f', 14, 4, 0.005)
decal('Carro_Roda', -0.43, 0.43, lambda u: 0.33, lambda u: 0.338, 'f', 8, 2, 0.008)

# ---------------- laterais ----------------
for s in (1, -1):
    # vincos das portas (linhas finas escuras)
    def vline(z, y0, y1, slant=0.0):
        decal('Carro_Plastico', z - 0.003, z + 0.003, lambda u, y0=y0: y0, lambda u, y1=y1: y1, 's', 2, 6, 0.002, s)
    for z, y0 in ((-0.86, 0.36), (0.20, 0.25), (1.10, 0.62)):
        vline(z, y0, BELT(z) - 0.012)
    # maçanetas cromadas
    for z in (-0.30, 0.66):
        y = BELT(z) - 0.115
        decal('Carro_Cromado', z - 0.075, z + 0.075, lambda u, y=y: y - 0.016, lambda u, y=y: y + 0.016, 's', 5, 3, 0.012, s)
    # pisca lateral no para-lama
    decal('Carro_Vidro_Laranja', -1.86, -1.80, lambda u: 0.70, lambda u: 0.725, 's', 3, 2, 0.005, s)

# retrovisores (elipsoide na cor do carro + braço)
def ellipsoid(mat, c, r, nu=14, nv=9, cut=None):
    P = np.zeros((nu, nv, 3))
    for i, a in enumerate(np.linspace(0, 2 * math.pi, nu)):
        for j, b in enumerate(np.linspace(-math.pi / 2, math.pi / 2, nv)):
            P[i, j] = (c[0] + r[0] * math.cos(b) * math.cos(a), c[1] + r[1] * math.sin(b), c[2] + r[2] * math.cos(b) * math.sin(a))
    add_grid(mat, P, flip=True)
for s in (1, -1):
    ellipsoid('Carro_Pintura', (s * 0.985, 1.005, -0.66), (0.095, 0.062, 0.13))
    ellipsoid('Carro_Plastico', (s * 0.905, 0.975, -0.70), (0.035, 0.03, 0.075))

# ---------------- traseira ----------------
for s in (1, -1):
    # lanterna de fora (no para-lama, dobrando a quina) e de dentro (na tampa)
    top = curve([(0.50, 1.000), (0.70, 0.995), (0.86, 0.965)]); bot = curve([(0.50, 0.872), (0.70, 0.858), (0.86, 0.82)])
    T = lambda u, f=top: f(abs(u)); B = lambda u, f=bot: f(abs(u))
    a, b = (0.505, 0.865) if s > 0 else (-0.865, -0.505)
    decal('Carro_Vidros_Vermelhos', a, b, B, T, 'r', 12, 4, 0.007)
    decal('Carro_Vidro_Ré', s * 0.55, s * 0.70, lambda u: B(u) + 0.01, lambda u: B(u) + 0.04, 'r', 6, 2, 0.010)
    a, b = (0.315, 0.495) if s > 0 else (-0.495, -0.315)
    decal('Carro_Vidros_Vermelhos', a, b, lambda u: 0.885, lambda u: 0.995 + 0.004 * (abs(u) - 0.3) / 0.2, 'r', 6, 3, 0.007)
    decal('Carro_Vidro_Laranja', s * 0.33, s * 0.48, lambda u: 0.893, lambda u: 0.918, 'r', 5, 2, 0.010)
    # refletor no para-choque
    decal('Carro_Vidros_Vermelhos', s * 0.62, s * 0.78, lambda u: 0.47, lambda u: 0.49, 'r', 5, 2, 0.006)
decal('Carro_Plastico', -0.30, 0.30, lambda u: 0.705, lambda u: 0.865, 'r', 8, 3, 0.003)         # nicho da placa
decal('Carro_Cromado', -0.33, 0.33, lambda u: 0.872, lambda u: 0.895, 'r', 10, 2, 0.010)       # friso cromado
decal('Carro_Cromado', -0.07, 0.07, *el(0, 0.945, 0.07, 0.034), 'r', 9, 3, 0.012)              # logo KIA
decal('Carro_Plastico', -0.058, 0.058, *el(0, 0.945, 0.058, 0.025), 'r', 8, 3, 0.015)
decal('Carro_Plastico', -0.78, 0.78, lambda u: 0.23 if abs(u) < 0.72 else 0.30, lambda u: 0.31, 'r', 14, 2, 0.004)   # difusor

# ---------------- peças soltas ----------------
def cyl(mat, c, axis, r0, r1, h, n=16, cap=True):
    a = np.linspace(0, 2 * math.pi, n + 1)
    ax = np.asarray(axis, float); ax /= np.linalg.norm(ax)
    t = np.cross(ax, (0, 1, 0) if abs(ax[1]) < 0.9 else (1, 0, 0)); t /= np.linalg.norm(t); bt = np.cross(ax, t)
    P = np.zeros((n + 1, 2, 3))
    for i, aa in enumerate(a):
        d = math.cos(aa) * t + math.sin(aa) * bt
        P[i, 0] = c + d * r0; P[i, 1] = c + ax * h + d * r1
    add_grid(mat, P)
    if cap:
        V = [c + ax * h] + [P[i, 1] for i in range(n)]; F = [[0, i + 1, (i + 1) % n + 1] for i in range(n)]
        add_flat(mat, V, F)
# escape (ponteira cromada redonda, lado direito)
cyl('Carro_Cromado', np.array([0.46, 0.25, ZR - 0.22]), (0, 0, 1), 0.042, 0.045, 0.24, 14, False)
cyl('Carro_Plastico', np.array([0.46, 0.25, ZR - 0.05]), (0, 0, 1), 0.034, 0.034, 0.075, 12, True)
# antena no teto, inclinada para trás
cyl('Carro_Plastico', np.array([0.0, TOP(1.0) - 0.01, 1.0]), (0, 0.55, 0.83), 0.007, 0.003, 0.30, 6, True)

# interior escuro (não se vê através do carro) com bancos e volante (motorista à esquerda)
def box(mat, c, s):
    x, y, z = c; a, b, d = [v / 2 for v in s]
    V = [(x + i * a, y + j * b, z + k * d) for i in (-1, 1) for j in (-1, 1) for k in (-1, 1)]
    F = [[0, 1, 3], [0, 3, 2], [4, 6, 7], [4, 7, 5], [0, 4, 5], [0, 5, 1], [2, 3, 7], [2, 7, 6], [0, 2, 6], [0, 6, 4], [1, 5, 7], [1, 7, 3]]
    add_flat(mat, V, F)
box('Carro_Plastico', (0, 0.56, 0.12), (1.5, 0.14, 2.1))                    # assoalho
box('Carro_Plastico', (0, 0.80, -0.78), (1.5, 0.30, 0.30))                  # painel
for x in (-0.38, 0.38):
    box('Carro_Plastico', (x, 0.68, -0.05), (0.50, 0.12, 0.50))             # banco
    box('Carro_Plastico', (x, 0.98, 0.20), (0.48, 0.55, 0.12))              # encosto
    box('Carro_Plastico', (x, 1.30, 0.22), (0.24, 0.14, 0.08))              # apoio de cabeça
box('Carro_Plastico', (0, 0.74, 0.92), (1.40, 0.28, 0.50))                  # banco de trás
box('Carro_Plastico', (0, 0.98, 1.10), (1.30, 0.30, 0.12))
cyl('Carro_Plastico', np.array([-0.38, 0.98, -0.52]), (0, 0.45, 0.89), 0.17, 0.17, 0.03, 16, True)   # volante

# ---------------- rodas de liga 17" de 10 raios (5 pares) ----------------
def wheel(cx, cz, s):
    c = np.array([cx, RT, cz]); ax = np.array([s, 0.0, 0.0])
    # pneu: perfil arredondado girado
    prof = [(RIM - 0.005, -TW / 2 + 0.01), (RT - 0.025, -TW / 2), (RT - 0.004, -TW / 2 + 0.03), (RT, 0.0), (RT - 0.004, TW / 2 - 0.03), (RT - 0.025, TW / 2), (RIM - 0.005, TW / 2 - 0.01)]
    n = 30; P = np.zeros((n + 1, len(prof), 3))
    for i, a in enumerate(np.linspace(0, 2 * math.pi, n + 1)):
        for j, (r, w) in enumerate(prof):
            P[i, j] = c + ax * w + np.array([0, math.cos(a) * r, math.sin(a) * r])
    add_grid('Carro_Pneu', P, flip=s < 0)
    face = TW / 2 - 0.012
    # aro (borda polida) e fundo escuro
    P = np.zeros((n + 1, 3, 3))
    for i, a in enumerate(np.linspace(0, 2 * math.pi, n + 1)):
        d = np.array([0, math.cos(a), math.sin(a)])
        P[i, 0] = c + ax * (face - 0.004) + d * (RIM + 0.004); P[i, 1] = c + ax * face + d * (RIM - 0.012); P[i, 2] = c + ax * (face - 0.035) + d * (RIM - 0.022)
    add_grid('Carro_Cromado', P, flip=s > 0)
    cyl('Carro_Roda', c + ax * (face - 0.08), ax, RIM - 0.02, RIM - 0.02, 0.001, 24, True)          # fundo (disco de freio)
    # 10 raios em 5 pares, afinando para fora e côncavos
    for k in range(5):
        for dd in (-0.13, 0.13):
            a = k * 2 * math.pi / 5 + dd
            V = []
            for r, wd, dep in ((0.055, 0.020, 0.0), (0.13, 0.016, -0.012), (RIM - 0.012, 0.013, -0.006)):
                for sw in (-1, 1):
                    aa = a + sw * wd / r
                    for dz in (0.0, -0.022):
                        V.append(c + ax * (face + dep + dz - 0.002) + np.array([0, math.cos(aa) * r, math.sin(aa) * r]))
            V = np.array(V)  # 3 anéis x (2 lados x 2 profundidades)
            F = []
            for i in range(2):
                b0, b1 = i * 4, (i + 1) * 4
                F += [[b0, b0 + 2, b1 + 2], [b0, b1 + 2, b1]]            # face da frente
                F += [[b0, b1, b1 + 1], [b0, b1 + 1, b0 + 1]]            # lado 1
                F += [[b0 + 2, b0 + 3, b1 + 3], [b0 + 2, b1 + 3, b1 + 2]]  # lado 2
            if s < 0: F = [[f[0], f[2], f[1]] for f in F]
            add_flat('Carro_Cromado', V, F)
    cyl('Carro_Cromado', c + ax * (face - 0.03), ax, 0.075, 0.06, 0.035, 16, True)                   # cubo
    cyl('Carro_Plastico', c + ax * (face + 0.006), ax, 0.032, 0.032, 0.002, 12, True)                 # calota central
for s in (1, -1):
    for wz in (WF, WR): wheel(s * TRACK, wz, s)

# ---------------- GLB ----------------
COLORS = {'Carro_Pintura': (0.02, 0.02, 0.025, 1), 'Carro_Plastico': (0.02, 0.02, 0.02, 1), 'Carro_Vidros': (0.04, 0.05, 0.06, 1),
          'Carro_Cromado': (0.8, 0.8, 0.82, 1), 'Carro_Pneu': (0.05, 0.05, 0.05, 1), 'Carro_Roda': (0.15, 0.15, 0.16, 1),
          'Carro_Emissive': (0.95, 0.95, 0.97, 1), 'Carro_Vidro_Laranja': (0.85, 0.45, 0.05, 1), 'Carro_Vidros_Vermelhos': (0.55, 0.02, 0.02, 1),
          'Carro_Vidro_Ré': (0.85, 0.86, 0.88, 1)}
def glb(parts):
    gj = {'asset': {'version': '2.0', 'generator': 'cerato-os mkcerato.py'}, 'scene': 0, 'scenes': [{'nodes': []}], 'nodes': [], 'meshes': [],
          'materials': [], 'accessors': [], 'bufferViews': [], 'buffers': []}
    bin_ = bytearray(); tris = 0
    def view(data, target):
        while len(bin_) % 4: bin_.append(0)
        off = len(bin_); bin_.extend(data); gj['bufferViews'].append({'buffer': 0, 'byteOffset': off, 'byteLength': len(data), 'target': target})
        return len(gj['bufferViews']) - 1
    for mat, (Vs, Ns, Fs, _) in parts.items():
        V = np.vstack(Vs).astype(np.float32); N = np.vstack(Ns).astype(np.float32); F = np.vstack(Fs).astype(np.uint32)
        tris += len(F)
        gj['materials'].append({'name': mat, 'pbrMetallicRoughness': {'baseColorFactor': list(COLORS[mat]), 'metallicFactor': 0.2, 'roughnessFactor': 0.5}, 'doubleSided': True})
        a0 = len(gj['accessors'])
        gj['accessors'] += [
            {'bufferView': view(V.tobytes(), 34962), 'componentType': 5126, 'count': len(V), 'type': 'VEC3', 'min': V.min(0).tolist(), 'max': V.max(0).tolist()},
            {'bufferView': view(N.tobytes(), 34962), 'componentType': 5126, 'count': len(N), 'type': 'VEC3'},
            {'bufferView': view(F.reshape(-1).tobytes(), 34963), 'componentType': 5125, 'count': F.size, 'type': 'SCALAR'}]
        gj['meshes'].append({'name': mat, 'primitives': [{'attributes': {'POSITION': a0, 'NORMAL': a0 + 1}, 'indices': a0 + 2, 'material': len(gj['materials']) - 1}]})
        gj['nodes'].append({'name': mat, 'mesh': len(gj['meshes']) - 1}); gj['scenes'][0]['nodes'].append(len(gj['nodes']) - 1)
    while len(bin_) % 4: bin_.append(0)
    gj['buffers'].append({'byteLength': len(bin_)})
    js = json.dumps(gj, separators=(',', ':')).encode()
    while len(js) % 4: js += b' '
    out = struct.pack('<III', 0x46546C67, 2, 12 + 8 + len(js) + 8 + len(bin_)) + struct.pack('<II', len(js), 0x4E4F534A) + js + struct.pack('<II', len(bin_), 0x004E4942) + bytes(bin_)
    return out, tris

data, tris = glb(parts)
pf, _ = raycast([(0, 0.40, ZF - 1)], [(0, 0, 1)]); pr, _ = raycast([(0, 0.785, ZR + 1)], [(0, 0, -1)])
out = {'data': base64.b64encode(data).decode(), 'scale': 0.9,
       'plates': [[0, 0.40, round(float(pf[0, 2]) - 0.02, 3), 0, math.pi], [0, 0.785, round(float(pr[0, 2]) + 0.01, 3), -0.08, 0]],
       'credit': 'Kia Cerato 2012 SX3 sedã modelado em código para a Cerato OS (tools/mkcerato.py)'}
json.dump(out, open(sys.argv[1], 'w'))
print(tris, 'triângulos', len(data) // 1024, 'KB', 'placas', out['plates'])
