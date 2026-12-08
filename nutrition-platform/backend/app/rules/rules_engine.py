from dataclasses import dataclass
from app.rules import rules_config as cfg


@dataclass
class PersonalizationResult:
    protein_target_g: float
    hydration_l: float
    refuel_window: str
    coaching_line: str
    bmi: float | None
    bmi_band: str | None
    protein_priority: bool
    hydration_priority: bool
    recovery_priority: bool


def compute_bmi(weight_kg: float | None, height_cm: float | None) -> float | None:
    if not weight_kg or not height_cm:
        return None
    height_m = height_cm / 100
    if height_m <= 0:
        return None
    return round(weight_kg / (height_m ** 2), 1)


def apply_rules(
    weight_kg: float,
    height_cm: float | None,
    goal: str,
    intensity: str,
    duration_minutes: float,
    form_score: float | None,
    mistakes: list[str],
) -> PersonalizationResult:
    goal = goal if goal in cfg.GOAL_PROTEIN_FACTOR else "maintenance"
    intensity = intensity if intensity in cfg.INTENSITY_LOAD else "moderate"

    load = cfg.INTENSITY_LOAD[intensity]
    protein_target = round(weight_kg * (cfg.GOAL_PROTEIN_FACTOR[goal] + load * cfg.INTENSITY_PROTEIN_WEIGHT), 1)
    hydration = round(weight_kg * 0.033 + duration_minutes * 0.012, 2)
    refuel_window = cfg.REFUEL_WINDOW[intensity]
    bmi = compute_bmi(weight_kg, height_cm)
    band = cfg.bmi_band(bmi)

    coaching = cfg.GOAL_COACHING[goal]
    if form_score is not None and form_score < 75:
        coaching += " Form score came in under 75 this session — favor easily digestible food and prioritize rest."
    if mistakes:
        coaching += f" Flagged: {', '.join(mistakes)} — recovery notes below account for this."

    return PersonalizationResult(
        protein_target_g=protein_target,
        hydration_l=hydration,
        refuel_window=refuel_window,
        coaching_line=coaching,
        bmi=bmi,
        bmi_band=band,
        protein_priority=load >= 0.6 or goal == "muscle_gain",
        hydration_priority=duration_minutes >= 30,
        recovery_priority=bool(mistakes) or (form_score is not None and form_score < 75),
    )
