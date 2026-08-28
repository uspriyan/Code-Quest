from flask import Flask, jsonify, request
from flask_cors import CORS
import oracledb
import requests
import json

# Automatically convert Oracle LOBs to Python strings
oracledb.defaults.fetch_lobs = False

app = Flask(__name__)
CORS(app)

DB_USER = "USP"
DB_PASSWORD = "211916"
DB_DSN = "localhost:1521/XE"

# ==============================================================================
# GOOGLE AI STUDIO (GEMINI) API KEY PLACEHOLDER
# Replace "INCLUDE YOUR API HERE" with your actual Google AI Studio API key
# ==============================================================================
GEMINI_API_KEY = "AQ.Ab8RN6Jh3BLeftUeAwIE7Wrahmvrqw_C1cTPDj70yJwgycY0Hw"

# HARDCODED FALLBACK QUIZZES (Used if API fails, times out, or has no key)
FALLBACK_QUIZZES = {
    "system_design": [
        {
            "id": 1,
            "question": "Which strategy best mitigates the 'thundering herd' problem in a high-traffic cache system?",
            "options": [
                "Cache Aside with Mutex Lock / Probabilistic Early Expiration",
                "Increasing TTL to 24 hours",
                "Round-robin DNS routing",
                "Horizontal database sharding"
            ],
            "correct": 0,
            "explanation": "Using mutex locks or probabilistic early expiration ensures only one worker process recomputes the cache key when it expires."
        },
        {
            "id": 2,
            "question": "What fundamental trade-off does the CAP theorem describe during a network partition?",
            "options": [
                "Latency vs Throughput",
                "Consistency vs Availability",
                "Security vs Scalability",
                "ACID vs BASE"
            ],
            "correct": 1,
            "explanation": "When a network partition (P) occurs, a distributed database must choose between returning consistent data (C) or remaining available (A)."
        }
    ],
    "full_stack": [
        {
            "id": 1,
            "question": "In React, what primary issue causes a 'stale closure' inside a useEffect hook?",
            "options": [
                "Omitting referenced state variables from the dependency array",
                "Using Redux instead of Context API",
                "Rendering asynchronous promises directly in JSX",
                "Mutating state directly inside standard handlers"
            ],
            "correct": 0,
            "explanation": "Functions inside useEffect capture state variables from the specific render cycle. Missing dependencies cause old state references to persist."
        },
        {
            "id": 2,
            "question": "Which HTTP security header prevents unauthorized inline JavaScript execution to defend against XSS?",
            "options": [
                "Access-Control-Allow-Origin",
                "Content-Security-Policy",
                "X-Frame-Options",
                "Strict-Transport-Security"
            ],
            "correct": 1,
            "explanation": "Content-Security-Policy (CSP) allows server administrators to restrict dynamic script execution and external domain calls."
        }
    ],
    "machine_learning": [
        {
            "id": 1,
            "question": "Which technique is specifically designed to mitigate exploding gradients during neural network backpropagation?",
            "options": [
                "L2 Regularization",
                "Gradient Clipping",
                "Batch Normalization with zero variance",
                "Dropout"
            ],
            "correct": 1,
            "explanation": "Gradient clipping caps large gradient values during training to prevent numerical overflow and unstable weight updates."
        },
        {
            "id": 2,
            "question": "Which evaluation metric is best suited for medical diagnosis models where false negatives carry severe consequences?",
            "options": [
                "Precision",
                "Recall (Sensitivity)",
                "Accuracy",
                "R-Squared"
            ],
            "correct": 1,
            "explanation": "Recall measures the proportion of actual positive cases correctly identified, minimizing dangerous false negatives."
        }
    ]
}

def get_db_connection():
    return oracledb.connect(user=DB_USER, password=DB_PASSWORD, dsn=DB_DSN)

