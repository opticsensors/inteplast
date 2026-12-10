import pytest
from app.ingestion.formula_flags import UnsupportedWorkbook
from app.ingestion.measurement_tables import report_rows
from app.ingestion.reference_report import HEADERS, MARKER


def sheets():
    meta = [
        ["Informe dimensional"],
        ["Archivo de origen", "4- Metrologia/Interns/fuente.xls"],
        ["Hoja de origen", "DR_100%"],
        ["Muestreo", "25"],
        [""] * len(HEADERS) + ["M"],
        [*HEADERS, "Cav.5"],
    ]
    return [
        (
            "INFORME",
            [[MARKER], ["Pieza", "3174"], ["Variante", "00"], ["Muestreo", "25"]],
        ),
        ("DR_100%", meta),
    ]


def row(code, setting, value):
    return [
        code,
        "LEFT",
        "Ø",
        25.0,
        0.2,
        -0.2,
        "CMM",
        "mm",
        "002",
        setting,
        "400 bar",
        "",
        "",
        "medicion",
        "",
        "215",
        "1",
        value,
    ]


def test_official_report_uses_declared_groups_and_keeps_original_cell():
    book = sheets()
    book[1][1].extend(
        row("801", f"SET {s}", v) for s, v in [(3, 25.13), (4, 25.152), (6, 25.111)]
    )
    revision, observations = report_rows(book, part_code="3174")
    assert revision == "002"
    assert [(r["trial_set"], r["value"]) for r in observations] == [
        ("SET 3", 25.13),
        ("SET 4", 25.152),
        ("SET 6", 25.111),
    ]
    assert len({r["_condition"] for r in observations}) == 3
    assert all(
        r["numbers"] == ["N801"]
        and r["report_origin"]["cell"] == "M215"
        and r["_cavity"] == "c5"
        for r in observations
    )


def test_unknown_drawing_number_is_not_a_characteristic():
    book = sheets()
    book[1][1].append(row("Sin identificar", "", "GO"))
    _, obs = report_rows(book)
    assert obs[0]["numbers"] == [] and obs[0]["original_value"] == "GO"
    assert obs[0]["provenance_state"] == "sin_confirmar"


def test_malformed_official_book_never_falls_back_to_legacy():
    book = sheets()
    book[1][1][5][0] = "Otro campo"
    with pytest.raises(UnsupportedWorkbook, match="cabecera"):
        report_rows(book)
    with pytest.raises(UnsupportedWorkbook, match="pieza"):
        report_rows(sheets(), part_code="3226")


def test_new_report_accepts_a_direct_reading_without_archival_metadata():
    book = sheets()
    book[1][1][1] = ["Archivo de origen"]
    book[1][1][2] = ["Hoja de origen"]
    book[1][1][4] = ["Columna de origen"]
    data = row("40", "", 12.445)
    data[13:17] = ["", "", "", ""]
    book[1][1].append(data)
    _, rows = report_rows(book)
    assert rows[0]["numbers"] == ["N40"] and rows[0]["value"] == 12.445
    assert "report_origin" not in rows[0]
    assert rows[0]["_cell"] == "R7"


def test_archive_and_support_are_not_internal_reports():
    from app.piece_folders import report_path

    roots = {"4- metrologia"}
    assert report_path("4- Metrologia/Interns/3186-00_intern.18.xlsx", roots)
    for path in [
        "4- Metrologia/Revisiones anteriores/Interns/3186-00_intern.18.xls",
        "4- Metrologia/Soportes/Muestreos candidatos 18-19-20/3186-00.xls",
        "4- Metrologia/Interns/Revisiones anteriores/3186-00_intern.18.xls",
    ]:
        assert not report_path(path, roots)

def test_duplicate_official_reports_cannot_replace_the_active_sample(tmp_path,monkeypatch):
    from app.automatic_measurements import collect
    from app.core.config import settings
    from app.source_types import SourceItem
    from fastapi import HTTPException
    monkeypatch.setattr(settings, "ASSETS_FOLDER_LAYOUT", "structured")
    monkeypatch.setattr(settings, "METROLOGY_REFERENCE_ONLY", True)
    monkeypatch.setattr("app.automatic_measurements.workbook",lambda _:sheets())
    files=[]
    for suffix in ("","_copia"):
        p=tmp_path/f"3174-00_intern.25{suffix}.xlsx"
        p.write_bytes(b"fixture")
        files.append(SourceItem(path=f"3174/4- Metrologia/Interns/{p.name}",local=p))
    with pytest.raises(HTTPException, match="más de un informe activo"):
        collect("3174",files)

def test_pressure_above_cavity_and_vertical_override():
    book=sheets()
    grid=book[1][1]
    grid[3]=grid[4].copy()
    grid[4]=["Presión del grupo"]+[""]*(len(HEADERS)-1)+["500 bar"]
    first=row("40","",12.445)
    first[10]=""
    grid.append(first)
    grid.append(row("40","",12.5))
    _,values=report_rows(book)
    assert [r["process_pressure"] for r in values]==["500 bar","400 bar"]
    assert values[0]["report_origin"]["archive_path"]=="4- Metrologia/Revisiones anteriores/Interns/fuente.xls"


def test_equal_cells_in_same_cavity_survive_collection(tmp_path, monkeypatch):
    from app.automatic_measurements import collect
    from app.core.config import settings
    from app.source_types import SourceItem

    book = sheets()
    grid = book[1][1]
    grid[4].extend(["N", "O"])
    grid[5].extend(["Cav.5", "Cav.5"])
    grid.append([*row("Sin identificar", "", 6.24), 6.24, 6.24])
    monkeypatch.setattr(settings, "ASSETS_FOLDER_LAYOUT", "structured")
    monkeypatch.setattr("app.automatic_measurements.workbook", lambda _: book)
    path = tmp_path / "3174-00_intern.25.xlsx"
    path.write_bytes(b"fixture")
    item = SourceItem(path=f"3174/4- Metrologia/Interns/{path.name}", local=path)
    groups = collect("3174", [item])
    rows = next(iter(groups.values()))
    assert [r["report_origin"]["cell"] for r in rows] == ["M215", "N215", "O215"]
    assert len({r["series_id"] for r in rows}) == 3
    assert all(r["value"] == 6.24 and r["provenance_state"] == "sin_confirmar" for r in rows)
