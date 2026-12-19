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

try:
    sheet = get_google_sheet()
    records_ws = sheet.worksheet("Records")
    emp_ws = sheet.worksheet("Employees")
    emp_df = pd.DataFrame(emp_ws.get_all_records())
    
    try:
        prog_ws = sheet.worksheet("Programs")
        prog_df = pd.DataFrame(prog_ws.get_all_records())
        program_list = prog_df["कार्यक्रम"].tolist()
    except:
        prog_df = pd.DataFrame()
        program_list = ["नेपाल श्रम शक्ति सर्वेक्षण", "स्थानीय तह प्रोफाइल निर्माण", "प्रशासनिक तथा नियमित कार्य", "अन्य"]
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
from docx.shared import Pt, Inches
from docx.enum.text import WD_ALIGN_PARAGRAPH

def ensure_report_bill_templates():
    def _set_font(run, size=10.5, bold=False):
        run.font.name = "Kalimati"
        run.font.size = Pt(size)
        run.bold = bold

    def _cell_txt(cell, text, size=10, bold=False, align=WD_ALIGN_PARAGRAPH.LEFT):
        p = cell.paragraphs[0]
        p.alignment = align
        p.paragraph_format.space_before = Pt(2)
        p.paragraph_format.space_after = Pt(2)
        _set_font(p.add_run(text), size=size, bold=bold)

    if not os.path.exists("report_template.docx"):
        doc_r = Document()
        for s in doc_r.sections:
            s.top_margin, s.bottom_margin = Inches(0.6), Inches(0.6)
            s.left_margin, s.right_margin = Inches(0.7), Inches(0.7)
        ph = doc_r.add_paragraph()
        ph.alignment = WD_ALIGN_PARAGRAPH.CENTER
        _set_font(ph.add_run("नेपाल सरकार\nप्रधानमन्त्री तथा मन्त्रिपरिषद्को कार्यालय\nराष्ट्रिय तथ्याङ्क कार्यालय\nतथ्याङ्क समन्वय कार्यालय, सुर्खेत\n"), 12, True)
        _set_font(ph.add_run("भ्रमण प्रतिवेदन"), 14, True)

        t1 = doc_r.add_table(rows=4, cols=2)
        t1.style = "Table Grid"
        for i, (a, b) in enumerate([
            ("भ्रमण आदेश नं.: {{sn}}", "आदेश मिति: {{order_date}}"),
            ("भ्रमण टोली प्रमुख / कर्मचारी: {{name}}", "पद: {{post}}"),
            ("भ्रमण अवधि: {{start_date}} देखि {{end_date}} सम्म ({{days}} दिन)", "भ्रमण स्थान: {{place}}"),
            ("कार्यक्रम: {{program}}", "प्रतिवेदन मिति: {{rep_date}}")
        ]):
            _cell_txt(t1.cell(i, 0), a, 10.5)
            _cell_txt(t1.cell(i, 1), b, 10.5)
        doc_r.add_paragraph()
        t2 = doc_r.add_table(rows=10, cols=1)
        t2.style = "Table Grid"
        for idx, (ttl, tg) in enumerate([
            ("१. भ्रमणको उद्देश्य:", "{{purpose}}"),
            ("२. सम्पादित मुख्य मुख्य काम:", "{{main_work}}"),
            ("३. सिकाइ तथा उपलब्धि:", "{{achievements}}"),
            ("४. सारांश तथा सुझावहरू:", "{{suggestions}}"),
            ("५. भ्रमण पुष्टि गर्ने संलग्न कागजातको विवरण:", "{{attachments}}")
        ]):
            _cell_txt(t2.cell(idx * 2, 0), ttl, 11, True)
            _cell_txt(t2.cell(idx * 2 + 1, 0), f"{tg}\n", 10.5)
        ps = doc_r.add_paragraph()
        ps.paragraph_format.space_before = Pt(28)
        _set_font(ps.add_run("..........................................\nभ्रमणमा जाने कर्मचारी\nनाम: {{name}}\nपद: {{post}}"), 11)
        doc_r.save("report_template.docx")

    if not os.path.exists("bill_template.docx"):
        doc_b = Document()
        for s in doc_b.sections:
            s.top_margin, s.bottom_margin = Inches(0.4), Inches(0.4)
            s.left_margin, s.right_margin = Inches(0.4), Inches(0.4)
        pb = doc_b.add_paragraph()
        pb.alignment = WD_ALIGN_PARAGRAPH.CENTER
        pb.paragraph_format.space_after = Pt(2)
        _set_font(pb.add_run("नेपाल सरकार\nतथ्याङ्क समन्वय कार्यालय, सुर्खेत\nकार्यालय कोड : ३०१०८६८०२\n"), 11, True)
        _set_font(pb.add_run("भ्रमण खर्च बिल (म.ले.प. फा.नं. ४०२)"), 13, True)

        ti = doc_b.add_table(rows=5, cols=2)
        ti.style = "Table Grid"
        for i, (l, r) in enumerate([
            ("नाम: {{name}}", "नत्थी रसिद बिल आदिको संख्या: {{receipt_count}}"),
            ("पद: {{post}}", "भ्रमण आदेश नं. {{sn}} सँग सम्बन्धित"),
            ("कर्मचारी संकेत नं.: {{emp_id}}", "भ्रमण प्रतिवेदन दर्ता नं.: {{rep_reg_no}}"),
            ("कार्यालय: तथ्याङ्क समन्वय कार्यालय, सुर्खेत", "भ्रमणको उद्देश्य: {{purpose}}"),
            ("कर्मचारीको स्थायी ठेगाना: {{perm_address}}", "कार्यक्रम: {{program}}")
        ]):
            _cell_txt(ti.cell(i, 0), l, 9.5)
            _cell_txt(ti.cell(i, 1), r, 9.5)
        doc_b.add_paragraph().paragraph_format.space_after = Pt(2)

        tm = doc_b.add_table(rows=5, cols=13)
        tm.style = "Table Grid"
        hdrs = ["प्रस्थान स्थान (१)", "प्रस्थान मिति (२)", "पहुँच स्थान (३)", "पहुँच मिति (४)", "भ्रमण साधन (५)", "भ्रमण खर्च (६)", "दैनिक भत्ता दिन (७)", "दर (८)", "भत्ता जम्मा (९)", "फुटकर विवरण (१०)", "फुटकर जम्मा (११)", "कुल जम्मा (१२)", "कैफियत (१३)"]
        for c, h in enumerate(hdrs):
            _cell_txt(tm.cell(0, c), h, 8, True, WD_ALIGN_PARAGRAPH.CENTER)
        for c, v in enumerate(["{{go_from}}", "{{go_date}}", "{{go_to}}", "{{go_arr_date}}", "{{go_mode}}", "{{go_fare}}", "{{go_days}}", "{{rate_go}}", "{{go_da_tot}}", "{{go_misc_desc}}", "{{go_misc_amt}}", "{{go_row_tot}}", ""]):
            _cell_txt(tm.cell(1, c), v, 8, False, WD_ALIGN_PARAGRAPH.CENTER)
        cm = tm.cell(2, 0).merge(tm.cell(2, 5))
        _cell_txt(cm, "{{stay_note}}", 8)
        for c, v in [(6, "{{stay_days}}"), (7, "{{rate_stay}}"), (8, "{{stay_da_tot}}"), (9, "{{stay_misc_desc}}"), (10, "{{stay_misc_amt}}"), (11, "{{stay_row_tot}}"), (12, "")]:
            _cell_txt(tm.cell(2, c), v, 8, False, WD_ALIGN_PARAGRAPH.CENTER)
        for c, v in enumerate(["{{ret_from}}", "{{ret_date}}", "{{ret_to}}", "{{ret_arr_date}}", "{{ret_mode}}", "{{ret_fare}}", "{{ret_days}}", "{{rate_ret}}", "{{ret_da_tot}}", "{{ret_misc_desc}}", "{{ret_misc_amt}}", "{{ret_row_tot}}", ""]):
            _cell_txt(tm.cell(3, c), v, 8, False, WD_ALIGN_PARAGRAPH.CENTER)
        ct = tm.cell(4, 0).merge(tm.cell(4, 4))
        _cell_txt(ct, "जम्मा", 8.5, True, WD_ALIGN_PARAGRAPH.RIGHT)
        for c, v in [(5, "{{tot_fare}}"), (6, "{{tot_days}}"), (7, "-"), (8, "{{tot_da}}"), (9, "-"), (10, "{{tot_misc}}"), (11, "{{grand_total}}"), (12, "")]:
            _cell_txt(tm.cell(4, c), v, 8, True, WD_ALIGN_PARAGRAPH.CENTER)

        doc_b.add_paragraph().paragraph_format.space_after = Pt(2)
        tb = doc_b.add_table(rows=5, cols=4)
        tb.style = "Table Grid"
        for i, rv in enumerate([
            ("१. भ्रमण खर्च (महल ६ को जम्मा रु.):", "{{tot_fare}}", "भ्रमण आदेश नं. {{sn}} मिति: {{order_date}}", "स्वीकृत रकम रु.: .................."),
            ("२. दैनिक भत्ता (महल ९ को जम्मा रु.):", "{{tot_da}}", "पेश भएको व्यहोरा ठीक छ झुट्टा ठहरे प्रचलित कानुन बमोजिम सहने छु बुझाउने छु।", ""),
            ("३. फुटकर खर्च (महल ११ को जम्मा रु.):", "{{tot_misc}}", "भ्रमण गर्ने कर्मचारीको दस्तखत:\nमिति: {{bill_date}}", "जाँच गर्ने अधिकारीको दस्तखत:\nमिति:"),
            ("४. कुल जम्मा (महल १२ को जम्मा रु.):", "{{grand_total}}", "", "स्वीकृत गर्ने अधिकारीको दस्तखत:\nमिति:"),
            ("५. भ्रमण पेश्की रु. / खुद भुक्तानी पाउने रकम रु.:", "पेश्की: {{advance}} | खुद: {{net_payable}}", "", "")
        ]):
            for j, val in enumerate(rv):
                _cell_txt(tb.cell(i, j), val, 8.5, (j == 1))
        doc_b.save("bill_template.docx")

