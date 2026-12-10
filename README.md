# 🛒 AmazonSmartReviews - Smart Search Engine

**AmazonSmartReviews** is a Big Data & AI full-stack web application for semantic product search and automated consumer review summarization. The system combines vector-based semantic search powered by **Apache Spark (PySpark MLlib)**, generative AI via **Google Gemini**, automated product image retrieval and visual verification using **OpenAI CLIP**, and a reactive web interface built with **SvelteKit**.

## 📸 Screenshots

| Semantic Search | Category Catalog & Products |
| :---: | :---: |
| <img src="https://github.com/user-attachments/assets/52037a9e-f6c7-4efa-aa58-7bfcdd44aa7c" alt="Semantic Search" width="100%" /> | <img src="https://github.com/user-attachments/assets/0ca57451-e16c-4c1f-8629-a1bfb6b813b8" alt="Category Catalog and Products" width="100%" /> |

| AI Summary (Gemini Flash) | Reviews & Moderation Queue |
| :---: | :---: |
| <img src="https://github.com/user-attachments/assets/4809e9af-b881-47d3-acd7-0cd1ad714ed8" alt="AI Summary" width="100%" /> | <img src="https://github.com/user-attachments/assets/6eb9acc8-3b77-4420-bd19-0742736a1d4d" alt="Reviews and Moderation Queue" width="100%" /> |

| Admin Dashboard | Pending Reviews Moderation |
| :---: | :---: |
| <img src="https://github.com/user-attachments/assets/9fbe0722-a138-469c-aec9-88be9c26f577" alt="Admin Dashboard" width="100%" /> | <img src="https://github.com/user-attachments/assets/1df48bb3-3605-46d0-a223-57e570adda20" alt="Pending Reviews Moderation" width="100%" /> |


## 📊 Data Source & Preprocessing (ETL)

The project is built on the public **Amazon Customer Reviews Dataset**, containing product metadata, categories, numerical ratings, and millions of user text reviews.

