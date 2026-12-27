'use strict';
const $ = id => document.getElementById(id);
const standalone = matchMedia('(display-mode: standalone)').matches || navigator.standalone === true;
const iPhone = /iPhone|iPad/.test(navigator.userAgent);
const FULL = '保存できませんでした。スマホの空き容量を確かめてください。';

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
function msg(text, bad) {
  $('msg').hidden = !text;
  $('msg').textContent = text || '';
  $('msg').className = bad ? 'bad' : '';
}
function ask(text, yes, no = 'やめる', cls = 'main') {
  return new Promise(ok => {
    const d = $('dlg');
    d.returnValue = '';
    d.replaceChildren(h('p', {}, text), btn(yes, () => d.close('y'), cls), btn(no, () => d.close('n')));
    d.onclose = () => ok(d.returnValue === 'y');
    d.showModal();
  });
}
const go = path => { location.hash = path; };
const reg = () => Store.regs[0];
const siteOf = i => Store.sites.find(s => s.i === i);
const recsOf = s => Store.recs.filter(r => r.sagyosho.i === s.i);
const unsent = recs => recs.filter(r => !r.sent).length;
const copyOf = o => JSON.parse(JSON.stringify(o));

/* ---- 入力欄の部品 ---- */
// ドロップダウン。一覧から外れた前の値も残す
function select(id, list, value, onpick, first = '選んでください') {
  const e = h('select', { id }, h('option', { value: '' }, first), [...new Set([...list, value || ''])].filter(Boolean).map(x => h('option', { value: x }, x)));
  e.value = value || '';
  e.onchange = () => onpick(e.value);
  return e;
}
function input(id, value, oninput, at = {}) {
  const e = h('input', { id, maxlength: 60, autocomplete: 'off', ...at });
  e.value = value ?? '';
  e.oninput = () => oninput(e.value);
  return e;
}
// 候補から選ぶことも、手で入れることもできる欄
function combo(id, list, value, oninput) {
  return [input(id, value, oninput, { list: id + '-l' }),
    h('datalist', { id: id + '-l' }, [...new Set(list)].filter(Boolean).map(x => h('option', { value: x })))];
}
const labeled = (id, label, ...e) => h('div', {}, h('label', { for: id }, label), e);

/* ---- 画面の切り替え ---- */
let leave = null, notice = null, onMeibo = null;      // onMeibo：名簿に人を足したとき、開いている画面が呼んでほしい処理
async function route() {
  if (location.hash.startsWith('#s=')) {
    const url = location.href;
    history.replaceState(null, '', location.pathname + '#/');      // 登録内容を URL に残さない
    await register(url);
  }
  if (leave) { leave(); leave = null; }
  onMeibo = null;
  if ($('dlg').open) $('dlg').close('n');
  const [, name = '', ...a] = location.hash.split('/').map(decodeURIComponent);
  const page = { '': home, scan, site, info, report, history: hist, send, meibo }[name] || home;
  $('view').replaceChildren();
  $('title').textContent = '作業日報アプリ';
  $('back').hidden = !name;
  msg(...(notice || ['']));
  notice = null;
  page(...a);
  scrollTo(0, 0);
}
$('back').onclick = () => {
  const [, name, s] = location.hash.split('/');
  go(['report', 'history', 'info'].includes(name) && siteOf(s) ? '/site/' + s : '/');
};

