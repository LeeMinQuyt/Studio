"""Small, dependency-free production gate for episodic videos."""

import argparse
import base64
import hashlib
import html
import json
import os
import shutil
import subprocess
import sys
import urllib.error
import urllib.request
from pathlib import Path

if hasattr(sys.stdout, "reconfigure"):
    sys.stdout.reconfigure(encoding="utf-8")
    sys.stderr.reconfigure(encoding="utf-8")

ROOT = Path(__file__).resolve().parent
OUT = ROOT / "output"


def read_episode(path: Path) -> dict:
    data = json.loads(path.read_text(encoding="utf-8"))
    for field in ("series", "episode", "title", "description", "scenes"):
        if field not in data or data[field] in (None, "", []):
            raise ValueError(f"Thiếu trường {field}")
    if not isinstance(data["scenes"], list):
        raise ValueError("scenes phải là danh sách")
    for index, scene in enumerate(data["scenes"], 1):
        for field in ("caption", "image", "audio"):
            if field not in scene:
                raise ValueError(f"Cảnh {index} thiếu {field}")
    return data


def folder(data: dict) -> Path:
    name = str(data["episode"])
    if not name.isdigit():
        raise ValueError("episode phải là số")
    return OUT / f"{int(name):03d}"


def asset(path: Path, name: str) -> Path:
    candidate = (path.parent / name).resolve()
    if not candidate.is_relative_to(path.parent.resolve()):
        raise ValueError("Đường dẫn tài sản phải ở trong thư mục episodes")
    return candidate


def check(path: Path, data: dict, render: bool = False) -> None:
    missing = []
    for scene in data["scenes"]:
        for key in ("image", "audio"):
            if render or key == "image":
                p = asset(path, scene[key])
                if not p.is_file():
                    missing.append(str(p))
    if missing:
        raise ValueError("Thiếu tài sản:\n" + "\n".join(missing))
    print(f"Hợp lệ: {len(data['scenes'])} cảnh")


def preview(path: Path, data: dict) -> Path:
    check(path, data)
    dest = folder(data)
    dest.mkdir(parents=True, exist_ok=True)
    cards = []
    for scene in data["scenes"]:
        picture = asset(path, scene["image"])
        image_name = f"asset-{len(cards):02d}{picture.suffix.lower()}"
        shutil.copy2(picture, dest / image_name)
        cards.append(f'<section><img src="{image_name}" alt="Cảnh phim"><p>{html.escape(scene["caption"])}</p></section>')
    page = f'''<!doctype html><html lang="vi"><meta charset="utf-8"><title>{html.escape(data['title'])}</title>
<style>body{{background:#101016;color:white;font:22px system-ui;margin:0 auto;max-width:600px}}
section{{height:100vh;display:flex;flex-direction:column;justify-content:center;scroll-snap-align:start}}
img{{width:100%;max-height:80vh;object-fit:contain}}p{{padding:0 24px;text-align:center}}html{{scroll-snap-type:y mandatory}}</style>
<h1>{html.escape(data['title'])}</h1>{''.join(cards)}</html>'''
    target = dest / "preview.html"
    target.write_text(page, encoding="utf-8")
    print(target)
    return target


def run(command: list[str]) -> None:
    subprocess.run(command, check=True, stdout=subprocess.DEVNULL)


def binary(name: str) -> str | None:
    local = ROOT / "tools" / f"{name}.exe"
    return str(local) if local.is_file() else shutil.which(name)


def duration(audio: Path) -> float:
    raw = subprocess.check_output([binary("ffprobe"), "-v", "error", "-show_entries", "format=duration", "-of", "default=nokey=1:noprint_wrappers=1", str(audio)], text=True)
    return float(raw.strip())


def srt_time(seconds: float) -> str:
    milliseconds = round(seconds * 1000)
    hours, milliseconds = divmod(milliseconds, 3600000)
    minutes, milliseconds = divmod(milliseconds, 60000)
    secs, milliseconds = divmod(milliseconds, 1000)
    return f"{hours:02d}:{minutes:02d}:{secs:02d},{milliseconds:03d}"


