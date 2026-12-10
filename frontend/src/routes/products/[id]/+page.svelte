<script>
    import { page } from '$app/stores';
    import { api } from '$lib/api';
    import { onMount } from 'svelte';
    import { appState } from '$lib/store.svelte.js'; // <--- DODAJ IMPORT

    let productId = $derived($page.params.id);
    
    let productDetails = $state(null);
    let aiSummary = $state(null);
    let reviews = $state([]);
    let loading = $state(true);
    let editingReview = $state(null);
    let isRegeneratingAI = $state(false);

    let currentReviewPage = $state(1);
    const REVIEWS_PER_PAGE = 20;
    
    let totalReviewPages = $derived(Math.ceil(reviews.length / REVIEWS_PER_PAGE));
    let displayedReviews = $derived(reviews.slice((currentReviewPage - 1) * REVIEWS_PER_PAGE, currentReviewPage * REVIEWS_PER_PAGE));

    // NOWE: Stan zalogowanego użytkownika oraz formularza
    let currentUser = $state(null);
    let newHeadline = $state('');
    let newBody = $state('');
    let newRating = $state(5);
    let isSubmitting = $state(false);
    let formMessage = $state({ type: '', text: '' });

    let toast = $state({ text: '', type: '' });

// Funkcja pomocnicza do pokazywania toastów
function showToast(text, type = 'success') {
    toast = { text, type };
    setTimeout(() => {
        toast = { text: '', type: '' };
    }, 3000); // Zniknie po 3 sekundach
}

    $effect(() => {
        if (productId) {
            loadProductData(productId);
        }
    });
    
   // Edycja
async function handleSave() {
    if (isSubmitting || !editingReview) return;
    isSubmitting = true;
    
    try {
        await api.updateReview(productId, editingReview.review_id, {
            review_headline: editingReview.review_headline,
            review_body: editingReview.review_body,
            star_rating: editingReview.star_rating
        });
        
        // --- KLUCZOWE: TO ZAMYKA MODAL ---
        editingReview = null; 
        
        // Pobranie świeżych danych
        const reviewsData = await api.getReviews(productId).catch(() => ({ reviews: [] }));
        reviews = reviewsData?.reviews || [];
        
        showToast('Opinia została zaktualizowana!'); 
    } catch (e) {
        showToast('Błąd zapisu: ' + e.message, 'error');
    } finally {
        isSubmitting = false;
    }
}

// Usuwanie
async function handleDelete(reviewId) {
    if (!confirm("Czy na pewno chcesz usunąć tę opinię?")) return;
    
    try {
        // 1. Wykonaj akcję usuwania w API
        await api.deleteReview(productId, reviewId);
        
        // 2. Ten sam mechanizm odświeżania co w dodawaniu (brak przeładowania strony)
        const reviewsData = await api.getReviews(productId).catch(() => ({ reviews: [] }));
        reviews = reviewsData?.reviews || [];
        
        // 3. Pokaż toast sukcesu
        showToast('Opinia została usunięta.');
        
    } catch (e) {
        // 4. Pokaż toast błędu
        showToast('Błąd podczas usuwania: ' + e.message, 'error');
    }
}

