import os
import streamlit as st
from sqlalchemy import create_engine, text
import threading

@st.cache_resource
def _get_order_sn_lock():
    return threading.Lock()

@st.cache_data(ttl=180)
def _read_ws_records(_ws, ws_name=""):
    return _ws.get_all_records()

def get_sql_engine():
    db_url = st.secrets.get("DATABASE_URL") or st.secrets.get("gcp_service_account", {}).get("DATABASE_URL", "")
    db_url = "".join(str(db_url).strip().strip("'").strip('"').split())
    db_url = db_url.replace("postgres://", "postgresql+psycopg://").replace("postgresql://", "postgresql+psycopg://")


    return create_engine(db_url, pool_pre_ping=True)


def sync_df_to_sql(df, table_name):
    if df is not None and not df.empty:
        engine = get_sql_engine()
        df.to_sql(table_name, engine, if_exists="replace", index=False)

def generate_sql_dump():
    engine = get_sql_engine()
    lines = ["-- तथ्याङ्क समन्वय कार्यालय, सुर्खेत - अनलाइन SQL ब्याकअप", "BEGIN;\n"]
    with engine.connect() as conn:
        tables = [r[0] for r in conn.execute(text("SELECT tablename FROM pg_tables WHERE schemaname='public'")).fetchall()]
        for tbl in tables:
            df = pd.read_sql(text(f'SELECT * FROM "{tbl}"'), conn)
            cols = ", ".join([f'"{c}" TEXT' for c in df.columns])
            lines.append(f'CREATE TABLE IF NOT EXISTS "{tbl}" ({cols});')
            c_names = ", ".join([f'"{c}"' for c in df.columns])
            for _, row in df.iterrows():
                vals = ", ".join(["'" + str(row[c]).replace("'", "''") + "'" for c in df.columns])
                lines.append(f'INSERT INTO "{tbl}" ({c_names}) VALUES ({vals});')
            lines.append("")
    lines.append("COMMIT;")
    return "\n".join(lines).encode("utf-8")

import gspread
from oauth2client.service_account import ServiceAccountCredentials
import pandas as pd
from docxtpl import DocxTemplate
import io
import nepali_datetime
k_code = ""

NEPALI_MONTHS = {
    1: "१ (वैशाख)", 2: "२ (जेठ)", 3: "३ (असार)", 4: "४ (साउन)",
    5: "५ (भदौ)", 6: "६ (असोज)", 7: "७ (कात्तिक)", 8: "८ (मंसिर)",
    9: "९ (पुस)", 10: "१० (माघ)", 11: "११ (फागुन)", 12: "१२ (चैत)"
}

def get_nepali_today():
    try:
        return nepali_datetime.date.today()
    except Exception:
        return nepali_datetime.date(2083, 9, 4)

def to_nepali(val):
    eng_to_nep = str.maketrans("0123456789", "०१२३४५६७८९")
    return str(val).translate(eng_to_nep)

st.set_page_config(page_title="अनलाइन भ्रमण आदेश - तथ्याङ्क समन्वय कार्यालय", page_icon="✈️", layout="wide")
# ==================== USER ID & ROLE LOGIN ====================
import hashlib
import hmac

def _check_pw(plain_text: str, saved_hash: str) -> bool:
    digest = hashlib.sha256(plain_text.encode("utf-8")).hexdigest()
    return hmac.compare_digest(digest, saved_hash.strip().lower())

if "authenticated" not in st.session_state:
    st.session_state.authenticated = False

if not st.session_state.authenticated or "auth_user" not in st.session_state:
    st.title("🔒 तथ्याङ्क समन्वय कार्यालय, सुर्खेत")
    st.subheader("भ्रमण व्यवस्थापन प्रणाली लगइन")
    u_in = st.text_input("युजर आईडी (User ID) लेख्नुहोस्:").strip().lower()
    pin_in = st.text_input("पासवर्ड (Password) लेख्नुहोस्:", type="password")
    if st.button("प्रवेश गर्नुहोस्", type="primary"):
        rec = st.secrets.get("app_users", {}).get(u_in)
        _saved_h = str(rec.get("pw_hash", "")).strip().lower() if rec else ""
        if rec:
            try:
                _gc = gspread.service_account(filename="credentials.json") if os.path.exists("credentials.json") else gspread.service_account_from_dict(dict(st.secrets["gcp_service_account"]))
                _pws = _gc.open("Bhraman_Aadesh_Record").worksheet("user_passwords")
                for _pr in reversed(_read_ws_records(_pws, "user_passwords")):

                    if str(_pr.get("username", "")).strip().lower() == str(u_in).strip().lower() and str(_pr.get("pw_hash", "")).strip():
                        _saved_h = str(_pr.get("pw_hash", "")).strip().lower()
                        break
            except Exception:
                pass
        if rec and _check_pw(pin_in, _saved_h):

            st.session_state.authenticated = True
            st.session_state["auth_user"] = {
                "username": u_in,
                "name": str(rec.get("name", u_in)).strip(),
                "role": str(rec.get("role", "staff")).strip().lower(),
            }
            st.rerun()
        else:
            st.error("❌ युजर आईडी वा पासवर्ड मिलेन! कृपया सही विवरण राख्नुहोस्।")
    st.stop()

current_user = st.session_state["auth_user"]
is_admin = current_user["role"] == "admin"

with st.sidebar:
    st.write(f"प्रयोगकर्ता: **{current_user['name']}**")
    if st.button("लगआउट गर्नुहोस्", key="btn_logout_user"):
        st.session_state.authenticated = False
        st.session_state.pop("auth_user", None)
        st.rerun()
if is_admin:
    with st.expander("एडमिन: सबै कर्मचारीको एकमुष्ट Secrets ब्लक बनाउनुहोस्"):
        with st.form("admin_bulk_users_form"):
            bulk_text = st.text_area(
                "प्रति लाइन: username, पूरा नाम, पासवर्ड, role (role नलेखे staff मानिन्छ)",
                height=160,
                placeholder="laxman, लक्ष्मण कडेल, Temp@104, staff\nbinod, बिनोद आचार्य, Temp@101, admin",
            )
            overwrite_existing = st.checkbox("पहिले नै Secrets मा भए पनि नयाँ पासवर्डको ब्लक बनाउनुहोस्")

            bulk_btn = st.form_submit_button("सबैको Secrets ब्लक तयार गर्नुहोस्")

        if bulk_btn:
            import hashlib

            existing = st.secrets.get("app_users", {})
            existing_names = {
                str(v.get("name", "")).strip()
                for v in existing.values()
                if isinstance(v, dict)
            }
            blocks = []
            skipped = []
            errors = []

            for line_no, raw_line in enumerate(bulk_text.splitlines(), start=1):
                line = raw_line.strip()
                if not line:
                    continue
                parts = [p.strip() for p in line.split(",")]
                if len(parts) < 3:
                    errors.append(f"लाइन {line_no}: कम्तीमा username, पूरा नाम, पासवर्ड चाहिन्छ।")
                    continue
                uid_clean = parts[0].lower()
                name_clean = parts[1]
                pw_clean = parts[2]
                role_clean = parts[3].lower() if len(parts) >= 4 and parts[3] else "staff"

                if not uid_clean.isidentifier():
                    errors.append(f"लाइन {line_no}: '{uid_clean}' मान्य username होइन।")
                elif role_clean not in ("staff", "admin"):
                    errors.append(f"लाइन {line_no}: role 'staff' वा 'admin' मात्र हुनुपर्छ।")
                elif (not overwrite_existing) and (uid_clean in existing or name_clean in existing_names):

                    skipped.append(f"{uid_clean} ({name_clean})")
                else:
                    pw_hash = hashlib.sha256(pw_clean.encode("utf-8")).hexdigest()
                    blocks.append(
                        f"[app_users.{uid_clean}]\n"
                        f'name = "{name_clean}"\n'
                        f'role = "{role_clean}"\n'
                        f'pw_hash = "{pw_hash}"'
                    )

            for err in errors:
                st.error(err)
            if skipped:
                st.info("पहिले नै Secrets मा भएकाले छोडिएका: " + ", ".join(skipped))
            if blocks:
                st.success(f"जम्मा {len(blocks)} जनाको ब्लक तयार भयो। तलको पूरा कोड कपी गरी Settings → Secrets मा पेस्ट गर्नुहोस्:")
                st.code("\n\n".join(blocks), language="toml")

# Google Sheets Connection

@st.cache_resource
def get_google_sheet():
    if os.path.exists("credentials.json"):
        client = gspread.service_account(filename="credentials.json")
    else:
        creds_dict = dict(st.secrets["gcp_service_account"])
        client = gspread.service_account_from_dict(creds_dict)
    return client.open("Bhraman_Aadesh_Record")
import hashlib
import hmac

def get_or_create_pw_ws():
    spreadsheet = get_google_sheet()
    try:
        return spreadsheet.worksheet("user_passwords")
    except Exception:
        ws = spreadsheet.add_worksheet(title="user_passwords", rows=100, cols=2)
        ws.append_row(["username", "pw_hash"])
        return ws

def get_active_pw_hash(username: str, secret_hash: str) -> str:
    uid = str(username).strip().lower()
    try:
        pw_ws = get_or_create_pw_ws()
        for row in reversed(_read_ws_records(pw_ws, "user_passwords")):

            if str(row.get("username", "")).strip().lower() == uid:
                sheet_hash = str(row.get("pw_hash", "")).strip().lower()
                if sheet_hash:
                    return sheet_hash
    except Exception:
        pass
    return str(secret_hash).strip().lower()

def render_change_password_box(current_uid: str, secret_hash: str):
    with st.expander("पासवर्ड परिवर्तन गर्नुहोस्"):
        with st.form("self_change_pw_form"):
            old_pw = st.text_input("हालको पासवर्ड", type="password")
            new_pw1 = st.text_input("नयाँ पासवर्ड", type="password")
            new_pw2 = st.text_input("नयाँ पासवर्ड (फेरि लेख्नुहोस्)", type="password")
            save_pw = st.form_submit_button("पासवर्ड अपडेट गर्नुहोस्")

        if save_pw:
            old_clean = old_pw.strip()
            new1_clean = new_pw1.strip()
            new2_clean = new_pw2.strip()
            active_hash = get_active_pw_hash(current_uid, secret_hash)
            old_hash = hashlib.sha256(old_clean.encode("utf-8")).hexdigest()

            if not old_clean or not new1_clean:
                st.error("हालको र नयाँ दुवै पासवर्ड अनिवार्य छन्।")
            elif not active_hash or not hmac.compare_digest(old_hash, active_hash):
                st.error("हालको पासवर्ड मिलेन।")
            elif len(new1_clean) < 6:
                st.error("नयाँ पासवर्ड कम्तीमा ६ अक्षरको राख्नुहोस्।")
            elif new1_clean != new2_clean:
                st.error("नयाँ पासवर्ड दुवै बाकसमा एउटै मिलेन।")
            else:
                new_hash = hashlib.sha256(new1_clean.encode("utf-8")).hexdigest()
                pw_ws = get_or_create_pw_ws()
                pw_ws.append_row([str(current_uid).strip().lower(), new_hash])
                st.success("पासवर्ड सफलतापूर्वक परिवर्तन भयो। अर्को पटक लगइन गर्दा नयाँ पासवर्ड प्रयोग गर्नुहोस्।")


def generate_word_doc(context):
    doc = DocxTemplate("template.docx")
    doc.render(context)
    bio = io.BytesIO()
    doc.save(bio)
    return bio.getvalue()

@st.cache_data(ttl=180)
def load_sheet_data():
    sh = get_google_sheet()
    rec_data = sh.worksheet("Records").get_all_records()
    emp_data = sh.worksheet("Employees").get_all_records()
    try:
        p_df = pd.DataFrame(sh.worksheet("Programs").get_all_records())
        p_list = p_df["कार्यक्रम"].tolist()
    except Exception:
        p_list = ["नेपाल श्रम शक्ति सर्वेक्षण", "स्थानीय तह प्रोफाइल निर्माण", "प्रशासनिक तथा नियमित कार्य", "अन्य"]
    r_df = pd.DataFrame(rec_data)
    e_df = pd.DataFrame(emp_data)
 
    return r_df, e_df, p_list

try:
    sheet = get_google_sheet()
    records_ws = sheet.worksheet("Records")
    emp_ws = sheet.worksheet("Employees")
    records_df, emp_df, program_list = load_sheet_data()
    if not is_admin and "कर्मचारीको नाम" in records_df.columns:
        records_df = records_df[
            records_df["कर्मचारीको नाम"].astype(str).str.strip()
            == str(current_user.get("name", "")).strip()
        ].copy()


except Exception as e:
    st.error(f"Google Sheet जडान हुन सकेन। विवरण: {e}")
    st.stop()

import base64
import os

def _get_logo_data_uri():
    base_dir = os.path.dirname(os.path.abspath(__file__))
    fpath = os.path.join(base_dir, "gov_logo.jpg")
    if os.path.exists(fpath):
        with open(fpath, "rb") as f:
            b64 = base64.b64encode(f.read()).decode("utf-8")
        return f"data:image/jpeg;base64,{b64}"
    return ""


_logo_uri = _get_logo_data_uri()
_logo_html = (
        f'<img src="{_logo_uri}" style="width:86px;height:86px;object-fit:cover;border-radius:50%;flex-shrink:0;" alt="Logo">'


    if _logo_uri else ""
)



st.markdown(f"""
<style>
        .block-container {{ padding-top: 3.4rem; padding-bottom: 1.5rem; }}

    .gov-banner {{
        display: flex;
        align-items: center;
        gap: 16px;
        background: #1D4273;

        color: #ffffff;
        padding: 15px 22px;
        border-radius: 10px;
        border-bottom: 4px solid #DC143C;
        margin-bottom: 12px;
    }}
    .gov-banner h2 {{ margin: 0; font-size: 1.45rem; color: #ffffff; line-height: 1.25; }}
    .gov-banner p {{ margin: 4px 0 0 0; font-size: 0.92rem; color: #E8F0FE; }}
    .gov-banner small {{ display: block; font-size: 0.78rem; color: #DCE6F9; margin-bottom: 2px; }}
    .gov-banner .internal-note {{
        display: inline-block;
        margin-top: 6px;
        font-size: 0.74rem;
        color: #F8FAFC;
        background: rgba(255, 255, 255, 0.14);
        padding: 2px 8px;
        border-radius: 4px;
    }}
</style>
""", unsafe_allow_html=True)

_banner_html = (
    '<div class="gov-banner">'
    f'{_logo_html}'
    '<div>'
    '<small style="line-height:1.45;font-size:0.86rem;color:#FFFFFF;">'
    'नेपाल सरकार<br>'
    'प्रधानमन्त्री तथा मन्त्रिपरिषद्को कार्यालय<br>'
    'राष्ट्रिय तथ्याङ्क कार्यालय'
    '</small>'
    '<h2 style="margin:3px 0 4px 0;padding:0;font-size:1.5rem;color:#FFFFFF;">तथ्याङ्क समन्वय कार्यालय, सुर्खेत</h2>'
    '<p>एकीकृत भ्रमण आदेश (२२३), प्रतिवेदन (९०९), खर्च बिल (२२४) तथा भुक्तानी व्यवस्थापन प्रणाली</p>'
    '<span class="internal-note">आन्तरिक कार्यसहजीकरण उपकरण — कागजात प्रिन्ट गरी आधिकारिक हस्ताक्षर पश्चात् मात्र लागू हुने</span>'
    '</div>'
    '</div>'
)

st.markdown(_banner_html, unsafe_allow_html=True)


_tot_ord = len(records_df)
_pend_rec = 0
_pend_app = 0
_approved = _tot_ord



m1, m2, m3, m4 = st.columns(4)
m1.metric("📄 जम्मा अभिलेख", to_nepali(_tot_ord))
m2.metric("⏳ सिफारिस बाँकी", to_nepali(_pend_rec))
m3.metric("📝 स्वीकृति बाँकी", to_nepali(_pend_app))
m4.metric("✅ स्वीकृत आदेश", to_nepali(_approved))


APPROVAL_MODE = False  # पछि पुरानै सिधै आदेश नं. आउने प्रणालीमा फर्काउन यसलाई False बनाउनुहोस्

if APPROVAL_MODE:
    tab1, tab_app, tab2, tab3, tab4, tab_niv = st.tabs([
        "📝 नयाँ आदेश",
        "✅ स्वीकृति",
        "📁 आदेश प्रिन्ट",
        "📄 प्रतिवेदन",
        "🧾 खर्च बिल",
        "✉️ निवेदन",
    ])
else:
       tab1, tab_bhuktani, tab2, tab3, tab4, tab_niv = st.tabs([
        "नयाँ आदेश",
        "भुक्तानी विवरण",
        "आदेश प्रिन्ट",
        "प्रतिवेदन",
        "खर्च बिल",
        "निवेदन",
    ])





