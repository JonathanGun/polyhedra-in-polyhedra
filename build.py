#!/usr/bin/env python3
"""Build README.md, index.html and pictures/<category>.png from records/.

usage: python build.py [WIKI_REPO]
WIKI_REPO, a clone of alejandrozu/platonic-packing, is only needed to draw pictures that are missing
(its scripts/figures.py draws them, with numpy and matplotlib installed)."""
import collections, datetime, glob, html, json, os, statistics, sys

ROOT = os.path.dirname(os.path.abspath(__file__))
GH = 'https://github.com/JonathanGun/polyhedra-in-polyhedra'
URL = 'https://jonathangun.github.io/polyhedra-in-polyhedra/'
WIKI = 'https://polyhedrainpolyhedra.wiki/'
UP = 'https://github.com/alejandrozu/platonic-packing'
BEFORE = json.load(open(f'{ROOT}/data/wiki-2026-12-04.json'))['values']
ISSUES = json.load(open(f'{ROOT}/data/issues.json'))
PLATONIC = {'tetrahedron', 'cube', 'octahedron', 'dodecahedron', 'icosahedron'}
SIDES = {3: 'triangular', 4: 'square', 5: 'pentagonal', 6: 'hexagonal', 8: 'octagonal', 12: 'dodecagonal'}
FAMILIES = [('platonic', 'Platonic solids in Platonic solids'), ('arch', 'Archimedean and Catalan solids in themselves'),
            ('prism', 'Prisms in a cube or in a prism'), ('antiprism', 'Antiprisms in a cube or in an antiprism')]


def solid(name, plural=False):
    if name.startswith(('prism', 'antiprism')):
        kind, rest = ('antiprism', name[9:]) if name.startswith('antiprism') else ('prism', name[5:])
        k, _, h = rest.partition('_l')
        word = f"{SIDES.get(int(k), k + '-gonal')} {kind}{'s' if plural else ''}"
        return word + (f" of height {h[0]}.{h[1:]}" if len(h) > 1 else f" of height {h}" if h else '')
    w = name.replace('_', ' ')
    return (w[:-2] + 'a' if w.endswith('hedron') else w + 's') if plural else w


def article(w): return ('an ' if w[0] in 'aeiou' else 'a ') + w


def family(piece):
    return 'antiprism' if piece.startswith('antiprism') else 'prism' if piece.startswith('prism') else 'platonic' if piece in PLATONIC else 'arch'


def source(tag):  # file stem: <date>-issue<N> or <date>-pr190
    date, ref = tag[:10], tag[11:]
    num = ref[5:] if ref.startswith('issue') else ref[2:]
    kind = 'issues' if ref.startswith('issue') else 'pull'
    state = 'accepted' if kind == 'pull' else ISSUES.get(num, {}).get('state', '').lower()
    return date, num, f'{UP}/{kind}/{num}', state


# every record, newest last per problem; the current one is the smallest s_full
cats = collections.defaultdict(dict)
for f in sorted(glob.glob(f'{ROOT}/records/*/n*/*.json')):
    cat = f.split(os.sep)[-3]; d = json.load(open(f)); tag = os.path.basename(f)[:-5]
    cats[cat].setdefault(d['n'], []).append((d['s_full'], tag, d))
rows = []
for cat, byn in cats.items():
    any_d = next(iter(byn.values()))[0][2]
    gains, best = [], None
    for n, hs in byn.items():
        s, tag, d = min(hs, key=lambda h: h[0]); b = None if tag.endswith('pr190') else BEFORE.get(cat, {}).get(str(n))  # the 12-04 archive already holds PR #190
        g = (b - s) / b * 100 if b else None
        if g is not None: gains.append(g)
        if best is None or (g or -1) > (best[0] or -1): best = (g, n, tag)
    refs = sorted({source(t)[1:3] + (source(t)[3],) for hs in byn.values() for _, t, _ in hs}, key=lambda r: int(r[0]))
    name = f"{solid(any_d['piece'], True)} in {article(solid(any_d['container']))}"
    rows.append(dict(cat=cat, fam=family(any_d['piece']), name=name[0].upper() + name[1:], ns=sorted(byn), gains=gains, best=best, refs=refs,
                     filed=min(source(t)[0] for hs in byn.values() for _, t, _ in hs)))
rows.sort(key=lambda r: r['name'])

