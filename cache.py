import os
import json
import requests
import time
from datetime import datetime
from bs4 import BeautifulSoup
import re
from urllib.parse import urljoin, urlparse, unquote, quote

import sys
from pathlib import Path

from dotenv import load_dotenv
load_dotenv()

if getattr(sys, "frozen", False):
    BASE_DIR = Path(sys.executable).resolve().parent
else:
    BASE_DIR = Path(__file__).resolve().parent

SOURCE_DIR = BASE_DIR / "source"
DONE_DIR = BASE_DIR / "done"
FONTS_DIR = BASE_DIR / "fonts"
CACHE_DIR = BASE_DIR / "cache"
SONG_CACHE_PATH = os.path.join(CACHE_DIR, "song.json")
UNKNOWN_CACHE_PATH = os.path.join(CACHE_DIR, "unknown.json")


def load_song_cache():
    """song.json 캐시 불러오기"""

    try:
        with open(SONG_CACHE_PATH, "r", encoding="utf-8") as f:
            return json.load(f)

    except (FileNotFoundError, json.JSONDecodeError, OSError):
        return {}

def save_song_cache(cache):
    """song.json 캐시 저장"""

    os.makedirs(CACHE_DIR, exist_ok=True)

    with open(SONG_CACHE_PATH, "w", encoding="utf-8") as f:
        json.dump(
            cache,
            f,
            ensure_ascii=False,
            indent=4
        )


def load_unknown_cache():
    """unknown.json 캐시 불러오기"""

    try:
        with open(UNKNOWN_CACHE_PATH, "r", encoding="utf-8") as f:
            return json.load(f)

    except (FileNotFoundError, json.JSONDecodeError, OSError):
        return {}


def save_unknown_cache(cache):
    """unknown.json 캐시 저장"""

    os.makedirs(CACHE_DIR, exist_ok=True)

    with open(UNKNOWN_CACHE_PATH, "w", encoding="utf-8") as f:
        json.dump(
            cache,
            f,
            ensure_ascii=False,
            indent=4
        )


def get_song_data(music_number, raise_errors=False):

    music_number = str(music_number)

    default_data = {
        'title': f"Unknown ({music_number})",
        'singer': "TJ미디어"
    }

    # ==================================================
    # 캐시 확인
    # ==================================================

    song_cache = load_song_cache()

    if music_number in song_cache:
        return song_cache[music_number]

    # ==================================================
    # TJ미디어 검색
    # ==================================================

    url = "https://www.tjmedia.com/song/accompaniment_search"
    params = {
        "pageNo": 1,
        "pageRowCnt": 15,
        "strSotrGubun": "ASC",
        "strSortType": "",
        "nationType": "",
        "strType": 16,
        "searchTxt": music_number,
        "strWord": "Y"
    }

    try:
        response = requests.get(
            url,
            params=params,
            timeout=60
        )
        response.raise_for_status()
        soup = BeautifulSoup(response.text, 'html.parser')

        rows = soup.select('ul.chart-list-area > li')

        for row in rows:

            num_element = row.select_one('span.num2')

            if (num_element and num_element.get_text(strip=True) == str(music_number)):

                title_el = row.select_one('.grid-item.title3 p span')
                singer_el = row.select_one('.grid-item.title4.singer p span')

                song_data = {
                    'title': title_el.text.strip() if title_el else default_data['title'],
                    'singer': singer_el.text.strip() if singer_el else default_data['singer']
                }

                # 캐시 저장
                song_cache[music_number] = song_data
                save_song_cache(song_cache)

                return song_data

        return default_data

    except Exception:
        if raise_errors:
            raise

        return default_data