# ================= TAB 1: NEW TRAVEL ORDER =================
with tab1:
    with st.form("travel_order_form"):
        st.markdown("#### १. आदेश मिति, कर्मचारी र कार्यक्रम")
        _td = get_nepali_today()
        _yrs = [2082, 2083, 2084, 2085]
        col1, col2, col3 = st.columns(3)
        with col1:
            o_year = to_nepali(st.selectbox("आदेश साल :red[*]", _yrs, index=_yrs.index(_td.year) if _td.year in _yrs else 1, format_func=to_nepali, key="oy"))
        with col2:
            o_month = to_nepali(st.selectbox("आदेश महिना :red[*]", list(NEPALI_MONTHS.keys()), index=_td.month - 1, format_func=lambda x: NEPALI_MONTHS[x], key="om"))
        with col3:
            o_day = to_nepali(st.selectbox("आदेश गते :red[*}", list(range(1, 33)), index=_td.day - 1, format_func=to_nepali, key="od"))

        col_e, col_pr = st.columns(2)
        with col_e:
            emp_name = st.selectbox("भ्रमण गर्ने कर्मचारीको नाम :red[*]", emp_df["नाम"].tolist())
        with col_pr:
            _raw_prog = st.selectbox("कुन कार्यक्रम अन्तर्गत हो? :red[*]", program_list)
            program_name = _raw_prog.split(" ")[0].strip() if (_raw_prog and "." in _raw_prog.split(" ")[0]) else _raw_prog

        import re

        LOCAL_BODIES = {
            "सुर्खेत": [
                "वीरेन्द्रनगर न.पा.", "भेरीगङ्गा न.पा.", "गुर्भाकोट न.पा.", "पञ्चपुरी न.पा.", "लेकबेशी न.पा.",
                "चौकुने गा.पा.", "बराहताल गा.पा.", "चिङ्गाड गा.पा.", "सिम्ता गा.पा.",
            ],
            "दैलेख": [
                "नारायण न.पा.", "दुल्लु न.पा.", "चामुण्डा बिन्द्रासैनी न.पा.", "आठबीस न.पा.",
                "भगवतीमाई गा.पा.", "गुराँस गा.पा.", "डुङ्गेश्वर गा.पा.", "नौमूले गा.पा.",
                "महाबु गा.पा.", "भैरवी गा.पा.", "ठाँटीकाँध गा.पा.",
            ],
            "जाजरकोट": [
                "भेरी न.पा.", "छेडागाड न.पा.", "नलगाड न.पा.",
                "बारेकोट गा.पा.", "कुशे गा.पा.", "जुनीचाँदे गा.पा.", "शिवालय गा.पा.",
            ],
            "रुकुम पश्चिम": [
                "मुसिकोट न.पा.", "चौरजहारी न.पा.", "आठबिसकोट न.पा.",
                "बाँफिकोट गा.पा.", "त्रिवेणी गा.पा.", "सानीभेरी गा.पा.",
            ],
            "सल्यान": [
                "शारदा न.पा.", "बागचौर न.पा.", "बनगाड कुपिण्डे न.पा.",
                "कालीमाटी गा.पा.", "त्रिवेणी गा.पा.", "कपुरकोट गा.पा.", "छत्रेश्वरी गा.पा.",
                "सिद्धकुमाख गा.पा.", "कुमाख गा.पा.", "दार्मा गा.पा.",
            ],
        }

        col_p1, col_p2 = st.columns(2)
        with col_p1:
            palika_opts = [f"{p}, {d}" for d, ps in LOCAL_BODIES.items() for p in ps]
            sel_palikas = st.multiselect("५. भ्रमण गर्ने स्थान (नपा/गापा र जिल्ला टाइप वा छान्नुहोस्) :red[*]", palika_opts, key="palika_sel_all")

            extra_place = st.text_input("अन्य स्थान / अन्य जिल्ला भए यहाँ टाइप गर्नुहोस् (ऐच्छिक)", "", key="extra_place_box")
            _by_dist = {}
            for _item in sel_palikas:
                _p_part, _d_part = [x.strip() for x in _item.split(",", 1)]
                _by_dist.setdefault(_d_part, []).append(_p_part)
            _grouped = [f"{', '.join(_ps)} ({_d})" for _d, _ps in _by_dist.items()]
            if extra_place.strip():
                _grouped.append(extra_place.strip())
            place = ", ".join(_grouped)


        with col_p2:
            clean_prog_title = re.sub(r"^[0-9०-९]+(?:\.[0-9०-९]+)*\s*[-–:]?\s*", "", str(_raw_prog or "")).strip()
            if st.session_state.get("_last_prog_for_purpose") != clean_prog_title:
                st.session_state["_last_prog_for_purpose"] = clean_prog_title
                st.session_state["purpose_in_box"] = clean_prog_title
            purpose = st.text_input("६. भ्रमण गर्ने उद्देश्य", key="purpose_in_box", placeholder="यहाँ पूरै उद्देश्य टाइप गर्न वा सच्याउन सक्नुहुन्छ")



        st.markdown("#### २. भ्रमण अवधि")
        c1, c2, c3, c4, c5, c6 = st.columns(6)
        with c1:
            s_year = to_nepali(st.selectbox("देखि साल :red[*]", _yrs, index=_yrs.index(_td.year) if _td.year in _yrs else 1, format_func=to_nepali, key="sy"))
        with c2:
            s_month = to_nepali(st.selectbox("देखि महिना :red[*]", list(NEPALI_MONTHS.keys()), index=_td.month - 1, format_func=lambda m: f"{to_nepali(m)} ({NEPALI_MONTHS[m]})", key="sm"))
        with c3:
            s_day = to_nepali(st.selectbox("देखि गते :red[*]", list(range(1, 33)), index=_td.day - 1, format_func=to_nepali, key="sd"))
        with c4:
            e_year = to_nepali(st.selectbox("सम्म साल :red[*]", _yrs, index=_yrs.index(_td.year) if _td.year in _yrs else 1, format_func=to_nepali, key="ey"))
        with c5:
            e_month = to_nepali(st.selectbox("सम्म महिना :red[*]", list(NEPALI_MONTHS.keys()), index=_td.month - 1, format_func=lambda m: f"{to_nepali(m)} ({NEPALI_MONTHS[m]})", key="em"))
        with c6:
            e_day = to_nepali(st.selectbox("सम्म गते :red[*]", list(range(1, 33)), index=_td.day - 1, format_func=to_nepali, key="ed"))

        st.markdown("#### ३. साधन, पेश्की र अन्य विवरण")
        col_v, col_a, col_k = st.columns(3)
        with col_v:
            vehicle = st.selectbox("८. भ्रमण गर्ने साधन :red[*]", ["सरकारी", "सार्वजनिक", "भाडाको"])
        with col_a:
            advance = st.text_input("९. माग गरिएको पेश्की रकम (रु.)", "0")
        with col_k:
            k_code = st.text_input("क्रियाकलाप कोड (यदि छ भने)", "")
            if not k_code.strip(): k_code = program_name
            if k_code.strip(): purpose = f"{purpose.strip()} (क्रियाकलाप नं.: {to_nepali(k_code.strip())})"

            col_other, col_rem = st.columns(2)
        with col_other:
            other_details = st.text_input("१०. भ्रमण सम्बन्धी अन्य आवश्यक विवरण", "")
        with col_rem:
            remarks = st.text_input("कैफियत (आवश्यक भएमा)", "")

        if APPROVAL_MODE:
            col_rec_by, col_app_by = st.columns(2)
            with col_rec_by:
                rec_by = st.selectbox("११. सिफारिसकर्ताको नाम", emp_df["नाम"].tolist(), index=1 if len(emp_df) > 1 else 0)
            with col_app_by:
                app_by = st.selectbox("१२. स्वीकृतकर्ताको नाम", emp_df["नाम"].tolist(), index=0)

        btn_label = "📤 सिफारिसका लागि पेश गर्नुहोस्" if APPROVAL_MODE else "✅ दर्ता गर्नुहोस् र भ्रमण आदेश तयार पार्नुहोस्"
        submitted = st.form_submit_button(btn_label)

    if submitted:
        k_code = ""
        if not str(emp_name).strip() or not str(place).strip() or not str(purpose).strip():
            st.warning("कृपया * चिन्ह भएका सबै अनिवार्य विवरण ('कर्मचारीको नाम', 'भ्रमण गर्ने स्थान', 'भ्रमण गर्ने उद्देश्य') भर्नुहोस्।")

        else:
            emp_row = emp_df[emp_df["नाम"] == emp_name].iloc[0]
            emp_id = str(emp_row["संकेत नं."])
            emp_post = str(emp_row["पद"])

            all_records = _read_ws_records(records_ws, "Records")

            _d_map = str.maketrans("०१२३४५६७८९", "0123456789")
            _norm = lambda v: "".join(ch for ch in str(v).translate(_d_map) if ch.isdigit())
            for rec in all_records:
                r_name = str(rec.get("नाम", rec.get("कर्मचारीको नाम", ""))).strip()
                if (r_name == emp_name.strip() and
                    _norm(rec.get("देखि साल", "")) == _norm(s_year) and
                    _norm(rec.get("देखि महिना", "")) == _norm(s_month) and
                    _norm(rec.get("देखि गते", "")) == _norm(s_day)):
                    st.error(f"⚠️ {emp_name} को मिति {s_year}/{s_month}/{s_day} को भ्रमण आदेश पहिले नै दर्ता भइसकेको छ!")
                    st.stop()

            if APPROVAL_MODE:
                new_row = [
                    "विचाराधीन", o_year, o_month, o_day, emp_id, emp_name, emp_post,
                    place, purpose, s_year, s_month, s_day, e_year, e_month, e_day,
                    vehicle, advance, other_details, k_code, program_name,
                    "", "", "", remarks, "सिफारिस बाँकी",
                    f"सिफारिसकर्ता: {rec_by} | स्वीकृतकर्ता: {app_by}"
                ]
                records_ws.append_row(new_row)
                st.cache_data.clear()
                st.success(f"✅ माग पेश भयो! पहिले सिफारिसकर्ता ({rec_by}) कहाँ पठाइएको छ।")
            else:
                with _get_order_sn_lock():
                    max_sn = 0
                    for _v in records_ws.col_values(1)[1:]:
                        d = _norm(_v)
                        if d and d.isdigit():
                            max_sn = max(max_sn, int(d))
                    next_sn = max_sn + 1

                    new_row = [
                        next_sn, o_year, o_month, o_day, emp_id, emp_name, emp_post,
                        place, purpose, s_year, s_month, s_day, e_year, e_month, e_day,
                        vehicle, advance, other_details, k_code, program_name,
                        "", "", "", remarks, "स्वीकृत", current_user["username"]
                    ]
                    records_ws.append_row(new_row)
                    st.cache_data.clear()

                v1 = "✓" if vehicle == "सरकारी" else ""
                v2 = "✓" if vehicle == "सार्वजनिक" else ""
                v3 = "✓" if vehicle == "भाडाको" else ""


                context = {
                    "sn": to_nepali(next_sn),
                    "order_date": f"{o_year}/{o_month}/{o_day}",
                    "name": emp_name,
                    "emp_id": emp_id,
                    "post": emp_post,
                    "place": place,
                    "purpose": purpose,
                    "start_date": f"{s_year}/{s_month}/{s_day}",
                    "end_date": f"{e_year}/{e_month}/{e_day}",
                    "vehicle_text": vehicle,
                    "v1": v1,
                    "v2": v2,
                    "v3": v3,
                    "advance": advance if advance != "0" else "नलिएको",
                    "other_details": other_details
                }

                doc_bytes = generate_word_doc(context)

                st.success(f"सफलतापूर्वक दर्ता भयो! तपाईंको भ्रमण आदेश क्र.सं. **{next_sn}** हो।")
                st.download_button(
                    label="📥 भ्रमण आदेश डाउनलोड गर्नुहोस् (Word फाइल)",
                    data=doc_bytes,
                    file_name=f"Bhraman_Aadesh_{next_sn}_{emp_name}.docx",
                    mime="application/vnd.openxmlformats-officedocument.wordprocessingml.document"
                )


# ================= TAB_APP: RECOMMENDATION & APPROVAL =================
if APPROVAL_MODE:
    with tab_app:
        st.markdown("### ✅ चरणबद्ध सिफारिस तथा स्वीकृति")
        all_recs_raw = records_ws.get_all_values()
        if len(all_recs_raw) > 1:
            rows = all_recs_raw[1:]
            _d_map = str.maketrans("०१२३४५६७८९", "0123456789")

            max_sn = 0
            for r in rows:
                s_digits = "".join(ch for ch in str(r[0]).translate(_d_map) if ch.isdigit())
                if s_digits:
                    max_sn = max(max_sn, int(s_digits))

            sub_rec, sub_app = st.tabs(["१️⃣ सिफारिसकर्ताको इनबक्स (सिफारिस बाँकी)", "२️⃣ स्वीकृतकर्ताको इनबक्स (स्वीकृति बाँकी)"])

            # १. सिफारिसकर्ताको खण्ड (पासवर्ड: 2070)
            with sub_rec:
                rec_pin = st.text_input("🔐 सिफारिसकर्ताको पासवर्ड (PIN) हान्नुहोस्:", type="password", key="rec_pin_in")
                if rec_pin != "2070":
                    st.info("सिफारिस गर्नका लागि कृपया माथि पासवर्ड (PIN) हान्नुहोस्।")
                else:
                    rec_found = False
                    for idx, r in enumerate(rows, start=2):
                        status_val = r[24].strip() if len(r) > 24 else "स्वीकृत"
                        if status_val == "सिफारिस बाँकी":
                            rec_found = True
                            with st.container(border=True):
                                st.markdown(f"**👤 निवेदक: {r[5]} ({r[6]})**")
                                st.write(f"📍 **स्थान:** {r[7]} | 🎯 **उद्देश्य:** {r[8]}")
                                st.write(f"📅 **अवधि:** {r[9]}-{r[10]}-{r[11]} देखि {r[12]}-{r[13]}-{r[14]} सम्म")
                                if len(r) > 25 and r[25]:
                                    st.info(f"📋 {r[25]}")
                                c1, c2 = st.columns(2)
                                if c1.button("👍 सिफारिस गर्नुहोस् (स्वीकृतकर्ताकहाँ पठाउनुहोस्)", key=f"rec_btn_{idx}", use_container_width=True):
                                    prev_info = r[25] if len(r) > 25 else ""
                                    records_ws.update_cell(idx, 25, "सिफारिस भएको")
                                    records_ws.update_cell(idx, 26, f"{prev_info} | सिफारिस मिति: {get_nepali_today()}".strip(" |"))
                                    try:
                                                     sync_df_to_sql(pd.DataFrame(_read_ws_records(records_ws, "Records")), "bhraman_records")

                                    except Exception:
                                        pass
                                    st.cache_data.clear()
                                    st.success("सिफारिस सम्पन्न भयो! अब स्वीकृतकर्ताको इनबक्समा पठाइएको छ।")
                                    st.rerun()
                                if c2.button("❌ अस्वीकृत / फिर्ता", key=f"rej_rec_{idx}", use_container_width=True):
                                    records_ws.update_cell(idx, 25, "अस्वीकृत")
                                    try:
                                        sync_df_to_sql(pd.DataFrame(records_ws.get_all_records()), "bhraman_records")
                                    except Exception:
                                        pass
                                    st.cache_data.clear()
                                    st.rerun()
                    if not rec_found:
                        st.success("सिफारिसका लागि कुनै विचाराधीन निवेदन बाँकी छैन।")

            # २. स्वीकृतकर्ताको खण्ड (पासवर्ड: 2070)
            with sub_app:
                app_pin = st.text_input("🔐 स्वीकृतकर्ताको पासवर्ड (PIN) हान्नुहोस्:", type="password", key="app_pin_in")
                if app_pin != "2070":
                    st.info("स्वीकृत गर्नका लागि कृपया माथि पासवर्ड (PIN) हान्नुहोस्।")
                else:
                    app_found = False
                    for idx, r in enumerate(rows, start=2):
                        status_val = r[24].strip() if len(r) > 24 else "स्वीकृत"
                        if status_val == "सिफारिस भएको":
                            app_found = True
                            with st.container(border=True):
                                st.markdown(f"**👤 निवेदक: {r[5]} ({r[6]})** — *(सिफारिस भइसकेको)*")
                                st.write(f"📍 **स्थान:** {r[7]} | 🎯 **उद्देश्य:** {r[8]}")
                                st.write(f"📅 **अवधि:** {r[9]}-{r[10]}-{r[11]} देखि {r[12]}-{r[13]}-{r[14]} सम्म")
                                if len(r) > 25 and r[25]:
                                    st.info(f"📋 {r[25]}")
                                c1, c2 = st.columns(2)
                                if c1.button("✅ स्वीकृत गर्नुहोस् (आदेश नं. प्रदान गर्नुहोस्)", key=f"app_btn_{idx}", use_container_width=True):
                                    next_approved_sn = max_sn + 1
                                    prev_info = r[25] if len(r) > 25 else ""
                                    records_ws.update_cell(idx, 1, to_nepali(next_approved_sn))
                                    records_ws.update_cell(idx, 25, "स्वीकृत")
                                    records_ws.update_cell(idx, 26, f"{prev_info} | स्वीकृत मिति: {get_nepali_today()} (आदेश नं. {to_nepali(next_approved_sn)})".strip(" |"))
                                    try:
                                                        sync_df_to_sql(pd.DataFrame(_read_ws_records(records_ws, "Records")), "bhraman_records")

                                    except Exception:
                                        pass
                                    st.cache_data.clear()
                                    st.success(f"🎉 स्वीकृत भयो! आधिकारिक भ्रमण आदेश नं. {to_nepali(next_approved_sn)} प्रदान गरियो।")
                                    st.rerun()
                                if c2.button("❌ अस्वीकृत / फिर्ता", key=f"rej_app_{idx}", use_container_width=True):
                                    records_ws.update_cell(idx, 25, "अस्वीकृत")
                                    try:
                                                        sync_df_to_sql(pd.DataFrame(_read_ws_records(records_ws, "Records")), "bhraman_records")

                                    except Exception:
                                        pass
                                    st.cache_data.clear()
                                    st.rerun()
                    if not app_found:
                        st.info("हाल स्वीकृतिका लागि सिफारिस भई आएको कुनै निवेदन छैन।")




# ================= TAB 2: VIEW & RE-DOWNLOAD PAST RECORDS =================
with tab2:
    st.markdown("### दर्ता भइसकेका भ्रमण आदेशहरू")
    @st.cache_data(ttl=180)
    def _cached_records(_ws):
        return _ws.get_all_records()

    records_data = _cached_records(records_ws)

    if not records_data:
        st.info("अहिलेसम्म कुनै रेकर्ड दर्ता भएको छैन।")
    else:
        rec_df = pd.DataFrame(records_data)
        
        col_f1, col_f2, col_f3 = st.columns(3)
        with col_f1:
            filter_emp = st.selectbox("कर्मचारीअनुसार छान्नुहोस्", ["सबै"] + list(rec_df["कर्मचारीको नाम"].unique()))
        with col_f2:
            prog_options = ["सबै"] + [p for p in rec_df["कार्यक्रम"].unique() if str(p).strip() != ""]
            filter_prog = st.selectbox("कार्यक्रमअनुसार छान्नुहोस्", prog_options)
        with col_f3:
            search_place = st.text_input("भ्रमण स्थान वा उद्देश्य खोज्नुहोस्")

        filtered_df = rec_df.copy()
        if filter_emp != "सबै":
            filtered_df = filtered_df[filtered_df["कर्मचारीको नाम"] == filter_emp]
        if filter_prog != "सबै":
            filtered_df = filtered_df[filtered_df["कार्यक्रम"] == filter_prog]
        if search_place:
            filtered_df = filtered_df[
                filtered_df["भ्रमण स्थान"].astype(str).str.contains(search_place, case=False) |
                filtered_df["भ्रमण उद्देश्य"].astype(str).str.contains(search_place, case=False)
            ]

        st.markdown("---")
        st.markdown("#### स्वीकृत भ्रमण आदेश प्रिन्ट / डाउनलोड गर्नुहोस्")
        _ord_list = sorted(filtered_df["क्र.सं."].dropna().tolist(), key=lambda x: int(str(x).strip()) if str(x).strip().isdigit() else 0, reverse=True)
        def _fmt_ord_opt(sn):
            _r = filtered_df[filtered_df["क्र.सं."] == sn].iloc[0]
            _nm = _r.get("कर्मचारीको नाम", _r.get("नाम", ""))
            _s = f"{_r.get('देखि साल', '')}/{_r.get('देखि महिना', '')}/{_r.get('देखि गते', '')}"
            _e = f"{_r.get('सम्म साल', '')}/{_r.get('सम्म महिना', '')}/{_r.get('सम्म गते', '')}"
            return f"{sn} — {_nm} ({_s} - {_e})"
        selected_sn = st.selectbox("भ्रमण आदेश (लेटेस्ट माथि: क्र.सं., कर्मचारी र अवधि) छान्नुहोस्", _ord_list, index=0, format_func=_fmt_ord_opt)

        
        if st.button("आदेशको Word फाइल तयार पार्नुहोस्"):
            row = filtered_df[filtered_df["क्र.सं."] == selected_sn].iloc[0]
            veh = str(row["साधन"])
            old_context = {
                "sn": to_nepali(row["क्र.सं."]),
                "order_date": to_nepali(f"{row['आदेश साल']}/{row['आदेश महिना']}/{row['आदेश गते']}"),
                "name": row["कर्मचारीको नाम"],
                "emp_id": to_nepali(row["संकेत नं."]),
                "post": row["पद"],
                "place": row["भ्रमण स्थान"],
                "purpose": row["भ्रमण उद्देश्य"],
                "start_date": to_nepali(f"{row['देखि साल']}/{row['देखि महिना']}/{row['देखि गते']}"),
                "end_date": to_nepali(f"{row['सम्म साल']}/{row['सम्म महिना']}/{row['सम्म गते']}"),
                "v1": "✓" if "सरकारी" in veh else "",
                "v2": "✓" if "सार्वजनिक" in veh else "",
                "v3": "✓" if "भाडा" in veh else "",
                "advance": to_nepali(row["पेश्की"]) if str(row["पेश्की"]) != "0" else "नलिएको",
                "other_details": row.get("भ्र.सम्बन्धी अन्य आदेश", "")
            }

            old_doc_bytes = generate_word_doc(old_context)
            st.download_button(
                label=f"📥 क्र.सं. {selected_sn} ({row['कर्मचारीको नाम']}) डाउनलोड गर्नुहोस्",
                data=old_doc_bytes,
                file_name=f"Bhraman_Aadesh_{selected_sn}_{row['कर्मचारीको नाम']}.docx",
                mime="application/vnd.openxmlformats-officedocument.wordprocessingml.document"
            )
    st.markdown("---")
    _show_df = filtered_df
    if not is_admin:
        _c = _show_df["कर्मचारीको नाम"].astype(str).str.strip() == current_user["name"]
        if "created_by" in _show_df.columns:
            _c = _c | (_show_df["created_by"].astype(str).str.strip().str.lower() == current_user["username"])
        _show_df = _show_df[_c]
         

    if is_admin:
        st.dataframe(_show_df.iloc[::-1], use_container_width=True, hide_index=True)

        with st.expander("दर्ता / स्वीकृत भइसकेको भ्रमण आदेश सच्याउनुहोस् (कार्यालय लगइन मात्र)", expanded=False):
            _raw_all = records_ws.get_all_values()
            if len(_raw_all) > 1:
                _data_rows = _raw_all[1:]
                _sn_map = {str(r[0]).strip(): (i + 2, r) for i, r in enumerate(_data_rows) if len(r) >= 9 and str(r[0]).strip()}
                if _sn_map:
                    _ed_sn = st.selectbox("सच्याउने भ्रमण आदेश क्र.सं. छान्नुहोस्", list(_sn_map.keys())[::-1], key="adm_ed_sn")
                    _row_idx, _rvals = _sn_map[_ed_sn]
                    _hdrs = _raw_all[0]
                    _max_cols = max(len(_hdrs), len(_rvals), 23)
                    _padded = list(_rvals) + [""] * (_max_cols - len(_rvals))
                    _new_vals = {}
                    with st.form("adm_edit_order_form"):
                        st.text_input("भ्रमण आदेश क्र.सं. (लक)", value=str(_ed_sn), disabled=True, key=f"adm_sn_lk_{_ed_sn}")
                        _c_ed1, _c_ed2 = st.columns(2)
                        _vis_i = 0
                        for _ci in range(1, _max_cols):
                            if _ci == 22:
                                continue
                            _lbl = str(_hdrs[_ci]).strip() if _ci < len(_hdrs) and str(_hdrs[_ci]).strip() else f"स्तम्भ {_ci + 1}"
                            _box = _c_ed1 if (_vis_i % 2 == 0) else _c_ed2
                            _new_vals[_ci] = _box.text_input(_lbl, value=str(_padded[_ci]), key=f"adm_ed_{_ed_sn}_{_ci}")
                            _vis_i += 1
                        _ed_reason = st.text_input("सच्याउनुको कारण", placeholder="जस्तै: मिति, पालिका वा उद्देश्यमा सुधार", key=f"adm_ed_reason_{_ed_sn}")
                        _save_ed = st.form_submit_button("उही क्र.सं. मा अद्यावधिक गर्नुहोस्")
                    if _save_ed:
                        for _ci, _val in _new_vals.items():
                            _padded[_ci] = str(_val).strip()
                        if _ed_reason.strip():
                            _padded[22] = f"संशोधित: {_ed_reason.strip()}"
                        records_ws.update(f"B{_row_idx}", [_padded[1:]])
                        st.cache_data.clear()
                        st.success(f"क्र.सं. {_ed_sn} सफलतापूर्वक अद्यावधिक भयो!")
                        st.rerun()

    else:
        st.caption("दर्ता भइसकेको भ्रमण आदेशमा त्रुटि सच्याउनुपरे कार्यालय लगइनबाट मात्र संशोधन गर्न सकिन्छ।")


           # ==================== TAB 3 & 4: AUTO TEMPLATES ====================
import os
from docx import Document
from docx.shared import Pt, Inches, RGBColor
from docx.enum.text import WD_ALIGN_PARAGRAPH
from docx.enum.table import WD_TABLE_ALIGNMENT, WD_ALIGN_VERTICAL
from docx.enum.section import WD_ORIENT
from docx.oxml import parse_xml
from docx.oxml.ns import nsdecls

NEP_RED = RGBColor(192, 0, 0)

def _set_font(run, size=10.5, bold=False, color=None):
    run.font.name = "Kalimati"
    run.font.size = Pt(size)
    run.bold = bold
    if color:
        run.font.color.rgb = color

