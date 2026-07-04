# -*- mode: python ; coding: utf-8 -*-
from PyInstaller.utils.hooks import collect_data_files

datas = [('scraper_logs', '.'), ('autosaves', '.')]
datas += collect_data_files('selenium')
datas += collect_data_files('chromedriver_autoinstaller')


a = Analysis(
    ['company_scraper.py'],
    pathex=[],
    binaries=[],
    datas=datas,
    hiddenimports=['pandas', 'openpyxl', 'requests', 'bs4', 'selenium', 'chromedriver_autoinstaller', 'concurrent.futures', 'tkinter', 'tkinter.ttk', 'tkinter.filedialog', 'PIL', 'shutil'],
    hookspath=[],
    hooksconfig={},
    runtime_hooks=[],
    excludes=[],
    noarchive=False,
    optimize=0,
)
pyz = PYZ(a.pure)

exe = EXE(
    pyz,
    a.scripts,
    [],
    exclude_binaries=True,
    name='DazuScraper',
    debug=False,
    bootloader_ignore_signals=False,
    strip=False,
    upx=True,
    console=False,
    disable_windowed_traceback=False,
    argv_emulation=False,
    target_arch='arm64',
    codesign_identity=None,
    entitlements_file=None,
    icon=['CompanyScraper.icns'],
)
coll = COLLECT(
    exe,
    a.binaries,
    a.datas,
    strip=False,
    upx=True,
    upx_exclude=[],
    name='DazuScraper',
)
app = BUNDLE(
    coll,
    name='DazuScraper.app',
    icon='CompanyScraper.icns',
    bundle_identifier='com.dazu.scraper.app',
)
