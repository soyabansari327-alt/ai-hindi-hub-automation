
def select_video(hits, query, used_ids):
    candidates = []

    for hit in hits:
        if not isinstance(hit, dict):
            continue

        video_id = str(hit.get("id", ""))

        if video_id and video_id in used_ids:
            continue

        variants = hit.get("videos", {})

        if not isinstance(variants, dict):
            continue

        selected = None

        for quality in ("large", "medium", "small"):
            item = variants.get(quality)

            if not isinstance(item, dict):
                continue

            url = item.get("url", "")
            width = int(item.get("width", 0) or 0)
            height = int(item.get("height", 0) or 0)
            duration = float(hit.get("duration", 0) or 0)
            size = int(item.get("size", 0) or 0)

            if not url.startswith("https://"):
                continue

            if width < 640 or height < 360:
                continue

            if duration < 4:
                continue

            # Skip variants that exceed the download limit.
            if size > MAX_DOWNLOAD_MB * 1024 * 1024:
                print(
                    f"Skipping oversized {quality} video: "
                    f"{size / (1024 * 1024):.1f} MB"
                )
                continue

            selected = {
                "url": url,
                "width": width,
                "height": height,
                "duration": duration,
                "size": size,
                "quality": quality,
            }
            break

        if not selected:
            continue

        relevance = tag_score(hit, query)
        resolution_score = selected["width"] * selected["height"]

        score = (
            relevance * 1000000
            + resolution_score
            + min(selected["duration"], 60) * 1000
        )

        candidates.append({
            **selected,
            "score": score,
            "id": video_id,
            "tags": clean(hit.get("tags", "")),
            "page_url": clean(hit.get("pageURL", "")),
            "creator": clean(hit.get("user", "")),
        })

    if not candidates:
        return None

    candidates.sort(
        key=lambda item: item["score"],
        reverse=True
    )

    return candidates[0]
