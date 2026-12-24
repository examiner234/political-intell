import numpy as np
import spk_core as S
rng = np.random.default_rng(1)
D = 192
def person(d=D): v = rng.normal(size=d); return v / np.linalg.norm(v)
def noisy(p, n, s): return S._norm(p + rng.normal(scale=s, size=(n, len(p))))
# voice turns: anchor 0-30s, leader 30-90s, anchor 90-100s
w = S.voice_windows([(0, 30), (30, 90), (90, 100)])
A, L = person(), person()
emb = np.vstack([noisy(A if (a < 30 or a >= 90) else L, 1, 0.05) for a, b in w])
lab = S.cluster_voices(emb)
assert len(set(lab)) == 2, set(lab)
T = S.turns(w, lab)
assert len(T) == 3 and T[0][2] == T[2][2] != T[1][2], T
# faces sampled at 5 fps: face 0 (leader) on screen whole time, lips move 30-90; face 1 (anchor) on 0-30 and 90-100, lips move then
times, labels, mouth, eyes = [], [], [], []
for t in np.arange(0, 100, 0.2):
    for f in (0, 1):
        if f == 1 and 30 <= t < 90: continue
        talking = (f == 0 and 30 <= t < 90) or (f == 1 and not (30 <= t < 90))
        times.append(t); labels.append(f)
        mouth.append(rng.integers(0, 255 if talking else 20, size=(16, 32)).astype(np.uint8) if talking else np.full((16, 32), 100, np.uint8) + rng.integers(0, 3, size=(16, 32)).astype(np.uint8))
        eyes.append(np.full((16, 32), 80, np.uint8) + rng.integers(0, 3, size=(16, 32)).astype(np.uint8))
mv = S.lip_motion(np.array(times), np.array(labels), np.array(mouth), np.array(eyes))
links = S.link(T, mv)
vL, vA = T[1][2], T[0][2]
assert links.get(vL) == 0, links
# anchor face is off screen half the time but present for all its speech
assert links.get(vA) == 1, links
# people database: leader known, anchor becomes unknown_1, then same anchor in a new video keeps unknown_1
FL, FA = person(512), person(512)
db = S.PeopleDB()
db.add_named("kcr", "KCR", face=FL, voice=L)
fmap, vmap = db.assign({0: noisy(FL, 1, 0.03)[0], 1: noisy(FA, 1, 0.03)[0]}, {vL: noisy(L,1,0.05)[0], vA: noisy(A,1,0.05)[0]}, links)
assert fmap == {0: "kcr", 1: "unknown_1"} and vmap[vL] == "kcr" and vmap[vA] == "unknown_1", (fmap, vmap)
B = person()  # an off-screen voice: new unknown, voice only
f2, v2 = db.assign({5: noisy(FA, 1, 0.03)[0]}, {0: noisy(A,1,0.05)[0], 1: noisy(B,1,0.05)[0]}, {})
assert f2 == {5: "unknown_1"} and v2 == {0: "unknown_1", 1: "unknown_2"}, (f2, v2)
assert S.display_name("unknown_1", db.people, {}) == "Unknown 1"
assert S.display_name("unknown_1", db.people, {"unknown_1": "TV9 anchor"}) == "TV9 anchor"
assert S.display_name("kcr", db.people, {}) == "KCR"
print("all tests pass")
