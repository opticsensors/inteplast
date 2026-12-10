"""Normaliza cabeceras explícitas en la copia reestructurada. Windows, Excel y Python.

Uso: python normalizar_informes.py RAIZ DIRECTORIO_AUDITORIA [--aplicar]
La auditoría y los originales recuperables quedan fuera de la raíz importada.
"""

import argparse
from collections import Counter
import hashlib
import json
import os
from pathlib import Path
import re
import shutil
import tempfile
import warnings

import openpyxl
import xlrd
import win32com.client

PRESSURE = re.compile(r"(\d+(?:[.,]\d+)?)\s*(?:bars?|b)", re.I)
TAB_PRESSURE = re.compile(
    r"DR[ _(-]*(?:CMM[ _-]*)?(\d+(?:[.,]\d+)?)\s*(?:bars?|b)\)?", re.I
)
CAVITY = re.compile(r"cav(?:ity)?\.?\s*([1-9]\d*)", re.I)


def digest(path):
    return hashlib.sha256(path.read_bytes()).hexdigest()


def reports(root):
    for piece in sorted(root.glob("*/*")):
        if not piece.is_dir() or not re.fullmatch(r"\d{4}", piece.name):
            continue
        for section in piece.iterdir():
            if not section.is_dir() or "metrol" not in section.name.lower():
                continue
            internal = section / "Interns"
            paths = internal.rglob("*") if internal.is_dir() else section.iterdir()
            for path in sorted(paths):
                parents = path.relative_to(section).parts[:-1]
                if any(
                    p.casefold().startswith(("support", "soport", "suport"))
                    or p.casefold()
                    in {"customer", "customers", "revisiones anteriores"}
                    for p in parents
                ):
                    continue
                if path.suffix.lower() in {
                    ".xls",
                    ".xlsx",
                    ".xlsm",
                } and not path.name.startswith("~$"):
                    yield path


def read(path):
    if path.suffix.lower() == ".xls":
        book = xlrd.open_workbook(path, on_demand=True)
        try:
            return {
                s.name: [s.row_values(r) for r in range(s.nrows)] for s in book.sheets()
            }
        finally:
            book.release_resources()
    book = openpyxl.load_workbook(path, read_only=True, data_only=True)
    try:
        return {s.title: list(s.values) for s in book}
    finally:
        book.close()


def val(row, c):
    return row[c] if c < len(row) else None


def label(value):
    return str(value or "").strip()


