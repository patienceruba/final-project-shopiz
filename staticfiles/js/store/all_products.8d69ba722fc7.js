// ================= ALL PRODUCTS PAGE - MAIN CONTROLLER =================
class ProductsController {
    constructor() {
        this.filters = {
            category: '',
            min_price: '',
            max_price: '',
            in_stock: '',
            new: '',
            sort: 'newest',
            per_page: '12',
            q: '',
            page: '1'
        };
        
        this.priceSlider = null;
        this.isMobile = window.innerWidth <= 1200;
        this.isLoading = false;
        this.activeView = localStorage.getItem('products-view') || 'grid';
        this.csrfToken = this.getCookie('csrftoken');
        
        this.init();
    }
    
    // ================= INITIALIZATION =================
    init() {
        this.loadStateFromURL();
        this.setupEventListeners();
        this.initPriceSlider();
        this.initViewToggle();
        this.updateUIFromState();
        this.setupMobileDetection();
        this.initFilterSections();
        
        console.log('ProductsController initialized', this.filters);
    }
    
    // ================= STATE MANAGEMENT =================
    loadStateFromURL() {
        const urlParams = new URLSearchParams(window.location.search);
        
        // Load all filter parameters from URL
        this.filters.category = urlParams.get('category') || '';
        this.filters.min_price = urlParams.get('min_price') || '';
        this.filters.max_price = urlParams.get('max_price') || '';
        this.filters.in_stock = urlParams.get('in_stock') || '';
        this.filters.new = urlParams.get('new') || '';
        this.filters.sort = urlParams.get('sort') || 'newest';
        this.filters.per_page = urlParams.get('per_page') || '12';
        this.filters.q = urlParams.get('q') || '';
        this.filters.page = urlParams.get('page') || '1';
    }
    
    updateURL() {
        const params = new URLSearchParams();
        
        // Add all active filters to URL
        Object.entries(this.filters).forEach(([key, value]) => {
            if (value && value !== '' && value !== '1') {
                params.set(key, value);
            }
        });
        
        const newUrl = window.location.pathname + (params.toString() ? `?${params}` : '');
        return newUrl;
    }
    
