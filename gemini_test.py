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

MAX_ATTEMPTS = 6

for attempt in range(1, MAX_ATTEMPTS + 1):
    try:
        print(f"Gemini attempt {attempt}/{MAX_ATTEMPTS}")

        response = requests.post(
            url,
            headers=headers,
            json=data,
            timeout=(15, 90)
        )

        print("HTTP Status:", response.status_code)

        if response.status_code in (429, 500, 502, 503, 504):
            if attempt == MAX_ATTEMPTS:
                response.raise_for_status()

            retry_after = response.headers.get("Retry-After")

            if retry_after and retry_after.isdigit():
                wait = min(int(retry_after), 180)
            else:
                wait = min(10 * (2 ** (attempt - 1)), 120)

            print(f"Temporary server issue. Retrying in {wait} seconds...")
            time.sleep(wait)
            continue

        response.raise_for_status()

        print(response.text)
        print("SUCCESS: Gemini API connected!")
        break

    except (requests.exceptions.Timeout,
            requests.exceptions.ConnectionError) as e:

        if attempt == MAX_ATTEMPTS:
            raise

        wait = min(10 * (2 ** (attempt - 1)), 120)
        print("Network error:", str(e))
        print(f"Retrying in {wait} seconds...")
        time.sleep(wait)

    except requests.exceptions.HTTPError:
        print("Permanent HTTP error. Check API configuration.")
        raise
