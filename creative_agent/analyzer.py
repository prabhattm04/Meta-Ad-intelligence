"""
Analyzer — orchestrates a single ad analysis.

Contains the SIGNATURE_PROMPT_TEMPLATE constant.
Extracts brand-agnostic Creative Recipe layers: Taxonomy, Recipe, Embedding, and Human Interpretation.
Flow: MediaLoader → MediaNormalizer → GeminiClient → json.loads() → result dict
"""

import json
import logging
from datetime import datetime, timezone
from pathlib import Path
from typing import Any, Dict

from . import media_loader, media_normalizer
from .gemini_client import GeminiClient, GeminiClientError

logger = logging.getLogger("creative_agent.analyzer")

MODEL_USED = "gemini-flash-latest"
SIGNATURE_VERSION = "4.0"

# ── Prompt ────────────────────────────────────────────────────────────────────

SIGNATURE_PROMPT_TEMPLATE = """\
You are a world-class Creative Director and Performance Marketing Strategist.

Your objective is to extract the BRAND-AGNOSTIC CREATIVE RECIPE of this advertisement.
Do NOT describe what is happening in the advertisement. Identify HOW it works as a marketing framework.

CRITICAL QUALITY RULES:
1. STRICTLY BRAND AGNOSTIC: Never mention company names, product names, model names, specific people, or locations.
2. Every taxonomy value must come from the predefined controlled lists.
3. Optimize all layers for semantic similarity, recipe discovery, and clustering.

Ad context:
- Ad copy: {copy}
- CTA text: {cta}
- Media type: {media_type}
- Number of visuals: {n}

Return ONLY valid JSON with this EXACT structure (no markdown, no surrounding text):

{{
  "taxonomy": {{
    "campaign_objective": {{
      "value": "Choose ONE: Awareness | Consideration | Conversion | Retention | Brand Building",
      "confidence": 0.0
    }},
    "marketing_funnel_stage": {{
      "value": "Choose ONE: TOFU | MOFU | BOFU",
      "confidence": 0.0
    }},
    "hook_type": {{
      "value": "Choose ONE: Question | Bold Statement | Curiosity | Pain Point | Transformation | Feature Reveal | Offer | Comparison | Story | Humor | Lifestyle Situation | Emotional Moment | Problem Introduction",
      "confidence": 0.0
    }},
    "creative_framework": {{
      "value": "Choose ONE: Problem → Solution | Lifestyle → Product | Before → After | Feature Demonstration | UGC Testimonial | Educational | Storytelling | Comparison | Challenge | Social Proof | Product Showcase | Emotional Journey",
      "confidence": 0.0
    }},
    "story_structure": {{
      "value": "Choose ONE: Hook → Demo → CTA | Hook → Problem → Solution → CTA | Hook → Story → Product → CTA | Problem → Solution → Benefit → CTA | Lifestyle → Product → Benefit | Before → After | Feature → Proof → CTA",
      "confidence": 0.0
    }},
    "visual_style": {{
      "value": ["Choose MULTIPLE: Lifestyle | UGC | Studio | Cinematic | Talking Head | POV | Screen Recording | Animation | Product Close-up | Documentary"],
      "confidence": 0.0
    }},
    "product_role": {{
      "value": "Choose ONE: Hero Product | Supporting Element | Background | Feature Demonstration | Lifestyle Integration | No Product Visible",
      "confidence": 0.0
    }},
    "content_style": {{
      "value": ["Choose MULTIPLE: Fast Paced | Minimal | Premium | Luxury | Playful | Educational | Emotional | High Energy | Calm | Authentic"],
      "confidence": 0.0
    }},
    "psychological_triggers": {{
      "value": ["Choose MULTIPLE: Convenience | Identity | Status | Transformation | Social Proof | Authority | Curiosity | FOMO | Scarcity | Urgency | Trust | Belonging | Novelty | Achievement | Aspiration | Relief | Security"],
      "confidence": 0.0
    }},
    "primary_emotion": {{
      "value": "Choose ONE: Trust | Joy | Excitement | Relief | Inspiration | Confidence | Curiosity | Fear | Hope | Comfort | Desire",
      "confidence": 0.0
    }},
    "proof_strategy": {{
      "value": "Choose ONE: Live Demonstration | Customer Testimonial | Statistics | Expert Endorsement | Before After | Comparison | Feature Walkthrough | No Proof",
      "confidence": 0.0
    }},
    "offer_strategy": {{
      "value": "Choose ONE: No Offer | Discount | Free Trial | Limited Time | Feature Highlight | Bundle | Launch Offer | Exclusive Access",
      "confidence": 0.0
    }},
    "cta_strategy": {{
      "value": "Choose ONE: Learn More | Shop Now | Book Demo | Sign Up | Download | Watch More | Contact Us | No CTA",
      "confidence": 0.0
    }},
    "audience_type": {{
      "value": ["Choose MULTIPLE: Students | Young Professionals | Parents | Creators | Business Owners | Developers | Gamers | Luxury Buyers | Fitness Enthusiasts | General Consumers"],
      "confidence": 0.0
    }},
    "value_proposition": {{
      "value": ["Choose MULTIPLE: Save Time | Save Money | Increase Productivity | Premium Experience | Better Lifestyle | Higher Performance | Convenience | Innovation | Reliability | Simplicity"],
      "confidence": 0.0
    }},
    "competitive_positioning": {{
      "value": "Choose ONE: Innovative | Premium | Affordable | Trusted | Category Leader | Lifestyle Brand | Performance Brand",
      "confidence": 0.0
    }},
    "editing_style": {{
      "value": ["Choose MULTIPLE: Fast Cuts | Slow Cuts | Motion Graphics | Text Overlay | Minimal Editing | Transitions | Dynamic Zoom | Static"],
      "confidence": 0.0
    }},
    "camera_style": {{
      "value": ["Choose MULTIPLE: Handheld | Static | Close-up | Wide Shot | POV | Tracking | Drone | Mixed"],
      "confidence": 0.0
    }},
    "trust_method": {{
      "value": "Choose ONE: Live Demonstration | Customer Testimonial | Statistics | Expert Endorsement | Before After | Comparison | Feature Walkthrough | No Proof",
      "confidence": 0.0
    }},
    "attention_strategy": {{
      "value": "Choose ONE: Question | Bold Statement | Curiosity | Pain Point | Transformation | Feature Reveal | Offer | Comparison | Story | Humor | Lifestyle Situation | Emotional Moment | Problem Introduction",
      "confidence": 0.0
    }},
    "urgency": {{
      "value": "Choose ONE: None | Limited Time | Low Stock | Seasonal | Countdown",
      "confidence": 0.0
    }},
    "offer_type": {{
      "value": "Choose ONE: No Offer | Discount | Free Trial | Limited Time | Feature Highlight | Bundle | Launch Offer | Exclusive Access",
      "confidence": 0.0
    }}
  }},
  "recipe": {{
    "recipe_flow": [
      {{
        "stage": "HOOK",
        "type": "Choose Hook Type (e.g. Lifestyle Situation, Question, Curiosity...)",
        "reason": "Brand-agnostic strategic reasoning string"
      }},
      {{
        "stage": "PROBLEM",
        "type": "Choose Problem Type (e.g. Minor Daily Friction, Major Pain Point, Status Quo...)",
        "reason": "Brand-agnostic strategic reasoning string"
      }},
      {{
        "stage": "SOLUTION",
        "type": "Choose Solution Type (e.g. Product Demonstration, Feature Explanation...)",
        "reason": "Brand-agnostic strategic reasoning string"
      }},
      {{
        "stage": "PROOF",
        "type": "Choose Proof Type (e.g. Real World Usage, Screen Capture, Before After...)",
        "reason": "Brand-agnostic strategic reasoning string"
      }},
      {{
        "stage": "BENEFIT",
        "type": "Choose Benefit Type (e.g. Save Time, Premium Experience...)",
        "reason": "Brand-agnostic strategic reasoning string"
      }},
      {{
        "stage": "CTA",
        "type": "Choose CTA Type (e.g. Learn More, Shop Now...)",
        "reason": "Brand-agnostic strategic reasoning string"
      }}
    ],
    "recipe_fingerprint": [
      "Standardized uppercase tags summarizing recipe strategy, exactly in this order: Hook tag, Framework tag, Visual style tag, Product role tag, Psychology tag, Emotion tag, Proof tag, CTA tag"
    ],
    "recipe_hash": "Deterministic string of recipe_fingerprint tags joined by a pipe character, e.g. HOOK_LIFESTYLE|FRAMEWORK_PROBLEM_SOLUTION|VISUAL_LIFESTYLE|PRODUCT_DEMO|PSYCHOLOGY_CONVENIENCE|EMOTION_RELIEF|PROOF_DEMONSTRATION|CTA_LEARN_MORE",
    "dominant_features": [
      "Top 3-4 most important strategic dimensions, e.g. Problem Solution, Lifestyle, Convenience, Product Demonstration"
    ]
  }},
  "embedding": {{
    "embedding_text": "Write a 3-5 sentence natural language narrative paragraph summarizing how this ad opens, what visual setting and product role it uses, what narrative transformation it demonstrates, its psychological triggers, call to action, target audience, and marketing goal. Example: 'This advertisement opens with a limited-time offer, demonstrates a product in a studio setting, shows transformation results, uses achievement-oriented messaging, and concludes with a Shop Now CTA. Target audience: General consumers. Marketing objective: Conversion.'"
  }},
  "human_interpretation": {{
    "recipe_summary": "One-sentence brand-agnostic strategic explanation of why this recipe framework drives user action. Do not mention brands or products."
  }}
}}
"""

