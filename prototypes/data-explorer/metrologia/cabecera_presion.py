"""Sitúa la presión encima de cada cavidad cuando todas sus filas comparten condición."""
from collections import defaultdict
from pathlib import Path
import re
from zipfile import ZipFile

from lxml import etree as ET

N="{http://schemas.openxmlformats.org/spreadsheetml/2006/main}"


def value(cell):
    return "".join(cell.itertext()) if cell is not None else ""


def label(row,ref,txt):
    cell=ET.SubElement(row,N+"c",r=ref,t="inlineStr")
    ET.SubElement(ET.SubElement(cell,N+"is"),N+"t").text=txt


def arrange(sheet):
    root=ET.fromstring(sheet)
    rows=root.findall(f"{N}sheetData/{N}row")
    if len(rows)<6 or value(rows[0].find(N+"c"))!="Informe dimensional":return sheet
    fourth,fifth=rows[3:5]
    if value(fifth.find(N+"c"))=="Presión del grupo":return sheet
    original=list(fifth.findall(N+"c"))
    if not original or value(original[0])!="Columna de origen":return sheet
    originals={c.get("r")[:-1]:c for c in original[1:]}
    conditions=defaultdict(set)
    observed=[]
    for row in rows[6:]:
        cells={re.sub(r"\d+$","",c.get("r")):c for c in row.findall(N+"c")}
        active=cells.keys() & originals.keys()
        if not active:continue
        p=value(cells.get("K"))
        for col in active:conditions[col].add(p)
        observed.append((row,cells.get("K"),active,p))
    uniform={col:next(iter(ps)) for col,ps in conditions.items() if len(ps)==1}
    for c in original:fifth.remove(c)
    label(fifth,"A5","Presión del grupo")
    for col,c in originals.items():
        c.set("r",col+"4");fourth.append(c)
        if uniform.get(col):label(fifth,col+"5",uniform[col])
    for row,cell,cols,p in observed:
        if p and all(uniform.get(col)==p for col in cols):row.remove(cell)
        for col in cols:
            remaining=p if cell is not None and cell.getparent() is row else ""
            if (remaining or uniform.get(col,""))!=p:raise ValueError("Cambio de presión al mover la cabecera")
    for row in (fourth,fifth):row.attrib.pop("spans",None)
    return ET.tostring(root,encoding="utf-8",xml_declaration=True,standalone=True)


def format_pressure(path:Path):
    tmp=path.with_suffix(".cabecera.tmp")
    with ZipFile(path) as source,ZipFile(tmp,"w") as target:
        for entry in source.infolist():
            data=source.read(entry)
            if re.fullmatch(r"xl/worksheets/sheet\d+\.xml",entry.filename):
                data=arrange(data)
            target.writestr(entry,data)
    tmp.replace(path)
