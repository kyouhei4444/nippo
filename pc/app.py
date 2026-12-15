# -*- coding: utf-8 -*-
"""作業日報アプリ（パソコン用）。このパソコンの中だけで動くサーバーで、画面はブラウザ。
ふだんは build.py で作った「作業日報アプリ.exe」で使う（Python は不要）。
    python pc/app.py            開発用。起動してブラウザを開く
    python pc/app.py --noopen   小窓もブラウザも出さない
開発に必要なもの: Python 3、openpyxl、segno（2次元バーコード）、pillow（印）"""
import argparse
import ctypes
import datetime
import html
import json
import os
import sys
import threading
import time
import traceback
import urllib.request
import webbrowser
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from pathlib import Path
from urllib.parse import urlsplit

import segno

import core
import base64
import dasu
import karenda
import koubai
import shukei
import hyou

VERSION = '1.0'
TITLE = '作業日報アプリ'
RES = Path(getattr(sys, '_MEIPASS', Path(__file__).resolve().parent))          # 画面と様式（exe では中に入っている）
ICON = next((p for p in (RES / 'icons', RES.parent / 'icons') if p.exists()), RES) / 'icon-192.png'
TYPES = {'.html': 'text/html', '.js': 'text/javascript', '.css': 'text/css', '.png': 'image/png'}
BOOK = OUT = None


def home():
    """登録と日報データ（data）と、作った Excel（出力）を置くフォルダー。
    アプリの隣に data があればそこ。なければ ドキュメント\\作業日報アプリ。"""
    if not getattr(sys, 'frozen', False):
        return Path(__file__).resolve().parent
    here = Path(sys.executable).resolve().parent
    if (here / 'data' / 'db.json').exists():
        return here
    buf = ctypes.create_unicode_buffer(260)
    ctypes.windll.shell32.SHGetFolderPathW(None, 5, None, 0, buf)     # 5 = ドキュメント（OneDrive に移っていても正しい場所）
    return Path(buf.value or Path.home() / 'Documents') / TITLE


def qr_svg(s):
    m = segno.make(s, error='L', mode='byte', micro=False, boost_error=False).matrix
    n = len(m)                                    # 周りに規格の余白4マスを付ける
    d = ''.join(f'M{x + 4} {y + 4}h1v1h-1z' for y in range(n) for x in range(n) if m[y][x])
    return f'<svg viewBox="0 0 {n + 8} {n + 8}" shape-rendering="crispEdges"><rect width="100%" height="100%" fill="#fff"/><path d="{d}"/></svg>'


def sheet_page():
    """登録用紙（A4）。"""
    e = html.escape
    links = BOOK.make_sheets()
    BOOK.save()
    pages = []
    for n, x in enumerate(links, 1):
        many = f'（{len(links)}枚のうち{n}枚目。全部読み取ってください）' if len(links) > 1 else ''
        pages.append(f'''<section><h1>作業日報アプリ　登録用紙</h1>
<p class="s">{e(BOOK.d['kaisha'])}</p><p class="m">{many}</p>
{qr_svg(x)}
<ol><li>スマホのカメラで読み取り、アプリのページを開く。</li>
<li>「ホーム画面に追加」をする。<br>iPhone：右下の「…」→「共有」→「ホーム画面に追加」<br>Android：右上のメニュー →「ホーム画面に追加」</li>
<li>ホーム画面からアプリを開き、「登録用紙を読み取る」と出たら、もう一度この用紙を読み取る。</li>
<li>「作業所を登録する」で、作業所名・番号・作業所長などを入れる（最初だけ）。</li>
<li>毎日、作業所を選んで日報を書き、「本社に提出する」でメールを送る。</li></ol>
<p class="n">会社名・提出先メールアドレス・社員と協力業者の名前が入っています。社外の人が見る場所に貼らないでください。</p></section>''')
    joined = '\n'.join(links)
    return f'''<!DOCTYPE html><html lang="ja"><meta charset="utf-8"><title>作業日報アプリ_登録用紙</title><style>
@page{{size:A4;margin:0}}body{{margin:0;font-family:"BIZ UDPGothic","Yu Gothic",sans-serif}}
section{{width:210mm;height:296mm;box-sizing:border-box;padding:14mm 20mm;break-after:page;margin:auto;overflow:hidden}}section:last-of-type{{break-after:auto}}
h1{{font-size:20pt;margin:0 0 4mm}}.s{{font-size:14pt;line-height:1.6;margin:0}}.m{{font-size:12pt;font-weight:bold;margin:1mm 0 0}}svg{{display:block;width:120mm;margin:3mm auto}}
li{{font-size:12pt;line-height:1.55;margin-bottom:1.5mm}}.n{{font-size:10pt;margin:2mm 0}}
.bar{{background:#eff3f6;padding:16px;text-align:center}}.bar button{{font:inherit;font-weight:bold;padding:10px 20px;margin:0 6px;border:1px solid #1d4f7c;border-radius:6px;background:#fff;color:#1d4f7c;cursor:pointer}}
.bar button.main{{background:#1d4f7c;color:#fff}}textarea{{position:absolute;left:-9999px}}@media print{{.bar{{display:none}}}}</style>
<div class="bar"><button class="main" onclick="print()">印刷する</button><button id="c">リンクをコピー（メールなどで送るとき）</button> <span id="r" role="status"></span></div>
<textarea id="t" readonly tabindex="-1" aria-hidden="true">{e(joined)}</textarea>{''.join(pages)}
<script>document.getElementById('c').onclick=async()=>{{let ok=true;try{{await navigator.clipboard.writeText(document.getElementById('t').value)}}catch(e){{ok=false}}
document.getElementById('r').textContent=ok?'コピーしました':'コピーできませんでした'}}</script></html>'''


