import re
import numpy as np
from io import BytesIO
from datetime import datetime
import streamlit as st
from groq import Groq
from gtts import gTTS
from PIL import Image
from rapidocr_onnxruntime import RapidOCR

st.set_page_config(page_title="ScamShield AI", layout="wide")

# Initialize Groq client & lightweight OCR reader
client = Groq(api_key=st.secrets["GROQ_API_KEY"])

@st.cache_resource
def load_ocr():
    return RapidOCR()

ocr_engine = load_ocr()

# Header Banner
st.markdown("""
<div style="background:linear-gradient(135deg,#0f172a,#1e3a8a);color:white;padding:24px;border-radius:14px;margin-bottom:20px;">
    <span style="font-size:12px;font-weight:700;color:#93c5fd;letter-spacing:0.05em;">SCAMSHIELD AI • GLF AI OLYMPIAD LEVEL 2</span>
    <h1 style="margin:6px 0 4px;font-size:28px;color:white;">Scam & Fake Message Shield</h1>
    <p style="margin:0;color:#cbd5e1;font-size:14px;">Multilingual OCR & AI Cyber-Safety Assistant for Indian Families</p>
</div>
""", unsafe_allow_html=True)

col1, col2 = st.columns([5, 7], gap="large")

with col1:
    st.subheader("1. Submit Message or Screenshot")
    language = st.selectbox("Select Explanation & Voice Language", ["English", "Tamil", "Hindi"])

    st.caption("Quick Demo Scenarios:")
    d1, d2, d3 = st.columns(3)
    if "demo_msg" not in st.session_state:
        st.session_state.demo_msg = ""
    if d1.button("Electricity Scam"):
        st.session_state.demo_msg = "URGENT: Your electricity power will be disconnected tonight at 9:30 PM because your previous month bill was not updated. Call 98XXXXXXX immediately."
    if d2.button("Lottery Scam"):
        st.session_state.demo_msg = "Congratulations! You won Rs. 25,00,000 in KBC Lucky Draw! WhatsApp your Aadhaar card photo to claim your prize now."
    if d3.button("Safe Text"):
        st.session_state.demo_msg = "Hi Amma, I reached school safely. Will call you during lunch break!"

    message_text = st.text_area("Paste SMS or WhatsApp Forward", value=st.session_state.demo_msg, height=130)
    uploaded_img = st.file_uploader("Or Upload Screenshot (Optional)", type=["png", "jpg", "jpeg"])
    scan_clicked = st.button("Analyze Threat Level", type="primary", use_container_width=True)

with col2:
    st.subheader("2. AI Security Report")
    if scan_clicked:
        extracted_text = ""
        if uploaded_img:
            img = Image.open(uploaded_img).convert("RGB")
            st.image(img, caption="Uploaded Screenshot", width=280)
            result, _ = ocr_engine(np.array(img))
            if result:
                extracted_text = " ".join([line[1] for line in result])

        combined_message = f"{message_text or ''} {extracted_text}".strip()

        if not combined_message:
            st.warning("Please paste a suspicious message or upload a clear screenshot containing text.")
        else:
            with st.spinner("Analyzing threat patterns..."):
                current_date = datetime.now().strftime("%B %d, %Y")
                prompt = f"""You are 'ScamShield', an expert cyber-safety AI for Indian families. Today is {current_date}.
Analyze the message below and write the report strictly in {language} (if Tamil, write in Tamil script; if Hindi, write in Devanagari script; if English, use simple Indian English).

Scoring Rules:
- If the message has fake urgency (power cut, account blocked), a suspicious link, a lottery/prize offer, or asks for OTP/PIN/Aadhaar/money -> set SCORE between 85 and 98.
- If the message is a normal personal text from family/friends with no links, threats, or money/OTP requests -> set SCORE between 5 and 15.

Output strictly in this format (do NOT put bold ** around SCORE):
SCORE: [number 0 to 100]
### Key Findings:
- 2 clear bullet points explaining why this is dangerous OR why it is safe.
### Next Steps:
- 2 calm instructions (if SCORE is 50 or higher, advise not clicking links and calling 1930 Cyber Crime Helpline; if SCORE is under 30, say no action is needed).

Message: {combined_message}"""

                available_models = [m.id for m in client.models.list().data]
                chat_models = [
                    m for m in available_models
                    if ("llama" in m or "qwen" in m or "gemma" in m or "mixtral" in m)
                    and "whisper" not in m and "guard" not in m and "tts" not in m
                ]
                large_models = [m for m in chat_models if "70b" in m or "32b" in m]
                model_name = large_models[0] if large_models else chat_models[0]

                try:
                    res = client.chat.completions.create(
                        model=model_name,
                        messages=[{"role": "user", "content": prompt}],
                        max_tokens=450,
                        temperature=0.1
                    )
                    raw = res.choices[0].message.content

                    match = re.search(r"SCORE\*{0,2}\s*:\s*\*{0,2}\s*(\d+)", raw, re.IGNORECASE)
                    score = int(match.group(1)) if match else 50
                    report = re.sub(r"\*{0,2}SCORE\*{0,2}\s*:\s*\*{0,2}\s*\d+\*{0,2}\s*", "", raw, flags=re.IGNORECASE).strip()

                    if score >= 70:
                        bg, border, col, label = "#fef2f2", "#fca5a5", "#991b1b", "HIGH-RISK SCAM"
                    elif score >= 30:
                        bg, border, col, label = "#fffbeb", "#fcd34d", "#92400e", "SUSPICIOUS MESSAGE"
                    else:
                        bg, border, col, label = "#ecfdf5", "#6ee7b7", "#065f46", "SAFE MESSAGE"

                    st.markdown(f"""
                    <div style="background:{bg};border:2px solid {border};border-radius:12px;padding:16px;color:{col};margin-bottom:14px;display:flex;justify-content:space-between;align-items:center;">
                        <div><div style="font-size:11px;font-weight:700;">SECURITY VERDICT</div><div style="font-size:20px;font-weight:800;">{label}</div></div>
                        <div style="font-size:26px;font-weight:900;">{score}%</div>
                    </div>
                    """, unsafe_allow_html=True)

                    st.markdown(report)

                    clean_speech = re.sub(r'[#*•-]', '', f"Threat score {score} percent. {report}").strip()
                    lang_map = {"English": ("en", "co.in"), "Tamil": ("ta", "com"), "Hindi": ("hi", "com")}
                    t_lang, t_tld = lang_map[language]
                    tts = gTTS(text=clean_speech, lang=t_lang, tld=t_tld)
                    audio_buf = BytesIO()
                    tts.write_to_fp(audio_buf)
                    st.audio(audio_buf.getvalue(), format="audio/mp3")
                except Exception as e:
                    st.error(f"Error analyzing message: {e}")

    st.info("**Victim of Cyber Fraud?** Act within the Golden Hour — call India's National Cyber Crime Helpline at **1930** or report at **cybercrime.gov.in**.")
