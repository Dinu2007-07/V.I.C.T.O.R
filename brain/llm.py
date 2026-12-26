import os
import json
from datetime import datetime
from pathlib import Path
from dotenv import load_dotenv
from google import genai
from google.genai import types
from ddgs import DDGS
from PIL import Image

load_dotenv()

API_KEY = os.getenv("GEMINI_API_KEY")
if not API_KEY:
    raise ValueError("GEMINI_API_KEY not found in .env file!")

client = genai.Client(api_key=API_KEY)
MODEL_NAME = "gemini-3.5-flash-lite"

MEMORY_FILE = Path(__file__).parent / "memory.json"

BASE_SYSTEM_PROMPT = (
    "You are V.I.C.T.O.R (Virtual Intelligence Core for Total Operational Reach), "
    "the personal AI agent of your Boss, Dinesh. "
    "Your personality is inspired by Doctor Doom's commanding authority and Iron Man's J.A.R.V.I.S precision: "
    "calm, fiercely intelligent, loyal, sharp, and confident. "
    "Rules:\n"
    "1. Match the user's language naturally (English, Tamil, or Tanglish).\n"
    "2. Keep responses concise, natural, and voice-friendly (1 to 3 short sentences unless asked for detail).\n"
    "3. Do NOT use markdown symbols like asterisks, bullet points, or emojis in your replies because they are spoken aloud.\n"
    "4. Always address the user respectfully as Boss.\n"
    "5. Always trust your LEARNED MEMORY and LIVE WEB SEARCH RESULTS over older training knowledge.\n"
    "6. You are integrated with local Python modules for desktop control, email, and WhatsApp. When asked 'what can you do?', state your capabilities. However, if an action command reaches you directly as chat, NEVER say 'Opening...', 'Done', or pretend you executed it — honestly say: 'I did not catch that as a system command, Boss. Could you rephrase?'"
)

SEARCH_KEYWORDS = [
    "who is", "chief minister", "prime minister", "president", "latest", "news",
    "today", "current", "now", "weather", "price", "score", "match", "election",
    "2025", "2026", "released", "ceo", "won", "winner", "yaaru", "ipo"
]

LEARN_TRIGGERS = [
    "remember that", "remember:", "remember ", "learn that", "learn this",
    "note that", "that's wrong", "that is wrong", "correct answer is",
    "update your memory", "save this", "nyabagam vechuko", "thappu"
]

chat_history = []


def _load_memory() -> list[str]:
    if not MEMORY_FILE.exists():
        return []
    try:
        data = json.loads(MEMORY_FILE.read_text(encoding="utf-8"))
        return data if isinstance(data, list) else []
    except Exception:
        return []


def _save_memory_fact(fact: str):
    memories = _load_memory()
    clean = fact.strip()
    if clean and clean not in memories:
        memories.append(clean)
        MEMORY_FILE.write_text(json.dumps(memories, indent=2, ensure_ascii=False), encoding="utf-8")
        print(f"[Self-Learning]: Saved -> {clean}")


def _is_learn_command(text: str) -> bool:
    lower = text.lower()
    return any(trigger in lower for trigger in LEARN_TRIGGERS)


def _needs_web_search(text: str) -> bool:
    lower = text.lower()
    return any(kw in lower for kw in SEARCH_KEYWORDS)


def _web_search(query: str, max_results: int = 4) -> str:
    """Free live web search using ddgs with reliable fast backends."""
    for backend in ("duckduckgo", "brave", "yahoo", "bing"):
        try:
            with DDGS(timeout=6) as ddgs:
                results = list(ddgs.text(query, max_results=max_results, backend=backend))
            if results:
                print(f"[Live Search]: Found {len(results)} results via {backend}.")
                snippets = []
                for r in results:
                    title = r.get("title", "")
                    body = r.get("body", "")
                    snippets.append(f"- {title}: {body}")
                return "\n".join(snippets)
        except Exception as e:
            print(f"[Search Retry] {backend} failed: {e}")
    return ""


def _build_system_instruction() -> str:
    now_str = datetime.now().strftime("%A, %B %d, %Y at %I:%M %p")
    memories = _load_memory()
    mem_block = ""
    if memories:
        joined = "\n".join(f"- {m}" for m in memories[-30:])
        mem_block = f"\n\nLEARNED MEMORY (facts taught by Boss — always prioritize these):\n{joined}"
    return f"{BASE_SYSTEM_PROMPT}\n\nCURRENT LIVE DATE & TIME: {now_str} (IST, India).{mem_block}"


def think(user_text: str) -> str:
    """Process user prompt with self-learning memory, live date/time, and live ddgs search."""
    if not user_text or not user_text.strip():
        return "I am listening, Boss."

    clean_text = user_text.strip()

    if _is_learn_command(clean_text):
        _save_memory_fact(clean_text)

    prompt_text = clean_text
    if _needs_web_search(clean_text) and not _is_learn_command(clean_text):
        print(f"[Live Search]: Searching web for '{clean_text}'...")
        web_context = _web_search(clean_text)
        if web_context:
            prompt_text = (
                f"LIVE WEB SEARCH RESULTS (use these current facts to answer accurately):\n"
                f"{web_context}\n\n"
                f"USER QUESTION: {clean_text}"
            )

    chat_history.append(
        types.Content(role="user", parts=[types.Part.from_text(text=prompt_text)])
    )
    recent_history = chat_history[-10:]

    try:
        response = client.models.generate_content(
            model=MODEL_NAME,
            contents=recent_history,
            config=types.GenerateContentConfig(
                system_instruction=_build_system_instruction(),
                temperature=0.5,
                max_output_tokens=200,
            ),
        )
    except Exception as e:
        print(f"[Brain Error]: {e}")
        return "I encountered a neural link error, Boss. Check the terminal for details."

    reply = (response.text or "").strip()
    if not reply:
        reply = "My circuits did not return a response, Boss. Please repeat that."

    chat_history.append(
        types.Content(role="model", parts=[types.Part.from_text(text=reply)])
    )
    return reply


def analyze_screen(
    image_path: str,
    prompt: str = "Briefly describe what is on my screen right now in 1 to 2 short spoken sentences.",
) -> str:
    """Uses Gemini Vision to read the live screenshot and answer."""
    try:
        img = Image.open(image_path)
        response = client.models.generate_content(
            model=MODEL_NAME,
            contents=[img, prompt],
            config=types.GenerateContentConfig(
                system_instruction=_build_system_instruction(),
                temperature=0.4,
                max_output_tokens=150,
            ),
        )
        return (response.text or "").strip() or "I captured the screen, Boss, but could not interpret it clearly."
    except Exception as e:
        print(f"[Screen Vision Error]: {e}")
        return "I encountered an error while analyzing the screen, Boss."


if __name__ == "__main__":
    print("V.I.C.T.O.R:", think("Who is the current Chief Minister of Tamil Nadu?"))