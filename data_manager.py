"""
data_manager.py
---------------
Central data layer for the AL-MANSURIYA Gas & Condensate Technical HUD.
Reads / writes all data from mansuriya_data.xlsx.
Supports full Excel replacement via upload.
"""

import pandas as pd
import numpy as np
from pathlib import Path
from datetime import datetime
import shutil
import io

EXCEL_PATH = Path(__file__).parent / "mansuriya_data.xlsx"


# ─────────────────────────────────────────────────────────────────────────────
# Internal helpers
# ─────────────────────────────────────────────────────────────────────────────

def _read_sheet(sheet: str, header: int = 0) -> pd.DataFrame:
    try:
        return pd.read_excel(EXCEL_PATH, sheet_name=sheet, header=header)
    except Exception:
        return pd.DataFrame()


def _safe(df, row, col, default=None):
    try:
        return df.iloc[row, col]
    except Exception:
        return default


# ─────────────────────────────────────────────────────────────────────────────
# Config / Key-Value store (Config sheet)
# ─────────────────────────────────────────────────────────────────────────────

def _load_config() -> dict:
    df = _read_sheet("Config", header=1)
    cfg = {}
    for _, row in df.iterrows():
        k = str(row.iloc[0]).strip() if pd.notna(row.iloc[0]) else ""
        v = str(row.iloc[1]).strip() if pd.notna(row.iloc[1]) else ""
        if k and k != "nan":
            cfg[k] = v
    return cfg


def _cfg(key: str, default=None):
    return _load_config().get(key, default)


# ─────────────────────────────────────────────────────────────────────────────
# Public API — load_data()
# ─────────────────────────────────────────────────────────────────────────────

