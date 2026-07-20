"""
Quick Gemini API Key Test
Run this from the project root:
    python test_api_key.py

It will tell you if your GEMINI_API_KEY in .env is working or not.
"""

import os
import sys
from pathlib import Path
from dotenv import load_dotenv

# Load .env from the same directory as this script
load_dotenv(dotenv_path=Path(__file__).parent / ".env")

api_key = os.getenv("GEMINI_API_KEY")

if not api_key:
    print("[ERROR] GEMINI_API_KEY not found in .env file.")
    sys.exit(1)

print(f"[OK] API Key found: {api_key[:10]}...{api_key[-6:]}")

try:
    import google.generativeai as genai
    genai.configure(api_key=api_key)

    model = genai.GenerativeModel("gemini-3.5-flash")
    print("[...] Sending test request to gemini-3.5-flash...")

    response = model.generate_content("Reply with exactly one word: Working")
    print("\n[SUCCESS] Gemini API is working.")
    print(f"   Model response: {response.text.strip()}")

except Exception as e:
    error_str = str(e)
    print("\n[FAILED] Gemini API returned an error:")

    if "429" in error_str or "ResourceExhausted" in error_str or "quota" in error_str.lower():
        print("   Reason: QUOTA EXCEEDED")
        print("   Your API key has hit its daily/minute request limit.")
        print("   Solutions:")
        print("   1. Get a fresh API key from: https://aistudio.google.com/app/apikey")
        print("   2. Wait until tomorrow (~6:30 AM IST) for daily quota to reset")
        print("   3. Enable billing on your Google Cloud project")
    elif "API_KEY_INVALID" in error_str or "403" in error_str:
        print("   Reason: INVALID API KEY")
        print("   The key in your .env file is incorrect or revoked.")
        print("   Get a new key from: https://aistudio.google.com/app/apikey")
    else:
        print(f"   Error details: {error_str[:500]}")

    sys.exit(1)