ensure_report_bill_templates()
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

        rep_name = str(r_row.get("कर्मचारीको नाम", ""))
        rep_post = str(r_row.get("पद", ""))
        rep_place = str(r_row.get("भ्रमण गर्ने स्थान", ""))
        rep_purp = str(r_row.get("भ्रमणको उद्देश्य", ""))
        rep_prog = str(r_row.get("कार्यक्रम", ""))
        rep_days = to_nepali(r_row.get("ज.दिन", ""))
        rep_ord_dt = to_nepali(f"{r_row.get('आदेश साल','')}/{r_row.get('आदेश महिना','')}/{r_row.get('आदेश गते','')}")
        rep_st_dt = to_nepali(f"{r_row.get('देखि साल','')}/{r_row.get('देखि महिना','')}/{r_row.get('देखि गते','')}")
        rep_en_dt = to_nepali(f"{r_row.get('सम्म साल','')}/{r_row.get('सम्म महिना','')}/{r_row.get('सम्म गते','')}")

        st.info(f"👤 **{rep_name}** ({rep_post}) | स्थान: **{rep_place}** | अवधि: **{rep_st_dt} देखि {rep_en_dt}** ({rep_days} दिन)")
        rep_date_in = st.text_input("प्रतिवेदन पेश गरेको मिति", value=rep_en_dt, key="rep_dt")
        rep_purpose_in = st.text_area("१. भ्रमणको उद्देश्य", value=rep_purp, height=70, key="rep_p")
        rep_work_in = st.text_area("२. सम्पादित मुख्य मुख्य काम (बुँदागत रूपमा लेख्नुहोस्)", height=120, key="rep_w")
        rep_ach_in = st.text_area("३. सिकाइ तथा उपलब्धि", height=90, key="rep_a")
        rep_sug_in = st.text_area("४. सारांश तथा सुझावहरू", height=90, key="rep_s")
        rep_att_in = st.text_input("५. भ्रमण पुष्टि गर्ने संलग्न कागजातको विवरण", value="भ्रमण आदेश, हाजिरी प्रमाणित पत्र तथा टिकट/बिलहरू", key="rep_att")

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