/* ---- ホーム ---- */
function home() {
  if (!reg()) {
    add(h('h2', {}, '最初に、登録用紙を読み取ります'),
      h('p', {}, '本社から配られた登録用紙の2次元バーコードを読み取ると、社員名簿などが入ります。'),
      btn('登録用紙を読み取る', () => go('/scan'), 'main'));
  } else {
    const r = reg(), last = Store.get('last'), live = Store.sites.filter(s => !s.end), end = Store.sites.filter(s => s.end);
    if (r.got < r.total) add(h('p', { class: 'ng' }, '登録用紙があと' + (r.total - r.got) + '枚あります。下の「登録用紙を読み取る」で読み取ってください。'));
    const row = s => {
      const un = unsent(recsOf(s)), done = recsOf(s).some(x => x.date === Core.today());
      return h('button', { type: 'button', class: 'row', onclick: () => go('/site/' + s.i) },
        h('b', {}, s.name), h('span', { class: 'sub' }, s.no), done && h('div', {}, '今日の日報は保存済み'), un > 0 && h('div', { class: 'ng' }, '未提出 ' + un + '件'));
    };
    add(h('h2', {}, '作業所を選ぶ'), !live.length && h('p', {}, '作業所がまだありません。下のボタンから登録してください。'),
      live.sort((a, b) => (b.i === last) - (a.i === last)).map(row),
      btn('作業所を登録する', () => go('/info/new'), live.length ? '' : 'main'));
    if (Store.recs.length) {
      const un = unsent(Store.recs);
      add(h('h2', {}, '提出'), btn('本社に提出する' + (un ? '（未提出 ' + un + '件）' : ''), () => go('/send'), un ? 'main' : ''));
    }
    if (end.length) add(h('details', {}, h('summary', {}, '終わった作業所（' + end.length + '）'), end.map(row)));
    add(h('h2', {}, '社員名簿などの登録'), h('p', { class: 'sub' }, '名簿や業者名が変わったときは、新しい登録用紙を読み取ります。保存した日報は消えません。'),
      btn('社員名簿を見る・社員を追加する', () => go('/meibo')),
      btn('登録用紙を読み取る', () => go('/scan')));
  }
  if (!standalone) {
    add(h('h2', {}, 'ホーム画面に追加してください'),
      h('p', {}, iPhone ? '右下の「…」→「共有」→「ホーム画面に追加」を選びます。「…」がないときは共有ボタンからです。' : '右上のメニューから「ホーム画面に追加」を選びます。'),
      iPhone && h('p', { class: 'ng' }, '追加したら、ホーム画面のアプリを開いて、もう一度登録用紙を読み取ってください。この画面の登録は引き継がれません。'),
      h('p', { class: 'sub' }, '追加すると圏外でも使え、日報が消えにくくなります。'));
  }
}

/* ---- 社員名簿 ---- */
// 名前を入れて名簿に足す欄。足したら done(名前) を呼ぶ
function addForm(id, done) {
  const e = input(id, '', () => {}, { maxlength: 20, placeholder: '例：山田　太郎', autocomplete: 'name' });
  const go1 = async () => {
    let r;
    try { r = Core.addName(reg(), e.value); }
    catch (x) { msg(x.message, true); e.focus(); return; }
    try { await Store.saveReg(r); }
    catch (x) { msg('保存できませんでした。もう一度押してください。', true); return; }
    const n = r.add[r.add.length - 1];
    e.value = '';
    document.querySelectorAll('select[data-meibo]').forEach(x => x.append(h('option', { value: n }, n)));      // 開いている作業所長・実施者などの欄にも出す
    if (onMeibo) onMeibo(n);
    msg(n + ' さんを名簿に追加しました。');
    if (done) done(n);
  };
  e.onkeydown = ev => { if (ev.key === 'Enter') { ev.preventDefault(); go1(); } };
  return [h('label', { for: id }, '名前（姓と名の間は空白）'), e, btn('名簿に追加する', go1)];
}
function meibo() {
  const R = reg();
  if (!R) return go('/');
  $('title').textContent = '社員名簿';
  const list = h('div', {});
  const paint = () => {
    const r = reg(), mine = r.add || [];
    list.replaceChildren(...clean([
      h('h2', {}, '登録用紙の名簿（' + r.k.length + '人）'),
      r.k.map(n => h('div', { class: 'chk' }, h('span', {}, n))),
      h('h2', {}, 'このスマホで追加した人（' + mine.length + '人）'),
      !mine.length && h('p', { class: 'sub' }, 'まだいません。'),
      mine.map(n => h('div', { class: 'chk meibo' }, h('span', {}, n),
        h('button', { type: 'button', class: 'b del', onclick: async () => {
          if (!await ask(n + ' さんを名簿から消しますか？書いた日報からは消えません。', '消す', 'やめる', 'del')) return;
          await Store.saveReg(Core.delName(reg(), n));
          msg(n + ' さんを名簿から消しました。');
          paint();
        } }, '消す')))]));
  };
  add(h('p', { class: 'sub' }, '登録用紙にない社員を、このスマホの名簿に追加できます。追加した人は、日報の「当社作業者名」や作業所長などの欄に出ます。'),
    h('h2', {}, '社員を追加する'), addForm('add-name', paint),
    h('p', { class: 'sub' }, '本社にも伝えて、名簿に入れてもらってください。新しい登録用紙に入ったら、こちらの追加分は自動でまとまります。'),
    list);
  paint();
}

