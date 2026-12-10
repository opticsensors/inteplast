"""Construye y verifica el informe activo por variante y muestreo antes de publicarlo."""

import argparse
from collections import Counter, defaultdict
from functools import lru_cache
import hashlib
import itertools
import math
import json
from pathlib import Path
import re
import shutil
import sys

import xlsxwriter
from xlsxwriter.utility import xl_col_to_name
from normalizar_informes import reports, digest

sys.path.insert(0, str(Path(__file__).resolve().parents[3] / "backend"))
from app.ingestion.measurement_tables import (
    workbook,
    report_rows,
    header_label,
    cavity_label,
    number,
    cavity_series,
    identity_flags,
)
from app.ingestion.reference_report import HEADERS, MARKER

SAMPLE = re.compile(r"(?:intern|int|sample|muestreo)[ ._-]*(\d+)", re.I)
CELL = re.compile(r"([A-Z]+)(\d+)")
SET = re.compile(r"\bset\s*(?:no\.?|nr\.?)?\s*(\d+)\b", re.I)
PRESS = re.compile(r"(?<![\d.,])(\d+(?:[.,]\d+)?)\s*bars?\b", re.I)


def text(v):
    return "" if v is None else str(v).strip()


def at(row, c):
    return row[c] if c < len(row) else ""


@lru_cache(maxsize=1024)
def column(letters):
    n = 0
    for ch in letters:
        n = 26 * n + ord(ch) - 64
    return n - 1


def source_tables(book):
    tables = {}
    for name, g in book:
        for i, row in enumerate(g[:45]):
            labels = [header_label(v) for v in row]
            if "nominal" not in labels or "equipment" not in labels:
                continue
            nominal = labels.index("nominal")
            ids = [
                j
                for j in range(nominal)
                if any(
                    header_label(at(line, j)).strip(".:")
                    in {"nr", "number", "no", "nº", "numero"}
                    for line in (row, g[max(0, i - 1)])
                )
            ]
            if len(ids) != 1:
                continue
            tables[name] = (g, i, labels, ids[0])
            break
    return tables


def supplement(tables, known, audit, piece):
    """Recuperar rótulos explícitos; los valores sin identidad permanecen sin confirmar."""
    for name, (g, i, labels, idcol) in tables.items():
        nom = labels.index("nominal")
        equipment = labels.index("equipment")
        row = g[i]
        columns = []
        for c, h in enumerate(row[equipment + 1 :], equipment + 1):
            cv, _ = cavity_label(text(h))
            if (
                cv
                or re.fullmatch(r"\d+(?:\.0)?", text(h))
                or text(h) == "Cavidad sin identificar"
            ):
                columns.append((c, cv))
        if (
            not columns
            and name.strip().upper() == "DR"
            and not text(at(row, equipment + 1))
        ):
            columns = [(equipment + 1, "")]
        if not columns:
            continue
        prior = None
        for j, data in enumerate(g[i + 1 :], i + 1):
            nominal = number(at(data, nom))
            if nominal is None:
                prior = None
                continue
            raw = text(at(data, idcol)).removesuffix(".0")
            official = re.fullmatch(
                r"N?(\d+(?:[.-]\d+)*(?:[. -]?[A-Za-z]+)?)", raw, re.I
            )
            side = text(at(data, labels.index("ltr"))) if "ltr" in labels else ""
            inherited = False
            if (
                not raw
                and prior
                and side.isdigit()
                and prior[1].isdigit()
                and int(side) == int(prior[1]) + 1
                and nominal == prior[2]
            ):
                official = prior[0]
                inherited = bool(official)
            prior = (official, side, nominal)
            for c, cv in columns:
                addr = f"{xl_col_to_name(c)}{j+1}"
                v = at(data, c)
                if (name, addr) in known or v in (None, ""):
                    continue
                if number(v) is None and not re.fullmatch(
                    r"GO|NO\s*GO|NOK|OK|ROZA|NP|P|R", text(v), re.I
                ):
                    continue

                def get(h):
                    return at(data, labels.index(h)) if h in labels else ""

                state = "sin_confirmar"
                marks = ["lectura_recuperada"]
                evidence = audit.cells.get((name, j + 1, c + 1), {})
                source_flags, _ = identity_flags(g, piece)
                marks.extend(source_flags)
                if (
                    name.strip().upper() == "FAI"
                    and official
                    and not inherited
                    and cv
                    and not source_flags
                    and not audit.random_sheets
                    and not evidence
                    and number(v) not in (0, None)
                    and text(get("equipment")).upper() not in ("", "IMPOSED")
                ):
                    state = "medicion"
                    marks.append("referencia_FAI_de_trabajo")
                if evidence:
                    marks.extend(evidence.get("flags", []))
                    if evidence.get("provenance_state") == "generado":
                        state = "generado"
                if inherited:
                    marks.append("cota_interpolada_por_secuencia_LTR")
                yield {
                    "_sheet": name,
                    "_cell": addr,
                    "_cavity": cv or "sin-cavidad",
                    "_condition": "",
                    "_variant": "",
                    "_revision": "",
                    "numbers": ["N" + official[1]] if official else [],
                    "nominal": nominal,
                    "tol_inf": number(get("tol-")),
                    "tol_sup": number(get("tol +")),
                    "evaluation": text(get("type")),
                    "element": text(get("equipment")),
                    "unit": "",
                    "value": number(v),
                    "original_value": v,
                    "flags": marks
                    + ([] if official else ["cota_sin_identificar"])
                    + ([] if cv else ["columna_sin_cavidad"]),
                    "provenance_state": state,
                    "idx": j + 1,
                }