def prefill_song_cache(start=1, end=90103, interval=5):
    """TJ미디어 곡 데이터 일괄 수집"""

    song_cache = load_song_cache()
    unknown_cache = load_unknown_cache()

    success_count = 0
    unknown_count = 0
    error_count = 0
    skip_count = 0
    consecutive_errors = 0

    total = end - start + 1

    print(f"곡 데이터 수집 시작: {start} ~ {end}")
    print(f"기존 곡 캐시: {len(song_cache)}개")
    print(f"기존 Unknown 캐시: {len(unknown_cache)}개")

    for music_number in range(start, end + 1):

        key = str(music_number)

        # 이미 캐시에 있는 곡은 건너뛰기
        if key in song_cache or key in unknown_cache:
            skip_count += 1
            continue

        try:

            song_data = get_song_data(
                music_number,
                raise_errors=True
            )

            consecutive_errors = 0

            # 검색 결과 없음
            if song_data['title'].startswith("Unknown"):

                unknown_cache[key] = song_data['title']
                save_unknown_cache(unknown_cache)

                unknown_count += 1

            else:

                # get_song_data()에서 이미 song.json에 저장함
                song_cache[key] = song_data

                success_count += 1

        except Exception as e:

            error_count += 1
            consecutive_errors += 1

            print(
                f"[{datetime.now().strftime('%Y-%m-%d %H:%M:%S')}] "
                f"[ERROR] {music_number}: {e}"
            )

            # 연속 5회 오류 발생 시 중단
            if consecutive_errors >= 5:

                print("연속 5회 오류 발생. 수집을 중단합니다.")
                break

        # 진행 상황 출력
        if music_number % 100 == 0:

            print(
                f"[진행] {music_number}/{end} "
                f"| 성공 {success_count} "
                f"| Unknown {unknown_count} "
                f"| 오류 {error_count} "
                f"| 건너뜀 {skip_count}"
            )

        # TJ미디어 요청 간격 확보
        time.sleep(interval)

    print("\n========== 수집 완료 ==========")
    print(f"성공: {success_count}")
    print(f"Unknown: {unknown_count}")
    print(f"오류: {error_count}")
    print(f"건너뜀: {skip_count}")


# ==================================================
# 나무위키 설정
# ==================================================

NAMU_BASES = [
    "https://namu.wiki",
    "https://namu.moe",  # 원본 접속 실패 시 미러 사용
]

MAIN_ARTICLE = "TJ미디어/노래방 수록 목록"
XREF_ARTICLE = "틀:TJ미디어 노래방 수록 목록"

# 요청 간격 (초)
NAMU_INTERVAL = 1.0


# ==================================================
# HTTP 세션
# ==================================================

def create_namu_session():

    session = requests.Session()

    session.headers.update({
        "User-Agent": (
            "Mozilla/5.0 (Windows NT 10.0; Win64; x64) "
            "AppleWebKit/537.36 (KHTML, like Gecko) "
            "Chrome/130.0.0.0 Safari/537.36"
        )
    })

    return session


def fetch_namu_page(session, url):

    response = session.get(
        url,
        timeout=40
    )

    response.raise_for_status()

    return BeautifulSoup(
        response.text,
        "html.parser"
    )


# ==================================================
# 수록 목록 문서 자동 검색
# ==================================================

def extract_page_links(soup, base_url):

    result = {}

    prefix = f"/w/{MAIN_ARTICLE}/"

    for a in soup.find_all("a", href=True):

        parsed = urlparse(a["href"])
        path = unquote(parsed.path)

        if not path.startswith(prefix):
            continue

        page_name = path[len(prefix):].strip("/")

        # 숫자~숫자 형식의 문서만 수집
        if not re.fullmatch(r"\d+~\d+", page_name):
            continue

        result[page_name] = urljoin(
            base_url,
            parsed.path
        )

    return result


def discover_namu_pages(session):

    index_path = (
        "/w/" + quote(MAIN_ARTICLE, safe="/")
    )

    xref_path = (
        "/xref/" + quote(XREF_ARTICLE, safe="")
    )

    # 사용자가 알려준 문서들
    fallback_ranges = [
        "1~999",
        "1000~1999",
        "99001~99999"
    ]
    # 여기

    for base_url in NAMU_BASES:

        page_urls = {}

        print(f"\n[검색] 나무위키 문서 검색: {base_url}")

        for path in [index_path, xref_path]:

            try:

                soup = fetch_namu_page(
                    session,
                    base_url + path
                )

                page_urls.update(
                    extract_page_links(
                        soup,
                        base_url
                    )
                )

            except Exception as e:

                print(f"[WARN] 문서 검색 실패: {e}")

        if page_urls:

            # 사용자가 알려준 문서도 포함
            for page_name in fallback_ranges:

                page_urls.setdefault(
                    page_name,
                    base_url + "/w/" + quote(
                        f"{MAIN_ARTICLE}/{page_name}",
                        safe="/~"
                    )
                )

            return base_url, dict(
                sorted(
                    page_urls.items(),
                    key=lambda item: int(
                        item[0].split("~")[0]
                    )
                )
            )

    raise RuntimeError(
        "나무위키 수록 목록 문서를 찾지 못했습니다."
    )


# ==================================================
# 셀 텍스트 정리
# ==================================================

