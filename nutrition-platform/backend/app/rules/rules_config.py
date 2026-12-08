"""
Configurable coefficients for the deterministic rule layer.
Change these without touching rules_engine.py or the UI.
"""

# Protein target = weight_kg * (GOAL_PROTEIN_FACTOR[goal] + INTENSITY_LOAD[intensity] * INTENSITY_PROTEIN_WEIGHT)
GOAL_PROTEIN_FACTOR = {
    "muscle_gain": 0.55,
    "fat_loss": 0.60,
    "maintenance": 0.45,
    "endurance": 0.40,
}
INTENSITY_LOAD = {"low": 0.35, "moderate": 0.65, "high": 0.90}
INTENSITY_PROTEIN_WEIGHT = 0.30

GOAL_COACHING = {
    "muscle_gain": "Prioritize a calorie surplus today — aim to eat above your maintenance level.",
    "fat_loss": "Keep protein high to protect muscle while running a mild calorie deficit.",
    "maintenance": "Match intake roughly to what you burned today — no major surplus needed.",
    "endurance": "Weight carbohydrate timing more heavily; glycogen refill matters more than protein here.",
}

REFUEL_WINDOW = {"high": "0–30 min", "moderate": "0–60 min", "low": "0–90 min"}

# BMI bands (kg/m^2) — informational only, never a medical claim.
BMI_BANDS = [
    (0, 18.5, "underweight"),
    (18.5, 25, "normal"),
    (25, 30, "overweight"),
    (30, 999, "higher range"),
]


def bmi_band(bmi: float | None) -> str | None:
    if bmi is None:
        return None
    for low, high, label in BMI_BANDS:
        if low <= bmi < high:
            return label
    return None