def _cell_txt(cell, text, size=9.5, bold=False, align=WD_ALIGN_PARAGRAPH.LEFT, color=None):
    cell.vertical_alignment = WD_ALIGN_VERTICAL.CENTER
    p = cell.paragraphs[0]
    p.alignment = align
    p.paragraph_format.space_before = Pt(1.5)
    p.paragraph_format.space_after = Pt(1.5)
    _set_font(p.add_run(text), size=size, bold=bold, color=color)

def _hide_all_borders(tbl):
    tblPr = tbl._tbl.tblPr
    borders = parse_xml(f'''
        <w:tblBorders {nsdecls("w")}>
            <w:top w:val="none" w:sz="0" w:space="0" w:color="auto"/>
            <w:left w:val="none" w:sz="0" w:space="0" w:color="auto"/>
            <w:bottom w:val="none" w:sz="0" w:space="0" w:color="auto"/>
            <w:right w:val="none" w:sz="0" w:space="0" w:color="auto"/>
            <w:insideH w:val="none" w:sz="0" w:space="0" w:color="auto"/>
            <w:insideV w:val="none" w:sz="0" w:space="0" w:color="auto"/>
        </w:tblBorders>
    ''')
    tblPr.append(borders)

def _find_logo_path():
    for fname in ["logo.png", "Logo.png", "logo.PNG", "logo.jpg", "Logo.jpg"]:
        if os.path.exists(fname):
            return fname
    if os.path.exists("template.docx"):
        import zipfile
        with zipfile.ZipFile("template.docx", "r") as z:
            for item in z.namelist():
                if item.startswith("word/media/") and item.lower().endswith((".png", ".jpg", ".jpeg")):
                    ext = os.path.splitext(item)[1]
                    out_name = f"extracted_logo{ext}"
                    with open(out_name, "wb") as f:
                        f.write(z.read(item))
                    return out_name
    return None

def _set_repeat_header(row):
    trPr = row._tr.get_or_add_trPr()
    trPr.append(parse_xml(f'<w:tblHeader {nsdecls("w")}/>'))

def _prevent_row_split(row):
    trPr = row._tr.get_or_add_trPr()
    trPr.append(parse_xml(f'<w:cantSplit {nsdecls("w")}/>'))

def _add_letterhead(doc, is_landscape=False, form_right_text=""):
    tbl = doc.add_table(rows=1, cols=3)
    tbl.alignment = WD_TABLE_ALIGNMENT.CENTER
    tbl.autofit = False

    if is_landscape:
        w_left, w_mid, w_right = Inches(1.3), Inches(8.2), Inches(1.49)
        logo_w, title_sz = Inches(0.82), 14
    else:
        w_left, w_mid, w_right = Inches(1.15), Inches(4.8), Inches(1.15)
        logo_w, title_sz = Inches(0.8), 14

    tbl.columns[0].width = w_left
    tbl.columns[1].width = w_mid
    tbl.columns[2].width = w_right

    tblPr = tbl._tbl.tblPr
    borders = parse_xml(f'''
        <w:tblBorders {nsdecls("w")}>
            <w:top w:val="none" w:sz="0" w:space="0" w:color="auto"/>
            <w:left w:val="none" w:sz="0" w:space="0" w:color="auto"/>
            <w:right w:val="none" w:sz="0" w:space="0" w:color="auto"/>
            <w:insideH w:val="none" w:sz="0" w:space="0" w:color="auto"/>
            <w:insideV w:val="none" w:sz="0" w:space="0" w:color="auto"/>
            <w:bottom w:val="double" w:sz="12" w:space="0" w:color="C00000"/>
        </w:tblBorders>
    ''')
    tblPr.append(borders)

    c0 = tbl.cell(0, 0)
    c0.width = w_left
    c0.vertical_alignment = WD_ALIGN_VERTICAL.CENTER
    p0 = c0.paragraphs[0]
    p0.alignment = WD_ALIGN_PARAGRAPH.LEFT
    p0.paragraph_format.space_before = Pt(0)
    p0.paragraph_format.space_after = Pt(1)
    logo_file = _find_logo_path()
    if logo_file:
        p0.add_run().add_picture(logo_file, width=logo_w)

    c1 = tbl.cell(0, 1)
    c1.width = w_mid
    c1.vertical_alignment = WD_ALIGN_VERTICAL.CENTER
    p1 = c1.paragraphs[0]
    p1.alignment = WD_ALIGN_PARAGRAPH.CENTER
    p1.paragraph_format.space_before = Pt(0)
    p1.paragraph_format.space_after = Pt(1)
    p1.paragraph_format.line_spacing = 1.02
    _set_font(p1.add_run("नेपाल सरकार\n"), 9.5, True, NEP_RED)
    _set_font(p1.add_run("प्रधानमन्त्री तथा मन्त्रिपरिषद्को कार्यालय\n"), 9.5, True, NEP_RED)
    _set_font(p1.add_run("राष्ट्रिय तथ्याङ्क कार्यालय\n"), 10, True, NEP_RED)
    _set_font(p1.add_run("तथ्याङ्क समन्वय कार्यालय, सुर्खेत\n"), title_sz, True, NEP_RED)
    _set_font(p1.add_run("कार्यालय कोड नं.: ३०१०८६८०२"), 9, True, NEP_RED)

    c2 = tbl.cell(0, 2)
    c2.width = w_right
    c2.vertical_alignment = WD_ALIGN_VERTICAL.TOP
    p2 = c2.paragraphs[0]
    p2.alignment = WD_ALIGN_PARAGRAPH.RIGHT
    p2.paragraph_format.space_before = Pt(0)
    if form_right_text:
        _set_font(p2.add_run(form_right_text), 8.5, False)

def _get_col_val(row, keywords, default=""):
    for k in row.index:
        k_str = str(k).strip()
        for kw in keywords:
            if kw in k_str:
                val = str(row[k]).strip()
                if val and val.lower() != "nan":
                    return val
    return default

def build_report_docx(rep_ctx):
    from docx.shared import Inches, Pt, RGBColor

    doc_r = Document()
    for s in doc_r.sections:
        s.top_margin, s.bottom_margin = Inches(0.45), Inches(0.45)
        s.left_margin, s.right_margin = Inches(0.65), Inches(0.65)
    p_malepa = doc_r.add_paragraph()
    p_malepa.alignment = WD_ALIGN_PARAGRAPH.RIGHT
    p_malepa.paragraph_format.space_after = Pt(0)
    r_malepa = p_malepa.add_run("म.ले.प.फारम नं: ९०९")
    _set_font(r_malepa, 10, True)

    _add_letterhead(doc_r, is_landscape=False)

    p_title = doc_r.add_paragraph()
    p_title.alignment = WD_ALIGN_PARAGRAPH.CENTER
    p_title.paragraph_format.space_before = Pt(5)
    p_title.paragraph_format.space_after = Pt(5)
    r_ttl = p_title.add_run("भ्रमण प्रतिवेदन")
    r_ttl.underline = True
    _set_font(r_ttl, 14, True)

    t1 = doc_r.add_table(rows=4, cols=1)
    t1.autofit = False
    t1.columns[0].width = Inches(7.2)
    _hide_all_borders(t1)

    front_lines = [
        f"भ्रमण आदेश नं.: {rep_ctx['sn']}", 
        f"भ्रमण टोली प्रमुख: {rep_ctx['name']}",
        f"भ्रमण अवधि: {rep_ctx['start_date']}     देखी     {rep_ctx['end_date']} सम्म ({rep_ctx['days']} दिन)",
        f"भ्रमण स्थान: {rep_ctx['place']}"
    ]
    for i, line_txt in enumerate(front_lines):
        _cell_txt(t1.cell(i, 0), line_txt, 11.5)

    p_gap = doc_r.add_paragraph()
    p_gap.paragraph_format.space_before = Pt(2)
    p_gap.paragraph_format.space_after = Pt(2)

    t2 = doc_r.add_table(rows=10, cols=1)
    t2.style = "Table Grid"
    for idx, (ttl, val_txt) in enumerate([
        ("१. भ्रमणको उद्देश्य:", str(rep_ctx.get("purpose") or rep_ctx.get("भ्रमण उद्देश्य") or rep_ctx.get("भ्रमण उदेश्य") or rep_ctx.get("भ्रमणको उद्देश्य") or "").strip()),

        ("२. सम्पादित मुख्य मुख्य काम:", rep_ctx["main_work"]),
        ("३. सिकाइ तथा उपलब्धि:", rep_ctx["achievements"]),
        ("४. सारांश तथा सुझावहरू:", rep_ctx["suggestions"]),
        ("५. भ्रमण पुष्टि गर्ने संलग्न कागजातको विवरण:", rep_ctx["attachments"])
    ]):
        _cell_txt(t2.cell(idx * 2, 0), ttl, 11.5, True)
        _cell_txt(t2.cell(idx * 2 + 1, 0), f"{val_txt}", 11)

    ps = doc_r.add_paragraph()
    ps.paragraph_format.space_before = Pt(18)
    _r_post = rep_ctx.get("post") or rep_ctx.get("position") or rep_ctx.get("designation") or ""
    _r_dt = rep_ctx.get("submit_date") or rep_ctx.get("sub_date") or rep_ctx.get("date") or ""
    _set_font(ps.add_run(f"..........................\nभ्रमणमा जाने कर्मचारी\nनाम: {rep_ctx.get('name', '')}\nपद: {_r_post}\nमिति: {_r_dt}"), size=10.5)

    from docx.shared import Inches, Pt
    from docx.oxml import OxmlElement
    from docx.oxml.ns import qn

    for sec in doc_r.sections:
        sec.top_margin = Inches(0.4)
        sec.bottom_margin = Inches(0.4)
        sec.left_margin = Inches(0.6)
        sec.right_margin = Inches(0.6)

    for p in doc_r.paragraphs:
        p.paragraph_format.space_before = Pt(0)
        p.paragraph_format.space_after = Pt(1.5)
        p.paragraph_format.line_spacing = 1.0

    for tbl in doc_r.tables:
        tblPr = tbl._tbl.tblPr
        tblCellMar = OxmlElement("w:tblCellMar")
        for m, val in [("top", "40"), ("bottom", "40"), ("left", "100"), ("right", "100")]:
            node = OxmlElement(f"w:{m}")
            node.set(qn("w:w"), val)
            node.set(qn("w:type"), "dxa")
            tblCellMar.append(node)
        tblPr.append(tblCellMar)
        for row in tbl.rows:
            for cell in row.cells:
                for p in cell.paragraphs:
                    p.paragraph_format.space_before = Pt(0)
                    p.paragraph_format.space_after = Pt(1)
                    p.paragraph_format.line_spacing = 1.0

    rbio = io.BytesIO()
    doc_r.save(rbio)
    rbio.seek(0)
    return rbio


def build_dynamic_bill_docx(info_ctx, rows_list, totals_ctx):
    doc_b = Document()
    for s in doc_b.sections:
        s.orientation = WD_ORIENT.LANDSCAPE
        s.page_width, s.page_height = Inches(11.69), Inches(8.27)
        s.top_margin, s.bottom_margin = Inches(0.15), Inches(0.15)
        s.left_margin, s.right_margin = Inches(0.32), Inches(0.32)

    _add_letterhead(doc_b, is_landscape=True, form_right_text="म.ले.प.फारम नं: २२४\nसाबिकको फारम नं: ४")

    p_bttl = doc_b.add_paragraph()
    p_bttl.alignment = WD_ALIGN_PARAGRAPH.CENTER
    p_bttl.paragraph_format.space_before = Pt(0)
    p_bttl.paragraph_format.space_after = Pt(1)
    r_bt = p_bttl.add_run("भ्रमण खर्च बिल")
    r_bt.underline = True
    _set_font(r_bt, 8, True)

    ti = doc_b.add_table(rows=5, cols=3)
    ti.autofit = False
    ti.columns[0].width = Inches(3.8)
    ti.columns[1].width = Inches(4.5)
    ti.columns[2].width = Inches(2.75)
    _hide_all_borders(ti)
    ti._tbl.tblPr.append(parse_xml(f'''
        <w:tblCellMar {nsdecls("w")}>
            <w:top w:w="0" w:type="dxa"/>
            <w:bottom w:w="0" w:type="dxa"/>
            <w:left w:w="20" w:type="dxa"/>
            <w:right w:w="20" w:type="dxa"/>
        </w:tblCellMar>
    '''))

    ti.cell(3, 1).merge(ti.cell(3, 2))
    _bill_purp = re.sub(r"\s*\([^)]*क्रियाकलाप[^)]*\)", "", str(info_ctx["purpose"])).strip()

    info_data = [
        (f"नाम: {info_ctx['name']}", "", ""),
        (f"पद: {info_ctx['post']}", f"नत्थी रसिद बिल आदिको संख्या: {info_ctx['receipt_count']}", f"भ्रमण आदेश सि नं. {info_ctx['sn']} सँग सम्बन्धित"),
        (f"कर्मचारी संकेत नं.: {info_ctx['emp_id']}", "", f"भ्रमण प्रतिवेदन दर्ता नं.: {info_ctx['rep_reg_no']}"),
        ("कार्यालय: तथ्याङ्क समन्वय कार्यालय, सुर्खेत।", f"भ्रमणको उद्देश्य: {_bill_purp}", ""),

        (f"कर्मचारीको स्थायी ठेगाना: {info_ctx['perm_address']}", "", "")
    ]
    for i, (c0, c1, c2) in enumerate(info_data):
        for col_idx, txt_val in enumerate([c0, c1, c2]):
            if i == 3 and col_idx == 2:
                continue
            cell_obj = ti.cell(i, col_idx)
            p = cell_obj.paragraphs[0]
            p.paragraph_format.space_before = Pt(0)
            p.paragraph_format.space_after = Pt(0)
            p.paragraph_format.line_spacing = 1.0
            _set_font(p.add_run(txt_val), size=10)

    p_sp = doc_b.add_paragraph()
    p_sp.paragraph_format.space_before = Pt(0)
    p_sp.paragraph_format.space_after = Pt(0)
    p_sp.paragraph_format.line_spacing = Pt(1)

    total_tbl_rows = 3 + len(rows_list) + 1
    tm = doc_b.add_table(rows=total_tbl_rows, cols=13)
    tm.style = "Table Grid"
    tm.autofit = False

    tm._tbl.tblPr.append(parse_xml(f'''
        <w:tblCellMar {nsdecls("w")}>
            <w:top w:w="5" w:type="dxa"/>
            <w:bottom w:w="5" w:type="dxa"/>
            <w:left w:w="20" w:type="dxa"/>
            <w:right w:w="20" w:type="dxa"/>
        </w:tblCellMar>
    '''))

    col_widths = [1.45, 0.85, 1.45, 0.85, 0.62, 0.75, 0.50, 0.68, 0.82, 0.90, 0.68, 0.85, 0.65]

    for row in tm.rows:
        for idx_c, w_val in enumerate(col_widths):
            row.cells[idx_c].width = Inches(w_val)


    for h_idx in range(3):
        _set_repeat_header(tm.rows[h_idx])
        _prevent_row_split(tm.rows[h_idx])

    tm.cell(0, 0).merge(tm.cell(0, 1))
    _cell_txt(tm.cell(0, 0), "देखि", 10, True, WD_ALIGN_PARAGRAPH.CENTER)
    tm.cell(0, 2).merge(tm.cell(0, 3))
    _cell_txt(tm.cell(0, 2), "सम्म", 10, True, WD_ALIGN_PARAGRAPH.CENTER)
    tm.cell(0, 4).merge(tm.cell(0, 5))
    _cell_txt(tm.cell(0, 4), "भ्रमण", 10, True, WD_ALIGN_PARAGRAPH.CENTER)

    tm.cell(0, 6).merge(tm.cell(0, 8))
    _cell_txt(tm.cell(0, 6), "दैनिक भत्ता", 10, True, WD_ALIGN_PARAGRAPH.CENTER)
    tm.cell(0, 9).merge(tm.cell(0, 10))
    _cell_txt(tm.cell(0, 9), "फुटकर खर्च", 10, True, WD_ALIGN_PARAGRAPH.CENTER)
    _cell_txt(tm.cell(0, 11), "कुल जम्मा", 10, True, WD_ALIGN_PARAGRAPH.CENTER)
    _cell_txt(tm.cell(0, 12), "कैफियत", 10, True, WD_ALIGN_PARAGRAPH.CENTER)

    sub_hdrs = ["स्थान", "मिति", "स्थान", "मिति", "साधन", "खर्च", "दिन", "दर", "जम्मा", "विवरण", "जम्मा", "", ""]
    for c, h in enumerate(sub_hdrs):
        _cell_txt(tm.cell(1, c), h, 10, True, WD_ALIGN_PARAGRAPH.CENTER)
    for c in range(13):
        _cell_txt(tm.cell(2, c), to_nepali(c + 1), 10, True, WD_ALIGN_PARAGRAPH.CENTER)
    if len(rows_list) <= 8:
        _tm_tblPr = tm._tbl.tblPr
        from docx.oxml import OxmlElement
        from docx.oxml.ns import qn

        _tm_mar = OxmlElement("w:tblCellMar")
        for _side, _val in (("top", "30"), ("bottom", "30"), ("left", "45"), ("right", "45")):
            _nd = OxmlElement(f"w:{_side}")
            _nd.set(qn("w:w"), _val)
            _nd.set(qn("w:type"), "dxa")
            _tm_mar.append(_nd)
        _tm_tblPr.append(_tm_mar)
        for _rw in tm.rows:
            for _cl in _rw.cells:
                for _pg in _cl.paragraphs:
                    _pg.paragraph_format.space_before = Pt(0)
                    _pg.paragraph_format.space_after = Pt(0)
                    _pg.paragraph_format.line_spacing = 1.05
   



    for idx, r in enumerate(rows_list):
        r_idx = 3 + idx
        _prevent_row_split(tm.rows[r_idx])
        if r.get("is_stay"):
            cm = tm.cell(r_idx, 0).merge(tm.cell(r_idx, 4))
            _cell_txt(cm, r["note"], 10)
            vals = [(5, r["fare"]), (6, r["days"]), (7, r["rate"]), (8, r["da_tot"]), (9, r["misc_desc"]), (10, r["misc_amt"]), (11, r["row_tot"]), (12, "")]
            for c, val in vals:
                _cell_txt(tm.cell(r_idx, c), val, 10, False, WD_ALIGN_PARAGRAPH.CENTER)
            _cell_txt(tm.cell(r_idx, 12), ("१०% थप सहित" if any(_kw in str(r.get("note", "")) for _kw in ("रुकुम पश्चिम", "जाजरकोट", "मुसिकोट", "चौरजहारी", "आठबिसकोट", "बाँफिकोट", "त्रिवेणी गाउँपालिका रुकुम", "सानीभेरी", "भेरी नगरपालिका", "छेडागाड", "नलगाड", "कुशे", "जुनीचाँदे", "बारेकोट", "शिवालय")) else ""), 10, False, WD_ALIGN_PARAGRAPH.CENTER)
                
        else:
            vals = [r["from"], r["from_dt"], r["to"], r["to_dt"], r["mode"], r["fare"], r["days"], r["rate"], r["da_tot"], r["misc_desc"], r["misc_amt"], r["row_tot"], ""]
            for c, val in enumerate(vals):
                _cell_txt(tm.cell(r_idx, c), val, 10, False, WD_ALIGN_PARAGRAPH.CENTER)

    last_r = total_tbl_rows - 1
    _prevent_row_split(tm.rows[last_r])
    ct = tm.cell(last_r, 0).merge(tm.cell(last_r, 4))
    _cell_txt(ct, "जम्मा", 10, True, WD_ALIGN_PARAGRAPH.RIGHT)
    for c, val in [(5, totals_ctx.get("tot_fare", "")), (6, totals_ctx.get("tot_days", "")), (7, ""), (8, totals_ctx.get("tot_da", "")), (9, ""), (10, totals_ctx.get("tot_misc", totals_ctx.get("misc_tot", ""))), (11, totals_ctx.get("grand_tot", totals_ctx.get("tot_grand", "")))]:

        _cell_txt(tm.cell(last_r, c), val, 10, True, WD_ALIGN_PARAGRAPH.CENTER)

    import re as _re_nw
    from docx.oxml import OxmlElement as _OxmlEl_nw
    _dt_pat = _re_nw.compile(r"([0-9०-९]{4})[-/\u2011]([0-9०-९]{1,2})[-/\u2011]([0-9०-९]{1,2})")
    for _any_tbl in doc_b.tables:
        for _any_rw in _any_tbl.rows:
            for _any_cl in _any_rw.cells:
                if _dt_pat.search(_any_cl.text or ""):
                    _any_cl._tc.get_or_add_tcPr().append(_OxmlEl_nw("w:noWrap"))
                    for _any_pg in _any_cl.paragraphs:
                        for _any_rn in _any_pg.runs:
                            if _any_rn.text and _dt_pat.search(_any_rn.text):
                                _any_rn.text = _dt_pat.sub(r"\1" + "\u2011" + r"\2" + "\u2011" + r"\3", _any_rn.text)
                                from docx.shared import Pt as _Pt_nw
                                from docx.oxml.ns import qn as _qn_nw
                                _any_rn.font.size = _Pt_nw(8)
                                _tcPr_nw = _any_cl._tc.get_or_add_tcPr()
                                for _old_w in _tcPr_nw.findall(_qn_nw("w:tcW")):
                                    _tcPr_nw.remove(_old_w)
                                _tcW = _OxmlEl_nw("w:tcW")
                                _tcW.set(_qn_nw("w:w"), "1320")
                                _tcW.set(_qn_nw("w:type"), "dxa")
                                _tcPr_nw.append(_tcW)
    for _sec_b in doc_b.sections:
        _sec_b.left_margin = Inches(0.55)
        _sec_b.right_margin = Inches(0.55)
        _sec_b.top_margin = Inches(0.45)
        _sec_b.bottom_margin = Inches(0.40)

    p_sp2 = doc_b.add_paragraph()
    p_sp2.paragraph_format.space_before = Pt(0)
    p_sp2.paragraph_format.space_after = Pt(0)
    _set_font(p_sp2.add_run(""), size=1)

    tb = doc_b.add_table(rows=1, cols=3)
    tb.autofit = False
    tb.columns[0].width = Inches(3.9)
    tb.columns[1].width = Inches(4.15)
    tb.columns[2].width = Inches(2.94)
    _hide_all_borders(tb)
    _prevent_row_split(tb.rows[0])

    def _add_lines(cell_obj, lines_list, fsize=10, tab_pos=None):
        cell_obj.width = tb.columns[lines_list[0][2]].width
        for idx_l, (txt_l, is_b, _) in enumerate(lines_list):
            p = cell_obj.paragraphs[0] if idx_l == 0 else cell_obj.add_paragraph()
            p.paragraph_format.space_before = Pt(1)
            p.paragraph_format.space_after = Pt(1)
            p.paragraph_format.line_spacing = 1.12
            if tab_pos:
                p.paragraph_format.tab_stops.add_tab_stop(Inches(tab_pos))
            _set_font(p.add_run(txt_l), size=fsize, bold=is_b)

    left_lines = [
        (f"१. भ्रमण खर्च (महल ६ को जम्मा रु.):\t{totals_ctx['tot_fare']}", False, 0),
        (f"२. दैनिक भत्ता (महल ९ को जम्मा रु.):\t{totals_ctx['tot_da']}", False, 0),
        (f"३. फुटकर खर्च (महल ११ को जम्मा रु.):\t{totals_ctx['tot_misc']}", False, 0),
        (f"४. कुल जम्मा (महल १२ को जम्मा रु.):\t{totals_ctx['grand_total']}", True, 0),
        (f"५. भ्रमण पेश्की रु.:\t{totals_ctx['advance']}", False, 0),
        (f"६. खुद भुक्तानी पाउने रकम रु.:\t{totals_ctx['net_payable']}", True, 0),
    ]
    mid_lines = [
        (f"भ्रमण आदेश नं. {info_ctx['sn']}     मिति: {info_ctx['order_date']}", False, 1),
        ("पेश भएको व्यहोरा ठीक छ झुट्टा ठहरे प्रचलित कानुन बमोजिम सहने छु बुझाउने छु।", False, 1),
        ("", False, 1),
        ("भ्रमण गर्ने कर्मचारीको दस्तखत:", False, 1),
        (f"मिति: {info_ctx['bill_date']}", False, 1),
    ]
    right_lines = [
        ("स्वीकृत रकम रु.: ....................", False, 2),
        ("", False, 2),
        ("जाँच गर्ने अधिकारीको दस्तखत:", False, 2),
        ("मिति:", False, 2),
        ("स्वीकृत गर्ने अधिकारीको दस्तखत:", False, 2),
        ("मिति:", False, 2),
    ]

    _add_lines(tb.cell(0, 0), left_lines, 8, tab_pos=2.85)
    _add_lines(tb.cell(0, 1), mid_lines, 8)
    _add_lines(tb.cell(0, 2), right_lines, 8)

    for _t_b in doc_b.tables[1:]:
        _t_b.autofit = True
        _tblpr_b = _t_b._tbl.tblPr
        _tblw_b = _tblpr_b.find(qn("w:tblW"))
        if _tblw_b is None:
            _tblw_b = OxmlElement("w:tblW")
            _tblpr_b.append(_tblw_b)
        _tblw_b.set(qn("w:w"), "5000")
        _tblw_b.set(qn("w:type"), "pct")
        _tbll_b = _tblpr_b.find(qn("w:tblLayout"))
        if _tbll_b is None:
            _tbll_b = OxmlElement("w:tblLayout")
            _tblpr_b.append(_tbll_b)
        _tbll_b.set(qn("w:type"), "autofit")
        if len(_t_b.columns) == 13 and len(_t_b.rows) >= 4:
            for _mc_b in (11, 12):
                _h_txt_b = _t_b.cell(0, _mc_b).text.strip()
                _m_hdr_b = _t_b.cell(0, _mc_b).merge(_t_b.cell(1, _mc_b))
                _m_hdr_b.text = _h_txt_b
                _m_hdr_b.vertical_alignment = WD_ALIGN_VERTICAL.CENTER
                if _m_hdr_b.paragraphs:
                    _m_hdr_b.paragraphs[0].alignment = WD_ALIGN_PARAGRAPH.CENTER
                    for _hr_b in _m_hdr_b.paragraphs[0].runs:
                        _hr_b.bold = True

            _tot_row_b = _t_b.rows[-1]
            _c12_tot_b = _tot_row_b.cells[11]
            if not _c12_tot_b.text.strip():
                _sum12_b = 0.0
                _nep_map_b = str.maketrans("०१२३४५६७८९", "0123456789")
                for _dr_b in _t_b.rows[3:-1]:
                    _raw12_b = _dr_b.cells[11].text.strip().translate(_nep_map_b).replace(",", "")
                    if _raw12_b:
                        try:
                            _sum12_b += float(_raw12_b)
                        except ValueError:
                            pass
                _fmt12_b = f"{int(_sum12_b)}" if _sum12_b.is_integer() else f"{_sum12_b:.2f}"
                _c12_tot_b.text = ""
                _p12_b = _c12_tot_b.paragraphs[0]
                _p12_b.alignment = WD_ALIGN_PARAGRAPH.CENTER
                _r12_b = _p12_b.add_run(to_nepali(_fmt12_b))
                _r12_b.bold = True

        for _r_b in _t_b.rows:
            for _c_b in _r_b.cells:
                for _p_b in _c_b.paragraphs:
                    _p_b.paragraph_format.space_before = Pt(0.5)
                    _p_b.paragraph_format.space_after = Pt(0.5)
                    _p_b.paragraph_format.line_spacing = 1.0
                    for _rn_b in _p_b.runs:
                        _set_font(_rn_b, size=8, bold=bool(_rn_b.bold))
                        _rn_b.font.size = Pt(8)
                        _rpr_b = _rn_b._element.get_or_add_rPr()
                        _rf_b = _rpr_b.get_or_add_rFonts()
                        for _attr_b in ("w:ascii", "w:hAnsi", "w:eastAsia", "w:cs"):
                            _rf_b.set(qn(_attr_b), "Kalimati")
                        for _tag_b in ("w:sz", "w:szCs"):
                            _el_b = _rpr_b.find(qn(_tag_b))
                            if _el_b is None:
                                _el_b = OxmlElement(_tag_b)
                                _rpr_b.append(_el_b)
                            _el_b.set(qn("w:val"), "16")

    bio = io.BytesIO()
    doc_b.save(bio)
    bio.seek(0)
    return bio



