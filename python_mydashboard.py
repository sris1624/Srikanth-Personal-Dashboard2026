import streamlit as st
import pandas as pd
import plotly.express as px
import plotly.graph_objects as go
from datetime import datetime, timezone, timedelta
import requests
import sqlite3
import getpass
import os

# -------------------------------
# DYNAMIC DESKTOP USERNAME SETUP
# -------------------------------
DESKTOP_USER = getpass.getuser().capitalize()

# -------------------------------
# 1. PAGE SETUP & STYLING
# -------------------------------
st.set_page_config(
    page_title=f"{DESKTOP_USER} Pro Dashboard",
    page_icon="⚡",
    layout="wide",
    initial_sidebar_state="expanded"
)

st.markdown("""
    <style>
    .stApp {
        background-color: #0F172A;
        color: #F8FAFC;
    }
    .main-header {
        font-size: 2.5rem;
        font-weight: 900;
        background: linear-gradient(90deg, #38BDF8, #818CF8, #C084FC);
        -webkit-background-clip: text;
        -webkit-text-fill-color: transparent;
        text-align: center;
        margin-bottom: 0.2rem;
    }
    .sub-header {
        font-size: 0.95rem;
        color: #94A3B8;
        text-align: center;
        margin-bottom: 1.5rem;
    }
    .clock-card {
        background: linear-gradient(135deg, rgba(30, 41, 59, 0.9), rgba(15, 23, 42, 0.9));
        border: 1px solid rgba(56, 189, 248, 0.2);
        color: #F8FAFC;
        border-radius: 14px;
        padding: 18px;
        text-align: center;
        box-shadow: 0 10px 25px -5px rgba(0, 0, 0, 0.3);
    }
    .clock-time {
        font-size: 2.1rem;
        font-weight: 800;
        color: #38BDF8;
        letter-spacing: 1px;
        margin: 6px 0;
    }
    </style>
""", unsafe_allow_html=True)


# -------------------------------
# 2. PERMANENT DATABASE STORAGE WITH AUTO-MIGRATIONS
# -------------------------------
DB_FILE = "dashboard.db"

def get_db_connection():
    conn = sqlite3.connect(DB_FILE, check_same_thread=False)
    conn.row_factory = sqlite3.Row
    return conn

