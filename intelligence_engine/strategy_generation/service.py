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

def build_deterministic_title(framework: str, hook: str, goal: str) -> str:
    """
    Build 100% deterministic strategy title using rule combination:
    Framework + Hook + Goal + 'Strategy'
    """
    parts = []
    if framework and framework.strip() and framework.lower() != "unknown":
        parts.append(framework.strip())
    if hook and hook.strip() and hook.lower() != "unknown" and hook.lower() not in (framework or "").lower():
        parts.append(hook.strip())
    if goal and goal.strip() and goal.lower() != "unknown":
        parts.append(goal.strip())

    if not parts:
        return "Integrated Performance Strategy"
    return " ".join(parts) + " Strategy"


_STRATEGY_PROMPT = """\
You are a Lead Performance Marketing Strategist analyzing a cluster of advertisements that share a core creative strategy.

CLUSTER DOMINANT TRAITS:
- Rule-based Strategy Title: {deterministic_title}
- Dominant Hook: {dominant_hook}
- Dominant Framework: {dominant_framework}
- Dominant Emotion: {dominant_emotion}
- Dominant Psychology: {dominant_psychology}
- Dominant Visual Style: {dominant_visual_style}
- Dominant CTA: {dominant_cta}
- Common Storytelling Flow: {common_recipe_flow}
- Number of Ads: {n_ads}
- Number of Brands: {n_brands}

MEMBER AD SUMMARIES & COPY SNIPPETS:
{member_context}

STRICT RULES:
1. Do NOT use generic buzzwords or raw taxonomy labels alone.
2. Focus on WHY these ads belong together and HOW a marketer can replicate this strategy.
3. Keep answers concise, actionable, and structured for a 2-minute executive review.
4. Do NOT mention specific brand names or trademarked products.

Return ONLY valid JSON with these exact keys:
{{
  "strategy_name": "{deterministic_title}",
  "executive_summary": "2-3 sentences explaining the overarching marketing strategy and why it is effective",
  "why_grouped_together": "Concrete bullet points explaining what all ads in this cluster share (e.g. Open with an offer, Introduce product in first 5s, Focus on transformation)",
  "visual_pattern": "Explanation of common visual execution, camera framing, and editing style across these ads",
  "storytelling_pattern": "Analysis of the storytelling structure and narrative arc used",
  "psychology": "Explanation of core psychological motivators, triggers, and emotional resonance",
  "marketing_goal": "One of: Awareness | Consideration | Conversion | Retention",
  "how_to_replicate": ["List of 3-5 step-by-step actionable recommendations for marketers to execute this strategy"]
}}
"""

_strategy_cache: Dict[str, Dict[str, Any]] = {}


def _get_client():
    from creative_agent.gemini_client import GeminiClient
    return GeminiClient()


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
    member_summaries: List[str] = None,
    ad_copy_snippets: List[str] = None,
) -> Dict[str, Any]:
    """Generate deterministic title and 8-section cluster marketing report."""
    
    # 1. Marketing Goal Rule
    goal = "Consideration"
    if dominant_cta in ["Shop Now", "Sign Up", "Download", "Order Now"]:
        goal = "Conversion"
    elif dominant_cta in ["Learn More", "Book Demo"]:
        goal = "Consideration"
    elif dominant_cta in ["Watch More", "Contact Us", "No CTA"]:
        goal = "Awareness"

    # 2. Rule-Based Deterministic Strategy Title
    deterministic_title = build_deterministic_title(dominant_framework, dominant_hook, goal)

    # 3. Member context block
    summaries = member_summaries or []
    copies = ad_copy_snippets or []
    context_lines = []
    for idx in range(max(len(summaries), len(copies))):
        s = summaries[idx] if idx < len(summaries) else ""
        c = copies[idx] if idx < len(copies) else ""
        if s or c:
            context_lines.append(f"Ad #{idx+1}: Summary: '{s}' | Copy: '{c[:100]}'")
    member_context = "\n".join(context_lines[:5]) if context_lines else "None provided."

    cache_key = f"{deterministic_title}|{len(context_lines)}"
    if cache_key in _strategy_cache:
        logger.info(f"[StrategyGen] Cache hit — {cache_key}")
        return _strategy_cache[cache_key]

    prompt = _STRATEGY_PROMPT.format(
        deterministic_title=deterministic_title,
        dominant_hook=dominant_hook or "Unknown",
        dominant_framework=dominant_framework or "Unknown",
        dominant_emotion=dominant_emotion or "Unknown",
        dominant_psychology=", ".join(dominant_psychology) or "Unknown",
        dominant_visual_style=", ".join(dominant_visual_style) or "Unknown",
        dominant_cta=dominant_cta or "Unknown",
        common_recipe_flow=" → ".join(common_recipe_flow) or "Unknown",
        n_ads=n_ads,
        n_brands=n_brands,
        member_context=member_context,
    )

    try:
        client = _get_client()
        raw = client.call([], prompt)
        result = json.loads(raw.strip())
        result["strategy_name"] = deterministic_title  # Force 100% deterministic title
        _strategy_cache[cache_key] = result
        logger.info(f"[StrategyGen] Generated report for: {deterministic_title}")
        return result
    except Exception as e:
        logger.warning(f"[StrategyGen] Generation failed: {e} — using dynamic fallback profile")

    dynamic_fallback = {
        "strategy_name": deterministic_title,
        "executive_summary": f"This strategy utilizes a {dominant_framework or 'creative'} framework with a {dominant_hook or 'direct'} hook to drive {goal.lower()}.",
        "why_grouped_together": f"• Shared framework: {dominant_framework or 'Product Showcase'}\n• Common CTA: {dominant_cta or 'Shop Now'}\n• Aligned psychological motivators: {', '.join(dominant_psychology[:2]) if dominant_psychology else 'Convenience'}",
        "visual_pattern": f"Uses {', '.join(dominant_visual_style) if dominant_visual_style else 'studio product close-up'} visuals to highlight core product attributes.",
        "storytelling_pattern": f"Follows a {' → '.join(common_recipe_flow) if common_recipe_flow else 'Hook → Demo → CTA'} narrative sequence.",
        "psychology": f"Leverages {', '.join(dominant_psychology) if dominant_psychology else 'convenience and trust'} with a primary emotion of {dominant_emotion or 'trust'}.",
        "marketing_goal": goal,
        "how_to_replicate": [
            f"Open with a high-impact {dominant_hook or 'hook'}",
            f"Present product features using a {dominant_framework or 'demonstration'} framework",
            f"Close with a clear {dominant_cta or 'Call To Action'}"
        ]
    }
    return dynamic_fallback