with tab_bhuktani:

    _ord_opts = (
        records_df["क्र.सं."].astype(str).tolist()
        if "क्र.सं." in records_df.columns and not records_df.empty
        else []
    )
    _ord_labels = {}
    if not records_df.empty and "क्र.सं." in records_df.columns:
        for _, _orw in records_df.iterrows():
            _k = str(_orw.get("क्र.सं.", "")).strip()
            _nm = str(_orw.get("कर्मचारीको नाम", "")).strip()
            _sd = f"{_orw.get('देखि साल', '')}/{_orw.get('देखि महिना', '')}/{_orw.get('देखि गते', '')}".strip("/")
            _ed = f"{_orw.get('सम्म साल', '')}/{_orw.get('सम्म महिना', '')}/{_orw.get('सम्म गते', '')}".strip("/")
            _purp = str(_orw.get("भ्रमण उद्देश्य") or _orw.get("भ्रमण उदेश्य") or _orw.get("purpose") or "").strip()

            _ord_labels[_k] = f"{_k} — {_nm} ({_sd} देखि {_ed}) | {_purp}" if _purp else f"{_k} — {_nm} ({_sd} देखि {_ed})"


    _cur_ord_val = str(
        st.session_state.get("cp_ord") or (_ord_opts[0] if _ord_opts else "")
    ).strip()
    if st.session_state.get("cp_legs_ord") != _cur_ord_val:
        _o_place = ""
        _o_s_dt = ""
        _o_e_dt = ""
        _o_s_day = ""
        _o_e_day = ""
        _o_mode = "कार/जिप"
        if _cur_ord_val and not records_df.empty and "क्र.सं." in records_df.columns:
            _om = records_df[records_df["क्र.सं."].astype(str).str.strip() == _cur_ord_val]
            if not _om.empty:
                _or = _om.iloc[0]
                _o_place = str(_or.get("भ्रमण स्थान", "")).strip()
                _o_s_day = str(_or.get("देखि गते", "")).strip()
                _o_e_day = str(_or.get("सम्म गते", "")).strip()
                _o_s_dt = f"{_or.get('देखि साल', '')}-{_or.get('देखि महिना', '')}-{_o_s_day}".strip("-")
                _o_e_dt = f"{_or.get('सम्म साल', '')}-{_or.get('सम्म महिना', '')}-{_o_e_day}".strip("-")
                _omd = str(_or.get("साधन", _or.get("भ्रमण गर्ने साधन", ""))).strip()
                if _omd:
                    _o_mode = _omd

        st.session_state["cp_legs_list"] = [
            {
                "बसाइ?": False,
                "देखि स्थान": "तसका सुर्खेत",
                "देखि मिति": _o_s_dt,
                "सम्म स्थान": _o_place,
                "सम्म मिति": _o_s_dt,
                "साधन / बसाइ विवरण": _o_mode,
                "भ्रमण खर्च": 0.0,
                "दिन": 1.0,
                "फुटकर विवरण": "",
                "फुटकर रकम": 0.0,
            },
            {
                "बसाइ?": True,
                "देखि स्थान": "",
                "देखि मिति": "",
                "सम्म स्थान": "",
                "सम्म मिति": "",
                "साधन / बसाइ विवरण": (f"मिति {str(_o_s_dt).replace('-', '।').replace('/', '।').rsplit('।', 1)[0]}।{str(int(str(_o_s_day).translate(str.maketrans('०१२३४५६७८९', '0123456789'))) + 1).translate(str.maketrans('0123456789', '०१२३४५६७८९'))} देखि {str(int(str(_o_e_day).translate(str.maketrans('०१२३४५६७८९', '0123456789'))) - 1).translate(str.maketrans('0123456789', '०१२३४५६७८९'))} सम्म भ्रमण आदेशमा तोकिएको उद्देश्य अनुरूप कार्य गरेको" if (str(_o_s_day or "").strip().translate(str.maketrans("०१२३४५६७८९", "0123456789")).isdigit() and str(_o_e_day or "").strip().translate(str.maketrans("०१२३४५६७८९", "0123456789")).isdigit()) else "भ्रमण आदेशमा तोकिएको उद्देश्य अनुरूप कार्य गरेको"),



                "भ्रमण खर्च": 0.0,
                "दिन": 0.0,
                "फुटकर विवरण": "",
                "फुटकर रकम": 0.0,
            },
            {
                "बसाइ?": False,
                "देखि स्थान": _o_place,
                "देखि मिति": _o_e_dt,
                "सम्म स्थान": "तसका सुर्खेत",
                "सम्म मिति": _o_e_dt,
                "साधन / बसाइ विवरण": _o_mode,
                "भ्रमण खर्च": 0.0,
                "दिन": 0.25,
                "फुटकर विवरण": "",
                "फुटकर रकम": 0.0,
            },
        ]
        st.session_state["cp_legs_ord"] = _cur_ord_val

      

        _b_add, _b_del = st.columns(2)
        with _b_add:
            if False and st.button("➕ बीचमा पङ्क्ति थप्नुहोस्", key="cp_btn_add_mid"):

                _cur = st.session_state["cp_legs_list"]
                _prev = "तसका सुर्खेत"
                for _row in _cur[:-1]:
                    if not _row.get("बसाइ?") and str(_row.get("सम्म स्थान", "")).strip():
                        _prev = str(_row["सम्म स्थान"]).strip()
                _cur.insert(
                    max(1, len(_cur) - 1),
                    {
                        "बसाइ?": False,
                        "देखि स्थान": _prev,
                        "देखि मिति": "",
                        "सम्म स्थान": "",
                        "सम्म मिति": "",
                        "साधन / बसाइ विवरण": "कार/जिप",
                        "भ्रमण खर्च": 0.0,
                        "दिन": 1.0,
                        "फुटकर विवरण": "",
                        "फुटकर रकम": 0.0,
                    },
                )
                st.rerun()
        with _b_del:
                if False and st.button("➖ अन्तिम बीचको पङ्क्ति हटाउनुहोस्", key="cp_btn_del_mid"):
                    pass


    _cp_ord = st.selectbox(
        "भ्रमण आदेश नं.",
        sorted(_ord_opts, key=lambda _v: int("".join(_ch for _ch in str(_v).translate(str.maketrans("०१२३४५६७८९", "0123456789")) if _ch.isdigit()) or 0), reverse=True) if _ord_opts else [""],

        format_func=lambda x: _ord_labels.get(str(x).strip(), str(x)),
        key="cp_ord",
    )

    _b_post = ""
    if _cp_ord and not records_df.empty and "क्र.सं." in records_df.columns:
        _rm = records_df[records_df["क्र.सं."].astype(str).str.strip() == str(_cp_ord).strip()]
        if not _rm.empty:
            _b_post = str(_rm.iloc[0].get("पद", "")).strip()
            _nm_txt = str(_rm.iloc[0].get("कर्मचारीको नाम", "")).strip()
            if not _b_post and "emp_df" in globals() and not emp_df.empty and _nm_txt:
                _em = emp_df[emp_df.iloc[:, 0].astype(str).str.strip() == _nm_txt]
                if not _em.empty:
                    _b_post = str(_em.iloc[0].get("पद", "")).strip()

    if any(k in _b_post for k in ["अधिकारी", "अधिकृत"]):
        _auto_rate = 1600.0
    elif any(k in _b_post for k in ["सहयोगी", "चालक"]):
        _auto_rate = 1000.0
    else:
        _auto_rate = 1200.0
  

    _extra_steps = 0
    with st.form("common_post_travel_form"):
        _c0, _c1, _c2, _c3 = st.columns(4)
        

        with _c1:
            _def_sub_dt = str((st.session_state.get("cp_legs_list") or [{}])[-1].get("सम्म मिति", "")).strip() or "२०८३-९-९"
            _cp_sub_dt = st.text_input("पेश गर्ने मिति", value=_def_sub_dt, key=f"cp_sub_dt_{_cp_ord}")

        with _c2:
            _cp_rate = st.number_input(
                "दैनिक भत्ता दर (रु.)",
                min_value=0.0,
                value=float(_auto_rate),
                step=100.0,
                key=f"cp_rate_{_cp_ord}_{int(_auto_rate)}",
            )

        with _c3:
           _cp_mode_def = "कार/जिप"



    _NEP_DIGITS = str.maketrans("०१२३४५६७८९।", "0123456789.")

    def _to_float_any(raw_val, default=0.0):
        cleaned = str(raw_val or "").translate(_NEP_DIGITS).replace(",", "").strip()
        try:
            return max(0.0, float(cleaned))
        except ValueError:
            return default
    _ENG_TO_NEP = str.maketrans("0123456789", "०१२३४५६७८९")

    def _to_nep_digits(val):
        return str(val if val is not None else "").translate(_ENG_TO_NEP)

    VEHICLE_OPTIONS = ["सरकारी", "हवाईजहाज", "एसी बस", "बस", "मिनी बस", "कार/जिप", "ट्याक्सी", "अटो", "मोटरसाइकल", "अन्य"]
    _base_legs = list(st.session_state.get("cp_legs_list", []))
    
    _cp_ord = str(st.session_state.get("cp_legs_ord", "")).strip()
    _st_place = str(_base_legs[0].get("देखि स्थान", "तसका सुर्खेत")).strip() if _base_legs else "तसका सुर्खेत"
    _first_to = str(_base_legs[0].get("सम्म स्थान", "")).strip() if _base_legs else ""
    _st_dt = str(_base_legs[0].get("देखि मिति", "")).strip() if _base_legs else ""
    _en_dt = str(_base_legs[-1].get("सम्म मिति", "")).strip() if _base_legs else ""
    _modes_opt = ["सरकारी", "कार/जिप", "बस", "मोटरसाइकल", "हवाईजहाज", "पैदल"]

    _dest_cnt = int(
        st.number_input(
            "भ्रमण गरिएका जम्मा गन्तव्य स्थान संख्या (१, २, ३, ...)",
            min_value=1,
            max_value=10,
            value=1,
            step=1,
            key=f"pay_dest_cnt_{_cp_ord}",
        )
    )
    _built_legs = []
    _prev_place = _st_place

    for _k in range(1, _dest_cnt + 1):
        _k_nep = _to_nep_digits(str(_k))
        st.markdown(f"#### चरण {_k_nep}: {_prev_place} बाट गन्तव्य {_k_nep} प्रस्थान")
        _c1, _c2, _c3, _c4 = st.columns(4)
        _fp = _c1.text_input("प्रस्थान स्थान", value=(_st_place if _k == 1 else ""), key=f"pay_fp_{_cp_ord}_{_k}")
        _fd = _c2.text_input("प्रस्थान मिति", value=(_st_dt if _k == 1 else ""), key=f"pay_fd_{_cp_ord}_{_k}")
        _tp = _c3.text_input(f"पहुँच स्थान (गन्तव्य {_k_nep})", value=(_first_to if _k == 1 else ""), key=f"pay_tp_{_cp_ord}_{_k}")
        _td = _c4.text_input("पहुँच मिति", value=(_st_dt if _k == 1 else ""), key=f"pay_td_{_cp_ord}_{_k}")

        _d1, _d2, _d3 = st.columns(3)
        _md = _d1.selectbox("भ्रमण साधन", _modes_opt, key=f"pay_md_{_cp_ord}_{_k}")
        _fr = _d2.text_input("भ्रमण खर्च (रु.)", value=("0" if ("सरकारी" in str(_md) or _k > 1) else str(max((_v for _p, _v in (("त्रिवेणी (रुकुम पश्चिम)", 1500), ("त्रिवेणी (सल्यान)", 900), ("बनगाड कुपिण्डे", 500), ("सिद्धकुमाख", 1100), ("आठबिसकोट", 1500), ("भेरीगङ्गा", 200), ("भगवतीमाई", 900), ("लेकबेशी", 150), ("बड्डिचौर", 250), ("पञ्चपुरी", 500), ("चौकुने", 750), ("डुङ्गेश्वर", 800), ("महाबु", 1200), ("गुराँस", 300), ("नारायण", 850), ("दुल्लु", 900), ("भैरवी", 1000), ("आठबिस", 1200), ("ठाँटीकाँध", 1400), ("चामुण्डा", 1000), ("नौमुले", 1050), ("शिवालय", 700), ("जुनिचाँदे", 1500), ("छेडागाड", 1000), ("नलगाड", 1050), ("बारेकोट", 1500), ("चौरजहारी", 950), ("सानीभेरी", 1150), ("मुसिकोट", 1760), ("बाँफिकोट", 1700), ("बागचौर", 1200), ("छत्रेश्वरी", 1100), ("कपुरकोट", 1100), ("कालीमाटी", 600), ("कुमाख", 850), ("दार्मा", 1600), ("शारदा", 980), ("गुर्भाकोट", 250), ("चिङ्गाड", 650), ("सिम्ता", 500), ("भेरी", 900), ("कुसे", 1500)) if _p.translate(str.maketrans("ीूशषँ", "िुससं")).replace("ङ्", "ं").replace("ङ", "ं") in f"{_tp} {_fp}".translate(str.maketrans("ीूशषँ", "िुससं")).replace("ङ्", "ं").replace("ङ", "ं") and not (_p == "भेरी" and "भेरिगंगा" in f"{_tp} {_fp}".translate(str.maketrans("ीूशषँ", "िुससं")).replace("ङ्", "ं").replace("ङ", "ं")) and not (_p == "आठबिस" and "आठबिसकोट" in f"{_tp} {_fp}".translate(str.maketrans("ीूशषँ", "िुससं")).replace("ङ्", "ं").replace("ङ", "ं"))), default=0))), key=f"pay_fr2_{_cp_ord}_{_k}_{_tp.strip()[:8]}_{_md}")


        _dy = _d3.text_input("दैनिक भत्ता दिन", value="१", key=f"pay_dy_{_cp_ord}_{_k}")

        _mid_desc_def = f"{_tp.strip()}मा रही कार्य गरेको" if _tp.strip() else "मा रही कार्य गरेको"
        _mid_days_def = "०"
        if _dest_cnt == 1 and _k == 1:
            _sp = [int(_x) for _x in _st_dt.translate(_NEP_DIGITS).replace("/", "-").replace("।", "-").split("-") if _x.strip().isdigit()]
            _ep = [int(_x) for _x in _en_dt.translate(_NEP_DIGITS).replace("/", "-").replace("।", "-").split("-") if _x.strip().isdigit()]
            if len(_sp) == 3 and len(_ep) == 3:
                _mc = (_ep[0] * 365 + _ep[1] * 30 + _ep[2]) - (_sp[0] * 365 + _sp[1] * 30 + _sp[2]) - 1
                if _mc >= 1:
                    _ms_d = 1 if (_sp[1] != _ep[1] and _sp[2] >= 30) else (_sp[2] + 1)
                    _me_d = 30 if (_sp[1] != _ep[1] and _ep[2] == 1) else (_ep[2] - 1)
                    _ms_t = f"{_sp[1]}-{_ms_d}" if _sp[1] != _ep[1] else f"{_ms_d}"
                    _me_t = f"{_ep[1]}-{_me_d}" if _sp[1] != _ep[1] else f"{_me_d}"
                    _mid_desc_def = _to_nep_digits(f"मिति {_sp[0]}।{_sp[1]}।{_ms_d} देखि {_me_t} सम्म {_tp.strip()}मा भ्रमण आदेशमा तोकिएको उद्देश्य अनुरूप कार्य गरेको")

                    _mid_days_def = _to_nep_digits(str(_mc))

        _s1, _s2 = st.columns([3, 1])
        _sdesc = _s1.text_input(f"गन्तव्य {_k_nep} बसाइ विवरण", value=_mid_desc_def, key=f"pay_sd_{_cp_ord}_{_k}")
        _sdays = _s2.text_input("बसाइ दिन", value=_mid_days_def, key=f"pay_sdy_{_cp_ord}_{_k}")

        _built_legs.append({
            "बसाइ?": False,
            "देखि स्थान": _to_nep_digits(_fp.strip()),
            "देखि मिति": _to_nep_digits(_fd.strip()),
            "सम्म स्थान": _to_nep_digits(_tp.strip()),
            "सम्म मिति": _to_nep_digits(_td.strip()),
            "साधन / बसाइ विवरण": _md,
            "भ्रमण खर्च": _to_float_any(_fr),
            "दिन": _to_float_any(_dy),
            "फुटकर विवरण": "",
            "फुटकर रकम": 0.0,
        })
        if _to_float_any(_sdays) > 0:
            _built_legs.append({
                "बसाइ?": True,
                "देखि स्थान": "",
                "देखि मिति": "",
                "सम्म स्थान": "",
                "सम्म मिति": "",
                "साधन / बसाइ विवरण": _to_nep_digits(_sdesc.strip()),
                "भ्रमण खर्च": 0.0,
                "दिन": round(_to_float_any(_sdays) * (1.1 if any(_kw in f"{_tp} {_sdesc}" for _kw in ("रुकुम पश्चिम", "जाजरकोट", "मुसिकोट", "चौरजहारी", "आठबिसकोट", "बाँफिकोट", "त्रिवेणी गाउँपालिका रुकुम", "सानीभेरी", "भेरी नगरपालिका", "छेडागाड", "नलगाड", "कुशे", "जुनीचाँदे", "बारेकोट", "शिवालय")) else 1.0), 4), "मूल दिन": _to_float_any(_sdays), "कैफियत": ("१०% थप सहित" if any(_kw in f"{_tp} {_sdesc}" for _kw in ("रुकुम पश्चिम", "जाजरकोट", "मुसिकोट", "चौरजहारी", "आठबिसकोट", "बाँफिकोट", "त्रिवेणी गाउँपालिका रुकुम", "सानीभेरी", "भेरी नगरपालिका", "छेडागाड", "नलगाड", "कुशे", "जुनीचाँदे", "बारेकोट", "शिवालय")) else ""),


                "फुटकर विवरण": "",
                "फुटकर रकम": 0.0,
            })
        _prev_place = _tp.strip() or _prev_place
    with st.form(f"bhuktani_ret_form_{_cp_ord}"):

        st.markdown(f"#### अन्तिम चरण: कार्यालय ({_st_place}) फर्किएको विवरण")
        _r1, _r2, _r3, _r4 = st.columns(4)
        _rfp = _r1.text_input("फर्कने प्रस्थान स्थान", value=_first_to, key=f"pay_rfp_{_cp_ord}")
        _rfd = _r2.text_input("फर्कने मिति", value=_en_dt, key=f"pay_rfd_{_cp_ord}")
        _rtp = _r3.text_input("अन्तिम पहुँच स्थान", value=_st_place, key=f"pay_rtp_{_cp_ord}")
        _rtd = _r4.text_input("फर्किएको मिति", value=_en_dt, key=f"pay_rtd_{_cp_ord}")
    
        _f1, _f2, _f3 = st.columns(3)
        _rmd = _f1.selectbox("फर्कने साधन", _modes_opt, key=f"pay_rmd_{_cp_ord}")
        _rfr = _f2.text_input("फर्कने यातायात खर्च (रु.)", value=("0" if "सरकारी" in str(_rmd) else str(max((_v for _p, _v in (("त्रिवेणी (रुकुम पश्चिम)", 1500), ("त्रिवेणी (सल्यान)", 900), ("बनगाड कुपिण्डे", 500), ("सिद्धकुमाख", 1100), ("आठबिसकोट", 1500), ("भेरीगङ्गा", 200), ("भगवतीमाई", 900), ("लेकबेशी", 150), ("बड्डिचौर", 250), ("पञ्चपुरी", 500), ("चौकुने", 750), ("डुङ्गेश्वर", 800), ("महाबु", 1200), ("गुराँस", 300), ("नारायण", 850), ("दुल्लु", 900), ("भैरवी", 1000), ("आठबिस", 1200), ("ठाँटीकाँध", 1400), ("चामुण्डा", 1000), ("नौमुले", 1050), ("शिवालय", 700), ("जुनिचाँदे", 1500), ("छेडागाड", 1000), ("नलगाड", 1050), ("बारेकोट", 1500), ("चौरजहारी", 950), ("सानीभेरी", 1150), ("मुसिकोट", 1760), ("बाँफिकोट", 1700), ("बागचौर", 1200), ("छत्रेश्वरी", 1100), ("कपुरकोट", 1100), ("कालीमाटी", 600), ("कुमाख", 850), ("दार्मा", 1600), ("शारदा", 980), ("गुर्भाकोट", 250), ("चिङ्गाड", 650), ("सिम्ता", 500), ("भेरी", 900), ("कुसे", 1500)) if _p.translate(str.maketrans("ीूशषँ", "िुससं")).replace("ङ्", "ं").replace("ङ", "ं") in f"{_rfp} {_prev_place} {_first_to}".translate(str.maketrans("ीूशषँ", "िुससं")).replace("ङ्", "ं").replace("ङ", "ं") and not (_p == "भेरी" and "भेरिगंगा" in f"{_rfp} {_prev_place} {_first_to}".translate(str.maketrans("ीूशषँ", "िुससं")).replace("ङ्", "ं").replace("ङ", "ं")) and not (_p == "आठबिस" and "आठबिसकोट" in f"{_rfp} {_prev_place} {_first_to}".translate(str.maketrans("ीूशषँ", "िुससं")).replace("ङ्", "ं").replace("ङ", "ं"))), default=0))), key=f"pay_rfr2_{_cp_ord}_{_rfp.strip()[:8]}_{_rmd}")



        _rdy = _f3.text_input("फर्कने दिन (०.२५)", value="०.२५", key=f"pay_rdy_{_cp_ord}")
    
        _m1, _m2 = st.columns([3, 1])
        _mdesc = _m1.text_input("फुटकर खर्च विवरण (भएमा)", value="", key=f"pay_mdesc_{_cp_ord}")
        _mamt = _m2.text_input("फुटकर खर्च रकम (रु.)", value="०", key=f"pay_mamt_{_cp_ord}")
        st.form_submit_button("विवरण लागू गर्नुहोस्")

    _built_legs.append({
        "बसाइ?": False,
        "देखि स्थान": _to_nep_digits(_rfp.strip()),
        "देखि मिति": _to_nep_digits(_rfd.strip()),
        "सम्म स्थान": _to_nep_digits(_rtp.strip()),
        "सम्म मिति": _to_nep_digits(_rtd.strip()),
        "साधन / बसाइ विवरण": _rmd,
        "भ्रमण खर्च": _to_float_any(_rfr),
        "दिन": _to_float_any(_rdy),
        "फुटकर विवरण": _to_nep_digits(_mdesc.strip()),
        "फुटकर रकम": _to_float_any(_mamt),
    })

    for _lg in _built_legs:
        for _mk in ("देखि मिति", "सम्म मिति"):
                   _lg[_mk] = _to_nep_digits(__import__("re").sub(r"[\s।/.,–—\\-]+", "-", str(_lg.get(_mk, "")).strip()).strip("-"))

    _first_leg = _built_legs[:1]
    _last_leg = _built_legs[-1:] if len(_built_legs) > 1 else []
    _mid_legs = _built_legs[1:-1] if len(_built_legs) > 2 else []
    _built_legs = _first_leg + _mid_legs + _last_leg


    _edited_legs = pd.DataFrame(_built_legs)



    _cp_main_work = st.text_area(
            "२. सम्पादित मुख्य मुख्य काम:",
            placeholder="भ्रमण अवधिमा सम्पादित मुख्य कामहरू...",
            key="cp_main_work",
        )
    _cp_achievements = st.text_area(
            "३. सिकाइ तथा उपलब्धि:",
            placeholder="भ्रमणबाट प्राप्त सिकाइ तथा उपलब्धि...",
            key="cp_achievements",
        )
    _cp_suggestions = st.text_area(
            "४. सारांश तथा सुझावहरू:",
            placeholder="सारांश तथा आगामी दिनका सुझावहरू...",
            key="cp_suggestions",
        )
    _cp_attachments = st.text_input(
            "५. भ्रमण पुष्टि गर्ने संलग्न कागजातको विवरण:",
            value="भ्रमण आदेश, हाजिरी प्रमाणित पत्र तथा टिकट/बिलहरू",
            key="cp_attachments",
        )
    _bill_total_days = sum(float(_lg.get("मूल दिन", _lg.get("दिन", 0)) or 0) for _lg in _built_legs)

    _sp_chk = [int(_x) for _x in str(_st_dt or "").translate(_NEP_DIGITS).replace("/", "-").replace("।", "-").split("-") if _x.strip().isdigit()]
    _ep_chk = [int(_x) for _x in str(_en_dt or "").translate(_NEP_DIGITS).replace("/", "-").replace("।", "-").split("-") if _x.strip().isdigit()]
    if len(_sp_chk) == 3 and len(_ep_chk) == 3:
        _ord_days = (_ep_chk[0] * 365 + _ep_chk[1] * 30 + _ep_chk[2]) - (_sp_chk[0] * 365 + _sp_chk[1] * 30 + _sp_chk[2]) + 0.25
        if abs(_bill_total_days - _ord_days) > 0.01:
            st.warning(f"सावधानी: भ्रमण आदेशको अवधि {_to_nep_digits(str(_ord_days))} दिन छ, तर बिलमा {_to_nep_digits(str(_bill_total_days))} दिन भरिएको छ।")

    _cp_docs = st.multiselect(
            "कुन–कुन कागजात तयार गर्ने?",
            ["प्रतिवेदन", "खर्च बिल", "भुक्तानी निवेदन"],
            default=["प्रतिवेदन", "खर्च बिल", "भुक्तानी निवेदन"],
            key="cp_docs",
        )
    _cp_save = st.button("भुक्तानी विवरण सुरक्षित गर्नुहोस्", key="cp_save_btn")


    if _cp_save:
        _rate_v = float(_cp_rate)
        _built_rows = []
        _tot_fare = 0.0
        _tot_days = 0.0
        _tot_da = 0.0
        _tot_misc = 0.0

        _sort_df = _edited_legs.fillna("").copy()
        _non_empty_dt = [d.strip() for d in _sort_df["देखि मिति"].astype(str) if d.strip()]
        _fallback_dt = _non_empty_dt[0] if _non_empty_dt else ""
        _sort_df["_ord_key"] = _sort_df["देखि मिति"].astype(str).str.strip().replace("", _fallback_dt)
        _sort_df = _sort_df.sort_values("_ord_key", kind="stable").drop(columns=["_ord_key"])

        _prev_to = "तसका सुर्खेत"
        for _ix in _sort_df.index:
            if bool(_sort_df.at[_ix, "बसाइ?"]):
                continue
            _cur_from = str(_sort_df.at[_ix, "देखि स्थान"]).strip()
            _cur_to = str(_sort_df.at[_ix, "सम्म स्थान"]).strip()
            if not _cur_from or (_cur_to == "तसका सुर्खेत" and _prev_to != "तसका सुर्खेत"):
                _sort_df.at[_ix, "देखि स्थान"] = _prev_to
            if _cur_to:
                _prev_to = _cur_to
        for _ix in _sort_df.index:
            if bool(_sort_df.at[_ix, "बसाइ?"]):
                continue
            _cur_fare = float(_sort_df.at[_ix, "भ्रमण खर्च"] or 0.0)
            if _cur_fare == 0.0 and "_fare_for_place" in globals():
                _to_p = str(_sort_df.at[_ix, "सम्म स्थान"]).strip()
                _fr_p = str(_sort_df.at[_ix, "देखि स्थान"]).strip()
                _md_p = str(_sort_df.at[_ix, "साधन / बसाइ विवरण"]).strip() or _cp_mode_def.strip()
                _target_p = _fr_p if _to_p == "तसका सुर्खेत" else _to_p
                _auto_f = str(_fare_for_place(_target_p, _md_p)).replace(",", "").strip()
                if _auto_f.replace(".", "", 1).isdigit():
                    _sort_df.at[_ix, "भ्रमण खर्च"] = float(_auto_f)

        for _, _lg in _sort_df.iterrows():

            _is_stay = bool(_lg.get("बसाइ?", False))
            _fare_v = float(_lg.get("भ्रमण खर्च") or 0.0)
            _days_v = float(_lg.get("दिन") or 0.0)
            _misc_v = float(_lg.get("फुटकर रकम") or 0.0)
            _da_v = _days_v * _rate_v
            _row_v = _fare_v + _da_v + _misc_v
            _desc_v = _cp_mode_def.strip() if (not _is_stay and str(_lg.get("साधन / बसाइ विवरण", "")).strip() in ("", "सार्वजनिक सवारी")) else str(_lg.get("साधन / बसाइ विवरण", "")).strip()

            _mdesc_v = str(_lg.get("फुटकर विवरण", "")).strip()

            _tot_fare += _fare_v
            _tot_days += _days_v
            _tot_da += _da_v
            _tot_misc += _misc_v

            if _is_stay:
                _built_rows.append({
                    "is_stay": True,
                    "note": _desc_v,
                    "fare": to_nepali(f"{_fare_v:.0f}"),
                    "days": to_nepali(f"{_days_v:g}"),
                    "rate": to_nepali(f"{_rate_v:.0f}"),
                    "da_tot": to_nepali(f"{_da_v:.0f}"),
                    "misc_desc": _mdesc_v,
                    "misc_amt": to_nepali(f"{_misc_v:.0f}") if _misc_v > 0 else "",
                    "row_tot": to_nepali(f"{_row_v:.0f}"),
                })
            else:
                _built_rows.append({
                    "from": str(_lg.get("देखि स्थान", "")).strip(),
                    "from_dt": str(_lg.get("देखि मिति", "")).strip(),
                    "to": str(_lg.get("सम्म स्थान", "")).strip(),
                    "to_dt": str(_lg.get("सम्म मिति", "")).strip(),
                    "mode": _desc_v or _cp_mode_def.strip(),
                    "fare": to_nepali(f"{_fare_v:.0f}"),
                    "days": to_nepali(f"{_days_v:g}"),
                    "rate": to_nepali(f"{_rate_v:.0f}"),
                    "da_tot": to_nepali(f"{_da_v:.0f}"),
                    "misc_desc": _mdesc_v,
                    "misc_amt": to_nepali(f"{_misc_v:.0f}") if _misc_v > 0 else "",
                    "row_tot": to_nepali(f"{_row_v:.0f}"),
                })

        _cp_total = _tot_fare + _tot_da + _tot_misc
        _entry = {
            "order_no": _cp_ord,
            "submit_date": _cp_sub_dt.strip(),
            "days": _tot_days,
            "rate": _rate_v,
            "daily_allowance": _tot_da,
            "travel_cost": _tot_fare,
            "misc_cost": _tot_misc,
            "gross_total": _cp_total,
            "bill_rows": _built_rows,
            "main_work": _cp_main_work.strip(),
            "achievements": _cp_achievements.strip(),
            "suggestions": _cp_suggestions.strip(),
            "attachments": _cp_attachments.strip(),

            "docs": list(_cp_docs),
        }
        st.session_state["common_post_data"] = _entry
        _cmap = st.session_state.setdefault("common_post_map", {})
        _cmap[_cp_ord] = _entry
        _multi_sum = sum(v["gross_total"] for v in _cmap.values())
        st.success(
            f"आदेश नं. {_cp_ord} सेभ भयो (रु. {_cp_total:,.2f}) | "
            f"हालसम्म सेभ भएका {len(_cmap)} आदेशको कुल रकम: रु. {_multi_sum:,.2f}"
        )

    if "common_post_data" in st.session_state:
        _cp = st.session_state["common_post_data"]
        _cp_sel_docs = _cp.get("docs", [])
        _m_df = records_df[records_df["क्र.सं."].astype(str) == str(_cp["order_no"])]
        if not _m_df.empty:
            _r = _m_df.iloc[0]
            _s_dt = f"{_r.get('देखि साल', '')}/{_r.get('देखि महिना', '')}/{_r.get('देखि गते', '')}"
            _e_dt = f"{_r.get('सम्म साल', '')}/{_r.get('सम्म महिना', '')}/{_r.get('सम्म गते', '')}"
            _emp_nm = str(_r.get("कर्मचारीको नाम", "")).strip()
            _place_nm = str(_r.get("भ्रमण स्थान", "")).strip()
            _purp_nm = str(_r.get("उद्देश्य", "")).strip()
            _adv_val = float(_r.get("पेश्की", _r.get("पेश्की रकम", 0)) or 0)

            _dl1, _dl2 = st.columns(2)

            if "प्रतिवेदन" in _cp_sel_docs:
                _rep_ctx = {
                    "sn": to_nepali(_cp["order_no"]),
                    "name": _emp_nm,
                    "post": str(_r.get("पद", "")).strip(),
                    "submit_date": to_nepali(_e_dt) if _e_dt.strip("/") else _cp["submit_date"],

                    "start_date": _s_dt,
                    "end_date": _e_dt,
                    "days": to_nepali(f"{_cp['days']:g}"),
                    "place": _place_nm,
                    "purpose": _purp_nm,
                    "main_work": _cp["main_work"],
                    "achievements": _cp["achievements"],
                    "suggestions": _cp["suggestions"],
                    "attachments": _cp["attachments"],
                }

                _rep_bio = build_report_docx(_rep_ctx)
                with _dl1:
                    st.download_button(
                        "प्रतिवेदन (.docx) डाउनलोड गर्नुहोस्",
                        data=_rep_bio.getvalue(),
                        file_name=f"Pratibedan_{_cp['order_no']}.docx",
                        mime="application/vnd.openxmlformats-officedocument.wordprocessingml.document",
                        key="cp_dl_rep",
                    )

            if "खर्च बिल" in _cp_sel_docs:
                _grand = float(_cp["gross_total"])
                _net = _grand - _adv_val
                _info_ctx = {
                    "name": _emp_nm,
                    "post": str(_r.get("पद", "")).strip(),
                    "emp_id": str(_r.get("संकेत नं.", "")).strip(),
                    "purpose": _purp_nm or next((str(_r.get(_ck, "")).strip() for _ck in _r.index if "उद्देश्य" in str(_ck) and str(_r.get(_ck, "")).strip()), ""),

                    "receipt_count": "",
                    "rep_reg_no": "",
                    "perm_address": "",
                    "sn": to_nepali(_cp["order_no"]),
                    "order_date": to_nepali(_s_dt) if _s_dt.strip("/") else _cp["submit_date"],
                    "bill_date": to_nepali(_e_dt) if _e_dt.strip("/") else _cp["submit_date"],
                    "submit_date": to_nepali(_e_dt) if _e_dt.strip("/") else _cp["submit_date"],
                    "sub_date": to_nepali(_e_dt) if _e_dt.strip("/") else _cp["submit_date"],
                    "date": to_nepali(_e_dt) if _e_dt.strip("/") else _cp["submit_date"],

                }
                _totals_ctx = {
                    "tot_fare": to_nepali(f"{_cp['travel_cost']:.0f}"),
                    "tot_days": to_nepali(f"{_cp['days']:g}"),
                    "tot_da": to_nepali(f"{_cp['daily_allowance']:.0f}"),
                    "tot_misc": to_nepali(f"{_cp['misc_cost']:.0f}"),
                    "grand_tot": to_nepali(f"{_grand:.0f}"),
                    "grand_total": to_nepali(f"{_grand:.0f}"),
                    "net_total": to_nepali(f"{_net:.0f}"),
                    "net_payable": to_nepali(f"{_net:.0f}"),
                    "adv": to_nepali(f"{_adv_val:.0f}"),

                    "advance": to_nepali(f"{_adv_val:.0f}"),
                    "net_tot": to_nepali(f"{_net:.0f}"),
                    "sub_date": _cp["submit_date"],
                }
                if not str(_info_ctx.get("perm_address", "")).strip():
                    _emp_id_k = str(_info_ctx.get("emp_id", "")).strip().translate(str.maketrans("०१२३४५६७८९", "0123456789"))
                    _emp_nm_k = str(_info_ctx.get("name", "")).strip()
                    for _df_a in (globals().get("emp_df"), globals().get("employees_df"), globals().get("records_df")):
                        if _df_a is not None and hasattr(_df_a, "empty") and not _df_a.empty and "स्थायी ठेगाना" in _df_a.columns:
                            _hit_a = _df_a.iloc[0:0]
                            if _emp_id_k and "संकेत नं." in _df_a.columns:
                                _hit_a = _df_a[_df_a["संकेत नं."].astype(str).str.strip().str.translate(str.maketrans("०१२३४५६७८९", "0123456789")) == _emp_id_k]
                            if _hit_a.empty and _emp_nm_k and "नाम" in _df_a.columns:
                                _hit_a = _df_a[_df_a["नाम"].astype(str).str.strip() == _emp_nm_k]
                            if not _hit_a.empty:
                                _val_a = str(_hit_a.iloc[0].get("स्थायी ठेगाना", "") or "").strip()
                                if _val_a:
                                    _info_ctx["perm_address"] = _val_a
                                    break
              

        _nep_cp_map = str.maketrans("०१२३४५६७८९", "0123456789")
        def _cp_bill_key(_rw):
            _vals = list(_rw.values()) if isinstance(_rw, dict) else (list(_rw) if isinstance(_rw, (list, tuple)) else [str(_rw)])
            _joined = " ".join(str(_v) for _v in _vals)
            _is_work = 1 if ("काम गरेको" in _joined or "कार्य गरेको" in _joined) else 0
            for _v in _vals:
                _s = str(_v or "").strip().translate(_nep_cp_map).replace("/", "-").replace("।", "-").replace("|", "-")
                _toks = _s.replace("मिति", "").split()
                _parts = [p for p in _toks[0].split("-") if p] if _toks else []
                if len(_parts) == 3 and all(_p.isdigit() for _p in _parts):
                    return (int(_parts[0]), int(_parts[1]), int(_parts[2]), _is_work)
            return (9999, 99, 99, _is_work)
        _cp_sorted_rows = sorted(list(_cp["bill_rows"]), key=_cp_bill_key)
        _bill_bio = build_dynamic_bill_docx(_info_ctx, _cp_sorted_rows, _totals_ctx)
              
        with _dl2:
                    st.download_button(
                        "खर्च बिल (.docx) डाउनलोड गर्नुहोस्",
                        data=_bill_bio.getvalue(),
                        file_name=f"Kharcha_Bill_{_cp['order_no']}.docx",
                        mime="application/vnd.openxmlformats-officedocument.wordprocessingml.document",
                        key="cp_dl_bill",
                    )

        _cmap_now = st.session_state.get("common_post_map", {})
        if "भुक्तानी निवेदन" in _cp_sel_docs and _cmap_now:
            _picked_ords = st.multiselect(
                "संयुक्त भुक्तानी निवेदनमा समावेश गर्ने आदेश नं. छान्नुहोस् (१, २ वा ३ वटा)",
                list(_cmap_now.keys()),
                default=list(_cmap_now.keys()),
                key="cp_niv_orders",
            )
            if _picked_ords:
                _tot_all = 0.0
                _adv_all = 0.0
                _ord_lines = []
                for _ono in _picked_ords:
                    _ov = _cmap_now[_ono]
                    _orow_df = records_df[records_df["क्र.सं."].astype(str) == str(_ono)]
                    _o_adv = (
                        float(_orow_df.iloc[0].get("पेश्की", _orow_df.iloc[0].get("पेश्की रकम", 0)) or 0)
                        if not _orow_df.empty
                        else 0.0
                    )
                    _tot_all += float(_ov["gross_total"])
                    _adv_all += _o_adv
                    _ov_amt = f"{float(_ov['gross_total']):,.2f}"
                    _ord_lines.append(
                        f"भ्रमण आदेश नं. {to_nepali(_ono)} (जम्मा खर्च रु. {to_nepali(_ov_amt)})"
                    )
                _net_all = _tot_all - _adv_all
        from docx.shared import Inches, Pt

        _doc_nb = Document()
        _normal_nb = _doc_nb.styles["Normal"]
        _normal_nb.font.name = "Kalimati"
        _normal_nb.font.size = Pt(11.5)

        for _s_nb in _doc_nb.sections:
            _s_nb.orientation = WD_ORIENT.PORTRAIT
            _s_nb.page_width, _s_nb.page_height = Inches(8.27), Inches(11.69)
            _s_nb.top_margin, _s_nb.bottom_margin = Inches(0.8), Inches(0.8)
            _s_nb.left_margin, _s_nb.right_margin = Inches(0.95), Inches(0.8)

        def _nb_run_b(p, text, size=11.5, bold=False, underline=False):
            r = p.add_run(text)
            r.font.name = "Kalimati"
            r.font.size = Pt(size)
            r.bold = bold
            r.underline = underline
            return r

        def _nb_cell_b(cell, text, size=10, bold=False, align=WD_ALIGN_PARAGRAPH.CENTER):
            cell.text = ""
            p = cell.paragraphs[0]
            p.alignment = align
            p.paragraph_format.space_before = Pt(2)
            p.paragraph_format.space_after = Pt(2)
            _nb_run_b(p, text, size=size, bold=bold)
       
        

        to_nepali = _to_nep_digits; _niv_dt = to_nepali(_e_dt) if _e_dt.strip("/") else to_nepali(_cp["submit_date"])
        _niv_post = str(_r.get("पद", "")).strip() or _b_post
        _tot_nep_b = to_nepali(f"{_net_all:,.2f}")
        _to_off_b = (
            "तथ्याङ्क समन्वय कार्यालय\nसुर्खेत"
            if ("समन्वय अधिकारी" in _niv_post or "कार्यालय प्रमुख" in _niv_post)
            else "श्रीमान कार्यालय प्रमुख\nतथ्याङ्क समन्वय कार्यालय सुर्खेत"
        )

        _hdr_b = _doc_nb.add_table(rows=1, cols=2)
        _hdr_b.autofit = False
        _hdr_b.columns[0].width = Inches(4.5)
        _hdr_b.columns[1].width = Inches(2.02)
        _nb_cell_b(_hdr_b.cell(0, 0), _to_off_b, size=11.5, bold=True, align=WD_ALIGN_PARAGRAPH.LEFT)
        _nb_cell_b(_hdr_b.cell(0, 1), f"मिति: {_niv_dt}", size=11.5, bold=False, align=WD_ALIGN_PARAGRAPH.RIGHT)

        _p_sub_b = _doc_nb.add_paragraph()
        _p_sub_b.alignment = WD_ALIGN_PARAGRAPH.CENTER
        _p_sub_b.paragraph_format.space_before = Pt(8)
        _p_sub_b.paragraph_format.space_after = Pt(8)
        _nb_run_b(_p_sub_b, "विषय: भुक्तानी सम्बन्धमा।", size=12, bold=True, underline=True)

        _p_sal_b = _doc_nb.add_paragraph()
        _p_sal_b.paragraph_format.space_after = Pt(4)
        _nb_run_b(_p_sal_b, "महोदय,", size=11.5)

        if len(_picked_ords) == 1:
            _intro_b = (
                "उपरोक्त सम्बन्धमा यस कार्यालयबाट स्वीकृत तपसिल बमोजिमको भ्रमण आदेशमा उल्लेखित उद्देश्यबमोजिम "
                "मैले तोकिएको भ्रमण स्थानमा खटी तोकिएको कार्य  सम्पन्न गरी सो को नियमानुसारको "
                "भ्रमण प्रतिवेदन, म.ले.प.फा.नं. २२४ बमोजिमको भ्रमण खर्च बिल तथा आवश्यक बिल/भरपाई यसै निवेदन साथ संलग्न "
                f"राखी पेश गरेको छु। उक्त खुद भुक्तानी पाउने जम्मा रकम रु. {_tot_nep_b}/– नियमानुसार मेरो बैंक खातामा "
                "भुक्तानी गरी दिनुहुन अनुरोध गर्दछु।"
            )
            _att_b = (
                "संलग्न कागजातहरू:\n"
                "१. स्वीकृत भ्रमण आदेश\n"
                "२. भ्रमण प्रतिवेदन\n"
                "३. भ्रमण खर्च बिल "
            )
        else:
            _intro_b = (
                "उपरोक्त सम्बन्धमा यस कार्यालयबाट स्वीकृत तपसिल बमोजिमका भ्रमण आदेशहरूमा उल्लेखित उद्देश्यबमोजिम "
                "म निवेदकले तोकिएको भ्रमण स्थानमा खटी तोकिएको कार्य सन्तोषजनक रूपमा सम्पन्न गरी सो को नियमानुसारको "
                "भ्रमण प्रतिवेदनहरू, म.ले.प.फा.नं. २२४ बमोजिमको भ्रमण खर्च बिलहरू तथा आवश्यक बिल/भरपाईहरू यसै निवेदन साथ संलग्न "
                f"राखी पेश गरेको छु। अतः तपसिल बमोजिमको खुद भुक्तानी पाउने जम्मा रकम रु. {_tot_nep_b}/– नियमानुसार मेरो बैंक खातामा "
                "भुक्तानी उपलब्ध गराई दिनुहुन अनुरोध गर्दछु।"
            )
            _att_b = (
                "संलग्न कागजातहरू:\n"
                "१. स्वीकृत भ्रमण आदेशहरू\n"
                "२. भ्रमण प्रतिवेदनहरू\n"
                "३. भ्रमण खर्च बिल (म.ले.प.फा.नं. २२४) तथा रसिद/बिलहरू"
            )

        _p_bd_b = _doc_nb.add_paragraph()
        _p_bd_b.alignment = WD_ALIGN_PARAGRAPH.JUSTIFY
        _p_bd_b.paragraph_format.line_spacing = 1.35
        _p_bd_b.paragraph_format.space_after = Pt(8)
        _nb_run_b(_p_bd_b, _intro_b, size=11.5)

        _p_tap_b = _doc_nb.add_paragraph()
        _p_tap_b.alignment = WD_ALIGN_PARAGRAPH.CENTER
        _p_tap_b.paragraph_format.space_after = Pt(4)
        _nb_run_b(_p_tap_b, "तपसिल", size=11.5, bold=True, underline=True)

        _tap_b = _doc_nb.add_table(rows=len(_picked_ords) + 2, cols=6)
        _tap_b.style = "Table Grid"
        _tap_b.autofit = False
        _tap_widths = [Inches(0.5), Inches(0.9), Inches(1.0), Inches(1.8), Inches(1.3), Inches(1.0)]
        for _ci, _w in enumerate(_tap_widths):
            _tap_b.columns[_ci].width = _w
        for _row in _tap_b.rows:
            _seen_tcs = set()
            _ci = 0
            for _cell in _row.cells:
                if _cell._tc in _seen_tcs:
                    _ci += 1
                    continue
                _seen_tcs.add(_cell._tc)
                _span = int(_cell._tc.tcPr.gridSpan.val) if (_cell._tc.tcPr is not None and _cell._tc.tcPr.gridSpan is not None) else 1
                _cell.width = sum(_tap_widths[_ci:_ci + _span])
                _ci += 1

        for _ci_b, _h_b in enumerate(["क्र.सं.", "आदेश सि.नं.", "आदेश मिति", "भ्रमण स्थान र उद्देश्य", "भ्रमण अवधि", "भुक्तानी रकम रु."]):
            _nb_cell_b(_tap_b.cell(0, _ci_b), _h_b, size=10, bold=True)

        for _ri_b, _ono_b in enumerate(_picked_ords, start=1):
            _ov_b = _cmap_now[_ono_b]
            _mdf_b = records_df[records_df["क्र.सं."].astype(str) == str(_ono_b)]
            _rec_b = _mdf_b.iloc[0].to_dict() if not _mdf_b.empty else {}
            _o_adv_b = float(_rec_b.get("पेश्की", _rec_b.get("पेश्की रकम", 0)) or 0) if _rec_b else 0.0
            _o_net_b = float(_ov_b["gross_total"]) - _o_adv_b
            _ord_dt_b = (
                f"{to_nepali(str(_rec_b.get('आदेश साल', '')))}/{to_nepali(str(_rec_b.get('आदेश महिना', '')))}/{to_nepali(str(_rec_b.get('आदेश गते', '')))}"
                if _rec_b
                else ""
            )
            _st_dt_b = (
                f"{to_nepali(str(_rec_b.get('देखि साल', '')))}/{to_nepali(str(_rec_b.get('देखि महिना', '')))}/{to_nepali(str(_rec_b.get('देखि गते', '')))}"
                if _rec_b
                else ""
            )
            _en_dt_b = (
                f"{to_nepali(str(_rec_b.get('सम्म साल', '')))}/{to_nepali(str(_rec_b.get('सम्म महिना', '')))}/{to_nepali(str(_rec_b.get('सम्म गते', '')))}"
                if _rec_b
                else ""
            )
            _pl_b = str(_rec_b.get("भ्रमण स्थान", "")).strip()
            _pur_b = str(_rec_b.get("उद्देश्य", "")).strip()
            _pl_pur_b = f"{_pl_b}\n({_pur_b})" if _pur_b else _pl_b
            _per_b = f"{_st_dt_b}\nदेखि\n{_en_dt_b}" if _rec_b else ""

            _nb_cell_b(_tap_b.cell(_ri_b, 0), to_nepali(str(_ri_b)), size=10)
            _nb_cell_b(_tap_b.cell(_ri_b, 1), to_nepali(str(_ono_b)), size=10)
            _nb_cell_b(_tap_b.cell(_ri_b, 2), _ord_dt_b, size=10)
            _nb_cell_b(_tap_b.cell(_ri_b, 3), _pl_pur_b, size=10, align=WD_ALIGN_PARAGRAPH.LEFT)
            _nb_cell_b(_tap_b.cell(_ri_b, 4), _per_b, size=10)
            _nb_cell_b(_tap_b.cell(_ri_b, 5), to_nepali(f"{_o_net_b:,.2f}"), size=10, align=WD_ALIGN_PARAGRAPH.RIGHT)

        _last_b = len(_picked_ords) + 1
        _mrg_b = _tap_b.cell(_last_b, 0).merge(_tap_b.cell(_last_b, 4))
        _nb_cell_b(_mrg_b, "कुल जम्मा भुक्तानी पाउने रकम रु.", size=10, bold=True, align=WD_ALIGN_PARAGRAPH.RIGHT)
        _nb_cell_b(_tap_b.cell(_last_b, 5), _tot_nep_b, size=10, bold=True, align=WD_ALIGN_PARAGRAPH.RIGHT)

        _p_att_b = _doc_nb.add_paragraph()
        _p_att_b.paragraph_format.space_before = Pt(10)
        _p_att_b.paragraph_format.line_spacing = 1.25
        _nb_run_b(_p_att_b, _att_b, size=10.5)

        _p_sg_b = _doc_nb.add_paragraph()
        _p_sg_b.alignment = WD_ALIGN_PARAGRAPH.RIGHT
        _p_sg_b.paragraph_format.space_before = Pt(24)
        _p_sg_b.paragraph_format.line_spacing = 1.25
        _nb_run_b(
            _p_sg_b,
            f"निवेदक\nनाम: {_emp_nm}\nपद: {_niv_post}\nतथ्याङ्क समन्वय कार्यालय, सुर्खेत",
            size=10.5,
        )

        _nb_bio = io.BytesIO()
        _doc_nb.save(_nb_bio)

        st.download_button(
            "संयुक्त भुक्तानी निवेदन (.docx) डाउनलोड गर्नुहोस्",
            data=_nb_bio.getvalue(),
            file_name="Bhuktani_Nibedan_Combined.docx",
            mime="application/vnd.openxmlformats-officedocument.wordprocessingml.document",
            key="cp_dl_niv",
        )
        import zipfile as _zf_all
        _zip_buf = io.BytesIO()
        with _zf_all.ZipFile(_zip_buf, "w", _zf_all.ZIP_DEFLATED) as _zf:
            for _fn_z, _k_z in (("1_prativedan.docx", "_rep_bio"), ("1_prativedan.docx", "_pr_bio"), ("2_kharcha_bill.docx", "_bill_bio"), ("2_kharcha_bill.docx", "_kb_bio"), ("3_bhuktani_nivedan.docx", "_nb_bio")):
                _obj_z = locals().get(_k_z)
                if _obj_z is not None and _fn_z not in _zf.namelist():
                    _zf.writestr(_fn_z, _obj_z.getvalue())
        st.download_button("सबै कागजात एकैपटक (.zip) डाउनलोड गर्नुहोस्", data=_zip_buf.getvalue(), file_name="Bhuktani_All_Docs.zip", mime="application/zip", key="cp_dl_all_zip")
    
        for _one_ord in _picked_ords:
            _ocp = st.session_state.get("common_post_map", {}).get(str(_one_ord))
            if not _ocp:
                continue
            _o_rows = records_df[records_df["क्र.सं."].astype(str).str.strip() == str(_one_ord).strip()]
            _orw = _o_rows.iloc[0] if not _o_rows.empty else {}
            _o_emp = str(_orw.get("कर्मचारीको नाम", "")).strip()
            _o_purp = next(
                (str(_orw.get(_ck, "")).strip() for _ck in getattr(_orw, "index", []) if "उद्देश्य" in str(_ck) and str(_orw.get(_ck, "")).strip()),
                "",
            )
            _o_sdt = f"{_orw.get('देखि साल', '')}/{_orw.get('देखि महिना', '')}/{_orw.get('देखि गते', '')}".strip("/")
            _o_edt = f"{_orw.get('सम्म साल', '')}/{_orw.get('सम्म महिना', '')}/{_orw.get('सम्म गते', '')}".strip("/")
            _o_fare = float(_ocp.get("travel_cost", _ocp.get("fare_total", 0.0)) or 0.0)
            _o_da = float(_ocp.get("da_total", _ocp.get("daily_allowance", 0.0)) or 0.0)
            _o_misc = float(_ocp.get("misc_total", _ocp.get("other_total", 0.0)) or 0.0)
            _o_days = float(_ocp.get("days", _ocp.get("tot_days", 0.0)) or 0.0)
            _o_grand = _o_fare + _o_da + _o_misc
            _o_adv = float(_ocp.get("advance", _ocp.get("adv", 0.0)) or 0.0)
            _o_net = _o_grand - _o_adv

            _o_info = {
                "name": _o_emp,
                "post": str(_orw.get("पद", "")).strip(),
                "emp_id": str(_orw.get("संकेत नं.", "")).strip(),
                "purpose": _o_purp,
                "receipt_count": "",
                "rep_reg_no": "",
                "perm_address": "",
                "sn": to_nepali(str(_one_ord)),
                "order_date": to_nepali(_o_sdt) if _o_sdt else _ocp["submit_date"],
                "bill_date": to_nepali(_o_edt) if _o_edt else _ocp["submit_date"],
                "submit_date": to_nepali(_o_edt) if _o_edt else _ocp["submit_date"],
                "sub_date": to_nepali(_o_edt) if _o_edt else _ocp["submit_date"],
                "date": to_nepali(_o_edt) if _o_edt else _ocp["submit_date"],
            }
            _o_tot = {
                "tot_fare": to_nepali(f"{_o_fare:.0f}"),
                "tot_days": to_nepali(f"{_o_days:g}"),
                "tot_da": to_nepali(f"{_o_da:.0f}"),
                "tot_misc": to_nepali(f"{_o_misc:.0f}"),

                "grand_tot": to_nepali(f"{_o_grand:.0f}"),
                "grand_total": to_nepali(f"{_o_grand:.0f}"),
                "net_total": to_nepali(f"{_o_net:.0f}"),
                "net_payable": to_nepali(f"{_o_net:.0f}"),
                "adv": to_nepali(f"{_o_adv:.0f}"),
                "advance": to_nepali(f"{_o_adv:.0f}"),

            }
            _o_bio = build_dynamic_bill_docx(_o_info, _ocp["bill_rows"], _o_tot)
            st.download_button(
                f"खर्च बिल — आदेश नं. {to_nepali(str(_one_ord))} (.docx)",
                data=_o_bio.getvalue(),
                file_name=f"Kharcha_Bill_{_one_ord}.docx",
                mime="application/vnd.openxmlformats-officedocument.wordprocessingml.document",
                key=f"cp_dl_bill_{_one_ord}",
            )


