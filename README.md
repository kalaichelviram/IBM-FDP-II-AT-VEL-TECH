# NutriBot — AI Nutrition Agent
## Powered by IBM Watsonx.ai (Granite) + Python Flask

> A fully-featured, production-ready AI nutrition coach with chat UI,
> meal planning, BMI calculator, calorie dashboard, and family profile support.

---

## 📁 Project Structure

```
nutrition-agent/
├── app.py                   ← Flask backend + API routes
├── agent_instructions.py    ← ✏️  All agent customisation (tone, diet, rules)
├── requirements.txt         ← Python dependencies
├── .env.example             ← Environment variable template
├── .env                     ← Your credentials (DO NOT commit)
├── .gitignore
├── templates/
│   └── index.html           ← Single-page HTML application
└── static/
    ├── css/
    │   └── style.css        ← All styles + dark-mode + responsive
    └── js/
        └── app.js           ← Frontend logic (chat, tabs, API calls)
```

---

## 🚀 Quick Start (Local Development)

### 1 — Prerequisites

| Tool      | Version   |
|-----------|-----------|
| Python    | ≥ 3.11    |
| pip       | latest    |
| Git       | any       |

### 2 — Clone / navigate to project

```bash
cd nutrition-agent
```

### 3 — Create and activate a virtual environment

```bash
# macOS / Linux
python3 -m venv venv
source venv/bin/activate

# Windows (PowerShell)
python -m venv venv
.\venv\Scripts\Activate.ps1
```

### 4 — Install dependencies

```bash
pip install -r requirements.txt
```

### 5 — Configure environment variables

```bash
cp .env.example .env
```

Open `.env` in any editor and fill in:

