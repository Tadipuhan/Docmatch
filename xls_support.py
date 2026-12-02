"""Read-only optional legacy Excel .xls metadata. No network or Excel automation.

Requires xlrd 2.x in the build venv. The spreadsheet is supplementary;
no values overwrite the authoritative SI or PL PDF or invent PDF highlights.
"""
from pathlib import Path
import re

OLE_MAGIC=b'\xd0\xcf\x11\xe0\xa1\xb1\x1a\xe1'


def verify_xls(path):
    p=Path(path)
    if p.suffix.lower()!='.xls' or not p.is_file():
        raise ValueError('SI Excel opsional harus berupa file .xls yang tersedia.')
    if p.stat().st_size>30*1024*1024:
        raise ValueError('SI Excel terlalu besar (batas 30 MB).')
    with p.open('rb') as stream:
        if stream.read(8)!=OLE_MAGIC:
            raise ValueError('File .xls bukan Excel 97-2003 yang valid.')
    return p


def inspect_xls(path):
    """Return safe supplemental sheet summary, never a replacement for SI PDF.

    Reads workbook values only (no macros are executed). Because labels differ
    across Excel templates, unrecognised cells are not mapped to SWB fields.
    """
    p=verify_xls(path)
    try:
        import xlrd
    except ImportError:
        # Optional upload remains usable even in a source-only installation.
        # Be explicit that the workbook is NOT parsed; PDF SI/PL stay authoritative.
        return {'path':str(p),'sheets':[],'detected_tokens':[],
                'status':'Excel tersimpan, tetapi belum dibaca: install xlrd untuk membaca isi sel',
                'parsed':False}
    try:
        book=xlrd.open_workbook(str(p), on_demand=True)
    except Exception as exc:
        raise ValueError('Workbook SI Excel tidak dapat dibaca: '+str(exc)) from exc
    try:
        sheets=[]; markers=[]
        for sheet in book.sheets()[:20]:
            sheets.append({'name':sheet.name,'rows':sheet.nrows,'columns':sheet.ncols})
            for row_idx in range(min(sheet.nrows,150)):
                for col_idx in range(min(sheet.ncols,45)):
                    value=sheet.cell_value(row_idx,col_idx)
                    if isinstance(value,str):
                        val=value.strip()
                        if not val:continue
                        # Collect only exact shipment-like tokens as metadata;
                        # no positional claims without verified cell headers.
                        for match in re.finditer(r'\b(?:[A-Z]{4}\d{7}|[A-Z0-9]{2}\d{2}[A-Z0-9]{3,})\b',val,re.I):
                            token=match.group(0).upper()
                            if token not in markers:markers.append(token)
        return {'path':str(p),'sheets':sheets,'detected_tokens':markers[:40],
                'status':'Excel terbaca; sumber perbandingan tetap SI PDF + PL PDF',
                'parsed':True}
    finally:
        book.release_resources()
