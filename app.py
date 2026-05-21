"""
app.py — AL-MANSURIYA Gas & Condensate Technical Committee HUD
Integrated Technical Operations Center — Diyala, Iraq
"""

import streamlit as st
import pandas as pd
import numpy as np
import plotly.graph_objects as go
import plotly.express as px
from pathlib import Path
from datetime import datetime
import io

from auth import check_password, is_admin, logout
from data_manager import (
    load_data, save_data,
    get_production_summary, get_well_summary, get_alert_counts,
    replace_excel, restore_backup, get_excel_info, _load_config
)
import base64, glob

# ─── Assets Helpers ────────────────────────────────────────────────────────────
ASSETS_DIR = Path(__file__).parent / "assets"

def _img_b64(path: Path) -> str | None:
    """Return base64-encoded image string for st.markdown <img> embedding."""
    try:
        ext = path.suffix.lower().lstrip(".")
        mime = {"jpg": "jpeg", "jpeg": "jpeg", "png": "png", "gif": "gif",
                "webp": "webp", "svg": "svg+xml"}.get(ext, "png")
        data = base64.b64encode(path.read_bytes()).decode()
        return f"data:image/{mime};base64,{data}"
    except Exception:
        return None

def get_asset(filename: str) -> Path | None:
    """Look for a specific file in the assets folder (case-insensitive stem)."""
    if not ASSETS_DIR.exists():
        return None
    stem = Path(filename).stem.lower()
    for ext in ("png","jpg","jpeg","gif","webp","svg"):
        # exact name first
        p = ASSETS_DIR / filename
        if p.exists():
            return p
        # case-insensitive stem match
        for p in ASSETS_DIR.glob(f"*.{ext}"):
            if p.stem.lower() == stem:
                return p
    return None

def get_assets_by_prefix(prefix: str) -> list[Path]:
    """Return all image files in assets/ whose name starts with *prefix* (sorted)."""
    if not ASSETS_DIR.exists():
        return []
    imgs = []
    for ext in ("png","jpg","jpeg","gif","webp"):
        imgs.extend(ASSETS_DIR.glob(f"{prefix}*.{ext}"))
        imgs.extend(ASSETS_DIR.glob(f"{prefix}*.{ext.upper()}"))
    return sorted(set(imgs))

def show_asset_image(path: Path, caption: str = "", height: str = "100%"):
    """Render an asset image inside the HUD style with click-to-zoom lightbox."""
    src = _img_b64(path)
    if src:
        import uuid as _uuid
        uid = _uuid.uuid4().hex[:8]
        cap_html = (f'<div style="font-family:\'Share Tech Mono\';font-size:9px;'
                    f'color:#7a6040;text-align:center;margin-top:4px;">{caption}</div>'
                    if caption else "")
        st.markdown(f"""
        <!-- ── Lightbox overlay ── -->
        <div id="lb_{uid}"
             onclick="document.getElementById('lb_{uid}').style.display='none'"
             style="display:none;position:fixed;top:0;left:0;width:100%;height:100%;
                    background:rgba(0,0,0,0.88);z-index:99999;
                    align-items:center;justify-content:center;cursor:zoom-out;
                    backdrop-filter:blur(6px);">
          <div style="position:relative;max-width:92vw;max-height:92vh;">
            <img src="{src}"
                 style="max-width:92vw;max-height:88vh;object-fit:contain;
                        border:2px solid rgba(255,157,0,0.5);border-radius:6px;
                        box-shadow:0 0 60px rgba(255,157,0,0.25);" />
            <div style="font-family:'Share Tech Mono';font-size:10px;color:#ff9d00;
                        text-align:center;margin-top:8px;letter-spacing:1px;">
              {caption if caption else path.name}
              &nbsp;|&nbsp; <span style="color:#7a6040;font-size:9px;">Click anywhere to close</span>
            </div>
          </div>
        </div>

        <!-- ── Thumbnail (click opens lightbox) ── -->
        <div style="text-align:center;">
          <img src="{src}"
               onclick="
                 var lb=document.getElementById('lb_{uid}');
                 lb.style.display='flex';
               "
               title="🔍 اضغط لتكبير الصورة — Click to zoom"
               style="max-width:100%;max-height:{height};
                      border:1px solid rgba(255,157,0,0.2);border-radius:3px;
                      object-fit:contain;cursor:zoom-in;
                      transition:transform 0.2s,box-shadow 0.2s;"
               onmouseover="this.style.transform='scale(1.02)';
                            this.style.boxShadow='0 0 18px rgba(255,157,0,0.35)'"
               onmouseout="this.style.transform='scale(1)';
                           this.style.boxShadow='none'" />
          <div style="font-family:'Share Tech Mono';font-size:8px;color:#4a3820;
                      text-align:center;margin-top:3px;letter-spacing:1px;">
            🔍 اضغط للتكبير
          </div>
          {cap_html}
        </div>
        """, unsafe_allow_html=True)

# ─── Page Config ──────────────────────────────────────────────────────────────
st.set_page_config(
    page_title="AL-MANSURIYA | Gas & Condensate HUD",
    layout="wide",
    initial_sidebar_state="expanded",
    page_icon="⛽",
)

# ─── Auth Gate ────────────────────────────────────────────────────────────────
if not check_password():
    st.stop()

# ─── Global CSS ───────────────────────────────────────────────────────────────
st.markdown("""
<style>
@import url('https://fonts.googleapis.com/css2?family=Orbitron:wght@400;700&family=Share+Tech+Mono&family=Rajdhani:wght@300;500;700&display=swap');

:root {
  --neon-amber: #ff9d00;
  --neon-cyan:  #00e8ff;
  --neon-red:   #ff3e3e;
  --neon-green: #00ff88;
  --neon-gold:  #ffd700;
  --panel-bg:   rgba(6,18,44,0.90);
  --dark:       #040e22;
  --accent:     #ff9d00;
}

html, body, [data-testid="stAppViewContainer"],
[data-testid="stMain"] {
  background: linear-gradient(160deg, #040e22 0%, #061428 55%, #07192f 100%) !important;
  color: #e8eef8 !important;
}
[data-testid="stSidebar"] { background: rgba(3,8,22,0.98) !important; border-right: 1px solid rgba(255,157,0,0.18); }
[data-testid="stHeader"] { background: transparent !important; }

/* ── Panels ── */
.hud-panel {
  background: var(--panel-bg);
  border: 1px solid rgba(255,157,0,0.18);
  border-radius: 4px;
  padding: 10px 12px;
  position: relative;
  backdrop-filter: blur(8px);
  margin-bottom: 14px;
  overflow: hidden;
}
.hud-panel::before {
  content:""; position:absolute; top:0; left:0;
  width:14px; height:14px;
  border-top:2px solid var(--neon-amber);
  border-left:2px solid var(--neon-amber);
}
.hud-panel::after {
  content:""; position:absolute; bottom:0; right:0;
  width:14px; height:14px;
  border-bottom:2px solid rgba(255,157,0,0.3);
  border-right:2px solid rgba(255,157,0,0.3);
}
.panel-label {
  font-family:'Orbitron',sans-serif;
  font-size:9px; color:var(--neon-amber);
  letter-spacing:2px; margin-bottom:8px;
  border-bottom:1px solid rgba(255,157,0,0.12);
  padding-bottom:4px;
}

/* ── KPI Bar ── */
.kpi-bar {
  display:flex; justify-content:space-between;
  background:rgba(255,157,0,0.04);
  padding:10px 14px;
  border:1px solid rgba(255,157,0,0.2);
  border-radius:4px; margin-bottom:14px;
  flex-wrap:wrap; gap:6px;
}
.kpi-item { text-align:center; flex:1; min-width:90px; padding:0 8px; border-right:1px solid rgba(255,255,255,0.07); }
.kpi-item:last-child { border-right:none; }
.kpi-val  { font-family:'Orbitron',sans-serif; color:var(--neon-amber); font-size:16px; line-height:1.2; }
.kpi-lbl  { font-size:8px; color:#7a6040; text-transform:uppercase; letter-spacing:1px; margin-top:2px; }
.kpi-delta{ font-size:9px; color:var(--neon-green); }
.kpi-warn { color:var(--neon-red) !important; }
.kpi-h2s  { color:#ff6060 !important; }

/* ── Alerts ── */
.alert-box { padding:6px 8px; font-size:10px; border-radius:3px; margin-bottom:5px; font-family:'Rajdhani',sans-serif; }
.alert-critical { background:rgba(255,62,62,0.15); border-left:3px solid var(--neon-red);   color:#ffaaaa; }
.alert-warning  { background:rgba(255,157,0,0.15); border-left:3px solid var(--neon-amber); color:#ffd580; }
.alert-info     { background:rgba(0,232,255,0.08); border-left:3px solid var(--neon-cyan);  color:#aaeeff; }

/* ── Status badges ── */
.badge { display:inline-block; padding:2px 8px; border-radius:10px; font-size:9px; font-weight:700; letter-spacing:1px; }
.badge-green { background:rgba(0,255,136,0.15); color:var(--neon-green); border:1px solid rgba(0,255,136,0.3); }
.badge-red   { background:rgba(255,62,62,0.15);  color:var(--neon-red);  border:1px solid rgba(255,62,62,0.3); }
.badge-amber { background:rgba(255,157,0,0.15);  color:var(--neon-amber);border:1px solid rgba(255,157,0,0.3); }

/* ── Tabs ── */
[data-testid="stTabs"] [role="tab"] {
  font-family:'Orbitron',sans-serif; font-size:9px; letter-spacing:1px;
  color:#7a6040 !important; background:transparent;
  border-bottom:2px solid transparent;
}
[data-testid="stTabs"] [role="tab"][aria-selected="true"] {
  color:var(--neon-amber) !important;
  border-bottom:2px solid var(--neon-amber);
}

/* ── Tables ── */
[data-testid="stDataFrame"] { border:1px solid rgba(255,157,0,0.12) !important; border-radius:4px; }
[data-testid="stDataFrame"] th { background:#081428 !important; color:var(--neon-amber) !important; font-size:10px; }
[data-testid="stDataFrame"] td { background:#040e22 !important; color:#e8eef8 !important; font-size:10px; }

/* ── Sidebar ── */
.sidebar-title { font-family:'Orbitron',sans-serif; color:var(--neon-amber); font-size:17px; letter-spacing:3px; margin-bottom:2px; }
.sidebar-sub   { font-size:8px; color:#7a6040; letter-spacing:2px; margin-bottom:14px; }

/* ── Metrics ── */
[data-testid="stMetric"] { background:rgba(8,18,32,0.7); border:1px solid rgba(255,157,0,0.12); border-radius:4px; padding:8px; }
[data-testid="stMetricLabel"] { font-family:'Share Tech Mono'; font-size:9px !important; color:#7a6040 !important; }
[data-testid="stMetricValue"] { font-family:'Orbitron'; color:var(--neon-amber) !important; font-size:15px !important; }

/* ── Upload Zone ── */
.upload-zone {
  border:2px dashed rgba(255,157,0,0.4); border-radius:6px;
  padding:20px; text-align:center;
  background:rgba(255,157,0,0.03); margin:10px 0;
}
.upload-zone:hover { border-color:rgba(255,157,0,0.7); }

/* ── Footer ── */
.hud-footer {
  display:flex; justify-content:space-between;
  font-family:'Share Tech Mono'; font-size:10px; color:#4a3820;
  border-top:1px solid rgba(255,157,0,0.1);
  padding:6px 2px; margin-top:10px; flex-wrap:wrap; gap:4px;
}

/* ── H2S Warning ── */
.h2s-warning {
  background:rgba(255,62,62,0.1); border:1px solid rgba(255,62,62,0.4);
  border-radius:4px; padding:6px 10px; font-size:10px;
  color:#ff8888; font-family:'Rajdhani',sans-serif; margin-bottom:8px;
}

/* Inputs */
[data-testid="stTextInput"] input, [data-testid="stNumberInput"] input {
  background: rgba(8,18,32,0.9) !important; color:#f0e8d0 !important;
  border:1px solid rgba(255,157,0,0.3) !important;
}
[data-testid="stButton"] button {
  font-family:'Orbitron',sans-serif; font-size:10px; letter-spacing:1px;
  background:rgba(255,157,0,0.1) !important;
  border:1px solid rgba(255,157,0,0.4) !important; color:var(--neon-amber) !important;
}
[data-testid="stButton"] button:hover {
  background:rgba(255,157,0,0.2) !important;
}
</style>
""", unsafe_allow_html=True)

