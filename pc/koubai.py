# -*- coding: utf-8 -*-
"""現場ごとの購買製品の一覧。日報の「購買製品受入検査記録」から作る。決まった様式はないので、この形で作る。
  1枚目「受入一覧」：受入日の順に、購入業者・製品・仕様・数量・判定・検査確認者・報告者・備考
  2枚目「製品別」  ：製品と仕様ごとに、受入の回数・最初と最後の日・数量（日報の書き方のまま並べる）"""
import datetime
import os
import re
import shutil
from pathlib import Path

import openpyxl
from openpyxl.styles import Alignment, Border, Font, PatternFill, Side

from core import Err, norm, key_of

FOLDER = '購買製品一覧'
DAME = ('不合格', '異常あり', '不適合')


def site_of(r):
    return norm(r['sagyosho']['name'])


def rows(book, key, frm=None, to=None):
    """その現場の受入記録。同じ現場の2人の日報に同じ記録があれば1つにする。"""
    recs = [r for r in book.d['rec'].values() if site_of(r) == key and (not frm or r['date'] >= frm) and (not to or r['date'] <= to)]
    same = {}                                            # 同じ人の同じ日の日報が2つあれば、Excel に載せるほう（選んだほう、なければ新しいほう）
    for r in recs:
        same.setdefault((key_of(r), r['date']), []).append(r)
    use = {k: next((r for r in rs if r['id'] in book.d['pick']), None) or max(rs, key=lambda r: r['updated']) for k, rs in same.items()}
    out, seen = [], set()
    for r in sorted(use.values(), key=lambda r: (r['date'], r['sagyosho']['houkoku'])):
        biko = '　'.join(x for x in r['koubai_biko'] if x)
        for n, (a, b, c, q, res, p) in enumerate(r['koubai']):
            k = (r['date'], norm(str(a)), norm(str(b)), norm(str(c)), norm(str(q)))
            if k in seen:
                continue
            seen.add(k)
            out.append({'date': r['date'], 'a': a, 'b': b, 'c': c, 'q': q, 'r': res, 'p': p,
                        'who': r['sagyosho']['houkoku'], 'biko': biko if n == 0 else ''})
    return out


def sites(book):
    """購買製品の記録がある現場（作業所名でまとめる）。"""
    out = {}
    for r in sorted(book.d['rec'].values(), key=lambda r: r['date']):
        k = site_of(r)
        g = out.setdefault(k, {'key': k, 'n': 0, 'first': None, 'last': None})
        g.update(name=r['sagyosho']['name'], no=r['sagyosho']['no'])
        if r['koubai']:
            g['first'] = g['first'] or r['date']
            g['last'] = r['date']
    for g in out.values():
        g['n'] = len(rows(book, g['key']))
    return sorted((g for g in out.values() if g['n']), key=lambda g: (g['no'], g['name']))


def safe(s):
    return re.sub(r'[\\/:*?"<>|\x00-\x1f]+', '', norm(s))[:40] or '名称なし'


def jdate(s):
    return datetime.date.fromisoformat(s)


FONT = Font(name='ＭＳ Ｐゴシック', size=10.5)
BOLD = Font(name='ＭＳ Ｐゴシック', size=10.5, bold=True)
RED = Font(name='ＭＳ Ｐゴシック', size=10.5, color='FFC00000', bold=True)
HEAD = PatternFill('solid', fgColor='FFDDEBF7')
LINE = Side('thin')
BOX = Border(left=LINE, right=LINE, top=LINE, bottom=LINE)


