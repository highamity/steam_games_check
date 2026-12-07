# Steam Bundle Checker

Steam/Epic 라이브러리와 번들 게임 목록을 비교하여 보유/미보유를 판정하는 CLI 도구입니다.

## 설치

```powershell
pip install -r requirements.txt
# 필요 패키지: requests, pyyaml, python-dotenv, beautifulsoup4, lxml
```

## 설정

### 1. Steam Web API 키 발급
1. https://steamcommunity.com/dev/apikey 접속
2. 도메인에 `localhost` 입력 후 키 발급
3. 발급받은 키 복사

### 2. 환경변수 설정 (`.env` 파일 사용 권장)
```powershell
copy .env.example .env
# .env 파일을 열어서 STEAM_API_KEY=값 으로 수정
```

또는 PowerShell 세션에서 직접 설정:
```powershell
$env:STEAM_API_KEY = "YOUR_API_KEY"
```

### 3. Epic Games 연동 (선택 사항)

Epic Games 라이브러리도 함께 비교하려면 **Legendary CLI**가 필요합니다.

#### Legendary CLI 설치
```powershell
# 방법 1: 공식 릴리스에서 직접 다운로드
# https://github.com/legendary-gl/legendary/releases/latest
# legendary_windows_x64.exe 다운로드 후 PATH에 추가 또는 프로젝트 폴더에 배치

# 방법 2: pip로 설치 (Python 환경 필요)
pip install legendary
```

#### 인증 및 게임 목록 내보내기
```powershell
# 1. 최초 1회 인증
python export_epic_games.py --auth-only
# 브라우저가 열리면 Epic 계정 로그인 후 authorizationCode 복사하여 붙여넣기

# 2. 게임 목록 내보내기 (로컬 캐시에서, API 호출 없음)
python export_epic_games.py --output epic_games.json
# ~/.config/legendary/metadata/ 캐시에서 600+개 게임 즉시 읽어옴
# 최초 1회 캐시 동기화 필요 시: --sync 옵션 사용

# 3. 번들 비교 시 --epic-import 옵션 사용
python steam_bundle_check.py --vanity highlucky --bundle mega_bento --epic-import epic_games.json
```

### 4. 퀘이사 플레이 큐레이터 한글패치 연동 (선택 사항)

한국 스팀 큐레이터 "퀘이사 플레이"의 추천 정보를 이용해 각 게임의 한글패치 존재 여부를 확인합니다.

1. 최초 1회 전체 스캔 (약 2분 소요, 183페이지 × 0.5초):
   ```powershell
   python steam_bundle_check.py --vanity highlucky --bundle mega_bento --check-curator --update-curator
   ```
   - `curator_korean_cache.json` 캐시 파일 생성됨 (약 50KB)
2. 이후 실행은 캐시에서 즉시 로드:
   ```powershell
   python steam_bundle_check.py --vanity highlucky --bundle mega_bento --epic-import epic_games.json --check-curator
   ```
3. 수동 캐시 갱신 필요 시:
   ```powershell
   python steam_bundle_check.py --check-curator --update-curator
   ```

### 5. Steam 스토어 API 한국어/리뷰 연동 (선택 사항)

Steam 스토어 API(`appdetails`, `appreviews`)를 이용해 각 게임의 **한국어 공식 지원 여부**와 **리뷰 평가**를 조회합니다.

1. 최초 실행 시 자동 캐시 생성:
   ```powershell
   python steam_bundle_check.py --vanity highlucky --bundle mega_bento --check-store
   ```
   - `steam_store_cache.json` 캐시 파일 생성됨
2. 이후 실행은 캐시에서 즉시 로드:
   ```powershell
   python steam_bundle_check.py --vanity highlucky --bundle mega_bento --epic-import epic_games.json --check-store
   ```

> **주의**: 리뷰 조회(`appreviews` 엔드포인트)는 현재 Steam에서 HTML을 반환하여 JSON 파싱 불가 (API 변경 또는 보호로 인한 것으로 보임). 한국어 지원 여부는 정상 작동합니다.

## 사용법

### 기본 실행 (Steam만)
```powershell
python steam_bundle_check.py --vanity <Vanity_URL> --bundle <번들명>
```

### Epic 포함 실행
```powershell
python steam_bundle_check.py --vanity <Vanity_URL> --bundle <번들명> --epic-import epic_games.json
```

### Epic + 큐레이터 한글패치 포함 실행
```powershell
python steam_bundle_check.py --vanity <Vanity_URL> --bundle <번들명> --epic-import epic_games.json --check-curator
```

