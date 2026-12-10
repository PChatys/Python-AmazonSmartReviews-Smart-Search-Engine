<script>
    import { onMount } from 'svelte';
    import { api } from '$lib/api';

    let myReviews = $state([]);
    let loading = $state(true);
    
    let editingReview = $state(null);
    let isSubmitting = $state(false);
    let toast = $state({ text: '', type: '' });

    function showToast(text, type = 'success') {
        toast = { text, type };
        setTimeout(() => { toast = { text: '', type: '' }; }, 3000);
    }

    async function fetchReviews() {
        try {
            const data = await api.getUserReviews();
            myReviews = data.reviews || [];
        } catch (e) {
            console.error("Błąd ładowania opinii:", e);
        }
    }

    onMount(async () => {
        await fetchReviews();
        loading = false;
    });

    async function handleSave() {
        if (isSubmitting || !editingReview) return;
        isSubmitting = true;
        
        try {
            await api.updateReview(editingReview.product_id, editingReview.review_id, {
                review_headline: editingReview.review_headline,
                review_body: editingReview.review_body,
                star_rating: editingReview.star_rating
            });
            
            editingReview = null; 
            await fetchReviews(); 
            showToast('Opinia została zaktualizowana!'); 
        } catch (e) {
            showToast('Błąd zapisu: ' + e.message, 'error');
        } finally {
            isSubmitting = false;
        }
    }

    async function handleDelete(productId, reviewId) {
        if (!confirm("Czy na pewno chcesz usunąć tę opinię?")) return;
        
        try {
            await api.deleteReview(productId, reviewId);
            await fetchReviews(); 
            showToast('Opinia została usunięta.');
        } catch (e) {
            showToast('Błąd podczas usuwania: ' + e.message, 'error');
        }
    }
</script>

