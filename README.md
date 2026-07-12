# 🤖 Robotics Project Companion

An AI chatbot that helps hobbyists and engineering students with embedded/robotics
projects — with a flagship feature that sets it apart from a generic chatbot:
**calculation-backed PID controller tuning**, not LLM-guessed values.

## Why This Isn't a Generic Chatbot

Most "AI project helper" bots just wrap an LLM and hope it gives correct technical
answers. For PID tuning specifically, that's risky — LLMs can hallucinate gains that
look plausible but are physically wrong. This project avoids that by never asking the
LLM to invent PID numbers. Instead:

1. The user's system is matched to a verified transfer function (standard,
   textbook-canonical models for three system categories), optionally time-scaled
   using one observable number from the user (how fast their real system responds).
2. A real control-systems engine (Python `control` + `scipy`) calculates gains —
   first via classic Ziegler-Nichols, with a multi-start, bounded, overshoot- and
   effort-penalized optimization fallback when Ziegler-Nichols doesn't apply.
3. The engine verifies the resulting closed-loop system is actually stable before
   returning anything — if no stabilizing gains are found, it says so honestly
   instead of returning misleading numbers.
4. The simulation also computes real performance metrics (overshoot, settling
   time, steady-state error).
5. Only *then* does the LLM get involved — to explain the already-calculated
   numbers in plain or technical language, never to generate them.
6. A ready-to-upload Arduino/C++ PID code template is generated from the
   verified gains, clearly labeled as a starting point that needs real-world
   verification.

## Features

- **Two explanation modes**: Beginner (plain language, analogies) and
  Professional (precise control-engineering terminology)
- **PID Tuning Lab**: pick a system category (+ optional characteristic
  response time for a closer match to your real system), get real
  simulation-backed Kp/Ki/Kd gains and performance metrics
- **Ready-to-use PID code**: auto-generated Arduino/C++ template using the
  calculated gains
- **Setup Guide & Debug Helper**: general project/hardware guidance via chat,
  with a built-in reminder to verify before uploading to real hardware
- **About-the-bot handling**: questions about the app itself (why three
  system types, how it works) get a direct explanation instead of being
  misrouted
- **Smart routing**: a fast keyword check plus an LLM-based intent classifier
  decide whether a message is PID-related, setup/debug-related, about the
  bot, general, or out of scope — out-of-scope requests (e.g. "write my
  essay") are politely declined instead of answered
- **Resilient chat**: automatic retry on rate limits / model-loading delays,
  rolling conversation summarization to keep long chats within context limits

## Project Structure

```
robotics-project-companion/
├── app.py                        # Streamlit UI
├── chatbot.py                     # ChatSession — orchestrates routing + LLM calls
├── router.py                       # Keyword + LLM-based intent classification
├── prompts.py                       # System prompt templates (beginner/professional)
├── pid_lab.py                        # Bridges chat layer to the simulation engine
├── llm_client.py                      # Hugging Face Inference client setup
├── engine/
│   ├── __init__.py
│   ├── pid_engine.py                   # Transfer functions, time-scaling, auto-tuning, metrics
│   └── preset_descriptions.py           # Layman-friendly descriptions of each system type
├── requirements.txt
├── .env.example
├── .gitignore
└── README.md
```

## Setup Instructions

### 1. Clone and create a virtual environment
```bash
git clone <your-repo-url>
cd robotics-project-companion
python -m venv venv
venv\Scripts\activate        # Windows
# source venv/bin/activate   # Mac/Linux
```

### 2. Install dependencies
```bash
pip install -r requirements.txt
```

### 3. Add your Hugging Face token
Copy `.env.example` to `.env` and fill in:
```
HF_TOKEN=hf_your_token_here
```
Get a token at https://huggingface.co/settings/tokens (Role: Read).

### 4. Run the app
```bash
streamlit run app.py
```
Opens at `http://localhost:8501`.

## Deployment (Streamlit Community Cloud)

1. Push the project to a public GitHub repository (make sure `.env` is in
   `.gitignore` and never committed).
2. Go to https://share.streamlit.io, sign in with GitHub.
3. **New app** → select the repo → entry point `app.py`.
4. Under **Advanced settings → Secrets**, add:
   ```
   HF_TOKEN = "hf_your_token_here"
   ```
5. Deploy — you'll get a shareable live link.

## How the PID Tuning Lab Works

1. Pick a system category in the sidebar (or the bot detects a PID-related
   question in chat and asks you to pick one):
   - **Naturally Settling System** — e.g. temperature control, simple speed control
   - **Unstable Without Control** — e.g. inverted pendulum, drone attitude
   - **Damped Motor Position** — e.g. DC motor position, robotic arm joint, drone motor
2. Optionally provide a **characteristic response time** — a simple, observable
   number (e.g. "how many seconds does it take to noticeably react without any
   control"). This time-scales the canonical transfer function to better match
   your specific hardware, using an established control-theory substitution
   (`s → τs`) rather than guessing.
3. The engine builds the (optionally scaled) transfer function and attempts
   classic Ziegler-Nichols tuning.
4. If Ziegler-Nichols has no finite solution, it falls back to a multi-start,
   bounded numerical optimization that penalizes overshoot and excessive gain
   magnitude, and verifies the result is actually stable before returning it.
5. Results (gains + overshoot % + settling time + steady-state error) are
   handed to the LLM with an explicit instruction: explain these numbers,
   do not recalculate them, and clearly state they are a starting point.

## Known Limitations

- The three system categories are approximations grouped by *behavior*, not a
  full system-identification of your exact hardware. The optional
  characteristic-response-time input improves the match using real time-scaling
  math, but two physically different systems in the same category (e.g. two
  different inverted pendulums) will still map to the same underlying model
  shape — only the timescale adapts, not the full dynamics.
- Setup/debug guidance is general LLM knowledge, not verified against your
  specific hardware — always double-check wiring/connections before powering
  real components.
- Cost estimates (if asked) reflect the model's training data and may be
  outdated; the bot recommends checking current local marketplace prices.

## Tech Stack

- **Frontend**: Streamlit
- **LLM**: Hugging Face Inference API (`meta-llama/Llama-3.3-70B-Instruct`)
- **Control Engineering**: `control`, `numpy`, `scipy` (Nelder-Mead multi-start
  optimization)
- **Language**: Python 3.9+
