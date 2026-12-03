# -*- mode: python ; coding: utf-8 -*-
"""开箱即用版：onedir 打包 + 内置 Chromium。

朋友机器不需要装 Chrome / Edge，解压后双击 exe 即可。

打包命令：
    .venv\\Scripts\\pyinstaller.exe app-bundle.spec --noconfirm --clean --distpath dist_bundle
"""
import os

from PyInstaller.utils.hooks import collect_all

datas, binaries, hiddenimports = collect_all("playwright")

# 当前 Playwright(1.65.3) 对应的 Chromium；换版本时改这里的 revision
PW_REV = "chromium-1255"
PW_DIR = os.path.join(os.environ["LOCALAPPDATA"], "ms-playwright", PW_REV)
datas += [(PW_DIR, "ms-playwright/" + PW_REV)]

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
    [],
    exclude_binaries=True,
    name="抖音续火花",
    debug=False,
    bootloader_ignore_signals=False,
    strip=False,
    upx=False,
    console=False,
    disable_windowed_traceback=False,
    icon="app.ico",
)

coll = COLLECT(
    exe,
    a.binaries,
    a.datas,
    strip=False,
    upx=False,
    name="抖音续火花",
)