# ─── Load All Data ─────────────────────────────────────────────────────────────
@st.cache_data(ttl=60)
def cached_load():
    return load_data()

data          = cached_load()
info          = data.get("info",        {})
kpi           = data.get("kpi",         {})
pvt           = data.get("pvt",         {})
df_prod       = data.get("production",  pd.DataFrame())
df_wells      = data.get("wells",       pd.DataFrame())
df_drilling   = data.get("drilling",    pd.DataFrame())
df_res        = data.get("reservoir",   pd.DataFrame())
df_alerts     = data.get("alerts",      pd.DataFrame())

prod_summary  = get_production_summary(df_prod)
well_summary  = get_well_summary(df_wells)
alert_counts  = get_alert_counts(df_alerts)
crit          = alert_counts.get("critical", 0)
warn          = alert_counts.get("warning", 0)
info_cnt      = alert_counts.get("info", 0)

# ─── Sidebar ──────────────────────────────────────────────────────────────────
with st.sidebar:
    st.markdown(f"""
    <div class="sidebar-title">AL-MANSURIYA</div>
    <div class="sidebar-sub">⛽ GAS & CONDENSATE — TECHNICAL CENTER</div>
    """, unsafe_allow_html=True)

    st.markdown(f"""
    <div style="font-family:'Share Tech Mono';font-size:10px;color:#7a6040;
         background:rgba(255,157,0,0.04);border:1px solid rgba(255,157,0,0.12);
         border-radius:3px;padding:6px;margin-bottom:12px;">
      👤 {st.session_state.get('display_name','Guest')}<br>
      🔒 {st.session_state.get('role','VIEWER')}<br>
      🕐 {datetime.now().strftime('%Y-%m-%d  %H:%M')}
    </div>
    """, unsafe_allow_html=True)

    # H2S Safety Notice
    h2s = kpi.get("h2s_pct", 0)
    if h2s > 0:
        h2s_color = "#ff3e3e" if h2s > 5 else "#ff9d00"
        st.markdown(f"""
        <div class="h2s-warning">
          ⚠️ H₂S DETECTED: <strong style="color:{h2s_color}">{h2s:.2f} mol%</strong><br>
          <span style="font-size:9px">PPE إلزامي — Safety Protocol Active</span>
        </div>
        """, unsafe_allow_html=True)

    st.markdown("**🌐 NAVIGATION**")
    menu = st.radio(
        "", ["🏠 Main Dashboard", "📈 Production Analytics", "🔬 Well Analytics",
             "🧪 Subsurface / PVT", "⚙️ Operations Center", "🔧 Data Manager"],
        label_visibility="collapsed"
    )

    st.markdown("---")
    st.markdown("**⚠️ ALERT SYSTEM**")
    st.markdown(f'<div class="alert-box alert-critical">🔴 CRITICAL ({crit}) — Pressure Decline</div>', unsafe_allow_html=True)
    st.markdown(f'<div class="alert-box alert-warning">🟡 WARNING ({warn}) — High CGR MNS-03</div>', unsafe_allow_html=True)
    st.markdown(f'<div class="alert-box alert-info">🔵 INFO ({info_cnt}) — DST Pending MNS-08</div>', unsafe_allow_html=True)

    st.markdown("---")
    c1, c2 = st.columns(2)
    with c1:
        if st.button("🔄 Refresh", use_container_width=True):
            st.cache_data.clear()
            st.rerun()
    with c2:
        if st.button("🚪 Logout", use_container_width=True):
            logout()