# ==================== TAB 3: TRAVEL REPORT ====================
with tab3:
    st.subheader("📄 भ्रमण प्रतिवेदन तयार गर्नुहोस्")
    if records_df.empty:
        st.info("पहिले भ्रमण आदेश दर्ता भएको हुनुपर्छ।")
    else:
        sn_options_rep = records_df["क्र.सं."].astype(str).tolist()[::-1]
        sel_sn_rep = st.selectbox("भ्रमण आदेश नं. छान्नुहोस्", sn_options_rep, key="rep_sn")
        r_row = records_df[records_df["क्र.सं."].astype(str) == sel_sn_rep].iloc[0]

        rep_name = _get_col_val(r_row, ["कर्मचारीको नाम", "नाम"])
        rep_post = _get_col_val(r_row, ["पद"])
        rep_place = _get_col_val(r_row, ["भ्रमण गर्ने स्थान", "स्थान"])
        rep_purp = _get_col_val(r_row, ["उद्देश्य", "उदेश्य"])
        rep_ord_dt = to_nepali(f"{_get_col_val(r_row, ['आदेश साल'])}/{_get_col_val(r_row, ['आदेश महिना'])}/{_get_col_val(r_row, ['आदेश गते'])}")
        rep_st_dt = to_nepali(f"{_get_col_val(r_row, ['देखि साल'])}/{_get_col_val(r_row, ['देखि महिना'])}/{_get_col_val(r_row, ['देखि गते'])}")
        rep_en_dt = to_nepali(f"{_get_col_val(r_row, ['सम्म साल'])}/{_get_col_val(r_row, ['सम्म महिना'])}/{_get_col_val(r_row, ['सम्म गते'])}")

        _nep_to_eng = str.maketrans("०१२३४५६७८९", "0123456789")
        rep_days_raw = _get_col_val(r_row, ["ज.दिन", "जम्मा दिन", "कुल दिन", "दिन"]).translate(_nep_to_eng).strip()
        if not rep_days_raw:
            try:
                y1 = int(float(_get_col_val(r_row, ["देखि साल"]).translate(_nep_to_eng)))
                m1 = int(float(_get_col_val(r_row, ["देखि महिना"]).translate(_nep_to_eng)))
                d1 = int(float(_get_col_val(r_row, ["देखि गते"]).translate(_nep_to_eng)))
                y2 = int(float(_get_col_val(r_row, ["सम्म साल"]).translate(_nep_to_eng)))
                m2 = int(float(_get_col_val(r_row, ["सम्म महिना"]).translate(_nep_to_eng)))
                d2 = int(float(_get_col_val(r_row, ["सम्म गते"]).translate(_nep_to_eng)))
                calc_d = (y2 - y1) * 365 + (m2 - m1) * 30 + (d2 - d1) + 1
                if calc_d > 0:
                    rep_days_raw = str(calc_d)
            except Exception:
                rep_days_raw = ""
        rep_days = to_nepali(rep_days_raw) if rep_days_raw else ""


        st.info(f"👤 **{rep_name}** ({rep_post}) | स्थान: **{rep_place}** | अवधि: **{rep_st_dt} देखि {rep_en_dt}** ({rep_days} दिन)")
        rc1, rc2 = st.columns(2)
        rep_date_in = rc1.text_input("प्रतिवेदन पेश गरेको मिति", value=rep_en_dt, key=f"rep_dt_{sel_sn_rep}")
        rep_days_in = rc2.text_input("जम्मा भ्रमण दिन", value=rep_days, key=f"rep_dy_{sel_sn_rep}")
        rep_purpose_in = st.text_area("१. भ्रमणको उद्देश्य", value=rep_purp, height=70, key=f"rep_p_{sel_sn_rep}")
        rep_work_in = st.text_area("२. सम्पादित मुख्य मुख्य काम (बुँदागत रूपमा लेख्नुहोस्)", height=120, key=f"rep_w_{sel_sn_rep}")
        rep_ach_in = st.text_area("३. सिकाइ तथा उपलब्धि", height=90, key=f"rep_a_{sel_sn_rep}")
        rep_sug_in = st.text_area("४. सारांश तथा सुझावहरू", height=90, key=f"rep_s_{sel_sn_rep}")
        rep_att_in = st.text_input("५. भ्रमण पुष्टि गर्ने संलग्न कागजातको विवरण", value="भ्रमण आदेश, हाजिरी प्रमाणित पत्र तथा टिकट/बिलहरू", key=f"rep_att_{sel_sn_rep}")

        if st.button("📥 भ्रमण प्रतिवेदन (Word) तयार गर्नुहोस्", type="primary", key="btn_rep"):
            rep_ctx = {
                "sn": to_nepali(sel_sn_rep), "order_date": rep_ord_dt,
                "name": rep_name, "post": rep_post,
                "start_date": rep_st_dt, "end_date": rep_en_dt, "days": to_nepali(rep_days_in),
                "place": rep_place, "rep_date": to_nepali(rep_date_in),
                "purpose": rep_purpose_in, "main_work": rep_work_in,
                "achievements": rep_ach_in, "suggestions": rep_sug_in, "attachments": rep_att_in
            }
            rbio = build_report_docx(rep_ctx)
            st.download_button(
                label=f"⬇️ भ्रमण प्रतिवेदन (आदेश नं. {to_nepali(sel_sn_rep)}) डाउनलोड गर्नुहोस्",
                data=rbio,
                file_name=f"Bhraman_Pratibedan_{sel_sn_rep}_{rep_name}.docx",
                mime="application/vnd.openxmlformats-officedocument.wordprocessingml.document"
            )


