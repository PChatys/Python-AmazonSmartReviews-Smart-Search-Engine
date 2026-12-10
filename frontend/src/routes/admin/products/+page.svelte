<script>
    import { onMount } from 'svelte';
    import { goto } from '$app/navigation';
    import { api } from '$lib/api';
    import { appState } from '$lib/store.svelte.js';

    let products = $state([]);
    let loading = $state(true);
    let currentPage = $state(1);
    let searchQuery = $state('');
    let toast = $state({ text: '', type: '' });

    let isModalOpen = $state(false);
    let isSubmitting = $state(false);
    let modalMode = $state('add'); 
    let categories = $state([]);
    
    let formData = $state({
        product_id: '',
        title: '',
        category: ''
    });

    function showToast(text, type = 'success') {
        toast = { text, type };
        setTimeout(() => { toast = { text: '', type: '' }; }, 3000);
    }

    async function loadProducts(page = 1) {
        loading = true;
        try {
            const data = await api.getAdminProducts(page, searchQuery);
            products = data.products || [];
            currentPage = data.page;
        } catch (e) {
            showToast("Błąd pobierania produktów: " + e.message, "error");
        } finally {
            loading = false;
        }
    }

    async function handleSearch(e) {
        if (e && e.key && e.key !== 'Enter') return;
        await loadProducts(1);
    }

    async function clearSearch() {
        searchQuery = '';
        await loadProducts(1);
    }

   onMount(async () => {
    if (!appState.isAuthenticated || appState.user?.role !== 'admin') {
        goto('/');
        return;
    }

    try {
        const catData = await api.getCategories();
        // Jeśli API zwraca tablicę, po prostu ją przypisz
        categories = Array.isArray(catData) ? catData : [];
        console.log("Pobrane kategorie:", categories); // Sprawdź konsolę F12
    } catch (e) {
        showToast("Nie udało się pobrać kategorii.", "error");
    }

    await loadProducts(1);
});

    function openAddModal() {
        modalMode = 'add';
        formData = { product_id: '', title: '', category: '' };
        isModalOpen = true;
    }

    function openEditModal(product) {
        modalMode = 'edit';
        formData = { 
            product_id: product.product_id,
            title: product.title || '',
            category: product.category || ''
        };
        isModalOpen = true;
    }

    async function handleSave() {
        if (!formData.title || !formData.category) {
            showToast("Tytuł i kategoria są wymagane!", "error");
            return;
        }

        isSubmitting = true;
        try {
            if (modalMode === 'add') {
                await api.addAdminProduct(formData);
                showToast("Produkt został pomyślnie dodany.");
            } else {
                await api.updateAdminProduct(formData.product_id, formData);
                showToast("Produkt został zaktualizowany.");
            }
            isModalOpen = false;
            await loadProducts(currentPage); 
        } catch (e) {
            showToast("Błąd zapisu: " + e.message, "error");
        } finally {
            isSubmitting = false;
        }
    }

    async function handleDelete(productId) {
        if (!confirm(`Czy na pewno chcesz BEZPOWROTNIE usunąć produkt ${productId}? Znikną również jego opinie.`)) return;

        try {
            await api.deleteAdminProduct(productId);
            showToast("Produkt został usunięty.");
            await loadProducts(currentPage);
        } catch (e) {
            showToast("Błąd usuwania: " + e.message, "error");
        }
    }
</script>

