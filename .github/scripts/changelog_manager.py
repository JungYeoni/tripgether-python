#!/usr/bin/env python3
"""
changelog_manager.py

통합 체인지로그 매니저 스크립트.

서브커맨드:
  - update-from-summary: CodeRabbit Summary HTML을 파싱하여 CHANGELOG.json 갱신
  - generate-md        : CHANGELOG.json을 기반으로 CHANGELOG.md 재생성
  - export             : 특정 버전의 릴리즈 노트를 생성하여 stdout 또는 파일로 저장

사용 예:
  python3 changelog_manager.py update-from-summary
  python3 changelog_manager.py generate-md
  python3 changelog_manager.py export --version 0.0.2 --output release_notes.txt
"""

from __future__ import annotations

import argparse
import html
import json
import os
import re
import sys
import traceback
from html.parser import HTMLParser


# ----------------------------- 공통 유틸 -----------------------------

def _normalize_text(text: str) -> str:
    return html.unescape(text).strip()


def _clean_summary_noise(text: str) -> str:
    """
    Summary 텍스트에서 불필요한 노이즈 제거.

    제거 대상:
    1. HTML 주석 (<!-- ... -->)
    2. CodeRabbit Tip 메시지 (여러 형식)
    3. 남은 HTML 태그
    4. 불필요한 연속 빈 줄

    Args:
        text: 원본 텍스트

    Returns:
        정리된 텍스트
    """
    if not text:
        return text

    # 1. HTML 주석 제거 (<!-- ... -->)
    text = re.sub(r'<!--.*?-->', '', text, flags=re.DOTALL)

    # 2. CodeRabbit Tip 줄 제거 (여러 패턴)
    # 패턴 1: ✏️ Tip: ... (이모지 포함)
    text = re.sub(r'^.*?✏️\s*Tip:.*$', '', text, flags=re.MULTILINE)

    # 패턴 2: <sub>✏️ Tip: ...</sub> (HTML 태그로 감싼 경우)
    text = re.sub(r'<sub>.*?✏️\s*Tip:.*?</sub>', '', text, flags=re.IGNORECASE | re.DOTALL)

    # 패턴 3: Tip: ... (이모지 없이 시작하는 경우)
    text = re.sub(r'^\s*Tip:.*$', '', text, flags=re.MULTILINE | re.IGNORECASE)

    # 패턴 4: <sub>Tip: ...</sub> (이모지 없는 HTML 태그)
    text = re.sub(r'<sub>\s*Tip:.*?</sub>', '', text, flags=re.IGNORECASE | re.DOTALL)

    # 3. 남은 HTML 태그 제거
    text = re.sub(r'<[^>]+>', '', text)

    # 4. 연속된 빈 줄 정리 (3개 이상 → 2개)
    text = re.sub(r'\n{3,}', '\n\n', text)

    # 5. 앞뒤 공백 제거
    text = text.strip()

    return text


# ------------------------- Summary HTML 파서 -------------------------

