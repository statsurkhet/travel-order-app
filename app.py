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

tab1, tab2 = st.tabs(["📝 नयाँ भ्रमण आदेश बनाउनुहोस्", "📂 पुराना भ्रमण अभिलेख हेर्नुहोस्"])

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
