import os
import streamlit as st
import gspread
from oauth2client.service_account import ServiceAccountCredentials
import pandas as pd
from docxtpl import DocxTemplate
import io
import nepali_datetime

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

# Google Sheets Connection

@st.cache_resource
def get_google_sheet():
    if os.path.exists("credentials.json"):
        client = gspread.service_account(filename="credentials.json")
    else:
        creds_dict = dict(st.secrets["gcp_service_account"])
        client = gspread.service_account_from_dict(creds_dict)
    return client.open("Bhraman_Aadesh_Record")


def generate_word_doc(context):
    doc = DocxTemplate("template.docx")
    doc.render(context)
    bio = io.BytesIO()
    doc.save(bio)
    return bio.getvalue()

@st.cache_data(ttl=120)
def load_sheet_data():
    sh = get_google_sheet()
    rec_data = sh.worksheet("Records").get_all_records()
    emp_data = sh.worksheet("Employees").get_all_records()
    try:
        p_df = pd.DataFrame(sh.worksheet("Programs").get_all_records())
        p_list = p_df["कार्यक्रम"].tolist()
    except Exception:
        p_list = ["नेपाल श्रम शक्ति सर्वेक्षण", "स्थानीय तह प्रोफाइल निर्माण", "प्रशासनिक तथा नियमित कार्य", "अन्य"]
    return pd.DataFrame(rec_data), pd.DataFrame(emp_data), p_list

try:
    sheet = get_google_sheet()
    records_ws = sheet.worksheet("Records")
    emp_ws = sheet.worksheet("Employees")
    records_df, emp_df, program_list = load_sheet_data()
except Exception as e:
    st.error(f"Google Sheet जडान हुन सकेन। विवरण: {e}")
    st.stop()


st.title("तथ्याङ्क समन्वय कार्यालय, सुर्खेत")
st.subheader("अनलाइन अन्तरदेशीय भ्रमण आदेश प्रणाली (म.ले.प. फा.नं. ४०१)")

tab1, tab2, tab3, tab4 = st.tabs(["📝 नयाँ भ्रमण आदेश", "📁 पुराना अभिलेख", "📄 भ्रमण प्रतिवेदन", "🧾 भ्रमण खर्च बिल (४०२)"])


# ================= TAB 1: NEW TRAVEL ORDER =================
with tab1:
    with st.form("travel_order_form"):
        st.markdown("#### १. आदेश मिति, कर्मचारी र कार्यक्रम")
        _td = get_nepali_today()
        _yrs = [2082, 2083, 2084, 2085]
        col1, col2, col3 = st.columns(3)
        with col1:
            o_year = to_nepali(st.selectbox("आदेश साल", _yrs, index=_yrs.index(_td.year) if _td.year in _yrs else 1, format_func=to_nepali, key="oy"))
        with col2:
            o_month = to_nepali(st.selectbox("आदेश महिना", list(NEPALI_MONTHS.keys()), index=_td.month - 1, format_func=lambda x: NEPALI_MONTHS[x], key="om"))
        with col3:
            o_day = to_nepali(st.selectbox("आदेश गते", list(range(1, 33)), index=_td.day - 1, format_func=to_nepali, key="od"))


        col_e, col_pr = st.columns(2)
        with col_e:
            emp_name = st.selectbox("भ्रमण गर्ने कर्मचारीको नाम", emp_df["नाम"].tolist())
        with col_pr:
            program_name = st.selectbox("कुन कार्यक्रम अन्तर्गत हो?", program_list)
        
        col_p1, col_p2 = st.columns(2)
        with col_p1:
            place = st.text_input("५. भ्रमण गर्ने स्थान (नपा/गापा र जिल्ला)")
        with col_p2:
            purpose = st.text_input("६. भ्रमण गर्ने उद्देश्य")

        st.markdown("#### २. भ्रमण अवधि")
        c1, c2, c3, c4, c5, c6 = st.columns(6)
        with c1:
            s_year = to_nepali(st.selectbox("देखि साल", _yrs, index=_yrs.index(_td.year) if _td.year in _yrs else 1, format_func=to_nepali, key="sy"))
        with c2:
            s_month = to_nepali(st.selectbox("देखि महिना", list(NEPALI_MONTHS.keys()), index=_td.month - 1, format_func=lambda x: NEPALI_MONTHS[x], key="sm"))
        with c3:
            s_day = to_nepali(st.selectbox("देखि गते", list(range(1, 33)), index=_td.day - 1, format_func=to_nepali, key="sd"))
        with c4:
            e_year = to_nepali(st.selectbox("सम्म साल", _yrs, index=_yrs.index(_td.year) if _td.year in _yrs else 1, format_func=to_nepali, key="ey"))
        with c5:
            e_month = to_nepali(st.selectbox("सम्म महिना", list(NEPALI_MONTHS.keys()), index=_td.month - 1, format_func=lambda x: NEPALI_MONTHS[x], key="em"))
        with c6:
            e_day = to_nepali(st.selectbox("सम्म गते", list(range(1, 33)), index=_td.day - 1, format_func=to_nepali, key="ed"))


        st.markdown("#### ३. साधन, पेश्की र अन्य विवरण")
        col_v, col_a, col_k = st.columns(3)
        with col_v:
            vehicle = st.selectbox("८. भ्रमण गर्ने साधन", ["सरकारी", "सार्वजनिक", "भाडाको"])
        with col_a:
            advance = st.text_input("९. माग गरिएको पेश्की रकम (रु.)", "0")
        with col_k:
            k_code = st.text_input("क्रियाकलाप कोड (यदि छ भने)", "")

        col_other, col_rem = st.columns(2)
        with col_other:
            other_details = st.text_input("१०. भ्रमण सम्बन्धी अन्य आवश्यक विवरण", "")
        with col_rem:
            remarks = st.text_input("कैफियत (आवश्यक भएमा)", "")

        submitted = st.form_submit_button("✅ दर्ता गर्नुहोस् र भ्रमण आदेश तयार पार्नुहोस्")

    if submitted:
        if not place or not purpose:
            st.warning("कृपया 'भ्रमण गर्ने स्थान' र 'भ्रमण गर्ने उद्देश्य' अनिवार्य भर्नुहोस्।")
        else:
            emp_row = emp_df[emp_df["नाम"] == emp_name].iloc[0]
            emp_id = str(emp_row["संकेत नं."])
            emp_post = str(emp_row["पद"])

            if not k_code and not prog_df.empty and "कृ.कोड" in prog_df.columns:
                matched_prog = prog_df[prog_df["कार्यक्रम"] == program_name]
                if not matched_prog.empty:
                    k_code = str(matched_prog.iloc[0]["कृ.कोड"])

            all_records = records_ws.get_all_records()
            next_sn = int(all_records[-1]["क्र.सं."]) + 1 if len(all_records) > 0 else 1

            new_row = [
                next_sn, o_year, o_month, o_day, emp_id, emp_name, emp_post,
                place, purpose, s_year, s_month, s_day, e_year, e_month, e_day,
                vehicle, advance, other_details, k_code, program_name,
                "", "", "", remarks
            ]
            records_ws.append_row(new_row)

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

