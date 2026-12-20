import os
import json
import time
from typing import Dict, Any

from google import genai

# Gemini Developer API key from env (server-side only)
client = genai.Client(api_key=os.getenv("GEMINI_API_KEY") or os.getenv("GOOGLE_API_KEY"))

SYSTEM_INSTRUCTIONS = (
    "You are an assistant helping a SaaS product qualify Reddit posts as sales opportunities "
    "and draft replies. Return STRICT JSON only (no markdown, no extra text)."
)

def render_template(template: str, variables: Dict[str, str]) -> str:
    out = template
    for k, v in variables.items():
        out = out.replace("{" + k + "}", str(v or ""))
    return out

def _clamp_0_100(x) -> int:
    try:
        x = int(round(float(x)))
    except Exception:
        x = 0
    return max(0, min(100, x))

def gemini_score_and_reply(
    post_text: str,
    brand_text: str,
    persona_text: str,
    analysis_prompt_template: str,
    reply_prompt_template: str,
    model: str = "models/gemini-2.0-flash",
    max_retries: int = 2,
) -> Dict[str, Any]:
    """
    Returns:
      {
        "relevance": 0-100,
        "intent": 0-100,
        "urgency": 0-100,
        "ai_score": 0-100,
        "reply": "..."
      }
    """

    analysis_prompt = render_template(
        analysis_prompt_template, {"post": post_text, "brand": brand_text}
    )
    reply_prompt = render_template(
        reply_prompt_template, {"post": post_text, "persona": persona_text}
    )

    user_prompt = f"""
{SYSTEM_INSTRUCTIONS}

SCORING:
- Relevance, Intent, Urgency: integers 0-100
- ai_score: weighted overall score 0-100

ANALYSIS CONTEXT:
{analysis_prompt}

REPLY CONTEXT:
{reply_prompt}

OUTPUT STRICT JSON ONLY:
{{
  "relevance": 0,
  "intent": 0,
  "urgency": 0,
  "ai_score": 0,
  "reply": "string"
}}
""".strip()

    last_err = None
    for attempt in range(max_retries + 1):
        try:
            # generate_content endpoint (text)
            resp = client.models.generate_content(
                model=model,
                contents=user_prompt,
            )

            # SDK returns text output
            raw = (resp.text or "").strip()

            data = json.loads(raw)
            return {
                "relevance": _clamp_0_100(data.get("relevance")),
                "intent": _clamp_0_100(data.get("intent")),
                "urgency": _clamp_0_100(data.get("urgency")),
                "ai_score": _clamp_0_100(data.get("ai_score")),
                "reply": (data.get("reply") or "").strip(),
                "source": "gemini",
            }

        except Exception as e:
            # Gemini can return 429 RESOURCE_EXHAUSTED -> backoff then retry :contentReference[oaicite:4]{index=4}
            last_err = e
            if attempt < max_retries:
                time.sleep(1.5 * (attempt + 1))
                continue
            break
        
    # fallback if quota/rate limit/etc.
    tone_hint = ""
    if "Tone:" in persona_text:
        tone_hint = persona_text.split("Tone:")[1].splitlines()[0].strip()

    fallback_reply = (
        f"[DEMO MODE – Gemini quota unavailable]\n"
        f"({tone_hint})\n\n"
        f"I read your post and it looks like you need help with: {post_text[:120]}...\n"
        f"If you share your constraints (budget, timeline, stack), I can recommend a best next step."
    )

    # simple heuristic scoring based on keywords
    lower = (post_text or "").lower()
    score_boost = 0
    for kw in ["automation", "lead", "prospect", "reply", "reddit", "saas", "marketing"]:
        if kw in lower:
            score_boost += 5

    relevance = min(100, 50 + score_boost)
    intent = min(100, 45 + score_boost // 2)
    urgency = 40 if "urgent" not in lower else 75
    ai_score = int(round((relevance * 0.5) + (intent * 0.35) + (urgency * 0.15)))

    return {
        "relevance": relevance,
        "intent": intent,
        "urgency": urgency,
        "ai_score": ai_score,
        "reply": fallback_reply,
        "source": "fallback",
        "error": str(last_err),
    }

    return {
        "relevance": 70,
        "intent": 60,
        "urgency": 50,
        "ai_score": 60,
        "reply": fallback_reply,
        "source": "fallback",
        "error": str(last_err),
    }