<script>
    import { api } from '$lib/api';
    let username = $state('');
    let email = $state('');
    let password = $state('');

    async function handleRegister() {
        try {
            await api.register({ username, email, password });
            alert("Rejestracja udana! Możesz się zalogować.");
            window.location.href = '/login';
        } catch (e) {
            alert("Błąd rejestracji: " + e.message);
        }
    }
</script>

<div class="auth-card">
    <h2>Rejestracja</h2>
    <input type="text" bind:value={username} placeholder="Nazwa użytkownika" />
    <input type="email" bind:value={email} placeholder="Email" />
    <input type="password" bind:value={password} placeholder="Hasło" />
    <button onclick={handleRegister}>Zarejestruj się</button>
</div>