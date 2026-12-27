# -*- coding: utf-8 -*-
"""通しテスト。  python test/run_test.py [出力フォルダー]
登録用紙のリンクをスマホ画面（ヘッドレス Chrome）で開く → 作業所の登録・日報の入力・提出 → 届いたデータを Excel の様式に書き込む。"""
import datetime
import functools
import http.server
import json
import random
import sys
import tempfile
import threading
from pathlib import Path
from urllib.parse import urlsplit

import openpyxl

sys.stdout.reconfigure(encoding='utf-8')
APP = Path(__file__).resolve().parent.parent
sys.path[:0] = [str(APP / 'pc'), str(APP / 'tools')]
import hyou                   # noqa: E402
import touroku                # noqa: E402
from chrome import Chrome     # noqa: E402

OUT = Path(sys.argv[1] if len(sys.argv) > 1 else tempfile.mkdtemp())
fails = []


def check(name, ok, info=''):
    print('OK ' if ok else 'NG ', name, '' if ok else info)
    if not ok:
        fails.append(name)


class H(http.server.SimpleHTTPRequestHandler):
    def log_message(self, *a):
        pass


SHAIN = [f'見本　{x}郎' for x in '一二三四五六七八九十'] + ['試験　花子', '仮名　太郎']
KANJI = [chr(x) for x in range(0x4e00, 0x5e00)]          # 圧縮が効きにくい、ばらばらの名前
random.seed(1)
many = touroku.make_links('見本建設株式会社', 'nippo@example.com', 
                           [''.join(random.sample(KANJI, 5)) for _ in range(80)], [''.join(random.sample(KANJI, 8)) for _ in range(40)])
check('名簿が多いと複数枚に分かれ、各枚が短い', len(many) > 1 and all(len(x) <= touroku.LIMIT for x in many), str([len(x) for x in many]))
links = touroku.make_links('見本建設株式会社', 'nippo@example.com', SHAIN, ['見本土木', '見本興業'], [], [('レベル', '00-701')])
check('ふつうの名簿は1枚に入る', len(links) == 1, str([len(x) for x in links]))

