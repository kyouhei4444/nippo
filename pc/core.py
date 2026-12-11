# -*- coding: utf-8 -*-
"""登録・登録用紙・日報データの取り込み・一覧。画面にも Excel にも依存しない。"""
import datetime
import hashlib
import json
import os
import re
import shutil
import threading
import time
import unicodedata
from pathlib import Path

import touroku

# 日報データの表：行数の上限と列数（js/core.js の pack と同じ並び）
HYOU = {'sagyosha': (9, 2), 'ukeoi': (5, 2), 'jouyou': (5, 2), 'kikai': (16, 4), 'shizai': (6, 3),
        'kotei': (8, 5), 'koubai': (8, 6), 'keisoku': (3, 5), 'anzen': (4, 3)}
BUN = {'naiyo': 10, 'sonota': 3, 'kotei_biko': 2, 'koubai_biko': 2, 'keisoku_biko': 2}
SAGYOSHO = ('name', 'no', 'shi', 'basho', 'shocho', 'dairinin', 'houkoku', 'shunin')


class Err(Exception):
    """画面にそのまま出す、利用者向けのエラー。"""


def line(v, label, limit, need=True):
    """1行の文字。全角の空白はそのまま残す（氏名の間の空白など）。"""
    s = re.sub(r'[\x00-\x1f\x7f]+', ' ', str('' if v is None else v)).strip()
    if need and not s:
        raise Err(f'{label}を入力してください。')
    if len(s) > limit:
        raise Err(f'{label}は{limit}文字までにしてください。')
    return s


def norm(s):
    """表記の小さな違い（全角・半角、空白）をそろえて、同じ作業所・同じ人かどうかを見る。"""
    return re.sub(r'\s+', '', unicodedata.normalize('NFKC', s))


def key_of(r):
    """同じファイルにまとめる単位。作業所番号は、打ち間違えで分かれないよう見ない。"""
    return norm(r['sagyosho']['name']) + '|' + norm(r['sagyosho']['houkoku'])


def date(v):
    try:
        return datetime.date.fromisoformat(str(v))
    except ValueError:
        raise Err('日付が正しくありません。')