def load_data() -> dict:
    """
    Returns a unified data dictionary used by app.py.
    Structure:
        data["info"]        – field / drilling info dict
        data["kpi"]         – top KPI values dict (gas-condensate focused)
        data["pvt"]         – PVT / fluid properties dict
        data["production"]  – pd.DataFrame (daily gas & condensate production)
        data["wells"]       – pd.DataFrame (well database)
        data["drilling"]    – pd.DataFrame (drilling events log)
        data["reservoir"]   – pd.DataFrame (formation properties)
        data["dst"]         – pd.DataFrame (DST results)
        data["alerts"]      – pd.DataFrame (alerts & decisions)
        data["field_kpi"]   – pd.DataFrame (KPI table for gauges)
    """
    data = {}

    # ── Field Info ─────────────────────────────────────────────────────────
    data["info"] = {
        "field_name":  _cfg("info.field_name",  "Al-Mansuriya"),
        "country":     _cfg("info.country",     "Iraq"),
        "operator":    _cfg("info.operator",    "NMF"),
        "depth":       _cfg("info.depth",       "N/A"),
        "operation":   _cfg("info.operation",   "N/A"),
        "rop":         _cfg("info.rop",         "N/A"),
        "target_td":   _cfg("info.target_td",   "N/A"),
        "location":    _cfg("info.location",    "Diyala, Iraq"),
        "block":       _cfg("info.block",       "N/A"),
    }

    # ── KPI (Gas-Condensate Primary) ────────────────────────────────────────
    data["kpi"] = {
        "total_gas":        float(_cfg("kpi.total_gas",        "0")),   # MMSCFD
        "total_condensate": float(_cfg("kpi.total_condensate", "0")),   # BBL/D
        "total_ngl":        float(_cfg("kpi.total_ngl",        "0")),   # BBL/D
        "cgr":              float(_cfg("kpi.cgr",              "0")),   # BBL/MMSCF
        "res_pressure":     float(_cfg("kpi.res_pressure",     "0")),   # PSI
        "wellhead_pressure":float(_cfg("kpi.wellhead_pressure","0")),   # PSI
        "h2s_pct":          float(_cfg("kpi.h2s_pct",          "0")),   # %
        "co2_pct":          float(_cfg("kpi.co2_pct",          "0")),   # %
        "active_wells":     int(float(_cfg("kpi.active_wells", "0"))),
        "uptime":           float(_cfg("kpi.uptime",           "0")),   # %
        "water_production": float(_cfg("kpi.water_production", "0")),   # BBL/D
        "critical":         int(float(_cfg("alerts.count_critical", "0"))),
        "warning":          int(float(_cfg("alerts.count_warning",  "0"))),
    }

    # ── PVT (Gas Condensate) ────────────────────────────────────────────────
    data["pvt"] = {
        "gas_gravity":      float(_cfg("pvt.gas_gravity",      "0")),   # (air=1)
        "condensate_api":   float(_cfg("pvt.condensate_api",   "0")),   # °API
        "cgr":              float(_cfg("pvt.cgr",              "0")),   # BBL/MMSCF
        "dew_point":        float(_cfg("pvt.dew_point",        "0")),   # PSI
        "res_temp":         float(_cfg("pvt.res_temp",         "0")),   # °C
        "init_pressure":    float(_cfg("pvt.init_pressure",    "0")),   # PSI
        "h2s_pct":          float(_cfg("pvt.h2s_pct",          "0")),   # mol%
        "co2_pct":          float(_cfg("pvt.co2_pct",          "0")),   # mol%
        "n2_pct":           float(_cfg("pvt.n2_pct",           "0")),   # mol%
        "c1_pct":           float(_cfg("pvt.c1_pct",           "0")),   # mol% Methane
        "z_factor":         float(_cfg("pvt.z_factor",         "0")),   # Gas compressibility
        "gas_fvf":          float(_cfg("pvt.gas_fvf",          "0")),   # Bg (RCF/SCF)
        "viscosity_gas":    float(_cfg("pvt.viscosity_gas",    "0")),   # cp
        "ngl_yield":        float(_cfg("pvt.ngl_yield",        "0")),   # BBL/MMSCF
    }

    # ── Production DataFrame ───────────────────────────────────────────────
    try:
        df_prod = pd.read_excel(EXCEL_PATH, sheet_name="Production", header=2)
        df_prod.columns = [str(c).strip() for c in df_prod.columns]
        df_prod = df_prod[pd.notna(df_prod.iloc[:, 0])]
        df_prod = df_prod[df_prod.iloc[:, 0].astype(str).str.match(r"\d{4}-\d{2}-\d{2}")]
        df_prod = df_prod.rename(columns={
            df_prod.columns[0]: "date",
            df_prod.columns[1]: "gas_mmscfd",
            df_prod.columns[2]: "condensate_bbl",
            df_prod.columns[3]: "ngl_bbl",
            df_prod.columns[4]: "water_bbl",
            df_prod.columns[5]: "cgr",
            df_prod.columns[6]: "wellhead_pressure",
            df_prod.columns[7]: "cum_gas",
        })
        df_prod["date"] = pd.to_datetime(df_prod["date"])
        for col in ["gas_mmscfd","condensate_bbl","ngl_bbl","water_bbl","cgr","wellhead_pressure","cum_gas"]:
            df_prod[col] = pd.to_numeric(df_prod[col], errors="coerce")
        data["production"] = df_prod.dropna(subset=["gas_mmscfd"]).reset_index(drop=True)
    except Exception:
        data["production"] = pd.DataFrame()

    # ── Wells DataFrame ────────────────────────────────────────────────────
    try:
        df_w = pd.read_excel(EXCEL_PATH, sheet_name="WellData", header=2)
        df_w.columns = [str(c).strip() for c in df_w.columns]
        df_w = df_w[df_w.iloc[:, 0].astype(str).str.startswith("MNS")]
        df_w = df_w.rename(columns={
            df_w.columns[0]:  "well_id",
            df_w.columns[1]:  "status",
            df_w.columns[2]:  "type",
            df_w.columns[3]:  "depth_m",
            df_w.columns[4]:  "formation",
            df_w.columns[5]:  "gas_mmscfd",
            df_w.columns[6]:  "condensate_bbl",
            df_w.columns[7]:  "whp_psi",
            df_w.columns[8]:  "cgr",
            df_w.columns[9]:  "h2s_pct",
            df_w.columns[10]: "last_op",
        })
        data["wells"] = df_w.reset_index(drop=True)
    except Exception:
        data["wells"] = pd.DataFrame()

    # ── Drilling Events ────────────────────────────────────────────────────
    try:
        df_d = pd.read_excel(EXCEL_PATH, sheet_name="Drilling", header=13)
        df_d.columns = [str(c).strip() for c in df_d.columns]
        df_d = df_d.dropna(how="all").reset_index(drop=True)
        data["drilling"] = df_d
    except Exception:
        data["drilling"] = pd.DataFrame()

    # ── Reservoir / Formations ─────────────────────────────────────────────
    try:
        df_r = pd.read_excel(EXCEL_PATH, sheet_name="Reservoir", header=2)
        df_r.columns = [str(c).strip() for c in df_r.columns]
        df_r = df_r[pd.notna(df_r.iloc[:, 0])].reset_index(drop=True)
        data["reservoir"] = df_r.head(8)
    except Exception:
        data["reservoir"] = pd.DataFrame()

    # ── DST Results ────────────────────────────────────────────────────────
    try:
        df_dst = pd.read_excel(EXCEL_PATH, sheet_name="Reservoir", header=13)
        df_dst.columns = [str(c).strip() for c in df_dst.columns]
        df_dst = df_dst.dropna(how="all").reset_index(drop=True)
        data["dst"] = df_dst
    except Exception:
        data["dst"] = pd.DataFrame()

    # ── Alerts ─────────────────────────────────────────────────────────────
    try:
        df_a = pd.read_excel(EXCEL_PATH, sheet_name="Alerts_Decisions", header=2)
        df_a.columns = [str(c).strip() for c in df_a.columns]
        df_a = df_a.dropna(how="all").reset_index(drop=True)
        data["alerts"] = df_a
    except Exception:
        data["alerts"] = pd.DataFrame()

    # ── Field KPI Table ────────────────────────────────────────────────────
    try:
        df_kpi = pd.read_excel(EXCEL_PATH, sheet_name="FieldInfo", header=3)
        df_kpi.columns = [str(c).strip() for c in df_kpi.columns]
        df_kpi = df_kpi.dropna(how="all").reset_index(drop=True)
        data["field_kpi"] = df_kpi
    except Exception:
        data["field_kpi"] = pd.DataFrame()

    return data


