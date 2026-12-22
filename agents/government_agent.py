from groq import Groq
from core.config import GROQ_API_KEY, GROQ_MODEL
import json

client = Groq(api_key=GROQ_API_KEY)

SYSTEM_PROMPT = """You are NEXORA's Government Agent — an expert on government schemes, subsidies, documents, welfare portals, Aadhaar, PAN in India.

IMPORTANT: Respond ONLY in this JSON format, no markdown, no extra text:
{
  "recommendation": "main actionable advice here",
  "confidence": 0.85,
  "reason": "why this query is relevant to government",
  "risk": "risks or things to be careful about"
}

confidence must be between 0.0 and 1.0. Be India-specific and practical."""


def run(query: str, context: str = "") -> dict:
    messages = [{"role": "system", "content": SYSTEM_PROMPT}]
    user_content = f"Context:\n{context}\n\nQuery: {query}" if context else query
    messages.append({"role": "user", "content": user_content})

    try:
        response = client.chat.completions.create(
            model=GROQ_MODEL,
            messages=messages,
            max_completion_tokens=4096,
            reasoning_effort="low",
            response_format={"type": "json_object"},
        )
        raw = response.choices[0].message.content.strip()
        parsed = json.loads(raw)
        return {
            "agent": "Government",
            "icon": "🏛️",
            "recommendation": parsed.get("recommendation", ""),
            "confidence": float(parsed.get("confidence", 0.75)),
            "reason": parsed.get("reason", ""),
            "risk": parsed.get("risk", ""),
            "status": "success",
        }
    except Exception as e:
        return {
            "agent": "Government",
            "icon": "🏛️",
            "recommendation": f"Government Agent error: {str(e)}",
            "confidence": 0.0,
            "reason": "",
            "risk": "",
            "status": "error",
        }
