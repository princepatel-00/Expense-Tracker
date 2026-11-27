import streamlit as st
import sqlite3, pandas as pd
from datetime import date
import plotly.express as px

st.set_page_config(page_title="SpendWise | Expense Tracker", page_icon="💳", layout="wide")
DB="expense_tracker.db"
st.markdown("""
<style>
:root {--ink:#0f172a;--brand:#10b981;--expense:#f43f5e;}
.stApp {background:#f1f5f9;font-family:"Segoe UI",system-ui,sans-serif;color:#0f172a}
[data-testid="stHeader"] {background:transparent}
[data-testid="stSidebar"] {background:#0f172a}
[data-testid="stSidebar"] * {color:#cbd5e1}
h1,h2,h3,h4 {color:#0f172a}
div[data-testid="stMetric"] {background:white;border-radius:14px;padding:20px 22px;box-shadow:0 2px 12px rgba(15,23,42,.07)}
div[data-testid="stMetricLabel"] {color:#64748b}
div[data-testid="stMetricValue"] {color:#0f172a;font-weight:700}
div[data-testid="stForm"],div[data-testid="stVerticalBlockBorderWrapper"] {background:white;border-radius:14px}
.stButton button[kind="primary"] {background:#10b981;border-color:#10b981;color:white}
.stButton button {border-radius:9px}
[data-testid="stDataFrame"] {background:white;border-radius:14px}
hr {border-color:#e2e8f0}
.brand-title {font-size:26px;font-weight:800;color:#fff;padding:8px 0 4px}
.brand-title span {color:#10b981}
.page-head {display:flex;justify-content:space-between;align-items:center;margin:5px 0 20px}
div[data-testid="stProgress"] div[role="progressbar"] {background:#10b981}
</style>
""",unsafe_allow_html=True)

def connect():
    c=sqlite3.connect(DB,check_same_thread=False); c.execute("PRAGMA foreign_keys=ON"); return c
def init():
    with connect() as c:
        c.executescript("""CREATE TABLE IF NOT EXISTS categories(id INTEGER PRIMARY KEY,name TEXT UNIQUE,color TEXT DEFAULT '#10b981');
        CREATE TABLE IF NOT EXISTS expenses(id INTEGER PRIMARY KEY,title TEXT,amount REAL,category TEXT,date TEXT,payment TEXT,notes TEXT);
        CREATE TABLE IF NOT EXISTS incomes(id INTEGER PRIMARY KEY,source TEXT,amount REAL,date TEXT,notes TEXT);
        CREATE TABLE IF NOT EXISTS budgets(category TEXT PRIMARY KEY,monthly_limit REAL);""")
        if not c.execute("SELECT count(*) FROM categories").fetchone()[0]:
            c.executemany("INSERT INTO categories(name) VALUES(?)",[(n,) for n in ["Food","Transport","Shopping","Bills","Health","Education","Entertainment","Other"]])
def query(sql,args=()):
    with connect() as c:return pd.read_sql_query(sql,c,params=args)
def run(sql,args=()):
    with connect() as c:c.execute(sql,args);c.commit()
init()
month=date.today().strftime("%Y-%m")
month_label=date.today().strftime("%B %Y")

with st.sidebar:
    st.markdown('<div class="brand-title">💳 Spend<span>Wise</span></div>',unsafe_allow_html=True)
    st.caption("PERSONAL FINANCE")
    page=st.radio("Navigation",["Dashboard","Expenses","Income","Budgets","Categories"],label_visibility="collapsed")
    st.divider()
    st.caption("Track your spending wisely.")

def pagehead(title,subtitle="",buttons=None):
    st.markdown(f"## {title}",unsafe_allow_html=True)
    if subtitle:st.caption(subtitle)
    if buttons:st.markdown(buttons,unsafe_allow_html=True)