# ==================== TAB 4: TRAVEL EXPENSE BILL (402) ====================
with tab4:
    st.subheader("🧾 भ्रमण खर्च बिल (म.ले.प. फा.नं. ४०२)")
    if records_df.empty:
        st.info("पहिले भ्रमण आदेश दर्ता भएको हुनुपर्छ।")
    else:
        sn_options_bill = records_df["क्र.सं."].astype(str).tolist()[::-1]
        sel_sn_bill = st.selectbox("भ्रमण आदेश नं. छान्नुहोस्", sn_options_bill, key="bill_sn")
        b_row = records_df[records_df["क्र.सं."].astype(str) == sel_sn_bill].iloc[0]

        b_name = str(b_row.get("कर्मचारीको नाम", ""))
        b_post = str(b_row.get("पद", ""))
        b_emp_id = to_nepali(b_row.get("संकेत नं.", ""))
        b_place = str(b_row.get("भ्रमण गर्ने स्थान", ""))
        b_purp = str(b_row.get("भ्रमणको उद्देश्य", ""))
        b_prog = str(b_row.get("कार्यक्रम", ""))
        b_ord_dt = to_nepali(f"{b_row.get('आदेश साल','')}/{b_row.get('आदेश महिना','')}/{b_row.get('आदेश गते','')}")
        b_st_dt = to_nepali(f"{b_row.get('देखि साल','')}/{b_row.get('देखि महिना','')}/{b_row.get('देखि गते','')}")
        b_en_dt = to_nepali(f"{b_row.get('सम्म साल','')}/{b_row.get('सम्म महिना','')}/{b_row.get('सम्म गते','')}")
        try:
            b_adv_num = float(to_english(str(b_row.get("पेश्की", "0"))).replace(",", "") or 0)
        except Exception:
            b_adv_num = 0.0

        perm_addr_default = ""
        if not emp_df.empty and "नाम" in emp_df.columns and "स्थायी ठेगाना" in emp_df.columns:
            m_emp = emp_df[emp_df["नाम"] == b_name]
            if not m_emp.empty:
                perm_addr_default = str(m_emp.iloc[0].get("स्थायी ठेगाना", ""))

        st.info(f"👤 **{b_name}** ({b_post}) | आदेश मिति: **{b_ord_dt}** | पेश्की: **रु. {to_nepali(int(b_adv_num))}**")
        bc1, bc2, bc3 = st.columns(3)
        perm_addr_in = bc1.text_input("स्थायी ठेगाना", value=perm_addr_default, key="b_addr")
        receipt_cnt_in = bc2.text_input("नत्थी रसिद बिल संख्या", value="२", key="b_rcpt")
        rep_reg_in = bc3.text_input("भ्रमण प्रतिवेदन दर्ता नं.", value="", key="b_reg")

        st.markdown("**१. जाने यात्रा विवरण:**")
        g1, g2, g3, g4 = st.columns(4)
        go_from = g1.text_input("प्रस्थान स्थान", value="सुर्खेत", key="gf")
        go_date = g2.text_input("प्रस्थान मिति", value=b_st_dt, key="gd")
        go_to = g3.text_input("पहुँच स्थान", value=b_place, key="gt")
        go_arr_date = g4.text_input("पहुँच मिति", value=b_st_dt, key="gad")
        g5, g6, g7, g8 = st.columns(4)
        go_mode = g5.text_input("भ्रमण साधन", value="भाडाको गाडी", key="gm")
        go_fare = g6.number_input("जाने यातायात खर्च (रु.)", min_value=0.0, value=0.0, step=50.0, key="gfare")
        go_days = g7.number_input("जाने दिन", min_value=0.0, value=1.0, step=0.25, key="gdays")
        rate_go = g8.number_input("दैनिक भत्ता दर (रु.)", min_value=0.0, value=1200.0, step=100.0, key="rgo")

        st.markdown("**२. कार्यक्षेत्र बसाइ विवरण:**")
        s1, s2, s3 = st.columns([2, 1, 1])
        stay_note = s1.text_input("कार्यक्षेत्र बसाइ विवरण", value=f"{b_place}मा कार्य सम्पादन गरेको", key="snote")
        stay_days = s2.number_input("कार्यक्षेत्र दिन", min_value=0.0, value=0.0, step=0.5, key="sdays")
        rate_stay = s3.number_input("कार्यक्षेत्र भत्ता दर (रु.)", min_value=0.0, value=rate_go, step=100.0, key="rstay")

        st.markdown("**३. फर्कने यात्रा विवरण (अन्तिम दिन सामान्यतया ०.२५ भत्ता):**")
        r1, r2, r3, r4 = st.columns(4)
        ret_from = r1.text_input("फर्कने प्रस्थान स्थान", value=b_place, key="rf")
        ret_date = r2.text_input("फर्कने मिति", value=b_en_dt, key="rd")
        ret_to = r3.text_input("फर्कने पहुँच स्थान", value="सुर्खेत", key="rt")
        ret_arr_date = r4.text_input("फर्कने पहुँच मिति", value=b_en_dt, key="rad")
        r5, r6, r7, r8 = st.columns(4)
        ret_mode = r5.text_input("फर्कने साधन", value="भाडाको गाडी", key="rm")
        ret_fare = r6.number_input("फर्कने यातायात खर्च (रु.)", min_value=0.0, value=0.0, step=50.0, key="rfare")
        ret_days = r7.number_input("फर्कने दिन (०.२५)", min_value=0.0, value=0.25, step=0.25, key="rdays")
        rate_ret = r8.number_input("फर्कने भत्ता दर (रु.)", min_value=0.0, value=rate_go, step=100.0, key="rret")

        f1, f2, f3 = st.columns(3)
        misc_desc = f1.text_input("फुटकर खर्च विवरण (भएमा)", value="", key="mdesc")
        misc_amt = f2.number_input("फुटकर खर्च रकम (रु.)", min_value=0.0, value=0.0, step=50.0, key="mamt")
        bill_date_in = f3.text_input("बिल पेश गरेको मिति", value=b_en_dt, key="bdt")

        go_da_tot = round(go_days * rate_go, 2)
        stay_da_tot = round(stay_days * rate_stay, 2)
        ret_da_tot = round(ret_days * rate_ret, 2)
        go_row_tot = round(go_fare + go_da_tot + misc_amt, 2)
        stay_row_tot = round(stay_da_tot, 2)
        ret_row_tot = round(ret_fare + ret_da_tot, 2)

        tot_fare = round(go_fare + ret_fare, 2)
        tot_days = round(go_days + stay_days + ret_days, 2)
        tot_da = round(go_da_tot + stay_da_tot + ret_da_tot, 2)
        tot_misc = round(misc_amt, 2)
        grand_total = round(tot_fare + tot_da + tot_misc, 2)
        net_payable = round(grand_total - b_adv_num, 2)

        def fmt_num(n):
            return to_nepali(int(n)) if n == int(n) else to_nepali(f"{n:.2f}")

        st.success(f"💰 भ्रमण खर्च: **रु. {fmt_num(tot_fare)}** | दैनिक भत्ता ({fmt_num(tot_days)} दिन): **रु. {fmt_num(tot_da)}** | कुल जम्मा: **रु. {fmt_num(grand_total)}** | खुद भुक्तानी: **रु. {fmt_num(net_payable)}**")

        if st.button("📥 भ्रमण खर्च बिल (Word) डाउनलोड गर्नुहोस्", type="primary", key="btn_bill"):
            bill_ctx = {
                "name": b_name, "post": b_post, "emp_id": b_emp_id,
                "sn": to_nepali(sel_sn_bill), "order_date": b_ord_dt,
                "receipt_count": to_nepali(receipt_cnt_in), "rep_reg_no": to_nepali(rep_reg_in),
                "purpose": b_purp, "perm_address": perm_addr_in, "program": b_prog,
                "go_from": go_from, "go_date": to_nepali(go_date), "go_to": go_to, "go_arr_date": to_nepali(go_arr_date),
                "go_mode": go_mode, "go_fare": fmt_num(go_fare), "go_days": fmt_num(go_days), "rate_go": fmt_num(rate_go),
                "go_da_tot": fmt_num(go_da_tot), "go_misc_desc": misc_desc, "go_misc_amt": fmt_num(misc_amt) if misc_amt > 0 else "",
                "go_row_tot": fmt_num(go_row_tot),
                "stay_note": stay_note, "stay_days": fmt_num(stay_days) if stay_days > 0 else "",
                "rate_stay": fmt_num(rate_stay) if stay_days > 0 else "", "stay_da_tot": fmt_num(stay_da_tot) if stay_days > 0 else "",
                "stay_misc_desc": "", "stay_misc_amt": "", "stay_row_tot": fmt_num(stay_row_tot) if stay_days > 0 else "",
                "ret_from": ret_from, "ret_date": to_nepali(ret_date), "ret_to": ret_to, "ret_arr_date": to_nepali(ret_arr_date),
                "ret_mode": ret_mode, "ret_fare": fmt_num(ret_fare), "ret_days": fmt_num(ret_days), "rate_ret": fmt_num(rate_ret),
                "ret_da_tot": fmt_num(ret_da_tot), "ret_misc_desc": "", "ret_misc_amt": "", "ret_row_tot": fmt_num(ret_row_tot),
                "tot_fare": fmt_num(tot_fare), "tot_days": fmt_num(tot_days), "tot_da": fmt_num(tot_da),
                "tot_misc": fmt_num(tot_misc), "grand_total": fmt_num(grand_total),
                "advance": fmt_num(b_adv_num), "net_payable": fmt_num(net_payable),
                "bill_date": to_nepali(bill_date_in)
            }
            bdoc = DocxTemplate("bill_template.docx")
            bdoc.render(bill_ctx)
            bbio = io.BytesIO()
            bdoc.save(bbio)
            bbio.seek(0)
            st.download_button(
                label=f"⬇️ भ्रमण खर्च बिल (आदेश नं. {to_nepali(sel_sn_bill)}) डाउनलोड गर्नुहोस्",
                data=bbio,
                file_name=f"Bhraman_Bill_402_{sel_sn_bill}_{b_name}.docx",
                mime="application/vnd.openxmlformats-officedocument.wordprocessingml.document"
            )

