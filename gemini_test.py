import os
import requests
import time

API_KEY = os.environ["GEMINI_API_KEY"]

url = "https://generativelanguage.googleapis.com/v1beta/models/gemini-3.8-flash:generateContent"

headers = {
    "Content-Type": "application/json",
    "x-goog-api-key": API_KEY
}

data = {
    "contents": [{
        "parts": [{
            "text": "Namaste! AI Hindi Hub connection test."
        }]
    }]
}

for attempt in range(1, 4):
    try:
        print(f"Gemini request attempt {attempt}/3")

        response = requests.post(
            url,
            headers=headers,
            json=data,
            timeout=(15, 90)
        )

        print("HTTP Status:", response.status_code)
        print(response.text)
        response.raise_for_status()
        print("SUCCESS: Gemini API connected!")
        break

    except (requests.exceptions.Timeout,
            requests.exceptions.ConnectionError) as e:
        print("Connection issue:", str(e))

        if attempt < 3:
            print("Retrying in 10 seconds...")
            time.sleep(10)
        else:
            raise

    except requests.exceptions.HTTPError:
        print("Gemini API returned an HTTP error.")
        raise
