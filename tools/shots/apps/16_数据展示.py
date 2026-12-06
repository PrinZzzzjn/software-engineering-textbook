"""第 16 章数据读取与展示演示（仅用于教材出图）。

section=list    正常列表
section=empty   空态
section=error   错误态
"""
import pandas as pd
import streamlit as st

st.set_page_config(page_title="单位列表", page_icon="🏢", layout="wide")
section = st.query_params.get("section", "list")

st.subheader("单位列表")

items = [
    {"dept_code": "D001", "full_name": "一中队", "address": "一号营区"},
    {"dept_code": "D002", "full_name": "二中队", "address": "二号营区"},
    {"dept_code": "D003", "full_name": "三中队", "address": "三号营区"},
]

if section == "list":
    st.caption("正在加载单位列表...")
    df = pd.DataFrame(items)
    st.dataframe(df[["dept_code", "full_name", "address"]], width="stretch", hide_index=True)
    st.caption("共 3 条")

elif section == "empty":
    st.info("暂无单位数据")

elif section == "error":
    st.error("无法连接后端服务：请确认后端已启动（http://127.0.0.1:8000）")