# ── Public API ────────────────────────────────────────────────────────────────

def analyze_ad(ad_folder: Path) -> Dict[str, Any]:
    """
    Run the full analysis pipeline for one ad folder.

    Always returns a dict — never raises. On failure returns an error dict.
    """
    ad_id = ad_folder.name

    try:
        # 1. Load manifest
        try:
            manifest = media_loader.load(ad_folder)
        except media_loader.MediaLoadError as mle:
            logger.warning(f"[Analyzer] {ad_id}: Media load failed — {mle}")
            return _make_result(ad_id, {}, error="missing_metadata", message=str(mle))

        # 2. Validate download status
        if manifest["download_status"] != "completed":
            logger.warning(f"[Analyzer] {ad_id}: download_status={manifest['download_status']} — skipping")
            return _make_result(ad_id, manifest, error="skipped",
                                message=f"download_status={manifest['download_status']}")

        # 3. Normalize media → List[PIL.Image]
        try:
            images = media_normalizer.normalize(manifest)
        except Exception as media_err:
            logger.warning(f"[Analyzer] {ad_id}: Media normalization failed — {media_err}")
            return _make_result(ad_id, manifest, error="invalid_media", message=str(media_err))

        if not images:
            logger.warning(f"[Analyzer] {ad_id}: No usable media frames — skipping")
            return _make_result(ad_id, manifest, error="invalid_media", message="No usable images or video frames found.")

        # 4. Build prompt
        prompt = SIGNATURE_PROMPT_TEMPLATE.format(
            copy=manifest["copy"] or "(none)",
            cta=manifest["cta"] or "(none)",
            media_type=manifest["media_type"],
            n=len(images),
        )

        # 5. Call Gemini/Azure API with fallback support
        try:
            client = GeminiClient()
            raw_json = client.call(images, prompt)
            
            # 6. Parse JSON
            try:
                result = json.loads(raw_json)
            except (json.JSONDecodeError, ValueError) as e:
                logger.error(f"[Analyzer] {ad_id}: JSON parse failed — {e}")
                return _make_result(ad_id, manifest, error="parsing_failed",
                                    message=str(e), raw=raw_json[:500])
        except Exception as api_err:
            err_str = str(api_err).lower()
            if "429" in err_str or "rate limit" in err_str or "quota" in err_str:
                err_code = "quota_exceeded"
            elif "timeout" in err_str or "connection" in err_str or "network" in err_str:
                err_code = "timeout"
            else:
                err_code = "api_failed"

            logger.warning(f"[Analyzer] API call failed for {ad_id} ({err_code}): {api_err} — Saving error recipe.")
            return _make_result(ad_id, manifest, error=err_code, message=str(api_err))

        # 7. Inject metadata layer
        if "metadata" not in result:
            result["metadata"] = {}
        result["metadata"].update({
            "ad_id":             ad_id,
            "brand":             manifest.get("brand", "unknown"),
            "media_type":        manifest.get("media_type", "unknown"),
            "model_used":        result["metadata"].get("model_used", MODEL_USED),
            "analyzed_at":       _now(),
            "signature_version": SIGNATURE_VERSION,
        })

        fingerprint = result.get("recipe", {}).get("recipe_fingerprint", [])
        logger.info(f"[Analyzer] SUCCESS | {ad_id} | fingerprint_tags={len(fingerprint)}")
        return result

    except Exception as e:
        logger.exception(f"[Analyzer] UNEXPECTED ERROR | {ad_id}: {e}")
        return _make_result(ad_id, {}, error="unexpected", message=str(e))


# ── Helpers ───────────────────────────────────────────────────────────────────




def _make_result(ad_id: str, manifest: Dict, error: str,
                 message: str, raw: str = "") -> Dict[str, Any]:
    result: Dict[str, Any] = {
        "error":             error,
        "message":           message,
        "metadata": {
            "ad_id":             ad_id,
            "brand":             manifest.get("brand", "unknown"),
            "media_type":        manifest.get("media_type", "unknown"),
            "model_used":        MODEL_USED,
            "analyzed_at":       _now(),
            "signature_version": SIGNATURE_VERSION,
        }
    }
    if raw:
        result["raw_response"] = raw
    return result


def _now() -> str:
    return datetime.now(timezone.utc).isoformat()
