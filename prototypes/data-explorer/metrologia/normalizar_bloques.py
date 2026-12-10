"""Segunda pasada. Sitúa presiones explícitas sobre las cavidades y separa los bloques verticales.

Uso: python normalizar_bloques.py RAIZ AUDITORIA [--aplicar]
Las filas insertadas y sus coordenadas originales figuran en bloques.jsonl.
"""

import argparse
from collections import Counter
import json
import os
from pathlib import Path
import re
import shutil
import tempfile
import warnings

import win32com.client
from normalizar_informes import CAVITY, comparable, digest, label, read, reports, val

PRESS = re.compile(r"(\d+(?:[.,]\d+)?)\s*(?:bars?|b)\.?", re.I)
VERTICAL = re.compile(
    r"(?:(?:no\s+)?humid\w*\s*-\s*)?(\d+)\s*bars?(?:\s*/\s*\d+(?:[.,]\d+)?\s*s\s*cooling)?",
    re.I,
)


def blocks(sheets):
    result = []
    for sheet, grid in sheets.items():
        headers = [
            (r, row)
            for r, row in enumerate(grid[:45])
            if any(label(v).lower() in {"nominal", "target"} for v in row)
        ]
        if len(headers) != 1:
            continue
        r, row = headers[0]
        if r < 1:
            continue
        pressures = [(c, PRESS.fullmatch(label(v))) for c, v in enumerate(row)]
        pressures = [(c, m[1] + " bar") for c, m in pressures if m]
        if len(pressures) > 1 and [c for c, _ in pressures] == list(
            range(pressures[0][0], pressures[-1][0] + 1)
        ):
            upper = grid[r - 1]
            first = label(val(upper, pressures[0][0]))
            cav = CAVITY.fullmatch(first)
            if (not first or cav) and all(
                not label(val(upper, c)) for c, _ in pressures[1:]
            ):
                result.append(
                    dict(
                        tipo="horizontal",
                        hoja=sheet,
                        fila=r,
                        columnas=pressures,
                        cavidad="Cav." + cav[1] if cav else "Cavidad sin identificar",
                    )
                )
        cavities = [
            (c, "Cav." + m[1])
            for c, v in enumerate(row)
            if (m := CAVITY.fullmatch(label(v)))
        ]
        if not cavities or len({v for _, v in cavities}) != len(cavities):
            continue
        nominal = next(
            c for c, v in enumerate(row) if label(v).lower() in {"nominal", "target"}
        )
        markers = []
        for j in range(r + 1, len(grid) - 1):
            m = VERTICAL.fullmatch(label(val(grid[j], nominal)))
            if (
                m
                and all(not label(val(grid[j], c)) for c, _ in cavities)
                and isinstance(val(grid[j + 1], nominal), (float, int))
            ):
                markers.append((j, m[1] + " bar"))
        if len(markers) >= 2 and markers[0][0] == r + 1:
            result.append(
                dict(
                    tipo="vertical",
                    hoja=sheet,
                    cabecera=r,
                    columnas=cavities,
                    marcas=markers,
                )
            )
    return result


