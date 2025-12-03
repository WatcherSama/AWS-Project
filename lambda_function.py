# lambda_function.py
import json
import os
import base64
import boto3
import re
from botocore.exceptions import ClientError

# Clients (Lambda IAM role must allow these)
rekognition = boto3.client("rekognition")
s3 = boto3.client("s3")

# Bedrock runtime client name in boto3 may differ by environment;
# in newer AWS SDKs it's 'bedrock-runtime' or 'bedrock'. We'll attempt both.
def get_bedrock_client():
    try:
        return boto3.client("bedrock-runtime")
    except Exception:
        try:
            return boto3.client("bedrock")
        except Exception:
            return None

bedrock_client = get_bedrock_client()

# Environment
S3_BUCKET = os.environ.get("S3_BUCKET")  # optional
BEDROCK_MODEL_ID = os.environ.get("BEDROCK_MODEL_ID", "amazon.j1.large")
OPENAI_API_KEY = os.environ.get("OPENAI_API_KEY")  # optional fallback

# === Utility functions ===
def detect_emotions_from_bytes(image_bytes):
    try:
        resp = rekognition.detect_faces(Image={'Bytes': image_bytes}, Attributes=['DEFAULT'])
        faces = resp.get('FaceDetails', [])
        if not faces:
            return {}
        face = faces[0]
        emotions = {e['Type'].lower(): round(e['Confidence']/100.0, 2) for e in face.get('Emotions', [])}
        return emotions
    except ClientError as e:
        return {}

def build_prompt(bio, emotions):
    # System + few-shot (compact)
    few_shots = """
FEW_SHOT_1:
BIO: "I enjoy optimizing systems and building clean reusable code. I like researching algorithms and mentoring juniors."
EMOTIONS: {"neutral": 0.7, "happy": 0.2, "surprised": 0.1}
OUTPUT: {"personality_type":"INTJ - Strategist","personality_description":"Analytical long-term planner who prefers structured problem-solving and independent deep work.","recommended_roles":["Software Engineer - Backend","ML Engineer","SRE","Algorithm Engineer"],"strengths":["Analytical thinking","Long-term planning","High technical focus","Systems design"],"weaknesses":["May avoid rapid social collaboration","Tendency to over-engineer","Needs practice with quick stakeholder communication"],"confidence_score":88,"notes":"Bio emphasizes optimization, algorithms, and mentoring."}

FEW_SHOT_2:
BIO: "I love designing user flows, prototyping interfaces, and talking to users. I enjoy collaboration and fast iterations."
EMOTIONS: {"happy": 0.6, "neutral": 0.3}
OUTPUT: {"personality_type":"ENFP - Collaborator","personality_description":"People-oriented creative who excels at ideation, user empathy, and cross-functional collaboration.","recommended_roles":["Product Designer","UX Researcher","Product Manager","Growth PM"],"strengths":["User empathy","Rapid prototyping","Strong communication","Creative ideation"],"weaknesses":["May deprioritize documentation","Can get distracted by many ideas"],"confidence_score":82,"notes":"Bio shows strong UX focus and collaboration; emotion shows positive affect."}
"""
    instruction = f"""
You are an expert career coach and personality analyst. Output ONLY valid JSON that matches exactly this schema:
{{
  "personality_type": "string",
  "personality_description": "string",
  "recommended_roles": ["string"],
  "strengths": ["string"],
  "weaknesses": ["string"],
  "confidence_score": 0-100,
  "notes": "string"
}}

Use the BIO and EMOTION_HINTS below. Use emotions only to adjust tone (do not infer age, gender, race, or other sensitive attributes). If bio is brief, produce best-effort. Keep strengths/weaknesses concise.

BIO: \"\"\"{bio}\"\"\"
EMOTION_HINTS: {json.dumps(emotions)}

{few_shots}

Return only the JSON object and nothing else.
"""
    return instruction

