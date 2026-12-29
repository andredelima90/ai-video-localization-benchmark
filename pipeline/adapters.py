"""Provider boundary and a deterministic offline implementation."""

from abc import ABC, abstractmethod
import json
import os
import shutil
import time
from urllib.error import HTTPError, URLError
from urllib.parse import urlsplit
from urllib.request import HTTPRedirectHandler, Request, build_opener


class StageError(RuntimeError):
    """A sanitized, operator-actionable error for an adapter stage."""


class Adapter(ABC):
    @abstractmethod
    def transcribe(self, segment):
        """Audit the source speech without changing the approved script."""

    @abstractmethod
    def separate_audio(self, segment):
        """Return the background retained for mixing."""

    @abstractmethod
    def synthesize_voice(self, segment, budget):
        """Produce a voice track within the approved timing budget."""

    @abstractmethod
    def lip_sync(self, segment, voice):
        """Align a face-isolated video segment to the synthesized voice."""

    @abstractmethod
    def mix(self, segment, stems, voice, picture, output):
        """Return metadata for the completed segment mix."""


class DryRunAdapter(Adapter):
    def transcribe(self, segment):
        return {"source_characters": len(segment["source_text"]), "simulated": True}

    def separate_audio(self, segment):
        return {"tracks": ["dialogue", "background"], "simulated": True}

    def synthesize_voice(self, segment, budget):
        return {"duration_seconds": budget["estimated_seconds"], "simulated": True}

    def lip_sync(self, segment, voice):
        return {"alignment": "simulated", "simulated": True}

    def mix(self, segment, stems, voice, picture, output):
        return {"duration_seconds": round(segment["end"] - segment["start"], 3), "simulated": True}


class _NoRedirect(HTTPRedirectHandler):
    def redirect_request(self, req, fp, code, msg, headers, newurl):
        return None


def _host_is(url, host, *, subdomains=False):
    try:
        parsed = urlsplit(url)
        hostname = parsed.hostname or ""
        return (
            parsed.scheme == "https" and parsed.netloc == hostname
            and (hostname == host or (subdomains and hostname.endswith("." + host)))
            and not parsed.fragment
        )
    except (ValueError, TypeError, AttributeError):
        return False


class FalAdapter(Adapter):
    """Opt-in live adapter against documented public queue endpoints."""

    _ROOT = "https://queue.fal.run"
    _MAX_WAIT = 180

    def __init__(self):
        try:
            self._key = os.environ["FAL_KEY"]
        except KeyError:
            raise StageError("Set FAL_KEY in the environment before using --live.") from None
        if not self._key or any(character.isspace() for character in self._key):
            raise StageError("FAL_KEY must be a nonempty credential without whitespace.")
        self._opener = build_opener(_NoRedirect())

    def _json_request(self, url, payload=None):
        if not _host_is(url, "queue.fal.run"):
            raise StageError("Provider returned an unexpected queue address.")
        body = json.dumps(payload).encode("utf-8") if payload is not None else None
        request = Request(url, data=body, headers={
            "Authorization": "Key " + self._key,
            "Content-Type": "application/json",
            "Accept": "application/json",
        })
        try:
            with self._opener.open(request, timeout=30) as response:
                result = json.loads(response.read(4_000_001))
        except HTTPError as error:
            raise StageError(f"Provider returned HTTP {error.code}. Check the model and request in the provider console.") from None
        except (URLError, TimeoutError, OSError, ValueError):
            raise StageError("Provider connection or response failed. Check the provider console before retrying.") from None
        if not isinstance(result, dict):
            raise StageError("Provider returned an invalid JSON object.")
        return result

    def _job(self, model, payload):
        job = self._json_request(f"{self._ROOT}/{model}", payload)
        status_url, result_url = job.get("status_url"), job.get("response_url")
        if not all(_host_is(url, "queue.fal.run") for url in (status_url, result_url)):
            raise StageError("Provider returned incomplete or unexpected queue links.")
        deadline = time.monotonic() + self._MAX_WAIT
        while time.monotonic() < deadline:
            status = self._json_request(status_url).get("status")
            if status == "COMPLETED":
                return self._json_request(result_url)
            if status not in ("IN_QUEUE", "IN_PROGRESS"):
                raise StageError("Provider job did not complete. Check the provider console before retrying.")
            time.sleep(2)
        raise StageError("Provider job timed out and may still be running. Check the provider console before retrying.")

    @staticmethod
    def _file(result, key):
        item = result.get(key)
        url = item.get("url") if isinstance(item, dict) else None
        if not _host_is(url, "fal.media", subdomains=True):
            raise StageError("Provider response is missing a valid media file.")
        return url

    def transcribe(self, segment):
        result = self._job("fal-ai/whisper", {"audio_url": segment["media"]["audio_url"]})
        if not isinstance(result.get("text"), str):
            raise StageError("Provider response is missing a transcript.")
        return {"source_characters": len(result["text"])}

    def separate_audio(self, segment):
        result = self._job("fal-ai/sam-audio/separate", {
            "audio_url": segment["media"]["audio_url"], "prompt": "spoken dialogue",
        })
        return {"background_url": self._file(result, "residual")}

    def synthesize_voice(self, segment, budget):
        result = self._job("fal-ai/minimax/speech-2.8-hd", {
            "text": segment["localized_text"], "voice_setting": {"voice_id": segment["media"]["voice"]},
        })
        milliseconds = result.get("duration_ms")
        if type(milliseconds) is not int or milliseconds <= 0:
            raise StageError("Provider response is missing the synthesized speech duration.")
        if milliseconds > round(budget["budget_seconds"] * 1000):
            raise StageError("Synthesized speech exceeds the approved window. Shorten the line or revise its timing.")
        return {"audio_url": self._file(result, "audio"), "duration_seconds": milliseconds / 1000}

    def lip_sync(self, segment, voice):
        result = self._job("fal-ai/latentsync", {
            "video_url": segment["media"]["video_url"], "audio_url": voice["audio_url"],
        })
        return {"video_url": self._file(result, "video")}

    def mix(self, segment, stems, voice, picture, output):
        duration = round((segment["end"] - segment["start"]) * 1000)

        def track(name, kind, url, length):
            return {"id": name, "type": kind, "keyframes": [{
                "url": url, "timestamp": 0, "duration": length,
            }]}

        # The visual track carries picture. Dialogue is explicit only when the
        # source is a silent plate rather than an aligned clip with its dub.
        visual = picture["video_url"] if picture else segment["media"]["video_url"]
        tracks = [
            track("picture", "video", visual, duration),
            track("background", "audio", stems["background_url"], duration),
        ]
        if picture is None:
            tracks.append(track("dub", "audio", voice["audio_url"], round(voice["duration_seconds"] * 1000)))
        result = self._job("fal-ai/ffmpeg-api/compose", {"tracks": tracks})
        url = self._file({"output": {"url": result.get("video_url")}}, "output")
        filename = segment["id"] + ".mp4"
        partial = output / (filename + ".partial")
        try:
            with self._opener.open(Request(url), timeout=45) as response, partial.open("xb") as handle:
                shutil.copyfileobj(response, handle)
            if partial.stat().st_size == 0:
                raise StageError("The rendered clip was empty. Check the provider console.")
            partial.replace(output / filename)
        except (URLError, OSError):
            raise StageError("Could not download the rendered clip. Check the provider console.") from None
        finally:
            partial.unlink(missing_ok=True)
        return {"artifact": filename, "duration_seconds": duration / 1000}
