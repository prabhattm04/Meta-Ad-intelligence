# Frontend Architecture, Data Flow & API Documentation

This document provides a comprehensive technical breakdown of the React + Vite Frontend application. It details the page navigation flow, API endpoint integrations, data schemas consumed, and the precise manner in which data is presented across all views.

---

## 🏛 1. Tech Stack & App Structure

- **Framework**: React 18 + Vite 8
- **Routing**: `react-router-dom` v6
- **Styling**: Vanilla CSS (`src/index.css`) with CSS custom properties (tokens), modern dark theme palette, glassmorphism, and responsive grid layouts.
- **Backend API Proxy**: Vite dev server proxies `/api/*` requests to the FastAPI backend (`http://localhost:8000`).

### 📂 Directory Structure
```
frontend/
├── index.html                  # HTML entry point
├── vite.config.js              # Proxy configuration (/api → localhost:8000)
└── src/
    ├── App.jsx                 # Route definitions & top-level layout
    ├── index.css               # Design system & component CSS styles
    ├── api/
    │   └── client.js           # API fetch wrapper & thumbnail proxy helper
    └── pages/
        ├── Landing.jsx         # Initial brand input & configuration
        ├── BrandSelection.jsx  # Utility brand selector
        ├── Loading.jsx         # Real-time scraper & AI analysis progress
        ├── Dashboard.jsx       # Strategy cards overview & executive summary
        └── ClusterDetail.jsx   # Strategy Workbench (deep-dive analysis)
```

---

## 🔄 2. Frontend User Flow (Page Navigation Graph)

```
                       ┌───────────────────────┐
                       │   1. Landing Page     │
                       │     (Route: `/`)      │
                       └───────────┬───────────┘
                                   │ (Submits brand names & max_ads)
                                   ▼
                       ┌───────────────────────┐
                       │    2. Loading Page    │
                       │  (Route: `/loading`)  │
                       └───────────┬───────────┘
                                   │ (Triggers POST /api/analyze/brand(s))
                                   ▼
                       ┌───────────────────────┐
                       │   3. Dashboard Page   │
                       │ (Route: `/dashboard`) │
                       └───────────┬───────────┘
                                   │ (Clicks "View Strategy")
                                   ▼
                       ┌───────────────────────┐
                       │ 4. Cluster Detail Page│
                       │  (Route: `/cluster`)  │
                       └───────────────────────┘
```

---

## 🔌 3. Complete API Endpoint Integrations (`src/api/client.js`)

All API interactions pass through `src/api/client.js`.

| Method | Endpoint | Description | Triggered By |
|---|---|---|---|
| `GET` | `/api/brands` | Fetches list of pre-scraped brands in storage | `BrandSelection.jsx` |
| `POST` | `/api/analyze/brand` | Triggers scraping + AI extraction + clustering for 1 brand | `Loading.jsx` |
| `POST` | `/api/analyze/brands` | Triggers multi-brand scraping + cross-brand unified clustering | `Loading.jsx` |
| `GET` | `/api/analysis/{id}` | Fetches full `AnalysisResult` payload (status, clusters, summary) | `Dashboard.jsx` |
| `GET` | `/api/analysis/{id}/dashboard` | Fetches frontend-aggregated `DashboardData` object | Backend API consumer |
| `GET` | `/api/analysis/{id}/strategies` | Fetches non-noise strategy cards (`ClusterObjects`) | `Dashboard.jsx` |
| `GET` | `/api/analysis/{id}/clusters` | Fetches all cluster objects including noise/incomplete groups | `ClusterDetail.jsx` |
| `GET` | `/api/analysis/{id}/playbook` | Fetches AI-generated Brand Playbook object | Strategy Workbench |
| `GET` | `/api/analysis/{id}/similar/{ad_id}` | O(1) fetch of top-K similar ads from similarity graph | Ad Detail Modal |
| `GET` | `/api/thumbnail?path=...` | Proxies and serves local image thumbnails via absolute file path | `Thumb` component |

