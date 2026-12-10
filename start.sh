#!/bin/bash

BASE_DIR="/home/s49012/AmazonSmartReviews"

cleanup() {
    echo -e "\nZamykanie serwera Gunicorn (PID: $BACKEND_PID)..."
    kill $BACKEND_PID
    exit 0
}
trap cleanup SIGINT SIGTERM

echo "=> Zatrzymywanie starych procesów Gunicorn i Vite..."
pkill -9 gunicorn
pkill -f vite 
# fuser -k 50012/tcp 2>/dev/null # Opcjonalnie, jeśli pkill -f vite nie zadziała

echo "=> Uruchamianie backendu (Gunicorn)..."
cd "$BASE_DIR/backend" || { echo "Błąd: Brak katalogu backend"; exit 1; }

source "$BASE_DIR/.env/bin/activate"

gunicorn -c gunicorn_config.py wsgi:app &
BACKEND_PID=$!

sleep 2

echo "=> Sprawdzanie Gunicorn (port 59012):"
netstat -tulpn | grep :59012

echo "=> Sprawdzanie MongoDB (port 39012):"
netstat -tulpn | grep :39012

echo "=> Uruchamianie frontendu (Svelte)..."
cd "$BASE_DIR/frontend" || { echo "Błąd: Brak katalogu frontend"; exit 1; }
npm run dev