"""Contrasta en memoria las tablas de cada informe con el lector real de la web."""

import argparse
from collections import Counter
import json
from pathlib import Path
import sys
import warnings

from normalizar_informes import digest, reports

sys.path.insert(0, str(Path(__file__).resolve().parents[3] / "backend"))
from app.ingestion.measurement_tables import report_rows, workbook


def observation(row):
    return (
        row["_sheet"],
        tuple(row["numbers"]),
        row["_cavity"],
        row["evaluation"],
        row["unit"],
        row["nominal"],
        row["tol_inf"],
        row["tol_sup"],
        row["value"],
    )


def extract(path, part, insertions):
    book = workbook(path)
    _, rows = report_rows(book, part_code=part)
    counts = Counter(observation(row) for row in rows)
    formulas = {}
    for (sheet, r, c), info in book.audit.cells.items():
        dest = r + sum(r > j + 1 for j in insertions.get(sheet, []))
        formulas[sheet, dest, c] = info.get("provenance_state")
    return counts, formulas, Counter(row["provenance_state"] for row in rows)


def entries(path):
    if path.exists():
        for line in path.read_text(encoding="utf8").splitlines():
            yield json.loads(line)


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("raiz", type=Path)
    parser.add_argument("auditoria", type=Path)
    args = parser.parse_args()
    root, folder = args.raiz.resolve(), args.auditoria.resolve()
    snapshot = {item["libro"]: item["antes"] for item in entries(folder / "plan.jsonl")}
    blocks = {
        item["libro"]: item["bloques"]
        for item in entries(folder / "bloques.jsonl")
        if item["estado"] == "aplicado"
    }
    result = folder / "contraste-lector.jsonl"
    previous = {item["libro"]: item for item in entries(result)}
    with result.open("a", encoding="utf8") as log:
        for path in reports(root):
            rel = path.relative_to(root)
            record = {"libro": str(rel), "sha256": digest(path)}
            if (
                record["sha256"] == previous.get(str(rel), {}).get("sha256")
                and "error" not in previous[str(rel)]
            ):
                continue
            try:
                unchanged = record["sha256"] == snapshot[str(rel)]
                old = path
                if not unchanged:
                    old = next(
                        p
                        for sub in (
                            "originales",
                            "antes-bloques",
                            "complemento/originales",
                            "revisiones/originales",
                        )
                        if (p := folder / sub / rel).exists()
                        and digest(p) == snapshot[str(rel)]
                    )
                inserts = {
                    o["hoja"]: [j for j, _ in o["marcas"]]
                    for o in blocks.get(str(rel), [])
                    if o["tipo"] == "vertical"
                }
                before, formulas, states = extract(old, rel.parts[1], inserts)
                after, new_formulas, new_states = (
                    (before, formulas, states)
                    if unchanged
                    else extract(path, rel.parts[1], {})
                )
                lost = before - after
                added = after - before
                record.update(
                    antes=before.total(),
                    despues=after.total(),
                    perdidas=lost.total(),
                    altas=added.total(),
                    estados_antes=states,
                    estados_despues=new_states,
                    celdas_formula_antes=len(formulas),
                    celdas_formula_despues=len(new_formulas),
                    formulas_ausentes=len(formulas.keys() - new_formulas.keys()),
                    formulas_nuevas=len(new_formulas.keys() - formulas.keys()),
                    cambios_estado_formula=sum(
                        formulas[k] != new_formulas[k]
                        for k in formulas.keys() & new_formulas.keys()
                    ),
                    ejemplos_perdidas=list(lost.items())[:5],
                )
            except Exception as exc:
                record["error"] = repr(exc)
            log.write(json.dumps(record, ensure_ascii=False) + "\n")
            log.flush()


if __name__ == "__main__":
    warnings.filterwarnings("ignore", category=UserWarning, module="openpyxl")
    main()