// Funkcja zamieniająca surowy tekst Markdown z Gemini na czytelny HTML
function renderMarkdownAI(text) {
    if (!text) return '';
    
    let cleanText = text.replace(/---/g, '').trim();
    
    let intro = '';
    let zaletyRaw = '';
    let wadyRaw = '';

    const zaletyMatch = cleanText.split(/###\s*\*?(?:Kluczowe\s+)?(?:Zalety|Plusy):?\*?/i);
    intro = zaletyMatch[0].replace(/###\s*\*?Podsumowanie[^<\n]*/gi, '').trim();

    let remainingText = zaletyMatch[1] || cleanText;
    
    const wadyMatch = remainingText.split(/###\s*\*?(?:Kluczowe\s+)?(?:Wady|Minusy|Warto\s+wiedzieć):?\*?/i);
    zaletyRaw = wadyMatch[0] || '';
    wadyRaw = wadyMatch[1] || '';

    const parsePoints = (rawText) => {
        return rawText
            .split('\n')
            .map(line => line.trim())
            .filter(line => {
                return line.length > 2 && 
                       !line.startsWith('#') && 
                       !line.toLowerCase().includes('kluczowe zalety') && 
                       !line.toLowerCase().includes('kluczowe wady');
            })
            .map(line => {
                let cleaned = line
                    .replace(/^[\*\-\•\d+\.]+\s*/, '')
                    .replace(/[\u2713\u2715\u2705\u274C\✔\✕\⚠️\✨\❌\✔️]/g, '')
                    .trim();
                return cleaned.replace(/\*\*(.*?)\*\*/g, '<strong>$1</strong>');
            })
            .filter(item => {
                // Odrzucamy śmieci typu "(Wady):", same dwukropki lub zbyt krótkie wpisy
                let lower = item.toLowerCase().replace(/<\/?strong>/g, '').trim();
                return item.length > 3 && 
                       !lower.startsWith('(wady)') && 
                       !lower.startsWith('(zalety)') && 
                       lower !== ':' && 
                       lower !== 'wady:' && 
                       lower !== 'zalety:';
            });
    };

    let zaletyList = parsePoints(zaletyRaw);
    let wadyList = parsePoints(wadyRaw);

    let html = '';

    if (intro) {
        html += `<div class="ai-intro-box">${intro}</div>`;
    }

    html += `<div class="ai-cards-grid">`;

    // --- KOLUMNA ZALET (✔️) ---
    html += `<div class="ai-column zalety-card">
        <div class="col-title-wrapper">
            <div class="header-icon success"></div>
            </br></br>
            <h3>Kluczowe zalety</h3>
        </div>
        <div class="items-stack">`;
    
    if (zaletyList.length > 0) {
        zaletyList.forEach(item => {
            html += `<div class="feature-row">
                <span class="icon-badge success">   </span>
                </br>
                <p class="feature-text"> ✔️ ${item}</p>
                
            </div>`;
        });
    } else {
        html += `<p class="empty-col">Brak sprecyzowanych zalet.</p>`;
    }
    html += `</div></div>`;

    // --- KOLUMNA WAD (❌) ---
    html += `<div class="ai-column wady-card">
        <div class="col-title-wrapper">
            <div class="header-icon danger"></div>
             </br></br>
            <h3>Warto wiedzieć (Wady)</h3>
        </div>
        <div class="items-stack">`;
    
    if (wadyList.length > 0) {
        wadyList.forEach(item => {
            html += `<div class="feature-row">
                <span class="icon-badge danger">  </span>
                </br>
                <p class="feature-text"> ❌ ${item}</p>
                
            </div>`;
        });
    } else {
        html += `<p class="empty-col">Brak sprecyzowanych wad.</p>`;
    }
    html += `</div></div>`;

    html += `</div>`;
    return html;
}

async function handleRegenerateAI() {
        if (!confirm("Czy na pewno chcesz wymusić ponowne wygenerowanie podsumowania AI dla tego produktu? Zostanie użyte API Gemini.")) return;
        
        isRegeneratingAI = true;
        showToast("Generowanie podsumowania AI. To zajmie kilka sekund...", "success");

        try {
            // Odwołujemy się do nowej metody z API, którą dodaliśmy wcześniej
            const data = await api.regenerateAiSummary(productId); 
            aiSummary = data.summary; // Aktualizujemy widok na żywo
            showToast("Podsumowanie AI zostało pomyślnie zaktualizowane!", "success");
        } catch (e) {
            showToast("Błąd podczas generowania: " + e.message, "error");
        } finally {
            isRegeneratingAI = false;
        }
    }

   async function loadProductData(id) {
    loading = true;
    try {
        // Używamy Promise.all, aby wszystko pobrało się równolegle
        const [productData, reviewsData, summaryData] = await Promise.all([
            api.getProduct(id).catch(() => null),
            api.getReviews(id).catch(() => ({ reviews: [] })),
            api.getAiSummary(id).catch(() => null)
        ]);

        if (productData && productData.product) {
            productDetails = productData.product;
            // Bezpieczne przypisanie podsumowania
            aiSummary = summaryData?.summary || productData.ai_summary;
        } else {
            productDetails = null;
        }
        
        // Tutaj kluczowa zmiana: aktualizujemy stan 'reviews', 
        // co w Svelte 5 przy użyciu $state wymusi przeładowanie listy w UI
        reviews = reviewsData?.reviews || [];
        
    } catch (e) {
        console.error("Błąd ładowania danych produktu:", e);
    } finally {
        loading = false;
    }
}

    // NOWE: Funkcja obsługująca wysyłanie nowej opinii do API
    async function handleAddReview(e) {
        e.preventDefault();
        if (!newBody.trim()) {
            formMessage = { type: 'error', text: 'Treść opinii nie może być pusta.' };
            return;
        }

        isSubmitting = true;
        formMessage = { type: '', text: '' };

        try {
            const response = await api.addReview(productId, {
                review_headline: newHeadline,
                review_body: newBody,
                star_rating: newRating
            });

            if (response.status === 'success') {
                formMessage = { type: 'success', text: 'Twoja opinia została dodana pomyślnie!' };
                newHeadline = '';
                newBody = '';
                newRating = 5;
                
                // Opcjonalne: Odświeżenie listy opinii na żywo
                const reviewsData = await api.getReviews(productId).catch(() => ({ reviews: [] }));
                reviews = reviewsData?.reviews || [];
            } else {
                formMessage = { type: 'error', text: response.message || 'Wystąpił błąd podczas dodawania opinii.' };
            }
        } catch (e) {
            formMessage = { type: 'error', text: 'Błąd połączenia z serwerem.' };
        } finally {
            isSubmitting = false;
        }
    }

    function getReviewPageRange(current, total) {
        const delta = 2;
        const range = [];
        for (let i = Math.max(1, current - delta); i <= Math.min(total, current + delta); i++) {
            range.push(i);
        }
        return range;
    }

    function changeReviewPage(page) {
        currentReviewPage = page;
        document.querySelector('.reviews-section')?.scrollIntoView({ behavior: 'smooth' });
    }

    // NAPRAWIONE: Czysta konwersja na integer (zgodnie z Twoim pomysłem)
    function formatDate(val) {
        if (!val || val === '0' || val === 0) return 'Data nieznana';

        let date;
        const valStr = String(val).trim();

        // 1. Sprawdzamy, czy to liczba (timestamp)
        if (/^\d+$/.test(valStr)) {
            let num = parseInt(valStr, 10);
            
            // Jeśli liczba jest mała (jak Twoje 16678), traktujemy to jako DNI od 1970
            if (num < 50000) {
                date = new Date(num * 24 * 60 * 60 * 1000);
            } 
            // Jeśli to sekundy (np. 1441011503)
            else if (num < 10000000000) {
                date = new Date(num * 1000);
            } 
            // Jeśli to milisekundy
            else {
                date = new Date(num);
            }
        } else {
            // Zwykły format tekstowy
            date = new Date(valStr);
        }

        // Zabezpieczenie przed błędem i rokiem 1970 (który powstaje z błędnych danych)
        if (isNaN(date.getTime()) || date.getFullYear() === 1970) {
            return 'Data nieznana';
        }

        const day = String(date.getDate()).padStart(2, '0');
        const month = String(date.getMonth() + 1).padStart(2, '0');
        const year = date.getFullYear();

        return `${day}.${month}.${year} r.`;
    }
</script>

<div class="page-container">
    <a href="/" class="back-link">&laquo; Wróć do wyszukiwarki</a>

    {#if loading}
        <div class="loading-state">Ładowanie szczegółów produktu...</div>
    {:else if productDetails}
        <div class="product-image-container-full">
            {#if productDetails.primary_image}
                <img
                    src={productDetails.primary_image}
                    alt={productDetails.title || 'Zdjęcie produktu'}
                    class="product-photo"
                />
            {:else}
                <div class="no-photo-placeholder">
                    <span>Brak zdjęcia</span>
                </div>
            {/if}
        </div>

        <div class="product-layout-vertical">
            <div class="main-info card">
                <span class="category-tag">{productDetails.category || 'Ogólna'}</span>
                <h1>{productDetails.title || 'Produkt bez tytułu'}</h1>
                <div class="rating-box">
                    <span class="stars">{'★'.repeat(Math.round(productDetails.aggregated_rating || 0))}</span>
                    <strong>{productDetails.aggregated_rating ? productDetails.aggregated_rating.toFixed(1) : 'Brak ocen'}</strong>
                </div>
            </div>

            <div class="ai-summary card">
                <div class="ai-header">
                    <h2>✨ Podsumowanie AI</h2>
                    
                    <div style="display: flex; gap: 10px; align-items: center;">
                        {#if appState.isAuthenticated && appState.user?.role === 'admin'}
                            <button 
                                class="btn-regenerate-ai" 
                                onclick={handleRegenerateAI}
                                disabled={isRegeneratingAI}
                            >
                                {isRegeneratingAI ? '⏳ Generowanie...' : '🔄 Odśwież AI'}
                            </button>
                        {/if}
                        
                        <span class="badge">Gemini Flash</span>
                    </div>
                </div>
                {#if aiSummary}
                    <div class="ai-content">
                        {@html renderMarkdownAI(aiSummary)}
                    </div>
                {:else}
                    <p class="empty-state">Brak gotowego podsumowania AI. Zostanie wygenerowane po dodaniu opinii.</p>
                {/if}
            </div>
        </div>

        <div class="add-review-section card">
            <h2>Dodaj swoją opinię</h2>
            {#if appState.isAuthenticated}
                <form onsubmit={handleAddReview} class="review-form">
                    {#if formMessage.text}
                        <div class="form-alert {formMessage.type}">
                            {formMessage.text}
                        </div>
                    {/if}

                    <div class="form-group">
                        <label for="headline">Nagłówek opinii (opcjonalnie):</label>
                        <input 
                            type="text" 
                            id="headline" 
                            bind:value={newHeadline} 
                            placeholder="Np. Polecam, świetny zakup" 
                            disabled={isSubmitting}
                        />
                    </div>

                    <div class="form-group-inline">
                        <label for="rating">Twoja ocena:</label>
                        <select id="rating" bind:value={newRating} disabled={isSubmitting}>
                            <option value={5}>★★★★★ (5/5)</option>
                            <option value={4}>★★★★☆ (4/5)</option>
                            <option value={3}>★★★☆☆ (3/5)</option>
                            <option value={2}>★★☆☆☆ (2/5)</option>
                            <option value={1}>★☆☆☆☆ (1/5)</option>
                        </select>
                    </div>

                    <div class="form-group">
                        <label for="body">Treść opinii:</label>
                        <textarea 
                            id="body" 
                            bind:value={newBody} 
                            rows="4" 
                            placeholder="Napisz coś więcej o zaletach i wadach produktu..." 
                            required 
                            disabled={isSubmitting}
                        ></textarea>
                    </div>

                    <button type="submit" class="submit-review-btn" disabled={isSubmitting}>
                        {isSubmitting ? 'Wysyłanie...' : 'Wyślij opinię'}
                    </button>
                </form>
            {:else}
                <div class="login-prompt-box">
                    <p>Tylko zalogowani użytkownicy mogą dodawać opinie.</p>
                    <a href="/login" class="login-btn">Zaloguj się</a>
                </div>
            {/if}
        </div>

        <div class="reviews-section card">
            <h2>Opinie użytkowników ({reviews.length})</h2>
            {#if reviews.length > 0}
                <div class="reviews-list">
                    {#each displayedReviews as review}
                        <div class="review-item"> 
                            <div class="review-header">
                                <div style="display: flex; align-items: center; gap: 10px;">
                                    <strong>{review.username || 'Anonim'}</strong>
                                    {#if review.status === 'pending'}
                                        <span class="pending-badge">Oczekuje na akceptację</span>
                                    {/if}
                                </div>
                                
                                {#if appState.isAuthenticated && appState.user?.username === review.username}
                                    <div class="review-actions">
                                        <button class="btn-edit" onclick={() => { 
                                            editingReview = review; 
                                            newHeadline = review.review_headline; // Poprawiono nazwy
                                            newBody = review.review_body; 
                                            newRating = review.star_rating; 
                                        }}>Edytuj</button>
                                        <button class="btn-delete" onclick={() => handleDelete(review.review_id)}>Usuń</button>
                                    </div>
                                {/if}
                            </div>

                            <div class="rating-stars">{'★'.repeat(review.star_rating)}</div>
                            <h4>{review.review_headline}</h4> <p>{review.review_body}</p>
                            <small class="date">{formatDate(review.review_date)}</small>
                        </div>
                    {/each}
                </div>
                {#if editingReview}
                    <div class="modal-overlay" onclick={(e) => { if (e.target === e.currentTarget) editingReview = null; }}>
                        <div class="modal-content">
                            <h3>Edytuj opinię</h3>
                            <input bind:value={editingReview.review_headline} placeholder="Nagłówek" />
                            <textarea bind:value={editingReview.review_body} placeholder="Treść"></textarea>
                            
                            <div class="actions">
                                <button onclick={() => editingReview = null}>Anuluj</button>
                                <button class="btn-primary" onclick={handleSave}>Zapisz zmiany</button>
                            </div>
                        </div>
                    </div>
                {/if}

                {#if totalReviewPages > 1}
                    <div class="theme-pagination">
                        <button 
                            class="pag-nav-btn"
                            disabled={currentReviewPage === 1}
                            onclick={() => changeReviewPage(currentReviewPage - 1)}
                        >
                            &laquo; Poprzednia
                        </button>

                        <div class="page-numbers">
                            {#each getReviewPageRange(currentReviewPage, totalReviewPages) as p}
                                <button 
                                    class="page-num-btn {currentReviewPage === p ? 'active' : ''}"
                                    onclick={() => changeReviewPage(p)}
                                >
                                    {p}
                                </button>
                            {/each}
                        </div>
                        
                        <button 
                            class="pag-nav-btn"
                            disabled={currentReviewPage >= totalReviewPages}
                            onclick={() => changeReviewPage(currentReviewPage + 1)}
                        >
                            Następna &raquo;
                        </button>
                    </div>
                {/if}

            {:else}
                <p class="empty-state">Brak opinii dla tego produktu.</p>
            {/if}
        </div>
    {:else}
        <div class="loading-state" style="color: red;">Nie znaleziono produktu o ID: {productId} w bazie danych.</div>
    {/if}
    {#if toast.text}
    <div class="toast {toast.type}">
        {toast.text}
    </div>
{/if}
</div>

<style>
    .page-container { max-width: 1200px; margin: 0 auto; padding: 20px; }
    .back-link { display: inline-block; margin-bottom: 20px; color: #f97316; text-decoration: none; font-weight: bold; }
    .card { background: #fff; padding: 25px; border-radius: 8px; border: 1px solid #e2e8f0; }
    .loading-state { text-align: center; padding: 50px; color: #64748b; font-size: 1.2rem; }
    .product-layout { display: grid; grid-template-columns: 1fr 1fr; gap: 25px; margin-bottom: 25px; align-items: stretch; }
    .main-info h1 { font-size: 1.8rem; color: #0f172a; margin: 15px 0; line-height: 1.3; }
    .category-tag { background: #f1f5f9; color: #475569; padding: 6px 12px; border-radius: 4px; font-size: 0.85rem; font-weight: bold; text-transform: uppercase; }
    .rating-box { display: flex; align-items: center; gap: 10px; font-size: 1.2rem; }
    .rating-box .stars { color: #f59e0b; }
    .ai-summary { border: 2px solid #a855f7; background: #faf5ff; }
    .ai-header { display: flex; justify-content: space-between; align-items: center; margin-bottom: 15px; border-bottom: 1px solid #e9d5ff; padding-bottom: 10px; }
    .ai-header h2 { color: #7e22ce; margin: 0; font-size: 1.3rem; }
    .badge { background: #9333ea; color: white; padding: 4px 10px; border-radius: 20px; font-size: 0.8rem; font-weight: bold; }
    .ai-content { color: #3b0764; font-size: 1rem; line-height: 1.6; }
    .reviews-section h2 { margin-top: 0; border-bottom: 2px solid #f1f5f9; padding-bottom: 15px; color: #0f172a; }
    .reviews-list { display: flex; flex-direction: column; gap: 20px; margin-top: 20px; }
    .review-item { padding-bottom: 20px; border-bottom: 1px solid #e2e8f0; }
    .review-item:last-child { border-bottom: none; padding-bottom: 0; }
    .review-header { display: flex; justify-content: space-between; align-items: center; margin-bottom: 8px; }
    .rating-stars { color: #f59e0b; font-size: 1.1rem; }
    .review-item h4 { margin: 0 0 10px 0; font-size: 1.1rem; color: #0f172a; }
    .empty-state { color: #64748b; font-style: italic; }

    .theme-pagination { display: flex; justify-content: center; align-items: center; gap: 15px; margin-top: 40px; margin-bottom: 20px; }
    .page-numbers { display: flex; gap: 8px; }
    .page-num-btn { width: 40px; height: 40px; display: flex; justify-content: center; align-items: center; background: #fff; border: 1px solid #cbd5e1; border-radius: 6px; cursor: pointer; font-weight: bold; color: #334155; transition: 0.2s; font-size: 1rem; }
    .page-num-btn:hover { border-color: #f97316; color: #f97316; }
    .page-num-btn.active { background: #f97316; color: white; border-color: #f97316; cursor: default; }
    .pag-nav-btn { padding: 10px 20px; background: #fff; border: 1px solid #cbd5e1; border-radius: 6px; cursor: pointer; font-weight: bold; color: #334155; transition: 0.2s; font-size: 1rem; }
    .pag-nav-btn:hover:not(:disabled) { border-color: #f97316; color: #f97316; }
    .pag-nav-btn:disabled { opacity: 0.5; cursor: not-allowed; }
   /* Zdjęcie na pełną szerokość */
    .product-image-container-full {
        width: 100%;
        height: 300px;
        background: #f1f5f9;
        border-radius: 8px;
        display: flex;
        align-items: center;
        justify-content: center;
        border: 1px solid #e2e8f0;
        margin-bottom: 25px;
    }

    /* Układ pionowy: elementy jeden pod drugim */
    .product-layout-vertical {
        display: flex;
        flex-direction: column;
        gap: 25px;
        margin-bottom: 25px;
    }

    .no-photo-placeholder {
        color: #94a3b8;
        font-weight: bold;
        text-transform: uppercase;
        letter-spacing: 1px;
    }

    /* wygląd formularza opinii oraz komunikatu logowania */
    .add-review-section {
        margin-bottom: 25px;
        border: 1px solid #cbd5e1;
    }
    .review-form {
        display: flex;
        flex-direction: column;
        gap: 15px;
        margin-top: 15px;
    }
    .form-group {
        display: flex;
        flex-direction: column;
        gap: 5px;
    }
    .form-group-inline {
        display: flex;
        align-items: center;
        gap: 15px;
    }
    .form-group label, .form-group-inline label {
        font-weight: bold;
        color: #334155;
        font-size: 0.95rem;
    }
    .form-group input, .form-group textarea, .form-group-inline select {
        padding: 10px;
        border: 1px solid #cbd5e1;
        border-radius: 6px;
        font-size: 1rem;
        font-family: inherit;
        background: #fff;
    }
    .form-group input:focus, .form-group textarea:focus, .form-group-inline select:focus {
        border-color: #f97316;
        outline: none;
        box-shadow: 0 0 0 2px rgba(249, 115, 22, 0.2);
    }
    .submit-review-btn {
        align-self: flex-start;
        padding: 12px 24px;
        background: #f97316;
        color: white;
        border: none;
        border-radius: 6px;
        font-weight: bold;
        cursor: pointer;
        font-size: 1rem;
        transition: background 0.2s;
    }
    .submit-review-btn:hover:not(:disabled) {
        background: #ea580c;
    }
    .submit-review-btn:disabled {
        opacity: 0.6;
        cursor: not-allowed;
    }
    .form-alert {
        padding: 12px;
        border-radius: 6px;
        font-weight: bold;
        font-size: 0.95rem;
    }
    .form-alert.success {
        background: #bbf7d0;
        color: #166534;
        border: 1px solid #86efac;
    }
    .form-alert.error {
        background: #fee2e2;
        color: #991b1b;
        border: 1px solid #fca5a5;
    }
    .login-prompt-box {
        text-align: center;
        padding: 20px;
        background: #f8fafc;
        border-radius: 6px;
        border: 1px dashed #cbd5e1;
        margin-top: 15px;
    }
    .login-prompt-box p {
        color: #64748b;
        margin-bottom: 15px;
        font-size: 1rem;
    }
    .login-btn {
        display: inline-block;
        padding: 10px 20px;
        background: #334155;
        color: white;
        text-decoration: none;
        border-radius: 6px;
        font-weight: bold;
        transition: background 0.2s;
    }
    .login-btn:hover {
        background: #1e293b;
    }

    .pending-badge {
        background-color: #fef3c7;
        color: #d97706;
        border: 1px solid #fde68a;
        font-size: 0.75rem;
        padding: 2px 8px;
        border-radius: 12px;
        font-weight: bold;
        text-transform: uppercase;
        letter-spacing: 0.5px;
    }

    .review-item {
        background: #ffffff;
        border: 1px solid #e2e8f0;
        border-radius: 12px;
        padding: 20px;
        margin-bottom: 16px;
        transition: transform 0.2s;
    }

    /* Nagłówek opinii */
    .review-header {
        display: flex;
        justify-content: space-between;
        align-items: center;
        margin-bottom: 12px;
    }

    /* Plakietka statusu */
    .pending-badge {
        background-color: #fef3c7;
        color: #d97706;
        border: 1px solid #fde68a;
        font-size: 0.70rem;
        padding: 2px 8px;
        border-radius: 12px;
        font-weight: bold;
        text-transform: uppercase;
    }

    /* Akcje edycji i usuwania */
    .review-actions {
        display: flex;
        gap: 10px;
        margin-top: 15px;
    }

    .review-actions button {
        padding: 6px 12px;
        border-radius: 6px;
        border: none;
        cursor: pointer;
        font-size: 0.85rem;
        transition: background 0.2s;
    }

    .btn-edit { background: #e0e7ff; color: #4338ca; }
    .btn-edit:hover { background: #c7d2fe; }

    .btn-delete { background: #fee2e2; color: #991b1b; }
    .btn-delete:hover { background: #fecaca; }

    /* Modal edycji */
    .modal-overlay {
        position: fixed;
        top: 0; left: 0; right: 0; bottom: 0;
        background: rgba(0,0,0,0.5);
        display: flex;
        justify-content: center;
        align-items: center;
        z-index: 1000;
    }

    .modal-content {
        background: white;
        padding: 30px;
        border-radius: 12px;
        width: 100%;
        max-width: 450px;
        display: flex;
        flex-direction: column;
        gap: 15px;
    }

    .modal-content textarea {
        height: 100px;
        padding: 10px;
        border: 1px solid #cbd5e1;
        border-radius: 6px;
    }

    .btn-primary {
    background: #f97316;
    color: white;
    padding: 8px 16px;
    border-radius: 6px;
    border: none;
    cursor: pointer;
}

.btn-secondary {
    background: #e2e8f0;
    color: #475569;
    padding: 8px 16px;
    border-radius: 6px;
    border: none;
    cursor: pointer;
}

/* Ustawienia dla przycisków wewnątrz karty opinii */
.review-actions {
    display: flex;
    gap: 8px;
}

.toast {
    position: fixed;
    bottom: 20px;
    right: 20px;
    padding: 15px 25px;
    border-radius: 8px;
    color: white;
    font-weight: bold;
    z-index: 9999;
    box-shadow: 0 4px 12px rgba(0,0,0,0.15);
    animation: slideIn 0.3s ease-out;
}

.toast.success { background-color: #22c55e; }
.toast.error { background-color: #ef4444; }

@keyframes slideIn {
    from { transform: translateY(100%); opacity: 0; }
    to { transform: translateY(0); opacity: 1; }
}
    
.btn-regenerate-ai {
        background-color: #f3e8ff;
        color: #9333ea;
        border: 1px solid #d8b4fe;
        padding: 4px 10px;
        border-radius: 20px;
        font-size: 0.8rem;
        font-weight: bold;
        cursor: pointer;
        transition: all 0.2s;
        display: flex;
        align-items: center;
        gap: 5px;
    }

    .btn-regenerate-ai:hover:not(:disabled) {
        background-color: #e9d5ff;
        border-color: #c084fc;
    }

    .btn-regenerate-ai:disabled {
        opacity: 0.6;
        cursor: not-allowed;
    }



.ai-summary {
    background: #ffffff;
    border: 1px solid #f3e8ff;
    box-shadow: 0 20px 40px -15px rgba(147, 51, 234, 0.08);
    border-radius: 24px;
    padding: 35px;
    margin-top: 25px;
    margin-bottom: 25px;
}

.ai-header {
    display: flex;
    justify-content: space-between;
    align-items: center;
    margin-bottom: 25px;
    border-bottom: 1px solid #f1f5f9;
    padding-bottom: 18px;
}

.ai-header h2 {
    color: #581c87;
    margin: 0;
    font-size: 1.45rem;
    font-weight: 800;
    letter-spacing: -0.025em;
}


.ai-intro-box {
    font-size: 1.05rem;
    color: #334155;
    line-height: 2.5; /
    margin-bottom: 30px;
    background: linear-gradient(135deg, #fcf8ff 0%, #fdf4ff 100%);
    padding: 24px 28px;
    border-radius: 16px;
    border-left: 5px solid #9333ea;
    border-top: 1px solid #f3e8ff;
    border-right: 1px solid #f3e8ff;
    border-bottom: 1px solid #f3e8ff;
    box-shadow: 0 4px 15px rgba(147, 51, 234, 0.03);
}

/* DWIE KOLUMNY OBOK SIEBIE (Grid) */
.ai-cards-grid {
    display: grid !important;
    grid-template-columns: 1fr 1fr !important;
    gap: 28px !important;
    align-items: start;
}

@media (max-width: 768px) {
    .ai-cards-grid {
        grid-template-columns: 1fr !important;
    }
}

.ai-column {
    border-radius: 18px;
    padding: 28px;
    display: flex;
    flex-direction: column;
    gap: 20px;
    border: 1px solid #e2e8f0;
}

.ai-column.zalety-card {
    background: linear-gradient(180deg, #f0fdf4 0%, #ffffff 100%);
    border-color: #bbf7d0;
    box-shadow: 0 8px 24px -8px rgba(34, 197, 94, 0.08);
}

.ai-column.wady-card {
    background: linear-gradient(180deg, #fef2f2 0%, #ffffff 100%);
    border-color: #fecaca;
    box-shadow: 0 8px 24px -8px rgba(239, 68, 68, 0.08);
}

.col-title-wrapper {
    display: flex;
    align-items: center;
    gap: 14px;
    border-bottom: 1px solid rgba(0, 0, 0, 0.06);
    padding-bottom: 16px;
    margin-bottom: 8px;
}

.col-title-wrapper h3 {
    margin: 0;
    font-size: 1.15rem;
    font-weight: 700;
    letter-spacing: -0.01em;
}

.zalety-card .col-title-wrapper h3 { color: #15803d; }
.wady-card .col-title-wrapper h3 { color: #991b1b; }

.header-icon {
    width: 38px;
    height: 38px;
    border-radius: 12px;
    display: flex;
    align-items: center;
    justify-content: center;
    font-size: 1.1rem;
    color: white;
}

.header-icon.success { background: #22c55e; box-shadow: 0 4px 12px rgba(34, 197, 94, 0.3); }
.header-icon.danger { background: #ef4444; box-shadow: 0 4px 12px rgba(239, 68, 68, 0.3); }


.items-stack {
    display: flex;
    flex-direction: column;
    gap: 30px; 
}

.feature-row {
    display: flex;
    align-items: flex-start;
    gap: 14px;
    background: rgba(255, 255, 255, 0.8);
    padding: 14px 18px;
    border-radius: 14px;
    border: 1px solid rgba(0, 0, 0, 0.04);
    box-shadow: 0 2px 6px rgba(0, 0, 0, 0.02);
    transition: all 0.2s ease;
}

.feature-row:hover {
    transform: translateY(-2px);
    background: #ffffff;
    box-shadow: 0 6px 16px rgba(0, 0, 0, 0.04);
}

.icon-badge {
    font-size: 1.1rem;
    flex-shrink: 0;
    margin-top: 2px;
    line-height: 1;
}


.feature-text {
    margin: 0;
    font-size: 0.96rem;
    line-height: 2.5; 
    color: #1e293b;
    flex-grow: 1;
}

.feature-text :global(strong) {
    color: #0f172a;
    font-weight: 700;
}

.empty-col {
    color: #64748b;
    font-style: italic;
    font-size: 0.9rem;
    margin: 0;
    padding: 10px 0;
}

.product-photo {
    max-width: 100%;
    max-height: 100%;
    object-fit: contain;
    border-radius: 6px;
}
</style>
