from flask import Flask, request, jsonify, make_response
from pyspark_amazon import PySparkAmazonSearch
import math
import os
import uuid
import jwt
from datetime import datetime, timedelta, timezone
from werkzeug.security import generate_password_hash, check_password_hash
from pymongo import MongoClient
import google.generativeai as genai
from dotenv import load_dotenv
from pathlib import Path
from flask_cors import CORS
import traceback
from bson import ObjectId

# =========================================================================
# ENVIRONMENT CONFIGURATION (.env)
# =========================================================================
BASE_DIR = Path(__file__).resolve().parent
ENV_PATH = BASE_DIR / ".env"

if ENV_PATH.exists():
    load_dotenv(dotenv_path=ENV_PATH, override=True)
else:
    load_dotenv()

SECRET_KEY = os.getenv("SECRET_KEY", "default_secret_for_security")
JWT_ACCESS_EXP = int(os.getenv("JWT_ACCESS_EXP", 60))
MONGO_URI = os.getenv("MONGO_URI", "mongodb://localhost:39012/")
MONGO_DB = os.getenv("MONGO_DB", "inteligentne_aplikacje")
MODEL_PATH = os.getenv("MODEL_PATH", "D:/Inteligetne_aplikacje/Gotowy_projekt/AmazonSmartReviews/backend/Spark_Amazon/output/Amazon_Search_Model")
GEMINI_API_KEY = os.getenv("GEMINI_API_KEY", "")

app = Flask(__name__)
CORS(app, supports_credentials=True, origins=[
    "http://10.114.15.250:50012",
    "http://localhost:50012",
    "http://127.0.0.1:50012",
    "http://10.114.15.250:5173",
    "http://localhost:5173",
    "http://192.168.1.63:5173",
    "http://127.0.0.1:59012",
    "http://localhost:59012/"
])

# =========================================================================
# 1. SPARK CONFIGURATION & SEARCH
# =========================================================================

search_engine = None

def get_engine():
    global search_engine
    if search_engine is None:
        search_engine = PySparkAmazonSearch(
            model_path=MODEL_PATH,
            mongo_uri=MONGO_URI,
            db_name=MONGO_DB
        )
    return search_engine

mongo_client = None
db = None

def get_db():
    global mongo_client, db
    if db is None:
        mongo_client = MongoClient(MONGO_URI)
        db = mongo_client[MONGO_DB]
    return db

if GEMINI_API_KEY:
    genai.configure(api_key=GEMINI_API_KEY)
    try:
        print("\n--- LISTA DOSTĘPNYCH MODELI ---")
        for m in genai.list_models():
            if 'generateContent' in m.supported_generation_methods:
                print(f"Znaleziono model: {m.name}")
        print("--------------------------------\n")
    except Exception as e:
        print(f"BŁĄD DIAGNOSTYKI: {e}")
gemini_model = genai.GenerativeModel('models/gemini-3.5-flash')


def sanitize_result(data):
    """Rekurencyjnie wycina wektory Sparka i zamienia MongoDB ID na stringi."""
    if isinstance(data, dict):
        return {k: sanitize_result(v) for k, v in data.items() if 'Vector' not in type(v).__name__}
    elif isinstance(data, list):
        return [sanitize_result(i) for i in data if 'Vector' not in type(i).__name__]
    elif hasattr(data, "__str__") and data.__class__.__name__ == 'ObjectId':
        return str(data)
    return data


def attach_primary_images(database, items):
    """Uzupełnia primary_image z kolekcji Products, jeśli brakuje w zwróconych rekordach."""
    if not isinstance(items, list) or not items:
        return items

    product_ids = []
    for item in items:
        if isinstance(item, dict):
            pid = item.get("product_id") or item.get("id")
            if pid and not item.get("primary_image"):
                product_ids.append(str(pid))

    if product_ids:
        docs = database.Products.find(
            {"product_id": {"$in": list(set(product_ids))}},
            {"_id": 0, "product_id": 1, "primary_image": 1}
        )
        image_map = {
            str(d["product_id"]): d["primary_image"]
            for d in docs
            if d.get("product_id") and d.get("primary_image")
        }
        for item in items:
            if isinstance(item, dict) and not item.get("primary_image"):
                pid = str(item.get("product_id") or item.get("id") or "")
                if pid in image_map:
                    item["primary_image"] = image_map[pid]

    return items


