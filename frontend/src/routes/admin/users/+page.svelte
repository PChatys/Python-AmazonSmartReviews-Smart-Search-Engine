<script>
    import { onMount } from 'svelte';
    import { goto } from '$app/navigation';
    import { api } from '$lib/api';
    import { appState } from '$lib/store.svelte.js';

    let users = $state([]);
    let loading = $state(true);
    let searchQuery = $state(''); // Stan wyszukiwarki
    let toast = $state({ text: '', type: '' });

    function showToast(text, type = 'success') {
        toast = { text, type };
        setTimeout(() => { toast = { text: '', type: '' }; }, 3000);
    }

    async function fetchUsers() {
        loading = true;
        try {
            // Przekazujemy searchQuery do API
            const data = await api.getUsers(searchQuery);
            users = data.users || [];
        } catch (e) {
            showToast("Błąd pobierania użytkowników: " + e.message, "error");
        } finally {
            loading = false;
        }
    }

    // Obsługa wyszukiwania
    async function handleSearch(e) {
        if (e && e.key && e.key !== 'Enter') return;
        await fetchUsers();
    }

    // Czyszczenie wyszukiwarki
    async function clearSearch() {
        searchQuery = '';
        await fetchUsers();
    }

    onMount(async () => {
        if (!appState.isAuthenticated || appState.user?.role !== 'admin') {
            goto('/');
            return;
        }
        await fetchUsers();
    });

    // Blokowanie / Odblokowywanie
    async function toggleBlock(userId, currentStatus) {
        const newStatus = currentStatus === 'blocked' ? 'active' : 'blocked';
        try {
            await api.updateUserStatus(userId, newStatus);
            users = users.map(u => u._id === userId ? { ...u, status: newStatus } : u);
            showToast(`Konto zostało ${newStatus === 'blocked' ? 'zablokowane' : 'odblokowane'}.`);
        } catch (e) {
            showToast("Błąd zmiany statusu: " + e.message, "error");
        }
    }

    // Usuwanie konta
    async function handleDelete(userId) {
        if (userId === appState.user.id || userId === appState.user.sub) {
            showToast("Nie możesz usunąć własnego konta!", "error");
            return;
        }
        
        if (!confirm("Czy na pewno chcesz BEZPOWROTNIE usunąć tego użytkownika?")) return;

        try {
            await api.deleteUser(userId);
            users = users.filter(u => u._id !== userId);
            showToast("Użytkownik został usunięty.");
        } catch (e) {
            showToast("Błąd usuwania: " + e.message, "error");
        }
    }
</script>

