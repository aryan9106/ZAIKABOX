// ================= Dish Search & AI Recipe Generator Module =================
import {
    SmartShoppingManager,
    apiFetch,
    escapeHtml,
    getIngredientEmoji,
    showDsToast,
} from './smart-shopping.js';

const POPULAR_DISHES = [
    { name: 'Paneer Butter Masala', emoji: '🧈' },
    { name: 'Pizza', emoji: '🍕' },
    { name: 'Veg Biryani', emoji: '🍚' },
    { name: 'Masala Dosa', emoji: '🥞' },
    { name: 'Pav Bhaji', emoji: '🍞' },
    { name: 'Butter Chicken', emoji: '🍗' },
    { name: 'Manchurian', emoji: '🥢' },
];

const SERVING_OPTIONS = [1, 2, 3, 4, 5, 6, 8, 10, 12];

document.addEventListener('DOMContentLoaded', () => {
    // Clear any previously persisted workspace state so page refreshes always return to home
    sessionStorage.removeItem('zaikabox_ds_workspace_open');
    sessionStorage.removeItem('zaikabox_ds_last_recipe_id');
    const navBtn = document.getElementById('find-dish-nav-btn');
    const workspace = document.getElementById('dish-search-workspace');
    if (!navBtn || !workspace) return;

    const closeBtn = document.getElementById('ds-close-workspace-btn');
    const searchForm = document.getElementById('ds-search-form');
    const dishInput = document.getElementById('ds-dish-input');
    const servingsSelect = document.getElementById('ds-servings-select');
    const generateBtn = document.getElementById('ds-generate-btn');
    const dietButtons = document.querySelectorAll('.ds-diet-btn');
    const popularChipsContainer = document.getElementById('ds-popular-chips');
    const recentChipsRow = document.getElementById('ds-recent-row');
    const recentChipsContainer = document.getElementById('ds-recent-chips');
    const clearHistoryBtn = document.getElementById('ds-clear-history-btn');
    const favoritesRow = document.getElementById('ds-favorites-row');
    const favoritesChipsContainer = document.getElementById('ds-favorites-chips');

    const statusBanner = document.getElementById('ds-status-banner');
    const loadingPanel = document.getElementById('ds-loading-panel');
    const loadingText = document.getElementById('ds-loading-text');
    const resultShell = document.getElementById('ds-result-shell');

    const overviewCard = document.getElementById('ds-overview-card');
    const ingredientsCard = document.getElementById('ds-ingredients-card');
    const instructionsCard = document.getElementById('ds-instructions-card');
    const nutritionCard = document.getElementById('ds-nutrition-card');
    const shoppingCard = document.getElementById('ds-shopping-card');

    const shoppingManager = new SmartShoppingManager(shoppingCard);

    const state = {
        dietaryPreference: 'all',
        currentRecipe: null,
        currentServings: 2,
        scaledIngredients: [],
        availableIngredients: new Set(),
        favorites: [],
        loadingTimer: null,
    };

    // --- Workspace Open / Close ---
    const openWorkspace = () => {
        workspace.classList.remove('hidden');
        navBtn.classList.add('active');
        workspace.scrollIntoView({ behavior: 'smooth', block: 'start' });
        setTimeout(() => dishInput?.focus(), 200);
        loadHistoryAndFavorites();
    };

    const closeWorkspace = () => {
        workspace.classList.add('hidden');
        navBtn.classList.remove('active');
    };

    navBtn.addEventListener('click', () => {
        if (workspace.classList.contains('hidden')) {
            openWorkspace();
        } else {
            workspace.scrollIntoView({ behavior: 'smooth', block: 'start' });
            dishInput?.focus();
        }
    });

    if (closeBtn) {
        closeBtn.addEventListener('click', closeWorkspace);
    }

    // Footer Quick Link support if present
    const footerDishLink = document.getElementById('footer-find-dish-link');
    if (footerDishLink) {
        footerDishLink.addEventListener('click', (e) => {
            e.preventDefault();
            openWorkspace();
        });
    }

    // --- Dietary Filter Pills ---
    dietButtons.forEach((btn) => {
        btn.addEventListener('click', () => {
            dietButtons.forEach((b) => b.classList.remove('active'));
            btn.classList.add('active');
            state.dietaryPreference = btn.getAttribute('data-diet') || 'all';
        });
    });

    // --- Render Popular Dish Suggestions ---
    if (popularChipsContainer) {
        popularChipsContainer.innerHTML = POPULAR_DISHES.map(
            (dish) => `
                <button type="button" class="ds-chip" data-popular-dish="${escapeHtml(dish.name)}">
                    ${dish.emoji} ${escapeHtml(dish.name)}
                </button>
            `
        ).join('');

        popularChipsContainer.querySelectorAll('[data-popular-dish]').forEach((chip) => {
            chip.addEventListener('click', () => {
                const name = chip.getAttribute('data-popular-dish');
                dishInput.value = name;
                triggerRecipeGeneration(name);
            });
        });
    }

    // --- Status & Loading Helpers ---
    const showStatus = (message, type = 'error') => {
        statusBanner.className = `ds-status-banner ${type}`;
        statusBanner.innerHTML = `
            <i class="fa fa-${type === 'error' ? 'exclamation-triangle' : 'info-circle'}"></i>
            <div>${escapeHtml(message)}</div>
        `;
        statusBanner.classList.remove('hidden');
    };

    const hideStatus = () => {
        statusBanner.classList.add('hidden');
        statusBanner.innerHTML = '';
    };

    const setLoading = (isLoading) => {
        if (isLoading) {
            hideStatus();
            resultShell.classList.add('hidden');
            loadingPanel.classList.remove('hidden');
            generateBtn.disabled = true;

            const messages = [
                'Consulting ZaikaBox Gemini AI Chef...',
                'Structuring exact ingredient quantities & nutrition...',
                'Matching ingredient photos & smart grocery links...',
            ];
            let idx = 0;
            loadingText.textContent = messages[0];
            clearInterval(state.loadingTimer);
            state.loadingTimer = setInterval(() => {
                idx = (idx + 1) % messages.length;
                loadingText.textContent = messages[idx];
            }, 1600);
        } else {
            clearInterval(state.loadingTimer);
            loadingPanel.classList.add('hidden');
            generateBtn.disabled = false;
        }
    };

    // --- Recent Searches & Saved Favorites ---
    async function loadHistoryAndFavorites() {
        try {
            const [historyRes, favRes] = await Promise.all([
                apiFetch('/api/history?limit=8'),
                apiFetch('/api/favorites?limit=12'),
            ]);
            renderRecentSearches(historyRes.history || []);
            state.favorites = favRes.favorites || [];
            renderFavoritesStrip();
        } catch {
            // Non-blocking if backend is offline before user runs Flask
        }
    }

    function renderRecentSearches(history) {
        if (!recentChipsRow || !recentChipsContainer) return;
        if (!history.length) {
            recentChipsRow.classList.add('hidden');
            return;
        }
        recentChipsRow.classList.remove('hidden');
        recentChipsContainer.innerHTML = history
            .map(
                (entry) => `
                    <button
                        type="button"
                        class="ds-chip recent"
                        data-history-query="${escapeHtml(entry.query)}"
                        data-history-recipe-id="${entry.recipe_id || ''}"
                        data-history-servings="${entry.servings || 2}"
                    >
                        <i class="fa fa-history"></i> ${escapeHtml(entry.query)} (${entry.servings} srv)
                    </button>
                `
            )
            .join('');

        recentChipsContainer.querySelectorAll('[data-history-query]').forEach((chip) => {
            chip.addEventListener('click', async () => {
                const recipeId = chip.getAttribute('data-history-recipe-id');
                const query = chip.getAttribute('data-history-query');
                const srv = parseInt(chip.getAttribute('data-history-servings') || '2', 10);
                dishInput.value = query;
                servingsSelect.value = String(srv);

                if (recipeId) {
                    try {
                        setLoading(true);
                        const res = await apiFetch(`/api/recipes/${recipeId}`);
                        if (res.recipe) {
                            await renderGeneratedRecipe(res.recipe);
                            setLoading(false);
                            return;
                        }
                    } catch {
                        // Fall back to fresh generation if stored recipe was removed
                    }
                }
                triggerRecipeGeneration(query);
            });
        });
    }

    function renderFavoritesStrip() {
        if (!favoritesRow || !favoritesChipsContainer) return;
        if (!state.favorites.length) {
            favoritesRow.classList.add('hidden');
            return;
        }
        favoritesRow.classList.remove('hidden');
        favoritesChipsContainer.innerHTML = state.favorites
            .map(
                (fav) => `
                    <button type="button" class="ds-chip favorite" data-fav-id="${fav.id}">
                        ❤️ ${escapeHtml(fav.dish_name)}
                    </button>
                `
            )
            .join('');

        favoritesChipsContainer.querySelectorAll('[data-fav-id]').forEach((chip) => {
            chip.addEventListener('click', async () => {
                const favId = Number(chip.getAttribute('data-fav-id'));
                const found = state.favorites.find((f) => f.id === favId);
                if (found?.recipe) {
                    dishInput.value = found.dish_name;
                    await renderGeneratedRecipe(found.recipe);
                }
            });
        });
    }

    if (clearHistoryBtn) {
        clearHistoryBtn.addEventListener('click', async () => {
            try {
                await apiFetch('/api/history', { method: 'DELETE' });
                renderRecentSearches([]);
                showDsToast('Recent searches cleared.');
            } catch (err) {
                showDsToast(err.message);
            }
        });
    }

    // --- Recipe Generation ---
    async function triggerRecipeGeneration(rawDishName) {
        const dishName = (rawDishName ?? dishInput.value).trim();
        if (dishName.length < 2) {
            showStatus('Please enter a dish name (at least 2 characters), e.g., Paneer Butter Masala.');
            dishInput.focus();
            return;
        }

        const requestedServings = parseInt(servingsSelect.value || '2', 10);
        setLoading(true);

        try {
            const response = await apiFetch('/api/recipes/generate', {
                method: 'POST',
                body: JSON.stringify({
                    dish_name: dishName,
                    servings: requestedServings,
                    dietary_preference: state.dietaryPreference,
                }),
            });

            await renderGeneratedRecipe(response.recipe);
            loadHistoryAndFavorites();
        } catch (err) {
            showStatus(
                err.message ||
                    'Could not generate recipe. Please make sure the Python backend is running and GEMINI_API_KEY is configured.'
            );
        } finally {
            setLoading(false);
        }
    }

    searchForm.addEventListener('submit', (e) => {
        e.preventDefault();
        triggerRecipeGeneration(dishInput.value);
    });

    // --- Render Full Recipe Result (Sections A-E) ---
    async function renderGeneratedRecipe(recipe) {
        state.currentRecipe = recipe;
        state.currentServings = Number(recipe.servings || 2);
        state.availableIngredients = new Set();
        shoppingManager.selectedForShopping = new Set();
        shoppingManager.openedQueueUrls = new Set();

        state.scaledIngredients = (recipe.ingredients || []).map((ing) => ({
            ...ing,
            display_quantity: formatLocalQuantity(ing.quantity),
        }));

        renderOverviewSection();
        renderIngredientsSection();
        renderInstructionsSection();
        renderNutritionSection();

        resultShell.classList.remove('hidden');
        await shoppingManager.refresh(state.scaledIngredients, state.availableIngredients);
        resultShell.scrollIntoView({ behavior: 'smooth', block: 'start' });
    }

    function formatLocalQuantity(value) {
        if (value === null || value === undefined || value === '') return 'To taste';
        const rounded = Math.round(Number(value) * 100) / 100;
        if (Number.isNaN(rounded)) return 'To taste';
        return Number.isInteger(rounded) ? String(rounded) : String(rounded);
    }

    function isRecipeFavorited() {
        if (!state.currentRecipe) return null;
        return state.favorites.find(
            (fav) =>
                (state.currentRecipe.id && fav.recipe_id === state.currentRecipe.id) ||
                fav.dish_name.toLowerCase() === state.currentRecipe.dish_name.toLowerCase()
        );
    }

    // A. Recipe Overview
    function renderOverviewSection() {
        const recipe = state.currentRecipe;
        if (!recipe) return;

        const isVeg = (recipe.dietary_type || '').toLowerCase() === 'vegetarian';
        const existingFav = isRecipeFavorited();
        const youtubeHref =
            recipe.youtube_url ||
            `https://www.youtube.com/results?search_query=${encodeURIComponent(`${recipe.dish_name} recipe`)}`;

        overviewCard.innerHTML = `
            <div class="ds-overview-grid">
                <div class="ds-dish-photo-wrap">
                    <img
                        src="${escapeHtml(recipe.dish_image_url || '')}"
                        alt="${escapeHtml(recipe.dish_name)}"
                        class="ds-dish-photo"
                        onerror="this.onerror=null; this.src='data:image/svg+xml;utf8,<svg xmlns=%22http://www.w3.org/2000/svg%22 viewBox=%220 0 800 500%22><rect width=%22800%22 height=%22500%22 fill=%22%23f97316%22/><text x=%22400%22 y=%22275%22 text-anchor=%22middle%22 font-size=%2296%22>🍽️</text></svg>';"
                    >
                </div>

                <div>
                    <div class="ds-badges-row">
                        <span class="ds-badge ${isVeg ? 'veg' : 'non-veg'}">
                            ${isVeg ? '🟢 Vegetarian' : '🔴 Non-Vegetarian'}
                        </span>
                        <span class="ds-badge cuisine">
                            <i class="fa fa-globe"></i> ${escapeHtml(recipe.cuisine || 'Global')}
                        </span>
                        <span class="ds-badge difficulty">
                            <i class="fa fa-signal"></i> ${escapeHtml(recipe.difficulty)}
                        </span>
                    </div>

                    <div class="ds-dish-title-row">
                        <h2 class="ds-dish-title">${escapeHtml(recipe.dish_name)}</h2>
                        <div class="ds-overview-actions">
                            <a
                                href="${escapeHtml(youtubeHref)}"
                                target="_blank"
                                rel="noopener noreferrer"
                                id="ds-youtube-video-btn"
                                class="ds-youtube-btn"
                                title="Watch ${escapeHtml(recipe.dish_name)} recipe video on YouTube"
                            >
                                <i class="fa fa-youtube-play"></i>
                                Watch Recipe Video
                            </a>
                            <button
                                type="button"
                                id="ds-toggle-favorite-btn"
                                class="ds-favorite-btn ${existingFav ? 'saved' : ''}"
                            >
                                <i class="fa fa-heart${existingFav ? '' : '-o'}"></i>
                                ${existingFav ? 'Saved to Favorites' : 'Save Recipe'}
                            </button>
                        </div>
                    </div>

                    <p class="ds-dish-desc">${escapeHtml(recipe.description)}</p>

                    <div class="ds-meta-cards">
                        <div class="ds-meta-card">
                            <i class="fa fa-cutlery"></i>
                            <span class="ds-meta-label">Prep Time</span>
                            <span class="ds-meta-value">${escapeHtml(recipe.prep_time)}</span>
                        </div>
                        <div class="ds-meta-card">
                            <i class="fa fa-clock-o"></i>
                            <span class="ds-meta-label">Cook Time</span>
                            <span class="ds-meta-value">${escapeHtml(recipe.cook_time)}</span>
                        </div>
                        <div class="ds-meta-card">
                            <i class="fa fa-signal"></i>
                            <span class="ds-meta-label">Difficulty</span>
                            <span class="ds-meta-value">${escapeHtml(recipe.difficulty)}</span>
                        </div>
                        <div class="ds-meta-card">
                            <i class="fa fa-users"></i>
                            <span class="ds-meta-label">Servings</span>
                            <span class="ds-meta-value" id="ds-overview-servings">${state.currentServings}</span>
                        </div>
                    </div>
                </div>
            </div>
        `;

        const favBtn = document.getElementById('ds-toggle-favorite-btn');
        if (favBtn) {
            favBtn.addEventListener('click', async () => {
                const currentFav = isRecipeFavorited();
                try {
                    if (currentFav) {
                        await apiFetch(`/api/favorites/${currentFav.id}`, { method: 'DELETE' });
                        showDsToast('Removed from saved favorites.');
                    } else {
                        await apiFetch('/api/favorites', {
                            method: 'POST',
                            body: JSON.stringify({ recipe: state.currentRecipe }),
                        });
                        showDsToast('Recipe saved to favorites!');
                    }
                    const favRes = await apiFetch('/api/favorites?limit=12');
                    state.favorites = favRes.favorites || [];
                    renderFavoritesStrip();
                    renderOverviewSection();
                } catch (err) {
                    showDsToast(err.message);
                }
            });
        }
    }

    // B. Required Ingredients + Serving Size Calculator
    async function scaleToServings(targetServings) {
        const clamped = Math.max(1, Math.min(50, Number(targetServings) || 1));
        if (!state.currentRecipe) return;

        try {
            const res = await apiFetch('/api/recipes/scale', {
                method: 'POST',
                body: JSON.stringify({
                    ingredients: state.currentRecipe.ingredients,
                    base_servings: Number(state.currentRecipe.base_servings || state.currentRecipe.servings || 2),
                    target_servings: clamped,
                }),
            });
            state.currentServings = res.target_servings;
            state.scaledIngredients = res.ingredients;
            const overviewServingsEl = document.getElementById('ds-overview-servings');
            if (overviewServingsEl) overviewServingsEl.textContent = String(state.currentServings);
            renderIngredientsSection();
            await shoppingManager.refresh(state.scaledIngredients, state.availableIngredients);
        } catch (err) {
            showDsToast(err.message);
        }
    }

    function renderIngredientsSection() {
        const ingredients = state.scaledIngredients || [];
        const optionsHtml = SERVING_OPTIONS.includes(state.currentServings)
            ? SERVING_OPTIONS
            : [...SERVING_OPTIONS, state.currentServings].sort((a, b) => a - b);

        ingredientsCard.innerHTML = `
            <div class="ds-section-header">
                <h3 class="ds-section-title">
                    <i class="fa fa-balance-scale"></i>
                    Required Ingredients & Serving Calculator
                </h3>

                <div class="ds-serving-scaler" aria-label="Dynamic serving size calculator">
                    <button type="button" class="ds-stepper-btn" id="ds-scale-down" title="Decrease servings">-</button>
                    <select id="ds-inline-servings-select" class="ds-serving-select-inline" aria-label="Select servings">
                        ${optionsHtml
                            .map(
                                (num) =>
                                    `<option value="${num}" ${num === state.currentServings ? 'selected' : ''}>${num} ${num === 1 ? 'Serving' : 'Servings'}</option>`
                            )
                            .join('')}
                    </select>
                    <button type="button" class="ds-stepper-btn" id="ds-scale-up" title="Increase servings">+</button>
                </div>
            </div>

            <div class="ds-ingredients-table-wrap">
                <table class="ds-ingredients-table">
                    <thead>
                        <tr>
                            <th>Ingredient</th>
                            <th>Required Quantity</th>
                            <th>Unit</th>
                            <th>Already Available</th>
                        </tr>
                    </thead>
                    <tbody>
                        ${ingredients
                            .map((ing) => {
                                const lowerName = ing.name.toLowerCase();
                                const isAvailable = state.availableIngredients.has(lowerName);
                                const emoji = getIngredientEmoji(ing.category);
                                return `
                                    <tr class="ds-ingredient-row ${isAvailable ? 'is-available' : ''}">
                                        <td>
                                            <div class="ds-ing-name-cell">
                                                <div class="ds-ing-thumb-wrap">
                                                    <img
                                                        src="${escapeHtml(ing.image_url || '')}"
                                                        alt="${escapeHtml(ing.name)}"
                                                        class="ds-ing-thumb"
                                                        loading="lazy"
                                                        onerror="this.style.display='none'; this.nextElementSibling.style.display='inline';"
                                                    >
                                                    <span class="ds-ing-fallback-icon" style="display:none;">${emoji}</span>
                                                </div>
                                                <div>
                                                    <span class="ds-ing-name">${escapeHtml(ing.name)}</span>
                                                    ${ing.notes ? `<span class="ds-ing-notes">${escapeHtml(ing.notes)}</span>` : ''}
                                                </div>
                                            </div>
                                        </td>
                                        <td><span class="ds-qty-pill">${escapeHtml(ing.display_quantity || 'To taste')}</span></td>
                                        <td>${escapeHtml(ing.unit || '-')}</td>
                                        <td>
                                            <label class="ds-check-label">
                                                <input
                                                    type="checkbox"
                                                    class="ds-checkbox ds-have-ingredient-cb"
                                                    data-have-name="${escapeHtml(ing.name)}"
                                                    ${isAvailable ? 'checked' : ''}
                                                >
                                                <span>${isAvailable ? 'Available' : 'Need to buy'}</span>
                                            </label>
                                        </td>
                                    </tr>
                                `;
                            })
                            .join('')}
                    </tbody>
                </table>
            </div>
        `;

        const downBtn = document.getElementById('ds-scale-down');
        const upBtn = document.getElementById('ds-scale-up');
        const inlineSelect = document.getElementById('ds-inline-servings-select');

        downBtn?.addEventListener('click', () => {
            if (state.currentServings > 1) scaleToServings(state.currentServings - 1);
        });
        upBtn?.addEventListener('click', () => {
            if (state.currentServings < 50) scaleToServings(state.currentServings + 1);
        });
        inlineSelect?.addEventListener('change', (e) => {
            scaleToServings(parseInt(e.target.value, 10));
        });

        ingredientsCard.querySelectorAll('.ds-have-ingredient-cb').forEach((cb) => {
            cb.addEventListener('change', async (e) => {
                const ingName = e.target.getAttribute('data-have-name').toLowerCase();
                if (e.target.checked) {
                    state.availableIngredients.add(ingName);
                } else {
                    state.availableIngredients.delete(ingName);
                }
                renderIngredientsSection();
                await shoppingManager.refresh(state.scaledIngredients, state.availableIngredients);
            });
        });
    }

    // C. Cooking Instructions & Tips
    function renderInstructionsSection() {
        const recipe = state.currentRecipe;
        const steps = recipe.instructions || [];
        const tips = recipe.cooking_tips || [];

        instructionsCard.innerHTML = `
            <div class="ds-section-header">
                <h3 class="ds-section-title">
                    <i class="fa fa-list-ol"></i>
                    Step-by-Step Cooking Instructions
                </h3>
                <span style="font-size:0.85rem; color: var(--text-light);">Click any step to mark done</span>
            </div>

            <ol class="ds-steps-list">
                ${steps
                    .map(
                        (step, idx) => `
                            <li class="ds-step-item" data-step-toggle>
                                <span class="ds-step-num">${idx + 1}</span>
                                <span>${escapeHtml(step)}</span>
                            </li>
                        `
                    )
                    .join('')}
            </ol>

            ${
                tips.length > 0
                    ? `<div class="ds-tips-box">
                        <h4><i class="fa fa-lightbulb-o"></i> Chef's Cooking Tips</h4>
                        <ul>
                            ${tips.map((tip) => `<li>${escapeHtml(tip)}</li>`).join('')}
                        </ul>
                       </div>`
                    : ''
            }
        `;

        instructionsCard.querySelectorAll('[data-step-toggle]').forEach((item) => {
            item.addEventListener('click', () => {
                item.classList.toggle('done');
            });
        });
    }

    // E. Nutrition Information
    function renderNutritionSection() {
        const nutrition = state.currentRecipe?.nutrition || {};
        nutritionCard.innerHTML = `
            <div class="ds-section-header">
                <h3 class="ds-section-title">
                    <i class="fa fa-heartbeat"></i>
                    Nutrition Information
                </h3>
            </div>

            <div class="ds-nutrition-grid">
                <div class="ds-macro-card">
                    <span class="ds-macro-value">${escapeHtml(nutrition.calories || 'N/A')}</span>
                    <span class="ds-macro-label">Estimated Calories</span>
                </div>
                <div class="ds-macro-card">
                    <span class="ds-macro-value">${escapeHtml(nutrition.protein || 'N/A')}</span>
                    <span class="ds-macro-label">Protein</span>
                </div>
                <div class="ds-macro-card">
                    <span class="ds-macro-value">${escapeHtml(nutrition.carbohydrates || 'N/A')}</span>
                    <span class="ds-macro-label">Carbohydrates</span>
                </div>
                <div class="ds-macro-card">
                    <span class="ds-macro-value">${escapeHtml(nutrition.fat || 'N/A')}</span>
                    <span class="ds-macro-label">Fat</span>
                </div>
            </div>
            ${
                nutrition.fiber && nutrition.fiber !== 'N/A'
                    ? `<div class="ds-macro-card" style="margin-top:0.85rem;">
                        <span class="ds-macro-value">${escapeHtml(nutrition.fiber)}</span>
                        <span class="ds-macro-label">Dietary Fiber</span>
                       </div>`
                    : ''
            }
            <p class="ds-nutrition-note">
                Estimated values are per serving and may vary based on ingredient brands and portion sizes.
            </p>
        `;
    }
});
