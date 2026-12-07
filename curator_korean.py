#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
퀘이사 플레이 큐레이터 한글패치 정보 스캔 및 캐시 모듈

사용법:
    from curator_korean import CuratorKoreanScanner
    
    scanner = CuratorKoreanScanner()
    scanner.update_cache()  # 전체 스캔 후 캐시 저장
    has_korean = scanner.check_game(511740)  # 특정 게임 확인
"""

import sys

# Windows cp949 콘솔에서도 한글 출력 가능하도록 UTF-8 강제
try:
    sys.stdout.reconfigure(encoding="utf-8")
except Exception:
    pass

import json
import time
from pathlib import Path
from typing import Dict, Optional, Set

import requests
from bs4 import BeautifulSoup

# ── 설정 ──────────────────────────────────────────────────────────────
CURATOR_CLANID = 42788178
CURATOR_URL = f"https://store.steampowered.com/curator/{CURATOR_CLANID}/ajaxgetcuratorrecommendations/"
PAGE_SIZE = 10
REQUEST_DELAY = 0.5  # 초 (rate limit 방지)

# 한글 키워드 (대소문자 무시)
KOREAN_KEYWORDS = [
    "한글", "한국어", "패치", "번역",
    "Korean", "patch", "localization", "korean patch"
]

# ── 캐시 관리 ──────────────────────────────────────────────────────────
def load_cache(cache_path: Path) -> dict:
    """캐시 파일 로드"""
    if cache_path.is_file():
        try:
            with open(cache_path, encoding="utf-8") as f:
                return json.load(f)
        except Exception:
            pass
    return {"games": {}, "updated": None, "total_scanned": 0}


def save_cache(cache_path: Path, data: dict):
    """캐시 파일 저장"""
    cache_path.parent.mkdir(parents=True, exist_ok=True)
    with open(cache_path, "w", encoding="utf-8") as f:
        json.dump(data, f, ensure_ascii=False, indent=2)


# ── 스캐너 클래스 ─────────────────────────────────────────────────────
class CuratorKoreanScanner:
    """퀘이사 플레이 큐레이터 한글패치 정보 스캐너"""
    
    def __init__(
        self,
        cache_path: Optional[Path] = None,
        clanid: int = CURATOR_CLANID,
        delay: float = REQUEST_DELAY,
    ):
        self.clanid = clanid
        self.delay = delay
        self.cache_path = cache_path or Path("curator_korean_cache.json")
        self.base_url = f"https://store.steampowered.com/curator/{clanid}/ajaxgetcuratorrecommendations/"
        
        # 세션 재사용
        self.session = requests.Session()
        self.session.headers.update({
            "User-Agent": "Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36"
        })
        
        # 캐시 로드
        self.cache = load_cache(self.cache_path)
        self.games: Dict[str, bool] = self.cache.get("games", {})
    
    def _fetch_page(self, start: int) -> Optional[list]:
        """단일 페이지 가져오기"""
        url = f"{self.base_url}?start={start}"
        try:
            r = self.session.get(url, timeout=15)
            r.raise_for_status()
            data = r.json()
            html = data.get("results_html", "")
            if not html:
                return None
            
            soup = BeautifulSoup(html, "html.parser")
            recs = soup.find_all("div", class_="recommendation")
            return recs
        except Exception as e:
            print(f"  ⚠️ 페이지 {start} 가져오기 실패: {e}")
            return None
    
    def _check_korean(self, text: str) -> bool:
        """텍스트에서 한글 키워드 검색"""
        text_lower = text.lower()
        for kw in KOREAN_KEYWORDS:
            if kw.lower() in text_lower:
                return True
        return False
    
    def _parse_recommendation(self, rec) -> Optional[tuple]:
        """추천 항목 파싱: (appid, has_korean)"""
        appid = rec.get("data-ds-appid")
        if not appid:
            return None
        
        text = rec.get_text()
        has_korean = self._check_korean(text)
        return (appid, has_korean)
    
    def scan_all(self, force: bool = False) -> int:
        """전체 추천 목록 스캔하여 캐시 업데이트
        
        Args:
            force: True면 캐시 무시하고 전체 재스캔
            
        Returns:
            새로 스캔한 게임 수
        """
        if not force and self.games:
            print(f"📦 기존 캐시 사용: {len(self.games)}개 게임")
            return 0
        
        print(f"🔍 큐레이터 한글패치 정보 스캔 시작 (clanid: {self.clanid})")
        print(f"   URL: {self.base_url}")
        print(f"   키워드: {', '.join(KOREAN_KEYWORDS)}")
        
        new_games: Dict[str, bool] = {}
        scanned = 0
        page = 0
        consecutive_empty = 0
        
        while True:
            start = page * PAGE_SIZE
            recs = self._fetch_page(start)
            
            if not recs:
                consecutive_empty += 1
                if consecutive_empty >= 2:
                    print(f"  연속 빈 페이지 {consecutive_empty}회, 종료")
                    break
            else:
                consecutive_empty = 0
            
            page_count = 0
            for rec in recs:
                parsed = self._parse_recommendation(rec)
                if parsed:
                    appid, has_korean = parsed
                    new_games[appid] = has_korean
                    scanned += 1
                    page_count += 1
            
            print(f"  페이지 {page + 1}: {page_count}개 처리 (누적 {scanned}개)")
            
            if page_count == 0:
                break
            
            page += 1
            time.sleep(self.delay)
        
        # 캐시 저장
        self.games = new_games
        self.cache = {
            "updated": time.strftime("%Y-%m-%dT%H:%M:%S"),
            "curator_clanid": self.clanid,
            "total_scanned": scanned,
            "games": self.games,
        }
        save_cache(self.cache_path, self.cache)
        
        print(f"✅ 스캔 완료: {scanned}개 게임, 캐시 저장: {self.cache_path}")
        return scanned
    
    def update_cache(self) -> int:
        """캐시 강제 갱신 (전체 재스캔)"""
        return self.scan_all(force=True)
    
    def check_game(self, appid: int) -> bool:
        """특정 게임의 한글패치 여부 확인"""
        return self.games.get(str(appid), False)
    
    def get_stats(self) -> dict:
        """캐시 통계"""
        total = len(self.games)
        korean_count = sum(1 for v in self.games.values() if v)
        return {
            "total_cached": total,
            "korean_patch_count": korean_count,
            "updated": self.cache.get("updated"),
            "clanid": self.clanid,
        }


# ── 편의 함수 ─────────────────────────────────────────────────────────
def create_scanner(cache_path: Optional[Path] = None) -> CuratorKoreanScanner:
    """스캐너 인스턴스 생성"""
    return CuratorKoreanScanner(cache_path=cache_path)


def check_korean_patch(appid: int, cache_path: Optional[Path] = None) -> bool:
    """단일 게임 한글패치 여부 간편 조회"""
    scanner = CuratorKoreanScanner(cache_path=cache_path)
    # 캐시가 없으면 자동으로 스캔 (최초 1회만)
    if not scanner.games:
        scanner.scan_all()
    return scanner.check_game(appid)


# ── CLI 진입점 (테스트용) ─────────────────────────────────────────────
if __name__ == "__main__":
    import argparse
    
    parser = argparse.ArgumentParser(description="퀘이사 플레이 큐레이터 한글패치 정보 스캔")
    parser.add_argument("--cache", default="curator_korean_cache.json", help="캐시 파일 경로")
    parser.add_argument("--update", action="store_true", help="캐시 강제 갱신")
    parser.add_argument("--check", type=int, help="특정 앱 ID 확인")
    parser.add_argument("--stats", action="store_true", help="캐시 통계 출력")
    
    args = parser.parse_args()
    
    scanner = CuratorKoreanScanner(cache_path=Path(args.cache))
    
    if args.update:
        scanner.update_cache()
    elif args.check:
        if not scanner.games:
            scanner.scan_all()
        result = scanner.check_game(args.check)
        print(f"AppID {args.check}: {'한글패치 있음 ✅' if result else '한글패치 없음 ❌'}")
    elif args.stats:
        print(json.dumps(scanner.get_stats(), ensure_ascii=False, indent=2))
    else:
        # 기본: 캐시 없으면 스캔
        if not scanner.games:
            scanner.scan_all()
        stats = scanner.get_stats()
        print(json.dumps(stats, ensure_ascii=False, indent=2))