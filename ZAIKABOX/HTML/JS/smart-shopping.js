// ================= Smart Grocery Shopping Module =================

const PREFERRED_PLATFORM_STORAGE_KEY = 'zaikabox_preferred_platform';

export function escapeHtml(value) {
    return String(value ?? '')
        .replace(/&/g, '&amp;')
        .replace(/</g, '&lt;')
        .replace(/>/g, '&gt;')
        .replace(/"/g, '&quot;')
        .replace(/'/g, '&#39;');
}

export function showDsToast(message) {
    const existing = document.querySelector('.ds-toast');
    if (existing) existing.remove();

    const toast = document.createElement('div');
    toast.className = 'ds-toast';
    toast.textContent = message;
    document.body.appendChild(toast);

    setTimeout(() => {
        toast.remove();
    }, 3000);
}

/**
 * Call the Python Flask backend API.
 * Uses same-origin `/api/...` when served by Flask, and gracefully falls back
 * to `http://127.0.0.1:5000/api/...` if opened from a separate static server.
 */
export async function apiFetch(path, options = {}) {
    const normalizedPath = path.startsWith('/') ? path : `/${path}`;
    const candidates = [];

    if (window.location.protocol !== 'file:') {
        candidates.push(normalizedPath);
    }

    if (window.location.origin === 'null' || !window.location.port || window.location.port !== '5000') {
        candidates.push(`http://127.0.0.1:5000${normalizedPath}`);
        if (window.location.hostname === 'localhost') {
            candidates.push(`http://localhost:5000${normalizedPath}`);
        }
    }

    let lastError = null;
    for (const url of candidates) {
        try {
            const response = await fetch(url, {
                headers: { 'Content-Type': 'application/json', ...(options.headers || {}) },
                ...options,
            });
            // If static server (e.g. Live Server on :5500) returned 404/405 for /api/*, try the Python backend URL
            if ((response.status === 404 || response.status === 405) && url === normalizedPath && candidates.length > 1) {
                continue;
            }
            const data = await response.json().catch(() => ({}));
            if (!response.ok) {
                const err = new Error(data.error || `Request failed (${response.status})`);
                err.code = data.code || null;
                err.status = response.status;
                throw err;
            }
            return data;
        } catch (error) {
            lastError = error;
            if (error.status && error.status >= 400 && error.status !== 404 && error.status !== 405) {
                throw error;
            }
        }
    }

    if (lastError && /failed to fetch|networkerror|load failed/i.test(lastError.message || '')) {
        throw new Error(
            'Cannot reach the ZaikaBox Python backend at http://127.0.0.1:5000. Start it by running "python app.py" in d:\\antigravity\\ZAIKABOX-main (or open http://127.0.0.1:5000/ directly).'
        );
    }

    throw lastError || new Error('Unable to reach ZaikaBox Python backend.');
}

export function getIngredientEmoji(category = '') {
    const c = category.toLowerCase();
    if (c.includes('vegetable') || c.includes('produce')) return '🥬';
    if (c.includes('dairy') || c.includes('cheese') || c.includes('milk')) return '🧀';
    if (c.includes('spice') || c.includes('herb')) return '🌿';
    if (c.includes('meat') || c.includes('chicken') || c.includes('poultry')) return '🍗';
    if (c.includes('seafood') || c.includes('fish')) return '🐟';
    if (c.includes('grain') || c.includes('rice') || c.includes('flour')) return '🌾';
    if (c.includes('oil') || c.includes('sauce')) return '🫙';
    return '🛒';
}

export class SmartShoppingManager {
    constructor(containerEl, onStateChange = null) {
        this.containerEl = containerEl;
        this.onStateChange = onStateChange;
        this.preferredPlatform = localStorage.getItem(PREFERRED_PLATFORM_STORAGE_KEY) || 'blinkit';
        this.showOnlyMissing = true;
        this.selectedForShopping = new Set();
        this.openedQueueUrls = new Set();
        this.lastShoppingData = null;
        this.currentIngredients = [];
        this.availableSet = new Set();
    }

    setPreferredPlatform(platformId) {
        this.preferredPlatform = platformId;
        localStorage.setItem(PREFERRED_PLATFORM_STORAGE_KEY, platformId);
    }

    async refresh(ingredients, availableSet) {
        this.currentIngredients = ingredients || [];
        this.availableSet = availableSet || new Set();

        if (!this.containerEl || this.currentIngredients.length === 0) {
            return;
        }

        const payload = {
            ingredients: this.currentIngredients.map((item) => ({
                name: item.name,
                quantity: item.quantity ?? null,
                unit: item.unit || '',
                category: item.category || 'Pantry',
                notes: item.notes || '',
                image_url: item.image_url || '',
            })),
            available_ingredients: Array.from(this.availableSet),
            preferred_platform: this.preferredPlatform,
        };

        const data = await apiFetch('/api/shopping/generate', {
            method: 'POST',
            body: JSON.stringify(payload),
        });

        this.lastShoppingData = data;

        // Default-select all missing ingredients when refreshing a new list
        const validMissingNames = new Set(data.missing_ingredients.map((item) => item.name.toLowerCase()));
        if (this.selectedForShopping.size === 0) {
            validMissingNames.forEach((name) => this.selectedForShopping.add(name));
        } else {
            // Keep existing selections that are still missing
            const kept = new Set();
            validMissingNames.forEach((name) => {
                if (this.selectedForShopping.has(name)) kept.add(name);
            });
            this.selectedForShopping = kept.size > 0 ? kept : validMissingNames;
        }

        this.render();
    }

    getActiveDisplayItems() {
        if (!this.lastShoppingData) return [];
        return this.showOnlyMissing
            ? this.lastShoppingData.missing_ingredients
            : this.lastShoppingData.all_ingredients;
    }

    getSelectedMissingItems() {
        if (!this.lastShoppingData) return [];
        return this.lastShoppingData.missing_ingredients.filter((item) =>
            this.selectedForShopping.has(item.name.toLowerCase())
        );
    }

    buildCopyText(includeAll = false) {
        if (!this.lastShoppingData) return '';
        const items = includeAll
            ? this.lastShoppingData.all_ingredients
            : this.getSelectedMissingItems().length > 0
                ? this.getSelectedMissingItems()
                : this.lastShoppingData.missing_ingredients;

        if (items.length === 0) {
            return 'All recipe ingredients are marked as already available!';
        }

        return items
            .map((item) => {
                const status = item.is_available ? '[Have]' : '[ ]';
                return `${status} ${item.name} — ${item.quantity_label}`;
            })
            .join('\n');
    }

    openSelectedOnPlatform(platformId) {
        const selectedItems = this.getSelectedMissingItems();
        if (selectedItems.length === 0) {
            showDsToast('Select at least one missing ingredient to shop.');
            return;
        }

        this.setPreferredPlatform(platformId);
        const maxImmediateTabs = 5;
        let blockedCount = 0;

        selectedItems.slice(0, maxImmediateTabs).forEach((item) => {
            const url = item.platform_links?.[platformId]?.url;
            if (!url) return;
            const win = window.open(url, '_blank', 'noopener,noreferrer');
            if (win) {
                this.openedQueueUrls.add(url);
            } else {
                blockedCount++;
            }
        });

        const platformName =
            this.lastShoppingData?.platforms?.find((p) => p.id === platformId)?.name || platformId;

        if (blockedCount > 0) {
            showDsToast(
                `Browser blocked ${blockedCount} popup tab(s). Use the quick links below to open each item on ${platformName}.`
            );
        } else if (selectedItems.length > maxImmediateTabs) {
            showDsToast(
                `Opened first ${maxImmediateTabs} items on ${platformName}. Click the remaining pills below to finish.`
            );
        } else {
            showDsToast(`Opened ${selectedItems.length} search tab(s) on ${platformName}!`);
        }

        this.render();
    }

    render() {
        if (!this.containerEl || !this.lastShoppingData) return;
        const data = this.lastShoppingData;
        const { summary, platforms, missing_ingredients: missingItems, cost_summary: costSummary } = data;
        const preferred = platforms.find((p) => p.id === this.preferredPlatform) || platforms[0];
        const visibleItems = this.getActiveDisplayItems();
        const selectedMissing = this.getSelectedMissingItems();

        this.containerEl.innerHTML = `
            <div class="ds-section-header">
                <h3 class="ds-section-title">
                    <i class="fa fa-shopping-cart"></i>
                    Smart Grocery Shopping
                </h3>
                <div class="ds-shopping-stats">
                    <span class="ds-stat-pill total">Total: ${summary.total_ingredients}</span>
                    <span class="ds-stat-pill have">Already Have: ${summary.available_count}</span>
                    <span class="ds-stat-pill missing">Missing: ${summary.missing_count}</span>
                </div>
            </div>

            <p style="color: var(--text-dark); margin-bottom: 0.5rem;">
                Select your preferred grocery delivery platform and open genuine search pages for any missing ingredients.
            </p>

            <!-- 6 Supported Platforms Selector -->
            <div class="ds-platforms-grid" role="group" aria-label="Choose preferred shopping platform">
                ${platforms
                    .map((platform) => {
                        const isSelected = platform.id === preferred.id;
                        const initials = platform.name
                            .split(' ')
                            .map((w) => w[0])
                            .join('')
                            .slice(0, 2)
                            .toUpperCase();
                        return `
                            <button
                                type="button"
                                class="ds-platform-card ${isSelected ? 'selected' : ''}"
                                data-platform-select="${escapeHtml(platform.id)}"
                                title="Set ${escapeHtml(platform.name)} as preferred platform"
                            >
                                <span class="ds-platform-dot" style="background:${escapeHtml(platform.brand_color)};">
                                    ${escapeHtml(initials)}
                                </span>
                                <span class="ds-platform-name">${escapeHtml(platform.name)}</span>
                                <span class="ds-platform-tag">${escapeHtml(platform.tagline)}</span>
                            </button>
                        `;
                    })
                    .join('')}
            </div>

            <!-- Shopping Toolbar -->
            <div class="ds-shopping-toolbar">
                <div class="ds-toolbar-left">
                    <label class="ds-check-label">
                        <input type="checkbox" id="ds-toggle-only-missing" class="ds-checkbox" ${this.showOnlyMissing ? 'checked' : ''}>
                        Show only missing ingredients (${summary.missing_count})
                    </label>
                    <button type="button" class="ds-btn-secondary" id="ds-select-all-missing">
                        <i class="fa fa-check-square-o"></i> Select All Missing
                    </button>
                    <button type="button" class="ds-btn-secondary" id="ds-deselect-all-missing">
                        <i class="fa fa-square-o"></i> Deselect All
                    </button>
                </div>
                <div class="ds-toolbar-right">
                    <button type="button" class="ds-btn-secondary" id="ds-copy-missing-btn">
                        <i class="fa fa-clipboard"></i> Copy Missing List
                    </button>
                    <button type="button" class="ds-btn-secondary" id="ds-copy-all-btn">
                        <i class="fa fa-list-alt"></i> Copy Complete List
                    </button>
                    <button type="button" class="ds-btn-primary-shop" id="ds-shop-selected-preferred">
                        <i class="fa fa-external-link"></i> Shop Selected on ${escapeHtml(preferred.name)} (${selectedMissing.length})
                    </button>
                </div>
            </div>

            <!-- Missing / Visible Ingredient Cards -->
            ${
                visibleItems.length === 0
                    ? `<div class="ds-status-banner info">
                        <i class="fa fa-check-circle"></i>
                        <div>
                            <strong>You already have every ingredient!</strong> Uncheck items in the ingredients table above or uncheck "Show only missing ingredients" to view the full list.
                        </div>
                       </div>`
                    : `<div class="ds-missing-grid">
                        ${visibleItems
                            .map((item) => {
                                const lowerName = item.name.toLowerCase();
                                const isSelected = this.selectedForShopping.has(lowerName);
                                const buyUrl = item.platform_links?.[preferred.id]?.url || preferred.homepage_url;
                                const fallbackEmoji = getIngredientEmoji(item.category);

                                return `
                                    <div class="ds-shop-item-card ${item.is_available ? 'is-available' : ''}">
                                        <div class="ds-shop-item-top">
                                            <div class="ds-shop-item-info">
                                                <div class="ds-ing-thumb-wrap">
                                                    <img
                                                        src="${escapeHtml(item.image_url)}"
                                                        alt="${escapeHtml(item.name)}"
                                                        class="ds-ing-thumb"
                                                        loading="lazy"
                                                        onerror="this.style.display='none'; this.nextElementSibling.style.display='inline';"
                                                    >
                                                    <span class="ds-ing-fallback-icon" style="display:none;">${fallbackEmoji}</span>
                                                </div>
                                                <div>
                                                    <div class="ds-ing-name">${escapeHtml(item.name)}</div>
                                                    <span class="ds-qty-pill">${escapeHtml(item.quantity_label)}</span>
                                                </div>
                                            </div>
                                            ${
                                                item.is_available
                                                    ? `<span class="ds-badge veg">Have it</span>`
                                                    : `<label class="ds-check-label" title="Include in multi-select shopping">
                                                        <input
                                                            type="checkbox"
                                                            class="ds-checkbox ds-shop-select-cb"
                                                            data-ingredient-name="${escapeHtml(item.name)}"
                                                            ${isSelected ? 'checked' : ''}
                                                        >
                                                       </label>`
                                            }
                                        </div>

                                        <div class="ds-shop-item-actions">
                                            <a
                                                href="${escapeHtml(buyUrl)}"
                                                target="_blank"
                                                rel="noopener noreferrer"
                                                class="ds-buy-now-btn"
                                            >
                                                <i class="fa fa-shopping-bag"></i> Buy Now on ${escapeHtml(preferred.name)}
                                            </a>
                                        </div>

                                        <div class="ds-platform-mini-links">
                                            ${platforms
                                                .map((p) => {
                                                    const url = item.platform_links?.[p.id]?.url || p.homepage_url;
                                                    return `<a href="${escapeHtml(url)}" target="_blank" rel="noopener noreferrer" class="ds-mini-platform-link" title="Search ${escapeHtml(item.name)} on ${escapeHtml(p.name)}">${escapeHtml(p.name)}</a>`;
                                                })
                                                .join('')}
                                        </div>
                                    </div>
                                `;
                            })
                            .join('')}
                       </div>`
            }

            <!-- Shop All Ingredients + Combined Shopping Checklist -->
            <div class="ds-shop-all-box">
                <div class="ds-subpanel">
                    <h4><i class="fa fa-rocket"></i> Shop All Missing Ingredients</h4>
                    <p style="font-size:0.9rem; color: var(--text-light);">
                        Choose any platform below to open search tabs for your <strong>${selectedMissing.length}</strong> selected missing ingredient(s), or click individual item pills directly.
                    </p>
                    <div class="ds-shop-all-platform-buttons">
                        ${platforms
                            .map(
                                (p) => `
                                    <button
                                        type="button"
                                        class="ds-shop-all-btn"
                                        data-shop-all-platform="${escapeHtml(p.id)}"
                                    >
                                        <span>${escapeHtml(p.name)}</span>
                                        <i class="fa fa-external-link"></i>
                                    </button>
                                `
                            )
                            .join('')}
                    </div>

                    ${
                        selectedMissing.length > 0
                            ? `<div class="ds-batch-queue" aria-label="Direct ingredient search queue">
                                ${selectedMissing
                                    .map((item) => {
                                        const url = item.platform_links?.[preferred.id]?.url || preferred.homepage_url;
                                        const opened = this.openedQueueUrls.has(url);
                                        return `
                                            <a
                                                href="${escapeHtml(url)}"
                                                target="_blank"
                                                rel="noopener noreferrer"
                                                class="ds-queue-pill ${opened ? 'opened' : ''}"
                                                data-queue-url="${escapeHtml(url)}"
                                            >
                                                ${opened ? '✓ ' : ''}${escapeHtml(item.name)}
                                            </a>
                                        `;
                                    })
                                    .join('')}
                               </div>`
                            : ''
                    }
                </div>

                <div class="ds-subpanel">
                    <h4><i class="fa fa-check-square"></i> Combined Shopping Checklist</h4>
                    <div class="ds-checklist-preview" id="ds-checklist-preview">
                        ${
                            missingItems.length === 0
                                ? '<span>All ingredients are already marked available!</span>'
                                : missingItems
                                      .map(
                                          (item) =>
                                              `<div>☐ <strong>${escapeHtml(item.name)}</strong> — ${escapeHtml(item.quantity_label)}</div>`
                                      )
                                      .join('')
                        }
                    </div>
                    <button type="button" class="ds-btn-secondary" id="ds-copy-checklist-panel-btn" style="width:100%; justify-content:center;">
                        <i class="fa fa-copy"></i> Copy Shopping Checklist
                    </button>

                    <div class="ds-cost-notice">
                        ${
                            costSummary.has_price_data
                                ? `<strong>Estimated Total (${escapeHtml(costSummary.currency)}):</strong> ₹${escapeHtml(costSummary.estimated_total)} across ${costSummary.priced_items_count} priced item(s).<br>`
                                : `<strong>Transparent Pricing:</strong> ${escapeHtml(costSummary.note)}`
                        }
                    </div>
                </div>
            </div>
        `;

        this.bindEvents();
    }

    bindEvents() {
        this.containerEl.querySelectorAll('[data-platform-select]').forEach((btn) => {
            btn.addEventListener('click', () => {
                const platformId = btn.getAttribute('data-platform-select');
                this.setPreferredPlatform(platformId);
                this.render();
                showDsToast(`Preferred platform set to ${btn.querySelector('.ds-platform-name')?.textContent || platformId}`);
            });
        });

        const toggleMissingEl = this.containerEl.querySelector('#ds-toggle-only-missing');
        if (toggleMissingEl) {
            toggleMissingEl.addEventListener('change', (e) => {
                this.showOnlyMissing = e.target.checked;
                this.render();
            });
        }

        this.containerEl.querySelectorAll('.ds-shop-select-cb').forEach((cb) => {
            cb.addEventListener('change', (e) => {
                const name = e.target.getAttribute('data-ingredient-name').toLowerCase();
                if (e.target.checked) {
                    this.selectedForShopping.add(name);
                } else {
                    this.selectedForShopping.delete(name);
                }
                const countBtn = this.containerEl.querySelector('#ds-shop-selected-preferred');
                if (countBtn) {
                    const preferred = this.lastShoppingData.platforms.find((p) => p.id === this.preferredPlatform);
                    countBtn.innerHTML = `<i class="fa fa-external-link"></i> Shop Selected on ${escapeHtml(preferred?.name || 'Blinkit')} (${this.getSelectedMissingItems().length})`;
                }
            });
        });

        const selectAllBtn = this.containerEl.querySelector('#ds-select-all-missing');
        if (selectAllBtn) {
            selectAllBtn.addEventListener('click', () => {
                this.lastShoppingData.missing_ingredients.forEach((item) =>
                    this.selectedForShopping.add(item.name.toLowerCase())
                );
                this.render();
            });
        }

        const deselectAllBtn = this.containerEl.querySelector('#ds-deselect-all-missing');
        if (deselectAllBtn) {
            deselectAllBtn.addEventListener('click', () => {
                this.selectedForShopping.clear();
                this.render();
            });
        }

        const copyMissingBtn = this.containerEl.querySelector('#ds-copy-missing-btn');
        if (copyMissingBtn) {
            copyMissingBtn.addEventListener('click', () => this.copyChecklist(false));
        }

        const copyChecklistBtn = this.containerEl.querySelector('#ds-copy-checklist-panel-btn');
        if (copyChecklistBtn) {
            copyChecklistBtn.addEventListener('click', () => this.copyChecklist(false));
        }

        const copyAllBtn = this.containerEl.querySelector('#ds-copy-all-btn');
        if (copyAllBtn) {
            copyAllBtn.addEventListener('click', () => this.copyChecklist(true));
        }

        const shopPreferredBtn = this.containerEl.querySelector('#ds-shop-selected-preferred');
        if (shopPreferredBtn) {
            shopPreferredBtn.addEventListener('click', () => this.openSelectedOnPlatform(this.preferredPlatform));
        }

        this.containerEl.querySelectorAll('[data-shop-all-platform]').forEach((btn) => {
            btn.addEventListener('click', () => {
                const platformId = btn.getAttribute('data-shop-all-platform');
                this.openSelectedOnPlatform(platformId);
            });
        });

        this.containerEl.querySelectorAll('[data-queue-url]').forEach((pill) => {
            pill.addEventListener('click', () => {
                const url = pill.getAttribute('data-queue-url');
                this.openedQueueUrls.add(url);
                pill.classList.add('opened');
            });
        });
    }

    async copyChecklist(includeAll = false) {
        const text = this.buildCopyText(includeAll);
        try {
            await navigator.clipboard.writeText(text);
            showDsToast(includeAll ? 'Complete ingredient list copied!' : 'Missing shopping list copied!');
        } catch {
            // Clipboard API fallback
            const area = document.createElement('textarea');
            area.value = text;
            document.body.appendChild(area);
            area.select();
            document.execCommand('copy');
            area.remove();
            showDsToast('Shopping list copied to clipboard!');
        }
    }
}
