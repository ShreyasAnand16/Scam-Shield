import os
from datetime import datetime
import requests
from groq import Groq
from fastapi import FastAPI, Request, Query
from fastapi.responses import PlainTextResponse

app = FastAPI()

VERIFY_TOKEN = "scamshield_verify_2026"

def analyze_scam(message_text: str) -> str:
    api_key = os.environ.get("GROQ_API_KEY")
    if not api_key:
        return "ERROR: GROQ_API_KEY is missing in Render Environment Variables."

    client = Groq(api_key=api_key)
    current_date = datetime.now().strftime("%B %d, %Y")
    prompt = f"""You are 'ScamShield AI', a WhatsApp cyber-safety assistant for Indian families. Today is {current_date}.
Analyze the forwarded message below. Keep the reply concise and plain text only (under 120 words, no emojis or special symbols).

Scoring Rules:
- Fake urgency, suspicious links, lottery/prize offers, or requests for OTP/PIN/Aadhaar/money -> SCORE 85 to 98.
- Normal personal message from family/friends -> SCORE 5 to 15.

Output strictly in this format:
VERDICT: [HIGH-RISK SCAM / SUSPICIOUS / SAFE] ([SCORE]%)
KEY FINDINGS:
1. [1 short sentence on why it is dangerous or safe]
2. [1 short sentence on the red flag or verification check]
NEXT STEPS:
1. [1 short calm instruction; mention calling 1930 Cyber Crime Helpline if high-risk/suspicious]

Message: {message_text}"""

    available_models = [m.id for m in client.models.list().data]
    chat_models = [
        m for m in available_models
        if ("llama" in m or "qwen" in m or "gemma" in m)
        and "whisper" not in m and "guard" not in m and "tts" not in m
    ]
    large_models = [m for m in chat_models if "70b" in m or "32b" in m]
    model_name = large_models[0] if large_models else chat_models[0]

    res = client.chat.completions.create(
        model=model_name,
        messages=[{"role": "user", "content": prompt}],
        max_tokens=300,
        temperature=0.1
    )
    return res.choices[0].message.content.strip()

def send_whatsapp_reply(to_number: str, text: str):
    meta_token = os.environ.get("META_ACCESS_TOKEN", "").strip()
    phone_number_id = os.environ.get("META_PHONE_NUMBER_ID", "").strip()
    url = "".join(["https://", "graph.", "facebook.com", "/v21.0/", phone_number_id, "/messages"])


    headers = {
        "Authorization": f"Bearer {meta_token}",
        "Content-Type": "application/json"
    }
    payload = {
        "messaging_product": "whatsapp",
        "to": to_number,
        "type": "text",
        "text": {"body": text}
    }
    r = requests.post(url, headers=headers, json=payload)
    print("META API STATUS:", r.status_code, r.text, flush=True)

@app.get("/")
def home():
    return {"status": "ScamShield Meta WhatsApp Bot is live!"}

@app.get("/webhook")
async def verify_webhook(
    hub_mode: str = Query(None, alias="hub.mode"),
    hub_verify_token: str = Query(None, alias="hub.verify_token"),
    hub_challenge: str = Query(None, alias="hub.challenge")
):
    if hub_mode == "subscribe" and hub_verify_token == VERIFY_TOKEN:
        return PlainTextResponse(content=hub_challenge, status_code=200)
    return PlainTextResponse(content="Verification failed", status_code=403)

@app.post("/webhook")
async def receive_message(request: Request):
    data = await request.json()
    print("INCOMING WEBHOOK DATA:", data, flush=True)
    try:
        entry = data["entry"][0]["changes"][0]["value"]
        if "messages" in entry:
            msg = entry["messages"][0]
            sender = msg["from"]
            if msg["type"] == "text":
                user_text = msg["text"]["body"]
                report = analyze_scam(user_text)
                reply = f"ScamShield AI Security Report\n\n{report}\n\nEmergency Cyber Helpline: 1930"
                send_whatsapp_reply(sender, reply)
    except Exception as e:
        print("WEBHOOK ERROR:", str(e), flush=True)
    return {"status": "ok"}
