"""Contrato explícito de los informes dimensionales normalizados."""

from pathlib import PurePosixPath
import math
import re
from typing import Any

from app.ingestion.formula_flags import UnsupportedWorkbook

MARKER = "INTEPLAST · Informe dimensional v1"
HEADERS = (
    "Nr",
    "LTR",
    "type",
    "Nominal",
    "Tol +",
    "Tol-",
    "Equipment",
    "Unidad",
    "Drawing nº Level",
    "SET",
    "Presión",
    "Otras condiciones",
    "Muestra",
    "Estado",
    "Marcas",
    "Fila origen",
    "Serie",
)
STATES = {"medicion", "generado", "sin_confirmar"}


def is_reference(sheets: list[tuple[str, list[list[Any]]]]) -> bool:
    return any(s == "INFORME" and g and g[0] and g[0][0] == MARKER for s, g in sheets)


def numeric(value: Any) -> float | None:
    if value in ("", None):
        return None
    try:
        n = float(str(value).replace(",", "."))
    except (ValueError, TypeError):
        return None
    return n if math.isfinite(n) else None


def read_reference(
    sheets: list[tuple[str, list[list[Any]]]],
    part_code: str = "",
    diagnostics: list[dict[str, Any]] | None = None,
) -> tuple[str, list[dict[str, Any]]]:
    from app.ingestion.measurement_tables import excel_column

    toc = dict(sheets)["INFORME"]
    if len(toc) < 2 or len(toc[1]) < 2 or (part_code and str(toc[1][1]) != part_code):
        raise UnsupportedWorkbook(
            "La pieza declarada en INFORME no corresponde a la carpeta."
        )
    result: list[dict[str, Any]] = []
    revs = set()
    for name, g in sheets:
        if not name.startswith("DR_"):
            continue
        if len(g) < 6 or list(g[5][: len(HEADERS)]) != list(HEADERS):
            raise UnsupportedWorkbook(f"{name}: cabecera de informe v1 incompleta")
        src = str(g[1][1]) if len(g[1]) > 1 else ""
        tab = str(g[2][1]) if len(g[2]) > 1 else name
        component = str(g[2][3]).strip().upper() if len(g[2]) > 3 and g[2][2] == "Componente" else ""
        if component and not re.fullmatch(r"[A-Z][A-Z0-9_-]{0,23}", component):
            raise UnsupportedWorkbook(f"{name}: identificador de componente incorrecto")
        drawing = str(g[2][5]).strip() if len(g[2]) > 5 and g[2][4] == "Plano" else ""
        archive_path = ""
        if src:
            path = PurePosixPath(src)
            if path.is_absolute() or ".." in path.parts or len(path.parts) < 2:
                raise UnsupportedWorkbook(f"{name}: ruta de origen no válida")
            archive_path = (
                PurePosixPath(path.parts[0])
                / "Revisiones anteriores"
                / PurePosixPath(*path.parts[1:])
            ).as_posix()
        group_header = g[4] if g[4] and g[4][0] == "Presión del grupo" else []
        physical = g[3] if group_header else g[4]
        columns = []
        for c, h in enumerate(g[5][len(HEADERS) :], len(HEADERS)):
            m = re.fullmatch(r"Cav\.(\d+)", str(h))
            if not m and not str(h).startswith("Lectura"):
                raise UnsupportedWorkbook(
                    f"{name}: cabecera de resultado desconocida {h}"
                )
            if src and (
                c >= len(physical) or not re.fullmatch(r"[A-Z]{1,3}", str(physical[c]))
            ):
                raise UnsupportedWorkbook(f"{name}: columna de origen ausente")
            columns.append((c, "c" + m[1] if m else "sin-cavidad"))
        start = len(result)
        for r, data in enumerate(g[6:], 7):
            if not any(v not in ("", None) for v in data):
                continue
            fields = [str(v) if v is not None else "" for v in data[: len(HEADERS)]]
            fields += [""] * (len(HEADERS) - len(fields))
            if not src and not fields[13]:
                fields[13] = "medicion"
            if fields[13] not in STATES:
                raise UnsupportedWorkbook(
                    f"{name}!A{r}: falta el estado de procedencia"
                )
            (
                code,
                ltr,
                evaluation,
                nom,
                hi,
                lo,
                equipment,
                unit,
                revision,
                setting,
                pressure,
                other,
                variant,
                state,
                marks,
                source_row,
                idx,
            ) = fields
            if code == "Sin identificar":
                code = ""
            if code and code[0].isdigit():
                code = "N" + code
            nominal, high, low = map(numeric, (nom, hi, lo))
            if revision:
                revs.add(revision)
            conditions = ".".join(x for x in (setting, pressure, other) if x)
            flags = marks.split("|") if marks else []
            for c, cavity in columns:
                if c >= len(data) or data[c] in ("", None):
                    continue
                raw = data[c]
                effective_pressure = pressure or (str(group_header[c]) if c<len(group_header) and group_header[c] is not None else "")
                conditions = ".".join(x for x in (setting,effective_pressure,other) if x)
                value = numeric(raw)
                cell_state = state
                if (
                    not code
                    or cavity == "sin-cavidad"
                    or nominal is None
                    or value is None
                ):
                    if state == "medicion":
                        cell_state = "sin_confirmar"
                address = f"{excel_column(c)}{r}"
                evidence = getattr(getattr(sheets, "audit", None), "cells", {}).get(
                    (name, r, c + 1), {}
                )
                cell_flags = flags.copy()
                if evidence:
                    cell_state = (
                        "generado"
                        if evidence.get("provenance_state") == "generado"
                        else "sin_confirmar"
                    )
                    cell_flags.extend(evidence.get("flags", []))
                if equipment.strip().upper() == "IMPOSED" and cell_state == "medicion":
                    cell_state = "sin_confirmar"
                    cell_flags.append("valor_impuesto")
                if high is not None and low is not None and low > high:
                    if cell_state == "medicion":
                        cell_state = "sin_confirmar"
                    cell_flags.append("tolerancias_invertidas")
                title = " ".join(x for x in (code, ltr, evaluation) if x)
                result.append(
                    dict(
                        numbers=[code] if code else [],
                        title=title,
                        label=title,
                        block=title,
                        series_id=f"PPAP:{name}:{code}:{idx or r}:{ltr}:{r}",
                        idx=int(idx) if idx.isdigit() else r,
                        element=equipment,
                        evaluation=evaluation,
                        unit=unit,
                        nominal=nominal,
                        tol_inf=low,
                        tol_sup=high,
                        value=value,
                        deviation=(
                            value - nominal
                            if value is not None and nominal is not None
                            else None
                        ),
                        provenance_state=cell_state,
                        flags=cell_flags,
                        warnings=[],
                        formula=evidence.get("formula"),
                        original_value=raw,
                        lower=(
                            nominal + low
                            if nominal is not None and low is not None
                            else None
                        ),
                        upper=(
                            nominal + high
                            if nominal is not None and high is not None
                            else None
                        ),
                        _cavity=cavity,
                        _condition=conditions,
                        _variant=variant,
                        _sheet=name,
                        _cell=address,
                        _revision=revision or "sin-revision",
                        _report=True,
                        _reference=True,
                        **({"declared_component": component, "component_drawing": drawing} if component else {}),
                        **(
                            {
                                "report_origin": {
                                    "path": src,
                                    "archive_path": archive_path,
                                    "sheet": tab,
                                    "cell": f"{physical[c]}{source_row}",
                                }
                            }
                            if src
                            else {}
                        ),
                        ltr=ltr,
                        process_pressure=effective_pressure,
                        trial_set=setting,
                    )
                )
        if diagnostics is not None:
            diagnostics.append(
                dict(sheet=name, status="read", observations=len(result) - start)
            )
    return (next(iter(revs)) if len(revs) == 1 else ""), result