# pictures: the record with the largest gain in each category, drawn by the wiki's own figure script
os.makedirs(f'{ROOT}/pictures', exist_ok=True)
missing = [r for r in rows if not os.path.exists(f"{ROOT}/pictures/{r['cat']}.png")]
if missing:
    if len(sys.argv) < 2: sys.exit(f'{len(missing)} pictures missing: pass a clone of {UP} to draw them')
    sys.path.insert(0, os.path.join(sys.argv[1], 'scripts')); import figures, matplotlib.pyplot as plt
    for r in missing:
        g, n, tag = r['best']; c = json.load(open(f"{ROOT}/records/{r['cat']}/n{n:03d}/{tag}.json"))
        fig = plt.figure(figsize=(3, 3), dpi=110); ax = fig.add_subplot(111, projection='3d'); figures.draw(ax, c, title=False)
        fig.savefig(f"{ROOT}/pictures/{r['cat']}.png", bbox_inches='tight', pad_inches=0.02, transparent=False, facecolor='white'); plt.close(fig)
        print('drew', r['cat'])

problems = sum(len(r['ns']) for r in rows); files = len(glob.glob(f'{ROOT}/records/*/n*/*.json'))
allg = [g for r in rows for g in r['gains']]
accepted = sum(1 for f in glob.glob(f'{ROOT}/records/*/n*/*pr190.json'))
opened = sorted({r[0] for x in rows for r in x['refs'] if r[2] != 'accepted'}, key=int)
today = datetime.date.today().isoformat()
pct = lambda g: f'{g:.3g}%'
span = lambda ns: ', '.join(str(x) for x in ns) if len(ns) <= 6 else f'{len(ns)} values, {ns[0]}–{ns[-1]}'
reflinks = lambda r, fmt: ' · '.join(fmt(num, url, st) for num, url, st in r['refs'])

# README
sec = []
for key, title in FAMILIES:
    fr = [r for r in rows if r['fam'] == key]
    if not fr: continue
    sec.append(f"### {title}\n\n| Problem | Picture | Records | n | Median gain | Largest gain | Filed in |\n|---|---|---:|---|---:|---:|---|")
    for r in fr:
        g, n, _ = r['best']
        sec.append(f"| [{r['name']}](records/{r['cat']}) | <img src=\"pictures/{r['cat']}.png\" width=\"110\" title=\"n = {n}\"> | {len(r['ns'])} | {span(r['ns'])} | "
                   f"{pct(statistics.median(r['gains'])) if r['gains'] else '–'} | {pct(max(r['gains'])) if r['gains'] else '–'} | "
                   f"{reflinks(r, lambda num, url, st: f'[#{num}]({url})' + (' (accepted)' if st == 'accepted' else ''))} |")
    sec.append('')
open(f'{ROOT}/README.md', 'w').write(f"""# Polyhedra in polyhedra

How small can a polyhedron be and still hold n unit copies of another? The [Polyhedra in Polyhedra wiki]({WIKI})
(repository [alejandrozu/platonic-packing]({UP})) keeps a certified archive of the best known answers for Platonic, Archimedean
and Catalan solids, prisms and antiprisms. This repository holds the {files:,} packings we submitted to it: {problems:,} problems
in {len(rows)} families, each smaller than the archive's certified value when filed. Most were first found on
[PolyPack](https://polypack.fly.dev), which hosts the same problems.

**Site: [{URL}]({URL})**

- {accepted} accepted into the archive with [PR #190]({UP}/pull/190) on 2026-12-04.
- The rest are in {len(opened)} issues filed 2026-12-04 to 2026-12-06, waiting for review as of {today}.
- Median gain {pct(statistics.median(allg))}, largest {pct(max(allg))}, against the archive at commit 1a849b3 (2026-12-04).

Records move on: the wiki has the current best. A certified packing stays true either way, as an upper bound, so every
packing here is kept with the date and issue it was filed in.

## Checking

Each record is the exact file submitted. With a clone of the wiki's repository:

```
git clone {UP}
python3 platonic-packing/certify_general.py records/cubindod/n009/2026-12-06-issue224.json
```

`certify_general.py` proves, in exact arithmetic, that every piece lies in the container and no two pieces overlap
(pieces kept at least 1e-7 apart, added with the wiki's `src/claim.py`).

## Layout

- `records/<category>/n<NNN>/<date>-issue<N>.json`: one file per submission, in the wiki's record format (piece poses
  `[x, y, z, qw, qx, qy, qz]`, container scale `s_full`). A problem submitted twice has two files; the smaller `s_full` is current.
- `data/wiki-2026-12-04.json`: the archive's values the gains are measured against.
- `pictures/<category>.png`: the record with the largest gain in each family, drawn with the wiki's `scripts/figures.py`.
- `build.py` rebuilds this README and the site.

## Method

Basin hopping over rigid-body poses, with a quadratic penalty method as the local step (container scale as a variable,
separating-plane overlap and containment penalties, L-BFGS). Starts: the archive's own records, soft-to-rigid compression,
and the n + 1 packing with one piece removed. Written with Claude.

## Licence

The records are CC BY 4.0 (credit: joegun); `build.py` is MIT. The pictures are drawn with the wiki's MIT-licensed `scripts/figures.py`.

## Problems

{chr(10).join(sec)}""")

