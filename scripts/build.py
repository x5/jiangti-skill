"""
build.py — 从 Claude 生成的中间文件，构建最终的互动题解页面。

用法:
    uv run pipeline/build.py pipeline/problems/斐波那契拆分/

目录结构（由 Claude 生成）:
    problem_name/
        segments.json    — 讲解分段 + 问答数据
        content.html     — 题目特定的 HTML 内容
        config.json      — 主题色、标题等配置

输出:
    problem_name/
        audio.wav        — 带停顿的完整讲解音频
        meta.json        — 问答时间戳元数据
        index.html       — 最终可打开的互动页面
"""

import os, sys, io, json, base64, wave
from pathlib import Path
from openai import OpenAI

# Fix Windows encoding
if sys.platform == "win32":
    sys.stdout.reconfigure(encoding="utf-8", errors="replace")

SCRIPT_DIR = Path(__file__).parent
SKILL_DIR = SCRIPT_DIR.parent
CWD = Path.cwd()

# Load .env (check cwd, skill dir, project root)
for env_file in [CWD / ".env", SKILL_DIR / ".env", CWD.parent / ".env"]:
    if env_file.exists():
        for line in env_file.read_text().splitlines():
            if "=" in line and not line.startswith("#"):
                k, v = line.split("=", 1)
                os.environ.setdefault(k.strip(), v.strip())
        break

client = OpenAI(
    api_key=os.environ.get("MIMO_API_KEY", ""),
    base_url=os.environ.get("MIMO_BASE_URL", "https://api.xiaomimimo.com/v1"),
)

# Template: look in cwd first, then skill dir
TEMPLATE_PATH = CWD / "template_page.html"
if not TEMPLATE_PATH.exists():
    TEMPLATE_PATH = SKILL_DIR / "template.html"
if not TEMPLATE_PATH.exists():
    TEMPLATE_PATH = SKILL_DIR / "template_page.html"

# Themes: look in skill's ref/ first, then cwd/pipeline/
THEMES_PATH = SKILL_DIR / "ref" / "themes.json"
if not THEMES_PATH.exists():
    THEMES_PATH = CWD / "pipeline" / "themes.json"
if not THEMES_PATH.exists():
    THEMES_PATH = CWD / "themes.json"

# ── 主题系统 ──
def load_theme_config(config: dict) -> dict:
    """Merge theme preset with config overrides. Config keys override theme values."""
    theme_name = config.get("theme", "warm")
    themes = json.loads(THEMES_PATH.read_text(encoding="utf-8"))
    if theme_name not in themes:
        print(f"  ⚠️ 未知主题 '{theme_name}'，使用默认 'warm'")
        theme_name = "warm"
    theme = themes[theme_name]
    # Config overrides theme
    merged = {**theme, **config}
    merged["_theme_name"] = theme_name
    return merged


# ── TTS 风格 ──
TTS_STYLE = (
    "A professional, patient math tutor named {teacher}, teaching a student named {kid}. "
    "Clear, confident, warm but not overly childish. Like a knowledgeable older sister who respects "
    "the student's intelligence. Explains concepts step by step with logical reasoning. "
    "Uses {kid}'s name naturally to keep engagement. Moderate pace, clear enunciation, "
    "emphasizes key mathematical terms. Not sing-song or exaggerated — calm and competent."
)


def generate_segment(text: str, style: str) -> bytes:
    """Generate audio for a single text segment, return WAV bytes."""
    completion = client.chat.completions.create(
        model="mimo-v2.5-tts",
        messages=[
            {"role": "user", "content": style},
            {"role": "assistant", "content": text},
        ],
        audio={"format": "wav", "voice": "Chloe"},
    )
    return base64.b64decode(completion.choices[0].message.audio.data)


def make_silence(duration_sec: float, params: tuple) -> bytes:
    nchannels, sampwidth, framerate = params[:3]
    n_frames = int(framerate * duration_sec)
    return b'\x00' * (n_frames * nchannels * sampwidth)


def concat_segments(segment_audios: list, silence_gaps: list) -> tuple:
    """Concatenate WAV segments with silence gaps. Returns (wav_bytes, timestamps)."""
    first = io.BytesIO(segment_audios[0])
    with wave.open(first, 'rb') as w:
        params = w.getparams()

    output = io.BytesIO()
    with wave.open(output, 'wb') as out:
        out.setnchannels(params.nchannels)
        out.setsampwidth(params.sampwidth)
        out.setframerate(params.framerate)

        timestamps = []
        current_time = 0.0

        for i, seg_audio in enumerate(segment_audios):
            seg_io = io.BytesIO(seg_audio)
            with wave.open(seg_io, 'rb') as w:
                frames = w.readframes(w.getnframes())
                seg_duration = w.getnframes() / w.getframerate()

            timestamps.append(current_time)
            out.writeframes(frames)
            current_time += seg_duration

            if i < len(silence_gaps):
                gap = silence_gaps[i]
                out.writeframes(make_silence(gap, params))
                current_time += gap

    output.seek(0)
    return output.read(), timestamps


