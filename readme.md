# Olist E-commerce NoSQL Migration Project

**Author**: Andras Toth
**Date**: April 28, 2026

---

## Project Overview
This project documents the migration of a highly-normalized e-commerce Oracle database schema into a NoSQL Document database using MongoDB. The primary goal is to leverage MongoDB's document-oriented architecture to replace complex, heavy read operations with efficient, single disk reads by using embedded documents. Furthermore, MongoDB handles the sparse nature of e-commerce data (like missing reviews or delivery dates) without wasting storage space or triggering foreign key errors. The dataset used in this project is publicly available on kaggle: https://www.kaggle.com/datasets/olistbr/brazilian-ecommerce

## Architecture & Schema Design
The original dataset consisted of 9 relational tables, which were denormalized and transformed into 4 distinct, rich MongoDB collections:

* **Orders**: Aggregates `ORDER_ITEMS`, `ORDER_PAYMENTS`, and `ORDER_REVIEWS` tables as embedded arrays. Five distinct timestamp columns were also grouped into a single `timestamps` sub-document.
* **Products**: Denormalizes the `CATEGORY_NAME_TRANSLATION` table to embed English and Portuguese category names directly into the document. Physical measurements are logically moved inside a dedicated `dimensions` sub-document.
* **Sellers**: Enriches the seller's physical address by embedding latitude and longitude values as a native GeoJSON Point object inside a nested `location` document.
* **Customers**: Groups data by `customer_unique_id` (serving as the `_id`) and embeds all order-specific IDs as an array of strings. Like sellers, their geographic data is embedded as a GeoJSON Point.

## Data migration
The project utilizes a custom Python-based ETL pipeline:

* **Extract**: Downloads remaining tables from Kaggle to cache memory using the Kagglehub API and reads them into Pandas DataFrames. It also connects to the university's Oracle server via an SSH tunnel using SQLAlchemy to extract the core relational tables.
* **Transform**: Preprocesses the dataset to filter duplicates, clean empty string reviews, convert string timestamps to DateTime objects, and replace `np.nan` with `None` for MongoDB compatibility. Lingering NumPy numeric types are recursively converted into native Python types so PyMongo can encode them to BSON.
* **Load**: Utilizes the `PyMongo` library to connect and sequentially load the 4 transformed collections into a local MongoDB database.

## Key Features & Queries
The project showcases MongoDB's powerful querying capabilities, including its Aggregation Framework. All the queries can be found in the documentation, here are some of the key usecases:

* **Geospatial Searching**: Utilizes `2dsphere` indexing and `$geoNear` operators to calculate spherical distances and find the top 5 closest sellers within a 50km radius of a specific distribution hub coordinate.
* **Complex Aggregations**: Demonstrates the NoSQL equivalent of SQL JOINs using the `$lookup` operator to analyze average freight values by product category.
* **Business Intelligence**: Groups and calculates dynamic metrics, such as identifying the top 10 most profitable sellers by unwinding nested item arrays and summing item prices to calculate total revenue.


## Technologies & Dependencies
* **Databases**: Oracle Database, MongoDB
* **Languages**: Python, MongoDB Query Language
* **Core Libraries**: `pandas`, `sqlalchemy`, `kagglehub`, `pymongo`, `numpy`