def create_access_token(user_id, username, role) -> str:
    payload = {
        "sub": str(user_id),
        "username": username,
        "role": role,
        "exp": datetime.now(timezone.utc) + timedelta(minutes=JWT_ACCESS_EXP)
    }
    return jwt.encode(payload, SECRET_KEY, algorithm="HS256")

def get_current_user_from_token():
    token = request.cookies.get("access_token")
    if not token:
        auth_header = request.headers.get("Authorization", "")
        if auth_header.startswith("Bearer "):
            token = auth_header.split(" ", 1)[1]
    if not token:
        return None
    try:
        return jwt.decode(token, SECRET_KEY, algorithms=["HS256"])
    except Exception:
        return None

# =========================================================================
# 2. CORE SEARCH & CATALOG ROUTES
# =========================================================================

@app.route('/api/status', methods=['GET'])
def api_status():
    return jsonify({"status": "success", "message": "API is running"}), 200

@app.route('/api/products/sample', methods=['GET'])
def get_sample_products():
    try:
        database = get_db()
        categories = database.Products.distinct("category")
        engine = get_engine()
        sample_data = engine.get_sample_products(limit=10)
        cleaned_data = sanitize_result(sample_data)
        attach_primary_images(database, cleaned_data)
        return jsonify({
            "status": "success",
            "products": cleaned_data,
            "categories": categories
        }), 200
    except Exception as e:
        traceback.print_exc()
        return jsonify({"status": "error", "message": str(e)}), 500

@app.route("/api/categories", methods=["GET"])
def get_categories():
    database = get_db()
    cats = list(database.Categories.find({}, {"_id": 0, "name": 1}))
    categories_list = [c["name"] for c in cats if "name" in c]
    return jsonify(categories_list)

@app.route('/api/search/<query>', methods=['GET'])
def api_search(query):
    try:
        page = int(request.args.get('page', 1))
        search_type = request.args.get('type', 'semantic')
        per_page = 20

        if search_type in ['title', 'id']:
            database = get_db()
            skip = (page - 1) * per_page

            if search_type == 'title':
                db_query = {"title": {"$regex": query, "$options": "i"}}
            else:
                db_query = {"product_id": {"$regex": query, "$options": "i"}}

            total_count = database.Products.count_documents(db_query)
            total_pages = math.ceil(total_count / per_page) if total_count > 0 else 1

            results_cursor = database.Products.find(db_query, {"features_vector": 0}).skip(skip).limit(per_page)
            cleaned_results = sanitize_result(list(results_cursor))
            attach_primary_images(database, cleaned_results)

            return jsonify({
                "status": "success",
                "query": query,
                "results": cleaned_results,
                "page": page,
                "total_pages": total_pages
            }), 200

        else:
            database = get_db()
            engine = get_engine()
            all_results = engine.search(query, page=page, per_page=per_page)
            cleaned_results = sanitize_result(all_results)
            attach_primary_images(database, cleaned_results)
            return jsonify({
                "status": "success",
                "query": query,
                "results": cleaned_results,
                "page": page
            }), 200

    except Exception as e:
        traceback.print_exc()
        return jsonify({"status": "error", "message": str(e)}), 500

# =========================================================================
# 3. CATEGORIES & PRODUCT DETAILS
# =========================================================================

@app.route('/api/categories/<category_name>', methods=['GET'])
def api_category_products(category_name):
    database = get_db()
    page = int(request.args.get('page', 1))
    per_page = 20
    skip = (page - 1) * per_page

    products_cursor = database.Products.find(
        {"category": category_name},
        {"_id": 0, "features_vector": 0}
    )
    products_list = list(products_cursor.skip(skip).limit(per_page))
    attach_primary_images(database, products_list)
    has_next = len(products_list) == per_page

    return jsonify({
        "status": "success",
        "category_name": category_name,
        "results": products_list,
        "page": page,
        "has_next": has_next
    }), 200

