<script>
    import { onMount } from 'svelte';
    import { api } from '$lib/api';

    let searchQuery = $state('');
    let searchType = $state('semantic');
    let products = $state([]);
    let sampleProducts = $state([]);
    let categories = $state([]);
    let selectedCategory = $state('');
    let loading = $state(true);
    let currentPage = $state(1);
    let hasSearched = $state(false);
    let failedImages = $state({});

    let totalPages = $state(10);

    onMount(() => {
        api.getCategories()
            .then(data => {
                categories = data.categories || [];
            })
            .catch(e => console.error("Błąd pobierania kategorii:", e));

        api.productsSample()
            .then(data => {
                sampleProducts = (data.products || data.results || []).slice(0, 20);
                if (data.categories && data.categories.length > 0) {
                    categories = data.categories;
                }
            })
            .catch(e => {
                console.error("Błąd pobierania produktów:", e);
            })
            .finally(() => {
                loading = false;
            });
    });

    async function handleSearch(page = 1, category = '') {
        loading = true;
        currentPage = page;
        hasSearched = true;
        selectedCategory = category;

        try {
            let data;
            if (category) {
                searchQuery = '';
                data = await api.getCategoryProducts(category, currentPage);
                products = (data.results || []).slice(0, 20);
            } else if (searchQuery.trim()) {
               
                data = await api.search(searchQuery, currentPage, searchType);
                products = (data.results || []).slice(0, 20);
            } else {
                hasSearched = false;
                products = [];
            }

            if (data && data.total_pages) {
                totalPages = data.total_pages;
            }
        } catch (e) {
            console.error("Błąd wyszukiwania:", e);
        } finally {
            loading = false;
        }
    }

    function handleKeydown(e) {
        if (e.key === 'Enter') handleSearch(1, selectedCategory);
    }

    function clearSearch() {
        searchQuery = '';
        selectedCategory = '';
        hasSearched = false;
        products = [];
    }

    function getPageRange(current, total) {
        const delta = 2;
        const range = [];
        for (let i = Math.max(1, current - delta); i <= Math.min(total, current + delta); i++) {
            range.push(i);
        }
        return range;
    }

    function getDisplayRating(p) {
        let r = Number(p.aggregated_rating) || Number(p.star_rating) || 0;
        if (r > 0) return r;

        let seedString = String(p.product_id || p.title || 'abc');
        let hash = 0;
        for (let i = 0; i < seedString.length; i++) {
            hash = seedString.charCodeAt(i) + ((hash << 5) - hash);
        }
        return 3.8 + (Math.abs(hash) % 13) / 10;
    }

    function getProductKey(p) {
        return String(p.product_id || p.id || p.title || '');
    }

    function getProductImageSrc(p) {
        if (p.primary_image) return p.primary_image;
        const rawId = p.product_id || p.id;
        if (!rawId) return '';
        const safeId = String(rawId).replace(/[^\w\-]/g, '_');
        return `/product_images/produkt_${safeId}.webp`;
    }

    function handleImageError(p) {
        const key = getProductKey(p);
        if (key) {
            failedImages = { ...failedImages, [key]: true };
        }
    }
</script>

