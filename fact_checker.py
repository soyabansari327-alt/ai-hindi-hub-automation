
import re
from urllib.parse import urlparse


class FactChecker:
    """Basic evidence and claim consistency checker."""

    MIN_CLAIM_LENGTH = 15

    def check_claims(self, claims, sources):
        results = []

        valid_sources = [
            source for source in sources
            if isinstance(source, dict)
            and source.get("status") == "success"
            and source.get("content")
        ]

        source_texts = [
            source["content"].lower()
            for source in valid_sources
        ]

        for claim in claims:
            claim = str(claim).strip()

            if len(claim) < self.MIN_CLAIM_LENGTH:
                results.append({
                    "claim": claim,
                    "status": "needs_review",
                    "reason": "Claim is too short to check reliably."
                })
                continue

            words = self._keywords(claim)

            matches = []

            for index, text in enumerate(source_texts):
                matched = [
                    word for word in words
                    if word in text
                ]

                if len(matched) >= min(3, len(words)):
                    matches.append({
                        "source_url": valid_sources[index].get("url"),
                        "matched_keywords": matched
                    })

            if matches:
                status = "evidence_found"
                reason = (
                    "Related keywords found in source material. "
                    "Manual verification is still required."
                )
            else:
                status = "needs_review"
                reason = "No sufficient keyword overlap found."

            results.append({
                "claim": claim,
                "status": status,
                "matches": matches,
                "reason": reason
            })

        return results

    def _keywords(self, text):
        words = re.findall(
            r"[a-zA-Z0-9\u0900-\u097F]+",
            text.lower()
        )

        stop_words = {
            "the", "and", "for", "that", "this",
            "with", "was", "were", "hai", "hain",
            "tha", "thi", "aur", "ka", "ki", "ke",
            "में", "का", "की", "के", "और", "था"
        }

        return list(dict.fromkeys(
            word for word in words
            if len(word) > 2 and word not in stop_words
        ))


def check_facts(claims, sources):
    checker = FactChecker()
    return checker.check_claims(claims, sources)


if __name__ == "__main__":
    sample_claims = [
        "The historical event happened in 1945."
    ]

    sample_sources = [
        {
            "url": "https://example.com",
            "content": "The historical event happened in 1945.",
            "status": "success"
        }
    ]

    results = check_facts(sample_claims, sample_sources)

    for result in results:
        print(result)