if page=="Dashboard":
    pagehead("Dashboard",month_label)
    e=query("SELECT * FROM expenses WHERE date LIKE ?",(month+"%",))
    i=query("SELECT * FROM incomes WHERE date LIKE ?",(month+"%",))
    spent=float(e.amount.sum()) if len(e) else 0
    income=float(i.amount.sum()) if len(i) else 0
    a,b,c,d=st.columns(4)
    a.metric("Spent this month",f"₹{spent:,.2f}")
    b.metric("Income this month",f"₹{income:,.2f}")
    c.metric("Balance",f"₹{income-spent:,.2f}")
    d.metric("Transactions",len(e))
    left,right=st.columns([5,7],gap="large")
    with left:
        st.markdown("#### Spending by category")
        if len(e):
            breakdown=e.groupby("category").amount.sum().reset_index()
            fig = px.pie(
                breakdown,
                names="category",
                values="amount",
                hole=0.5
            )
            st.plotly_chart(fig, use_container_width=True)
        else:st.info("No expenses recorded this month yet.")
    with right:
        st.markdown("#### Income vs. spending (6 months)")
        hist=query("SELECT substr(date,1,7) month,SUM(amount) spent FROM expenses GROUP BY month")
        inc=query("SELECT substr(date,1,7) month,SUM(amount) income FROM incomes GROUP BY month")
        if len(hist) or len(inc):
            merged=pd.merge(hist,inc,on="month",how="outer").fillna(0).sort_values("month").tail(6)
            # Convert columns into numeric values
            merged["income"] = pd.to_numeric(merged["income"], errors="coerce").fillna(0)
            merged["spent"] = pd.to_numeric(merged["spent"], errors="coerce").fillna(0)

            # Convert month into string
            merged["month"] = merged["month"].astype(str)

            # Create chart
            chart_data = merged.melt(
                id_vars=["month"],
                value_vars=["income", "spent"],
                var_name="Type",
                value_name="Amount"
            )

            fig = px.bar(
               chart_data,
               x="month",
               y="Amount",
               color="Type",
               barmode="group"
            )

            st.plotly_chart(fig, use_container_width=True)
        else:st.caption("Add transactions to view the chart.")
    left,right=st.columns([5,7],gap="large")
    with left:
        st.markdown("#### Budgets")
        budgets=query("SELECT * FROM budgets")
        if len(budgets):
            for _,r in budgets.iterrows():
                amt=query("SELECT COALESCE(SUM(amount),0) n FROM expenses WHERE category=? AND date LIKE ?",(r.category,month+"%")).iloc[0]["n"]
                st.write(f"**{r.category}**  ·  ₹{amt:,.0f} / ₹{r.monthly_limit:,.0f}")
                st.progress(min(float(amt)/float(r.monthly_limit),1) if r.monthly_limit else 0)
        else:st.caption("No budgets set.")
    with right:
        st.markdown("#### Recent expenses")
        recent=query("SELECT date,title,category,payment,amount FROM expenses ORDER BY date DESC,id DESC LIMIT 8")
        st.dataframe(recent,width="stretch",hide_index=True)
    st.divider()
    c1,c2=st.columns(2)
    with c1:
        if st.button("＋ Add income",width="stretch"):st.session_state.page_action="income"
    with c2:
        if st.button("＋ Add expense",width="stretch"):st.session_state.page_action="expense"
    if st.session_state.get("page_action") in ("income","expense"):
        st.session_state.page_action=None
        st.session_state.nextpage="Add income" if page=="Income" else "Add expense"
        st.info("Use the Expenses or Income section to add a transaction.")
elif page=="Expenses":
    pagehead("Expenses")
    c1,c2=st.columns([2,1])
    with c1:
        search=st.text_input("Search expenses",placeholder="Search title, category or notes...")
    records=query("SELECT * FROM expenses ORDER BY date DESC,id DESC")
    cats=["All"]+(sorted(records.category.dropna().unique().tolist()) if len(records) else [])
    with c2:cat=st.selectbox("Category",cats)
    if search:records=records[records.astype(str).apply(lambda row:row.str.contains(search,case=False,regex=False).any(),axis=1)]
    if cat!="All":records=records[records.category==cat]
    st.markdown("#### Expense records")
    st.dataframe(records,width="stretch",hide_index=True)
    if len(records):
        st.download_button("↓ Export CSV",records.to_csv(index=False).encode(),"expenses.csv","text/csv")
        sel=st.selectbox("Record to delete (ID)",records.id.tolist())
        if st.button("Delete expense"):
            run("DELETE FROM expenses WHERE id=?",(int(sel),));st.success("Record deleted. Refresh to update.")
    st.divider()
    st.markdown("#### Add expense")
    categories=query("SELECT name FROM categories").name.tolist()
    with st.form("addexpense"):
        title=st.text_input("Title")
        amount=st.number_input("Amount (₹)",min_value=.01,step=.01)
        category=st.selectbox("Category",categories) if categories else st.text_input("Category")
        dt=st.date_input("Date",date.today())
        payment=st.selectbox("Payment method",["Cash","Debit/Credit card","Bank transfer","Digital wallet","Other"])
        notes=st.text_area("Notes")
        submit=st.form_submit_button("Save expense")
    if submit:
        if title.strip():
            run("INSERT INTO expenses(title,amount,category,date,payment,notes) VALUES(?,?,?,?,?,?)",(title,amount,category,dt.isoformat(),payment,notes));st.success("Expense saved.")
        else:st.error("Please enter a title.")
