# -*- mode: python ; coding: utf-8 -*-
"""PyInstaller 打包脚本：单文件 exe，内置 Playwright 驱动。

打包命令：
    .venv\\Scripts\\pyinstaller.exe app.spec --noconfirm --clean
"""
from PyInstaller.utils.hooks import collect_all

datas, binaries, hiddenimports = collect_all("playwright")

a = Analysis(
    ["main.py"],
    pathex=[],
    binaries=binaries,
    datas=datas,
    hiddenimports=hiddenimports,
    hookspath=[],
    runtime_hooks=[],
    excludes=["pytest", "numpy", "PIL", "setuptools", "pip"],
    noarchive=False,
)
pyz = PYZ(a.pure)

exe = EXE(
    pyz,
    a.scripts,
    a.binaries,
    a.datas,
    [],
    name="抖音续火花",
    debug=False,
    bootloader_ignore_signals=False,
    strip=False,
    upx=False,
    runtime_tmpdir=None,
    console=False,
    disable_windowed_traceback=False,
    icon="app.ico",
)
