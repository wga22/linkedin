import pandas as pd
import numpy as np
from datetime import datetime, timedelta
import os

# Configuration
DATA_PATH = 'data/'
INDUSTRY_KEYWORDS = [
    'aml', 'anti-money laundering', 'financial crime', 'compliance', 
    'fraud', 'kyc', 'cdd', 'edd', 'sanctions', 'regtech', 
    'transaction monitoring', 'fcc', 'money laundering'
]
SENIORITY_KEYWORDS = ['director', 'vp', 'vice president', 'head', 'lead', 'manager', 'chief', 'principal']
TARGET_COMPANIES = ['TD', 'TD Bank', 'Scotiabank', 'RBC', 'BMO', 'CIBC', 'HSBC', 'FinTRAC', 'ACAMS']

def load_data(file_name):
    path = os.path.join(DATA_PATH, file_name)
    if os.path.exists(path):
        # LinkedIn CSVs sometimes have metadata in the first few rows
        try:
            return pd.read_csv(path)
        except:
            return pd.read_csv(path, skiprows=3)
    return pd.DataFrame()

def analyze_relationships():
    # 1. Load Data
    connections = load_data('Connections.csv')
    messages = load_data('messages.csv')
    rec_received = load_data('Recommendations_Received.csv')
    rec_given = load_data('Recommendations_Given.csv')

    if connections.empty:
        print("Error: Connections.csv not found or empty.")
        return

    # Clean Connections
    connections['Full Name'] = connections['First Name'] + " " + connections['Last Name']
    connections['Connected On'] = pd.to_datetime(connections['Connected On'], errors='coerce')
    
    # 2. Analyze Messaging Engagement
    if not messages.empty:
        messages['DATE'] = pd.to_datetime(messages['DATE'], errors='coerce')
        # Get last message date per person
        # Note: LinkedIn messages use 'SENDER' and 'RECIPIENT' names
        last_msg = messages.groupby('SENDER')['DATE'].max().reset_index()
        last_msg.columns = ['Full Name', 'Last Message Date']
        
        # Count frequency of messages
        msg_counts = messages['SENDER'].value_counts().reset_index()
        msg_counts.columns = ['Full Name', 'Message Count']
        
        engagement = pd.merge(msg_counts, last_msg, on='Full Name', how='outer')
    else:
        engagement = pd.DataFrame(columns=['Full Name', 'Message Count', 'Last Message Date'])

    # 3. Identify Industry Importance (AML & Seniority)
    def is_aml_industry(row):
        text = f"{str(row['Position'])} {str(row['Company'])}".lower()
        return any(kw in text for kw in INDUSTRY_KEYWORDS)

    def is_senior(row):
        text = str(row['Position']).lower()
        return any(kw in text for kw in SENIORITY_KEYWORDS)

    connections['is_aml'] = connections.apply(is_aml_industry, axis=1)
    connections['is_senior'] = connections.apply(is_senior, axis=1)
    connections['is_td_bank'] = connections['Company'].str.contains('TD', case=False, na=False)

    # 4. Merge Data
    df = pd.merge(connections, engagement, on='Full Name', how='left')
    
    # Track recommendations as "High Importance" indicators
    rec_names = set(rec_received['First Name'] + " " + rec_received['Last Name']).union(
                set(rec_given['First Name'] + " " + rec_given['Last Name']))
    df['has_recommendation'] = df['Full Name'].isin(rec_names)

    # 5. Define Logic Filters
    six_months_ago = datetime.now() - timedelta(days=180)
    
    # Filter A: Important relationships with NO recent engagement
    # Criteria: High message count OR recommendation OR senior AML role, but no message in 6 months
    important_reengage = df[
        ((df['Message Count'] > 5) | (df['has_recommendation'] == True) | (df['is_senior'] & df['is_aml'])) &
        ((df['Last Message Date'] < six_months_ago) | (df['Last Message Date'].isna()))
    ].sort_values(by='Message Count', ascending=False)

    # Filter B: Key AML Industry Figures (New or Existing)
    # Criteria: AML Keywords + Senior Positions + Target Companies
    industry_leaders = df[
        df['is_aml'] & df['is_senior']
    ].sort_values(by='Connected On', ascending=False)

    # 6. Output Results
    print("--- 1. IMPORTANT RELATIONSHIPS TO RE-ENGAGE ---")
    print(important_reengage[['Full Name', 'Position', 'Company', 'Last Message Date', 'Message Count']].head(15))
    
    print("\n--- 2. KEY AML INDUSTRY FIGURES IN YOUR NETWORK ---")
    print(industry_leaders[['Full Name', 'Position', 'Company', 'is_td_bank']].head(15))

    # Save to CSV for your review
    important_reengage.to_csv('reengage_list.csv', index=False)
    industry_leaders.to_csv('aml_industry_leaders.csv', index=False)
    print("\nResults exported to 'reengage_list.csv' and 'aml_industry_leaders.csv'")

if __name__ == "__main__":
    analyze_relationships()