def render(path: Path, data: dict) -> Path:
    check(path, data, render=True)
    if not binary("ffmpeg") or not binary("ffprobe"):
        raise RuntimeError("Cần đặt ffmpeg.exe và ffprobe.exe vào tools/ hoặc PATH")
    dest = folder(data)
    dest.mkdir(parents=True, exist_ok=True)
    clips = []
    subtitles = []
    offset = 0.0
    for index, scene in enumerate(data["scenes"]):
        picture = asset(path, scene["image"])
        audio = asset(path, scene["audio"])
        if picture.suffix.lower() not in (".png", ".jpg", ".jpeg"):
            raise ValueError("Render chỉ nhận ảnh PNG/JPG; ảnh SVG mẫu cần thay bằng ảnh AI")
        clip = dest / f"scene-{index:03d}.mp4"
        seconds = duration(audio) + 0.4
        words = scene["caption"].split()
        groups = [" ".join(words[start:start + 9]) for start in range(0, len(words), 9)]
        for part_index, line in enumerate(groups):
            start = offset + part_index * seconds / len(groups)
            end = offset + (part_index + 1) * seconds / len(groups)
            subtitles.append(f"{len(subtitles) + 1}\n{srt_time(start)} --> {srt_time(end)}\n{line}\n")
        offset += seconds
        motion = ("scale=1200:2134:force_original_aspect_ratio=increase,"
                  "crop=1200:2134,"
                  "zoompan=z='min(zoom+0.00015,1.08)':x='(iw-iw/zoom)/2':y='(ih-ih/zoom)/2':d=1:s=1080x1920:fps=30,"
                  "format=yuv420p")
        run([binary("ffmpeg"), "-y", "-loop", "1", "-framerate", "30", "-i", str(picture), "-i", str(audio), "-t", str(seconds),
             "-vf", motion,
             "-c:v", "libx264", "-c:a", "aac", "-af", "apad", str(clip)])
        clips.append(clip)
    listing = dest / "clips.txt"
    listing.write_text("".join(f"file '{clip.name}'\n" for clip in clips), encoding="utf-8")
    video = dest / "episode.mp4"
    run([binary("ffmpeg"), "-y", "-f", "concat", "-safe", "0", "-i", str(listing), "-c", "copy", str(video)])
    (dest / "episode.srt").write_text("\n".join(subtitles), encoding="utf-8")
    approval = dest / "approval.json"
    approval.unlink(missing_ok=True)
    print(video)
    return video


def digest(path: Path) -> str:
    h = hashlib.sha256()
    with path.open("rb") as stream:
        for chunk in iter(lambda: stream.read(1024 * 1024), b""):
            h.update(chunk)
    return h.hexdigest()


def approve(path: Path, data: dict) -> None:
    dest = folder(data)
    video = dest / "episode.mp4"
    if not video.is_file():
        raise ValueError("Chưa có MP4 để duyệt")
    record = {"sha256": digest(video), "script_sha256": digest(path), "approved": True}
    (dest / "approval.json").write_text(json.dumps(record, ensure_ascii=False, indent=2), encoding="utf-8")
    print("Đã duyệt", video)


def package(path: Path, data: dict) -> None:
    dest = folder(data)
    video = dest / "episode.mp4"
    approval = dest / "approval.json"
    if not video.is_file() or not approval.is_file():
        raise ValueError("Cần render và duyệt trước")
    record = json.loads(approval.read_text(encoding="utf-8"))
    if record.get("sha256") != digest(video) or record.get("script_sha256") != digest(path):
        raise ValueError("Video hoặc kịch bản đã thay đổi sau khi duyệt")
    payload = {"video": str(video), "subtitles": str(dest / "episode.srt"),
               "title": data["title"], "description": data["description"],
               "synthetic_media": True, "approval_sha256": record["sha256"],
               "platforms": {"youtube": "pending", "tiktok": "pending", "facebook": "pending"}}
    target = dest / "publish.json"
    target.write_text(json.dumps(payload, ensure_ascii=False, indent=2), encoding="utf-8")
    print(target)


def roi(cost: int, rpm: int, views: int) -> None:
    revenue = views * rpm / 1000
    needed = cost * 1000 / rpm if rpm > 0 else float("inf")
    print(f"Doanh thu giả định: {revenue:,.0f} đ/tháng")
    print(f"Lãi/lỗ vận hành: {revenue - cost:,.0f} đ/tháng")
    print(f"Lượt xem đủ điều kiện để hòa vốn tháng: {needed:,.0f}")