def init_db():
    conn = get_db_connection()
    cursor = conn.cursor()
    
    # 1. Base Tables Creation
    cursor.execute("CREATE TABLE IF NOT EXISTS groceries (id INTEGER PRIMARY KEY AUTOINCREMENT, item TEXT NOT NULL, category TEXT NOT NULL, cost REAL NOT NULL, quantity TEXT, date TEXT NOT NULL, notes TEXT)")
    cursor.execute("CREATE TABLE IF NOT EXISTS trainings (id INTEGER PRIMARY KEY AUTOINCREMENT, training TEXT NOT NULL, start_date TEXT NOT NULL, end_date TEXT NOT NULL, status TEXT NOT NULL, notes TEXT)")
    cursor.execute("CREATE TABLE IF NOT EXISTS bills (id INTEGER PRIMARY KEY AUTOINCREMENT, bill TEXT NOT NULL, category TEXT NOT NULL, amount REAL NOT NULL, status TEXT NOT NULL, due_date TEXT NOT NULL, notes TEXT)")
    cursor.execute("CREATE TABLE IF NOT EXISTS notes (id INTEGER PRIMARY KEY AUTOINCREMENT, title TEXT NOT NULL, category TEXT NOT NULL, content TEXT, timestamp TEXT NOT NULL)")
    cursor.execute("CREATE TABLE IF NOT EXISTS todos (id INTEGER PRIMARY KEY AUTOINCREMENT, task TEXT NOT NULL, person TEXT NOT NULL, priority TEXT NOT NULL, status TEXT NOT NULL, due_date TEXT NOT NULL, notes TEXT)")
    cursor.execute("CREATE TABLE IF NOT EXISTS alarms (id INTEGER PRIMARY KEY AUTOINCREMENT, title TEXT NOT NULL, alert_time TEXT NOT NULL, status TEXT NOT NULL DEFAULT 'Active')")

    # 2. Dynamic Schema Migrations (Fixes missing columns on existing tables)
    migrations = [
        ("trainings", "status", "TEXT NOT NULL DEFAULT 'In Progress'"),
        ("trainings", "assigned_to", f"TEXT NOT NULL DEFAULT '{DESKTOP_USER}'"),
        ("groceries", "month_year", "TEXT NOT NULL DEFAULT '2026-07'"),
        ("groceries", "year", "TEXT NOT NULL DEFAULT '2026'"),
        ("bills", "month_year", "TEXT NOT NULL DEFAULT '2026-07'"),
        ("bills", "year", "TEXT NOT NULL DEFAULT '2026'")
    ]

    for table, column, col_type in migrations:
        cursor.execute(f"PRAGMA table_info({table})")
        cols = [row["name"] for row in cursor.fetchall()]
        if column not in cols:
            try:
                cursor.execute(f"ALTER TABLE {table} ADD COLUMN {column} {col_type}")
            except sqlite3.OperationalError:
                pass

    conn.commit()

    # 3. Seed Default Sample Data safely
    cursor.execute("SELECT COUNT(*) FROM groceries")
    if cursor.fetchone()[0] == 0:
        indian_groceries = [
            ('Aashirvaad Whole Wheat Atta', 'Grains & Atta', 320.0, '5 kg', '2025-06-15', '2025-06', '2025', '2025 June stock'),
            ('India Gate Basmati Rice', 'Grains & Atta', 1250.0, '10 kg', '2025-12-20', '2025-12', '2025', '2025 Dec stock'),
            ('Aashirvaad Whole Wheat Atta', 'Grains & Atta', 330.0, '5 kg', '2026-06-20', '2026-06', '2026', 'June stock'),
            ('Toor Dal (Arhar Dal)', 'Pulses & Dals', 160.0, '1 kg', '2026-07-21', '2026-07', '2026', 'Essential dal'),
            ('Amul Taaza Milk', 'Dairy', 68.0, '1 Liter', '2026-07-24', '2026-07', '2026', 'Daily milk supply')
        ]
        cursor.executemany("INSERT INTO groceries (item, category, cost, quantity, date, month_year, year, notes) VALUES (?, ?, ?, ?, ?, ?, ?, ?)", indian_groceries)
    
    cursor.execute("SELECT COUNT(*) FROM trainings")
    if cursor.fetchone()[0] == 0:
        trainings_data = [
            ('AWS Solutions Architect Professional', DESKTOP_USER, '2026-08-01', '2026-08-15', 'In Progress', 'Focus: IAM, S3 & VPC Peering'),
            ('Oracle Cloud (OCI) Architect Associate', DESKTOP_USER, '2026-07-10', '2026-07-24', 'Completed', 'Covered VCN & Compute Shapes'),
            ('School Project & Exam Prep', 'Kid', '2026-07-26', '2026-08-05', 'In Progress', 'Science fair presentation')
        ]
        cursor.executemany("INSERT INTO trainings (training, assigned_to, start_date, end_date, status, notes) VALUES (?, ?, ?, ?, ?, ?)", trainings_data)

    cursor.execute("SELECT COUNT(*) FROM bills")
    if cursor.fetchone()[0] == 0:
        indian_bills = [
            ('House Rent', 'Rent', 20000.0, 'Paid', '2025-06-05', '2025-06', '2025', '2025 Rent'),
            ('Electricity Bill', 'Utilities', 2800.0, 'Paid', '2026-06-28', '2026-06', '2026', 'June Electricity'),
            ('House Rent', 'Rent', 22000.0, 'Pending', '2026-08-05', '2026-07', '2026', 'July/August Rent'),
            ('Broadband Wifi (Airtel)', 'Subscriptions', 1179.0, 'Paid', '2026-07-10', '2026-07', '2026', 'Autopay active')
        ]
        cursor.executemany("INSERT INTO bills (bill, category, amount, status, due_date, month_year, year, notes) VALUES (?, ?, ?, ?, ?, ?, ?, ?)", indian_bills)

    cursor.execute("SELECT COUNT(*) FROM todos")
    if cursor.fetchone()[0] == 0:
        todo_data = [
            ('Complete AWS S3 & IAM Module Practice', DESKTOP_USER, 'High', 'In Progress', '2026-07-28', 'Target 2 hours daily'),
            ('School Homework & Reading Checklist', 'Kid', 'Medium', 'In Progress', '2026-07-27', 'Chapter 4 Science'),
            ('Weekly Grocery Planning', 'Pranu', 'High', 'Pending', '2026-07-26', 'Order vegetables'),
            ('Pay Monthly Society Maintenance', DESKTOP_USER, 'Medium', 'Pending', '2026-08-01', 'Transfer to RWA')
        ]
        cursor.executemany("INSERT INTO todos (task, person, priority, status, due_date, notes) VALUES (?, ?, ?, ?, ?, ?)", todo_data)

    conn.commit()
    conn.close()