def state():
    d = BOOK.d
    return {k: d[k] for k in ('kaisha', 'mail', 'shain', 'gyosha', 'kikai', 'keisoku')} | {
        'haifu': BOOK.haifu_state(), 'out': str(out_dir()), 'out_shukei': str(out_dir('shukei')), 'out_koubai': str(out_dir('koubai')), 'data': str(BOOK.path.parent), 'ver': VERSION, 'recs': len(d['rec'])}


def span(b):
    a, z = core.date(b.get('from')), core.date(b.get('to'))
    if not 0 <= (z - a).days <= 31:
        raise core.Err('期間が正しくありません。')
    return a, z


KINDS = {'nippo': '日報の Excel', 'shukei': '作業員集計表', 'koubai': '購買製品の一覧'}
SUB = {'shukei': shukei.FOLDER, 'koubai': koubai.FOLDER}


def out_dir(kind='nippo'):
    """Excel の保存先。画面で選んだフォルダー。選んでいなければ、出力フォルダー（集計表はその中の「作業員集計表」）。"""
    p = BOOK.d.get('out', {}).get(kind)
    return Path(p) if p else OUT / SUB[kind] if kind in SUB else OUT


def set_out(kind, path):
    if kind not in KINDS:
        raise core.Err('できない操作です。')
    p = Path(str(path or '')).expanduser()
    if not p.is_absolute() or not p.is_dir():
        raise core.Err('そのフォルダーは見つかりません。')
    t = p / '~作業日報アプリ_確認.tmp'
    try:                                          # 書き込めるか確かめる
        t.write_bytes(b'')
        t.unlink()
    except OSError:
        raise core.Err(f'そのフォルダーには保存できません：{p}')
    BOOK.d.setdefault('out', {})[kind] = str(p.resolve())
    return str(p.resolve())


