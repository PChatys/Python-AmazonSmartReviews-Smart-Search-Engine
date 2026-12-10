<script>
    import { onMount } from 'svelte';
    import { goto } from '$app/navigation';
    import { appState } from '$lib/store.svelte.js';

    onMount(() => {
        // Zabezpieczenie strony przed niepowołanym dostępem
        if (!appState.isAuthenticated || appState.user?.role !== 'admin') {
            goto('/');
        }
    });
</script>

<div class="admin-container">
    <div class="admin-header">
        <h1>🛠️ Panel Administratora</h1>
        <p>Witaj, {appState.user?.username}! Wybierz moduł, którym chcesz zarządzać.</p>
    </div>

    <div class="admin-modules">
        <div class="module-card">
            <h3>📝 Oczekujące opinie</h3>
            <p>Zarządzaj opiniami, które wymagają moderacji (zatwierdź lub odrzuć).</p>
            <a href="/admin/reviews" class="btn-module" style="text-decoration: none; text-align: center; display: block;">Przejdź do opinii</a>
        </div>

        <div class="module-card">
            <h3>🗑️ Zarządzanie opiniami</h3>
            <p>Wyszukuj wszystkie opinie w bazie i usuwaj te niechciane.</p>
            <a href="/admin/manage-reviews" class="btn-module" style="text-decoration: none; text-align: center; display: block;">Usuwanie opinii</a>
        </div>

        <div class="module-card">
            <h3>👥 Użytkownicy</h3>
            <p>Przeglądaj listę zarejestrowanych użytkowników i zarządzaj ich kontami.</p>
            <a href="/admin/users" class="btn-module" style="text-decoration: none; text-align: center; display: block;">Przejdź do użytkowników</a>
        </div>
        
        <div class="module-card">
            <h3>📦 Produkty</h3>
            <p>Dodawaj nowe produkty do bazy lub edytuj istniejące.</p>
            <a href="/admin/products" class="btn-module" style="text-decoration: none; text-align: center; display: block;">Zarządzaj produktami</a>
        </div>
    </div>
</div>

<style>
    .admin-container { max-width: 1000px; margin: 0 auto; padding: 30px 20px; }
    .admin-header { border-bottom: 2px solid #f1f5f9; padding-bottom: 20px; margin-bottom: 30px; }
    .admin-header h1 { margin: 0 0 10px 0; color: #0f172a; }
    .admin-header p { margin: 0; color: #64748b; font-size: 1.1rem; }
    
    .admin-modules { display: grid; grid-template-columns: repeat(auto-fit, minmax(300px, 1fr)); gap: 20px; }
    .module-card { background: white; padding: 25px; border-radius: 10px; border: 1px solid #e2e8f0; display: flex; flex-direction: column; }
    .module-card h3 { margin-top: 0; color: #f97316; font-size: 1.3rem; }
    .module-card p { color: #475569; flex-grow: 1; margin-bottom: 20px; line-height: 1.5; }
    
    .btn-module { background: #334155; color: white; border: none; padding: 10px 15px; border-radius: 6px; font-weight: bold; cursor: pointer; transition: background 0.2s; }
    .btn-module:hover { background: #0f172a; }
</style>