init_db()

def load_data(table_name):
    conn = get_db_connection()
    df = pd.read_sql_query(f"SELECT * FROM {table_name}", conn)
    conn.close()
    return df

def save_df_to_db(df, table_name):
    conn = get_db_connection()
    df.to_sql(table_name, conn, if_exists="replace", index=False)
    conn.close()

groceries_df = load_data("groceries")
trainings_df = load_data("trainings")
bills_df = load_data("bills")
notes_df = load_data("notes")
todos_df = load_data("todos")
alarms_df = load_data("alarms")


# -------------------------------
# 3. REAL-TIME ALARM CHECKER
# -------------------------------
def check_active_alarms():
    conn = get_db_connection()
    cursor = conn.cursor()
    active_alarms = cursor.execute("SELECT * FROM alarms WHERE status = 'Active'").fetchall()
    now_str = datetime.now().strftime("%Y-%m-%d %H:%M")
    
    for alarm in active_alarms:
        if now_str >= alarm["alert_time"]:
            st.toast(f"🚨 ALARM TRIGGERED: {alarm['title']} ({alarm['alert_time']})", icon="🔔")
            st.markdown("""
                <script>
                var audio = new Audio('https://media.geeksforgeeks.org/wp-content/uploads/20190531135120/beep.mp3');
                audio.play();
                </script>
            """, unsafe_allow_html=True)
            cursor.execute("UPDATE alarms SET status = 'Triggered' WHERE id = ?", (alarm["id"],))
            conn.commit()
    conn.close()

check_active_alarms()


# -------------------------------
# 4. SIDEBAR NAVIGATION
# -------------------------------
st.sidebar.markdown("## 👤 **User Profile**")
st.sidebar.info(f"**Desktop User:** {DESKTOP_USER}\n\n**Family Profiles:** {DESKTOP_USER}, Pranu, Kid\n\n💾 **Storage:** SQLite Engine")

tot_groc = groceries_df["cost"].sum() if not groceries_df.empty else 0.0
tot_bills = bills_df["amount"].sum() if not bills_df.empty else 0.0

st.sidebar.divider()
st.sidebar.markdown("### 📊 **All-Time Outflow**")
st.sidebar.metric("Groceries & Provisions", f"₹ {tot_groc:,.2f}")
st.sidebar.metric("Bills & Household Utilities", f"₹ {tot_bills:,.2f}")
st.sidebar.metric("Combined Expense", f"₹ {(tot_groc + tot_bills):,.2f}")

st.sidebar.divider()
if st.sidebar.button("🔄 Refresh Data", use_container_width=True):
    st.rerun()


# -------------------------------
# 5. DASHBOARD HEADER
# -------------------------------
st.markdown(f"<div class='main-header'>⚡ {DESKTOP_USER}'s Pro Productivity Dashboard</div>", unsafe_allow_html=True)
st.markdown("<div class='sub-header'>Family To-Do Tracker, Monthly & Yearly Financial Analytics & Alarms</div>", unsafe_allow_html=True)

# Main Navigation Tabs
tab_todo, tab_groc, tab_office, tab_personal, tab_clock, tab_weather, tab_notes, tab_dash = st.tabs([
    "✅ Family To-Do Tracker",
    "🛒 Groceries Tracker", 
    "💼 Workspace & Cloud Certifications", 
    "💳 Personal Finance & Utilities", 
    "⏰ World Clock & Alarms", 
    "🌤️ Live Weather", 
    "📝 Notes & Vault",
    "📊 Master Analytics & Trends"
])


