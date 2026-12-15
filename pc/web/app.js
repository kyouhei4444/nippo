'use strict';
const $ = id => document.getElementById(id);
let S;                            // サーバーの登録内容
let tab = 'torikomi', results = [];

const clean = kids => kids.flat(3).filter(x => x != null && x !== false && x !== '');
function h(tag, at = {}, ...kids) {
  const e = document.createElement(tag);
  for (const [k, v] of Object.entries(at)) {
    if (k.startsWith('on')) e[k] = v;
    else if (v === true) e.setAttribute(k, '');
    else if (v !== false && v != null) e.setAttribute(k, v);
  }
  e.append(...clean(kids));
  return e;
}
const add = (...kids) => $('view').append(...clean(kids));
const btn = (text, onclick, cls = '') => h('button', { type: 'button', class: 'b ' + cls, onclick }, text);
function msg(text, bad) { $('msg').hidden = !text; $('msg').textContent = text || ''; $('msg').className = bad ? 'bad' : ''; }
async function api(name, body = {}) {
  let r;
  try { r = await fetch('/api/' + name, { method: 'POST', headers: { 'X-Nippo': '1' }, body: JSON.stringify(body) }); }
  catch (e) { throw new Error('アプリが終了しています。もう一度「作業日報アプリ」を開いてください。'); }
  const j = await r.json();
  if (!r.ok) throw new Error(j.error || '処理できませんでした。');
  return j;
}
// 確認などの小窓。buttons は [文字, 押したときの処理, 見た目]
function dialog(title, parts, buttons) {
  const d = $('dlg'), err = h('p', { class: 'ng', role: 'alert' });
  d.replaceChildren(h('h2', {}, title), ...clean(parts), err, h('div', { class: 'bar' },
    buttons.map(([t, fn, cls]) => btn(t, async () => {
      try { await fn(); } catch (e) { err.textContent = e.message; return; }
      d.close();
    }, cls)), btn('閉じる', () => d.close())));
  if (!d.open) d.showModal();
}

/* ---- 日付 ---- */
const iso = d => d.getFullYear() + '-' + String(d.getMonth() + 1).padStart(2, '0') + '-' + String(d.getDate()).padStart(2, '0');
const day = s => { const [y, m, d] = s.split('-').map(Number); return new Date(y, m - 1, d); };
const plus = (s, n) => { const d = day(s); d.setDate(d.getDate() + n); return iso(d); };
const monday = s => plus(s, -((day(s).getDay() + 6) % 7));
const YOUBI = '日月火水木金土';
const jp = s => Number(s.slice(5, 7)) + '月' + Number(s.slice(8)) + '日（' + YOUBI[day(s).getDay()] + '）';
const today = iso(new Date());
const cur = { week: plus(monday(today), -7), ym: today.slice(0, 7) };     // 週は、まず前の週を出す

/* ---- 日報の取り込み ---- */
function torikomi() {
  const out = h('div', { id: 'result' }), pick = h('input', { type: 'file', multiple: true, accept: '.txt', hidden: true });
  const show = () => out.replaceChildren(...results.map(r => h('div', {},
    h('h3', {}, r.name),
    r.days.length > 0 && h('table', {}, h('tr', {}, ['日付', '作業所', '報告者', ''].map(x => h('th', {}, x))),
      r.days.map(x => h('tr', {}, h('td', {}, jp(x.date)), h('td', {}, x.name), h('td', {}, x.houkoku), h('td', {}, x.upd ? '直した日報に置き換え' : '新しい日報')))),
    r.same > 0 && h('p', { class: 'sub' }, '取り込み済みの日報が' + r.same + '件ありました（二重にはなりません）。'),
    r.ng.map(x => h('p', { class: 'ng' }, x)))));
  const load = async files => {
    const list = [...files];
    if (!list.length) return;
    try {
      const r = await api('import', { files: await Promise.all(list.map(async f => ({ name: f.name, text: await f.text() }))) });
      results = r.r;
      show();
      const n = results.reduce((a, x) => a + x.new + x.upd, 0), bad = results.filter(x => x.ng.length).length;
      msg(n + '件の日報を取り込みました。' + (bad ? '取り込めなかったものが' + bad + 'ファイルにあります。' : ''), bad > 0);
    } catch (e) { msg(e.message, true); }
    pick.value = '';
  };
  pick.onchange = () => load(pick.files);
  const drop = h('div', { id: 'drop' }, h('p', {}, '「日報データ_○○.txt」をここに入れてください（複数まとめて可）'), btn('ファイルを選ぶ', () => pick.click(), 'main'), pick);
  drop.ondragover = e => { e.preventDefault(); drop.className = 'on'; };
  drop.ondragleave = () => { drop.className = ''; };
  drop.ondrop = e => { e.preventDefault(); drop.className = ''; load(e.dataTransfer.files); };
  add(h('h2', {}, '日報の取り込み'), h('p', {}, 'メールの添付ファイルをパソコンに保存してから、取り込みます。'), drop, out,
    h('div', { class: 'bar' }, btn('週の日報を見る', () => { tab = 'shu'; msg(''); paint(); })));
  show();
}