    // ================= FILTER EVENT HANDLERS =================
    setupEventListeners() {
        // Category filter - FIXED
        document.querySelectorAll('input[name="category"]').forEach(input => {
            input.addEventListener('change', (e) => {
                this.filters.category = e.target.value;
                this.filters.page = '1';
                this.applyFilters();
            });
        });
        
        // Stock filter - FIXED
        const inStockCheckbox = document.querySelector('input[name="in_stock"]');
        if (inStockCheckbox) {
            inStockCheckbox.addEventListener('change', (e) => {
                this.filters.in_stock = e.target.checked ? 'true' : '';
                this.filters.page = '1';
                this.applyFilters();
            });
        }
        
        // New arrivals filter - FIXED
        const newCheckbox = document.querySelector('input[name="new"]');
        if (newCheckbox) {
            newCheckbox.addEventListener('change', (e) => {
                this.filters.new = e.target.checked ? 'true' : '';
                this.filters.page = '1';
                this.applyFilters();
            });
        }
        
        // Sort options - FIXED
        document.querySelectorAll('input[name="sort"]').forEach(input => {
            input.addEventListener('change', (e) => {
                this.filters.sort = e.target.value;
                this.filters.page = '1';
                this.applyFilters();
            });
        });
        
        // Items per page - FIXED
        document.querySelectorAll('input[name="per_page"]').forEach(input => {
            input.addEventListener('change', (e) => {
                this.filters.per_page = e.target.value;
                this.filters.page = '1';
                this.applyFilters();
            });
        });
        
        // Search input - FIXED
        const searchInput = document.querySelector('input[name="q"]');
        if (searchInput) {
            let searchTimeout;
            searchInput.addEventListener('input', (e) => {
                clearTimeout(searchTimeout);
                searchTimeout = setTimeout(() => {
                    this.filters.q = e.target.value.trim();
                    this.filters.page = '1';
                    this.applyFilters();
                }, 500);
            });
            
            // Handle Enter key
            searchInput.addEventListener('keypress', (e) => {
                if (e.key === 'Enter') {
                    e.preventDefault();
                    clearTimeout(searchTimeout);
                    this.filters.q = e.target.value.trim();
                    this.filters.page = '1';
                    this.applyFilters();
                }
            });
        }
        
        // Price inputs - FIXED
        const minPriceInput = document.querySelector('input[name="min_price"]');
        const maxPriceInput = document.querySelector('input[name="max_price"]');
        
        if (minPriceInput) {
            let priceTimeout;
            minPriceInput.addEventListener('input', (e) => {
                clearTimeout(priceTimeout);
                priceTimeout = setTimeout(() => {
                    const value = e.target.value ? parseInt(e.target.value) : '';
                    this.filters.min_price = value;
                    this.filters.page = '1';
                    this.applyFilters();
                }, 800);
            });
        }
        
        if (maxPriceInput) {
            let priceTimeout;
            maxPriceInput.addEventListener('input', (e) => {
                clearTimeout(priceTimeout);
                priceTimeout = setTimeout(() => {
                    const value = e.target.value ? parseInt(e.target.value) : '';
                    this.filters.max_price = value;
                    this.filters.page = '1';
                    this.applyFilters();
                }, 800);
            });
        }
        
        // Clear all filters button - FIXED
        const clearFiltersBtn = document.querySelector('.btn-outline');
        if (clearFiltersBtn) {
            clearFiltersBtn.addEventListener('click', (e) => {
                e.preventDefault();
                this.clearAllFilters();
            });
        }
        
        // Apply filters button (for form submission fallback)
        const applyFiltersBtn = document.querySelector('.btn-primary[onclick*="applyFilters"]');
        if (applyFiltersBtn) {
            applyFiltersBtn.addEventListener('click', (e) => {
                e.preventDefault();
                this.applyFilters();
            });
        }
        
        // Active filter removal - FIXED
        document.addEventListener('click', (e) => {
            if (e.target.classList.contains('fa-times') && e.target.closest('.active-filter')) {
                const filterType = e.target.closest('.active-filter').dataset.filter;
                this.removeFilter(filterType);
            }
        });
        
        // Pagination links - FIXED
        document.addEventListener('click', (e) => {
            if (e.target.closest('.page-link') && !e.target.closest('.page-link').hasAttribute('onclick')) {
                e.preventDefault();
                const link = e.target.closest('.page-link');
                const url = new URL(link.href);
                const page = url.searchParams.get('page') || '1';
                this.filters.page = page;
                this.applyFilters();
            }
        });
        
        // Mobile filters toggle
        const mobileHeader = document.querySelector('.mobile-filters-header');
        if (mobileHeader) {
            mobileHeader.addEventListener('click', () => this.toggleMobileFilters());
        }
        
        // Escape key to close modals
        document.addEventListener('keydown', (e) => {
            if (e.key === 'Escape') {
                this.closeQuickView();
                this.closeMobileFilters();
            }
        });
        
        // Browser back/forward navigation
        window.addEventListener('popstate', () => {
            this.loadStateFromURL();
            this.updateUIFromState();
            this.applyFilters();
        });
        
        // Initialize product actions
        this.setupProductActions();
    }
    
    // ================= FILTER OPERATIONS =================
    applyFilters() {
        if (this.isLoading) return;
        
        const url = this.updateURL();
        this.fetchProducts(url);
    }
    
    async fetchProducts(url) {
        try {
            this.isLoading = true;
            this.showLoading();
            
            console.log('Fetching products from:', url);
            
            const response = await fetch(url, {
                headers: {
                    'X-Requested-With': 'XMLHttpRequest',
                    'Accept': 'text/html'
                }
            });
            
            if (!response.ok) {
                throw new Error(`HTTP error! status: ${response.status}`);
            }
            
            const html = await response.text();
            
            // Parse the response
            const parser = new DOMParser();
            const doc = parser.parseFromString(html, 'text/html');
            
            // Update the main content areas
            this.updateProductsGrid(doc);
            this.updatePagination(doc);
            this.updateResultsInfo(doc);
            
            // Update browser URL
            window.history.pushState({}, '', url);
            
            // Update active filter count
            this.updateActiveFilterCount();
            
            // Reinitialize product actions
            this.setupProductActions();
            
            console.log('Filters applied successfully');
            
        } catch (error) {
            console.error('Error fetching products:', error);
            this.showNotification('Error loading products. Please try again.', 'error');
            
            // Fallback to full page reload
            setTimeout(() => {
                window.location.href = url;
            }, 1000);
            
        } finally {
            this.hideLoading();
            this.isLoading = false;
        }
    }
    