# -------------------------------
# TAB 1: FAMILY TO-DO LIST
# -------------------------------
with tab_todo:
    st.subheader(f"✅ Family To-Do List & Status Tracker ({DESKTOP_USER}, Pranu, Kid)")
    
    if not todos_df.empty:
        col_t1, col_t2, col_t3, col_t4 = st.columns(4)
        col_t1.metric("Total Tasks", len(todos_df))
        col_t2.metric(f"{DESKTOP_USER} Tasks", len(todos_df[todos_df["person"] == DESKTOP_USER]))
        col_t3.metric("Pranu Tasks", len(todos_df[todos_df["person"] == "Pranu"]))
        col_t4.metric("Kid Tasks", len(todos_df[todos_df["person"] == "Kid"]))

    st.divider()

    with st.expander("🔍 Filter To-Do List", expanded=True):
        f_col1, f_col2, f_col3 = st.columns(3)
        sel_person = f_col1.multiselect("Filter Person", [DESKTOP_USER, "Pranu", "Kid"], default=[DESKTOP_USER, "Pranu", "Kid"])
        sel_status = f_col2.multiselect("Filter Status", ["Pending", "In Progress", "Completed"], default=["Pending", "In Progress", "Completed"])
        task_query = f_col3.text_input("Search Task / Notes", "")

    filtered_todos = todos_df.copy()
    if not filtered_todos.empty:
        if sel_person:
            filtered_todos = filtered_todos[filtered_todos["person"].isin(sel_person)]
        if sel_status:
            filtered_todos = filtered_todos[filtered_todos["status"].isin(sel_status)]
        if task_query:
            filtered_todos = filtered_todos[
                filtered_todos["task"].str.contains(task_query, case=False, na=False) |
                filtered_todos["notes"].str.contains(task_query, case=False, na=False)
            ]

    col_a, col_b = st.columns([1, 2])
    
    with col_a:
        st.markdown("##### ➕ Create New To-Do Item")
        with st.form("add_todo_form", clear_on_submit=True):
            todo_task = st.text_input("Task Description")
            assigned_person = st.selectbox("Assign To", [DESKTOP_USER, "Pranu", "Kid"])
            priority = st.selectbox("Priority", ["High", "Medium", "Low"])
            status = st.selectbox("Current Status", ["Pending", "In Progress", "Completed"])
            due_date = st.date_input("Target Due Date", datetime.now() + timedelta(days=3))
            todo_notes = st.text_area("Notes / Progress Updates", "Initial task creation")
            
            if st.form_submit_button("💾 Save To-Do Item", use_container_width=True):
                if todo_task:
                    conn = get_db_connection()
                    cursor = conn.cursor()
                    cursor.execute(
                        "INSERT INTO todos (task, person, priority, status, due_date, notes) VALUES (?, ?, ?, ?, ?, ?)",
                        (todo_task, assigned_person, priority, status, str(due_date), todo_notes)
                    )
                    conn.commit()
                    conn.close()
                    st.success(f"Added task for {assigned_person}!")
                    st.rerun()

    with col_b:
        st.markdown(f"##### 📋 Live Interactive To-Do Register ({len(filtered_todos)} items)")
        if not filtered_todos.empty:
            edited_todos = st.data_editor(
                filtered_todos,
                num_rows="dynamic",
                use_container_width=True,
                column_config={
                    "person": st.column_config.SelectboxColumn("Person", options=[DESKTOP_USER, "Pranu", "Kid"]),
                    "priority": st.column_config.SelectboxColumn("Priority", options=["High", "Medium", "Low"]),
                    "status": st.column_config.SelectboxColumn("Status", options=["Pending", "In Progress", "Completed"]),
                    "notes": st.column_config.TextColumn("Notes / Status Updates")
                },
                key="todo_editor_db"
            )
            
            if st.button("💾 Save Status Updates & Notes", key="save_todo_changes", use_container_width=True):
                save_df_to_db(edited_todos, "todos")
                st.success("To-Do list updated in database!")
                st.rerun()