<div class="admin-page">
    <div class="header-section">
        <a href="/admin" class="back-link">← Wróć do panelu</a>
        <h1>Zarządzanie użytkownikami</h1>
        <p>Przeglądaj listę kont, blokuj dostęp lub usuwaj użytkowników z systemu.</p>
    </div>

    <div class="search-container card" style="margin-bottom: 25px; padding: 10px;">
        <div class="search-bar">
            <input 
                type="text" 
                placeholder="Znajdź użytkownika po loginie lub e-mailu..." 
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
        <p>Ładowanie bazy użytkowników...</p>
    {:else if users.length === 0}
        <div class="empty-state card" style="text-align: center; padding: 40px; color: #64748b;">
            <p>Nie znaleziono użytkowników spełniających kryteria.</p>
            {#if searchQuery}
                <button class="btn-secondary" onclick={clearSearch} style="margin-top: 10px;">Wyczyść filtry</button>
            {/if}
        </div>
    {:else}
        <div class="users-list">
            {#each users as user}
                <div class="card user-card {user.status === 'blocked' ? 'is-blocked' : ''}">
                    <div class="user-info">
                        <h3>{user.username}</h3>
                        <p class="email">{user.email}</p>
                        <div class="badges">
                            <span class="badge role-{user.role || 'user'}">{user.role || 'user'}</span>
                            <span class="badge status-{user.status}">{user.status === 'blocked' ? 'Zablokowany' : 'Aktywny'}</span>
                        </div>
                    </div>
                    
                    <div class="user-actions">
                        {#if user.role !== 'admin'}
                            <button class="btn-warn" onclick={() => toggleBlock(user._id, user.status)}>
                                {user.status === 'blocked' ? '🔓 Odblokuj' : '🔒 Zablokuj'}
                            </button>
                            <button class="btn-danger" onclick={() => handleDelete(user._id)}>
                                🗑️ Usuń
                            </button>
                        {:else}
                            <span class="admin-note">Administrator (brak akcji)</span>
                        {/if}
                    </div>
                </div>
            {/each}
        </div>
    {/if}
</div>

{#if toast.text}
    <div class="toast {toast.type}">{toast.text}</div>
{/if}

<style>
    .admin-page { max-width: 900px; margin: 0 auto; padding: 20px; }
    .header-section { margin-bottom: 30px; }
    .header-section h1 { margin: 10px 0 5px 0; color: #0f172a; }
    .header-section p { margin: 0; color: #64748b; }
    .back-link { color: #f97316; text-decoration: none; font-weight: bold; font-size: 0.9rem; }
    .back-link:hover { text-decoration: underline; }

    /* STYLE WYSZUKIWARKI */
    .search-container { display: flex; gap: 12px; border-radius: 8px; background-color: #f8fafc; border: 1px solid #e2e8f0; box-shadow: 0 2px 4px rgba(0,0,0,0.02); }
    .search-bar { position: relative; flex-grow: 1; display: flex; align-items: center; }
    .search-bar input { width: 100%; padding: 12px 40px 12px 14px; font-size: 1rem; color: #334155; border: 2px solid #e2e8f0; border-radius: 6px; transition: border-color 0.2s; outline: none; }
    .search-bar input:focus { border-color: #f97316; }
    .btn-clear { position: absolute; right: 12px; padding: 4px; background: none; border: none; color: #94a3b8; cursor: pointer; font-size: 1.1rem; transition: color 0.1s; }
    .btn-clear:hover { color: #475569; }
    .btn-search { padding: 10px 24px; background-color: #f97316; color: white; border: none; border-radius: 6px; cursor: pointer; font-weight: bold; transition: background-color 0.1s; display: flex; align-items: center; gap: 8px; }
    .btn-search:hover { background-color: #ea580c; }
    .btn-secondary { background: #e2e8f0; color: #475569; padding: 8px 16px; border-radius: 6px; border: none; cursor: pointer; font-weight: bold; }
    .search-icon { font-size: 1.2rem; }

    /* RESZTA STYLÓW */
    .users-list { display: flex; flex-direction: column; gap: 15px; }
    .card { background: #fff; padding: 20px; border-radius: 8px; border: 1px solid #e2e8f0; display: flex; justify-content: space-between; align-items: center; box-shadow: 0 2px 4px rgba(0,0,0,0.02); transition: border-color 0.2s;}
    
    .is-blocked { border-left: 4px solid #ef4444; background-color: #fef2f2; }

    .user-info h3 { margin: 0 0 5px 0; color: #0f172a; font-size: 1.2rem; }
    .email { margin: 0 0 10px 0; color: #64748b; font-size: 0.9rem; }
    
    .badges { display: flex; gap: 8px; }
    .badge { padding: 4px 8px; border-radius: 4px; font-size: 0.75rem; font-weight: bold; text-transform: uppercase; }
    .role-admin { background: #4f46e5; color: white; }
    .role-user { background: #e2e8f0; color: #475569; }
    .status-active { background: #dcfce7; color: #166534; }
    .status-blocked { background: #fee2e2; color: #991b1b; }

    .user-actions { display: flex; gap: 10px; align-items: center; }
    .user-actions button { padding: 8px 12px; border-radius: 6px; border: none; cursor: pointer; font-size: 0.85rem; font-weight: bold; color: white; transition: opacity 0.2s; }
    .user-actions button:hover { opacity: 0.8; }
    .btn-warn { background: #f59e0b; }
    .btn-danger { background: #ef4444; }
    .admin-note { color: #94a3b8; font-size: 0.85rem; font-style: italic; }

    /* Toast */
    .toast { position: fixed; bottom: 20px; right: 20px; padding: 15px 25px; border-radius: 8px; color: white; font-weight: bold; z-index: 9999; box-shadow: 0 4px 12px rgba(0,0,0,0.15); animation: slideIn 0.3s ease-out; }
    .toast.success { background-color: #22c55e; }
    .toast.error { background-color: #ef4444; }
    @keyframes slideIn { from { transform: translateY(100%); opacity: 0; } to { transform: translateY(0); opacity: 1; } }
</style>