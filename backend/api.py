from flask import Flask, request, jsonify
from flask_cors import CORS

# Import your rule engine
from appp import rule_based_predict

app = Flask(__name__)
CORS(app)  # Allow frontend (React) to connect


# 🔹 Optional: test route
@app.route("/health", methods=["GET"])
def health():
    return jsonify({"status": "online"})

@app.route("/", methods=["GET"])
def home():
    return "✅ API is running"


# 🔹 Main prediction route
@app.route("/predict", methods=["POST"])
def predict_api():
    try:
        data = request.get_json()

        if not data or "code" not in data:
            return jsonify({"error": "No code provided"}), 400

        code = data["code"]

        if not code.strip():
            return jsonify({"error": "Empty code"}), 400

        # 🔥 Call your model
        result = rule_based_predict(code)

        # 🔥 Return structured JSON (BEST PRACTICE)
        return jsonify({
            "class": result["predicted_class"],
            "confidence": result["confidence"],
            "probs": result["all_probs"],
            "rules": result["fired_rules"]
        })

    except Exception as e:
        return jsonify({
            "error": str(e)
        }), 500


# 🔹 Run server
if __name__ == "__main__":
    print("🚀 Starting API server...")
    print("📍 http://127.0.0.1:5000")
    app.run(debug=True, port=5000)