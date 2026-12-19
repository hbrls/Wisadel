# -*- mode: python ; coding: utf-8 -*-

import os


a = Analysis(
    ['main.py'],
    pathex=[os.path.abspath('.')],
    binaries=[],
    datas=[('assets', 'assets')],
    hiddenimports=[],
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
    name='TypeMore',
    debug=False,
    bootloader_ignore_signals=False,
    strip=False,
    upx=True,
    console=False,
    disable_windowed_traceback=False,
    argv_emulation=False,
    target_arch=None,
    codesign_identity=None,
    entitlements_file=None,
    icon=['assets/typemore.icns'],
)
coll = COLLECT(
    exe,
    a.binaries,
    a.datas,
    strip=False,
    upx=True,
    upx_exclude=[],
    name='TypeMore',
)
app = BUNDLE(
    coll,
    name='TypeMore.app',
    icon='assets/typemore.icns',
    bundle_identifier='com.lisitede.typemore',
    info_plist={
        'CFBundleName': 'TypeMore',
        'CFBundleDisplayName': 'TypeMore',
        'CFBundleVersion': '1',
        'LSMultipleInstancesProhibited': True,
        'LSUIElement': True,
        'NSAccessibilityUsageDescription': 'TypeMore 需要辅助功能权限，以便将手机发送的文字写入当前焦点输入元素。',
    },
)
