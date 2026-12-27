'use strict';
/* 選択肢と、登録用紙・日報データの形式。画面には依存しない。
   登録用紙（URL の #s= 以降。JSON → zlib → base64url）
     {v:1, a:'nippo', u:版(秒), p:[何枚目,全枚数], c:会社名, m:提出先メールアドレス,
      k:[社員名簿], g:[協力業者名], j:[重機の種類], q:[[計測器名,社内管理番号]]}
   社員名簿などの実データは、公開するこのファイルには書かない。 */
const TENKI = ['晴　れ', '曇', '雨', '晴れ　/　曇', '曇　/　晴れ', '晴れ　/　雨', '雨　/　晴れ', '曇　/　雨', '雨　/　曇', '雪'];
const KUBUN = ['６分', '７分', '８分', '９分', '残業 0.5H', '残業 1.0H', '残業 1.5H', '残業 2.0H', '残業 2.5H', '残業 3.0H', '早出 0.5H', '早出 1.0H'];
const HANTEI = ['合格', '不合格', '異常なし', '異常あり', '適合', '不適合'];
const DAME = ['不合格', '異常あり', '不適合'];
const KIKAI = ['DT2', 'DT4', 'DT10', 'ミニBH', '0.2BH', '0.25BH', '0.4BH', '0.7BH', 'ﾌﾞﾙﾄﾞｰｻﾞ　3ｔ', 'ﾌﾞﾙﾄﾞｰｻﾞ　6ｔ', 'ﾌﾞﾙﾄﾞｰｻﾞ　9ｔ',
  'ﾌﾞﾙﾄﾞｰｻﾞ　11ｔ', 'ﾌﾞﾙﾄﾞｰｻﾞ　15ｔ', 'ﾌﾞﾙﾄﾞｰｻﾞ　18ｔ', 'ﾌﾞﾙﾄﾞｰｻﾞ　21ｔ', '不整地運搬車ｸﾛｰﾗ型2t', 'ﾗﾌﾃﾚﾝｸﾚｰﾝ　16t', 'ﾗﾌﾃﾚﾝｸﾚｰﾝ　25t',
  'ﾗﾌﾃﾚﾝｸﾚｰﾝ　35t', 'ﾗﾌﾃﾚﾝｸﾚｰﾝ　50t', 'ﾓｰﾀｸﾞﾚｰﾀﾞ3.1m', 'ﾏｶﾀﾞﾑ10～12t', 'ﾀｲﾔﾛｰﾗ8～20t', 'ｻｲﾄﾞﾛｰﾗ(ﾊﾝﾄﾞｶﾞｲﾄﾞ式)0.8～1.1ｔ', 'ｺﾝﾊﾞｲﾝﾄﾞ3～4t',
  'ｱｽﾌｧﾙﾄﾌｨﾆｯｼｬ1.4～3m', 'ｱｽﾌｧﾙﾄﾌｨﾆｯｼｬ2.4～4.5m'];
const KEISOKU = ['レベル', '光波測距器', 'トランシット', '杭ナビ', 'ドローン'];
const KY = '危険予知活動';
// 安全管理：指示事項・実施事項 → 対応する内容
const ANZEN = {
  [KY]: '「危険予知活動表」参照',
  '社内安全会議': '「議事録」（社内安全会議）参照',
  '社内現場パトロール': '「現場パトロール点検表」参照',
  '作業所安全衛生会議': '「議事録」（作業所安全衛生会議）参照',
  '現場内安全管理状況確認': '「工事現場内における安全管理状況報告書」参照',
  '新規入場者教育': '「新規入場者教育」参照',
  '地山の点検': '「地山の始業前点検表」参照',
  '地山・土留支保工の点検': '「地山掘削・土留支保工始業前点検表」参照',
  'ワイヤーロープの点検': '「ワイヤーロープの点検表」参照',
  '足場の点検': '「足場の点検表」参照',
  '現場内予防処置教育': '「予防処置報告書」参照'
};
const ANZEN_NAIYO = [...Object.values(ANZEN), '「安全教育・訓練等の実施状況表」参照'];
// 文章の欄：[名前, 1行ごとの全角文字数（様式の幅）]
const BUN = {
  naiyo: ['内容', Array(10).fill(33)], sonota: ['その他報告事項', Array(3).fill(33)],
  kotei_biko: ['工程内検査記録の備考', [32, 32]], koubai_biko: ['購買製品受入検査記録の備考', [32, 32]], keisoku_biko: ['計測器使用前点検の備考', [32, 32]],
  gaibu: ['外部対応', [33, 21]], jisho: ['発生事象の調査', [33, 21]]
};
// 表の欄：行数の上限と、必ず要る項目 [項目, 名前]
const HYOU = {
  kyouryoku: ['協力業者', 10, [['t', '請負・常用'], ['n', '業者名'], ['nin', '人数']]],
  kikai: ['使用機械', 16, [['n', '重機の種類'], ['q', '台数']]],
  shizai: ['使用資材', 6, [['n', '品名']]],
  anzen: ['安全管理', 4, [['a', '指示事項・実施事項'], ['b', '内容'], ['p', '実施者']]],
  kotei: ['工程内検査記録', 8, [['a', '工種・工程'], ['r', '合否判定'], ['p', '検査確認者']]],
  koubai: ['購買製品受入検査記録', 8, [['b', '購買製品'], ['r', '合否判定'], ['p', '検査確認者']]],
  keisoku: ['計測器使用前点検', 3, [['a', '計測器名'], ['r', '点検結果'], ['p', '点検確認者']]]
};
const YAKU = [['shocho', '作業所長'], ['dairinin', '現場代理人'], ['houkoku', '報告者'], ['shunin', '主任技術者']];