# ═══════════════════════════════════════════════════════════════════════════════
# PAGE: MAIN DASHBOARD
# ═══════════════════════════════════════════════════════════════════════════════
if "Main Dashboard" in menu:

    # ── Top KPI Bar ──────────────────────────────────────────────────────────
    co2_val = kpi.get("co2_pct", 0)
    st.markdown(f"""
    <div class="kpi-bar">
      <div class="kpi-item">
        <div class="kpi-lbl">Field Status</div>
        <div class="kpi-val" style="color:var(--neon-green);font-size:12px;">OPERATIONAL</div>
        <div class="kpi-delta">↑ {kpi.get('uptime',0):.1f}% uptime</div>
      </div>
      <div class="kpi-item">
        <div class="kpi-lbl">Gas Production</div>
        <div class="kpi-val">{kpi.get('total_gas',0):.2f}</div>
        <div class="kpi-lbl">MMSCFD</div>
      </div>
      <div class="kpi-item">
        <div class="kpi-lbl">Condensate</div>
        <div class="kpi-val">{kpi.get('total_condensate',0):,.0f}</div>
        <div class="kpi-lbl">BBL/D</div>
      </div>
      <div class="kpi-item">
        <div class="kpi-lbl">NGL</div>
        <div class="kpi-val">{kpi.get('total_ngl',0):,.0f}</div>
        <div class="kpi-lbl">BBL/D</div>
      </div>
      <div class="kpi-item">
        <div class="kpi-lbl">CGR</div>
        <div class="kpi-val">{kpi.get('cgr',0):.0f}</div>
        <div class="kpi-lbl">BBL/MMSCF</div>
      </div>
      <div class="kpi-item">
        <div class="kpi-lbl">Res. Pressure</div>
        <div class="kpi-val">{kpi.get('res_pressure',0):,.0f}</div>
        <div class="kpi-lbl">PSI</div>
      </div>
      <div class="kpi-item">
        <div class="kpi-lbl">H₂S</div>
        <div class="kpi-val {'kpi-h2s' if h2s>5 else ''}">{h2s:.2f}%</div>
        <div class="kpi-lbl">mol%</div>
      </div>
      <div class="kpi-item">
        <div class="kpi-lbl">CO₂</div>
        <div class="kpi-val" style="color:{'var(--neon-red)' if co2_val>5 else 'var(--neon-amber)'};">{co2_val:.2f}%</div>
        <div class="kpi-lbl">mol%</div>
      </div>
      <div class="kpi-item" style="border:none;">
        <div class="kpi-lbl">Active Wells</div>
        <div class="kpi-val">{kpi.get('active_wells',0)}</div>
        <div class="kpi-lbl">Producers</div>
      </div>
    </div>
    """, unsafe_allow_html=True)

    # ── Row 1 ─────────────────────────────────────────────────────────────────
    r1c1, r1c2, r1c3 = st.columns([1.6, 1, 1])

    # ── Panel: Field Structural Map ───────────────────────────────────────────
    with r1c1:
        st.markdown('<div class="hud-panel"><div class="panel-label">01 // FIELD STRUCTURAL MAP — DEPTH CONTOURS & FAULTS — AL-MANSURIYA</div>', unsafe_allow_html=True)

        # ── Try to load image from assets/ first ──────────────────────────
        _struct_img = get_asset("structural_map")
        if _struct_img:
            show_asset_image(_struct_img,
                             caption=f"📂 {_struct_img.name} — Structural Map (assets/)",
                             height="270px")
        else:
            # ── Fallback: generated synthetic contour ──────────────────────
            np.random.seed(7)
            x = np.linspace(0, 10, 25)
            y = np.linspace(0, 10, 25)
            X, Y = np.meshgrid(x, y)
            Z = (2850 - 250 * np.exp(-((X-5)**2 + (Y-5)**2)/9)
                 + 40 * np.sin(X) + 25 * np.cos(Y))

            well_x = [2.5,4,5,6,7,3,5.5,7.5,4.5,6.5,3.5,8,5.2,6.8]
            well_y = [3.5,2.5,5,4.5,6,7,8,3,6.2,7,5,6,2.8,4.2]
            well_labels = [f"MNS-{i+1:02d}" for i in range(14)]

            if not df_wells.empty and "status" in df_wells.columns:
                well_status_colors = ["#00ff88" if str(s) == "Producer" else
                                      "#00e8ff" if str(s) == "Injector" else "#ff3e3e"
                                      for s in df_wells["status"]]
            else:
                well_status_colors = (["#00ff88"]*9 + ["#00e8ff"]*2 + ["#ff3e3e"]*3)
            if len(well_status_colors) < 14:
                well_status_colors += ["#ff9d00"] * (14 - len(well_status_colors))

            fig_map = go.Figure()
            fig_map.add_trace(go.Contour(
                z=Z, x=x, y=y,
                colorscale=[[0,"#0a2040"],[0.4,"#1a5030"],[0.7,"#8a6010"],[1,"#c0a040"]],
                contours=dict(start=2500, end=3000, size=50,
                              showlabels=True, labelfont=dict(color="white", size=7)),
                showscale=False, line_width=0.8, opacity=0.82, name="Depth (m TVDss)"
            ))
            fig_map.add_trace(go.Scatter(x=[0.5,9.5], y=[4.5,5.5], mode="lines",
                line=dict(color="#ff3e3e", width=2, dash="dot"), name="Fault F1"))
            fig_map.add_trace(go.Scatter(x=[2.5,7.5], y=[0.5,9.5], mode="lines",
                line=dict(color="#ff9d00", width=1.5, dash="dot"), name="Fault F2"))
            fig_map.add_trace(go.Scatter(
                x=well_x[:len(well_labels)], y=well_y[:len(well_labels)],
                mode="markers+text",
                marker=dict(size=8, color=well_status_colors[:len(well_labels)],
                            symbol="circle", line=dict(color="white", width=1)),
                text=well_labels, textposition="top center",
                textfont=dict(size=7, color="white"), name="Wells"
            ))
            fig_map.update_layout(
                height=270, margin=dict(l=5, r=5, t=5, b=5),
                paper_bgcolor="rgba(0,0,0,0)", plot_bgcolor="rgba(0,0,0,0)",
                font=dict(color="#f0e8d0", size=8),
                legend=dict(x=0.01, y=0.99, bgcolor="rgba(0,0,0,0.5)",
                            font=dict(size=7), orientation="h"),
            )
            st.plotly_chart(fig_map, use_container_width=True, config={"displayModeBar": False})
            st.markdown("""
            <div style="font-family:'Share Tech Mono';font-size:8px;color:#4a3820;text-align:center;margin-top:-6px;">
              💡 ضع صورة الخارطة في: <span style="color:#ff9d00">assets/structural_map.png</span>
            </div>""", unsafe_allow_html=True)

        st.markdown('</div>', unsafe_allow_html=True)

    # ── Panel: Well Log Correlation ────────────────────────────────────────────
    with r1c2:
        st.markdown('<div class="hud-panel"><div class="panel-label">02 // WELL CORRELATION — GR/SONIC LOGS</div>', unsafe_allow_html=True)
        depth = np.linspace(2600, 3100, 120)
        fig_corr = go.Figure()
        offsets = [0, 60, 120, 180]
        colors  = ["#ff9d00","#00e8ff","#00ff88","#ff3e3e"]
        wnames  = ["MNS-01","MNS-02","MNS-05","MNS-07"]
        np.random.seed(22)
        for i, (off, col, nm) in enumerate(zip(offsets, colors, wnames)):
            gr = 25 + 55 * np.random.beta(2, 5, 120) + np.sin(depth/12)*6
            gr[45:62] = 15  # clean gas zone
            gr[80:95] = 18  # second gas zone
            fig_corr.add_trace(go.Scatter(
                x=gr + off, y=depth, mode="lines",
                line=dict(color=col, width=1.2), name=nm,
            ))
            fig_corr.add_annotation(x=off+28, y=2615, text=nm,
                                     font=dict(color=col, size=8), showarrow=False)
        for top, lbl in [(2720,"Khasib Top"),(2820,"Tanuma Top"),(2950,"Mauddud Top")]:
            fig_corr.add_hline(y=top, line=dict(color="#ff9d00", width=0.8, dash="dot"),
                               annotation_text=lbl, annotation_font=dict(size=7, color="#ff9d00"))
        fig_corr.update_layout(
            height=260, margin=dict(l=5, r=5, t=5, b=5),
            paper_bgcolor="rgba(0,0,0,0)", plot_bgcolor="rgba(0,0,0,0)",
            font=dict(color="#f0e8d0", size=8),
            yaxis=dict(autorange="reversed", title="Depth (m)", gridcolor="rgba(255,255,255,0.04)"),
            xaxis=dict(title="GR Offset (API)", gridcolor="rgba(255,255,255,0.03)"),
            showlegend=False,
        )
        st.plotly_chart(fig_corr, use_container_width=True, config={"displayModeBar": False})
        st.markdown('</div>', unsafe_allow_html=True)

    # ── Panel: Gas Composition Radar ───────────────────────────────────────────
    with r1c3:
        st.markdown('<div class="hud-panel"><div class="panel-label">03 // GAS COMPOSITION — MOLE %</div>', unsafe_allow_html=True)
        c1_pct = pvt.get("c1_pct", 74.2)
        h2s_p  = pvt.get("h2s_pct", 3.8)
        co2_p  = pvt.get("co2_pct", 2.1)
        n2_p   = pvt.get("n2_pct", 1.5)
        c2_p   = 100 - c1_pct - h2s_p - co2_p - n2_p - 4.2
        c3plus = 4.2

        fig_comp = go.Figure(go.Bar(
            x=["CH₄", "C₂H₆", "C₃+", "CO₂", "H₂S", "N₂"],
            y=[c1_pct, max(c2_p, 0), c3plus, co2_p, h2s_p, n2_p],
            marker_color=["#ff9d00","#ffd700","#00ff88","#aaaaaa","#ff3e3e","#00e8ff"],
            text=[f"{v:.1f}%" for v in [c1_pct, max(c2_p,0), c3plus, co2_p, h2s_p, n2_p]],
            textposition="outside", textfont=dict(size=9, color="#f0e8d0"),
        ))
        fig_comp.update_layout(
            height=260, margin=dict(l=5, r=5, t=5, b=40),
            paper_bgcolor="rgba(0,0,0,0)", plot_bgcolor="rgba(0,0,0,0)",
            font=dict(color="#f0e8d0", size=9),
            yaxis=dict(title="mol %", gridcolor="rgba(255,255,255,0.05)"),
            xaxis=dict(gridcolor="rgba(255,255,255,0.02)"),
        )
        st.plotly_chart(fig_comp, use_container_width=True, config={"displayModeBar": False})
        st.markdown('</div>', unsafe_allow_html=True)

    # ── Row 2 ─────────────────────────────────────────────────────────────────
    r2c1, r2c2 = st.columns([1.8, 1])

    with r2c1:
        st.markdown('<div class="hud-panel"><div class="panel-label">04 // REAL-TIME PRODUCTION TREND — GAS, CONDENSATE & NGL</div>', unsafe_allow_html=True)
        tab_prod, tab_press, tab_dec = st.tabs(["📊 PRODUCTION", "🔵 PRESSURE", "📋 DECISIONS"])

        with tab_prod:
            if not df_prod.empty:
                fig_rt = go.Figure()
                fig_rt.add_trace(go.Scatter(
                    x=df_prod["date"], y=df_prod["gas_mmscfd"],
                    mode="lines", name="Gas (MMSCFD)",
                    line=dict(color="#ff9d00", width=1.8),
                    fill="tozeroy", fillcolor="rgba(255,157,0,0.06)",
                    yaxis="y"
                ))
                if "condensate_bbl" in df_prod.columns:
                    fig_rt.add_trace(go.Scatter(
                        x=df_prod["date"], y=df_prod["condensate_bbl"],
                        mode="lines", name="Condensate (BBL/D)",
                        line=dict(color="#00e8ff", width=1.2, dash="dot"),
                        yaxis="y2"
                    ))
                if "ngl_bbl" in df_prod.columns:
                    fig_rt.add_trace(go.Scatter(
                        x=df_prod["date"], y=df_prod["ngl_bbl"],
                        mode="lines", name="NGL (BBL/D)",
                        line=dict(color="#00ff88", width=1.2, dash="dash"),
                        yaxis="y2"
                    ))
                fig_rt.update_layout(
                    height=260, margin=dict(l=5, r=5, t=5, b=5),
                    paper_bgcolor="rgba(0,0,0,0)", plot_bgcolor="rgba(0,0,0,0)",
                    font=dict(color="#f0e8d0", size=9),
                    legend=dict(bgcolor="rgba(0,0,0,0.5)", font=dict(size=8)),
                    yaxis =dict(title="Gas (MMSCFD)", gridcolor="rgba(255,255,255,0.04)", side="left"),
                    yaxis2=dict(title="Liquid (BBL/D)", overlaying="y", side="right",
                                gridcolor="rgba(0,0,0,0)"),
                    xaxis =dict(gridcolor="rgba(255,255,255,0.03)"),
                )
                st.plotly_chart(fig_rt, use_container_width=True, config={"displayModeBar": False})
            else:
                st.info("لا توجد بيانات إنتاج — Upload Excel to load production data.")

        with tab_press:
            if not df_prod.empty and "wellhead_pressure" in df_prod.columns:
                fig_pr = go.Figure()
                fig_pr.add_trace(go.Scatter(
                    x=df_prod["date"], y=df_prod["wellhead_pressure"],
                    mode="lines", fill="tozeroy",
                    line=dict(color="#00e8ff", width=1.5),
                    fillcolor="rgba(0,232,255,0.05)", name="WHP (PSI)"
                ))
                dew_pt = pvt.get("dew_point", 0)
                if dew_pt > 0:
                    fig_pr.add_hline(y=dew_pt, line=dict(color="#ff3e3e", dash="dash"),
                                     annotation_text=f"Dew Point {dew_pt:.0f} PSI",
                                     annotation_font=dict(size=8, color="#ff3e3e"))
                fig_pr.update_layout(
                    height=260, margin=dict(l=5, r=5, t=5, b=5),
                    paper_bgcolor="rgba(0,0,0,0)", plot_bgcolor="rgba(0,0,0,0)",
                    font=dict(color="#f0e8d0", size=9),
                    yaxis=dict(title="Pressure (PSI)", gridcolor="rgba(255,255,255,0.04)"),
                    xaxis=dict(gridcolor="rgba(255,255,255,0.03)"),
                )
                st.plotly_chart(fig_pr, use_container_width=True, config={"displayModeBar": False})
            else:
                st.info("Upload production Excel to view pressure trend.")

        with tab_dec:
            st.error("❗ DST مطلوب فوراً — Well MNS-08")
            st.warning("⚠️ تحديث نموذج Eclipse مطلوب (>6 أشهر)")
            st.warning("⚠️ تقييم إمكانية رفع الضغط — MNS-03,04")
            st.info("ℹ️ معايرة أجهزة كشف H₂S (متأخرة)")
            st.info("ℹ️ MNS-12 يقترب من Khasib — تحضير تجهيز الآبار")

        st.markdown('</div>', unsafe_allow_html=True)

    with r2c2:
        st.markdown('<div class="hud-panel"><div class="panel-label">05 // FIELD STATUS & RESERVOIR INFO</div>', unsafe_allow_html=True)

        # Field info grid
        st.markdown(f"""
        <div style="font-family:'Share Tech Mono';font-size:10px;line-height:1.9;">
          <span style="color:#7a6040">Field:</span>
          <span style="color:var(--neon-amber);float:right">{info.get('field_name','Al-Mansuriya')}</span><br>
          <span style="color:#7a6040">Location:</span>
          <span style="color:var(--neon-amber);float:right">{info.get('location','Diyala, Iraq')}</span><br>
          <span style="color:#7a6040">Block:</span>
          <span style="color:var(--neon-amber);float:right">{info.get('block','Block 8')}</span><br>
          <span style="color:#7a6040">Operator:</span>
          <span style="color:var(--neon-amber);float:right">{info.get('operator','TPC/BOC')}</span><br>
          <span style="color:#7a6040">Current Depth:</span>
          <span style="color:var(--neon-cyan);float:right">{info.get('depth','N/A')} m</span><br>
          <span style="color:#7a6040">Operation:</span>
          <span style="color:var(--neon-cyan);float:right">{info.get('operation','N/A')}</span><br>
          <span style="color:#7a6040">ROP:</span>
          <span style="color:var(--neon-cyan);float:right">{info.get('rop','N/A')} m/hr</span><br>
          <span style="color:#7a6040">Target TD:</span>
          <span style="color:var(--neon-green);float:right">{info.get('target_td','N/A')} m</span><br>
          <span style="color:#7a6040">Init. Pressure:</span>
          <span style="color:var(--neon-green);float:right">{pvt.get('init_pressure',0):,.0f} PSI</span><br>
          <span style="color:#7a6040">Res. Temp:</span>
          <span style="color:var(--neon-amber);float:right">{pvt.get('res_temp',0):.1f} °C</span><br>
          <span style="color:#7a6040">Dew Point:</span>
          <span style="color:var(--neon-red);float:right">{pvt.get('dew_point',0):,.0f} PSI</span>
        </div>
        """, unsafe_allow_html=True)

        st.markdown("<br>", unsafe_allow_html=True)

        # Production donut: Gas vs Condensate vs NGL
        gas_e  = kpi.get("total_gas", 0) * 6  # convert to BOE
        cond_e = kpi.get("total_condensate", 0)
        ngl_e  = kpi.get("total_ngl", 0)
        total_boe = gas_e + cond_e + ngl_e
        if total_boe > 0:
            fig_donut = go.Figure(go.Pie(
                labels=["Gas (BOE)", "Condensate", "NGL"],
                values=[gas_e, cond_e, ngl_e],
                marker_colors=["#ff9d00","#00e8ff","#00ff88"],
                textfont=dict(size=8), hole=0.55,
            ))
            fig_donut.update_layout(
                height=160, margin=dict(l=0,r=0,t=5,b=0),
                paper_bgcolor="rgba(0,0,0,0)",
                legend=dict(font=dict(size=7,color="#f0e8d0"),bgcolor="rgba(0,0,0,0)"),
                annotations=[dict(text=f"{total_boe:,.0f}<br>BOE/D",
                                  x=0.5, y=0.5, font=dict(size=8,color="#ff9d00"), showarrow=False)]
            )
            st.plotly_chart(fig_donut, use_container_width=True, config={"displayModeBar": False})

        st.markdown('</div>', unsafe_allow_html=True)

    # ── Footer ───────────────────────────────────────────────────────────────
    st.markdown(f"""
    <div class="hud-footer">
      <div>CONNECTED: SCADA ▸ DRILLING ▸ PVT_LAB ▸ GAS_CHROMATOGRAPH ▸ ECLIPSE</div>
      <div>H₂S MONITOR: ACTIVE | AES-256 | DATA: {prod_summary.get('latest_date','N/A')}</div>
      <div>USER: {st.session_state.get('username','GUEST')} | ROLE: {st.session_state.get('role','N/A')} | {datetime.now().strftime('%H:%M:%S')}</div>
    </div>
    """, unsafe_allow_html=True)