/* ---- 登録用紙の読み取り ---- */
async function register(text) {
  try {
    const r = Core.merge(reg(), await Core.decode(text));
    await Store.saveReg(r);
    if (navigator.storage && navigator.storage.persist) navigator.storage.persist();
    const left = r.total - r.got;
    notice = left > 0
      ? ['登録用紙 ' + r.total + '枚のうち' + r.got + '枚を読み取りました。残りも読み取ってください。', true]
      : ['登録しました：社員' + r.k.length + '人、協力業者' + r.g.length + '社'];
    return left > 0 ? 'more' : 'done';
  } catch (e) {
    notice = [e.message, true];
    return 'ng';
  }
}
function scan() {
  $('title').textContent = '登録用紙を読み取る';
  const video = h('video', { playsinline: true, muted: true }), link = h('textarea', { id: 'link' });
  const cam = h('div', {}, video, h('p', {}, '2次元バーコードを画面の中央に映してください。'));
  let media = null, on = true;
  leave = () => { on = false; if (media) media.getTracks().forEach(t => t.stop()); };
  const finish = async text => {
    const r = await register(text);
    if (r === 'done') go('/');
    else { msg(...notice); notice = null; }
    return r;
  };
  add(cam, h('h2', {}, 'リンクで受け取ったとき'), h('label', { for: 'link' }, 'リンクを貼り付ける'), link,
    btn('貼り付けた内容で登録', () => finish(link.value)));
  (async () => {
    try {
      const m = await navigator.mediaDevices.getUserMedia({
        video: { facingMode: { ideal: 'environment' }, width: { ideal: 1920 }, height: { ideal: 1080 } }
      });
      if (!on) { m.getTracks().forEach(t => t.stop()); return; }
      media = m;
      video.srcObject = m;
      video.muted = true;
      await video.play();
    } catch (e) {
      if (on) { cam.hidden = true; msg('カメラを開けません。ブラウザの設定でカメラの使用を許可してください。', true); }
      return;
    }
    const cv = document.createElement('canvas'), cx = cv.getContext('2d', { willReadFrequently: true });
    let prev = '';
    while (on) {
      const side = Math.min(video.videoWidth, video.videoHeight);
      if (side) {
        const z = cv.width = cv.height = Math.min(side, 1000);
        cx.drawImage(video, (video.videoWidth - side) / 2, (video.videoHeight - side) / 2, side, side, 0, 0, z, z);
        const hit = jsQR(cx.getImageData(0, 0, z, z).data, z, z, { inversionAttempts: 'dontInvert' });
        if (hit && hit.data && hit.data !== prev) {
          prev = hit.data;
          if (await finish(hit.data) === 'done') return;
        }
      }
      await new Promise(r => setTimeout(r, 100));
    }
  })();
}

