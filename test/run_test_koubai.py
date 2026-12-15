# -*- coding: utf-8 -*-
"""購買製品の一覧のテスト。  python test/run_test_koubai.py <出力フォルダー>
見本の日報から現場ごとの一覧を作り、中身を確かめる。印刷の見た目は koubai.png に出す（Excel が必要）。"""
import datetime
import shutil
import sys
from pathlib import Path

import openpyxl

sys.stdout.reconfigure(encoding='utf-8')
APP = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(APP / 'pc'))
import core     # noqa: E402
import koubai   # noqa: E402

OUT = Path(sys.argv[1]).resolve() / 'koubai_test'
fails = []


def check(name, ok, info=''):
    print('OK ' if ok else 'NG ', name, '' if ok else info)
    if not ok:
        fails.append(name)


shutil.rmtree(OUT, ignore_errors=True)
OUT.mkdir(parents=True)
book = core.Book(OUT / 'data')
n = 0


def rec(day, site, who, kb, biko=(), updated=1):
    global n
    n += 1
    r = {'id': f'ntest{n:04}', 'date': day, 'updated': updated, 'tenki': '晴れ',
         'sagyosho': {'name': site, 'no': '26-01', 'shi': '', 'basho': '', 'shocho': who, 'dairinin': who, 'houkoku': who, 'shunin': who},
         'sagyosha': [], 'ukeoi': [], 'jouyou': [], 'kikai': [], 'shizai': [], 'kotei': [], 'koubai': [list(x) for x in kb], 'keisoku': [], 'anzen': [],
         'naiyo': ['作業'], 'sonota': [], 'kotei_biko': [], 'koubai_biko': list(biko), 'keisoku_biko': [],
         'gaibu': {'text': [], 'hakkou': False}, 'jisho': {'text': [], 'hakkou': False}}
    book.d['rec'][r['id']] = r
    return r


RC = ['見本生コン', '生コンクリート', '18-8-25(20)BB', '12.5m3', '合格', '見本 一郎']
rec('2026-11-02', '(主)見本線 道路工事1工区', '見本 一郎', [RC, ['見本建材', 'U字溝', '300×300', '20本', '合格', '見本 一郎']], biko=['スランプ 8.0cm'])
rec('2026-11-02', '(主)見本線 道路工事１工区', '見本 三郎', [RC])                                   # 同じ現場の別の人：同じ記録は1つ
rec('2026-11-05', '(主)見本線 道路工事1工区', '見本 一郎', [RC[:3] + ['8.0m3', '合格', '見本 一郎']])
rec('2026-11-09', '(主)見本線 道路工事1工区', '見本 一郎', [['見本建材', 'U字溝', '300×300', '5本', '不合格', '見本 一郎']], biko=['欠けあり、返品'])
old = rec('2026-11-12', '(主)見本線 道路工事1工区', '見本 一郎', [['見本建材', '古い記録', '', '', '合格', '見本 一郎']], updated=1)
rec('2026-11-12', '(主)見本線 道路工事1工区', '見本 一郎', [['見本建材', '新しい記録', '', '1式', '合格', '見本 一郎']], updated=2)   # 直して再提出
rec('2026-11-03', '南小グラウンド', '見本 二郎', [['見本緑化', '芝', '高麗芝', '200m2', '合格', '見本 二郎']])
rec('2026-11-04', '会社', '見本 二郎', [])                                                            # 記録のない現場は出ない

s = koubai.sites(book)
check('記録のある現場だけ', [(g['name'], g['n']) for g in s] == [('(主)見本線 道路工事1工区', 5), ('南小グラウンド', 1)], [(g['name'], g['n']) for g in s])
r = koubai.build(book, [g['key'] for g in s], '', '', OUT / '保存先')
f = OUT / '保存先' / '購買製品一覧_(主)見本線道路工事1工区.xlsx'
check('現場ごとのファイル', [x['n'] for x in r['files']] == [5, 1] and f.exists(), r)
wb = openpyxl.load_workbook(f)
ws = wb['受入一覧']
data = [[c.value for c in row] for row in ws.iter_rows(min_row=6, max_col=10)]
check('受入日の順・二重にならない', [(d[1].date().isoformat(), d[3]) for d in data] ==
      [('2026-11-02', '生コンクリート'), ('2026-11-02', 'U字溝'), ('2026-11-05', '生コンクリート'), ('2026-11-09', 'U字溝'), ('2026-11-12', '新しい記録')], data)
check('備考と報告者', data[0][9] == 'スランプ 8.0cm' and data[1][9] in ('', None) and data[3][9] == '欠けあり、返品' and data[0][8] == '見本 一郎')
check('不合格は赤', ws['G9'].value == '不合格' and ws['G9'].font.color.rgb == 'FFC00000')
check('見出し', ws['A2'].value.startswith('作業所：(主)見本線') and '2026/11/02〜2026/11/12' in ws['A3'].value and ws.print_title_rows == '$5:$5')
p = [[c.value for c in row] for row in wb['製品別'].iter_rows(min_row=6, max_col=9)]
nama = next(x for x in p if x[1] == '生コンクリート')
check('製品別のまとめ', nama[4] == 2 and nama[7] == '12.5m3、8.0m3' and next(x for x in p if x[1] == 'U字溝')[8] == 1, p)
# 期間を決める
book.d['pick'] = [old['id']]                                           # 古いほうを「Excel に載せる」に選んだとき
r = koubai.build(book, [s[0]['key']], '2026-11-05', '2026-11-30', OUT / '保存先')
f2 = OUT / '保存先' / r['files'][0]['name']
d2 = [[c.value for c in row] for row in openpyxl.load_workbook(f2)['受入一覧'].iter_rows(min_row=6, max_col=4)]
check('期間と、選んだ日報', r['files'][0]['name'] == '購買製品一覧_(主)見本線道路工事1工区_2026-11-05〜2026-11-30.xlsx' and [d[3] for d in d2] == ['生コンクリート', 'U字溝', '古い記録'], (r, d2))
koubai.build(book, [s[0]['key']], '', '', OUT / '保存先')
check('作り直すと控えが残る', len(list((OUT / '保存先' / '控え').glob('*.xlsx'))) == 1)
bad = False
try:
    koubai.build(book, [], '', '', OUT / '保存先')
except core.Err:
    bad = True
check('現場を選ばないと断る', bad)

import win32com.client  # noqa: E402
xl = win32com.client.DispatchEx('Excel.Application')
xl.Visible = xl.DisplayAlerts = False
try:
    w = xl.Workbooks.Open(str(f), ReadOnly=True)
    w.ExportAsFixedFormat(0, str(OUT / 'koubai.pdf'))
    w.Close(False)
finally:
    xl.Quit()
import fitz  # noqa: E402
doc = fitz.open(OUT / 'koubai.pdf')
check('2枚とも印刷できる', len(doc) == 2, len(doc))
doc[0].get_pixmap(dpi=90).save(OUT / 'koubai.png')
doc[1].get_pixmap(dpi=90).save(OUT / 'koubai2.png')
print('出力:', OUT)
print('失敗:', fails or 'なし')
sys.exit(1 if fails else 0)
