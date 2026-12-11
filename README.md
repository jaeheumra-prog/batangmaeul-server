# 옆집 엘프 서버

Unity 데스크톱 협업 앱의 FastAPI 서버. 서버 상태 조회, 회원가입, 로그인 및 내 정보 조회를 제공한다. [Unity 인증 연동 안내](docs/UNITY_AUTH.md) · [팀 생성·참여·명단 조회](docs/UNITY_TEAMS.md)

## Windows 로컬 실행

Python 3.11과 Docker Desktop을 준비하고 프로젝트 루트에서 실행한다.

```powershell
py -3.11 -m venv .venv
.\.venv\Scripts\Activate.ps1
python -m pip install -r requirements.txt
if (!(Test-Path .env)) { Copy-Item .env.example .env }
```

처음 구성할 때 JWT_SECRET에는 독립적으로 생성한 무작위 키를 설정한다. 예를 들어 로컬에서 `python -c "import secrets; print(secrets.token_urlsafe(48))"`를 실행하고 출력값을 .env에 보관한다. JWT_SECRET은 최소 32자이며 교체하면 기존 로그인 토큰이 무효가 된다.

처음 구성할 때는 .env의 POSTGRES_PASSWORD에 임의 생성한 비밀번호를 입력한다. 기존 볼륨을 사용할 때는 그 DB에 설정된 계정 정보를 사용한다.

```powershell
docker compose up -d --wait
python -m alembic upgrade head
python -m uvicorn app.main:app --host 127.0.0.1 --port 8000
```

[DB 연결 확인](http://127.0.0.1:8000/health/db) · [Swagger](http://127.0.0.1:8000/docs)

## 단일 서버에 배포하고 업데이트하기

기존 Lightsail 개발 서버는 스톡홀름의 `elf-server-dev`이며 현재 API 주소는 `https://13.51.242.46`이다. 이 PC에서 검증한 백엔드 변경을 반영할 때 프로젝트 폴더에서 아래 명령을 실행한다.

```powershell
.\deploy-lightsail.ps1
```

스크립트는 서버 코드와 마이그레이션을 새 릴리스 폴더에 보내고 기존 Compose 프로젝트를 업데이트한다. 서버의 `~/elf-server/.env`와 DB·택배 볼륨을 계속 사용한다. SSH 키를 옮긴 경우 `-KeyPath`로 새 경로를 지정한다. 서버 내부의 DB 연결 검사가 끝나면 앱에서 사용하는 주소로 `/health/db`를 열어 외부 연결을 확인한다.

Docker와 Compose가 설치된 호스트에서 사용할 구성은 `compose.deploy.yaml`이다. 처음 설치할 때 서버의 프로젝트 폴더에 `.env.example`을 `.env`로 복사하고 운영용 DB 비밀번호와 JWT 키를 설정한다. 같은 폴더에서 아래 명령으로 실행한다.

```sh
docker compose -f compose.deploy.yaml up -d --build --wait
curl -fsS http://127.0.0.1:18080/health/db
```

팀원이 접속할 때는 호스트의 HTTPS 리버스 프록시를 `127.0.0.1:18080`에 연결하고 상태 알림용 WebSocket 업그레이드를 허용한다. Unity에는 해당 HTTPS 기본 주소를 설정한다.

백엔드를 수정한 뒤 같은 호스트에 검증한 소스를 반영하고 같은 배포 명령을 실행한다. API 시작 시 Alembic 마이그레이션이 적용된다. DB와 택배 파일은 각각 이름 있는 볼륨에 저장된다. 같은 Compose 프로젝트 이름을 유지하고 DB 변경이 있는 배포 전에는 데이터를 백업한다. 단일 API 컨테이너를 교체하는 동안에는 요청이 잠시 끊길 수 있다.

## 개발 문서

### 관리자 Windows 업데이트

앱 관리자는 `POST /api/v1/admin/windows-release`로 배포를 요청하고 같은 주소의 GET으로 상태를 확인한다. 지정 Windows PC의 현재 사용자 작업 `BatangMaeul Windows Release`가 1분 간격으로 `packaging/poll-release.ps1`을 실행한다. 작업 PC에는 프로젝트 버전의 Unity, Inno Setup 6, Git, GitHub CLI의 릴리스 게시 권한과 현재 Windows 사용자로 암호화한 앱 관리자 자격 증명이 필요하다. 빌드는 사용자의 작업 폴더와 별도인 임시 clone에서 실행된다. 실패 로그는 `%LOCALAPPDATA%\BatangMaeul\ReleaseWork\request-번호.log`에서 확인한다.

[요구사항](docs/REQUIREMENTS.md) · [아키텍처](docs/ARCHITECTURE.md) · [ERD와 제약조건](docs/ERD.md) · [API](docs/API_SPEC.md) · [테스트 및 실행 결과](docs/TEST_PLAN.md)

[Unity 쪽지·엽서 연동 안내](docs/UNITY_MAIL.md)

[Unity 파일 택배 연동과 보관 정책](docs/UNITY_PARCELS.md)

## Unity 없이 브라우저 QA 실행

로컬 Docker DB가 실행 중인 상태에서 프로젝트 루트의 가상환경으로 다음 명령을 실행한다.

```powershell
.\.venv\Scripts\python.exe -m test_client.server
```

[브라우저 QA](http://127.0.0.1:8010/qa/)에서 **검증 시작**을 누른다. 터미널을 닫거나 Ctrl+C를 누르면 서버가 종료된다. 8010은 PC 내부 전용이며 8000 개발 서버와 별개다. 처음 실행할 때 로컬 계정의 CREATEDB 권한으로 elf_village_webqa DB를 만들고 마이그레이션을 적용한다. QA용 JWT 키는 실행할 때 생성하고 택배 파일은 storage/webqa/parcels에 저장한다.

실행마다 새 계정과 팀을 사용한다. 계정·우편·팀은 QA DB에 남고 파일은 서버가 작동하는 동안 보관 정책에 따라 정리된다. 브라우저 WebSocket은 QA 서버가 같은 출처에 발급한 15초짜리 일회용 연결표를 사용한다. 팀 소속·JWT 확인과 실시간 메시지는 기존 서버 처리 경로를 따른다. [브라우저 실행 결과와 남은 QA](docs/TEST_PLAN.md)