/* ---- 作業所 ---- */
function site(i) {
  const s = siteOf(i);
  if (!s || !reg()) return go('/');
  Store.set('last', s.i);
  $('title').textContent = s.name;
  const recs = recsOf(s), today = recs.find(r => r.date === Core.today()), un = unsent(Store.recs);
  add(h('p', { class: 'sub' }, '作業所番号：' + s.no, YAKU.map(([k, label]) => [h('br'), label + '：' + s[k]])),
    today && btn('今日の日報を見る・直す', () => go('/report/' + s.i + '/' + today.id)),
    btn(today ? '別の日の日報を書く' : '今日の日報を書く', () => go('/report/' + s.i + '/new'), today ? '' : 'main'),
    !today && h('p', { class: 'sub' }, '今日以外の日報は、次の画面で日付を変えて書きます。'),
    btn('これまでの日報', () => go('/history/' + s.i)),
    btn('作業所の情報を変える', () => go('/info/' + s.i)),
    Store.recs.length > 0 && [h('h2', {}, '提出'), btn('本社に提出する' + (un ? '（未提出 ' + un + '件）' : ''), () => go('/send'), un ? 'main' : '')]);
}
// 作業所の情報の入力欄。作業所の登録と、日報1日分だけの変更で使う
function siteFields(o, changed) {
  const set = k => v => { o[k] = v; changed(); };
  return [
    labeled('s-name', '作業所名', input('s-name', o.name, set('name'))),
    labeled('s-no', '作業所番号', input('s-no', o.no, set('no'), { maxlength: 20 })),
    h('div', { class: 'two' }, labeled('s-shi', '場所（市町村）', input('s-shi', o.shi, set('shi'), { maxlength: 20 })),
      labeled('s-basho', '場所（詳細）', input('s-basho', o.basho, set('basho'), { maxlength: 20 }))),
    YAKU.map(([k, label]) => {
      const e = select('s-' + k, Core.names(reg()), o[k], set(k));
      e.dataset.meibo = 1;
      return labeled('s-' + k, label, e);
    }),
    h('details', {}, h('summary', {}, '作業所長などが名簿にないとき'), addForm('add-yaku'),
      h('p', { class: 'sub' }, '追加した人は、上の欄で選べるようになります。'))
  ];
}
function checkSite(o) {
  o.name = o.name.trim();
  o.no = o.no.trim();
  const lack = [['name', '作業所名'], ['no', '作業所番号'], ...YAKU].find(([k]) => !o[k]);
  if (!lack) return true;
  msg(lack[1] + 'を入れてください。', true);
  $('s-' + lack[0]).focus();
  return false;
}
function info(i) {
  if (!reg()) return go('/');
  const found = siteOf(i), isNew = i === 'new';
  if (!isNew && !found) return go('/');
  const s = isNew ? { i: Core.id('s'), name: '', no: '', shi: '', basho: '', shocho: '', dairinin: '', houkoku: '', shunin: '', end: false, updated: 0 } : copyOf(found);
  $('title').textContent = isNew ? '作業所を登録する' : '作業所の情報';
  const save = async (text, to) => {
    s.updated = Math.max(Date.now(), s.updated + 1);
    try { await Store.saveSite(s); } catch (e) { msg(FULL, true); return; }
    notice = [text];
    go(to);
  };
  add(h('p', { class: 'sub' }, isNew ? 'ここで入れた内容は、毎日の日報に自動で入ります。会社での作業も「会社」として登録できます。'
    : '変えた内容は、これから書く日報に入ります。保存した日報は変わりません。'),
    siteFields(s, () => {}),
    btn('保存する', () => {
      if (!checkSite(s)) return;
      if (Store.sites.some(x => x.i !== s.i && x.name === s.name && x.no === s.no)) { msg('同じ作業所がもう登録されています。', true); return; }
      save('保存しました：' + s.name, '/site/' + s.i);
    }, 'main'),
    !isNew && btn(s.end ? '作業中の一覧に戻す' : '終わった作業所にする', async () => {
      const o = copyOf(found);
      Object.assign(s, o, { end: !o.end });
      save(s.end ? '「終わった作業所」に移しました。日報は残っています。' : '作業中の一覧に戻しました。', '/');
    }));
}

