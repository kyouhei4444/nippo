# -*- coding: utf-8 -*-
"""日報1日分を、雛形 youshiki/nippo.xlsx のシートに書き込む。Excel が入っていないパソコンでも動く。"""
import datetime
import io
from pathlib import Path

from openpyxl.drawing.image import Image as XImage
from openpyxl.drawing.spreadsheet_drawing import AnchorMarker, OneCellAnchor
from openpyxl.drawing.xdr import XDRPositiveSize2D
from PIL import Image, ImageDraw, ImageFont

YOUSHIKI = Path(__file__).parent / 'youshiki' / 'nippo.xlsx'
YOUBI = '月火水木金土日'
RED = (255, 0, 0, 255)
PT = 12700                                   # 1ポイント = 12700 EMU

# 裏面の表：データの名前 → (最初の行, 行数, 列, 備考の名前)
URA = {
    'kotei': (8, 8, 'IMQTV', 'kotei_biko'),      # 工種・工程、検査項目・仕様、検査箇所・測点、合否判定、検査確認者
    'koubai': (20, 8, 'ILORTV', 'koubai_biko'),  # 購入業者名、購買製品、仕様、数量、合否判定、検査確認者
    'keisoku': (35, 3, 'ILNTV', 'keisoku_biko'),  # 計測器名、社内管理番号、使用内容、点検結果、点検確認者
    'anzen': (44, 4, 'INV', None),               # 指示事項・実施事項、内容、実施者
}
BIKO = {'kotei_biko': 16, 'koubai_biko': 28, 'keisoku_biko': 38}


def put(ws, ref, v):
    if v in (None, ''):
        return
    c = ws[ref]
    nf = c.number_format
    c.value = v
    c.number_format = nf                     # 日付を入れると書式が変わるので、様式の「令和○年」に戻す
    if isinstance(v, str):
        c.data_type = 's'                    # = で始まる文字も数式にしない


def limit(name, xs, n):
    """欄に入りきらない分を黙って捨てない。"""
    if len(xs) > n:
        raise ValueError(f'{name}が{len(xs)}件あり、様式の欄（{n}件）に入りません')
    return xs


def font(size):
    for f in ('msgothic.ttc', 'YuGothM.ttc', 'meiryo.ttc'):
        try:
            return ImageFont.truetype(f, size)
        except OSError:
            pass
    raise RuntimeError('印に使う日本語フォントが見つかりません')


def stamp(busho, date, name):
    """作成欄の印（部署・日付・報告者名）。元の様式の図形と同じ 53.4×50.4 ポイント。"""
    w, h, k = 53.4, 50.4, 10
    im = Image.new('RGBA', (int(w * k), int(h * k)), (255, 255, 255, 0))
    d = ImageDraw.Draw(im)
    lw = 13
    d.ellipse((lw // 2, lw // 2, im.width - lw // 2 - 1, im.height - lw // 2 - 1), outline=RED, width=lw)
    for y in (16.8, 33.6):
        a = (w / 2 - .7) * (1 - ((y - h / 2) / (h / 2 - .7)) ** 2) ** .5      # 楕円の内側の幅
        d.line(((w / 2 - a) * k, y * k, (w / 2 + a) * k, y * k), fill=RED, width=9)
    reiwa = f'R{date.year - 2018}/{date.month:02}/{date.day:02}'
    for text, y, size, room in ((busho, 10.2, 9, 32), (reiwa, 25.2, 9.5, 47), (name, 39.8, 7.5, 34)):
        f = font(int(size * k))
        while d.textlength(text, font=f) > room * k:
            size -= .25
            f = font(int(size * k))
        d.text((w / 2 * k, y * k), text, font=f, fill=RED, anchor='mm')
    buf = io.BytesIO()
    im.save(buf, 'PNG')
    buf.seek(0)
    x = XImage(buf)
    x.anchor = OneCellAnchor(_from=AnchorMarker(col=6, colOff=int(4.8 * PT), row=1, rowOff=int(2.4 * PT)),
                             ext=XDRPositiveSize2D(int(w * PT), int(h * PT)))
    return x


def write_day(ws, r, busho='土木部'):
    """r は日報1日分。業者などは並び順のまま、欄の左（上）から入れる。"""
    day = datetime.date.fromisoformat(r['date'])
    youbi = f'({YOUBI[day.weekday()]}曜日)'
    s = r['sagyosho']
    for ref, v in {'C6': day, 'F6': youbi, 'C7': r.get('tenki'), 'B8': s['name'], 'F8': s['no'],
                   'C9': s.get('shi'), 'E9': s.get('basho'), 'B10': s['shocho'], 'F10': s['dairinin'],
                   'B11': s['houkoku'], 'F11': s['shunin'], 'K1': day, 'P1': youbi, 'K2': s['name'], 'K3': s['no']}.items():
        put(ws, ref, v)
    ws.add_image(stamp(busho, day, s['houkoku']))
    # 作業者：縦に3人ずつ。区分は 1（1日）、0.5（半日）、または「残業 1.0H」などの文字
    for i, (name, kubun) in enumerate(limit('当社作業者', r.get('sagyosha', []), 9)):
        col, row = 'BDF'[i // 3], 12 + i % 3
        put(ws, f'{col}{row}', name)
        put(ws, f'{chr(ord(col) + 1)}{row}', kubun)
    for i, t in enumerate(limit('内容', r.get('naiyo', []), 10)):
        put(ws, f'B{15 + i}', t)
    for i, t in enumerate(limit('その他報告事項', r.get('sonota', []), 3)):
        put(ws, f'B{25 + i}', t)
    for key, label, row in (('ukeoi', '請負', 28), ('jouyou', '常用', 30)):
        for i, (name, nin) in enumerate(limit(f'協力業者（{label}）', r.get(key, []), 5)):
            put(ws, f'{"CDEFG"[i]}{row}', name)
            put(ws, f'{"CDEFG"[i]}{row + 1}', f'{nin}人' if nin else None)
    # 機械・資材：1行に左右2組。左の列を上から使い、あふれた分を右の列に入れる
    for key, label, top, rows in (('kikai', '使用機械', 33, 8), ('shizai', '使用資材', 41, 3)):
        for i, x in enumerate(limit(label, r.get(key, []), rows * 2)):
            if key == 'kikai':                           # 種類、会社名、台数、日極・月極
                name, sha, dai, kiwame = x
                x = (name, sha, f'{dai}台' + (f'（{kiwame}）' if kiwame else ''))
            for col, v in zip(('BCD', 'EFG')[i // rows], x):
                put(ws, f'{col}{top + i % rows}', v)
    for key, label, row in (('gaibu', '外部対応', 44), ('jisho', '発生事象の調査', 46)):
        x = r.get(key, {})
        for i, t in enumerate(limit(label, x.get('text', []), 2)):
            put(ws, f'B{row + i}', t)
        if x.get('hakkou'):
            ws[f'F{row + 1}'].value = ws[f'F{row + 1}'].value.replace('□', '☑')
    for key, (top, rows, cols, biko) in URA.items():
        for i, x in enumerate(limit(key, r.get(key, []), rows)):
            for col, v in zip(cols, x):
                put(ws, f'{col}{top + i}', v)
        if biko:
            for i, t in enumerate(limit('備考', r.get(biko, []), 2)):
                put(ws, f'L{BIKO[biko] + i}', t)
