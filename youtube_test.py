
import os
import requests

CLIENT_ID = os.environ["YOUTUBE_CLIENT_ID"]
CLIENT_SECRET = os.environ["YOUTUBE_CLIENT_SECRET"]
REFRESH_TOKEN = os.environ["YOUTUBE_REFRESH_TOKEN"]

url = "https://oauth2.googleapis.com/token"

data = {
    "client_id": CLIENT_ID,
    "client_secret": CLIENT_SECRET,
    "refresh_token": REFRESH_TOKEN,
    "grant_type": "refresh_token"
}

response = requests.post(url, data=data, timeout=30)

print("HTTP Status:", response.status_code)

if response.status_code == 200:
    print("SUCCESS: YouTube OAuth connection verified!")
    print("Access token received.")
else:
    print("ERROR: OAuth connection failed.")
    print(response.text)
