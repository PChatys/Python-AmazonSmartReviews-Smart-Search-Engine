import json
import logging
import os
import random
import re
import time
import urllib.parse
import warnings
from datetime import datetime, timezone
from io import BytesIO

import requests
import spacy
import torch
import wordninja
from dotenv import load_dotenv
from PIL import Image
from pymongo import MongoClient
from requests.adapters import HTTPAdapter
from transformers import CLIPModel, CLIPProcessor

try:
    from ddgs import DDGS
except ImportError:
    from duckduckgo_search import DDGS

os.environ["HF_HUB_DISABLE_SYMLINKS_WARNING"] = "1"
logging.getLogger("transformers").setLevel(logging.ERROR)
warnings.filterwarnings("ignore", category=UserWarning, module="PIL")

BASE_DIR = os.path.dirname(os.path.abspath(__file__))
BACKEND_DIR = os.path.abspath(os.path.join(BASE_DIR, ".."))
load_dotenv(dotenv_path=os.path.join(BACKEND_DIR, ".env"), override=True)

MONGO_URI = os.getenv("MONGO_URI", "mongodb://localhost:39012/")
MONGO_DB = os.getenv("MONGO_DB", "inteligentne_aplikacje")

OUTPUT_IMG_DIR = r"D:\Inteligetne_aplikacje\Gotowy_projekt\AmazonSmartReviews\frontend\static\product_images"
PUBLIC_IMG_PREFIX = "/product_images"
PROGRESS_FILE_PATH = os.path.join(BASE_DIR, "fetch_images_progress.log")
STATE_FILE_PATH = os.path.join(BASE_DIR, "fetch_images_state.json")
BATCH_SIZE = 100
MAX_FAILED_ATTEMPTS = 3

try:
    nlp = spacy.load("en_core_web_sm")
except OSError:
    import spacy.cli
    spacy.cli.download("en_core_web_sm")
    nlp = spacy.load("en_core_web_sm")

http_session = requests.Session()
adapter = HTTPAdapter(max_retries=1, pool_connections=10, pool_maxsize=10)
http_session.mount("http://", adapter)
http_session.mount("https://", adapter)

device = "cuda" if torch.cuda.is_available() else "cpu"
MODEL_NAME = "openai/clip-vit-large-patch14" if device == "cuda" else "openai/clip-vit-base-patch32"
print(f"Ładowanie modelu {MODEL_NAME} na {device.upper()}...")

clip_model = CLIPModel.from_pretrained(
    MODEL_NAME,
    torch_dtype=torch.float16 if device == "cuda" else torch.float32,
).to(device)
clip_model.eval()
clip_processor = CLIPProcessor.from_pretrained(MODEL_NAME)
print("Model CLIP gotowy!")


def load_state(state_path: str = STATE_FILE_PATH) -> dict:
    default_state = {
        "total_pool": None,
        "processed_ids": [],
        "failed_attempts": {},
        "last_product_id": None,
        "last_index": 0,
        "updated_at": None,
    }
    if not os.path.exists(state_path):
        return default_state
    try:
        with open(state_path, "r", encoding="utf-8") as f:
            data = json.load(f)
            if isinstance(data, dict):
                default_state.update(data)
                if not isinstance(default_state["processed_ids"], list):
                    default_state["processed_ids"] = []
                if not isinstance(default_state["failed_attempts"], dict):
                    default_state["failed_attempts"] = {}
    except Exception as e:
        print(f"[!] Błąd odczytu stanu {state_path}: {e}")
    return default_state


def save_state(state: dict, state_path: str = STATE_FILE_PATH) -> None:
    state["updated_at"] = datetime.now(timezone.utc).isoformat()
    tmp_path = f"{state_path}.tmp"
    try:
        with open(tmp_path, "w", encoding="utf-8") as f:
            json.dump(state, f, ensure_ascii=False, indent=2)
        os.replace(tmp_path, state_path)
    except Exception as e:
        print(f"   [!] Nie udało się zapisać pliku stanu JSON: {e}")


def append_progress_log(line: str, log_path: str = PROGRESS_FILE_PATH) -> None:
    timestamp = datetime.now().strftime("%Y-%m-%d %H:%M:%S")
    entry = f"[{timestamp}] {line}\n"
    try:
        with open(log_path, "a", encoding="utf-8") as f:
            f.write(entry)
    except Exception as e:
        print(f"   [!] Nie udało się zapisać do pliku postępu: {e}")


def clean_text_key(text: str) -> str:
    if not text:
        return ""
    text = text.replace("-", " ")
    text_clean = re.sub(r"[^\w\s]", "", str(text))
    return re.sub(r"\s+", " ", text_clean).strip().lower()