<div class="admin-page">
    <div class="header-section">
        <div class="header-top">
            <a href="/admin" class="back-link">← Wróć do panelu</a>
            <button class="btn-primary" onclick={openAddModal}>+ Dodaj nowy produkt</button>
        </div>
        <h1>Zarządzanie asortymentem</h1>
        <p>Przeglądaj, edytuj i usuwaj produkty z bazy danych.</p>
    </div>

    <div class="search-container card">
        <div class="search-bar">
            <input 
                type="text" 
                placeholder="Znajdź produkt, opisz czego szukasz..." 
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
        <p class="loading-state">Ładowanie bazy produktów...</p>
    {:else if products.length === 0}
        <div class="empty-state card">
            <p>Nie znaleziono produktów spełniających kryteria wyszukiwania.</p>
            {#if searchQuery}
                <button class="btn-secondary" onclick={clearSearch} style="margin-top: 10px;">Wyczyść filtry</button>
            {/if}
        </div>
    {:else}
        <div class="products-grid">
            {#each products as product}
                <div class="product-card">
                    <div class="prod-info">
                        <span class="category-badge">{product.category || 'Brak kategorii'}</span>
                        <h3 title={product.title}>{product.title ? (product.title.length > 50 ? product.title.substring(0, 50) + '...' : product.title) : 'Bez nazwy'}</h3>
                        <span class="pid">ID: {product.product_id}</span>
                    </div>
                    
                    <div class="prod-actions">
                        <button class="btn-edit" onclick={() => openEditModal(product)}>Edytuj</button>
                        <button class="btn-delete" onclick={() => handleDelete(product.product_id)}>Usuń</button>
                    </div>
                </div>
            {/each}
        </div>

        <div class="pagination">
            <button disabled={currentPage === 1} onclick={() => loadProducts(currentPage - 1)}>← Poprzednia</button>
            <span>Strona {currentPage}</span>
            <button disabled={products.length < 20} onclick={() => loadProducts(currentPage + 1)}>Następna →</button>
        </div>
    {/if}
</div>

{#if isModalOpen}
    <div class="modal-overlay" onclick={(e) => { if (e.target === e.currentTarget) isModalOpen = false; }}>
        <div class="modal-content">
            <h3>{modalMode === 'add' ? 'Dodaj nowy produkt' : 'Edytuj produkt'}</h3>
            
            <div class="form-group">
                <label>ID Produktu</label>
                <input bind:value={formData.product_id} placeholder="Zostaw puste, by wygenerować auto" disabled={modalMode === 'edit'} />
                {#if modalMode === 'edit'}
                    <small>ID produktu nie można zmieniać po utworzeniu.</small>
                {/if}
            </div>

            <div class="form-group">
                <label>Tytuł (wymagane)</label>
                <input bind:value={formData.title} placeholder="Np. Smartwatch Samsung..." />
            </div>

            <div class="form-group">
                <label>Kategoria (wymagane)</label>
                <select bind:value={formData.category} class="form-select">
                    <option value="" disabled>Wybierz kategorię...</option>
                    {#each categories as cat}
                        <option value={cat}>{cat}</option>
                    {/each}
                </select>
            </div>

            <div class="actions">
                <button class="btn-secondary" onclick={() => isModalOpen = false}>Anuluj</button>
                <button class="btn-primary" onclick={handleSave} disabled={isSubmitting}>
                    {isSubmitting ? 'Zapisywanie...' : 'Zapisz'}
                </button>
            </div>
        </div>
    </div>
{/if}

{#if toast.text}
    <div class="toast {toast.type}">{toast.text}</div>
{/if}

<style>
    .admin-page { max-width: 1000px; margin: 0 auto; padding: 20px; }
    .header-section { margin-bottom: 20px; }
    .header-top { display: flex; justify-content: space-between; align-items: center; margin-bottom: 10px; }
    .header-section h1 { margin: 0 0 5px 0; color: #0f172a; }
    .header-section p { margin: 0; color: #64748b; }
    .back-link { color: #f97316; text-decoration: none; font-weight: bold; font-size: 0.9rem; }
    .back-link:hover { text-decoration: underline; }

    /* WYSZUKIWARKA PRODUKTÓW (ADMIN)  */
    .search-container {
        display: flex;
        gap: 12px;
        margin-bottom: 25px;
        border-radius: 8px;
        background-color: #f8fafc;
        border: 1px solid #e2e8f0;
        padding: 10px;
        box-shadow: 0 2px 4px rgba(0,0,0,0.02);
    }
    
    .search-bar {
        position: relative;
        flex-grow: 1;
        display: flex;
        align-items: center;
    }
    
    .search-bar input {
        width: 100%;
        padding: 12px 40px 12px 14px; 
        font-size: 1rem;
        color: #334155;
        border: 2px solid #e2e8f0;
        border-radius: 6px; 
        transition: border-color 0.2s;
        outline: none;
    }
    
    .search-bar input:focus {
        border-color: #f97316; 
    }
    
    .btn-clear {
        position: absolute;
        right: 12px;
        padding: 4px;
        background: none;
        border: none;
        color: #94a3b8;
        cursor: pointer;
        font-size: 1.1rem;
        transition: color 0.1s;
    }
    
    .btn-clear:hover {
        color: #475569;
    }
    
    .btn-search {
        padding: 10px 24px;
        background-color: #f97316; 
        color: white; 
        border: none;
        border-radius: 6px;
        cursor: pointer;
        font-weight: bold;
        transition: background-color 0.1s;
        display: flex;
        align-items: center;
        gap: 8px; 
    }
    
    .btn-search:hover {
        background-color: #ea580c;
    }
    
    .search-icon {
        font-size: 1.2rem;
    }

    /* Produkty */
    .products-grid { display: grid; grid-template-columns: repeat(auto-fill, minmax(300px, 1fr)); gap: 15px; margin-bottom: 30px; }
    .product-card { background: #fff; padding: 20px; border-radius: 8px; border: 1px solid #e2e8f0; display: flex; flex-direction: column; justify-content: space-between; gap: 15px; box-shadow: 0 2px 4px rgba(0,0,0,0.02);}
    
    .category-badge { display: inline-block; padding: 4px 8px; background: #f1f5f9; color: #475569; font-size: 0.75rem; font-weight: bold; border-radius: 4px; margin-bottom: 5px; text-transform: uppercase;}
    .prod-info h3 { margin: 0 0 5px 0; color: #0f172a; font-size: 1.1rem; line-height: 1.3; }
    .pid { font-size: 0.8rem; color: #94a3b8; font-family: monospace; }
    
    .prod-actions { display: flex; gap: 10px; border-top: 1px solid #f1f5f9; padding-top: 15px;}
    .prod-actions button { flex: 1; padding: 8px; border-radius: 6px; border: none; cursor: pointer; font-size: 0.85rem; font-weight: bold; transition: opacity 0.2s; }
    .prod-actions button:hover { opacity: 0.8; }
    .btn-edit { background: #e0e7ff; color: #4338ca; }
    .btn-delete { background: #fee2e2; color: #991b1b; }

    /* Paginacja i inna nawigacja */
    .pagination { display: flex; justify-content: center; align-items: center; gap: 20px; margin-top: 20px; }
    .pagination button { padding: 10px 20px; border-radius: 6px; border: 1px solid #cbd5e1; background: white; cursor: pointer; font-weight: bold; color: #334155;}
    .pagination button:disabled { opacity: 0.5; cursor: not-allowed; }
    .pagination span { font-weight: bold; color: #64748b; }

    .card { background: #fff; border-radius: 8px; border: 1px solid #e2e8f0; box-shadow: 0 2px 4px rgba(0,0,0,0.02); }
    .modal-overlay { position: fixed; top: 0; left: 0; right: 0; bottom: 0; background: rgba(0,0,0,0.6); display: flex; justify-content: center; align-items: center; z-index: 1000; padding: 20px;}
    .modal-content { background: white; padding: 30px; border-radius: 12px; width: 100%; max-width: 500px; max-height: 90vh; overflow-y: auto; display: flex; flex-direction: column; gap: 15px; }
    .modal-content h3 { margin: 0 0 10px 0; color: #0f172a; border-bottom: 2px solid #f1f5f9; padding-bottom: 10px;}
    .form-group { display: flex; flex-direction: column; gap: 5px; }
    .form-group label { font-weight: bold; font-size: 0.85rem; color: #475569; }
    .form-group small { font-size: 0.75rem; color: #94a3b8; }
    .form-group input { padding: 10px; border: 1px solid #cbd5e1; border-radius: 6px; font-family: inherit; font-size: 1rem; }
    .form-group input:disabled { background: #f1f5f9; color: #94a3b8; cursor: not-allowed; }
    
    .actions { display: flex; gap: 10px; justify-content: flex-end; margin-top: 20px; }
    .btn-primary { background: #f97316; color: white; padding: 10px 20px; border-radius: 6px; border: none; cursor: pointer; font-weight: bold; }
    .btn-primary:disabled { opacity: 0.6; cursor: not-allowed; }
    .btn-secondary { background: #e2e8f0; color: #475569; padding: 10px 20px; border-radius: 6px; border: none; cursor: pointer; font-weight: bold; }
    .empty-state { text-align: center; padding: 40px; color: #64748b; }

    /* Toast */
    .toast { position: fixed; bottom: 20px; right: 20px; padding: 15px 25px; border-radius: 8px; color: white; font-weight: bold; z-index: 9999; box-shadow: 0 4px 12px rgba(0,0,0,0.15); animation: slideIn 0.3s ease-out; }
    .toast.success { background-color: #22c55e; }
    .toast.error { background-color: #ef4444; }
    @keyframes slideIn { from { transform: translateY(100%); opacity: 0; } to { transform: translateY(0); opacity: 1; } }


    .form-select {
        width: 100%;
        padding: 10px;
        border: 1px solid #cbd5e1;
        border-radius: 6px;
        background: white;
        font-size: 1rem;
        cursor: pointer;
    }
</style>