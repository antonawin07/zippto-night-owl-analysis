import streamlit as st
import pandas as pd

st.set_page_config(page_title="Zippto Night Owl Analysis", layout="wide")
st.title(" Zippto Night Owl: Data Analyst Report")


margin_data = pd.DataFrame({'Time Band': ['Day', 'Night'], 'Avg Margin (₹)': [65.82, 65.72]})
ontime_data = pd.DataFrame({'Time Band': ['Day', 'Night'], 'On-Time %': [67.39, 74.78]})
exp_data = pd.DataFrame({'Group': ['Control', 'Free Delivery'], 'Orders per User': [0.80, 0.88]})
city_gmv = pd.DataFrame({'City': ['Bengaluru', 'Mumbai', 'Gurugram', 'Hyderabad'], 'Net GMV (₹M)': [32.18, 29.21, 17.05, 16.84]})

st.sidebar.header("Filters")
city_filter = st.sidebar.selectbox("Select City", ["All", "Bengaluru", "Mumbai", "Gurugram", "Hyderabad"])
time_filter = st.sidebar.selectbox("Time Band", ["All", "Day", "Night"])

filtered_city_gmv = city_gmv if city_filter == "All" else city_gmv[city_gmv['City'] == city_filter]
filtered_margin = margin_data if time_filter == "All" else margin_data[margin_data['Time Band'] == time_filter]
filtered_ontime = ontime_data if time_filter == "All" else ontime_data[ontime_data['Time Band'] == time_filter]

st.subheader(" Key Performance Indicators")
col1, col2, col3, col4 = st.columns(4)
col1.metric("Total Delivered Orders", "316,981")
col2.metric("Night Order Share", "20.36%")
col3.metric("Avg Night Margin", "₹65.72")
col4.metric("Experiment Lift", "+9.69%")

st.markdown("---")

col1, col2 = st.columns(2)

with col1:
    st.subheader("Contribution Margin: Night vs Day")
    st.bar_chart(filtered_margin.set_index('Time Band'))

with col2:
    st.subheader("On-Time Delivery Performance")
    st.line_chart(filtered_ontime.set_index('Time Band'))

st.subheader(" Net GMV by City (Since Launch)")
st.bar_chart(filtered_city_gmv.set_index('City'))

st.markdown("---")
st.subheader(" Experiment: Free Delivery Impact")
st.write("The free delivery group showed a **9.69% lift** in night orders per user.")
st.bar_chart(exp_data.set_index('Group'))

st.markdown("---")
st.subheader(" CFO Memo Summary")
st.info("""
Decision: Modify night delivery strategy (e.g., dynamic pricing).
Evidence 1: Night rider costs are 70% higher (₹58 vs ₹34).
Evidence 2: Gurugram has most negative margin (₹58.19) due to low volume.
Evidence 3: Free delivery lifts volume (+9.7%) but erodes margin.
Risk: Novelty decay & higher night refund rate (2.38% vs 1.87%).
""")