def get_duration(audio_bytes: bytes) -> float:
    seg_io = io.BytesIO(audio_bytes)
    with wave.open(seg_io, 'rb') as w:
        return w.getnframes() / w.getframerate()


def build_audio(segments: list, style: str, out_dir: Path):
    """Generate TTS audio from segments, return metadata."""
    segment_audios = []
    silence_gaps = []
    meta = {"segments": [], "questions": []}

    for i, seg in enumerate(segments):
        seg_type = seg["type"]
        text = seg["text"]

        print(f"  [{i+1}/{len(segments)}] {seg_type}: {text[:40]}...")
        audio_bytes = generate_segment(text, style)
        segment_audios.append(audio_bytes)
        duration = get_duration(audio_bytes)

        if seg_type == "question":
            q = seg["question"]
            silence_gaps.append(q["countdown"])
            meta["questions"].append({
                "segment_index": i,
                "countdown": q["countdown"],
                "question": q["question"],
                "answer": q["answer"],
                "options": q["options"],
            })
            print(f"    -> Q: {q['question']} (pause {q['countdown']}s)")
        else:
            silence_gaps.append(1.0)
            print(f"    -> ({duration:.1f}s)")

    silence_gaps.pop()  # no gap after last segment

    print("  Concatenating...")
    wav_bytes, timestamps = concat_segments(segment_audios, silence_gaps)

    # Build final metadata
    for i, ts in enumerate(timestamps):
        meta["segments"].append({"index": i, "start": round(ts, 2)})
    for q in meta["questions"]:
        idx = q["segment_index"]
        q["pause_start"] = round(timestamps[idx] + get_duration(segment_audios[idx]), 2)

    audio_path = out_dir / "audio.wav"
    meta_path = out_dir / "meta.json"
    audio_path.write_bytes(wav_bytes)
    meta_path.write_text(json.dumps(meta, ensure_ascii=False, indent=2), encoding="utf-8")

    total = len(wav_bytes) / (params.nchannels * params.sampwidth * params.framerate) if False else len(wav_bytes) / (1 * 2 * 16000)
    print(f"  -> {audio_path.name} (~{total:.0f}s), {meta_path.name}")
    return meta


def build_html(config: dict, content_html: str, meta: dict, out_dir: Path):
    """Merge template with content and config to produce final HTML."""
    template = TEMPLATE_PATH.read_text(encoding="utf-8")

    # Embed questions data directly (no fetch needed for file:// protocol)
    questions_json = json.dumps(meta.get("questions", []), ensure_ascii=False)

    # Build replacement map: {{UPPER_KEY}} -> config value
    replacements = {
        "{{AUDIO_FILE}}": "audio.wav",
        "{{META_FILE}}": "meta.json",
        "{{CONTENT_HTML}}": content_html,
        "{{QUESTIONS_DATA}}": questions_json,
    }
    # All config keys become {{KEY_UPPER}} placeholders
    for key, value in config.items():
        if key.startswith("_"):  # skip internal keys like _theme_name
            continue
        replacements["{{" + key.upper() + "}}"] = str(value)

    html = template
    for key, value in replacements.items():
        html = html.replace(key, value)

    # Fallback: any remaining placeholders default to empty
    import re
    html = re.sub(r'\{\{[A-Z_]+\}\}', '', html)

    out_path = out_dir / "index.html"
    out_path.write_text(html, encoding="utf-8")
    print(f"  -> {out_path.name}")
    return out_path


def main():
    if len(sys.argv) < 2:
        print("用法: uv run build.py <problem_dir>")
        print("示例: uv run build.py problems/斐波那契拆分/")
        sys.exit(1)

    problem_dir = Path(sys.argv[1])
    if not problem_dir.exists():
        print(f"目录不存在: {problem_dir}")
        sys.exit(1)

    # Read inputs
    segments_path = problem_dir / "segments.json"
    content_path = problem_dir / "content.html"
    config_path = problem_dir / "config.json"

    for p in [segments_path, content_path, config_path]:
        if not p.exists():
            print(f"缺少文件: {p}")
            sys.exit(1)

    segments = json.loads(segments_path.read_text(encoding="utf-8"))
    content_html = content_path.read_text(encoding="utf-8")
    config = json.loads(config_path.read_text(encoding="utf-8"))

    # Load theme preset, merge with config overrides
    config = load_theme_config(config)

    teacher = config.get("teacher_name", "糖糖老师")
    kid = config.get("kid_name", "小朋友")
    style = TTS_STYLE.format(teacher=teacher, kid=kid)

    print(f"\n{'='*50}")
    print(f"构建: {config.get('title', problem_dir.name)}")
    print(f"主题: {config.get('_theme_name', 'warm')}")
    print(f"老师: {teacher}, 小朋友: {kid}")
    print(f"分段: {len(segments)} 段")
    print(f"{'='*50}\n")

    # Step 1: Generate audio
    print("[1/2] 生成音频...")
    meta = build_audio(segments, style, problem_dir)

    # Step 2: Generate HTML
    print("\n[2/2] 生成 HTML...")
    build_html(config, content_html, meta, problem_dir)

    print(f"\n完成！打开 {problem_dir / 'index.html'} 即可使用。")


if __name__ == "__main__":
    main()