# ================= TAB 2: VIEW & RE-DOWNLOAD PAST RECORDS =================
with tab2:
    st.markdown("### दर्ता भइसकेका भ्रमण आदेशहरू")
    records_data = records_ws.get_all_records()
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

        st.dataframe(filtered_df.iloc[::-1], use_container_width=True, hide_index=True)

        st.markdown("---")
        st.markdown("#### पुरानो भ्रमण आदेश पुनः प्रिन्ट / डाउनलोड गर्नुहोस्")
        selected_sn = st.selectbox("भ्रमण आदेश क्र.सं. छान्नुहोस्", filtered_df["क्र.सं."].tolist()[::-1])
        
        if st.button("पुरानो आदेशको Word फाइल तयार पार्नुहोस्"):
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

def _add_letterhead(doc, is_landscape=False, form_right_text=""):
    tbl = doc.add_table(rows=1, cols=3)
    tbl.alignment = WD_TABLE_ALIGNMENT.CENTER
    tbl.autofit = False

    if is_landscape:
        w_left, w_mid, w_right = Inches(1.3), Inches(8.1), Inches(1.49)
        logo_w, title_sz = Inches(0.85), 14.5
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
    p0.paragraph_format.space_after = Pt(2)
    if os.path.exists("logo.png"):
        p0.add_run().add_picture("logo.png", width=logo_w)

    c1 = tbl.cell(0, 1)
    c1.width = w_mid
    c1.vertical_alignment = WD_ALIGN_VERTICAL.CENTER
    p1 = c1.paragraphs[0]
    p1.alignment = WD_ALIGN_PARAGRAPH.CENTER
    p1.paragraph_format.space_before = Pt(0)
    p1.paragraph_format.space_after = Pt(2)
    p1.paragraph_format.line_spacing = 1.05
    _set_font(p1.add_run("नेपाल सरकार\n"), 9.5, True, NEP_RED)
    _set_font(p1.add_run("प्रधानमन्त्री तथा मन्त्रिपरिषद्को कार्यालय\n"), 9.5, True, NEP_RED)
    _set_font(p1.add_run("राष्ट्रिय तथ्याङ्क कार्यालय\n"), 10, True, NEP_RED)
    _set_font(p1.add_run("तथ्याङ्क समन्वय कार्यालय, सुर्खेत\n"), title_sz, True, NEP_RED)
    _set_font(p1.add_run("कार्यालय कोड नं.: ३०१०८६८०२"), 9.5, True, NEP_RED)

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

