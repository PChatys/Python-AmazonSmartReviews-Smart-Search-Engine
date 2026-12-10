<script>
    import { onMount } from 'svelte';
    import { api } from '$lib/api';

   
    let userReviews = $state([]);
    let loading = $state(true);
    let errorMessage = $state('');

    // Stan do obsługi okienka edycji (modal)
    let editingReview = $state(null);
    let newHeadline = $state('');
    let newBody = $state('');
    let newRating = $state(5);

    // Pobranie opinii po załadowaniu komponentu
    onMount(async () => {
        try {
            const response = await api.getUserReviews();
            if (response.status === 'success') {
                userReviews = response.reviews;
            }
        } catch (e) {
            errorMessage = "Nie udało się pobrać Twoich opinii: " + e.message;
        } finally {
            loading = false;
        }
    });

    // Funkcja usuwania opinii z poziomu profilu
    async function handleDelete(productId, reviewId) {
        if (!confirm("Czy na pewno chcesz usunąć tę opinię?")) return;
        try {
            await api.deleteReview(productId, reviewId);
            // Odświeżenie listy na ekranie
            userReviews = userReviews.filter(r => r.review_id !== reviewId);
        } catch (e) {
            alert("Błąd podczas usuwania: " + e.message);
        }
    }

    
    function openEditModal(review) {
        editingReview = review;
        newHeadline = review.review_headline;
        newBody = review.review_body;
        newRating = review.star_rating;
    }

    // Zapisanie edytowanej opinii
    async function handleSave() {
        if (!editingReview) return;
        try {
            const updatedData = {
                review_headline: newHeadline,
                review_body: newBody,
                star_rating: newRating
            };

            await api.updateReview(editingReview.product_id, editingReview.review_id, updatedData);

            // Aktualizacja lokalnego stanu, aby zmiany były widoczne, a status zmienił się na 'pending'
            const index = userReviews.findIndex(r => r.review_id === editingReview.review_id);
            if (index !== -1) {
                userReviews[index] = { 
                    ...userReviews[index], 
                    ...updatedData,
                    status: 'pending' 
                };
            }
            editingReview = null;
            alert("Opinia została zaktualizowana i przekazana do ponownej moderacji.");
        } catch (e) {
            alert("Błąd podczas edycji: " + e.message);
        }
    }
</script>

<div class="profile-container">
    <h2>Twoje opinie o produktach</h2>
    <p class="subtitle">Lista wszystkich wystawionych przez Ciebie recenzji, od najnowszych.</p>

    {#if loading}
        <p class="info-msg">Ładowanie Twoich opinii...</p>
    {:else if errorMessage}
        <p class="error-msg">{errorMessage}</p>
    {:else if userReviews.length === 0}
        <p class="info-msg">Nie wystawiłeś jeszcze żadnej opinii.</p>
    {:else}
        <div class="reviews-list">
            {#each userReviews as review}
                <div class="review-box">
                    <div class="review-header">
                        <span class="stars">{"★".repeat(review.star_rating)}{"☆".repeat(5 - review.star_rating)}</span>
                        <span class="date">{review.review_date}</span>
                        
                        <span class="status-badge {review.status}">
                            {review.status === 'approved' ? 'Zatwierdzona' : 'Oczekująca na moderację'}
                        </span>
                    </div>

                    <h4 class="headline">{review.review_headline || 'Brak tytułu'}</h4>
                    <p class="body">{review.review_body}</p>
                    <small class="prod-id">ID Produktu: <a href="/products/{review.product_id}">{review.product_id}</a></small>

                    <div class="actions">
                        <button class="btn-edit" onclick={() => openEditModal(review)}>Edytuj</button>
                        <button class="btn-delete" onclick={() => handleDelete(review.product_id, review.review_id)}>Usuń</button>
                    </div>
                </div>
            {/each}
        </div>
    {/if}
</div>

{#if editingReview}
    <div class="modal-overlay">
        <div class="modal-content">
            <h3>Edytuj swoją opinię</h3>
            
            <label>Ocena:</label>
            <select bind:value={newRating}>
                <option value={1}>1/5</option>
                <option value={2}>2/5</option>
                <option value={3}>3/5</option>
                <option value={4}>4/5</option>
                <option value={5}>5/5</option>
            </select>

            <label>Nagłówek:</label>
            <input type="text" bind:value={newHeadline} />

            <label>Treść opinii:</label>
            <textarea bind:value={newBody} rows="4"></textarea>

            <div class="modal-actions">
                <button class="btn-save" onclick={handleSave}>Zapisz zmiany</button>
                <button class="btn-cancel" onclick={() => editingReview = null}>Anuluj</button>
            </div>
        </div>
    </div>
{/if}

<style>
    .profile-container { max-width: 800px; margin: 0 auto; padding: 20px; font-family: sans-serif; }
    .subtitle { color: #666; margin-bottom: 20px; }
    .reviews-list { display: flex; flex-direction: column; gap: 15px; }
    .review-box { border: 1px solid #ddd; padding: 15px; border-radius: 8px; background: #fefefe; position: relative; }
    .review-header { display: flex; align-items: center; gap: 10px; margin-bottom: 8px; }
    .stars { color: #ffa41c; font-weight: bold; }
    .date { color: #777; font-size: 0.9rem; }
    
    /* Style dla statusów */
    .status-badge { font-size: 0.8rem; padding: 3px 8px; border-radius: 12px; margin-left: auto; font-weight: bold; }
    .status-badge.approved { background-color: #e6f4ea; color: #137333; }
    .status-badge.pending { background-color: #fef7e0; color: #b06000; }

    .headline { margin: 5px 0; font-size: 1.1rem; color: #111; }
    .body { color: #333; line-height: 1.4; margin-bottom: 10px; }
    .prod-id { color: #0066c0; font-size: 0.8rem; }
    .actions { margin-top: 10px; display: flex; gap: 10px; }
    
    .btn-edit, .btn-delete { padding: 6px 12px; border: none; border-radius: 4px; cursor: pointer; font-size: 0.85rem; }
    .btn-edit { background: #e7f3ff; color: #0066cc; }
    .btn-delete { background: #ffebe9; color: #cc0000; }
    
    /* Style Okna Modalnego */
    .modal-overlay { position: fixed; top: 0; left: 0; width: 100%; height: 100%; background: rgba(0,0,0,0.5); display: flex; align-items: center; justify-content: center; z-index: 1000; }
    .modal-content { background: white; padding: 25px; border-radius: 8px; width: 100%; max-width: 500px; display: flex; flex-direction: column; gap: 10px; }
    .modal-content input, .modal-content textarea, .modal-content select { padding: 8px; border: 1px solid #ccc; border-radius: 4px; width: 100%; box-sizing: border-box; }
    .modal-actions { display: flex; justify-content: flex-end; gap: 10px; margin-top: 15px; }
    .btn-save { background: #2cc165; color: white; border: none; padding: 8px 16px; border-radius: 4px; cursor: pointer; }
    .btn-cancel { background: #888; color: white; border: none; padding: 8px 16px; border-radius: 4px; cursor: pointer; }
</style>