def load_pl_to_en(cache_path: str = "translation_cache.json") -> dict:
    pl_to_en = {}
    candidate_paths = [
        os.path.join(BASE_DIR, cache_path),
        os.path.join(BACKEND_DIR, cache_path),
        cache_path,
    ]
    found_path = next((p for p in candidate_paths if os.path.exists(p)), None)
    if found_path:
        try:
            with open(found_path, "r", encoding="utf-8") as f:
                en_to_pl = json.load(f)
                if isinstance(en_to_pl, dict):
                    for k, v in en_to_pl.items():
                        if k and v:
                            pl_to_en[clean_text_key(v)] = str(k).strip()
        except Exception as e:
            print(f"[!] Błąd wczytywania {found_path}: {e}")
    return pl_to_en


PL_TO_EN = load_pl_to_en()


def prepare_clean_image(image_bytes: bytes) -> bytes:
    if not image_bytes or not isinstance(image_bytes, (bytes, bytearray)):
        return b""
    try:
        limit_bytes = 15 * 1024 * 1024
        with Image.open(BytesIO(image_bytes)) as img:
            img.load()
            if img.width < 50 or img.height < 50:
                return b""

            if img.mode in ("RGBA", "LA") or (img.mode == "P" and "transparency" in img.info):
                rgba = img.convert("RGBA")
                bg = Image.new("RGB", rgba.size, (255, 255, 255))
                bg.paste(rgba, mask=rgba.split()[3])
                clean_img = bg
            else:
                clean_img = img.convert("RGB")

            if len(image_bytes) > limit_bytes or max(clean_img.size) > 2000:
                clean_img.thumbnail((1600, 1600), Image.Resampling.LANCZOS)

            buf = BytesIO()
            quality = 75 if len(image_bytes) > limit_bytes else 82
            clean_img.save(buf, format="WEBP", quality=quality, method=4)
            return buf.getvalue()
    except Exception:
        return b""


def evaluate_images_batch(images_bytes_list: list[bytes], search_term_en: str) -> list[tuple[float, bytes]]:
    valid_images = []
    valid_cleaned = []
    valid_indices = []

    for idx, raw_bytes in enumerate(images_bytes_list):
        clean = prepare_clean_image(raw_bytes)
        if clean:
            try:
                im = Image.open(BytesIO(clean))
                im.load()
                valid_images.append(im)
                valid_cleaned.append(clean)
                valid_indices.append(idx)
            except Exception:
                continue

    results = [(0.0, b"")] * len(images_bytes_list)
    if not valid_images:
        return results

    term_str = str(search_term_en).strip() or "product"
    labels = [
        f"a clear product photo of {term_str}",
        "a logo, poster, text document or background pattern",
        "unrelated item or empty background",
    ]

    try:
        inputs = clip_processor(
            text=labels,
            images=valid_images,
            return_tensors="pt",
            padding=True,
            truncation=True,
            max_length=77,
        ).to(device)

        with torch.no_grad():
            if device == "cuda":
                with torch.amp.autocast("cuda"):
                    outputs = clip_model(**inputs)
            else:
                outputs = clip_model(**inputs)

        probs = outputs.logits_per_image.softmax(dim=1)[:, 0].detach().cpu().tolist()
        for idx, score, clean_bytes in zip(valid_indices, probs, valid_cleaned):
            results[idx] = (float(score), clean_bytes)
    except Exception as e:
        print(f"   [!] Błąd oceny CLIP (pomijam partię): {e}")
    finally:
        for im in valid_images:
            try:
                im.close()
            except Exception:
                pass

    return results


def repair_glued_words(text: str) -> str:
    fixed = []
    for token in text.split():
        if len(token) > 5 and token.isalpha():
            try:
                fixed.extend(wordninja.split(token))
            except Exception:
                fixed.append(token)
        else:
            fixed.append(token)
    return " ".join(fixed)


def extract_nouns_nlp(text: str) -> set:
    if not text:
        return set()
    try:
        doc = nlp(text[:500])
        nouns = {t.text.lower() for t in doc if t.pos_ in ("NOUN", "PROPN")}
        lemmas = {t.lemma_.lower() for t in doc if t.pos_ in ("NOUN", "PROPN")}
        return nouns.union(lemmas)
    except Exception:
        return set()


def predict_search_queries(product_name_en: str) -> list[str]:
    base_name = str(product_name_en).strip()
    queries = [base_name] if base_name else []

    sanitized = repair_glued_words(re.sub(r"([a-z])([A-Z])", r"\1 \2", base_name).replace("-", " "))
    clean = re.sub(
        r"(?i)\b(\d+g|\d+kg|\d+ml|\d+oz|\d+lb|\d+pcs|\d+szt|set of \d+|pack of \d+|bag of \d+|small|large)\b",
        "",
        sanitized,
    )
    clean = re.sub(r"\s+", " ", re.sub(r"[^\w\s]", " ", clean)).strip()
    if clean and clean not in queries:
        queries.append(clean)

    detected_nouns = extract_nouns_nlp(clean)
    words = [w for w in clean.split() if len(w) > 2]
    for subq in [
        " ".join(words[-3:]) if len(words) >= 3 else "",
        " ".join(words[-2:]) if len(words) >= 2 else "",
    ]:
        if subq:
            subq_words = set(subq.lower().split())
            if not detected_nouns or not subq_words.isdisjoint(detected_nouns):
                queries.append(subq)

    return list(dict.fromkeys(q for q in queries if q))


