"""
Strategy generation service — calls Gemini once per cluster.

Generates 7 fields (expanded from original 3):
  strategy_name, strategy_description, copy_strategy,
  when_to_use, when_not_to_use, ideal_business_types, marketing_goal

All output is strictly brand-agnostic and product-agnostic.
Results are cached in memory by modal recipe hash to avoid redundant calls.
"""
import json
import logging
import os
import time
from pathlib import Path
from typing import Any, Dict, List

from dotenv import load_dotenv

load_dotenv(dotenv_path=Path(__file__).parent.parent.parent / ".env")
logger = logging.getLogger("intelligence_engine.strategy_generation")

_STRATEGY_PROMPT = """\
You are a world-class Creative Strategist at an AI Marketing Intelligence firm.

You have analyzed a cluster of advertisements that share a similar creative approach.
Your job is to define the REUSABLE MARKETING STRATEGY this cluster represents.

CLUSTER DATA:
- Dominant Hook: {dominant_hook}
- Dominant Framework: {dominant_framework}
- Dominant Emotion: {dominant_emotion}
- Dominant Psychology: {dominant_psychology}
- Dominant Visual Style: {dominant_visual_style}
- Dominant CTA: {dominant_cta}
- Common Recipe Flow: {common_recipe_flow}
- Recipe Fingerprint (modal): {recipe_fingerprint}
- Number of Ads: {n_ads}
- Number of Brands represented: {n_brands}

STRICT RULES:
- NEVER mention any brand names, product names, or specific companies.
- Write as if advising a marketer who wants to apply this strategy to their own business.
- Focus on the REUSABLE STRUCTURE, not on what was being advertised.

Generate ONLY valid JSON with these exact keys:
{{
  "strategy_name": "2-4 word memorable name (Title Case)",
  "strategy_description": "2-3 sentences explaining the reusable marketing framework and why it works",
  "copy_strategy": "3-5 sentences explaining how another company can recreate this approach step by step",
  "when_to_use": "2-3 sentences describing the business context, product stage, or campaign goal where this strategy excels",
  "when_not_to_use": "1-2 sentences describing when this approach would be ineffective or counterproductive",
  "ideal_business_types": ["list", "of", "3-5", "business", "types", "that", "benefit", "most"],
  "marketing_goal": "one of: Awareness | Consideration | Conversion | Retention | Brand Building"
}}
"""

_FALLBACK = {
    "strategy_name": "Mixed Creative Approach",
    "strategy_description": "This cluster contains a diverse mix of creative approaches that leverage lifestyle imagery and product demonstration to build brand consideration.",
    "copy_strategy": "Open with a relatable lifestyle scenario. Introduce the product naturally as a solution. Demonstrate key features through real-world usage. Close with a soft, low-friction CTA.",
    "when_to_use": "Use this strategy when building consideration for a new product or when targeting a broad audience with moderate awareness.",
    "when_not_to_use": "Avoid this when you need an immediate direct-response conversion or have a very narrow niche audience.",
    "ideal_business_types": ["Consumer Electronics", "Fashion", "Lifestyle Brands", "DTC Products", "Mobile Apps"],
    "marketing_goal": "Consideration",
}

_strategy_cache: Dict[str, Dict[str, Any]] = {}


def _get_client():
    import google.generativeai as genai
    api_key = os.getenv("GEMINI_API_KEY")
    if not api_key:
        raise EnvironmentError("GEMINI_API_KEY not set")
    genai.configure(api_key=api_key)
    return genai.GenerativeModel("gemini-2.0-flash")


def generate_strategy(
    dominant_hook: str,
    dominant_framework: str,
    dominant_emotion: str,
    dominant_psychology: List[str],
    dominant_visual_style: List[str],
    dominant_cta: str,
    common_recipe_flow: List[str],
    recipe_fingerprint: List[str],
    n_ads: int,
    n_brands: int,
) -> Dict[str, Any]:
    """Generate cluster strategy. Returns fallback dict on API failure."""
    cache_key = "|".join(sorted(recipe_fingerprint[:4])) if recipe_fingerprint else "default"
    if cache_key in _strategy_cache:
        logger.info(f"[StrategyGen] Cache hit — {cache_key}")
        return _strategy_cache[cache_key]

    prompt = _STRATEGY_PROMPT.format(
        dominant_hook=dominant_hook or "Unknown",
        dominant_framework=dominant_framework or "Unknown",
        dominant_emotion=dominant_emotion or "Unknown",
        dominant_psychology=", ".join(dominant_psychology) or "Unknown",
        dominant_visual_style=", ".join(dominant_visual_style) or "Unknown",
        dominant_cta=dominant_cta or "Unknown",
        common_recipe_flow=" → ".join(common_recipe_flow) or "Unknown",
        recipe_fingerprint=", ".join(recipe_fingerprint) or "Unknown",
        n_ads=n_ads,
        n_brands=n_brands,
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
            _strategy_cache[cache_key] = result
            logger.info(f"[StrategyGen] Generated: {result.get('strategy_name')}")
            return result
        except Exception as e:
            wait = 2 ** attempt
            logger.warning(f"[StrategyGen] Attempt {attempt + 1} failed: {e} — retrying in {wait}s")
            time.sleep(wait)

    logger.error("[StrategyGen] All attempts failed — using dynamic fallback profile")
    goal = "Consideration"
    if dominant_cta in ["Shop Now", "Sign Up", "Download"]:
        goal = "Conversion"
    elif dominant_cta in ["Learn More", "Book Demo"]:
        goal = "Consideration"
    elif dominant_cta in ["Watch More", "Contact Us"]:
        goal = "Awareness"

    dynamic_fallback = {
        "strategy_name": f"{dominant_framework or 'Creative'} Strategy",
        "strategy_description": f"This strategy utilizes a {dominant_framework or 'creative'} framework with a {dominant_hook or 'direct'} hook.",
        "copy_strategy": f"Open with a {dominant_hook or 'creative hook'}. Transition to a {dominant_framework or 'value demonstration'}. Close with a clear {dominant_cta or 'CTA'}.",
        "when_to_use": f"Ideal for campaigns targeting {goal}.",
        "when_not_to_use": "Avoid if looking for simple branding without transactional intent.",
        "ideal_business_types": ["Consumer Brands", "E-commerce", "DTC", "Mobile Apps"],
        "marketing_goal": goal,
    }
    return dynamic_fallback