---

## 🎨 4. Detailed Data Presentation & View Specifications

### View 1: Landing Page (`/`)
- **Purpose**: Input brand names and configure extraction options.
- **Presented Data & Controls**:
  - **Brand Input Field**: Text input with `Add` button or `Enter` key shortcut.
  - **Brand Chips List**: Interactive chips showing added brands (`✓ BrandName`) with a `✕` removal button.
  - **Max Ads Selector**: Dropdown to choose extraction limit per brand (`5 Ads ~20s`, `10 Ads ~40s`, `15 Ads ~60s`, `20 Ads ~80s`).
  - **CTA Button**: Dynamic button text (`"Add brands to analyze"` vs `"Analyze N Brands"`).

---

### View 2: Loading Page (`/loading`)
- **Purpose**: Displays progress while the backend runs scraping, multimodal AI extraction, and clustering.
- **Presented Data**:
  - **Animated Status Spinner**: Visual feedback during pipeline execution.
  - **Brand List Badge**: Displays target brands being scraped and analyzed.
  - **Pipeline Step Indicator**: Highlights current execution phase (*Scraping Meta Ads Library* → *AI Multimodal Extraction* → *HDBSCAN Strategy Clustering*).
  - **Auto-Redirection**: Automatically navigates to `/dashboard/{analysis_id}` upon success.

---

### View 3: Strategy Dashboard Page (`/dashboard/:id`)
- **Purpose**: High-level executive overview of discovered creative strategies.

#### Data Presentation Breakdown:
1. **Incomplete Ads Warning Banner** *(Conditional)*:
   - Appears if any ads failed AI extraction (e.g. due to rate limits).
   - Displays count of incomplete ads excluded from strategy clustering.

2. **Summary Bar**:
   - **Brands Count Stat**: Total brands included in analysis.
   - **Ads Analyzed Stat**: Total ads parsed and embedded.
   - **Creative Strategies Stat**: Count of discovered non-noise clusters.
   - **Brand Tags Row**: Pills showing analyzed brand names.
   - **AI Executive Summary Box**: Narrative summary generated by AI explaining overarching advertising themes across the dataset.

3. **Creative Strategies Grid**:
   Displays a grid of **Strategy Cards**, where each card represents one discovered creative strategy (`ClusterObject`):
   - **Strategy Title**: Deterministic/AI strategy name (e.g., *"Problem → Solution Transformation"*).
   - **Ad Count Badge & Brand Source Pills**: Shows number of ads in cluster and originating brand names.
   - **AI Executive Rationale**: Short paragraph explaining why these ads were grouped together.
   - **AI Confidence Box**: Confidence score percentage (e.g. `92% AI Confidence`) with four validation criteria tags:
     - `✓ Shared Storytelling`
     - `✓ Shared Hook`
     - `✓ Shared Psychology`
     - `✓ Shared CTA`
   - **Representative Ad Thumbnails Strip**: Preview row of top representative ad thumbnails with centroid similarity percentage badges:
     - `Representative` (Top 15% similarity / Rank 0)
     - `Typical` (Top 15%-60% similarity)
     - `Variation` (Top 60%-90% similarity)
     - `Outlier` (Bottom 10% similarity)
   - **Creative DNA Progress Bars**: Visual bar metrics indicating dominance of core taxonomy dimensions:
     - `Framework` (e.g., Before → After - 90%)
     - `Hook` (e.g., Transformation - 85%)
     - `Emotion` (e.g., Desire - 80%)
     - `CTA` (e.g., Shop Now - 95%)
   - **"View Strategy" CTA Button**: Navigates to Strategy Workbench (`/cluster/{analysisId}/{clusterId}`).

---

### View 4: Strategy Detail Workbench (`/cluster/:analysisId/:clusterId`)
- **Purpose**: Deep-dive strategy workbench for analyzing a single creative strategy cluster in detail.