class _SummaryHTMLParser(HTMLParser):
    """CodeRabbit Summary 섹션 전용 HTML 파서"""

    def __init__(self) -> None:
        super().__init__(convert_charrefs=True)
        self.summary_triggered = False
        self.in_summary_list = False
        self.summary_ul_depth = 0
        self.current_tag_stack: list[str] = []

        # 카테고리 상태
        self.current_category_title_parts: list[str] = []
        self.collecting_category_title = False
        self.seen_nested_ul_in_category = False

        # 아이템 상태
        self.collecting_item = False
        self.current_item_parts: list[str] = []

        # 결과
        self.categories: list[dict] = []  # {title: str, items: [str]}

    def handle_starttag(self, tag, attrs):
        self.current_tag_stack.append(tag)
        if tag == 'ul':
            if self.summary_triggered and not self.in_summary_list:
                self.in_summary_list = True
                self.summary_ul_depth = 1
            elif self.in_summary_list:
                self.summary_ul_depth += 1
            if self.in_summary_list and self.collecting_category_title and not self.seen_nested_ul_in_category:
                self.seen_nested_ul_in_category = True
        if tag == 'li' and self.in_summary_list:
            if self.summary_ul_depth == 1:
                self.current_category_title_parts = []
                self.collecting_category_title = True
                self.seen_nested_ul_in_category = False
                self.categories.append({"title": "", "items": []})
            elif self.summary_ul_depth >= 2 and self.seen_nested_ul_in_category:
                self.collecting_item = True
                self.current_item_parts = []

    def handle_endtag(self, tag):
        if not self.current_tag_stack:
            return
        if tag == 'li' and self.in_summary_list:
            if self.collecting_item:
                item_text = _normalize_text(''.join(self.current_item_parts))
                if item_text:
                    self.categories[-1]["items"].append(item_text)
                self.collecting_item = False
                self.current_item_parts = []
            elif self.collecting_category_title:
                title_text = _normalize_text(''.join(self.current_category_title_parts))
                if title_text:
                    self.categories[-1]["title"] = title_text
                self.collecting_category_title = False
                self.current_category_title_parts = []
        if tag == 'ul' and self.in_summary_list:
            self.summary_ul_depth -= 1
            if self.summary_ul_depth == 0:
                self.in_summary_list = False
                self.summary_triggered = False
        if self.current_tag_stack and self.current_tag_stack[-1] == tag:
            self.current_tag_stack.pop()
        elif self.current_tag_stack:
            self.current_tag_stack.pop()

    def handle_data(self, data):
        text = _normalize_text(data)
        if not text:
            return
        if self.current_tag_stack and self.current_tag_stack[-1] == 'h2':
            if 'summary by coderabbit' in text.lower():
                self.summary_triggered = True
            return
        if self.in_summary_list:
            if self.collecting_item:
                self.current_item_parts.append(text)
            elif self.collecting_category_title and not self.seen_nested_ul_in_category:
                self.current_category_title_parts.append(text)


def _parse_summary_by_coderabbit(html_content: str) -> dict:
    parser = _SummaryHTMLParser()
    parser.feed(html_content)
    detected: dict[str, dict] = {}
    for idx, cat in enumerate(parser.categories):
        title = (cat.get("title") or "").strip()
        items = [it for it in (cat.get("items") or []) if it]
        if not title and not items:
            continue
        safe_key = re.sub(r'[^a-zA-Z0-9가-힣]', '_', title.lower()).strip('_') if title else f"category_{idx}"
        if not safe_key:
            safe_key = f"category_{idx}"
        detected[safe_key] = {
            'title': title or f"Category {idx}",
            'items': items,
        }
    return detected


def _parse_summary_markdown(md_content: str) -> dict:
    """
    Markdown 형식의 CodeRabbit Summary 파싱 (3단계 폴백).

    예상 형식:
    ## Summary by CodeRabbit

    * **버그 수정**
      * OCR 입력 처리 개선으로 다양한 형식 지원
      * 빈 콘텐츠 응답에 대한 오류 감지 강화

    * **Chores**
      * 버전 0.1.39로 업그레이드

    Returns:
        dict: {category_key: {title: str, items: [str]}}
    """
    # 1단계: 정밀 파싱 (현재 CodeRabbit 형식)
    detected = _parse_markdown_precise(md_content)
    if detected:
        return detected

    # 2단계: 관대한 파싱 (형식 변형 대응)
    detected = _parse_markdown_lenient(md_content)
    if detected:
        return detected

    # 3단계: 휴리스틱 파싱 (최후 수단)
    return _parse_markdown_heuristic(md_content)


def _parse_markdown_precise(md_content: str) -> dict:
    """
    정밀 파서: 현재 CodeRabbit 형식에 최적화.

    형식: * **카테고리**\n  * 항목
    """
    detected: dict[str, dict] = {}

    # 패턴 1: * **카테고리** (bold 있음, 들여쓰기 2칸)
    pattern_bold = r'\*\s*\*\*(.+?)\*\*\s*\n((?:\s{2}\*\s+.+(?:\n|$))*)'
    matches = re.findall(pattern_bold, md_content, re.MULTILINE)

    for idx, (category_title, items_text) in enumerate(matches):
        category_title = category_title.strip()

        # 항목 추출: "  * 항목 내용"
        item_pattern = r'\s{2}\*\s+(.+)'
        items = re.findall(item_pattern, items_text)
        items = [item.strip() for item in items if item.strip()]

        if not category_title and not items:
            continue

        safe_key = re.sub(r'[^a-zA-Z0-9가-힣]', '_', category_title.lower()).strip('_')
        if not safe_key:
            safe_key = f"category_{idx}"

        detected[safe_key] = {
            'title': category_title,
            'items': items,
        }

    return detected


