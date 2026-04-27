# Created by: Toth Andras P12LHJ

import os, shutil
import pymongo
import pandas as pd
import json
from sqlalchemy import create_engine, text
import kagglehub

from transform import transform_to_mongodb_collections
from preprocess import preprocess_datasets, sanitize_mongo_types




chosen_files = [
    "olist_order_payments_dataset.csv",
    "olist_order_reviews_dataset.csv",
    "olist_customers_dataset.csv",
    "olist_geolocation_dataset.csv"
]

# 1. Create the local 'data' folder in your current directory if it doesn't exist
local_data_dir = "./data"
os.makedirs(local_data_dir, exist_ok=True)

print("Downloading dataset via Kagglehub...")





# 2. Download the dataset and return the cache path
cache_path = kagglehub.dataset_download("olistbr/brazilian-ecommerce")





# 3. Copy the chosen files from the cache to local data folder and load them into Pandas
print(f"\nCopying files to {local_data_dir} and loading into Pandas...")

dataset = {}
for file_name in chosen_files:
    # Define the source (cache) and destination (your local data folder)
    src_file = os.path.join(cache_path, file_name)
    dst_file = os.path.join(local_data_dir, file_name)
    
    # opy the file into local data folder if it isn't already there
    if not os.path.exists(dst_file):
        shutil.copy2(src_file, dst_file)
        
    print(f"Loading {file_name}...")
    
    # 4. Load from local folder using standard Pandas (with latin1 encoding)
    df = pd.read_csv(dst_file, encoding="latin1")
    
    key_name = file_name.replace("_dataset.csv", "")
    key_name = key_name.replace("olist_", "")
    dataset[key_name] = df

print("\nAll chosen datasets successfully loaded from the ./data folder!")





# 4. Connect to oracle database and load the data from the tables into Pandas DataFrames

try:
    with open("connection_details.json", "r") as f:
        db_config = json.load(f)
        
    db_user = db_config["db_user"]
    db_password = db_config["db_password"]
    
    # ELTE Details
    elte_host = db_config["elte"]["host"]
    elte_port = db_config["elte"]["port"]
    elte_service = db_config["elte"]["service_name"]
    
    # Tunnel Details
    tunnel_host = db_config["tunnel"]["host"]
    tunnel_port = db_config["tunnel"]["port"]
    tunnel_service = db_config["tunnel"]["service_name"]
    
except FileNotFoundError:
    print("Error: 'connection_details.json' not found. Please create it.")
    exit(1)
except KeyError as e:
    print(f"Error: Missing key {e} in 'connection_details.json'.")
    exit(1)


# Create the SQLAlchemy engine for ELTE connection
active_engine = None

elte_url = f"oracle+oracledb://{db_user}:{db_password}@{elte_host}:{elte_port}/?service_name={elte_service}"
elte_engine = create_engine(elte_url)

print("Engine created successfully!")

# Connect to the database to verify the connection
try:
    with elte_engine.connect() as connection:
        print("Connection to Oracle DB established successfully!")
        active_engine = elte_engine  # Set the active engine to ELTE connection
except Exception as e:
    print("Error occurred while connecting to Oracle DB:", e)


# Create the SQLAlchemy engine for Tunnel connection
tunnel_url = f"oracle+oracledb://{db_user}:{db_password}@{tunnel_host}:{tunnel_port}/?service_name={tunnel_service}"
tunnel_engine = create_engine(tunnel_url)

print("Engine created successfully!")


# Connect to the database to verify the connection
try:
    with tunnel_engine.connect() as connection:
        print("Connection to Oracle DB established successfully!")
        active_engine = tunnel_engine  # Set the active engine to Tunnel connection
except Exception as e:
    print("Error occurred while connecting to Oracle DB:", e)

print("\nConnecting to Oracle database and loading tables into Pandas...")

with active_engine.connect() as connection:
    # Load each table into a DataFrame
    dataset["orders"] = pd.read_sql(text("SELECT * FROM p12lhj.prj_orders"), connection)
    dataset["order_items"] = pd.read_sql(text("SELECT * FROM p12lhj.prj_order_items"), connection)
    dataset["products"] = pd.read_sql(text("SELECT * FROM p12lhj.prj_products"), connection)
    dataset["category_name_translation"] = pd.read_sql(text("SELECT * FROM p12lhj.prj_category_name_translation"), connection)
    dataset["sellers"] = pd.read_sql(text("SELECT * FROM p12lhj.prj_sellers"), connection)

print(f"\n {len(dataset)} tables successfully loaded from Oracle database into Pandas DataFrames!")





# 5. Preprocess the data
print("\nPreprocessing the data...")
preprocessed_data = preprocess_datasets(dataset)





# 6. Transform the data to json format for MongoDB insertion
print("\nTransforming data to JSON format for MongoDB insertion...")
mongodb_collections = transform_to_mongodb_collections(preprocessed_data)

mongodb_collections = sanitize_mongo_types(mongodb_collections)





# 7. Connect to MongoDB and insert the transformed data
print("\nConnecting to MongoDB and inserting transformed data...")

try:
    # Load connection details
    with open("connection_details.json", "r") as f:
        db_config = json.load(f)
        
    mongo_uri = db_config.get("mongodb", {}).get("uri")
    mongo_db_name = db_config.get("mongodb", {}).get("database_name")

    # Establish connection to local MongoDB
    client = pymongo.MongoClient(mongo_uri)
    db = client[mongo_db_name]

    # Upload Products
    print(f"Uploading Products to '{mongo_db_name}.products'...")
    db.products.drop()  # Drop existing collection to prevent duplicates if you rerun the script
    if mongodb_collections["products"]:
        db.products.insert_many(mongodb_collections["products"])
        print(f"  -> Successfully inserted {len(mongodb_collections['products'])} products.")

    # Upload Sellers
    print(f"Uploading Sellers to '{mongo_db_name}.sellers'...")
    db.sellers.drop()
    if mongodb_collections["sellers"]:
        db.sellers.insert_many(mongodb_collections["sellers"])
        print(f"  -> Successfully inserted {len(mongodb_collections['sellers'])} sellers.")

    # Upload Customers
    print(f"Uploading Customers to '{mongo_db_name}.customers'...")
    db.customers.drop()
    if mongodb_collections["customers"]:
        db.customers.insert_many(mongodb_collections["customers"])
        print(f"  -> Successfully inserted {len(mongodb_collections['customers'])} customers.")

    # Upload Orders (The Heavyweight)
    print(f"Uploading Orders to '{mongo_db_name}.orders' (This may take a few seconds)...")
    db.orders.drop()
    if mongodb_collections["orders"]:
        # PyMongo automatically batches large arrays during insert_many to optimize memory
        db.orders.insert_many(mongodb_collections["orders"])
        print(f"  -> Successfully inserted {len(mongodb_collections['orders'])} complex order documents.")

    print("\nSUCCESS: All data successfully migrated to your local MongoDB instance!")

except pymongo.errors.ConnectionFailure:
    print("\nERROR: Could not connect to MongoDB. Is MongoDB running locally and is Compass open?")
except Exception as e:
    print(f"\nERROR: Failed to upload to MongoDB. Details: {e}")