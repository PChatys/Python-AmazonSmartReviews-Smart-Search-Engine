<script>
    import { api } from '$lib/api';
    import { setAuthenticatedUser } from '$lib/store.svelte.js';
    import { goto } from '$app/navigation';
    
    let username = $state('');
    let password = $state('');
    let errorMessage = $state(''); 

    async function handleLogin() {
        errorMessage = ''; 
        try {
            const response = await api.login({ username, password });
            console.log("Dane z logowania:", response);
            if (response.status === 'success') {
                setAuthenticatedUser(response.user);
                goto('/');
            }
        } catch (e) {
            errorMessage = e.message; 
        }
    }
</script>

<div class="auth-card">
    <h2>Logowanie</h2>
    
    {#if errorMessage}
        <div class="error-box">
            {errorMessage}
        </div>
    {/if}

    <input type="text" bind:value={username} placeholder="Nazwa użytkownika" />
    <input type="password" bind:value={password} placeholder="Hasło" />
    <button onclick={handleLogin}>Zaloguj</button>
</div>

<style>
    
    .auth-card {
        max-width: 400px;
        margin: 50px auto;
        padding: 20px;
        border: 1px solid #ccc;
        border-radius: 8px;
        display: flex;
        flex-direction: column;
        gap: 15px;
    }
    input {
        padding: 10px;
        border-radius: 4px;
        border: 1px solid #ccc;
    }
    button {
        padding: 10px;
        background-color: #f97316;
        color: white;
        border: none;
        border-radius: 4px;
        cursor: pointer;
        font-weight: bold;
    }
    
    .error-box {
        background-color: #fee2e2;
        color: #ef4444;
        padding: 10px;
        border-radius: 4px;
        border: 1px solid #fca5a5;
        font-size: 0.9rem;
        text-align: center;
    }
</style>