import pyarrow.parquet as pq
import pandas as pd
import time
import os

# Ścieżki
input_parquet = "amazon_reviews_2015.parquet"
output_csv = "amazon_reviews_all_data_filtered_100_min_opini_100_max_opini.csv"
batch_size = 100000  

# ==============================================================================
# ETAP 1: WSTĘPNA ANALIZA (LEKKA MAPA)
# ==============================================================================
print("--- ROZPOCZYNAM WSTĘPNĄ ANALIZĘ (Zliczenie opinii i dat) ---")
start_time = time.time()

# Ściągamy TYLKO 3 kolumny do RAM.
df_meta = pq.read_table(input_parquet, columns=["review_id", "product_id", "review_date"]).to_pandas()

# Sortujemy po produkcie i dacie (od najświeższych)
df_meta = df_meta.sort_values(by=["product_id", "review_date"], ascending=[True, False])

# Odcinamy produkty mające mniej niż 100 opinii
product_counts = df_meta['product_id'].value_counts()
valid_product_ids = product_counts[product_counts >= 100].index
df_meta = df_meta[df_meta['product_id'].isin(valid_product_ids)]

# Zostawiamy do 100 najświeższych opinii per produkt
df_meta_filtered = df_meta.groupby("product_id").head(100)

# zbiór ID recenzji
valid_review_ids = set(df_meta_filtered["review_id"])

# Czyszczenie RAM
del df_meta, df_meta_filtered, product_counts, valid_product_ids

print(f"Zakończono analizę wstępną. Do eksportu wytypowano: {len(valid_review_ids):,} opinii.")
print(f"Czas analizy: {(time.time() - start_time) / 60:.1f} min")
print("==============================================================================\n")

# ==============================================================================
# ETAP 2: PEŁNY EKSPORT (WSZYSTKIE POLA)
# ==============================================================================
print("--- ROZPOCZYNAM PEŁNY EKSPORT: WSZYSTKIE POLA Z PLIKU ---")
start_time = time.time()

try:
    parquet_file = pq.ParquetFile(input_parquet)
    total_processed = 0
    first_chunk = True

    # Iteracja przez grupy. Brak argumentu 'columns' = ładujemy WSZYSTKIE pola!
    for batch in parquet_file.iter_batches(batch_size=batch_size):
        df = batch.to_pandas()

        # Odrzucamy wiersze, których nie było na naszej "lekkiej mapie" z Etapu 1
        df = df[df['review_id'].isin(valid_review_ids)]
        
        
        if df.empty:
            continue

        # DYNAMICZNE CZYSZCZENIE: Skrypt sam szuka wszystkich kolumn tekstowych
        for col in df.select_dtypes(include=['object']).columns:
            
            # 1. Dekodowanie z bajtów 
            df[col] = df[col].apply(lambda x: x.decode('utf-8', errors='replace') if isinstance(x, bytes) else x)
            
            # 2. Usunięcie niebezpiecznych znaków z tekstu 
            df[col] = df[col].astype(str).replace(r'[\n\r\t]+', ' ', regex=True)
            df[col] = df[col].astype(str).replace(r';', ',', regex=True)

        # ZAPIS DO CSV
        if first_chunk:
            # Pierwsza paczka tworzy plik i dodaje nagłówek
            df.to_csv(output_csv, index=False, mode='w', encoding='utf-8', sep=';')
            first_chunk = False
        else:
            # Kolejne paczki tylko dopisują się na dół pliku
            df.to_csv(output_csv, index=False, mode='a', header=False, encoding='utf-8', sep=';')

        total_processed += len(df)

        elapsed = (time.time() - start_time) / 60
        print(f"Zapisano: {total_processed:,} rekordów | Czas trwania: {elapsed:.1f} min", end="\r")

    print(f"\n\n--- OPERACJA ZAKOŃCZONA SUKCESEM ---")
    print(f"Łącznie wyeksportowano: {total_processed:,} rekordów (wszystkie pola).")
    print(f"Plik: {output_csv}")
    if os.path.exists(output_csv):
        print(f"Rozmiar pliku: {os.path.getsize(output_csv) / (1024 ** 3):.2f} GB")
    print(f"Całkowity czas: {(time.time() - start_time) / 60:.1f} minut.")

except Exception as e:
    print(f"\nBłąd podczas eksportu: {e}")