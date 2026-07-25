import streamlit as st
import pandas as pd
import plotly.express as px
import plotly.graph_objects as go
from datetime import datetime, timezone, timedelta
import requests
import sqlite3
import hashlib
import os

# ═══════════════════════════════════════════════════════════════
# AUTHENTICATION & USER MANAGEMENT SYSTEM
# ═══════════════════════════════════════════════════════════════

def hash_password(password):
    """Securely hash password using SHA256"""
    return hashlib.sha256(password.encode()).hexdigest()

def init_auth_db():
    """Initialize authentication database"""
    conn = sqlite3.connect("auth.db", check_same_thread=False)
    cursor = conn.cursor()
    
    cursor.execute("""
        CREATE TABLE IF NOT EXISTS users (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            username TEXT UNIQUE NOT NULL,
            email TEXT UNIQUE NOT NULL,
            password_hash TEXT NOT NULL,
            created_at TEXT NOT NULL,
            last_login TEXT
        )
    """)
    
    cursor.execute("""
        CREATE TABLE IF NOT EXISTS password_resets (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            username TEXT NOT NULL,
            reset_token TEXT UNIQUE NOT NULL,
            created_at TEXT NOT NULL,
            used INTEGER DEFAULT 0
        )
    """)
    
    conn.commit()
    
    # Seed default admin user if no users exist
    cursor.execute("SELECT COUNT(*) FROM users")
    if cursor.fetchone()[0] == 0:
        admin_pass = hash_password("admin123")
        created_at = datetime.now().strftime("%Y-%m-%d %H:%M:%S")
        cursor.execute(
            "INSERT INTO users (username, email, password_hash, created_at) VALUES (?, ?, ?, ?)",
            ("admin", "admin@family-dashboard.local", admin_pass, created_at)
        )
        conn.commit()
    
    conn.close()

init_auth_db()

def get_auth_connection():
    """Get database connection for auth"""
    conn = sqlite3.connect("auth.db", check_same_thread=False)
    conn.row_factory = sqlite3.Row
    return conn

def verify_credentials(username, password):
    """Verify username and password"""
    conn = get_auth_connection()
    cursor = conn.cursor()
    cursor.execute("SELECT * FROM users WHERE username = ?", (username,))
    user = cursor.fetchone()
    conn.close()
    
    if user and user["password_hash"] == hash_password(password):
        return True
    return False

def user_exists(username, email=None):
    """Check if user exists"""
    conn = get_auth_connection()
    cursor = conn.cursor()
    cursor.execute("SELECT * FROM users WHERE username = ?", (username,))
    if cursor.fetchone():
        conn.close()
        return True
    if email:
        cursor.execute("SELECT * FROM users WHERE email = ?", (email,))
        if cursor.fetchone():
            conn.close()
            return True
    conn.close()
    return False

def create_user(username, email, password):
    """Create new user account"""
    try:
        conn = get_auth_connection()
        cursor = conn.cursor()
        password_hash = hash_password(password)
        created_at = datetime.now().strftime("%Y-%m-%d %H:%M:%S")
        
        cursor.execute(
            "INSERT INTO users (username, email, password_hash, created_at) VALUES (?, ?, ?, ?)",
            (username, email, password_hash, created_at)
        )
        conn.commit()
        conn.close()
        return True
    except sqlite3.IntegrityError:
        return False

def update_password(username, new_password):
    """Update user password"""
    conn = get_auth_connection()
    cursor = conn.cursor()
    password_hash = hash_password(new_password)
    cursor.execute("UPDATE users SET password_hash = ? WHERE username = ?", (password_hash, username))
    conn.commit()
    conn.close()
    return True

def update_last_login(username):
    """Update last login timestamp"""
    conn = get_auth_connection()
    cursor = conn.cursor()
    last_login = datetime.now().strftime("%Y-%m-%d %H:%M:%S")
    cursor.execute("UPDATE users SET last_login = ? WHERE username = ?", (last_login, username))
    conn.commit()
    conn.close()

# ═══════════════════════════════════════════════════════════════
# PAGE CONFIGURATION & SESSION STATE
# ═══════════════════════════════════════════════════════════════

if "authenticated" not in st.session_state:
    st.session_state.authenticated = False
    st.session_state.username = None
    st.session_state.auth_page = "login"  # login, signup, reset
    st.session_state.theme_mode = "dark"

