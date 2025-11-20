import streamlit as st 
import pandas as pd
import plotly.express as px
import matplotlib.pyplot as plt

# ---------------- APP CONFIG ----------------
st.set_page_config(page_title="💰 Smart Expense Classifier", layout="wide")

# ---------------- FUNCTIONS ----------------
def load_file(file, skiprows=0):
    """Load CSV or Excel file into a DataFrame"""
    if file.name.endswith('.csv'):
        df = pd.read_csv(file, skiprows=skiprows)
    elif file.name.endswith('.xlsx'):
        df = pd.read_excel(file, skiprows=skiprows)
    else:
        st.error("Unsupported file type. Please upload CSV or Excel.")
        return None
    return df

def data_cleaning(df, desc_col, amt_col, date_col=None):
    df[desc_col] = df[desc_col].astype(str).str.strip().str.lower()
    df[amt_col] = pd.to_numeric(df[amt_col], errors='coerce')
    if date_col:
        df[date_col] = pd.to_datetime(df[date_col], errors='coerce')
    df = df.dropna(subset=[amt_col])
    df = df[df[amt_col] > 0]  # Only expenses
    df = df.drop_duplicates()
    return df

def classify_expenses(df, desc_col):
    categories = {
        'Food': ['zomato', 'swiggy', 'restaurant', 'food', 'cafe', 'pizza', 'hotel', 'eatery', 'snack', 'dining'],
        'Travel': ['uber', 'ola', 'fuel', 'petrol', 'diesel', 'train', 'flight', 'bus', 'irctc', 'booking', 'taxi', 'cab'],
        'Shopping': ['amazon', 'flipkart', 'myntra', 'ajio', 'dmart', 'reliance', 'bigbazaar', 'store', 'shop', 'mall', 'bazaar', 'mart'],
        'Bills': ['electricity', 'mobile', 'internet', 'bill', 'recharge', 'vodafone', 'airtel', 'jio', 'bsnl', 'tataplay', 'tatasky'],
        'Rent': ['rent', 'flat', 'house', 'landlord'],
        'Entertainment': ['netflix', 'spotify', 'movie', 'cinema', 'bookmyshow', 'prime', 'hotstar', 'gaana', 'youtube'],
        'Groceries': ['grocery', 'supermarket', 'vegetable', 'fruit', 'milk', 'dairy', 'kirana', 'more store', 'reliance fresh', 'bigbasket'],
        'Medical': ['pharma', 'chemist', 'hospital', 'doctor', 'clinic', 'medicine', 'apollo', 'medplus', 'lab'],
        'Education': ['fee', 'school', 'college', 'course', 'udemy', 'coursera', 'byjus', 'academy'],
        'Other': []
    }

    def classify(desc):
        desc = str(desc).lower()
        for cat, keywords in categories.items():
            for word in keywords:
                if word in desc:
                    return cat
        if any(x in desc for x in ['upi', 'imps', 'neft', 'transfer', 'debit', 'credit']):
            return 'Transfer/UPI'
        return 'Other'

    df['Category'] = df[desc_col].apply(classify)

    other_count = df['Category'].value_counts().get('Other', 0)
    if other_count > len(df) * 0.5:
        st.warning("⚠️ Most entries fell under 'Other'. You may need to add more keywords or check your description column.")
    
    return df

def summarize_expenses(df, amt_col):
    summary = df.groupby('Category')[amt_col].sum().reset_index()
    summary = summary.sort_values(by=amt_col, ascending=False)
    summary['Percentage'] = (summary[amt_col] / summary[amt_col].sum() * 100).round(2)
    return summary

def monthly_trends(df, date_col, amt_col):
    df['Month'] = df[date_col].dt.to_period('M')
    monthly_summary = df.groupby(['Month', 'Category'])[amt_col].sum().unstack(fill_value=0)
    return monthly_summary