| Variable             | Where to get it                                                                 |
|----------------------|---------------------------------------------------------------------------------|
| `IBM_API_KEY`        | [IBM Cloud → Manage → Access (IAM) → API keys](https://cloud.ibm.com/iam/apikeys) |
| `WATSONX_PROJECT_ID` | Watsonx.ai Studio → Project → Manage → General → Project ID                   |
| `WATSONX_URL`        | Default `https://us-south.ml.cloud.ibm.com` (change region if needed)          |
| `WATSONX_MODEL_ID`   | e.g. `ibm/granite-3-8b-instruct` (see supported models below)                  |
| `FLASK_SECRET_KEY`   | Any long random string (e.g. run `python -c "import secrets; print(secrets.token_hex(32))"`) |

### 6 — Run the app

```bash
python app.py
```

Open your browser at **http://localhost:5000**

---

## 🔑 IBM Credentials Setup (Step-by-Step)

### Get IBM API Key
1. Go to https://cloud.ibm.com
2. Sign in → top-right menu → **Manage** → **Access (IAM)**
3. Left sidebar → **API keys** → **Create an IBM Cloud API key**
4. Copy the key (shown only once!)

### Get Watsonx.ai Project ID
1. Go to https://dataplatform.cloud.ibm.com/wx
2. Open your project (or create a new one)
3. Click **Manage** tab → **General** → copy the **Project ID**

### Supported Granite Models

| Model ID                        | Best For                               |
|---------------------------------|----------------------------------------|
| `ibm/granite-3-8b-instruct`     | Fast, efficient (recommended)          |
| `ibm/granite-13b-instruct-v2`   | Higher quality, slightly slower        |
| `ibm/granite-20b-multilingual`  | Multilingual (Hindi/Hinglish support)  |

---

## ✏️ Customising the Agent (AGENT_INSTRUCTIONS)

All agent behaviour is centralised in **`agent_instructions.py`**.
You never need to touch `app.py` for customisation.

| Section | What to Edit |
|---------|-------------|
| `AGENT_NAME` | Bot display name |
| `AGENT_PERSONA` | Tone, communication style |
| `DIET_SPECIALIZATIONS` | Add/remove diet domains |
| `INDIAN_FOOD_CONTEXT` | Add more local food knowledge |
| `RESPONSE_STYLE` | Formatting rules (emojis, bullets, etc.) |
| `SAFETY_RULES` | Medical disclaimers and guardrails |
| `FAMILY_PROFILE_INSTRUCTIONS` | Multi-member advice logic |
| `CALORIE_ANALYSIS_INSTRUCTIONS` | Serving sizes, RDA references |
| `LANGUAGE_INSTRUCTIONS` | Language handling (Hinglish etc.) |
| `AGENT_CAPABILITIES` | Feature list shown in system prompt |

**Example: Change the agent persona to be more formal:**
```python
# agent_instructions.py
AGENT_PERSONA = (
    "You are NutriBot, a professional clinical nutrition advisor. "
    "Use precise, evidence-based language and cite ICMR guidelines."
)
```

---

## 🌐 API Endpoints

| Method | Endpoint        | Description                  |
|--------|----------------|------------------------------|
| GET    | `/`            | Serve the web application    |
| POST   | `/api/chat`    | Chat with the Granite model  |
| POST   | `/api/bmi`     | Calculate BMI (Indian scale) |
| POST   | `/api/calories`| TDEE / calorie calculator    |
| POST   | `/api/meal-plan`| Generate AI meal plan       |
| GET    | `/api/health`  | Health check / liveness probe|

### Example: `/api/chat`
```json
POST /api/chat
{
  "message": "Give me a diabetic-friendly Indian breakfast plan",
  "history": [],
  "family_profile": null
}
```
Response:
```json
{
  "reply": "Here's a diabetic-friendly Indian breakfast plan...",
  "timestamp": "09:45"
}
```

### Example: `/api/meal-plan`
```json
POST /api/meal-plan
{
  "preferences": "diabetic-friendly vegetarian",
  "calories": 1800,
  "days": 3,
  "family_profile": null
}
```

---

## ☁️ Deployment Options

### Option A — Gunicorn (Linux/macOS Production)

```bash
pip install gunicorn
gunicorn -w 2 -b 0.0.0.0:5000 app:app
```

### Option B — IBM Code Engine

1. Install IBM Cloud CLI + Code Engine plugin:
   ```bash
   ibmcloud plugin install code-engine
   ```
2. Build and push Docker image:
   ```bash
   docker build -t nutribot .
   docker tag nutribot icr.io/<your-namespace>/nutribot:latest
   docker push icr.io/<your-namespace>/nutribot:latest
   ```
3. Deploy:
   ```bash
   ibmcloud ce app create \
     --name nutribot \
     --image icr.io/<your-namespace>/nutribot:latest \
     --env IBM_API_KEY=<key> \
     --env WATSONX_PROJECT_ID=<id>
   ```

### Option C — Docker (local / any cloud)

Create a `Dockerfile`:
```dockerfile
FROM python:3.11-slim
WORKDIR /app
COPY requirements.txt .
RUN pip install --no-cache-dir -r requirements.txt
COPY . .
EXPOSE 5000
CMD ["gunicorn", "-w", "2", "-b", "0.0.0.0:5000", "app:app"]
```

```bash
docker build -t nutribot .
docker run -p 5000:5000 --env-file .env nutribot
```

### Option D — Render / Railway / Heroku

1. Push to GitHub
2. Connect repo to your platform
3. Set environment variables in the platform dashboard
4. Deploy (no changes needed to code)

---

## 🔒 Security Notes

- **Never** commit `.env` to Git (it's in `.gitignore`)
- The `FLASK_SECRET_KEY` is used for session signing — keep it secret in production
- In production set `FLASK_DEBUG=False`
- Consider adding rate limiting (`flask-limiter`) for public deployments

---

## 🛠️ Troubleshooting

| Error | Fix |
|-------|-----|
| `IBM_API_KEY and WATSONX_PROJECT_ID must be set` | Check your `.env` file |
| `403 Forbidden` from Watsonx | Verify your API key has Watsonx.ai access |
| `404 model not found` | Check `WATSONX_MODEL_ID` spelling |
| `ModuleNotFoundError` | Run `pip install -r requirements.txt` in the venv |
| Port already in use | Change `FLASK_PORT=5001` in `.env` |

---

## 📄 License

MIT — Free for personal and commercial use.

---

*Made with ❤️ using IBM Watsonx.ai (Granite) + Flask*
