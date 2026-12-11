# -*- coding: utf-8 -*-
"""架空のデータで日報の見本を作る（全部の欄を埋めた日と、ふだんの日）。
    python test/mihon.py <出力フォルダー>"""
import sys
from pathlib import Path

import openpyxl

sys.path.insert(0, str(Path(__file__).parent.parent / 'pc'))
import hyou

S = dict(name='(建設)見本一号線', no='99-01', shi='見本市', basho='見本町', shocho='見本　太郎',
         dairinin='試験　花子', houkoku='見本　太郎', shunin='仮名　次郎')
KY = ['危険予知活動', '「危険予知活動表」参照', '試験　花子']
FUTSU = dict(date='2026-04-01', tenki='晴　れ', sagyosho=S, sagyosha=[('見本　太郎', 1), ('試験　花子', 0.5)],
             naiyo=['掘削工　No.1～No.2'], ukeoi=[('見本土木', 3)], kikai=[('0.4BH', '見本リース', 1, '月極')], anzen=[KY])
ZENBU = dict(
    date='2026-12-31', tenki='晴れ　/　曇', sagyosho=S,
    sagyosha=[(f'見本　作業{i}', k) for i, k in enumerate([1, 0.5, '残業 0.5H', '早出 1.0H', '６分', 1, 1, 1, '残業 3.0H'], 1)],
    naiyo=[f'内容{i}行目　側溝の据付と埋戻し、舗装版の切断と取り壊し' for i in range(1, 11)],
    sonota=[f'その他{i}行目' for i in range(1, 4)],
    ukeoi=[(f'見本建材土木{i}', i) for i in range(1, 6)], jouyou=[(f'見本興業{i}', i) for i in range(1, 6)],
    kikai=[('ﾗﾌﾃﾚﾝｸﾚｰﾝ　25t', f'見本リース{i}', i, '月極') for i in range(1, 17)],
    shizai=[(f'敷鉄板{i}', '見本リース', f'{i}0枚') for i in range(1, 7)],
    gaibu=dict(text=['外部対応1行目', '外部対応2行目　近隣住民への説明'], hakkou=True),
    jisho=dict(text=['発生事象1行目', '発生事象2行目'], hakkou=False),
    kotei=[[f'工種{i}', '幅・高さ', f'No.{i}+10.0', '合格', '見本　太郎'] for i in range(1, 9)], kotei_biko=['備考1', '備考2'],
    koubai=[[f'見本資材{i}', '生コン', '18-8-40BB', '5.5m3', '適合', '見本　太郎'] for i in range(1, 9)], koubai_biko=['備考1', '備考2'],
    keisoku=[['レベル', f'00-70{i}', '丁張の設置', '異常なし', '見本　太郎'] for i in range(1, 4)], keisoku_biko=['備考1', '備考2'],
    anzen=[KY, ['地山・土留支保工の点検', '「地山掘削・土留支保工始業前点検表」参照', '見本　太郎'],
           ['現場内安全管理状況確認', '「工事現場内における安全管理状況報告書」参照', '見本　太郎'],
           ['新規入場者教育', '「新規入場者教育」参照', '見本　太郎']])

out = Path(sys.argv[1])
for fn, r in (('futsu', FUTSU), ('zenbu', ZENBU)):
    wb = openpyxl.load_workbook(hyou.YOUSHIKI)
    ws = wb.active
    ws.title = str(int(r['date'][-2:]))
    hyou.write_day(ws, r)
    wb.save(out / f'{fn}.xlsx')
for key, n in (('sagyosha', 10), ('ukeoi', 6), ('kikai', 17)):       # 入りきらないときは止まること
    try:
        hyou.write_day(openpyxl.load_workbook(hyou.YOUSHIKI).active, {**FUTSU, key: [('あ', 'い', 1, '') if key == 'kikai' else ('あ', 1)] * n})
    except ValueError as e:
        print('OK', e)
    else:
        raise SystemExit(f'NG {key} が止まらない')
