# -*- coding: utf-8 -*-
"""作業員集計表（20日締め）。社員の出勤簿、現場ごとの下請の出面、警備員の出面を1枚にまとめる。
社員は日報の「当社作業者」、下請・警備員は「協力業者」（請負・常用）から数える。
現場は色で見分ける：社員の日の欄は、その日にいた現場の色。右の現場別の欄に、現場ごとの人工を出す。"""
import datetime
import os
import re
import shutil
import unicodedata
from pathlib import Path

import openpyxl
from openpyxl.styles import Alignment, Border, Font, PatternFill, Side
from openpyxl.styles.colors import Color
from openpyxl.comments import Comment
from openpyxl.utils import get_column_letter as L

import karenda
from core import Err, norm
from karenda import holidays  # noqa: F401（テストからも使う）

# 現場の色（元の集計表で使っている順）。その他は最後の薄い黄色
PALETTE = ['00B0F0', '92D050', 'CCFFCC', 'CCFFFF', 'FFC000', 'FFFF00', 'FFCCFF', 'FF99CC', '99CCFF', 'FFCC99', 'CCCCFF', 'C0C0C0', '66FFCC', 'FF9966']
SONOTA = 'FFFFCC'
GUESS_KEIBI = re.compile(r'警備|ガード|セキュリティ|保安')
FOLDER = '作業員集計表'


# ---- 日付 ----
def period(ym):
    """'2026-11' → 2026/10/21〜2026/11/20"""
    try:
        y, m = map(int, str(ym).split('-'))
        end = datetime.date(y, m, 20)
    except ValueError:
        raise Err('締めの月が正しくありません。')
    start = (end.replace(day=1) - datetime.timedelta(1)).replace(day=21)
    return start, end


def yasumi(d):
    return d.weekday() >= 5 or d in holidays(d.year)


# ---- 集める ----
def ninku(v):
    """当社作業者の区分 → 人工。1日・半日のほか、6分〜9分は 0.6〜0.9、残業・早出は 1。"""
    if isinstance(v, (int, float)):
        return float(v)
    s = unicodedata.normalize('NFKC', str(v))
    m = re.fullmatch(r'\s*([0-9])分\s*', s)
    if m:
        return int(m[1]) / 10
    if re.match(r'\s*(残業|早出)', s):
        return 1.0
    try:
        return float(s)
    except ValueError:
        return 0.0


def collect(book, frm, to):
    """期間の日報から、社員・業者の出面を集める。作業所は名前（表記ゆれをそろえたもの）で見分ける。"""
    sites, emp, gyo, names, notes = {}, {}, {}, {}, []
    for g in book.table(frm, to):
        for day, x in g['days'].items():
            r = x['use']
            if x['conflict']:
                notes.append(f'{day}　{g["name"]}　{g["houkoku"]}：同じ日の日報が2つあります。新しいほうで数えました。')
            s = norm(r['sagyosho']['name'])
            sites.setdefault(s, {'name': r['sagyosho']['name'], 'first': day})
            sites[s]['name'] = r['sagyosho']['name']
            for n, v in r['sagyosha']:
                k = norm(n)
                names.setdefault(k, n)
                cell = emp.setdefault(k, {}).setdefault(day, {})
                cell[s] = max(cell.get(s, 0), ninku(v))          # 同じ現場の2人の日報に載っていても1人分
            one = {}
            for n, v in r['ukeoi'] + r['jouyou']:
                k = norm(n)
                if not k or not isinstance(v, (int, float)) or v <= 0:
                    continue
                names.setdefault('g:' + k, n)
                one[k] = one.get(k, 0) + v
            for k, v in one.items():
                d = gyo.setdefault((s, k), {})
                d[day] = max(d.get(day, 0), v)
    shain = [norm(n) for n in book.d['shain']]
    names.update({norm(n): n for n in book.d['shain'] if norm(n) in emp})       # 名前は名簿の書き方で
    order = [k for k in shain if k in emp] + sorted(k for k in emp if k not in shain)
    for k in order:
        for day, c in emp[k].items():
            if sum(c.values()) > 1:
                notes.append(f'{day}　{names[k]}：合わせて{sum(c.values()):g}人工（{"、".join(sites[s]["name"] for s in c)}）。日報を確かめてください。')
    reg = {norm(n): n for n in book.d['gyosha']}
    for (s, k) in gyo:
        names['g:' + k] = reg.get(k, names['g:' + k])
    return sites, emp, gyo, names, order, notes


