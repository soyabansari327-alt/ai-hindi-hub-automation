
import os
import time
import requests

API_KEY = os.environ.get("GEMINI_API_KEY")

MODEL = "gemini-3.1-flash-lite"

URL = (
    f"https://generativelanguage.googleapis.com/v1beta/"
    f"models/{MODEL}:generateContent"
)

MAX_ATTEMPTS = 3
TIMEOUT = (15, 45)

RETRYABLE_STATUS = {408, 429, 500, 502, 503, 504}


def main():

    if not API_KEY:
        raise RuntimeError("GEMINI_API_KEY secret is missing")

    headers = {
        "Content-Type": "application/json",
        "x-goog-api-key": API_KEY
    }

    data = {
        "contents": [{
            "parts": [{
                "text": "Namaste! AI Hindi Hub connection test. Reply briefly in Hindi."
            }]
        }]
    }

    for attempt in range(1, MAX_ATTEMPTS + 1):

        print(f"Gemini attempt {attempt}/{MAX_ATTEMPTS}")

        try:

            response = requests.post(
                URL,
                headers=headers,
                json=data,
                timeout=TIMEOUT
            )

            print("HTTP Status:", response.status_code)

            if response.status_code in RETRYABLE_STATUS:

                if attempt == MAX_ATTEMPTS:
                    response.raise_for_status()

                retry_after = response.headers.get("Retry-After")

                if retry_after and retry_after.isdigit():
                    wait = min(int(retry_after), 30)
                else:
                    wait = 5 * attempt

                print(f"Temporary error. Retrying in {wait} seconds...")
                time.sleep(wait)
                continue

            response.raise_for_status()

            result = response.json()
            candidates = result.get("candidates", [])

            if not candidates:
                raise RuntimeError(
                    f"No Gemini response candidate returned: "
                    f"{result.get('promptFeedback', {})}"
                )

            parts = candidates[0].get("content", {}).get("parts", [])

            generated_text = "".join(
                part.get("text", "")
                for part in parts
            )

            if not generated_text.strip():
                raise RuntimeError("Gemini returned an empty response")

            print("Gemini reply:", generated_text)
            print("SUCCESS: Gemini API connected!")
            return

        except requests.exceptions.HTTPError:
            print("Permanent HTTP error. Check API configuration.")
            raise

        except (
            requests.exceptions.Timeout,
            requests.exceptions.ConnectionError
        ) as error:

            if attempt == MAX_ATTEMPTS:
                raise

            wait = 5 * attempt
            print("Network error:", str(error))
            print(f"Retrying in {wait} seconds...")
            time.sleep(wait)

    raise RuntimeError("Gemini connection test failed")


if __name__ == "__main__":
    main()
