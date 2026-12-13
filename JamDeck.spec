# -*- mode: python ; coding: utf-8 -*-

# itch-dl artık uygulamaya GÖMÜLÜ: indirme harici "itch-dl" CLI'ına shell-out
# etmek yerine, frozen exe kendini "__itch-dl__" argümanıyla yeniden çağırıp
# bundled itch_dl.cli.run()'ı çalıştırır (her sistemde çalışır, pip kurulumu gerekmez).
from PyInstaller.utils.hooks import collect_submodules, collect_data_files

_hidden = (collect_submodules('itch_dl')
           + collect_submodules('bs4')
           + ['lxml.etree', 'lxml._elementpath', 'tqdm', 'requests', 'certifi'])
_datas = [('frontend', 'frontend')] + collect_data_files('certifi')

# Uygulamanın KULLANMADIĞI paketler. PyInstaller, bağımlılıkların isteğe bağlı
# importlarını izleyerek derleme makinesinde kurulu ne varsa içeri çeker
# (tqdm → pandas → numba/llvmlite, botocore, sqlalchemy…). Bunlar pakete ~170 MB
# ekliyordu. Buraya yalnız hiçbir çalışma yolunda import edilmeyenler yazılır;
# derleme sonrası tools/bundle_check.py listeyi doğrular.
_excludes = [
    # sayısal yığın (tqdm ve PIL'in isteğe bağlı importları)
    'numba', 'llvmlite', 'pandas', 'numpy', 'scipy', 'matplotlib',
    # bulut / veritabanı / dosya sistemi soyutlamaları (pandas'ın isteğe bağlıları)
    'botocore', 'boto3', 's3transfer', 'fsspec', 'sqlalchemy', 'sqlite3', '_sqlite3',
    'greenlet', 'xlsxwriter',
    # asenkron HTTP yığını (hiçbir bağımlılığımız kullanmıyor)
    'aiohttp', 'yarl', 'multidict', 'propcache', 'frozenlist', 'aiosignal',
    'aiohappyeyeballs', 'httpx', 'httpcore', 'h11', 'h2', 'hpack', 'hyperframe',
    'anyio', 'sniffio', 'gunicorn', 'dns', 'email_validator',
    # doğrulama / ayar kitaplıkları
    'pydantic', 'pydantic_core', 'pydantic_settings', 'annotated_types',
    'typing_inspection', 'dotenv', 'yaml',
    # terminal süsü, şablon, etkileşimli kabuk
    'pygments', 'rich', 'markdown_it', 'mdurl', 'IPython', 'jinja2', 'markupsafe',
    # görüntü işleme: openpyxl yalnız rapora resim gömerken ister, biz gömmüyoruz
    'PIL', 'olefile',
    # paketleme ve test araçları
    'setuptools', 'pkg_resources', 'pytest',
    # pywin32'nin COM ve MFC katmanı (pywebview pythonnet kullanır)
    'win32com', 'pythoncom', 'win32ui', 'pywin', 'win32traceutil',
]


a = Analysis(
    ['main.py'],
    pathex=[],
    binaries=[],
    datas=_datas,
    hiddenimports=_hidden,
    hookspath=[],
    hooksconfig={},
    runtime_hooks=[],
    excludes=_excludes,
    noarchive=False,
    optimize=0,
)
pyz = PYZ(a.pure)

exe = EXE(
    pyz,
    a.scripts,
    [],
    exclude_binaries=True,
    name='JamDeck',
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
    icon=['JamDeck.ico'],
    version='version_info.txt',
)
coll = COLLECT(
    exe,
    a.binaries,
    a.datas,
    strip=False,
    upx=True,
    upx_exclude=[],
    name='JamDeck',
)
