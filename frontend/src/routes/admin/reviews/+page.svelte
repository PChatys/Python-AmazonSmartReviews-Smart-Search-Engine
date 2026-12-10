<script>
    import { onMount } from 'svelte';
    import { goto } from '$app/navigation';
    import { api } from '$lib/api';
    import { appState } from '$lib/store.svelte.js';

    let pendingReviews = $state([]);
    let loading = $state(true);
    let toast = $state({ text: '', type: '' });

    function showToast(text, type = 'success') {
        toast = { text, type };
        setTimeout(() => { toast = { text: '', type: '' }; }, 3000);
    }

    onMount(async () => {
        // Zabezpieczenie przed brakiem uprawnień
        if (!appState.isAuthenticated || appState.user?.role !== 'admin') {
            goto('/');
            return;
        }
        
        try {
            const data = await api.getPendingReviews();
            pendingReviews = data.reviews || [];
        } catch (e) {
            showToast("Błąd pobierania opinii: " + e.message, "error");
        } finally {
            loading = false;
        }
    });

    async function handleStatusUpdate(reviewId, newStatus) {
        try {
            await api.updateReviewStatus(reviewId, newStatus);
            
            // Usunięcie opinii z listy (żeby nie trzeba było odświeżać strony)
            pendingReviews = pendingReviews.filter(r => r.review_id !== reviewId);
            
            const actionText = newStatus === 'approved' ? 'zatwierdzona' : 'odrzucona';
            showToast(`Opinia została ${actionText}.`, 'success');
        } catch (e) {
            showToast("Wystąpił błąd: " + e.message, "error");
        }
    }
</script>

<div class="admin-page">
    <div class="header-section">
        <a href="/admin" class="back-link">← Wróć do panelu</a>
        <h1>Oczekujące opinie</h1>
        <p>Sprawdź opinie użytkowników przed ich publikacją.</p>
    </div>

    {#if loading}
        <p>Ładowanie opinii...</p>
    {:else if pendingReviews.length === 0}
        <div class="empty-state card">
            <p>🎉 Super! Nie masz żadnych opinii oczekujących na zatwierdzenie.</p>
        </div>
    {:else}
        <div class="reviews-list">
            {#each pendingReviews as review}
                <div class="card review-item">
                    <div class="review-header">
                        <div>
                            <span class="user-badge">Autor: {review.username || review.user_id}</span>
                            <span class="product-id">Produkt ID: {review.product_id}</span>
                        </div>
                        
                        <div class="admin-actions">
                            <button class="btn-approve" onclick={() => handleStatusUpdate(review.review_id, 'approved')}>
                                ✓ Zatwierdź
                            </button>
                            <button class="btn-reject" onclick={() => handleStatusUpdate(review.review_id, 'rejected')}>
                                ✕ Odrzuć
                            </button>
                        </div>
                    </div>
                    
                    <h4 class="headline">{review.review_headline || 'Bez tytułu'}</h4>
                    <p class="body-text">{review.review_body}</p>
                    
                    <div class="meta">
                        <span>Ocena: {review.star_rating}/5</span>
                        <span class="date">Data: {review.review_date || 'Brak daty'}</span>
                    </div>
                </div>
            {/each}
        </div>
    {/if}
</div>

{#if toast.text}
    <div class="toast {toast.type}">
        {toast.text}
    </div>
{/if}

<style>
    .admin-page { max-width: 900px; margin: 0 auto; padding: 20px; }
    .header-section { margin-bottom: 30px; }
    .header-section h1 { margin: 10px 0 5px 0; color: #0f172a; }
    .header-section p { margin: 0; color: #64748b; }
    .back-link { color: #f97316; text-decoration: none; font-weight: bold; font-size: 0.9rem; }
    .back-link:hover { text-decoration: underline; }

    .card { background: #fff; padding: 20px; border-radius: 8px; border: 1px solid #e2e8f0; margin-bottom: 20px; box-shadow: 0 2px 4px rgba(0,0,0,0.02);}
    
    .review-header { display: flex; justify-content: space-between; align-items: flex-start; border-bottom: 1px solid #f1f5f9; padding-bottom: 15px; margin-bottom: 15px; }
    .user-badge { display: block; font-weight: bold; color: #334155; margin-bottom: 5px;}
    .product-id { font-size: 0.8rem; color: #94a3b8; font-family: monospace; }
    
    .headline { margin: 0 0 8px 0; color: #0f172a; font-size: 1.1rem; }
    .body-text { margin: 0 0 15px 0; color: #334155; line-height: 1.5; }
    
    .meta { display: flex; justify-content: space-between; font-size: 0.9rem; color: #64748b; background: #f8fafc; padding: 10px 15px; border-radius: 6px;}
    .empty-state { text-align: center; padding: 40px; color: #64748b; font-size: 1.1rem;}

    /* Przyciski Admina */
    .admin-actions { display: flex; gap: 10px; }
    .admin-actions button { padding: 8px 14px; border-radius: 6px; border: none; cursor: pointer; font-size: 0.85rem; font-weight: bold; transition: opacity 0.2s; color: white;}
    .admin-actions button:hover { opacity: 0.8; }
    .btn-approve { background: #22c55e; }
    .btn-reject { background: #ef4444; }

    /* Toast Powiadomienia */
    .toast { position: fixed; bottom: 20px; right: 20px; padding: 15px 25px; border-radius: 8px; color: white; font-weight: bold; z-index: 9999; box-shadow: 0 4px 12px rgba(0,0,0,0.15); animation: slideIn 0.3s ease-out; }
    .toast.success { background-color: #22c55e; }
    .toast.error { background-color: #ef4444; }
    @keyframes slideIn { from { transform: translateY(100%); opacity: 0; } to { transform: translateY(0); opacity: 1; } }
</style>