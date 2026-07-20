"""
Recipe model — parses creative_recipe.json (v4.0) and older creative_signature.json schemas.

Exposes a normalized interface regardless of the underlying schema version so all
downstream services work identically across old and new data.
"""

from __future__ import annotations

from typing import Any, Dict, List, Optional
from pydantic import BaseModel, model_validator


class TaxonomyField(BaseModel):
    """A single taxonomy field with value + confidence."""
    value: Any
    confidence: float = 0.0


class RecipeStage(BaseModel):
    """One stage in the recipe_flow."""
    stage: str
    type: str
    reason: Optional[str] = None


class RecipeLayer(BaseModel):
    recipe_flow: List[RecipeStage] = []
    recipe_fingerprint: List[str] = []
    recipe_hash: str = ""
    dominant_features: List[str] = []


class EmbeddingLayer(BaseModel):
    embedding_text: str = ""


class HumanInterpretation(BaseModel):
    recipe_summary: str = ""


class RecipeMetadata(BaseModel):
    ad_id: str
    brand: str
    media_type: str = ""
    model_used: str = ""
    analyzed_at: str = ""
    signature_version: str = ""


class CreativeRecipe(BaseModel):
    """
    Normalized creative recipe.

    Handles both schema v4.0 (taxonomy / recipe / embedding / human_interpretation / metadata)
    and older schemas (creative_dna, creative_signature, etc.).
    """

    # Normalized fields (populated by validator)
    ad_id: str = ""
    brand: str = ""
    media_type: str = ""
    schema_version: str = ""
    is_incomplete: bool = False

    # Core layers (normalized)
    embedding_text: str = ""
    recipe_fingerprint: List[str] = []
    recipe_hash: str = ""
    dominant_features: List[str] = []
    recipe_flow: List[Dict[str, Any]] = []
    recipe_summary: str = ""

    # Full raw layers preserved for cluster analysis
    taxonomy_raw: Dict[str, Any] = {}
    recipe_raw: Dict[str, Any] = {}
    full_raw: Dict[str, Any] = {}

    @model_validator(mode="before")
    @classmethod
    def normalize(cls, data: Dict[str, Any]) -> Dict[str, Any]:
        """Normalize diverse schema versions into a common structure."""
        result = dict(data)
        result["full_raw"] = data

        if "error" in data:
            meta = data.get("metadata", {})
            result["is_incomplete"] = True
            result["ad_id"] = meta.get("ad_id", data.get("ad_id", ""))
            result["brand"] = meta.get("brand", data.get("brand", ""))
            result["media_type"] = meta.get("media_type", "")
            result["schema_version"] = meta.get("signature_version", "4.0")
            result["embedding_text"] = ""
            result["recipe_hash"] = ""
            result["recipe_summary"] = data.get("message", "Analysis failed.")
            return result

        version = str(data.get("signature_version", ""))

        # ── Schema v4.0 ──────────────────────────────────────────────────────
        if "taxonomy" in data and "recipe" in data and "embedding" in data:
            meta = data.get("metadata", {})
            result["ad_id"] = meta.get("ad_id", data.get("ad_id", ""))
            result["brand"] = meta.get("brand", data.get("brand", ""))
            result["media_type"] = meta.get("media_type", "")
            result["schema_version"] = meta.get("signature_version", "4.0")

            result["taxonomy_raw"] = data.get("taxonomy", {})
            result["recipe_raw"] = data.get("recipe", {})

            emb = data.get("embedding", {})
            result["embedding_text"] = emb.get("embedding_text", "")

            recipe = data.get("recipe", {})
            result["recipe_fingerprint"] = recipe.get("recipe_fingerprint", [])
            result["recipe_hash"] = recipe.get("recipe_hash", "")
            result["dominant_features"] = recipe.get("dominant_features", [])
            result["recipe_flow"] = [
                {"stage": s.get("stage", ""), "type": s.get("type", ""), "reason": s.get("reason", "")}
                for s in recipe.get("recipe_flow", [])
            ]

            hi = data.get("human_interpretation", {})
            result["recipe_summary"] = hi.get("recipe_summary", "")

        # ── Schema v3.0 (creative_dna + recipe + embedding_text at root) ────
        elif "creative_dna" in data and "embedding_text" in data:
            result["ad_id"] = data.get("ad_id", "")
            result["brand"] = data.get("brand", "")
            result["media_type"] = data.get("media_type", "")
            result["schema_version"] = version or "3.0"

            result["taxonomy_raw"] = data.get("creative_dna", {})
            recipe = data.get("recipe", {})
            result["recipe_raw"] = recipe

            result["embedding_text"] = data.get("embedding_text", "")
            result["recipe_fingerprint"] = recipe.get("recipe_fingerprint", [])
            result["recipe_hash"] = recipe.get("recipe_hash", "")
            result["dominant_features"] = recipe.get("dominant_features", [])
            result["recipe_flow"] = recipe.get("creative_sequence", [])
            result["recipe_summary"] = (
                recipe.get("recipe_summary", "")
                or data.get("human_interpretation", {}).get("recipe_summary", "")
            )

        # ── Schema v1/v2 (flat creative_signature, summary, keywords, etc.) ─
        else:
            result["ad_id"] = data.get("ad_id", "")
            result["brand"] = data.get("brand", "")
            result["media_type"] = data.get("media_type", "")
            result["schema_version"] = version or "1.0"

            # Build embedding_text from available fields as best-effort
            parts: List[str] = []
            for key in ("creative_pattern", "hook", "story", "marketing_goal",
                        "emotional_trigger", "psychological_trigger", "summary"):
                val = data.get(key)
                if isinstance(val, dict):
                    v = val.get("value", "")
                    if isinstance(v, list):
                        parts.extend(v)
                    elif v:
                        parts.append(str(v))
                elif isinstance(val, list):
                    parts.extend(str(x) for x in val)
                elif val:
                    parts.append(str(val))

            result["embedding_text"] = " ".join(parts)
            result["recipe_fingerprint"] = data.get("creative_signature", [])
            result["recipe_hash"] = "|".join(data.get("creative_signature", []))
            result["taxonomy_raw"] = data
            result["recipe_raw"] = {}
            result["recipe_summary"] = (
                (data.get("summary") or {}).get("value", "")
                if isinstance(data.get("summary"), dict)
                else data.get("summary", "")
            )

        return result

    # ── Convenience helpers ────────────────────────────────────────────────────

    def get_taxonomy_value(self, field: str) -> Any:
        """Return the value of a taxonomy field, handling both v4 and legacy formats."""
        raw = self.taxonomy_raw.get(field)
        if isinstance(raw, dict):
            return raw.get("value")
        return raw

    def has_usable_embedding(self) -> bool:
        return bool(self.embedding_text and len(self.embedding_text) > 10)
