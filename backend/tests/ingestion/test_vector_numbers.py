from itertools import pairwise
from types import SimpleNamespace

import fitz
import numpy as np

from app.ingestion import vector_numbers


def annotation(x: float, y: float, vertical: bool = False) -> dict:
    # The first three segments form a stroked N. Only the recognizer supplies the digits.
    points = [
        (0, 0),
        (0, -6),
        (4, 0),
        (4, -6),
        (8, -6),
        (8, 0),
        (12, 0),
        (12, -6),
        (16, -6),
        (16, 0),
        (20, 0),
    ]
    points = [(x - b, y + a) if vertical else (x + a, y + b) for a, b in points]
    xs, ys = zip(*points, strict=True)
    return {
        "type": "s",
        "width": 0.7,
        "rect": (min(xs), min(ys), max(xs), max(ys)),
        "items": [("l", start, end) for start, end in pairwise(points)],
    }


def test_vector_readings_rotate_and_exclude_legend_and_uncertain_readings():
    paths = [
        annotation(20, 25),
        annotation(50, 30, True),
        annotation(80, 15),
        annotation(80, 26),
        annotation(130, 25),
        annotation(160, 25),
    ]
    page = SimpleNamespace(
        number=0,
        rect=fitz.Rect(0, 0, 200, 100),
        rotation_matrix=fitz.Matrix(1, 1),
        get_cdrawings=lambda: paths,
    )

    def recognize(images):
        assert len(images) == len(paths)
        assert np.array_equal(images[0], images[1])
        return [
            ("No.101", 0.95),
            ("No.202", 0.97),
            ("No.300 -", 0.98),
            ("No.399", 0.99),
            ("No.405", 0.60),
            ("No.005", 0.99),
        ], None

    marks = vector_numbers.read_page(page, SimpleNamespace(text_rec=recognize))
    assert [m["candidates"][0]["label"] for m in marks] == ["N101", "N202"]
    assert marks[1]["box"] == [0.25, 0.30, 0.28, 0.50]


def test_document_requires_a_series_and_preserves_scan_fallback(monkeypatch):
    page = SimpleNamespace(get_images=lambda: [], get_text=lambda _: [])
    count = vector_numbers.MIN_MARKS
    monkeypatch.setattr(
        vector_numbers, "read_page", lambda *_: [{"page": 1}] * (count - 1)
    )
    assert vector_numbers.read_document([page], object()) == []
    assert len(vector_numbers.read_document([page, page], object())) == 2 * (count - 1)
    scanned = SimpleNamespace(get_images=lambda: [object()])
    assert vector_numbers.read_document([page, scanned], object()) == []
