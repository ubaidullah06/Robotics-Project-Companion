from dotenv import load_dotenv
import os
from huggingface_hub import InferenceClient

load_dotenv()

api_key = os.environ.get("HF_TOKEN")

if api_key is None:
    raise ValueError("HF_TOKEN not found. Check your .env file.")

client = InferenceClient(api_key=api_key)
MODEL_NAME = "meta-llama/Llama-3.3-70B-Instruct"


if __name__ == "__main__":
    response = client.chat.completions.create(
        model=MODEL_NAME,
        messages=[{"role": "user", "content": "Say hello in one sentence."}],
        max_tokens=30
    )
    print(response.choices[0].message.content)