def edit(excel, path, relative, folder, sheets, ops):
    original = digest(path)
    with tempfile.TemporaryDirectory() as work:
        source = Path(work) / path.name
        target = Path(work) / ("revisado" + path.suffix)
        shutil.copyfile(path, source)
        book = excel.Workbooks.Open(
            str(source),
            UpdateLinks=0,
            ReadOnly=True,
            IgnoreReadOnlyRecommended=True,
            AddToMru=False,
        )
        expected = {s: comparable(grid) for s, grid in sheets.items()}
        try:
            for op in ops:
                s = op["hoja"]
                ws = book.Worksheets(s)
                cols = op["columnas"]
                if op["tipo"] == "horizontal":
                    r = op["fila"]
                    first, last = cols[0][0], cols[-1][0]
                    span = ws.Cells(r, first + 1).MergeArea
                    if op["cavidad"] != "Cavidad sin identificar" and (
                        span.Column != first + 1 or span.Columns.Count != len(cols)
                    ):
                        raise ValueError(
                            "la cabecera de cavidad no abarca todas las presiones"
                        )
                    if span.MergeCells:
                        if (
                            span.Rows.Count != 1
                            or span.Column != first + 1
                            or span.Column + span.Columns.Count - 1 < last + 1
                        ):
                            raise ValueError("grupo combinado ambiguo")
                        span.UnMerge()
                    for c, pres in cols:
                        for rr, value in [(r - 1, pres), (r, op["cavidad"])]:
                            cell = ws.Cells(rr + 1, c + 1)
                            if cell.HasFormula or cell.MergeCells:
                                raise ValueError(
                                    "cabecera con fórmula o combinación ambigua"
                                )
                            cell.Value2 = value
                            expected[s][rr, c] = value
                else:
                    for j, pres in reversed(op["marcas"]):
                        # Excel actualiza referencias y anclajes al insertar la cabecera.
                        ws.Rows(j + 2).Insert()
                        expected[s] = {
                            (r + (r > j), c): v for (r, c), v in expected[s].items()
                        }
                        first = cols[0][0]
                        cell = ws.Cells(j + 1, first + 1)
                        if cell.MergeCells or cell.HasFormula:
                            raise ValueError("condición combinada con otra celda")
                        cell.Value2 = pres
                        expected[s][j, first] = pres
                        for c, header in cols:
                            ws.Cells(j + 2, c + 1).Value2 = header
                            expected[s][j + 1, c] = header
            book.SaveCopyAs(str(target))
        finally:
            book.Close(False)
        result = read(target)
        if list(sheets) != list(result) or any(
            expected[s] != comparable(result[s]) for s in sheets
        ):
            raise ValueError("cambios adicionales al releer el archivo")
        backup = folder / "antes-bloques" / relative
        backup.parent.mkdir(parents=True, exist_ok=True)
        if not backup.exists():
            shutil.copyfile(path, backup)
        if digest(backup) != original or digest(path) != original:
            raise ValueError("el archivo ha cambiado")
        os.replace(target, path)
    return original, digest(path)


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("raiz", type=Path)
    parser.add_argument("auditoria", type=Path)
    parser.add_argument("--aplicar", action="store_true")
    parser.add_argument(
        "--libro", action="append", help="Procesar solo este nombre exacto"
    )
    args = parser.parse_args()
    root, folder = args.raiz.resolve(), args.auditoria.resolve()
    if root.name != "Exemples reestructurados" or folder.is_relative_to(root):
        parser.error("Se requiere la copia reestructurada y una auditoría exterior")
    folder.mkdir(parents=True, exist_ok=True)
    total = Counter()
    excel = None
    try:
        if args.aplicar:
            excel = win32com.client.DispatchEx("Excel.Application")
            excel.AutomationSecurity = 3
            excel.DisplayAlerts = excel.EnableEvents = excel.Visible = False
            excel.AskToUpdateLinks = False
            excel.Workbooks.Add()
            excel.Calculation = -4135
            excel.CalculateBeforeSave = False
        with (
            folder / ("bloques.jsonl" if args.aplicar else "plan-bloques.jsonl")
        ).open("a", encoding="utf8") as log:
            for path in reports(root):
                if args.libro and path.name not in args.libro:
                    continue
                rel = path.relative_to(root)
                record = {"libro": str(rel), "estado": "sin bloques para reorganizar"}
                try:
                    sheets = read(path)
                    ops = blocks(sheets)
                    if ops:
                        record.update(bloques=ops, estado="propuesto")
                        if args.aplicar:
                            a, b = edit(excel, path, rel, folder, sheets, ops)
                            record.update(antes=a, despues=b, estado="aplicado")
                except Exception as exc:
                    record.update(estado="pendiente", motivo=str(exc))
                total[record["estado"]] += 1
                log.write(json.dumps(record, ensure_ascii=False) + "\n")
                log.flush()
    finally:
        if excel is not None:
            excel.Quit()
    print(dict(total))


if __name__ == "__main__":
    warnings.filterwarnings("ignore", category=UserWarning, module="openpyxl")
    main()