def ensure_report_template():
    doc_r = Document()
    for s in doc_r.sections:
        s.top_margin, s.bottom_margin = Inches(0.5), Inches(0.5)
        s.left_margin, s.right_margin = Inches(0.65), Inches(0.65)

    _add_letterhead(doc_r, is_landscape=False)

    p_title = doc_r.add_paragraph()
    p_title.alignment = WD_ALIGN_PARAGRAPH.CENTER
    p_title.paragraph_format.space_before = Pt(6)
    p_title.paragraph_format.space_after = Pt(6)
    r_ttl = p_title.add_run("भ्रमण प्रतिवेदन")
    r_ttl.underline = True
    _set_font(r_ttl, 13.5, True)

    # अगाडिको भाग: बोर्डर बिना सिधै तस्बिरको नमुना जस्तै
    t1 = doc_r.add_table(rows=4, cols=1)
    t1.autofit = False
    t1.columns[0].width = Inches(7.2)
    _hide_all_borders(t1)

    front_lines = [
        "भ्रमण आदेश नं.: {{sn}}          (आदेश मिति: {{order_date}})",
        "भ्रमण टोली प्रमुख: {{name}}          पद: {{post}}",
        "भ्रमण अवधि: {{start_date}}     देखी     {{end_date}} सम्म ({{days}} दिन)",
        "भ्रमण स्थान: {{place}}"
    ]
    for i, line_txt in enumerate(front_lines):
        _cell_txt(t1.cell(i, 0), line_txt, 10.5)

    p_gap = doc_r.add_paragraph()
    p_gap.paragraph_format.space_before = Pt(2)
    p_gap.paragraph_format.space_after = Pt(2)

    t2 = doc_r.add_table(rows=10, cols=1)
    t2.style = "Table Grid"
    for idx, (ttl, tg) in enumerate([
        ("१. भ्रमणको उद्देश्य:", "{{purpose}}"),
        ("२. सम्पादित मुख्य मुख्य काम:", "{{main_work}}"),
        ("३. सिकाइ तथा उपलब्धि:", "{{achievements}}"),
        ("४. सारांश तथा सुझावहरू:", "{{suggestions}}"),
        ("५. भ्रमण पुष्टि गर्ने संलग्न कागजातको विवरण:", "{{attachments}}")
    ]):
        _cell_txt(t2.cell(idx * 2, 0), ttl, 10.5, True)
        _cell_txt(t2.cell(idx * 2 + 1, 0), f"{tg}\n", 10)

    ps = doc_r.add_paragraph()
    ps.paragraph_format.space_before = Pt(24)
    _set_font(ps.add_run("..........................................\nभ्रमणमा जाने कर्मचारी\nनाम: {{name}}\nपद: {{post}}\nमिति: {{rep_date}}"), 10.5)
    doc_r.save("report_template.docx")


