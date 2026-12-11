# 서버 구조

로컬에서는 Windows의 Uvicorn이 FastAPI를 구동하고 Docker Compose가 PostgreSQL 16을 실행한다. 개발 로그 7·10·13~15쪽과 현재 코드에서 같은 연결 구조를 확인했다. DB 게시 주소는 루프백으로 제한하고 데이터는 이름 있는 볼륨에 보관한다.

| 구성 | 책임 |
|---|---|
| app/main.py | 기존 시스템 API 3개. DB 확인 시 SELECT 1을 실행하고 연결 오류는 503으로 변환한다. |
| app/config.py | 환경변수와 .env를 Pydantic Settings로 읽고 SQLAlchemy URL을 조합한다. |
| app/database.py | 기존 동기 엔진, 연결 풀, 세션 수명 및 DeclarativeBase를 관리한다. |
| app/models | tblusers 매핑. 모델을 패키지에 등록하여 마이그레이션에서 찾을 수 있게 한다. |
| migrations | 앱과 같은 설정과 메타데이터로 스키마 변경 이력을 적용한다. |

인증 기능은 라우터에서 요청 스키마를 검증하고 서비스에서 해시·계정 상태를 확인한 뒤 필요한 응답 필드만 반환한다. 팀 리소스에는 계정 식별과 별도로 소속 확인이 필요하다.

운영 대상은 Lightsail(Ubuntu 24.04, 2 vCPU, RAM 2GB, SSD 60GB)이다. 현재 엔진은 프로세스당 기본 연결 5개와 추가 연결 5개를 허용한다. 운영 워커 수와 연결 한도는 배포 단계에서 함께 산정한다.
