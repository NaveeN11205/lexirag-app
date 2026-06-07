import os
import google.generativeai as genai
from dotenv import load_dotenv

load_dotenv()

api_key = os.getenv("GEMINI_API_KEY")
print(f"API Key: {api_key[:8]}...")

if api_key:
    genai.configure(api_key=api_key)
    try:
        print("\n--- All Supported Models ---")
        for m in genai.list_models():
            print(f"Name: {m.name}, Methods: {m.supported_generation_methods}")
    except Exception as e:
        print(f"Failed to list models: {e}")
else:
    print("API Key not found.")