@app.route('/api/login', methods=['POST'])
def login():
    data = request.json or {}
    username = data.get('username')
    password = data.get('password')

    try:
        conn = get_db_connection()
        cursor = conn.cursor()

        # 1. Fetch User Profile
        cursor.execute("SELECT USER_ID, WARRIOR_NAME, WARRIOR_CLASS, WARRIOR_LEVEL, WARRIOR_EXP, AVATAR_URL FROM SF_USERS WHERE USERNAME = :1 AND PASSWORD = :2", (username, password))
        user_row = cursor.fetchone()
        
        if not user_row:
            return jsonify({"error": "Invalid credentials"}), 401

        user_id = user_row[0]
        user_profile = {
            "id": user_row[0], "warriorName": user_row[1], "warriorClass": user_row[2],
            "warriorLevel": user_row[3], "warriorExp": user_row[4], "avatarUrl": user_row[5]
        }

        # 2. Fetch Arsenal
        cursor.execute("SELECT WEAPON_NAME, SKILL_CATEGORY, RARITY, DESCRIPTION, UNLOCK_CONDITION FROM SF_ARSENAL WHERE USER_ID = :1", (user_id,))
        arsenal = [{"name": r[0], "category": r[1], "rarity": r[2], "description": str(r[3] or ''), "unlock": r[4]} for r in cursor.fetchall()]

        # 3. Fetch Forged Artifacts
        cursor.execute("SELECT ARTIFACT_ID, TITLE, DESCRIPTION, TAGS, TO_CHAR(CREATION_DATE, 'YYYY-MM-DD'), VERIFIED FROM SF_ARTIFACTS WHERE USER_ID = :1", (user_id,))
        artifacts = [{"id": r[0], "title": r[1], "description": str(r[2] or ''), "tags": r[3].split(',') if r[3] else [], "date": r[4], "verified": bool(r[5])} for r in cursor.fetchall()]

        # 4. Fetch Combat History
        cursor.execute("SELECT HISTORY_ID, TITLE, TAGS, TO_CHAR(COMPLETION_DATE, 'YYYY-MM-DD'), VERIFIED FROM SF_COMBAT_HISTORY WHERE USER_ID = :1", (user_id,))
        combat_history = [{"id": r[0], "title": r[1], "tags": r[2].split(',') if r[2] else [], "date": r[3], "verified": bool(r[4])} for r in cursor.fetchall()]

        cursor.close()
        conn.close()

        return jsonify({
            "user": user_profile, 
            "arsenal": arsenal,
            "artifacts": artifacts,
            "combatHistory": combat_history
        })

    except Exception as e:
        return jsonify({"error": str(e)}), 500

@app.route('/api/bosses', methods=['GET'])
def get_bosses():
    try:
        conn = get_db_connection()
        cursor = conn.cursor()
        
        cursor.execute("SELECT BOSS_ID, NAME, TITLE, BOSS_LEVEL, HP, MAX_HP, ATK, ELEMENT, DESCRIPTION FROM SF_BOSSES")
        bosses = []
        for row in cursor.fetchall():
            boss_id = row[0]
            
            tc_cursor = conn.cursor()
            tc_cursor.execute("SELECT TEST_INPUT, EXPECTED_OUTPUT FROM SF_TEST_CASES WHERE BOSS_ID = :1 ORDER BY TEST_ID", (boss_id,))
            test_cases = [{"input": tc[0], "expected": tc[1]} for tc in tc_cursor.fetchall()]
            tc_cursor.close()

            raw_desc = row[8]
            desc_text = raw_desc.read() if hasattr(raw_desc, 'read') else str(raw_desc or '')

            bosses.append({
                "id": boss_id, "name": row[1], "title": row[2], "level": row[3],
                "hp": row[4], "maxHp": row[5], "atk": row[6], "element": row[7],
                "description": desc_text, "testCases": test_cases
            })
            
        cursor.close()
        conn.close()
        return jsonify(bosses)
    except Exception as e:
        return jsonify({"error": str(e)}), 500

@app.route('/api/quiz', methods=['POST'])
def generate_quiz():
    data = request.json or {}
    dept = data.get('department', 'system_design').lower().replace(' ', '_')
    if dept not in FALLBACK_QUIZZES:
        dept = 'system_design'

    # Attempt Gemini API generation if key is provided
    if GEMINI_API_KEY and GEMINI_API_KEY != "AQ.Ab8RN6Jh3BLeftUeAwIE7Wrahmvrqw_C1cTPDj70yJwgycY0Hw":
        try:
            prompt = f"""Generate a 3-question multiple choice technical quiz for {dept.replace('_', ' ').title()}.
Return STRICTLY a JSON array without markdown syntax or prose:
[
  {{
    "id": 1,
    "question": "Question text?",
    "options": ["Option 0", "Option 1", "Option 2", "Option 3"],
    "correct": 0,
    "explanation": "Why option 0 is correct."
  }}
]
Ensure 'correct' is the integer index (0-3) of the right answer."""

            url = f"https://generativelanguage.googleapis.com/v1beta/models/gemini-1.5-flash:generateContent?key={GEMINI_API_KEY}"
            headers = {'Content-Type': 'application/json'}
            payload = {"contents": [{"parts": [{"text": prompt}]}]}

            res = requests.post(url, json=payload, headers=headers, timeout=5)
            if res.status_code == 200:
                res_data = res.json()
                raw_text = res_data['candidates'][0]['content']['parts'][0]['text']
                cleaned_text = raw_text.replace('```json', '').replace('```', '').strip()
                quiz_data = json.loads(cleaned_text)
                return jsonify({"quiz": quiz_data, "source": "gemini_ai"})
        except Exception as err:
            print(f"Gemini API generation failed: {err}. Loading fallback vault.")

    # Return local hardcoded values if API fails or key is default
    return jsonify({"quiz": FALLBACK_QUIZZES[dept], "source": "fallback_vault"})

if __name__ == '__main__':
    app.run(debug=True, port=5000)