def _parse_markdown_lenient(md_content: str) -> dict:
    """
    관대한 파서: 형식 변형에 대응.

    지원:
    - 들여쓰기 1~8칸 (탭 포함)
    - bold 선택적 (**제목** 또는 제목)
    - 다양한 리스트 마커 (*, -, +, 숫자.)
    - 빈 줄 허용
    """
    # 탭을 공백 4개로 변환
    content = md_content.replace('\t', '    ')

    detected: dict[str, dict] = {}

    # 패턴: 카테고리 + 중첩 항목
    # (?:^|\n) : 줄 시작
    # [\*\-\+] : 리스트 마커
    # \s*\*\*? : bold 시작 (선택)
    # ([^\*\n]+?) : 카테고리명
    # \*\*?\s* : bold 끝 (선택)
    pattern = r'(?:^|\n)([\*\-\+]|\d+\.)\s*(\*\*)?([^\*\n]+?)(\*\*)?\s*\n((?:(?:^|\n)\s{1,8}[\*\-\+]\s+.+)*)'

    matches = re.findall(pattern, content, re.MULTILINE)

    for idx, (marker, bold_start, category_title, bold_end, items_text) in enumerate(matches):
        category_title = category_title.strip()

        # 항목 추출: 들여쓰기 있는 리스트
        item_pattern = r'(?:^|\n)\s{1,8}[\*\-\+]\s+(.+)'
        items = re.findall(item_pattern, items_text, re.MULTILINE)
        items = [item.strip() for item in items if item.strip()]

        if not category_title and not items:
            continue

        # 너무 긴 제목은 카테고리가 아닐 가능성
        if len(category_title) > 100:
            continue

        safe_key = re.sub(r'[^a-zA-Z0-9가-힣]', '_', category_title.lower()).strip('_')
        if not safe_key:
            safe_key = f"category_{idx}"

        detected[safe_key] = {
            'title': category_title,
            'items': items,
        }

    return detected


def _parse_markdown_heuristic(md_content: str) -> dict:
    """
    휴리스틱 파서: 줄 단위로 카테고리/항목 추론 (최후 수단).

    규칙:
    1. Bold 텍스트(**...**) 또는 대문자 시작 짧은 줄 → 카테고리
    2. 들여쓰기 있는 줄 → 항목
    3. 리스트 마커 제거하여 텍스트 추출
    """
    lines = md_content.split('\n')
    detected: dict[str, dict] = {}
    current_category = None
    current_key = None

    for line in lines:
        stripped = line.strip()

        # 빈 줄 무시
        if not stripped:
            continue

        # HTML 주석 무시
        if stripped.startswith('<!--') or stripped.startswith('##'):
            continue

        # 규칙 1: Bold 텍스트 → 카테고리
        bold_match = re.search(r'\*\*([^\*]+)\*\*', stripped)
        if bold_match:
            title = bold_match.group(1).strip()
            # 리스트 마커 제거
            title = re.sub(r'^[\*\-\+\d\.]+\s*', '', title).strip()

            if title and len(title) < 100:
                current_category = title
                current_key = re.sub(r'[^a-zA-Z0-9가-힣]', '_', title.lower()).strip('_')
                if not current_key:
                    current_key = f"category_{len(detected)}"

                detected[current_key] = {
                    'title': current_category,
                    'items': []
                }
            continue

        # 규칙 2: 들여쓰기 있는 줄 → 항목
        if line.startswith((' ', '\t')) and stripped:
            # 리스트 마커 제거
            item = re.sub(r'^[\*\-\+\d\.]+\s*', '', stripped).strip()

            # HTML 태그 제거
            item = re.sub(r'<[^>]+>', '', item).strip()

            if current_key and item and len(item) > 3:
                detected[current_key]['items'].append(item)
            continue

        # 규칙 3: 짧은 대문자 시작 줄 → 카테고리 후보
        if stripped and len(stripped) < 50 and stripped[0].isupper():
            # 리스트 마커 제거
            title = re.sub(r'^[\*\-\+\d\.]+\s*', '', stripped).strip()

            if title and not any(c in title for c in ['http', '://', '```']):
                current_category = title
                current_key = re.sub(r'[^a-zA-Z0-9가-힣]', '_', title.lower()).strip('_')
                if not current_key:
                    current_key = f"category_{len(detected)}"

                if current_key not in detected:
                    detected[current_key] = {
                        'title': current_category,
                        'items': []
                    }

    # 빈 카테고리 제거
    detected = {k: v for k, v in detected.items() if v.get('items')}

    return detected


