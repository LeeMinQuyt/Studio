import base64
import json

import pytest

import movie


def test_assets_create_image_and_voice_once(tmp_path, monkeypatch):
    episode = tmp_path / "001.json"
    data = {"series": "S", "episode": 1, "title": "T", "description": "D",
            "scenes": [{"caption": "Xin chào", "image_prompt": "a woman in the rain",
                        "image": "scene-1.png", "audio": "scene-1.wav"}]}
    episode.write_text(json.dumps(data), encoding="utf-8")
    calls = []

    def fake_api(payload):
        calls.append(payload)
        kind = "image" if len(calls) == 1 else "audio"
        return {"steps": [{"type": "model_output", "content": [{"type": kind,
                 "data": base64.b64encode(kind.encode()).decode()}]}]}

    monkeypatch.setattr(movie, "gemini_request", fake_api)
    movie.create_assets(episode, data, 1, False, "image-model", "voice-model", "Kore")
    movie.create_assets(episode, data, 1, False, "image-model", "voice-model", "Kore")
    assert len(calls) == 2
    assert (tmp_path / "scene-1.png").read_bytes() == b"image"
    assert (tmp_path / "scene-1.wav").read_bytes() == b"audio"


def test_draft_writes_episode_from_api_json(tmp_path, monkeypatch):
    monkeypatch.setattr(movie, "ROOT", tmp_path)
    generated = {"title": "Tập mới", "description": "Mô tả", "scenes":
                 [{"caption": "Lời kể", "image_prompt": "cinematic frame"}]}
    monkeypatch.setattr(movie, "gemini_request", lambda payload: {
        "steps": [{"type": "model_output", "content": [{"type": "text", "text": json.dumps(generated)}]}]})
    movie.draft("Phim", 2, "Chuyện mới", "text-model")
    data = json.loads((tmp_path / "episodes" / "002.json").read_text(encoding="utf-8"))
    assert data["scenes"][0]["image"] == "scene-1.png"
    assert data["scenes"][0]["audio"] == "scene-1.wav"


def test_package_requires_exact_approved_video_and_script(tmp_path, monkeypatch):
    monkeypatch.setattr(movie, "OUT", tmp_path / "output")
    episode = tmp_path / "001.json"
    data = {"series": "S", "episode": 1, "title": "T", "description": "D", "scenes":
            [{"caption": "Lời", "image": "one.png", "audio": "one.wav"}]}
    episode.write_text(json.dumps(data), encoding="utf-8")
    dest = movie.folder(data)
    dest.mkdir(parents=True)
    (dest / "episode.mp4").write_bytes(b"video")
    movie.approve(episode, data)
    movie.package(episode, data)
    (dest / "episode.mp4").write_bytes(b"edited")
    with pytest.raises(ValueError, match="thay đổi"):
        movie.package(episode, data)