srv = http.server.ThreadingHTTPServer(('127.0.0.1', 0), functools.partial(H, directory=str(APP)))
threading.Thread(target=srv.serve_forever, daemon=True).start()
base = f'http://127.0.0.1:{srv.server_port}/index.html'
c = Chrome(9336)
try:
    c.size(390, 844, 2, True)
    c.cmd('Page.addScriptToEvaluateOnNewDocument', source='window.errs=[];addEventListener("error",e=>errs.push(String(e.message)));'
          'addEventListener("unhandledrejection",e=>errs.push(String(e.reason)));'
          'Object.defineProperty(navigator,"serviceWorker",{value:{register:async()=>{}}});')
    c.go(base + '#' + urlsplit(links[0]).fragment)
    got = c.js((APP / 'test' / 'flow.js').read_text(encoding='utf-8'))
    check('スマホ側の流れが最後まで動く', not got['ng'] and not got['errs'], json.dumps([got['ng'], got['errs']], ensure_ascii=False))
    # 画面を撮る（見た目の確認用）
    i = c.js('return Store.sites[0].i')
    rid = c.js('return Store.recs.sort((a,b)=>a.date<b.date?-1:1)[0].id')
    for name, h in (('home', '/'), ('site', f'/site/{i}'), ('report', f'/report/{i}/{rid}'), ('send', '/send'), ('info', f'/info/{i}')):
        c.js(f'location.hash={json.dumps(h)};await new Promise(r=>setTimeout(r,300))')
        over = c.js('return document.documentElement.scrollWidth-innerWidth')
        check(f'{name}：横にはみ出さない', over <= 0, str(over))
        c.shot(OUT / f'gamen_{name}.png', h=c.js('return document.documentElement.scrollHeight'), w=390)
    # 提出画面の一覧は5日分ずつ。古い未提出は最初から出る
    r = c.js('''const base = Store.recs[0], D = n => new Date(Date.UTC(2020, 0, 1 + n)).toISOString().slice(0, 10);
      for (const r of [...Store.recs]) await Store.delRec(r.id);
      for (let n = 0; n < 12; n++) await Store.saveRec({ ...base, id: 'x' + n, date: D(n), sent: n === 0 ? 0 : 1, updated: 9 });
      await Store.saveRec({ ...base, id: 'y11', date: D(11), sent: 1, updated: 8 });   // 同じ日に2件
      location.hash = '/home'; await new Promise(r => setTimeout(r, 200));
      location.hash = '/send'; await new Promise(r => setTimeout(r, 300));
      const n = () => document.querySelectorAll('label.chk').length;
      const more = [...document.querySelectorAll('button')].find(b => b.textContent.startsWith('さらに表示'));
      const out = { all: Store.recs.length, a: n(), old: !!document.querySelector('label.chk input:checked'), t: more.textContent };
      return out''')
    c.shot(OUT / 'gamen_send_5nichi.png', h=c.js('return document.documentElement.scrollHeight'), w=390)
    r.update(c.js('''const n = () => document.querySelectorAll('label.chk').length, out = {};
      const more = [...document.querySelectorAll('button')].find(b => b.textContent.startsWith('さらに表示'));
      more.click(); out.b = n();
      while (!more.hidden) more.click();
      out.c = n(); out.hid = more.hidden; out.mail = [...document.querySelectorAll('button')].find(b => b.textContent.startsWith('メールで提出')).textContent;
      return out'''))
    check('提出：最初は新しい5日分＋古い未提出だけ', r['a'] == 6 + 1, json.dumps(r, ensure_ascii=False))
    check('提出：未提出は最初からチェック', r['old'] and r['mail'] == 'メールで提出（1件）', json.dumps(r, ensure_ascii=False))
    check('提出：「さらに表示」で5日分ずつ増え、全部出ると消える', r['b'] == 11 + 1 and r['c'] == r['all'] and r['hid'], json.dumps(r, ensure_ascii=False))
    # 社員名簿：スマホで追加・重複の拒否・日報に出る・新しい用紙で一本化・削除
    r = c.js('''const wait = (ms = 300) => new Promise(r => setTimeout(r, ms));
      const B = t => [...document.querySelectorAll('button')].find(b => b.textContent === t);
      const type = (id, v) => { const e = document.getElementById(id); e.value = v; e.dispatchEvent(new Event('input')); };
      const out = {};
      location.hash = '/home'; await wait(100); location.hash = '/'; await wait();
      out.homeBtn = !!B('社員名簿を見る・社員を追加する');
      B('社員名簿を見る・社員を追加する').click(); await wait();
      type('add-name', ' 新人  一郎 '); B('名簿に追加する').click(); await wait();
      out.add1 = JSON.stringify(reg().add); out.msg1 = $('msg').textContent;
      type('add-name', '新人　一郎'); B('名簿に追加する').click(); await wait();
      out.dup = $('msg').textContent; out.dupBad = $('msg').className;
      type('add-name', reg().k[0].replace(/\\s/g, '')); B('名簿に追加する').click(); await wait();
      out.dupSheet = $('msg').textContent;
      out.add2 = reg().add.length;
      const i = Store.sites[0].i;
      location.hash = '/report/' + i + '/new'; await wait();
      const names = () => [...document.querySelectorAll('#sagyosha .hito b')].map(b => b.textContent);
      out.inReport = names().includes('新人　一郎');
      type('add-hito', '臨時 花子'); B('名簿に追加する').click(); await wait();
      out.inReport2 = names().includes('臨時　花子');
      out.inSelect = [...document.querySelectorAll('select')].some(s => [...s.options].some(o => o.value === '臨時　花子'));
      const P = JSON.parse(Core.pack([{ ...Store.recs[0], sagyosha: { '臨時　花子': '1日', [reg().k[0]]: '半日' } }], reg()));
      out.pack = JSON.stringify(P.r[0].sagyosha);
      const R0 = reg(), m = Core.merge(R0, { v: 1, a: 'nippo', u: R0.u + 1, p: [1, 1], c: R0.c, m: R0.m, k: [...R0.k, '新人一郎'], g: R0.g, j: R0.j, q: R0.q });
      out.merged = JSON.stringify(m.add); out.namesN = Core.names(m).filter(n => Core.nm(n) === '新人一郎').length;
      location.hash = '/meibo'; await wait();
      const row = [...document.querySelectorAll('.meibo')].find(d => d.textContent.startsWith('臨時　花子'));
      row.querySelector('button').click(); await wait(100);
      [...$('dlg').querySelectorAll('button')].find(b => b.textContent === '消す').click(); await wait();
      out.afterDel = JSON.stringify(reg().add); out.rows = document.querySelectorAll('.meibo').length;
      out.over = document.documentElement.scrollWidth - innerWidth;
      location.hash = '/info/new'; await wait();
      out.infoForm = !!document.getElementById('add-yaku');
      type('add-yaku', '現場 次郎'); B('名簿に追加する').click(); await wait();
      out.infoOpts = ['shocho', 'dairinin', 'houkoku', 'shunin'].every(k => [...document.getElementById('s-' + k).options].some(o => o.value === '現場\u3000次郎'));
      out.infoMsg = $('msg').textContent;
      out.infoOver = document.documentElement.scrollWidth - innerWidth;
      location.hash = '/report/' + i + '/new'; await wait();
      out.repYaku = [...document.querySelectorAll('select[id^="s-"]')].some(s => [...s.options].some(o => o.value === '現場\u3000次郎'));
      type('add-yaku', '現場 三郎'); const B2 = [...document.querySelectorAll('button')].filter(b => b.textContent === '名簿に追加する'); B2[1].click(); await wait();
      out.repHito = names().includes('現場\u3000三郎');
      out.repYaku2 = document.getElementById('s-shocho').querySelectorAll('option[value="現場\u3000三郎"]').length;
      location.hash = '/meibo'; await wait();
      return out''')
    c.shot(OUT / 'gamen_meibo.png', h=c.js('return document.documentElement.scrollHeight'), w=390)
    j = json.dumps(r, ensure_ascii=False)
    check('名簿：ホームに名簿のボタン', r['homeBtn'], j)
    check('名簿：追加できる（前後の空白は詰める）', r['add1'] == '["新人　一郎"]' and '追加しました' in r['msg1'], j)
    check('名簿：空白の違いだけの重複は断る', 'あります' in r['dup'] and r['dupBad'] == 'bad' and 'あります' in r['dupSheet'] and r['add2'] == 1, j)
    check('名簿：追加した人が日報の作業者欄に出る', r['inReport'], j)
    check('名簿：日報の画面からも追加でき、すぐ出る', r['inReport2'] and r['inSelect'], j)
    check('名簿：提出データは名簿の順', '臨時　花子' in r['pack'] and r['pack'].index('臨時') > r['pack'].index('0.5'), j)
    check('名簿：新しい用紙に入った人は一本化、それ以外は残る', r['merged'] == '["臨時　花子"]' and r['namesN'] == 1, j)
    check('名簿：追加した人を消せる', r['afterDel'] == '["新人　一郎"]' and r['rows'] == 1, j)
    check('名簿：横にはみ出さない', r['over'] <= 0, j)
    check('名簿：作業所の登録画面から追加でき、作業所長などの4欄に出る', r['infoForm'] and r['infoOpts'] and '追加しました' in r['infoMsg'] and r['infoOver'] <= 0, j)
    check('名簿：日報の「作業所の情報」から追加しても作業者欄に出る（重複なし）', r['repYaku'] and r['repHito'] and r['repYaku2'] == 1, j)