def _detect_categories_legacy(html_content: str) -> dict:
    detected: dict[str, dict] = {}
    strong_texts = re.findall(r'<strong[^>]*>([^<]+)</strong>', html_content, re.IGNORECASE)
    for strong_text in strong_texts:
        clean_text = strong_text.strip()
        # 섹션 이후 ul > li 텍스트 추출
        section_match = None
        for pattern in [
            f'<strong[^>]*>{re.escape(clean_text)}[^<]*</strong>',
            f'<li[^>]*><strong[^>]*>{re.escape(clean_text)}[^<]*</strong>',
            f'<p[^>]*><strong[^>]*>{re.escape(clean_text)}[^<]*</strong></p>',
        ]:
            section_match = re.search(pattern, html_content, re.IGNORECASE)
            if section_match:
                break
        if not section_match:
            continue
        after_section = html_content[section_match.end():]
        ul_match = re.search(r'<ul[^>]*>(.*?)</ul>', after_section, re.DOTALL)
        if not ul_match:
            continue
        ul_content = ul_match.group(1)
        li_items = re.findall(r'<li[^>]*>(.*?)</li>', ul_content, re.DOTALL)
        items = []
        for item in li_items:
            clean = re.sub(r'<[^>]*>', '', item)
            clean = html.unescape(clean).strip()
            if clean:
                items.append(clean)
        if items:
            safe_key = re.sub(r'[^a-zA-Z0-9가-힣]', '_', clean_text.lower()).strip('_') or f"category_{len(detected)}"
            detected[safe_key] = {'title': clean_text, 'items': items}
    return detected


# ------------------------ 서브커맨드 구현부 ------------------------

