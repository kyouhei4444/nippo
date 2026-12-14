'use strict';
/* スマホ画面の通し操作。run_test.py がページの中で実行する。ボタンは表示文字で探して押す。 */
const ng = [];
const wait = async (f, why) => {
  for (let i = 0; i < 100; i++) { const v = f(); if (v) return v; await new Promise(r => setTimeout(r, 50)); }
  throw new Error('待っても出ない：' + why + ' / ' + document.getElementById('msg').textContent);
};
const find = t => [...document.querySelectorAll('button')].find(b => b.textContent.startsWith(t) && b.offsetParent);
const tap = async t => (await wait(() => find(t), t)).click();
const el = id => wait(() => document.getElementById(id), '#' + id);
const type = async (id, v) => { const e = await el(id); e.value = v; e.dispatchEvent(new Event(e.tagName === 'SELECT' ? 'change' : 'input')); if (e.value !== v) ng.push(id + ' に ' + v + ' が入らない'); };
const has = t => wait(() => document.body.innerText.includes(t), t);
const no = t => !document.body.innerText.includes(t);
const ok = (c, why) => { if (!c) ng.push(why); };
const day = n => { const d = new Date(); d.setDate(d.getDate() - n); return Core.today(d); };
const hito = async (name, v) => (await wait(() => document.querySelector('[aria-label="' + name + ' ' + v + '"]'), name)).click();
const open = t => { [...document.querySelectorAll('summary')].find(s => s.textContent === t).parentElement.open = true; };
let shared = null;
navigator.canShare = () => true;
navigator.share = async x => { shared = x; };
const out = {};
try {
  await wait(() => window.ready, '起動');
  await has('登録しました：社員12人');
  ok(!location.href.includes('#s='), 'URLに登録内容が残っている');
  // 作業所の登録
  await tap('作業所を登録する');
  await type('s-name', '(建設)見本一号線');
  await tap('保存する'); await has('作業所番号を入れてください');
  await type('s-no', '99-01'); await type('s-shi', '見本市'); await type('s-basho', '見本町');
  for (const [k, v] of [['shocho', '見本　一郎'], ['dairinin', '見本　二郎'], ['houkoku', '見本　一郎'], ['shunin', '見本　三郎']]) await type('s-' + k, v);
  await tap('保存する'); await has('保存しました：(建設)見本一号線');
  // 昨日の日報
  await tap('今日の日報を書く');
  ok((await el('date')).value === Core.today(), '日付が今日でない');
  ok((await el('anzen-0-a')).value === '危険予知活動' && (await el('anzen-0-b')).value === '「危険予知活動表」参照', '危険予知活動が入っていない');
  await type('date', day(1));
  await tap('日報を保存する'); await has('直すところが'); await has('天気を選んでください');
  await type('tenki', '晴　れ');
  await hito('見本　一郎', '1日'); await hito('見本　二郎', '半日'); await hito('見本　三郎', '1日'); await hito('見本　三郎', '1日');
  await has('選んだ人：2人');
  await type('hito-3', '残業 1.0H');
  await type('naiyo', '掘削工　No.1～No.2\n' + 'あ'.repeat(40)); await has('様式の行：3／10');
  await tap('協力業者を追加'); await type('kyouryoku-0-n', '見本土木'); 
  await tap('協力業者を追加'); await type('kyouryoku-1-t', ''); await type('kyouryoku-1-n', '手で入れた業者'); await type('kyouryoku-1-nin', '2');
  await tap('使用機械を追加'); await type('kikai-0-n', '0.4BH'); await type('kikai-0-c', '見本リース'); await type('kikai-0-w', '月極');
  await tap('使用機械を追加');                                    // 空の行は無視される
  await type('anzen-0-p', '見本　二郎');
  await tap('安全管理を追加'); await type('anzen-1-a', '足場の点検');
  ok((await el('anzen-1-b')).value === '「足場の点検表」参照', '対応する内容が入らない');
  await type('anzen-1-p', '見本　一郎');
  open('工程内検査記録'); await tap('検査を追加'); await type('kotei-0-a', '掘削工'); await type('kotei-0-r', '不合格'); await has('是正処置報告書');
  await type('kotei-0-p', '見本　一郎');
  open('外部対応'); await type('gaibu', '近隣へ説明');
  document.querySelector('#gaibu').closest('details').querySelector('[type=checkbox]').click();
  // 画面を離れても書きかけが残る
  await tap('‹ 戻る'); await tap('今日の日報を書く'); await has('書きかけの日報');
  ok((await el('kikai-0-c')).value === '見本リース', '書きかけが消えた');
  await tap('日報を保存する'); await has('協力業者の人数を入れてください');
  ok((await el('kyouryoku-1-t')).classList.contains('miss'), '請負・常用の抜けに気づかない'); await type('kyouryoku-1-t', '常用');
  await type('kyouryoku-0-nin', '3');
  await tap('日報を保存する'); await has('スマホに保存しました');
  // 今日の日報：前回の内容を呼び出す
  await tap('今日の日報を書く'); ok(no('書きかけの日報'), '保存後も書きかけが残る');
  ok((await el('anzen-0-p')).value === '見本　二郎', '実施者が引き継がれない');
  await type('naiyo', '先に書いた内容');
  await tap('前回の日報を写す'); await has('前回の日報の内容に置き換えますか'); await tap('置き換える'); await has('前回の日報の内容を入れました');
  ok([...document.querySelectorAll('details')].every(d => !d.open), '必要なときだけの欄が最初から開いている');
  ok((await el('kyouryoku-1-n')).value === '手で入れた業者' && (await el('kikai-0-w')).value === '月極', '前回の内容が入らない');
  ok((await el('naiyo')).value.startsWith('掘削工　No.1～No.2') && document.body.innerText.includes('様式の行：3／10'), '前回の内容（文章）が入らない');
  ok((await el('anzen-1-a')).value === '足場の点検' && (await el('hito-3')).value === '残業 1.0H', '前回の安全管理・作業者が入らない');
  ok((await el('tenki')).value === '' && !document.getElementById('kotei-0-a') && (await el('gaibu')).value === '', '天気や検査まで写った');
  ok(!Store.get('draft-new-' + Store.sites[0].i).kotei.length, '書きかけに検査が入った');
  ok(!document.getElementById('kikai-1-n'), '空の行が保存された');
  await type('tenki', '曇'); await type('naiyo', '=1+1');
  await type('date', day(1)); await has('もう保存されています'); await tap('日報を保存する'); await has('日付を変えるか');
  await type('date', day(-1)); await tap('日報を保存する'); await has('先の日付');
  await type('date', Core.today());
  await type('naiyo', Array(11).fill('行').join('\n')); await tap('日報を保存する'); await has('様式の欄（10行）に入りません');
  await type('naiyo', '=1+1');
  await tap('日報を保存する'); await has('今日の日報を見る');
  // 途中で作業所の情報を変える：前の日報は変わらない
  await tap('作業所の情報を変える'); await type('s-dairinin', '見本　三郎'); await tap('保存する'); await has('現場代理人：見本　三郎');
  ok(Store.recs.every(r => r.sagyosho.dairinin === '見本　二郎'), '前の日報まで変わった');
  await tap('別の日の日報を書く'); ok((await el('date')).value === '', '別の日なのに今日が入る');
  ok((await el('s-dairinin')).value === '見本　三郎', '変えた情報が次の日報に入らない');
  // 提出
  await tap('‹ 戻る'); await tap('本社に提出する（未提出 2件）'); await has('nippo@example.com');
  await tap('メールで提出（2件）'); await wait(() => shared, '共有');
  out.data = await shared.files[0].text(); out.file = shared.files[0].name; out.title = shared.title; out.text = shared.text;
  await tap('送信できた'); await has('2件を提出済みにしました'); ok(no('未提出'), '提出後も未提出が残る');
  // 直すと、もう一度未提出になる
  await tap('(建設)見本一号線'); await tap('今日の日報を見る'); await has('提出済みです');
  ok(find('前回の日報を写す').textContent.includes(Core.jpDate(day(1))), '前回の日付が違う');
  await type('tenki', '雨'); await tap('日報を保存する'); await has('未提出 1件');
  await Store.open(); ok(Store.recs.length === 2 && Store.sites.length === 1, '読み直すと数が違う');
  // 名簿：古い用紙は断る、2枚に分かれた用紙は順番どおり
  const r = { v: 1, a: 'nippo', u: 10, p: [2, 2], c: '', m: '', k: ['後'], g: [], j: [], q: [] };
  const two = Core.merge(Core.merge(null, r), { ...r, p: [1, 2], k: ['先'] });
  ok(two.k.join() === '先,後' && two.got === 2, '2枚の用紙の順番');
  let old = false; try { Core.merge(reg(), r); } catch (e) { old = true; } ok(old, '古い用紙を受け付けた');
} catch (e) { ng.push(e.message); }
return { ...out, ng, errs: window.errs };
