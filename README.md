<div align="center">

# 🍴 ZaikaBox — AI-Powered Recipe Discovery & Smart Grocery Platform

**Discover recipes by ingredients or generate complete, serving-scaled recipes for any dish with Gemini AI — paired with one-click grocery shopping across 6 Indian quick-commerce platforms.**

[![Python](https://img.shields.io/badge/Python-3.11%2B-3776AB?logo=python&logoColor=white)](https://www.python.org/)
[![Flask](https://img.shields.io/badge/Flask-3.1%2B-000000?logo=flask&logoColor=white)](https://flask.palletsprojects.com/)
[![Gemini AI](https://img.shields.io/badge/Google_GenAI-gemini--3.5--flash--lite-4285F4?logo=google&logoColor=white)](https://ai.google.dev/)
[![Pydantic](https://img.shields.io/badge/Pydantic-v2-E92063?logo=pydantic&logoColor=white)](https://docs.pydantic.dev/)
[![License: MIT](https://img.shields.io/badge/License-MIT-10B981.svg)](LICENSE)

</div>

---

## ✨ Key Features

### 🤖 AI-Powered Dish Recipe Generator (*Find Recipe by Dish Name*)
- **Natural Dish Search** — Search any dish (e.g., *Paneer Butter Masala*, *Pizza*, *Veg Biryani*, *Masala Dosa*, *Pav Bhaji*, *Butter Chicken*, *Manchurian*) with dietary filters (**All**, **Vegetarian**, **Non-Vegetarian**) and serving selector (`1`–`10` servings).
- **Structured Gemini AI Output** — Uses the `google-genai` SDK on a secure Python backend (API keys are never exposed to frontend JavaScript) and validates every AI response with **Pydantic** schemas before rendering or saving.
- **Complete Recipe Breakdown**:
  - Dish overview with real food photography lookup (TheMealDB & Wikipedia fallback), prep/cook time, difficulty, cuisine, and dietary badge
  - **Watch Recipe Video** button linking directly to a playable YouTube recipe tutorial
  - Step-by-step interactive cooking instructions and chef tips
  - Estimated nutritional breakdown per serving (calories, protein, carbohydrates, fat, fiber)
- **History & Favorites** — Recent searches and saved favorite AI recipes are stored in **SQLite** for instant reload.

### ⚖️ Dynamic Serving-Size Calculator
- Adjust servings anytime (`-` / `+` steppers or dropdown) via `POST /api/recipes/scale`.
- Ingredient quantities scale proportionally with clean decimal/fraction formatting while preserving unmeasured items (`To taste`).
- Interactive **"Already Available"** checkboxes let you mark pantry items you already own.

### 🛒 Smart Grocery Shopping (6 Platforms)
- Automatically builds a shopping list separating **Available** vs. **Missing** ingredients.
- Centralized URL builder ([backend/utils/shopping_links.py](backend/utils/shopping_links.py)) supporting genuine search links on **6 platforms**:
  1. **Blinkit**
  2. **Flipkart Minutes**
  3. **BigBasket**
  4. **JioMart**
  5. **Zepto**
  6. **Swiggy Instamart**
- **Shopping Workflows**:
  - Toggle *Show only missing ingredients*
  - Multi-select checkboxes + **Select All Missing** / **Deselect All**
  - Individual **Buy Now** buttons and per-item links for all 6 platforms
  - **Shop All Missing Ingredients** batch launcher & clickable link queue
  - **Copy Missing List** / **Copy Complete List** to clipboard
  - Honest pricing notice: no fabricated prices, fake discounts, or simulated stock claims (totals are calculated only when verified price data is supplied).

### 🔍 Classic Recipe Discovery & Pantry Search (Preserved)
- **What's in my Fridge** — Multi-ingredient pantry matcher powered by TheMealDB.
- **Generate Random Recipe** & **Category / Area / Ingredient Filters** — Explore thousands of global dishes with infinite sliders and skeleton loading states.
- **Firebase Authentication & Cloud Bookmarks** — Email/Password & Google Sign-In, user profiles, admin theme panel, and Firestore bookmark sync.

### 🎨 Modern Culinary UI & Animations
- Animated gradient-flow & shimmer action buttons across the top toolbar.
- Warm animated culinary backdrop with floating gradient orbs and subtle food accents (with `prefers-reduced-motion` support).
- Fully responsive layout across desktop, tablet, and mobile viewports.

---

## 🛠️ Tech Stack

| Layer | Technologies |
| :--- | :--- |
| **Frontend** | HTML5, CSS3 (Grid, Flexbox, GPU-accelerated keyframes), Vanilla JavaScript (ES Modules) |
| **Backend** | Python 3.11+, Flask 3.1+, Pydantic v2, Requests |
| **AI Integration** | `google-genai` SDK (`gemini-3.5-flash-lite` default with automatic `404` model fallback) |
| **Databases** | SQLite (`data/zaikabox.db` for AI recipes, search history, favorites) + Cloud Firestore (auth profiles & bookmarks) |
| **External APIs** | Google Gemini API, TheMealDB API, Wikipedia REST Summary API |

---

## 📁 Project Structure

```text
ZAIKABOX-main/
├── app.py                              # Flask entry point (API routes + serves ZAIKABOX/HTML)
├── requirements.txt                    # Python dependencies
├── .env.example                        # Environment variable template
├── backend/
│   ├── config.py                       # .env loader & Gemini configuration
│   ├── database.py                     # SQLite schema & CRUD (recipes, search_history, favorites)
│   ├── routes/
│   │   ├── recipe_routes.py            # /api/recipes/*, /api/history, /api/favorites
│   │   └── shopping_routes.py          # /api/shopping/*
│   ├── services/
│   │   ├── gemini_service.py           # Secure Gemini structured JSON recipe generation
│   │   ├── image_service.py            # Dish image, ingredient thumbnail & YouTube video lookup
│   │   ├── recipe_scaler.py            # Serving-size scaling & quantity formatting
│   │   └── shopping_service.py         # Shopping list builder & checklist formatter
│   ├── utils/
│   │   └── shopping_links.py           # Centralized 6-platform search URL generator
│   └── validators/
│       └── recipe_validator.py         # Pydantic schemas & JSON validation
├── tests/
│   └── test_backend.py                 # Unit & Flask API test suite
└── ZAIKABOX/
    ├── HTML/
    │   ├── index.html                  # Main application page
    │   ├── login.html                  # Firebase authentication page
    │   ├── profile.html                # User profile & bookmarks
    │   ├── CSS/
    │   │   ├── styles.css              # Core application styles
    │   │   ├── dish-shopping.css       # Dish Search, Smart Shopping & animated background styles
    │   │   ├── login-new.css
    │   │   └── profile.css
    │   └── JS/
    │       ├── app.js                  # Discovery sliders, filters, pantry search & recipe modal
    │       ├── dish-search.js          # Dish Search UI, serving calculator, YouTube & favorites
    │       ├── smart-shopping.js       # Smart Grocery Shopping, 6 platforms & checklist copy
    │       ├── auth.js / auth-guard.js / admin-auth.js
    │       ├── bookmarks.js
    │       └── firebase-config.js
    └── images/                         # Project gallery screenshots (photo1.png – photo9.png)
```

---

## 🚀 Getting Started

### 1. Prerequisites
- **Python 3.11+** installed (`python --version`)
- A **Google Gemini API Key** from [Google AI Studio](https://aistudio.google.com/)
- *(Optional)* A Firebase project if customizing authentication/Firestore in `ZAIKABOX/HTML/JS/firebase-config.js`

### 2. Install Dependencies
```bash
git clone https://github.com/Pranay-Suthar/ZAIKABOX.git
cd ZAIKABOX-main
pip install -r requirements.txt
```

### 3. Configure Environment Variables
Copy `.env.example` to `.env` in the project root and set your Gemini API key:

```env
GEMINI_API_KEY=your_actual_gemini_api_key
GEMINI_MODEL=gemini-3.5-flash-lite
FLASK_HOST=127.0.0.1
FLASK_PORT=5000
FLASK_DEBUG=false
```

> **Security Note:** `.env` is listed in `.gitignore`. Never commit `.env` or place `GEMINI_API_KEY` inside frontend JavaScript files.

### 4. Run the Application
```bash
python app.py
```
Open **`http://127.0.0.1:5000/`** in your browser and click **Find Recipe by Dish Name**.

*(If you also preview `ZAIKABOX/HTML/index.html` using VS Code Live Server on port `5500`, keep `python app.py` running in a terminal so API calls to `http://127.0.0.1:5000/api/*` succeed. `.vscode/settings.json` already ignores `data/**` and `*.db` so SQLite writes will not trigger Live Server reloads.)*

---

## 🔌 Backend API Reference

| Method | Endpoint | Description |
| :--- | :--- | :--- |
| `GET` | `/api/health` | Check backend health, SQLite status, and whether `GEMINI_API_KEY` is configured |
| `POST` | `/api/recipes/generate` | Generate & validate a structured recipe via Gemini AI, resolve image/YouTube URL, and save to SQLite |
| `POST` | `/api/recipes/scale` | Scale ingredient quantities from `base_servings` to `target_servings` |
| `GET` | `/api/recipes/<id>` | Fetch a previously generated recipe from SQLite |
| `GET` | `/api/history` | List recent dish searches (`?limit=10`) |
| `DELETE` | `/api/history` | Clear stored dish search history |
| `GET` | `/api/favorites` | List saved favorite AI recipes |
| `POST` | `/api/favorites` | Save a recipe to SQLite favorites |
| `DELETE` | `/api/favorites/<id>` | Remove a recipe from SQLite favorites |
| `GET` | `/api/shopping/platforms` | List all 6 supported grocery platforms and URL templates |
| `POST` | `/api/shopping/generate` | Separate available vs. missing ingredients, build platform links, copy text, and price summary |

---

## 🛍️ Supported Grocery Platforms

| Platform | Search URL Pattern |
| :--- | :--- |
| **Blinkit** | `https://blinkit.com/s/?q={query}` |
| **Flipkart Minutes** | `https://www.flipkart.com/search?q={query}&marketplace=HYPERLOCAL` |
| **BigBasket** | `https://www.bigbasket.com/ps/?q={query}` |
| **JioMart** | `https://www.jiomart.com/search?q={query}` |
| **Zepto** | `https://www.zepto.com/search?query={query}` |
| **Swiggy Instamart** | `https://www.swiggy.com/instamart/search?custom_back=true&query={query}` |

---

## 🧪 Running Tests

Run the automated backend unit and API test suite:

```bash
python -m unittest discover -s tests -v
```

The suite covers Pydantic recipe JSON validation (including fenced JSON and mixed fractions), Gemini missing-key and `404` model fallback behavior, serving-size quantity scaling, all 6 shopping platform URL generators, YouTube & dish image fallback resolution, SQLite persistence (`recipes`, `search_history`, `favorites`), and frontend index serving.

---

## 📸 Project Gallery

<div align="center">

<table>
  <tr>
    <td align="center" width="33%">
      <img src="ZAIKABOX/images/photo1.png" alt="Home Page" width="300"/>
      <br/><strong>🏠 Home Dashboard</strong>
    </td>
    <td align="center" width="33%">
      <img src="ZAIKABOX/images/photo2.png" alt="Login Page" width="300"/>
      <br/><strong>🔐 Authentication</strong>
    </td>
    <td align="center" width="33%">
      <img src="ZAIKABOX/images/photo3.jpg" alt="Mobile View" width="300"/>
      <br/><strong>📱 Mobile Experience</strong>
    </td>
  </tr>
  <tr>
    <td align="center" width="33%">
      <img src="ZAIKABOX/images/photo4.png" alt="Recipe Modal" width="300"/>
      <br/><strong>🍽️ Recipe Details</strong>
    </td>
    <td align="center" width="33%">
      <img src="ZAIKABOX/images/photo5.png" alt="Profile Page" width="300"/>
      <br/><strong>👤 User Profile</strong>
    </td>
    <td align="center" width="33%">
      <img src="ZAIKABOX/images/photo6.png" alt="Search Interface" width="300"/>
      <br/><strong>🔍 Advanced Search</strong>
    </td>
  </tr>
  <tr>
    <td align="center" width="33%">
      <img src="ZAIKABOX/images/photo7.png" alt="Pantry Search" width="300"/>
      <br/><strong>🥘 Pantry Search</strong>
    </td>
    <td align="center" width="33%">
      <img src="ZAIKABOX/images/photo8.png" alt="Bookmarks" width="300"/>
      <br/><strong>📚 Saved Recipes</strong>
    </td>
    <td align="center" width="33%">
      <img src="ZAIKABOX/images/photo9.png" alt="Random Generator" width="300"/>
      <br/><strong>🎲 Random Discovery</strong>
    </td>
  </tr>
</table>

</div>

---

## 👥 Development Team

- **[Pranay Suthar](https://github.com/Pranay-Suthar)** — Lead Developer ([Email](mailto:pranaysuthar639@gmail.com))
- **[Aryan Thakar](https://github.com/aryan9106)** — Co-Developer ([Email](mailto:thakararyan9106@gmail.com))

## 📄 License

This project is licensed under the **MIT License**.
