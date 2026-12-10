<script>
    import { onMount } from 'svelte';
    import { goto } from '$app/navigation';
    import { api } from '$lib/api';
    import { appState } from '$lib/store.svelte.js';

    let reviews = $state([]);
    let loading = $state(true);
    let searchQuery = $state('');
    let toast = $state({ text: '', type: '' });
    let currentPage = $state(1); // Nowy stan

    function showToast(text, type = 'success') {
        toast = { text, type };
        setTimeout(() => { toast = { text: '', type: '' }; }, 3000);
    }

    // Zmieniona funkcja: przyjmuje numer strony
    async function loadReviews(page = 1) {
        loading = true;
        try {
            // Przekazujemy page do API
            const data = await api.getAllReviewsAdmin(searchQuery, page);
            reviews = data.reviews || [];
            currentPage = page;
        } catch (e) {
            showToast("Błąd pobierania opinii: " + e.message, "error");
        } finally {
            loading = false;
        }
    }

    async function handleSearch(e) {
        if (e && e.key && e.key !== 'Enter') return;
        await loadReviews(1); // Resetujemy do 1 strony przy szukaniu
    }

    async function clearSearch() {
        searchQuery = '';
        await loadReviews(1);
    }

    async function deleteReview(reviewId) {
        if (!confirm("Czy na pewno chcesz BEZPOWROTNIE usunąć tę opinię z bazy?")) return;
        try {
            await api.deleteReviewAdmin(reviewId);
            reviews = reviews.filter(r => r.review_id !== reviewId);
            showToast("Opinia została usunięta.");
        } catch (e) {
            showToast("Błąd usuwania: " + e.message, "error");
        }
    }

    onMount(async () => {
        if (!appState.isAuthenticated || appState.user?.role !== 'admin') {
            goto('/');
            return;
        }
        await loadReviews(1);
        loading = false;
    });
</script>

<div class="admin-page">
    <div class="header-section">
        <a href="/admin" class="back-link">← Wróć do panelu</a>
        <h1>Zarządzanie opiniami</h1>
        <p>Wyszukuj opinie w bazie i usuwaj te nieodpowiednie.</p>
    </div>

    <div class="search-container card">
        <div class="search-bar">
            <input 
                type="text" 
                placeholder="Szukaj w treści, tytule lub po ID produktu/autora..." 
                bind:value={searchQuery}
                onkeydown={handleSearch}
            />
            {#if searchQuery}
                <button class="btn-clear" onclick={clearSearch} title="Wyczyść wyszukiwanie">✕</button>
            {/if}
        </div>
        <button class="btn-search" onclick={() => handleSearch()}>
            <span class="search-icon">🔍</span> Szukaj
        </button>
    </div>

    {#if loading}
        <p>Ładowanie opinii...</p>
    {:else}
        <div class="reviews-list">
            {#each reviews as review}
                <div class="card review-card">
                    <div class="review-content">
                        <strong>Produkt: {review.product_id}</strong> | Autor: {review.user_id}
                        <h4 style="margin: 5px 0;">{review.review_headline || 'Bez tytułu'}</h4>
                        <p style="margin: 5px 0;">{review.review_body}</p>
                    </div>
                    <button class="btn-delete" onclick={() => deleteReview(review.review_id)}>🗑️ Usuń</button>
                </div>
            {/each}
        </div>

        <div class="pagination">
            <button disabled={currentPage === 1} onclick={() => loadReviews(currentPage - 1)}>← Poprzednia</button>
            <span>Strona {currentPage}</span>
            <button disabled={reviews.length < 30} onclick={() => loadReviews(currentPage + 1)}>Następna →</button>
        </div>
    {/if}
</div>

{#if toast.text}
    <div class="toast {toast.type}">{toast.text}</div>
{/if}

<style>
    .admin-page { max-width: 900px; margin: 0 auto; padding: 20px; }
    .header-section { margin-bottom: 30px; }
    .back-link { color: #f97316; text-decoration: none; font-weight: bold; font-size: 0.9rem; }
    .back-link:hover { text-decoration: underline; }

    /* WYSZUKIWARKA */
    .search-container { display: flex; gap: 12px; border-radius: 8px; background-color: #f8fafc; border: 1px solid #e2e8f0; padding: 10px; box-shadow: 0 2px 4px rgba(0,0,0,0.02); margin-bottom: 25px; }
    .search-bar { position: relative; flex-grow: 1; display: flex; align-items: center; }
    .search-bar input { width: 100%; padding: 12px 40px 12px 14px; font-size: 1rem; border: 2px solid #e2e8f0; border-radius: 6px; outline: none; }
    .search-bar input:focus { border-color: #f97316; }
    .btn-clear { position: absolute; right: 12px; background: none; border: none; color: #94a3b8; cursor: pointer; font-size: 1.1rem; }
    .btn-search { padding: 10px 24px; background-color: #f97316; color: white; border: none; border-radius: 6px; cursor: pointer; font-weight: bold; display: flex; align-items: center; gap: 8px; }
    
    /* LISTA */
    .card { background: #fff; padding: 20px; border-radius: 8px; border: 1px solid #e2e8f0; }
    .review-card { display: flex; justify-content: space-between; align-items: center; margin-bottom: 10px; }
    .btn-delete { background: #ef4444; color: white; border: none; padding: 10px 15px; border-radius: 6px; cursor: pointer; font-weight: bold; }
    
    /* TOAST */
    .toast { position: fixed; bottom: 20px; right: 20px; padding: 15px 25px; border-radius: 8px; color: white; font-weight: bold; z-index: 9999; }
    .toast.success { background-color: #22c55e; }
    .toast.error { background-color: #ef4444; }

    .pagination { display: flex; justify-content: center; align-items: center; gap: 20px; margin-top: 20px; }
    .pagination button { padding: 10px 20px; border-radius: 6px; border: 1px solid #cbd5e1; background: white; cursor: pointer; font-weight: bold; color: #334155;}
    .pagination button:disabled { opacity: 0.5; cursor: not-allowed; }
    .pagination span { font-weight: bold; color: #64748b; }

    /*  wyglądu przycisku Usuń */
    .btn-delete {
        background-color: #ef4444 !important; 
        color: white !important;
        border: none !important;
        padding: 10px 20px !important; 
        border-radius: 6px !important;
        cursor: pointer !important;
        font-weight: bold !important;
        font-size: 0.85rem !important;
        display: inline-flex !important;
        align-items: center !important;
        justify-content: center !important;
        gap: 8px !important;
        min-width: 100px !important; 
        transition: opacity 0.2s !important;
    }

    .btn-delete:hover {
        opacity: 0.8 !important;
    }

    
    .review-card {
        display: flex;
        justify-content: space-between;
        align-items: center;
        background: #fff;
        padding: 20px;
        border-radius: 8px;
        border: 1px solid #e2e8f0;
        margin-bottom: 15px;
    }
    
</style>