def settings(book):
    return book.d.setdefault('shukei', {'sites': {}, 'keibi': {}, 'ruikei': {}})


def info(book, ym, out):
    """画面に出す、期間の作業所と業者、前回の設定。"""
    a, b = period(ym)
    sites, emp, gyo, names, order, notes = collect(book, a, b)
    st = settings(book)
    used = [v['color'] for v in st['sites'].values()]
    rows = []
    for k, v in sorted(sites.items(), key=lambda x: (st['sites'].get(x[0], {}).get('n', 10 ** 9), x[1]['first'])):
        s = st['sites'].get(k)
        if not s:                                        # 初めての作業所には、まだ使っていない色を
            c = next((c for c in PALETTE if c not in used), PALETTE[len(rows) % len(PALETTE)])
            used.append(c)
            s = {'label': short(v['name']), 'color': c, 'sonota': False}
        rows.append({'key': k, 'name': v['name'], 'label': s['label'], 'color': s['color'], 'sonota': s['sonota']})
    gs = {}
    for (s, k), d in gyo.items():
        x = gs.setdefault(k, {'key': k, 'name': names['g:' + k], 'sites': [], 'keibi': st['keibi'].get(k, bool(GUESS_KEIBI.search(names['g:' + k])))})
        x['sites'].append(sites[s]['name'])
    return {'from': a.isoformat(), 'to': b.isoformat(), 'sites': rows, 'gyosha': sorted(gs.values(), key=lambda x: x['name']),
            'shain': len(order), 'notes': notes, 'palette': PALETTE, 'file': file_name(a, b),
            'exists': (Path(out) / file_name(a, b)).exists(), 'karenda': karenda.listing(book),
            'covered': all(karenda.Calendar(book).covers(a + datetime.timedelta(n)) for n in range((b - a).days + 1))}


def short(name):
    """右の現場別の欄に入る長さに（あとで画面から直せる）。"""
    s = re.sub(r'[（(][^）)]*[）)]', '', unicodedata.normalize('NFKC', name)).strip() or name
    return s[:8]


def file_name(a, b):
    return f'{a.year}.{a.month}.{a.day}-{b.year}.{b.month}.{b.day}作業員集計表.xlsx'


def save_settings(book, b):
    st = settings(book)
    for n, x in enumerate(b.get('sites') or []):
        k = str(x.get('key') or '')
        label = re.sub(r'[\x00-\x1f]', '', str(x.get('label') or '')).strip()[:20]
        if not k or not label:
            raise Err('現場の表示名を入れてください。')
        color = str(x.get('color') or '')
        if color not in PALETTE:
            raise Err('現場の色を選んでください。')
        st['sites'][k] = {'label': label, 'color': color, 'sonota': x.get('sonota') is True, 'n': n}
    for x in b.get('gyosha') or []:
        if x.get('key'):
            st['keibi'][str(x['key'])] = x.get('keibi') is True


# ---- Excel ----
FONT = Font(name='ＭＳ Ｐ明朝', size=11)
RED = Font(name='ＭＳ Ｐ明朝', size=11, color='FFFF0000')
NUM = '0.0_);[Red]\\(0.0\\)'
GRAY = PatternFill('solid', fgColor=Color(theme=0, tint=-0.3499862666707358))
THIN, DOUBLE, THICK = Side('thin'), Side('double'), Side('thick')


def fill(c):
    return PatternFill('solid', fgColor='FF' + c)