# ═══════════════════════════════════════════════════════════════════════════════
# PAGE: PRODUCTION ANALYTICS
# ═══════════════════════════════════════════════════════════════════════════════
elif "Production Analytics" in menu:
    st.markdown('<div class="panel-label" style="font-size:11px;margin-bottom:12px;">📈 PRODUCTION ANALYTICS — GAS, CONDENSATE & NGL HISTORY</div>', unsafe_allow_html=True)

    if df_prod.empty:
        st.warning("⚠️ لا توجد بيانات إنتاج — ارفع ملف Excel من Data Manager.")
    else:
        m1, m2, m3, m4 = st.columns(4)
        m1.metric("Avg Gas (30D)",        f"{prod_summary.get('avg_gas_30d',0):.2f} MMSCFD")
        m2.metric("Avg Condensate (30D)", f"{prod_summary.get('avg_condensate_30d',0):,.0f} BBL/D")
        m3.metric("Avg NGL (30D)",        f"{prod_summary.get('avg_ngl_30d',0):,.0f} BBL/D")
        m4.metric("Avg CGR (30D)",        f"{prod_summary.get('avg_cgr_30d',0):.1f} BBL/MMSCF")

        st.markdown("---")
        pc1, pc2 = st.columns([2, 1])

        with pc1:
            fig_prod = go.Figure()
            fig_prod.add_trace(go.Scatter(
                x=df_prod["date"], y=df_prod["gas_mmscfd"],
                mode="lines", name="Gas (MMSCFD)",
                line=dict(color="#ff9d00", width=2),
                fill="tozeroy", fillcolor="rgba(255,157,0,0.06)"
            ))
            if "condensate_bbl" in df_prod.columns:
                fig_prod.add_trace(go.Scatter(
                    x=df_prod["date"], y=df_prod["condensate_bbl"] / 1000,
                    mode="lines", name="Condensate (MBBL/D)",
                    line=dict(color="#00e8ff", width=1.2)
                ))
            if "water_bbl" in df_prod.columns:
                fig_prod.add_trace(go.Scatter(
                    x=df_prod["date"], y=df_prod["water_bbl"] / 1000,
                    mode="lines", name="Water (MBBL/D)",
                    line=dict(color="#4488ff", width=1, dash="dot")
                ))
            fig_prod.update_layout(
                height=320, title="Daily Production History",
                paper_bgcolor="rgba(0,0,0,0)", plot_bgcolor="rgba(0,0,0,0)",
                font=dict(color="#f0e8d0", size=10),
                legend=dict(bgcolor="rgba(0,0,0,0.5)"),
                xaxis=dict(gridcolor="rgba(255,255,255,0.05)"),
                yaxis=dict(gridcolor="rgba(255,255,255,0.05)", title="MMSCFD / MBBL/D"),
            )
            st.plotly_chart(fig_prod, use_container_width=True)

        with pc2:
            # CGR trend
            if "cgr" in df_prod.columns:
                fig_cgr = go.Figure(go.Scatter(
                    x=df_prod["date"], y=df_prod["cgr"],
                    mode="lines", fill="tozeroy",
                    line=dict(color="#ff9d00", width=1.5),
                    fillcolor="rgba(255,157,0,0.07)"
                ))
                fig_cgr.update_layout(
                    height=320, title="CGR Trend (BBL/MMSCF)",
                    paper_bgcolor="rgba(0,0,0,0)", plot_bgcolor="rgba(0,0,0,0)",
                    font=dict(color="#f0e8d0", size=10),
                    xaxis=dict(gridcolor="rgba(255,255,255,0.05)"),
                    yaxis=dict(gridcolor="rgba(255,255,255,0.05)"),
                )
                st.plotly_chart(fig_cgr, use_container_width=True)

        # Monthly averages
        if "date" in df_prod.columns:
            monthly = df_prod.copy()
            monthly["month"] = monthly["date"].dt.to_period("M").astype(str)
            monthly_avg = monthly.groupby("month")["gas_mmscfd"].mean().reset_index()
            fig_bar = go.Figure()
            fig_bar.add_trace(go.Bar(
                x=monthly_avg["month"], y=monthly_avg["gas_mmscfd"],
                marker_color="#ff9d00", name="Avg Gas MMSCFD", opacity=0.85
            ))
            fig_bar.update_layout(
                height=260, title="Monthly Average Gas Production (MMSCFD)",
                paper_bgcolor="rgba(0,0,0,0)", plot_bgcolor="rgba(0,0,0,0)",
                font=dict(color="#f0e8d0", size=10),
                xaxis=dict(gridcolor="rgba(255,255,255,0.04)", tickangle=-45),
                yaxis=dict(gridcolor="rgba(255,255,255,0.04)"),
                bargap=0.2,
            )
            st.plotly_chart(fig_bar, use_container_width=True)