def ask_folder(kind):
    """フォルダーを選ぶ Windows 標準の窓を出す。選ばなければ空。"""
    from ctypes import wintypes
    user32, shell32, ole32 = ctypes.windll.user32, ctypes.windll.shell32, ctypes.windll.ole32
    Callback = ctypes.WINFUNCTYPE(ctypes.c_int, wintypes.HWND, ctypes.c_uint, wintypes.LPARAM, wintypes.LPARAM)

    class Info(ctypes.Structure):                 # BROWSEINFOW
        _fields_ = [('owner', wintypes.HWND), ('root', ctypes.c_void_p), ('name', wintypes.LPWSTR), ('title', wintypes.LPCWSTR),
                    ('flags', ctypes.c_uint), ('fn', Callback), ('param', wintypes.LPARAM), ('image', ctypes.c_int)]
    start = out_dir(kind)
    start = str(start if start.exists() else Path.home())
    user32.SendMessageW.argtypes = (wintypes.HWND, ctypes.c_uint, wintypes.WPARAM, ctypes.c_wchar_p)
    user32.SetWindowPos.argtypes = (wintypes.HWND, wintypes.HWND, ctypes.c_int, ctypes.c_int, ctypes.c_int, ctypes.c_int, ctypes.c_uint)

    def init(hwnd, msg, lp, data):
        if msg == 1:                              # 開いたとき：今の保存先を選び、前に出す
            user32.SendMessageW(hwnd, 0x467, 1, start)
            user32.SetWindowPos(hwnd, wintypes.HWND(-1), 0, 0, 0, 0, 0x3)
            user32.SetForegroundWindow(hwnd)
            ask_folder.hwnd = hwnd
        return 0
    cb = Callback(init)
    name = ctypes.create_unicode_buffer(260)
    info = Info(None, None, ctypes.cast(name, wintypes.LPWSTR), KINDS[kind] + 'の保存先を選んでください。', 0x1 | 0x10 | 0x40, cb, 0, 0)
    ole32.CoInitializeEx(None, 2)
    try:
        shell32.SHBrowseForFolderW.restype = ctypes.c_void_p
        pidl = shell32.SHBrowseForFolderW(ctypes.byref(info))
        if not pidl:
            return ''
        path = ctypes.create_unicode_buffer(1024)
        ok = shell32.SHGetPathFromIDListW(ctypes.c_void_p(pidl), path)
        ole32.CoTaskMemFree(ctypes.c_void_p(pidl))
        return path.value if ok else ''
    finally:
        ole32.CoUninitialize()


def do_open(b):
    """保存先のフォルダー、またはその中のファイルを開く。"""
    kind = b.get('kind') if b.get('kind') in SUB else 'nippo'
    base = out_dir(kind)
    base.mkdir(parents=True, exist_ok=True)
    name = Path(str(b.get('name') or '')).name
    p = base if not name else base / '印刷用' / name if b.get('kind') == 'print' else base / name
    if not p.exists() or (name and p.suffix != '.xlsx'):
        raise core.Err('ファイルが見つかりません。')
    os.startfile(p)


def change(fn):
    """登録を変える操作。途中で失敗したら元に戻す。"""
    before = json.dumps(BOOK.d)
    try:
        r = fn()
        BOOK.save()
        return r
    except Exception:
        BOOK.d = json.loads(before)
        raise


def api(name, b):
    if name == 'pick_out':                        # 窓を出している間も、ほかの操作を止めない
        if b.get('kind') not in KINDS:
            raise core.Err('できない操作です。')
        p = ask_folder(b['kind'])
        if not p:
            return {'r': None}
        name, b = 'set_out', {'kind': b['kind'], 'path': p}
    with BOOK.lock:
        if name == 'set_out':
            return {'r': change(lambda: set_out(b.get('kind'), b.get('path')))}
        if name == 'karenda':
            try:
                data = base64.b64decode(str(b.get('data') or ''), validate=True)
            except ValueError:
                raise core.Err('ファイルを読めませんでした。')
            if not data or len(data) > 10_000_000:
                raise core.Err('ファイルを読めませんでした。')
            return {'r': change(lambda: karenda.store(BOOK, b.get('name') or '', data))}
        if name in ('set_touroku', 'pick', 'del_rec'):
            return {'r': change(lambda: getattr(BOOK, name)(b))}
        if name == 'import':
            return {'r': change(lambda: [BOOK.import_file(f['name'], f['text']) for f in b['files']])}
        if name == 'state':
            return state()
        if name == 'table':
            return {'rows': BOOK.table(*span(b), near=31), 'today': datetime.date.today().isoformat()}
        if name == 'excel':
            return dasu.build(BOOK, *span(b), set(b.get('keys') or []), out_dir(), b.get('print') is True, b.get('replace'))
        if name == 'shukei_info':
            return shukei.info(BOOK, b.get('ym'), out_dir('shukei'))
        if name == 'shukei':
            def run():
                shukei.save_settings(BOOK, b)
                return shukei.build(BOOK, b.get('ym'), out_dir('shukei'), b.get('replace'))
            return {'r': change(run)}
        if name == 'koubai_info':
            return {'sites': koubai.sites(BOOK)}
        if name == 'koubai':
            return koubai.build(BOOK, [str(k) for k in b.get('keys') or []], b.get('from'), b.get('to'), out_dir('koubai'))
        if name == 'open':
            return do_open(b) or {}
    raise core.Err('できない操作です。')


