# Created by: Toth Andras P12LHJ


import pandas as pd
import numpy as np

def preprocess_datasets(datasets):
    """
    Cleans and preprocesses the DataFrames before MongoDB transformation based on EDA findings.
    
    Args:
        datasets (dict): Dictionary of raw Pandas DataFrames.
        
    Returns:
        dict: A dictionary of cleaned Pandas DataFrames.
    """
    
    # 1. Create a new dictionary to hold the cleaned DataFrames
    processed = {}
    print("\n--- Starting Data Pre-processing ---")


    # 2. Handle Geolocation Duplicates
    # Drop over 260k duplicates, keeping only the first lat/lng pair for each zip code
    geo_df = datasets['geolocation'].copy()
    geo_df = geo_df.drop_duplicates(subset=['geolocation_zip_code_prefix'], keep='first')
    processed['geolocation'] = geo_df

    # 3. Clean Sparse Review Data
    # Ensure empty string reviews are treated as true NaNs before dropping
    rev_df = datasets['order_reviews'].copy()
    rev_df['review_comment_title'] = rev_df['review_comment_title'].replace(r'^\s*$', np.nan, regex=True)
    rev_df['review_comment_message'] = rev_df['review_comment_message'].replace(r'^\s*$', np.nan, regex=True)
    processed['order_reviews'] = rev_df

    # 4. Convert string timestamps to native datetime objects
    
    # Orders table dates
    orders_df = processed.get('orders', datasets['orders'].copy())
    date_cols_orders = [
        'order_purchase_timestamp', 'order_approved_at', 
        'order_delivered_carrier_date', 'order_delivered_customer_date', 
        'order_estimated_delivery_date'
    ]
    for col in date_cols_orders:
        orders_df[col] = pd.to_datetime(orders_df[col], errors='coerce')
    processed['orders'] = orders_df

    # Order Items table dates
    items_df = processed.get('order_items', datasets['order_items'].copy())
    items_df['shipping_limit_date'] = pd.to_datetime(items_df['shipping_limit_date'], errors='coerce')
    processed['order_items'] = items_df

    # Order Reviews table dates
    reviews_df = processed.get('order_reviews', datasets['order_reviews'].copy())
    reviews_df['review_creation_date'] = pd.to_datetime(reviews_df['review_creation_date'], errors='coerce')
    reviews_df['review_answer_timestamp'] = pd.to_datetime(reviews_df['review_answer_timestamp'], errors='coerce')
    processed['order_reviews'] = reviews_df

    # 5. Copy over the remaining datasets that don't need targeted column cleaning
    for key, df in datasets.items():
        if key not in processed:
            processed[key] = df.copy()

    # 6. General Null Handling for MongoDB
    # MongoDB represents missing data as 'null'. Pandas uses np.nan. 
    # We must convert all np.nan values to Python's None type so PyMongo handles them correctly.
    for key in processed:
        processed[key] = processed[key].replace({np.nan: None})

    print("--- Pre-processing Complete ---\n")

    return processed





def sanitize_mongo_types(obj):
    """
    Recursively converts lingering NumPy data types into native Python types 
    so PyMongo can successfully encode them into BSON documents.
    """
    if isinstance(obj, dict):
        return {k: sanitize_mongo_types(v) for k, v in obj.items()}
    elif isinstance(obj, list):
        return [sanitize_mongo_types(i) for i in obj]
    elif isinstance(obj, np.integer):
        return int(obj)
    elif isinstance(obj, np.floating):
        return float(obj)
    return obj