def build_dynamic_bill_docx(info_ctx, rows_list, totals_ctx):
    doc_b = Document()
    for s in doc_b.sections:
        s.orientation = WD_ORIENT.LANDSCAPE
        s.page_width, s.page_height = Inches(11.69), Inches(8.27)
        s.top_margin, s.bottom_margin = Inches(0.3), Inches(0.3)
        s.left_margin, s.right_margin = Inches(0.4), Inches(0.4)

    _add_letterhead(doc_b, is_landscape=True, form_right_text="म.ले.प.फारम नं: २२४\nसाबिकको फारम नं: ४")

    p_bttl = doc_b.add_paragraph()
    p_bttl.alignment = WD_ALIGN_PARAGRAPH.CENTER
    p_bttl.paragraph_format.space_before = Pt(3)
    p_bttl.paragraph_format.space_after = Pt(2)
    r_bt = p_bttl.add_run("भ्रमण खर्च बिल")
    r_bt.underline = True
    _set_font(r_bt, 12.5, True)

    # माथिल्लो परिचय भाग (बोर्डर बिना)
    ti = doc_b.add_table(rows=5, cols=3)
    ti.autofit = False
    ti.columns[0].width = Inches(3.8)
    ti.columns[1].width = Inches(4.5)
    ti.columns[2].width = Inches(2.59)
    _hide_all_borders(ti)
    info_data = [
        (f"नाम: {info_ctx['name']}", "", ""),
        (f"पद: {info_ctx['post']}", f"नत्थी रसिद बिल आदिको संख्या: {info_ctx['receipt_count']}", f"भ्रमण आदेश सि नं. {info_ctx['sn']} सँग सम्बन्धित"),
        (f"कर्मचारी संकेत नं.: {info_ctx['emp_id']}", f"भ्रमणको उद्देश्य: {info_ctx['purpose']}", f"भ्रमण प्रतिवेदन दर्ता नं.: {info_ctx['rep_reg_no']}"),
        ("कार्यालय: तथ्याङ्क समन्वय कार्यालय, सुर्खेत।", f"कार्यक्रम: {info_ctx['program']}", ""),
        (f"कर्मचारीको स्थायी ठेगाना: {info_ctx['perm_address']}", "", "")
    ]
    for i, (c0, c1, c2) in enumerate(info_data):
        _cell_txt(ti.cell(i, 0), c0, 9)
        _cell_txt(ti.cell(i, 1), c1, 9)
        _cell_txt(ti.cell(i, 2), c2, 9)

    p_sp = doc_b.add_paragraph()
    p_sp.paragraph_format.space_before = Pt(1)
    p_sp.paragraph_format.space_after = Pt(1)

    # बीचको मुख्य यात्रा तालिका (बोर्डर सहित)
    total_tbl_rows = 3 + len(rows_list) + 1
    tm = doc_b.add_table(rows=total_tbl_rows, cols=13)
    tm.style = "Table Grid"
    tm.cell(0, 0).merge(tm.cell(0, 1))
    _cell_txt(tm.cell(0, 0), "देखि", 8.5, True, WD_ALIGN_PARAGRAPH.CENTER)
    tm.cell(0, 2).merge(tm.cell(0, 3))
    _cell_txt(tm.cell(0, 2), "सम्म", 8.5, True, WD_ALIGN_PARAGRAPH.CENTER)
    _cell_txt(tm.cell(0, 4), "भ्रमण", 8.5, True, WD_ALIGN_PARAGRAPH.CENTER)
    _cell_txt(tm.cell(0, 5), "भ्रमण", 8.5, True, WD_ALIGN_PARAGRAPH.CENTER)
    tm.cell(0, 6).merge(tm.cell(0, 8))
    _cell_txt(tm.cell(0, 6), "दैनिक भत्ता", 8.5, True, WD_ALIGN_PARAGRAPH.CENTER)
    tm.cell(0, 9).merge(tm.cell(0, 10))
    _cell_txt(tm.cell(0, 9), "फुटकर खर्च", 8.5, True, WD_ALIGN_PARAGRAPH.CENTER)
    _cell_txt(tm.cell(0, 11), "कुल जम्मा", 8.5, True, WD_ALIGN_PARAGRAPH.CENTER)
    _cell_txt(tm.cell(0, 12), "कैफियत", 8.5, True, WD_ALIGN_PARAGRAPH.CENTER)

    sub_hdrs = ["स्थान", "मिति", "स्थान", "मिति", "साधन", "खर्च", "दिन", "दर", "जम्मा", "विवरण", "जम्मा", "", ""]
    for c, h in enumerate(sub_hdrs):
        _cell_txt(tm.cell(1, c), h, 8, True, WD_ALIGN_PARAGRAPH.CENTER)
    for c in range(13):
        _cell_txt(tm.cell(2, c), to_nepali(c + 1), 8, True, WD_ALIGN_PARAGRAPH.CENTER)

    for idx, r in enumerate(rows_list):
        r_idx = 3 + idx
        if r.get("is_stay"):
            cm = tm.cell(r_idx, 0).merge(tm.cell(r_idx, 4))
            _cell_txt(cm, r["note"], 8.5)
            vals = [(5, r["fare"]), (6, r["days"]), (7, r["rate"]), (8, r["da_tot"]), (9, r["misc_desc"]), (10, r["misc_amt"]), (11, r["row_tot"]), (12, "")]
            for c, val in vals:
                _cell_txt(tm.cell(r_idx, c), val, 8.5, False, WD_ALIGN_PARAGRAPH.CENTER)
        else:
            vals = [r["from"], r["from_dt"], r["to"], r["to_dt"], r["mode"], r["fare"], r["days"], r["rate"], r["da_tot"], r["misc_desc"], r["misc_amt"], r["row_tot"], ""]
            for c, val in enumerate(vals):
                _cell_txt(tm.cell(r_idx, c), val, 8.5, False, WD_ALIGN_PARAGRAPH.CENTER)

    last_r = total_tbl_rows - 1
    ct = tm.cell(last_r, 0).merge(tm.cell(last_r, 4))
    _cell_txt(ct, "जम्मा", 8.5, True, WD_ALIGN_PARAGRAPH.RIGHT)
    for c, val in [(5, totals_ctx["tot_fare"]), (6, ""), (7, ""), (8, totals_ctx["tot_da"]), (9, ""), (10, totals_ctx["tot_misc"]), (11, totals_ctx["grand_total"]), (12, "")]:
        _cell_txt(tm.cell(last_r, c), val, 8.5, True, WD_ALIGN_PARAGRAPH.CENTER)

    p_sp2 = doc_b.add_paragraph()
    p_sp2.paragraph_format.space_before = Pt(2)
    p_sp2.paragraph_format.space_after = Pt(1)

    # तल्लो सारांश र सहीछाप भाग (बोर्डर बिना, ५ र ६ अलग-अलग लाइनमा)
    tb = doc_b.add_table(rows=6, cols=4)
    tb.autofit = False
    tb.columns[0].width = Inches(2.6)
    tb.columns[1].width = Inches(1.2)
    tb.columns[2].width = Inches(4.2)
    tb.columns[3].width = Inches(2.89)
    _hide_all_borders(tb)
    bot_rows = [
        ("१. भ्रमण खर्च (महल ६ को जम्मा रु.)", totals_ctx["tot_fare"], f"भ्रमण आदेश नं. {info_ctx['sn']}     मिति: {info_ctx['order_date']}", "स्वीकृत रकम रु.: ...................."),
        ("२. दैनिक भत्ता (महल ९ को जम्मा रु.)", totals_ctx["tot_da"], "पेश भएको व्यहोरा ठीक छ झुट्टा ठहरे प्रचलित कानुन बमोजिम सहने छु बुझाउने छु", ""),
        ("३. फुटकर खर्च (महल ११ को जम्मा रु.)", totals_ctx["tot_misc"], "", ""),
        ("४. कुल जम्मा (महल १२ को जम्मा रु.)", totals_ctx["grand_total"], "", ""),
        ("५. भ्रमण पेश्की रु.", totals_ctx["advance"], f"भ्रमण गर्ने कर्मचारीको दस्तखत:\nमिति: {info_ctx['bill_date']}", "जाँच गर्ने अधिकारीको दस्तखत:\nमिति:"),
        ("६. खुद भुक्तानी पाउने रकम रु.", totals_ctx["net_payable"], "", "स्वीकृत गर्ने अधिकारीको दस्तखत:\nमिति:")
    ]
    for i, rv in enumerate(bot_rows):
        for j, val in enumerate(rv):
            _cell_txt(tb.cell(i, j), val, 8.5, (j == 1))

    bio = io.BytesIO()
    doc_b.save(bio)
    bio.seek(0)
    return bio