@app.route('/api/products/<product_id>', methods=['GET'])
def api_product_details(product_id):
    database = get_db()
    product = database.Products.find_one(
        {"product_id": product_id},
        {"_id": 0, "features_vector": 0}
    )
    if not product:
        return jsonify({"status": "error", "message": "Product not found"}), 404

    ai_summary = database["AI_Summaries"].find_one({"product_id": product_id})
    summary_text = ai_summary.get("generated_summary") if ai_summary else None

    return jsonify({
        "status": "success",
        "product": product,
        "ai_summary": summary_text
    }), 200

# =========================================================================
# 4. FRONTEND API ENDPOINTS (AUTH, REVIEWS, MODERATION)
# =========================================================================

@app.route("/api/auth/register", methods=["POST"])
def register():
    database = get_db()
    data = request.get_json() or {}
    username = data.get("username", "").strip()
    email = data.get("email", "").strip()
    password = data.get("password", "")

    if not username or not email or not password:
        return jsonify({"status": "error", "message": "All fields are required"}), 400

    if database.Users.find_one({"username": username}):
        return jsonify({"status": "error", "message": "Username is already taken"}), 409

    user_id = str(uuid.uuid4())
    assigned_role = "admin" if username.lower() == "admin" else "user"

    user_doc = {
        "user_id": user_id,
        "username": username,
        "email": email,
        "password_hash": generate_password_hash(password),
        "role": assigned_role
    }
    database.Users.insert_one(user_doc)
    return jsonify({"status": "success", "message": "Account created successfully"}), 201

@app.route("/api/auth/login", methods=["POST"])
def login():
    database = get_db()
    data = request.get_json() or {}
    username = data.get("username", "").strip()
    password = data.get("password", "")

    user = database.Users.find_one({"username": username})
    if not user or not check_password_hash(user["password_hash"], password):
        return jsonify({"status": "error", "message": "Nieprawidłowy login lub hasło"}), 401

    if user.get("status") == "blocked":
        return jsonify({
            "status": "error",
            "message": "Twoje konto zostało zablokowane przez administratora."
        }), 403
    token = create_access_token(user["user_id"], user["username"], user["role"])
    response = make_response(jsonify({
        "status": "success",
        "message": "Login successful",
        "user": {"username": user["username"], "role": user["role"]}
    }))
    response.set_cookie(
        "access_token",
        token,
        httponly=True,
        max_age=JWT_ACCESS_EXP * 60,
        samesite="Lax",
        secure=False
    )
    return response

@app.route("/api/auth/logout", methods=["POST"])
def logout():
    response = make_response(jsonify({"status": "success", "message": "Logged out successfully"}))
    response.delete_cookie("access_token")
    return response, 200

@app.route("/api/auth/me", methods=["GET"])
def me():
    current_user = get_current_user_from_token()
    if not current_user:
        return jsonify({"status": "error", "message": "No active session"}), 401
    return jsonify({"status": "success", "user": current_user}), 200

@app.route("/api/products/<product_id>/reviews", methods=["GET"])
def get_product_reviews(product_id):
    current_user = get_current_user_from_token()
    database = get_db()

    if current_user:
        query = {
            "product_id": product_id,
            "$or": [
                {"status": "approved"},
                {"user_id": current_user["sub"]}
            ]
        }
    else:
        query = {"product_id": product_id, "status": "approved"}

    reviews_cursor = database.Reviews.find(
        query,
        {
            "_id": 0,
            "review_id": 1,
            "review_headline": 1,
            "review_body": 1,
            "review_date": 1,
            "star_rating": 1,
            "username": 1,
            "status": 1,
            "user_id": 1
        }
    ).sort("review_date", -1)

    reviews = list(reviews_cursor)
    return jsonify({"status": "success", "reviews": reviews}), 200

@app.route("/api/products/<product_id>/reviews", methods=["POST"])
def add_product_review(product_id):
    current_user = get_current_user_from_token()
    if not current_user:
        return jsonify({"status": "error", "message": "You must be logged in to add a review"}), 401

    database = get_db()
    data = request.get_json() or {}
    review_headline = data.get("review_headline", "").strip()
    review_body = data.get("review_body", "").strip()
    star_rating = data.get("star_rating")

    if not review_body or star_rating is None:
        return jsonify({"status": "error", "message": "Review body and star rating are required"}), 400

    review_doc = {
        "review_id": str(uuid.uuid4()),
        "product_id": product_id,
        "user_id": current_user["sub"],
        "username": current_user.get("username", "Unknown"),
        "review_headline": review_headline,
        "review_body": review_body,
        "star_rating": int(star_rating),
        "helpful_votes": 0,
        "status": "pending",
        "review_date": datetime.now(timezone.utc).strftime("%Y-%m-%d"),
        "created_at": datetime.now(timezone.utc).isoformat()
    }
    database.Reviews.insert_one(review_doc)
    return jsonify({"status": "success", "message": "Review added. Pending verification."}), 201


