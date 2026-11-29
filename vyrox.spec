# -*- mode: python ; coding: utf-8 -*-
"""
PyInstaller Spec file for VYROX Voice Studio.
Bundles the application into a standalone Windows desktop distribution.
Keeps models and voices external in models/ and voices/ for modularity.
Collects data and binary dependencies for all neural TTS & phonemizer libraries.
"""
import os
import sys
from PyInstaller.utils.hooks import collect_all

block_cipher = None
ROOT_DIR = os.path.abspath(SPECPATH)

datas = [
    (os.path.join(ROOT_DIR, 'config', 'default_settings.json'), 'config'),
]
binaries = []
hiddenimports = [
    'PySide6.QtCore',
    'PySide6.QtGui',
    'PySide6.QtWidgets',
    'PySide6.QtMultimedia',
    'onnxruntime',
    'soundfile',
    'numpy',
    'scipy',
    'scipy.signal',
    'torch',
    'sqlite3',
    'safetensors',
    'safetensors.torch',
]

# Packages whose data files and internal modules must be bundled
collect_packages = [
    'kokoro_onnx',
    'espeakng_loader',
    'phonemizer',
    'language_tags',
    'segments',
    'csvw',
    'isodate',
    'rdflib',
    'babel',
    'safetensors',
]

for pkg in collect_packages:
    pkg_datas, pkg_binaries, pkg_hiddenimports = collect_all(pkg)
    datas += pkg_datas
    binaries += pkg_binaries
    hiddenimports += pkg_hiddenimports

a = Analysis(
    ['run.py'],
    pathex=[ROOT_DIR],
    binaries=binaries,
    datas=datas,
    hiddenimports=hiddenimports,
    hookspath=[],
    hooksconfig={},
    runtime_hooks=[],
    excludes=[
        'tkinter', 'matplotlib', 'pandas', 'IPython',
        'transformers', 'tokenizers',
        'pytest', 'sklearn', 'sympy', 'jinja2', 'pyarrow', 'dask', 'numba', 'llvmlite', 'rich', 'lxml', 'opentelemetry'
    ],
    win_no_prefer_redirects=False,
    win_private_assemblies=False,
    cipher=block_cipher,
    noarchive=False,
)

pyz = PYZ(a.pure, a.zipped_data, cipher=block_cipher)

exe = EXE(
    pyz,
    a.scripts,
    [],
    exclude_binaries=True,
    name='VYROX-Voice-Studio',
    debug=False,
    bootloader_ignore_signals=False,
    strip=False,
    upx=False,
    console=False,  # Windowed GUI mode
    disable_windowed_traceback=False,
    argv_emulation=False,
    target_arch=None,
    codesign_identity=None,
    entitlements_file=None,
)

coll = COLLECT(
    exe,
    a.binaries,
    a.zipfiles,
    a.datas,
    strip=False,
    upx=False,
    upx_exclude=[],
    name='VYROX-Voice-Studio',
)
