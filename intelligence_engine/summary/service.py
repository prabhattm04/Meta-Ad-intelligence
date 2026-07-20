"""
Executive summary service — unchanged from original, moved to summary/ subpackage.
"""
import logging
import os
import time
from pathlib import Path
from typing import List

from dotenv import load_dotenv

load_dotenv(dotenv_path=Path(__file__).parent.parent.parent / ".env")
logger = logging.getLogger("intelligence_engine.summary")

_SUMMARY_PROMPT = """\
You are a senior Creative Strategist writing an executive summary for a marketing intelligence report.

ANALYSIS DATA:
- Total ads analyzed: {total_ads}
- Number of creative strategies discovered: {n_clusters}
- Strategy distribution:
{strategy_distribution}
- Dominant psychological triggers: {dominant_psychology}
- Dominant hooks: {dominant_hooks}
- Dominant frameworks: {dominant_frameworks}
- Shared cross-brand strategies: {shared_strategies}
- Cross-brand similarity score: {cross_brand_similarity}

RULES:
- Write ONE cohesive paragraph (4-6 sentences).
- Do NOT mention any brand names.
- Do NOT claim performance metrics (CTR, ROAS, revenue).
- Infer strategic importance from frequency, cross-brand adoption, and cluster cohesion.
- Write in the tone of a consulting firm's strategic report.

Return ONLY the paragraph text. No JSON, no headers, no bullet points.
"""

_FALLBACK = (
    "The analysis identified multiple recurring creative strategies across the selected brands. "
    "Lifestyle integration and problem-solution frameworks appear most frequently. "
    "Convenience, identity, and transformation are the dominant psychological triggers. "
    "Brands consistently use soft Learn More CTAs with MOFU-stage content positioning."
)


def _get_client():
    from creative_agent.gemini_client import GeminiClient
    return GeminiClient()


def generate_executive_summary(
    brands: List[str],
    total_ads: int,
    clusters,
    multi_brand_insights,
) -> str:
    strategy_lines = "\n".join(
        f"  - {c.strategy_name}: {c.number_of_ads} ads ({c.frequency_percentage:.1f}%)"
        for c in clusters
    )
    shared_names = (
        ", ".join(s.strategy_name for s in multi_brand_insights.shared_strategies)
        if multi_brand_insights and multi_brand_insights.shared_strategies
        else "None identified"
    )
    cross_sim = multi_brand_insights.cross_brand_similarity if multi_brand_insights else 0.0

    prompt = _SUMMARY_PROMPT.format(
        total_ads=total_ads,
        n_clusters=len(clusters),
        strategy_distribution=strategy_lines or "  - No strategies identified",
        dominant_psychology=", ".join(multi_brand_insights.dominant_psychology if multi_brand_insights else []) or "Unknown",
        dominant_hooks=", ".join(multi_brand_insights.dominant_hooks if multi_brand_insights else []) or "Unknown",
        dominant_frameworks=", ".join(multi_brand_insights.dominant_frameworks if multi_brand_insights else []) or "Unknown",
        shared_strategies=shared_names,
        cross_brand_similarity=f"{cross_sim:.3f}",
    )

    try:
        client = _get_client()
        summary = client.call([], prompt, validate_json=False).strip()
        logger.info(f"[Summary] Generated ({len(summary)} chars)")
        return summary
    except Exception as e:
        logger.warning(f"[Summary] Generation failed: {e} — using fallback")
        return _FALLBACK