def contexts(tables):
    out = {}
    for name, (g, h, labels, _) in tables.items():
        anchors = [(c, text(v)) for c, v in enumerate(g[h - 1] if h else []) if text(v)]
        cols = {}
        current = ""
        first = None
        for c, v in enumerate(g[h]):
            cv, _ = cavity_label(text(v))
            if not cv:
                current = ""
                continue
            if first is None:
                first = cv
            direct = dict(anchors).get(c, "")
            if direct or cv == first:
                current = direct
            cols[c] = current
        bands = []
        for j, data in enumerate(g[h + 1 :], h + 1):
            if (
                any(cavity_label(text(v))[0] for v in data)
                and j > 0
                and not text(at(data, labels.index("nominal")))
            ):
                prev = g[j - 1]
                band = " ".join(dict.fromkeys(text(v) for v in prev if text(v)))
                if PRESS.search(band):
                    bands.append((j, band))
        out[name] = (cols, bands)
    return out


def priority(p):
    # Convención de trabajo. El original interno sin sufijo tiene prioridad.
    m = SAMPLE.search(p.stem)
    suffix = p.stem[m.end() :].strip(" ._-").casefold()
    return (
        bool(suffix),
        bool(re.search(r"old|obsolete", suffix)),
        p.suffix.lower() == ".xlsm",
        len(p.parts),
        p.suffix.lower() != ".xlsx",
        p.as_posix().casefold(),
    )


def repeated_flags(groups):
    families = defaultdict(list)
    for (piece, variant, _), paths in groups.items():
        families[piece, variant].extend(paths)
    found = defaultdict(dict)
    for (piece, _), paths in families.items():
        sources = defaultdict(set)
        candidates = defaultdict(list)
        for path in paths:
            _, rows = report_rows(workbook(path), part_code=piece)
            for signature, _rows in cavity_series(rows):
                sources[signature].add(path)
            for signature, group in cavity_series(
                [r for r in rows if "measurement_context" in r]
            ):
                candidates[signature].extend(
                    (path, r["_sheet"], r["_cell"])
                    for r in group
                    if r["provenance_state"] == "medicion"
                )
        for signature, items in candidates.items():
            for path, tab, cell in items:
                other = sorted(sources[signature] - {path})
                if other:
                    found[str(path)][tab + "!" + cell] = other[0].name
    return found