ensure_report_template()
records_df = pd.DataFrame(records_ws.get_all_records())
emp_df = pd.DataFrame(emp_ws.get_all_records())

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
        rep_prog = _get_col_val(r_row, ["कार्यक्रम"])
        rep_days = to_nepali(_get_col_val(r_row, ["ज.दिन", "दिन"]))
        rep_ord_dt = to_nepali(f"{_get_col_val(r_row, ['आदेश साल'])}/{_get_col_val(r_row, ['आदेश महिना'])}/{_get_col_val(r_row, ['आदेश गते'])}")
        rep_st_dt = to_nepali(f"{_get_col_val(r_row, ['देखि साल'])}/{_get_col_val(r_row, ['देखि महिना'])}/{_get_col_val(r_row, ['देखि गते'])}")
        rep_en_dt = to_nepali(f"{_get_col_val(r_row, ['सम्म साल'])}/{_get_col_val(r_row, ['सम्म महिना'])}/{_get_col_val(r_row, ['सम्म गते'])}")

        st.info(f"👤 **{rep_name}** ({rep_post}) | स्थान: **{rep_place}** | अवधि: **{rep_st_dt} देखि {rep_en_dt}** ({rep_days} दिन)")
        rep_date_in = st.text_input("प्रतिवेदन पेश गरेको मिति", value=rep_en_dt, key=f"rep_dt_{sel_sn_rep}")
        rep_purpose_in = st.text_area("१. भ्रमणको उद्देश्य", value=rep_purp, height=70, key=f"rep_p_{sel_sn_rep}")
        rep_work_in = st.text_area("२. सम्पादित मुख्य मुख्य काम (बुँदागत रूपमा लेख्नुहोस्)", height=120, key=f"rep_w_{sel_sn_rep}")
        rep_ach_in = st.text_area("३. सिकाइ तथा उपलब्धि", height=90, key=f"rep_a_{sel_sn_rep}")
        rep_sug_in = st.text_area("४. सारांश तथा सुझावहरू", height=90, key=f"rep_s_{sel_sn_rep}")
        rep_att_in = st.text_input("५. भ्रमण पुष्टि गर्ने संलग्न कागजातको विवरण", value="भ्रमण आदेश, हाजिरी प्रमाणित पत्र तथा टिकट/बिलहरू", key=f"rep_att_{sel_sn_rep}")

        if st.button("📥 भ्रमण प्रतिवेदन (Word) तयार गर्नुहोस्", type="primary", key="btn_rep"):
            rep_ctx = {
                "sn": to_nepali(sel_sn_rep), "order_date": rep_ord_dt,
                "name": rep_name, "post": rep_post,
                "start_date": rep_st_dt, "end_date": rep_en_dt, "days": rep_days,
                "place": rep_place, "program": rep_prog, "rep_date": to_nepali(rep_date_in),
                "purpose": rep_purpose_in, "main_work": rep_work_in,
                "achievements": rep_ach_in, "suggestions": rep_sug_in, "attachments": rep_att_in
            }
            rdoc = DocxTemplate("report_template.docx")
            rdoc.render(rep_ctx)
            rbio = io.BytesIO()
            rdoc.save(rbio)
            rbio.seek(0)
            st.download_button(
                label=f"⬇️ भ्रमण प्रतिवेदन (आदेश नं. {to_nepali(sel_sn_rep)}) डाउनलोड गर्नुहोस्",
                data=rbio,
                file_name=f"Bhraman_Pratibedan_{sel_sn_rep}_{rep_name}.docx",
                mime="application/vnd.openxmlformats-officedocument.wordprocessingml.document"
            )

