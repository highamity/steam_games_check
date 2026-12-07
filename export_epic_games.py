#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
Epic Games 라이브러리 내보내기 도우미
Legendary 캐시(metadata/ 폴더)에서 소유 게임을 읽어 JSON으로 내보냅니다.
API 호출 없이 로컬 캐시만 사용하므로 빠르고 레이트 리밋 없음.

사용법:
    python export_epic_games.py --output epic_games.json

사전 준비:
    1. legendary.exe로 인증 및 동기화 완료: legendary auth && legendary list --json --force-refresh
    2. ~/.config/legendary/metadata/ 폴더에 게임 메타데이터가 있어야 함
"""

import sys

# Windows cp949 콘솔에서도 emoji 출력 가능하도록 UTF-8 강제
try:
    sys.stdout.reconfigure(encoding="utf-8")
except Exception:
    pass

import json
import subprocess
import sys
from pathlib import Path

LEGENDARY_EXE = Path(__file__).parent / "legendary.exe"
LEGENDARY_CONFIG = Path.home() / ".config" / "legendary"


def check_legendary() -> bool:
    """legendary.exe 존재 확인"""
    return LEGENDARY_EXE.is_file()


def run_legendary(args: list) -> subprocess.CompletedProcess:
    """legendary 명령 실행"""
    cmd = [str(LEGENDARY_EXE)] + args
    print(f"실행: {' '.join(cmd)}")
    return subprocess.run(cmd, capture_output=True, text=True, timeout=120)


def authenticate():
    """Epic Games 인증 (대화형)"""
    print("\n🔐 Epic Games 인증 필요")
    print("브라우저가 열리면 로그인 후 authorization code를 복사하세요.")
    print("자동으로 열리지 않으면: https://legendary.gl/epiclogin 접속")
    
    result = run_legendary(["auth", "--disable-webview"])
    if result.returncode != 0:
        print(f"❌ 인증 실패: {result.stderr}")
        return False
    print("✅ 인증 완료")
    return True


def load_epic_from_cache() -> list:
    """Legendary 캐시 metadata/에서 전체 소유 게임 목록 로드"""
    metadata_dir = LEGENDARY_CONFIG / "metadata"
    
    if not metadata_dir.is_dir():
        print(f"❌ metadata 폴더 없음: {metadata_dir}")
        print("먼저 'legendary list --json --force-refresh'를 실행해 캐시를 채우세요.")
        return []
    
    print(f"🔍 캐시에서 메타데이터 로드 중: {metadata_dir}")
    games = []
    skipped = 0
    
    for meta_file in metadata_dir.glob("*.json"):
        try:
            with open(meta_file, encoding="utf-8") as f:
                meta = json.load(f)
        except Exception:
            skipped += 1
            continue
        
        # 게임 메타데이터 구조 확인
        app_name = meta.get("app_name")
        app_title = meta.get("app_title")
        metadata = meta.get("metadata", {})
        
        # itemType이 DURABLE인 것만 (게임 본편, DLC 제외)
        item_type = metadata.get("itemType")
        if item_type != "DURABLE":
            skipped += 1
            continue
        
        # 표시할 제목
        title = app_title or metadata.get("title")
        if not title:
            skipped += 1
            continue
        
        catalog_id = metadata.get("id") or metadata.get("catalogItemId")
        namespace = metadata.get("namespace")
        entitlement_name = metadata.get("entitlementName")
        entitlement_type = metadata.get("entitlementType")
        
        games.append({
            "name": title,
            "epic_id": catalog_id,
            "namespace": namespace,
            "entitlement_name": entitlement_name,
            "entitlement_type": entitlement_type,
            "app_name": app_name,
        })
    
    print(f"✅ 게임 {len(games)}개 로드 완료 (건너뜀: {skipped}개)")
    return games


def export_games(output_path: Path):
    """소유 게임 목록 JSON 내보내기"""
    print(f"\n📤 게임 목록 내보내기: {output_path}")
    games = load_epic_from_cache()
    
    if not games:
        print("❌ 게임 목록을 가져올 수 없습니다.")
        return False
    
    try:
        with open(output_path, "w", encoding="utf-8") as f:
            json.dump(games, f, ensure_ascii=False, indent=2)
        print(f"✅ 저장 완료: {output_path} ({len(games)}개 게임)")
        return True
    except Exception as e:
        print(f"❌ 저장 실패: {e}")
        return False


def main():
    import argparse
    parser = argparse.ArgumentParser(description="Epic Games 라이브러리 JSON 내보내기 (Legendary 캐시 사용)")
    parser.add_argument("--output", "-o", default="epic_games.json", help="출력 JSON 파일")
    parser.add_argument("--auth-only", action="store_true", help="인증만 수행")
    parser.add_argument("--sync", action="store_true", help="캐시 동기화 실행 (legendary list --json --force-refresh)")
    args = parser.parse_args()

    if not check_legendary():
        print(f"❌ legendary.exe 없음: {LEGENDARY_EXE}")
        sys.exit(1)

    if args.auth_only:
        authenticate()
        return

    if args.sync:
        print("🔄 캐시 동기화 중... (시간이 걸릴 수 있습니다)")
        result = run_legendary(["list", "--json", "--force-refresh"])
        if result.returncode != 0:
            print(f"❌ 동기화 실패: {result.stderr}")
            sys.exit(1)
        print("✅ 동기화 완료")

    # 인증 확인
    result = run_legendary(["status", "--json"])
    if "Not authenticated" in result.stderr or "authentication required" in result.stderr.lower():
        if not authenticate():
            sys.exit(1)

    if not export_games(Path(args.output)):
        sys.exit(1)

    print("\n✅ 완료! 이제 번들 비교 시 사용:")
    print(f"  python steam_bundle_check.py --vanity <VanityURL> --bundle mega_bento --epic-import {args.output}")


if __name__ == "__main__":
    main()