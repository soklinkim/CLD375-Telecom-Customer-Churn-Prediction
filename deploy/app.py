"""
Telco Customer Churn Prediction API  (Flask)
Endpoints:
  GET  /               -> web form (browser demo)
  GET  /health         -> service + model status
  GET  /model-info     -> features, allowed values, test metrics
  POST /predict        -> one customer (JSON object)
  POST /predict_batch  -> many customers (JSON list)
"""
import json, logging
import joblib
import pandas as pd
from flask import Flask, request, jsonify, render_template

logging.basicConfig(level=logging.INFO, format="%(asctime)s %(levelname)s %(message)s")
log = logging.getLogger("churn-api")

app = Flask(__name__)
model = joblib.load("churn_model.pkl")
META = json.load(open("model_meta.json"))
NUM, CAT, ALLOWED = META["num_features"], META["cat_features"], META["allowed_values"]
FEATURES = NUM + CAT
log.info("Model loaded: %s", META["model_name"])


def validate(record):
    """Return (clean_record, errors)."""
    if not isinstance(record, dict):
        return None, ["Each customer must be a JSON object"]
    errors, clean = [], {}
    for f in NUM:
        if f not in record or record[f] in ("", None):
            errors.append(f"Missing numeric field '{f}'"); continue
        try:
            v = float(record[f])
        except (TypeError, ValueError):
            errors.append(f"'{f}' must be a number, got '{record[f]}'"); continue
        if v < 0:
            errors.append(f"'{f}' cannot be negative")
        clean[f] = v
    for f in CAT:
        if f not in record or record[f] in ("", None):
            errors.append(f"Missing field '{f}'. Allowed: {ALLOWED[f]}"); continue
        v = str(record[f]).strip()
        if v not in ALLOWED[f]:
            errors.append(f"Invalid value '{v}' for '{f}'. Allowed: {ALLOWED[f]}")
        clean[f] = v
    return clean, errors


def run_model(records):
    X = pd.DataFrame(records)[FEATURES]
    probs = model.predict_proba(X)[:, 1]
    out = []
    for p in probs:
        p = float(p)
        out.append({
            "prediction": "Churn" if p >= 0.5 else "Stay",
            "churn_value": int(p >= 0.5),
            "churn_probability": round(p, 4),
            "risk_level": "High" if p >= 0.7 else "Medium" if p >= 0.4 else "Low",
        })
    return out


@app.get("/")
def home():
    return render_template("index.html", allowed=ALLOWED, model_name=META["model_name"])


@app.get("/health")
def health():
    return jsonify(status="ok", model_loaded=model is not None, model=META["model_name"])


@app.get("/model-info")
def model_info():
    return jsonify(META)


@app.post("/predict")
def predict():
    data = request.get_json(silent=True)
    if data is None:
        return jsonify(error="Request body must be valid JSON (Content-Type: application/json)"), 400
    clean, errors = validate(data)
    if errors:
        return jsonify(error="Invalid input", details=errors), 400
    try:
        result = run_model([clean])[0]
    except Exception as e:
        log.exception("Prediction failed")
        return jsonify(error=f"Prediction failed: {e}"), 500
    log.info("predict -> %s (%.3f)", result["prediction"], result["churn_probability"])
    return jsonify(input=clean, **result)


@app.post("/predict_batch")
def predict_batch():
    data = request.get_json(silent=True)
    if not isinstance(data, list) or not data:
        return jsonify(error="Body must be a non-empty JSON list of customers"), 400
    cleaned, all_errors = [], {}
    for i, rec in enumerate(data):
        c, errs = validate(rec)
        if errs:
            all_errors[f"row_{i}"] = errs
        cleaned.append(c)
    if all_errors:
        return jsonify(error="Invalid input", details=all_errors), 400
    return jsonify(count=len(cleaned), predictions=run_model(cleaned))


@app.errorhandler(404)
def not_found(_):
    return jsonify(error="Endpoint not found. Use /, /health, /model-info, /predict, /predict_batch"), 404


@app.errorhandler(405)
def bad_method(_):
    return jsonify(error="Method not allowed. /predict and /predict_batch require POST"), 405


if __name__ == "__main__":
    app.run(host="0.0.0.0", port=5000)