# ==================== TAB 4: TRAVEL EXPENSE BILL (224) ====================
with tab4:
    st.subheader("🧾 भ्रमण खर्च बिल (म.ले.प. फारम नं. २२४)")
    if records_df.empty:
        st.info("पहिले भ्रमण आदेश दर्ता भएको हुनुपर्छ।")
    else:
        sn_options_bill = records_df["क्र.सं."].astype(str).tolist()[::-1]
        sel_sn_bill = st.selectbox("भ्रमण आदेश नं. छान्नुहोस्", sn_options_bill, key="bill_sn")
        b_row = records_df[records_df["क्र.सं."].astype(str) == sel_sn_bill].iloc[0]

        b_name = _get_col_val(b_row, ["कर्मचारीको नाम", "नाम"])
        b_post = _get_col_val(b_row, ["पद"])
        b_emp_id = to_nepali(_get_col_val(b_row, ["संकेत"]))
        b_place = _get_col_val(b_row, ["भ्रमण गर्ने स्थान", "स्थान"])
        b_purp = _get_col_val(b_row, ["उद्देश्य", "उदेश्य"])
        b_prog = _get_col_val(b_row, ["कार्यक्रम"])
        b_ord_dt = to_nepali(f"{_get_col_val(b_row, ['आदेश साल'])}-{_get_col_val(b_row, ['आदेश महिना'])}-{_get_col_val(b_row, ['आदेश गते'])}")
        b_st_dt = to_nepali(f"{_get_col_val(b_row, ['देखि साल'])}-{_get_col_val(b_row, ['देखि महिना'])}-{_get_col_val(b_row, ['देखि गते'])}")
        b_en_dt = to_nepali(f"{_get_col_val(b_row, ['सम्म साल'])}-{_get_col_val(b_row, ['सम्म महिना'])}-{_get_col_val(b_row, ['सम्म गते'])}")
        try:
            b_adv_num = float(to_english(_get_col_val(b_row, ["पेश्की"], "0")).replace(",", "") or 0)
        except Exception:
            b_adv_num = 0.0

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
        adv_in = bc4.number_input("भ्रमण पेश्की रकम (रु.)", min_value=0.0, value=b_adv_num, step=500.0, key=f"b_adv_{sel_sn_bill}")

        trip_type = st.radio(
            "भ्रमणको चरण छान्नुहोस्:",
            ["१ गन्तव्य (त का सुर्खेत ➔ गन्तव्य ➔ त का सुर्खेत)", "२ गन्तव्य (त का सुर्खेत ➔ स्थान १ ➔ स्थान २ ➔ त का सुर्खेत)"],
            horizontal=True, key="trip_type"
        )

        def fmt_num(n):
            return to_nepali(int(n)) if n == int(n) else to_nepali(f"{n:.2f}")

        st.markdown("**चरण १: त का सुर्खेत बाट प्रस्थान**")
        g1, g2, g3, g4 = st.columns(4)
        go_from = g1.text_input("प्रस्थान स्थान", value="त का सुर्खेत", key=f"gf_{sel_sn_bill}")
        go_date = g2.text_input("प्रस्थान मिति", value=b_st_dt, key=f"gd_{sel_sn_bill}")
        go_to = g3.text_input("पहुँच स्थान (गन्तव्य १)", value=b_place, key=f"gt_{sel_sn_bill}")
        go_arr_date = g4.text_input("पहुँच मिति", value=b_st_dt, key=f"gad_{sel_sn_bill}")
        g5, g6, g7, g8 = st.columns(4)
        go_mode = g5.text_input("भ्रमण साधन", value="जिप", key=f"gm_{sel_sn_bill}")
        go_fare = g6.number_input("भ्रमण खर्च (रु.)", min_value=0.0, value=0.0, step=50.0, key=f"gfare_{sel_sn_bill}")
        go_days = g7.number_input("दैनिक भत्ता दिन", min_value=0.0, value=1.0, step=0.25, key=f"gdays_{sel_sn_bill}")
        rate_go = g8.number_input("भत्ता दर (रु.)", min_value=0.0, value=1200.0, step=100.0, key=f"rgo_{sel_sn_bill}")

        st.markdown("**कार्यक्षेत्र बसाइ विवरण:**")
        s1, s2, s3 = st.columns([2, 1, 1])
        stay_note = s1.text_input("कार्य विवरण", value=f"{go_to}मा रही कार्य गरेको", key=f"snote_{sel_sn_bill}")
        stay_days = s2.number_input("बसाइ दिन", min_value=0.0, value=0.0, step=0.5, key=f"sdays_{sel_sn_bill}")
        rate_stay = s3.number_input("बसाइ भत्ता दर (रु.)", min_value=0.0, value=rate_go, step=100.0, key=f"rstay_{sel_sn_bill}")

        mid_fare = mid_days = rate_mid = mid_stay_days = rate_mid_stay = 0.0
        mid_from = mid_date = mid_to = mid_arr_date = mid_mode = mid_stay_note = ""
        if "२ गन्तव्य" in trip_type:
            st.markdown("**चरण २: गन्तव्य १ बाट अर्को स्थान (गन्तव्य २) प्रस्थान**")
            m1, m2, m3, m4 = st.columns(4)
            mid_from = m1.text_input("प्रस्थान स्थान (गन्तव्य १)", value=go_to, key=f"mf_{sel_sn_bill}")
            mid_date = m2.text_input("प्रस्थान मिति", value=b_st_dt, key=f"md_{sel_sn_bill}")
            mid_to = m3.text_input("पहुँच स्थान (गन्तव्य २)", value="", key=f"mt_{sel_sn_bill}")
            mid_arr_date = m4.text_input("पहुँच मिति", value=b_st_dt, key=f"mad_{sel_sn_bill}")
            m5, m6, m7, m8 = st.columns(4)
            mid_mode = m5.text_input("भ्रमण साधन", value="जिप", key=f"mm_{sel_sn_bill}")
            mid_fare = m6.number_input("भ्रमण खर्च (रु.)", min_value=0.0, value=0.0, step=50.0, key=f"mfare_{sel_sn_bill}")
            mid_days = m7.number_input("दैनिक भत्ता दिन", min_value=0.0, value=1.0, step=0.25, key=f"mdays_{sel_sn_bill}")
            rate_mid = m8.number_input("भत्ता दर (रु.)", min_value=0.0, value=rate_go, step=100.0, key=f"rmid_{sel_sn_bill}")

            ms1, ms2, ms3 = st.columns([2, 1, 1])
            mid_stay_note = ms1.text_input("गन्तव्य २ बसाइ विवरण", value=f"{mid_to}मा रही कार्य गरेको", key=f"msnote_{sel_sn_bill}")
            mid_stay_days = ms2.number_input("गन्तव्य २ बसाइ दिन", min_value=0.0, value=0.0, step=0.5, key=f"msdays_{sel_sn_bill}")
            rate_mid_stay = ms3.number_input("गन्तव्य २ भत्ता दर (रु.)", min_value=0.0, value=rate_go, step=100.0, key=f"rmstay_{sel_sn_bill}")

        last_origin = mid_to if ("२ गन्तव्य" in trip_type and mid_to.strip()) else go_to
        st.markdown("**अन्तिम चरण: कार्यालय (त का सुर्खेत) फर्किएको विवरण**")
        r1, r2, r3, r4 = st.columns(4)
        ret_from = r1.text_input("फर्कने प्रस्थान स्थान", value=last_origin, key=f"rf_{sel_sn_bill}")
        ret_date = r2.text_input("फर्कने मिति", value=b_en_dt, key=f"rd_{sel_sn_bill}")
        ret_to = r3.text_input("अन्तिम पहुँच स्थान", value="त का सुर्खेत", key=f"rt_{sel_sn_bill}")
        ret_arr_date = r4.text_input("फर्किएको मिति", value=b_en_dt, key=f"rad_{sel_sn_bill}")
        r5, r6, r7, r8 = st.columns(4)
        ret_mode = r5.text_input("फर्कने साधन", value="जिप", key=f"rm_{sel_sn_bill}")
        ret_fare = r6.number_input("फर्कने यातायात खर्च (रु.)", min_value=0.0, value=0.0, step=50.0, key=f"rfare_{sel_sn_bill}")
        ret_days = r7.number_input("फर्कने दिन (०.२५)", min_value=0.0, value=0.25, step=0.25, key=f"rdays_{sel_sn_bill}")
        rate_ret = r8.number_input("फर्कने भत्ता दर (रु.)", min_value=0.0, value=rate_go, step=100.0, key=f"rret_{sel_sn_bill}")

        f1, f2, f3 = st.columns(3)
        misc_desc = f1.text_input("फुटकर खर्च विवरण (भएमा)", value="", key=f"mdesc_{sel_sn_bill}")
        misc_amt = f2.number_input("फुटकर खर्च रकम (रु.)", min_value=0.0, value=0.0, step=50.0, key=f"mamt_{sel_sn_bill}")
        bill_date_in = f3.text_input("बिल पेश गरेको मिति", value=b_en_dt, key=f"bdt_{sel_sn_bill}")

        rows_for_doc = []
        go_da = round(go_days * rate_go, 2)
        rows_for_doc.append({
            "is_stay": False, "from": go_from, "from_dt": to_nepali(go_date), "to": go_to, "to_dt": to_nepali(go_arr_date),
            "mode": go_mode, "fare": fmt_num(go_fare), "days": fmt_num(go_days), "rate": fmt_num(rate_go),
            "da_tot": fmt_num(go_da), "misc_desc": misc_desc, "misc_amt": fmt_num(misc_amt) if misc_amt > 0 else "",
            "row_tot": fmt_num(go_fare + go_da + misc_amt)
        })
        stay_da = round(stay_days * rate_stay, 2)
        if stay_days > 0:
            rows_for_doc.append({
                "is_stay": True, "note": stay_note, "fare": "०", "days": fmt_num(stay_days), "rate": fmt_num(rate_stay),
                "da_tot": fmt_num(stay_da), "misc_desc": "", "misc_amt": "", "row_tot": fmt_num(stay_da)
            })

        mid_da = round(mid_days * rate_mid, 2)
        mid_stay_da = round(mid_stay_days * rate_mid_stay, 2)
        if "२ गन्तव्य" in trip_type:
            rows_for_doc.append({
                "is_stay": False, "from": mid_from, "from_dt": to_nepali(mid_date), "to": mid_to, "to_dt": to_nepali(mid_arr_date),
                "mode": mid_mode, "fare": fmt_num(mid_fare), "days": fmt_num(mid_days), "rate": fmt_num(rate_mid),
                "da_tot": fmt_num(mid_da), "misc_desc": "", "misc_amt": "", "row_tot": fmt_num(mid_fare + mid_da)
            })
            if mid_stay_days > 0:
                rows_for_doc.append({
                    "is_stay": True, "note": mid_stay_note, "fare": "०", "days": fmt_num(mid_stay_days), "rate": fmt_num(rate_mid_stay),
                    "da_tot": fmt_num(mid_stay_da), "misc_desc": "", "misc_amt": "", "row_tot": fmt_num(mid_stay_da)
                })

        ret_da = round(ret_days * rate_ret, 2)
        rows_for_doc.append({
            "is_stay": False, "from": ret_from, "from_dt": to_nepali(ret_date), "to": ret_to, "to_dt": to_nepali(ret_arr_date),
            "mode": ret_mode, "fare": fmt_num(ret_fare), "days": fmt_num(ret_days), "rate": fmt_num(rate_ret),
            "da_tot": fmt_num(ret_da), "misc_desc": "", "misc_amt": "", "row_tot": fmt_num(ret_fare + ret_da)
        })

        tot_fare = round(go_fare + mid_fare + ret_fare, 2)
        tot_days = round(go_days + stay_days + mid_days + mid_stay_days + ret_days, 2)
        tot_da = round(go_da + stay_da + mid_da + mid_stay_da + ret_da, 2)
        tot_misc = round(misc_amt, 2)
        grand_total = round(tot_fare + tot_da + tot_misc, 2)
        net_payable = round(grand_total - adv_in, 2)

        st.success(f"💰 भ्रमण खर्च: **रु. {fmt_num(tot_fare)}** | दैनिक भत्ता ({fmt_num(tot_days)} दिन): **रु. {fmt_num(tot_da)}** | कुल जम्मा: **रु. {fmt_num(grand_total)}** | पेश्की: **रु. {fmt_num(adv_in)}** | खुद भुक्तानी: **रु. {fmt_num(net_payable)}**")

        if st.button("📥 भ्रमण खर्च बिल (Word) डाउनलोड गर्नुहोस्", type="primary", key="btn_bill"):
            info_ctx = {
                "name": b_name, "post": b_post, "emp_id": b_emp_id,
                "sn": to_nepali(sel_sn_bill), "order_date": b_ord_dt,
                "receipt_count": to_nepali(receipt_cnt_in), "rep_reg_no": to_nepali(rep_reg_in),
                "purpose": b_purp, "perm_address": perm_addr_in, "program": b_prog,
                "bill_date": to_nepali(bill_date_in)
            }
            totals_ctx = {
                "tot_fare": fmt_num(tot_fare), "tot_da": fmt_num(tot_da),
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