def plan(sheets, path):
    edits = []
    for name, grid in sheets.items():
        for r, row in enumerate(grid[:12]):
            for c, heading in enumerate(row[:-1]):
                text = label(heading).lower()
                is_revision = "nivel plano" in text or (
                    "drawing" in text and "level" in text
                )
                value = row[c + 1]
                if (
                    is_revision
                    and type(value) in (float, int)
                    and float(value).is_integer()
                ):
                    edits.append(
                        (
                            name,
                            r,
                            c + 1,
                            str(int(value)),
                            "revisión del plano como texto",
                        )
                    )
        tab = TAB_PRESSURE.fullmatch(name.strip())
        for r, row in enumerate(grid):
            labels = [label(v).lower() for v in row]
            if r == 0 or not {"nominal", "target"}.intersection(labels):
                continue
            cavs = [(c, CAVITY.fullmatch(label(v))) for c, v in enumerate(row)]
            cavs = [(c, m[1]) for c, m in cavs if m]
            if not cavs:
                continue
            for c, num in cavs:
                new = "Cav." + num
                if row[c] != new:
                    edits.append((name, r, c, new, "rótulo de cavidad"))
                upper = val(grid[r - 1], c)
                pressure = PRESSURE.fullmatch(label(upper))
                if pressure and upper != pressure[1] + " bar":
                    edits.append(
                        (name, r - 1, c, pressure[1] + " bar", "unidad de presión")
                    )
                elif isinstance(upper, str) and not pressure:
                    # Conservar temperatura, fases, tiempos, SET y tonelaje en el mismo grupo.
                    normalized = re.sub(r"(\d)\s*bars?\b", r"\1 bar", upper, flags=re.I)
                    if normalized != upper:
                        edits.append(
                            (
                                name,
                                r - 1,
                                c,
                                normalized,
                                "unidad de presión en condición compuesta",
                            )
                        )
            # Una sola serie contigua de cavidades, sin condiciones que se puedan tapar.
            cols = [c for c, _ in cavs]
            if (
                tab
                and len(set(n for _, n in cavs)) == len(cavs)
                and cols == list(range(cols[0], cols[-1] + 1))
                and all(not label(val(grid[r - 1], c)) for c in cols)
            ):
                edits.append(
                    (
                        name,
                        r - 1,
                        cols[0],
                        tab[1] + " bar",
                        "presión explícita de la pestaña",
                    )
                )
            nr = next((i for i, v in enumerate(labels) if v in {"nr", "nr."}), None)
            if nr is None:
                nr = next(
                    (
                        i
                        for i, v in enumerate(grid[r - 1])
                        if label(v).lower() in {"nr", "nr."} and not label(val(row, i))
                    ),
                    None,
                )
            if nr is None or "ltr" not in labels:
                continue
            side = labels.index("ltr")
            nom = next(i for i, v in enumerate(labels) if v in {"nominal", "target"})
            for j in range(r + 2, len(grid)):
                a, b = grid[j - 1], grid[j]
                if (
                    label(val(b, nr))
                    or label(val(b, side)).upper() != "RIGHT"
                    or label(val(a, side)).upper() != "LEFT"
                ):
                    continue
                if (
                    re.fullmatch(r"\d+(?:[.-]\d+)*", label(val(a, nr)))
                    and val(a, nom) == val(b, nom)
                    and all(
                        val(a, i) == val(b, i)
                        for i, h in enumerate(labels)
                        if h in {"type", "tol +", "tol-", "equipment"}
                    )
                    and isinstance(val(b, nom), (float, int))
                    and any(isinstance(val(b, c), (float, int)) for c in cols)
                ):
                    edits.append((name, j, nr, val(a, nr), "cota del par LEFT/RIGHT"))
    sample = re.search(r"(?:intern|int)[._ -]*(\d+)", path.stem, re.I)
    if sample and not any(s.strip().upper() == "HISTORY" for s in sheets):
        # Solo añadir HISTORY a un informe con un muestreo explícito y datos dimensionales.
        if any(
            any(
                label(v).lower() in {"nominal", "target"} or CAVITY.fullmatch(label(v))
                for v in row
            )
            for grid in sheets.values()
            for row in grid[:40]
        ):
            headings = [
                "Date",
                "Engin. Change Level",
                "Document affected",
                "Document nº / revision",
                "Responsable",
                "Remarks",
            ]
            edits.extend(
                ("HISTORY", 5, c, h, "cabecera de HISTORY")
                for c, h in enumerate(headings)
            )
            edits.append(
                (
                    "HISTORY",
                    6,
                    0,
                    "INFORME " + str(int(sample[1])),
                    "bloque de muestreo",
                )
            )
            for name, grid in sheets.items():
                if len(grid) <= 1:
                    continue
                note = label(val(grid[1], 0))
                if re.fullmatch(
                    r"només la cavitat \d+ s'ha modificat d'acord al pla de correccions .+",
                    note,
                    re.I,
                ):
                    edits.append(
                        (
                            "HISTORY",
                            7,
                            5,
                            note,
                            "observación literal de " + name + "!A2",
                        )
                    )
                    break
    return list(dict.fromkeys(edits))


def comparable(grid):
    return {
        (r, c): v
        for r, row in enumerate(grid)
        for c, v in enumerate(row)
        if v is not None and v != ""
    }