# -------------------------------
# TAB 2: GROCERIES TRACKER
# -------------------------------
with tab_groc:
    st.subheader("🛒 Household Groceries Tracker")
    
    with st.expander("🔍 Filter & Search Groceries Database", expanded=True):
        f_col1, f_col2, f_col3, f_col4 = st.columns(4)
        all_months = ["All Months"] + sorted(list(groceries_df["month_year"].unique())) if "month_year" in groceries_df.columns else ["All Months"]
        sel_month = f_col1.selectbox("Filter Month", options=all_months)
        
        all_categories = list(groceries_df["category"].unique()) if not groceries_df.empty else []
        selected_cats = f_col2.multiselect("Filter Category", options=all_categories, default=all_categories)
        search_item = f_col3.text_input("Search Item", "")
        max_cost_val = float(groceries_df["cost"].max()) if not groceries_df.empty and groceries_df["cost"].max() > 0 else 5000.0
        cost_range = f_col4.slider("Max Price (₹)", 0.0, max_cost_val, max_cost_val)

    filtered_groc = groceries_df.copy()
    if not filtered_groc.empty:
        if sel_month != "All Months":
            filtered_groc = filtered_groc[filtered_groc["month_year"] == sel_month]
        if selected_cats:
            filtered_groc = filtered_groc[filtered_groc["category"].isin(selected_cats)]
        if search_item:
            filtered_groc = filtered_groc[filtered_groc["item"].str.contains(search_item, case=False, na=False)]
        filtered_groc = filtered_groc[filtered_groc["cost"] <= cost_range]

    col_a, col_b = st.columns([1, 2])
    
    with col_a:
        st.markdown("##### ➕ Add Grocery Item")
        with st.form("add_grocery_form", clear_on_submit=True):
            item = st.text_input("Item Name")
            category = st.selectbox("Category", ["Grains & Atta", "Pulses & Dals", "Dairy", "Oils & Spices", "Produce", "Snacks", "Other"])
            qty = st.text_input("Quantity", "1 kg")
            cost = st.number_input("Cost (₹)", min_value=0.0, step=10.0, value=100.0)
            p_date = st.date_input("Purchase Date", datetime.now())
            g_notes = st.text_input("Status / Purchase Notes", "In stock")
            
            if st.form_submit_button("💾 Save Item", use_container_width=True):
                if item:
                    m_year = p_date.strftime("%Y-%m")
                    yr = p_date.strftime("%Y")
                    conn = get_db_connection()
                    cursor = conn.cursor()
                    cursor.execute(
                        "INSERT INTO groceries (item, category, cost, quantity, date, month_year, year, notes) VALUES (?, ?, ?, ?, ?, ?, ?, ?)",
                        (item, category, cost, qty, str(p_date), m_year, yr, g_notes)
                    )
                    conn.commit()
                    conn.close()
                    st.success(f"Saved '{item}' for {m_year}!")
                    st.rerun()

    with col_b:
        st.markdown(f"##### ✏️ Grocery Inventory ({len(filtered_groc)} items)")
        if not filtered_groc.empty:
            edited_groc = st.data_editor(
                filtered_groc, 
                num_rows="dynamic", 
                use_container_width=True,
                key="grocery_editor_db"
            )
            
            if st.button("💾 Save Table & Notes Updates", key="save_groc_changes"):
                save_df_to_db(edited_groc, "groceries")
                st.success("Grocery records updated!")
                st.rerun()


# -------------------------------
# TAB 3: WORKSPACE & CLOUD CERTIFICATIONS
# -------------------------------
with tab_office:
    st.subheader("💼 Workspace Tasks, AWS & Oracle Cloud Trainings")
    
    st.markdown("##### ☁️ Cloud Learning Quick Links")
    aws_col1, aws_col2, aws_col3, aws_col4 = st.columns(4)
    aws_col1.link_button("🌐 AWS Docs Home", "https://docs.aws.amazon.com/")
    aws_col2.link_button("📜 AWS Solutions Architect Guide", "https://aws.amazon.com/certification/certified-solutions-architect-professional/")
    aws_col3.link_button("🔴 OCI Training Portal", "https://mylearn.oracle.com/ou/category/oracle-cloud-infrastructure/100052")
    aws_col4.link_button("⚡ OCI Architecture Center", "https://docs.oracle.com/en/solutions/")
    
    st.divider()

    col1, col2 = st.columns([1, 2])
    
    with col1:
        st.markdown("##### ➕ Schedule Cloud Task / Training")
        with st.form("office_form", clear_on_submit=True):
            training_name = st.text_input("Training / Task Title")
            assigned_to = st.selectbox("Assigned Person", [DESKTOP_USER, "Pranu", "Kid"])
            start_d = st.date_input("Start Date", datetime.now())
            end_d = st.date_input("End Date", datetime.now() + timedelta(days=14))
            status = st.selectbox("Status", ["Upcoming", "In Progress", "Completed"])
            notes = st.text_area("Learning Objectives / Exam Prep Notes")
            
            if st.form_submit_button("💾 Save Training Task", use_container_width=True):
                if training_name:
                    conn = get_db_connection()
                    cursor = conn.cursor()
                    cursor.execute(
                        "INSERT INTO trainings (training, assigned_to, start_date, end_date, status, notes) VALUES (?, ?, ?, ?, ?, ?)",
                        (training_name, assigned_to, str(start_d), str(end_d), status, notes)
                    )
                    conn.commit()
                    conn.close()
                    st.success(f"Task '{training_name}' logged!")
                    st.rerun()

    with col2:
        st.markdown(f"##### 📌 Cloud & Workspace Register ({len(trainings_df)} items)")
        if not trainings_df.empty:
            edited_trainings = st.data_editor(
                trainings_df, 
                num_rows="dynamic", 
                use_container_width=True,
                column_config={
                    "assigned_to": st.column_config.SelectboxColumn("Assigned To", options=[DESKTOP_USER, "Pranu", "Kid"]),
                    "status": st.column_config.SelectboxColumn("Status", options=["Upcoming", "In Progress", "Completed"])
                }
            )
            
            if st.button("💾 Save Workspace Updates", key="save_trainings_changes"):
                save_df_to_db(edited_trainings, "trainings")
                st.success("Workspace database updated!")
                st.rerun()