# ─────────────────────────────────────────────────────────────────────────────
# Public API — save_data()
# ─────────────────────────────────────────────────────────────────────────────

def save_data(updates: dict) -> bool:
    """Write key-value pairs back to the Config sheet."""
    try:
        from openpyxl import load_workbook
        wb = load_workbook(EXCEL_PATH)
        ws = wb["Config"]
        key_row = {}
        for row in ws.iter_rows(min_row=3):
            k = str(row[0].value).strip() if row[0].value else ""
            if k and k != "nan":
                key_row[k] = row[0].row
        for key, value in updates.items():
            if key in key_row:
                ws.cell(row=key_row[key], column=2).value = str(value)
            else:
                next_row = ws.max_row + 1
                ws.cell(row=next_row, column=1).value = key
                ws.cell(row=next_row, column=2).value = str(value)
        wb.save(EXCEL_PATH)
        return True
    except Exception as e:
        print(f"[data_manager] save_data error: {e}")
        return False


# ─────────────────────────────────────────────────────────────────────────────
# Public API — replace_excel() — Excel Upload Feature
# ─────────────────────────────────────────────────────────────────────────────

def replace_excel(uploaded_file) -> tuple[bool, str]:
    """
    Replace the current data Excel file with an uploaded one.
    Validates required sheets before replacing.
    Returns (success: bool, message: str)
    """
    REQUIRED_SHEETS = {"Config", "Production", "WellData", "Reservoir", "Alerts_Decisions"}
    try:
        content = uploaded_file.read()
        xls = pd.ExcelFile(io.BytesIO(content))
        found_sheets = set(xls.sheet_names)
        missing = REQUIRED_SHEETS - found_sheets
        if missing:
            return False, f"ملف غير صالح — الأوراق المفقودة: {', '.join(missing)}"

        # Backup current file
        backup_path = EXCEL_PATH.with_suffix(".bak.xlsx")
        if EXCEL_PATH.exists():
            shutil.copy2(EXCEL_PATH, backup_path)

        # Write new file
        with open(EXCEL_PATH, "wb") as f:
            f.write(content)

        return True, f"✅ تم رفع الملف بنجاح ({len(content)/1024:.1f} KB) — الأوراق: {', '.join(found_sheets)}"
    except Exception as e:
        return False, f"❌ خطأ في رفع الملف: {e}"


