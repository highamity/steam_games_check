#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
Steam Bundle Checker - CLI tool to compare Steam/Epic library against bundle games.

Usage:
    python steam_bundle_check.py --api-key <KEY> --vanity <VANITY_URL> --bundle <BUNDLE_NAME> [--output <DIR>] [--epic-import <FILE>] [--check-curator] [--update-curator]

Features:
    - SteamID64 resolve via Vanity URL
    - Owned games fetch via Steam Web API (GetOwnedGames)
    - Epic Games library import via Legendary JSON export
    - 퀘이사 플레이 큐레이터 한글패치 정보 연동 (--check-curator)
    - AppID-based matching (most reliable)
    - Steam Store Search fallback name matching
    - Output: JSON, text
"""
import sys
from pathlib import Path

# Windows cp949 콘솔에서도 emoji 출력 가능하도록 UTF-8 강제
try:
    sys.stdout.reconfigure(encoding="utf-8")
except Exception:
    pass

# .env 파일 자동 로드 (프로젝트 루트 기준)
try:
    from dotenv import load_dotenv
    load_dotenv(Path(__file__).parent / ".env")
except Exception:
    pass

import argparse
import json
import os
import re
from typing import Dict, List, Set, Tuple

import requests

# 큐레이터 모듈 (선택적 import)
try:
    from curator_korean import CuratorKoreanScanner
    CURATOR_AVAILABLE = True
except ImportError:
    CURATOR_AVAILABLE = False
    CuratorKoreanScanner = None

# Steam Store API 모듈 (선택적 import)
try:
    from steam_store import SteamStoreAPI, KoreanSupport, ReviewSummary
    STORE_API_AVAILABLE = True
except ImportError:
    STORE_API_AVAILABLE = False
    SteamStoreAPI = None
    KoreanSupport = None
    ReviewSummary = None

# ── 경로 설정 ──────────────────────────────────────────────────────────────
BASE_DIR = Path(__file__).parent
BUNDLES_DIR = BASE_DIR / "bundles"


# ── 설정/유틸 ─────────────────────────────────────────────────────────────
def load_api_key() -> str:
    """API 키: 환경변수 > (없으면 빈 문자열 반환, CLI에서 처리)"""
    return os.environ.get("STEAM_API_KEY", "")


def load_bundle(name: str) -> dict:
    """번들 YAML 로드"""
    bundle_file = BUNDLES_DIR / f"{name}.yaml"
    if not bundle_file.is_file():
        print(f"❌ 번들 '{name}'을(를) 찾을 수 없습니다.")
        print(f"  찾은 디렉터리: {BUNDLES_DIR}")
        sys.exit(1)
    import yaml
    with open(bundle_file, encoding="utf-8") as f:
        data = yaml.safe_load(f)
    return data


# ── Steam API helpers ─────────────────────────────────────────────────────
def resolve_vanity_url(vanity_url: str, api_key: str) -> str:
    """Vanity URL → SteamID64"""
    url = "https://api.steampowered.com/ISteamUser/ResolveVanityURL/v0001/"
    params = {"key": api_key, "vanityurl": vanity_url}
    r = requests.get(url, params=params, timeout=10)
    data = r.json()
    if data.get("response", {}).get("success") == 1:
        return data["response"]["steamid"]
    else:
        print(f"❌ Vanity URL 변환 실패: {data}")
        sys.exit(1)


def get_owned_games(steam_id: str, api_key: str) -> List[dict]:
    """소유 게임 목록 조회"""
    url = "https://api.steampowered.com/IPlayerService/GetOwnedGames/v0001/"
    params = {
        "key": api_key,
        "steamid": steam_id,
        "format": "json",
        "include_appinfo": 1,
        "include_played_free_games": 1,
    }
    r = requests.get(url, params=params, timeout=15)
    data = r.json()
    return data.get("response", {}).get("games", [])


def search_steam_app(name: str) -> "int | None":
    """Steam Store Search API로 앱 ID 조회 (정확 일치 우선)"""
    url = "https://store.steampowered.com/api/storesearch/"
    try:
        r = requests.get(url, params={"l": "english", "term": name}, timeout=10)
        data = r.json()
        items = data.get("items", [])
        # 1) 정확 일치
        for it in items:
            if it.get("name", "").strip().lower() == name.strip().lower() and it.get("type") == "app":
                return int(it["id"])
        # 2) 항목이 있으면 첫 번째
        if items:
            return int(items[0]["id"])
    except Exception as e:
        print(f"⚠️ Steam search error for '{name}': {e}", file=sys.stderr)
    return None


# ── Epic Games import ─────────────────────────────────────────────────────
def load_epic_games(json_path: Path) -> List[dict]:
    """Legendary가 내보낸 JSON에서 소유 게임 목록 로드"""
    with open(json_path, encoding="utf-8") as f:
        data = json.load(f)
    
    # Legendary list --json 출력 형식: 리스트 또는 {"items": [...]} 등
    if isinstance(data, list):
        games = data
    elif isinstance(data, dict):
        games = data.get("items", data.get("games", data.get("result", [])))
    else:
        games = []
    
    # 정규화: app_name, title, id 등을 통일
    normalized = []
    for g in games:
        name = g.get("app_name") or g.get("title") or g.get("name") or g.get("displayName")
        # Epic namespace (예: "fn", "fg", "epic") - 식별용
        namespace = g.get("namespace") or g.get("catalogNamespace") or g.get("appNamespace")
        # Epic 고유 ID (namespace:id 형태가 일반적)
        epic_id = g.get("id") or g.get("catalogItemId") or g.get("appId")
        
        if name:
            normalized.append({
                "name": name,
                "epic_id": epic_id,
                "namespace": namespace,
            })
    return normalized


def build_epic_name_set(epic_games: List[dict]) -> Set[str]:
    """Epic 게임 이름 집합 생성 (소문자, 정규화)"""
    names = set()
    for g in epic_games:
        name = g.get("name", "").strip()
        if name:
            # 정규화: 특수문자 제거, 소문자
            norm = re.sub(r"[^\w\s]", "", name).lower()
            names.add(norm)
            names.add(name.lower())
    return names


# ── 매칭 로직 ──────────────────────────────────────────────────────────────
def build_owned_appids(games: List[dict]) -> Tuple[Set[int], Dict[int, str]]:
    """소유 앱 ID 집합과 appid→name 매핑을 생성"""
    appids: Set[int] = set()
    name_map: Dict[int, str] = {}
    for g in games:
        appid = g.get("appid")
        name = g.get("name")
        if appid:
            appids.add(int(appid))
            if name and int(appid) not in name_map:
                name_map[int(appid)] = name
    return appids, name_map


def match_bundle_games(
    bundle: dict,
    owned_appids: Set[int],
    owned_name_map: Dict[int, str],
    epic_names: Set[str] = None,
    curator_korean: Set[int] = None,
    store_api: "SteamStoreAPI" = None,
) -> List[dict]:
    """
    번들 게임과 owned 비교.
    - 앱 ID 매칭 우선 (정확)
    - 실패 시 이름 매칭 (보유 목록의 이름이 같으면 보유로 간주)
    - Epic 이름 매칭 (Epic 라이브러리에 있으면 표시)
    - 큐레이터 한글패치 정보 (appid 기반)
    - Steam 스토어 API 한국어 지원/리뷰 (appid 기반)
    """
    results = []
    for game in bundle["games"]:
        appid = game.get("appid")
        name = game.get("name")

        if appid is None:
            appid = search_steam_app(name or "")

        is_owned_steam = False
        if appid is not None and int(appid) in owned_appids:
            is_owned_steam = True

        # 이름 기반 보조 판정 (Steam)
        if not is_owned_steam and name:
            owned_names = set(owned_name_map.values())
            norm = name.strip().lower()
            for owned_name in owned_names:
                if owned_name.strip().lower() == norm:
                    is_owned_steam = True
                    break

        # Epic 보유 여부
        is_owned_epic = False
        if epic_names and name:
            norm = re.sub(r"[^\w\s]", "", name).lower()
            if norm in epic_names or name.lower() in epic_names:
                is_owned_epic = True

        # 전체 보유 여부 (Steam 또는 Epic)
        is_owned = is_owned_steam or is_owned_epic

        # 큐레이터 한글패치 여부
        has_curator_kr = False
        if curator_korean and appid is not None:
            has_curator_kr = int(appid) in curator_korean

        # Steam 스토어 API 한국어 지원 여부
        has_store_kr = False
        store_review = None
        if store_api and appid is not None:
            try:
                # 캐시된 데이터 사용 (API 호출 최소화)
                kr = store_api.check_korean_support(int(appid))
                has_store_kr = kr.supported
                
                rv = store_api.get_review_summary(int(appid))
                if rv.available:
                    store_review = {
                        "score": rv.review_score,
                        "desc": rv.review_score_desc,
                        "positive": rv.total_positive,
                        "negative": rv.total_negative,
                        "total": rv.total_reviews,
                        "ratio": rv.positive_ratio,
                    }
            except Exception as e:
                print(f"  ⚠️ Steam 스토어 조회 실패 (appid={appid}): {e}")

        results.append(
            {
                "name": name or "알 수 없음",
                "appid": appid if appid is not None else "N/A",
                "owned": bool(is_owned),
                "owned_steam": bool(is_owned_steam),
                "owned_epic": bool(is_owned_epic),
                "curator_korean": bool(has_curator_kr),
                "store_korean": bool(has_store_kr),
                "store_review": store_review,
            }
        )
    return results


# ── 출력 ──────────────────────────────────────────────────────────────────
def print_table(results: List[dict], bundle_name: str):
    """콘솔 테이블 출력"""
    total = len(results)
    owned = sum(1 for r in results if r["owned"])
    owned_steam = sum(1 for r in results if r.get("owned_steam"))
    owned_epic = sum(1 for r in results if r.get("owned_epic"))
    curator_kr_count = sum(1 for r in results if r.get("curator_korean"))
    store_kr_count = sum(1 for r in results if r.get("store_korean"))
    review_count = sum(1 for r in results if r.get("store_review"))
    missing = total - owned

    print()
    print("=" * 60)
    print(f"🎮 {bundle_name} 게임 보유 여부")
    print("=" * 60)
    for r in results:
        # 기본 플랫폼 표시
        if r.get("owned_steam") and r.get("owned_epic"):
            base_emoji = "✅🟦"
            src = "(Steam+Epic)"
        elif r.get("owned_steam"):
            base_emoji = "✅"
            src = "(Steam)"
        elif r.get("owned_epic"):
            base_emoji = "🟦"
            src = "(Epic)"
        else:
            base_emoji = "❌"
            src = ""
        
        # 추가 정보 표시
        extra = []
        if r.get("curator_korean"):
            extra.append("📝")
        if r.get("store_korean"):
            extra.append("🇰🇷")
        if r.get("store_review"):
            rv = r["store_review"]
            if rv["ratio"] >= 0.8:
                extra.append("👍")
            elif rv["ratio"] >= 0.6:
                extra.append("👍")
            elif rv["ratio"] >= 0.4:
                extra.append("🤷")
            else:
                extra.append("👎")
        
        extra_str = " ".join(extra) if extra else ""
        print(f"  {base_emoji}  {r['name']} (ID: {r['appid']}) {src} {extra_str}")
    print("-" * 60)
    print(f"총 {total}개 중  보유: {owned}개 (Steam: {owned_steam}, Epic: {owned_epic})  한글(큐레이터): {sum(1 for r in results if r.get('curator_korean'))}개  한글(스토어): {sum(1 for r in results if r.get('store_korean'))}개  리뷰: {sum(1 for r in results if r.get('store_review'))}개  미보유: {missing}개")
    return total, owned, owned_steam, owned_epic, missing


def write_results(
    results: List[dict],
    total: int,
    owned: int,
    owned_steam: int,
    owned_epic: int,
    missing: int,
    bundle_name: str,
    out_dir: Path,
):
    """결과 저장 (JSON + TXT)"""
    out_dir = Path(out_dir)
    out_dir.mkdir(parents=True, exist_ok=True)

    json_path = out_dir / f"{bundle_name}_results.json"
    payload = {
        "bundle": bundle_name,
        "total": total,
        "owned": owned,
        "owned_steam": owned_steam,
        "owned_epic": owned_epic,
        "missing": missing,
        "curator_korean_count": sum(1 for r in results if r.get("curator_korean")),
        "store_korean_count": sum(1 for r in results if r.get("store_korean")),
        "store_review_count": sum(1 for r in results if r.get("store_review")),
        "results": results,
    }
    with open(json_path, "w", encoding="utf-8") as f:
        json.dump(payload, f, ensure_ascii=False, indent=2)
    print(f"💾 JSON 저장: {json_path}")

    txt_path = out_dir / f"{bundle_name}_check.txt"
    lines = [
        f"{bundle_name} 보유 여부 체크",
        f"전체 게임 수: {total}개",
        f"보유: {owned}개 (Steam: {owned_steam}, Epic: {owned_epic}) / 미보유: {missing}개",
        f"한글패치(큐레이터): {sum(1 for r in results if r.get('curator_korean'))}개",
        f"한글지원(스토어): {sum(1 for r in results if r.get('store_korean'))}개",
        f"리뷰정보(스토어): {sum(1 for r in results if r.get('store_review'))}개",
        "",
    ]
    for r in results:
        if r.get("owned_steam") and r.get("owned_epic"):
            emoji = "✅🟦"
            src = "(Steam+Epic)"
        elif r.get("owned_steam"):
            emoji = "✅"
            src = "(Steam)"
        elif r.get("owned_epic"):
            emoji = "🟦"
            src = "(Epic)"
        else:
            emoji = "❌"
            src = ""
        
        extra = []
        if r.get("curator_korean"):
            extra.append("📝")
        if r.get("store_korean"):
            extra.append("🇰🇷")
        if r.get("store_review"):
            rv = r["store_review"]
            if rv["ratio"] >= 0.8:
                extra.append("👍")
            elif rv["ratio"] >= 0.6:
                extra.append("👍")
            elif rv["ratio"] >= 0.4:
                extra.append("🤷")
            else:
                extra.append("👎")
        
        extra_str = " ".join(extra) if extra else ""
        display_emoji = f"{emoji} {extra_str}" if extra_str else emoji
        lines.append(f"{display_emoji}  {r['name']} (ID: {r['appid']}) {src}")
    with open(txt_path, "w", encoding="utf-8") as f:
        f.write("\n".join(lines))
    print(f"💾 텍스트 저장: {txt_path}")


# ── CLI ───────────────────────────────────────────────────────────────────
def main(argv=None):
    parser = argparse.ArgumentParser(
        description="Steam/Epic 라이브러리 번들 보유 여부 확인"
    )
    parser.add_argument(
        "--api-key",
        required=False,
        default="",
        help="Steam API 키 (또는 STEAM_API_KEY env 변수)",
    )
    parser.add_argument(
        "--vanity",
        required=True,
        help="Steam Vanity URL (예: highlucky)",
    )
    parser.add_argument(
        "--bundle",
        required=True,
        help="번들 이름 (bundles 디렉터리 내 YAML 파일명 제외 .yaml)",
    )
    parser.add_argument(
        "--output",
        default=".",
        help="결과 출력 디렉터리 (기본값: 현재 폴더)",
    )
    parser.add_argument(
        "--epic-import",
        metavar="FILE",
        help="Epic Games 라이브러리 JSON 파일 (legendary list --json 출력)",
    )
    parser.add_argument(
        "--check-curator",
        action="store_true",
        help="퀘이사 플레이 큐레이터 한글패치 정보 조회 (--check-curator 필요)",
    )
    parser.add_argument(
        "--update-curator",
        action="store_true",
        help="큐레이터 캐시 강제 갱신 (전체 재스캔)",
    )
    parser.add_argument(
        "--curator-cache",
        metavar="FILE",
        default="curator_korean_cache.json",
        help="큐레이터 캐시 파일 경로 (기본값: curator_korean_cache.json)",
    )
    parser.add_argument(
        "--check-store",
        action="store_true",
        help="Steam 스토어 API로 한국어 지원/리뷰 조회",
    )
    parser.add_argument(
        "--store-cache",
        metavar="FILE",
        default="steam_store_cache.json",
        help="Steam 스토어 캐시 파일 경로 (기본값: steam_store_cache.json)",
    )
    args = parser.parse_args(argv)

    api_key = args.api_key or load_api_key()
    if not api_key:
        print("❌ API_KEY가 설정되지 않았습니다.")
        print("  --api-key 또는 STEAM_API_KEY 환경변수에 키를 입력하세요.")
        print("  발급: https://steamcommunity.com/dev/apikey")
        sys.exit(1)

    # 번들 로드
    bundle = load_bundle(args.bundle)
    bundle_name = bundle.get("name", args.bundle)

    # SteamID 변환
    print(f"🔍 Vanity URL '{args.vanity}' → Steam ID64 변환 중...")
    steam_id = resolve_vanity_url(args.vanity, api_key)
    print(f"✅ Steam ID64: {steam_id}")

    # Steam 소유 게임 조회
    print("📥 Steam 소유 게임 목록 조회 중...")
    games = get_owned_games(steam_id, api_key)
    if not games:
        print("❌ 게임 목록을 가져올 수 없습니다. (프로필 비공개 또는 API 키 문제)")
        sys.exit(1)
    print(f"✅ 총 {len(games)}개 게임 조회 완료")

    # Epic 게임 로드 (옵션)
    epic_names = set()
    if args.epic_import:
        epic_path = Path(args.epic_import)
        if not epic_path.is_file():
            print(f"❌ Epic import 파일 없음: {epic_path}")
            sys.exit(1)
        print(f"📥 Epic 라이브러리 로드 중: {epic_path}")
        epic_games = load_epic_games(epic_path)
        epic_names = build_epic_name_set(epic_games)
        print(f"✅ Epic 게임 {len(epic_games)}개 로드 완료 ({len(epic_names)}개 고유 이름)")

    # 큐레이터 한글패치 정보 로드 (옵션)
    curator_korean = set()
    curator_scanner = None
    if args.check_curator:
        if not CURATOR_AVAILABLE:
            print("❌ curator_korean 모듈을 찾을 수 없습니다. curator_korean.py가 필요합니다.")
            sys.exit(1)
        print("📥 퀘이사 플레이 큐레이터 한글패치 정보 로드 중...")
        cache_path = Path(args.curator_cache)
        curator_scanner = CuratorKoreanScanner(cache_path=cache_path)
        if args.update_curator:
            print("🔄 큐레이터 캐시 강제 갱신 중...")
            curator_scanner.update_cache()
        elif not curator_scanner.games:
            # 캐시가 없으면 자동 스캔
            curator_scanner.scan_all()
        # 캐시에서 한글패치 있는 게임 appid 집합 추출
        curator_korean = {int(appid) for appid, has_kr in curator_scanner.games.items() if has_kr}
        stats = curator_scanner.get_stats()
        print(f"✅ 큐레이터 캐시 로드: {stats['total_cached']}개 게임 중 {stats['korean_patch_count']}개 한글패치")

    # Steam Store API 한국어/리뷰 정보 로드 (옵션)
    store_korean = set()
    store_reviews = {}
    store_api = None
    if args.check_store:
        if not STORE_API_AVAILABLE:
            print("❌ steam_store 모듈을 찾을 수 없습니다. steam_store.py가 필요합니다.")
            sys.exit(1)
        print("📥 Steam 스토어 API (한국어/리뷰) 로드 중...")
        store_cache = Path(args.store_cache)
        store_api = SteamStoreAPI(cache_path=store_cache)
        stats = store_api.get_stats()
        print(f"✅ Steam 스토어 캐시: 한국어 {stats['korean_cached']}개, 리뷰 {stats['reviews_cached']}개")

    # owned appid 집합 구축
    owned_appids, owned_name_map = build_owned_appids(games)

    # 매칭
    print("🔍 번들 게임 대조 중...")
    results = match_bundle_games(
        bundle, owned_appids, owned_name_map, 
        epic_names, curator_korean, store_api
    )

    # 통계 및 출력
    total, owned_count, owned_steam, owned_epic, missing_count = print_table(results, bundle_name)

    # 결과 저장
    write_results(results, total, owned_count, owned_steam, owned_epic, missing_count, bundle_name, args.output)

    print("\n✅ 완료!")


if __name__ == "__main__":
    main()