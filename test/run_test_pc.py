# -*- coding: utf-8 -*-
"""パソコン用アプリの通しテスト。  python test/run_test_pc.py <出力フォルダー> [--exe]
画面で登録 → 登録用紙の2次元バーコードを読む → スマホ画面で入力・提出 → 画面で取り込み → 週の Excel を作る。
--exe を付けると、作った exe を Python の見えない環境で動かして同じことをする。"""
import datetime
import functools
import http.server
import json
import os
import shutil
import subprocess
import sys
import threading
import time
import urllib.error
import urllib.request
from pathlib import Path
from urllib.parse import urlsplit

import openpyxl

sys.stdout.reconfigure(encoding='utf-8')
APP = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(APP / 'tools'))
from chrome import Chrome     # noqa: E402

OUT = Path(sys.argv[1]).resolve() / 'pc_test'
PORT, fails = 8796, []
URL = f'http://127.0.0.1:{PORT}/'


def check(name, ok, info=''):
    print('OK ' if ok else 'NG ', name, '' if ok else info)
    if not ok:
        fails.append(name)


def api(_name, **b):
    r = urllib.request.Request(URL + 'api/' + _name, json.dumps(b).encode(), {'X-Nippo': '1'})
    try:
        return json.load(urllib.request.urlopen(r, timeout=60))
    except urllib.error.HTTPError as e:
        return json.load(e)


class H(http.server.SimpleHTTPRequestHandler):
    def log_message(self, *a):
        pass


shutil.rmtree(OUT, ignore_errors=True)
(OUT / 'data').mkdir(parents=True)
(OUT / 'data' / 'db.json').write_text('{"v":1}', encoding='utf-8')
if '--exe' in sys.argv:
    # 配る exe をその場所のまま動かす（名前を変えた写しはセキュリティソフトの除外に入らないため）
    win = os.environ['SystemRoot']
    env = {k: v for k, v in os.environ.items() if k.upper() in ('SYSTEMROOT', 'TEMP', 'TMP', 'USERPROFILE', 'APPDATA', 'LOCALAPPDATA', 'WINDIR')}
    env['PATH'] = f'{win}\\System32;{win}'
    p = subprocess.Popen([str(APP / 'pc' / '作業日報アプリ.exe'), '--noopen', '--port', str(PORT),
                          '--data', str(OUT / 'data'), '--out', str(OUT / '出力')], env=env, cwd=win)
else:
    p = subprocess.Popen([sys.executable, str(APP / 'pc' / 'app.py'), '--noopen', '--port', str(PORT), '--data', str(OUT / 'data'), '--out', str(OUT / '出力')])