def build(book, ym, out, replace=None):
    """集計表を作る。もうあるときは、replace=True で置き換える（前のファイルは控えに残す）。"""
    a, b = period(ym)
    sites, emp, gyo, names, order, notes = collect(book, a, b)
    if not sites:
        raise Err('この期間の日報がありません。')
    st = settings(book)
    missing = [v['name'] for k, v in sites.items() if k not in st['sites']]
    if missing:
        raise Err('現場の色が決まっていません：' + '、'.join(missing))
    folder = Path(out)                                   # 保存先（画面で選んだフォルダー）
    cal = karenda.Calendar(book)
    path = folder / file_name(a, b)
    if path.exists() and replace is None:
        return {'ask': path.name}
    days = [a + datetime.timedelta(n) for n in range((b - a).days + 1)]
    cols = []                                            # 右の現場別の欄：[表示名, 色, 作業所のキー]
    for k in sorted(sites, key=lambda k: st['sites'][k]['n']):
        s = st['sites'][k]
        if not s['sonota']:
            cols.append([s['label'], s['color'], {k}])
    cols.append(['その他', SONOTA, {k for k in sites if st['sites'][k]['sonota']}])
    col_of = {k: n for n, c in enumerate(cols) for k in c[2]}

    wb = openpyxl.Workbook()
    ws = wb.active
    ws.title = f'{a.month}.{a.day}-{b.month}.{b.day}'
    D0, T = 2, 2 + len(days)                             # 日の最初の列、合計の列
    S0 = T + 1                                           # 現場別の最初の列
    X = S0 + len(cols)                                   # 社員：現場別の合計／業者：先月迄
    last_col = S0 + len(cols) - 1

    def put(r, c, v=None, f=None, font=FONT, fmt=NUM, left=False):
        cell = ws.cell(r, c)
        if v is not None:
            cell.value = v
        cell.font = font
        cell.number_format = fmt
        cell.alignment = Alignment(horizontal=None if left else 'center', vertical='center', shrink_to_fit=True)
        if f:
            cell.fill = f
        return cell

    # 見出し
    m0 = D0
    for n, d in enumerate(days + [None]):
        if d is None or (n and d.month != days[n - 1].month):
            first = days[m0 - D0]
            ws.merge_cells(start_row=1, start_column=m0, end_row=1, end_column=D0 + n - 1)
            put(1, m0, f'{first.year}(R{first.year - 2018})　{first.month}月', fmt='General')
            m0 = D0 + n
    put(1, T, '合計', fmt='General')
    put(2, T, '規定出勤日数', fmt='General')
    put(3, T, sum(not cal.yasumi(d) for d in days), fmt='General')
    for n, d in enumerate(days):
        g = GRAY if cal.yasumi(d) else None
        put(2, D0 + n, d.day, g, fmt='General')
        put(3, D0 + n, '月火水木金土日'[d.weekday()], g, fmt='General')
    for n, c in enumerate(cols):
        put(1, S0 + n, c[0], fill(c[1]), fmt='General')

    row = 4
    blank_rows, sections = [], {}

    def blank():
        nonlocal row
        blank_rows.append(row)
        row += 1

    # 社員
    blank()
    top = row
    for k in order:
        put(row, 1, names[k], left=True, fmt='General')
        per = [0.0] * len(cols)
        for n, d in enumerate(days):
            c = emp[k].get(d.isoformat())
            if not c:
                continue
            for s, v in c.items():
                per[col_of[s]] += v
            main = max(c, key=lambda s: (c[s], -col_of[s]))
            v = sum(c.values())
            cell = put(row, D0 + n, v, fill(cols[col_of[main]][1]))
            if len(c) > 1:
                cell.comment = Comment('、'.join(f'{sites[s]["name"]} {c[s]:g}' for s in c), '作業日報アプリ')
        put(row, T, f'=SUM({L(D0)}{row}:{L(T - 1)}{row})')
        for n, v in enumerate(per):
            if v:
                put(row, S0 + n, v)
        put(row, X, f'=SUM({L(S0)}{row}:{L(last_col)}{row})')
        row += 1
    blank()
    sections['直営合計'] = (top, row - 1)
    choku = row
    row += 1

    # 下請・警備員：現場ごとにまとめ、間を1行あける
    prev = st['ruikei'].get(f'{period_prev(ym)}', {})
    ruikei = {}

    def gyosha_rows(keibi):
        nonlocal row
        first = row
        blank()
        ws.cell(first, X, '先月迄').font = FONT
        ws.cell(first, X + 1, '累計').font = FONT
        for n, c in enumerate(cols):
            ks = sorted((s, k) for (s, k) in gyo if col_of[s] == n and st['keibi'].get(k, bool(GUESS_KEIBI.search(names['g:' + k]))) == keibi)
            if not ks:
                continue
            reg = [norm(x) for x in book.d['gyosha']]
            ks.sort(key=lambda sk: (reg.index(sk[1]) if sk[1] in reg else len(reg), names['g:' + sk[1]]))
            for s, k in ks:
                f = fill(c[1])
                put(row, 1, names['g:' + k], f, left=True, fmt='General')
                for i, d in enumerate(days):
                    v = gyo[(s, k)].get(d.isoformat())
                    if v:
                        put(row, D0 + i, v, f)
                put(row, T, f'=SUM({L(D0)}{row}:{L(T - 1)}{row})')
                put(row, S0 + n, f'={L(T)}{row}')
                done = sum(gyo[(s, k)].values())
                before = prev.get(f'{s}|{k}')
                if before:
                    put(row, X, before)
                ruikei[f'{s}|{k}'] = (before or 0) + done
                put(row, X + 1, f'={L(T)}{row}+{L(X)}{row}')
                ws.cell(row, X + 2, '人').font = FONT
                row += 1
            blank()
        return first

    shita = gyosha_rows(False)
    sections['下請合計'] = (shita, row - 1)
    shita_total = row
    row += 1
    blank()
    sou = row
    row += 1
    keibi = gyosha_rows(True)
    sections['警備員合計'] = (keibi, row - 1)
    keibi_total = row
    row += 1
    blank()
    end_row = row - 1

    # 合計の行
    def total(r, label, rng):
        put(r, 1, label, left=True, fmt='General')
        for c in list(range(D0, T + 1)) + list(range(S0, last_col + 1)):
            put(r, c, f'=SUM({L(c)}{rng[0]}:{L(c)}{rng[1]})')
    total(choku, '直営合計', sections['直営合計'])
    put(choku, X, f'=SUM({L(X)}{sections["直営合計"][0]}:{L(X)}{sections["直営合計"][1]})')
    total(shita_total, '下請合計', sections['下請合計'])
    total(keibi_total, '警備員合計', sections['警備員合計'])
    put(sou, 1, '総合計', left=True, fmt='General')
    for c in list(range(D0, T + 1)) + list(range(S0, last_col + 1)):
        put(sou, c, f'={L(c)}{choku}+{L(c)}{shita_total}')

    # 罫線・色・幅
    for r in range(1, end_row + 1):
        for c in range(1, last_col + 1):
            cell = ws.cell(r, c)
            if not cell.has_style:
                put(r, c, left=c == 1)
            top_s = DOUBLE if r in (choku, shita_total, keibi_total) else THICK if r in (sou, 4) else THIN
            bottom = THICK if r in (choku, shita_total, sou, keibi_total) else THIN
            cell.border = Border(left=THIN, right=THIN, top=top_s, bottom=bottom)
            if r >= 2 and D0 <= c < T and cal.yasumi(days[c - D0]) and not (cell.fill and cell.fill.fill_type and cell.value is not None):
                cell.fill = GRAY
            if c >= S0:
                cell.fill = fill(cols[c - S0][1])
    ws.column_dimensions['A'].width = 15.6
    for c in range(D0, T):
        ws.column_dimensions[L(c)].width = 4.6
    for c in range(T, X + 3):
        ws.column_dimensions[L(c)].width = 8.1
    ws.column_dimensions[L(X + 2)].width = 4.6
    for r in range(1, end_row + 1):
        ws.row_dimensions[r].height = 20.1
    ws.freeze_panes = 'B4'
    ws.print_area = f'A1:{L(last_col)}{end_row}'
    ps = ws.page_setup
    ps.orientation, ps.paperSize, ps.fitToWidth, ps.fitToHeight = 'landscape', 9, 1, 1
    ws.sheet_properties.pageSetUpPr.fitToPage = True
    ws.page_margins.left = ws.page_margins.right = ws.page_margins.bottom = ws.page_margins.footer = 0.1968503937007874
    ws.page_margins.top, ws.page_margins.header = 1.1811023622047245, 0.7874015748031497
    ws.oddHeader.left.text = '会社'
    ws.oddHeader.right.text = f'{b.year}年{b.month}月{b.day}日締め'
    ws.sheet_view.zoomScale = 75

    folder.mkdir(parents=True, exist_ok=True)
    if path.exists():
        bk = folder / '控え'
        bk.mkdir(exist_ok=True)
        shutil.copy2(path, bk / f'{path.stem}_{datetime.datetime.now():%Y%m%d-%H%M%S}.xlsx')
    tmp = folder / f'~{path.stem}.tmp'
    try:
        wb.save(tmp)
        os.replace(tmp, path)
    except PermissionError:
        raise Err(f'{path.name} が Excel で開いたままです。閉じてから、もう一度作ってください。')
    finally:
        if tmp.exists():
            tmp.unlink()
    st['ruikei'][ym] = ruikei
    return {'file': path.name, 'shain': len(order), 'gyosha': sum(1 for _ in gyo), 'notes': notes}


def period_prev(ym):
    a, _ = period(ym)
    return f'{a.year}-{a.month:02}'
