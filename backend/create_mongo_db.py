import pandas as pd
from pymongo import MongoClient, UpdateOne, ASCENDING
import time
import os

def setup_core_database(csv_path):
    
    full_path = os.path.expanduser(csv_path)
    
    # 1. Konfiguracja połączenia
    MONGO_URI = "mongodb://localhost:39012/"
    DB_NAME = "inteligentne_aplikacje"
    
    client = MongoClient(MONGO_URI)
    db = client[DB_NAME]
    
    print(f"--- INICJALIZACJA STRUKTURY BAZY: {DB_NAME} ---")

    # 2. Resetowanie kolekcji
    db["Products"].drop()
    db["Reviews"].drop()
    db["Categories"].drop()
    
    # ---  Tworzenie indeksów ---
    db["Products"].create_index([("product_id", ASCENDING)], unique=True)
    db["Categories"].create_index([("name", ASCENDING)], unique=True)
    print("Kolekcje wyczyszczone i zaindeksowane.")

    # 3. Proces importu danych
    chunk_size = 50000
    total_processed = 0
    start_time = time.time()

    try:
        reader = pd.read_csv(full_path, sep=';', chunksize=chunk_size, low_memory=False)
        
        for i, chunk in enumerate(reader):
            # --- SEKCJA 1: Categories ---
            categories_chunk = chunk[['product_category']].drop_duplicates()
            cat_ops = [
                UpdateOne(
                    {'name': row['product_category']},
                    {'$set': {'name': row['product_category']}},
                    upsert=True
                ) for _, row in categories_chunk.iterrows()
            ]
            db["Categories"].bulk_write(cat_ops)

            # --- SEKCJA 2: Reviews ---
            reviews_data = chunk[[
                'review_id', 
                'product_id', 
                'review_headline', 
                'review_body', 
                'star_rating', 
                'helpful_votes',
                'review_date'  
            ]].copy()
            reviews_data['status'] = 'approved'
            
            db["Reviews"].insert_many(reviews_data.to_dict('records'))

            # --- SEKCJA 3: Products ---
            products_chunk = chunk[['product_id', 'product_title', 'product_category']].drop_duplicates(subset=['product_id'])
            
            product_ops = [
                UpdateOne(
                    {'product_id': row['product_id']},
                    {'$set': {
                        'title': row['product_title'],
                        'category': row['product_category'],
                        'features_vector': None,      
                        'aggregated_rating': 0.0      
                    }},
                    upsert=True
                ) for _, row in products_chunk.iterrows()
            ]
            db["Products"].bulk_write(product_ops)

            total_processed += len(chunk)
            print(f"  -> Przetworzono paczkę nr {i+1} ({total_processed} rekordów)...")

        print("-" * 50)
        print(f"ZAKOŃCZONO: Baza danych jest gotowa.")
        print(f"Czas operacji: {round(time.time() - start_time, 2)}s")

    except Exception as e:
        print(f"BŁĄD: {e}")

if __name__ == "__main__":
    CSV_FILE = "~/amazon_reviews_all_data_filtered_100_min_opini_100_max_opini.csv"
    setup_core_database(CSV_FILE)