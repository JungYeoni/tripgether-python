"""
test_carousel.py
ScrapFly API가 게시물(릴스, 사진, 캐러셀)에 대해
어떤 메타데이터(JSON)를 반환하는지 단독으로 테스트합니다.
결과 확인을 위해 JSON 결과를 파일로 저장합니다. 
"""
import os
import json
import re
from urllib.parse import quote
from scrapfly import ScrapflyClient, ScrapeConfig
from dotenv import load_dotenv
import time


# 테스트하고 싶은 캐러셀 인스타그램 게시물 URL (릴스+사진 조합/ only 사진 조합 다 메타데이터 추출 가능)
TEST_URL = "https://www.instagram.com/p/DOS_0oOE_Qy/?img_index=4" 

# 저장될 JSON 파일 이름
OUTPUT_FILENAME = "metadata_output.json"

# --------------------------------

print("🚀 ScrapFly '메타데이터' 단독 테스트를 시작합니다...")
print("(파일 다운로드 안 함, JSON 데이터만 확인)\n")

# 1. .env 파일 로드
load_dotenv()
SCRAPFLY_KEY = os.getenv("SCRAPFLY_KEY")
INSTAGRAM_POST_DOC_ID = os.getenv("INSTAGRAM_POST_DOC_ID", "8845758582119845")
INSTAGRAM_APP_ID = os.getenv("INSTAGRAM_APP_ID", "936619743392459")

if not SCRAPFLY_KEY:
    print("❌ .env 파일에 SCRAPFLY_KEY가 정의되지 않았습니다!")
    exit()

print(f"✅ SCRAPFLY_KEY 로드 성공 (...{SCRAPFLY_KEY[-4:]})")
print(f"✅ DOC_ID: {INSTAGRAM_POST_DOC_ID}")
print(f"✅ APP_ID: {INSTAGRAM_APP_ID}")

client = ScrapflyClient(key=SCRAPFLY_KEY)
start_time = time.time()

try:
    # 1. shortcode 추출 (p, reel, reels 모두 처리)
    match = re.search(r"/(?:p|reel|reels)/([A-Za-z0-9_-]+)", TEST_URL)
    if not match:
        raise ValueError("유효한 인스타그램 게시물/릴스 URL이 아닙니다.")
    shortcode = match.group(1)

    # 2. GraphQL 요청 페이로드 생성
    variables = {'shortcode': shortcode}
    body = f"variables={quote(json.dumps(variables, separators=(',', ':')))}&doc_id={INSTAGRAM_POST_DOC_ID}"

    print(f"[{shortcode}] ScrapFly로 GraphQL API 요청 중...")

    # 3. ScrapFly API 호출 (timeout 파라미터 삭제)
    result = client.scrape(ScrapeConfig(
        url="https://www.instagram.com/graphql/query",
        method="POST",
        body=body,
        headers={
            "content-type": "application/x-www-form-urlencoded",
            "x-ig-app-id": INSTAGRAM_APP_ID
        },
        asp=True, country="US"
    ))

    data = json.loads(result.content)
    media_data = data.get("data", {}).get("xdt_shortcode_media")

    if not media_data:
        print("❌ 오류: 게시물 데이터를 찾을 수 없습니다.")
        print(f"ScrapFly 원본 응답: {result.content}")
        exit()
        
    # 4. 메타데이터 JSON을 파일로 저장
    print("\n--- ✅ API 요청 성공! ---")
    
    try:
        # JSON을 파일로 예쁘게 저장 (한글 깨짐 방지)
        with open(OUTPUT_FILENAME, "w", encoding="utf-8") as f:
            json.dump(media_data, f, indent=2, ensure_ascii=False)
        
        print(f"✅ 메타데이터(JSON)를 '{os.path.abspath(OUTPUT_FILENAME)}' 파일로 저장했습니다.")
        
    except Exception as e:
        print(f"❌ JSON을 파일로 저장하는 중 오류 발생: {e}")

    print("\n------------------------------")
    
    # 💡 캐러셀 데이터가 어디에 있는지 확인
    if "edge_sidecar_to_children" in media_data:
        print("\nℹ️  (참고: 이 게시물은 캐러셀입니다.)")
        print("    └ 'edge_sidecar_to_children' 항목에서 사진/영상 URL을 찾을 수 있습니다.")

except Exception as e:
    print(f"\n❌ 테스트 중 오류가 발생했습니다: {e}")
    if "result" in locals():
        print("\n--- ScrapFly 원본 응답 ---")
        print(result.content)

finally:
    end_time = time.time()
    elapsed_time = end_time - start_time
    print(f"⏱️  총 실행 시간: {elapsed_time:.2f}초")