    updateProductsGrid(doc) {
        const newGrid = doc.querySelector('.products-grid');
        const currentGrid = document.querySelector('.products-grid');
        
        if (newGrid && currentGrid) {
            currentGrid.innerHTML = newGrid.innerHTML;
            
            // Restore the current view mode
            currentGrid.className = 'products-grid';
            currentGrid.classList.add(`view-${this.activeView}`);
        }
    }
    
    updatePagination(doc) {
        const newPagination = doc.querySelector('.pagination');
        const currentPagination = document.querySelector('.pagination');
        
        if (newPagination) {
            if (currentPagination) {
                currentPagination.innerHTML = newPagination.innerHTML;
            } else {
                const productsMain = document.querySelector('.products-main');
                if (productsMain) {
                    productsMain.appendChild(newPagination.cloneNode(true));
                }
            }
        } else if (currentPagination) {
            currentPagination.remove();
        }
    }
    
    updateResultsInfo(doc) {
        const newResultsInfo = doc.querySelector('.results-info');
        const currentResultsInfo = document.querySelector('.results-info');
        
        if (newResultsInfo && currentResultsInfo) {
            currentResultsInfo.innerHTML = newResultsInfo.innerHTML;
        }
    }
    
    removeFilter(filterType) {
        switch(filterType) {
            case 'price':
                this.removePriceFilter();
                break;
            case 'stock':
                this.removeStockFilter();
                break;
            case 'new':
                this.removeNewFilter();
                break;
            case 'category':
                this.removeCategoryFilter();
                break;
            case 'search':
                this.removeSearchFilter();
                break;
        }
    }
    
    removePriceFilter() {
        this.filters.min_price = '';
        this.filters.max_price = '';
        
        // Reset price inputs
        const minInput = document.querySelector('input[name="min_price"]');
        const maxInput = document.querySelector('input[name="max_price"]');
        if (minInput) minInput.value = '';
        if (maxInput) maxInput.value = '';
        
        // Reset price slider
        if (this.priceSlider && this.priceSlider.noUiSlider) {
            const minPrice = {{ price_stats.min_price|default:0 }};
            const maxPrice = {{ price_stats.max_price|default:100000 }};
            this.priceSlider.noUiSlider.set([minPrice, maxPrice]);
        }
        
        this.applyFilters();
    }
    
    removeStockFilter() {
        const checkbox = document.querySelector('input[name="in_stock"]');
        if (checkbox) {
            checkbox.checked = false;
            const item = checkbox.closest('.checkbox-item');
            if (item) item.classList.remove('active');
        }
        this.filters.in_stock = '';
        this.applyFilters();
    }
    
    removeNewFilter() {
        const checkbox = document.querySelector('input[name="new"]');
        if (checkbox) {
            checkbox.checked = false;
            const item = checkbox.closest('.checkbox-item');
            if (item) item.classList.remove('active');
        }
        this.filters.new = '';
        this.applyFilters();
    }
    
    removeCategoryFilter() {
        const allCategoryRadio = document.querySelector('input[name="category"][value=""]');
        if (allCategoryRadio) {
            allCategoryRadio.checked = true;
            document.querySelectorAll('.category-item').forEach(item => {
                item.classList.remove('active');
            });
            const allCategoryItem = allCategoryRadio.closest('.category-item');
            if (allCategoryItem) allCategoryItem.classList.add('active');
        }
        this.filters.category = '';
        this.applyFilters();
    }
    
    removeSearchFilter() {
        const searchInput = document.querySelector('input[name="q"]');
        if (searchInput) searchInput.value = '';
        this.filters.q = '';
        this.applyFilters();
    }
    
