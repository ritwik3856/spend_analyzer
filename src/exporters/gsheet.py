from pathlib import Path

import gspread


def _find_project_root() -> Path:
    path = Path(__file__).resolve().parent
    while path != path.parent:
        if (path / "config").is_dir():
            return path
        path = path.parent
    raise FileNotFoundError("Could not find project root")


class GSheetExporter:
    SPREADSHEET_ID = "1sF2Q0b6RytYY4JcDeQFHPdRueCXLZD1bap3EWmipIKM"

    def __init__(self):
        creds_path = _find_project_root() / "config" / "gsheet_credentials.json"
        if not creds_path.exists():
            raise FileNotFoundError(
                f"Google credentials not found at {creds_path}. "
                "See README for setup instructions."
            )
        self._gc = gspread.service_account(filename=str(creds_path))
        self._sh = self._gc.open_by_key(self.SPREADSHEET_ID)

    def tab_exists(self, title: str) -> bool:
        return any(ws.title == title for ws in self._sh.worksheets())

    def export(
        self,
        month_label: str,
        aggregated: dict,
        financial_assets: dict,
        loans: dict,
        source_tab: str | None = None,
        overwrite: bool = False,
    ):
        tab_title = _month_label_to_tab(month_label)

        if self.tab_exists(tab_title):
            if not overwrite:
                raise ValueError(
                    f"Tab '{tab_title}' already exists. Use --force to overwrite."
                )
            ws = self._sh.worksheet(tab_title)
        else:
            template = self._get_source_tab(source_tab)
            ws = template.duplicate(new_sheet_name=tab_title)
            self._move_to_end(ws)

        self._unmerge_right_panel(ws)
        self._write_values(ws, aggregated, financial_assets, loans)
        self._apply_formatting(ws)

    def _get_source_tab(self, source_tab: str | None) -> gspread.Worksheet:
        if source_tab:
            return self._sh.worksheet(source_tab)
        worksheets = self._sh.worksheets()
        return worksheets[-1]

    def _move_to_end(self, ws: gspread.Worksheet):
        total = len(self._sh.worksheets())
        self._sh.batch_update({
            "requests": [{
                "updateSheetProperties": {
                    "properties": {"sheetId": ws.id, "index": total},
                    "fields": "index",
                }
            }]
        })

    def _unmerge_right_panel(self, ws: gspread.Worksheet):
        """Unmerge all merged cells in columns H-I (rows 14+) so we can write freely."""
        sheet_id = ws.id
        meta = self._sh.fetch_sheet_metadata()

        merges_to_remove = []
        for sheet in meta["sheets"]:
            if sheet["properties"]["sheetId"] == sheet_id:
                for m in sheet.get("merges", []):
                    if m["startColumnIndex"] >= 7 and m["startRowIndex"] >= 13:
                        merges_to_remove.append(m)
                break

        if merges_to_remove:
            requests = [
                {
                    "unmergeCells": {
                        "range": {
                            "sheetId": sheet_id,
                            "startRowIndex": m["startRowIndex"],
                            "endRowIndex": m["endRowIndex"],
                            "startColumnIndex": m["startColumnIndex"],
                            "endColumnIndex": m["endColumnIndex"],
                        }
                    }
                }
                for m in merges_to_remove
            ]
            self._sh.batch_update({"requests": requests})

    def _write_values(
        self,
        ws: gspread.Worksheet,
        aggregated: dict,
        financial_assets: dict,
        loans: dict,
    ):
        income = aggregated.get("income", {})
        fixed = aggregated.get("fixed", {})
        fun = aggregated.get("fun", {})
        future_you = aggregated.get("future_you", {})
        big_spend = aggregated.get("big_spend", {})
        family_spend = aggregated.get("family_spend", {})

        income_items = [(k, v) for k, v in income.items() if v != 0]
        fixed_items = [(k, v) for k, v in fixed.items() if v != 0]
        fun_items = [(k, v) for k, v in fun.items() if v != 0]
        future_items = [(k, v) for k, v in future_you.items() if v != 0]
        big_items = [(k, v) for k, v in big_spend.items() if v != 0]
        family_items = [(k, v) for k, v in family_spend.items() if v != 0]

        ws.batch_clear([
            "A1:D5",
            "A8:B99",
            "C8:D28",
            "E8:F28",
            "H13:I99",
        ])

        batch: list[dict] = []

        for i in range(max(1, (len(income_items) + 1) // 2)):
            row = i + 1
            idx1 = i * 2
            idx2 = i * 2 + 1
            if idx1 < len(income_items):
                batch.append({"range": f"A{row}", "values": [[income_items[idx1][0], income_items[idx1][1]]]})
            if idx2 < len(income_items):
                batch.append({"range": f"C{row}", "values": [[income_items[idx2][0], income_items[idx2][1]]]})

        batch.append({"range": "B6", "values": [["=SUM(B1:B5)+SUM(D1:D5)"]]})

        for i, (name, amount) in enumerate(fixed_items):
            batch.append({"range": f"A{8 + i}", "values": [[name, amount]]})

        for i, (name, amount) in enumerate(fun_items):
            batch.append({"range": f"C{8 + i}", "values": [[name, amount]]})

        for i, (name, amount) in enumerate(future_items):
            batch.append({"range": f"E{8 + i}", "values": [[name, amount]]})

        self._layout = {}

        # Financial Assets: 2-row merged header at 14-15, items from 16
        row = 14
        self._layout["fa_header"] = row
        batch.append({"range": f"H{row}", "values": [["Financial Assets", "Invested Amount"]]})
        row += 2
        self._layout["fa_items_start"] = row
        fa_count = 0
        for name, value in financial_assets.items():
            batch.append({"range": f"H{row}", "values": [[name, value]]})
            row += 1
            fa_count += 1
        self._layout["fa_items_count"] = fa_count

        row += 1  # blank separator

        # Loan: 2-row merged header, items after
        self._layout["loan_header"] = row
        batch.append({"range": f"H{row}", "values": [["Loan", "Amount Left"]]})
        row += 2
        self._layout["loan_items_start"] = row
        loan_count = 0
        for name, value in loans.items():
            batch.append({"range": f"H{row}", "values": [[name, value]]})
            row += 1
            loan_count += 1
        self._layout["loan_items_count"] = loan_count

        row += 1  # blank separator

        # Big Spends: single-row header, items after
        if big_items:
            self._layout["big_header"] = row
            batch.append({"range": f"H{row}", "values": [["Big Spends", "Amount spend"]]})
            row += 1
            self._layout["big_items_start"] = row
            big_count = 0
            for name, value in big_items:
                batch.append({"range": f"H{row}", "values": [[name, value]]})
                row += 1
                big_count += 1
            self._layout["big_items_count"] = big_count
            row += 1

        # Family Spend: single-row header, items after
        if family_items:
            self._layout["family_header"] = row
            batch.append({"range": f"H{row}", "values": [["Family Spend", "Amount spend"]]})
            row += 1
            self._layout["family_items_start"] = row
            fam_count = 0
            for name, value in family_items:
                batch.append({"range": f"H{row}", "values": [[name, value]]})
                row += 1
                fam_count += 1
            self._layout["family_items_count"] = fam_count

        # Note box: 3 blank rows below the last section, then a red "NOTE :" label
        # (H) beside an empty 2-row cell (I) for the user to type free-form notes.
        row += 3
        self._layout["note_header"] = row
        self._layout["note_rows"] = 2
        batch.append({"range": f"H{row}", "values": [["NOTE :"]]})
        row += self._layout["note_rows"]

        self._layout["last_row"] = row

        if batch:
            ws.batch_update(batch, value_input_option="USER_ENTERED")

    # Rainbow palette from the template (H=label darker, I=value lighter)
    _COLORS_H = [
        {"red": 0.92, "green": 0.60, "blue": 0.60},
        {"red": 0.98, "green": 0.80, "blue": 0.61},
        {"red": 0.71, "green": 0.84, "blue": 0.66},
        {"red": 0.64, "green": 0.77, "blue": 0.79},
        {"red": 0.64, "green": 0.76, "blue": 0.96},
        {"red": 0.71, "green": 0.65, "blue": 0.84},
        {"red": 0.84, "green": 0.65, "blue": 0.74},
    ]
    _COLORS_I = [
        {"red": 0.96, "green": 0.80, "blue": 0.80},
        {"red": 1.00, "green": 0.95, "blue": 0.80},
        {"red": 0.85, "green": 0.92, "blue": 0.83},
        {"red": 0.82, "green": 0.88, "blue": 0.89},
        {"red": 0.79, "green": 0.85, "blue": 0.97},
        {"red": 0.85, "green": 0.82, "blue": 0.91},
        {"red": 0.92, "green": 0.82, "blue": 0.86},
    ]

    def _apply_formatting(self, ws: gspread.Worksheet):
        sheet_id = ws.id
        lay = self._layout
        WHITE = {"red": 1, "green": 1, "blue": 1}
        GRAY = {"red": 0.8, "green": 0.8, "blue": 0.8}
        ORANGE = {"red": 1.0, "green": 0.8, "blue": 0.6}
        LIGHT_BLUE = {"red": 0.8, "green": 0.9, "blue": 1.0}

        requests = []

        # Apply Montserrat 11 to all data areas (template default font) and reset
        # stale text color/bold. The tab is duplicated from the previous month, so
        # leftover font color (e.g. a red refund/negative cell) bleeds onto data
        # rows. Reset to plain black, non-bold; headers/items re-apply below.
        BLACK = {"red": 0, "green": 0, "blue": 0}
        font_cell = {"userEnteredFormat": {"textFormat": {
            "fontFamily": "Montserrat", "fontSize": 11, "bold": False, "foregroundColor": BLACK,
        }}}
        font_fields = ("userEnteredFormat.textFormat.fontFamily,userEnteredFormat.textFormat.fontSize,"
                       "userEnteredFormat.textFormat.bold,userEnteredFormat.textFormat.foregroundColor")
        for rng in [
            {"startRowIndex": 0, "endRowIndex": 5, "startColumnIndex": 0, "endColumnIndex": 4},   # A1:D5 income
            {"startRowIndex": 7, "endRowIndex": 99, "startColumnIndex": 0, "endColumnIndex": 6},   # A8:F99 buckets
            {"startRowIndex": 13, "endRowIndex": 99, "startColumnIndex": 7, "endColumnIndex": 9},  # H14:I99 right panel
        ]:
            rng["sheetId"] = sheet_id
            requests.append({"repeatCell": {"range": rng, "cell": font_cell, "fields": font_fields}})

        # Income label columns (A and C, rows 1-5): center-align for consistency
        for col in (0, 2):
            requests.append({
                "repeatCell": {
                    "range": {"sheetId": sheet_id, "startRowIndex": 0, "endRowIndex": 5,
                              "startColumnIndex": col, "endColumnIndex": col + 1},
                    "cell": {"userEnteredFormat": {"horizontalAlignment": "CENTER"}},
                    "fields": "userEnteredFormat.horizontalAlignment",
                }
            })

        def _bg(r0, r1, c0, c1, bg):
            requests.append({
                "repeatCell": {
                    "range": {"sheetId": sheet_id, "startRowIndex": r0, "endRowIndex": r1,
                              "startColumnIndex": c0, "endColumnIndex": c1},
                    "cell": {"userEnteredFormat": {"backgroundColor": bg}},
                    "fields": "userEnteredFormat.backgroundColor",
                }
            })

        def _header_style(r0, r1, bg):
            for col in (7, 8):
                requests.append({
                    "mergeCells": {
                        "range": {"sheetId": sheet_id, "startRowIndex": r0, "endRowIndex": r1,
                                  "startColumnIndex": col, "endColumnIndex": col + 1},
                        "mergeType": "MERGE_ALL",
                    }
                })
            requests.append({
                "repeatCell": {
                    "range": {"sheetId": sheet_id, "startRowIndex": r0, "endRowIndex": r1,
                              "startColumnIndex": 7, "endColumnIndex": 9},
                    "cell": {"userEnteredFormat": {
                        "backgroundColor": bg,
                        "textFormat": {"bold": True},
                        "horizontalAlignment": "CENTER",
                    }},
                    "fields": "userEnteredFormat.backgroundColor,userEnteredFormat.textFormat.bold,userEnteredFormat.horizontalAlignment",
                }
            })

        def _single_header_style(r0, bg):
            requests.append({
                "repeatCell": {
                    "range": {"sheetId": sheet_id, "startRowIndex": r0, "endRowIndex": r0 + 1,
                              "startColumnIndex": 7, "endColumnIndex": 9},
                    "cell": {"userEnteredFormat": {
                        "backgroundColor": bg,
                        "textFormat": {"bold": True},
                        "horizontalAlignment": "CENTER",
                    }},
                    "fields": "userEnteredFormat.backgroundColor,userEnteredFormat.textFormat.bold,userEnteredFormat.horizontalAlignment",
                }
            })

        def _color_items(start_row, count):
            n = len(self._COLORS_H)
            for i in range(count):
                r0 = start_row - 1 + i
                _bg(r0, r0 + 1, 7, 8, self._COLORS_H[i % n])
                _bg(r0, r0 + 1, 8, 9, self._COLORS_I[i % n])
                requests.append({
                    "repeatCell": {
                        "range": {"sheetId": sheet_id, "startRowIndex": r0, "endRowIndex": r0 + 1,
                                  "startColumnIndex": 7, "endColumnIndex": 8},
                        "cell": {"userEnteredFormat": {"textFormat": {"bold": True}}},
                        "fields": "userEnteredFormat.textFormat.bold",
                    }
                })

        # Clear stale backgrounds in right panel (H through J)
        _bg(12, 99, 7, 10, WHITE)

        # Reset stale text formatting in the right panel. The tab is duplicated
        # from the previous month, whose section boundaries fall on different
        # rows — so prior header styling (bold + CENTER) bleeds onto cells that
        # are data rows this month. Backgrounds are reset above; do the same for
        # bold/alignment, then headers + items re-apply their own styles below.
        requests.append({
            "repeatCell": {
                "range": {"sheetId": sheet_id, "startRowIndex": 13, "endRowIndex": 99,
                          "startColumnIndex": 7, "endColumnIndex": 9},
                "cell": {"userEnteredFormat": {
                    "textFormat": {"bold": False},
                    "horizontalAlignment": "LEFT",
                }},
                "fields": "userEnteredFormat.textFormat.bold,userEnteredFormat.horizontalAlignment",
            }
        })

        # Indian number format on column I
        requests.append({
            "repeatCell": {
                "range": {"sheetId": sheet_id, "startRowIndex": 13, "endRowIndex": 99,
                          "startColumnIndex": 8, "endColumnIndex": 9},
                "cell": {"userEnteredFormat": {"numberFormat": {"type": "NUMBER", "pattern": "#,##,##0"}}},
                "fields": "userEnteredFormat.numberFormat",
            }
        })

        # Financial Assets: merged header + rainbow items
        fa_h = lay["fa_header"] - 1
        _header_style(fa_h, fa_h + 2, GRAY)
        _color_items(lay["fa_items_start"], lay["fa_items_count"])

        # Loan: merged header + rainbow items
        loan_h = lay["loan_header"] - 1
        _header_style(loan_h, loan_h + 2, GRAY)
        _color_items(lay["loan_items_start"], lay["loan_items_count"])

        # Big Spends: single header + rainbow items
        if "big_header" in lay:
            _single_header_style(lay["big_header"] - 1, ORANGE)
            _color_items(lay["big_items_start"], lay["big_items_count"])

        # Family Spend: single header + rainbow items
        if "family_header" in lay:
            _single_header_style(lay["family_header"] - 1, LIGHT_BLUE)
            _color_items(lay["family_items_start"], lay["family_items_count"])

        # Note box: red "NOTE :" label (H) + light-red note area (I), 2 rows tall
        if "note_header" in lay:
            nr = lay["note_header"] - 1
            rows = lay.get("note_rows", 2)
            RED = {"red": 0.92, "green": 0.60, "blue": 0.60}
            RED_LIGHT = {"red": 0.96, "green": 0.80, "blue": 0.80}
            for col in (7, 8):
                requests.append({
                    "mergeCells": {
                        "range": {"sheetId": sheet_id, "startRowIndex": nr, "endRowIndex": nr + rows,
                                  "startColumnIndex": col, "endColumnIndex": col + 1},
                        "mergeType": "MERGE_ALL",
                    }
                })
            _bg(nr, nr + rows, 7, 8, RED)
            _bg(nr, nr + rows, 8, 9, RED_LIGHT)
            requests.append({
                "repeatCell": {
                    "range": {"sheetId": sheet_id, "startRowIndex": nr, "endRowIndex": nr + rows,
                              "startColumnIndex": 7, "endColumnIndex": 8},
                    "cell": {"userEnteredFormat": {
                        "textFormat": {"bold": True},
                        "horizontalAlignment": "CENTER",
                        "verticalAlignment": "MIDDLE",
                    }},
                    "fields": "userEnteredFormat.textFormat.bold,userEnteredFormat.horizontalAlignment,userEnteredFormat.verticalAlignment",
                }
            })
            requests.append({
                "repeatCell": {
                    "range": {"sheetId": sheet_id, "startRowIndex": nr, "endRowIndex": nr + rows,
                              "startColumnIndex": 8, "endColumnIndex": 9},
                    "cell": {"userEnteredFormat": {
                        "horizontalAlignment": "LEFT",
                        "verticalAlignment": "TOP",
                        "wrapStrategy": "WRAP",
                    }},
                    "fields": "userEnteredFormat.horizontalAlignment,userEnteredFormat.verticalAlignment,userEnteredFormat.wrapStrategy",
                }
            })

        if requests:
            self._sh.batch_update({"requests": requests})


def _month_label_to_tab(label: str) -> str:
    if len(label) >= 4 and label[-2:].isdigit():
        return f"{label[:-2]} {label[-2:]}"
    return label


def has_credentials() -> bool:
    creds_path = _find_project_root() / "config" / "gsheet_credentials.json"
    return creds_path.exists()
