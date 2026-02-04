import streamlit as st
import pandas as pd
import plotly.express as px
from database import Database
from book import Book
from member import Member
from transaction import Transaction
from report import Report

# Page configuration
st.set_page_config(
    page_title="Library Management System",
    page_icon="📚",
    layout="wide",
    initial_sidebar_state="expanded"
)

# Initialize session state and managers
@st.cache_resource
def get_managers():
    try:
        db = Database()
        db.create_tables()
        return {
            'db': db,
            'book': Book(),
            'member': Member(),
            'transaction': Transaction(),
            'report': Report()
        }
    except Exception as e:
        st.error(f"Initialization error: {e}")
        return None

managers = get_managers()

if not managers:
    st.stop()

# Helper accessors
book_mgr = managers['book']
member_mgr = managers['member']
trans_mgr = managers['transaction']
report_mgr = managers['report']

# Sidebar Navigation
st.sidebar.title("📚 Library System")
page = st.sidebar.radio("Navigate", 
    ["Dashboard", "Books", "Members", "Transactions", "Reports"])

# --- DASHBOARD ---
if page == "Dashboard":
    st.title("📊 Dashboard")
    
    stats = report_mgr.get_library_statistics()
    # stats format: [(label, value), ...]
    
    col1, col2, col3, col4 = st.columns(4)
    
    if stats:
        with col1:
            st.metric("Total Books", stats[0][1])
        with col2:
            st.metric("Total Members", stats[3][1])
        with col3:
            st.metric("Active Loans", stats[5][1])
        with col4:
            st.metric("Overdue Books", stats[6][1])

        st.subheader("📚 Quick Stats")
        col_a, col_b = st.columns(2)
        
        with col_a:
            st.info(f"Available Copies: {stats[2][1]}")
        with col_b:
            st.info(f"Total Fines Due: {stats[7][1]}")
    else:
        st.warning("Could not load statistics.")

# --- BOOKS ---
elif page == "Books":
    st.title("📖 Book Management")
    
    tab1, tab2 = st.tabs(["Search & View", "Add Book"])
    
    with tab1:
        st.subheader("Book Inventory")
        search_term = st.text_input("Search by Title, Author, or ISBN")
        if search_term:
            books = book_mgr.search_books(search_term)
        else:
            books = book_mgr.get_all_books()
            
        if books:
            df = pd.DataFrame(books, columns=[
                'ID', 'Title', 'Author', 'ISBN', 'Category', 
                'Total Copies', 'Available', 'Year'
            ])
            st.dataframe(df, use_container_width=True)
            
            # Management Actions
            st.divider()
            with st.expander("Delete Book"):
                book_id_to_del = st.number_input("Enter Book ID to Delete", min_value=1, step=1)
                if st.button("Delete Book", type="primary"):
                    if book_mgr.delete_book(book_id_to_del):
                        st.success(f"Book ID {book_id_to_del} deleted.")
                        st.rerun()
                    else:
                        st.error("Could not delete book. It might be currently borrowed.")
        else:
            st.info("No books found.")
            
    with tab2:
        st.subheader("Add New Book")
        with st.form("add_book_form"):
            new_title = st.text_input("Title")
            new_author = st.text_input("Author")
            new_isbn = st.text_input("ISBN")
            new_category = st.selectbox("Category", 
                ["Fiction", "Non-Fiction", "Science", "History", "Technology", "Arts", "Other"])
            new_copies = st.number_input("Number of Copies", min_value=1, value=1)
            new_year = st.number_input("Publication Year", min_value=1000, max_value=2100, step=1, value=2024)
            
            submit = st.form_submit_button("Add Book")
            
            if submit:
                if new_title and new_author and new_isbn:
                    if book_mgr.add_book(new_title, new_author, new_isbn, new_category, new_copies, new_year):
                        st.success(f"Book '{new_title}' added successfully!")
                    else:
                        st.error("Failed to add book. ISBN might already exist.")
                else:
                    st.warning("Please fill in all required fields.")

# --- MEMBERS ---
elif page == "Members":
    st.title("👤 Member Management")
    
    tab1, tab2 = st.tabs(["Member List", "Register Member"])
    
    with tab1:
        st.subheader("Registered Members")
        search_member = st.text_input("Search Member by Name/Email/Phone")
        if search_member:
            members = member_mgr.search_members(search_member)
        else:
            members = member_mgr.get_all_members()

        if members:
            # Handle variable column count if necessary, but get_all_members returns 7
            try:
                df = pd.DataFrame(members, columns=[
                    'ID', 'Name', 'Email', 'Phone', 'Join Date', 'Status', 'Books Borrowed'
                ])
                st.dataframe(df, use_container_width=True)
            except ValueError:
                 # Fallback if columns don't match
                 st.dataframe(members)
            
            st.divider()
            with st.expander("Delete Member"):
                mid_del = st.number_input("Member ID to Delete", min_value=1)
                if st.button("Delete Member", type="primary"):
                    if member_mgr.delete_member(mid_del):
                        st.success(f"Member ID {mid_del} deleted.")
                        st.rerun()
                    else:
                        st.error("Cannot delete member. Returns pending?")
        else:
            st.info("No members found.")
            
    with tab2:
        st.subheader("New Membership")
        with st.form("add_member"):
            m_name = st.text_input("Full Name")
            m_email = st.text_input("Email")
            m_phone = st.text_input("Phone Number")
            m_type = st.selectbox("Membership Type", ["Regular", "Premium", "Student"])
            
            sub = st.form_submit_button("Register Member")
            
            if sub:
                if m_name and m_email:
                    if member_mgr.add_member(m_name, m_email, m_phone, m_type):
                        st.success(f"Member '{m_name}' registered!")
                    else:
                        st.error("Registration failed. Email might be duplicate.")
                else:
                    st.warning("Name and Email are required.")

