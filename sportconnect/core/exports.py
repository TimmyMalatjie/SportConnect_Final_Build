"""Tabular export helpers (CSV / XLSX / JSON) for owner-scoped downloads."""
import tablib
from django.http import HttpResponse

_CONTENT_TYPES = {
    "csv": "text/csv; charset=utf-8",
    "xlsx": "application/vnd.openxmlformats-officedocument.spreadsheetml.sheet",
    "json": "application/json",
}


def export_response(filename, header, rows, fmt="csv"):
    """Build an attachment HttpResponse from a header row + data rows."""
    fmt = fmt if fmt in _CONTENT_TYPES else "csv"
    data = tablib.Dataset()
    data.headers = list(header)
    for row in rows:
        data.append(list(row))
    exported = data.export(fmt)
    if isinstance(exported, str):
        content = exported.encode("utf-8")
    else:
        content = exported
    response = HttpResponse(content, content_type=_CONTENT_TYPES[fmt])
    response["Content-Disposition"] = f'attachment; filename="{filename}"'
    return response
