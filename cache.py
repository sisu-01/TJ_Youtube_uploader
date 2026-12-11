import os
import json
import requests
import numpy as np
import time

from io import BytesIO
from PIL import Image, ImageOps, ImageFilter, ImageEnhance, ImageDraw, ImageFont

from bs4 import BeautifulSoup

from moviepy import (
    AudioFileClip,
    TextClip,
    ColorClip,
    CompositeVideoClip,
    concatenate_videoclips,
    ImageClip,
    VideoClip
)

from rich.console import Console
from rich.panel import Panel
from rich.markup import escape
from rich.progress import (
    Progress,
    BarColumn,
    TextColumn,
    TaskProgressColumn,
    MofNCompleteColumn,
    TimeElapsedColumn,
    TimeRemainingColumn,
)

from proglog import ProgressBarLogger
console = Console()

from album_art import get_album_art
from upload_video import upload_to_youtube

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

if __name__ == "__main__":
    prefill_song_cache()