# ==================== TAB 4: TRAVEL EXPENSE BILL (224) ====================
with tab4:
    st.subheader("🧾 भ्रमण खर्च बिल (म.ले.प. फारम नं. २२४)")
    _BUS_FARES = {
        "सिम्ता": 500, "गुर्भाकोट": 250, "भेरीगङ्गा": 200,
        "लेकबेशी": 150, "चिङ्गाड": 650, "बड्डिचौर": 250,
        "पञ्चपुरी": 500, "चौकुने": 750,
        "डुङ्गेश्वर": 800, "भगवतीमाई": 900, "महाबु": 1200, "गुराँस": 300,
        "नारायण": 850, "दुल्लु": 900, "भैरवी": 1000,
        "आठबिस": 1200, "ठाँटीकाँध": 1400, "चामुण्डा": 1000,
        "नौमुले": 1050,
        "शिवालय": 700, "जुनिचाँदे": 1500, "छेडागाड": 1000, "भेरी": 900,
        "कुसे": 1500, "बारेकोट": 1500, "नलगाड": 1050,
        "चौरजहारी": 950, "सानीभेरी": 1150, "मुसिकोट": 1760,
        "आठबिसकोट": 1500, "बाँफिकोट": 1700, "त्रिवेणी (रुकुम पश्चिम)": 1500,
        "शारदा": 980, "बनगाड कुपिण्डे": 500, "बागचौर": 1200,
        "सिद्धकुमाख": 1100, "छत्रेश्वरी": 1100, "त्रिवेणी (सल्यान)": 900,
        "कपुरकोट": 1100, "कालीमाटी": 600, "कुमाख": 850,
        "दार्मा": 1600,
    }

    def _fare_for_place(place_txt, mode_txt, full_ctx=""):
        if str(mode_txt).strip() == "सरकारी":
            return "0"
        p = str(place_txt or "")
        ctx = f"{p} {full_ctx}"
        if "त्रिवेणी" in p:
            return "900" if "सल्यान" in ctx else "1500"
        for k, v in _BUS_FARES.items():
            base = k.split(" (")[0]
            if base in p:
                return str(v)
        return "0"

    if records_df.empty:
        st.info("पहिले भ्रमण आदेश दर्ता भएको हुनुपर्छ।")
    else:
        sn_options_bill = records_df["क्र.सं."].astype(str).tolist()[::-1]
        sel_sn_bill = st.selectbox("भ्रमण आदेश नं. छान्नुहोस्", sn_options_bill, key="bill_sn")
        b_row = records_df[records_df["क्र.सं."].astype(str) == sel_sn_bill].iloc[0]

        def parse_any_num(val, default=0.0):
            try:
                nep_map = str.maketrans("०१२३४५६७८९", "0123456789")
                s = "".join(ch for ch in str(val).translate(nep_map) if ch.isdigit() or ch == ".")
                return float(s) if s else default
            except Exception:
                return default


        def fmt_num(n):
            return to_nepali(int(n)) if n == int(n) else to_nepali(f"{n:.2f}")

        b_name = _get_col_val(b_row, ["कर्मचारीको नाम", "नाम"])
        b_post = _get_col_val(b_row, ["पद"])
        b_emp_id = to_nepali(_get_col_val(b_row, ["संकेत"]))
        b_place = _get_col_val(b_row, ["भ्रमण गर्ने स्थान", "स्थान"])
        b_purp = _get_col_val(b_row, ["उद्देश्य", "उदेश्य"])
        b_prog = _get_col_val(b_row, ["कार्यक्रम"])
        b_ord_dt = to_nepali(f"{_get_col_val(b_row, ['आदेश साल'])}-{_get_col_val(b_row, ['आदेश महिना'])}-{_get_col_val(b_row, ['आदेश गते'])}")
        b_st_dt = to_nepali(f"{_get_col_val(b_row, ['देखि साल'])}-{_get_col_val(b_row, ['देखि महिना'])}-{_get_col_val(b_row, ['देखि गते'])}")
        b_en_dt = to_nepali(f"{_get_col_val(b_row, ['सम्म साल'])}-{_get_col_val(b_row, ['सम्म महिना'])}-{_get_col_val(b_row, ['सम्म गते'])}")
        b_adv_num = parse_any_num(_get_col_val(b_row, ["पेश्की"], "0"), 0.0)

        perm_addr_default = ""
        if not emp_df.empty:
            emp_df.columns = [str(c).strip() for c in emp_df.columns]
            addr_col = next((c for c in emp_df.columns if "ठेगाना" in c), None)
            if "नाम" in emp_df.columns and addr_col:
                m_emp = emp_df[emp_df["नाम"].astype(str).str.strip() == b_name.strip()]
                if not m_emp.empty:
                    perm_addr_default = str(m_emp.iloc[0].get(addr_col, "")).strip()

        st.info(f"👤 **{b_name}** ({b_post}) | आदेश नं. **{to_nepali(sel_sn_bill)}** (मिति: **{b_ord_dt}**) | उद्देश्य: **{b_purp}**")
        bc1, bc2, bc3, bc4 = st.columns(4)
        perm_addr_in = bc1.text_input("स्थायी ठेगाना", value=perm_addr_default, key=f"b_addr_{sel_sn_bill}")
        receipt_cnt_in = bc2.text_input("नत्थी रसिद बिल संख्या", value="२", key=f"b_rcpt_{sel_sn_bill}")
        rep_reg_in = bc3.text_input("भ्रमण प्रतिवेदन दर्ता नं.", value="", key=f"b_reg_{sel_sn_bill}")
        adv_in = parse_any_num(bc4.text_input("भ्रमण पेश्की रकम (रु.)", value=fmt_num(b_adv_num), key=f"b_adv_{sel_sn_bill}"), 0.0)

        st.caption(f"📍 भ्रमण आदेशमा उल्लेखित स्थान: **{b_place}** (अङ्कहरू १२ वा 12 जुनसुकैमा टाइप गर्न मिल्छ)")
        num_dest = max(1, min(10, int(parse_any_num(st.text_input("भ्रमण गरिएका जम्मा गन्तव्य स्थान संख्या (१, २, ३, ...)", value="१", key=f"ndest_{sel_sn_bill}"), 1))))

        rows_for_doc = []
        tot_fare = 0.0
        tot_days = 0.0
        tot_da = 0.0
        prev_place = "तसका सुर्खेत"
        if any(k in b_post for k in ["अधिकारी", "अधिकृत"]):
            auto_rate = 1600.0
        elif any(k in b_post for k in ["सहयोगी", "चालक"]):
            auto_rate = 1000.0
        else:
            auto_rate = 1200.0
        base_rate = auto_rate

        for idx in range(1, num_dest + 1):
            st.markdown(f"**चरण {to_nepali(idx)}: {prev_place} बाट गन्तव्य {to_nepali(idx)} प्रस्थान**")
            c1, c2, c3, c4 = st.columns(4)
            leg_from = c1.text_input("प्रस्थान स्थान", value=prev_place, key=f"lf_{sel_sn_bill}_{idx}")
            leg_date = c2.text_input("प्रस्थान मिति", value=b_st_dt, key=f"ld_{sel_sn_bill}_{idx}")
            default_to = re.sub(r"\s+", " ", re.sub(r"\s*,\s*", ", ", re.sub(r"\([^)]*\)", "", str(b_place or "")).replace("न.पा.", "").replace("गा.पा.", ""))).strip(" ,") if idx == 1 else ""



            leg_to = c3.text_input(f"पहुँच स्थान (गन्तव्य {to_nepali(idx)})", value=default_to, key=f"lt_{sel_sn_bill}_{idx}")
            leg_arr_date = c4.text_input("पहुँच मिति", value=b_st_dt, key=f"lad_{sel_sn_bill}_{idx}")

            c5, c6, c7, c8 = st.columns(4)
            _lm_sel = c5.selectbox("भ्रमण साधन", ["सरकारी", "हवाईजहाज", "एसी बस", "बस", "मिनी बस", "कार/जिप", "ट्याक्सी", "अटो", "मोटरसाइकल", "अन्य"], index=0, key=f"lm_{sel_sn_bill}_{idx}")
            _lm_oth = c5.text_input("अन्य साधन लेख्नुहोस्", "", key=f"lm_oth_{sel_sn_bill}_{idx}", placeholder="जस्तै: बोलेरो, डुङ्गा") if _lm_sel == "अन्य" else ""
            leg_mode = (_lm_oth.strip() or "अन्य") if _lm_sel == "अन्य" else _lm_sel


            _auto_go = _fare_for_place(leg_to, leg_mode, b_place) if "सुर्खेत" in str(leg_from) or "त.स.का." in str(leg_from) else "0"
            leg_fare = parse_any_num(c6.text_input("भ्रमण खर्च (रु.)", value=_auto_go, key=f"lfare_{sel_sn_bill}_{idx}_{leg_mode}_{leg_to}"), 0.0)

            leg_days = parse_any_num(c7.text_input("दैनिक भत्ता दिन", value="१", key=f"ldays_{sel_sn_bill}_{idx}"), 0.0)
            leg_rate = parse_any_num(c8.text_input("भत्ता दर (रु.)", value=fmt_num(auto_rate), key=f"lrate_{sel_sn_bill}_{idx}"), auto_rate)

            if idx == 1:
                base_rate = leg_rate

            s1, s2, s3 = st.columns([2, 1, 1])
            st_note = s1.text_input(f"गन्तव्य {to_nepali(idx)} बसाइ विवरण", value=f"{leg_to}मा रही कार्य गरेको", key=f"snote_{sel_sn_bill}_{idx}")
            st_days = parse_any_num(s2.text_input("बसाइ दिन", value="०", key=f"sdays_{sel_sn_bill}_{idx}"), 0.0)
            st_rate = parse_any_num(s3.text_input("बसाइ भत्ता दर (रु.)", value=fmt_num(leg_rate), key=f"srate_{sel_sn_bill}_{idx}"), leg_rate)

            leg_da = round(leg_days * leg_rate, 2)
            rows_for_doc.append({
                "is_stay": False, "from": leg_from, "from_dt": to_nepali(leg_date), "to": leg_to, "to_dt": to_nepali(leg_arr_date),
                "mode": leg_mode, "fare": fmt_num(leg_fare), "days": fmt_num(leg_days), "rate": fmt_num(leg_rate),
                "da_tot": fmt_num(leg_da), "misc_desc": "", "misc_amt": "",
                "row_tot": fmt_num(leg_fare + leg_da)
            })
            tot_fare += leg_fare
            tot_days += leg_days
            tot_da += leg_da

            if st_days > 0:
                st_da = round(st_days * st_rate, 2)
                rows_for_doc.append({
                    "is_stay": True, "note": st_note, "fare": "०", "days": fmt_num(st_days), "rate": fmt_num(st_rate),
                    "da_tot": fmt_num(st_da), "misc_desc": "", "misc_amt": "", "row_tot": fmt_num(st_da)
                })
                tot_days += st_days
                tot_da += st_da

            if leg_to.strip():
                prev_place = leg_to.strip()

        st.markdown("**अन्तिम चरण: कार्यालय (तसका सुर्खेत) फर्किएको विवरण**")
        r1, r2, r3, r4 = st.columns(4)
        ret_from = r1.text_input("फर्कने प्रस्थान स्थान", value=prev_place, key=f"rf_{sel_sn_bill}_{num_dest}")
        ret_date = r2.text_input("फर्कने मिति", value=b_en_dt, key=f"rd_{sel_sn_bill}")
        ret_to = r3.text_input("अन्तिम पहुँच स्थान", value="तसका सुर्खेत", key=f"rt_{sel_sn_bill}")
        ret_arr_date = r4.text_input("फर्किएको मिति", value=b_en_dt, key=f"rad_{sel_sn_bill}")
        r5, r6, r7, r8 = st.columns(4)
        _rm_sel = r5.selectbox("फर्कने साधन", ["सरकारी", "हवाईजहाज", "एसी बस", "बस", "मिनी बस", "कार/जिप", "ट्याक्सी", "अटो", "मोटरसाइकल", "अन्य"], index=0, key=f"rm_{sel_sn_bill}")
        _rm_oth = r5.text_input("अन्य फर्कने साधन लेख्नुहोस्", "", key=f"rm_oth_{sel_sn_bill}", placeholder="जस्तै: बोलेरो, डुङ्गा") if _rm_sel == "अन्य" else ""
        ret_mode = (_rm_oth.strip() or "अन्य") if _rm_sel == "अन्य" else _rm_sel

        _auto_ret = _fare_for_place(prev_place, ret_mode, b_place)
        ret_fare = parse_any_num(r6.text_input("फर्कने यातायात खर्च (रु.)", value=_auto_ret, key=f"rfare_{sel_sn_bill}_{ret_mode}_{prev_place}"), 0.0)

        ret_days = parse_any_num(r7.text_input("फर्कने दिन (०.२५)", value="०.२५", key=f"rdays_{sel_sn_bill}"), 0.0)
        rate_ret = parse_any_num(r8.text_input("फर्कने भत्ता दर (रु.)", value=fmt_num(base_rate), key=f"rret_{sel_sn_bill}"), base_rate)

        f1, f2, f3 = st.columns(3)
        misc_desc = f1.text_input("फुटकर खर्च विवरण (भएमा)", value="", key=f"mdesc_{sel_sn_bill}")
        misc_amt = parse_any_num(f2.text_input("फुटकर खर्च रकम (रु.)", value="०", key=f"mamt_{sel_sn_bill}"), 0.0)
        bill_date_in = f3.text_input("बिल पेश गरेको मिति", value=b_en_dt, key=f"bdt_{sel_sn_bill}")

        ret_da = round(ret_days * rate_ret, 2)
        rows_for_doc.append({
            "is_stay": False, "from": ret_from, "from_dt": to_nepali(ret_date), "to": ret_to, "to_dt": to_nepali(ret_arr_date),
            "mode": ret_mode, "fare": fmt_num(ret_fare), "days": fmt_num(ret_days), "rate": fmt_num(rate_ret),
            "da_tot": fmt_num(ret_da), "misc_desc": misc_desc, "misc_amt": fmt_num(misc_amt) if misc_amt > 0 else "",
            "row_tot": fmt_num(ret_fare + ret_da + misc_amt)
        })

        tot_fare = round(tot_fare + ret_fare, 2)
        tot_days = round(tot_days + ret_days, 2)
        tot_da = round(tot_da + ret_da, 2)
        tot_misc = round(misc_amt, 2)
        grand_total = round(tot_fare + tot_da + tot_misc, 2)
        net_payable = round(grand_total - adv_in, 2)

        st.success(f"💰 भ्रमण खर्च: **रु. {fmt_num(tot_fare)}** | दैनिक भत्ता ({fmt_num(tot_days)} दिन): **रु. {fmt_num(tot_da)}** | कुल जम्मा: **रु. {fmt_num(grand_total)}** | पेश्की: **रु. {fmt_num(adv_in)}** | खुद भुक्तानी: **रु. {fmt_num(net_payable)}**")

        if st.button("📥 भ्रमण खर्च बिल (Word) डाउनलोड गर्नुहोस्", type="primary", key="btn_bill"):
            info_ctx = {
                "name": b_name, "post": b_post, "emp_id": b_emp_id,
                "sn": to_nepali(sel_sn_bill), "order_date": b_ord_dt,
                "receipt_count": to_nepali(receipt_cnt_in), "rep_reg_no": to_nepali(rep_reg_in),
                "purpose": b_purp, "perm_address": perm_addr_in,
                "bill_date": to_nepali(bill_date_in)
            }
            totals_ctx = {
                "tot_fare": fmt_num(tot_fare), "tot_days": fmt_num(tot_days), "tot_da": fmt_num(tot_da),
                "tot_misc": fmt_num(tot_misc) if tot_misc > 0 else "०",
                "grand_total": fmt_num(grand_total), "advance": fmt_num(adv_in),
                "net_payable": fmt_num(net_payable)
            }
            bbio = build_dynamic_bill_docx(info_ctx, rows_for_doc, totals_ctx)
            st.download_button(
                label=f"⬇️ भ्रमण खर्च बिल (आदेश नं. {to_nepali(sel_sn_bill)}) डाउनलोड गर्नुहोस्",
                data=bbio,
                file_name=f"Bhraman_Bill_224_{sel_sn_bill}_{b_name}.docx",
                mime="application/vnd.openxmlformats-officedocument.wordprocessingml.document"
            )

