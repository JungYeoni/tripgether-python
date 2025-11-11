"""src.modules.audio.py
다운로드 된 릴스/숏츠 영상에서 오디오를 추출합니다.
"""
import subprocess
import logging
from io import BytesIO

logger = logging.getLogger(__name__)

def get_audio(video_stream: BytesIO) -> BytesIO:
    """
    FFmpeg를 사용해 비디오 파일에서 오디오를 추출하여 WAV 파일로 저장합니다.

    Args:
        - video_stream(BytesIO): 릴스 영상 인메모리 바이너리 파일
    
    Returns:
        - audio_bytes(BytesIO): 릴스 오디오 인메모리 바이너리 파일
    """

    # FFmpeg 명령어:
    # -i: 입력 파일
    # -vn: 비디오 스트림 비활성화
    # -acodec pcm_s16le: 16비트 WAV 포맷으로 인코딩 (Whisper에 적합)
    # -ar 16000: 샘플링 레이트를 16kHz로 설정
    # -ac 1: 오디오 채널을 모노(1)로 설정
    # -y: 동일한 이름의 파일이 있을 경우 덮어쓰기
    
    # FFmpeg 명령어: 입력(-i)을 표준 입력(pipe:0)으로, 출력을 표준 출력(pipe:1)으로 설정
    command = [
        'ffmpeg',
        '-i', 'pipe:0',
        '-vn',
        '-acodec', 'pcm_s16le',
        '-ar', '16000',
        '-ac', '1',
        '-f', 'wav',
        'pipe:1'
    ]

    try:
        # Popen을 사용하여 stdin으로 비디오 데이터를 전달하고, stdout으로 오디오 데이터를 받음
        process = subprocess.Popen(command, stdin=subprocess.PIPE, stdout=subprocess.PIPE, stderr=subprocess.PIPE)
        audio_bytes, err = process.communicate(input=video_stream.read())

        if process.returncode != 0:
            logger.error(f"오디오 추출 중 FFmpeg 오류 발생: {err.decode()}")
            return None

        return BytesIO(audio_bytes)

    except subprocess.CalledProcessError as e:
        logger.error(f"오디오 추출 중 FFmpeg 오류 발생: {e.stderr.decode()}")
        return False
