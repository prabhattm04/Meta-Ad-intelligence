"""
Brand Playbook generator — one Gemini call per analysis.

Generates a complete, brand-agnostic creative playbook that answers:
"If I want to create a similar advertisement, what creative recipe should I follow?"

Input: top cluster + aggregated brand insights.
Output: BrandPlaybook Pydantic model.
"""
import json
import logging
import os
import time
from pathlib import Path
from typing import Any, Dict, List, Optional

from dotenv import load_dotenv

load_dotenv(dotenv_path=Path(__file__).parent.parent.parent / ".env")
logger = logging.getLogger("intelligence_engine.brand_playbook")

_PLAYBOOK_PROMPT = """\
You are a senior Creative Strategy Director at a leading marketing intelligence firm.
You are producing a Creative Playbook — a strategic guide for marketers who want to understand
and replicate the most effective advertising patterns discovered in a dataset.

DATASET SUMMARY:
- Total Ads Analyzed: {total_ads}
- Dominant Strategy: {dominant_strategy}
- Top Hooks: {top_hooks}
- Top Frameworks: {top_frameworks}
- Top Psychology Triggers: {top_psychology}
- Top Visual Styles: {top_visual_styles}
- Top CTAs: {top_ctas}
- Most Frequent Recipe Hash: {dominant_recipe}
- Top Strategy Description: {strategy_description}

STRICT RULES:
- NEVER mention brand names, product names, or specific companies.
- Write as if advising a marketing strategist who wants to apply these patterns.
- Focus entirely on the REUSABLE STRUCTURE, not what was being advertised.
- Write in a professional, consulting-firm tone.

Generate ONLY valid JSON with these exact keys:
{{
  "title": "Creative Strategy Playbook: [2-5 word category description]",
  "executive_summary": "2-3 sentence overview of the dominant creative patterns and strategic principles discovered",
  "dominant_strategy": "Name of the single most impactful strategy (2-4 words)",
  "recommended_recipe": {{
    "hook": "recommended hook type",
    "framework": "recommended creative framework",
    "visual_style": "recommended visual approach",
    "psychology": ["top", "psychological", "triggers"],
    "emotion": "target emotion",
    "cta": "recommended CTA"
  }},
  "recommended_hooks": ["list", "of", "3-5", "hook", "types"],
  "recommended_frameworks": ["list", "of", "3-5", "creative", "frameworks"],
  "recommended_psychology": ["list", "of", "5", "psychological", "triggers"],
  "recommended_visual_style": ["list", "of", "3-5", "visual", "styles"],
  "recommended_cta": "single most effective CTA type",
  "creative_guidelines": [
    "4-6 specific, actionable creative guidelines as bullet points"
  ],
  "copy_this_strategy": "3-5 sentences: a step-by-step recipe for recreating the dominant strategy",
  "avoid_patterns": [
    "3-4 patterns or approaches that appear weak or absent in this dataset"
  ],
  "marketing_recommendations": [
    "4-5 strategic recommendations for marketers in this category"
  ]
}}
"""

_FALLBACK_PLAYBOOK = {
    "title": "Creative Strategy Playbook: Lifestyle & Product Integration",
    "executive_summary": "The analyzed advertisements predominantly use lifestyle integration and problem-solution frameworks. Convenience, identity, and transformation are the core psychological drivers. Soft Learn More CTAs dominate across all strategies.",
    "dominant_strategy": "Lifestyle Product Integration",
    "recommended_recipe": {
        "hook": "Lifestyle Situation",
        "framework": "Problem → Solution",
        "visual_style": "Lifestyle",
        "psychology": ["Convenience", "Transformation", "Identity"],
        "emotion": "Relief",
        "cta": "Learn More"
    },
    "recommended_hooks": ["Lifestyle Situation", "Pain Point", "Question", "Bold Statement", "Feature Reveal"],
    "recommended_frameworks": ["Problem → Solution", "Lifestyle → Product", "Feature Demonstration", "Before → After"],
    "recommended_psychology": ["Convenience", "Identity", "Transformation", "Social Proof", "Aspiration"],
    "recommended_visual_style": ["Lifestyle", "Product Close-up", "UGC", "Studio"],
    "recommended_cta": "Learn More",
    "creative_guidelines": [
        "Open with a relatable lifestyle situation before introducing the product",
        "Lead with a clear and specific problem rather than a vague benefit",
        "Let the product appear naturally within the content flow",
        "Use real-world usage scenarios over staged studio shots",
        "End with a low-friction CTA that invites exploration rather than demands purchase"
    ],
    "copy_this_strategy": "Start with a familiar daily moment your audience experiences. Introduce a specific friction point within that moment. Position the product as the natural next step. Show it in use with authentic visual language. Close with a simple Learn More CTA.",
    "avoid_patterns": [
        "Hard-sell discount messaging without lifestyle context",
        "Feature-only demonstrations without emotional framing",
        "High-urgency countdown-style CTAs",
        "Overly polished studio-only visuals without authentic context"
    ],
    "marketing_recommendations": [
        "Prioritize lifestyle integration over pure product showcase",
        "Lead campaigns with a dominant psychological trigger (convenience or transformation)",
        "Test Learn More CTAs before committing to Shop Now for TOFU audiences",
        "Build a recurring creative sequence: Hook → Problem → Solution → Proof → CTA",
        "Maintain visual consistency across carousel formats using lifestyle imagery"
    ]
}


def _get_client():
    import google.generativeai as genai
    api_key = os.getenv("GEMINI_API_KEY")
    if not api_key:
        raise EnvironmentError("GEMINI_API_KEY not set")
    genai.configure(api_key=api_key)
    return genai.GenerativeModel("gemini-2.0-flash")


def generate_playbook(
    total_ads: int,
    top_clusters,
    top_hooks: List[str],
    top_frameworks: List[str],
    top_psychology: List[str],
    top_visual_styles: List[str],
    top_ctas: List[str],
    dominant_recipe: str,
) -> Dict[str, Any]:
    """Generate a brand-agnostic creative strategy playbook."""
    dominant_cluster = top_clusters[0] if top_clusters else None
    dominant_strategy = dominant_cluster.strategy_name if dominant_cluster else "Unknown"
    strategy_desc = dominant_cluster.strategy_description if dominant_cluster else ""

    prompt = _PLAYBOOK_PROMPT.format(
        total_ads=total_ads,
        dominant_strategy=dominant_strategy,
        top_hooks=", ".join(top_hooks[:5]) or "Unknown",
        top_frameworks=", ".join(top_frameworks[:5]) or "Unknown",
        top_psychology=", ".join(top_psychology[:5]) or "Unknown",
        top_visual_styles=", ".join(top_visual_styles[:5]) or "Unknown",
        top_ctas=", ".join(top_ctas[:3]) or "Unknown",
        dominant_recipe=dominant_recipe or "Unknown",
        strategy_description=strategy_desc or "Multi-strategy mix",
    )

    for attempt in range(3):
        try:
            client = _get_client()
            response = client.generate_content(prompt)
            raw = response.text.strip()
            if raw.startswith("```"):
                raw = raw.split("```")[1]
                if raw.startswith("json"):
                    raw = raw[4:]
            result = json.loads(raw.strip())
            logger.info(f"[Playbook] Generated: {result.get('title', '?')}")
            return result
        except Exception as e:
            wait = 2 ** attempt
            logger.warning(f"[Playbook] Attempt {attempt + 1} failed: {e} — retrying in {wait}s")
            time.sleep(wait)

    logger.error("[Playbook] All attempts failed — using fallback")
    return _FALLBACK_PLAYBOOK.copy()
