<script>
    let { onSearch } = $props();
    let query = $state('');
</script>

<div class="search-box">
    <input bind:value={query} placeholder="Czego szukasz?" onkeydown={(e) => e.key === 'Enter' && onSearch(query)} />
    <button onclick={() => onSearch(query)}>Szukaj</button>
</div>