# ═══════════════════════════════════════════════════════════════════════════════
# PAGE: WELL ANALYTICS
# ═══════════════════════════════════════════════════════════════════════════════
elif "Well Analytics" in menu:
    st.markdown('<div class="panel-label" style="font-size:11px;margin-bottom:12px;">🔬 WELL ANALYTICS — GAS & CONDENSATE PERFORMANCE</div>', unsafe_allow_html=True)

    ws = well_summary
    wc1, wc2, wc3, wc4 = st.columns(4)
    wc1.metric("Producers",   ws.get("producers", 0))
    wc2.metric("Injectors",   ws.get("injectors", 0))
    wc3.metric("Shut-In",     ws.get("shut_in",   0))
    wc4.metric("Total Wells", sum(ws.values()))

    if not df_wells.empty:
        st.markdown("---")
        prod_wells = df_wells[df_wells["status"] == "Producer"].copy() if "status" in df_wells.columns else df_wells.copy()
        if not prod_wells.empty and "gas_mmscfd" in prod_wells.columns:
            gas_vals = pd.to_numeric(prod_wells["gas_mmscfd"], errors="coerce")
            h2s_vals = pd.to_numeric(prod_wells.get("h2s_pct", pd.Series([0]*len(prod_wells))), errors="coerce").fillna(0)

            wa1, wa2 = st.columns(2)
            with wa1:
                fig_wells = go.Figure(go.Bar(
                    x=prod_wells["well_id"].astype(str),
                    y=gas_vals,
                    marker_color=["#ff3e3e" if h > 5 else "#ff9d00" if h > 2 else "#00ff88" for h in h2s_vals],
                    text=gas_vals.apply(lambda x: f"{x:.2f}" if pd.notna(x) else "N/A"),
                    textposition="outside", textfont=dict(size=9, color="#f0e8d0"),
                ))
                fig_wells.update_layout(
                    height=300, title="Gas Rate by Well (MMSCFD) — Color = H₂S Level",
                    paper_bgcolor="rgba(0,0,0,0)", plot_bgcolor="rgba(0,0,0,0)",
                    font=dict(color="#f0e8d0", size=10),
                    yaxis=dict(title="MMSCFD", gridcolor="rgba(255,255,255,0.05)"),
                    xaxis=dict(gridcolor="rgba(255,255,255,0.03)"),
                )
                st.plotly_chart(fig_wells, use_container_width=True)

            with wa2:
                if "condensate_bbl" in prod_wells.columns:
                    cond_vals = pd.to_numeric(prod_wells["condensate_bbl"], errors="coerce")
                    fig_cond = go.Figure(go.Bar(
                        x=prod_wells["well_id"].astype(str), y=cond_vals,
                        marker_color="#00e8ff", opacity=0.85,
                        text=cond_vals.apply(lambda x: f"{x:,.0f}" if pd.notna(x) else "N/A"),
                        textposition="outside", textfont=dict(size=9, color="#f0e8d0"),
                    ))
                    fig_cond.update_layout(
                        height=300, title="Condensate Rate by Well (BBL/D)",
                        paper_bgcolor="rgba(0,0,0,0)", plot_bgcolor="rgba(0,0,0,0)",
                        font=dict(color="#f0e8d0", size=10),
                        yaxis=dict(title="BBL/D", gridcolor="rgba(255,255,255,0.05)"),
                        xaxis=dict(gridcolor="rgba(255,255,255,0.03)"),
                    )
                    st.plotly_chart(fig_cond, use_container_width=True)

        st.subheader("قاعدة بيانات الآبار — Well Database")
        st.dataframe(df_wells, use_container_width=True, height=320, hide_index=True)

    # ── Well Simulation Section ────────────────────────────────────────────────
    st.markdown("---")
    st.markdown('<div class="panel-label" style="font-size:10px;margin-bottom:8px;">🔬 مضاهاة الآبار — WELL SIMULATION RESULTS (PROSPER / KAPPA / ECLIPSE)</div>', unsafe_allow_html=True)

    _sim_imgs = get_assets_by_prefix("well_sim")
    # also pick any file with "sim" or "ipr" or "vlp" or "nodal" in name
    for _pat in ("ipr_", "vlp_", "nodal_", "simulation_", "sim_"):
        _sim_imgs += get_assets_by_prefix(_pat)
    # deduplicate and sort
    _sim_imgs = sorted(set(_sim_imgs))

    if _sim_imgs:
        # Display images as a responsive grid
        _cols_per_row = 3
        _rows = [_sim_imgs[i:i+_cols_per_row] for i in range(0, len(_sim_imgs), _cols_per_row)]
        for _row_imgs in _rows:
            _gcols = st.columns(len(_row_imgs))
            for _col, _img_path in zip(_gcols, _row_imgs):
                with _col:
                    st.markdown(f'<div class="hud-panel">', unsafe_allow_html=True)
                    st.markdown(f'<div class="panel-label">{_img_path.stem.replace("_"," ").upper()}</div>', unsafe_allow_html=True)
                    show_asset_image(_img_path, height="240px")
                    st.markdown('</div>', unsafe_allow_html=True)
    else:
        # No simulation images yet — show placeholder with upload instructions
        st.markdown("""
        <div style="border:2px dashed rgba(255,157,0,0.25);border-radius:6px;
             padding:28px;text-align:center;background:rgba(255,157,0,0.02);">
          <div style="font-family:'Orbitron',sans-serif;color:#ff9d00;font-size:13px;margin-bottom:10px;">
            🔬 مضاهاة الآبار
          </div>
          <div style="font-family:'Share Tech Mono';font-size:10px;color:#7a6040;line-height:2;">
            ضع صور مضاهاة الآبار (PROSPER / KAPPA / Eclipse) في المجلد:<br>
            <span style="color:#ff9d00;">assets/</span><br><br>
            الأسماء المقبولة (تبدأ بـ):<br>
            <span style="color:#00e8ff;">well_sim_*.png</span> &nbsp;|&nbsp;
            <span style="color:#00e8ff;">ipr_*.png</span> &nbsp;|&nbsp;
            <span style="color:#00e8ff;">vlp_*.png</span><br>
            <span style="color:#00e8ff;">nodal_*.png</span> &nbsp;|&nbsp;
            <span style="color:#00e8ff;">simulation_*.png</span><br><br>
            <span style="color:#4a3820;">الصيغ المدعومة: PNG · JPG · GIF · WEBP</span>
          </div>
        </div>
        """, unsafe_allow_html=True)