class Handler(BaseHTTPRequestHandler):
    def log_message(self, *a):
        pass

    def reply(self, code, body, ctype='application/json'):
        body = body.encode('utf-8') if isinstance(body, str) else body
        self.send_response(code)
        self.send_header('Content-Type', ctype + '; charset=utf-8')
        self.send_header('Content-Length', str(len(body)))
        self.send_header('Cache-Control', 'no-store')
        self.send_header('X-Frame-Options', 'DENY')
        self.end_headers()
        self.wfile.write(body)

    def local(self):
        """ほかのサイトから呼ばれないよう、宛先がこのパソコン自身のときだけ受ける。"""
        ok = {f'{h}:{self.server.server_port}' for h in ('127.0.0.1', 'localhost')}
        return self.headers.get('Host') in ok and self.headers.get('Sec-Fetch-Site', 'same-origin') in ('same-origin', 'none')

    def do_GET(self):
        if not self.local():
            return self.reply(403, '')
        u = urlsplit(self.path)
        try:
            if u.path == '/ping':
                return self.reply(200, PING)
            if u.path == '/sheet':
                with BOOK.lock:
                    return self.reply(200, sheet_page(), 'text/html')
            name = Path(u.path).name
            f = ICON if u.path == '/icon.png' else RES / 'web' / (name or 'index.html')
            if f.is_file() and f.suffix in TYPES:
                return self.reply(200, f.read_bytes(), TYPES[f.suffix])
            self.reply(404, '')
        except core.Err as e:
            self.reply(400, f'<!DOCTYPE html><meta charset="utf-8"><p>{html.escape(str(e))}</p>', 'text/html')

    def do_POST(self):
        if not self.local() or self.headers.get('X-Nippo') != '1':
            return self.reply(403, '{}')
        try:
            n = int(self.headers.get('Content-Length', 0))
            if n > 50_000_000:
                raise core.Err('ファイルが大きすぎます。何回かに分けて取り込んでください。')
            r = api(self.path.removeprefix('/api/'), json.loads(self.rfile.read(n) or '{}'))
            self.reply(200, json.dumps(r, ensure_ascii=False))
        except core.Err as e:
            self.reply(400, json.dumps({'error': str(e)}, ensure_ascii=False))
        except Exception as e:
            traceback.print_exc()
            self.reply(500, json.dumps({'error': f'処理できませんでした（{type(e).__name__}: {e}）'}, ensure_ascii=False))


PING = f'"sagyo-nippo {VERSION}"'


class Server(ThreadingHTTPServer):
    allow_reuse_address = False                   # Windows では True だと二重に起動できてしまう
    daemon_threads = True


def ping(url):
    """この番号で動いているアプリの返事。なければ空。"""
    try:                                          # 会社のプロキシ設定があっても直接つなぐ
        o = urllib.request.build_opener(urllib.request.ProxyHandler({}))
        return o.open(url + 'ping', timeout=1).read(100).decode('utf-8', 'replace')
    except OSError:
        return ''


def stop(text):
    """始められない理由を出して終わる。"""
    if not getattr(sys, 'frozen', False):
        sys.exit(text)
    if '--noopen' not in sys.argv:
        ctypes.windll.user32.MessageBoxW(None, text, TITLE, 0x30)
    sys.exit(1)


