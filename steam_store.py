#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
Steam Store API 연동: 한국어 지원 여부 & 평가(리뷰) 조회 + 캐시

사용법:
    from steam_store import SteamStoreAPI
    
    api = SteamStoreAPI(cache_path="steam_store_cache.json")
    korean = api.check_korean_support(511740)
    review = api.get_review_summary(511740)

주의:
- 리뷰 조회(appreviews 엔드포인트)는 현재 Steam에서 HTML을 반환하여 JSON 파싱 불가
  (API 변경 또는 보호로 인한 것으로 보임). 추후 수정 시 활성화 가능.
"""

import sys

# Windows cp949 콘솔에서도 한글 출력 가능하도록 UTF-8 강제
try:
    sys.stdout.reconfigure(encoding="utf-8")
except Exception:
    pass

import json
import time
import re
from pathlib import Path
from typing import Dict, Optional, Tuple, List
from dataclasses import dataclass, asdict

import requests


# ── 데이터 클래스 ──────────────────────────────────────────────────────
@dataclass
class KoreanSupport:
    """한국어 지원 정보"""
    supported: bool
    languages: List[str]  # 지원 언어 목록


@dataclass
class ReviewSummary:
    """리뷰 요약 정보 (현재 미구현 - API 제한)"""
    review_score: int              # 0-9 (0: 평점 없음)
    review_score_desc: str         # "매우 긍정적", "긍정적" 등
    total_positive: int
    total_negative: int
    total_reviews: int
    positive_ratio: float          # 0.0-1.0
    available: bool = False        # 실제 데이터 존재 여부


# ── 캐시 관리 ──────────────────────────────────────────────────────────
def load_cache(cache_path: Path) -> dict:
    if cache_path.is_file():
        try:
            with open(cache_path, encoding="utf-8") as f:
                return json.load(f)
        except Exception:
            pass
    return {"korean": {}, "reviews": {}, "updated": None}


def save_cache(cache_path: Path, data: dict):
    cache_path.parent.mkdir(parents=True, exist_ok=True)
    with open(cache_path, "w", encoding="utf-8") as f:
        json.dump(data, f, ensure_ascii=False, indent=2)


# ── Steam Store API 클라이언트 ─────────────────────────────────────────
class SteamStoreAPI:
    """Steam Store API: 한국어 지원 여부 & 리뷰 조회"""
    
    APP_DETAILS_URL = "https://store.steampowered.com/api/appdetails"
    APP_REVIEWS_URL = "https://store.steampowered.com/appreviews/"
    
    # 리뷰 점수 매핑 (Steam 표준)
    REVIEW_SCORE_DESC = {
        0: "평점 없음",
        1: "압도적으로 부정적",
        2: "매우 부정적",
        3: "부정적",
        4: "대체로 부정적",
        5: "복합적",
        6: "대체로 긍정적",
        7: "긍정적",
        8: "매우 긍정적",
        9: "압도적으로 긍정적",
    }
    
    # 한국어 감지 키워드
    KOREAN_KEYWORDS = ["korean", "한국어", "한글"]
    
    def __init__(
        self,
        cache_path: Optional[Path] = None,
        delay: float = 0.3,  # 요청 간격 (초)
        timeout: int = 10,
    ):
        self.cache_path = cache_path or Path("steam_store_cache.json")
        self.delay = delay
        self.timeout = timeout
        self.last_request = 0
        
        self.session = requests.Session()
        self.session.headers.update({
            "User-Agent": "Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36"
        })
        
        # 캐시 로드
        self.cache = load_cache(self.cache_path)
        self.korean_cache: Dict[str, dict] = self.cache.get("korean", {})
        self.reviews_cache: Dict[str, dict] = self.cache.get("reviews", {})
    
    def _rate_limit(self):
        """요청 간격 조절"""
        elapsed = time.time() - self.last_request
        if elapsed < self.delay:
            time.sleep(self.delay - elapsed)
        self.last_request = time.time()
    
    def _fetch_app_details(self, appid: int) -> Optional[dict]:
        """앱 상세 정보 가져오기 (캐시 우선) - 영어 응답 사용 (한국어 응답 인코딩 문제로)"""
        key = str(appid)
        
        # 캐시 확인
        if key in self.korean_cache:
            return self.korean_cache[key]
        
        self._rate_limit()
        
        try:
            params = {
                "appids": appid,
                "l": "english",     # 영어 응답 사용 (한국어 응답 인코딩 문제로)
                "cc": "US",         # 미국 스토어
            }
            r = self.session.get(self.APP_DETAILS_URL, params=params, timeout=self.timeout)
            r.raise_for_status()
            data = r.json()
            
            app_data = data.get(str(appid), {})
            if not app_data.get("success"):
                return None
            
            # 캐시 저장 (전체 data 저장)
            self.korean_cache[key] = app_data.get("data", {})
            return self.korean_cache[key]
            
        except Exception as e:
            print(f"  ⚠️ 앱 상세 조회 실패 (appid={appid}): {e}")
            return None
    
    # ── 공개 메서드 ──────────────────────────────────────────────────
    def check_korean_support(self, appid: int) -> KoreanSupport:
        """한국어 지원 여부 확인 (appdetails API 사용)"""
        data = self._fetch_app_details(appid)
        
        if not data:
            return KoreanSupport(supported=False, languages=[])
        
        supported_langs = data.get("supported_languages", "")
        # HTML 태그 제거
        clean_langs = re.sub(r"<[^>]+>", "", supported_langs)
        lang_list = [lang.strip() for lang in clean_langs.split(",") if lang.strip()]
        
        # 한국어 관련 키워드 검색 (대소문자 무시)
        supported = any(
            kw.lower() in lang.lower() 
            for lang in lang_list 
            for kw in self.KOREAN_KEYWORDS
        )
        
        return KoreanSupport(supported=supported, languages=lang_list)
    
    def get_review_summary(self, appid: int) -> ReviewSummary:
        """
        리뷰 요약 조회 - 현재 미구현 (appreviews 엔드포인트가 HTML 반환)
        
        Note: Steam의 appreviews 엔드포인트가 현재 HTML을 반환하여
        JSON 파싱이 불가능합니다. 추후 API 복구 시 구현 가능.
        """
        # TODO: appreviews 엔드포인트 복구 시 구현
        # 현재는 기본값 반환
        return ReviewSummary(
            review_score=0,
            review_score_desc="데이터 없음 (API 제한)",
            total_positive=0,
            total_negative=0,
            total_reviews=0,
            positive_ratio=0.0,
            available=False,
        )
    
    def get_both(self, appid: int) -> Tuple[KoreanSupport, ReviewSummary]:
        """한국어 지원 + 리뷰 한 번에 조회"""
        return (
            self.check_korean_support(appid),
            self.get_review_summary(appid),
        )
    
    def save_cache(self):
        """캐시 저장"""
        self.cache = {
            "korean": self.korean_cache,
            "reviews": self.reviews_cache,
            "updated": time.strftime("%Y-%m-%dT%H:%M:%S"),
        }
        save_cache(self.cache_path, self.cache)
    
    def get_stats(self) -> dict:
        return {
            "korean_cached": len(self.korean_cache),
            "reviews_cached": len(self.reviews_cache),
            "updated": self.cache.get("updated"),
        }


# ── 편의 함수 ─────────────────────────────────────────────────────────
def create_api(cache_path: Optional[Path] = None) -> SteamStoreAPI:
    return SteamStoreAPI(cache_path=cache_path)


# ── CLI 진입점 (테스트용) ─────────────────────────────────────────────
if __name__ == "__main__":
    import argparse
    
    parser = argparse.ArgumentParser(description="Steam Store API: 한국어/리뷰 조회")
    parser.add_argument("--cache", default="steam_store_cache.json", help="캐시 파일")
    parser.add_argument("--appid", type=int, required=True, help="앱 ID")
    parser.add_argument("--korean-only", action="store_true", help="한국어만 조회")
    parser.add_argument("--reviews-only", action="store_true", help="리뷰만 조회")
    parser.add_argument("--stats", action="store_true", help="캐시 통계")
    
    args = parser.parse_args()
    
    api = SteamStoreAPI(cache_path=Path(args.cache))
    
    if args.stats:
        print(json.dumps(api.get_stats(), ensure_ascii=False, indent=2))
    elif args.korean_only:
        kr = api.check_korean_support(args.appid)
        print(json.dumps(asdict(kr), ensure_ascii=False, indent=2))
    elif args.reviews_only:
        rv = api.get_review_summary(args.appid)
        print(json.dumps(asdict(rv), ensure_ascii=False, indent=2))
    else:
        kr, rv = api.get_both(args.appid)
        print("=== 한국어 지원 ===")
        print(json.dumps(asdict(kr), ensure_ascii=False, indent=2))
        print("=== 리뷰 요약 ===")
        print(json.dumps(asdict(rv), ensure_ascii=False, indent=2))
    
    api.save_cache()