/* ---- 日報の中身 ---- */
function detail(date, g) {
  const x = g.days[date], list = a => a.filter(Boolean).join('、');
  const one = r => [
    x.all.length > 1 && h('h3', {}, new Date(r.updated).toLocaleString('ja-JP') + ' に保存', r.id === x.use.id && h('span', { class: 'sub' }, '（Excel に載せる）')),
    h('table', {}, [
      ['天気', r.tenki], ['作業者', list(r.sagyosha.map(([n, k]) => n + '（' + ({ 1: '1日', 0.5: '半日' }[k] || k) + '）'))], ['内容', r.naiyo.join('\n')],
      ['請負', list(r.ukeoi.map(([n, k]) => n + ' ' + k + '人'))], ['常用', list(r.jouyou.map(([n, k]) => n + ' ' + k + '人'))],
      ['使用機械', list(r.kikai.map(([n, c, q, w]) => n + ' ' + c + ' ' + q + '台' + (w ? '（' + w + '）' : '')))], ['使用資材', list(r.shizai.map(a => a.join(' ')))],
      ['安全管理', list(r.anzen.map(a => a[0] + '（' + a[2] + '）'))],
      ['検査・点検', list([r.kotei.length && '工程内検査 ' + r.kotei.length + '件', r.koubai.length && '購買製品受入検査 ' + r.koubai.length + '件', r.keisoku.length && '計測器使用前点検 ' + r.keisoku.length + '件'])],
      ['その他報告', r.sonota.join('\n')], ['外部対応', r.gaibu.text.join('\n')], ['発生事象', r.jisho.text.join('\n')]
    ].filter(a => a[1]).map(([k, v]) => h('tr', {}, h('th', { style: 'white-space:nowrap' }, k), h('td', { style: 'white-space:pre-wrap' }, v)))),
    h('div', { class: 'bar' },
      x.all.length > 1 && (r.id !== x.use.id || x.conflict) && btn('この日報を Excel に載せる', () => act('pick', r.id, 'Excel に載せる日報を選びました。')),
      btn('この日報を削除', () => dialog('確認', [h('p', {}, jp(date) + '　' + g.name + '　' + g.houkoku + 'の日報を、このパソコンから削除しますか？ 作った Excel は変わりません。同じファイルを取り込み直すと元に戻ります。')],
        [['削除', () => act('del_rec', r.id, '削除しました。'), 'del']]), 'del'))];
  const act = async (name, id, done) => { await api(name, { id }); $('dlg').close(); await draw(); msg(done); };
  dialog(jp(date) + '　' + g.name + '　' + g.houkoku, x.all.map(one), []);
}
const cell = (date, g, mark) => {
  const x = g.days[date];
  return x ? h('button', { type: 'button', class: x.conflict && 'c', 'aria-label': jp(date) + ' ' + g.houkoku + ' 提出済み', onclick: () => detail(date, g) }, mark) : '';
};
const holi = s => ({ 0: 'sun', 6: 'sat' })[day(s).getDay()];
const conflicts = rows => rows.some(g => Object.values(g.days).some(x => x.conflict)) &&
  h('p', { class: 'ng' }, 'オレンジの枠の日は、同じ人の日報が2つ以上あります。日を押して、Excel に載せるほうを選んでください。選ぶまでは新しいほうを載せます。');