def init() -> None:
    source = ROOT / "episodes"
    source.mkdir(exist_ok=True)
    sample = source / "demo.json"
    if sample.exists():
        print(sample)
        return
    scenes = [
        ("Một tin nhắn xuất hiện sau ba năm im lặng.", "#402352"),
        ("Người gửi biết điều chỉ hai người từng biết.", "#1d4351"),
        ("Cô quyết định trả lời: Anh là ai?", "#52312b"),
    ]
    for index, (caption, color) in enumerate(scenes, 1):
        svg = f'<svg xmlns="http://www.w3.org/2000/svg" width="1080" height="1920"><rect width="1080" height="1920" fill="{color}"/><text x="540" y="950" fill="white" text-anchor="middle" font-size="80" font-family="Arial">CẢNH {index}</text></svg>'
        (source / f"scene-{index}.svg").write_text(svg, encoding="utf-8")
    data = {"series": "Bản demo", "episode": 0, "title": "Bản demo ba cảnh",
            "description": "Phim tình cảm hư cấu được sản xuất với AI. Giọng nói và hình ảnh là tổng hợp.",
            "scenes": [{"caption": caption, "image": f"scene-{i}.svg", "audio": f"scene-{i}.wav"}
                       for i, (caption, _) in enumerate(scenes, 1)]}
    sample.write_text(json.dumps(data, ensure_ascii=False, indent=2), encoding="utf-8")
    print(sample)


def draft(series: str, episode: int, brief: str, model: str) -> None:
    if episode < 1:
        raise ValueError("episode phải lớn hơn 0")
    target = ROOT / "episodes" / f"{episode:03d}.json"
    if target.exists():
        raise ValueError(f"Không ghi đè kịch bản đã có: {target}")
    prompt = (f"Viết kịch bản phim tình cảm tiếng Việt, tập {episode} của phim {series}. "
              f"Nội dung: {brief}. Dài 3–5 phút khi đọc thành tiếng, 12–18 cảnh. "
              "Trả về đúng một JSON object có title, description, scenes. "
              "Mỗi scene có caption (lời đọc tiếng Việt) và image_prompt (mô tả ảnh tiếng Anh, "
              "nhắc lại ngoại hình nhân vật để nhất quán). Tập có mở đầu thu hút, phát triển, "
              "và kết thúc gây tò mò. Các cảnh phải có biến chuyển thật, tránh lặp mẫu.")
    result = gemini_request({"model": model, "input": prompt,
                             "response_format": {"type": "text", "mime_type": "application/json"}})
    texts = [part["text"] for step in result.get("steps", []) if step.get("type") == "model_output"
             for part in step.get("content", []) if part.get("type") == "text"]
    if not texts:
        raise ValueError("API không trả về kịch bản dạng văn bản")
    generated = json.loads("".join(texts))
    if not generated.get("scenes"):
        raise ValueError("Kịch bản tạo ra không có cảnh")
    scenes = []
    for index, scene in enumerate(generated["scenes"], 1):
        scenes.append({"caption": scene["caption"], "image_prompt": scene["image_prompt"],
                       "image": f"scene-{index}.png", "audio": f"scene-{index}.wav"})
    data = {"series": series, "episode": episode, "title": generated["title"],
            "description": generated["description"] + " Hình ảnh và giọng nói được tạo bằng AI.", "scenes": scenes}
    target.parent.mkdir(exist_ok=True)
    target.write_text(json.dumps(data, ensure_ascii=False, indent=2), encoding="utf-8")
    print(target)


def gemini_request(payload: dict) -> dict:
    key = gemini_key()
    request = urllib.request.Request(
        "https://generativelanguage.googleapis.com/v1beta/interactions",
        data=json.dumps(payload, ensure_ascii=False).encode("utf-8"),
        headers={"x-goog-api-key": key, "Content-Type": "application/json"},
    )
    try:
        with urllib.request.urlopen(request, timeout=300) as response:
            return json.load(response)
    except urllib.error.HTTPError as error:
        raise ValueError(f"Gemini API trả HTTP {error.code}; kiểm tra quyền model, hạn mức và khóa API") from None


def gemini_key() -> str:
    key = os.environ.get("GEMINI_API_KEY")
    if not key:
        secret_file = ROOT / ".env"
        if secret_file.is_file():
            for line in secret_file.read_text(encoding="utf-8-sig").splitlines():
                name, _, value = line.partition("=")
                if name.strip() == "GEMINI_API_KEY":
                    key = value.strip().strip('"')
                    break
    if not key or key == "YOUR_API_KEY_HERE":
        raise ValueError("Cần đặt GEMINI_API_KEY trong biến môi trường hoặc file .env")
    return key


def doctor() -> None:
    print("FFmpeg:", binary("ffmpeg") or "chưa cài")
    print("FFprobe:", binary("ffprobe") or "chưa cài")
    try:
        gemini_key()
        print("Gemini API key: đã cấu hình")
    except ValueError:
        print("Gemini API key: chưa cấu hình")