* **Data Source:** [ClickHouse Example Datasets - Amazon Reviews](https://clickhouse.com/docs/getting-started/example-datasets/amazon-reviews)
* **Input Data Generation (`backend/generate_data_to_database/generate_filtered_reviews_csv.py`):** Because the raw dataset is too large to be stored in the repository, you must first download the source `.parquet` file, update the file paths and parameters inside `generate_filtered_reviews_csv.py`, and run it to generate the filtered `.csv` file before importing anything into MongoDB or PySpark.
* **Database Seeding & Vectorization:** The generated `.csv` file is batch-loaded into MongoDB using `backend/create_mongo_db.py` (`pandas` + `bulk_write`) and vectorized with **PySpark MLlib** (`backend/pyspark_amazon.py`, saving the trained pipeline and vectors into `backend/Spark_Amazon/output/Amazon_Search_Model`).

> **Note on Large Files:** Large datasets (both source `.parquet` files and generated `.csv` datasets of ~1.4 GB) are excluded from the repository via `.gitignore` due to GitHub's file size limits and must be generated locally before initializing the database.

## ✨ Key Features

### 🔍 1. Hybrid Product Search Engine

* **Semantic Search (`semantic`):** Understands natural language user intent (e.g., *"headphones with good bass and great battery life"*). Uses a trained **PySpark PipelineModel (TF-IDF)** and **cosine similarity** (`cosine_similarity` with a threshold of $\ge 0.25$) with `Window`-based pagination.
* **Title Search (`title`):** Fast catalog search in MongoDB using case-insensitive regular expressions (`$regex`).
* **ID Search (`id`):** Exact product lookup by unique Amazon ASIN / `product_id`.
* **Dynamic Categories:** Sidebar with dynamically fetched categories and featured product sampling (`$sample`).

### 🤖 2. Generative AI Summaries (Google Gemini)

* **Automated Review Analysis:** On each product page, the `gemini-3.5-flash` model analyzes a random sample of 15 approved reviews and produces a concise report divided into **Key Pros** and **Things to Know (Cons)**.
* **Smart Cache (MongoDB TTL):** Generated summaries are stored in the `AI_Summaries` collection and cached for **30 minutes**, reducing latency and API costs. Administrators can force a live refresh (`?force=true`).

### 🖼️ 3. Automated Image Acquisition Pipeline (`fetch_images_gpu.py`)

Since the original dataset does not include product images, the project provides a dedicated AI script running on GPU (CUDA) or CPU:

* **NLP & Query Cleaning:** Uses `spaCy` (`en_core_web_sm`) and `wordninja` to extract key nouns and split concatenated words in product titles.
* **Visual Verification with OpenAI CLIP:** Fetches image candidates from search engines (DuckDuckGo / Bing) and scores their match against the product title using **`openai/clip-vit-large-patch14`** (filtering out logos, banners, and unrelated backgrounds).
* **WebP Optimization & State Tracking:** Converts verified images to lightweight `.webp` files (saved in `frontend/static/product_images/`), stores metadata in the `product_images` collection, and tracks progress in `fetch_images_state.json`.

### 💬 4. Review System & Moderation Workflow

* **User Reviews:** Authenticated users can submit star ratings (1–5) along with a headline and review body.
* **Moderation Queue:** Every newly submitted or edited review defaults to `pending` status and becomes publicly visible only after administrator approval.
* **"My Reviews" Dashboard:** Users can view all their submitted reviews, track their moderation status (`PENDING` / `APPROVED` / `REJECTED`), and edit or delete them.

### 🛡️ 5. Admin Panel & Security

* **Content & User Management:** Approve or reject pending reviews, search and delete any review across the platform, perform full CRUD operations on products, and manage user accounts (**Ban / Unban / Delete**).
* **JWT Authentication:** Sessions secured with `HS256` tokens stored in **`HttpOnly`** cookies (`SameSite=Lax`) with role-based access control (`user` / `admin`).

## 🏗️ System Architecture & Project Structure

The application consists of three main layers:

1. **Data Processing Layer (ETL & ML):** Scripts `generate_filtered_reviews_csv.py`, `create_mongo_db.py`, the `PySpark` pipeline (`pyspark_amazon.py` + `tfidf_model` + `product_vectors_parquet`), and `fetch_images_gpu.py`.
2. **Backend Layer (REST API):** **Flask** server (`backend/app.py`) served in production via **Gunicorn** (`backend/wsgi.py`, `backend/gunicorn_config.py`), integrating PySpark, MongoDB, and the Gemini API.
3. **Client Layer (Frontend):** **SvelteKit** web application (`frontend/src/routes/...`) communicating with the backend API using session cookies (`credentials: 'include'`).

### Repository Structure

```text
├── backend/
│   ├── Spark_Amazon/
│   │   └── output/
│   │       └── Amazon_Search_Model/          # Trained TF-IDF model and Parquet vectors
│   ├── generate_data_to_database/
│   │   ├── fetch_images_gpu.py               # Product image fetcher & CLIP verifier
│   │   ├── fetch_images_state.json           # Image fetching progress state
│   │   └── generate_filtered_reviews_csv.py  # Raw Parquet -> filtered CSV generator
│   ├── app.py                                # Main Flask REST API application
│   ├── create_mongo_db.py                    # Batch import of CSV data into MongoDB
│   ├── gunicorn_config.py                    # Production Gunicorn configuration
│   ├── models.py                             # Data models
│   ├── pyspark_amazon.py                     # PySpark MLlib pipeline (TF-IDF & search)
│   ├── requirements.txt                      # Python dependencies
│   └── wsgi.py                               # WSGI entry point for Gunicorn
├── frontend/
│   ├── src/
│   │   ├── lib/
│   │   └── routes/
│   │       ├── admin/                        # Admin dashboard
│   │       ├── login/                        # User login
│   │       ├── my-reviews/                   # User review management
│   │       ├── products/[id]/                # Product details + AI summary + reviews
│   │       ├── profile/                      # User profile
│   │       └── register/                     # User registration
│   ├── static/product_images/                # Optimized product thumbnails (.webp)
│   ├── styles/
│   ├── templates/
│   ├── package.json
│   ├── svelte.config.js
│   └── vite.config.js
├── .gitignore
└── README.md
```

### MongoDB Collections (`inteligentne_aplikacje`)

| Collection | Key Fields | Purpose |
| :--- | :--- | :--- |
| **`Products`** | `product_id`, `title`, `category`, `features_vector`, `aggregated_rating`, `primary_image` | Product metadata, thumbnail paths, and feature vector references. |
| **`Reviews`** | `review_id`, `product_id`, `user_id`, `review_headline`, `review_body`, `star_rating`, `status` | Customer reviews with moderation status (`pending`, `approved`, `rejected`). |
| **`Users`** | `user_id`, `username`, `email`, `password_hash`, `role`, `status` | User accounts, hashed passwords, roles (`user`/`admin`), and account status. |
| **`AI_Summaries`** | `product_id`, `generated_summary`, `last_updated` | 30-minute cache for review summaries generated by Google Gemini. |
| **`Categories`** | `name` | Indexed list of unique product categories. |
| **`product_images`** | `product_id`, `filename`, `url`, `clip_score`, `source` | Metadata for product images retrieved and verified by OpenAI CLIP. |

## 🛠️ Tech Stack

* **Backend:** Python 3.10+, Flask 3.1, Gunicorn 26.0, PyJWT, Flask-CORS
* **Big Data & ML:** Apache PySpark 3.5.2 (MLlib TF-IDF, Window Functions), Pandas, PyArrow
* **AI & Computer Vision:** Google Generative AI (`gemini-3.5-flash`), PyTorch, HuggingFace Transformers (`openai/clip-vit-large-patch14`), spaCy
* **Database:** MongoDB (PyMongo 4.17 / MongoEngine 0.29)
* **Frontend:** SvelteKit (Svelte 5, Vite), HTML5, CSS3

## 🚀 Installation, Port Configuration & Setup

### 1. Prerequisites

* **Python 3.10+** and **Node.js 18+** (for the SvelteKit frontend)
* **Java JDK 8 / 11 / 17** (required locally by **PySpark**)
* **MongoDB** running on port **`39012`** (or another port configured in `.env`)
* **Gemini API Key** from [Google AI Studio](https://aistudio.google.com/)

### 2. Clone the Repository & Install Backend Dependencies

```bash
git clone https://github.com/PChatys/Python-AmazonSmartReviews-Smart-Search-Engine.git
cd Python-AmazonSmartReviews-Smart-Search-Engine/backend

# Create a virtual environment
python -m venv venv
source venv/bin/activate        # Linux / macOS
# venv\Scripts\Activate.ps1     # Windows PowerShell

# Install Python packages
pip install -r requirements.txt
```

### 3. Configure `.env` and Ports

Create a `.env` file inside the `backend/` directory. Default ports used across the project:

* **MongoDB:** `39012`
* **Backend API (Flask / Gunicorn):** `59012`
* **Frontend (Vite / SvelteKit):** `5173` (or `50012` in preview/production mode)

Example `backend/.env` configuration:

```env
# --- SECURITY & JWT ---
SECRET_KEY=your_very_secret_jwt_key_change_me
JWT_ACCESS_EXP=60

# --- MONGODB DATABASE ---
MONGO_URI=mongodb://localhost:39012/
MONGO_DB=inteligentne_aplikacje

# --- PYSPARK MODEL PATH ---
MODEL_PATH=Spark_Amazon/output/Amazon_Search_Model

# --- GOOGLE GEMINI API ---
GEMINI_API_KEY=AIzaSyYourGoogleGeminiApiKey
```

> **CORS Note:** `backend/app.py` defines allowed `origins` for `HttpOnly` session cookies (including `http://localhost:5173` and `http://localhost:50012`). If you run the frontend on a different port or local network IP, add it to the `CORS(...)` configuration in `backend/app.py`.

### 4. Generate Dataset & Seed MongoDB (Required Before First Run)

Because the `.csv` dataset is excluded from Git due to its file size, you must generate it locally before running the database import script:

1. **Download the source `.parquet` file** (e.g., `amazon_reviews_2015.parquet` from the ClickHouse Amazon Reviews dataset) and place it locally in your workspace.
2. **Update file paths and output filename in `backend/generate_data_to_database/generate_filtered_reviews_csv.py`:**
   * Set `input_parquet` to the path of your downloaded `.parquet` file.
   * Set `output_csv` to the target filename and path (e.g., `amazon_reviews_all_data_filtered_100_min_opini_100_max_opini.csv`) matching the path expected by `create_mongo_db.py`.
3. **Run the CSV generation script:**
   ```bash
   python generate_data_to_database/generate_filtered_reviews_csv.py
   ```
4. **Import the generated `.csv` file into MongoDB:**
   ```bash
   python create_mongo_db.py
   ```
5. *(Optional)* **Rebuild the PySpark TF-IDF model and product vectors** (if not using the prebuilt artifacts in `Spark_Amazon/output/Amazon_Search_Model`):
   ```bash
   python pyspark_amazon.py
   ```
6. *(Optional)* **Fetch and verify product images (CLIP + GPU/CPU):**
   ```bash
   python generate_data_to_database/fetch_images_gpu.py
   ```

### 5. Running the Application

#### A. Start the Backend (Port `59012`)

Inside `backend/`:

* **Development mode (Flask):**
  ```bash
  python app.py
  ```
* **Production mode (Gunicorn – Linux/WSL):**
  ```bash
  gunicorn -c gunicorn_config.py wsgi:app
  ```
  *(The `gunicorn_config.py` setup launches 4 workers and 2 threads listening on `0.0.0.0:59012` with a `600s` timeout for Spark queries).*

#### B. Start the SvelteKit Frontend (Port `5173` / `50012`)

```bash
cd ../frontend
npm install

# Development server (default port 5173)
npm run dev

# Or run on port 50012
npm run dev -- --port 50012 --host
```

## 📡 REST API Reference

### 🔑 Authentication (`/api/auth`)

* `POST /api/auth/register` - Register a new account (the first user with username `admin` is granted administrator privileges).
* `POST /api/auth/login` - Authenticate user, check account lock status, and set the `access_token` (`HttpOnly`) cookie.
* `POST /api/auth/logout` - Log out and clear the session cookie.
* `GET /api/auth/me` - Retrieve currently authenticated user details from the JWT token.

### 🔎 Catalog, Search & AI (`/api/search`, `/api/products`)

* `GET /api/status` - Check API health status.
* `GET /api/products/sample` - Fetch 10 random products for the home page.
* `GET /api/categories` & `GET /api/categories/<category_name>?page=X` - Retrieve all categories and paginated products per category.
* `GET /api/search/<query>?page=X&type=<semantic|title|id>` - Multi-mode search engine (PySpark MLlib / Regex / ID).
* `GET /api/products/<product_id>` - Fetch product details along with any cached AI summary.
* `GET /api/products/<product_id>/ai-summary?force=<true|false>` - Generate a pros & cons summary via Gemini AI (with a 30-minute MongoDB cache).

### 💬 User Reviews (`/api/products/<id>/reviews`, `/api/user/reviews`)

* `GET /api/products/<product_id>/reviews` - Retrieve `approved` reviews (plus the logged-in user's own `pending` reviews).
* `POST /api/products/<product_id>/reviews` - Submit a new review (initial status: `pending`).
* `PUT / DELETE /api/products/<product_id>/reviews/<review_id>` - Edit (resets status to `pending`) or delete the user's own review.
* `GET /api/user/reviews` - Fetch all reviews submitted by the current user along with product titles.

### ⚙️ Admin Panel (`/api/admin/*` – requires `admin` role)

* **Products:** `GET / POST /api/admin/products`, `PUT / DELETE /api/admin/products/<product_id>`
* **Users:** `GET /api/admin/users`, `PUT /api/admin/users/<user_id>/status` (ban/unban), `DELETE /api/admin/users/<user_id>`
* **Review Moderation:** `GET /api/admin/reviews/pending`, `PUT /api/admin/reviews/<review_id>/status` (`approved`/`rejected`), `GET /api/admin/all-reviews`, `DELETE /api/admin/reviews/<review_id>`

## 👨‍💻 Author

**Patryk Chatys** 

Project developed for the *Intelligent Applications* course - Semantic Product Search Engine with Generative AI Review Summarization.
