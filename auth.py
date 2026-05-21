"""auth.py — Session authentication for the AL-MANSURIYA Gas HUD."""

import streamlit as st
import hashlib

USERS = {
    "admin":    {"pw": hashlib.sha256("admin123".encode()).hexdigest(), "role": "ADMIN",    "name": "System Administrator"},
    "engineer": {"pw": hashlib.sha256("eng456".encode()).hexdigest(),   "role": "ENGINEER", "name": "Reservoir Engineer"},
    "guest":    {"pw": hashlib.sha256("guest".encode()).hexdigest(),    "role": "VIEWER",   "name": "Guest Viewer"},
}


def check_password() -> bool:
    if st.session_state.get("authenticated"):
        return True

    # ── Step 1: inject Google Fonts ──────────────────────────────────────────
    st.markdown(
        '<link href="https://fonts.googleapis.com/css2?family=Orbitron:wght@700&family=Rajdhani:wght@400;600&display=swap" rel="stylesheet">',
        unsafe_allow_html=True,
    )

    # ── Step 2: inject page-level CSS (page background + widget overrides) ───
    st.markdown("""
<style>
html, body,
[data-testid="stAppViewContainer"],
[data-testid="stMain"],
[data-testid="stAppViewBlockContainer"],
[data-testid="stVerticalBlock"] {
    background: linear-gradient(145deg, #eef3f9 0%, #dae6f4 60%, #cddcef 100%) !important;
}
[data-testid="stHeader"]  { background: transparent !important; }
[data-testid="stSidebar"] { display: none !important; }

/* inputs */
[data-testid="stTextInput"] input {
    background : #f5f9fd !important;
    color      : #1a2a3a !important;
    border     : 1.5px solid #a8c4de !important;
    border-radius: 7px !important;
    font-size  : 14px !important;
    padding    : 8px 12px !important;
}
[data-testid="stTextInput"] label {
    color       : #3a5575 !important;
    font-weight : 700 !important;
    font-size   : 11px !important;
    letter-spacing: 1.5px !important;
    font-family : 'Rajdhani', sans-serif !important;
}

/* login button */
[data-testid="stButton"] > button {
    background    : linear-gradient(135deg,#e08010 0%,#c06000 100%) !important;
    color         : #fff !important;
    border        : none !important;
    border-radius : 7px !important;
    font-family   : 'Orbitron', sans-serif !important;
    font-size     : 11px !important;
    letter-spacing: 3px !important;
    padding       : 11px 0 !important;
    margin-top    : 10px !important;
    box-shadow    : 0 4px 18px rgba(200,100,0,.32) !important;
    transition    : all .2s ease !important;
    width         : 100% !important;
}
[data-testid="stButton"] > button:hover {
    background : linear-gradient(135deg,#f09828 0%,#d07010 100%) !important;
    box-shadow : 0 6px 24px rgba(220,120,0,.45) !important;
    transform  : translateY(-2px) !important;
}

/* error box */
[data-testid="stAlert"] {
    background    : rgba(255,60,60,.08) !important;
    border-left   : 3px solid #e04040 !important;
    border-radius : 6px !important;
    color         : #c03030 !important;
}
</style>
""", unsafe_allow_html=True)

    # ── Step 3: layout — three columns to center the card ───────────────────
    gap_l, card_col, gap_r = st.columns([1, 1.35, 1])

    with card_col:
        # ── Card wrapper (inline styles only — safe in all Streamlit versions)
        st.markdown("""
<div style="
    background   : #ffffff;
    border       : 1px solid #c0d8ee;
    border-radius: 14px;
    padding      : 42px 38px 32px;
    box-shadow   : 0 8px 48px rgba(30,80,150,.13), 0 2px 8px rgba(0,0,0,.06);
    margin-top   : 40px;
">

  <!-- logo row -->
  <div style="display:flex;align-items:center;gap:12px;margin-bottom:6px;">
    <span style="font-size:36px;line-height:1;">⛽</span>
    <span style="font-family:'Orbitron',sans-serif;color:#c57800;font-size:21px;
                 letter-spacing:4px;font-weight:700;">AL-MANSURIYA</span>
  </div>

  <!-- subtitle -->
  <div style="font-family:'Rajdhani',sans-serif;font-size:10px;color:#7a90aa;
              letter-spacing:2px;text-transform:uppercase;margin-bottom:4px;">
    Gas &amp; Condensate Field &mdash; Technical Operations Center
  </div>

  <!-- amber gradient divider -->
  <div style="height:2px;
              background:linear-gradient(90deg,#e8a020 0%,#f0d080 55%,transparent 100%);
              border:none;margin:14px 0 18px;border-radius:2px;"></div>

  <!-- field badge -->
  <div style="display:inline-block;
              background:linear-gradient(135deg,#fffaea,#ffedb8);
              border:1px solid #e8c060;border-radius:20px;
              padding:3px 16px;font-size:9px;
              font-family:'Rajdhani',sans-serif;color:#7a5000;
              letter-spacing:2px;text-transform:uppercase;margin-bottom:18px;">
    &#127470;&#127478;&nbsp; Diyala, Iraq &nbsp;&middot;&nbsp;&nbsp;NMF
  </div>

</div>
""", unsafe_allow_html=True)

        # ── Streamlit widgets (must be outside custom HTML) ──────────────────
        username = st.text_input("USERNAME", key="login_user", placeholder="Enter username…")
        password = st.text_input("PASSWORD", type="password", key="login_pw",
                                 placeholder="Enter password…")

        if st.button("🔐  LOGIN TO SYSTEM", use_container_width=True):
            user = USERS.get(username.lower())
            if user and user["pw"] == hashlib.sha256(password.encode()).hexdigest():
                st.session_state["authenticated"] = True
                st.session_state["username"]      = username.lower()
                st.session_state["role"]          = user["role"]
                st.session_state["display_name"]  = user["name"]
                st.rerun()
            else:
                st.error("❌ بيانات دخول غير صحيحة — Invalid credentials")

        # ── Footer credit ─────────────────────────────────────────────────────
        st.markdown("""
<div style="font-family:'Rajdhani',sans-serif;font-size:11px;color:#8a9eb8;
            text-align:center;margin-top:20px;letter-spacing:.5px;
            border-top:1px solid #ddeaf6;padding-top:14px;">
  Prepared by &nbsp;&middot;&nbsp;
  <strong style="color:#c57800;font-weight:700;">Eng. Zainulabdeen Salah Hasan</strong><br>
  <span style="font-size:14px;color:#b0c0d4;">Reservoir Engineer &nbsp;&middot;&nbsp; M.d.O.C</span>
</div>
""", unsafe_allow_html=True)

    return False


def is_admin() -> bool:
    return st.session_state.get("role") in ("ADMIN", "ENGINEER")


def logout():
    for k in ["authenticated", "username", "role", "display_name"]:
        st.session_state.pop(k, None)
    st.rerun()