def interaction_data(result: dict, kind: str) -> bytes:
    for step in reversed(result.get("steps", [])):
        if step.get("type") == "model_output":
            for part in reversed(step.get("content", [])):
                if part.get("type") == kind and part.get("data"):
                    return base64.b64decode(part["data"])
    raise ValueError(f"Gemini API không trả về {kind}")


def create_assets(path: Path, data: dict, max_scenes: int, dry_run: bool,
                  image_model: str, tts_model: str, voice: str) -> None:
    if max_scenes < 1:
        raise ValueError("max-scenes phải lớn hơn 0")
    for index, scene in enumerate(data["scenes"][:max_scenes], 1):
        picture = asset(path, scene["image"])
        speech = asset(path, scene["audio"])
        prompt = scene.get("image_prompt")
        if not prompt and not picture.exists():
            raise ValueError(f"Cảnh {index} thiếu image_prompt")
        if picture.suffix.lower() != ".png" and not picture.exists():
            raise ValueError("Ảnh tạo bởi API cần tên file .png")
        if speech.suffix.lower() != ".wav":
            raise ValueError("Giọng tạo bởi API cần tên file .wav")
        if not picture.exists():
            print(f"Cảnh {index}: tạo ảnh bằng {image_model}: {prompt}")
            if not dry_run:
                result = gemini_request({"model": image_model, "input": prompt,
                                         "response_format": {"type": "image", "mime_type": "image/png",
                                                             "aspect_ratio": "9:16", "image_size": "1K"}})
                picture.write_bytes(interaction_data(result, "image"))
        if not speech.exists():
            print(f"Cảnh {index}: tạo giọng bằng {tts_model}: {scene['caption'][:80]}")
            if not dry_run:
                result = gemini_request({
                    "model": tts_model,
                    "input": [{"type": "user_input", "content": [{"type": "text", "text": scene["caption"],
                               "annotations": [{"type": "speech_metadata", "style": "natural Vietnamese dramatic narration"}]}]}],
                    "response_format": {"type": "audio"},
                    "generation_config": {"speech_config": [{"voice": voice}]},
                })
                speech.write_bytes(interaction_data(result, "audio"))
    if dry_run:
        print("Đây là bản xem trước; chưa gọi API và chưa phát sinh phí")


def main() -> None:
    parser = argparse.ArgumentParser()
    sub = parser.add_subparsers(dest="command", required=True)
    sub.add_parser("init")
    sub.add_parser("doctor")
    writer = sub.add_parser("draft")
    writer.add_argument("--series", required=True)
    writer.add_argument("--episode", type=int, required=True)
    writer.add_argument("--brief", required=True)
    writer.add_argument("--model", default="gemini-3.1-flash-lite")
    assets_parser = sub.add_parser("assets")
    assets_parser.add_argument("episode", type=Path)
    assets_parser.add_argument("--max-scenes", type=int, default=1)
    assets_parser.add_argument("--dry-run", action="store_true")
    assets_parser.add_argument("--image-model", default="gemini-3.1-flash-lite-image")
    assets_parser.add_argument("--tts-model", default="gemini-3.8-flash-lite-tts")
    assets_parser.add_argument("--voice", default="Kore")
    for action in ("check", "preview", "render", "approve", "package"):
        sub.add_parser(action).add_argument("episode", type=Path)
    calculator = sub.add_parser("roi")
    for name in ("cost", "rpm", "views"):
        calculator.add_argument(f"--{name}", type=int, required=True)
    args = parser.parse_args()
    if args.command == "init":
        init()
    elif args.command == "doctor":
        doctor()
    elif args.command == "draft":
        draft(args.series, args.episode, args.brief, args.model)
    elif args.command == "assets":
        path = args.episode.resolve()
        create_assets(path, read_episode(path), args.max_scenes, args.dry_run,
                      args.image_model, args.tts_model, args.voice)
    elif args.command == "roi":
        roi(args.cost, args.rpm, args.views)
    else:
        path = args.episode.resolve()
        data = read_episode(path)
        {"check": lambda: check(path, data), "preview": lambda: preview(path, data),
         "render": lambda: render(path, data), "approve": lambda: approve(path, data),
         "package": lambda: package(path, data)}[args.command]()


if __name__ == "__main__":
    try:
        main()
    except (ValueError, RuntimeError, subprocess.CalledProcessError, FileNotFoundError) as error:
        print(f"Lỗi: {error}", file=sys.stderr)
        sys.exit(1)
