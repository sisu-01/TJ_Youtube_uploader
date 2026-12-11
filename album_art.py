
import requests
import hashlib
import re

from io import BytesIO
from PIL import Image

from rich import box
from rich.console import Console
from rich.panel import Panel
from rich.prompt import Prompt
from rich.table import Table
from rich.text import Text
from rich.markup import escape
import time

console = Console()

# ==================================================
# UI 설정
# ==================================================

SCREEN_MIN_DISPLAY_SECONDS = 3.0

_screen_started_at = None

# ==================================================
# 공통 UI
# ==================================================

def wait_for_screen():
    """화면이 최소 표시 시간만큼 유지되도록 대기"""

    global _screen_started_at

    if _screen_started_at is None:
        return

    elapsed = time.monotonic() - _screen_started_at

    remaining = SCREEN_MIN_DISPLAY_SECONDS - elapsed

    if remaining > 0:
        time.sleep(remaining)

    _screen_started_at = None

def show_header(step, title, singer):

    global _screen_started_at

    # 이전 화면의 최소 표시 시간 보장
    wait_for_screen()

    console.clear()

    header = (
        f"[bold white]앨범 커버 검색[/bold white]\n"
        f"[dim]{escape(singer)} · {escape(title)}[/dim]"
    )

    console.print(
        Panel.fit(
            header,
            title=f"[bold cyan]{step}[/bold cyan]",
            border_style="cyan",
            padding=(1, 2)
        )
    )

    # 새로운 화면 표시 시간 기록
    _screen_started_at = time.monotonic()


def show_message(title, message, style="blue"):

    global _screen_started_at

    console.print(
        Panel(
            message,
            title=f"[bold]{title}[/bold]",
            border_style=style,
            padding=(1, 2)
        )
    )

    _screen_started_at = time.monotonic()


# ==================================================
# 문자열 정규화
# ==================================================

def normalize(text):
    """대소문자, 공백, 특수문자 제거"""

    return re.sub(r'[\W_]+', '', str(text).casefold())


# ==================================================
# 앨범아트 검색
# ==================================================

