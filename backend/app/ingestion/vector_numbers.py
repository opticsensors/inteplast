"""Early No. readings on CAD sheets whose lettering consists of stroked paths."""

import hashlib
import math
import re
from itertools import pairwise
from typing import Any

import cv2
import fitz
import numpy as np
from numpy.typing import NDArray

from app.ingestion.numbered_marks import MIN_MARKS, dimension_label


def label_image(path: dict[str, Any]) -> NDArray[Any] | None:
    """Identify the three connected strokes of a capital N in writing coordinates.

    The following glyphs must belong to that same path. Straighten the whole label
    for OCR, including vertical labels, without rendering the surrounding drawing.
    """
    items = path["items"]
    if path["type"] != "s" or not 9 <= len(items) <= 160:
        return None
    if any(item[0] != "l" for item in items[:3]):
        return None
    start, top = items[0][1:]
    middle, foot = items[1][1:]
    corner, end = items[2][1:]
    if top != middle or foot != corner:
        return None
    dx, dy = top[0] - start[0], top[1] - start[1]
    height = math.hypot(dx, dy)
    if not 2 <= height <= 36:
        return None
    if math.hypot(end[0] - foot[0] - dx, end[1] - foot[1] - dy) > 0.035 * height:
        return None
    basis = np.array([[-dy, -dx], [dx, -dy]]) / height
    width, baseline = (np.asarray(foot) - start) @ basis / height
    if not 0.27 < width < 1.4 or abs(baseline) > 0.04:
        return None

    segments = []
    for kind, *points in items:
        if kind == "l":
            segments.append(points)
        elif kind in {"re", "qu"}:
            shape = fitz.Quad(points[0]) if kind == "qu" else fitz.Rect(points[0]).quad
            ring = (shape.ul, shape.ur, shape.lr, shape.ll, shape.ul)
            segments.extend(pairwise(ring))
        else:
            return None
    strokes = (np.asarray(segments, dtype=float) - start) @ basis / height
    low = strokes.min(axis=(0, 1))
    width, line_height = strokes.max(axis=(0, 1)) - low
    if not 2.5 < width < 13 or not 0.9 < line_height < 1.6:
        return None
    scale, pad = 30, 4
    image = np.full(
        (
            math.ceil(line_height * scale) + 2 * pad + 1,
            math.ceil(width * scale) + 2 * pad + 1,
        ),
        255,
        dtype=np.uint8,
    )
    lines = np.rint((strokes - low) * scale + pad).astype(np.int32)
    cv2.polylines(
        image,
        list(lines),
        False,
        (0,),
        min(pad * 2, max(1, round(path["width"] * scale / height))),
        cv2.LINE_AA,
    )
    return cv2.cvtColor(image, cv2.COLOR_GRAY2BGR)


def read_page(page: Any, engine: Any) -> list[dict[str, Any]]:
    images: list[NDArray[Any]] = []
    boxes = []
    for path in page.get_cdrawings():
        image = label_image(path)
        if image is not None:
            if len(images) == 2000:
                return []
            images.append(image)
            boxes.append(fitz.Rect(path["rect"]) * page.rotation_matrix)
    if not images:
        return []
    readings, _ = engine.text_rec(images)
    if readings is None or len(readings) != len(images):
        return []
    # A legend can put "No.1000 -" and the end of the range on separate lines.
    ranges = [
        box
        for box, (text, _) in zip(boxes, readings, strict=True)
        if re.match(r"N[o0][.,．]\s*\d+\s*[-–]", text.strip(), re.I)
    ]
    marks = []
    for box, (text, score) in zip(boxes, readings, strict=True):
        label = dimension_label(text)
        if (
            not label
            or score < 0.90
            or not re.fullmatch(r"N(?:[o0][.,．]|[°º])\s*\d{3,4}", text.strip(), re.I)
        ):
            continue
        if any(
            abs(r.x0 - box.x0) <= box.height * 0.5
            and 0 < box.y0 - r.y0 <= box.height * 3
            for r in ranges
        ):
            continue
        bounds = [
            round(max(0.0, min(1.0, c / side)), 5)
            for c, side in zip(
                box, (page.rect.width, page.rect.height) * 2, strict=True
            )
        ]
        position = hashlib.sha256(repr(bounds).encode()).hexdigest()[:12]
        marks.append(
            {
                "id": f"p{page.number + 1}-vno-{position}",
                "page": page.number + 1,
                "box": bounds,
                "method": "numbered",
                "candidates": [
                    {
                        "label": label,
                        "readings": [
                            {
                                "method": "No. OCR vectorial",
                                "text": text,
                                "score": float(score),
                            }
                        ],
                    }
                ],
            }
        )
    return marks


def read_document(document: Any, engine: Any) -> list[dict[str, Any]]:
    if any(page.get_images() or len(page.get_text("words")) >= 50 for page in document):
        return []
    marks: list[dict[str, Any]] = []
    for page in document:
        marks.extend(read_page(page, engine))
    return marks if len(marks) >= MIN_MARKS else []
