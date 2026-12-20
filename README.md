# Automation Project — Reddit GTM Discovery Engine

A Flask web application that finds relevant Reddit discussions for a brand and drafts persona-appropriate replies — a go-to-market discovery and engagement workflow, end to end.

## What it does

1. **Configure a brand** and one or more **personas** (Founder, Developer, Marketer)
2. **Discover** relevant posts via the discovery engine and configurable prompts
3. **Review opportunities** on a dashboard, marking each as actioned or dismissed
4. **Generate replies** in the voice of the active persona, editable before use

## Routes

| Route | Purpose |
|---|---|
| `/` | Home |
| `/brand` | Create and edit brand profiles |
| `/persona` | Manage personas |
| `/discovery`, `/activate-discovery` | Configure and trigger discovery runs |
| `/prompts`, `/activate_prompt` | Manage and activate discovery prompts |
| `/dashboard` | Opportunity dashboard |
| `/mark/<id>/<status>` | Mark an opportunity's status |
| `/update_reply/<id>` | Edit a generated reply |
| `/post-generator` | Draft new posts |
| `/gemini-models` | List available Gemini models |

## Data model

`Brand` · `Persona` · `Opportunity` · `ActivePersona` · `DiscoveryConfig` · `Prompt` · `PostDraft` — SQLAlchemy models persisted to `instance/data.db`.

## Getting started

```bash
pip install flask flask-sqlalchemy google-generativeai python-dotenv
python seed.py     # populate initial data
python app.py
```

The app runs at `http://127.0.0.1:5000`.

## Project layout

| Path | Description |
|---|---|
| `app.py` | Flask routes and application setup |
| `models.py` | SQLAlchemy models |
| `services/discovery_engine.py` | Post discovery and ranking |
| `reddit_mock.py` | Mock Reddit data source |
| `ai_mock.py` | Persona-styled reply generation |
| `seed.py` | Seed data |
| `templates/` | Jinja2 templates |

## Note

`reddit_mock.py` and `ai_mock.py` provide stand-in data sources, so the full workflow can be exercised without live Reddit API credentials.