def fetch_ddgs_urls(query: str, max_results: int = 4) -> list[str]:
    try:
        with DDGS() as ddgs:
            results = list(ddgs.images(f"{query} product photo", max_results=max_results))
            return [r.get("image") for r in results if isinstance(r, dict) and r.get("image")][:max_results]
    except Exception:
        return []


def fetch_bing_urls(query: str, max_results: int = 4) -> list[str]:
    url = f"https://www.bing.com/images/async?q={urllib.parse.quote(query)}&first=0&count={max_results}&scenario=ImageBasicHover"
    headers = {
        "User-Agent": "Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/120.0.0.0 Safari/537.36",
        "Accept-Language": "en-US,en;q=0.9,pl-PL,pl;q=0.8",
    }
    try:
        resp = http_session.get(url, headers=headers, timeout=(2.5, 4.0))
        if resp.status_code == 200:
            return re.findall(r"murl&quot;:&quot;(.*?)&quot;", resp.text)[:max_results]
    except Exception:
        pass
    return []


def get_verified_product_image(product_name: str):
    cleaned_key = clean_text_key(product_name)
    english_name = PL_TO_EN.get(cleaned_key, product_name)
    predicted_queries = predict_search_queries(english_name)

    best_bytes = None
    best_score = 0.0
    best_query = english_name
    best_source = "ddgs"

    headers = {
        "User-Agent": "Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/120.0.0.0 Safari/537.36",
        "Accept-Language": "en-US,en;q=0.9,pl-PL,pl;q=0.8",
    }

    for query in predicted_queries:
        source = "ddgs"
        image_urls = fetch_ddgs_urls(f"{query} product photo", max_results=4)

        if not image_urls:
            source = "bing"
            image_urls = fetch_bing_urls(f"{query} product photo", max_results=4)

        time.sleep(random.uniform(1.5, 3.0))

        raw_candidates = []
        for img_url in image_urls:
            if not isinstance(img_url, str) or not img_url.startswith(("http://", "https://")):
                continue
            try:
                res = http_session.get(img_url, timeout=(2.5, 4.0), headers=headers, stream=True)
                content_type = (res.headers.get("Content-Type") or "").lower()
                if res.status_code == 200 and ("image" in content_type or not content_type):
                    content = res.content
                    if 5000 < len(content) < 25 * 1024 * 1024:
                        raw_candidates.append(content)
            except Exception:
                continue

        if raw_candidates:
            scored_batch = evaluate_images_batch(raw_candidates, english_name)
            for score, clean_bytes in scored_batch:
                if clean_bytes and score > best_score:
                    best_score = score
                    best_bytes = clean_bytes
                    best_query = query
                    best_source = source

            if best_score >= 0.85 and best_bytes:
                return best_bytes, round(best_score, 4), best_query, best_source

    if best_bytes and best_score >= 0.55:
        return best_bytes, round(best_score, 4), best_query, best_source

    clean_label = urllib.parse.quote(product_name[:30])
    try:
        fb = http_session.get(f"https://placehold.co/600x400/png?text={clean_label}", timeout=(2.5, 4.0))
        if fb.status_code == 200:
            cleaned = prepare_clean_image(fb.content)
            if cleaned:
                return cleaned, 0.0, english_name, "placeholder"
    except Exception:
        pass

    return b"", 0.0, english_name, "none"


