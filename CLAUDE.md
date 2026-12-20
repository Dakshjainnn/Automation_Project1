# CLAUDE.md

This file provides guidance to Claude Code (claude.ai/code) when working with code in this repository.

## What This Is

A Flask web app for Reddit-based lead discovery. It monitors subreddits for posts relevant to a brand, scores them using Gemini AI, and generates persona-driven replies. Think of it as a Reddit sales opportunity pipeline.

## Running the App

```bash
# Activate venv
.venv/Scripts/activate  # Windows

# Required env vars (set before running)
# GEMINI_API_KEY (or GOOGLE_API_KEY) - for AI scoring/replies
# REDDIT_CLIENT_ID, REDDIT_CLIENT_SECRET - for live Reddit fetching
# REDDIT_USER_AGENT (optional, defaults to "rd_clone/1.0")

python app.py  # runs Flask dev server with debug=True on port 5000
```

No requirements.txt exists. Key dependencies: flask, flask_sqlalchemy, google-genai, praw.

## Architecture

**Single-file Flask app** (`app.py`) with all routes. No blueprints. SQLite database at `instance/data.db`, auto-created on startup via `db.create_all()`. Personas are seeded on every startup if the table is empty (`seed.py`).

### Data Flow

1. User configures **Brand** (product info) and **Discovery Config** (subreddits, keywords) via web forms
2. `/discover` fetches live Reddit posts via PRAW (`services/reddit_service.py`), then for each post:
   - Sends post + brand + persona context to Gemini (`services/gemini_service.py`)
   - Gemini returns JSON with scores (relevance/intent/urgency/ai_score) and a draft reply
   - Saves as an `Opportunity` in the DB
3. Dashboard shows opportunities in a Kanban-style pipeline: new → viewed → replied → ignored

### Key Models (`models.py`)

- **Brand** — single-row config for the product being promoted
- **Persona** — reply voice/style (multiple can exist, one active via `ActivePersona`)
- **Opportunity** — a scored Reddit post with AI-generated reply
- **DiscoveryConfig** — single-row config for subreddits/keywords/priority
- **Prompt** — customizable prompt templates (types: "analysis" and "reply"), one active per type
- **PostDraft** — user-generated Reddit post drafts

### Prompt System

Two prompt types with template variables:
- **analysis**: must contain `{post}` and `{brand}` placeholders
- **reply**: must contain `{post}` and `{persona}` placeholders

Templates are rendered via simple string replacement (not Jinja).

### AI Service (`services/gemini_service.py`)

Uses `google-genai` SDK (not the older `google-generativeai`). Default model: `models/gemini-2.0-flash`. Has retry logic with backoff and a keyword-based fallback scorer when Gemini quota is exhausted.

### Mock/Legacy Paths

- `reddit_mock.py` — static mock posts (imported but only used by legacy code)
- `services/discovery_engine.py` — hardcoded mock discovery (used by `/activate-discovery`)
- `/mock_opps` — creates 5 random test opportunities

## Templates

Jinja2 templates in `templates/`. All extend `base.html` which provides minimal navigation. No CSS framework — raw HTML.
