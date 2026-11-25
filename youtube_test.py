
import os
import sys
import requests

CLIENT_ID = os.environ.get("YOUTUBE_CLIENT_ID")
CLIENT_SECRET = os.environ.get("YOUTUBE_CLIENT_SECRET")
REFRESH_TOKEN = os.environ.get("YOUTUBE_REFRESH_TOKEN")

TOKEN_URL = "https://oauth2.googleapis.com/token"

TIMEOUT = (15, 45)


def main():

    missing = []

    if not CLIENT_ID:
        missing.append("YOUTUBE_CLIENT_ID")

    if not CLIENT_SECRET:
        missing.append("YOUTUBE_CLIENT_SECRET")

    if not REFRESH_TOKEN:
        missing.append("YOUTUBE_REFRESH_TOKEN")

    if missing:
        print("ERROR: Missing GitHub Secrets:", ", ".join(missing))
        sys.exit(1)

    data = {
        "client_id": CLIENT_ID,
        "client_secret": CLIENT_SECRET,
        "refresh_token": REFRESH_TOKEN,
        "grant_type": "refresh_token"
    }

    try:

        response = requests.post(
            TOKEN_URL,
            data=data,
            timeout=TIMEOUT
        )

        print("HTTP Status:", response.status_code)

        if response.status_code != 200:

            try:
                error_data = response.json()
                error_code = error_data.get("error", "unknown_error")
                error_description = error_data.get(
                    "error_description",
                    "No additional details"
                )

                print("OAuth Error:", error_code)
                print("Description:", error_description)

            except ValueError:
                print("OAuth returned an unreadable error response.")

            sys.exit(1)

        result = response.json()

        access_token = result.get("access_token")
        token_type = result.get("token_type")
        expires_in = result.get("expires_in")

        if not access_token:
            print("ERROR: Access token missing in OAuth response.")
            sys.exit(1)

        print("SUCCESS: YouTube OAuth connection verified!")
        print("Access token received successfully.")
        print("Token type:", token_type or "Not provided")
        print("Expires in:", expires_in or "Not provided", "seconds")

    except requests.exceptions.Timeout:
        print("ERROR: YouTube OAuth request timed out.")
        sys.exit(1)

    except requests.exceptions.ConnectionError:
        print("ERROR: Could not connect to Google OAuth server.")
        sys.exit(1)

    except requests.exceptions.RequestException as error:
        print("ERROR: OAuth request failed:", str(error))
        sys.exit(1)

    except ValueError:
        print("ERROR: Invalid JSON response from Google OAuth.")
        sys.exit(1)


if __name__ == "__main__":
    main()