### Steam Store API (한국어/리뷰) 포함 실행
```powershell
python steam_bundle_check.py --vanity <Vanity_URL> --bundle <번들명> --epic-import epic_games.json --check-store
```

### 모든 기능 결합 실행
```powershell
python steam_bundle_check.py --vanity <Vanity_URL> --bundle <번들명> --epic-import epic_games.json --check-curator --check-store
```

### 전체 옵션
```powershell
python steam_bundle_check.py --help
```

```
usage: steam_bundle_check.py [-h] [--api-key API_KEY] --vanity VANITY --bundle BUNDLE [--output OUTPUT] [--epic-import FILE] [--check-curator] [--update-curator] [--curator-cache FILE] [--check-store] [--store-cache FILE]

Steam/Epic 라이브러리 번들 보유 여부 확인

options:
  -h, --help         show this help message and exit
  --api-key API_KEY  Steam API 키 (또는 STEAM_API_KEY env 변수)
  --vanity VANITY    Steam Vanity URL (예: highlucky)
  --bundle BUNDLE    번들 이름 (bundles 디렉터리 내 YAML 파일명, .yaml 제외)
  --output OUTPUT    결과 출력 디렉터리 (기본값: 현재 폴더)
  --epic-import FILE Epic Games 라이브러리 JSON 파일 (export_epic_games.py 출력)
  --check-curator    퀘이사 플레이 큐레이터 한글패치 정보 조회
  --update-curator   큐레이터 캐시 강제 갱신 (전체 재스캔)
  --curator-cache FILE 큐레이터 캐시 파일 경로 (기본값: curator_korean_cache.json)
  --check-store      Steam 스토어 API로 한국어 지원/리뷰 조회
  --store-cache FILE Steam 스토어 캐시 파일 경로 (기본값: steam_store_cache.json)
```

### Epic 내보내기 도구 옵션
```powershell
python export_epic_games.py --help
```

```
usage: export_epic_games.py [-h] [--output OUTPUT] [--auth-only] [--sync]

Epic Games 라이브러리 JSON 내보내기 (Legendary 캐시 사용)

options:
  -h, --help            show this help message and exit
  --output OUTPUT, -o OUTPUT
                        출력 JSON 파일 (기본값: epic_games.json)
  --auth-only           인증만 수행
  --sync                캐시 동기화 실행 (legendary list --json --force-refresh)
```

### 예시
```powershell
# Steam만 확인
python steam_bundle_check.py --vanity highlucky --bundle mega_bento

# Steam + Epic 확인
python steam_bundle_check.py --vanity highlucky --bundle mega_bento --epic-import epic_games.json

# Steam + Epic + 큐레이터 한글패치 확인
python steam_bundle_check.py --vanity highlucky --bundle mega_bento --epic-import epic_games.json --check-curator

# Steam + Epic + 스토어 한국어/리뷰 확인
python steam_bundle_check.py --vanity highlucky --bundle mega_bento --epic-import epic_games.json --check-store

# 모든 기능 결합
python steam_bundle_check.py --vanity highlucky --bundle mega_bento --epic-import epic_games.json --check-curator --check-store

# 결과 디렉터리 지정
python steam_bundle_check.py --vanity highlucky --bundle mega_bento --output results

# API 키 직접 전달 (환경변수 없는 경우)
python steam_bundle_check.py --api-key YOUR_KEY --vanity highlucky --bundle mega_bento

# Epic 캐시 동기화 후 내보내기 (최초 1회 또는 게임 추가 시)
python export_epic_games.py --sync --output epic_games.json

# 큐레이터 캐시 최초 생성/갱신 (약 2분 소요)
python steam_bundle_check.py --check-curator --update-curator
```

## 번들 정의 (YAML)

`bundles/` 디렉터리에 `<번들명>.yaml` 파일을 추가하면 `--bundle <번들명>`으로 사용 가능합니다.

### 형식
```yaml
name: "표시될 번들 이름"
description: "번들 설명 (선택)"
url: "판매 페이지 URL (선택)"
games:
  - name: "게임 제목"
    appid: 123456          # Steam 앱 ID (권장, 정확한 매칭)
  - name: "다른 게임"
    appid: null            # appid 없으면 Steam 검색 API로 이름 매칭 시도
```

### 예시: `bundles/mega_bento.yaml`
```yaml
name: "Fanatical Mega Bento Bundle"
description: "Fanatical Mega Bento Bundle game list"
url: "https://www.fanatical.com/en/bundle/mega-bento-bundle"
games:
  - name: "Gal*Gun: Double Peace"
    appid: 511740
  - name: "Gal*Gun Returns"
    appid: 1425730
  # ... 22개 게임
```

## 출력 파일