def write_book(target, piece, variant, sample, paths, section, repeated, *, component_sheets=None):
    book = xlsxwriter.Workbook(
        target,
        {
            "constant_memory": True,
            "strings_to_formulas": False,
            "strings_to_urls": False,
        },
    )
    header = book.add_format(
        {"bold": True, "bg_color": "#17485C", "font_color": "white", "text_wrap": True}
    )
    toc = book.add_worksheet("INFORME")
    toc.set_column(0, 0, 23)
    toc.set_column(1, 1, 80)
    toc.set_column(2, 2, 68)
    for i, line in enumerate(
        (
            (MARKER,),
            ("Pieza", piece),
            ("Variante", variant),
            ("Muestreo", sample),
            ("Función", "Archivo de origen", "SHA-256"),
        )
    ):
        toc.write_row(i, 0, line, header if i in (0, 4) else None)
    all_seen = set()
    used = set()
    counts = Counter()
    sources = []
    expected = Counter()
    for rank, p in enumerate(paths):
        relative = p.relative_to(section.parent).as_posix()
        toc.write_row(
            5 + rank,
            0,
            (
                "Referencia de trabajo" if not rank else "Fuente complementaria",
                relative,
                digest(p),
            ),
        )
        sheets = workbook(p)
        tables = source_tables(sheets)
        ctx = contexts(tables)
        doc_revision, rows = report_rows(sheets, part_code=piece, component_sheets=component_sheets)
        known = {(r["_sheet"], r["_cell"]) for r in rows}
        rows.extend(supplement(tables, known, sheets.audit, piece))
        grids = dict(sheets)
        if rank == 0:
            hs = book.add_worksheet("HISTORY")
            hgrid = next((grid for n, grid in sheets if n.upper() == "HISTORY"), [])
            for j, data in enumerate(hgrid):
                hs.write_row(j, 0, data, header if j == 5 else None)
            hs.set_column(0, 4, 20)
            hs.set_column(5, 5, 72)
        per_sheet = defaultdict(list)
        for r in rows:
            per_sheet[r["_sheet"]].append(r)
        src_count = Counter()
        for tab, observations in per_sheet.items():
            raw = grids[tab]
            table = tables.get(tab)
            colctx, bands = ctx.get(tab, ({}, []))
            packed = defaultdict(dict)
            seen_this = set()
            for r in observations:
                addr = r["_cell"]
                letters, rownum = CELL.fullmatch(addr).groups()
                j = int(rownum) - 1
                c = column(letters)
                cv = r.get("_cavity") or "sin-cavidad"
                original = r.get("original_value")
                value = r["value"] if r["value"] is not None else original
                if value in ("", None):
                    value = "Sin valor"
                code = next(iter(r["numbers"]), "")
                level = r.get("_revision") or doc_revision
                condition = r.get("_condition", "")
                scope = colctx.get(c, "")
                for start, band in reversed(bands):
                    if start < j:
                        scope = band
                        break
                setting = SET.search(scope)
                pressure = PRESS.search(scope)
                setting = "SET " + setting[1] if setting else ""
                pressure = pressure[1].replace(",", ".") + " bar" if pressure else ""
                other = (
                    scope
                    if (scope and (SET.sub("", PRESS.sub("", scope)).strip(" /-+")))
                    else ""
                )
                if not other and not setting and not pressure:
                    other = condition
                state = r["provenance_state"]
                flags = list(r["flags"])
                if setting and "bloque_secundario_sin_contexto" in flags:
                    flags.remove("bloque_secundario_sin_contexto")
                    if (
                        not flags
                        and state == "sin_confirmar"
                        and r["value"] is not None
                    ):
                        state = "medicion"
                if tab + "!" + addr in repeated.get(str(p), {}):
                    if state == "medicion":
                        state = "sin_confirmar"
                    flags.append("serie_repetida_en_otro_informe")
                ltr = ""
                if table and "ltr" in table[2]:
                    ltr = text(at(raw[j], table[2].index("ltr")))
                if not code or cv == "sin-cavidad":
                    state = "sin_confirmar" if state == "medicion" else state
                variant_label = r.get("_variant", "")
                sig = (
                    tab.casefold(),
                    addr,
                    code,
                    cv,
                    level,
                    setting,
                    pressure,
                    other,
                    variant_label,
                    value,
                    r["nominal"],
                    r["tol_sup"],
                    r["tol_inf"],
                    r["evaluation"],
                    r["element"],
                    state,
                    tuple(flags),
                )
                if rank and sig in all_seen:
                    src_count["repetidas"] += 1
                    continue
                seen_this.add(sig)
                if rank:
                    if state == "medicion":
                        state = "sin_confirmar"
                    flags.append("fuente_complementaria")
                # El ordinal distingue evaluaciones; no asigna un número de plano ausente.
                key = (
                    code or "Sin identificar",
                    ltr,
                    r["evaluation"],
                    r["nominal"],
                    r["tol_sup"],
                    r["tol_inf"],
                    r["element"],
                    r["unit"],
                    level,
                    setting,
                    pressure,
                    other,
                    variant_label,
                    state,
                    "|".join(flags),
                    j + 1,
                    r["idx"],
                )
                packed[key][(c, cv)] = value
                expected[(code, cv, str(value), state)] += 1
                src_count["conservadas"] += 1
            all_seen.update(seen_this)
            if not packed:
                continue
            label = re.sub(r"[\[\]:*?/\\]", " ", tab).strip("' ")
            base = ("DR_" + label)[:27]
            name = base
            seq = 1
            while name.casefold() in used:
                seq += 1
                name = f"{base}_{seq}"
            used.add(name.casefold())
            ws = book.add_worksheet(name)
            ws.freeze_panes(6, 3)
            ws.set_column(0, 7, 13)
            ws.set_column(8, 16, 19)
            ws.set_column(17, 250, 13)
            ws.write_row(0, 0, ("Informe dimensional", piece + "-" + variant), header)
            ws.write_row(1, 0, ("Archivo de origen", relative))
            ws.write_row(2, 0, ("Hoja de origen", tab))
            ws.write_row(3, 0, ("Muestreo", sample))
            cols = sorted(
                set(itertools.chain.from_iterable(v.keys() for v in packed.values()))
            )
            ws.write(4, 0, "Columna de origen")
            for n, (c, _) in enumerate(cols, len(HEADERS)):
                ws.write(4, n, xl_col_to_name(c))
            ws.write_row(
                5,
                0,
                list(HEADERS)
                + [
                    (
                        "Cav." + cv[1:]
                        if re.fullmatch(r"c\d+", cv)
                        else "Lectura " + xl_col_to_name(c)
                    )
                    for c, cv in cols
                ],
                header,
            )
            pos = {key: n for n, key in enumerate(cols, len(HEADERS))}
            for j, (key, values) in enumerate(packed.items(), 6):
                ws.write_row(j, 0, key)
                for k, v in values.items():
                    ws.write(j, pos[k], v)
            ws.autofilter(5, 0, 5 + len(packed), len(HEADERS) + len(cols) - 1)
        sources.append(
            {
                "ruta": str(p),
                "sha256": digest(p),
                "papel": "referencia" if not rank else "complementaria",
                **src_count,
            }
        )
        counts.update(src_count)
    book.close()
    from cabecera_presion import format_pressure
    format_pressure(target)
    _, actual = report_rows(workbook(target), part_code=piece)

    def check_values(items):
        groups = defaultdict(list)
        for code, cv, v, state in items:
            n = number(v)
            groups[code, cv, state, "number" if n is not None else "text"].append(
                n if n is not None else str(v)
            )
        return {key: sorted(v) for key, v in groups.items()}

    wanted = check_values(expected.elements())
    check = check_values(
        (
            next(iter(r["numbers"]), ""),
            r["_cavity"],
            r["original_value"],
            r["provenance_state"],
        )
        for r in actual
    )
    if wanted.keys() != check.keys():
        raise ValueError(f"{target.name}: cambio en cotas, cavidades o estados")
    for key, values in wanted.items():
        obtained = check[key]
        if len(values) != len(obtained) or any(
            not (
                math.isclose(v, w, rel_tol=2e-15, abs_tol=1e-15)
                if key[-1] == "number"
                else v == w
            )
            for v, w in zip(values, obtained)
        ):
            raise ValueError(f"{target.name}: cambio de valores en {key}")
    return sources, dict(counts)