def cmd_update_from_summary() -> int:
    """summary_section.html과 환경변수로부터 CHANGELOG.json을 갱신."""
    version = os.environ.get('VERSION')
    project_type = os.environ.get('PROJECT_TYPE')
    today = os.environ.get('TODAY')
    pr_number_raw = os.environ.get('PR_NUMBER')
    timestamp = os.environ.get('TIMESTAMP')
    try:
        pr_number = int(pr_number_raw) if pr_number_raw is not None else None
    except ValueError:
        pr_number = None

    try:
        with open('summary_section.html', 'r', encoding='utf-8') as f:
            content = f.read()

        # HTML vs Markdown 자동 감지
        is_html = content.strip().startswith('<') or '<h2>' in content or '<ul>' in content

        parse_method = 'unknown'
        categories = {}

        if is_html:
            print("🔍 HTML 형식 감지 (Public 레포 또는 HTML body)")
            # HTML 파싱 체인
            categories = _parse_summary_by_coderabbit(content)
            if categories:
                parse_method = 'html_primary'
                print(f"✅ HTML 파서로 파싱 성공: {len(categories)}개 카테고리")
            else:
                categories = _detect_categories_legacy(content)
                if categories:
                    parse_method = 'html_legacy'
                    print(f"✅ Legacy HTML 파서로 파싱 성공: {len(categories)}개 카테고리")

            # HTML 태그 제거하여 raw_summary 생성
            raw_summary = re.sub(r'<[^>]*>', '', content).strip()
            # 노이즈 제거 (HTML 주석, Tip 등)
            raw_summary = _clean_summary_noise(raw_summary)
        else:
            print("🔍 Markdown 형식 감지 (Private 레포)")
            # Markdown 파싱 체인 (3단계)
            categories = _parse_summary_markdown(content)
            if categories:
                # _parse_summary_markdown 내부에서 어느 파서가 성공했는지 확인
                # (간접적으로 추론)
                parse_method = 'markdown_multi_stage'
                print(f"✅ Markdown 파서로 파싱 성공: {len(categories)}개 카테고리")
            else:
                parse_method = 'markdown_failed'
                print("⚠️ Markdown 파싱 실패, raw_summary만 저장")

            # Markdown은 그대로 사용 후 노이즈 제거
            raw_summary = content.strip()
            raw_summary = _clean_summary_noise(raw_summary)

        # 파싱 결과가 없어도 raw_summary는 항상 저장
        new_release = {
            "version": version,
            "project_type": project_type,
            "date": today,
            "pr_number": pr_number,
            "raw_summary": raw_summary,
            "parsed_changes": {},
            "parse_method": parse_method,  # 디버깅용
        }

        # 파싱된 카테고리 추가
        for key, value in (categories or {}).items():
            new_release["parsed_changes"][key] = value

        # 파싱 결과 요약 출력
        print("\n📊 파싱 결과:")
        print(f"  - 파싱 방식: {parse_method}")
        print(f"  - raw_summary 길이: {len(raw_summary)} 문자")
        print(f"  - 파싱된 카테고리: {len(categories)}개")
        for key, value in (categories or {}).items():
            title = value.get('title', key)
            items_count = len(value.get('items', []))
            print(f"    • {title}: {items_count}개 항목")

        try:
            with open('CHANGELOG.json', 'r', encoding='utf-8') as f:
                changelog_data = json.load(f)
        except (FileNotFoundError, json.JSONDecodeError):
            changelog_data = {
                "metadata": {
                    "lastUpdated": timestamp,
                    "currentVersion": version,
                    "projectType": project_type,
                    "totalReleases": 0,
                },
                "releases": [],
            }

        changelog_data["metadata"]["lastUpdated"] = timestamp
        changelog_data["metadata"]["currentVersion"] = version
        changelog_data["metadata"]["projectType"] = project_type
        changelog_data["metadata"]["totalReleases"] = len(changelog_data.get("releases", [])) + 1

        changelog_data.setdefault("releases", []).insert(0, new_release)

        with open('CHANGELOG.json', 'w', encoding='utf-8') as f:
            json.dump(changelog_data, f, indent=2, ensure_ascii=False)

        print("\n✅ CHANGELOG.json 업데이트 완료!")
        return 0
    except Exception as e:
        print(f"❌ update-from-summary 실패: {e}")
        traceback.print_exc()
        return 1


def cmd_generate_md() -> int:
    """CHANGELOG.json을 기반으로 CHANGELOG.md 재생성 (파싱 실패 시 raw_summary 폴백)."""
    try:
        with open('CHANGELOG.json', 'r', encoding='utf-8') as f:
            data = json.load(f)

        with open('CHANGELOG.md', 'w', encoding='utf-8') as f:
            f.write("# Changelog\n\n")

            metadata = data.get('metadata', {})
            current_version = metadata.get('currentVersion', 'Unknown')
            last_updated = metadata.get('lastUpdated', 'Unknown')

            f.write(f"**현재 버전:** {current_version}  \n")
            f.write(f"**마지막 업데이트:** {last_updated}  \n\n")
            f.write("---\n\n")

            for release in data.get('releases', []):
                version = release.get('version', 'Unknown')
                date = release.get('date', 'Unknown')
                pr_number = release.get('pr_number')
                parse_method = release.get('parse_method', 'unknown')

                f.write(f"## [{version}] - {date}\n\n")

                if pr_number is not None:
                    f.write(f"**PR:** #{pr_number}  \n\n")

                parsed = release.get('parsed_changes') or {}

                if parsed:
                    # 구조화된 데이터 출력 (파싱 성공)
                    for _, items in parsed.items():
                        if not items:
                            continue
                        if isinstance(items, dict) and 'items' in items:
                            actual_items = items.get('items') or []
                            title = items.get('title') or ''
                        else:
                            actual_items = items
                            title = _normalize_text(_)

                        f.write(f"**{title}**\n")
                        for item in actual_items:
                            f.write(f"- {item}\n")
                        f.write("\n")
                else:
                    # 파싱 실패 시 raw_summary 그대로 출력
                    raw_summary = release.get('raw_summary', '').strip()
                    if raw_summary:
                        # 모든 노이즈 제거 (HTML 주석, Tip, 태그 등)
                        raw_summary = _clean_summary_noise(raw_summary)

                        # 정리 후에도 내용이 있으면 Markdown 서식 유지하여 출력
                        if raw_summary:
                            f.write(raw_summary + "\n\n")
                        else:
                            # 노이즈만 있고 실제 내용이 없었던 경우
                            f.write("*변경사항 정보 없음*\n\n")
                    else:
                        # 정말 아무것도 없을 때
                        f.write("*변경사항 정보 없음*\n\n")

                f.write("---\n\n")

        print("✅ CHANGELOG.md 재생성 완료!")
        return 0
    except Exception as e:
        print(f"❌ CHANGELOG.md 생성 실패: {e}")
        traceback.print_exc()
        return 1