/* ---- 保存先 ---- */
// 「保存先：○○　[変更]」。変更を押すと、フォルダーを選ぶ窓がパソコンに出る
function saki(kind) {
  const now = () => kind === 'nippo' ? S.out : S['out_' + kind], path = h('span', { class: 'path' }, now());
  return h('p', { class: 'saki' }, '保存先：', path, ' ', btn('変更', async () => {
    msg('フォルダーを選ぶ窓を出しました。見当たらないときは、ほかの窓の後ろを見てください。');
    try {
      const r = await api('pick_out', { kind });
      if (!r.r) { msg(''); return; }
      S = await api('state');
      path.textContent = now();
      msg('保存先を変えました。');
    } catch (e) { msg(e.message, true); }
  }));
}

/* ---- Excel を作る ---- */
async function excel(body, box, replace = null) {
  msg('Excel を作っています…');
  let r;
  try { r = await api('excel', { ...body, replace }); } catch (e) { msg(e.message, true); return; }
  if (r.ask) {
    msg('');
    dialog('置き換えの確認', [h('p', {}, '月のファイルにもうある日で、日報の内容が変わったものがあります。月のファイルを新しい内容に置き換えますか？'),
      h('ul', {}, r.ask.map(x => h('li', {}, x))),
      h('p', { class: 'sub' }, '置き換える前のファイルは「控え」フォルダーに残ります。Excel で直接直した内容は、置き換えると消えます。')],
    [['置き換える', () => excel(body, box, true), 'main'], ['そのままにして、新しい日だけ足す', () => excel(body, box, false)]]);
    return;
  }
  const open = f => btn('開く', async () => { try { await api('open', f); } catch (e) { msg(e.message, true); } }, f.kind === 'print' ? 'main' : '');
  const rows = k => r.files.filter(f => f.kind === k).map(f => h('tr', {}, h('td', {}, f.name),
    h('td', {}, k === 'print' ? f.add + '日分' : [f.add && f.add + '日分を追加', f.rep && f.rep + '日分を置き換え', f.keep && f.keep + '日分は変更あり（そのまま）'].filter(Boolean).join('、') || '変わりなし'),
    h('td', {}, open(f))));
  const p = rows('print');
  box.replaceChildren(...clean([p.length > 0 && [h('h3', {}, '印刷用のファイル'), h('p', { class: 'sub' }, '開いてそのまま印刷すると、この週の日報が全部出ます。'), h('table', {}, p)],
    h('h3', {}, '月のファイル（保存用）'), h('table', {}, rows('month')),
    h('div', { class: 'bar' }, btn('保存したフォルダーを開く', () => api('open').catch(e => msg(e.message, true))))]));
  msg('Excel を作りました。');
  box.scrollIntoView({ block: 'nearest' });
}

