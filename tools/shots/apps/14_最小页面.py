"""第 14 章最小页面演示（仅用于教材出图）。"""
import streamlit as st

st.set_page_config(page_title="执勤电子年鉴", page_icon="📋", layout="wide")

st.title("执勤电子年鉴")
st.write("前端页面已启动。")

if "count" not in st.session_state:
    st.session_state["count"] = 0

clicked = st.button("记录一次刷新")
if clicked:
    st.session_state["count"] += 1

st.write("按钮累计点击次数：", st.session_state["count"])
