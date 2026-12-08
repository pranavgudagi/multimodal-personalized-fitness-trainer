from typing import Any, Dict
from app.providers.nutrition_provider import NutritionProvider

_MEALS = {
    "omnivore": {
        "protein": [
            ("Grilled chicken breast (150g)", "30g protein", "0g", "6g", "~250 kcal"),
            ("Salmon fillet (140g)", "28g protein", "0g", "12g", "~270 kcal"),
            ("Greek yogurt bowl with eggs", "24g protein", "8g", "10g", "~230 kcal"),
        ],
        "carb": [
            ("Steamed rice + sweet potato", "6g protein", "55g", "1g", "~260 kcal"),
            ("Whole-grain toast + banana", "7g protein", "48g", "3g", "~240 kcal"),
        ],
    },
    "vegetarian": {
        "protein": [
            ("Paneer + lentil bowl", "22g protein", "18g", "10g", "~260 kcal"),
            ("Cottage cheese + almonds", "20g protein", "6g", "12g", "~220 kcal"),
        ],
        "carb": [
            ("Brown rice + chickpeas", "10g protein", "52g", "3g", "~280 kcal"),
            ("Whole-wheat roti + dal", "12g protein", "45g", "4g", "~270 kcal"),
        ],
    },
    "vegan": {
        "protein": [
            ("Tofu stir-fry (180g)", "20g protein", "10g", "9g", "~230 kcal"),
            ("Lentil + edamame bowl", "22g protein", "24g", "5g", "~250 kcal"),
        ],
        "carb": [
            ("Quinoa + roasted vegetables", "9g protein", "50g", "5g", "~270 kcal"),
            ("Sweet potato + black beans", "11g protein", "55g", "2g", "~280 kcal"),
        ],
    },
    "high_protein_veg": {
        "protein": [
            ("Paneer + soy chunks curry", "28g protein", "12g", "11g", "~270 kcal"),
            ("Whey shake + peanut butter", "30g protein", "10g", "9g", "~250 kcal"),
        ],
        "carb": [
            ("Millet + rajma bowl", "14g protein", "48g", "3g", "~280 kcal"),
            ("Whole-wheat pasta + vegetables", "12g protein", "50g", "4g", "~290 kcal"),
        ],
    },
}


class MockNutritionProvider(NutritionProvider):
    def generate_meals(self, context: Dict[str, Any]) -> list[dict]:
        diet = context.get("diet_type", "omnivore")
        meals = _MEALS.get(diet, _MEALS["omnivore"])
        dislikes = {d.lower() for d in context.get("dislikes", [])}

        def not_disliked(entry):
            return not any(d in entry[0].lower() for d in dislikes)

        protein_opts = list(filter(not_disliked, meals["protein"])) or meals["protein"]
        carb_opts = list(filter(not_disliked, meals["carb"])) or meals["carb"]

        seed = (len(context.get("exercise_type", "")) + context.get("protein_target_g", 0)) 
        p1 = protein_opts[int(seed) % len(protein_opts)]
        c1 = carb_opts[int(seed + 1) % len(carb_opts)]
        p2 = protein_opts[int(seed + 2) % len(protein_opts)]

        def to_item(entry, reason):
            name, protein, carbs, fat, cals = entry
            return {
                "meal": name,
                "reason": reason,
                "protein": protein,
                "carbohydrates": carbs,
                "fat": fat,
                "calories": cals,
            }

        return [
            to_item(p1, "Fast-digesting protein within the post-workout refuel window."),
            to_item(c1, "Replenishes glycogen spent during the session."),
            to_item(p2, "Sustained protein source for overnight recovery."),
        ]