# --- TRANSACTIONS ---
elif page == "Transactions":
    st.title("💳 Circulation Desk")
    
    mode = st.radio("Mode", ["Issue Book", "Return Book", "All Active Loans"], horizontal=True)
    
    if mode == "Issue Book":
        col1, col2 = st.columns(2)
        
        # We need to manage state for selections
        if 'selected_member_id' not in st.session_state:
            st.session_state.selected_member_id = None
        if 'selected_book_id' not in st.session_state:
            st.session_state.selected_book_id = None
            
        with col1:
            st.subheader("Select Member")
            m_search = st.text_input("Search Member Name", key="m_search")
            if m_search:
                m_results = member_mgr.search_members(m_search)
                if m_results:
                    m_opts = {f"{m[1]} ({m[2]})": m[0] for m in m_results}
                    sel_m = st.selectbox("Choose Member", list(m_opts.keys()), key="sel_m")
                    st.session_state.selected_member_id = m_opts[sel_m]
                else:
                    st.warning("No member found.")
            
        with col2:
            st.subheader("Select Book")
            b_search = st.text_input("Search Book Title", key="b_search")
            if b_search:
                b_results = book_mgr.search_books(b_search)
                avail_books = [b for b in b_results if b[6] > 0]
                if avail_books:
                    b_opts = {f"{b[1]} by {b[2]}": b[0] for b in avail_books}
                    sel_b = st.selectbox("Choose Book", list(b_opts.keys()), key="sel_b")
                    st.session_state.selected_book_id = b_opts[sel_b]
                else:
                    st.warning("No available books.")
        
        st.divider()
        if st.button("Confirm Issue", type="primary"):
             if st.session_state.selected_member_id and st.session_state.selected_book_id:
                if trans_mgr.issue_book(st.session_state.selected_book_id, st.session_state.selected_member_id):
                    st.success("Book issued successfully!")
                    
                else:
                    st.error("Failed to issue. Check member limit or book availability.")
             else:
                 st.error("Please select both a member and a book.")

    elif mode == "Return Book":
        st.subheader("Return Process")
        loans = trans_mgr.get_active_transactions()
        if loans:
            # loans: transaction_id, book_title, member_name, issue_date, due_date
            loan_opts = {f"#{l[0]} - {l[1]} ({l[2]}) Due: {l[4]}": l[0] for l in loans}
            sel_loan_label = st.selectbox("Select Active Loan", list(loan_opts.keys()))
            sel_loan_id = loan_opts[sel_loan_label]
            
            # Check fine preview
            fine = trans_mgr.calculate_fine(sel_loan_id)
            if fine > 0:
                st.error(f"⚠️ Overdue! Calculated Fine: ${fine:.2f}")
            else:
                st.success("No fine applicable.")
                
            if st.button("Confirm Return", type="primary"):
                if trans_mgr.return_book(sel_loan_id):
                    st.success("Book returned successfully!")
                    st.rerun()
                else:
                    st.error("Error processing return.")
        else:
            st.info("No active loans to return.")

    elif mode == "All Active Loans":
        st.subheader("Current Active Loans")
        loans = trans_mgr.get_active_transactions()
        if loans:
            df = pd.DataFrame(loans, columns=['Trans ID', 'Book Title', 'Member', 'Issue Date', 'Due Date'])
            st.dataframe(df, use_container_width=True)
        else:
            st.info("No books are currently issued.")

# --- REPORTS ---
elif page == "Reports":
    st.title("📈 Detailed Reports")
    
    r_type = st.selectbox("Select Report", 
        ["Popular Books", "Overdue Books", "Category Distribution", "Top Members"])
    
    if r_type == "Popular Books":
        data = report_mgr.get_popular_books()
        if data:
            df = pd.DataFrame(data, columns=['ID', 'Title', 'Author', 'Borrow Count'])
            st.bar_chart(df.set_index('Title')['Borrow Count'])
            st.dataframe(df)
            
    elif r_type == "Overdue Books":
        data = report_mgr.get_overdue_books()
        if data:
            # data: trans_id, title, member, email, issue, due, days_over, fine
            df = pd.DataFrame(data, columns=['ID', 'Book', 'Member', 'Email', 'Issue Date', 'Due Date', 'Days Overdue', 'Fine'])
            st.dataframe(df)
        else:
            st.success("No overdue books!")
            
    elif r_type == "Category Distribution":
        data = report_mgr.get_category_distribution()
        if data:
            # data: category, count
            df = pd.DataFrame(data, columns=['Category', 'Count'])
            fig = px.pie(df, values='Count', names='Category', title='Book Categories')
            st.plotly_chart(fig)
            
    elif r_type == "Top Members":
        data = report_mgr.get_top_members()
        if data:
             # data: id, name, email, books_borrowed, last_borrowed
            df = pd.DataFrame(data, columns=['ID', 'Name', 'Email', 'Books Borrowed', 'Last Borrowed'])
            st.bar_chart(df.set_index('Name')['Books Borrowed'])
            st.dataframe(df)