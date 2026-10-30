"""Shared presentation for the local investigation dashboards."""
import streamlit as st


def page_style():
    st.markdown('''<style>
    .stApp {background: #f5f7fb; color: #172b4d;}
    .block-container {max-width: 1400px; padding-top: 2rem;}
    [data-testid="stSidebar"] {background: #eaf0f8;}
    [data-testid="stMetric"] {background: white; border: 1px solid #dbe3ef;
        border-radius: 14px; padding: 18px 22px;}
    h1, h2, h3 {letter-spacing: -.025em;}
    .stButton button, .stDownloadButton button {border-radius: 9px;}
    [data-testid="stDataFrame"] {border-radius: 10px;}
    </style>''', unsafe_allow_html=True)


def notice(disclaimer):
    st.caption('ต้นแบบงานวิจัย · ข้อมูลสังเคราะห์ · ต้องมีผู้ตรวจสอบก่อนตัดสินใจ')
    with st.expander('ข้อจำกัดและการอ่านคะแนน'):
        st.write(disclaimer)
        st.write('คะแนนใช้จัดลำดับการตรวจสอบ ไม่ใช่ความน่าจะเป็นว่าบัญชีทำผิด '
                 'Proxy positive เป็นป้ายกำกับสำหรับประเมินงานวิจัย')
