"""
app.py — IBM Watsonx.ai Nutrition Agent  |  Flask Backend
==========================================================
All agent customisation lives in agent_instructions.py.
Environment credentials are loaded from .env (see .env.example).
"""

import os
import json
import logging
from datetime import datetime
from flask import Flask, request, jsonify, render_template, session
from flask_cors import CORS
from dotenv import load_dotenv
from ibm_watsonx_ai import APIClient, Credentials
from ibm_watsonx_ai.foundation_models import ModelInference
from ibm_watsonx_ai.metanames import GenTextParamsMetaNames as GenParams
from agent_instructions import build_system_prompt, AGENT_NAME

# ── Bootstrap ──────────────────────────────────────────────────
load_dotenv()
logging.basicConfig(level=logging.INFO, format="%(levelname)s | %(message)s")
log = logging.getLogger(__name__)

app = Flask(__name__)
app.secret_key = os.getenv("FLASK_SECRET_KEY", "dev-secret-change-me")
CORS(app)

# ── Watsonx.ai client initialisation ──────────────────────────
IBM_API_KEY      = os.getenv("IBM_API_KEY")
WATSONX_URL      = os.getenv("WATSONX_URL", "https://us-south.ml.cloud.ibm.com")
WATSONX_PROJECT  = os.getenv("WATSONX_PROJECT_ID")
WATSONX_MODEL    = os.getenv("WATSONX_MODEL_ID", "ibm/granite-3-8b-instruct")

_watsonx_client = None  # type: APIClient
_model          = None  # type: ModelInference


def _get_model() -> ModelInference:
    """Lazy-initialise and cache the Watsonx.ai model client."""
    global _watsonx_client, _model
    if _model is not None:
        return _model

    if not IBM_API_KEY or not WATSONX_PROJECT:
        raise EnvironmentError(
            "IBM_API_KEY and WATSONX_PROJECT_ID must be set in .env"
        )

    credentials = Credentials(url=WATSONX_URL, api_key=IBM_API_KEY)
    _watsonx_client = APIClient(credentials=credentials)

    _model = ModelInference(
        model_id=WATSONX_MODEL,
        api_client=_watsonx_client,
        project_id=WATSONX_PROJECT,
        params={
            GenParams.MAX_NEW_TOKENS: 1024,
            GenParams.MIN_NEW_TOKENS: 10,
            GenParams.TEMPERATURE:    0.7,
            GenParams.TOP_P:          0.9,
            GenParams.TOP_K:          50,
            GenParams.REPETITION_PENALTY: 1.1,
        },
    )
    log.info("Watsonx.ai model initialised: %s", WATSONX_MODEL)
    return _model


# ── Helpers ───────────────────────────────────────────────────

def _build_prompt(user_message: str, history: list, family_profile) -> str:
    """
    Build a Granite-compatible chat prompt string from conversation history.
    Granite instruct format:  <|system|>...<|user|>...<|assistant|>
    """
    system_prompt = build_system_prompt(family_profile)

    parts = [f"<|system|>\n{system_prompt}\n"]

    # Inject last 6 turns of history for context without overflowing context window
    for turn in history[-6:]:
        role = turn.get("role", "user")
        content = turn.get("content", "")
        if role == "user":
            parts.append(f"<|user|>\n{content}\n")
        elif role == "assistant":
            parts.append(f"<|assistant|>\n{content}\n")

    parts.append(f"<|user|>\n{user_message}\n<|assistant|>\n")
    return "".join(parts)


def _calculate_bmi(weight_kg: float, height_cm: float) -> dict:
    """Return BMI value, category (Indian thresholds), and advice."""
    if height_cm <= 0 or weight_kg <= 0:
        return {"error": "Invalid height or weight"}

    height_m = height_cm / 100.0
    bmi = round(weight_kg / (height_m ** 2), 1)

    # Indian / Asian BMI thresholds (WHO Asia-Pacific guidelines)
    if bmi < 18.5:
        category, advice = "Underweight", "Focus on calorie-dense nutritious foods — nuts, dairy, legumes, whole grains."
    elif bmi < 23.0:
        category, advice = "Normal weight ✓", "Great! Maintain with balanced Indian meals and regular activity."
    elif bmi < 27.5:
        category, advice = "Overweight", "Reduce refined carbs; choose whole grains, more sabzi, less ghee."
    else:
        category, advice = "Obese", "Consider consulting a dietitian. Start with portion control and daily walks."

    return {"bmi": bmi, "category": category, "advice": advice}