<div class="page-container">
    <h1>Moje opinie</h1>
    
    {#if loading}
        <p class="loading-state">Ładowanie Twoich opinii...</p>
    {:else if myReviews.length === 0}
        <div class="empty-state card">
            <p>Nie dodałeś jeszcze żadnych opinii.</p>
            <a href="/">Wróć do wyszukiwarki</a>
        </div>
    {:else}
        <div class="reviews-list">
            {#each myReviews as review}
                <div class="card review-item">
                    <div class="review-header">
                        <div class="product-info">
                            <h3 class="product-title">{review.product_title}</h3>
                            <span class="product-id">ID: {review.product_id}</span>
                        </div>
                        
                        <div class="review-actions">
                            <button class="btn-edit" onclick={() => editingReview = { ...review }}>Edytuj</button>
                            <button class="btn-delete" onclick={() => handleDelete(review.product_id, review.review_id)}>Usuń</button>
                        </div>
                    </div>
                    
                    <h4 class="headline">{review.review_headline || 'Bez tytułu'}</h4>
                    <p class="body-text">{review.review_body}</p>
                    
                    <div class="meta">
                        <span>Ocena: {review.star_rating}/5</span>
                        <span class="status {review.status.toLowerCase()}">Status: {review.status}</span>
                    </div>
                    
                    {#if review.review_date}
                        <small class="date">Dodano: {review.review_date}</small>
                    {/if}
                </div>
            {/each}
        </div>
    {/if}
</div>

{#if editingReview}
    <div class="modal-overlay" onclick={(e) => { if (e.target === e.currentTarget) editingReview = null; }}>
        <div class="modal-content">
            <h3>Edytuj opinię</h3>
            
            <label for="headline">Nagłówek</label>
            <input id="headline" bind:value={editingReview.review_headline} placeholder="Nagłówek opinii" />
            
            <label for="body">Treść</label>
            <textarea id="body" bind:value={editingReview.review_body} placeholder="Treść opinii..."></textarea>
            
            <label for="rating">Ocena</label>
            <select id="rating" bind:value={editingReview.star_rating}>
                <option value={5}>★★★★★ (5/5)</option>
                <option value={4}>★★★★☆ (4/5)</option>
                <option value={3}>★★★☆☆ (3/5)</option>
                <option value={2}>★★☆☆☆ (2/5)</option>
                <option value={1}>★☆☆☆☆ (1/5)</option>
            </select>
            
            <div class="actions">
                <button class="btn-secondary" onclick={() => editingReview = null}>Anuluj</button>
                <button class="btn-primary" onclick={handleSave} disabled={isSubmitting}>
                    {isSubmitting ? 'Zapisywanie...' : 'Zapisz zmiany'}
                </button>
            </div>
        </div>
    </div>
{/if}

{#if toast.text}
    <div class="toast {toast.type}">
        {toast.text}
    </div>
{/if}

<style>
    .page-container { max-width: 800px; margin: 0 auto; padding: 20px; }
    .card { background: #fff; padding: 20px; border-radius: 8px; border: 1px solid #e2e8f0; margin-bottom: 20px; box-shadow: 0 2px 4px rgba(0,0,0,0.02);}
    
    .review-header { display: flex; justify-content: space-between; align-items: flex-start; border-bottom: 1px solid #f1f5f9; padding-bottom: 15px; margin-bottom: 15px; }
    .product-info { display: flex; flex-direction: column; gap: 4px; }
    .product-title { margin: 0; font-size: 1.1rem; color: #0f172a; font-weight: 700; }
    .product-id { font-size: 0.8rem; color: #94a3b8; font-family: monospace; }
    
    .headline { margin: 0 0 8px 0; color: #f97316; font-size: 1rem; }
    .body-text { margin: 0 0 15px 0; color: #334155; line-height: 1.5; }
    
    .meta { display: flex; justify-content: space-between; font-size: 0.9rem; color: #64748b; background: #f8fafc; padding: 10px 15px; border-radius: 6px;}
    .status { font-weight: bold; text-transform: uppercase; font-size: 0.8rem;}
    .status.approved { color: #22c55e; }
    .status.pending { color: #eab308; }
    .status.rejected { color: #ef4444; }
    
    .date { display: block; margin-top: 10px; color: #cbd5e1; font-size: 0.8rem; }
    
    .empty-state { text-align: center; padding: 40px; color: #64748b; }
    .empty-state a { display: inline-block; margin-top: 15px; color: #f97316; font-weight: bold; text-decoration: none;}

    /* Style Przycisków Akcji */
    .review-actions { display: flex; gap: 10px; }
    .review-actions button { padding: 8px 14px; border-radius: 6px; border: none; cursor: pointer; font-size: 0.85rem; font-weight: bold; transition: background 0.2s; }
    .btn-edit { background: #e0e7ff; color: #4338ca; }
    .btn-edit:hover { background: #c7d2fe; }
    .btn-delete { background: #fee2e2; color: #991b1b; }
    .btn-delete:hover { background: #fecaca; }

    
    .modal-overlay { position: fixed; top: 0; left: 0; right: 0; bottom: 0; background: rgba(0,0,0,0.5); display: flex; justify-content: center; align-items: center; z-index: 1000; }
    .modal-content { background: white; padding: 30px; border-radius: 12px; width: 100%; max-width: 450px; display: flex; flex-direction: column; gap: 15px; }
    .modal-content h3 { margin-top: 0; color: #0f172a; }
    .modal-content label { font-weight: bold; font-size: 0.9rem; color: #334155; margin-bottom: -10px; }
    .modal-content input, .modal-content textarea, .modal-content select { padding: 10px; border: 1px solid #cbd5e1; border-radius: 6px; font-family: inherit; font-size: 1rem; }
    .modal-content textarea { height: 100px; resize: vertical; }
    .actions { display: flex; gap: 10px; justify-content: flex-end; margin-top: 10px; }
    .btn-primary { background: #f97316; color: white; padding: 8px 16px; border-radius: 6px; border: none; cursor: pointer; font-weight: bold; }
    .btn-primary:disabled { opacity: 0.6; cursor: not-allowed; }
    .btn-secondary { background: #e2e8f0; color: #475569; padding: 8px 16px; border-radius: 6px; border: none; cursor: pointer; font-weight: bold; }

    /* Toast Powiadomienia */
    .toast { position: fixed; bottom: 20px; right: 20px; padding: 15px 25px; border-radius: 8px; color: white; font-weight: bold; z-index: 9999; box-shadow: 0 4px 12px rgba(0,0,0,0.15); animation: slideIn 0.3s ease-out; }
    .toast.success { background-color: #22c55e; }
    .toast.error { background-color: #ef4444; }
    @keyframes slideIn { from { transform: translateY(100%); opacity: 0; } to { transform: translateY(0); opacity: 1; } }
</style>