/* ---- 週の日報 ---- */
async function shu() {
  const from = cur.week, to = plus(from, 6), days = [...Array(7)].map((_, n) => plus(from, n));
  const { rows } = await api('table', { from, to }), box = h('div', {}), sel = new Set(rows.filter(g => Object.keys(g.days).length).map(g => g.key));
  const move = n => () => { cur.week = plus(from, n); msg(''); paint(); };
  const at = h('input', { type: 'date', 'aria-label': '週を日付で選ぶ', onchange: () => { if (at.value) { cur.week = monday(at.value); msg(''); paint(); } } });
  at.value = from;
  const make = btn('この週の Excel を作る', () => excel({ from, to, keys: [...sel], print: true }, box), 'main');
  make.disabled = !sel.size;
  $('view').replaceChildren();
  add(h('h2', {}, '週の日報　' + jp(from) + '〜' + jp(to)),
    h('div', { class: 'bar' }, btn('‹ 前の週', move(-7)), btn('次の週 ›', move(7)), at),
    !rows.length ? h('p', {}, 'この週の日報はまだありません。') : [conflicts(rows),
      h('table', { class: 'week' }, h('tr', {}, h('th', {}, '作る'), h('th', { class: 'name' }, '作業所'), h('th', {}, '報告者'), days.map(d => h('th', { class: holi(d) }, Number(d.slice(8)) + '（' + YOUBI[day(d).getDay()] + '）'))),
        rows.map(g => {
          const has = Object.keys(g.days).length > 0;
          const c = h('input', { type: 'checkbox', disabled: !has, 'aria-label': g.name + ' ' + g.houkoku, onchange: () => { if (c.checked) sel.add(g.key); else sel.delete(g.key); make.disabled = !sel.size; } });
          c.checked = has;
          return h('tr', {}, h('td', {}, c), h('td', { class: 'name' }, g.name, g.no && h('span', { class: 'sub' }, '　' + g.no)), h('td', {}, g.houkoku), days.map(d => h('td', { class: holi(d) }, cell(d, g, '提出'))));
        })),
      h('p', { class: 'sub' }, '空いている日は、日報が届いていません。「提出」を押すと中身を見られます。この1か月に日報のある人は、この週に1件もなくても出ます。'),
      saki('nippo'), h('div', { class: 'bar' }, make)], box);
}

/* ---- 月の一覧 ---- */
async function tsuki() {
  const ym = cur.ym, last = new Date(Number(ym.slice(0, 4)), Number(ym.slice(5)), 0).getDate(), from = ym + '-01', to = ym + '-' + last;
  const days = [...Array(last)].map((_, n) => plus(from, n)), { rows } = await api('table', { from, to }), box = h('div', {});
  const at = h('input', { type: 'month', 'aria-label': '月', onchange: () => { if (at.value) { cur.ym = at.value; msg(''); paint(); } } });
  at.value = ym;
  const live = rows.filter(g => Object.keys(g.days).length);
  $('view').replaceChildren();
  add(h('h2', {}, '月の一覧'), h('div', { class: 'bar' }, at),
    !rows.length ? h('p', {}, 'この月の日報はまだありません。') : [conflicts(rows),
      h('div', { class: 'wide' }, h('table', { class: 'month' }, h('tr', {}, h('th', { class: 'name' }, '作業所・報告者'), days.map(d => h('th', { class: holi(d) }, Number(d.slice(8)), h('br'), YOUBI[day(d).getDay()]))),
        rows.map(g => h('tr', {}, h('td', { class: 'name' }, g.name, h('br'), h('b', {}, g.houkoku)), days.map(d => h('td', { class: holi(d) }, cell(d, g, '●'))))))),
      h('p', { class: 'sub' }, '●は日報の届いた日です。押すと中身を見られます。'),
      live.length > 0 && saki('nippo'), live.length > 0 && h('div', { class: 'bar' }, btn('この月のファイルを全部そろえる', () => excel({ from, to, keys: live.map(g => g.key), print: false }, box)),
        h('span', { class: 'sub' }, '取り込み済みの日報のうち、まだ月のファイルに入っていない日を足します。'))], box);
}