실행 시 현재 디렉터리(또는 `--output` 지정 폴더)에 다음 파일이 생성됩니다:

| 파일 | 설명 |
|------|------|
| `<번들명>_results.json` | 구조화된 결과 (JSON) |
| `<번들명>_check.txt` | 사람이 읽기 쉬운 텍스트 요약 |

### JSON 구조 예시 (모든 기능 포함 시)
```json
{
  "bundle": "Fanatical Mega Bento Bundle",
  "total": 22,
  "owned": 5,
  "owned_steam": 5,
  "owned_epic": 0,
  "missing": 17,
  "curator_korean_count": 2,
  "store_korean_count": 4,
  "store_review_count": 0,
  "results": [
    {
      "name": "Gal*Gun: Double Peace",
      "appid": 511740,
      "owned": true,
      "owned_steam": true,
      "owned_epic": false,
      "curator_korean": false,
      "store_korean": false,
      "store_review": null
    },
    {
      "name": "Gal*Gun Returns",
      "appid": 1425730,
      "owned": true,
      "owned_steam": true,
      "owned_epic": false,
      "curator_korean": false,
      "store_korean": true,
      "store_review": null
    },
    {
      "name": "Hellsinker.",
      "appid": 1067720,
      "owned": false,
      "owned_steam": false,
      "owned_epic": false,
      "curator_korean": true,
      "store_korean": false,
      "store_review": null
    },
    ...
  ]
}
```

## 매칭 로직

1. **앱 ID 매칭 (최우선)**: 번들 YAML에 `appid`가 있으면 Steam 라이브러리의 `appid`와 직접 비교 (가장 정확)
2. **이름 매칭 (폴백)**: `appid`가 없거나 매칭 실패 시, 게임 이름으로 대소문자 무시 비교
3. **Steam 검색 API (폴백)**: `appid`가 `null`이면 Steam Store Search API로 이름 검색 후 매칭 시도
4. **Epic 이름 매칭**: `--epic-import`로 제공된 Epic 라이브러리에서 이름 기반 매칭 (정규화 후 비교)
5. **큐레이터 한글패치**: `--check-curator`로 제공된 큐레이터 캐시에서 appid 기반 매칭
6. **Steam 스토어 한국어 지원**: `--check-store`로 제공된 스토어 API 캐시에서 appid 기반 매칭
7. **Steam 스토어 리뷰**: `--check-store`로 제공된 스토어 API 캐시에서 appid 기반 매칭 (현재 미작동)

## 결과 표시 아이콘

| 아이콘 | 의미 |
|------|------|
| `✅` | Steam에서만 보유 |
| `🟦` | Epic에서만 보유 |
| `✅🟦` | Steam과 Epic 양쪽 모두 보유 |
| `📝` | 퀘이사 플레이 큐레이터 한글패치 정보 있음 |
| `🇰🇷` | Steam 스토어 공식 한국어 지원 |
| `👍` | 리뷰 매우 긍정적 (긍정률 80%+) |
| `🤷` | 리뷰 복합적 (긍정률 40-80%) |
| `👎` | 리뷰 부정적 (긍정률 40% 미만) |
| `❌` | 미보유 |

예시:
- `✅  Game Name (Steam)`
- `✅🇰🇷  Game Name (Steam, 한국어 지원)`
- `❌📝  Game Name (미보유, 큐레이터 한글패치 있음)`
- `✅🟦🇰🇷👍  Game Name (Steam+Epic, 한국어 지원, 매우 긍정적)`
- `✅📝🇰🇷  Game Name (Steam, 큐레이터 한글패치, 공식 한국어 지원)`

## Epic 내보내기 동작 원리

