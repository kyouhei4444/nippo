# -*- coding: utf-8 -*-
"""Excel を作る。月のファイル（日ごとのシートを足していく）と、期間の印刷用ファイル。"""
import copy
import datetime
import os
import re
import shutil
import zipfile
from pathlib import Path

import openpyxl
from openpyxl.styles.cell_style import StyleArray

import hyou
from core import Err, norm


def reiwa(d):
    return f'R{d.year - 2018}-{d.month:02}'


def safe(s):
    return re.sub(r'[\\/:*?"<>|\x00-\x1f]+', '', norm(s))[:40] or '名称なし'


def month_name(g, d):
    return f'作業日報_{safe(g["name"])}_{reiwa(d)}({safe(g["houkoku"])}).xlsx'


def print_name(g, a, b):
    return f'印刷用_{safe(g["name"])}_{reiwa(a)}-{a.day:02}〜{b.month:02}-{b.day:02}({safe(g["houkoku"])}).xlsx'


def add_sheet(wb, tpl, title):
    """雛形のシートを、別のブックに写す（openpyxl の copy_worksheet は同じブックの中でしか使えない）。"""
    ws = wb.create_sheet(title)

    def style(a, b):                                          # 書式の番号はブックごとに違うので、中身を写す
        b.font, b.border, b.fill = copy.copy(a.font), copy.copy(a.border), copy.copy(a.fill)
        b.alignment, b.number_format, b.protection = copy.copy(a.alignment), a.number_format, copy.copy(a.protection)
    for (r, c), a in tpl._cells.items():
        b = ws.cell(r, c)
        if a.value is not None:
            b.value = a.value
        if a.has_style:
            style(a, b)
    for attr in ('row_dimensions', 'column_dimensions'):
        src, dst = getattr(tpl, attr), getattr(ws, attr)
        for k, v in src.items():
            dst[k] = copy.copy(v)
            dst[k].parent = ws
            dst[k]._style = StyleArray()
            if v.has_style:
                style(v, dst[k])
    ws.merged_cells = copy.copy(tpl.merged_cells)
    for attr in ('sheet_format', 'sheet_properties', 'page_margins', 'page_setup', 'print_options', 'HeaderFooter', 'col_breaks', 'row_breaks', 'views'):
        setattr(ws, attr, copy.deepcopy(getattr(tpl, attr)))
    ws.page_setup._parent = ws
    ws.sheet_properties.parent = ws
    ws.print_area = 'A1:W47'
    return ws


def select_tabs(wb, every):
    """every=True なら全部のシートを選んだ状態にする（そのまま印刷すると全部出る）。"""
    wb.active = 0
    for n, ws in enumerate(wb.worksheets):
        ws.sheet_view.tabSelected = every or n == 0


def store(wb, path):
    path.parent.mkdir(parents=True, exist_ok=True)
    tmp = path.with_name('~' + path.stem + '.tmp')
    try:
        wb.save(tmp)
        os.replace(tmp, path)
    except PermissionError:
        raise Err(f'「{path.name}」に書き込めません。Excel で開いていたら、閉じてからもう一度作ってください。')
    finally:
        tmp.unlink(missing_ok=True)


def empty():
    wb = openpyxl.Workbook()
    wb.remove(wb.active)
    return wb


def load(path):
    try:
        return openpyxl.load_workbook(path)
    except PermissionError:
        raise Err(f'「{path.name}」を読めません。Excel で開いていたら、閉じてからもう一度作ってください。')
    except (OSError, ValueError, KeyError, zipfile.BadZipFile):
        raise Err(f'「{path.name}」が壊れていて読めません。別の名前に変えてから、もう一度作ってください。')


def build(book, frm, to, keys, out, printing, replace=None):
    """frm〜to の日報を、月のファイルに足す。printing なら印刷用ファイルも作る。
    すでにあるシートの内容が変わるときは replace（None:確認を求める／True:置き換える／False:そのまま）に従う。"""
    out = Path(out)
    groups = [g for g in book.table(frm, to) if g['key'] in keys and g['days']]
    if not groups:
        raise Err('この期間の日報がありません。')
    plans, ask = [], []
    for g in groups:
        months = {}
        for day, x in sorted(g['days'].items()):
            months.setdefault(day[:7], []).append((datetime.date.fromisoformat(day), x['use']))
        for days in months.values():
            path = out / month_name(g, days[0][0])
            wb = load(path) if path.exists() else empty()
            made = book.d['made'].get(path.name, {}) if path.exists() else {}
            new = [(d, r) for d, r in days if str(d.day) not in wb.sheetnames]
            chg = [(d, r) for d, r in days if str(d.day) in wb.sheetnames and made.get(str(d.day)) != [r['id'], r['updated']]]
            ask += [f'{d.month}月{d.day}日　{g["name"]}　{g["houkoku"]}' for d, _ in chg]
            plans.append((g, path, wb, made, new, chg))
    if ask and replace is None:
        return {'ask': ask}                                   # まだ何も書いていない
    tpl = openpyxl.load_workbook(hyou.YOUSHIKI).active
    files = []
    for g, path, wb, made, new, chg in plans:
        todo = new + (chg if replace else [])
        if todo:
            if chg and replace:                               # 置き換える前のファイルを残す
                bk = out / '控え'
                bk.mkdir(parents=True, exist_ok=True)
                shutil.copy2(path, bk / f'{path.stem}_{datetime.datetime.now():%Y%m%d-%H%M%S}.xlsx')
            for d, r in todo:
                if str(d.day) in wb.sheetnames:
                    del wb[str(d.day)]
                hyou.write_day(add_sheet(wb, tpl, str(d.day)), r)
            wb._sheets.sort(key=lambda s: (not s.title.isdigit(), int(s.title) if s.title.isdigit() else 0))
            select_tabs(wb, False)
            store(wb, path)
            book.d['made'][path.name] = {**made, **{str(d.day): [r['id'], r['updated']] for d, r in todo}}
            book.save()
        files.append({'kind': 'month', 'name': path.name, 'add': len(new), 'rep': len(chg) if replace else 0, 'keep': 0 if replace else len(chg)})
    for g in groups if printing else []:
        wb = empty()
        for day, x in sorted(g['days'].items()):
            d = datetime.date.fromisoformat(day)
            hyou.write_day(add_sheet(wb, tpl, f'{d.month}月{d.day}日'), x['use'])
        select_tabs(wb, True)
        path = out / '印刷用' / print_name(g, frm, to)
        store(wb, path)
        files.append({'kind': 'print', 'name': path.name, 'add': len(g['days']), 'rep': 0, 'keep': 0})
    return {'files': files}
