"""src.modules.video.py
본문 X, 오디오 X, 영상에만 정보가 담긴 릴스 분석 기능을 위한 모듈입니다.
다운로드 된 릴스 영상에서 유의미한 프레임을 추출합니다. 
"""
import subprocess
from io import BytesIO
from typing import List, Tuple
from PIL import Image
import imagehash


def extract_unique_subtitle_frames(
    video_stream: BytesIO,
    roi_rect: Tuple[int, int, int, int],
    sample_fps: int = 2,
    hash_threshold: int = 5
) -> List[Tuple[float, BytesIO]]:
    """
    관심 영역(ROI)의 시각적 변화를 감지하여 자막이 변경된 것으로 추정되는
    고유한 전체 프레임을 추출합니다.

    Args:
        video_stream: 동영상 데이터 스트림.
        roi_rect: (x, y, 너비, 높이) 형태의 관심 영역 사각형.
        sample_fps: 초당 샘플링할 프레임 수.
        hash_threshold: 이미지 해시 값의 차이 기준. 이 값보다 크면 다른 이미지로 판단.

    Returns:
        (타임스탬프, 전체 프레임 BytesIO) 형태의 튜플 리스트.
    """
    video_stream.seek(0)
    video_bytes = video_stream.read()
    
    # 1단계: ROI 영역만 샘플링하여 변화 시점 찾기
    print("📊 1단계: 관심 영역(자막 위치)의 변화를 감지하는 중...")
    
    x, y, w, h = roi_rect
    vf_crop = f"crop={w}:{h}:{x}:{y}"
    
    cmd_detect = [
        "ffmpeg", "-hide_banner", "-i", "pipe:0",
        "-vf", f"fps={sample_fps},{vf_crop}",
        "-c:v", "png", "-f", "image2pipe", "pipe:1"
    ]

    proc_detect = subprocess.Popen(cmd_detect, stdin=subprocess.PIPE, stdout=subprocess.PIPE, stderr=subprocess.PIPE)
    out_bytes, _ = proc_detect.communicate(input=video_bytes)

    # FFmpeg 스트림을 개별 PNG 프레임으로 분리
    png_sig = b"\x89PNG\r\n\x1a\n"
    roi_frames = out_bytes.split(png_sig)[1:] # 첫 분리 결과는 비어있으므로 제외

    unique_timestamps = []
    last_hash = None

    for i, frame_data in enumerate(roi_frames):
        current_time = i / sample_fps
        
        try:
            # 해시 비교로 시각적 중복 제거
            frame_stream = BytesIO(png_sig + frame_data)
            current_hash = imagehash.phash(Image.open(frame_stream))
            
            if last_hash is None or (current_hash - last_hash) > hash_threshold:
                unique_timestamps.append(current_time)
                last_hash = current_hash
        except Exception:
            # 손상된 프레임 등 예외 처리
            continue

    print(f"✅ 총 {len(unique_timestamps)}개의 의미 있는 변화 지점을 찾았습니다.")

    # 2단계: 감지된 시점의 '전체' 프레임 추출
    if not unique_timestamps:
        return []

    print(f"\n🖼️ 2단계: {len(unique_timestamps)}개의 최종 프레임 추출 중...")
    
    final_frames = []
    for t in unique_timestamps:
        cmd_extract = [
            "ffmpeg", "-hide_banner", "-loglevel", "error", 
            "-ss", str(t), "-i", "pipe:0", "-vframes", "1",
            "-c:v", "png", "-f", "image2pipe", "pipe:1"
        ]
        proc_extract = subprocess.Popen(cmd_extract, stdin=subprocess.PIPE, stdout=subprocess.PIPE, stderr=subprocess.PIPE)
        frame_bytes, _ = proc_extract.communicate(input=video_bytes)
        
        if frame_bytes:
            final_frames.append((t, BytesIO(frame_bytes)))

    return final_frames