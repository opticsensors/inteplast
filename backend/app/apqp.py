"""Read the piece header from a workbook without running Excel macros."""

from itertools import islice
from pathlib import Path
from uuid import UUID

from pydantic import BaseModel
from python_calamine import CalamineWorkbook
from sqlmodel import Session, select

from app.models import Customer, Material, PartFamily, catalog_key


class ApqpHeader(BaseModel):
    name: str | None = None
    description: str | None = None
    customer_id: UUID | None = None
    family_id: UUID | None = None
    material_id: UUID | None = None
    cavity_count: int | None = None


def read_header(path: Path, code: str, session: Session, notices: list[str]) -> ApqpHeader:
    def cell(rows: list, row: int, column: int) -> str:
        if len(rows) < row or len(rows[row - 1]) < column:
            return ""
        value = rows[row - 1][column - 1]
        if isinstance(value, float) and value.is_integer():
            value = int(value)
        text = str(value).strip() if value is not None else ""
        return "" if text.upper() in {"N.A.", "N/A", "N.A"} else text

    def labeled(rows: list, row: int, col: int, label: str, value_col: int) -> str:
        if cell(rows, row, col).rstrip(":").casefold() == label.casefold():
            return cell(rows, row, value_col)
        return ""

    with CalamineWorkbook.from_path(str(path)) as book:
        launch = list(islice(book.get_sheet_by_name("1.1.1_Project Launch info").iter_rows(), 44))
        sap = list(islice(book.get_sheet_by_name("1.5.1_SAP Initial Data (EU)").iter_rows(), 25))
        family = ""
        if "Ficha" in book.sheet_names:
            family = labeled(list(islice(book.get_sheet_by_name("Ficha").iter_rows(), 1)), 1, 1, "Familia", 2)
    if cell(launch, 1, 9) != code:
        raise ValueError("El código del APQP no coincide con la pieza.")
    header = ApqpHeader(
        name=labeled(launch, 10, 4, "Part Name", 6) or None,
        description=labeled(launch, 14, 4, "Final Part functionality explanation", 6) or None,
    )
    material = labeled(sap, 22, 1, "Material Description Nr.1", 2)
    if labeled(sap, 25, 1, "Material Description Nr.2", 2):
        material = ""
        notices.append("APQP: revisa los dos materiales.")
    for model, value, attr in [
        (Customer, labeled(launch, 11, 4, "Customer Name", 6), "customer_id"),
        (Material, material, "material_id"),
        (PartFamily, family, "family_id"),
    ]:
        if value:
            item = session.exec(select(model).where(model.key == catalog_key(value))).first()
            if item:
                setattr(header, attr, item.id)
            else:
                notices.append(f"APQP: revisa el valor de catálogo «{value}».")
    count = labeled(launch, 44, 1, "Number of cavities", 2)
    if count:
        if count.isascii() and count.isdigit() and 0 < int(count) <= 2147483647:
            header.cavity_count = int(count)
        else:
            notices.append("APQP: revisa el número de cavidades.")
    return header