@app.route("/api/products/<product_id>/reviews/<review_id>", methods=["PUT", "DELETE"])
def manage_review(product_id, review_id):
    current_user = get_current_user_from_token()
    if not current_user:
        return jsonify({"status": "error", "message": "Unauthorized"}), 401

    database = get_db()
    review = database.Reviews.find_one({"review_id": review_id})

    if not review:
        return jsonify({"status": "error", "message": "Opinia nie znaleziona"}), 404

    if review["user_id"] != current_user["sub"]:
        return jsonify({"status": "error", "message": "Brak uprawnień"}), 403
    if request.method == "DELETE":
        database.Reviews.delete_one({"review_id": review_id})
        return jsonify({"status": "success", "message": "Usunięto"}), 200

    if request.method == "PUT":
        data = request.get_json()
        database.Reviews.update_one(
            {"review_id": review_id},
            {"$set": {
                "review_headline": data.get("review_headline"),
                "review_body": data.get("review_body"),
                "star_rating": int(data.get("star_rating")),
                "status": "pending"
            }}
        )
        return jsonify({"status": "success", "message": "Zaktualizowano"}), 200

@app.route("/api/user/reviews", methods=["GET"])
def get_user_reviews():
    current_user = get_current_user_from_token()
    if not current_user:
        return jsonify({"status": "error", "message": "Musisz być zalogowany, aby zobaczyć swoje opinie"}), 401

    database = get_db()

    user_reviews_cursor = database.Reviews.find(
        {"user_id": current_user["sub"]},
        {
            "_id": 0,
            "review_id": 1,
            "product_id": 1,
            "review_headline": 1,
            "review_body": 1,
            "star_rating": 1,
            "status": 1,
            "review_date": 1
        }
    ).sort("review_date", -1)

    user_reviews = list(user_reviews_cursor)

    for review in user_reviews:
        product = database.Products.find_one({"product_id": review["product_id"]}, {"title": 1, "_id": 0})
        if product and "title" in product:
            review["product_title"] = product["title"]
        else:
            review["product_title"] = "Produkt niedostępny"

    return jsonify({"status": "success", "reviews": user_reviews}), 200

# =========================================================================
#  GENEROWANIE PODSUMOWANIA (15 LOSOWYCH OPINII + CACHE 30 MIN)
# =========================================================================
@app.route("/api/products/<product_id>/ai-summary", methods=["GET"])
def get_product_ai_summary(product_id):
    database = get_db()

    force_regenerate = request.args.get('force', 'false').lower() == 'true'

    if force_regenerate:
        current_user = get_current_user_from_token()
        if not current_user or current_user.get("role") != "admin":
            return jsonify({"status": "error", "message": "Brak uprawnień do wymuszenia generowania AI"}), 403

    if not force_regenerate:
        cached = database["AI_Summaries"].find_one({"product_id": product_id})

        if cached and "last_updated" in cached:
            last_updated_time = datetime.fromisoformat(cached["last_updated"])
            if datetime.now(timezone.utc) < last_updated_time.replace(tzinfo=timezone.utc) + timedelta(minutes=30):
                return jsonify({
                    "status": "success",
                    "summary": cached["generated_summary"],
                    "source": "cache",
                    "last_updated": cached["last_updated"]
                }), 200

    pipeline = [
        {"$match": {"product_id": product_id, "status": "approved"}},
        {"$sample": {"size": 15}}
    ]
    reviews = list(database.Reviews.aggregate(pipeline))

    if not reviews:
        return jsonify({"status": "error", "message": "Brak zatwierdzonych opinii, aby wygenerować podsumowanie"}), 404

    context_text = "\n".join([f"- [Ocena: {r['star_rating']}/5]: {r['review_body']}" for r in reviews])
    prompt = f"""
    Na podstawie poniższych opinii klientów, wygeneruj zwięzłe podsumowanie produktu.
    Przedstaw kluczowe zalety i wady w formie punktów. Odpowiedz po polsku.
    Opinie: {context_text}
    """

    try:
        response = gemini_model.generate_content(prompt)
        summary_text = response.text

        summary_doc = {
            "product_id": product_id,
            "generated_summary": summary_text,
            "last_updated": datetime.now(timezone.utc).isoformat()
        }
        database["AI_Summaries"].update_one(
            {"product_id": product_id},
            {"$set": summary_doc},
            upsert=True
        )

        return jsonify({
            "status": "success",
            "summary": summary_text,
            "source": "gemini_forced" if force_regenerate else "gemini",
            "last_updated": summary_doc["last_updated"]
        }), 200

    except Exception as e:
        print(f"BŁĄD GEMINI: {str(e)}")
        return jsonify({"status": "error", "message": f"Błąd API Gemini: {str(e)}"}), 500

