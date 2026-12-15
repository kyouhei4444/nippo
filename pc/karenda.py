# -*- coding: utf-8 -*-
"""会社カレンダー（社内カレンダー.xls など）の取り込み。休日は赤い字の日。
様式：年度の題（例：令和８年度　社内カレンダー）、月ごとに「４月」の2行下に「日 月 火 水 木 金 土」、その下に日付。
年度が変わるたびに新しいカレンダーを取り込む。取り込んでいない期間は、土日と国民の祝日を休みとする。"""
import datetime
import io
import re
import unicodedata

from core import Err

WEEK = '日月火水木金土'


def nfkc(v):
    return unicodedata.normalize('NFKC', str(v)).strip()


def cells(name, data):
    """{(行, 列): (値, 文字の色 (r,g,b) または None)}"""
    out = {}
    if str(name).lower().endswith('.xls'):
        import xlrd
        try:
            wb = xlrd.open_workbook(file_contents=data, formatting_info=True)
        except Exception:
            raise Err('Excel のファイルとして読めません。')
        sh = wb.sheet_by_index(0)
        for r in range(sh.nrows):
            for c in range(sh.ncols):
                x = sh.cell(r, c)
                if x.ctype in (1, 2):
                    f = wb.font_list[wb.xf_list[x.xf_index].font_index]
                    out[(r, c)] = (x.value, wb.colour_map.get(f.colour_index))
        return out
    import openpyxl
    try:
        ws = openpyxl.load_workbook(io.BytesIO(data)).worksheets[0]
    except Exception:
        raise Err('Excel のファイルとして読めません。')
    for row in ws.iter_rows():
        for x in row:
            if isinstance(x.value, (str, int, float)):
                col = x.font.color if x.font else None
                rgb = col.rgb if col is not None and col.type == 'rgb' and isinstance(col.rgb, str) else None
                out[(x.row - 1, x.column - 1)] = (x.value, tuple(int(rgb[i:i + 2], 16) for i in (2, 4, 6)) if rgb else None)
    return out


def red(rgb):
    return bool(rgb) and rgb[0] >= 200 and rgb[1] < 100 and rgb[2] < 100


