from anthropic import Anthropic
import os
from dotenv import load_dotenv

load_dotenv()

client = Anthropic(api_key=os.getenv("ANTHROPIC_API_KEY"))

try:
    models = client.models.list()
    print("AVAILABLE MODELS:\n")

    for m in models.data:
        print("-", m.id)

except Exception as e:
    print("ERROR:", e)