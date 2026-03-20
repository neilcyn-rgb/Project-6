/**
 * Gray Zone Monitor - Dashboard JavaScript
 */

// Update analysis period
function updateDays(days) {
    const url = new URL(window.location);
    url.searchParams.set('days', days);
    window.location.href = url.toString();
}

// Switch map view
function switchMap(mapType, btn) {
    const frame = document.getElementById('map-frame');
    const days = new URLSearchParams(window.location.search).get('days') || 7;
    frame.src = '/map/' + mapType + '?days=' + days;

    // Update active tab
    document.querySelectorAll('.map-tab').forEach(t => t.classList.remove('active'));
    btn.classList.add('active');
}

// Filter articles by domain (clicked from domain table)
function filterByDomain(domain) {
    const categoryFilter = document.getElementById('category-filter');
    if (categoryFilter) {
        categoryFilter.value = domain;
        filterArticles();
    }
}

// Apply article filters
function filterArticles() {
    const category = document.getElementById('category-filter').value;
    const minThreat = document.getElementById('threat-filter').value;
    const days = new URLSearchParams(window.location.search).get('days') || 7;

    const feed = document.getElementById('article-feed');
    const url = '/api/articles?days=' + days + '&category=' + category + '&min_threat=' + minThreat;

    // Use HTMX to load filtered articles
    htmx.ajax('GET', url, { target: '#article-feed', swap: 'innerHTML' });
}

// Remove stale load-more buttons when new content loads
document.addEventListener('htmx:beforeSwap', function(event) {
    if (event.detail.target.id === 'article-feed' && event.detail.requestConfig.verb === 'get') {
        // If this is a "load more" request, remove the old load-more button
        const oldLoadMore = event.detail.target.querySelector('.load-more');
        if (oldLoadMore && event.detail.requestConfig.path.includes('page=')) {
            oldLoadMore.remove();
        }
    }
});