# ═══════════════════════════════════════════════════════════════
# AUTHENTICATION PAGE (LOGIN/SIGNUP/RESET)
# ═══════════════════════════════════════════════════════════════

def show_login_page():
    """Display login/signup/reset screens"""
    
    # Centered container styling
    st.markdown("""
        <style>
        .auth-container {
            display: flex;
            justify-content: center;
            align-items: center;
            min-height: 100vh;
            background: linear-gradient(135deg, #0F172A 0%, #1E293B 100%);
        }
        .auth-box {
            background: rgba(30, 41, 59, 0.95);
            border: 1px solid rgba(56, 189, 248, 0.3);
            border-radius: 16px;
            padding: 40px;
            width: 100%;
            max-width: 420px;
            box-shadow: 0 20px 60px rgba(0, 0, 0, 0.5);
        }
        .auth-title {
            font-size: 2rem;
            font-weight: 900;
            background: linear-gradient(90deg, #38BDF8, #818CF8);
            -webkit-background-clip: text;
            -webkit-text-fill-color: transparent;
            text-align: center;
            margin-bottom: 0.5rem;
        }
        .auth-subtitle {
            text-align: center;
            color: #94A3B8;
            margin-bottom: 2rem;
            font-size: 0.95rem;
        }
        </style>
    """, unsafe_allow_html=True)
    
    col1, col2, col3 = st.columns([1, 2, 1])
    
    with col2:
        st.markdown("<div class='auth-title'>⚡ Family Dashboard</div>", unsafe_allow_html=True)
        
        # Tab selection
        tab1, tab2, tab3 = st.tabs(["🔐 Login", "📝 Sign Up", "🔑 Reset Password"])
        
        # ─── LOGIN TAB ───
        with tab1:
            st.markdown("<div class='auth-subtitle'>Welcome Back!</div>", unsafe_allow_html=True)
            
            with st.form("login_form"):
                username = st.text_input("👤 Username", placeholder="Enter your username")
                password = st.text_input("🔐 Password", type="password", placeholder="Enter your password")
                
                if st.form_submit_button("🚀 Login", use_container_width=True):
                    if not username or not password:
                        st.error("❌ Please enter both username and password")
                    elif verify_credentials(username, password):
                        st.session_state.authenticated = True
                        st.session_state.username = username
                        update_last_login(username)
                        st.success("✅ Login successful! Redirecting...")
                        st.balloons()
                        st.rerun()
                    else:
                        st.error("❌ Invalid credentials. Please try again.")
            
            st.info("💡 Demo Account: username='admin', password='admin123'")
        
        # ─── SIGN UP TAB ───
        with tab2:
            st.markdown("<div class='auth-subtitle'>Create Your Account</div>", unsafe_allow_html=True)
            
            with st.form("signup_form"):
                new_username = st.text_input("👤 Choose Username", placeholder="min 4 characters")
                new_email = st.text_input("📧 Email Address", placeholder="your@email.com")
                new_password = st.text_input("🔐 Password", type="password", placeholder="min 6 characters")
                confirm_password = st.text_input("🔐 Confirm Password", type="password")
                
                if st.form_submit_button("✨ Create Account", use_container_width=True):
                    # Validation
                    if not all([new_username, new_email, new_password, confirm_password]):
                        st.error("❌ All fields are required")
                    elif len(new_username) < 4:
                        st.error("❌ Username must be at least 4 characters")
                    elif len(new_password) < 6:
                        st.error("❌ Password must be at least 6 characters")
                    elif new_password != confirm_password:
                        st.error("❌ Passwords do not match")
                    elif "@" not in new_email:
                        st.error("❌ Invalid email format")
                    elif user_exists(new_username, new_email):
                        st.error("❌ Username or email already exists")
                    else:
                        if create_user(new_username, new_email, new_password):
                            st.success("✅ Account created successfully! Please login.")
                            st.info("📌 Redirecting to login...")
                        else:
                            st.error("❌ Error creating account")
        
        # ─── PASSWORD RESET TAB ───
        with tab3:
            st.markdown("<div class='auth-subtitle'>Reset Your Password</div>", unsafe_allow_html=True)
            
            with st.form("reset_form"):
                reset_username = st.text_input("👤 Enter your username", placeholder="Your username")
                reset_email = st.text_input("📧 Enter your email", placeholder="Your email")
                new_reset_password = st.text_input("🔐 New Password", type="password", placeholder="min 6 characters")
                confirm_reset_password = st.text_input("🔐 Confirm Password", type="password")
                
                if st.form_submit_button("🔄 Reset Password", use_container_width=True):
                    # Validation
                    if not all([reset_username, reset_email, new_reset_password, confirm_reset_password]):
                        st.error("❌ All fields are required")
                    elif len(new_reset_password) < 6:
                        st.error("❌ Password must be at least 6 characters")
                    elif new_reset_password != confirm_reset_password:
                        st.error("❌ Passwords do not match")
                    else:
                        # Verify user credentials
                        conn = get_auth_connection()
                        cursor = conn.cursor()
                        cursor.execute("SELECT * FROM users WHERE username = ? AND email = ?", (reset_username, reset_email))
                        user = cursor.fetchone()
                        conn.close()
                        
                        if user:
                            if update_password(reset_username, new_reset_password):
                                st.success("✅ Password reset successfully! Please login with your new password.")
                                st.balloons()
                            else:
                                st.error("❌ Error resetting password")
                        else:
                            st.error("❌ Username and email do not match our records")