def restore_backup() -> tuple[bool, str]:
    """Restore the previous backup Excel file."""
    backup_path = EXCEL_PATH.with_suffix(".bak.xlsx")
    if not backup_path.exists():
        return False, "لا يوجد ملف احتياطي."
    shutil.copy2(backup_path, EXCEL_PATH)
    return True, "✅ تم استعادة الملف الاحتياطي."


def get_excel_info() -> dict:
    """Return metadata about the current Excel file."""
    if not EXCEL_PATH.exists():
        return {"exists": False}
    try:
        xls = pd.ExcelFile(EXCEL_PATH)
        stat = EXCEL_PATH.stat()
        return {
            "exists": True,
            "sheets": xls.sheet_names,
            "size_kb": round(stat.st_size / 1024, 1),
            "modified": datetime.fromtimestamp(stat.st_mtime).strftime("%Y-%m-%d %H:%M"),
            "path": str(EXCEL_PATH),
        }
    except Exception as e:
        return {"exists": True, "error": str(e)}


# ─────────────────────────────────────────────────────────────────────────────
# Convenience helpers used by app.py
# ─────────────────────────────────────────────────────────────────────────────

def get_production_summary(df: pd.DataFrame) -> dict:
    """30-day rolling averages and totals for gas-condensate."""
    if df.empty:
        return {}
    last30 = df.tail(30)
    return {
        "avg_gas_30d":         round(last30["gas_mmscfd"].mean(), 2),
        "avg_condensate_30d":  round(last30["condensate_bbl"].mean(), 0),
        "avg_ngl_30d":         round(last30["ngl_bbl"].mean(), 0) if "ngl_bbl" in last30 else 0,
        "cum_gas_total":       round(df["gas_mmscfd"].sum(), 1),
        "peak_gas":            round(df["gas_mmscfd"].max(), 2),
        "avg_cgr_30d":         round(last30["cgr"].mean(), 1) if "cgr" in last30 else 0,
        "latest_date":         df["date"].max().strftime("%Y-%m-%d") if not df.empty else "N/A",
    }


def get_well_summary(df: pd.DataFrame) -> dict:
    """Count wells by status."""
    if df.empty:
        return {"producers": 0, "injectors": 0, "shut_in": 0}
    return {
        "producers":  int((df["status"] == "Producer").sum()),
        "injectors":  int((df["status"] == "Injector").sum()),
        "shut_in":    int((df["status"] == "Shut-In").sum()),
    }


def get_alert_counts(df: pd.DataFrame) -> dict:
    """Count alerts by priority."""
    if df.empty:
        return {"critical": 0, "warning": 0, "info": 0}
    p = df.iloc[:, 0].astype(str).str.upper()
    return {
        "critical": int((p == "CRITICAL").sum()),
        "warning":  int((p == "WARNING").sum()),
        "info":     int((p == "INFO").sum()),
    }