# ==================== TRAVEL REGISTER EXPORT ====================
if is_admin:
    st.divider()
    st.subheader("📚 भ्रमण आदेश दर्ता किताब (Register) डाउनलोड")


if is_admin and "records_ws" in globals():

    reg_rows = _read_ws_records(records_ws, "Records")

    if reg_rows:
        reg_df = pd.DataFrame(reg_rows)
        fc1, fc2 = st.columns(2)
        m_list = ["सबै महिना"] + sorted([str(x) for x in reg_df.get("आदेश महिना", pd.Series()).dropna().unique() if str(x).strip()])
        e_list = ["सबै कर्मचारी"] + sorted([str(x) for x in reg_df.get("नाम", pd.Series()).dropna().unique() if str(x).strip()])

        sel_m = fc1.selectbox("महिना छान्नुहोस्", m_list, key="reg_m")
        sel_e = fc2.selectbox("कर्मचारी छान्नुहोस्", e_list, key="reg_e")

        filt_df = reg_df.copy()
        if sel_m != "सबै महिना" and "आदेश महिना" in filt_df.columns:
            filt_df = filt_df[filt_df["आदेश महिना"].astype(str) == sel_m]
        if sel_e != "सबै कर्मचारी" and "नाम" in filt_df.columns:
            filt_df = filt_df[filt_df["नाम"].astype(str) == sel_e]

        st.dataframe(filt_df, use_container_width=True, hide_index=True)

        # Word Register बनाउने
        doc_reg = Document()
        for s in doc_reg.sections:
            s.orientation = WD_ORIENT.LANDSCAPE
            s.page_width, s.page_height = Inches(11.69), Inches(8.27)
            s.top_margin, s.bottom_margin = Inches(0.35), Inches(0.35)
            s.left_margin, s.right_margin = Inches(0.4), Inches(0.4)

        _add_letterhead(doc_reg, is_landscape=True)
        pr_t = doc_reg.add_paragraph()
        pr_t.alignment = WD_ALIGN_PARAGRAPH.CENTER
        _set_font(pr_t.add_run(f"भ्रमण आदेश दर्ता किताब ({sel_m} - {sel_e})"), 13, True)

        cols_show = ["क्र.सं.", "नाम", "पद", "भ्रमण स्थान", "उद्देश्य", "देखि साल", "देखि महिना", "देखि गते", "सम्म साल", "सम्म महिना", "सम्म गते"]
        cols_avail = [c for c in cols_show if c in filt_df.columns]
        t_reg = doc_reg.add_table(rows=len(filt_df) + 1, cols=len(cols_avail))
        t_reg.style = "Table Grid"
        for ci, cname in enumerate(cols_avail):
            _cell_txt(t_reg.cell(0, ci), cname, 9.5, True, WD_ALIGN_PARAGRAPH.CENTER)
        for ri, (_, rdata) in enumerate(filt_df.iterrows(), start=1):
            for ci, cname in enumerate(cols_avail):
                _cell_txt(t_reg.cell(ri, ci), to_nepali(str(rdata.get(cname, ""))), 9.5, False, WD_ALIGN_PARAGRAPH.CENTER)

        reg_bio = io.BytesIO()
        doc_reg.save(reg_bio)
        reg_bio.seek(0)

        st.download_button(
            label="⬇️ भ्रमण आदेश दर्ता किताब (Word) डाउनलोड गर्नुहोस्",
            data=reg_bio,
            file_name=f"Bhraman_Register_{sel_m}.docx",
            mime="application/vnd.openxmlformats-officedocument.wordprocessingml.document"
        )
