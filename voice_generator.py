
import asyncio
import argparse
import os
import sys
from pathlib import Path

try:
    import edge_tts
except ImportError:
    print("ERROR: edge-tts is not installed.")
    print("Install it using: pip install edge-tts")
    sys.exit(1)


DEFAULT_VOICE = "hi-IN-SwaraNeural"


async def generate_voice_async(
    text: str,
    output_path: str = "output/voice.mp3",
    voice: str = DEFAULT_VOICE
) -> str:

    if not text or not text.strip():
        raise ValueError("Story text cannot be empty.")

    output = Path(output_path)
    output.parent.mkdir(parents=True, exist_ok=True)

    try:
        communicator = edge_tts.Communicate(
            text=text.strip(),
            voice=voice
        )

        await communicator.save(str(output))

        if not output.exists() or output.stat().st_size == 0:
            raise RuntimeError("Voice file was not generated.")

        return str(output)

    except Exception as error:
        if output.exists():
            output.unlink()

        raise RuntimeError(
            f"Voice generation failed: {error}"
        ) from error


def generate_voice(
    text: str,
    output_path: str = "output/voice.mp3",
    voice: str = DEFAULT_VOICE
) -> str:

    return asyncio.run(
        generate_voice_async(text, output_path, voice)
    )


def main():
    parser = argparse.ArgumentParser(
        description="AI Hindi Hub Voice Generator"
    )

    parser.add_argument(
        "--text",
        default=os.getenv("STORY_TEXT"),
        help="Text to convert into speech"
    )

    parser.add_argument(
        "--output",
        default="output/voice.mp3",
        help="Output MP3 file path"
    )

    parser.add_argument(
        "--voice",
        default=os.getenv("VOICE_NAME", DEFAULT_VOICE),
        help="Microsoft Edge TTS voice name"
    )

    args = parser.parse_args()

    if not args.text:
        parser.error(
            "Provide --text or set STORY_TEXT environment variable."
        )

    try:
        result = generate_voice(
            args.text,
            args.output,
            args.voice
        )

        print(f"SUCCESS: Voice generated at {result}")

    except Exception as error:
        print(f"ERROR: {error}")
        sys.exit(1)


if __name__ == "__main__":
    main()
