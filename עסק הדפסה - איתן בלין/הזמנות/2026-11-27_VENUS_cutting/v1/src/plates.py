"""Arrange printed parts on 256x256 A1 plates (one colour per plate) and write one 3MF per plate + plate PNG."""
import numpy as np, trimesh, json, sys, os, glob
D, OUT = sys.argv[1], sys.argv[2]
os.makedirs(OUT, exist_ok=True)
BED, MARG, GAP = 256.0, 8.0, 6.0
def part(n):
    m = trimesh.load(f'{D}/PRINT_{n}.stl'); m.apply_translation([0, 0, -m.bounds[0, 2]]); return m
pins = sorted(os.path.basename(p)[6:-4] for p in glob.glob(f'{D}/PRINT_pin_*.stl'))
def pins_of(prefix): return [p for p in pins if p.startswith(prefix)]
PLATES = {
 '1_sorrel_horse':   dict(color='#B5652B', filament='Bambu PLA Matte – Caramel (או Terracotta) | סוסה בצבע ערמוני', parts=['horse'] + pins_of('pin_horse'), spares=pins_of('pin_horse')),
 '2_black_calf_sign': dict(color='#2A2A2A', filament='Bambu PLA Matte – Charcoal (שחור)', parts=['calf', 'sign'] + pins_of('pin_calf'), spares=pins_of('pin_calf')),
 '3_brown_saddle_fence': dict(color='#4A2E1E', filament='Bambu PLA Matte – Dark Brown (חום כהה)', parts=['saddle', 'fence'] + pins_of('pin_saddle'), spares=pins_of('pin_saddle')),
 '4_tan_base':      dict(color='#C9A66B', filament='Bambu PLA Matte – Desert Tan (חול)', parts=['base'], spares=[]),
}
summary = {}
for pname, P in PLATES.items():
    items = []
    for n in P['parts']:
        q = int(n.split('_x')[-1]) if n.startswith('pin') else 1
        items += [(n if q == 1 else f'{n}#{i+1}', part(n)) for i in range(q)]
    items += [(n + '_spare', part(n)) for n in P['spares']]
    # simple shelf packing, largest first
    items.sort(key=lambda it: -it[1].extents[0] * it[1].extents[1])
    x, y, shelf_h = MARG, MARG, 0; placed = []
    for n, m in items:
        ex = m.extents
        if x + ex[0] > BED - MARG:
            x = MARG; y += shelf_h + GAP; shelf_h = 0
        if len(items) == 1:      # single large part: centre it
            x, y = (BED - ex[0]) / 2, (BED - ex[1]) / 2
        t = [x - m.bounds[0, 0], y - m.bounds[0, 1], 0]
        mm = m.copy(); mm.apply_translation(t); placed.append((n, mm))
        x += ex[0] + GAP; shelf_h = max(shelf_h, ex[1])
    allb = np.vstack([m.bounds for _, m in placed])
    assert allb[:, :2].min() >= MARG - 1e-6 and allb[:, :2].max() <= BED - MARG + 1e-6, f'{pname} does not fit'
    sc = trimesh.Scene()
    for n, m in placed:
        m.visual.face_colors = trimesh.visual.color.hex_to_rgba(P['color'])
        sc.add_geometry(m, node_name=n, geom_name=n)
    data = trimesh.exchange.threemf.export_3MF(sc)
    open(f'{OUT}/VENUS_v1_plate{pname}.3mf', 'wb').write(data)
    # plate picture (top view)
    import matplotlib; matplotlib.use('Agg'); import matplotlib.pyplot as plt
    fig, ax = plt.subplots(figsize=(5, 5)); ax.add_patch(plt.Rectangle((0, 0), BED, BED, fill=False)); ax.add_patch(plt.Rectangle((MARG, MARG), BED - 2 * MARG, BED - 2 * MARG, fill=False, ls='--', color='gray'))
    for n, m in placed:
        v = m.vertices[::max(1, len(m.vertices) // 20000)]
        ax.scatter(v[:, 0], v[:, 1], s=0.2, c=P['color']); ax.text(m.bounds[0, 0], m.bounds[1, 1] + 2, n, fontsize=6)
    ax.set_xlim(-5, BED + 5); ax.set_ylim(-5, BED + 5); ax.set_aspect('equal'); ax.set_title(pname, fontsize=9)
    plt.savefig(f'{OUT}/plate_{pname}.png', dpi=110); plt.close()
    summary[pname] = dict(filament=P['filament'], color=P['color'], objects=[dict(name=n, bbox=np.round(m.extents, 1).tolist(), volume_cm3=round(m.volume / 1000, 2)) for n, m in placed])
    print(pname, [n for n, _ in placed])
json.dump(summary, open(f'{OUT}/plates.json', 'w'), indent=1, ensure_ascii=False)
