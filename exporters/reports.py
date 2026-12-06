import io
import json
import zipfile

import pandas as pd
from openpyxl.formatting.rule import ColorScaleRule
from openpyxl.styles import Alignment, Font, PatternFill
from openpyxl.utils import get_column_letter

SHEETS = (
    "Executive Summary", "Source Comparison", "Raw Records", "Normalized Records",
    "Data Inconsistencies", "Duplicate Candidates", "Cross-Platform Price Diffs",
    "Geographical Issues", "Missing Fields", "Outliers", "Collection Errors",
)


def tables(bundle):
    run, report = bundle["run"], bundle["report"]
    issues = report["issues"]
    summary = [{"metric": key, "value": value} for key, value in {
        "run": run["id"], "mode": run["mode"], "started_at": run["started_at"],
        "finished_at": run["finished_at"], "settings": run["settings"],
        "records": len(bundle["normalized"]), "primary_records": sum(r["in_scope"] for r in bundle["normalized"]),
        "interpretation": "Data quality indicators do not measure market accuracy.",
    }.items()]
    by_id = {row["property_id"]: row for row in bundle["normalized"]}
    candidates = [row | {f"{side}_url": by_id[row[f"{side}_id"]]["url"] for side in ("left", "right")}
                  for row in report["matches"]]
    return dict(zip(SHEETS, [
        summary,
        [dict(section="source_quality", **row) for row in report["metrics"]] +
        [dict(section="comparable_group", **row) for row in report["groups"]],
        bundle["raw"], bundle["normalized"], issues, candidates, report["comparisons"],
        [row for row in issues if any(word in row["flag"] for word in ("coordinate", "geography", "phase"))],
        report["missing_fields"], [row for row in issues if "outlier" in row["flag"]],
        [row for row in bundle["events"] if row["status"] not in {"completed", "started"}],
    ]))


def spreadsheet_value(value):
    if isinstance(value, (list, dict)):
        value = json.dumps(value, ensure_ascii=False)
    if isinstance(value, str) and value.lstrip(" \t\r\n").startswith(("=", "+", "-", "@")):
        return "'" + value
    if isinstance(value, str):
        return "".join(c for c in value if c in "\t\n\r" or ord(c) >= 32)[:32767]
    return value


def render(bundle, kind):
    if kind == "json":
        return json.dumps(bundle, ensure_ascii=False, indent=2, allow_nan=False).encode()
    named = tables(bundle)
    output = io.BytesIO()
    if kind == "csv":
        with zipfile.ZipFile(output, "w", zipfile.ZIP_DEFLATED) as archive:
            for name, rows in named.items():
                frame = pd.DataFrame(rows or [{"status": "No records"}])
                archive.writestr(f"{name}.csv", frame.map(spreadsheet_value).to_csv(index=False))
        return output.getvalue()
    if kind != "excel":
        raise ValueError("Unsupported export format")
    with pd.ExcelWriter(output, engine="openpyxl") as writer:
        for name, rows in named.items():
            frame = pd.DataFrame(rows or [{"status": "No records"}])
            frame.map(spreadsheet_value).to_excel(writer, sheet_name=name, index=False)
            sheet = writer.sheets[name]
            sheet.freeze_panes = "A2"
            sheet.auto_filter.ref = sheet.dimensions
            for column in sheet.iter_cols():
                header, *cells = column
                header.font = Font(color="FFFFFF", bold=True)
                header.fill = PatternFill("solid", fgColor="184C55")
                header.alignment = Alignment(wrap_text=True)
                letter = get_column_letter(header.column)
                width = max(len(str(cell.value or "")) for cell in column)
                sheet.column_dimensions[letter].width = min(55, max(15, width + 2))
                if header.value in {"url", "left_url", "right_url"}:
                    for cell in cells:
                        if isinstance(cell.value, str) and cell.value.startswith(("https://", "http://")):
                            cell.hyperlink = cell.value
                            cell.style = "Hyperlink"
                if cells and (header.value.endswith("_pct") or header.value in {"quality_score", "confidence"}):
                    sheet.conditional_formatting.add(
                        f"{letter}2:{letter}{sheet.max_row}",
                        ColorScaleRule(start_type="min", start_color="FCE8DB", end_type="max", end_color="5AC2AF"),
                    )
    return output.getvalue()