- **Legendary CLI 필요**: 별도 설치 필요 (https://github.com/legendary-gl/legendary/releases)
- **로컬 캐시 사용**: `~/.config/legendary/metadata/` 폴더의 JSON 파일들을 읽어옴
- **API 호출 없음**: `legendary list --json --force-refresh`로 한 번 동기화 후 즉시 읽기 가능
- **게임만 필터**: `itemType: DURABLE`인 본편만 추출 (DLC, 에셋 제외)
- **초기 동기화**: 최초 1회 `python export_epic_games.py --sync` 필요 (2-3분 소요)

## 큐레이터 한글패치 동작 원리

- **데이터 소스**: Steam 큐레이터 "퀘이사 플레이" (clanid: 42788178) 추천 목록
- **수집 방식**: `ajaxgetcuratorrecommendations` API로 전체 183페이지 스캔
- **판단 기준**: 추천 텍스트에 "한글", "한국어", "패치", "번역", "Korean", "patch", "localization" 키워드 포함 시 한글패치 있음으로 판단
- **캐시 저장**: `curator_korean_cache.json`에 `{appid: bool}` 형태로 저장
- **초기 스캔**: 약 2분 소요 (183 requests × 0.5초 간격)
- **이후 실행**: 캐시에서 즉시 로드 (밀리초 단위)

## Steam 스토어 API 동작 원리

- **데이터 소스**: Steam Store API (`appdetails`, `appreviews`)
- **한국어 지원**: `appdetails` API의 `supported_languages` 필드에서 "Korean" 키워드 검색 (영어 응답 사용)
- **리뷰 평가**: `appreviews` API의 `query_summary`에서 `review_score`, `total_positive`, `total_negative` 추출 (현재 미작동)
- **캐시 저장**: `steam_store_cache.json`에 `{appid: {korean: bool, review: {...}}}` 형태로 저장
- **요청 간격**: 0.3초 (rate limit 방지)

## 요구사항

- Python 3.7+
- Steam 프로필 **공개** 설정 필요 (비공개면 게임 목록을 가져올 수 없음)
- Epic 연동 시: 인터넷 연결, Legendary 인증 (최초 1회)
- 큐레이터 연동 시: 인터넷 연결 (최초 스캔 시)
- 스토어 API 연동 시: 인터넷 연결
- 인터넷 연결 (Steam Web API 호출용)

## 파일 구조

```
steam_games_check/
├── steam_bundle_check.py      # 메인 CLI 스크립트
├── export_epic_games.py       # Epic 라이브러리 내보내기 도우미
├── curator_korean.py          # 큐레이터 한글패치 스캐너/캐시
├── steam_store.py             # Steam 스토어 API 클라이언트 (신규)
├── requirements.txt           # Python 의존성
├── .env.example              # 환경변수 템플릿
├── .env                      # 실제 API 키 (git에 커밋하지 마세요)
├── README.md                 # 이 문서
├── bundles/
│   └── mega_bento.yaml       # 번들 정의 (YAML)
├── steam_games_check.py      # 구버전 (호환용 유지)
├── epic_games.json           # Epic 라이브러리 내보내기 결과 (생성됨)
├── curator_korean_cache.json # 큐레이터 한글패치 캐시 (생성됨)
└── steam_store_cache.json    # 스토어 API 캐시 (생성됨)
```

## 트러블슈팅

| 문제 | 해결 |
|------|------|
| `API_KEY가 설정되지 않았습니다` | `.env` 파일의 `STEAM_API_KEY` 값 확인, 또는 `--api-key` 인자 사용 |
| `Vanity URL 변환 실패` | Vanity URL이 올바른지 확인 (프로필 URL의 마지막 부분) |
| `게임 목록을 가져올 수 없습니다` | Steam 프로필을 **공개**로 변경 |
| `번들을 찾을 수 없습니다` | `bundles/<번들명>.yaml` 파일 존재 확인 |
| `Epic import 파일 없음` | `export_epic_games.py`로 JSON 생성 후 경로 확인 |
| `Epic 인증 실패` | `python export_epic_games.py --auth-only`로 재인증 |
| `Epic 캐시 없음` | `python export_epic_games.py --sync`로 최초 동기화 실행 |
| `curator_korean 모듈 없음` | `curator_korean.py` 파일 존재 확인, `pip install beautifulsoup4 lxml` |
| `steam_store 모듈 없음` | `steam_store.py` 파일 존재 확인 |
| 큐레이터/스토어 스캔 실패/타임아웃 | 네트워크 확인, `--update-curator`로 재시도 |
| 한글/이모지 깨짐 | `chcp 65001` 후 실행, 또는 Windows Terminal/PowerShell 7+ 사용 |

## 라이선스

MIT License

## 변경 이력

- **v2.4** (2026-12-07): Steam 스토어 API 연동 추가 (`--check-store`, `steam_store.py`, 한국어 지원/리뷰 캐시)
- **v2.3** (2026-12-07): 퀘이사 플레이 큐레이터 한글패치 연동 추가 (`--check-curator`, `curator_korean.py`, 캐시 시스템)
- **v2.2** (2026-12-07): Epic 캐시 기반 내보내기 (`export_epic_games.py` 리팩토링), `--sync` 옵션 추가, API 레이트 리밋 회피
- **v2.1** (2026-12-07): Epic Games 연동 추가 (`--epic-import`, `export_epic_games.py`, Legendary 통합)
- **v2.0** (2026-12-07): CLI 리팩토링, YAML 번들 정의, appid 기반 매칭, .env 자동 로드
- **v1.0** (원본): 하드코딩된 리스트로 이름 문자열 비교