    clearAllFilters() {
        console.log('Clearing all filters');
        
        // Reset UI elements
        document.querySelectorAll('input[type="checkbox"]').forEach(cb => {
            cb.checked = false;
            const item = cb.closest('.checkbox-item');
            if (item) item.classList.remove('active');
        });
        
        document.querySelectorAll('input[type="radio"]').forEach(radio => {
            if (radio.name === 'category' && radio.value === '') {
                radio.checked = true;
                const item = radio.closest('.category-item');
                if (item) item.classList.add('active');
            }
            if (radio.name === 'sort' && radio.value === 'newest') {
                radio.checked = true;
                const item = radio.closest('.sort-option');
                if (item) item.classList.add('active');
            }
            if (radio.name === 'per_page' && radio.value === '12') {
                radio.checked = true;
                const item = radio.closest('.per-page-option');
                if (item) item.classList.add('active');
            }
        });
        
        // Reset price inputs
        const minInput = document.querySelector('input[name="min_price"]');
        const maxInput = document.querySelector('input[name="max_price"]');
        if (minInput) minInput.value = '';
        if (maxInput) maxInput.value = '';
        
        // Reset price slider
        if (this.priceSlider && this.priceSlider.noUiSlider) {
            const minPrice = {{ price_stats.min_price|default:0 }};
            const maxPrice = {{ price_stats.max_price|default:100000 }};
            this.priceSlider.noUiSlider.set([minPrice, maxPrice]);
        }
        
        // Reset search
        const searchInput = document.querySelector('input[name="q"]');
        if (searchInput) searchInput.value = '';
        
        // Reset all filters
        this.filters = {
            category: '',
            min_price: '',
            max_price: '',
            in_stock: '',
            new: '',
            sort: 'newest',
            per_page: '12',
            q: '',
            page: '1'
        };
        
        this.applyFilters();
    }
    
    updateActiveFilterCount() {
        let count = 0;
        
        if (this.filters.category) count++;
        if (this.filters.min_price || this.filters.max_price) count++;
        if (this.filters.in_stock) count++;
        if (this.filters.new) count++;
        if (this.filters.q) count++;
        
        document.querySelectorAll('.filter-count').forEach(el => {
            el.textContent = count;
            el.style.display = count > 0 ? 'flex' : 'none';
        });
    }
    
    // ================= PRICE SLIDER =================
    initPriceSlider() {
        const sliderElement = document.getElementById('price-slider');
        if (!sliderElement || typeof noUiSlider === 'undefined') {
            console.log('Price slider element or library not found');
            return;
        }
        
        // Get price range from Django template
        const minPrice = parseInt('{{ price_stats.min_price|default:0 }}') || 0;
        const maxPrice = parseInt('{{ price_stats.max_price|default:100000 }}') || 100000;
        const currentMin = this.filters.min_price ? parseInt(this.filters.min_price) : minPrice;
        const currentMax = this.filters.max_price ? parseInt(this.filters.max_price) : maxPrice;
        
        console.log('Initializing price slider:', { minPrice, maxPrice, currentMin, currentMax });
        
        // Destroy existing slider if any
        if (sliderElement.noUiSlider) {
            sliderElement.noUiSlider.destroy();
        }
        
        this.priceSlider = sliderElement;
        
        try {
            noUiSlider.create(sliderElement, {
                start: [currentMin, currentMax],
                connect: true,
                range: {
                    'min': minPrice,
                    'max': maxPrice
                },
                step: Math.max(1, Math.floor((maxPrice - minPrice) / 100)),
                behaviour: 'tap-drag',
                format: {
                    to: value => Math.round(value),
                    from: value => parseFloat(value)
                }
            });
            
            // Update display while sliding
            sliderElement.noUiSlider.on('update', (values, handle) => {
                const minValue = Math.round(values[0]);
                const maxValue = Math.round(values[1]);
                
                // Update price display
                const priceDisplay = document.querySelector('.current-price-range');
                if (priceDisplay) {
                    priceDisplay.textContent = `RWF ${minValue.toLocaleString()} - RWF ${maxValue.toLocaleString()}`;
                }
                
                // Update input fields
                const minInput = document.querySelector('input[name="min_price"]');
                const maxInput = document.querySelector('input[name="max_price"]');
                
                if (minInput) minInput.value = minValue;
                if (maxInput) maxInput.value = maxValue;
            });
            
            // Apply filters when slider is released
            sliderElement.noUiSlider.on('change', (values) => {
                this.filters.min_price = Math.round(values[0]);
                this.filters.max_price = Math.round(values[1]);
                this.filters.page = '1';
                this.applyFilters();
            });
            
            console.log('Price slider initialized successfully');
            
        } catch (error) {
            console.error('Error initializing price slider:', error);
        }
    }
    
