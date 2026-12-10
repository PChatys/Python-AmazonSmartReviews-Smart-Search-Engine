from mongoengine import (
    DynamicDocument, Document, StringField, IntField, 
    DateTimeField, ListField, FloatField, BooleanField
)
from datetime import datetime, timezone

# 1. Produkty (Katalog i wyszukiwanie)
class Product(DynamicDocument):
    meta = {"collection": "Products"}
    product_id = StringField(required=True, unique=True)
    title = StringField()
    category = StringField()
    features_vector = ListField(FloatField()) # Wektor z PySparka do wyszukiwania semantycznego
    aggregated_rating = FloatField(default=0.0)

# 2. Użytkownicy (Zarządzanie kontami i ról)
class UserAccount(Document):
    meta = {"collection": "Users"}
    username = StringField(required=True, unique=True)
    email = StringField(required=True, unique=True)
    password_hash = StringField(required=True)
    role = StringField(default="user", choices=["user", "admin"]) 
    created_at = DateTimeField(default=lambda: datetime.now(timezone.utc))

# 3. Opinie (System recenzji z moderacją)
class Review(Document):
    meta = {"collection": "Reviews"}
    review_id = StringField(required=True, unique=True)
    product_id = StringField(required=True)
    user_id = StringField(required=True)
    review_body = StringField(required=True)
    star_rating = IntField(min_value=1, max_value=5, required=True)
    helpful_votes = IntField(default=0)
    status = StringField(default="pending", choices=["pending", "approved", "rejected"])
    created_at = DateTimeField(default=lambda: datetime.now(timezone.utc))

# 4. Cache AI (Minimalizacja kosztów zapytań do Gemini)
class AISummary(Document):
    meta = {"collection": "AI_Summaries"}
    product_id = StringField(required=True, unique=True)
    generated_summary = StringField(required=True)
    last_updated = DateTimeField(default=lambda: datetime.now(timezone.utc))