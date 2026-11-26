# GradeCalculator (학점 자동 조회·졸업요건 계산 웹 서비스)

서원대학교 학사 포털의 전체 학기 성적을 자동 조회하고, 전공·교양별 취득 학점과 잔여 졸업 요건을 계산해 주는 Flask 기반 웹 서비스입니다. Debian Linux 기반 Docker 컨테이너로 패키징해 클라우드(Railway) 환경에 배포할 수 있도록 구성했습니다.

## 주요 기능

- **전체 학기 성적 자동 조회 (`POST /api/scrape`)**: Selenium Headless Chromium과 BeautifulSoup으로 학기별 성적 테이블을 파싱해 JSON으로 반환합니다. 로그인 정보는 조회 요청 시 1회성으로만 사용하며 서버나 DB에 저장하지 않습니다.
- **졸업 학점 시뮬레이션**: 전공·교양·총 졸업요건 기준을 사용자가 직접 입력해 잔여 학점과 평점(F 학점 및 P/NP 과목 분리 계산)을 실시간으로 확인할 수 있습니다.
- **클라이언트 세션 타임아웃**: 조회 후 3분 경과 시 화면 데이터를 초기화하고 자동 로그아웃합니다.
- **컨테이너 동시 접속 격리**: 요청마다 `uuid4` 기반 임시 프로필 디렉토리(`--user-data-dir`)와 랜덤 디버깅 포트(`--remote-debugging-port=0`)를 할당해 멀티 요청 충돌을 방지하고, 조회 완료 후 `finally` 블록에서 임시 폴더를 정리합니다.

## 프로젝트 구조

```text
.
├── Dockerfile          # python:3.10-slim + Debian chromium/chromedriver 구성
├── requirements.txt
├── app.py              # Flask REST API (/api/scrape, /api/stats, /health)
├── scraper.py          # Selenium Headless Chromium 성적 파서 및 세션 격리
├── run.py              # Gunicorn WSGI 실행 진입점
├── index.html          # 로그인 및 대시보드 UI
├── script.js           # 학점/평점 계산, 필터링, 세션 타이머
└── style.css
```

## 실행 방법

### 로컬 실행

```bash
pip install -r requirements.txt
python app.py
```

실행 후 브라우저에서 `http://127.0.0.1:5000`으로 접속합니다.

### Docker 빌드 및 실행

```bash
docker build -t grade-calculator .
docker run -p 5000:5000 grade-calculator
```

## 컨테이너 환경 트러블슈팅

1. **Docker 내 Headless Chromium 비정상 종료**
   - 컨테이너 기본 `/dev/shm` 크기 제한으로 브라우저가 종료되는 문제가 발생했습니다.
   - `--headless=new`, `--no-sandbox`, `--disable-dev-shm-usage`, 이미지 로딩 차단(`--blink-settings=imagesEnabled=false`) 옵션을 적용해 메모리 사용량을 낮췄습니다.
2. **동시 요청 시 브라우저 프로필 충돌**
   - 여러 요청이 동일한 사용자 데이터 디렉토리와 디버깅 포트를 참조할 때 세션 오류가 발생했습니다.
   - 요청별로 고유한 임시 디렉토리(`tempfile` + `uuid4`)와 `--remote-debugging-port=0`을 할당하고, 드라이버 종료 시 임시 디렉토리를 삭제하도록 수정했습니다.