@app.route("/api/admin/reviews/pending", methods=["GET"])
def admin_get_pending_reviews():
    current_user = get_current_user_from_token()
    if not current_user or current_user.get("role") != "admin":
        return jsonify({"status": "error", "message": "Missing required admin permissions"}), 403

    database = get_db()
    pending_reviews = list(database.Reviews.find({"status": "pending"}, {"_id": 0}))
    return jsonify({"status": "success", "reviews": pending_reviews}), 200

@app.route("/api/admin/all-reviews", methods=["GET"])
def admin_get_all_reviews():
    current_user = get_current_user_from_token()
    if not current_user or current_user.get("role") != "admin":
        return jsonify({"status": "error", "message": "Brak uprawnień"}), 403

    database = get_db()
    search = request.args.get('search', '').lower()
    page = int(request.args.get('page', 1))
    per_page = 30
    skip = (page - 1) * per_page

    query = {}
    if search:
        query = {
            "$or": [
                {"review_headline": {"$regex": search, "$options": "i"}},
                {"review_body": {"$regex": search, "$options": "i"}},
                {"product_id": {"$regex": search, "$options": "i"}},
                {"user_id": {"$regex": search, "$options": "i"}}
            ]
        }

    reviews = list(database.Reviews.find(query).sort("_id", -1).skip(skip).limit(per_page))
    for r in reviews:
        r["_id"] = str(r["_id"])

    return jsonify({"status": "success", "reviews": reviews, "page": page}), 200

@app.route("/api/admin/reviews/<review_id>", methods=["DELETE"])
def admin_delete_review(review_id):
    current_user = get_current_user_from_token()
    if not current_user or current_user.get("role") != "admin":
        return jsonify({"status": "error", "message": "Brak uprawnień"}), 403

    database = get_db()
    database.Reviews.delete_one({"review_id": review_id})
    return jsonify({"status": "success"}), 200

@app.route("/api/admin/reviews/<review_id>/status", methods=["PUT"])
def admin_update_review_status(review_id):
    current_user = get_current_user_from_token()
    if not current_user or current_user.get("role") != "admin":
        return jsonify({"status": "error", "message": "Missing required admin permissions"}), 403

    data = request.get_json() or {}
    new_status = data.get("status")

    if new_status not in ["approved", "rejected"]:
        return jsonify({"status": "error", "message": "Choose 'approved' or 'rejected'"}), 400

    database = get_db()
    result = database.Reviews.update_one({"review_id": review_id}, {"$set": {"status": new_status}})

    if result.matched_count == 0:
        return jsonify({"status": "error", "message": "Review not found"}), 404

    return jsonify({"status": "success", "message": f"Status changed to {new_status}"}), 200


@app.route("/api/admin/users", methods=["GET"])
def admin_get_users():
    current_user = get_current_user_from_token()
    if not current_user or current_user.get("role") != "admin":
        return jsonify({"status": "error", "message": "Brak uprawnień"}), 403

    database = get_db()
    search_query = request.args.get('search', '').strip()

    query = {}
    if search_query:
        query = {
            "$or": [
                {"username": {"$regex": search_query, "$options": "i"}},
                {"email": {"$regex": search_query, "$options": "i"}}
            ]
        }

    users = list(database.Users.find(query, {"password": 0}))

    for user in users:
        user["_id"] = str(user["_id"])
        if "status" not in user:
            user["status"] = "active"

    return jsonify({"status": "success", "users": users}), 200

