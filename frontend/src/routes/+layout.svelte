<script>
    import '../app.css';
    import { onMount } from 'svelte';
    import { goto } from '$app/navigation';
    import { api } from '$lib/api';
    import { appState, checkAuth, clearAuth } from '$lib/store.svelte.js';

    let { children } = $props();

   onMount(async () => {
    await checkAuth(); 
});

    async function handleLogout() {
        try {
            await api.logout();
        } catch (e) {
            console.error("Błąd wylogowania", e);
        } finally {
            clearAuth();
            goto('/');
        }
    }
</script>

<nav class="navbar">
    <div class="nav-container">
        <a href="/" class="brand">AmazonSmartReviews</a>
        
        <div class="nav-links">
            <a href="/">Wyszukiwarka</a>
            
            {#if appState.isAuthenticated}
                <a href="/my-reviews">Moje Opinie</a>
            {/if}
            {#if appState.isAuthenticated && appState.user?.role === 'admin'}
                <a href="/admin">Panel Admina</a>
            {/if}
        </div>
        <div class="user-box">
            {#if appState.isAuthenticated}
                <span class="user-greeting">Witaj, <strong>{appState.user?.username}</strong>!</span>
                <button class="logout-btn" onclick={handleLogout}>Wyloguj</button>
            {:else}
                <a href="/login" class="auth-link">Logowanie</a>
                <a href="/register" class="auth-link">Rejestracja</a>
            {/if}
        </div>
    </div>
</nav>

<main class="container">
    {@render children()}
</main>

<style>
    .navbar {
        background-color: var(--surface-color, #fff);
        border-bottom: 1px solid var(--border-color, #e2e8f0);
        padding: 15px 0;
        position: sticky;
        top: 0;
        z-index: 100;
    }
    .nav-container {
        max-width: 1200px;
        margin: 0 auto;
        padding: 0 20px;
        display: flex;
        justify-content: space-between;
        align-items: center;
    }
    .brand {
        font-size: 1.25rem;
        font-weight: bold;
        color: #f97316;
        text-decoration: none;
    }
    .nav-links { display: flex; gap: 20px; }
    .nav-links a { text-decoration: none; color: #334155; font-weight: bold; }
    .nav-links a:hover { color: #f97316; }
    
    
    .user-box { display: flex; align-items: center; gap: 15px; }
    .user-greeting { color: #475569; }
    .auth-link { text-decoration: none; color: #334155; font-weight: bold; }
    .auth-link:hover { color: #f97316; }
    .logout-btn {
        background: #f1f5f9; border: 1px solid #cbd5e1; padding: 6px 12px;
        border-radius: 6px; cursor: pointer; color: #ef4444; font-weight: bold;
    }
    .logout-btn:hover { background: #fee2e2; }
</style>