# -------------------------------
# TAB 4: PERSONAL FINANCE
# -------------------------------
with tab_personal:
    st.subheader("💳 Household Expenses & Utility Tracker")
    
    with st.expander("🔍 Filter Financial Ledger", expanded=True):
        f_b1, f_b2 = st.columns(2)
        b_months = ["All Months"] + sorted(list(bills_df["month_year"].unique())) if "month_year" in bills_df.columns else ["All Months"]
        sel_b_month = f_b1.selectbox("Filter Month", options=b_months)
        sel_b_status = f_b2.multiselect("Filter Status", ["Pending", "Paid"], default=["Pending", "Paid"])

    filtered_bills = bills_df.copy()
    if not filtered_bills.empty:
        if sel_b_month != "All Months":
            filtered_bills = filtered_bills[filtered_bills["month_year"] == sel_b_month]
        if sel_b_status:
            filtered_bills = filtered_bills[filtered_bills["status"].isin(sel_b_status)]

    col1, col2 = st.columns([1, 2])
    
    with col1:
        st.markdown("##### ➕ Register New Utility / Bill")
        with st.form("bill_form", clear_on_submit=True):
            b_name = st.text_input("Expense Title (e.g., Rent, Electricity)")
            b_cat = st.selectbox("Category", ["Utilities", "Rent & Housing", "Household Staff", "Subscriptions", "Insurance", "Other"])
            b_amt = st.number_input("Amount (₹)", min_value=0.0, step=100.0, value=1500.0)
            b_status = st.selectbox("Status", ["Pending", "Paid"])
            b_due = st.date_input("Due Date", datetime.now() + timedelta(days=7))
            b_notes = st.text_input("Notes / Payment Remarks", "Monthly recurring")
            
            if st.form_submit_button("💾 Save Bill Entry", use_container_width=True):
                if b_name:
                    b_m_year = b_due.strftime("%Y-%m")
                    b_yr = b_due.strftime("%Y")
                    conn = get_db_connection()
                    cursor = conn.cursor()
                    cursor.execute(
                        "INSERT INTO bills (bill, category, amount, status, due_date, month_year, year, notes) VALUES (?, ?, ?, ?, ?, ?, ?, ?)",
                        (b_name, b_cat, b_amt, b_status, str(b_due), b_m_year, b_yr, b_notes)
                    )
                    conn.commit()
                    conn.close()
                    st.success(f"Bill '{b_name}' saved for {b_m_year}!")
                    st.rerun()

    with col2:
        st.markdown(f"##### 📑 Financial Ledger ({len(filtered_bills)} items)")
        if not filtered_bills.empty:
            edited_bills = st.data_editor(
                filtered_bills, 
                num_rows="dynamic", 
                use_container_width=True,
                column_config={
                    "status": st.column_config.SelectboxColumn("Status", options=["Pending", "Paid"])
                }
            )
            
            if st.button("💾 Save Financial Ledger Updates", key="save_bills_changes"):
                save_df_to_db(edited_bills, "bills")
                st.success("Bills ledger updated!")
                st.rerun()