def read(name, data):
    """カレンダーを読む → {'fy': 年度, 'from', 'to', 'yasumi': [休日], 'notes': [確かめてほしいこと]}"""
    g = cells(name, data)
    fy = None
    for (r, c), (v, _) in sorted(g.items()):
        if isinstance(v, str):
            m = re.search(r'令和\s*(\d+)\s*年度', nfkc(v)) or re.search(r'(20\d\d)\s*年度', nfkc(v))
            if m:
                fy = int(m[1]) + (2018 if int(m[1]) < 100 else 0)
                break
    if not fy:
        raise Err('カレンダーの年度（例：令和８年度）が読み取れません。')
    months, yasumi, notes = {}, [], []
    for (r, c), (v, _) in sorted(g.items()):
        m = re.fullmatch(r'(\d{1,2})月', nfkc(v)) if isinstance(v, str) else None
        if not m or not 1 <= int(m[1]) <= 12:
            continue
        head = next((hr for hr in range(r + 1, r + 4) if nfkc(g.get((hr, c), ('',))[0]) == '日'), None)
        if head is None:
            continue
        cols, at = [], c                               # 日〜土の列（1列おきの様式にも合わせる）
        for w in WEEK:
            at = next((x for x in range(at, at + 6) if nfkc(g.get((head, x), ('',))[0]) == w), None)
            if at is None:
                break
            cols.append(at)
            at += 1
        if len(cols) < 7:
            continue
        mon = int(m[1])
        y = fy if mon >= 4 else fy + 1
        found = {}
        for rr in range(head + 1, head + 9):
            for k, cc in enumerate(cols):
                v2, rgb = g.get((rr, cc), (None, None))
                if isinstance(v2, (int, float)) and 1 <= v2 <= 31 and v2 == int(v2):
                    try:
                        d = datetime.date(y, mon, int(v2))
                    except ValueError:
                        continue
                    if (d.weekday() + 1) % 7 != k:
                        raise Err(f'{y}年{mon}月{d.day}日の曜日がカレンダーと合いません。年度が正しいか確かめてください。')
                    found[d] = red(rgb)
        if found:
            months[(y, mon)] = found
            kyu = next((g[(r, x + 2)][0] for x in range(c, c + 20) if nfkc(g.get((r, x), ('',))[0]) == '休' and (r, x + 2) in g), None)
            n = sum(found.values())
            if isinstance(kyu, (int, float)) and kyu != n:
                notes.append(f'{y}年{mon}月：カレンダーの「休 {kyu:g}」と、赤い日の数 {n} が合いません。')
            yasumi += [d for d, x in found.items() if x]
    if len(months) != 12:
        raise Err(f'12か月分のカレンダーが読み取れません（読めたのは{len(months)}か月）。')
    for (y, mon), found in months.items():
        last = (datetime.date(y + mon // 12, mon % 12 + 1, 1) - datetime.timedelta(1)).day
        if len(found) != last:
            raise Err(f'{y}年{mon}月の日付が足りません。')
    if not yasumi:
        raise Err('休日（赤い字の日）が見つかりません。')
    days = [d for f in months.values() for d in f]
    return {'fy': fy, 'from': min(days).isoformat(), 'to': max(days).isoformat(), 'yasumi': sorted(d.isoformat() for d in yasumi), 'notes': notes}


def store(book, name, data):
    k = read(name, data)
    cal = book.d.setdefault('karenda', {})
    cal[str(k['fy'])] = {'name': str(name)[:120], 'from': k['from'], 'to': k['to'], 'yasumi': k['yasumi'], 'at': datetime.date.today().isoformat()}
    return {'fy': k['fy'], 'from': k['from'], 'to': k['to'], 'yasumi': len(k['yasumi']), 'notes': k['notes']}


def listing(book):
    return [{'fy': int(k), 'name': v['name'], 'from': v['from'], 'to': v['to'], 'yasumi': len(v['yasumi'])}
            for k, v in sorted(book.d.get('karenda', {}).items())]


def holidays(y):
    """国民の祝日（振替休日・国民の休日を含む）。2020〜2099年。"""
    def monday(m, n):                                  # m月の第n月曜
        d = datetime.date(y, m, 1)
        return d + datetime.timedelta((7 - d.weekday()) % 7 + 7 * (n - 1))
    a = y - 1980
    days = {datetime.date(y, m, d) for m, d in ((1, 1), (2, 11), (2, 23), (4, 29), (5, 3), (5, 4), (5, 5), (8, 11), (11, 3), (11, 23))}
    days |= {monday(1, 2), monday(7, 3), monday(9, 3), monday(10, 2),
             datetime.date(y, 3, int(20.8431 + 0.242194 * a - a // 4)), datetime.date(y, 9, int(23.2488 + 0.242194 * a - a // 4))}
    for d in sorted(days):                             # 国民の休日：祝日にはさまれた日
        n = d + datetime.timedelta(2)
        if n in days and d + datetime.timedelta(1) not in days and (d + datetime.timedelta(1)).weekday() != 6:
            days.add(d + datetime.timedelta(1))
    for d in sorted(days):                             # 振替休日：日曜の祝日の後の、祝日でない最初の日
        if d.weekday() == 6:
            n = d + datetime.timedelta(1)
            while n in days:
                n += datetime.timedelta(1)
            days.add(n)
    return days


class Calendar:
    """休みの日。会社カレンダーのある期間はそれに従い、ない期間は土日と国民の祝日。"""

    def __init__(self, book):
        self.parts = [(datetime.date.fromisoformat(v['from']), datetime.date.fromisoformat(v['to']), set(v['yasumi']))
                      for v in book.d.get('karenda', {}).values()]

    def covers(self, d):
        return any(a <= d <= b for a, b, _ in self.parts)

    def yasumi(self, d):
        for a, b, ys in self.parts:
            if a <= d <= b:
                return d.isoformat() in ys
        return d.weekday() >= 5 or d in holidays(d.year)
