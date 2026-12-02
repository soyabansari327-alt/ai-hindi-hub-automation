
import argparse
import json
import os
import sys
import time
from datetime import datetime, timezone
from pathlib import Path

from google.oauth2.credentials import Credentials
from google.auth.transport.requests import Request
from googleapiclient.discovery import build
from googleapiclient.http import MediaFileUpload
from googleapiclient.errors import HttpError


SCOPES = [
    "https://www.googleapis.com/auth/youtube.upload"
]

TOKEN_URI = "https://oauth2.googleapis.com/token"

DEFAULT_VIDEO = "output/shorts_video.mp4"
DEFAULT_METADATA = "output/youtube_metadata.json"

MAX_RETRIES = 5
CHUNK_SIZE = 8 * 1024 * 1024


def get_credentials():
    client_id = os.getenv("YOUTUBE_CLIENT_ID")
    client_secret = os.getenv("YOUTUBE_CLIENT_SECRET")
    refresh_token = os.getenv("YOUTUBE_REFRESH_TOKEN")

    if not all([client_id, client_secret, refresh_token]):
        raise ValueError(
            "Missing YouTube OAuth environment variables."
        )

    credentials = Credentials(
        token=None,
        refresh_token=refresh_token,
        token_uri=TOKEN_URI,
        client_id=client_id,
        client_secret=client_secret,
        scopes=SCOPES,
    )

    credentials.refresh(Request())
    return credentials


def create_youtube_service():
    return build(
        "youtube",
        "v3",
        credentials=get_credentials(),
        cache_discovery=False,
    )


def load_metadata(metadata_path):
    path = Path(metadata_path)

    if not path.is_file():
        raise FileNotFoundError(
            f"Metadata file not found: {path}"
        )

    with path.open("r", encoding="utf-8") as file:
        metadata = json.load(file)

    title = metadata.get("title")
    description = metadata.get("description", "")
    tags = metadata.get("tags", [])

    if not isinstance(title, str) or not title.strip():
        raise ValueError("A valid video title is required.")

    if len(title) > 100:
        raise ValueError("YouTube title exceeds 100 characters.")

    if not isinstance(description, str):
        raise ValueError("Description must be text.")

    if not isinstance(tags, list):
        raise ValueError("Tags must be a list.")

    if not all(isinstance(tag, str) for tag in tags):
        raise ValueError("Every tag must be text.")

    return {
        "title": title.strip(),
        "description": description,
        "tags": tags,
        "categoryId": str(metadata.get("category_id", "22")),
    }


def validate_publish_at(value):
    if not value:
        return None

    try:
        publish_time = datetime.fromisoformat(
            value.replace("Z", "+00:00")
        )
    except ValueError as error:
        raise ValueError(
            "publish-at must be ISO format, for example "
            "2026-12-05T19:00:00+05:30"
        ) from error

    if publish_time.tzinfo is None:
        raise ValueError(
            "publish-at must include a timezone offset."
        )

    if publish_time <= datetime.now(timezone.utc):
        raise ValueError(
            "Scheduled publish time must be in the future."
        )

    return publish_time.isoformat()


def upload_video(
    video_path=DEFAULT_VIDEO,
    metadata_path=DEFAULT_METADATA,
    privacy_status="private",
    publish_at=None,
):
    video = Path(video_path)

    if not video.is_file():
        raise FileNotFoundError(
            f"Video file not found: {video}"
        )

    if video.stat().st_size == 0:
        raise ValueError("Video file is empty.")

    if privacy_status not in (
        "public",
        "private",
        "unlisted",
    ):
        raise ValueError("Invalid privacy status.")

    scheduled_time = validate_publish_at(publish_at)

    if scheduled_time and privacy_status != "private":
        raise ValueError(
            "Scheduled publishing requires private visibility."
        )

    metadata = load_metadata(metadata_path)

    body = {
        "snippet": {
            "title": metadata["title"],
            "description": metadata["description"],
            "tags": metadata["tags"],
            "categoryId": metadata["categoryId"],
        },
        "status": {
            "privacyStatus": privacy_status,
        },
    }

    if scheduled_time:
        body["status"]["publishAt"] = scheduled_time

    youtube = create_youtube_service()

    media = MediaFileUpload(
        str(video),
        mimetype="video/mp4",
        chunksize=CHUNK_SIZE,
        resumable=True,
    )

    request = youtube.videos().insert(
        part="snippet,status",
        body=body,
        media_body=media,
    )

    response = None
    retries = 0

    while response is None:
        try:
            status, response = request.next_chunk()

            if status:
                print(
                    "Upload progress: "
                    f"{int(status.progress() * 100)}%"
                )

            retries = 0

        except HttpError as error:
            if error.resp.status not in (500, 502, 503, 504):
                raise

            retries += 1

            if retries > MAX_RETRIES:
                raise RuntimeError(
                    "Maximum upload retries exceeded."
                ) from error

            wait_time = min(2 ** retries, 60)

            print(
                "Temporary YouTube error. "
                f"Retrying in {wait_time} seconds."
            )

            time.sleep(wait_time)

    video_id = response.get("id")

    if not video_id:
        raise RuntimeError(
            "Upload completed without returning a video ID."
        )

    return {
        "status": "success",
        "video_id": video_id,
        "video_url": (
            f"https://www.youtube.com/watch?v={video_id}"
        ),
        "privacy_status": privacy_status,
        "publish_at": scheduled_time,
    }


def main():
    parser = argparse.ArgumentParser(
        description="AI Hindi Hub YouTube Shorts Uploader"
    )

    parser.add_argument(
        "--video",
        default=DEFAULT_VIDEO,
    )

    parser.add_argument(
        "--metadata",
        default=DEFAULT_METADATA,
    )

    parser.add_argument(
        "--privacy",
        choices=["public", "private", "unlisted"],
        default="private",
    )

    parser.add_argument(
        "--publish-at",
        default=os.getenv("YOUTUBE_PUBLISH_AT", ""),
    )

    args = parser.parse_args()

    try:
        result = upload_video(
            video_path=args.video,
            metadata_path=args.metadata,
            privacy_status=args.privacy,
            publish_at=args.publish_at or None,
        )

        print("\nSUCCESS: YouTube Shorts upload completed.")
        print("Video ID:", result["video_id"])
        print("Video URL:", result["video_url"])
        print("Visibility:", result["privacy_status"])

        if result["publish_at"]:
            print("Scheduled publish:", result["publish_at"])

    except Exception as error:
        print("ERROR:", error)
        sys.exit(1)


if __name__ == "__main__":
    main()