# -------------------------------
# TAB 5: WORLD CLOCK & ALARMS
# -------------------------------
with tab_clock:
    st.subheader("⏰ World Clock & Real-Time Alarm Manager")
    
    clock_format = st.radio("⚙️ Time Format:", options=["12-Hour Format (AM/PM)", "24-Hour Format"], horizontal=True)
    use_24h = "24-Hour" in clock_format
    time_fmt = "%H:%M:%S" if use_24h else "%I:%M:%S %p"
    utc_now = datetime.now(timezone.utc)
    
    zones = {
        "🇮🇳 IST (India)": utc_now + timedelta(hours=5, minutes=30),
        "🇺🇸 PST (US West - SF)": utc_now - timedelta(hours=7),
        "🇺🇸 EST (US East - NY)": utc_now - timedelta(hours=4),
        "🇬🇧 GMT (London, UK)": utc_now,
        "🇯🇵 JST (Tokyo, Japan)": utc_now + timedelta(hours=9)
    }

    c1, c2, c3 = st.columns(3)
    c4, c5, _ = st.columns(3)
    cols = [c1, c2, c3, c4, c5]
    
    for idx, (label, tz_time) in enumerate(zones.items()):
        with cols[idx]:
            st.markdown(f"""
                <div class='clock-card'>
                    <h4 style='margin:0;'>{label}</h4>
                    <div class='clock-time'>{tz_time.strftime(time_fmt)}</div>
                    <p style='color:#94A3B8; margin:0;'>{tz_time.strftime('%A, %b %d, %Y')}</p>
                </div>
            """, unsafe_allow_html=True)

    st.divider()
    st.markdown("##### 🔔 Configure New Alarm / Alert")
    a_col1, a_col2, a_col3 = st.columns([2, 1, 1])
    alarm_title = a_col1.text_input("Alarm Title", "AWS Architecture Call")
    alarm_date = a_col2.date_input("Alarm Date", datetime.now())
    alarm_time = a_col3.time_input("Alarm Time")

    if st.button("⏰ Set Active Sound Alarm", use_container_width=True):
        alert_str = f"{alarm_date} {alarm_time.strftime('%H:%M')}"
        conn = get_db_connection()
        conn.cursor().execute("INSERT INTO alarms (title, alert_time, status) VALUES (?, ?, 'Active')", (alarm_title, alert_str))
        conn.commit()
        conn.close()
        st.success(f"Alarm set for {alert_str}!")
        st.rerun()

    st.markdown("##### 📋 Active Alarms Ledger")
    alarms_df = load_data("alarms")
    if not alarms_df.empty:
        st.dataframe(alarms_df, use_container_width=True)


# -------------------------------
# TAB 6: LIVE WEATHER
# -------------------------------
with tab_weather:
    st.subheader("🌤️ Real-Time Weather Forecast")
    
    city_map = {
        "Hyderabad": {"lat": 17.3850, "lon": 78.4867},
        "Nellore": {"lat": 14.4426, "lon": 79.9865},
        "Bengaluru": {"lat": 12.9716, "lon": 77.5946},
        "Mumbai": {"lat": 19.0760, "lon": 72.8777},
        "New Delhi": {"lat": 28.6139, "lon": 77.2090}
    }
    
    selected_city = st.selectbox("Select Target City", list(city_map.keys()))
    coords = city_map[selected_city]
    
    try:
        url = f"https://api.open-meteo.com/v1/forecast?latitude={coords['lat']}&longitude={coords['lon']}&current_weather=true&daily=temperature_2m_max,temperature_2m_min&timezone=auto"
        res = requests.get(url, timeout=5).json()
        
        if "current_weather" in res:
            curr = res["current_weather"]
            w_col1, w_col2, w_col3 = st.columns(3)
            w_col1.metric("Current Temp", f"{curr['temperature']} °C")
            w_col2.metric("Wind Speed", f"{curr['windspeed']} km/h")
            w_col3.metric("Weather Code", f"Status #{curr['weathercode']}")
    except Exception as e:
        st.error(f"Could not retrieve live weather feed: {e}")


# -------------------------------
# TAB 7: NOTES & VAULT
# -------------------------------
with tab_notes:
    st.subheader("📝 Personal Vault & Workspace Notes")
    
    n_col1, n_col2 = st.columns([1, 2])
    
    with n_col1:
        st.markdown("##### ➕ Create Vaulted Note")
        with st.form("note_form", clear_on_submit=True):
            n_title = st.text_input("Note Title")
            n_cat = st.selectbox("Category Tag", ["Work", "Personal", "Ideas", "Urgent"])
            n_content = st.text_area("Content / Details")
            
            if st.form_submit_button("💾 Vault Note", use_container_width=True):
                if n_title:
                    now_str = datetime.now().strftime("%Y-%m-%d %H:%M")
                    conn = get_db_connection()
                    cursor = conn.cursor()
                    cursor.execute(
                        "INSERT INTO notes (title, category, content, timestamp) VALUES (?, ?, ?, ?)",
                        (n_title, n_cat, n_content, now_str)
                    )
                    conn.commit()
                    conn.close()
                    st.success(f"Note '{n_title}' saved securely!")
                    st.rerun()

    with n_col2:
        st.markdown("##### 🔍 Vault Notes")
        conn = get_db_connection()
        notes_rows = conn.cursor().execute("SELECT * FROM notes ORDER BY id DESC").fetchall()
        conn.close()
        
        if notes_rows:
            for row in notes_rows:
                note_id, title, cat, content, ts = row["id"], row["title"], row["category"], row["content"], row["timestamp"]
                with st.expander(f"📌 {title} [{cat}] — {ts}"):
                    st.write(content)
                    if st.button(f"🗑️ Delete Note #{note_id}", key=f"del_note_{note_id}"):
                        conn = get_db_connection()
                        conn.cursor().execute("DELETE FROM notes WHERE id = ?", (note_id,))
                        conn.commit()
                        conn.close()
                        st.success(f"Note #{note_id} removed!")
                        st.rerun()


