# -*- coding: utf-8 -*-
"""登録用紙（2次元バーコード）に入れるデータを作る。形式は js/core.js の先頭を参照。"""
import base64
import json
import time
import zlib

PHONE_URL = 'https://kyouhei4444.github.io/nippo/'
LIMIT = 900                                  # 1枚に入れる文字数の目安（工事点検アプリで読み取りを確かめた範囲）


def link(data):
    raw = json.dumps(data, ensure_ascii=False, separators=(',', ':')).encode()
    return PHONE_URL + '#s=' + base64.urlsafe_b64encode(zlib.compress(raw, 9)).decode().rstrip('=')


def make_links(company, mail, shain, gyosha=(), kikai=(), keisoku=(), version=None):
    """登録内容を、読み取れる長さのリンクに分ける。戻り値は1枚ごとのリンク。"""
    u = version or int(time.time())
    rest = [('k', x) for x in shain] + [('g', x) for x in gyosha] + [('j', x) for x in kikai] + [('q', list(x)) for x in keisoku]

    def page(items, no=9, total=9):
        d = {'v': 1, 'a': 'nippo', 'u': u, 'p': [no, total], 'c': company, 'm': mail, 'k': [], 'g': [], 'j': [], 'q': []}
        for key, x in items:
            d[key].append(x)
        return link(d)

    pages = [[]]
    for x in rest:
        if pages[-1] and len(page(pages[-1] + [x])) > LIMIT:
            pages.append([])
        pages[-1].append(x)
    return [page(p, n, len(pages)) for n, p in enumerate(pages, 1)]
