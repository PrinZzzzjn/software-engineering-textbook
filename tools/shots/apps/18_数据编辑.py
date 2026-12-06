"""第 18 章数据编辑与页面状态演示（仅用于教材出图）。

section=edit    编辑回填
section=delete  删除确认
"""
import streamlit as st

st.set_page_config(page_title="单位管理", page_icon="🏢", layout="wide")
section = st.query_params.get("section", "edit")

st.subheader("单位管理")

items = [
    {"dept_code": "D001", "full_name": "一中队", "address": "一号营区"},
    {"dept_code": "D002", "full_name": "二中队", "address": "二号营区"},
    {"dept_code": "D003", "full_name": "三中队", "address": "三号营区"},
]

if section == "edit":
    options = {f"{d['dept_code']} - {d['full_name']}": d for d in items}
    selected_label = st.selectbox("选择单位", list(options.keys()), index=0)
    selected = options[selected_label]

    with st.form("edit_dept"):
        st.text_input("单位编码", value=selected["dept_code"], disabled=True)
        st.text_input("单位名称", value=selected.get("full_name", ""), key=f"edit_full_name_{selected['dept_code']}")
        st.text_input("地址", value=selected.get("address") or "", key=f"edit_address_{selected['dept_code']}")
        st.form_submit_button("保存修改", type="primary")

elif section == "delete":
    st.warning("确认删除单位 D002（二中队）？删除后不可恢复。")
    c1, c2 = st.columns([1, 1])
    with c1:
        st.button("确认删除", type="primary")
    with c2:
        st.button("取消")