/* ---- 日報の入力 ---- */
function report(i, id) {
  const s = siteOf(i);
  if (!s || !reg()) return go('/');
  const isNew = id === 'new', old = isNew ? null : Store.recs.find(r => r.id === id), R = reg();
  if (!isNew && !old) return go('/site/' + s.i);
  // 途中で画面を離れても続きから書ける
  const dkey = 'draft-' + (isNew ? 'new-' + s.i : id), draft = Store.get(dkey);
  const usable = draft && (isNew || draft.updated === old.updated);
  const rec = usable ? draft : isNew ? Core.newRecord(s, Store.recs) : copyOf(old);
  if (isNew && rec.siteAt !== s.updated) Object.assign(rec, { sagyosho: Core.siteCopy(s), siteAt: s.updated });
  const keep = () => Store.set(dkey, rec);
  const set = k => v => { rec[k] = v; keep(); };
  const others = recsOf(s).filter(r => r.id !== rec.id);
  const prev = () => Core.latest(others.filter(r => !rec.date || r.date < rec.date), s.i);      // その日より前の、いちばん近い日報
  const past = f => Store.recs.flatMap(f).filter(Boolean);           // 前に入れた言葉も候補に出す
  $('title').textContent = s.name;

  if (isNew && usable) {
    add(h('p', {}, '書きかけの日報' + (rec.date ? '（' + Core.jpDate(rec.date) + '）' : '') + 'の続きです。'),
      btn('書きかけを消して、新しく書く', async () => {
        if (!await ask('書きかけの日報を消しますか？', '消す', 'やめる', 'del')) return;
        Store.set(dkey, null);
        route();
      }));
  }
  if (old && old.sent) add(h('p', { class: 'sub' }, 'この日報は提出済みです。直して保存したら、もう一度提出してください。'));

  // 日付・天気
  const day = h('p', { class: 'sub' });
  const again = btn('', async () => {
    const filled = Object.keys(rec.sagyosha).length || rec.naiyo.trim() || ['kyouryoku', 'kikai', 'shizai'].some(k => rec[k].some(x => !Core.blank(k, x)));
    if (filled && !await ask('今入っている作業者・内容・協力業者・使用機械・使用資材・安全管理を、前回の日報の内容に置き換えますか？', '置き換える')) return;
    Core.copyPrev(rec, prev());
    keep();
    paintHito();
    $('naiyo').value = rec.naiyo;
    $('naiyo').dispatchEvent(new Event('input'));
    ['kyouryoku', 'kikai', 'shizai', 'anzen'].forEach(k => tables[k]());
    msg('前回の日報の内容を入れました。天気と、変わったところを直してください。');
  });
  const showDay = () => {
    const dup = others.some(r => r.date === rec.date);
    day.textContent = rec.date ? Core.jpDate(rec.date) + (dup ? 'の日報はもう保存されています。「これまでの日報」から直してください。' : '') : '日付を選んでください。';
    day.className = dup ? 'ng' : 'sub';
    const p = prev();
    again.hidden = !p;
    if (p) again.textContent = '前回の日報を写す：' + Core.jpDate(p.date);
  };
  add(labeled('date', '日付', input('date', rec.date, v => { rec.date = v; showDay(); keep(); }, { type: 'date', max: Core.today() })), day,
    labeled('tenki', '天気', select('tenki', TENKI, rec.tenki, set('tenki'))), again);
  showDay();

  // 当社作業者
  const hito = h('div', { id: 'sagyosha' }), count = h('p', { class: 'sub' });
  const paintHito = () => {
    hito.replaceChildren(...[...new Set([...Core.names(reg()), ...Object.keys(rec.sagyosha)])].map((n, x) => {
      const pick = v => {
        if (v) rec.sagyosha[n] = v; else delete rec.sagyosha[n];
        keep();
        paint();
      };
      const now = () => rec.sagyosha[n] || '';
      const bs = ['1日', '半日'].map(v => h('button', { type: 'button', 'aria-label': n + ' ' + v, onclick: () => pick(now() === v ? '' : v) }, v));
      const other = select('hito-' + x, KUBUN, '', pick, '残業など');
      other.setAttribute('aria-label', n + ' 残業など');
      const paint = () => {
        bs.forEach((b, k) => b.setAttribute('aria-pressed', String(now() === ['1日', '半日'][k])));
        other.value = KUBUN.includes(now()) ? now() : '';
        other.className = other.value ? 'on' : '';
        count.textContent = '選んだ人：' + Object.keys(rec.sagyosha).length + '人（9人まで）';
      };
      paint();
      return h('div', { class: 'hito' }, h('b', {}, n), h('div', {}, bs, other));
    }));
  };
  add(h('h2', {}, '当社作業者名'), h('p', { class: 'sub' }, '来た人だけ押します。もう一度押すと取り消せます。'), hito, count,
    h('details', {}, h('summary', {}, '名簿にない人を追加'), addForm('add-hito')));
  onMeibo = paintHito;
  paintHito();

  // 文章の欄
  const bun = (k, label) => {
    const [, w] = BUN[k], obj = typeof rec[k] !== 'string', left = h('p', { class: 'sub' });
    const t = h('textarea', { id: k, rows: Math.min(w.length + 1, 6) });
    t.value = Core.bun(rec, k);
    const paint = () => {
      const n = Core.lines(t.value, w).length;
      left.textContent = '様式の行：' + n + '／' + w.length;
      left.className = n > w.length ? 'ng' : 'sub';
    };
    t.oninput = () => { if (obj) rec[k].t = t.value; else rec[k] = t.value; paint(); keep(); };
    paint();
    return [label && h('label', { for: k }, label), t, left];
  };
  add(h('h2', {}, h('label', { for: 'naiyo', style: 'margin:0' }, '内容')), bun('naiyo'));

  // 行を足していく表
  const tables = {};
  const table = (key, blank, fields, addText) => {
    const box = h('div', { id: key });
    const paint = tables[key] = () => {
      const rows = rec[key];
      box.replaceChildren(...rows.map((x, n) => {
        const pid = k => key + '-' + n + '-' + k;
        const one = f => {
          const id = pid(f.k), put = v => { x[f.k] = v; keep(); };
          const e = f.sel ? select(id, f.sel, x[f.k], v => { put(v); if (f.then) { f.then(x, v); keep(); paint(); $(id).focus(); } }, f.first)
            : f.num ? input(id, x[f.k], put, { type: 'number', inputmode: 'decimal', min: 0, step: 'any' })
              : f.list ? combo(id, f.list(x), x[f.k], put) : input(id, x[f.k], put);
          if (f.meibo) e.dataset.meibo = 1;
          return labeled(id, f.label, e);
        };
        return h('div', { class: 'gyo' }, fields.map(f => Array.isArray(f) ? h('div', { class: 'two' }, f.map(one)) : one(f)),
          DAME.includes(x.r) && h('p', { class: 'ng' }, (key === 'keisoku' ? '「計測器不適合・是正処置報告書」' : '「不適合製品・是正処置報告書」') + 'に内容と処置を書いてください。軽度なら備考欄でもかまいません。'),
          btn('この行を消す', () => { rows.splice(n, 1); keep(); paint(); }, 'del'));
      }), btn(addText, () => {
        rows.push(blank());
        keep();
        paint();
        box.querySelectorAll('.gyo')[rows.length - 1].querySelector('input,select').focus();
      }));
    };
    paint();
    return box;
  };
  const person = (label, k = 'p') => ({ k, label, meibo: true, get sel() { return Core.names(reg()); } });
  const hantei = label => ({ k: 'r', label, sel: HANTEI, then: () => {} });
  const gyosha = () => [...R.g, ...past(r => r.kyouryoku.map(x => x.n))];

  add(h('h2', {}, '協力業者'), table('kyouryoku', () => ({ t: '請負', n: '', nin: '' }), [
    { k: 't', label: '請負・常用', sel: ['請負', '常用'] },
    [{ k: 'n', label: '業者名', list: gyosha }, { k: 'nin', label: '人数', num: true }]], '協力業者を追加'));
  add(h('h2', {}, '使用機械'), table('kikai', () => ({ n: '', c: '', q: '1', w: '' }), [
    { k: 'n', label: '重機の種類', list: () => [...R.j, ...KIKAI, ...past(r => r.kikai.map(x => x.n))] },
    { k: 'c', label: '会社名', list: () => [...past(r => r.kikai.map(x => x.c)), ...gyosha()] },
    [{ k: 'q', label: '台数', num: true }, { k: 'w', label: '日極・月極', sel: ['日極', '月極'], first: '（なし）' }]], '使用機械を追加'));
  add(h('h2', {}, '使用資材'), h('p', { class: 'sub' }, 'リース機材などがあれば入力します。'), table('shizai', () => ({ n: '', c: '', q: '' }), [
    { k: 'n', label: '品名', list: () => past(r => r.shizai.map(x => x.n)) },
    [{ k: 'c', label: '会社名', list: () => past(r => r.shizai.map(x => x.c)) }, { k: 'q', label: '数量（例：10枚　月極）' }]], '使用資材を追加'));
  add(h('h2', {}, '安全管理指示事項・実施事項'), table('anzen', () => ({ a: '', b: '', p: '' }), [
    { k: 'a', label: '指示事項・実施事項', sel: Object.keys(ANZEN), then: (x, v) => { x.b = ANZEN[v] || ''; } },
    { k: 'b', label: '内容', sel: ANZEN_NAIYO }, person('実施者')], '安全管理を追加'));

  // 必要なときだけ開く欄
  const fold = (title, used, ...kids) => add(h('details', { open: !!used }, h('summary', {}, title), kids));
  add(h('h2', {}, '必要なときだけ入力'));
  fold('工程内検査記録', rec.kotei.length || rec.kotei_biko, table('kotei', () => ({ a: '', b: '', c: '', r: '', p: '' }), [
    { k: 'a', label: '工種・工程' }, { k: 'b', label: '検査項目・仕様' }, { k: 'c', label: '検査箇所・測点' }, [hantei('合否判定'), person('検査確認者')]], '検査を追加'),
  bun('kotei_biko', '備考'));
  fold('購買製品受入検査記録', rec.koubai.length || rec.koubai_biko, table('koubai', () => ({ a: '', b: '', c: '', q: '', r: '', p: '' }), [
    { k: 'a', label: '購入業者名', list: () => [...past(r => r.koubai.map(x => x.a)), ...R.g] }, { k: 'b', label: '購買製品', list: () => past(r => r.koubai.map(x => x.b)) },
    [{ k: 'c', label: '仕様' }, { k: 'q', label: '数量' }], [hantei('合否判定'), person('検査確認者')]], '検査を追加'),
  bun('koubai_biko', '備考'));
  fold('計測器使用前点検', rec.keisoku.length || rec.keisoku_biko, table('keisoku', () => ({ a: '', b: '', c: '', r: '', p: '' }), [
    [{ k: 'a', label: '計測器名', list: () => [...R.q.map(x => x[0]), ...KEISOKU, ...past(r => r.keisoku.map(x => x.a))] },
      { k: 'b', label: '社内管理番号', list: x => [...R.q.filter(q => !x.a || q[0] === x.a).map(q => q[1]), ...past(r => r.keisoku.map(y => y.b))] }],
    { k: 'c', label: '使用内容' }, [hantei('点検結果'), person('点検確認者')]], '点検を追加'),
  bun('keisoku_biko', '備考'));
  const hakkou = (k, label) => {
    const c = h('input', { type: 'checkbox', onchange: () => { rec[k].h = c.checked; keep(); } });
    c.checked = rec[k].h;
    return h('label', { class: 'chk' }, c, h('span', {}, label));
  };
  fold('その他報告事項', rec.sonota, bun('sonota'));
  fold('外部対応', rec.gaibu.t || rec.gaibu.h, bun('gaibu'), hakkou('gaibu', '「外部対応表」を発行した'));
  fold('発生事象の調査', rec.jisho.t || rec.jisho.h, bun('jisho'), hakkou('jisho', '「ヒヤリハット」を発行した'));
  fold('作業所の情報（この日だけ変えるとき）', false, siteFields(rec.sagyosho, keep));

  const save = btn('日報を保存する', async () => {
    document.querySelectorAll('.miss').forEach(e => e.classList.remove('miss'));
    if (!checkSite(rec.sagyosho)) { $('s-name').closest('details').open = true; return; }
    if (others.some(r => r.date === rec.date)) {
      msg(Core.jpDate(rec.date) + 'の日報はもう保存されています。日付を変えるか、「これまでの日報」から直してください。', true);
      $('date').scrollIntoView();
      return;
    }
    const miss = Core.missing(rec);
    if (miss.length) {
      miss.forEach(x => { const e = $(x.id); e.classList.add('miss'); for (let d = e.closest('details'); d; d = null) d.open = true; });
      msg((miss.length > 1 ? '直すところが' + miss.length + 'か所あります。' : '') + miss[0].why, true);
      $(miss[0].id).scrollIntoView({ block: 'start' });
      return;
    }
    const out = Core.tidy(rec);
    out.updated = Math.max(Date.now(), rec.updated + 1);
    out.saved = out.saved || out.updated;
    out.sent = 0;
    save.disabled = true;
    try { await Store.saveRec(out); }
    catch (e) { save.disabled = false; msg(FULL, true); return; }
    Store.set(dkey, null);
    notice = ['スマホに保存しました：' + Core.jpDate(out.date) + '。本社への提出はまだです。'];
    go('/site/' + s.i);
  }, 'main');
  add(save);
  if (old && !old.sent) {
    add(btn('この日報を削除', async () => {
      if (!await ask(Core.jpDate(old.date) + 'の日報を削除しますか？ 元に戻せません。', '削除する', 'やめる', 'del')) return;
      await Store.delRec(old.id);
      Store.set(dkey, null);
      notice = ['削除しました。'];
      go('/site/' + s.i);
    }, 'del'));
  }
}