# ---------------- SIDEBAR ----------------
st.sidebar.title("💰 Options")
uploaded_file = st.sidebar.file_uploader("Upload your bank statement", type=["csv", "xlsx"])
skip = st.sidebar.number_input("Skip header rows", min_value=0, max_value=20, value=9)
show_chart = st.sidebar.multiselect("Charts to display", ['Pie', 'Bar', 'Monthly Trend'], default=['Pie', 'Bar'])

# ---------------- APP TITLE ----------------
st.title("💰 Smart Expense Classifier")
st.write("Interactive workflow: **upload → clean → classify → visualize → download**.")

# ---------------- MAIN ----------------
if uploaded_file is not None:
    df_raw = load_file(uploaded_file, skiprows=skip)
    if df_raw is not None:
        df_raw.columns = df_raw.columns.map(str)
        st.header("📄 Raw Bank Statement")
        st.dataframe(df_raw.head(10))

        # Auto-detect key columns
        desc_col = next((c for c in df_raw.columns if any(k in c.lower() for k in ['desc', 'particular', 'narration'])), None)
        amt_col = next((c for c in df_raw.columns if any(k in c.lower() for k in ['amount', 'debit', 'withdraw'])), None)
        date_col = next((c for c in df_raw.columns if 'date' in c.lower()), None)

        if not desc_col or not amt_col:
            st.warning("⚠️ Could not detect Description or Amount columns. Adjust skip rows or rename columns.")
            st.write("Detected columns:", list(df_raw.columns))
        else:
            # ---------------- CLEANING ----------------
            st.header("🧹 Data Cleaning")
            df_clean = data_cleaning(df_raw.copy(), desc_col, amt_col, date_col)

            # 🚫 REMOVE unwanted rows only from cleaned data
            df_clean = df_clean[
                ~df_clean[desc_col].str.contains("opening balance|closing balance|auto generated|uco bank", case=False, na=False)
            ]

            st.dataframe(df_clean.head(10))

            # ---------------- CLASSIFICATION ----------------
            st.header("🤖 Expense Classification")
            df_classified = classify_expenses(df_clean.copy(), desc_col)
            st.dataframe(df_classified[[desc_col, amt_col, 'Category']].head(10))

            # ---------------- SUMMARY ----------------
            st.header("📊 Category-wise Summary")
            summary = summarize_expenses(df_classified, amt_col)
            st.dataframe(summary)
            total_expense = summary[amt_col].sum()
            st.write(f"**Total Expense:** ₹{total_expense:,.2f}")

            st.subheader("🏆 Top 3 Spending Categories")
            for i, row in summary.head(3).iterrows():
                st.write(f"**{row['Category']}** — ₹{row[amt_col]:,.2f} ({row['Percentage']}%)")
                if row[amt_col] > 10000:
                    st.warning(f"High spending detected in {row['Category']}!")

            # ---------------- CHARTS ----------------
            st.header("📈 Visualizations")
            if 'Pie' in show_chart:
                fig = px.pie(summary, names='Category', values=amt_col, title='Expense Distribution', color='Category')
                st.plotly_chart(fig)

            if 'Bar' in show_chart:
                fig = px.bar(summary, x='Category', y=amt_col, text=amt_col, title='Total Spending by Category', color='Category')
                st.plotly_chart(fig)

            if 'Monthly Trend' in show_chart and date_col:
                monthly_data = monthly_trends(df_classified, date_col, amt_col)
                if len(monthly_data) > 1:
                    st.subheader("📅 Monthly Trend")
                    st.line_chart(monthly_data)
                else:
                    st.info("Not enough monthly data to display trend.")

            # ---------------- DOWNLOAD ----------------
            st.header("💾 Download Categorized Data")
            csv = df_classified.to_csv(index=False).encode('utf-8')
            st.download_button("Download CSV", csv, "categorized_expenses.csv", "text/csv")

            st.success("✅ Workflow Completed Successfully!")
 