def sheet(ws, title, g, span, head, widths, data, dame_col=None, wrap=()):
    ws['A1'] = title
    ws['A1'].font = Font(name='ＭＳ Ｐゴシック', size=16, bold=True)
    ws['A2'] = f'作業所：{g["name"]}' + (f'　（作業所番号 {g["no"]}）' if g['no'] else '')
    ws['A3'] = f'期間：{span}　　作成：{datetime.date.today():%Y年%m月%d日}'
    for c in ('A2', 'A3'):
        ws[c].font = FONT
    top = 5
    for n, (h, w) in enumerate(zip(head, widths), 1):
        c = ws.cell(top, n, h)
        c.font, c.fill, c.border = BOLD, HEAD, BOX
        c.alignment = Alignment(horizontal='center', vertical='center', wrap_text=True)
        ws.column_dimensions[openpyxl.utils.get_column_letter(n)].width = w
    ws.row_dimensions[top].height = 30
    for i, row in enumerate(data, top + 1):
        ws.row_dimensions[i].height = 20
        bad = dame_col is not None and row[dame_col] in DAME
        for n, v in enumerate(row, 1):
            c = ws.cell(i, n, v)
            c.font = RED if bad and n - 1 == dame_col else FONT
            c.border = BOX
            c.alignment = Alignment(vertical='center', wrap_text=(n - 1) in wrap,
                                    horizontal='center' if isinstance(v, (int, datetime.date)) else None)
            if isinstance(v, datetime.date):
                c.number_format = 'yyyy/mm/dd'
    last = top + max(len(data), 1)
    ws.freeze_panes = ws.cell(top + 1, 1)
    ws.auto_filter.ref = f'A{top}:{openpyxl.utils.get_column_letter(len(head))}{last}'
    ws.print_title_rows = f'{top}:{top}'
    ws.print_area = f'A1:{openpyxl.utils.get_column_letter(len(head))}{last}'
    ps = ws.page_setup
    ps.orientation, ps.paperSize, ps.fitToWidth, ps.fitToHeight = 'landscape', 9, 1, 0
    ws.sheet_properties.pageSetUpPr.fitToPage = True
    ws.page_margins.left = ws.page_margins.right = 0.4
    ws.page_margins.top = ws.page_margins.bottom = 0.6
    ws.oddFooter.center.text = '&P / &N'


def build(book, keys, frm, to, out):
    """選んだ現場ごとに一覧を作る。同じ名前のファイルは控えに移してから作り直す。"""
    frm, to = frm or None, to or None
    for v in (frm, to):
        if v and not re.fullmatch(r'\d{4}-\d\d-\d\d', v):
            raise Err('期間の日付が正しくありません。')
    if frm and to and frm > to:
        raise Err('期間の始めと終わりが逆です。')
    found = {g['key']: g for g in sites(book)}
    keys = [k for k in keys if k in found]
    if not keys:
        raise Err('一覧を作る現場を選んでください。')
    folder = Path(out)
    folder.mkdir(parents=True, exist_ok=True)
    files = []
    for k in keys:
        g, data = found[k], rows(book, k, frm, to)
        if not data:
            files.append({'name': '', 'site': g['name'], 'n': 0})
            continue
        span = f'{jdate(data[0]["date"]):%Y/%m/%d}〜{jdate(data[-1]["date"]):%Y/%m/%d}'
        wb = openpyxl.Workbook()
        ws = wb.active
        ws.title = '受入一覧'
        sheet(ws, '購買製品受入一覧', g, span,
              ['No.', '受入日', '購入業者名', '購買製品', '仕様', '数量', '合否判定', '検査確認者', '報告者', '備考'],
              [5, 11, 20, 22, 22, 12, 9, 12, 12, 30],
              [[n, jdate(x['date']), x['a'], x['b'], x['c'], x['q'], x['r'], x['p'], x['who'], x['biko']] for n, x in enumerate(data, 1)],
              dame_col=6, wrap=(3, 4, 9))
        groups = {}
        for x in data:
            e = groups.setdefault((norm(str(x['b'])), norm(str(x['c']))), {'b': x['b'], 'c': x['c'], 'gyosha': [], 'days': [], 'q': [], 'ng': 0})
            e['days'].append(x['date'])
            if x['a'] and x['a'] not in e['gyosha']:
                e['gyosha'].append(x['a'])
            if x['q']:
                e['q'].append(str(x['q']))
            e['ng'] += x['r'] in DAME
        ws2 = wb.create_sheet('製品別')
        sheet(ws2, '購買製品（製品別）', g, span,
              ['No.', '購買製品', '仕様', '購入業者名', '受入回数', '最初の受入日', '最後の受入日', '数量（受入ごと）', '不合格など'],
              [5, 22, 22, 22, 9, 13, 13, 34, 11],
              [[n, e['b'], e['c'], '、'.join(e['gyosha']), len(e['days']), jdate(min(e['days'])), jdate(max(e['days'])), '、'.join(e['q']), e['ng'] or '']
               for n, e in enumerate(sorted(groups.values(), key=lambda e: (min(e['days']), str(e['b']))), 1)],
              wrap=(1, 2, 3, 7))
        name = f'購買製品一覧_{safe(g["name"])}' + (f'_{frm or data[0]["date"]}〜{to or data[-1]["date"]}' if frm or to else '') + '.xlsx'
        path = folder / name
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
        files.append({'name': name, 'site': g['name'], 'n': len(data)})
    return {'files': files}