/* ---- これまでの日報 ---- */
const sorted = recs => [...recs].sort((a, b) => b.date.localeCompare(a.date) || b.updated - a.updated);
const head = r => r.naiyo.trim().split('\n')[0].slice(0, 30);
function hist(i) {
  const s = siteOf(i);
  if (!s) return go('/');
  $('title').textContent = 'これまでの日報';
  const recs = sorted(recsOf(s));
  add(h('p', { class: 'sub' }, s.name), !recs.length && h('p', {}, '保存した日報はまだありません。'),
    recs.map(r => h('button', { type: 'button', class: 'row', onclick: () => go('/report/' + s.i + '/' + r.id) },
      h('b', {}, Core.jpDate(r.date)), h('div', {}, head(r)), r.sent ? h('span', { class: 'sub' }, '提出済み') : h('span', { class: 'ng' }, '未提出'))));
}

/* ---- 提出 ---- */
function send() {
  const R = reg();
  if (!R) return go('/');
  $('title').textContent = '本社に提出する';
  const recs = sorted(Store.recs), sel = new Set(recs.filter(r => !r.sent).map(r => r.id));
  if (!recs.length) { add(h('p', {}, '保存した日報はまだありません。')); return; }
  const picked = () => recs.filter(r => sel.has(r.id));
  const file = () => {
    const one = f => { const a = [...new Set(picked().map(f))]; return a[0].replace(/[\\/:*?"<>|\s]+/g, '').slice(0, 30) + (a.length > 1 ? 'ほか' : ''); };
    return new File([Core.pack(picked(), R)], '日報データ_' + one(r => r.sagyosho.name) + '_' + Core.today().replace(/-/g, '') +
      '(' + one(r => r.sagyosho.houkoku) + ').txt', { type: 'text/plain' });
  };
  const mark = async () => {
    const list = picked();
    if (!await ask('メールを送信できましたか？', '送信できた', 'まだ送っていない')) { msg('未提出のままにしました。'); return; }
    const now = Date.now();
    for (const r of list) await Store.saveRec({ ...r, sent: now });
    notice = [list.length + '件を提出済みにしました。'];
    go('/');
  };
  const b1 = btn('', async () => {
    const files = [file()];
    if (!navigator.canShare || !navigator.canShare({ files })) {
      msg('このスマホでは添付の画面を開けません。「ファイルとして保存」を使ってください。', true);
      return;
    }
    try { await navigator.share({ files, ...Core.mail(R, picked()) }); }
    catch (e) {
      const quit = e.name === 'AbortError';
      msg(quit ? '提出をやめました。' : '送信の画面を開けませんでした。「ファイルとして保存」を使ってください。', !quit);
      return;
    }
    mark();
  }, 'main');
  const b2 = btn('ファイルとして保存（上のボタンで送れないとき）', () => {
    const f = file(), a = h('a', { download: f.name, href: URL.createObjectURL(f) });
    a.click();
    setTimeout(() => URL.revokeObjectURL(a.href), 20000);
    mark();
  });
  const paint = () => {
    b1.textContent = 'メールで提出（' + sel.size + '件）';
    b1.disabled = b2.disabled = !sel.size;
  };
  // 一覧は新しい日から5日分ずつ。未提出の日報は古くても必ず出す（見えないまま送らないように）
  const STEP = 5, days = [...new Set(recs.map(r => r.date))];
  let shown = STEP;
  const list = h('div', {});
  const more = btn('', () => { shown += STEP; fill(); });
  const fill = () => {
    const seen = new Set(days.slice(0, shown));
    list.replaceChildren(...recs.filter(r => !r.sent || seen.has(r.date)).map(r => {
      const c = h('input', { type: 'checkbox', onchange: () => { if (c.checked) sel.add(r.id); else sel.delete(r.id); paint(); } });
      c.checked = sel.has(r.id);
      return h('label', { class: 'chk' }, c, h('span', {}, Core.jpDate(r.date) + '　' + r.sagyosho.name, h('br'),
        h('span', { class: 'sub' }, head(r) + (r.sent ? '　提出済み' : ''))));
    }));
    const rest = recs.filter(r => r.sent && !seen.has(r.date)).length;
    more.textContent = 'さらに表示（前の' + STEP + '日分・残り' + rest + '件）';
    more.hidden = !rest;
  };
  add(h('h2', {}, '1. 宛先をコピー'), h('p', {}, R.c, h('br'), R.m || '（メールアドレスの登録がありません。本社に確認してください）'),
    R.m && btn('宛先のメールアドレスをコピー', async () => {
      try { await navigator.clipboard.writeText(R.m); msg('宛先をコピーしました。メールの宛先欄に貼り付けてください。'); }
      catch (e) { msg('コピーできませんでした。上のメールアドレスを長押しして選んでください。', true); }
    }),
    h('h2', {}, '2. 提出する日報を選ぶ'), list, more,
    h('h2', {}, '3. メールアプリを選んで送信'), b1, b2);
  paint();
  fill();
}

/* ---- 起動 ---- */
(async () => {
  try { await Store.open(); }
  catch (e) { msg('アプリを開けませんでした。開き直してください。（' + e.message + '）', true); return; }
  if ('serviceWorker' in navigator) navigator.serviceWorker.register('sw.js').catch(() => {});
  addEventListener('hashchange', route);
  await route();
  window.ready = true;
})();