#### Data Presentation Breakdown:
1. **Workbench Header**:
   - Strategy name, marketing funnel goal badge (e.g. `Conversion Goal`), total ad count, and AI confidence score pill (`92% AI Confidence`).
2. **Executive Summary**:
   - Detailed strategic description of the creative cluster.
3. **Why AI Grouped These Advertisements**:
   - Bulleted list detailing shared creative characteristics across opening hook, value proposition, and call to action.
   - **Strength Rationale Box**: Highlighted green box explaining cluster cohesion.
4. **Advertisement Comparison Gallery (Centerpiece Grid)**:
   - Interactive grid of all member ad cards.
   - Each card displays ad thumbnail, brand label, ad ID, role badge (`Representative`, `Typical`, `Variation`), and similarity match score (e.g., `92% match`).
   - Clicking any card opens the **Ad Detail Modal**.
5. **Interactive Ad Detail Modal**:
   - High-resolution ad media preview / thumbnail.
   - Centroid similarity score (e.g. `92% similarity match`).
   - **Matched Features List**: Clear breakdown showing exactly why this ad matched the cluster:
     - `✓ Framework`: Matched creative framework
     - `✓ Hook`: Matched visual/copy hook
     - `✓ Psychology`: Matched emotional trigger
     - `✓ CTA`: Matched call to action
   - **Key Variations List**: Bullet points showing visual/format differences.
   - **Storytelling Flow Arc**: Step-by-step narrative flow steps (e.g., `HOOK → PROBLEM → SOLUTION → PROOF → BENEFIT → CTA`).
6. **Cluster Creative DNA (Full Breakdown)**:
   - Complete progress bars across all taxonomy fields (Framework, Hook, Emotion, CTA, Psychology, Visual Style).
7. **Shared Creative Characteristics & Dominant Storytelling Arc**:
   - Step-by-step visual flow diagram of the shared narrative structure.
8. **Key Differences Between Advertisements**:
   - Comparison cards highlighting visual execution variations (studio vs lifestyle setting, lighting) and product/brand diversity.
9. **How to Replicate This Strategy**:
   - Actionable numbered recommendations for marketing teams to recreate the strategy in future ad campaigns.
10. **Raw Creative Recipe JSON & Developer Debug Panel**:
    - Embedded code panel displaying raw JSON recipe taxonomy and internal debug metrics (`cluster_id`, `is_noise_cluster`, `centroid_dimensions`, `internal_cohesion`, `cross_cluster_separation`).

---

## 📊 5. Summary Matrix of Data Elements

| Data Element | Source API Field | Rendered Location | Display Format |
|---|---|---|---|
| **Brand List** | `brands_analyzed` | Landing, Summary Bar, Strategy Cards | Text chips / Pill badges |
| **Total Ads Count** | `total_ads` | Summary Bar, Card Badges | Number count stat |
| **Strategy Title** | `cluster.strategy_name` | Strategy Cards, Workbench Header | `<h1>` / Card Header |
| **AI Confidence Score** | `cluster.cluster_confidence` | Strategy Cards, Workbench Header | Percentage Pill (e.g. `92%`) |
| **Ad Thumbnails** | `representative_ads[].thumbnail` | Card Strips, Gallery Grid | Images via `/api/thumbnail` |
| **Ad Similarity Match** | `similarity_to_centroid` | Thumbnail badges, Modal header | Match percentage (e.g. `95%`) |
| **Ad Classification Role** | Computed via `getRelativeRole` | Ad Cards, Modal | Badges (`Representative`, `Typical`, `Variation`) |
| **Creative DNA** | `cluster.dominant_*` | Dashboard Cards & Workbench | Horizontal progress bars |
| **Storytelling Arc** | `common_recipe_flow` | Modal & Workbench | Step flow (`HOOK → SOLUTION → CTA`) |
| **Replication Guidelines** | `marketing_report.how_to_replicate` | Workbench Section | Numbered action list |
