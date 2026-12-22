import io
import sys
import time
import zipfile
from pathlib import Path

import openpyxl
import pytest
from fastapi import HTTPException

sys.path.insert(0, str(Path(__file__).resolve().parents[3]))

from spokes.launcher.feature.service.feature_service import FeatureService  # noqa: E402

NAMESPACE = b'<worksheet xmlns="http://schemas.openxmlformats.org/spreadsheetml/2006/main"><sheetData>'


def xlsx(sheet_data: bytes | None = None) -> bytes:
    workbook = openpyxl.Workbook()
    for row in (["이름", "값"], ["가", 1], ["나", None]):
        workbook.active.append(row)
    source = io.BytesIO()
    workbook.save(source)
    if sheet_data is None:
        return source.getvalue()
    target = io.BytesIO()
    with zipfile.ZipFile(source) as old, zipfile.ZipFile(target, "w", zipfile.ZIP_DEFLATED) as new:
        for name in old.namelist():
            is_sheet = name.endswith("sheet1.xml")
            new.writestr(name, NAMESPACE + sheet_data + b"</sheetData></worksheet>" if is_sheet else old.read(name))
    return target.getvalue()


def test_normal_files_are_read():
    table = FeatureService._read_table("a.xlsx", xlsx())
    assert list(table.columns) == ["이름", "값"] and len(table) == 2
    text = '이름,값\n"가,나",1\n다,2\n'
    for encoding in ("utf-8-sig", "cp949"):
        table = FeatureService._read_table("a.csv", text.encode(encoding))
        assert table.values.tolist() == [["가,나", "1"], ["다", "2"]]


@pytest.mark.parametrize(("name", "content"), [
    ("many-rows.xlsx", xlsx(b"<row><c><v>1</v></c></row>" * 400_000)),
    ("unzipped-size.xlsx", xlsx(b"<row><c><v>1</v></c></row>" * 1_300_000)),
    ("far-cell.xlsx", xlsx(b'<row r="1"><c r="A1"><v>1</v></c></row><row r="90000"><c r="XFD90000"><v>1</v></c></row>')),
    ("row-gap.xlsx", xlsx(b'<row r="1"><c r="A1"><v>1</v></c></row><row r="1048576"><c r="A1048576"><v>1</v></c></row>')),
    ("many-rows.csv", b"1\n" * 1_000_000),
    ("many-columns.csv", b"," * 2_000_000),
], ids=lambda value: value if isinstance(value, str) else "")
def test_oversized_tables_are_rejected_quickly(name, content):
    started = time.perf_counter()
    with pytest.raises(HTTPException) as error:
        FeatureService._read_table(name, content)
    assert error.value.status_code == 413
    assert time.perf_counter() - started < 5
