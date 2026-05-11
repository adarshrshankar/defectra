from flask import Flask, request, jsonify
from flask_cors import CORS

# Import the hybrid engine (rename app_hybrid.py → appp_hybrid.py or adjust as needed)
from app_hybrid import ensemble_predict

app = Flask(__name__)
CORS(app)


@app.route("/health", methods=["GET"])
def health():
    return jsonify({"status": "online"})

@app.route("/", methods=["GET"])
def home():
    return "✅ API is running"


@app.route("/predict", methods=["POST"])
def predict_api():
    try:
        data = request.get_json()

        if not data or "code" not in data:
            return jsonify({"error": "No code provided"}), 400

        code = data["code"]

        if not code.strip():
            return jsonify({"error": "Empty code"}), 400

        result = ensemble_predict(code)

        # Log source to terminal only — frontend never sees it
        source = result.get("source", "rule")
        model_cls  = result.get("model_result", {}) or {}
        rule_cls   = result.get("rule_result",  {}) or {}
        print(f"[PREDICT] class={result['predicted_class']} conf={result['confidence']:.3f} source={source}")
        if model_cls:
            print(f"          model={model_cls.get('predicted_class')} ({model_cls.get('confidence', 0):.3f})")
        if rule_cls:
            print(f"          rule ={rule_cls.get('predicted_class')} ({rule_cls.get('confidence', 0):.3f})")

        # Same JSON shape as before — frontend unchanged
        return jsonify({
            "class":      result["predicted_class"],
            "confidence": result["confidence"],
            "probs":      result["all_probs"],
            "rules":      result["fired_rules"],
        })

    except Exception as e:
        return jsonify({"error": str(e)}), 500


if __name__ == "__main__":
    print("🚀 Starting API server...")
    print("📍 http://127.0.0.1:5000")
    app.run(debug=True, port=5000)