# ═══════════════════════════════════════════════════════════════════════════════
# PAGE: SUBSURFACE / PVT
# ═══════════════════════════════════════════════════════════════════════════════
elif "Subsurface" in menu:
    st.markdown('<div class="panel-label" style="font-size:11px;margin-bottom:12px;">🧪 SUBSURFACE & PVT — GAS CONDENSATE CHARACTERIZATION</div>', unsafe_allow_html=True)

    sc1, sc2 = st.columns(2)
    with sc1:
        st.subheader("Reservoir Formation Properties")
        if not df_res.empty:
            st.dataframe(df_res.head(8), use_container_width=True, hide_index=True)

        # Porosity vs Permeability
        np.random.seed(42)
        por  = np.random.normal(14, 3, 80)
        perm = 10 ** (0.10 * por - 0.3 + np.random.normal(0, 0.35, 80))
        fig_pp = go.Figure(go.Scatter(
            x=por, y=perm, mode="markers",
            marker=dict(size=6, color=por, colorscale="Plasma",
                        line=dict(color="rgba(0,0,0,0.3)", width=0.5)),
        ))
        fig_pp.update_layout(
            height=280, title="Porosity vs Permeability — Core Data",
            xaxis=dict(title="Porosity (%)", gridcolor="rgba(255,255,255,0.05)"),
            yaxis=dict(title="Permeability (mD)", type="log", gridcolor="rgba(255,255,255,0.05)"),
            paper_bgcolor="rgba(0,0,0,0)", plot_bgcolor="rgba(0,0,0,0)",
            font=dict(color="#f0e8d0", size=10),
        )
        st.plotly_chart(fig_pp, use_container_width=True)

    with sc2:
        st.subheader("PVT — Gas Condensate Properties")
        pvt_labels = {
            "gas_gravity":    "Gas Gravity (air=1)",
            "condensate_api": "Condensate API (°)",
            "cgr":            "CGR (BBL/MMSCF)",
            "dew_point":      "Dew Point (PSI)",
            "res_temp":       "Reservoir Temp (°C)",
            "init_pressure":  "Initial Pressure (PSI)",
            "h2s_pct":        "H₂S (mol%)",
            "co2_pct":        "CO₂ (mol%)",
            "n2_pct":         "N₂ (mol%)",
            "z_factor":       "Z-Factor",
            "gas_fvf":        "Gas FVF Bg (RCF/SCF)",
            "viscosity_gas":  "Gas Viscosity (cp)",
            "ngl_yield":      "NGL Yield (BBL/MMSCF)",
        }
        pvt_df = pd.DataFrame({
            "Property": [pvt_labels.get(k, k) for k in pvt.keys()],
            "Value": list(pvt.values())
        })
        st.dataframe(pvt_df, use_container_width=True, hide_index=True)

        # Gas FVF (Bg) vs Pressure curve
        p_range = np.linspace(500, 4000, 100)
        dew_pt  = pvt.get("dew_point", 2800)
        T_K     = (pvt.get("res_temp", 110) + 273.15)
        z_avg   = pvt.get("z_factor", 0.82)
        Bg      = (0.0282 * z_avg * T_K) / p_range  # simplified Bg formula (RCF/SCF * 1000)

        fig_bg = go.Figure(go.Scatter(
            x=p_range, y=Bg * 1000, mode="lines",
            line=dict(color="#ff9d00", width=2), name="Bg (×10⁻³ RCF/SCF)"
        ))
        fig_bg.add_vline(x=dew_pt, line=dict(color="#ff3e3e", dash="dash"),
                          annotation_text=f"Dew Pt {dew_pt:.0f} PSI",
                          annotation_font=dict(size=9, color="#ff3e3e"))
        fig_bg.update_layout(
            height=280, title="Gas Formation Volume Factor (Bg) vs Pressure",
            xaxis=dict(title="Pressure (PSI)", gridcolor="rgba(255,255,255,0.05)"),
            yaxis=dict(title="Bg (×10⁻³ RCF/SCF)", gridcolor="rgba(255,255,255,0.05)"),
            paper_bgcolor="rgba(0,0,0,0)", plot_bgcolor="rgba(0,0,0,0)",
            font=dict(color="#f0e8d0", size=10),
        )
        st.plotly_chart(fig_bg, use_container_width=True)

        # Condensate dropout curve
        p_range2 = np.linspace(500, dew_pt, 80)
        dropout  = 100 * (1 - (p_range2 / dew_pt) ** 0.6) * np.exp(-0.0003 * (dew_pt - p_range2))
        fig_drop = go.Figure(go.Scatter(
            x=p_range2, y=dropout, mode="lines", fill="tozeroy",
            line=dict(color="#00e8ff", width=2),
            fillcolor="rgba(0,232,255,0.06)", name="Condensate Dropout (%)"
        ))
        fig_drop.update_layout(
            height=220, title="Condensate Dropout Curve (CVD)",
            xaxis=dict(title="Pressure (PSI)", gridcolor="rgba(255,255,255,0.05)"),
            yaxis=dict(title="Dropout (%)", gridcolor="rgba(255,255,255,0.05)"),
            paper_bgcolor="rgba(0,0,0,0)", plot_bgcolor="rgba(0,0,0,0)",
            font=dict(color="#f0e8d0", size=10),
        )
        st.plotly_chart(fig_drop, use_container_width=True)


# ═══════════════════════════════════════════════════════════════════════════════
# PAGE: OPERATIONS CENTER
# ═══════════════════════════════════════════════════════════════════════════════
elif "Operations Center" in menu:
    st.markdown('<div class="panel-label" style="font-size:11px;margin-bottom:12px;">⚙️ OPERATIONS CENTER — DRILLING LOG & ALERTS</div>', unsafe_allow_html=True)

    oc1, oc2 = st.columns([1.2, 1])
    with oc1:
        st.subheader("سجل عمليات الحفر — Drilling Events Log")
        if not df_drilling.empty:
            st.dataframe(df_drilling.head(20), use_container_width=True, height=380, hide_index=True)
        else:
            st.info("لا توجد بيانات حفر — جارٍ التحميل...")

    with oc2:
        st.subheader("التنبيهات والقرارات — Alerts & Decisions")
        if not df_alerts.empty:
            for _, row in df_alerts.iterrows():
                priority = str(row.iloc[0]).upper() if pd.notna(row.iloc[0]) else "INFO"
                desc     = str(row.iloc[2]) if len(row) > 2 and pd.notna(row.iloc[2]) else "N/A"
                well     = str(row.iloc[3]) if len(row) > 3 and pd.notna(row.iloc[3]) else ""
                status   = str(row.iloc[6]) if len(row) > 6 and pd.notna(row.iloc[6]) else ""
                css_class = ("alert-critical" if priority == "CRITICAL" else
                             "alert-warning"  if priority == "WARNING"  else "alert-info")
                icon = "🔴" if priority == "CRITICAL" else "🟡" if priority == "WARNING" else "🔵"
                st.markdown(f"""
                <div class="alert-box {css_class}">
                  {icon} <strong>{priority}</strong> — {desc[:80]}
                  <br><span style="color:#7a6040;font-size:9px">{well} | {status}</span>
                </div>
                """, unsafe_allow_html=True)
        else:
            st.info("لا توجد تنبيهات.")