# ==================== MULTI-ORDER PAYMENT APPLICATION ====================
with tab_niv:

    st.subheader("📝 भ्रमण भत्ता भुक्तानी निवेदन (१ वा सोभन्दा बढी आदेशको एकमुष्ट)")
            
    if "records_ws" in globals():
                app_rows = _read_ws_records(records_ws, "Records")

                if app_rows:
                    app_df = pd.DataFrame(app_rows)
                    name_col = "नाम" if "नाम" in app_df.columns else "कर्मचारीको नाम"
                    emp_names = sorted([str(x).strip() for x in app_df[name_col].dropna().unique() if str(x).strip()])
            
                    ac1, ac2 = st.columns([2, 1])
                    sel_app_emp = ac1.selectbox("निवेदक कर्मचारी छान्नुहोस्", emp_names, key="app_emp_sel")
                    app_date_in = ac2.text_input("निवेदन मिति", value="", placeholder="जस्तै: २०८३/०९/१०", key="app_dt_in")
            
                    emp_orders = app_df[app_df[name_col].astype(str).str.strip() == sel_app_emp].copy()
                    emp_orders["label_opt"] = emp_orders.apply(
                        lambda r: f"सि.नं. {to_nepali(str(r.get('क्र.सं.', '')))} | {r.get('भ्रमण स्थान', '')} ({to_nepali(str(r.get('देखि साल', '')))}/{to_nepali(str(r.get('देखि महिना', '')))}/{to_nepali(str(r.get('देखि गते', '')))} - {to_nepali(str(r.get('सम्म गते', '')))})",
                        axis=1
                    )
            
                    sel_labels = st.multiselect(
                        "भुक्तानी माग गर्ने १ वा सोभन्दा बढी भ्रमण आदेश छान्नुहोस्:",
                        options=emp_orders["label_opt"].tolist(),
                        key="app_multi_orders"
                    )
            
                    if sel_labels:
                        chosen_df = emp_orders[emp_orders["label_opt"].isin(sel_labels)]
                        st.markdown("**प्रत्येक छानिएको आदेशको भ्रमण खर्च बिलअनुसारको खुद भुक्तानी रकम (रु.) लेख्नुहोस्:**")
                        order_items = []
                        total_claim = 0.0
            
                        for idx, (_, r) in enumerate(chosen_df.iterrows(), start=1):
                            sn_txt = to_nepali(str(r.get("क्र.सं.", "")))
                            ord_dt = f"{to_nepali(str(r.get('आदेश साल', '')))}/{to_nepali(str(r.get('आदेश महिना', '')))}/{to_nepali(str(r.get('आदेश गते', '')))}"
                            st_dt = f"{to_nepali(str(r.get('देखि साल', '')))}/{to_nepali(str(r.get('देखि महिना', '')))}/{to_nepali(str(r.get('देखि गते', '')))}"
                            en_dt = f"{to_nepali(str(r.get('सम्म साल', '')))}/{to_nepali(str(r.get('सम्म महिना', '')))}/{to_nepali(str(r.get('सम्म गते', '')))}"
                            pl_txt = str(r.get("भ्रमण स्थान", ""))
                            pur_txt = str(r.get("उद्देश्य", ""))
            
                            amt = st.number_input(
                                f"{to_nepali(str(idx))}. आदेश सि.नं. {sn_txt} ({pl_txt}) को खुद भुक्तानी रकम रु.:",
                                min_value=0.0,
                                step=100.0,
                                key=f"amt_ord_{sn_txt}_{idx}"
                            )
                            total_claim += amt
                            order_items.append({
                                "idx": to_nepali(str(idx)),
                                "sn": sn_txt,
                                "ord_dt": ord_dt,
                                "place": pl_txt,
                                "purpose": pur_txt,
                                "period": f"{st_dt} देखि {en_dt}",
                                "amt": f"{amt:,.2f}"
                            })
            
                        tot_nep = to_nepali(f"{total_claim:,.2f}")
                        st.info(f"💰 कुल माग गरिएको जम्मा भुक्तानी रकम: **रु. {tot_nep}/–**")
            
                        first_row = chosen_df.iloc[0]
                        emp_post_txt = str(first_row.get("पद", ""))
            
                        doc_nb = Document()
                        normal_style = doc_nb.styles["Normal"]
                        normal_style.font.name = "Kalimati"
                        normal_style.font.size = Pt(11.5)
            
                        for s in doc_nb.sections:
                            s.orientation = WD_ORIENT.PORTRAIT
                            s.page_width, s.page_height = Inches(8.27), Inches(11.69)
                            s.top_margin, s.bottom_margin = Inches(0.8), Inches(0.8)
                            s.left_margin, s.right_margin = Inches(0.95), Inches(0.8)
            
                        def _nb_run(p, text, size=11.5, bold=False, underline=False):
                            r = p.add_run(text)
                            r.font.name = "Kalimati"
                            r.font.size = Pt(size)
                            r.bold = bold
                            r.underline = underline
                            return r
            
                        def _nb_cell(cell, text, size=10, bold=False, align=WD_ALIGN_PARAGRAPH.CENTER):
                            cell.text = ""
                            p = cell.paragraphs[0]
                            p.alignment = align
                            p.paragraph_format.space_before = Pt(2)
                            p.paragraph_format.space_after = Pt(2)
                            _nb_run(p, text, size=size, bold=bold)
            
                        hdr_tbl = doc_nb.add_table(rows=1, cols=2)
                        hdr_tbl.autofit = False
                        hdr_tbl.columns[0].width = Inches(4.5)
                        hdr_tbl.columns[1].width = Inches(2.02)
                        to_office = (
                            "तथ्याङ्क समन्वय कार्यालय\nसुर्खेत"
                            if ("समन्वय अधिकारी" in emp_post_txt or "कार्यालय प्रमुख" in emp_post_txt)
                            else "श्रीमान कार्यालय प्रमुख\nतथ्याङ्क समन्वय कार्यालय सुर्खेत"
                        )
                        _nb_cell(hdr_tbl.cell(0, 0), to_office, size=11.5, bold=True, align=WD_ALIGN_PARAGRAPH.LEFT)
                        _nb_cell(hdr_tbl.cell(0, 1), f"मिति: {to_nepali(app_date_in)}", size=11.5, bold=False, align=WD_ALIGN_PARAGRAPH.RIGHT)
            
                        p_sub = doc_nb.add_paragraph()
                        p_sub.alignment = WD_ALIGN_PARAGRAPH.CENTER
                        p_sub.paragraph_format.space_before = Pt(8)
                        p_sub.paragraph_format.space_after = Pt(8)
                        _nb_run(p_sub, "विषय: भुक्तानी सम्बन्धमा।", size=12, bold=True, underline=True)
            
                        p_sal = doc_nb.add_paragraph()
                        p_sal.paragraph_format.space_after = Pt(4)
                        _nb_run(p_sal, "महोदय,", size=11.5)
            
                        if len(order_items) == 1:
                            intro_txt = (
                                "उपरोक्त सम्बन्धमा यस कार्यालयबाट स्वीकृत तपसिल बमोजिमको भ्रमण आदेशमा उल्लेखित उद्देश्यबमोजिम "
                                "मैले तोकिएको भ्रमण स्थानमा खटी तोकिएको कार्य  सम्पन्न गरी सो को नियमानुसारको "
                                "भ्रमण प्रतिवेदन, म.ले.प.फा.नं. २२४ बमोजिमको भ्रमण खर्च बिल तथा आवश्यक बिल/भरपाई यसै निवेदन साथ संलग्न "
                                f"राखी पेश गरेको छु। उक्त खुद भुक्तानी पाउने जम्मा रकम रु. {tot_nep}/– नियमानुसार मेरो बैंक खातामा "
                                "भुक्तानी गरी दिनुहुन अनुरोध गर्दछु।"
                            )
                            att_txt = (
                                "संलग्न कागजातहरू:\n"
                                "१. स्वीकृत भ्रमण आदेश\n"
                                "२. भ्रमण प्रतिवेदन\n"
                                "३. भ्रमण खर्च बिल "
                            )
                        else:
                            intro_txt = (
                                "उपरोक्त सम्बन्धमा यस कार्यालयबाट स्वीकृत तपसिल बमोजिमका भ्रमण आदेशहरूमा उल्लेखित उद्देश्यबमोजिम "
                                "म निवेदकले तोकिएको भ्रमण स्थानमा खटी तोकिएको कार्य सन्तोषजनक रूपमा सम्पन्न गरी सो को नियमानुसारको "
                                "भ्रमण प्रतिवेदनहरू, म.ले.प.फा.नं. २२४ बमोजिमको भ्रमण खर्च बिलहरू तथा आवश्यक बिल/भरपाईहरू यसै निवेदन साथ संलग्न "
                                f"राखी पेश गरेको छु। अतः तपसिल बमोजिमको खुद भुक्तानी पाउने जम्मा रकम रु. {tot_nep}/– नियमानुसार मेरो बैंक खातामा "
                                "भुक्तानी उपलब्ध गराई दिनुहुन अनुरोध गर्दछु।"
                            )
                            att_txt = (
                                "संलग्न कागजातहरू:\n"
                                "१. स्वीकृत भ्रमण आदेशहरू\n"
                                "२. भ्रमण प्रतिवेदनहरू\n"
                                "३. भ्रमण खर्च बिल (म.ले.प.फा.नं. २२४) तथा रसिद/बिलहरू"
                            )
            
                        p_body = doc_nb.add_paragraph()
                        p_body.alignment = WD_ALIGN_PARAGRAPH.JUSTIFY
                        p_body.paragraph_format.line_spacing = 1.35
                        p_body.paragraph_format.space_after = Pt(8)
                        _nb_run(p_body, intro_txt, size=11.5)
            
                        p_tap = doc_nb.add_paragraph()
                        p_tap.alignment = WD_ALIGN_PARAGRAPH.CENTER
                        p_tap.paragraph_format.space_after = Pt(4)
                        _nb_run(p_tap, "तपसिल", size=11.5, bold=True)
            
                        tbl_nb = doc_nb.add_table(rows=len(order_items) + 2, cols=6)
                        tbl_nb.style = "Table Grid"
                        hdrs = ["क्र.सं.", "आदेश सि.नं.", "आदेश मिति", "भ्रमण स्थान र उद्देश्य", "भ्रमण अवधि", "भुक्तानी रकम रु."]
                        for ci, h in enumerate(hdrs):
                            _nb_cell(tbl_nb.cell(0, ci), h, size=10, bold=True, align=WD_ALIGN_PARAGRAPH.CENTER)
            
                        for ri, it in enumerate(order_items, start=1):
                            _nb_cell(tbl_nb.cell(ri, 0), it["idx"], size=10, bold=False, align=WD_ALIGN_PARAGRAPH.CENTER)
                            _nb_cell(tbl_nb.cell(ri, 1), it["sn"], size=10, bold=False, align=WD_ALIGN_PARAGRAPH.CENTER)
                            _nb_cell(tbl_nb.cell(ri, 2), it["ord_dt"], size=10, bold=False, align=WD_ALIGN_PARAGRAPH.CENTER)
                            _nb_cell(tbl_nb.cell(ri, 3), f"{it['place']} - {it['purpose']}" if it['purpose'] else it['place'], size=10, bold=False, align=WD_ALIGN_PARAGRAPH.LEFT)
            
                            _nb_cell(tbl_nb.cell(ri, 4), it["period"], size=10, bold=False, align=WD_ALIGN_PARAGRAPH.CENTER)
                            _nb_cell(tbl_nb.cell(ri, 5), to_nepali(it["amt"]), size=10, bold=False, align=WD_ALIGN_PARAGRAPH.RIGHT)
            
                        tot_row = len(order_items) + 1
                        tbl_nb.cell(tot_row, 0).merge(tbl_nb.cell(tot_row, 4))
                        _nb_cell(tbl_nb.cell(tot_row, 0), "कुल जम्मा भुक्तानी पाउने रकम रु.", size=10.5, bold=True, align=WD_ALIGN_PARAGRAPH.RIGHT)
                        _nb_cell(tbl_nb.cell(tot_row, 5), tot_nep, size=10.5, bold=True, align=WD_ALIGN_PARAGRAPH.RIGHT)
            
                        p_att = doc_nb.add_paragraph()
                        p_att.paragraph_format.space_before = Pt(10)
                        p_att.paragraph_format.space_after = Pt(18)
                        _nb_run(p_att, att_txt, size=11)
            
                        p_sig = doc_nb.add_paragraph()
                        p_sig.alignment = WD_ALIGN_PARAGRAPH.RIGHT
                        _nb_run(
                            p_sig,
                            "निवेदक\n"
                            f"नाम: {sel_app_emp}\n"
                            f"पद: {emp_post_txt}\n"
                            "तथ्याङ्क समन्वय कार्यालय, सुर्खेत",
            
                            size=11.5
                        )
            
                        nb_bio = io.BytesIO()
                        doc_nb.save(nb_bio)
                        nb_bio.seek(0)
            
                        st.download_button(
                            label="⬇️ भ्रमण भत्ता भुक्तानी निवेदन (Word) डाउनलोड गर्नुहोस्",
                            data=nb_bio,
                            file_name=f"Bhraman_Bhuktani_Nibedan_{sel_app_emp}.docx",
                            mime="application/vnd.openxmlformats-officedocument.wordprocessingml.document",
                            key="dl_multi_nibedan"
                        )
# ==================== VEHICLE LOGBOOK MODULE ====================
st.divider()
st.subheader("🚗 लगबुक (Vehicle Logbook)")


try:
    sh_obj = records_ws.spreadsheet
    try:
        log_ws = sh_obj.worksheet("Logbook")
    except Exception:
        log_ws = sh_obj.add_worksheet(title="Logbook", rows=500, cols=12)
        log_ws.append_row(["क्र.सं.", "मिति", "सवारी नं.", "प्रस्थान स्थान", "गन्तव्य स्थान", "प्रयोजन", "सुरु कि.मि.", "अन्तिम कि.मि.", "जम्मा कि.मि.", "इन्धन (लि.)", "प्रयोगकर्ता", "चालक"])

    with st.expander("➕ नयाँ सवारी लगबुक विवरण दर्ता गर्नुहोस्", expanded=False):
        lc1, lc2, lc3 = st.columns(3)
        l_date = lc1.text_input("मिति", placeholder="जस्तै: २०८३/०९/१०", key="lb_dt")
        l_veh = lc2.text_input("सवारी नं.", value="६१३१", key="lb_veh")
        l_driver = lc3.text_input("चालकको नाम", value="नवराज रेग्मी", key="lb_drv")

        lc4, lc5, lc6 = st.columns(3)
        l_from = lc4.text_input("प्रस्थान स्थान", value="कार्यालय (सुर्खेत)", key="lb_from")
        l_to = lc5.text_input("गन्तव्य स्थान", placeholder="जस्तै: गुर्भाकोट", key="lb_to")
        l_purp = lc6.text_input("प्रयोजन", placeholder="भ्रमण / कार्यालयीय काम", key="lb_purp")

        lc7, lc8, lc9 = st.columns(3)
        l_start_km = lc7.number_input("सुरु कि.मि.", min_value=0.0, step=1.0, key="lb_skm")
        l_end_km = lc8.number_input("अन्तिम कि.मि.", min_value=0.0, step=1.0, key="lb_ekm")
        l_fuel = lc9.number_input("इन्धन हालिएको (लिटर)", min_value=0.0, step=0.5, key="lb_fuel")

        lb_all_recs = records_ws.get_all_records()
        lb_emp_opts = sorted(list({f"{str(r.get('नाम', r.get('कर्मचारीको नाम', ''))).strip()} ({str(r.get('पद', '')).strip()})" for r in lb_all_recs if str(r.get('नाम', r.get('कर्मचारीको नाम', ''))).strip()}))
        lb_emp_opts.append("अन्य (हातैले लेख्ने)")
        l_user_sel = st.selectbox("सवारी प्रयोग गर्ने पदाधिकारी/कर्मचारी छान्नुहोस्", lb_emp_opts, key="lb_user_sel")
        l_user = st.text_input("अन्य प्रयोगकर्ताको नाम र पद लेख्नुहोस्", key="lb_user_other") if l_user_sel == "अन्य (हातैले लेख्ने)" else l_user_sel

        tot_km = max(0.0, l_end_km - l_start_km)
        st.caption(f"📏 जम्मा चलेको दूरी: **{to_nepali(f'{tot_km:.1f}')} कि.मि.**")

        if st.button("✅ लगबुक विवरण सेभ गर्नुहोस्", key="btn_save_lb"):
            if not l_date.strip() or not l_to.strip():
                st.warning("⚠️ कृपया मिति र गन्तव्य स्थान अवश्य भर्नुहोस्।")
            else:
                ex_logs = _read_ws_records(log_ws, "log_ws")

                next_lb_sn = len(ex_logs) + 1
                log_ws.append_row([
                    to_nepali(str(next_lb_sn)),
                    to_nepali(l_date.strip()),
                    to_nepali(l_veh.strip()),
                    l_from.strip(),
                    l_to.strip(),
                    l_purp.strip(),
                    to_nepali(f"{l_start_km:.1f}"),
                    to_nepali(f"{l_end_km:.1f}"),
                    to_nepali(f"{tot_km:.1f}"),
                    to_nepali(f"{l_fuel:.1f}") if l_fuel > 0 else "-",
                    l_user.strip(),
                    l_driver.strip()
                ])
                st.success(f"✅ सवारी लगबुक क्र.सं. {to_nepali(str(next_lb_sn))} सफलतापूर्वक सेभ भयो!")
                st.rerun()

    log_records = _read_ws_records(log_ws, "log_ws")

    if log_records:
        log_df = pd.DataFrame(log_records)
        st.dataframe(log_df, use_container_width=True, hide_index=True)
        st.download_button("लगबुक विवरण डाउनलोड गर्नुहोस् (.csv)", log_df.to_csv(index=False).encode("utf-8-sig"), "vehicle_logbook.csv", "text/csv", key="dl_logbook_csv")


        doc_lb = Document()
        for s in doc_lb.sections:
            s.orientation = WD_ORIENT.LANDSCAPE
            s.page_width, s.page_height = Inches(11.69), Inches(8.27)
            s.top_margin, s.bottom_margin = Inches(0.35), Inches(0.35)
            s.left_margin, s.right_margin = Inches(0.35), Inches(0.35)

        _add_letterhead(doc_lb, is_landscape=True)
        pl_t = doc_lb.add_paragraph()
        pl_t.alignment = WD_ALIGN_PARAGRAPH.CENTER
        _set_font(pl_t.add_run(f"सवारी साधन लगबुक विवरण (सवारी नं.: {to_nepali(str(log_df.iloc[-1].get('सवारी नं.', '६१३१')))})"), 13, True)

        lb_cols = ["क्र.सं.", "मिति", "प्रस्थान स्थान", "गन्तव्य स्थान", "प्रयोजन", "सुरु कि.मि.", "अन्तिम कि.मि.", "जम्मा कि.मि.", "इन्धन (लि.)", "प्रयोगकर्ता", "चालक"]
        lb_avail = [c for c in lb_cols if c in log_df.columns]
        t_lb = doc_lb.add_table(rows=len(log_df) + 1, cols=len(lb_avail))
        t_lb.style = "Table Grid"
        for ci, cname in enumerate(lb_avail):
            _cell_txt(t_lb.cell(0, ci), cname, 9, True, WD_ALIGN_PARAGRAPH.CENTER)
        for ri, (_, rdata) in enumerate(log_df.iterrows(), start=1):
            for ci, cname in enumerate(lb_avail):
                _cell_txt(t_lb.cell(ri, ci), to_nepali(str(rdata.get(cname, ""))), 9, False, WD_ALIGN_PARAGRAPH.CENTER)

        lb_bio = io.BytesIO()
        doc_lb.save(lb_bio)
        lb_bio.seek(0)

        st.download_button(
            label="⬇️ सवारी लगबुक विवरण (Word) डाउनलोड गर्नुहोस्",
            data=lb_bio,
            file_name="Sawari_Logbook.docx",
            mime="application/vnd.openxmlformats-officedocument.wordprocessingml.document",
            key="dl_logbook_word"
        )
except Exception as e_lb:
    st.info(f"सवारी लगबुक लोड हुन सकेन: {e_lb}")

# ==================== DEVELOPER CREDIT FOOTER ====================
st.divider()
st.markdown(
    """
    <div style="text-align: center; color: #555555; font-size: 13px; padding: 8px 0;">
        <b>Developed by:</b> SA Janak Bohara — तथ्याङ्क समन्वय कार्यालय, सुर्खेत<br>
        <span style="font-size: 11px; color: #888888;">कार्यालयको आन्तरिक प्रशासनिक तथा लेखा प्रयोजनका लागि निर्मित डिजिटल प्रणाली</span>
    </div>
    """,
    unsafe_allow_html=True
)
with st.expander("🔒 एडमिन SQL ब्याकअप (डाउनलोड गर्न पासवर्ड आवश्यक)"):
    sql_pin = st.text_input("SQL ब्याकअप पासवर्ड हान्नुहोस्:", type="password", key="sql_backup_pin")
    if sql_pin == "2070":
        if st.button("🔄 SQL ब्याकअप (.sql) तयार पार्नुहोस्"):
            try:
                sync_df_to_sql(records_df, "bhraman_records")
                sync_df_to_sql(emp_df, "bhraman_employees")
            except Exception:
                pass
            st.download_button(
                "📥 अनलाइन SQL ब्याकअप (.sql फाइल) डाउनलोड गर्नुहोस्",
                data=generate_sql_dump(),
                file_name="bhraman_online_backup.sql",
                mime="application/sql"
            )
    elif sql_pin:
        st.error("❌ पासवर्ड मिलेन।")
