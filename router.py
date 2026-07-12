import re
from llm_client import client, MODEL_NAME

# Lambay/specific keywords — prefix match theek hai (log "gain"/"gains"/"tuning" sab likhte hain)
PID_KEYWORDS_PREFIX = {
    "pid", "tuning", "gain", "overshoot", "settling time",
    "steady state error", "ziegler", "nichols", "controller gains"
}

# 2-letter abbreviations — poora word match zaroori hai, warna "kind", "kite"
# jaisay common words galti se PID-related samjhe jayenge
PID_KEYWORDS_EXACT = {"kp", "ki", "kd"}

ABOUT_BOT_KEYWORDS = {
    "who are you", "what are you", "what can you do", "what do you do",
    "specifications", "your features", "your capabilities", "how do you work",
    "what is this", "about you", "help me understand you",
    "why are there", "why do you have", "why three", "why is there",
    "system type", "what does this mean", "how does this work",
}


def is_pid_request(user_message: str) -> bool:
    message_lower = user_message.lower()

    for kw in PID_KEYWORDS_PREFIX:
        if re.search(r'\b' + re.escape(kw), message_lower):
            return True

    for kw in PID_KEYWORDS_EXACT:
        if re.search(r'\b' + re.escape(kw) + r'\b', message_lower):
            return True

    return False


def is_about_bot(user_message: str) -> bool:
    message_lower = user_message.lower()
    return any(kw in message_lower for kw in ABOUT_BOT_KEYWORDS)


def classify_intent(user_message: str) -> str:
    """
    Falls back to GENERAL_CHAT on any API failure (network issue, invalid
    token, rate limit) so the chatbot degrades gracefully instead of crashing.
    """
    classification_prompt = [
        {"role": "system", "content": (
            "Classify the user's message into exactly one category. "
            "Respond with ONLY one word from this list, nothing else:\n"
            "PID_TUNING - questions about PID controllers, tuning, gains, "
            "overshoot, settling time, control loops\n"
            "SETUP_HELP - questions about hardware setup, wiring, components, "
            "debugging non-PID issues\n"
            "ABOUT_BOT - ANY question about this chatbot/app itself: what it does, "
            "why it has certain options or UI elements, how its features work, "
            "what a term in the interface means, or general confusion about how "
            "to use it\n"
            "GENERAL_CHAT - simple factual questions unrelated to robotics or to this app\n"
            "UNRELATED - anything else (e.g. write an essay, unrelated tasks)"
        )},
        {"role": "user", "content": user_message}
    ]

    valid = {"PID_TUNING", "SETUP_HELP", "ABOUT_BOT", "GENERAL_CHAT", "UNRELATED"}

    try:
        response = client.chat.completions.create(
            model=MODEL_NAME, messages=classification_prompt, max_tokens=10, temperature=0
        )
        result = response.choices[0].message.content.strip().upper()

        for category in valid:
            if category in result:
                return category
        return "GENERAL_CHAT"

    except Exception as e:
        print(f"[classify_intent] API call failed, defaulting to GENERAL_CHAT: {e}")
        return "GENERAL_CHAT"


def route_message(user_message: str) -> str:
    if is_pid_request(user_message):
        return "PID_TUNING"
    if is_about_bot(user_message):
        return "ABOUT_BOT"
    return classify_intent(user_message)


if __name__ == "__main__":
    tests = [
        ("Who are you?", "ABOUT_BOT"),
        ("Why are there three options for the system type?", "ABOUT_BOT"),
        ("What's the capital of Pakistan?", "GENERAL_CHAT"),
        ("What are good PID gains for my drone?", "PID_TUNING"),
        ("That's very kind of you", "GENERAL_CHAT"),        # false-positive check
        ("My motor gains need adjustment", "PID_TUNING"),   # plural check
    ]
    for msg, expected in tests:
        result = route_message(msg)
        status = "PASS" if result == expected else "CHECK"
        print(f"[{status}] '{msg}' -> got {result}, expected {expected}")
