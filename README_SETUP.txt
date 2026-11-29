AI HINDI HUB - CONSOLIDATED UPDATE

Upload/replace these files in the repository root:
- pipeline.py
- metadata_generator.py
- scene_image_generator.py
- requirements.txt

Replace:
- .github/workflows/daily.yml

GitHub Actions secrets required:
- GEMINI_API_KEY
- YOUTUBE_CLIENT_ID
- YOUTUBE_CLIENT_SECRET
- YOUTUBE_REFRESH_TOKEN

Run:
GitHub repository > Actions > AI Hindi Hub Daily Automation > Run workflow.

Choose comedy, horror, retro_animation, or emotional.
Keep upload=false for the first test. The video is saved as an Actions artifact.
If upload=true, it uploads as UNLISTED (workflow default).

IMPORTANT:
The zero-budget visual generator creates designed scene cards, not AI-generated cinematic images.
The scheduled workflow generates a video but does not upload it automatically.
First test should use manual Run workflow with upload=false.
