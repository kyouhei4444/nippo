# -*- coding: utf-8 -*-
"""Python の入っていないパソコンでも動く「作業日報アプリ.exe」を作る。
    pip install pyinstaller openpyxl segno pillow
    python pc/build.py   →  pc/作業日報アプリ.exe と、社内配布用の release/作業日報アプリ.zip
会社の様式が中に入るので、GitHub などで一般に公開しない。"""
import shutil
import subprocess
import sys
import tempfile
import zipfile
from pathlib import Path

PC = Path(__file__).resolve().parent
ROOT = PC.parent
EXE = PC / '作業日報アプリ.exe'

if not (PC / 'youshiki' / 'nippo.xlsx').exists():
    sys.exit('様式 youshiki/nippo.xlsx がありません。先に make_youshiki.py で作ってください。')
tmp = Path(tempfile.mkdtemp())
datas = {PC / 'web': 'web', PC / 'youshiki' / 'nippo.xlsx': 'youshiki', ROOT / 'icons' / 'icon-192.png': 'icons'}
cmd = [sys.executable, '-m', 'PyInstaller', '--noconfirm', '--log-level', 'WARN', '--onefile', '--windowed', '--noupx',
       '--name', 'sagyo-nippo', '--icon', str(ROOT / 'icons' / 'app.ico'),
       '--distpath', str(tmp / 'dist'), '--workpath', str(tmp / 'work'), '--specpath', str(tmp)]
for src, dst in datas.items():
    cmd += ['--add-data', f'{src};{dst}']
for m in ('openpyxl', 'et_xmlfile', 'segno', 'pillow', 'xlrd'):          # 使った部品の使用許諾も一緒に入れる
    cmd += ['--copy-metadata', m]
for m in ('numpy', 'lxml', 'cv2', 'pandas', 'matplotlib', 'tkinter'):   # openpyxl などが任意で使うだけの大きな部品
    cmd += ['--exclude-module', m]
subprocess.run(cmd + [str(PC / 'app.py')], check=True)
shutil.copy2(tmp / 'dist' / 'sagyo-nippo.exe', EXE)
shutil.rmtree(tmp, ignore_errors=True)
print(f'できました: {EXE}（{EXE.stat().st_size / 1e6:.1f} MB）')

ZIP = ROOT / 'release' / '作業日報アプリ.zip'
ZIP.parent.mkdir(exist_ok=True)
with zipfile.ZipFile(ZIP, 'w', zipfile.ZIP_DEFLATED) as z:
    for f in (EXE, PC / 'はじめにお読みください.txt'):
        z.write(f, f'作業日報アプリ/{f.name}')
print('できました:', ZIP)
