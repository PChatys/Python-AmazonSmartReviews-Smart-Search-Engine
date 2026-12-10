from pyspark.sql import SparkSession
from pyspark.ml import PipelineModel
from pyspark.sql import functions as F
from pyspark.sql.types import FloatType
from pyspark.sql.window import Window  # <--- WAŻNE: To jest potrzebne do paginacji
from pymongo import MongoClient

_shared_spark = None

class PySparkAmazonSearch:
    def __init__(self, model_path, mongo_uri, db_name="inteligentne_aplikacje"):
        global _shared_spark
        if _shared_spark is None:
            _shared_spark = SparkSession.builder \
                .appName("AmazonSearch") \
                .master("local[*]") \
                .config("spark.driver.bindAddress", "127.0.0.1") \
                .config("spark.ui.enabled", "false") \
                .getOrCreate()
        
        self.spark = _shared_spark
        self.spark.sparkContext.setLogLevel("ERROR")
        
        self.tfidf_model = PipelineModel.load(f"{model_path}/tfidf_model")
        self.vectors_df = self.spark.read.parquet(f"{model_path}/product_vectors_parquet")
        self.db = MongoClient(mongo_uri)[db_name]

    def get_sample_products(self, limit=10):
        return list(self.db["Products"].aggregate([{"$sample": {"size": limit}}]))
    
    # Zmieniona sygnatura metody: dodajemy page i per_page
    def search(self, query: str, page: int = 1, per_page: int = 20):
        if not query.strip(): return []
        
        # 1. Transformacja zapytania
        query_df = self.spark.createDataFrame([(query,)], ["full_text"])
        query_transformed = self.tfidf_model.transform(query_df)
        collected = query_transformed.select("final_features").head()
        if not collected or collected[0] is None: return []
        
        query_vector = collected[0]
        query_norm = query_vector.norm(2)
        
        @F.udf(FloatType())
        def cosine_similarity(v):
            if v is None or v.norm(2) == 0: return 0.0
            return float(v.dot(query_vector) / (v.norm(2) * query_norm))

        # 2. Obliczenia Sparka + Paginacja (Window Function)
        # Obliczamy podobieństwo
        scored_df = self.vectors_df.withColumn("score", cosine_similarity(F.col("final_features"))) \
            .filter(F.col("score") >= 0.25)
            
        # Przypisujemy numer wiersza (row_num) na podstawie rankingu
        window_spec = Window.orderBy(F.col("score").desc())
        ranked_df = scored_df.withColumn("row_num", F.row_number().over(window_spec))
        
        # Filtrujemy konkretny "kawałek" dla danej strony
        start_row = (page - 1) * per_page + 1
        end_row = page * per_page
        
        # Pobieramy tylko 20 rekordów z konkretnej strony
        paginated_df = ranked_df.filter((F.col("row_num") >= start_row) & (F.col("row_num") <= end_row))
            
        # 3. Łączenie z MongoDB
        final_results = []
        for row in paginated_df.collect():
            product_dict = row.asDict()
            pid = product_dict.get('product_id')
            details = self.db["Products"].find_one({"product_id": pid})
            
            if details:
                product_dict['title'] = details.get('title', 'Brak tytułu')
                product_dict['category'] = details.get('category', 'Brak kategorii')
                product_dict['rating'] = details.get('aggregated_rating', 0.0)
            else:
                product_dict['title'] = 'Nie znaleziono'
                product_dict['category'] = '-'
                product_dict['rating'] = 0.0
            
            final_results.append(product_dict)
            
        return final_results