class Book:
    """登録と日報データ（data/db.json）。"""

    def __init__(self, folder):
        self.path = Path(folder) / 'db.json'
        self.lock = threading.RLock()
        self.d = {'v': 1, 'kaisha': '', 'mail': '', 'shain': [], 'gyosha': [], 'kikai': [], 'keisoku': [],
                  'haifu': None, 'rec': {}, 'pick': [], 'made': {}}
        if self.path.exists():
            self.d.update(json.loads(self.path.read_text(encoding='utf-8')))

    def save(self):
        self.path.parent.mkdir(parents=True, exist_ok=True)
        if self.path.exists():      # その日の最初の保存の前に控えを取る（30日分）
            bk = self.path.parent / 'backup'
            bk.mkdir(exist_ok=True)
            today = bk / f'db_{datetime.date.today():%Y%m%d}.json'
            if not today.exists():
                shutil.copy2(self.path, today)
                for old in sorted(bk.glob('db_*.json'))[:-30]:
                    old.unlink()
        tmp = self.path.with_suffix('.tmp')
        tmp.write_text(json.dumps(self.d, ensure_ascii=False, indent=1), encoding='utf-8')
        os.replace(tmp, self.path)

    # ---- 登録 ----
    def set_touroku(self, b):
        """登録をまとめて保存する。名簿などは1行に1つ。計測器は「名前 管理番号」。"""
        def names(k, label, limit):
            xs = [line(x, label, limit, False) for x in str(b.get(k) or '').splitlines()]
            return list(dict.fromkeys(x for x in xs if x))
        mail = line(b.get('mail'), 'メールアドレス', 100)
        if not re.fullmatch(r'[^\s@]+@[^\s@]+\.[^\s@]+', mail):
            raise Err('メールアドレスの形が正しくありません。')
        new = {'kaisha': line(b.get('kaisha'), '会社名', 60), 'mail': mail, 'shain': names('shain', '社員の氏名', 20),
               'gyosha': names('gyosha', '協力業者名', 40), 'kikai': names('kikai', '重機の種類', 40)}
        if not new['shain']:
            raise Err('社員名簿を入力してください。')
        new['keisoku'] = []
        for x in names('keisoku', '計測器', 60):
            m = re.fullmatch(r'(.+?)\s+(\S+)', x)
            if not m:
                raise Err(f'計測器は「レベル 00-701」のように、名前と社内管理番号の間を空けて入れてください：{x}')
            new['keisoku'].append([m[1], m[2]])
        self.d.update(new)

    def _hash(self):
        return hashlib.sha256(json.dumps([self.d[k] for k in ('kaisha', 'mail', 'shain', 'gyosha', 'kikai', 'keisoku')],
                                         ensure_ascii=False).encode()).hexdigest()[:16]

    def haifu_state(self):
        """なし / 最新 / 古い（配り直しが必要）"""
        h = self.d['haifu']
        return 'none' if not h else 'ok' if h['h'] == self._hash() else 'old'

    def make_sheets(self):
        d = self.d
        if not d['mail'] or not d['shain']:
            raise Err('先に「登録と配布」で、会社名・メールアドレス・社員名簿を保存してください。')
        if self.haifu_state() != 'ok':
            d['haifu'] = {'h': self._hash(), 'u': max(int(time.time()), (d['haifu'] or {}).get('u', 0) + 1)}
        return touroku.make_links(d['kaisha'], d['mail'], d['shain'], d['gyosha'], d['kikai'], d['keisoku'], d['haifu']['u'])

    # ---- 取り込み ----
    def import_file(self, name, body):
        """1ファイルを取り込み、結果 {name, new, upd, same, ng:[理由], days:[取り込んだ日報]} を返す。"""
        out = {'name': str(name)[:120], 'new': 0, 'upd': 0, 'same': 0, 'ng': [], 'days': []}
        try:
            j = json.loads(str(body).lstrip('﻿'))
            assert j['app'] == 'sagyo-nippo' and isinstance(j['r'], list)
        except Exception:
            out['ng'].append('日報データのファイルではありません。')
            return out
        if j.get('v') != 1:
            out['ng'].append('新しい形式のデータです。パソコン用アプリを更新してください。')
            return out
        for r in j['r'][:5000]:
            try:
                rec = self._check(r)
            except Exception:
                out['ng'].append('形式の違う日報が入っています。' + (f'（{r["date"][:10]}）' if isinstance(r, dict) and isinstance(r.get('date'), str) else ''))
                continue
            had = self.d['rec'].get(rec['id'])
            if had and had['updated'] >= rec['updated']:
                out['same'] += 1
                continue
            self.d['rec'][rec['id']] = rec
            out['upd' if had else 'new'] += 1
            out['days'].append({'date': rec['date'], 'name': rec['sagyosho']['name'], 'houkoku': rec['sagyosho']['houkoku'], 'upd': bool(had)})
        out['ng'] = list(dict.fromkeys(out['ng']))
        return out

    @staticmethod
    def _check(r):
        """届いたデータを信用せず、決まった形のものだけを取り出す。"""
        def st(v, n=60):
            return line(v, '', n, False)

        def cell(v):
            if isinstance(v, bool) or not isinstance(v, (int, float, str)):
                raise ValueError
            return st(v, 200) if isinstance(v, str) else v

        def lines(v, n):
            if not isinstance(v, list) or len(v) > n:
                raise ValueError
            return [st(x, 200) for x in v]
        if not re.fullmatch(r'[a-z0-9]{6,40}', r['id']) or not re.fullmatch(r'\d{4}-\d\d-\d\d', r['date']) or type(r['updated']) is not int:
            raise ValueError
        if not 2020 <= date(r['date']).year <= 2100:
            raise ValueError
        out = {'id': r['id'], 'date': r['date'], 'updated': r['updated'], 'tenki': st(r['tenki']),
               'sagyosho': {k: st(r['sagyosho'].get(k)) for k in SAGYOSHO}}
        if not out['sagyosho']['name'] or not out['sagyosho']['houkoku']:
            raise ValueError
        for k, (rows, cols) in HYOU.items():
            if len(r[k]) > rows or any(len(x) != cols for x in r[k]):
                raise ValueError
            out[k] = [[cell(v) for v in x] for x in r[k]]
        for k, n in BUN.items():
            out[k] = lines(r[k], n)
        for k in ('gaibu', 'jisho'):
            out[k] = {'text': lines(r[k]['text'], 2), 'hakkou': r[k]['hakkou'] is True}
        return out

    # ---- 一覧 ----
    def table(self, frm, to, near=0):
        """作業所と報告者ごとの、frm〜to の日報。near 日前までに日報のある人は、期間中に1件もなくても出す。"""
        since = (frm - datetime.timedelta(near)).isoformat()
        a, b, rows = frm.isoformat(), to.isoformat(), {}
        for r in sorted(self.d['rec'].values(), key=lambda r: (r['date'], r['updated'])):
            if since <= r['date'] <= b:
                g = rows.setdefault(key_of(r), {'key': key_of(r), 'days': {}})
                g.update({k: r['sagyosho'][k] for k in ('name', 'no', 'houkoku')})     # 表示は新しい日報の書き方に合わせる
                if r['date'] >= a:
                    g['days'].setdefault(r['date'], []).append(r)
        for g in rows.values():
            for day, rs in g['days'].items():
                chosen = next((r for r in rs if r['id'] in self.d['pick']), None)
                use = chosen or max(rs, key=lambda r: r['updated'])
                g['days'][day] = {'use': use, 'all': rs, 'conflict': len(rs) > 1 and not chosen}
        return sorted(rows.values(), key=lambda g: (g['no'], g['name'], g['houkoku']))

    def pick(self, b):
        r = self.d['rec'].get(b.get('id'))
        if not r:
            raise Err('日報が見つかりません。')
        same = {x['id'] for x in self.d['rec'].values() if x['date'] == r['date'] and key_of(x) == key_of(r)}
        self.d['pick'] = [i for i in self.d['pick'] if i not in same] + [r['id']]

    def del_rec(self, b):
        if self.d['rec'].pop(b.get('id'), None) is None:
            raise Err('日報が見つかりません。')
        self.d['pick'] = [i for i in self.d['pick'] if i in self.d['rec']]