/* ---- 登録と配布 ---- */
function touroku() {
  const box = (id, label, note, v) => {
    const t = h('textarea', { id, spellcheck: 'false' });
    t.value = v;
    return h('label', { class: 'f' }, label, h('span', { class: 'sub' }, '　' + note), t);
  };
  const one = (id, label, v, at) => { const e = h('input', { id, ...at }); e.value = v; return h('label', { class: 'f' }, label, e); };
  const state = h('p', {}), tell = () => {
    state.textContent = { none: '登録用紙はまだ作っていません。', ok: '今の登録用紙は最新です。', old: '登録を変えたので、登録用紙を作り直して配ってください。' }[S.haifu];
    state.className = S.haifu === 'old' ? 'ng' : '';
  };
  tell();
  add(h('h2', {}, '登録'), h('div', { class: 'cols' }, one('kaisha', '会社名', S.kaisha, { maxlength: 60 }), one('mail', '日報を受け取るメールアドレス', S.mail, { type: 'email', maxlength: 100 })),
    h('p', { class: 'sub' }, '下の欄は、1行に1つずつ入れます。Excel の列をコピーして貼り付けられます。'),
    h('div', { class: 'cols' }, box('shain', '社員名簿', '名字と名前の間を空ける', S.shain.join('\n')), box('gyosha', '協力業者', '', S.gyosha.join('\n')),
      box('kikai', '重機の種類', '標準の27種類にないものだけ', S.kikai.join('\n')), box('keisoku', '計測器', '例：レベル 00-701', S.keisoku.map(x => x.join(' ')).join('\n'))),
    h('div', { class: 'bar' }, btn('保存', async () => {
      const b = Object.fromEntries(['kaisha', 'mail', 'shain', 'gyosha', 'kikai', 'keisoku'].map(k => [k, $(k).value]));
      try { await api('set_touroku', b); await draw(); msg('保存しました。'); } catch (e) { msg(e.message, true); }
    }, 'main')),
    h('h2', {}, '登録用紙の配布'), state,
    h('div', { class: 'bar' }, btn('登録用紙を開く', () => { window.open('/sheet', '_blank'); setTimeout(() => api('state').then(s => { S.haifu = s.haifu; tell(); }, () => {}), 1500); }, S.mail ? 'main' : ''),
      h('span', { class: 'sub' }, '保存した内容で作ります。日報を書く人全員に、同じ用紙を渡します。')),
    h('h2', {}, 'データの保存場所'), h('p', {}, '登録と日報データ：' + S.data, h('br'), '日報の Excel：' + S.out, h('br'), '作業員集計表：' + S.out_shukei, h('br'), '購買製品の一覧：' + S.out_koubai),
    h('p', { class: 'sub' }, 'パソコンを替えるときは、これらのフォルダーを写してください。　版：' + S.ver));
}

