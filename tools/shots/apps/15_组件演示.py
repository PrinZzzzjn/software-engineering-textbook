"""第 15 章组件演示页（仅用于教材出图）。

按 ?section= 只渲染一个分区：inputs / form / display / containers。
组件与假数据取自正文 15.2–15.5 的代码片段，只做三处出图专用的固定：
日期给定固定值、展开区默认展开、输入框填示例值。
"""

from datetime import date

import pandas as pd
import streamlit as st

st.set_page_config(page_title="组件演示", layout="wide")

UNITS = [
    {"dept_code": "D001", "full_name": "一中队", "address": "一号营区"},
    {"dept_code": "D002", "full_name": "二中队", "address": "二号营区"},
    {"dept_code": "D003", "full_name": "三中队", "address": "三号营区"},
]

section = st.query_params.get("section", "inputs")

if section == "inputs":
    st.subheader("输入组件")
    st.text_input("单位名称", value="一中队", placeholder="输入关键字")
    st.number_input("每页条数", min_value=5, max_value=50, value=10, step=5)
    st.selectbox("所属单位", ["D001（一中队）", "D002（二中队）"])
    st.date_input("执勤日期", value=date(2026, 3, 2))

elif section == "form":
    st.subheader("表单")
    with st.form("create_dept", clear_on_submit=True):
        st.text_input("单位编码 *", value="D008", placeholder="例如 1001")
        st.text_input("单位名称 *", value="八中队")
        st.text_input("地址", value="八号营区")
        st.form_submit_button("提交")

elif section == "display":
    st.subheader("展示组件")
    c1, c2, c3 = st.columns(3)
    c1.metric("单位总数", 12)
    c2.metric("已填地址", 11)
    c3.metric("当前筛选", 3)
    st.dataframe(pd.DataFrame(UNITS), width="stretch", hide_index=True)
    st.json(UNITS[0])

elif section == "containers":
    st.subheader("容器组件")
    left, right = st.columns(2)
    with left:
        with st.container(border=True):
            st.markdown("**单位信息**")
            st.write("D001 一中队 · 一号营区")
    with right:
        with st.container(border=True):
            st.markdown("**人员信息**")
            st.write("P001 张伟 · 一级值班员")
    tab1, tab2 = st.tabs(["单位列表", "汇总"])
    with tab1:
        st.dataframe(pd.DataFrame(UNITS), width="stretch", hide_index=True)
    with tab2:
        st.metric("单位总数", 12)
    with st.expander("高级筛选", expanded=True):
        st.selectbox("单位", ["D001（一中队）", "D002（二中队）"])
