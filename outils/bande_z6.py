# Reconstruit la bande imprimée (Cylinder_1) d'un GLB Kuztom à une nouvelle hauteur.
# Cylinder_2 (le verre) est recopié OCTET POUR OCTET (même buffer Draco).
# Usage : python3 bande_z6.py entree.glb sortie.glb ECART_MM HAUTEUR_MM NB_ANNEAUX
import json, struct, sys, DracoPy, numpy as np

src, dst = sys.argv[1], sys.argv[2]
ECART = float(sys.argv[3]) / 1000.0     # buvant -> haut de la bande (m)
HAUT = float(sys.argv[4]) / 1000.0      # hauteur de la bande (m)
NR = int(sys.argv[5])                   # anneaux (lignes de sommets)
JEU = 0.0002                            # 0,2 mm au-dessus de la paroi extérieure
NSEG = 128                              # segments angulaires (comme l'original)

d = open(src, 'rb').read()
jl = struct.unpack('<I', d[12:16])[0]
J = json.loads(d[20:20 + jl]); B = d[20 + jl + 8:]

def dec(mi):
    e = J['meshes'][mi]['primitives'][0]['extensions']['KHR_draco_mesh_compression']
    bv = J['bufferViews'][e['bufferView']]; o = bv.get('byteOffset', 0)
    return DracoPy.decode(B[o:o + bv['byteLength']]), bv

assert J['meshes'][0]['name'] == 'Cylinder_1' and J['meshes'][1]['name'] == 'Cylinder_2'
M2, bv2 = dec(1)
P = np.array(M2.points); N = np.array(M2.normals)
r = np.hypot(P[:, 0], P[:, 2])
nr = (N[:, 0] * P[:, 0] + N[:, 2] * P[:, 2]) / np.maximum(r, 1e-9)
out = nr > 0.3
ys = np.unique(P[out, 1].round(5))
prof = np.array([r[out & (np.abs(P[:, 1] - y) < 1e-5)].max() for y in ys])
buvant = P[:, 1].max()
ytop = buvant - ECART; ybot = ytop - HAUT
yy = np.linspace(ytop, ybot, NR)                       # v = 0 en haut -> 1 en bas
rr = np.interp(yy, ys, prof) + JEU
drdy = np.gradient(rr, yy) if NR > 2 else np.zeros(NR)

pos, nor, uv = [], [], []
for i in range(NR):
    for j in range(NSEG + 1):
        a = np.radians(180.0 - 360.0 * j / NSEG)          # même couture/sens qu'avant
        c, s = np.cos(a), np.sin(a)
        if j == NSEG: c, s = -1.0, 0.0
        pos.append([rr[i] * c, yy[i], rr[i] * s])
        n = np.array([c, -drdy[i], s]); nor.append(n / np.linalg.norm(n))
        uv.append([j / NSEG, i / (NR - 1)])
pos = np.array(pos, np.float32); nor = np.array(nor, np.float32); uv = np.array(uv, np.float32)
idx = []
W = NSEG + 1
for i in range(NR - 1):
    for j in range(NSEG):
        a, b, c2, e = i * W + j, i * W + j + 1, (i + 1) * W + j, (i + 1) * W + j + 1
        idx += [a, c2, b, b, c2, e]
idx = np.array(idx, np.uint16)
# orientation : la normale géométrique doit pointer vers l'extérieur
t = idx.reshape(-1, 3)
fn = np.cross(pos[t[:, 1]] - pos[t[:, 0]], pos[t[:, 2]] - pos[t[:, 0]])
ctr = pos[t].mean(1)
if (np.einsum('ij,ij->i', fn, ctr * [1, 0, 1]) < 0).mean() > 0.5:
    t = t[:, [0, 2, 1]]; idx = t.reshape(-1).astype(np.uint16)

# --- nouveau BIN : [Draco Cylinder_2 inchangé][indices][pos][nor][uv]
def pad4(b): return b + b'\0' * ((4 - len(b) % 4) % 4)
o2 = bv2.get('byteOffset', 0)
chunks = [pad4(B[o2:o2 + bv2['byteLength']])]
views = [{'buffer': 0, 'byteOffset': 0, 'byteLength': bv2['byteLength']}]
def add(arr, target=None):
    off = sum(len(c) for c in chunks); raw = arr.tobytes()
    v = {'buffer': 0, 'byteOffset': off, 'byteLength': len(raw)}
    if target: v['target'] = target
    views.append(v); chunks.append(pad4(raw)); return len(views) - 1
vi = add(idx, 34963); vp = add(pos, 34962); vn = add(nor, 34962); vt = add(uv, 34962)
binb = b''.join(chunks)

acc = J['accessors']
acc[0] = {'bufferView': vi, 'componentType': 5123, 'count': int(len(idx)), 'type': 'SCALAR'}
acc[1] = {'bufferView': vp, 'componentType': 5126, 'count': int(len(pos)), 'type': 'VEC3',
          'min': pos.min(0).tolist(), 'max': pos.max(0).tolist()}
acc[2] = {'bufferView': vn, 'componentType': 5126, 'count': int(len(pos)), 'type': 'VEC3'}
acc[3] = {'bufferView': vt, 'componentType': 5126, 'count': int(len(pos)), 'type': 'VEC2'}
prim0 = J['meshes'][0]['primitives'][0]; prim0.pop('extensions', None)
J['meshes'][1]['primitives'][0]['extensions']['KHR_draco_mesh_compression']['bufferView'] = 0
J['bufferViews'] = views
J['buffers'] = [{'byteLength': len(binb)}]
js = json.dumps(J, separators=(',', ':')).encode()
js += b' ' * ((4 - len(js) % 4) % 4)
total = 12 + 8 + len(js) + 8 + len(binb)
outb = struct.pack('<III', 0x46546C67, 2, total) + struct.pack('<II', len(js), 0x4E4F534A) + js \
     + struct.pack('<II', len(binb), 0x004E4942) + binb
open(dst, 'wb').write(outb)
print('buvant %.5f  bande y %.5f -> %.5f  (ecart %.2f mm, h %.2f mm)  r %.5f..%.5f  sommets %d  tri %d'
      % (buvant, ybot, ytop, (buvant - ytop) * 1000, (ytop - ybot) * 1000, rr.min(), rr.max(), len(pos), len(idx) // 3))
