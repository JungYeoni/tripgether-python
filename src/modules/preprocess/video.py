import os, glob, subprocess, json, time
from paddleocr import PaddleOCR

video = "input.mp4"
out_dir = "frames"
os.makedirs(out_dir, exist_ok=True)

# 1) 프레임 추출: 2fps
subprocess.run(["ffmpeg", "-y", "-i", video, "-vf", "fps=2", f"{out_dir}/frame_%06d.jpg"], check=True)

# 2) OCR
ocr = PaddleOCR(use_gpu=False, lang="korean", use_angle_cls=True)
results = []
for img in sorted(glob.glob(f"{out_dir}/frame_*.jpg")):
    # 프레임 인덱스→초 단위 타임스탬프(2fps 가정)
    idx = int(os.path.basename(img).split("_")[1].split(".")[0])
    ts = idx / 2.0
    ocr_out = ocr.ocr(img, cls=True)
    lines = []
    for page in ocr_out:
        for box, (text, conf) in page:
            if conf >= 0.6:  # 임계값 튜닝
                lines.append(text)
    text = " ".join(lines).strip()
    if text:
        results.append({"time": ts, "text": text})

# 3) 간단 병합: 인접 3초 이내 동일 텍스트는 병합
merged = []
for r in results:
    if merged and r["text"] == merged[-1]["text"] and r["time"] - merged[-1]["end"] <= 3:
        merged[-1]["end"] = r["time"]
    else:
        merged.append({"start": r["time"], "end": r["time"], "text": r["text"]})

# 4) SRT 저장
def to_srt_time(t):
    ms = int((t - int(t)) * 1000)
    return time.strftime("%H:%M:%S", time.gmtime(int(t))) + f",{ms:03d}"

with open("output.srt", "w", encoding="utf-8") as f:
    for i, seg in enumerate(merged, 1):
        f.write(f"{i}\n")
        f.write(f"{to_srt_time(seg['start'])} --> {to_srt_time(seg['end']+0.5)}\n")
        f.write(seg["text"] + "\n\n")

with open("raw_results.json", "w", encoding="utf-8") as f:
    json.dump(results, f, ensure_ascii=False, indent=2)