    // ================= UI UPDATES =================
    updateUIFromState() {
        // Update category radio buttons
        document.querySelectorAll('input[name="category"]').forEach(radio => {
            const isChecked = radio.value === this.filters.category;
            radio.checked = isChecked;
            const item = radio.closest('.category-item');
            if (item) {
                item.classList.toggle('active', isChecked);
            }
        });
        
        // Update checkboxes
        ['in_stock', 'new'].forEach(name => {
            const checkbox = document.querySelector(`input[name="${name}"]`);
            if (checkbox) {
                const isChecked = this.filters[name] === 'true';
                checkbox.checked = isChecked;
                const item = checkbox.closest('.checkbox-item');
                if (item) {
                    item.classList.toggle('active', isChecked);
                }
            }
        });
        
        // Update sort radio
        document.querySelectorAll('input[name="sort"]').forEach(radio => {
            const isChecked = radio.value === this.filters.sort;
            radio.checked = isChecked;
            const item = radio.closest('.sort-option');
            if (item) {
                item.classList.toggle('active', isChecked);
            }
        });
        
        // Update per page radio
        document.querySelectorAll('input[name="per_page"]').forEach(radio => {
            const isChecked = radio.value === this.filters.per_page;
            radio.checked = isChecked;
            const item = radio.closest('.per-page-option');
            if (item) {
                item.classList.toggle('active', isChecked);
            }
        });
        
        // Update search input
        const searchInput = document.querySelector('input[name="q"]');
        if (searchInput) {
            searchInput.value = this.filters.q;
        }
        
        // Update price inputs
        const minPriceInput = document.querySelector('input[name="min_price"]');
        const maxPriceInput = document.querySelector('input[name="max_price"]');
        
        if (minPriceInput) minPriceInput.value = this.filters.min_price;
        if (maxPriceInput) maxPriceInput.value = this.filters.max_price;
        
        // Update active filter count
        this.updateActiveFilterCount();
    }
    
    // ================= PRODUCT ACTIONS =================
    setupProductActions() {
        // Add to cart buttons
        document.querySelectorAll('.add-to-cart-btn:not([disabled])').forEach(button => {
            button.addEventListener('click', (e) => {
                e.preventDefault();
                const productId = button.dataset.productId || 
                                this.extractProductId(button);
                if (productId) {
                    this.addToCart(parseInt(productId), button);
                }
            });
        });
        
        // Wishlist buttons
        document.querySelectorAll('.wishlist-btn').forEach(button => {
            button.addEventListener('click', (e) => {
                e.preventDefault();
                const productId = button.dataset.productId || 
                                this.extractProductId(button);
                if (productId) {
                    this.toggleWishlist(parseInt(productId), button);
                }
            });
        });
        
        // Quick view buttons
        document.querySelectorAll('.quickview-btn').forEach(button => {
            button.addEventListener('click', (e) => {
                e.preventDefault();
                const productId = button.dataset.productId || 
                                this.extractProductId(button);
                if (productId) {
                    this.quickView(parseInt(productId));
                }
            });
        });
    }
    
    extractProductId(element) {
        const onclick = element.getAttribute('onclick');
        if (onclick) {
            const match = onclick.match(/\d+/);
            return match ? match[0] : null;
        }
        return null;
    }
    