# ═══════════════════════════════════════════════════════════════
# MAIN DASHBOARD (After Login)
# ═══════════════════════════════════════════════════════════════

def show_dashboard():
    """Display the main dashboard"""
    
    # ─── PAGE SETUP ───
    current_user = st.session_state.username
    
    # Theme configuration
    if st.session_state.theme_mode == "dark":
        bg_color = "#0F172A"
        text_color = "#F8FAFC"
        plotly_template = "plotly_dark"
    else:
        bg_color = "#F8FAFC"
        text_color = "#0F172A"
        plotly_template = "plotly"
    
    st.set_page_config(
        page_title=f"{current_user} Pro Dashboard",
        page_icon="⚡",
        layout="wide",
        initial_sidebar_state="expanded"
    )
    
    st.markdown(f"""
        <style>
        .stApp {{
            background-color: {bg_color};
            color: {text_color};
        }}
        .main-header {{
            font-size: 2.5rem;
            font-weight: 900;
            background: linear-gradient(90deg, #38BDF8, #818CF8, #C084FC);
            -webkit-background-clip: text;
            -webkit-text-fill-color: transparent;
            text-align: center;
            margin-bottom: 0.2rem;
        }}
        .sub-header {{
            font-size: 0.95rem;
            color: #94A3B8;
            text-align: center;
            margin-bottom: 1.5rem;
        }}
        .clock-card {{
            background: linear-gradient(135deg, rgba(30, 41, 59, 0.9), rgba(15, 23, 42, 0.9));
            border: 1px solid rgba(56, 189, 248, 0.2);
            color: #F8FAFC;
            border-radius: 14px;
            padding: 18px;
            text-align: center;
            box-shadow: 0 10px 25px -5px rgba(0, 0, 0, 0.3);
        }}
        .clock-time {{
            font-size: 2.1rem;
            font-weight: 800;
            color: #38BDF8;
            letter-spacing: 1px;
            margin: 6px 0;
        }}
        </style>
    """, unsafe_allow_html=True)
    
    # ─── SIDEBAR ───
    with st.sidebar:
        st.markdown("## 👤 **User Profile**")
        st.info(f"**Logged in as:** `{current_user}`\n\n💾 **Storage:** SQLite Engine")
        
        st.divider()
        st.markdown("### ⚙️ **Account Settings**")
        
        col1, col2 = st.columns(2)
        with col1:
            if st.button("🔑 Change Password", use_container_width=True):
                st.session_state.show_password_change = True
        with col2:
            theme_btn = "🌙 Dark" if st.session_state.theme_mode == "light" else "☀️ Light"
            if st.button(theme_btn, use_container_width=True):
                st.session_state.theme_mode = "light" if st.session_state.theme_mode == "dark" else "dark"
                st.rerun()
        
        if st.button("🚪 Logout", use_container_width=True, type="secondary"):
            st.session_state.authenticated = False
            st.session_state.username = None
            st.rerun()
        
        st.divider()
        if st.button("🔄 Refresh Data", use_container_width=True):
            st.rerun()
    
    # ─── PASSWORD CHANGE MODAL ───
    if st.session_state.get("show_password_change", False):
        st.markdown("## 🔑 Change Your Password")
        
        with st.form("change_password_form"):
            current_pass = st.text_input("Current Password", type="password")
            new_pass = st.text_input("New Password", type="password", placeholder="min 6 characters")
            confirm_pass = st.text_input("Confirm New Password", type="password")
            
            col1, col2 = st.columns(2)
            with col1:
                if st.form_submit_button("💾 Update Password", use_container_width=True):
                    if not all([current_pass, new_pass, confirm_pass]):
                        st.error("❌ All fields required")
                    elif not verify_credentials(current_user, current_pass):
                        st.error("❌ Current password is incorrect")
                    elif len(new_pass) < 6:
                        st.error("❌ New password must be at least 6 characters")
                    elif new_pass != confirm_pass:
                        st.error("❌ Passwords do not match")
                    else:
                        if update_password(current_user, new_pass):
                            st.success("✅ Password updated successfully!")
                            st.session_state.show_password_change = False
                            st.rerun()
                        else:
                            st.error("❌ Error updating password")
            
            with col2:
                if st.form_submit_button("❌ Cancel", use_container_width=True):
                    st.session_state.show_password_change = False
                    st.rerun()
        
        st.divider()
    
    # ─── DASHBOARD HEADER ───
    st.markdown(f"<div class='main-header'>⚡ {current_user.title()}'s Pro Productivity Dashboard</div>", unsafe_allow_html=True)
    st.markdown("<div class='sub-header'>Family To-Do Tracker, Monthly & Yearly Financial Analytics & Alarms</div>", unsafe_allow_html=True)
    
    # ─── MAIN TABS ───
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
    
    # DATABASE FUNCTIONS
    # (Keep all the original database functions from previous code)
    DB_FILE = "dashboard.db"
    
    def get_db_connection():
        conn = sqlite3.connect(DB_FILE, check_same_thread=False)
        conn.row_factory = sqlite3.Row
        return conn
    
    def init_db():
        conn = get_db_connection()
        cursor = conn.cursor()
        
        cursor.execute("""
            CREATE TABLE IF NOT EXISTS groceries (
                id INTEGER PRIMARY KEY AUTOINCREMENT,
                item TEXT NOT NULL,
                category TEXT NOT NULL,
                cost REAL NOT NULL,
                quantity TEXT,
                date TEXT NOT NULL,
                notes TEXT,
                month_year TEXT NOT NULL DEFAULT '2026-07',
                year TEXT NOT NULL DEFAULT '2026'
            )
        """)
        
        cursor.execute("""
            CREATE TABLE IF NOT EXISTS trainings (
                id INTEGER PRIMARY KEY AUTOINCREMENT,
                training TEXT NOT NULL,
                start_date TEXT NOT NULL,
                end_date TEXT NOT NULL,
                status TEXT NOT NULL,
                notes TEXT,
                assigned_to TEXT NOT NULL DEFAULT 'Admin'
            )
        """)
        
        cursor.execute("""
            CREATE TABLE IF NOT EXISTS bills (
                id INTEGER PRIMARY KEY AUTOINCREMENT,
                bill TEXT NOT NULL,
                category TEXT NOT NULL,
                amount REAL NOT NULL,
                status TEXT NOT NULL,
                due_date TEXT NOT NULL,
                notes TEXT,
                month_year TEXT NOT NULL DEFAULT '2026-07',
                year TEXT NOT NULL DEFAULT '2026'
            )
        """)
        
        cursor.execute("""
            CREATE TABLE IF NOT EXISTS notes (
                id INTEGER PRIMARY KEY AUTOINCREMENT,
                title TEXT NOT NULL,
                category TEXT NOT NULL,
                content TEXT,
                timestamp TEXT NOT NULL
            )
        """)

        cursor.execute("""
            CREATE TABLE IF NOT EXISTS todos (
                id INTEGER PRIMARY KEY AUTOINCREMENT,
                task TEXT NOT NULL,
                person TEXT NOT NULL,
                priority TEXT NOT NULL,
                status TEXT NOT NULL,
                due_date TEXT NOT NULL,
                notes TEXT
            )
        """)

        cursor.execute("""
            CREATE TABLE IF NOT EXISTS alarms (
                id INTEGER PRIMARY KEY AUTOINCREMENT,
                title TEXT NOT NULL,
                alert_time TEXT NOT NULL,
                status TEXT NOT NULL DEFAULT 'Active'
            )
        """)
        
        conn.commit()
        
        # Seed data
        cursor.execute("SELECT COUNT(*) FROM groceries")
        if cursor.fetchone()[0] == 0:
            indian_groceries = [
                ('Aashirvaad Whole Wheat Atta', 'Grains & Atta', 320.0, '5 kg', '2025-06-15', '2025 June stock', '2025-06', '2025'),
                ('India Gate Basmati Rice', 'Grains & Atta', 1250.0, '10 kg', '2025-12-20', '2025 Dec stock', '2025-12', '2025'),
                ('Toor Dal (Arhar Dal)', 'Pulses & Dals', 160.0, '1 kg', '2026-07-21', 'Essential dal', '2026-07', '2026'),
                ('Amul Taaza Milk', 'Dairy', 68.0, '1 Liter', '2026-07-24', 'Daily milk supply', '2026-07', '2026')
            ]
            cursor.executemany("INSERT INTO groceries (item, category, cost, quantity, date, notes, month_year, year) VALUES (?, ?, ?, ?, ?, ?, ?, ?)", indian_groceries)
        
        cursor.execute("SELECT COUNT(*) FROM todos")
        if cursor.fetchone()[0] == 0:
            todo_data = [
                ('Complete AWS S3 & IAM Module Practice', current_user.capitalize(), 'High', 'In Progress', '2026-07-28', 'Target 2 hours daily'),
                ('Weekly Grocery Planning', 'Family', 'High', 'Pending', '2026-07-26', 'Order vegetables'),
                ('Pay Monthly Bills', current_user.capitalize(), 'Medium', 'Pending', '2026-08-01', 'Transfer funds')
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
    
    # Load data
    groceries_df = load_data("groceries")
    trainings_df = load_data("trainings")
    bills_df = load_data("bills")
    notes_df = load_data("notes")
    todos_df = load_data("todos")
    alarms_df = load_data("alarms")
    
    # ─── TAB 1: TO-DO LIST ───
    with tab_todo:
        st.subheader(f"✅ Family To-Do List & Status Tracker")
        
        if not todos_df.empty:
            col_t1, col_t2 = st.columns(2)
            col_t1.metric("Total Tasks", len(todos_df))
            col_t2.metric("Completed Tasks", len(todos_df[todos_df["status"] == "Completed"]))

        st.divider()

        with st.expander("🔍 Filter To-Do List", expanded=True):
            f_col1, f_col2 = st.columns(2)
            sel_status = f_col1.multiselect("Filter Status", ["Pending", "In Progress", "Completed"], default=["Pending", "In Progress"])
            task_query = f_col2.text_input("Search Task / Notes", "")

        filtered_todos = todos_df.copy()
        if not filtered_todos.empty:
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
                assigned_person = st.selectbox("Assign To", ["Personal", "Family", "Work"])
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
                        st.success(f"Added task!")
                        st.rerun()

        with col_b:
            st.markdown(f"##### 📋 Live Interactive To-Do Register ({len(filtered_todos)} items)")
            if not filtered_todos.empty:
                edited_todos = st.data_editor(
                    filtered_todos,
                    num_rows="dynamic",
                    use_container_width=True,
                    column_config={
                        "priority": st.column_config.SelectboxColumn("Priority", options=["High", "Medium", "Low"]),
                        "status": st.column_config.SelectboxColumn("Status", options=["Pending", "In Progress", "Completed"]),
                        "notes": st.column_config.TextColumn("Notes / Status Updates")
                    },
                    key="todo_editor_db"
                )
                
                if st.button("💾 Save Status Updates & Notes", key="save_todo_changes", use_container_width=True):
                    save_df_to_db(edited_todos, "todos")
                    st.success("To-Do list updated!")
                    st.rerun()
    
    # ─── TAB 2: GROCERIES ───
    with tab_groc:
        st.subheader("🛒 Household Groceries Tracker")
        
        with st.expander("🔍 Filter & Search Groceries Database", expanded=True):
            f_col1, f_col2, f_col3 = st.columns(3)
            all_months = ["All Months"] + sorted(list(groceries_df["month_year"].unique())) if "month_year" in groceries_df.columns else ["All Months"]
            sel_month = f_col1.selectbox("Filter Month", options=all_months)
            all_categories = list(groceries_df["category"].unique()) if not groceries_df.empty else []
            selected_cats = f_col2.multiselect("Filter Category", options=all_categories, default=all_categories)
            search_item = f_col3.text_input("Search Item", "")

        filtered_groc = groceries_df.copy()
        if not filtered_groc.empty:
            if sel_month != "All Months":
                filtered_groc = filtered_groc[filtered_groc["month_year"] == sel_month]
            if selected_cats:
                filtered_groc = filtered_groc[filtered_groc["category"].isin(selected_cats)]
            if search_item:
                filtered_groc = filtered_groc[filtered_groc["item"].str.contains(search_item, case=False, na=False)]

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
                        st.success(f"Saved '{item}'!")
                        st.rerun()

        with col_b:
            st.markdown(f"##### ✏️ Grocery Inventory ({len(filtered_groc)} items)")
            if not filtered_groc.empty:
                edited_groc = st.data_editor(filtered_groc, num_rows="dynamic", use_container_width=True, key="grocery_editor_db")
                if st.button("💾 Save Table Updates", key="save_groc_changes"):
                    save_df_to_db(edited_groc, "groceries")
                    st.success("Grocery records updated!")
                    st.rerun()
    
    # ─── TAB 3: WORKSPACE ───
    with tab_office:
        st.subheader("💼 Cloud Learning & Training Tracker")
        col1, col2 = st.columns([1, 2])
        
        with col1:
            st.markdown("##### ➕ Schedule Training")
            with st.form("office_form", clear_on_submit=True):
                training_name = st.text_input("Training / Task Title")
                start_d = st.date_input("Start Date", datetime.now())
                end_d = st.date_input("End Date", datetime.now() + timedelta(days=14))
                status = st.selectbox("Status", ["Upcoming", "In Progress", "Completed"])
                notes = st.text_area("Learning Objectives / Notes")
                
                if st.form_submit_button("💾 Save Training Task", use_container_width=True):
                    if training_name:
                        conn = get_db_connection()
                        cursor = conn.cursor()
                        cursor.execute(
                            "INSERT INTO trainings (training, assigned_to, start_date, end_date, status, notes) VALUES (?, ?, ?, ?, ?, ?)",
                            (training_name, current_user, str(start_d), str(end_d), status, notes)
                        )
                        conn.commit()
                        conn.close()
                        st.success(f"Task '{training_name}' logged!")
                        st.rerun()

        with col2:
            st.markdown(f"##### 📌 Training Register ({len(trainings_df)} items)")
            if not trainings_df.empty:
                edited_trainings = st.data_editor(trainings_df, num_rows="dynamic", use_container_width=True)
                if st.button("💾 Save Updates", key="save_trainings_changes"):
                    save_df_to_db(edited_trainings, "trainings")
                    st.success("Training database updated!")
                    st.rerun()
    
    # ─── TAB 4: PERSONAL FINANCE ───
    with tab_personal:
        st.subheader("💳 Household Expenses & Utility Tracker")
        
        col1, col2 = st.columns([1, 2])
        
        with col1:
            st.markdown("##### ➕ Register Bill")
            with st.form("bill_form", clear_on_submit=True):
                b_name = st.text_input("Expense Title")
                b_cat = st.selectbox("Category", ["Utilities", "Rent & Housing", "Subscriptions", "Insurance", "Other"])
                b_amt = st.number_input("Amount (₹)", min_value=0.0, step=100.0, value=1500.0)
                b_status = st.selectbox("Status", ["Pending", "Paid"])
                b_due = st.date_input("Due Date", datetime.now() + timedelta(days=7))
                b_notes = st.text_input("Notes", "Monthly recurring")
                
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
                        st.success(f"Bill saved!")
                        st.rerun()

        with col2:
            st.markdown(f"##### 📑 Financial Ledger ({len(bills_df)} items)")
            if not bills_df.empty:
                edited_bills = st.data_editor(bills_df, num_rows="dynamic", use_container_width=True)
                if st.button("💾 Save Updates", key="save_bills_changes"):
                    save_df_to_db(edited_bills, "bills")
                    st.success("Bills updated!")
                    st.rerun()
    
    # ─── TAB 5: WORLD CLOCK ───
    with tab_clock:
        st.subheader("⏰ World Clock & Alarm Manager")
        
        utc_now = datetime.now(timezone.utc)
        zones = {
            "🇮🇳 IST": utc_now + timedelta(hours=5, minutes=30),
            "🇺🇸 PST": utc_now - timedelta(hours=7),
            "🇺🇸 EST": utc_now - timedelta(hours=4),
            "🇬🇧 GMT": utc_now,
            "🇯🇵 JST": utc_now + timedelta(hours=9)
        }

        c1, c2, c3 = st.columns(3)
        cols = [c1, c2, c3]
        
        for idx, (label, tz_time) in enumerate(zones.items()):
            with cols[idx % 3]:
                st.markdown(f"""
                    <div class='clock-card'>
                        <h4 style='margin:0;'>{label}</h4>
                        <div class='clock-time'>{tz_time.strftime('%H:%M:%S')}</div>
                        <p style='color:#94A3B8; margin:0;'>{tz_time.strftime('%A, %b %d')}</p>
                    </div>
                """, unsafe_allow_html=True)
    
    # ─── TAB 6: WEATHER ───
    with tab_weather:
        st.subheader("🌤️ Real-Time Weather Forecast")
        
        cities = {"Hyderabad": {"lat": 17.3850, "lon": 78.4867}, "Bengaluru": {"lat": 12.9716, "lon": 77.5946}}
        selected_city = st.selectbox("Select City", list(cities.keys()))
        coords = cities[selected_city]
        
        try:
            url = f"https://api.open-meteo.com/v1/forecast?latitude={coords['lat']}&longitude={coords['lon']}&current_weather=true"
            res = requests.get(url, timeout=5).json()
            if "current_weather" in res:
                curr = res["current_weather"]
                col1, col2, col3 = st.columns(3)
                col1.metric("🌡️ Temperature", f"{curr['temperature']} °C")
                col2.metric("💨 Wind Speed", f"{curr['windspeed']} km/h")
                col3.metric("📊 Weather Code", f"#{curr['weathercode']}")
        except Exception as e:
            st.error(f"Could not fetch weather: {e}")
    
    # ─── TAB 7: NOTES ───
    with tab_notes:
        st.subheader("📝 Personal Vault & Notes")
        
        n_col1, n_col2 = st.columns([1, 2])
        
        with n_col1:
            st.markdown("##### ➕ Create Note")
            with st.form("note_form", clear_on_submit=True):
                n_title = st.text_input("Note Title")
                n_cat = st.selectbox("Category", ["Work", "Personal", "Ideas", "Urgent"])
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
                        st.success(f"Note saved!")
                        st.rerun()

        with n_col2:
            st.markdown("##### 🔍 Vault Notes")
            conn = get_db_connection()
            notes_rows = conn.cursor().execute("SELECT * FROM notes ORDER BY id DESC").fetchall()
            conn.close()
            
            if notes_rows:
                for row in notes_rows:
                    with st.expander(f"📌 {row['title']} [{row['category']}]"):
                        st.write(row["content"])
    
    # ─── TAB 8: ANALYTICS ───
    with tab_dash:
        st.subheader("📊 Master Analytics & Insights")
        
        tot_groc = groceries_df["cost"].sum() if not groceries_df.empty else 0.0
        tot_bills = bills_df["amount"].sum() if not bills_df.empty else 0.0
        pending_bills = bills_df[bills_df["status"] == "Pending"]["amount"].sum() if not bills_df.empty else 0.0
        active_todos = len(todos_df[todos_df["status"] != "Completed"]) if not todos_df.empty else 0
        
        col1, col2, col3, col4 = st.columns(4)
        col1.metric("🛒 Groceries", f"₹ {tot_groc:,.2f}")
        col2.metric("💳 Bills", f"₹ {tot_bills:,.2f}")
        col3.metric("⏳ Pending", f"₹ {pending_bills:,.2f}")
        col4.metric("✅ Active Tasks", active_todos)
        
        st.divider()
        
        if not groceries_df.empty:
            fig_groc = px.pie(groceries_df, values="cost", names="category", hole=0.45, template=plotly_template)
            st.plotly_chart(fig_groc, use_container_width=True)

# ═══════════════════════════════════════════════════════════════
# MAIN FLOW
# ═══════════════════════════════════════════════════════════════

if __name__ == "__main__":
    if st.session_state.authenticated:
        show_dashboard()
    else:
        show_login_page()