# ═══════════════════════════════════════════════════════════════════════════════
# PAGE: DATA MANAGER (with Excel Upload)
# ═══════════════════════════════════════════════════════════════════════════════
elif "Data Manager" in menu:
    st.markdown('<div class="panel-label" style="font-size:11px;margin-bottom:12px;">🔧 DATA MANAGER — LIVE EXCEL UPDATE & UPLOAD</div>', unsafe_allow_html=True)

    if not is_admin():
        st.warning("⛔ صلاحية Admin أو Engineer مطلوبة للوصول لهذه الصفحة.")
        st.stop()

    st.success("✅ Admin / Engineer Mode — يمكنك تحديث بيانات الحقل.")

    # ── TABS ─────────────────────────────────────────────────────────────────
    tab_upload, tab_kpi, tab_info, tab_cfg, tab_assets = st.tabs([
        "📤 رفع Excel", "📊 KPI Values", "⚙️ Field Info", "📋 Config Store", "🖼️ Assets Manager"
    ])

    # ═══════════════════════════════════════════════════════════════════════
    # TAB 1: EXCEL UPLOAD — رفع ملف Excel كامل
    # ═══════════════════════════════════════════════════════════════════════
    with tab_upload:
        st.markdown("### 📤 رفع ملف Excel جديد لتحديث بيانات الحقل")
        st.markdown("""
        <div style="font-family:'Share Tech Mono';font-size:10px;color:#7a6040;
             background:rgba(255,157,0,0.04);border:1px solid rgba(255,157,0,0.15);
             border-radius:4px;padding:10px;margin-bottom:14px;">
          ⚠️ <strong style="color:#ff9d00">تعليمات رفع الملف:</strong><br>
          • يجب أن يحتوي الملف على الأوراق التالية (بنفس الأسماء):<br>
          &nbsp;&nbsp;&nbsp;Config | Production | WellData | Reservoir | Alerts_Decisions<br>
          • الأوراق الاختيارية: Drilling | FieldInfo<br>
          • تنسيق الملف: .xlsx أو .xls فقط<br>
          • سيتم الاحتفاظ بنسخة احتياطية تلقائياً من الملف الحالي
        </div>
        """, unsafe_allow_html=True)

        # Current file info
        xl_info = get_excel_info()
        if xl_info.get("exists"):
            st.markdown(f"""
            <div style="font-family:'Share Tech Mono';font-size:10px;color:#7a6040;margin-bottom:10px;">
              📁 الملف الحالي: <strong style="color:#ff9d00">{xl_info.get('path','N/A').split('/')[-1]}</strong> |
              الحجم: {xl_info.get('size_kb','?')} KB |
              آخر تعديل: {xl_info.get('modified','N/A')}<br>
              الأوراق: {', '.join(xl_info.get('sheets',[]))}
            </div>
            """, unsafe_allow_html=True)
        else:
            st.warning("⚠️ ملف Excel غير موجود — الرجاء رفع ملف جديد.")

        # Upload widget
        uploaded_file = st.file_uploader(
            "اختر ملف Excel لبيانات حقل المنصورية",
            type=["xlsx", "xls"],
            help="يجب أن يحتوي الملف على الأوراق المطلوبة: Config, Production, WellData, Reservoir, Alerts_Decisions",
            key="excel_uploader"
        )

        if uploaded_file is not None:
            # Preview the uploaded file
            st.markdown("#### 👁️ معاينة الملف المرفوع")
            try:
                xls_preview = pd.ExcelFile(uploaded_file)
                sheets_found = xls_preview.sheet_names

                required = {"Config", "Production", "WellData", "Reservoir", "Alerts_Decisions"}
                found_req = required & set(sheets_found)
                missing_req = required - set(sheets_found)

                col_p1, col_p2 = st.columns(2)
                with col_p1:
                    st.markdown(f"""
                    <div style="font-family:'Share Tech Mono';font-size:10px;">
                      📊 الأوراق الموجودة ({len(sheets_found)}):<br>
                      {''.join([f'<span style="color:#00ff88">✓ {s}</span><br>' for s in sheets_found if s in required] +
                               [f'<span style="color:#ff9d00">◌ {s}</span><br>' for s in sheets_found if s not in required])}
                    </div>
                    """, unsafe_allow_html=True)
                with col_p2:
                    if missing_req:
                        st.markdown(f"""
                        <div style="font-family:'Share Tech Mono';font-size:10px;">
                          ❌ الأوراق المفقودة:<br>
                          {''.join([f'<span style="color:#ff3e3e">✗ {s}</span><br>' for s in missing_req])}
                        </div>
                        """, unsafe_allow_html=True)
                    else:
                        st.markdown('<div style="color:#00ff88;font-size:11px;font-family:Orbitron">✅ الملف صالح — جاهز للرفع</div>', unsafe_allow_html=True)

                # Preview first sheet data
                uploaded_file.seek(0)
                try:
                    df_preview = pd.read_excel(uploaded_file, sheet_name="Production", header=2, nrows=5)
                    st.markdown("**معاينة ورقة Production (أول 5 صفوف):**")
                    st.dataframe(df_preview, use_container_width=True, hide_index=True, height=180)
                except Exception:
                    pass

                uploaded_file.seek(0)

            except Exception as e:
                st.error(f"تعذر قراءة الملف: {e}")

            # Confirm upload button
            st.markdown("---")
            col_btn1, col_btn2, col_btn3 = st.columns([1, 1, 2])
            with col_btn1:
                do_upload = st.button("🚀 رفع وتطبيق الملف", use_container_width=True, type="primary")
            with col_btn2:
                do_cancel = st.button("❌ إلغاء", use_container_width=True)

            if do_upload:
                uploaded_file.seek(0)
                with st.spinner("جارٍ رفع الملف وتحديث البيانات..."):
                    success, msg = replace_excel(uploaded_file)
                if success:
                    st.success(msg)
                    st.cache_data.clear()
                    st.balloons()
                    st.info("🔄 تم تحديث البيانات — اضغط Refresh لرؤية التغييرات في لوحة التحكم.")
                else:
                    st.error(msg)

        # Restore backup section
        st.markdown("---")
        st.markdown("#### 🔄 استعادة النسخة الاحتياطية")
        backup_path = Path(__file__).parent / "mansuriya_data.bak.xlsx"
        if backup_path.exists():
            bak_stat = backup_path.stat()
            bak_time = datetime.fromtimestamp(bak_stat.st_mtime).strftime("%Y-%m-%d %H:%M")
            st.markdown(f'<div style="font-family:\'Share Tech Mono\';font-size:10px;color:#7a6040;">نسخة احتياطية متاحة: {bak_time} ({bak_stat.st_size/1024:.1f} KB)</div>', unsafe_allow_html=True)
            if st.button("↩️ استعادة النسخة الاحتياطية", use_container_width=False):
                ok, msg = restore_backup()
                if ok:
                    st.success(msg)
                    st.cache_data.clear()
                else:
                    st.error(msg)
        else:
            st.info("لا توجد نسخة احتياطية بعد.")

        # Download current file
        st.markdown("---")
        st.markdown("#### 📥 تنزيل ملف Excel الحالي")
        excel_path = Path(__file__).parent / "mansuriya_data.xlsx"
        if excel_path.exists():
            with open(excel_path, "rb") as f:
                st.download_button(
                    label="⬇️  تنزيل mansuriya_data.xlsx",
                    data=f,
                    file_name="mansuriya_data.xlsx",
                    mime="application/vnd.openxmlformats-officedocument.spreadsheetml.sheet",
                    use_container_width=True,
                )
        else:
            st.warning("ملف Excel غير موجود بعد.")

    # ═══════════════════════════════════════════════════════════════════════
    # TAB 2: KPI VALUES
    # ═══════════════════════════════════════════════════════════════════════
    with tab_kpi:
        st.subheader("📊 تحديث قيم المؤشرات الرئيسية — KPI Values")
        dm1, dm2 = st.columns(2)

        with dm1:
            with st.form("kpi_form_gas"):
                new_gas   = st.number_input("Gas Production (MMSCFD)",     value=kpi.get("total_gas", 0.0),        step=0.5)
                new_cond  = st.number_input("Condensate (BBL/D)",           value=kpi.get("total_condensate", 0.0), step=100.0)
                new_ngl   = st.number_input("NGL (BBL/D)",                  value=kpi.get("total_ngl", 0.0),        step=50.0)
                new_cgr   = st.number_input("CGR (BBL/MMSCF)",              value=kpi.get("cgr", 0.0),              step=1.0)
                new_pres  = st.number_input("Reservoir Pressure (PSI)",     value=kpi.get("res_pressure", 0.0),    step=10.0)
                new_wells = st.number_input("Active Wells",                  value=float(kpi.get("active_wells", 0)), step=1.0)
                submitted = st.form_submit_button("💾 حفظ في Excel", use_container_width=True)
                if submitted:
                    ok = save_data({
                        "kpi.total_gas":        str(new_gas),
                        "kpi.total_condensate": str(new_cond),
                        "kpi.total_ngl":        str(new_ngl),
                        "kpi.cgr":              str(new_cgr),
                        "kpi.res_pressure":     str(new_pres),
                        "kpi.active_wells":     str(int(new_wells)),
                    })
                    if ok:
                        st.success("✅ تم الحفظ — اضغط Refresh لرؤية التغييرات.")
                        st.cache_data.clear()
                    else:
                        st.error("❌ فشل الحفظ — تحقق من صلاحيات الملف.")

        with dm2:
            with st.form("kpi_form_sour"):
                new_h2s  = st.number_input("H₂S (%mol)",           value=kpi.get("h2s_pct", 0.0),          step=0.1)
                new_co2  = st.number_input("CO₂ (%mol)",           value=kpi.get("co2_pct", 0.0),          step=0.1)
                new_whp  = st.number_input("Wellhead Pressure (PSI)",value=kpi.get("wellhead_pressure", 0.0), step=10.0)
                new_water= st.number_input("Water Production (BBL/D)",value=kpi.get("water_production", 0.0), step=10.0)
                new_up   = st.number_input("Uptime (%)",            value=kpi.get("uptime", 0.0),           step=0.1)
                sub2 = st.form_submit_button("💾 حفظ في Excel", use_container_width=True)
                if sub2:
                    ok2 = save_data({
                        "kpi.h2s_pct":          str(new_h2s),
                        "kpi.co2_pct":          str(new_co2),
                        "kpi.wellhead_pressure": str(new_whp),
                        "kpi.water_production":  str(new_water),
                        "kpi.uptime":            str(new_up),
                    })
                    if ok2:
                        st.success("✅ تم الحفظ.")
                        st.cache_data.clear()
                    else:
                        st.error("❌ فشل الحفظ.")

    # ═══════════════════════════════════════════════════════════════════════
    # TAB 3: FIELD INFO
    # ═══════════════════════════════════════════════════════════════════════
    with tab_info:
        st.subheader("⚙️ تحديث معلومات الحقل والحفر")
        with st.form("info_form"):
            col_i1, col_i2 = st.columns(2)
            with col_i1:
                new_depth = st.text_input("Current Depth (M)",      value=info.get("depth", ""))
                new_op    = st.text_input("Current Operation",      value=info.get("operation", ""))
                new_rop   = st.text_input("ROP (M/HR)",             value=info.get("rop", ""))
                new_td    = st.text_input("Target TD (M)",          value=info.get("target_td", ""))
            with col_i2:
                new_op_name = st.text_input("Operator",             value=info.get("operator", "TPC/BOC"))
                new_block   = st.text_input("Block",                value=info.get("block", "Block 8"))
                new_loc     = st.text_input("Location",             value=info.get("location", "Diyala, Iraq"))
                new_country = st.text_input("Country",              value=info.get("country", "Iraq"))
            sub3 = st.form_submit_button("💾 حفظ معلومات الحقل", use_container_width=True)
            if sub3:
                ok3 = save_data({
                    "info.depth":     new_depth,
                    "info.operation": new_op,
                    "info.rop":       new_rop,
                    "info.target_td": new_td,
                    "info.operator":  new_op_name,
                    "info.block":     new_block,
                    "info.location":  new_loc,
                    "info.country":   new_country,
                })
                if ok3:
                    st.success("✅ تم الحفظ.")
                    st.cache_data.clear()
                else:
                    st.error("❌ فشل الحفظ.")

    # ═══════════════════════════════════════════════════════════════════════
    # TAB 4: CONFIG STORE
    # ═══════════════════════════════════════════════════════════════════════
    with tab_cfg:
        st.subheader("📋 Config Store الحالي (من Excel)")
        cfg_df = pd.DataFrame(list(_load_config().items()), columns=["Key", "Value"])
        st.dataframe(cfg_df, use_container_width=True, height=400, hide_index=True)
        st.markdown(f'<div style="font-family:\'Share Tech Mono\';font-size:9px;color:#7a6040;">عدد المفاتيح: {len(cfg_df)}</div>', unsafe_allow_html=True)

    # ═══════════════════════════════════════════════════════════════════════
    # TAB 5: ASSETS MANAGER
    # ═══════════════════════════════════════════════════════════════════════
    with tab_assets:
        st.markdown("### 🖼️ إدارة ملفات Assets (خارطة تركيبية + مضاهاة آبار)")

        # Info box
        st.markdown(f"""
        <div style="font-family:'Share Tech Mono';font-size:10px;color:#7a6040;
             background:rgba(255,157,0,0.04);border:1px solid rgba(255,157,0,0.15);
             border-radius:4px;padding:10px;margin-bottom:14px;">
          📁 مجلد Assets: <strong style="color:#ff9d00">{ASSETS_DIR}</strong><br>
          الحالة: <strong style="color:{'#00ff88' if ASSETS_DIR.exists() else '#ff3e3e'}">
          {'✅ موجود' if ASSETS_DIR.exists() else '❌ غير موجود — سيُنشأ عند أول رفع'}</strong>
        </div>
        """, unsafe_allow_html=True)

        # ── Upload section ─────────────────────────────────────────────────
        st.markdown("#### 📤 رفع صورة جديدة")

        _asset_type = st.selectbox(
            "نوع الصورة",
            options=[
                ("structural_map", "🗺️  خارطة تركيبية  →  structural_map.png"),
                ("well_sim",       "🔬  مضاهاة آبار (عام)  →  well_sim_[name].png"),
                ("ipr",            "📈  IPR Curve  →  ipr_[name].png"),
                ("vlp",            "📉  VLP / TPC Curve  →  vlp_[name].png"),
                ("nodal",          "🔵  Nodal Analysis  →  nodal_[name].png"),
                ("simulation",     "⚙️  Eclipse / PETREL  →  simulation_[name].png"),
            ],
            format_func=lambda x: x[1],
            key="asset_type_sel"
        )

        _custom_suffix = ""
        if _asset_type[0] != "structural_map":
            _custom_suffix = st.text_input(
                "اسم مخصص للملف (اختياري — مثال: MNS-03)",
                value="", key="asset_suffix"
            )

        _up_asset = st.file_uploader(
            "اختر صورة (PNG / JPG / GIF / WEBP)",
            type=["png","jpg","jpeg","gif","webp"],
            key="asset_uploader"
        )

        if _up_asset:
            # Preview
            st.image(_up_asset, caption="معاينة الصورة", use_container_width=True)
            _up_asset.seek(0)

            _prefix = _asset_type[0]
            if _prefix == "structural_map":
                _save_name = f"structural_map{Path(_up_asset.name).suffix}"
            else:
                _suf = f"_{_custom_suffix.strip()}" if _custom_suffix.strip() else f"_{_up_asset.name.rsplit('.',1)[0]}"
                _save_name = f"{_prefix}{_suf}{Path(_up_asset.name).suffix}"

            st.markdown(f'<div style="font-family:\'Share Tech Mono\';font-size:10px;color:#ff9d00;">سيُحفظ باسم: {_save_name}</div>', unsafe_allow_html=True)

            _col_a1, _col_a2 = st.columns(2)
            with _col_a1:
                if st.button("💾 حفظ في assets/", use_container_width=True, key="save_asset_btn"):
                    try:
                        ASSETS_DIR.mkdir(parents=True, exist_ok=True)
                        _dest = ASSETS_DIR / _save_name
                        _dest.write_bytes(_up_asset.read())
                        st.success(f"✅ تم الحفظ: assets/{_save_name}")
                        st.rerun()
                    except Exception as _e:
                        st.error(f"❌ خطأ: {_e}")

        # ── Current assets preview ─────────────────────────────────────────
        st.markdown("---")
        st.markdown("#### 📂 الملفات الحالية في assets/")

        _all_imgs: list[Path] = []
        if ASSETS_DIR.exists():
            for _ext in ("png","jpg","jpeg","gif","webp","PNG","JPG","JPEG"):
                _all_imgs.extend(ASSETS_DIR.glob(f"*.{_ext}"))
            _all_imgs = sorted(set(_all_imgs))

        if _all_imgs:
            _a_cols = st.columns(3)
            for _i, _ap in enumerate(_all_imgs):
                with _a_cols[_i % 3]:
                    st.markdown(f'<div class="hud-panel">', unsafe_allow_html=True)
                    st.markdown(f'<div class="panel-label">{_ap.name}</div>', unsafe_allow_html=True)
                    show_asset_image(_ap, height="160px")
                    _sz = round(_ap.stat().st_size / 1024, 1)
                    st.markdown(f'<div style="font-family:\'Share Tech Mono\';font-size:9px;color:#4a3820;text-align:center;">{_sz} KB</div>', unsafe_allow_html=True)
                    # Delete button
                    if st.button(f"🗑️ حذف", key=f"del_{_ap.name}", use_container_width=True):
                        try:
                            _ap.unlink()
                            st.warning(f"تم حذف {_ap.name}")
                            st.rerun()
                        except Exception as _e:
                            st.error(str(_e))
                    st.markdown('</div>', unsafe_allow_html=True)
        else:
            st.info("لا توجد صور في مجلد assets/ بعد — ارفع صورة أعلاه.")