elif page=="Income":
    pagehead("Income")
    records=query("SELECT * FROM incomes ORDER BY date DESC,id DESC")
    st.dataframe(records,width="stretch",hide_index=True)
    if len(records):
        st.download_button("↓ Export CSV",records.to_csv(index=False).encode(),"income.csv","text/csv")
        sel=st.selectbox("Income record ID to delete",records.id.tolist())
        if st.button("Delete income"):run("DELETE FROM incomes WHERE id=?",(int(sel),));st.success("Deleted.")
    st.divider()
    st.markdown("#### Add income")
    with st.form("income"):
        source=st.selectbox("Source",["Salary","Stipend","Investment returns","Dividend","Interest","Freelance","Business","Rental income","Pocket money","Scholarship","Bonus","Gift","Refund","Other"])
        amount=st.number_input("Amount (₹)",min_value=.01,step=.01)
        dt=st.date_input("Date",date.today(),key="income_date")
        notes=st.text_area("Notes")
        submit=st.form_submit_button("Save income")
    if submit:
        run("INSERT INTO incomes(source,amount,date,notes) VALUES(?,?,?,?)",(source,amount,dt.isoformat(),notes));st.success("Income saved.")
elif page=="Budgets":
    pagehead("Budgets",f"Progress for {month_label}")
    cats=query("SELECT name FROM categories").name.tolist()
    with st.form("budget"):
        category=st.selectbox("Category",cats)
        limit=st.number_input("Monthly limit (₹)",min_value=.01,step=.01)
        submit=st.form_submit_button("＋ Save budget")
    if submit:run("INSERT INTO budgets(category,monthly_limit) VALUES(?,?) ON CONFLICT(category) DO UPDATE SET monthly_limit=excluded.monthly_limit",(category,limit));st.success("Budget saved.")
    budgets=query("SELECT * FROM budgets")
    for _,r in budgets.iterrows():
        amt=query("SELECT COALESCE(SUM(amount),0) n FROM expenses WHERE category=? AND date LIKE ?",(r.category,month+"%")).iloc[0]["n"]
        st.write(f"**{r.category}** — ₹{amt:,.2f} / ₹{r.monthly_limit:,.2f}")
        st.progress(min(float(amt)/float(r.monthly_limit),1) if r.monthly_limit else 0)
    st.dataframe(budgets,width="stretch",hide_index=True)
    if len(budgets):
        sel=st.selectbox("Budget to remove",budgets.category.tolist())
        if st.button("Delete budget"):run("DELETE FROM budgets WHERE category=?",(sel,));st.success("Budget removed.")
elif page=="Categories":
    pagehead("Categories")
    with st.form("category"):
        name=st.text_input("Category name")
        color=st.color_picker("Category color","#10b981")
        submit=st.form_submit_button("＋ Add category")
    if submit:
        try:run("INSERT INTO categories(name,color) VALUES(?,?)",(name.strip(),color));st.success("Category added.")
        except sqlite3.IntegrityError:st.error("Category already exists.")
    cats=query("SELECT c.id,c.name,c.color,COUNT(e.id) expenses FROM categories c LEFT JOIN expenses e ON e.category=c.name GROUP BY c.id")
    st.dataframe(cats,width="stretch",hide_index=True)
    if len(cats):
        sel=st.selectbox("Category to remove",cats.name.tolist())
        if st.button("Delete category"):run("DELETE FROM categories WHERE name=?",(sel,));run("DELETE FROM budgets WHERE category=?",(sel,));st.success("Category deleted.")