    async addToCart(productId, button) {
        if (!this.csrfToken) {
            this.showNotification('Please refresh the page and try again.', 'error');
            return;
        }
        
        const originalHTML = button.innerHTML;
        const originalText = button.textContent;
        button.innerHTML = '<i class="fas fa-spinner fa-spin"></i> Adding...';
        button.disabled = true;
        
        try {
            const response = await fetch(`/add-to-cart/${productId}/`, {
                method: 'POST',
                headers: {
                    'X-CSRFToken': this.csrfToken,
                    'Content-Type': 'application/json',
                },
                body: JSON.stringify({ quantity: 1 })
            });
            
            const data = await response.json();
            
            if (data.success) {
                this.showNotification('✓ Added to cart!', 'success');
                this.updateCartCount(data.cart_count || 0);
            } else {
                this.showNotification(data.message || 'Error adding to cart', 'error');
            }
        } catch (error) {
            console.error('Error:', error);
            this.showNotification('Network error. Please try again.', 'error');
        } finally {
            button.innerHTML = originalHTML;
            button.disabled = false;
            button.textContent = originalText;
        }
    }
    
    updateCartCount(count) {
        const cartCountElements = document.querySelectorAll('.cart-count');
        cartCountElements.forEach(element => {
            element.textContent = count;
            element.style.display = count > 0 ? 'flex' : 'none';
        });
    }
    
    toggleWishlist(productId, button) {
        button.classList.toggle('active');
        const icon = button.querySelector('i');
        if (icon) {
            icon.classList.toggle('far');
            icon.classList.toggle('fas');
        }
        
        this.showNotification(
            button.classList.contains('active') ? 
            '❤️ Added to wishlist!' : '💔 Removed from wishlist', 
            'info'
        );
    }
    
    async quickView(productId) {
        const modal = document.getElementById('quickViewModal');
        const content = document.getElementById('quick-view-content');
        
        if (!modal || !content) return;
        
        // Show loading state
        content.innerHTML = `
            <div style="text-align: center; padding: 3rem;">
                <div style="
                    width: 40px;
                    height: 40px;
                    border: 3px solid #f3f4f6;
                    border-top-color: #2563eb;
                    border-radius: 50%;
                    animation: spin 1s linear infinite;
                    margin: 0 auto 1rem;
                "></div>
                <p style="color: #6b7280;">Loading product details...</p>
            </div>
        `;
        
        modal.style.display = 'flex';
        
        try {
            const response = await fetch(`/product/${productId}/quick-view/`);
            const data = await response.json();
            
            if (data.success && data.html) {
                content.innerHTML = data.html;
            } else {
                content.innerHTML = `
                    <div style="text-align: center; padding: 2rem;">
                        <i class="fas fa-exclamation-circle fa-3x" style="color: #ef4444; margin-bottom: 1rem;"></i>
                        <p>Failed to load product details.</p>
                    </div>
                `;
            }
        } catch (error) {
            console.error('Error:', error);
            content.innerHTML = `
                <div style="text-align: center; padding: 2rem;">
                    <i class="fas fa-wifi-slash fa-3x" style="color: #6b7280; margin-bottom: 1rem;"></i>
                    <p>Network error. Please try again.</p>
                </div>
            `;
        }
    }
    
    closeQuickView() {
        const modal = document.getElementById('quickViewModal');
        if (modal) {
            modal.style.display = 'none';
        }
    }
    
    // ================= MOBILE FUNCTIONALITY =================
    setupMobileDetection() {
        this.updateMobileLayout();
        window.addEventListener('resize', this.debounce(() => {
            const wasMobile = this.isMobile;
            this.isMobile = window.innerWidth <= 1200;
            
            if (wasMobile !== this.isMobile) {
                this.updateMobileLayout();
            }
        }, 250));
    }
    
    updateMobileLayout() {
        const container = document.getElementById('filters-container');
        const mobileHeader = document.querySelector('.mobile-filters-header');
        
        if (!container || !mobileHeader) return;
        
        if (this.isMobile) {
            container.style.display = 'none';
            mobileHeader.style.display = 'flex';
        } else {
            container.style.display = 'block';
            mobileHeader.style.display = 'none';
        }
    }
    
