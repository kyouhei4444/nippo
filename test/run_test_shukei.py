# -*- coding: utf-8 -*-
"""作業員集計表のテスト。  python test/run_test_shukei.py <出力フォルダー>
見本の日報から集計表を作り、Excel で計算させて値を確かめる。印刷の見た目は shukei.png に出す。"""
import datetime
import shutil
import sys
from pathlib import Path

import openpyxl

sys.stdout.reconfigure(encoding='utf-8')
APP = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(APP / 'pc'))
import core     # noqa: E402
import shukei   # noqa: E402

OUT = Path(sys.argv[1]).resolve() / 'shukei_test'
fails = []


def check(name, ok, info=''):
    print('OK ' if ok else 'NG ', name, '' if ok else info)
    if not ok:
        fails.append(name)


shutil.rmtree(OUT, ignore_errors=True)
OUT.mkdir(parents=True)
SK = OUT / '選んだ保存先'
D = datetime.date
# 祝日
h26 = sorted(d for d in shukei.holidays(2026))
want = ['01-01', '01-12', '02-11', '02-23', '03-20', '04-29', '05-03', '05-04', '05-05', '05-06', '07-20', '08-11', '09-21', '09-22', '09-23', '10-12', '11-03', '11-23']
check('2026年の祝日', [d.strftime('%m-%d') for d in h26] == want, [d.strftime('%m-%d') for d in h26])
check('2025年の振替休日', D(2025, 11, 24) in shukei.holidays(2025) and D(2025, 2, 24) in shukei.holidays(2025))
check('締めの期間', shukei.period('2026-11') == (D(2026, 10, 21), D(2026, 11, 20)) and shukei.period('2026-01') == (D(2025, 12, 21), D(2026, 1, 20)))
check('人工', [shukei.ninku(x) for x in (1, 0.5, '６分', '９分', '残業 1.0H', '早出 0.5H')] == [1, 0.5, 0.6, 0.9, 1, 1])

book = core.Book(OUT / 'data')
book.d.update(shain=['見本 一郎', '見本 二郎', '見本 三郎', '事務 花子'], gyosha=['山田組', '見本土木'])
n = 0


def rec(day, site, who, sagyosha, ukeoi=(), jouyou=(), updated=1):
    global n
    n += 1
    r = {'id': f'ntest{n:04}', 'date': day.isoformat(), 'updated': updated, 'tenki': '晴れ',
         'sagyosho': {'name': site, 'no': '1', 'shi': '', 'basho': '', 'shocho': who, 'dairinin': who, 'houkoku': who, 'shunin': who},
         'sagyosha': [list(x) for x in sagyosha], 'ukeoi': [list(x) for x in ukeoi], 'jouyou': [list(x) for x in jouyou],
         'kikai': [], 'shizai': [], 'kotei': [], 'koubai': [], 'keisoku': [], 'anzen': [], 'naiyo': ['作業'], 'sonota': [],
         'kotei_biko': [], 'koubai_biko': [], 'keisoku_biko': [], 'gaibu': {'text': [], 'hakkou': False}, 'jisho': {'text': [], 'hakkou': False}}
    book.d['rec'][r['id']] = r


a, b = shukei.period('2026-11')
work = [a + datetime.timedelta(i) for i in range((b - a).days + 1) if not shukei.yasumi(a + datetime.timedelta(i))]
for d in work:
    rec(d, '(主)見本線 道路工事１工区', '見本 一郎', [('見本 一郎', 1), ('見本　二郎', '半日' and 0.5)], ukeoi=[('山田組', 5)], jouyou=[('見本警備', 2)])
    rec(d, '(主)見本線 道路工事1工区', '見本 三郎', [('見本 二郎', 0.5)], ukeoi=[('山田組', 4)])     # 同じ現場（表記ゆれ）の別の報告者
rec(D(2026, 10, 24), '南小グラウンド', '見本 三郎', [('見本 三郎', '残業 1.0H')], ukeoi=[('見本土木', 3)], jouyou=[('輝', 1)])   # 土曜
rec(D(2026, 11, 2), '南小グラウンド', '見本 三郎', [('見本 三郎', '６分')], ukeoi=[('見本土木', 2)])
rec(D(2026, 11, 2), '会社', '事務 花子', [('事務 花子', 1)])
rec(D(2026, 11, 21), '南小グラウンド', '見本 三郎', [('見本 三郎', 1)], ukeoi=[('見本土木', 6)])     # 次の期間