const Core = {
  id(head) {
    const b = crypto.getRandomValues(new Uint8Array(6));
    return head + Array.from(b, x => (x % 36).toString(36)).join('') + Date.now().toString(36).slice(-4);
  },
  today(d = new Date()) {
    return d.getFullYear() + '-' + String(d.getMonth() + 1).padStart(2, '0') + '-' + String(d.getDate()).padStart(2, '0');
  },
  jpDate(s) {
    const [y, m, d] = s.split('-').map(Number);
    return m + '月' + d + '日（' + '日月火水木金土'[new Date(y, m - 1, d).getDay()] + '）';
  },

  /* ---- 登録用紙 ---- */
  async decode(text) {
    const m = /#s=([A-Za-z0-9_-]+)/.exec(text);
    if (!m) throw new Error('このアプリの登録用紙ではありません。');
    if (typeof DecompressionStream === 'undefined') throw new Error('スマホのOSが古いため読み取れません。OSを更新してください。');
    let r;
    try {
      const bytes = Uint8Array.from(atob(m[1].replace(/-/g, '+').replace(/_/g, '/')), c => c.charCodeAt(0));
      r = JSON.parse(await new Response(new Blob([bytes]).stream().pipeThrough(new DecompressionStream('deflate'))).text());
    } catch (e) { throw new Error('登録用紙のデータが壊れています。もう一度読み取ってください。'); }
    if (!r || r.a !== 'nippo') throw new Error('作業日報アプリの登録用紙ではありません。');
    if (r.v !== 1) throw new Error('この登録用紙には対応していません。アプリを開き直してください。');
    if (!Number.isFinite(r.u) || !Array.isArray(r.p) || !['k', 'g', 'j', 'q'].every(x => Array.isArray(r[x]))) throw new Error('登録用紙の形式が違います。');
    return r;
  },
  // 複数枚に分かれた用紙は、何枚目から読んでも名簿の順がそろうように枚ごとに持つ
  merge(old, r) {
    if (old && r.u < old.u) throw new Error('これは古い登録用紙です。新しい用紙を読み取ってください。');
    const parts = { ...(old && old.u === r.u ? old.parts : {}), [r.p[0]]: { k: r.k, g: r.g, j: r.j, q: r.q } };
    const all = x => Object.keys(parts).sort((a, b) => a - b).flatMap(n => parts[n][x]);
    const k = all('k'), had = new Set(k.map(this.nm));
    // スマホで足した社員は、新しい用紙を読んでも残す。用紙の名簿に入ったら、そちらに一本化する
    const add = ((old && old.add) || []).filter(n => !had.has(this.nm(n)));
    return { key: 'reg', u: r.u, total: r.p[1], got: Object.keys(parts).length, parts, c: r.c || '', m: r.m || '', k, add, g: all('g'), j: all('j'), q: all('q') };
  },

  /* ---- 社員名簿（登録用紙の名簿＋スマホで足した人） ---- */
  nm: n => String(n).replace(/[\s\u3000]+/g, ''),
  names(reg) {
    const had = new Set(reg.k.map(this.nm));
    return [...reg.k, ...(reg.add || []).filter(n => !had.has(this.nm(n)))];
  },
  addName(reg, name) {
    const n = String(name).trim().replace(/[\s\u3000]+/g, '\u3000');     // 姓と名の間は登録用紙の名簿と同じ全角空白に
    if (!n) throw new Error('名前を入れてください。');
    if (n.length > 20) throw new Error('名前は20文字までにしてください。');
    if (this.names(reg).some(x => this.nm(x) === this.nm(n))) throw new Error(n + ' さんは名簿にあります。');
    return { ...reg, add: [...(reg.add || []), n] };
  },
  delName: (reg, name) => ({ ...reg, add: (reg.add || []).filter(n => n !== name) }),

  /* ---- 日報 ---- */
  latest: (recs, siteId) => recs.filter(r => r.sagyosho.i === siteId).sort((a, b) => b.date.localeCompare(a.date))[0],
  siteCopy: s => Object.fromEntries(['i', 'name', 'no', 'shi', 'basho', ...YAKU.map(y => y[0])].map(k => [k, s[k]])),
  newRecord(site, recs) {
    const prev = this.latest(recs, site.i), today = this.today();
    // 危険予知活動は最初から入れる。前回の日報で外していれば（会社での作業など）入れない
    const ky = prev ? prev.anzen.find(x => x.a === KY) : { a: KY, b: ANZEN[KY], p: '' };
    return {
      id: this.id('n'), date: recs.some(r => r.sagyosho.i === site.i && r.date === today) ? '' : today, saved: 0, updated: 0, sent: 0,
      sagyosho: this.siteCopy(site), siteAt: site.updated, tenki: '', sagyosha: {}, naiyo: '', sonota: '', kyouryoku: [], kikai: [], shizai: [],
      anzen: ky ? [{ ...ky }] : [], kotei: [], kotei_biko: '', koubai: [], koubai_biko: '', keisoku: [], keisoku_biko: '',
      gaibu: { t: '', h: false }, jisho: { t: '', h: false }
    };
  },
  // 前回の日報を写す。日付・天気と「必要なときだけ入力」の欄（検査・点検・外部対応など、その日限りのもの）は写さない
  COPY: ['sagyosha', 'naiyo', 'kyouryoku', 'kikai', 'shizai', 'anzen'],
  copyPrev(rec, prev) {
    const c = JSON.parse(JSON.stringify(prev));
    this.COPY.forEach(k => { rec[k] = c[k]; });
    return rec;
  },

  // 文章を様式の行に割り付ける。長い行は折り返す
  lines(text, widths) {
    const w = c => /[\u0000-ÿ｡-ﾟ]/.test(c) ? 0.5 : 1, out = [];
    text.replace(/\s+$/, '').split('\n').forEach(src => {
      let s = '', n = 0;
      for (const c of src) {
        if (n + w(c) > (widths[out.length] || widths[widths.length - 1])) { out.push(s); s = ''; n = 0; }
        s += c;
        n += w(c);
      }
      out.push(s);
    });
    return out.length === 1 && !out[0] ? [] : out;
  },
  bun: (rec, k) => typeof rec[k] === 'string' ? rec[k] : rec[k].t,
  // 何も書いていない行か（初めから入っている値は数えない）
  blank: (key, x) => Object.entries(x).every(([k, v]) => !String(v ?? '').trim() || (key === 'kyouryoku' && k === 't') || (key === 'kikai' && (k === 'q' || k === 'w'))),

  // 足りない入力・入りきらない入力 [{id: 画面の欄, why}]
  missing(rec) {
    const ng = [], bad = (id, why) => ng.push({ id, why });
    if (!rec.date) bad('date', '日付を入れてください。');
    else if (rec.date > this.today()) bad('date', '先の日付は入れられません。');
    if (!rec.tenki) bad('tenki', '天気を選んでください。');
    const hito = Object.keys(rec.sagyosha).length;
    if (!hito) bad('sagyosha', '当社作業者を選んでください。');
    if (hito > 9) bad('sagyosha', '当社作業者は9人までです。様式の欄に入りません。');
    if (!rec.naiyo.trim()) bad('naiyo', '内容を入力してください。');
    Object.entries(HYOU).forEach(([key, [name, max, need]]) => {
      const rows = rec[key];
      rows.forEach((x, n) => {
        if (this.blank(key, x)) return;
        need.forEach(([k, label]) => { if (!String(x[k] ?? '').trim()) bad(key + '-' + n + '-' + k, name + 'の' + label + 'を入れてください。'); });
        ['nin', 'q'].forEach(k => {
          if ((key === 'kyouryoku' || key === 'kikai') && x[k] !== undefined && String(x[k]).trim() && !(Number(x[k]) > 0)) bad(key + '-' + n + '-' + k, name + 'の数は0より大きい数字で入れてください。');
        });
      });
      const used = rows.filter(x => !this.blank(key, x));
      if (used.length > max) bad(key, name + 'は' + max + '件までです。');
      if (key === 'kyouryoku') ['請負', '常用'].forEach(t => { if (used.filter(x => x.t === t).length > 5) bad(key, '協力業者（' + t + '）は5社までです。様式の欄に入りません。'); });
    });
    Object.entries(BUN).forEach(([k, [name, w]]) => {
      const n = this.lines(this.bun(rec, k), w).length;
      if (n > w.length) bad(k, name + 'が様式の欄（' + w.length + '行）に入りません。今は' + n + '行分あります。短くしてください。');
    });
    YAKU.forEach(([k, label]) => { if (!rec.sagyosho[k]) bad('s-' + k, label + 'を選んでください。'); });
    return ng;
  },
  // 保存する形に整える（空の行を除き、前後の空白を取る）
  tidy(rec) {
    const r = JSON.parse(JSON.stringify(rec));
    Object.keys(HYOU).forEach(key => {
      r[key] = r[key].filter(x => !this.blank(key, x)).map(x => Object.fromEntries(Object.entries(x).map(([k, v]) => [k, String(v ?? '').trim()])));
    });
    return r;
  },

  // メールに添付する日報データ。パソコンの hyou.py がそのまま様式に書き込める並びにする
  pack(recs, reg) {
    const num = v => Number(v), one = r => {
      const all = this.names(reg), names = [...all.filter(n => r.sagyosha[n]), ...Object.keys(r.sagyosha).filter(n => !all.includes(n))];
      const out = {
        id: r.id, date: r.date, saved: r.saved, updated: r.updated, tenki: r.tenki, sagyosho: r.sagyosho,
        sagyosha: names.map(n => [n, { '1日': 1, '半日': 0.5 }[r.sagyosha[n]] || r.sagyosha[n]]),
        ukeoi: r.kyouryoku.filter(x => x.t === '請負').map(x => [x.n, num(x.nin)]),
        jouyou: r.kyouryoku.filter(x => x.t === '常用').map(x => [x.n, num(x.nin)]),
        kikai: r.kikai.map(x => [x.n, x.c, num(x.q), x.w]),
        shizai: r.shizai.map(x => [x.n, x.c, x.q]),
        kotei: r.kotei.map(x => [x.a, x.b, x.c, x.r, x.p]),
        koubai: r.koubai.map(x => [x.a, x.b, x.c, x.q, x.r, x.p]),
        keisoku: r.keisoku.map(x => [x.a, x.b, x.c, x.r, x.p]),
        anzen: r.anzen.map(x => [x.a, x.b, x.p])
      };
      Object.entries(BUN).forEach(([k, [, w]]) => {
        const t = this.lines(this.bun(r, k), w);
        out[k] = typeof r[k] === 'string' ? t : { text: t, hakkou: !!r[k].h };
      });
      return out;
    };
    return JSON.stringify({ app: 'sagyo-nippo', v: 1, made: Date.now(), r: recs.map(one) }, null, 1);
  },
  mail(reg, recs) {
    const list = [...recs].sort((x, y) => x.date.localeCompare(y.date)), a = list[0].date, b = list[list.length - 1].date;
    const md = s => Number(s.slice(5, 7)) + '/' + Number(s.slice(8));
    const uniq = f => [...new Set(list.map(f))].join('、');
    return {
      title: '【作業日報】' + uniq(r => r.sagyosho.name) + '　' + (a === b ? md(a) : md(a) + '〜' + md(b)) + '　' + uniq(r => r.sagyosho.houkoku),
      text: [(reg.c || '本社') + ' 御中', '', '作業日報を提出します。', '',
        ...list.map(r => this.jpDate(r.date) + '　' + r.sagyosho.name + '　' + r.naiyo.trim().split('\n')[0]), '',
        '添付ファイルを「作業日報アプリ（パソコン用）」で取り込んでください。'].join('\n')
    };
  }
};
