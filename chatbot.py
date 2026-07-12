from llm_client import client, MODEL_NAME
from router import route_message
from prompts import build_system_prompt
from pid_lab import run_pid_lab, format_pid_result_for_llm
from engine.pid_engine import SYSTEM_PRESETS
from engine.preset_descriptions import DESCRIPTIONS
import time
OFF_TOPIC_RESPONSE = (
    "I'm specifically built to help with robotics/embedded projects — PID "
    "controller tuning (with real calculated gains, not guesses), project "
    "setup guidance, and debugging. That question is outside what I'm "
    "designed for. What are you working on? I can help you tune a "
    "controller or set up your project."
)
ABOUT_BOT_RESPONSE = (
    "I'm the **Robotics Project Companion** — a chatbot built specifically for "
    "people building embedded/robotics projects. Here's what I do:\n\n"
    "1. **PID Tuning Lab** — pick your system type in the sidebar, and I "
    "calculate real PID gains using Ziegler-Nichols or optimization-based "
    "tuning, not LLM guessing. Plus ready-to-upload Arduino/C++ code.\n"
    "2. **Project setup guidance** — wiring, components, general hardware "
    "questions (always verify before uploading to real hardware).\n"
    "3. **Debugging help** — describe a symptom and I'll help narrow the cause.\n\n"
    "Switch between **Beginner**/**Professional** styles in the sidebar. "
    "What are you working on?"
)
NEEDS_CATEGORY_RESPONSE = (
    "I can calculate real, simulation-backed PID gains for you — just pick "
    "your system type from the **PID Tuning Lab** dropdown in the sidebar "
    "(and optionally its characteristic response time), then click "
    "**Run PID Tuning**."
)
MODE_EXPLANATION_RESPONSE = (
    "I have two explanation styles because my users range from complete "
    "beginners to engineering students, and one explanation style can't "
    "serve both well.\n\n"
    "**Beginner mode** — plain language and everyday analogies, avoids "
    "jargon like 'damping ratio' or 'phase margin' unless it's immediately "
    "explained.\n\n"
    "**Professional mode** — precise control-engineering terminology (rise "
    "time, damping ratio, phase margin, steady-state error), no basic "
    "explanations, assumes you know control theory.\n\n"
    "**Important:** both modes use the exact same calculated PID gains, "
    "overshoot, and settling time — only the *explanation style* changes, "
    "never the underlying numbers. Switch anytime in the sidebar."
)
SYSTEM_TYPE_TRIGGERS = {
    "how do i know", "which system", "what system type",
    "how do i determine", "which one should i", "how to choose",
    "how do i pick", "which category",
}
MODE_TRIGGERS = {
    "two modes", "both modes", "beginner and professional",
    "beginner vs professional", "difference between modes",
    "why do you have two", "explanation style", "which mode should i",
}
def build_system_type_help() -> str:
    lines = ["Here are the three system types available, with how to recognize each:\n"]
    for key, preset in SYSTEM_PRESETS.items():
        lines.append(f"**{preset['name']}**\n{DESCRIPTIONS[key]}\n")
    lines.append(
        "Pick whichever description matches your project's *behavior* — you "
        "don't need to know the exact math, just whether your system "
        "naturally settles on its own, falls over without control, or is a "
        "motor you're positioning/speed-controlling."
    )
    return "\n".join(lines)
def safe_chat_completion(messages, max_retries=3):
    for attempt in range(max_retries):
        try:
            response = client.chat.completions.create(
                model=MODEL_NAME, messages=messages, max_tokens=600, temperature=0.7
            )
            return response.choices[0].message.content
        except Exception as e:
            error_message = str(e)
            if "503" in error_message:
                print(f"Model loading, waiting 10s... (attempt {attempt+1})")
                time.sleep(10)
            elif "429" in error_message:
                print(f"Rate limited, waiting 20s... (attempt {attempt+1})")
                time.sleep(20)
            else:
                return "Sorry, I could not process that right now. Please try again."
    return "Still unable to respond after multiple attempts. Please try again later."
