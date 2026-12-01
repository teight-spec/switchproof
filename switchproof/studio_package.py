"""Deterministic review downloads; don't put raw source exports in shared packets."""

from io import BytesIO
from zipfile import ZipFile, ZipInfo, ZIP_DEFLATED


def zipped(items):
    buf = BytesIO()
    with ZipFile(buf, "w") as z:
        for k, v in sorted(items.items()):
            info = ZipInfo(k, (2020, 1, 1, 0, 0, 0))
            info.compress_type = ZIP_DEFLATED
            z.writestr(info, v)
    return buf.getvalue()