def cmd_export_release_notes(version: str, output_path: str | None) -> int:
    """CHANGELOG에서 해당 버전 릴리즈 노트를 생성."""
    notes_text = ""
    # 1) CHANGELOG.json 시도
    try:
        if os.path.isfile('CHANGELOG.json'):
            with open('CHANGELOG.json', 'r', encoding='utf-8') as f:
                changelog = json.load(f)
            releases = changelog.get('releases') or []
            matched = next((r for r in releases if str(r.get('version')) == str(version)), None)
            if matched:
                header = f"버전 {matched.get('version')} 업데이트\n\n"
                parsed_changes = matched.get('parsed_changes') or {}
                if parsed_changes:
                    category_blocks: list[str] = []
                    for _, value in parsed_changes.items():
                        title = (value.get('title') or '').strip()
                        items = [it for it in (value.get('items') or []) if it]
                        if title and items:
                            block = "**" + title + "**\n" + "\n".join("- " + it for it in items)
                            category_blocks.append(block)
                    body = "\n\n".join(category_blocks) if category_blocks else (matched.get('raw_summary') or '').strip()
                else:
                    body = (matched.get('raw_summary') or '').strip()
                notes_text = (header + (body or "")).strip()
    except Exception:
        pass

    # 2) CHANGELOG.md 폴백
    if not notes_text and os.path.isfile('CHANGELOG.md'):
        try:
            with open('CHANGELOG.md', 'r', encoding='utf-8') as f:
                md = f.read()
            pattern = re.compile(rf"^## \[{re.escape(str(version))}\].*$", re.MULTILINE)
            m = pattern.search(md)
            if m:
                start = m.end()
                next_m = re.search(r"^## \\[", md[start:], re.MULTILINE)
                section = md[start: start + next_m.start()] if next_m else md[start:]
                body = section.strip()
                notes_text = (f"버전 {version} 업데이트\n\n" + body).strip()
        except Exception:
            pass

    # 3) 최종 폴백
    if not notes_text:
        notes_text = f"버전 {version} 업데이트\n앱 안정성 및 사용자 경험이 개선되었습니다."

    if output_path:
        with open(output_path, 'w', encoding='utf-8') as f:
            f.write(notes_text)
    else:
        sys.stdout.write(notes_text + "\n")
    return 0


# ------------------------------- CLI -------------------------------

def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(prog='changelog_manager', add_help=True)
    sub = parser.add_subparsers(dest='command', required=True)

    sub.add_parser('update-from-summary')
    sub.add_parser('generate-md')
    p_export = sub.add_parser('export')
    p_export.add_argument('--version', required=True)
    p_export.add_argument('--output')

    args = parser.parse_args(argv)

    if args.command == 'update-from-summary':
        return cmd_update_from_summary()
    if args.command == 'generate-md':
        return cmd_generate_md()
    if args.command == 'export':
        return cmd_export_release_notes(args.version, args.output)
    return 2


if __name__ == '__main__':
    sys.exit(main())


