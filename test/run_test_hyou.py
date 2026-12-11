# -*- coding: utf-8 -*-
"""シートを写したときに様式が崩れないかを、Excel で PDF にして確かめる（Excel が必要）。
    python test/run_test_hyou.py <出力フォルダー>"""
import shutil
import sys
from pathlib import Path

import openpyxl
import pymupdf
import win32com.client

sys.stdout.reconfigure(encoding='utf-8')
sys.path.insert(0, str(Path(__file__).resolve().parent.parent / 'pc'))
import dasu    # noqa: E402
import hyou    # noqa: E402

OUT = Path(sys.argv[1]).resolve() / 'hyou'
shutil.rmtree(OUT, ignore_errors=True)
OUT.mkdir(parents=True)
S = dict(name='見本', no='1', shi='市', basho='町', shocho='甲', dairinin='乙', houkoku='丙　丁', shunin='戊')
R = dict(date='2026-04-01', tenki='曇', sagyosho=S, sagyosha=[('丙　丁', 1)], naiyo=['内容'], kikai=[('0.4BH', '見本', 1, '')])
wb = openpyxl.load_workbook(hyou.YOUSHIKI)                    # 雛形に直接書いたもの＝手本
hyou.write_day(wb.active, R)
wb.save(OUT / 'a.xlsx')
tpl = openpyxl.load_workbook(hyou.YOUSHIKI).active
wb = dasu.empty()
for n in range(2):
    hyou.write_day(dasu.add_sheet(wb, tpl, str(n + 1)), R)
dasu.store(wb, OUT / 'b.xlsx')
wb = dasu.load(OUT / 'b.xlsx')                                # 読み直して足したもの
hyou.write_day(dasu.add_sheet(wb, tpl, '3'), R)
dasu.store(wb, OUT / 'c.xlsx')
x = win32com.client.DispatchEx('Excel.Application')
x.DisplayAlerts = False
try:
    for n in 'abc':
        w = x.Workbooks.Open(str(OUT / f'{n}.xlsx'), 0, True)
        w.ExportAsFixedFormat(0, str(OUT / f'{n}.pdf'))
        w.Close(False)
finally:
    x.Quit()
pix = {n: [p.get_pixmap(dpi=100).samples for p in pymupdf.open(OUT / f'{n}.pdf')] for n in 'abc'}
ok = len(pix['a']) == 2 and len(pix['b']) == 4 and len(pix['c']) == 6 and all(pix[n][i] == pix['a'][i % 2] for n in 'bc' for i in range(len(pix[n])))
print('OK  写したシートの印刷が、雛形と1点も違わない' if ok else 'NG  印刷が違う', {n: [v == pix['a'][i % 2] for i, v in enumerate(p)] for n, p in pix.items()})
sys.exit(not ok)