# 会社カレンダー（見本）：赤い字が休日。11/3（祝日）と11/7（土）は出勤日、10/30（金）は休み
import karenda   # noqa: E402
cb = openpyxl.Workbook()
cs = cb.active
cs['A2'] = '令和８年度　　社内カレンダー'
red = openpyxl.styles.Font(color='FFFF0000')
for i, mon in enumerate([4, 5, 6, 7, 8, 9, 10, 11, 12, 1, 2, 3]):
    y = 2026 if mon >= 4 else 2027
    top, left = 5 + (i // 3) * 11, 2 + (i % 3) * 16
    cs.cell(top, left, f'{"０１２３４５６７８９"[mon // 10] if mon >= 10 else ""}{"０１２３４５６７８９"[mon % 10]}月')
    for k, w in enumerate('日月火水木金土'):
        cs.cell(top + 2, left + 2 * k, w)
    d, r = D(y, mon, 1), top + 3
    while d.month == mon:
        k = (d.weekday() + 1) % 7
        c = cs.cell(r, left + 2 * k, d.day)
        off = (k in (0, 6) or d in shukei.holidays(y)) and d not in (D(2026, 11, 3), D(2026, 11, 7)) or d == D(2026, 10, 30)
        if off:
            c.font = red
        if k == 6:
            r += 1
        d += datetime.timedelta(1)
import io  # noqa: E402
buf = io.BytesIO()
cb.save(buf)
kr = karenda.store(book, '見本カレンダー.xlsx', buf.getvalue())
check('会社カレンダーの取り込み', kr['fy'] == 2026 and kr['from'] == '2026-04-01' and kr['to'] == '2027-03-31', kr)
bad = False
try:
    karenda.read('x.xlsx', b'not excel')
except core.Err:
    bad = True
check('カレンダーでないファイルは断る', bad)
real = APP.parent.parent / '日報' / '2026-0　社内カレンダー.xls'      # 手元に本物があれば読めるか（公開しないファイル）
if real.exists():
    rk = karenda.read(real.name, real.read_bytes())
    check('本物の社内カレンダー（休日105日）', len(rk['yasumi']) == 105 and not rk['notes'], rk['notes'])
inf = shukei.info(book, '2026-11', SK)
check('作業所の一覧と初めの色', [x['key'] for x in inf['sites']] == ['(主)見本線道路工事1工区', '南小グラウンド', '会社'] and inf['sites'][0]['label'] == '見本線 道路工事' and len({x['color'] for x in inf['sites']}) == 3, inf['sites'])
g = {x['name']: x['keibi'] for x in inf['gyosha']}
check('警備会社の見分け（初め）', g == {'山田組': False, '見本警備': True, '見本土木': False, '輝': False}, g)
body = {'sites': [dict(x, label={'南小グラウンド': 'JV南小'}.get(x['name'], x['label']), sonota=x['name'] == '会社') for x in inf['sites']],
        'gyosha': [dict(x, keibi=x['name'] in ('見本警備', '輝')) for x in inf['gyosha']]}
shukei.save_settings(book, body)
r = shukei.build(book, '2026-11', SK)
f = SK / '2026.10.21-2026.11.20作業員集計表.xlsx'
check('ファイルができる', f.exists() and not r['notes'], r)
check('もう一度作るときは確かめる', shukei.build(book, '2026-11', SK) == {'ask': f.name})
shukei.build(book, '2026-11', SK, True)
check('置き換え前の控え', len(list((SK / '控え').glob('*作業員集計表*.xlsx'))) == 1)

# Excel に計算させて読む
import win32com.client  # noqa: E402
xl = win32com.client.DispatchEx('Excel.Application')
xl.Visible = xl.DisplayAlerts = False
try:
    w = xl.Workbooks.Open(str(f), ReadOnly=True)
    w.ExportAsFixedFormat(0, str(OUT / 'shukei.pdf'))
    s = w.Worksheets(1)
    vals = s.UsedRange.Value
    w.Close(False)
finally:
    xl.Quit()
grid = {(r + 1, c + 1): v for r, row in enumerate(vals) for c, v in enumerate(row)}
ws = openpyxl.load_workbook(f).active
row = {v: r for (r, c), v in grid.items() if c == 1 and isinstance(v, str)}
T = 2 + 31
head = [grid[(1, c)] for c in range(T, T + 4)]
check('見出し（合計・現場・その他）', head == ['合計', '見本線 道路工事', 'JV南小', 'その他'], head)
check('規定出勤日数（会社カレンダー）', grid[(3, T)] == len(work) + 2 - 1 == 23, grid[(3, T)])
r1, r2, r3, r4 = (row[x] for x in ('見本 一郎', '見本 二郎', '見本 三郎', '事務 花子'))
check('社員の並びは名簿の順', r1 < r2 < r3 < r4)
check('社員の人工と現場別', grid[(r1, T)] == 22 and grid[(r1, T + 1)] == 22 and grid[(r2, T)] == 11 and grid[(r2, T + 1)] == 11, (grid[(r1, T)], grid[(r2, T)]))
check('残業は1・6分は0.6、土曜も入る', grid[(r3, 2 + 3)] == 1 and abs(grid[(r3, T)] - 1.6) < 1e-9 and grid[(r3, T + 2)] == 1.6)
check('その他にまとめた現場', grid[(r4, T + 3)] == 1 and ws.cell(r4, 2 + 12).fill.fgColor.rgb == 'FF' + shukei.SONOTA)
check('日の欄は現場の色', ws.cell(r1, 2).fill.fgColor.rgb == 'FF' + body['sites'][0]['color'] and ws.cell(r3, 5).fill.fgColor.rgb == 'FF' + body['sites'][1]['color'])
check('休みの日は灰色（会社カレンダー）', ws.cell(2, 2 + 3).fill.fgColor.theme == 0 and ws.cell(r1, 2 + 3).fill.fgColor.theme == 0 and ws.cell(2, 2 + 9).fill.fgColor.theme == 0
      and ws.cell(2, 2 + 13).fill.fgColor.theme != 0 and ws.cell(2, 2 + 17).fill.fgColor.theme != 0)   # 10/24 土・10/30 休み、11/3・11/7 出勤
choku = row['直営合計']
check('直営合計', grid[(choku, T)] == 22 + 11 + 1.6 + 1 and grid[(choku, T + 1)] == 33)
yamada = row['山田組']
check('下請：同じ現場の2人の日報は多いほうで', grid[(yamada, T)] == 5 * 22 and grid[(yamada, T + 1)] == 110, grid[(yamada, T)])
check('下請の名前は現場の色', ws.cell(yamada, 1).fill.fgColor.rgb == 'FF' + body['sites'][0]['color'])
check('下請合計・総合計', grid[(row['下請合計'], T)] == 115 and grid[(row['総合計'], T)] == 115 + 35.6 and grid[(row['下請合計'], T + 2)] == 5)
check('警備員', grid[(row['見本警備'], T)] == 44 and grid[(row['輝'], T)] == 1 and grid[(row['警備員合計'], T)] == 45 and row['見本警備'] > row['総合計'])
check('累計', grid[(yamada, T + 5)] == 110 and grid[(yamada, T + 6)] == '人')

# 次の期間：先月迄が引き継がれる
inf = shukei.info(book, '2026-12', SK)
check('前の設定を覚えている', [x['label'] for x in inf['sites']] == ['JV南小'] and inf['sites'][0]['color'] == body['sites'][1]['color'], inf['sites'])
shukei.save_settings(book, inf)
shukei.build(book, '2026-12', SK)
ws2 = openpyxl.load_workbook(SK / '2026.11.21-2026.12.20作業員集計表.xlsx').active
rr = next(r for r in range(1, ws2.max_row + 1) if ws2.cell(r, 1).value == '見本土木')
check('先月迄（建退共の累計）', ws2.cell(rr, 2 + 30 + 1 + 2).value == 5, ws2.cell(rr, 2 + 30 + 1 + 2).value)
check('30日の期間は30列', ws2.cell(2, 31).value == 20 and ws2.cell(1, 32).value == '合計')

import fitz  # noqa: E402
doc = fitz.open(OUT / 'shukei.pdf')
check('1枚に収まる', len(doc) == 1, len(doc))
doc[0].get_pixmap(dpi=110).save(OUT / 'shukei.png')
print('出力:', OUT)
print('失敗:', fails or 'なし')
sys.exit(1 if fails else 0)