    toggleMobileFilters() {
        const container = document.getElementById('filters-container');
        const mobileHeader = document.querySelector('.mobile-filters-header');
        const icon = mobileHeader?.querySelector('.toggle-icon');
        
        if (!container || !mobileHeader || !icon) return;
        
        const isVisible = container.style.display === 'block';
        
        if (isVisible) {
            // Hide filters
            container.style.opacity = '1';
            container.style.transform = 'translateX(0)';
            
            requestAnimationFrame(() => {
                container.style.transition = 'all 0.3s ease';
                container.style.opacity = '0';
                container.style.transform = 'translateX(-100%)';
                
                setTimeout(() => {
                    container.style.display = 'none';
                    mobileHeader.classList.remove('active');
                    icon.classList.remove('fa-chevron-up');
                    icon.classList.add('fa-chevron-down');
                }, 300);
            });
        } else {
            // Show filters
            container.style.display = 'block';
            container.style.opacity = '0';
            container.style.transform = 'translateX(-100%)';
            
            requestAnimationFrame(() => {
                container.style.transition = 'all 0.3s ease';
                container.style.opacity = '1';
                container.style.transform = 'translateX(0)';
                mobileHeader.classList.add('active');
                icon.classList.remove('fa-chevron-down');
                icon.classList.add('fa-chevron-up');
            });
        }
    }
    
    closeMobileFilters() {
        const container = document.getElementById('filters-container');
        const mobileHeader = document.querySelector('.mobile-filters-header');
        const icon = mobileHeader?.querySelector('.toggle-icon');
        
        if (container && container.style.display === 'block') {
            container.style.display = 'none';
            if (mobileHeader) mobileHeader.classList.remove('active');
            if (icon) {
                icon.classList.remove('fa-chevron-up');
                icon.classList.add('fa-chevron-down');
            }
        }
    }
    
    // ================= VIEW TOGGLE =================
    initViewToggle() {
        const viewButtons = document.querySelectorAll('.view-btn');
        
        // Set initial view
        this.changeView(this.activeView);
        
        viewButtons.forEach(button => {
            button.addEventListener('click', (e) => {
                const view = e.currentTarget.dataset.view;
                this.changeView(view);
                localStorage.setItem('products-view', view);
            });
        });
    }
    
    changeView(view) {
        const container = document.getElementById('products-container');
        const buttons = document.querySelectorAll('.view-btn');
        
        if (!container) return;
        
        this.activeView = view;
        
        // Update active button
        buttons.forEach(btn => {
            btn.classList.toggle('active', btn.dataset.view === view);
        });
        
        // Update container class
        container.className = 'products-grid';
        container.classList.add(`view-${view}`);
    }
    
    // ================= FILTER SECTIONS =================
    initFilterSections() {
        document.querySelectorAll('.filter-title').forEach(title => {
            title.addEventListener('click', (e) => {
                // Don't toggle if clicking on a checkbox or radio inside
                if (e.target.type === 'checkbox' || e.target.type === 'radio') {
                    return;
                }
                
                const content = title.nextElementSibling;
                const icon = title.querySelector('.toggle-icon');
                
                if (content && content.classList.contains('filter-content')) {
                    const isHidden = content.style.display === 'none' || content.style.display === '';
                    content.style.display = isHidden ? 'block' : 'none';
                    
                    if (icon) {
                        icon.className = isHidden ? 
                            'toggle-icon fas fa-chevron-up' : 
                            'toggle-icon fas fa-chevron-down';
                    }
                }
            });
        });
    }
    
