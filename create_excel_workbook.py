import json
from pathlib import Path

from openpyxl import Workbook
from openpyxl.chart import PieChart, Reference
from openpyxl.formatting.rule import FormulaRule
from openpyxl.styles import Alignment, Border, Font, PatternFill, Side
from openpyxl.worksheet.datavalidation import DataValidation
from openpyxl.worksheet.table import Table, TableStyleInfo


ROOT = Path(__file__).resolve().parent
DATA_FILE = ROOT / "data" / "reservations.json"
OUTPUT_FILE = ROOT / "CI Bed Manager.xlsx"
MAX_ROWS = 201


def load_reservations():
    if not DATA_FILE.exists():
        return []
    try:
        data = json.loads(DATA_FILE.read_text())
    except json.JSONDecodeError:
        return []
    if not isinstance(data, list):
        return []
    return data


def style_header(row):
    for cell in row:
        cell.fill = PatternFill("solid", fgColor="1F7A72")
        cell.font = Font(color="FFFFFF", bold=True)
        cell.alignment = Alignment(horizontal="center", vertical="center", wrap_text=True)


def set_widths(sheet, widths):
    for column, width in widths.items():
        sheet.column_dimensions[column].width = width


def add_title(sheet, title, subtitle=None):
    sheet["A1"] = title
    sheet["A1"].font = Font(size=20, bold=True, color="23313A")
    if subtitle:
        sheet["A2"] = subtitle
        sheet["A2"].font = Font(size=11, color="6B7980")
        sheet["A2"].alignment = Alignment(wrap_text=True)