def _estimate_calories(age: int, gender: str, weight_kg: float,
                        height_cm: float, activity: str) -> dict:
    """Harris-Benedict TDEE estimate."""
    if gender.lower() in ("male", "m"):
        bmr = 88.36 + (13.4 * weight_kg) + (4.8 * height_cm) - (5.7 * age)
    else:
        bmr = 447.6 + (9.25 * weight_kg) + (3.1 * height_cm) - (4.3 * age)

    factors = {
        "sedentary":   1.2,
        "light":       1.375,
        "moderate":    1.55,
        "active":      1.725,
        "very_active": 1.9,
    }
    factor = factors.get(activity.lower(), 1.55)
    tdee   = round(bmr * factor)

    return {
        "bmr":           round(bmr),
        "tdee":          tdee,
        "weight_loss":   tdee - 500,
        "weight_gain":   tdee + 500,
        "maintenance":   tdee,
    }


# ── Routes ────────────────────────────────────────────────────

@app.route("/")
def index():
    """Serve the single-page application."""
    return render_template("index.html", agent_name=AGENT_NAME)


@app.route("/api/chat", methods=["POST"])
def chat():
    """
    POST /api/chat
    Body: { "message": str, "history": [...], "family_profile": {...} }
    Returns: { "reply": str, "timestamp": str }
    """
    data           = request.get_json(silent=True) or {}
    user_message   = (data.get("message") or "").strip()
    history        = data.get("history", [])
    family_profile = data.get("family_profile")

    if not user_message:
        return jsonify({"error": "Empty message"}), 400

    try:
        model  = _get_model()
        prompt = _build_prompt(user_message, history, family_profile)
        log.info("Sending prompt to Granite (%d chars)", len(prompt))

        result = model.generate_text(prompt=prompt)
        reply  = result.strip() if isinstance(result, str) else str(result)

        return jsonify({
            "reply":     reply,
            "timestamp": datetime.now().strftime("%H:%M"),
        })

    except EnvironmentError as e:
        log.error("Config error: %s", e)
        return jsonify({"error": str(e)}), 503

    except Exception as e:
        log.exception("Granite inference error")
        return jsonify({"error": f"AI service error: {str(e)}"}), 500


@app.route("/api/bmi", methods=["POST"])
def bmi():
    """
    POST /api/bmi
    Body: { "weight": float (kg), "height": float (cm) }
    """
    data   = request.get_json(silent=True) or {}
    weight = float(data.get("weight", 0))
    height = float(data.get("height", 0))
    return jsonify(_calculate_bmi(weight, height))


@app.route("/api/calories", methods=["POST"])
def calories():
    """
    POST /api/calories
    Body: { "age": int, "gender": str, "weight": float,
            "height": float, "activity": str }
    """
    data = request.get_json(silent=True) or {}
    try:
        result = _estimate_calories(
            age       = int(data.get("age", 25)),
            gender    = str(data.get("gender", "female")),
            weight_kg = float(data.get("weight", 60)),
            height_cm = float(data.get("height", 160)),
            activity  = str(data.get("activity", "moderate")),
        )
        return jsonify(result)
    except Exception as e:
        return jsonify({"error": str(e)}), 400


@app.route("/api/meal-plan", methods=["POST"])
def meal_plan():
    """
    POST /api/meal-plan
    Body: { "preferences": str, "calories": int, "days": int,
            "family_profile": {...} }
    Sends a structured prompt to Granite and returns the plan.
    """
    data           = request.get_json(silent=True) or {}
    preferences    = data.get("preferences", "balanced vegetarian")
    target_cal     = int(data.get("calories", 2000))
    days           = min(int(data.get("days", 7)), 7)
    family_profile = data.get("family_profile")

    prompt_text = (
        f"Generate a detailed {days}-day Indian meal plan for someone with "
        f"these preferences: {preferences}. "
        f"Target daily calories: {target_cal} kcal. "
        "Format each day as:\n"
        "**Day N**\n"
        "- Breakfast: [foods] (~X kcal)\n"
        "- Mid-morning snack: [foods] (~X kcal)\n"
        "- Lunch: [foods] (~X kcal)\n"
        "- Evening snack: [foods] (~X kcal)\n"
        "- Dinner: [foods] (~X kcal)\n"
        "- Daily total: ~X kcal\n\n"
        "Use real Indian dishes and include macros summary at the end."
    )

    try:
        model  = _get_model()
        prompt = _build_prompt(prompt_text, [], family_profile)
        result = model.generate_text(prompt=prompt)
        return jsonify({"plan": result.strip(), "days": days})
    except Exception as e:
        log.exception("Meal plan generation error")
        return jsonify({"error": str(e)}), 500


@app.route("/api/health")
def health():
    """Simple liveness probe."""
    return jsonify({
        "status":    "ok",
        "model":     WATSONX_MODEL,
        "agent":     AGENT_NAME,
        "timestamp": datetime.now().isoformat(),
    })


# ── Entry point ───────────────────────────────────────────────
if __name__ == "__main__":
    port  = int(os.getenv("FLASK_PORT", 5000))
    debug = os.getenv("FLASK_DEBUG", "True").lower() == "true"
    log.info("Starting %s on port %d  (debug=%s)", AGENT_NAME, port, debug)
    app.run(host="0.0.0.0", port=port, debug=debug)