def call_bedrock(prompt):
    if bedrock_client is None:
        return None, "bedrock_client_missing"
    try:
        # many bedrock runtimes expect JSON body; adapt as necessary for your SDK version
        response = bedrock_client.invoke_model(
            modelId=BEDROCK_MODEL_ID,
            contentType='application/json',
            accept='application/json',
            body=json.dumps({"input": prompt}).encode('utf-8')
        )
        # response['body'] is a streaming object in many SDKs
        body_bytes = response['body'].read() if hasattr(response['body'], 'read') else response['body']
        text = body_bytes.decode('utf-8') if isinstance(body_bytes, (bytes, bytearray)) else str(body_bytes)
        return text, None
    except Exception as e:
        return None, str(e)

def call_openai_fallback(prompt):
    # optional fallback if Bedrock isn't available. Requires OPENAI_API_KEY.
    try:
        import openai
        openai.api_key = OPENAI_API_KEY
        resp = openai.Completion.create(
            engine="text-davinci-003",
            prompt=prompt,
            max_tokens=600,
            temperature=0.2
        )
        return resp.choices[0].text, None
    except Exception as e:
        return None, str(e)

def extract_json(text):
    # attempt to extract first {...} JSON occurrence
    if not text:
        return None
    start = text.find("{")
    end = text.rfind("}") + 1
    if start == -1 or end == -1:
        return None
    try:
        return json.loads(text[start:end])
    except json.JSONDecodeError:
        # try minor cleanup: replace single quotes -> double quotes (risky), remove trailing commas
        cleaned = text[start:end]
        cleaned = re.sub(r",\s*}", "}", cleaned)
        cleaned = re.sub(r",\s*]", "]", cleaned)
        cleaned = cleaned.replace("'", '"')
        try:
            return json.loads(cleaned)
        except Exception:
            return None

# === Lambda handler ===
def lambda_handler(event, context):
    try:
        # Expect proxy integration with JSON body
        body = event.get('body')
        if event.get('isBase64Encoded'):
            body = base64.b64decode(body).decode('utf-8')
        data = json.loads(body) if isinstance(body, str) else (body or {})
        bio = data.get('bio', '').strip()
        image_b64 = data.get('image_b64')
        if not bio or not image_b64:
            return {"statusCode": 400, "body": json.dumps({"error": "Missing 'bio' or 'image_b64' in body"})}

        image_bytes = base64.b64decode(image_b64)

        # Optional: store selfie in S3
        if S3_BUCKET:
            key = f"selfies/{context.aws_request_id}.jpg"
            try:
                s3.put_object(Bucket=S3_BUCKET, Key=key, Body=image_bytes, ContentType='image/jpeg')
            except Exception:
                pass

        # Rekognition emotions
        emotions = detect_emotions_from_bytes(image_bytes)

        # Build prompt
        prompt = build_prompt(bio, emotions)

        # Call Bedrock
        bedrock_text, bedrock_err = call_bedrock(prompt)
        model_output_text = bedrock_text

        # If bedrock failed and OPENAI_API_KEY present, fallback
        if not model_output_text and OPENAI_API_KEY:
            openai_text, openai_err = call_openai_fallback(prompt)
            model_output_text = openai_text
            fallback_used = "openai" if openai_text else None
        else:
            fallback_used = None

        # If no model output, return error
        if not model_output_text:
            return {"statusCode": 500, "body": json.dumps({"error": "LLM call failed", "details": bedrock_err})}

        # Parse JSON
        parsed = extract_json(model_output_text)
        if parsed is None:
            # return raw text for debugging
            return {"statusCode": 200, "body": json.dumps({"error":"parse_failed","raw": model_output_text})}

        # Ensure keys exist and format confidence_score as integer 0-100
        parsed.setdefault("personality_type", "Unknown")
        parsed.setdefault("personality_description","")
        parsed.setdefault("recommended_roles", [])
        parsed.setdefault("strengths", [])
        parsed.setdefault("weaknesses", [])
        parsed.setdefault("confidence_score", 0)
        parsed.setdefault("notes", "")

        try:
            parsed["confidence_score"] = int(parsed.get("confidence_score", 0))
        except Exception:
            parsed["confidence_score"] = 0

        # Add metadata (optional)
        parsed["_meta"] = {"rekognition_emotions": emotions, "fallback_used": fallback_used}

        return {"statusCode": 200, "body": json.dumps(parsed), "headers": {"Content-Type": "application/json"}}

    except Exception as e:
        return {"statusCode": 500, "body": json.dumps({"error": str(e)})}