def summarize_history(rolling_summary: str, old_messages: list) -> str:
    formatted_old = "\n".join(f"{m['role']}: {m['content']}" for m in old_messages)
    prompt = [{"role": "user", "content": (
        f"Existing summary: {rolling_summary}\n\n"
        f"New messages to incorporate:\n{formatted_old}\n\n"
        f"Write an updated, concise summary combining the above. "
        f"Keep only information relevant for future conversation context."
    )}]
    try:
        response = client.chat.completions.create(
            model=MODEL_NAME, messages=prompt, max_tokens=150
        )
        return response.choices[0].message.content
    except Exception:
        return rolling_summary
class ChatSession:
    def __init__(self, mode: str = "beginner"):
        self.mode = mode
        self.rolling_summary = ""
        self.recent_messages = []
        self.max_recent = 6
    def _trim_history(self):
        if len(self.recent_messages) > self.max_recent:
            old = self.recent_messages[:-self.max_recent]
            self.recent_messages = self.recent_messages[-self.max_recent:]
            self.rolling_summary = summarize_history(self.rolling_summary, old)
    def _store(self, user_message, reply):
        self.recent_messages.append({"role": "user", "content": user_message})
        self.recent_messages.append({"role": "assistant", "content": reply})
        self._trim_history()
    def send(self, user_message: str, pid_category: str = None, tau: float = 1.0) -> str:
        category = route_message(user_message)
        message_lower = user_message.lower()
        if category == "ABOUT_BOT":
            if any(t in message_lower for t in MODE_TRIGGERS):
                reply = MODE_EXPLANATION_RESPONSE
            elif any(t in message_lower for t in SYSTEM_TYPE_TRIGGERS):
                reply = build_system_type_help()
            else:
                reply = ABOUT_BOT_RESPONSE
            self._store(user_message, reply)
            return reply
        if category in ("GENERAL_CHAT", "UNRELATED"):
            reply = OFF_TOPIC_RESPONSE
            self._store(user_message, reply)
            return reply
        if category == "PID_TUNING":
            if not pid_category:
                self._store(user_message, NEEDS_CATEGORY_RESPONSE)
                return NEEDS_CATEGORY_RESPONSE
            try:
                result = run_pid_lab(pid_category, tau=tau)
            except RuntimeError as e:
                reply = (
                    f"I ran the tuning search but could not find PID gains that "
                    f"actually stabilize this system within the tested range "
                    f"(Kp, Ki, Kd between 0 and 50). Rather than show numbers "
                    f"that do not really work, I am flagging this honestly. ({e})"
                )
                self._store(user_message, reply)
                return reply
            pid_summary = format_pid_result_for_llm(result)
            user_content = (
                f"The user asked about PID tuning. Here are the calculated "
                f"results (do not recalculate, just explain these):\n{pid_summary}\n\n"
                f"User original message: {user_message}\n\n"
                f"IMPORTANT: Explicitly state that these gains come from an idealized, "
                f"canonical textbook model of this system category ({SYSTEM_PRESETS[pid_category]['name']}) "
                f"— NOT from the user's specific measured hardware, components, or "
                f"requirements. Tell them these are a starting point that will likely "
                f"need real-world fine-tuning, not a final answer."
            )
        elif category == "SETUP_HELP":
            user_content = (
                f"{user_message}\n\n"
                f"(Note: this is general hardware guidance, not calculation-verified. "
                f"End your response with a brief reminder to verify connections before "
                f"powering/uploading to real hardware.)"
            )
        else:
            user_content = user_message
        system_prompt = build_system_prompt(self.mode)
        messages = (
            [{"role": "system", "content": f"{system_prompt}\n\nConversation summary: {self.rolling_summary}"}]
            + self.recent_messages
            + [{"role": "user", "content": user_content}]
        )
        reply = safe_chat_completion(messages)
        self._store(user_message, reply)
        return reply
if __name__ == "__main__":
    session = ChatSession(mode="beginner")
    print(session.send("why do you have two modes?"))