@app.route("/api/admin/users/<user_id>/status", methods=["PUT"])
def admin_update_user_status(user_id):
    current_user = get_current_user_from_token()
    if not current_user or current_user.get("role") != "admin":
        return jsonify({"status": "error", "message": "Brak uprawnień"}), 403

    data = request.get_json() or {}
    new_status = data.get("status")

    database = get_db()
    database.Users.update_one({"_id": ObjectId(user_id)}, {"$set": {"status": new_status}})
    return jsonify({"status": "success"}), 200

@app.route("/api/admin/users/<user_id>", methods=["DELETE"])
def admin_delete_user(user_id):
    current_user = get_current_user_from_token()
    if not current_user or current_user.get("role") != "admin":
        return jsonify({"status": "error", "message": "Brak uprawnień"}), 403

    database = get_db()
    database.Reviews.delete_many({"user_id": user_id})
    database.Users.delete_one({"_id": ObjectId(user_id)})

    return jsonify({"status": "success"}), 200


# =========================================================================
# ZARZĄDZANIE PRODUKTAMI (ADMIN)
# =========================================================================

@app.route("/api/admin/products", methods=["GET"])
def admin_get_products():
    current_user = get_current_user_from_token()
    if not current_user or current_user.get("role") != "admin":
        return jsonify({"status": "error", "message": "Brak uprawnień"}), 403

    database = get_db()
    page = int(request.args.get('page', 1))
    search_query = request.args.get('search', '').strip()
    per_page = 20
    skip = (page - 1) * per_page

    query = {}
    if search_query:
        query = {
            "$or": [
                {"product_id": {"$regex": search_query, "$options": "i"}},
                {"title": {"$regex": search_query, "$options": "i"}}
            ]
        }

    products_cursor = database.Products.find(query, {"features_vector": 0}).sort("_id", -1).skip(skip).limit(per_page)
    products = list(products_cursor)

    for p in products:
        p["_id"] = str(p["_id"])

    return jsonify({"status": "success", "products": products, "page": page}), 200

@app.route("/api/admin/products", methods=["POST"])
def admin_add_product():
    current_user = get_current_user_from_token()
    if not current_user or current_user.get("role") != "admin":
        return jsonify({"status": "error", "message": "Brak uprawnień"}), 403

    database = get_db()
    data = request.get_json() or {}

    product_id = data.get("product_id") or f"B0{str(uuid.uuid4())[:8].upper()}"

    new_product = {
        "product_id": product_id,
        "title": data.get("title", "Bez nazwy"),
        "category": data.get("category", "Inne"),
        "features_vector": None,
        "aggregated_rating": 0.0
    }

    database.Products.insert_one(new_product)
    return jsonify({"status": "success", "message": "Produkt został dodany", "product_id": product_id}), 201

@app.route("/api/admin/products/<product_id>", methods=["PUT"])
def admin_update_product(product_id):
    current_user = get_current_user_from_token()
    if not current_user or current_user.get("role") != "admin":
        return jsonify({"status": "error", "message": "Brak uprawnień"}), 403

    database = get_db()
    data = request.get_json() or {}

    update_fields = {
        "title": data.get("title"),
        "category": data.get("category")
    }

    update_fields = {k: v for k, v in update_fields.items() if v is not None}

    database.Products.update_one({"product_id": product_id}, {"$set": update_fields})
    return jsonify({"status": "success", "message": "Produkt zaktualizowany"}), 200

@app.route("/api/admin/products/<product_id>", methods=["DELETE"])
def admin_delete_product(product_id):
    current_user = get_current_user_from_token()
    if not current_user or current_user.get("role") != "admin":
        return jsonify({"status": "error", "message": "Brak uprawnień"}), 403

    database = get_db()
    database.Reviews.delete_many({"product_id": product_id})
    database["AI_Summaries"].delete_many({"product_id": product_id})
    database.Products.delete_one({"product_id": product_id})

    return jsonify({"status": "success", "message": "Produkt usunięty"}), 200


if __name__ == '__main__':
    app.run(port=59012, debug=True)