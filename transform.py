# Created by: Toth Andras P12LHJ

import pandas as pd
import numpy as np

def transform_to_mongodb_collections(datasets):
    """
    Transforms the normalized relational Olist datasets into 4 rich MongoDB collections 
    (orders, products, customers, sellers) using embedding and denormalization.
    
    Args:
        datasets (dict): Dictionary of Pandas DataFrames containing the Olist tables.
        
    Returns:
        dict: A dictionary containing the 4 MongoDB collections as lists of dictionaries.
    """
    print("\n--- Starting Data Transformation for MongoDB ---")
    

    # ---------------------------------------------------------
    # 0. PRE-PROCESSING
    # ---------------------------------------------------------

    # Create copies so we don't mutate the original dataframes
    dfs = {}
    for key, df in datasets.items():
        dfs[key] = df.copy()

    # ---------------------------------------------------------
    # 1. THE PRODUCTS COLLECTION
    # ---------------------------------------------------------
    p_merged = dfs['products'].merge(
        dfs['category_name_translation'], 
        on='product_category_name', 
        how='left'
    )

    products_docs = []
    for _, row in p_merged.iterrows():
        doc = {
            "_id": row['product_id'],
            "category_name_pt": row['product_category_name'],
            "category_name_en": row['product_category_name_english'],
            "dimensions": {
                "weight_g": row['product_weight_g'],
                "length_cm": row['product_length_cm'],
                "height_cm": row['product_height_cm'],
                "width_cm": row['product_width_cm']
            },
            "photos_qty": row['product_photos_qty']
        }
        products_docs.append(doc)


    # ---------------------------------------------------------
    # 2. THE SELLERS COLLECTION
    # ---------------------------------------------------------
    s_merged = dfs['sellers'].merge(
        dfs['geolocation'], 
        left_on='seller_zip_code_prefix', 
        right_on='geolocation_zip_code_prefix', 
        how='left'
    )

    sellers_docs = []
    for _, row in s_merged.iterrows():
        geo_point = None
        if row['geolocation_lng'] is not None and row['geolocation_lat'] is not None:
            geo_point = {
                "type": "Point",
                "coordinates": [row['geolocation_lng'], row['geolocation_lat']]
            }
            
        doc = {
            "_id": row['seller_id'],
            "location": {
                "zip_code_prefix": row['seller_zip_code_prefix'],
                "city": row['seller_city'],
                "state": row['seller_state'],
                "geo": geo_point
            }
        }
        sellers_docs.append(doc)


    # ---------------------------------------------------------
    # 3. THE CUSTOMERS COLLECTION
    # ---------------------------------------------------------
    c_merged = dfs['customers'].merge(
        dfs['geolocation'], 
        left_on='customer_zip_code_prefix', 
        right_on='geolocation_zip_code_prefix', 
        how='left'
    )

    customers_docs = []
    for unique_id, group in c_merged.groupby('customer_unique_id'):
        first_row = group.iloc[0]
        
        geo_point = None
        if first_row['geolocation_lng'] is not None and first_row['geolocation_lat'] is not None:
            geo_point = {
                "type": "Point",
                "coordinates": [first_row['geolocation_lng'], first_row['geolocation_lat']]
            }
            
        doc = {
            "_id": unique_id,
            "customer_ids": group['customer_id'].tolist(),
            "location": {
                "zip_code_prefix": first_row['customer_zip_code_prefix'],
                "city": first_row['customer_city'],
                "state": first_row['customer_state'],
                "geo": geo_point
            }
        }
        customers_docs.append(doc)


    # ---------------------------------------------------------
    # 4. THE ORDERS COLLECTION (THE HEAVYWEIGHT)
    # ---------------------------------------------------------
    items_dict = dfs['order_items'].groupby('order_id').apply(
        lambda x: x.drop(columns=['order_id'], errors='ignore').to_dict('records')
    ).to_dict()

    payments_dict = dfs['order_payments'].groupby('order_id').apply(
        lambda x: x.drop(columns=['order_id'], errors='ignore').to_dict('records')
    ).to_dict()

    reviews_dict = dfs['order_reviews'].groupby('order_id').apply(
        lambda x: x.drop(columns=['order_id'], errors='ignore').to_dict('records')
    ).to_dict()

    orders_docs = []
    for _, row in dfs['orders'].iterrows():
        o_id = row['order_id']
        
        doc = {
            "_id": o_id,
            "customer_id": row['customer_id'],
            "order_status": row['order_status'],
            "timestamps": {
                "purchase": row['order_purchase_timestamp'],
                "approved_at": row['order_approved_at'],
                "delivered_carrier": row['order_delivered_carrier_date'],
                "delivered_customer": row['order_delivered_customer_date'],
                "estimated_delivery": row['order_estimated_delivery_date']
            },
            "items": items_dict.get(o_id, []),
            "payments": payments_dict.get(o_id, []),
            "reviews": reviews_dict.get(o_id, [])
        }
        orders_docs.append(doc)

    print("--- Transformation Complete ---\n")
    
    # Return the 4 collections inside a dictionary
    return {
        "products": products_docs,
        "sellers": sellers_docs,
        "customers": customers_docs,
        "orders": orders_docs
    }