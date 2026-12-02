# -*- mode: python ; coding: utf-8 -*-
from glob import glob
from pathlib import Path

SPEC_DIR = Path(SPECPATH).resolve()
ROOT = next(
    (
        parent
        for parent in (SPEC_DIR, *SPEC_DIR.parents)
        if (parent / "pyproject.toml").is_file()
        and (parent / "src" / "app" / "main.py").is_file()
    ),
    None,
)
if ROOT is None:
    raise RuntimeError("Could not locate the ERP repository root from the spec file.")

MIGRATIONS = ROOT / "src" / "app" / "infrastructure" / "database" / "migrations"
VOUCHER_TEMPLATE = (
    ROOT / "docs" / "templates" / "vouchers"
    / "Voucher New (2026_09_25 07_06_34 UTC).pdf"
)
VSH_LOGO = ROOT / "assets" / "vsh_logo.png.png"
HR_APPLICATION_FORM = ROOT / "docs" / "hr" / "VSH_Employee_Application_Form.docx"
BRANDING_ASSETS = ROOT / "assets" / "branding"
if not VOUCHER_TEMPLATE.is_file():
    raise RuntimeError(f"Voucher template not found: {VOUCHER_TEMPLATE}")
if not VSH_LOGO.is_file():
    raise RuntimeError(f"VSH logo not found: {VSH_LOGO}")
if not HR_APPLICATION_FORM.is_file():
    raise RuntimeError(f"Approved HR master not found: {HR_APPLICATION_FORM}")

datas = [
    (path, str(Path(path).parent.relative_to(ROOT)))
    for path in glob(str(MIGRATIONS / "*.sql"))
]
datas.extend(
    [
        (str(VOUCHER_TEMPLATE), "docs/templates/vouchers"),
        (str(VSH_LOGO), "assets"),
        (str(HR_APPLICATION_FORM), "docs/hr"),
    ]
)
datas.extend(
    (str(path), str(path.parent.relative_to(ROOT)))
    for path in BRANDING_ASSETS.rglob("*")
    if path.is_file()
)

a = Analysis(
    [str(ROOT / "src" / "app" / "main.py")],
    pathex=[str(ROOT)],
    datas=datas,
    hiddenimports=["psycopg_binary"],
)
pyz = PYZ(a.pure)
exe = EXE(pyz, a.scripts, [], exclude_binaries=True, name="ERPOffice", console=False)
coll = COLLECT(exe, a.binaries, a.datas, name="ERPOffice")
