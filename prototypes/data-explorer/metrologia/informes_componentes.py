"""Amplía informes v1 conservando las hojas activas y cotejando cada lectura recuperada."""
import argparse
from collections import Counter
from copy import copy
import os
from pathlib import Path
import re
import shutil
import tempfile

import openpyxl
from preparar_informes_oficiales import report_rows, workbook, write_book


def migrate(root, components):
    section = next(root.glob("*Metrolog*"))
    stage = Path(tempfile.mkdtemp(prefix="informes-componentes-"))
    print("Copia previa y validación:", stage, flush=True)
    prepared = []
    for dest in sorted((section / "Interns").glob("*_intern.*.xlsx")):
        old = section / "Revisiones anteriores" / "Interns" / dest.with_suffix(".xls").name
        source = stage / section.name / "Interns" / old.name
        source.parent.mkdir(parents=True, exist_ok=True)
        shutil.copy2(old, source)
        original = workbook(old)
        sheets = {sheet: match[1].upper() for sheet, _ in original
                  if (match := re.match(r"^DR\(([^)]+)\)", sheet, re.I))
                  and match[1].upper() in components}
        assert set(sheets.values()) == components
        target = stage / dest.name
        book = openpyxl.load_workbook(dest)
        variant, sample = (str(book["INFORME"][cell].value) for cell in ("B3", "B4"))
        write_book(target, root.name, variant, sample, [source], source.parent.parent, {},
                   component_sheets=set(sheets))
        generated = openpyxl.load_workbook(target)
        added = set()
        for sheet in generated:
            if not sheet.title.startswith("DR_") or sheet.title in book:
                continue
            new = book.create_sheet(sheet.title)
            added.add(sheet["B3"].value)
            for row in sheet:
                for cell in row:
                    value = new[cell.coordinate]
                    value.value = cell.value
                    for attr in ("font", "fill", "border", "alignment", "number_format"):
                        setattr(value, attr, copy(getattr(cell, attr)))
            new.freeze_panes = sheet.freeze_panes
            new.auto_filter.ref = sheet.auto_filter.ref
        for sheet in book:
            if not sheet.title.startswith("DR_"):
                continue
            component = sheets[sheet["B3"].value]
            sheet["C3"], sheet["D3"] = "Componente", component
            heading = " ".join(str(v) for row in dict(original)[f"DR({component.lower()})"][:16]
                               for v in row if isinstance(v,str) and component in v.upper())
            match = re.search(r"\b([A-Z]+-\d+-\d+)\s+rev", heading, re.I)
            if match:
                sheet["E3"], sheet["F3"] = "Plano", match[1]
        book.save(target)
        _, prior = report_rows(workbook(dest), part_code=root.name)
        _, checked = report_rows(workbook(target), part_code=root.name)
        _, raw = report_rows(original, part_code=root.name, component_sheets=set(sheets))
        def reading(r, sheet, cell):
            value = r["value"]
            return sheet, cell, r["_cavity"], tuple(r["numbers"]), round(value,12) if value is not None else None
        def normalized(r):
            origin = r["report_origin"]
            return reading(r, origin["sheet"], origin["cell"])
        assert Counter((normalized(r),r["provenance_state"]) for r in prior) == Counter(
            (normalized(r),r["provenance_state"]) for r in checked if r["report_origin"]["sheet"] not in added)
        assert Counter(reading(r,r["_sheet"],r["_cell"]) for r in raw if r["_sheet"] in added) == Counter(
            normalized(r) for r in checked if r["report_origin"]["sheet"] in added)
        assert set(sheets) <= {r["report_origin"]["sheet"] for r in checked}
        print(dest.name, Counter(sheets[r["report_origin"]["sheet"]] for r in checked),flush=True)
        prepared.append((target,dest))
    if not prepared:
        raise ValueError("Sin informes internos")
    for target,dest in prepared:
        shutil.copy2(dest,stage/("antes-"+dest.name))
        pending=dest.with_suffix(".updating")
        shutil.copy2(target,pending)
        os.replace(pending,dest)


if __name__ == "__main__":
    parser=argparse.ArgumentParser(description=__doc__)
    parser.add_argument("pieza",type=Path)
    parser.add_argument("componentes",nargs="+")
    args=parser.parse_args()
    migrate(args.pieza,{c.upper() for c in args.componentes})