def main(limit: int | None = None):
    os.makedirs(OUTPUT_IMG_DIR, exist_ok=True)
    state = load_state()
    processed_set = set(state.get("processed_ids", []))
    failed_attempts = dict(state.get("failed_attempts", {}))

    client = None
    try:
        client = MongoClient(MONGO_URI, serverSelectionTimeoutMS=5000)
        db = client[MONGO_DB]
        products_col = db["Products"]
        images_col = db["product_images"]

        images_col.create_index("product_id")

        query_filter = {"primary_image": {"$in": [None, ""]}}
        remaining_unprocessed = products_col.count_documents(query_filter)

        if not state.get("total_pool"):
            already_done = products_col.count_documents({"primary_image": {"$nin": [None, ""]}})
            state["total_pool"] = already_done + remaining_unprocessed
            save_state(state)

        total_pool = state["total_pool"]
        current_counter = int(state.get("last_index") or 0)
        session_count = 0

        append_progress_log(
            f"=== START | Stan JSON: {STATE_FILE_PATH} | Łącznie w puli: {total_pool} | Pozostało bez zdjęcia: {remaining_unprocessed} ==="
        )

        while True:
            if limit is not None and session_count >= limit:
                break

            skip_ids = [
                pid for pid, count in failed_attempts.items()
                if isinstance(count, int) and count >= MAX_FAILED_ATTEMPTS
            ]

            batch_filter = dict(query_filter)
            excluded = processed_set.union(skip_ids)
            if excluded:
                batch_filter["product_id"] = {"$nin": list(excluded)}

            batch = list(
                products_col.find(
                    batch_filter,
                    {"_id": 1, "product_id": 1, "title": 1},
                ).limit(BATCH_SIZE)
            )

            if not batch:
                break

            for doc in batch:
                if limit is not None and session_count >= limit:
                    break

                prod_id = str(doc.get("product_id") or doc.get("_id"))
                if prod_id in processed_set:
                    continue

                title = str(doc.get("title") or "").strip()
                current_counter += 1
                session_count += 1
                label_counter = f"Produkt {current_counter} z {total_pool}"

                state["last_index"] = current_counter
                state["last_product_id"] = prod_id

                try:
                    if not title:
                        processed_set.add(prod_id)
                        state["processed_ids"] = list(processed_set)
                        save_state(state)
                        append_progress_log(f"{label_counter} [{prod_id}] | POMINIĘTO (brak tytułu)")
                        continue

                    print(f"\n{label_counter} [{prod_id}]: {title[:65]}")
                    img_bytes, score, used_query, source = get_verified_product_image(title)
                    if not img_bytes:
                        attempts = int(failed_attempts.get(prod_id, 0)) + 1
                        failed_attempts[prod_id] = attempts
                        state["failed_attempts"] = failed_attempts
                        save_state(state)

                        print(f"   [!] Nie udało się pozyskać obrazu (próba {attempts}/{MAX_FAILED_ATTEMPTS}).")
                        append_progress_log(
                            f"{label_counter} [{prod_id}] | BRAK OBRAZU (próba {attempts}/{MAX_FAILED_ATTEMPTS}) | {title[:60]}"
                        )
                        time.sleep(random.uniform(1.5, 3.0))
                        continue

                    safe_id = re.sub(r"[^\w\-]", "_", prod_id)
                    filename = f"produkt_{safe_id}.webp"
                    disk_path = os.path.join(OUTPUT_IMG_DIR, filename)
                    public_url = f"{PUBLIC_IMG_PREFIX}/{filename}"

                    with open(disk_path, "wb") as f:
                        f.write(img_bytes)

                    now = datetime.now(timezone.utc)
                    images_col.update_one(
                        {"product_id": prod_id, "filename": filename},
                        {
                            "$set": {
                                "product_id": prod_id,
                                "filename": filename,
                                "url": public_url,
                                "format": "webp",
                                "search_query_used": used_query,
                                "clip_score": score,
                                "source": source,
                                "is_primary": True,
                                "updated_at": now,
                            },
                            "$setOnInsert": {"created_at": now},
                        },
                        upsert=True,
                    )

                    products_col.update_one(
                        {"_id": doc["_id"]},
                        {"$set": {"primary_image": public_url}},
                    )

                    processed_set.add(prod_id)
                    failed_attempts.pop(prod_id, None)
                    state["processed_ids"] = list(processed_set)
                    state["failed_attempts"] = failed_attempts
                    save_state(state)

                    print(f"   [+] Zapisano {public_url} (CLIP: {score*100:.1f}%, źródło: {source})")
                    append_progress_log(
                        f"{label_counter} [{prod_id}] | OK -> {public_url} | CLIP: {score*100:.1f}% | źródło: {source} | fraza: {used_query}"
                    )
                    time.sleep(random.uniform(1.0, 2.5))
                except Exception as prod_err:
                    attempts = int(failed_attempts.get(prod_id, 0)) + 1
                    failed_attempts[prod_id] = attempts
                    state["failed_attempts"] = failed_attempts
                    save_state(state)

                    print(f"   [!] Błąd przy produkcie {prod_id}: {prod_err}")
                    append_progress_log(f"{label_counter} [{prod_id}] | BŁĄD: {prod_err}")
                    time.sleep(random.uniform(1.5, 3.0))
                    continue

        save_state(state)
        append_progress_log("=== KONIEC PARTII ===")
    except KeyboardInterrupt:
        save_state(state)
        print("\n[!] Przerwano przez użytkownika.")
        append_progress_log("=== PRZERWANO PRZEZ UŻYTKOWNIKA (Ctrl+C) ===")
    finally:
        if client is not None:
            client.close()


if __name__ == "__main__":
    main()