    // ================= LOADING STATES =================
    showLoading() {
        const productsGrid = document.querySelector('.products-grid');
        if (!productsGrid) return;
        
        let overlay = document.getElementById('loading-overlay');
        if (!overlay) {
            overlay = document.createElement('div');
            overlay.id = 'loading-overlay';
            overlay.innerHTML = `
                <div style="text-align: center;">
                    <div style="
                        width: 48px;
                        height: 48px;
                        border: 3px solid #f3f4f6;
                        border-top-color: #2563eb;
                        border-radius: 50%;
                        animation: spin 1s linear infinite;
                        margin: 0 auto 1rem;
                    "></div>
                    <p style="color: #6b7280; font-size: 0.875rem; font-weight: 500;">Loading products...</p>
                </div>
            `;
            
            overlay.style.cssText = `
                position: absolute;
                top: 0;
                left: 0;
                right: 0;
                bottom: 0;
                background: rgba(255, 255, 255, 0.9);
                display: flex;
                flex-direction: column;
                align-items: center;
                justify-content: center;
                z-index: 1000;
                border-radius: inherit;
                backdrop-filter: blur(4px);
            `;
        }
        
        productsGrid.style.position = 'relative';
        if (!overlay.parentNode) {
            productsGrid.appendChild(overlay);
        }
    }
    
    hideLoading() {
        const overlay = document.getElementById('loading-overlay');
        if (overlay && overlay.parentNode) {
            overlay.remove();
        }
    }
    
    // ================= NOTIFICATION SYSTEM =================
    showNotification(message, type = 'info') {
        // Remove existing notifications
        document.querySelectorAll('.notification').forEach(n => n.remove());
        
        // Create notification
        const notification = document.createElement('div');
        notification.className = `notification notification-${type}`;
        notification.style.cssText = `
            position: fixed;
            top: 20px;
            right: 20px;
            background: white;
            border-radius: 12px;
            padding: 16px 20px;
            box-shadow: 0 10px 25px rgba(0,0,0,0.15);
            display: flex;
            align-items: center;
            justify-content: space-between;
            gap: 16px;
            z-index: 9999;
            max-width: 400px;
            transform: translateX(120%);
            transition: transform 0.3s ease;
            border-left: 4px solid ${type === 'success' ? '#10b981' : type === 'error' ? '#ef4444' : '#2563eb'};
        `;
        
        const icon = type === 'success' ? 'fa-check-circle' : 
                     type === 'error' ? 'fa-exclamation-circle' : 
                     'fa-info-circle';
        
        notification.innerHTML = `
            <div style="display: flex; align-items: center; gap: 12px;">
                <i class="fas ${icon}" style="color: ${type === 'success' ? '#10b981' : type === 'error' ? '#ef4444' : '#2563eb'}; font-size: 1.25rem;"></i>
                <span style="font-size: 0.9375rem; font-weight: 500; color: #111827;">${message}</span>
            </div>
            <button onclick="this.parentElement.remove()" style="
                background: none;
                border: none;
                color: #9ca3af;
                cursor: pointer;
                padding: 4px;
                font-size: 0.875rem;
                display: flex;
                align-items: center;
                justify-content: center;
                border-radius: 6px;
                transition: all 0.2s;
            ">
                <i class="fas fa-times"></i>
            </button>
        `;
        
        document.body.appendChild(notification);
        
        // Animate in
        requestAnimationFrame(() => {
            notification.style.transform = 'translateX(0)';
        });
        
        // Auto remove after 3 seconds
        setTimeout(() => {
            if (notification.parentNode) {
                notification.style.transform = 'translateX(120%)';
                setTimeout(() => {
                    if (notification.parentNode) {
                        notification.remove();
                    }
                }, 300);
            }
        }, 3000);
    }
    
    // ================= UTILITY FUNCTIONS =================
    getCookie(name) {
        let cookieValue = null;
        if (document.cookie && document.cookie !== '') {
            const cookies = document.cookie.split(';');
            for (let i = 0; i < cookies.length; i++) {
                const cookie = cookies[i].trim();
                if (cookie.substring(0, name.length + 1) === (name + '=')) {
                    cookieValue = decodeURIComponent(cookie.substring(name.length + 1));
                    break;
                }
            }
        }
        return cookieValue;
    }
    
    debounce(func, wait) {
        let timeout;
        return function executedFunction(...args) {
            const later = () => {
                clearTimeout(timeout);
                func(...args);
            };
            clearTimeout(timeout);
            timeout = setTimeout(later, wait);
        };
    }
}

// ================= INITIALIZATION =================
document.addEventListener('DOMContentLoaded', () => {
    // Initialize only on products page
    if (document.querySelector('.all-products-page')) {
        window.productsController = new ProductsController();
    }
});