def verify_and_index(root, plan):
    sections = defaultdict(list)
    for entry in plan["informes"]:
        section = Path(entry["seccion"])
        active = Path(entry["destino"])
        if digest(active) != entry["sha256"]:
            raise ValueError(f"Informe activo distinto: {active}")
        sections[section].append(
            f"\n## Variante {entry['variante']} · Muestreo {entry['muestreo']}\n\nInforme activo: [{active.name}](<{active.relative_to(section).as_posix()}>).\n"
        )
        for source in entry["fuentes"]:
            archive = (
                section
                / "Revisiones anteriores"
                / Path(source["ruta"]).relative_to(section)
            )
            if digest(archive) != source["sha256"]:
                raise ValueError(f"Fuente archivada distinta: {archive}")
            sections[section].append(
                f"- {source['papel'].capitalize()}: [{archive.name}](<{archive.relative_to(section).as_posix()}>)."
            )
    for item in plan["sin_muestreo"]:
        p = Path(item["ruta"])
        section = next(a for a in p.parents if "metrol" in a.name.lower())
        archive = section / item["destino_soporte"] / p.name
        if digest(archive) != item["sha256"]:
            raise ValueError(f"Soporte distinto: {archive}")
        scores = ", ".join(
            f"intern.{k} ({v})" for k, v in item["coincidencias"].items()
        )
        sections[section].append(
            f"\n### Soporte {archive.name}\n\n[{item['destino_soporte']}](<{archive.relative_to(section).as_posix()}>). De {item['series_distintas']} series distintas, coinciden {scores or 'cero'}. La atribución es una aproximación."
        )
    actual = set(reports(root))
    expected = {Path(entry["destino"]) for entry in plan["informes"]}
    if expected != actual:
        raise ValueError(f"Diferencias en carpeta activa: {expected ^ actual}")
    for section, lines in sections.items():
        (section / "Índice de informes.md").write_text(
            "# Informes de metrología\n\nLos enlaces distinguen el informe de trabajo y sus fuentes archivadas.\n"
            + "\n".join(lines)
            + "\n",
            encoding="utf8",
        )


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("raiz", type=Path)
    parser.add_argument("auditoria", type=Path)
    parser.add_argument("--publicar", action="store_true")
    args = parser.parse_args()
    root = args.raiz.resolve()
    audit = args.auditoria.resolve()
    if root.name != "Exemples reestructurados" or audit.is_relative_to(root):
        raise ValueError("Destino incorrecto")
    audit.mkdir(parents=True, exist_ok=True)
    manifest = audit / "manifiesto.json"
    if not manifest.exists():
        groups = defaultdict(list)
        unknown = []
        for p in reports(root):
            piece = p.relative_to(root).parts[1]
            m = SAMPLE.search(p.stem)
            if not m:
                unknown.append(str(p))
                continue
            v = re.match(r"\D*\d{4}[-_](\d\d)", p.stem)
            groups[piece, v[1] if v else "00", m[1].zfill(2)].append(p)
        risk_file = audit / "series-repetidas.json"
        if not risk_file.exists():
            risk_file.write_text(
                json.dumps(repeated_flags(groups), ensure_ascii=False), encoding="utf8"
            )
        repeated = json.loads(risk_file.read_text(encoding="utf8"))
        plan = []
        cache = audit / "verificados"
        cache.mkdir(exist_ok=True)
        for (piece, var, sample), paths in sorted(groups.items()):
            primary, *rest = sorted(paths, key=priority)
            section = next(a for a in primary.parents if "metrol" in a.name.lower())
            filename = f"{piece}-{var}_intern.{sample}.xlsx"
            target = cache / filename
            record = cache / (filename + ".json")
            if record.exists():
                entry = json.loads(record.read_text(encoding="utf8"))
                if (
                    not target.exists()
                    or digest(target) != entry["sha256"]
                    or any(
                        digest(Path(s["ruta"])) != s["sha256"] for s in entry["fuentes"]
                    )
                ):
                    raise ValueError(f"Ha cambiado {target.name} o alguna fuente")
            else:
                sources, counts = write_book(
                    target, piece, var, sample, [primary, *rest], section, repeated
                )
                entry = {
                    "pieza": piece,
                    "variante": var,
                    "muestreo": sample,
                    "seccion": str(section),
                    "destino": str(primary.parent / filename),
                    "preparado": str(target),
                    "sha256": digest(target),
                    "fuentes": sources,
                    **counts,
                }
                record.write_text(
                    json.dumps(entry, ensure_ascii=False), encoding="utf8"
                )
            plan.append(entry)
        manifest.write_text(
            json.dumps(
                {
                    "informes": plan,
                    "sin_muestreo": [
                        {"ruta": s, "sha256": digest(Path(s))} for s in unknown
                    ],
                },
                ensure_ascii=False,
                indent=2,
            ),
            encoding="utf8",
        )
    if args.publicar:
        plan = json.loads(manifest.read_text(encoding="utf8"))
        if plan["sin_muestreo"]:
            candidates = audit / "soportes.json"
            if not candidates.exists():
                import subprocess

                subprocess.run(
                    [
                        sys.executable,
                        "-B",
                        str(Path(__file__).with_name("identificar_soportes.py")),
                        str(root),
                        str(candidates),
                    ],
                    check=True,
                )
            evidence = {
                r["archivo"]: r
                for r in json.loads(candidates.read_text(encoding="utf8"))
            }
            for item in plan["sin_muestreo"]:
                r = evidence[item["ruta"]]
                if r["sha256"] != item["sha256"]:
                    raise ValueError("Ha cambiado el soporte comparado")
                scores = r["coincidencias"]
                top = max(scores.values(), default=0)
                best = sorted(k for k, v in scores.items() if v == top)
                if len(best) > 1:
                    label = "Muestreos candidatos " + "-".join(best)
                elif best:
                    runner = max(
                        (v for k, v in scores.items() if k != best[0]), default=0
                    )
                    strong = (
                        top >= 5
                        and top * 2 > r["series_distintas"]
                        and top >= 2 * runner
                    )
                    label = (
                        "Muestreo inferido " if strong else "Posible muestreo "
                    ) + best[0]
                else:
                    label = "Sin muestreo identificado"
                item["destino_soporte"] = "Soportes/" + label
                item["coincidencias"] = scores
                item["series_distintas"] = r["series_distintas"]
            manifest.write_text(
                json.dumps(plan, ensure_ascii=False, indent=2), encoding="utf8"
            )

        def archive(p, section, sha, sub):
            dst = (
                section
                / sub
                / (p.name if sub.startswith("Soportes/") else p.relative_to(section))
            )
            if dst.exists():
                if digest(dst) != sha:
                    raise ValueError(f"Conflicto en archivo {dst}")
                if not p.exists() or digest(p) != sha:
                    return
                raise ValueError(f"Dos fuentes idénticas en {p} y {dst}")
            if digest(p) != sha:
                raise ValueError(f"Fuente modificada: {p}")
            dst.parent.mkdir(parents=True, exist_ok=True)
            p.rename(dst)

        for e in plan["informes"]:
            dest = Path(e["destino"])
            stage = Path(e["preparado"])
            section = Path(e["seccion"])
            if digest(stage) != e["sha256"]:
                raise ValueError(str(stage))
            if dest.exists() and digest(dest) == e["sha256"]:
                continue
            if dest.exists() and str(dest) not in [s["ruta"] for s in e["fuentes"]]:
                raise ValueError(str(dest))
            tmp = dest.with_suffix(".normalizando")
            shutil.copyfile(stage, tmp)
            if digest(tmp) != e["sha256"]:
                raise ValueError(str(tmp))
            for s in e["fuentes"]:
                archive(Path(s["ruta"]), section, s["sha256"], "Revisiones anteriores")
            tmp.replace(dest)
        for s in plan["sin_muestreo"]:
            p = Path(s["ruta"])
            section = next(a for a in p.parents if "metrol" in a.name.lower())
            archive(p, section, s["sha256"], s["destino_soporte"])
        verify_and_index(root, plan)
    print(manifest)


if __name__ == "__main__":
    main()