finally:
    c.close()
    srv.shutdown()

if got.get('data'):
    print(got['file'], got['title'], got['text'], sep='\n')
    d = json.loads(got['data'])
    rs = sorted(d['r'], key=lambda r: r['date'])
    for r in rs:
        wb = openpyxl.load_workbook(hyou.YOUSHIKI)
        hyou.write_day(wb.active, r)
        wb.save(OUT / f'nippo_{r["date"]}.xlsx')
    ws = openpyxl.load_workbook(OUT / f'nippo_{rs[0]["date"]}.xlsx').active
    v = {k: ws[k].value for k in ('C7', 'B8', 'F8', 'F10', 'B12', 'C12', 'B13', 'C13', 'B14', 'C14', 'B15', 'B16', 'B17', 'C28', 'C29', 'C30', 'C31',
                                  'B33', 'C33', 'D33', 'B34', 'B44', 'F45', 'I8', 'T8', 'I44', 'V44', 'N45')}
    want = {'C7': '晴　れ', 'B8': '(建設)見本一号線', 'F8': '99-01', 'F10': '見本　二郎', 'B12': '見本　一郎', 'C12': 1, 'B13': '見本　二郎', 'C13': 0.5,
            'B14': '見本　四郎', 'C14': '残業 1.0H', 'B15': '掘削工　No.1～No.2', 'B16': 'あ' * 33, 'B17': 'あ' * 7, 'C28': '見本土木', 'C29': '3人',
            'C30': '手で入れた業者', 'C31': '2人', 'B33': '0.4BH', 'C33': '見本リース', 'D33': '1台（月極）', 'B34': None, 'B44': '近隣へ説明',
            'F45': '☑「外部対応表」の発行', 'I8': '掘削工', 'T8': '不合格', 'I44': '危険予知活動', 'V44': '見本　二郎', 'N45': '「足場の点検表」参照'}
    check('Excel の各欄に入る', v == want, str({k: (v[k], want[k]) for k in v if v[k] != want[k]}))
    ws2 = openpyxl.load_workbook(OUT / f'nippo_{rs[1]["date"]}.xlsx').active
    check('= で始まる文字を数式にしない', ws2['B15'].value == '=1+1' and ws2['B15'].data_type != 'f', ws2['B15'].data_type)
    check('日付', ws['C6'].value.date() == datetime.date.today() - datetime.timedelta(1), str(ws['C6'].value))
print('出力:', OUT)
print('失敗:', fails or 'なし')
sys.exit(bool(fails))