def clean_cell_text(cell):

    text = cell.get_text(" ", strip=True)

    text = text.replace("\xa0", " ")

    text = re.sub(r"\s+", " ", text)

    # 쉼표 등 문장부호 주변 공백 정리
    text = re.sub(
        r"\s+([,.;:!?%)\]])",
        r"\1",
        text
    )

    text = re.sub(
        r"([\(\[])\s+",
        r"\1",
        text
    )

    return text.strip()


# ==================================================
# 페이지에서 곡 데이터 추출
# ==================================================

def parse_namu_song_page(soup):

    songs = {}

    for table in soup.find_all("table"):

        for row in table.find_all("tr"):

            cells = row.find_all(
                ["td", "th"],
                recursive=False
            )

            if len(cells) < 3:
                continue

            music_number = clean_cell_text(
                cells[0]
            )

            # 곡 번호가 아닌 행 제외
            if not re.fullmatch(r"\d+", music_number):
                continue

            title = clean_cell_text(
                cells[1]
            )

            singer = clean_cell_text(
                cells[2]
            )

            # 빈 곡 번호 제외
            if not title:
                continue

            song_data = {
                "title": title,
                "singer": singer or "TJ미디어"
            }

            songs[music_number] = song_data

    return songs


# ==================================================
# 곡 데이터 일괄 수집
# ==================================================

def namu_prefill_song_cache(
    interval=NAMU_INTERVAL,
    overwrite_existing=False
):

    session = create_namu_session()

    song_cache = load_song_cache()
    unknown_cache = load_unknown_cache()

    # --------------------------------------------------
    # 문서 목록 검색
    # --------------------------------------------------

    base_url, page_urls = discover_namu_pages(
        session
    )

    total_pages = len(page_urls)

    print("\n========== 나무위키 수집 시작 ==========")

    print(f"문서 개수: {total_pages}")
    print(f"기존 곡 캐시: {len(song_cache)}개")
    print(f"기존 Unknown 캐시: {len(unknown_cache)}개")

    # --------------------------------------------------
    # 각 문서 순회
    # --------------------------------------------------

    collected_songs = {}

    success_pages = 0
    error_pages = 0

    for index, (page_name, url) in enumerate(
        page_urls.items(),
        start=1
    ):

        try:

            soup = fetch_namu_page(
                session,
                url
            )

            page_songs = parse_namu_song_page(
                soup
            )

            if not page_songs:

                raise ValueError(
                    "곡 데이터를 찾지 못했습니다."
                )

            collected_songs.update(
                page_songs
            )

            success_pages += 1

            print(
                f"[{index}/{total_pages}] "
                f"{page_name} "
                f"| {len(page_songs)}곡"
            )

        except Exception as e:

            error_pages += 1

            print(
                f"[{datetime.now().strftime('%Y-%m-%d %H:%M:%S')}] "
                f"[ERROR] {page_name}: {e}"
            )

        # 요청 간격 확보
        if index < total_pages:
            time.sleep(interval)

    # --------------------------------------------------
    # 캐시 반영
    # --------------------------------------------------

    new_count = 0
    update_count = 0
    skip_count = 0
    unknown_removed = 0

    for music_number, song_data in collected_songs.items():

        # 이미 존재하는 데이터는 기본적으로 유지
        if music_number in song_cache:

            if (
                not overwrite_existing
                or song_cache[music_number] == song_data
            ):

                skip_count += 1

            else:

                song_cache[music_number] = song_data
                update_count += 1

        else:

            song_cache[music_number] = song_data
            new_count += 1

        # Unknown 캐시에 있던 곡도 발견했다면 제거
        if music_number in unknown_cache:

            del unknown_cache[music_number]
            unknown_removed += 1

    # --------------------------------------------------
    # 파일 저장
    # --------------------------------------------------

    if new_count > 0 or update_count > 0:

        save_song_cache(song_cache)

    if unknown_removed > 0:

        save_unknown_cache(unknown_cache)

    # --------------------------------------------------
    # 결과 출력
    # --------------------------------------------------

    print("\n========== 수집 완료 ==========")

    print(f"문서 성공: {success_pages}")
    print(f"문서 오류: {error_pages}")

    print(f"수집한 곡: {len(collected_songs)}")
    print(f"신규 추가: {new_count}")
    print(f"기존 유지: {skip_count}")
    print(f"기존 갱신: {update_count}")

    print(f"Unknown 제거: {unknown_removed}")

    print(f"최종 song.json: {len(song_cache)}개")
    print(f"최종 unknown.json: {len(unknown_cache)}개")

    print("================================")


if __name__ == "__main__":
    # for i in range(0, 15000, 1000):
    #     print(f"\"{i}~{i+999}\",")
    # namu_prefill_song_cache()
    prefill_song_cache()