def apply(excel, path, relative, audit, sheets, edits, original):
    with tempfile.TemporaryDirectory() as work:
        candidate = Path(work) / path.name
        shutil.copyfile(path, candidate)
        book = excel.Workbooks.Open(
            str(candidate),
            UpdateLinks=0,
            ReadOnly=True,
            IgnoreReadOnlyRecommended=True,
            AddToMru=False,
        )
        try:
            excel.Calculation = -4135
            excel.CalculateBeforeSave = False
            if "HISTORY" not in sheets and any(e[0] == "HISTORY" for e in edits):
                history = book.Worksheets.Add(
                    After=book.Worksheets(book.Worksheets.Count)
                )
                history.Name = "HISTORY"
                history.Range("A6:F6").Font.Bold = True
                history.Columns("A:F").ColumnWidth = 22
                history.Columns("F").ColumnWidth = 62
                history.Range("F8").WrapText = True
            for idx, (name, r, c, new, rule) in enumerate(edits):
                cell = book.Worksheets(name).Cells(r + 1, c + 1)
                if cell.HasFormula or (
                    cell.MergeCells
                    and cell.MergeArea.Cells(1, 1).Address != cell.Address
                ):
                    raise ValueError(
                        f"celda protegida por fórmula o combinación: {name} {cell.Address}"
                    )
                if rule == "revisión del plano como texto":
                    printed = str(cell.Text).strip()
                    if not re.fullmatch(r"\d+", printed) or int(printed) != int(new):
                        raise ValueError(
                            f"revisión con formato ambiguo: {name} {cell.Address}"
                        )
                    new = printed
                    edits[idx] = (name, r, c, new, rule)
                    cell.NumberFormat = "@"
                cell.Value2 = new
            candidate = Path(work) / ("resultado" + path.suffix)
            book.SaveCopyAs(str(candidate))
        finally:
            book.Close(False)
        result = read(candidate)
        if "HISTORY" not in sheets and any(e[0] == "HISTORY" for e in edits):
            if [name for name in result if name != "HISTORY"] != list(
                sheets
            ) or "HISTORY" not in result:
                raise ValueError("cambio inesperado de hojas al añadir HISTORY")
            sheets = {name: sheets.get(name, []) for name in result}
        if list(sheets) != list(result):
            raise ValueError("cambio inesperado de hojas")
        for name, data in sheets.items():
            expected = comparable(data)
            for s, r, c, new, _ in edits:
                if s == name:
                    expected[r, c] = new
            if expected != comparable(result[name]):
                raise ValueError(f"Excel alteró otras celdas al guardar: {name}")
        backup = audit / "originales" / relative
        backup.parent.mkdir(parents=True, exist_ok=True)
        if not backup.exists():
            shutil.copyfile(path, backup)
        if digest(backup) != original or digest(path) != original:
            raise ValueError("el fichero de partida ha cambiado")
        # Sustitución atómica en el mismo volumen; nunca abrir el original con Excel.
        os.replace(candidate, path)


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("raiz", type=Path)
    parser.add_argument("auditoria", type=Path)
    parser.add_argument("--aplicar", action="store_true")
    parser.add_argument(
        "--libro", action="append", help="Limitar la ejecución a este nombre exacto"
    )
    args = parser.parse_args()
    root, audit = args.raiz.resolve(), args.auditoria.resolve()
    if root.name != "Exemples reestructurados" or audit.is_relative_to(root):
        parser.error("Se requiere la copia reestructurada y una auditoría exterior")
    audit.mkdir(parents=True, exist_ok=True)
    excel = None
    counts = Counter()
    try:
        if args.aplicar:
            excel = win32com.client.DispatchEx("Excel.Application")
            excel.AutomationSecurity = 3
            excel.EnableEvents = excel.DisplayAlerts = excel.Visible = False
            excel.AskToUpdateLinks = False
            excel.Workbooks.Add()
            excel.Calculation = -4135
            excel.CalculateBeforeSave = False
        with (audit / ("aplicacion.jsonl" if args.aplicar else "plan.jsonl")).open(
            "a", encoding="utf8"
        ) as log:
            for path in reports(root):
                if args.libro and path.name not in args.libro:
                    continue
                rel = path.relative_to(root)
                record = {"libro": str(rel)}
                try:
                    record["antes"] = digest(path)
                    sheets = read(path)
                    edits = plan(sheets, path)
                    if any(e[4] == "revisión del plano como texto" for e in edits):
                        import sys

                        sys.path.insert(
                            0, str(Path(__file__).resolve().parents[3] / "backend")
                        )
                        from app.ingestion.formula_flags import inspect_formulas

                        formulas = inspect_formulas(path).cells
                        linked = [
                            e
                            for e in edits
                            if e[4] == "revisión del plano como texto"
                            and (e[0], e[1] + 1, e[2] + 1) in formulas
                        ]
                        record["revisiones_con_formula_conservada"] = linked
                        edits = [e for e in edits if e not in linked]
                    record["cambios"] = edits
                    record["estado"] = "sin cambio automático"
                    if edits:
                        record["estado"] = "propuesto"
                        if args.aplicar:
                            apply(
                                excel, path, rel, audit, sheets, edits, record["antes"]
                            )
                            record.update(estado="aplicado", despues=digest(path))
                except Exception as exc:
                    record.update(estado="pendiente", motivo=str(exc))
                counts[record["estado"]] += 1
                log.write(json.dumps(record, ensure_ascii=False, default=str) + "\n")
                log.flush()
    finally:
        if excel is not None:
            excel.Quit()
    print(dict(counts))


if __name__ == "__main__":
    warnings.filterwarnings("ignore", category=UserWarning, module="openpyxl")
    main()
