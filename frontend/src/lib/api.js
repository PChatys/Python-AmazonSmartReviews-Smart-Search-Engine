import { API_BASE_URL } from '$lib/config';

export async function apiFetch(path, options = {}) {
    const response = await fetch(`${API_BASE_URL}${path}`, {
        credentials: 'include', 
        headers: {
            'Content-Type': 'application/json',
            ...(options.headers || {})
        },
        ...options
    });
    if (!response.ok) {
        let errorMessage = `Błąd API: ${response.status}`;
        try {
            //  szczegóły błędu (JSON), które wysłał Flask (app.py)
            const errorData = await response.json();
            if (errorData.message) {
                errorMessage = errorData.message; //czytelny komunikat z backendu
            }
        } catch (e) {
            // Jeśli odpowiedź nie była JSON-em, zostawiamy domyślny numer błędu
        }
        throw new Error(errorMessage);
    }
    // --------------------------
    
    return await response.json();
}

export const api = {
    // --- Wyszukiwarka i Katalog ---
    search: async (query, page = 1, type = 'semantic') => {
        const response = await fetch(`${API_BASE_URL}/api/search/${encodeURIComponent(query)}?page=${page}&type=${type}`);
        if (!response.ok) throw new Error('Błąd API');
        return await response.json();
    },
    productsSample: () => apiFetch('/api/products/sample'),
    getCategories: () => apiFetch('/api/categories'),
    getCategoryProducts: (name, page = 1) => apiFetch(`/api/categories/${encodeURIComponent(name)}?page=${page}`),


    
    // --- Produkty, AI i Opinie ---
    getProduct: (id) => apiFetch(`/api/products/${id}`),
    getAiSummary: (id) => apiFetch(`/api/products/${id}/ai-summary`),
    getReviews: (id) => apiFetch(`/api/products/${id}/reviews`),
    getCategories: () => apiFetch('/api/categories'),
    addReview: (id, data) => apiFetch(`/api/products/${id}/reviews`, { 
        method: 'POST', 
        body: JSON.stringify(data) 
    }),
    deleteReview: (id, reviewId) => {
         return apiFetch(`/api/products/${id}/reviews/${reviewId}`, { method: 'DELETE' });
    },
    updateReview: (id, reviewId, data) => 
        apiFetch(`/api/products/${id}/reviews/${reviewId}`, { 
            method: 'PUT', 
            body: JSON.stringify(data) 
        }),

    
    // --- Autoryzacja ---
    me: () => apiFetch('/api/auth/me'),
    getUserReviews: () => apiFetch('/api/user/reviews'), 
    login: (data) => apiFetch('/api/auth/login', { method: 'POST', body: JSON.stringify(data) }),
    register: (data) => apiFetch('/api/auth/register', { method: 'POST', body: JSON.stringify(data) }),
    logout: () => apiFetch('/api/auth/logout', { method: 'POST' }) ,


// ########################################################################
    // --- Panel Administratora ---
    getPendingReviews: () => apiFetch('/api/admin/reviews/pending'),
    updateReviewStatus: (reviewId, status) => apiFetch(`/api/admin/reviews/${reviewId}/status`, {
        method: 'PUT',
        body: JSON.stringify({ status })
    }),

    // --- Zarządzanie użytkownikami ---
    getUsers: (search = '') => apiFetch(`/api/admin/users?search=${encodeURIComponent(search)}`),
    updateUserStatus: (userId, status) => apiFetch(`/api/admin/users/${userId}/status`, {
        method: 'PUT',
        body: JSON.stringify({ status })
    }),
    deleteUser: (userId) => apiFetch(`/api/admin/users/${userId}`, { method: 'DELETE' }),

    // --- Zarządzanie produktami (Admin) ---
    getAdminProducts: (page = 1, search = '') => apiFetch(`/api/admin/products?page=${page}&search=${encodeURIComponent(search)}`),
    addAdminProduct: (data) => apiFetch('/api/admin/products', { method: 'POST', body: JSON.stringify(data) }),
    updateAdminProduct: (productId, data) => apiFetch(`/api/admin/products/${productId}`, { method: 'PUT', body: JSON.stringify(data) }),
    deleteAdminProduct: (productId) => apiFetch(`/api/admin/products/${productId}`, { method: 'DELETE' }),
    regenerateAiSummary: (productId) => apiFetch(`/api/products/${productId}/ai-summary?force=true`),
    
    // ... wewnątrz obiektu api ...
    getAllReviewsAdmin: (search = '', page = 1) => 
    apiFetch(`/api/admin/all-reviews?search=${encodeURIComponent(search)}&page=${page}`),
    deleteReviewAdmin: (reviewId) => apiFetch(`/api/admin/reviews/${reviewId}`, { method: 'DELETE' }),
// ########################################################################
};