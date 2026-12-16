import os
import re
from io import BytesIO
from datetime import datetime
import requests
from PIL import Image
import pytesseract
from groq import Groq
from fastapi import FastAPI, Form
from fastapi.responses import Response

app = FastAPI()
client = Groq(api_key=os.environ.get("GROQ_API_KEY"))

def analyze_scam(message_text: str) -> str:
    current_date = datetime.now().strftime("%B %d, %Y")
    prompt = f"""You are 'ScamShield AI', a WhatsApp cyber-safety assistant for Indian families. Today is {current_date}.
Analyze the forwarded message below. Keep the reply short, clear, and WhatsApp-friendly (under 120 words).

Scoring Rules:
- Fake urgency, suspicious links, lottery/prize offers, or requests for OTP/PIN/Aadhaar/money -> SCORE 85 to 98.
- Normal personal text from family/friends -> SCORE 5 to 15.

Output strictly in this format:
VERDICT: [HIGH-RISK SCAM / SUSPICIOUS / SAFE] ([SCORE]%)
KEY FINDINGS:
• [1 short bullet on why it is dangerous or safe]
• [1 short bullet on the red flag or verification check]
NEXT STEPS:
• [1 short calm instruction; mention calling 1930 Cyber Crime Helpline if high-risk/suspicious]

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

@app.post("/whatsapp")
async def whatsapp_webhook(
    Body: str = Form(""),
    NumMedia: int = Form(0),
    MediaUrl0: str = Form(None)
):
    extracted_text = ""
    if NumMedia > 0 and MediaUrl0:
        try:
            img_data = requests.get(MediaUrl0).content
            img = Image.open(BytesIO(img_data)).convert("RGB")
            extracted_text = pytesseract.image_to_string(img).strip()
        except Exception:
            extracted_text = ""

    combined = f"{Body} {extracted_text}".strip()
    if not combined:
        reply_text = "*ScamShield AI*: Forward any suspicious SMS, WhatsApp text, or screenshot here to check if it is a scam!"
    else:
        ai_report = analyze_scam(combined)
        reply_text = f"*ScamShield AI Security Report*\n\n{ai_report}\n\n_Emergency Cyber Helpline: 1930_"

    # Return TwiML XML response so WhatsApp delivers the reply immediately
    xml_response = f"""<?xml version="1.0" encoding="UTF-8"?>
<Response>
    <Message>{reply_text}</Message>
</Response>"""
    return Response(content=xml_response, media_type="application/xml")
