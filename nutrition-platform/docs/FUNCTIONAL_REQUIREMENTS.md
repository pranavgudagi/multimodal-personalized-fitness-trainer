# Functional Requirements — Nutrition Recommendation Module
Project: Multimodal Personalized Fitness Trainer (PW26_GT05)
Scope: Nutrition module only. Built decoupled from the vision/EMG model.

Legend: **[C]** Confirmed in project docs · **[I]** Inferred from architecture · **[R]** Recommended, needs team confirmation

---

## A. Functional Requirements

### User profile
- FR-1 **[C]** Capture age, weight, fitness goal, diet type (stated in architecture's "User Profile" block and abstract).
- FR-2 **[R]** Capture height / BMI — not explicitly in the docs, but BMI is referenced later in your own review notes ("rule-based engine using BMI and fitness goal"), so it's needed even though the profile screenshots never show a height field. **Needs confirmation**: do you want BMI computed from height+weight, or entered directly?
- FR-3 **[R]** Food dislikes / allergies — not in any supplied document. Recommended for safety but **not yet confirmed** by the team.

### Workout/session input
- FR-4 **[C]** Exercise type, workout intensity, duration, estimated caloric expenditure as inputs to the nutrition module — this is stated verbatim in your Phase-2 report ("exercise type, workout intensity, duration, and estimated caloric expenditure").
- FR-5 **[C]** Reps, sets, trained muscles, form score — shown in your architecture diagram ("Session log: reps, sets, muscles used, calories"; "Form score 0–100").
- FR-6 **[I]** The nutrition engine should accept these as a generic, versioned payload rather than assuming a fixed set of fields, since Phase 3 (EMG) will add fields your Phase 2 model doesn't produce yet.

### Recommendation output
- FR-7 **[C]** Personalized post-workout diet plan is the architecture's stated final output ("Personalized Diet Plan").
- FR-8 **[C]** Meal + hydration + recovery tips — named explicitly in your architecture diagram's "Nutrition report" box.
- FR-9 **[I]** An explanation of *why* a recommendation was generated — not explicitly stated, but necessary for the "nutritional explanation" you asked for and consistent with a rule+LLM hybrid design.
- FR-10 **[R]** Ability to regenerate/swap a recommendation — not in the docs, added for usability. **Needs confirmation.**

### LLM integration
- FR-11 **[C]** An "LLM Nutrition Engine" is explicitly labeled in your architecture diagram.
- FR-12 **[R]** Which LLM provider, and whether a real API key exists yet — **not specified anywhere in the docs. Needs confirmation** before Phase 3.

### Rule-based layer
- FR-13 **[C]** Your own review notes describe "a rule-based engine using user BMI and fitness goal" — this is the deterministic layer implemented here.

### Mock/manual/API input modes
- FR-14 **[R]** Not stated in docs — added because the ML pipeline isn't ready yet and the module must be independently demoable. **Recommended, not blocking.**

---

## B. Non-Functional Requirements
- NFR-1 **[R]** Response time for a recommendation < 3s on rule-based fallback (LLM path may be slower) — recommended default, not specified in docs.
- NFR-2 **[C]** Runs without EMG hardware present — Phase 2 report explicitly states the current implementation is MediaPipe+OpenCV only, EMG is future work.
- NFR-3 **[R]** Mobile-responsive UI — not stated, recommended given "app" framing in your PPT.

## C. Integration Requirements
- IR-1 **[C]** Frontend must not call the ML model directly — this matches your own architecture diagram's linear pipeline (sensors → preprocessing → model → inference/logic → UI/nutrition engine).
- IR-2 **[I]** Standard JSON contract between model output and nutrition input, versionable/extensible so Phase 3 fields don't break Phase 2 integration.
- IR-3 **[R]** Auth between the Python ML pipeline and this service — **not specified. Needs confirmation** (API key header vs. open endpoint for now).

## D. Input / Output Requirements
- Inputs: user profile, workout/session summary (see IR-2 schema), optional nutrition preferences.
- Outputs: structured JSON recommendation object (stable schema — see `docs/API.md`), never raw LLM text shown to the user unvalidated.

## E. Error Handling Requirements
- Missing profile → prompt for one, don't block workout-only demo.
- Missing/invalid workout fields → clearly labeled defaults + warning, never silently guess.
- LLM unavailable/timeout/invalid JSON → automatic fallback to rule-based provider, logged, user sees no crash.

## F. Security / Privacy Requirements
- No LLM API key in frontend code or bundle.
- CORS restricted to configured frontend origin.
- No user PII in logs.
- Input validation on every endpoint (Pydantic schemas).

---

## Open Questions for the Project Team
1. Do you want BMI entered directly, or computed from height + weight (which isn't currently collected anywhere in the docs)?
2. Should allergies/dislikes be in scope for Phase 2 demo, or deferred to Phase 3?
3. Is there an actual LLM provider/API key chosen yet, or should the LLM path stay a documented stub until then?
4. Should the ML pipeline authenticate to `/api/integration/workout-result` (API key/header), or is this an internal-network-only call for now?
5. Do you want persistent history (SQLite) in this phase, or is an in-memory/demo store acceptable until Phase 3?
6. Should recommendations be per-session (one workout in, one plan out) or aggregated over a day/week?