def get_album_art(title, singer, CACHE_DIR):

    title = title.strip()
    singer = singer.strip()

    if not title or not singer:

        console.print(
            "[bold red]제목 또는 가수 이름이 비어 있습니다.[/bold red]"
        )

        return None

    # ==================================================
    # 1. 캐시 경로 설정
    # ==================================================

    cache_dir = CACHE_DIR
    cache_dir.mkdir(parents=True, exist_ok=True)

    cache_key = f"{normalize(singer)}|{normalize(title)}"

    cache_hash = hashlib.sha256(
        cache_key.encode("utf-8")
    ).hexdigest()[:12]

    safe_name = re.sub(
        r"[^\w-]+",
        "_",
        f"{singer}_{title}",
        flags=re.UNICODE
    ).strip("_")[:60]

    cache_file = cache_dir / f"{safe_name}_{cache_hash}.jpg"

    # ==================================================
    # 2. 캐시 확인
    # ==================================================

    if cache_file.exists():

        try:

            with Image.open(cache_file) as cached_image:
                image = cached_image.convert("RGB")

            show_header("캐시 이미지", title, singer)

            show_message(
                "캐시 사용",
                (
                    "[bold green]캐시 이미지가 발견되었습니다.[/bold green]\n\n"
                    f"[dim]{escape(str(cache_file))}[/dim]"
                ),
                "green"
            )

            # console.print(
            #     f"\n[green]✓[/green] 이미지 크기: {image.size[0]} × {image.size[1]}"
            # )

            return image

        except Exception as e:

            try:
                cache_file.unlink()
            except OSError:
                pass

            cache_warning = str(e)

    else:
        cache_warning = None

    # ==================================================
    # 3. iTunes 검색
    # ==================================================

    show_header("1 / 3 · iTunes 검색", title, singer)

    console.print(
        "[dim]한국 스토어를 먼저 검색하고, 결과가 없으면 미국 스토어를 검색합니다.[/dim]\n"
    )

    if cache_warning:

        console.print(
            f"[yellow]⚠ 기존 캐시가 손상되어 다시 검색합니다: {escape(cache_warning)}[/yellow]\n"
        )

    else:

        console.print(
            "[yellow]캐시 이미지가 없습니다. 새로 검색합니다.[/yellow]\n"
        )

    search_url = "https://itunes.apple.com/search"

    headers = {
        "User-Agent": "Mozilla/5.0",
        "Accept": "application/json"
    }

    session = requests.Session()

    try:

        results = []
        selected_country = None

        # KR 먼저 검색, 결과가 없으면 US 검색
        for country in ["KR", "US"]:

            params = {
                "term": f"{singer} {title}",
                "country": country,
                "media": "music",
                "entity": "song",
                "limit": 200
            }

            country_name = "한국" if country == "KR" else "미국"

            try:

                with console.status(
                    f"[bold cyan]{country_name} 스토어 검색 중...[/bold cyan]",
                    spinner="dots"
                ):

                    response = session.get(
                        search_url,
                        params=params,
                        headers=headers,
                        timeout=30
                    )

                    response.raise_for_status()

                    data = response.json()

                    if not isinstance(data, dict):
                        raise ValueError("올바르지 않은 검색 응답입니다.")

                    results = data.get("results", [])
                    time.sleep(1)

                console.print(
                    f"[green]✓[/green] {country_name} 검색 완료: "
                    f"[bold]{len(results)}개[/bold]"
                )

            except (requests.RequestException, ValueError) as e:

                console.print(
                    f"[yellow]⚠ {country_name} 검색 실패: {escape(str(e))}[/yellow]"
                )

                results = []

            if results:

                selected_country = country
                break

            if country == "KR":

                console.print(
                    "[dim]한국 검색 결과가 없습니다. 미국 스토어에서 재검색합니다.[/dim]"
                )

        # ==================================================
        # 4. 검색 결과 확인
        # ==================================================

        if not results:

            show_header("검색 결과 없음", title, singer)

            show_message(
                "검색 실패",
                (
                    "[bold red]앨범 검색 결과가 없습니다.[/bold red]\n\n"
                    "곡 제목과 가수 이름을 확인해 주세요."
                ),
                "red"
            )

            return None

        # ==================================================
        # 5. 검색 결과 출력
        # ==================================================

        show_header("2 / 3 · 앨범 선택", title, singer)

        console.print(
            Panel(
                (
                    f"[bold]{len(results)}개[/bold]의 검색 결과를 찾았습니다.\n"
                    f"[dim]검색 국가: {'한국 (KR)' if selected_country == 'KR' else '미국 (US)'}[/dim]"
                ),
                border_style="green",
                padding=(0, 2)
            )
        )

        table = Table(
            box=box.ROUNDED,
            header_style="bold cyan",
            border_style="blue",
            show_lines=False,
            expand=True
        )

        table.add_column(
            "번호",
            justify="right",
            style="cyan",
            no_wrap=True
        )
        
        table.add_column(
            "커버 미리보기",
            justify="center",
            no_wrap=True
        )

        table.add_column(
            "곡 제목",
            ratio=2,
            overflow="fold"
        )

        table.add_column(
            "가수",
            ratio=1,
            overflow="fold"
        )

        table.add_column(
            "앨범",
            ratio=2,
            overflow="fold"
        )


        for index, item in enumerate(results, start=1):

            track_name = item.get("trackName") or "제목 없음"
            artist_name = item.get("artistName") or "가수 미상"
            collection_name = item.get("collectionName") or "앨범 정보 없음"

            preview_url = (
                item.get("artworkUrl100")
                or item.get("artworkUrl60")
            )

            if preview_url:
                preview_url = re.sub(
                    r"/\d+x\d+bb(?=\.)",
                    "/600x600bb",
                    preview_url
                )

                preview_link = Text.from_markup(
                    f"[link={escape(preview_url)}][underline cyan]Ctrl+Click[/underline cyan][/link]"
                )
            else:
                preview_link = Text("없음", style="dim")

            table.add_row(
                str(index),
                preview_link,
                Text(str(track_name)),
                Text(str(artist_name)),
                Text(str(collection_name))
            )

        console.print(table)

        console.print(
            "\n[dim]0. 취소[/dim]"
        )

        # ==================================================
        # 6. 사용자 선택
        # ==================================================

        if len(results) == 1:

            selected_track = results[0]

            console.print(
                "\n[green]✓ 검색 결과가 1개이므로 자동 선택합니다.[/green]"
            )

        else:

            while True:

                raw_choice = Prompt.ask(
                    "\n[bold cyan]앨범 번호를 입력하세요[/bold cyan]",
                    default="0"
                ).strip()

                if not raw_choice.isdigit():

                    console.print(
                        "[red]⚠ 숫자를 입력해 주세요.[/red]"
                    )

                    continue

                choice = int(raw_choice)

                if choice == 0:

                    console.print(
                        "\n[yellow]앨범 선택을 취소했습니다.[/yellow]"
                    )

                    return None

                if 1 <= choice <= len(results):

                    selected_track = results[choice - 1]
                    break

                console.print(
                    f"[red]⚠ 1부터 {len(results)} 사이의 번호를 입력해 주세요.[/red]"
                )

        # ==================================================
        # 7. 선택한 곡 정보
        # ==================================================

        track_name = selected_track.get("trackName") or "제목 없음"
        artist_name = selected_track.get("artistName") or "가수 미상"
        collection_name = selected_track.get("collectionName") or "앨범 정보 없음"

        show_header("3 / 3 · 앨범 다운로드", title, singer)

        info_table = Table.grid(padding=(0, 2))

        info_table.add_column(style="dim", no_wrap=True)
        info_table.add_column()

        info_table.add_row("곡 제목", Text(str(track_name)))
        info_table.add_row("가수", Text(str(artist_name)))
        info_table.add_row("앨범", Text(str(collection_name)))

        console.print(
            Panel(
                info_table,
                title="[bold green]선택한 앨범[/bold green]",
                border_style="green",
                padding=(1, 2)
            )
        )

        # ==================================================
        # 8. 앨범 커버 다운로드
        # ==================================================

        image_url = (
            selected_track.get("artworkUrl100")
            or selected_track.get("artworkUrl60")
        )

        if not image_url:

            show_message(
                "다운로드 실패",
                "[red]앨범 이미지 URL이 없습니다.[/red]",
                "red"
            )

            return None

        large_image_url = re.sub(
            r"/\d+x\d+bb(?=\.)",
            "/600x600bb",
            image_url
        )

        fallback_used = False

        try:

            with console.status(
                "[bold cyan]앨범 커버 다운로드 중...[/bold cyan]",
                spinner="dots"
            ) as status:

                try:

                    image_response = session.get(
                        large_image_url,
                        headers=headers,
                        timeout=30
                    )

                    image_response.raise_for_status()

                except requests.RequestException:

                    fallback_used = True

                    status.update(
                        "[bold yellow]고해상도 다운로드 실패. 원본 이미지로 재시도 중...[/bold yellow]"
                    )

                    image_response = session.get(
                        image_url,
                        headers=headers,
                        timeout=30
                    )

                    image_response.raise_for_status()

                image = Image.open(
                    BytesIO(image_response.content)
                ).convert("RGB")

                # ==================================================
                # 9. 캐시 저장
                # ==================================================

                image.save(
                    cache_file,
                    format="JPEG",
                    quality=95,
                    optimize=True
                )
                time.sleep(1)

        except Exception as e:

            show_header("다운로드 오류", title, singer)

            show_message(
                "앨범 커버 다운로드 실패",
                f"[red]{escape(str(e))}[/red]",
                "red"
            )

            return None

        # ==================================================
        # 10. 완료 화면
        # ==================================================

        show_header("작업 완료", title, singer)

        download_type = (
            "원본 이미지"
            if fallback_used
            else "고해상도 이미지"
        )

        show_message(
            "다운로드 완료",
            (
                "[bold green]앨범 커버를 성공적으로 가져왔습니다.[/bold green]\n\n"
                f"다운로드 방식: {download_type}\n"
                f"이미지 크기: {image.width} × {image.height}\n\n"
                f"[dim]캐시 위치: {escape(str(cache_file))}[/dim]"
            ),
            "green"
        )

        wait_for_screen()

        return image

    except Exception as e:

        show_header("오류", title, singer)

        show_message(
            "앨범 커버 가져오기 실패",
            f"[red]{escape(str(e))}[/red]",
            "red"
        )

        return None

    finally:

        session.close()


# ==================================================
# 테스트
# ==================================================

if __name__ == "__main__":

    image = get_album_art(
        "거울",
        "국카스텐"
    )

    if image:
        image.show()
