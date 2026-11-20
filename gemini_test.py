
import os
import requests

API_KEY = os.environ["GEMINI_API_KEY"]
url = "https://generativelanguage.googleapis.com/v1beta/models/gemini-3.8-flash:generateContent"

headers = {
    "Content-Type": "application/json",
    "x-goog-api-key": API_KEY
}

data = {
    "contents": [{
        "parts": [{"text": "Namaste! AI Hindi Hub connection test."}]
    }]
}

response = requests.post(url, headers=headers, json=data, timeout=30)

print("HTTP Status:", response.status_code)
print(response.text)