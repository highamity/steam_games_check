#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
Steam 소유 게임 목록 조회 및 번들 게임 대조 스크립트

사용법:
1. https://steamcommunity.com/dev/apikey 에서 API 키 발급
2. https://steamcommunity.com/dev/apikey 에서 "도메인"에 아무거나 입력 (예: localhost)
3. 아래 API_KEY 변수에 발급받은 키 입력
4. python steam_games_check.py 실행

결과: steam_games.json (전체 게임 목록), owned_check.txt (보유/미보유 결과)
"""

import requests
import json
import sys
from pathlib import Path

# ========== 설정 ==========
API_KEY = ""  # 여기에 Steam API 키 입력 (https://steamcommunity.com/dev/apikey)
VANITY_URL = "highlucky"  # Steam 커스텀 URL (프로필 URL의 마지막 부분)
# ============================

BUNDLE_GAMES = [
    "Gal*Gun: Double Peace",
    "Gal*Gun Returns",
    "Gal*Gun 2",
    "KinnikuNeko: SUPER MUSCLE CAT",
    "Hellsinker.",
    "Relief",
    "Paper Animal Adventure",
    "MECHBLAZE",
    "Sense - A Cyberpunk Ghost Story",
    "GRAND CROSS: ReNOVATION",
    "Super Bullet Break",
    "Kitaria Fables",
    "Battle Chef Brigade Deluxe",
    "White Day: A Labyrinth Named School",
    "Athenian Rhapsody",
    "Hatarake! - Working Hard! Even though I getting isekai'd!",
    "Steel Vampire / 鋼鉄のヴァンパイア",
    "Transcendence Legacy - Voidswept",
    "Pocket Bravery",
    "Tenta Shooter / The 触シュー",
    "Kaichu - The Kaiju Dating Sim",
    "Undernauts: Labyrinth of Yomi",
]

BASE_DIR = Path(__file__).parent
OUTPUT_JSON = BASE_DIR / "steam_games.json"
OUTPUT_TXT = BASE_DIR / "owned_check.txt"


def resolve_vanity_url(vanity_url, api_key):
    """Vanity URL을 Steam ID64로 변환"""
    url = "https://api.steampowered.com/ISteamUser/ResolveVanityURL/v0001/"
    params = {"key": api_key, "vanityurl": vanity_url}
    r = requests.get(url, params=params, timeout=10)
    data = r.json()
    if data.get("response", {}).get("success") == 1:
        return data["response"]["steamid"]
    else:
        print(f"❌ Vanity URL 변환 실패: {data}")
        return None


def get_owned_games(steam_id, api_key):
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


def main():
    if not API_KEY:
        print("❌ API_KEY가 설정되지 않았습니다.")
        print("스크립트 상단의 API_KEY 변수에 발급받은 키를 입력하세요.")
        print("발급: https://steamcommunity.com/dev/apikey")
        sys.exit(1)

    print(f"🔍 Vanity URL '{VANITY_URL}'을 Steam ID64로 변환 중...")
    steam_id = resolve_vanity_url(VANITY_URL, API_KEY)
    if not steam_id:
        sys.exit(1)
    print(f"✅ Steam ID64: {steam_id}")

    print("📥 소유 게임 목록 조회 중...")
    games = get_owned_games(steam_id, API_KEY)
    if not games:
        print("❌ 게임 목록을 가져올 수 없습니다. (프로필이 비공개이거나 API 키 문제)")
        sys.exit(1)

    print(f"✅ 총 {len(games)}개 게임 조회 완료")

    # 전체 게임 리스트 저장
    with open(OUTPUT_JSON, "w", encoding="utf-8") as f:
        json.dump(games, f, ensure_ascii=False, indent=2)
    print(f"💾 전체 게임 목록 저장: {OUTPUT_JSON}")

    # 보유 게임 이름 집합
    owned_names = {g["name"] for g in games}

    # 번들 게임 대조
    print("\n" + "=" * 60)
    print("🎮 Fanatical Mega Bento Bundle 게임 보유 여부")
    print("=" * 60)

    owned_count = 0
    missing_count = 0
    results = []

    for game in BUNDLE_GAMES:
        is_owned = game in owned_names
        status = "✅ 보유" if is_owned else "❌ 미보유"
        if is_owned:
            owned_count += 1
        else:
            missing_count += 1
        results.append(f"{game}: {status}")
        print(f"  {status}  {game}")

    print("-" * 60)
    print(f"총 {len(BUNDLE_GAMES)}개 중  보유: {owned_count}개  미보유: {missing_count}개")

    # 결과 텍스트 저장
    with open(OUTPUT_TXT, "w", encoding="utf-8") as f:
        f.write(f"Fanatical Mega Bento Bundle 보유 여부 체크\n")
        f.write(f"Steam ID: {steam_id}\n")
        f.write(f"전체 게임 수: {len(games)}개\n")
        f.write(f"보유: {owned_count}개 / 미보유: {missing_count}개\n\n")
        f.write("\n".join(results))

    print(f"\n💾 결과 저장: {OUTPUT_TXT}")
    print("\n✅ 완료!")


if __name__ == "__main__":
    main()