/* ---- 作業員集計表（20日締め） ---- */
const shime0 = () => { const d = new Date(); if (d.getDate() <= 20) d.setDate(0); return iso(d).slice(0, 7); };   // 締めの済んだ、いちばん新しい月
async function shukei() {
  cur.shime = cur.shime || shime0();
  const ym = cur.shime, I = await api('shukei_info', { ym }), box = h('div', {});
  const move = n => () => { const d = day(ym + '-01'); d.setMonth(d.getMonth() + n); cur.shime = iso(d).slice(0, 7); msg(''); paint(); };
  const at = h('input', { type: 'month', 'aria-label': '締めの月', onchange: () => { if (at.value) { cur.shime = at.value; msg(''); paint(); } } });
  at.value = ym;
  $('view').replaceChildren();
  add(h('h2', {}, '作業員集計表（20日締め）'),
    h('div', { class: 'bar' }, btn('‹ 前の月', move(-1)), btn('次の月 ›', move(1)), at, h('b', {}, jp(I.from) + '〜' + jp(I.to))),
    I.to >= today && h('p', { class: 'ng' }, 'まだ締め日前です。今までに取り込んだ日報の分だけで作ります。'), karendaBox(I));
  if (!I.sites.length) { add(h('p', {}, 'この期間の日報はまだありません。')); return; }
  const sites = I.sites.map(x => ({ ...x })), gyosha = I.gyosha.map(x => ({ ...x }));
  const paintSel = (sel, x) => { sel.style.background = '#' + x.color; };
  add(h('p', {}, '社員は日報の「当社作業者」、下請と警備員は「協力業者」の人数から数えます。社員 ' + I.shain + '人、業者 ' + I.gyosha.length + '社。'),
    h('h3', {}, '現場（右の欄の名前と色）'),
    h('table', {}, h('tr', {}, ['作業所', '集計表の名前', '色', 'その他に入れる'].map(x => h('th', {}, x))),
      sites.map((x, n) => {
        const name = h('input', { value: x.label, maxlength: 20, 'aria-label': x.name + ' 集計表の名前', oninput: () => { x.label = name.value; } });
        const sel = h('select', { 'aria-label': x.name + ' 色', onchange: () => { x.color = sel.value; paintSel(sel, x); } },
          I.palette.map(c => h('option', { value: c, style: 'background:#' + c, selected: c === x.color }, '　　　　')));
        paintSel(sel, x);
        const so = h('input', { type: 'checkbox', 'aria-label': x.name + ' その他に入れる', onchange: () => { x.sonota = so.checked; } });
        so.checked = x.sonota;
        return h('tr', {}, h('td', {}, x.name), h('td', {}, name), h('td', {}, sel), h('td', { style: 'text-align:center' }, so));
      })),
    h('p', { class: 'sub' }, '会社での作業など、現場別に分けないものは「その他に入れる」にします。名前と色は次の月も引き継ぎます。'),
    h('h3', {}, '協力業者'),
    !gyosha.length ? h('p', {}, 'この期間の日報に、協力業者は載っていません。') :
      h('table', {}, h('tr', {}, ['業者名', '現場', '警備員'].map(x => h('th', {}, x))),
        gyosha.map(x => {
          const k = h('input', { type: 'checkbox', 'aria-label': x.name + ' 警備員', onchange: () => { x.keibi = k.checked; } });
          k.checked = x.keibi;
          return h('tr', {}, h('td', {}, x.name), h('td', {}, x.sites.join('、')), h('td', { style: 'text-align:center' }, k));
        })),
    gyosha.length > 0 && h('p', { class: 'sub' }, '警備員に印を付けた業者は、下の「警備員」の欄に入ります。名前に「警備」とある業者には、初めから印が付いています。'),
    I.notes.length > 0 && [h('h3', {}, '確かめてほしいこと'), h('ul', { class: 'ng' }, I.notes.map(x => h('li', {}, x)))]);
  const make = async replace => {
    msg('集計表を作っています…');
    let r;
    try { r = await api('shukei', { ym, sites, gyosha, replace }); } catch (e) { msg(e.message, true); return; }
    if (r.r.ask) {
      msg('');
      dialog('置き換えの確認', [h('p', {}, r.r.ask + ' はもうあります。新しい内容で作り直しますか？'),
        h('p', { class: 'sub' }, '前のファイルは「控え」フォルダーに残ります。Excel で直接書き込んだ内容（休など）は、作り直すと消えます。')],
      [['作り直す', () => make(true), 'main']]);
      return;
    }
    box.replaceChildren(h('h3', {}, '作った集計表'), h('table', {}, h('tr', {}, h('td', {}, r.r.file),
      h('td', {}, btn('開く', () => api('open', { kind: 'shukei', name: r.r.file }).catch(e => msg(e.message, true)), 'main')))));
    msg('集計表を作りました。');
    box.scrollIntoView({ block: 'nearest' });
  };
  add(saki('shukei'), h('div', { class: 'bar' }, btn(I.exists ? '集計表を作り直す' : '集計表を作る', () => make(null), 'main'),
    I.exists && h('span', { class: 'sub' }, I.file + ' はもうあります。')), box);
}

