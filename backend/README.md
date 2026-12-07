# Backend

프로젝트 루트의 [README](../README.md)에 실행·인증·API 출처·설정 방법이 있습니다.

`python server.py`로 실행합니다. 기본 포트 8000, 로컬 주소 127.0.0.1.

조회: `/api/health`, `/api/market`, `/api/listed?market=KOSPI&page=1`,
`/api/chart?symbol=005930&market=KOSPI&period=1d`, `/api/fundamentals?symbol=005930&market=KOSPI`,
`/api/news?query=삼성전자`, `/api/disclosures`, `/api/auth/me`, `/api/watchlist`.

쓰기: POST `/api/auth/register`, `/api/auth/login`, `/api/auth/logout`, `/api/watchlist`.
JSON, 허용 Origin, `X-Requested-With: StockPulse` 헤더가 필요합니다.

실시간 상태: GET `/api/realtime/status` (키 값은 반환하지 않음).
실시간 SSE: GET `/api/realtime/stream?symbols=005930,000660`.
허용 Origin/Referer 필요. 공유 구독 최대 31종목, 1초마다 상태와 마지막 실제 체결 전송.
루트 `.env`의 `KIS_APP_KEY` / `KIS_APP_SECRET` 설정 및 `requirements.txt` 설치 후 재시작하세요.
조회 기능만 포함하며 주문/계좌 API는 사용하지 않습니다. 전체 설정과 한계는 루트 README 참조.

뉴스 아카이브: GET `/api/news/feed?topic=all&period=today&query=&page=1`.
topic: all/market/global/company/industry/economy/policy. period: today/7d/all.

커뮤니티 조회: GET `/api/community/posts?query=&page=1`, `/api/community/post?id=1&page=1`.
회원 쓰기: POST `/api/community/post/create` (title, body), `/api/community/comment/create` (postId, body),
`/api/community/post/delete`, `/api/community/comment/delete` (id).
모든 POST 필드는 문자열. 기존 로그인 쿠키·Origin·요청 헤더 검증을 그대로 적용합니다.