# site
cards = []
for key, title in FAMILIES:
    fr = [r for r in rows if r['fam'] == key]
    if not fr: continue
    figs = []
    for r in fr:
        g, n, tag = r['best']
        figs.append(f'<figure><a href="{GH}/tree/main/records/{r["cat"]}"><img src="pictures/{r["cat"]}.png" width="300" height="300" loading="lazy" alt="{html.escape(r["name"])}, n = {n}"></a>'
                    f'<figcaption>{html.escape(r["name"])}<span>{len(r["ns"])} record{"s" if len(r["ns"]) > 1 else ""}'
                    + (f' · up to {pct(max(r["gains"]))} smaller' if r['gains'] else '') + '</span>'
                    f'<span>{reflinks(r, lambda num, url, st: f"<a href={chr(34)}{url}{chr(34)}>#{num}</a>")}</span></figcaption></figure>')
    cards.append(f'<h2>{title}</h2>\n<div class="grid">\n' + '\n'.join(figs) + '\n</div>')
desc = (f"{files:,} certified packings of Platonic, Archimedean and Catalan solids, prisms and antiprisms in 3D containers, "
        f"submitted to the Polyhedra in Polyhedra wiki: {problems:,} problems in {len(rows)} families.")
og = sorted(rows, key=lambda r: -(r['best'][0] or 0))[0]['cat']
open(f'{ROOT}/.nojekyll', 'w').close()
open(f'{ROOT}/index.html', 'w').write(f"""<!DOCTYPE html>
<html lang="en">
<head>
<meta charset="utf-8">
<meta name="viewport" content="width=device-width, initial-scale=1">
<meta name="robots" content="index, follow, max-image-preview:large, max-snippet:-1">
<link rel="canonical" href="{URL}">
<meta name="author" content="Jonathan Yudi Gunawan">
<meta property="og:type" content="website">
<meta property="og:url" content="{URL}">
<meta property="og:title" content="Polyhedra in polyhedra: certified packings for the Polyhedra in Polyhedra wiki">
<meta property="og:description" content="{desc}">
<meta property="og:image" content="{URL}pictures/{og}.png">
<meta name="twitter:card" content="summary">
<meta name="theme-color" content="#151515">
<script type="application/ld+json">{json.dumps({'@context': 'https://schema.org', '@type': 'Dataset', 'name': 'Polyhedra in polyhedra: certified packings for the Polyhedra in Polyhedra wiki', 'description': desc, 'url': URL, 'creator': {'@type': 'Person', 'name': 'Jonathan Yudi Gunawan', 'url': 'https://jonathangun.github.io/'}, 'isAccessibleForFree': True, 'distribution': {'@type': 'DataDownload', 'contentUrl': GH, 'encodingFormat': 'application/json'}})}</script>
<title>Polyhedra in polyhedra: certified packings for the Polyhedra in Polyhedra wiki</title>
<meta name="description" content="{desc}">
<style>
  :root {{ --fg: #1b1b1b; --muted: #6b6b6b; --line: #e6e6e6; --bg: #fdfdfc; }}
  @media (prefers-color-scheme: dark) {{ :root {{ --fg: #e8e8e6; --muted: #9a9a97; --line: #2c2c2b; --bg: #151515; }} }}
  * {{ box-sizing: border-box; }}
  body {{ margin: 0; background: var(--bg); color: var(--fg); font: 16px/1.6 ui-sans-serif, system-ui, -apple-system, "Segoe UI", sans-serif; }}
  main {{ max-width: 52rem; margin: 0 auto; padding: 3rem 1.25rem; }}
  .back {{ font-size: .85rem; color: var(--muted); }}
  h1 {{ font-size: 1.5rem; font-weight: 600; margin: 1.5rem 0 .25rem; }}
  .lede {{ color: var(--muted); margin: 0 0 1.5rem; max-width: 40rem; }}
  .stats {{ display: flex; flex-wrap: wrap; gap: 2.5rem; margin: 0 0 1rem; }}
  .stats b {{ display: block; font-size: 1.6rem; font-weight: 600; line-height: 1.2; }}
  .stats span {{ color: var(--muted); font-size: .85rem; }}
  h2 {{ font-size: .8rem; font-weight: 600; letter-spacing: .06em; text-transform: uppercase; color: var(--muted); margin: 2.5rem 0 .5rem; }}
  p, li {{ max-width: 40rem; }}
  .grid {{ display: grid; grid-template-columns: repeat(4, 1fr); gap: 1rem; margin: .75rem 0; }}
  @media (max-width: 640px) {{ .grid {{ grid-template-columns: repeat(2, 1fr); }} }}
  figure {{ margin: 0; }}
  figure img {{ width: 100%; height: auto; aspect-ratio: 1; object-fit: contain; border-radius: 8px; display: block; background: #fff; }}
  figcaption {{ font-size: .82rem; margin-top: .35rem; line-height: 1.35; }}
  figcaption span {{ color: var(--muted); display: block; font-variant-numeric: tabular-nums; }}
  .note {{ color: var(--muted); font-size: .85rem; }}
  a {{ color: inherit; text-decoration-color: var(--line); text-underline-offset: 3px; }}
  a:hover {{ text-decoration-color: currentColor; }}
  pre {{ font-size: .85rem; border: 1px solid var(--line); border-radius: 8px; padding: .75rem 1rem; overflow-x: auto; }}
  footer {{ margin-top: 3rem; padding-top: 1rem; border-top: 1px solid var(--line); font-size: .85rem; color: var(--muted); }}
  footer a {{ margin-right: 1rem; }}
</style>
</head>
<body>
<main>
  <a class="back" href="https://jonathangun.github.io/">← Jonathan Yudi Gunawan</a>
  <h1>Polyhedra in polyhedra</h1>
  <p class="lede">How small can a polyhedron be and still hold n unit copies of another? The <a href="{WIKI}">Polyhedra in Polyhedra wiki</a>
    keeps a certified archive of the best known answers. These are the packings we submitted to it, each smaller than the archive's
    value when filed and each certified in exact arithmetic. Most were first found on <a href="https://polypack.fly.dev">PolyPack</a>,
    which hosts the same problems.</p>
  <div class="stats">
    <div><b>{files:,}</b><span>packings submitted</span></div>
    <div><b>{len(rows)}</b><span>problem families</span></div>
    <div><b>{accepted}</b><span>accepted so far</span></div>
  </div>
  <p class="note">{accepted} were accepted with <a href="{UP}/pull/190">PR #190</a> on 4 December 2026; the rest are in {len(opened)} issues
    filed 4 to 6 December, waiting for review as of {today}. Records move on: the wiki has the current best, and every packing here
    is kept with the issue it was filed in. Each picture is the family's largest gain, drawn with the wiki's own figure script;
    click it for every record.</p>
{chr(10).join(cards)}
  <h2>Check it</h2>
  <pre>git clone {GH}
git clone {UP}
python3 platonic-packing/certify_general.py polyhedra-in-polyhedra/records/cubindod/n009/2026-12-06-issue224.json</pre>
  <p class="note">certify_general.py, from the wiki's repository, proves in exact arithmetic that each piece lies in the container and
    no two overlap. Search: basin hopping over rigid-body poses with a penalty-method local step. Written with Claude.</p>
  <footer><a href="{GH}">Repository</a><a href="{WIKI}">Polyhedra in Polyhedra wiki</a><a href="https://polypack.fly.dev">PolyPack</a><a href="https://jonathangun.github.io/">Other projects</a></footer>
</main>
</body>
</html>
""")
print(f'{files} files, {problems} problems, {len(rows)} families')
