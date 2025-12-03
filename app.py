# app.py
import streamlit as st
import base64
import requests
import json
from PIL import Image
import io

# ===== CONFIG =====
API_URL = "https://<REPLACE_WITH_YOUR_API_GATEWAY_URL>/analyze"  # e.g. https://abc123.execute-api.us-east-1.amazonaws.com/prod/analyze
# ==================

st.set_page_config(page_title="Career Personality Analyzer", layout="centered")
st.title("Career Personality Analyzer")
st.write("Upload a selfie and type 1-4 sentences about yourself. We'll return an MBTI-like personality estimate + recommended roles.")

with st.form("analyze_form"):
    uploaded_file = st.file_uploader("Upload selfie (jpg/png)", type=["jpg","jpeg","png"])
    bio_text = st.text_area("Short bio (1-4 sentences)", max_chars=600, help="E.g. 'I enjoy building backend services, optimizing performance, and mentoring juniors.'")
    submit = st.form_submit_button("Analyze")

if submit:
    if not uploaded_file:
        st.error("Please upload a selfie.")
    elif not bio_text or len(bio_text.strip()) < 10:
        st.error("Please enter a short bio (at least 10 characters).")
    else:
        try:
            # read and show preview
            img_bytes = uploaded_file.read()
            image = Image.open(io.BytesIO(img_bytes)).convert("RGB")
            st.image(image, caption="Uploaded selfie", width=220)

            # convert to base64
            b64 = base64.b64encode(img_bytes).decode("utf-8")
            payload = {"bio": bio_text.strip(), "image_b64": b64}

            with st.spinner("Analyzing... (this may take a few seconds)"):
                r = requests.post(API_URL, json=payload, timeout=60)
                r.raise_for_status()
                result = r.json()

            if result.get("error"):
                st.error("Backend error: " + result.get("error"))
            else:
                # Display structured UI
                st.markdown(f"## {result.get('personality_type', 'Unknown')}")
                st.write(result.get('personality_description', ''))
                st.progress(int(result.get('confidence_score', 0)))
                st.markdown("**Recommended Roles**")
                for role in result.get("recommended_roles", []):
                    st.write("- " + role)
                st.markdown("**Strengths**")
                for s in result.get("strengths", []):
                    st.write("- " + s)
                st.markdown("**Weaknesses / Growth**")
                for w in result.get("weaknesses", []):
                    st.write("- " + w)
                st.markdown("**Notes**")
                st.write(result.get("notes", ""))
                # Optional raw JSON
                if st.checkbox("Show raw JSON"):
                    st.code(json.dumps(result, indent=2))
        except Exception as e:
            st.error(f"Request failed: {e}")