srv = http.server.ThreadingHTTPServer(('127.0.0.1', 0), functools.partial(H, directory=str(APP)))
threading.Thread(target=srv.serve_forever, daemon=True).start()
c = None
HELP = '''const wait=async(f,w)=>{for(let i=0;i<1200;i++){const v=f();if(v)return v;await new Promise(r=>setTimeout(r,50))}throw new Error('待っても出ない：'+w+' / '+document.getElementById('msg').textContent)};
const tap=async t=>(await wait(()=>[...document.querySelectorAll('button')].find(b=>b.textContent.startsWith(t)&&b.offsetParent&&!b.disabled),t)).click();
const has=t=>wait(()=>document.body.innerText.includes(t),t);await wait(()=>window.ready,'起動');'''
try:
    t0 = time.time()
    while True:
        try:
            urllib.request.urlopen(URL + 'ping', timeout=1)
            break
        except OSError:
            if time.time() - t0 > 60 or p.poll() is not None:
                raise SystemExit('起動しない')
            time.sleep(0.2)
    st = api('state')
    check('データの場所', Path(st['data']) == OUT / 'data' and Path(st['out']) == OUT / '出力', str(st))
    bad = urllib.request.Request(URL + 'api/state', b'{}')
    try:
        urllib.request.urlopen(bad)
        check('ほかのサイトからの操作は断る', False)
    except urllib.error.HTTPError as e:
        check('ほかのサイトからの操作は断る', e.code == 403)
    c = Chrome(9337)
    c.size(1280, 900)
    c.go(URL)
    shain = [f'見本　{x}郎' for x in '一二三四五六七八九十'] + ['試験　花子', '仮名　太郎']
    c.js(HELP + f'''const set=(i,v)=>{{document.getElementById(i).value=v}};await has('社員名簿');
      set('kaisha','見本建設株式会社');set('shain',{json.dumps(chr(10).join(shain))});set('gyosha','見本土木\\n見本興業\\n');set('keisoku','レベル 00-701');
      await tap('保存');await has('メールアドレスを入力');set('mail','nippo@example.com');await tap('保存');await has('保存しました');await has('まだ作っていません')''')
    check('登録', api('state')['shain'] == shain and api('state')['keisoku'] == [['レベル', '00-701']])
    c.shot(OUT / 'touroku.png')
    # 登録用紙：2次元バーコードを実際に読む
    c.go(URL + 'sheet')
    c.js('const s=document.createElement("script");s.textContent=' + json.dumps((APP / 'js' / 'jsQR.js').read_text(encoding='utf-8')) + ';document.head.append(s)')
    r = c.js('''const want=document.getElementById('t').value.split('\\n'),got=[];
      for(const v of document.querySelectorAll('section>svg')){const x=v.cloneNode(true);x.setAttribute('xmlns','http://www.w3.org/2000/svg');x.setAttribute('width',900);x.setAttribute('height',900);
        const i=new Image();i.src='data:image/svg+xml,'+encodeURIComponent(x.outerHTML);await i.decode();const q=document.createElement('canvas');q.width=q.height=900;const g=q.getContext('2d');g.drawImage(i,0,0);
        const h=jsQR(g.getImageData(0,0,900,900).data,900,900);got.push(h&&h.data)}
      return {want,got,fit:[...document.querySelectorAll('section')].every(s=>s.scrollHeight<=s.clientHeight)}''')
    check('登録用紙の2次元バーコードが読める・はみ出さない', r['want'] == r['got'] and r['fit'], str(r)[:300])
    c.shot(OUT / 'youshi.png')
    check('用紙を作ると最新になる', api('state')['haifu'] == 'ok')
    # スマホ側
    c.cmd('Page.addScriptToEvaluateOnNewDocument', source='window.errs=[];Object.defineProperty(navigator,"serviceWorker",{value:{register:async()=>{}}});')
    c.size(390, 844, 2, True)
    c.go(f'http://127.0.0.1:{srv.server_port}/index.html#' + urlsplit(r['got'][0]).fragment)
    got = c.js((APP / 'test' / 'flow.js').read_text(encoding='utf-8'))
    check('スマホの入力と提出', not got['ng'], str(got['ng']))
    # 取り込み
    today = datetime.date.today()
    mon = today - datetime.timedelta(today.weekday())
    data = json.loads(got['data'])
    base = sorted(data['r'], key=lambda x: x['date'])[0]
    def rec(i, d, u=1, who='見本　一郎', **k):
        x = json.loads(json.dumps(base))
        x.update(id=f'ntest{i:04}', date=d.isoformat(), updated=u, **k)
        x['sagyosho']['houkoku'] = who
        return x
    D = datetime.timedelta
    w1 = [rec(n, mon + D(n - 14)) for n in range(5)] + [rec(50 + n, mon + D(n - 14), who='仮名　太郎', naiyo=['別の人']) for n in range(3)]
    w2 = [rec(10 + n, mon + D(n - 7)) for n in range(5)]
    files = {'phone.txt': got['data'], 'w1.txt': json.dumps({'app': 'sagyo-nippo', 'v': 1, 'r': w1}), 'bad.txt': 'こんにちは'}
    c.size(1280, 900)
    c.go(URL)
    c.js(HELP + f'''const fs={json.dumps(files)};const dt=new DataTransfer();for(const[n,t]of Object.entries(fs))dt.items.add(new File([t],n));
      const i=await wait(()=>document.querySelector('input[type=file]'),'取り込み');i.files=dt.files;i.onchange();await has('10件の日報を取り込みました');await has('日報データのファイルではありません')''')
    c.shot(OUT / 'torikomi.png')
    evil = [rec(90, mon, 1), rec(91, mon, 1), rec(92, mon, 1)]
    evil[0]['id'] = '../x'
    evil[1]['naiyo'] = ['行'] * 11
    evil[2]['kikai'] = [['a', 'b']]
    r = api('import', files=[{'name': 'e', 'text': json.dumps({'app': 'sagyo-nippo', 'v': 1, 'r': evil})}])['r'][0]
    check('形の違うデータは断る', r['new'] == 0 and r['ng'], str(r))
    r = api('import', files=[{'name': 'p', 'text': got['data']}])['r'][0]
    check('2回取り込んでも増えない', r['new'] == 0 and r['same'] == 2)
    # 先々週の Excel を画面で作る → 次の週を足す
    wk = lambda a: {'from': a.isoformat(), 'to': (a + D(6)).isoformat()}      # noqa: E731
    c.js(HELP + '''await tap('週の日報');await has('週の日報　');await tap('‹ 前の週');await wait(()=>document.querySelectorAll('.week td button').length===8,'8日分');
      await tap('この週の Excel を作る');await has('Excel を作りました')''')
    c.shot(OUT / 'shu.png')
    out = OUT / '出力'
    names = sorted(x.name for x in out.rglob('*.xlsx'))
    check('人ごとに月のファイルと印刷用ができる', len([n for n in names if n.startswith('印刷用') and '(見本一郎)' in n]) == 1 and any('(仮名太郎)' in n and n.startswith('作業日報') for n in names), str(names))
    api('import', files=[{'name': 'w2', 'text': json.dumps({'app': 'sagyo-nippo', 'v': 1, 'r': w2})}])
    key = next(g['key'] for g in api('table', **wk(mon - D(7)))['rows'] if g['houkoku'] == '見本　一郎')

    def sheets():
        got = {}
        for f in out.glob('作業日報*見本一郎*.xlsx'):
            wb = openpyxl.load_workbook(f)
            for ws in wb:
                got[ws['C6'].value.date()] = (ws, len(ws._images))
            assert [w.title for w in wb] == sorted((w.title for w in wb), key=int)
        return got
    r = api('excel', **wk(mon - D(7)), keys=[key], print=True, replace=None)
    s = sheets()
    want = {mon + D(n - 14) for n in range(5)} | {mon + D(n - 7) for n in range(5)}
    ph = {datetime.date.fromisoformat(x['date']) for x in data['r']} & {mon + D(n - 7) for n in range(7)}
    check('次の週は同じ月のファイルに足される（印も残る）', 'files' in r and set(s) == want | ph and all(n == 1 for _, n in s.values()), str(r) + str(set(s) ^ want))
    # 直して再提出：確認 → そのまま → 置き換え
    api('import', files=[{'name': 'x', 'text': json.dumps({'app': 'sagyo-nippo', 'v': 1, 'r': [rec(10, mon - D(7), 5, naiyo=['直した内容'])]})}])
    q = dict(**wk(mon - D(7)), keys=[key], print=True)
    r = api('excel', **q)
    check('変わった日は確認を求める', len(r.get('ask', [])) == 1 and sheets()[mon - D(7)][0]['B15'].value != '直した内容', str(r))
    r = api('excel', **q, replace=False)
    check('「そのまま」なら変えない', sheets()[mon - D(7)][0]['B15'].value != '直した内容')
    r = api('excel', **q, replace=True)
    check('置き換えと控え', sheets()[mon - D(7)][0]['B15'].value == '直した内容' and len(list((out / '控え').glob('*.xlsx'))) == 1, str(r))
    check('もう一度作っても確認は出ない', 'files' in api('excel', **q))
    # 同じ人の同じ日が2つ
    api('import', files=[{'name': 'y', 'text': json.dumps({'app': 'sagyo-nippo', 'v': 1, 'r': [rec(77, mon - D(7), 9, naiyo=['もう1つ'])]})}])
    g = next(g for g in api('table', **wk(mon - D(7)))['rows'] if g['key'] == key)['days'][(mon - D(7)).isoformat()]
    api('pick', id='ntest0010')
    g2 = next(g for g in api('table', **wk(mon - D(7)))['rows'] if g['key'] == key)['days'][(mon - D(7)).isoformat()]
    check('重なりが分かり、載せるほうを選べる', g['conflict'] and g['use']['id'] == 'ntest0077' and not g2['conflict'] and g2['use']['id'] == 'ntest0010')
    # Excel で開いたまま
    d60 = mon - D(11)                                                         # 足す日の月のファイル（前の週が月をまたぐ日もある）
    f = next(out.glob(f'作業日報*R{d60.year - 2018}-{d60.month:02}(仮名太郎).xlsx'))
    import ctypes
    k = ctypes.WinDLL('kernel32', use_last_error=True)
    k.CreateFileW.restype = ctypes.c_void_p
    hd = k.CreateFileW(str(f), 0x80000000, 1, None, 3, 0, None)                # Excel と同じく、読み取りだけ許して開く
    key2 = next(g['key'] for g in api('table', **wk(mon - D(14)))['rows'] if g['houkoku'] == '仮名　太郎')
    api('import', files=[{'name': 'z', 'text': json.dumps({'app': 'sagyo-nippo', 'v': 1, 'r': [rec(60, d60, who='仮名　太郎')]})}])
    r = api('excel', **wk(mon - D(14)), keys=[key2], print=False)
    k.CloseHandle(ctypes.c_void_p(hd))
    check('Excel で開いたままなら知らせる', '閉じてから' in r.get('error', ''), str(r))
    check('閉じれば足せる', sum(x['add'] for x in api('excel', **wk(mon - D(14)), keys=[key2], print=False)['files']) == 1)
    # 作業員集計表（その日報の入る20日締めの期間）
    d14 = mon - D(14)
    ym = f'{d14.year}-{d14.month:02}' if d14.day <= 20 else f'{(d14.replace(day=1) + D(32)).year}-{(d14.replace(day=1) + D(32)).month:02}'
    c.js(HELP + f'''await tap('作業員集計表');const at=await wait(()=>document.querySelector('input[type=month]'),'締めの月');at.value='{ym}';at.onchange();
      await has('集計表の名前');await tap('集計表を作る');await has('集計表を作りました')''')
    c.shot(OUT / 'shukei.png')
    sk = list((out / '作業員集計表').glob('*作業員集計表.xlsx'))
    ws = openpyxl.load_workbook(sk[0]).active if sk else None
    check('作業員集計表ができる', ws is not None and any(ws.cell(r, 1).value == '直営合計' for r in range(1, 60)), str(sk))
    c.js(HELP + "await tap('作業員集計表');await has('集計表の名前');await tap('集計表を作り直す');await has('作り直しますか');await tap('作り直す');await has('集計表を作りました')")
    check('作り直すと控えが残る', len(list((out / '作業員集計表' / '控え').glob('*作業員集計表*.xlsx'))) == 1)
    c.js(HELP + "await tap('月の一覧');await has('届いた日です');[...document.querySelectorAll('.month td button')][0].click();await has('天気')")
    c.shot(OUT / 'tsuki.png')
    c.go(URL + 'guide.html')
    c.shot(OUT / 'guide.png', h=1250, w=1280)
    # 購買製品の一覧
    kb = rec(95, mon - D(10), 5)                                 # 同じ日の前の日報より新しく直したもの
    kb['koubai'] = [['見本生コン', '生コンクリート', '18-8-25(20)BB', '10m3', '合格', '見本　一郎']]
    api('import', files=[{'name': 'k', 'text': json.dumps({'app': 'sagyo-nippo', 'v': 1, 'r': [kb]})}])
    c.go(URL)
    c.js(HELP + "await tap('購買製品');await has('1件');await tap('一覧を作る');await has('一覧を作りました')")
    kf = list((out / '購買製品一覧').glob('購買製品一覧_*.xlsx'))
    check('購買製品の一覧ができる', len(kf) == 1 and openpyxl.load_workbook(kf[0])['受入一覧']['D6'].value == '生コンクリート', str(kf))
    # 保存先を変える
    other = OUT / '別の保存先'
    other.mkdir()
    bad = api('set_out', kind='nippo', path=str(OUT / 'ないフォルダー'))
    r = api('set_out', kind='nippo', path=str(other))
    st = api('state')
    check('保存先を変えられる（ないフォルダーは断る）', 'error' in bad and st['out'] == str(other.resolve()) and st['out_shukei'] == str(out / '作業員集計表'), str((bad, st.get('out'))))
    api('excel', **wk(mon - D(7)), keys=[key], print=True)
    check('変えた保存先に Excel ができる', len(list(other.glob('作業日報*.xlsx'))) >= 1 and len(list((other / '印刷用').glob('*.xlsx'))) == 1)
    c.go(URL)
    c.js(HELP + "await tap('週の日報');await has('保存先：');await has('別の保存先');await tap('作業員集計表');await has('会社カレンダー取込');await has('土日と祝日を休み')")
    check('カレンダーでないファイルは断る', 'error' in api('karenda', **{'name': 'a.xls', 'data': 'YWJj'}))
    check('書きかけの一時ファイルが残らない', not list(out.rglob('*.tmp')))
finally:
    if c:
        c.close()
    subprocess.run(['taskkill', '/F', '/T', '/PID', str(p.pid)], capture_output=True)
    srv.shutdown()
print('失敗:', fails or 'なし')
sys.exit(bool(fails))
