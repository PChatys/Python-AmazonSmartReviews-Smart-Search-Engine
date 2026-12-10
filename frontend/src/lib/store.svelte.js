import { api } from '$lib/api';

export const appState = $state({
    isLoadingAuth: true,
    isAuthenticated: false,
    user: null
});

export async function checkAuth() {
    appState.isLoadingAuth = true;
    try {
        const data = await api.me();
        appState.user = data.user; 
        appState.isAuthenticated = true;
    } catch {
        appState.user = null;
        appState.isAuthenticated = false;
    } finally {
        appState.isLoadingAuth = false;
    }
}

export function setAuthenticatedUser(userData) {
    appState.user = userData;
    appState.isAuthenticated = true;
}

export function clearAuth() {
    appState.user = null;
    appState.isAuthenticated = false;
}