/* ---- 購買製品の一覧 ---- */
async function koubaiTab() {
  const { sites } = await api('koubai_info'), box = h('div', {});
  $('view').replaceChildren();
  add(h('h2', {}, '購買製品の一覧'), h('p', {}, '日報の「購買製品受入検査記録」から、現場ごとの一覧を作ります。受入日の順の一覧と、製品ごとのまとめの2枚です。'));
  if (!sites.length) { add(h('p', {}, '購買製品受入検査記録のある日報は、まだありません。')); return; }
  const sel = new Set(sites.map(g => g.key));
  const make = btn('一覧を作る', async () => {
    msg('一覧を作っています…');
    let r;
    try { r = await api('koubai', { keys: [...sel], from: from.value, to: to.value }); } catch (e) { msg(e.message, true); return; }
    box.replaceChildren(h('h3', {}, '作った一覧'), h('table', {}, r.files.map(f => h('tr', {}, h('td', {}, f.site),
      h('td', {}, f.n ? f.name : 'この期間の記録はありません'), h('td', {}, f.n ? f.n + '件' : ''),
      h('td', {}, f.n > 0 && btn('開く', () => api('open', { kind: 'koubai', name: f.name }).catch(e => msg(e.message, true)), 'main'))))));
    msg('一覧を作りました。');
    box.scrollIntoView({ block: 'nearest' });
  }, 'main');
  const from = h('input', { type: 'date', 'aria-label': '期間の始め' }), to = h('input', { type: 'date', 'aria-label': '期間の終わり' });
  add(h('table', {}, h('tr', {}, ['作る', '作業所', '記録', '期間'].map(x => h('th', {}, x))),
    sites.map(g => {
      const c = h('input', { type: 'checkbox', checked: true, 'aria-label': g.name, onchange: () => { if (c.checked) sel.add(g.key); else sel.delete(g.key); make.disabled = !sel.size; } });
      return h('tr', {}, h('td', { style: 'text-align:center' }, c), h('td', {}, g.name, g.no && h('span', { class: 'sub' }, '　' + g.no)),
        h('td', {}, g.n + '件'), h('td', {}, jp(g.first) + '〜' + jp(g.last)));
    })),
    h('p', {}, '期間：', from, ' 〜 ', to, h('span', { class: 'sub' }, '　空けておくと、全部の期間で作ります。')),
    saki('koubai'), h('div', { class: 'bar' }, make), box);
}

/* ---- 会社カレンダー ---- */
// 休みの日（灰色の列と規定出勤日数）は会社カレンダーで決める。年度ごとに取り込む
function karendaBox(I) {
  const pick = h('input', { type: 'file', accept: '.xls,.xlsx', hidden: true });
  pick.onchange = async () => {
    const f = pick.files[0];
    pick.value = '';
    if (!f) return;
    try {
      const b = new Uint8Array(await f.arrayBuffer());
      let s = '';
      for (let i = 0; i < b.length; i += 0x8000) s += String.fromCharCode(...b.subarray(i, i + 0x8000));
      const r = (await api('karenda', { name: f.name, data: btoa(s) })).r;
      await paint();
      msg('令和' + (r.fy - 2018) + '年度の会社カレンダーを取り込みました（休日 ' + r.yasumi + '日）。' + r.notes.join(' '), r.notes.length > 0);
    } catch (e) { msg(e.message, true); }
  };
  const fy = x => '令和' + (x.fy - 2018) + '年度（' + x.from.slice(0, 7).replace('-', '/') + '〜' + x.to.slice(0, 7).replace('-', '/') + '）';
  return h('div', { class: 'cal' },
    h('p', {}, '会社カレンダー：', I.karenda.length ? I.karenda.map(fy).join('、') : 'まだ取り込んでいません', '　',
      btn('会社カレンダー取込', () => pick.click()), pick),
    !I.covered && h('p', { class: 'ng' }, 'この期間の会社カレンダーがないので、土日と祝日を休みとして数えます。新しい年度のカレンダーを取り込んでください。'));
}

/* ---- 全体 ---- */
const TABS = { torikomi: ['日報の取り込み', torikomi], shu: ['週の日報', shu], tsuki: ['月の一覧', tsuki], shukei: ['作業員集計表', shukei], koubai: ['購買製品', koubaiTab], touroku: ['登録と配布', touroku] };
async function paint() {
  $('tabs').replaceChildren(...Object.entries(TABS).map(([k, [name]]) =>
    h('button', { type: 'button', 'aria-current': k === tab && 'page', onclick: () => { tab = k; msg(''); paint(); } }, name)));
  $('view').replaceChildren();
  try { await TABS[tab][1](); } catch (e) { msg(e.message, true); }
}
async function draw() { S = await api('state'); await paint(); }
draw().then(() => { if (!S.mail) { tab = 'touroku'; paint(); } window.ready = true; }, e => msg(e.message, true));
