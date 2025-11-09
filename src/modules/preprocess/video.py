"""src.modules.video.py
본문 X, 오디오 X, 영상에만 정보가 담긴 릴스 분석 기능을 위한 모듈입니다.
다운로드 된 릴스 영상에서 유의미한 프레임을 추출합니다. 

"""
import subprocess
from io import BytesIO
from typing import List, Tuple
from PIL import Image
import imagehash
import logging

logger = logging.getLogger(__name__)


def get_video_dimensions(video_stream: BytesIO) -> tuple[int | None, int | None]:
    """
    ffprobe를 사용하여 BytesIO의 비디오 너비와 높이를 반환합니다.
    
    Args:
        video_stream: BytesIO로 저장된 비디오 데이터
    
    Returns:
        (width: int, height: int) 또는 (None, None)
    """
    logger.info("영상 크기 분석 시도 중...")
    
    cmd = [
        "ffprobe", 
        "-v", "error", 
        "-select_streams", "v:0",
        "-show_entries", "stream=width,height", 
        "-of", "csv=s=x:p=0",
        "pipe:0"  # stdin에서 읽음
    ]
    
    try:
        # BytesIO 내용을 ffprobe stdin으로 파이프
        video_stream.seek(0)  # 스트림 처음부터 시작
        result = subprocess.run(
            cmd,
            input=video_stream.read(),  # BytesIO의 바이너리 데이터 전송
            stdout=subprocess.PIPE,
            stderr=subprocess.PIPE,
            check=True
        )
        
        output = result.stdout.decode('utf-8').strip()
        w, h = map(int, output.split('x'))
        logger.info(f"✅ 영상 크기: {w}x{h}")
        return w, h
    
    except FileNotFoundError:
        logger.error("❌ 심각한 오류: 'FileNotFoundError' 발생.")
        logger.error("   'ffprobe'를 찾을 수 없습니다. ffmpeg 설치 확인 필요.")
        return None, None
    
    except subprocess.CalledProcessError as e:
        logger.error("❌ 심각한 오류: 'CalledProcessError' 발생.")
        logger.error(f"   ffprobe가 오류를 내며 종료 (코드: {e.returncode}).")
        logger.error(f"   ffprobe 오류: {e.stderr.decode('utf-8')}")
        return None, None
    
    except Exception as e:
        logger.error(f"❌ 심각한 오류: {type(e).__name__} 발생")
        logger.error(f"   오류 내용: {e}")
        return None, None


def calculate_roi_coordinates(video_width: int, video_height: int, y_start_percent: float, height_percent: float) ->Tuple[int, int, int, int]:
    """
    비디오의 크기와 시작점/높이 비율을 바탕으로 실제 ROI 좌표 (x, y, w, h)를 계산합니다. 

    Args:
        video_width (int): 비디오 너비
        video_heigth (int): 비디오 높이
        y_start_percent (float): ROI 시작 Y좌표 (비율)
        height_percent (float): ROI 시작 높이 (비율)
    
    Returns: 
        tuple[int, int, int, int]: (x, y, w, h)
    """
    roi_x = 0
    roi_y = int(video_height * y_start_percent)
    roi_w = video_width
    roi_h = int(video_height * height_percent)

    return (roi_x, roi_y, roi_w, roi_h)

def get_video_dimensions(reel_url: str) -> tuple[int, int]:
    """
    ffprobe를 사용하여 비디오의 너비와 높이를 반환하고, 실패 시 상세 오류를 출력합니다.

    Args: 
        
    Return: 
    """
    
    print("...영상 크기 분석 시도 중...")
    cmd = [
        "ffprobe", "-v", "error", "-select_streams", "v:0",
        "-show_entries", "stream=width,height", "-of", "csv=s=x:p=0", reel_url 
    ]
    try:
        result = subprocess.check_output(cmd, stderr=subprocess.PIPE).decode('utf-8').strip()
        w, h = map(int, result.split('x'))
        return w, h
    
    # --- 핵심 수정 부분 ---
    except FileNotFoundError:
        print("❌ 심각한 오류: 'FileNotFoundError' 발생.")
        print("   파이썬이 'ffprobe.exe' 파일을 찾지 못했습니다. ffmpeg은 찾았지만 ffprobe는 못 찾는 경우입니다.")
        return None, None
    except subprocess.CalledProcessError as e:
        print("❌ 심각한 오류: 'CalledProcessError' 발생.")
        print(f"   ffprobe가 실행은 되었지만, 오류를 내며 종료되었습니다 (오류 코드: {e.returncode}).")
        print(f"   ffprobe 오류 메시지: {e.stderr.decode('utf-8')}")
        return None, None
    except Exception as e:
        print(f"❌ 심각한 오류: 예상치 못한 오류 발생 - {type(e).__name__}")
        print(f"   오류 내용: {e}")
        return None, None


def calculate_roi_coordinates(video_width: int, video_height: int, y_start_percent: float, height_percent: float) ->Tuple[int, int, int, int]:
    """
    비디오의 크기와 시작점/높이 비율을 바탕으로 실제 ROI 좌표 (x, y, w, h)를 계산합니다. 

    Args:
        video_width (int): 비디오 너비
        video_heigth (int): 비디오 높이
        y_start_percent (float): ROI 시작 Y좌표 (비율)
        height_percent (float): ROI 시작 높이 (비율)
    
    Returns: 
        tuple[int, int, int, int]: (x, y, w, h)
    """
    roi_x = 0
    roi_y = int(video_height * y_start_percent)
    roi_w = video_width
    roi_h = int(video_height * height_percent)

    return (roi_x, roi_y, roi_w, roi_h)

def extract_unique_subtitle_frames(
    video_stream: BytesIO,
    roi_rect: Tuple[int, int, int, int],
    sample_fps: int = 2,
    hash_threshold: int = 5
) -> List[Tuple[float, BytesIO]]:
    
    """
    관심 영역(ROI)의 시각적 변화를 감지하여 자막이 변경된 것으로 추정되는 전체 프레임을 추출합니다.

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