def window(url):
    """動いていることを示し、終了できる小窓（Windows 標準のダイアログ）。閉じるとアプリが終わる。"""
    P, I, W = ctypes.c_void_p, ctypes.c_int, ctypes.c_wchar_p
    OPEN, CLICKED = 100, 2

    class Button(ctypes.Structure):
        _pack_, _layout_, _fields_ = 1, 'ms', [('id', I), ('text', W)]

    Callback = ctypes.WINFUNCTYPE(ctypes.c_long, P, ctypes.c_uint, P, P, P)

    class Config(ctypes.Structure):               # TASKDIALOGCONFIG
        _pack_, _layout_ = 1, 'ms'
        _fields_ = [('size', ctypes.c_uint), ('parent', P), ('inst', P), ('flags', I), ('common', I), ('title', W), ('icon', P),
                    ('head', W), ('body', W), ('nbtn', ctypes.c_uint), ('btn', ctypes.POINTER(Button)), ('default', I),
                    ('nradio', ctypes.c_uint), ('radio', P), ('defradio', I), ('verify', W), ('expand', W), ('expon', W), ('expoff', W),
                    ('footicon', P), ('foot', W), ('cb', Callback), ('data', P), ('width', ctypes.c_uint)]

    def clicked(hwnd, msg, wp, lp, data):
        if msg == CLICKED and wp == OPEN:
            webbrowser.open(url)
            return 1                              # 小窓は開いたままにする
        return 0

    cb = Callback(clicked)
    btn = (Button * 2)(Button(OPEN, '画面を開く'), Button(2, '終了する'))
    c = Config(flags=0x8 | 0x8000, title=TITLE, icon=0xFFFD, head='作業日報アプリが動いています',     # 閉じるボタンを付ける｜最小化できる
               body='操作はブラウザの画面で行います。\nこの小窓を閉じると、アプリが終了します。', nbtn=2, btn=btn, default=OPEN, cb=cb)
    c.size = ctypes.sizeof(c)
    try:
        ctypes.windll.shcore.SetProcessDpiAwareness(1)
    except (AttributeError, OSError):
        pass
    webbrowser.open(url)
    if ctypes.windll.comctl32.TaskDialogIndirect(ctypes.byref(c), None, None, None) != 0:
        raise OSError('小窓を出せません')


def main():
    global BOOK, OUT
    a = argparse.ArgumentParser()
    a.add_argument('--noopen', action='store_true')
    a.add_argument('--port', type=int, default=8792)
    a.add_argument('--data', default=str(home() / 'data'))
    a.add_argument('--out', default=str(home() / '出力'))
    a = a.parse_args()
    url = f'http://127.0.0.1:{a.port}/'
    srv = None
    main.mutex = ctypes.windll.kernel32.CreateMutexW(None, False, 'SagyoNippoApp')     # インストーラーが「動作中」を知るための目印
    for _ in range(5):
        try:
            srv = Server(('127.0.0.1', a.port), Handler)
            break
        except OSError:
            now = ping(url)
        if now == PING:                           # もう起動していれば、画面を開くだけ
            if not a.noopen:
                webbrowser.open(url)
            return
        if now.startswith('"sagyo-nippo'):        # 同じデータを2つの版で書き換えないように
            stop('前の版の作業日報アプリが動いています。\n前の版の黒い画面（または小窓）を閉じてから、もう一度開いてください。')
        time.sleep(0.5)
    if not srv:
        stop(f'ほかのアプリが同じ番号（{a.port}）を使っているため、始められません。\nパソコンを再起動してから、もう一度開いてください。')
    if not hyou.YOUSHIKI.exists():
        stop('日報の様式 youshiki/nippo.xlsx がありません。make_youshiki.py で作ってください。')
    try:
        BOOK, OUT = core.Book(a.data), Path(a.out)
    except (OSError, ValueError) as e:
        stop(f'登録データを読み込めませんでした。\n{a.data}\n（{e}）\n同じ場所の backup フォルダーに、日ごとの控えがあります。')
    if a.noopen:
        return srv.serve_forever()
    threading.Thread(target=srv.serve_forever, daemon=True).start()
    if getattr(sys, 'frozen', False):
        window(url)
    else:                                         # 開発用（python app.py）は黒い画面で動かす
        webbrowser.open(url)
        input(f'{TITLE}　{url}\nEnter キーで終了します。')
    with BOOK.lock:                               # 保存の途中で終わらないように
        srv.server_close()


if __name__ == '__main__':
    main()