def main():
    reservations = load_reservations()
    wb = Workbook()
    manager = wb.active
    manager.title = "Manager"
    dashboard = wb.create_sheet("Dashboard")
    patient = wb.create_sheet("Patient View")
    calendar = wb.create_sheet("Calendar")
    instructions = wb.create_sheet("Instructions")

    theme_fill = PatternFill("solid", fgColor="E9F4F1")
    soft_fill = PatternFill("solid", fgColor="F5FBF9")
    warning_fill = PatternFill("solid", fgColor="FFF2CC")
    danger_fill = PatternFill("solid", fgColor="FCE4E4")
    good_fill = PatternFill("solid", fgColor="E2F0D9")
    muted_fill = PatternFill("solid", fgColor="F4F6F7")
    border = Border(
        left=Side(style="thin", color="D9E2E3"),
        right=Side(style="thin", color="D9E2E3"),
        top=Side(style="thin", color="D9E2E3"),
        bottom=Side(style="thin", color="D9E2E3"),
    )

    # Manager sheet
    add_title(
        manager,
        "CI-28 Bed Manager",
        "Edit reservations here. Share the workbook from Google Drive as Viewer for patients.",
    )
    headers = [
        "ID",
        "Patient Name",
        "Contact Number",
        "Admission Date",
        "Duration Days",
        "End Date",
        "Reminder Date",
        "Status",
        "Notes",
        "Overlap Check",
    ]
    for col, header in enumerate(headers, 1):
        manager.cell(3, col).value = header
    style_header(manager[3])
    manager.freeze_panes = "A4"
    set_widths(
        manager,
        {
            "A": 12,
            "B": 26,
            "C": 18,
            "D": 16,
            "E": 14,
            "F": 16,
            "G": 16,
            "H": 14,
            "I": 30,
            "J": 28,
        },
    )

    for row in range(4, MAX_ROWS + 1):
        index = row - 4
        item = reservations[index] if index < len(reservations) else {}
        manager.cell(row, 1).value = item.get("id") or f"=IF(B{row}=\"\",\"\",\"R\"&TEXT(ROW()-3,\"000\"))"
        manager.cell(row, 2).value = item.get("name", "")
        manager.cell(row, 3).value = item.get("contact", "")
        manager.cell(row, 4).value = item.get("startDate", "")
        manager.cell(row, 5).value = item.get("duration", "")
        manager.cell(row, 6).value = f'=IF(OR(D{row}="",E{row}=""),"",D{row}+E{row}-1)'
        manager.cell(row, 7).value = f'=IF(D{row}="","",D{row}-1)'
        manager.cell(row, 8).value = (
            f'=IF(F{row}="","",IF(F{row}<TODAY(),"Completed",'
            f'IF(D{row}>TODAY(),"Upcoming","Active")))'
        )
        manager.cell(row, 10).value = (
            f'=IF(B{row}="","",IF(COUNTIFS($D$4:$D${MAX_ROWS},"<="&F{row},'
            f'$F$4:$F${MAX_ROWS},">="&D{row},$B$4:$B${MAX_ROWS},"<>")>1,'
            f'"Conflict: overlaps another reservation","OK"))'
        )
        for col in range(1, 11):
            cell = manager.cell(row, col)
            cell.border = border
            cell.alignment = Alignment(vertical="top", wrap_text=True)
        for col in (4, 6, 7):
            manager.cell(row, col).number_format = "mmmm d, yyyy"

    table = Table(displayName="Reservations", ref=f"A3:J{MAX_ROWS}")
    table.tableStyleInfo = TableStyleInfo(
        name="TableStyleMedium2",
        showFirstColumn=False,
        showLastColumn=False,
        showRowStripes=True,
        showColumnStripes=False,
    )
    manager.add_table(table)
    manager.add_data_validation(DataValidation(type="whole", operator="greaterThanOrEqual", formula1="1"))
    manager.data_validations.dataValidation[-1].add(f"E4:E{MAX_ROWS}")
    manager.add_data_validation(DataValidation(type="date", operator="greaterThanOrEqual", formula1="TODAY()"))
    manager.data_validations.dataValidation[-1].add(f"D4:D{MAX_ROWS}")
    manager.conditional_formatting.add(
        f"J4:J{MAX_ROWS}",
        FormulaRule(formula=['LEFT($J4,8)="Conflict"'], fill=danger_fill),
    )
    manager.conditional_formatting.add(
        f"H4:H{MAX_ROWS}",
        FormulaRule(formula=['$H4="Completed"'], fill=muted_fill),
    )

    # Dashboard sheet
    add_title(dashboard, "Bed Status Dashboard", "Quick owner view generated from the Manager sheet.")
    dashboard["A4"] = "Current Bed Status"
    dashboard["B4"] = '=IF(COUNTIFS(Manager!$D$4:$D$201,"<="&TODAY(),Manager!$F$4:$F$201,">="&TODAY())>0,"Occupied","Available")'
    dashboard["A5"] = "Current Patient"
    dashboard["B5"] = '=IFERROR(INDEX(Manager!$B$4:$B$201,MATCH(1,(Manager!$D$4:$D$201<=TODAY())*(Manager!$F$4:$F$201>=TODAY()),0)),"None")'
    dashboard["A6"] = "Active / Upcoming Reservations"
    dashboard["B6"] = '=COUNTIFS(Manager!$B$4:$B$201,"<>",Manager!$H$4:$H$201,"<>Completed")'
    dashboard["A7"] = "Conflicts"
    dashboard["B7"] = '=COUNTIF(Manager!$J$4:$J$201,"Conflict*")'
    dashboard["A8"] = "Last Refreshed"
    dashboard["B8"] = "=NOW()"
    dashboard["B8"].number_format = "mmmm d, yyyy h:mm AM/PM"
    for row in range(4, 9):
        dashboard.cell(row, 1).font = Font(bold=True)
        dashboard.cell(row, 1).fill = theme_fill
        dashboard.cell(row, 2).fill = soft_fill
        dashboard.cell(row, 1).border = border
        dashboard.cell(row, 2).border = border
    set_widths(dashboard, {"A": 30, "B": 36, "D": 18, "E": 16})
    dashboard["D4"] = "Status"
    dashboard["E4"] = "Count"
    dashboard["D5"] = "Active"
    dashboard["E5"] = '=COUNTIF(Manager!$H$4:$H$201,"Active")'
    dashboard["D6"] = "Upcoming"
    dashboard["E6"] = '=COUNTIF(Manager!$H$4:$H$201,"Upcoming")'
    dashboard["D7"] = "Completed"
    dashboard["E7"] = '=COUNTIF(Manager!$H$4:$H$201,"Completed")'
    style_header(dashboard[4][3:5])
    for row in range(5, 8):
        dashboard.cell(row, 4).border = border
        dashboard.cell(row, 5).border = border
    chart = PieChart()
    chart.title = "Reservation Status"
    labels = Reference(dashboard, min_col=4, min_row=5, max_row=7)
    data = Reference(dashboard, min_col=5, min_row=4, max_row=7)
    chart.add_data(data, titles_from_data=True)
    chart.set_categories(labels)
    dashboard.add_chart(chart, "D10")

    # Patient View sheet
    add_title(patient, "Patient Bed Status", "Read-only view for checking the current CI-28 reservation status.")
    patient_headers = ["Patient", "Admission Date", "End Date", "Duration", "Status"]
    for col, header in enumerate(patient_headers, 1):
        patient.cell(4, col).value = header
    style_header(patient[4])
    set_widths(patient, {"A": 28, "B": 18, "C": 18, "D": 12, "E": 16})
    patient.freeze_panes = "A5"
    for row in range(5, MAX_ROWS + 1):
        source_row = row - 1
        patient.cell(row, 1).value = f'=IF(OR(Manager!$B{source_row}="",Manager!$H{source_row}="Completed"),"",Manager!$B{source_row})'
        patient.cell(row, 2).value = f'=IF($A{row}="","",Manager!$D{source_row})'
        patient.cell(row, 3).value = f'=IF($A{row}="","",Manager!$F{source_row})'
        patient.cell(row, 4).value = f'=IF($A{row}="","",Manager!$E{source_row})'
        patient.cell(row, 5).value = f'=IF($A{row}="","",Manager!$H{source_row})'
        for col in range(1, 6):
            patient.cell(row, col).border = border
            patient.cell(row, col).alignment = Alignment(vertical="top", wrap_text=True)
        patient.cell(row, 2).number_format = "mmmm d, yyyy"
        patient.cell(row, 3).number_format = "mmmm d, yyyy"
    patient.conditional_formatting.add(
        f"A5:E{MAX_ROWS}",
        FormulaRule(formula=['$E5="Active"'], fill=good_fill),
    )
    patient.conditional_formatting.add(
        f"A5:E{MAX_ROWS}",
        FormulaRule(formula=['$E5="Upcoming"'], fill=warning_fill),
    )
    patient.protection.sheet = True

    # Calendar sheet
    add_title(calendar, "Reservation Calendar", "Change the month start date in B3.")
    calendar["A3"] = "Month"
    calendar["B3"] = "=DATE(YEAR(TODAY()),MONTH(TODAY()),1)"
    calendar["B3"].number_format = "mmmm yyyy"
    calendar["A3"].font = Font(bold=True)
    calendar["A3"].fill = theme_fill
    calendar["B3"].fill = soft_fill
    days = ["Sun", "Mon", "Tue", "Wed", "Thu", "Fri", "Sat"]
    for col, day in enumerate(days, 1):
        cell = calendar.cell(5, col)
        cell.value = day
        cell.fill = PatternFill("solid", fgColor="23313A")
        cell.font = Font(color="FFFFFF", bold=True)
        cell.alignment = Alignment(horizontal="center")
        calendar.column_dimensions[cell.column_letter].width = 22
    for week in range(6):
        date_row = 6 + week * 2
        status_row = date_row + 1
        for day_index in range(7):
            col = day_index + 1
            offset = week * 7 + day_index
            date_cell = calendar.cell(date_row, col)
            status_cell = calendar.cell(status_row, col)
            date_cell.value = f"=$B$3-WEEKDAY($B$3,1)+1+{offset}"
            date_cell.number_format = "d"
            date_cell.fill = theme_fill
            date_cell.font = Font(bold=True)
            date_cell.alignment = Alignment(horizontal="left", vertical="top")
            status_cell.value = (
                f'=IF(MONTH({date_cell.coordinate})<>MONTH($B$3),"",'
                f'IF({date_cell.coordinate}<TODAY(),"Not available",'
                f'IFERROR(TEXTJOIN(CHAR(10),TRUE,FILTER(Manager!$B$4:$B$201,'
                f'(Manager!$B$4:$B$201<>"")*({date_cell.coordinate}>=Manager!$D$4:$D$201)*'
                f'({date_cell.coordinate}<=Manager!$F$4:$F$201))),"Available")))'
            )
            status_cell.alignment = Alignment(wrap_text=True, vertical="top")
            status_cell.fill = soft_fill
            date_cell.border = border
            status_cell.border = border
            calendar.row_dimensions[status_row].height = 48
    calendar.conditional_formatting.add(
        "A7:G17",
        FormulaRule(formula=['A7="Available"'], fill=good_fill),
    )
    calendar.conditional_formatting.add(
        "A7:G17",
        FormulaRule(formula=['A7="Not available"'], fill=muted_fill),
    )
    calendar.protection.sheet = True

    # Instructions
    add_title(instructions, "How to Use This Workbook")
    instructions["A3"] = "1. Upload this .xlsx file to Google Drive."
    instructions["A4"] = "2. Open it with Google Sheets."
    instructions["A5"] = "3. Keep your own access as Editor. Share with patients as Viewer."
    instructions["A6"] = "4. Add and edit reservations only on the Manager sheet."
    instructions["A7"] = "5. Patient View and Calendar update from the Manager sheet."
    instructions["A8"] = "6. Completed reservations are marked Completed after the end date."
    instructions["A10"] = "Note"
    instructions["A11"] = "Google Drive sharing controls provide the read-only patient access. Do not give patients Editor access."
    set_widths(instructions, {"A": 110})
    for row in range(3, 12):
        instructions.cell(row, 1).alignment = Alignment(wrap_text=True)
    instructions["A10"].font = Font(bold=True)

    for sheet in wb.worksheets:
        sheet.sheet_view.showGridLines = False

    wb.save(OUTPUT_FILE)
    print(OUTPUT_FILE)


if __name__ == "__main__":
    main()
