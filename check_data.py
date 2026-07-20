from pathlib import Path

storage = Path(r"d:\BCT-Meta ads\collector_agent\storage\brands")

total_ads = 0
total_with_recipe = 0
total_no_recipe = 0
valid_recipes = 0

print(f"{'Brand':<25} | {'Total':>5} | {'Recipe':>6} | {'Missing':>7}")
print("-" * 55)

for brand_dir in sorted(storage.iterdir()):
    if not brand_dir.is_dir():
        continue
    ads_dir = brand_dir / "ads"
    if not ads_dir.exists():
        continue

    ads = [d for d in ads_dir.iterdir() if d.is_dir()]
    has_recipe = []
    has_valid = []

    for d in ads:
        rf = d / "creative_recipe.json"
        if rf.exists():
            has_recipe.append(d)
            try:
                import json
                data = json.loads(rf.read_text(encoding="utf-8"))
                if "error" not in data and data.get("dominant_framework"):
                    has_valid.append(d)
            except Exception:
                pass

    no_recipe = [d for d in ads if not (d / "creative_recipe.json").exists()]

    total_ads += len(ads)
    total_with_recipe += len(has_recipe)
    total_no_recipe += len(no_recipe)
    valid_recipes += len(has_valid)

    print(f"{brand_dir.name:<25} | {len(ads):>5} | {len(has_recipe):>6} | {len(no_recipe):>7}  (valid={len(has_valid)})")

print("-" * 55)
print(f"{'TOTAL':<25} | {total_ads:>5} | {total_with_recipe:>6} | {total_no_recipe:>7}  (valid={valid_recipes})")
print()
print(f"Ads that can be analyzed WITHOUT Gemini: {valid_recipes}")
print(f"Ads that still need Gemini:              {total_no_recipe + (total_with_recipe - valid_recipes)}")