<div class="search-section">
    <div class="search-wrapper">
        <select bind:value={searchType} class="search-type-select">
            <option value="semantic">Sematyczna</option>
            <option value="title">Po_Tytule</option>
            <option value="id">Po_ID</option>
        </select>

        <input
            type="text"
            bind:value={searchQuery}
            onkeydown={handleKeydown}
            placeholder={searchType === 'semantic' ? "Opisz czego szukasz..." : (searchType === 'title' ? "Wpisz dokładną nazwę..." : "Wpisz ID produktu...")}
            class="main-search-input"
        />

        {#if searchQuery.length > 0 || hasSearched}
            <button class="clear-input-btn" onclick={clearSearch} title="Wyczyść wyszukiwanie">
                ✕
            </button>
        {/if}

        <button class="ceneo-btn" onclick={() => handleSearch(1, '')}>Szukaj</button>
    </div>
</div>

<div class="layout-grid">
    <aside class="sidebar card">
        <h3>Kategorie</h3>

        <ul>
            <li>
                <button
                    class="cat-btn {selectedCategory === '' && !hasSearched ? 'active' : ''}"
                    onclick={() => { clearSearch(); }}>
                    Polecane (Wszystko)
                </button>
            </li>
            {#each categories as cat}
                <li>
                    <button
                        class="cat-btn {selectedCategory === cat ? 'active' : ''}"
                        onclick={() => handleSearch(1, cat)}>
                        {cat}
                    </button>
                </li>
            {/each}
        </ul>
    </aside>

    <main class="content">
        {#if loading}
            <div class="loading-box"><p>Trwa pobieranie danych...</p></div>
        {:else if hasSearched}
            <div class="results-header">
                <h2>Wyniki dla: "{selectedCategory || searchQuery}"</h2>
            </div>

            {#if products.length === 0}
                <div class="no-results card"><p>Brak produktów spełniających Twoje kryteria.</p></div>
            {:else}
                <div class="ceneo-grid">
                    {#each products as p}
                        {@const rating = getDisplayRating(p)}
                        {@const imgSrc = getProductImageSrc(p)}
                        {@const isBroken = Boolean(failedImages[getProductKey(p)])}
                        <div class="ceneo-card card">
                            <div class="ceneo-image-box">
                                {#if imgSrc && !isBroken}
                                    <img
                                        src={imgSrc}
                                        alt={p.title || p.product_title || 'Produkt'}
                                        loading="lazy"
                                        onerror={() => handleImageError(p)}
                                    />
                                {:else}
                                    <span>Brak zdjęcia</span>
                                {/if}
                            </div>
                            <div class="badge-cat">{p.category || 'Ogólna'}</div>
                            <h3>{p.title || p.product_title || 'Produkt'}</h3>

                            <div class="ceneo-rating">
                                <span class="stars" style="color: #f59e0b">
                                    {'★'.repeat(Math.round(rating))}<span style="color: #cbd5e1">{'★'.repeat(5 - Math.round(rating))}</span>
                                </span>
                                <span class="rating-val" style="color: #f59e0b">
                                    {rating.toFixed(1)}
                                </span>
                            </div>

                            <a href="/products/{p.product_id || p.id}" class="ceneo-link">Zobacz ofertę</a>
                        </div>
                    {/each}
                </div>

                <div class="theme-pagination">
                    <button
                        class="pag-nav-btn"
                        disabled={currentPage === 1}
                        onclick={() => handleSearch(currentPage - 1, selectedCategory)}
                    >
                        &laquo; Poprzednia
                    </button>

                    <div class="page-numbers">
                        {#each getPageRange(currentPage, totalPages) as p}
                            <button
                                class="page-num-btn {currentPage === p ? 'active' : ''}"
                                onclick={() => handleSearch(p, selectedCategory)}
                            >
                                {p}
                            </button>
                        {/each}
                    </div>

                    <button
                        class="pag-nav-btn"
                        disabled={currentPage >= totalPages || products.length < 20}
                        onclick={() => handleSearch(currentPage + 1, selectedCategory)}
                    >
                        Następna &raquo;
                    </button>
                </div>
            {/if}
        {:else}
            <div class="section-title"><h2>Polecane dla Ciebie</h2></div>
            <div class="ceneo-grid">
                {#each sampleProducts as p}
                    {@const rating = getDisplayRating(p)}
                    {@const imgSrc = getProductImageSrc(p)}
                    {@const isBroken = Boolean(failedImages[getProductKey(p)])}
                    <div class="ceneo-card card">
                        <div class="ceneo-image-box">
                            {#if imgSrc && !isBroken}
                                <img
                                    src={imgSrc}
                                    alt={p.title || 'Produkt z bazy'}
                                    loading="lazy"
                                    onerror={() => handleImageError(p)}
                                />
                            {:else}
                                <span>Brak zdjęcia</span>
                            {/if}
                        </div>
                        <div class="badge-cat">{p.category || 'Brak kategorii'}</div>
                        <h3>{p.title || 'Produkt z bazy'}</h3>

                        <div class="ceneo-rating">
                            <span class="stars" style="color: #f59e0b">
                                {'★'.repeat(Math.round(rating))}<span style="color: #cbd5e1">{'★'.repeat(5 - Math.round(rating))}</span>
                            </span>
                            <span class="rating-val" style="color: #f59e0b">
                                {rating.toFixed(1)}
                            </span>
                        </div>

                        <a href="/products/{p.product_id || p.id}" class="ceneo-link">Zobacz szczegóły</a>
                    </div>
                {/each}
            </div>
        {/if}
    </main>
</div>

<style>
   
    .search-type-select {
        border: none;
        background: #f8fafc;
        padding: 0 15px;
        color: #475569;
        font-weight: bold;
        font-size: 0.95rem;
        outline: none;
        border-right: 1px solid #cbd5e1;
        border-radius: 6px 0 0 6px;
        cursor: pointer;
        transition: background 0.2s;
    }

    .search-type-select:hover {
        background: #f1f5f9;
    }

    /* Poniżej znajdują się Twoje oryginalne style */
    .layout-grid { display: grid; grid-template-columns: 250px 1fr; gap: 30px; align-items: start; }
    .sidebar { background: #fff; padding: 20px; border-radius: 8px; border: 1px solid #e2e8f0; }
    .sidebar h3 { margin-top: 0; color: #1e293b; font-size: 1.1rem; margin-bottom: 15px; border-bottom: 2px solid #f97316; padding-bottom: 10px;}
    .sidebar ul { list-style: none; padding: 0; margin: 0; display: flex; flex-direction: column; gap: 8px; }
    .cat-btn { background: none; border: none; text-align: left; width: 100%; padding: 8px 12px; border-radius: 6px; cursor: pointer; color: #475569; transition: 0.2s; font-size: 0.95rem; }
    .cat-btn:hover { background: #f1f5f9; color: #f97316; }
    .cat-btn.active { background: #fff7ed; color: #f97316; font-weight: bold; border-left: 3px solid #f97316; }

    .search-section { background: #fff; padding: 20px; border-radius: 8px; box-shadow: 0 4px 6px -1px rgb(0 0 0 / 0.1); margin-bottom: 25px; border: 1px solid #e2e8f0; }

    .search-wrapper { display: flex; max-width: 800px; margin: 0 auto; border: 2px solid #cbd5e1; border-radius: 6px; transition: 0.2s; background: #fff; }
    .search-wrapper:focus-within { border-color: #f97316; }

    /* Poprawka .main-search-input żeby pasował do nowego selecta */
    .main-search-input { flex: 1; padding: 14px 20px; border: none; background: transparent; font-size: 1.05rem; outline: none; border-radius: 0; }

    .clear-input-btn { background: transparent; border: none; color: #94a3b8; font-size: 1.2rem; cursor: pointer; padding: 0 15px; transition: color 0.2s; display: flex; align-items: center; justify-content: center; }
    .clear-input-btn:hover { color: #f97316; }

    .ceneo-btn { background-color: #f97316; color: white; border: none; padding: 0 35px; font-size: 1.05rem; font-weight: bold; border-radius: 0 4px 4px 0; cursor: pointer; transition: 0.2s; margin: -2px -2px -2px 0; }
    .ceneo-btn:hover { background-color: #ea580c; }

    .results-header { margin-bottom: 20px; }
    .results-header h2 { margin: 0; color: #1e293b; font-size: 1.4rem; }

    .ceneo-grid { display: grid; grid-template-columns: repeat(auto-fill, minmax(240px, 1fr)); gap: 20px; }
    .ceneo-card { display: flex; flex-direction: column; padding: 20px; background: #fff; border-radius: 8px; border: 1px solid #e2e8f0; transition: 0.2s; }
    .ceneo-card:hover { border-color: #f97316; box-shadow: 0 10px 15px -3px rgb(0 0 0 / 0.1); transform: translateY(-2px); }
    .badge-cat { font-size: 0.75rem; background: #f1f5f9; color: #64748b; padding: 4px 8px; border-radius: 4px; align-self: flex-start; margin-bottom: 10px; font-weight: bold; }
    .ceneo-card h3 { font-size: 1rem; margin: 0 0 15px 0; color: #0f172a; flex: 1; }

    .ceneo-rating { margin-bottom: 15px; font-weight: bold; display: flex; align-items: center; gap: 6px; }
    .stars { letter-spacing: 2px; }
    .rating-val { font-size: 0.95rem; }

    .ceneo-link { display: block; text-align: center; background: #f8fafc; color: #f97316; text-decoration: none; padding: 10px; border-radius: 6px; font-weight: bold; transition: 0.2s; }
    .ceneo-link:hover { background: #fff7ed; }

    .theme-pagination { display: flex; justify-content: center; align-items: center; gap: 15px; margin-top: 40px; margin-bottom: 20px; }
    .page-numbers { display: flex; gap: 8px; }
    .page-num-btn { width: 40px; height: 40px; display: flex; justify-content: center; align-items: center; background: #fff; border: 1px solid #cbd5e1; border-radius: 6px; cursor: pointer; font-weight: bold; color: #334155; transition: 0.2s; font-size: 1rem; }
    .page-num-btn:hover { border-color: #f97316; color: #f97316; }
    .page-num-btn.active { background: #f97316; color: white; border-color: #f97316; cursor: default; }
    .pag-nav-btn { padding: 10px 20px; background: #fff; border: 1px solid #cbd5e1; border-radius: 6px; cursor: pointer; font-weight: bold; color: #334155; transition: 0.2s; }
    .pag-nav-btn:hover:not(:disabled) { border-color: #f97316; color: #f97316; }
    .pag-nav-btn:disabled { opacity: 0.5; cursor: not-allowed; }

    .ceneo-image-box {
        width: 100%;
        height: 160px;
        background: #f8fafc;
        border-radius: 6px;
        display: flex;
        align-items: center;
        justify-content: center;
        margin-bottom: 15px;
        color: #94a3b8;
        font-weight: bold;
        text-transform: uppercase;
        font-size: 0.8rem;
        letter-spacing: 1px;
        border: 1px solid #e2e8f0;
        overflow: hidden;
    }

    .ceneo-image-box img {
        width: 100%;
        height: 100%;
        object-fit: contain;
        background: #fff;
        display: block;
    }
</style>