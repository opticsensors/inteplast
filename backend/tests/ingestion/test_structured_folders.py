from pathlib import Path

import pytest
from sqlmodel import select

from app.automatic_measurements import collect
from app.core.config import settings
from app.models import (
    AssetKind,
    Feature,
    FeatureAsset,
    FeaturePartLink,
    Part,
    PartFileInput,
)
from app.part_files import save_files
from app.part_setup import discover, reference_candidates, refresh_files
from app.source_types import SourceError


@pytest.fixture
def piece(tmp_path, monkeypatch):
    monkeypatch.setattr(settings, "ASSETS_FOLDER_LAYOUT", "structured")
    monkeypatch.setattr(settings, "SHAREPOINT_ENABLED", False)
    monkeypatch.setattr(settings, "ASSETS_ROOT", str(tmp_path))
    return tmp_path / "4567"


def put(folder: Path, path: str, data: bytes = b"fixture") -> Path:
    file = folder / path
    file.parent.mkdir(parents=True, exist_ok=True)
    file.write_bytes(data)
    return file


def test_feature_redirect_finds_one_data_folder_and_both_features(piece, db):
    root = piece.parent
    features = [Feature(name=name) for name in ("Feature A 4567", "Feature B 4567")]
    db.add_all(features)
    db.commit()
    canonical = "1- Feature A 4567/4567"
    redirect = "Feature B 4567/4567"
    put(root / canonical, "1- 2D y 3D pieza/plano.pdf")
    put(root / redirect, "Readme.txt")
    for path in (canonical, redirect):
        proposal = discover(db, path)
        assert proposal.folder_path == canonical
        assert {f.id for f in proposal.suggested_features} == {f.id for f in features}
        pdf = next(r for r in proposal.references if r.kind == "drawing")
        assert pdf.path == f"{canonical}/1- 2D y 3D pieza/plano.pdf"

    put(root / redirect, "2D y 3D pieza/otra-edicion.pdf")
    with pytest.raises(SourceError, match="única carpeta de datos"):
        discover(db, redirect)


def test_inherited_feature_drawing_keeps_its_url_when_the_piece_drawing_changes(
    piece, db
):
    folder = "Feature test/4521"
    root = piece.parent / folder
    put(root, "1- 2D y 3D pieza/dibujo.pdf")
    part = Part(code="4521-feature-drawing", folder_path=folder, files_managed=True)
    feature = Feature(name="Test de plano compartido")
    db.add_all([part, feature])
    db.flush()
    db.add(FeaturePartLink(part_id=part.id, feature_id=feature.id))
    db.flush()
    proposal = next(
        ref for ref in discover(db, folder).references if ref.kind == "drawing"
    )
    drawing = PartFileInput(
        kind="drawing",
        path=proposal.path,
        name="Plano",
        source_version=proposal.source_version,
        primary=True,
    )
    save_files(db, part, [drawing], folder_path=folder)
    asset = db.exec(
        select(FeatureAsset).where(FeatureAsset.feature_id == feature.id)
    ).one()
    asset_id = asset.id
    assert asset.kind == AssetKind.drawing and asset.file_id
    save_files(db, part, [], folder_path=folder)
    db.flush()
    assert asset.id == asset_id and asset.file_id is None
    save_files(db, part, [drawing], folder_path=folder)
    db.flush()
    assert (
        db.exec(select(FeatureAsset).where(FeatureAsset.feature_id == feature.id))
        .one()
        .id
        == asset_id
    )
    assert asset.file_id


def test_only_the_unique_design_root_pdf_is_attached(piece):
    design = piece / "1- 2D y 3D pieza"
    put(design, "Anterior/old.pdf")
    put(piece, "Método de medición/otro.pdf")
    put(design, "Rev A.pdf")
    refs, _, _ = reference_candidates(piece.name)
    assert [Path(c.path).name for c in refs["drawing"]] == ["Rev A.pdf"]
    put(design, "Rev B.pdf")
    refs, notices, _ = reference_candidates(piece.name)
    assert not refs["drawing"]
    assert any("varios PDF" in msg for msg in notices)


def test_empty_interns_takes_precedence_over_root_and_customer(piece):
    metro = piece / "4- Metrologia"
    root_report = put(metro, "intern.01.xls")
    put(metro, "Customer/intern.02.xls")
    put(metro, "Soportes/intern.03.xls")
    assert [s.name for s in refresh_files(piece.name)] == [root_report.name]
    (metro / "Interns").mkdir()
    assert not [s for s in refresh_files(piece.name) if not s.directory]


def test_interns_keep_variants_sheet_revisions_and_excel_value(piece, monkeypatch):
    metro = piece / "4- Metrologia"
    put(metro, "Interns/V00/4567-00_intern.09.xls")
    put(metro, "Interns/V20/4567-20_intern.09.xls")
    put(metro, "Interns/informe.xls")
    put(metro, "Interns/Customer/intern.12.xls")
    put(
        metro,
        "Soportes/intern.09_c1.csv",
        b"N16 diameter\n1;Diameter;;10;0.1;-0.1;9.80;0;;\n",
    )

    def grid(revision, number):
        return [
            ["Drawing level", revision],
            ["Nr", "Nominal", "Tol+", "Tol-", "Cav.1"],
            [number, 10, 0.1, -0.1, 9.95],
        ]

    monkeypatch.setattr(
        "app.automatic_measurements.workbook",
        lambda _: [("DR", grid("A", 16)), ("DR_2", grid("B", 17))],
    )
    issues = {}
    groups = collect(piece.name, refresh_files(piece.name), file_issues=issues)
    assert {(revision, sample) for revision, sample, _ in groups} == {
        ("A", "09"),
        ("A", "09.v20"),
        ("B", "09"),
        ("B", "09.v20"),
    }
    assert {row["value"] for rows in groups.values() for row in rows} == {9.95}
    assert any("informe.xls" in path for path in issues)
