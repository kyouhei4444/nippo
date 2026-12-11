# -*- coding: utf-8 -*-
"""元の日報（.xls）から、書き込み用の雛形 youshiki/nippo.xlsx を作る。Excel が必要（開発用）。
    python pc/make_youshiki.py ../../日報/作業日報第4版.xls
1枚目のシートだけを使い、前に書かれた内容・選択肢リスト・印とチェック欄の図形を取り除く。"""
import copy
import shutil
import sys
import tempfile
from pathlib import Path

import openpyxl
import win32com.client
from openpyxl.styles import Alignment, Border, Font
from openpyxl.utils import column_index_from_string as N
from openpyxl.worksheet.pagebreak import Break, ColBreak

LAST_ROW, LAST_COL = 47, N('W')

# 日ごとに書き込む欄（見出しは残す）
CLEAR = ('C6:G7', 'B8:D8', 'F8:G8', 'C9:F9', 'B10:C11', 'F10:G11', 'B12:G14', 'B15:G27', 'C28:G31', 'B32:G32',
         'B33:G43', 'B44:G47', 'K1:Q5', 'I8:W15', 'L16:W17', 'I20:W27', 'L28:W29', 'I35:W37', 'L38:W39', 'I44:W47')


def to_xlsx(src, dst):
    """原本には触らず、写しを .xlsx に変換する。"""
    tmp = dst.with_suffix('.xls')
    shutil.copy(src, tmp)
    x = win32com.client.DispatchEx('Excel.Application')
    x.Visible = x.DisplayAlerts = False
    try:
        wb = x.Workbooks.Open(str(tmp), 0, True)
        wb.SaveAs(str(dst), 51)
        wb.Close(False)
    finally:
        x.Quit()


def check_cell(ws, row, text):
    """行の右端2列を分けて、□ の欄にする（元はチェックボックスの図形）。"""
    old = {c: copy.copy(ws.cell(row, c).border) for c in range(2, 8)}
    ws.unmerge_cells(f'B{row}:G{row}')
    for c, b in old.items():
        ws.cell(row, c)._style = copy.copy(ws.cell(row, 2)._style)
        ws.cell(row, c).border = Border(left=b.left if c == 2 else None, right=b.right if c == 7 else None,
                                        top=b.top, bottom=b.bottom)
    ws.merge_cells(f'B{row}:E{row}')
    ws.merge_cells(f'F{row}:G{row}')
    c = ws[f'F{row}']
    c.value = text
    c.font = Font(name='ＭＳ 明朝', size=10)
    c.alignment = Alignment(horizontal='right', vertical='center', shrink_to_fit=True)


def main(src):
    with tempfile.TemporaryDirectory() as t:
        p = Path(t) / 'moto.xlsx'
        to_xlsx(Path(src).resolve(), p)
        wb = openpyxl.load_workbook(p)
    for s in wb.worksheets[1:]:
        wb.remove(s)
    ws = wb.worksheets[0]
    ws.title = '様式'
    for ref in CLEAR:
        for row in ws[ref]:
            for c in row:
                if not isinstance(c, openpyxl.cell.cell.MergedCell):
                    c.value = None
    for ref in ('C6', 'K1'):                                 # 和暦の書式は openpyxl で読めず消えるので、付け直す
        ws[ref].number_format = '[$-411]ggge"年"m"月"d"日"'
    ws.delete_rows(LAST_ROW + 1, ws.max_row)                 # 安全管理の選択肢
    ws.delete_cols(LAST_COL + 1, ws.max_column)              # 社員名簿などの選択肢
    ws.data_validations.dataValidation = []
    ws._images, ws._charts, ws.legacy_drawing = [], [], None
    check_cell(ws, 45, '□「外部対応表」の発行')
    check_cell(ws, 47, '□「ヒヤリハット」の発行')
    for n in list(wb.defined_names):
        del wb.defined_names[n]
    ws.print_area = f'A1:W{LAST_ROW}'
    ws.col_breaks = ColBreak(brk=[Break(id=8, max=1048575, man=True)])   # H列の右で改ページ（裏面は I列から）
    wb._external_links = []
    wb.properties = openpyxl.packaging.core.DocumentProperties(creator='作業日報アプリ')
    out = Path(__file__).parent / 'youshiki' / 'nippo.xlsx'
    out.parent.mkdir(exist_ok=True)
    wb.save(out)
    print(out)


if __name__ == '__main__':
    main(sys.argv[1])
