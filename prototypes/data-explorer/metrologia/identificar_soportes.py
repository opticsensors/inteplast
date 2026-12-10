"""Contrasta los exportes sin intern con filas completas de cavidades y con copias idénticas."""

from collections import Counter, defaultdict
import json
from pathlib import Path
import re
import sys
from preparar_informes_oficiales import SAMPLE, reports, workbook, number, digest


def vectors(grid, width):
    """Ventanas numéricas distintas con la precisión común de los exportes (0,001)."""
    found = {}
    for i, row in enumerate(grid, 1):
        nums = [number(v) for v in row]
        for c in range(len(nums) - width + 1):
            values = nums[c : c + width]
            if None not in values and len(set(values)) >= 3:
                found.setdefault(tuple(round(v, 3) for v in values), (i, c + 1))
    return found


def main():
    root = Path(sys.argv[1]).resolve()
    out = Path(sys.argv[2])
    paths = list(reports(root))
    result = []
    originals = root.with_name("Exemples")
    for p in paths:
        if SAMPLE.search(p.stem):
            continue
        piece = p.relative_to(root).parts[1]
        paths_piece = [
            q
            for q in paths
            if q.relative_to(root).parts[1] == piece and SAMPLE.search(q.stem)
        ]
        need = defaultdict(dict)
        for tab, grid in workbook(p):
            first = next(
                (
                    [
                        (c, int(m[1]))
                        for c, v in enumerate(row)
                        if (m := re.fullmatch(r"(?:cav\.?|c)\s*(\d+)", str(v), re.I))
                    ]
                    for row in grid[:1]
                ),
                [],
            )
            if not first:
                continue
            for i, row in enumerate(grid[1:], 2):
                vec = [number(row[c]) if c < len(row) else None for c, _ in first]
                if None not in vec and len(set(vec)) >= 3:
                    need[len(vec)].setdefault(tuple(round(v, 3) for v in vec), (tab, i))
        counts = defaultdict(set)
        evidence = defaultdict(list)
        for q in paths_piece:
            n = SAMPLE.search(q.stem)[1].zfill(2)
            for sh, grid in workbook(q):
                for size, fps in need.items():
                    seen = vectors(grid, size)
                    for key in fps.keys() & seen.keys():
                        counts[n].add(key)
                        if len(evidence[n]) < 8:
                            evidence[n].append([*fps[key], q.name, sh, seen[key], key])
        copies = []
        for q in originals.rglob(p.name):
            if (
                q.is_file()
                and q.stat().st_size == p.stat().st_size
                and digest(q) == digest(p)
            ):
                copies.append(str(q.relative_to(originals)))
        summary = {
            k: len(v) for k, v in sorted(counts.items(), key=lambda x: -len(x[1]))
        }
        record = {
            "archivo": str(p),
            "sha256": digest(p),
            "pieza": piece,
            "informes_numerados": len(
                {SAMPLE.search(q.stem)[1].zfill(2) for q in paths_piece}
            ),
            "series_distintas": sum(map(len, need.values())),
            "coincidencias": summary,
            "ejemplos": dict(evidence),
            "copias_identicas": copies,
        }
        result.append(record)
        print(p.name, record["series_distintas"], summary, copies, flush=True)
    out.write_text(json.dumps(result, ensure_ascii=False, indent=2), encoding="utf8")


if __name__ == "__main__":
    main()