# -------------------------------
# TAB 8: MASTER ANALYTICS (MONTHLY & YEARLY)
# -------------------------------
with tab_dash:
    st.subheader("📊 Master Analytics: Monthly & Yearly Multi-Timeframe Charts")
    
    pending_bills = bills_df[bills_df["status"] == "Pending"]["amount"].sum() if not bills_df.empty else 0.0
    paid_bills = bills_df[bills_df["status"] == "Paid"]["amount"].sum() if not bills_df.empty else 0.0
    active_todos = len(todos_df[todos_df["status"] != "Completed"]) if not todos_df.empty else 0
    
    col1, col2, col3, col4 = st.columns(4)
    col1.metric("🛒 Grocery Outflow", f"₹ {tot_groc:,.2f}", delta=f"{len(groceries_df)} Total Items")
    col2.metric("💳 Utility Obligations", f"₹ {tot_bills:,.2f}", delta=f"{len(bills_df)} Ledger Entries")
    col3.metric("⏳ Outstanding Bills", f"₹ {pending_bills:,.2f}", delta="Action Required" if pending_bills > 0 else "Settled", delta_color="inverse")
    col4.metric("✅ Active To-Do Tasks", active_todos, delta=f"{len(todos_df)} Total Tasks")
    
    st.divider()

    plotly_template = "plotly_dark"
    
    timeframe = st.radio("⚙️ Select Analytics Aggregation Timeframe:", ["📅 Monthly Aggregation", "📆 Yearly Aggregation"], horizontal=True)
    
    group_col = "month_year" if timeframe == "📅 Monthly Aggregation" else "year"
    x_label = "Month" if timeframe == "📅 Monthly Aggregation" else "Year"

    groc_trend = groceries_df.groupby(group_col)["cost"].sum().reset_index() if not groceries_df.empty and group_col in groceries_df.columns else pd.DataFrame()
    if not groc_trend.empty:
        groc_trend.columns = [x_label, "Groceries Spend (₹)"]

    bills_trend = bills_df.groupby([group_col, "status"])["amount"].sum().reset_index() if not bills_df.empty and group_col in bills_df.columns else pd.DataFrame()
    if not bills_trend.empty:
        bills_trend.columns = [x_label, "Status", "Amount (₹)"]

    tr_col1, tr_col2 = st.columns(2)
    
    with tr_col1:
        if not groc_trend.empty:
            fig_groc_trend = px.bar(
                groc_trend,
                x=x_label,
                y="Groceries Spend (₹)",
                text_auto='.2s',
                title=f"Grocery Spending ({timeframe})",
                template=plotly_template,
                color_discrete_sequence=["#38BDF8"]
            )
            st.plotly_chart(fig_groc_trend, use_container_width=True)
        else:
            st.info("No grocery data available.")

    with tr_col2:
        if not bills_trend.empty:
            fig_bills_trend = px.bar(
                bills_trend,
                x=x_label,
                y="Amount (₹)",
                color="Status",
                barmode="group",
                text_auto='.2s',
                title=f"Utilities Breakdown ({timeframe})",
                template=plotly_template,
                color_discrete_map={"Paid": "#10B981", "Pending": "#EF4444"}
            )
            st.plotly_chart(fig_bills_trend, use_container_width=True)
        else:
            st.info("No bills data available.")

    st.divider()
    
    c_left, c_right = st.columns(2)
    
    with c_left:
        st.markdown("#### 🛒 Grocery Expenditure Category Share")
        if not groceries_df.empty:
            fig_groc = px.pie(
                groceries_df, 
                values="cost", 
                names="category", 
                hole=0.45,
                template=plotly_template,
                color_discrete_sequence=px.colors.sequential.Teal
            )
            st.plotly_chart(fig_groc, use_container_width=True)
            
    with c_right:
        st.markdown("#### ✅ Task Status Distribution by Person")
        if not todos_df.empty:
            fig_todos = px.bar(
                todos_df,
                x="person",
                color="status",
                barmode="group",
                template=plotly_template,
                color_discrete_map={"Pending": "#EF4444", "In Progress": "#38BDF8", "Completed": "#10B981"}
            )
            st.plotly_chart(fig_todos, use_container_width=True)