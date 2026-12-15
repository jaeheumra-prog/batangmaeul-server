# 옆집 엘프 · Unity 인증 연동

**전달 파일**　이 문서와 같은 폴더의 [OpenAPI JSON](openapi.json). 스키마를 Postman이나 Bruno에 가져와 요청 예시와 필드 타입을 볼 수 있다.

## 접속 주소

앱의 서버 주소를 환경별 설정으로 둔다. 같은 PC에서 백엔드를 실행할 때 기본 주소는 `http://127.0.0.1:8000`이다. 다른 팀원의 PC에서 이 주소는 그 팀원 자신의 PC를 가리킨다. 공동 개발 서버 주소는 아직 발급되지 않았다. 공용 환경이 준비되면 백엔드 담당자가 HTTPS 기본 주소를 별도로 전달한다. 자기 PC에서 백엔드를 실행하는 팀원은 저장소 README를 따른다.

## 화면 흐름

1. **가입**　`POST /api/v1/auth/register`. 아래 JSON을 UTF-8로 전송하고 `Content-Type: application/json`을 설정한다.
   ```json
   {"username":"ForestEl","password":"A sample passphrase for docs"}
   ```
   성공은 201이며 아래 형태의 프로필을 받는다. 가입 후 로그인 화면으로 이동한다.
   ```json
   {"user_id":1,"username":"ForestEl","created_at":"2026-12-02T08:00:00Z"}
   ```
2. **로그인**　`POST /api/v1/auth/login`. 가입과 같은 JSON 형식이다. `forestel`도 같은 계정으로 로그인한다. 비밀번호는 공백과 대소문자를 포함해 입력 그대로 보낸다. 성공 시 200과 다음 형태의 응답을 받는다.
   ```json
   {"access_token":"<서버가 발급한 토큰>","token_type":"bearer","expires_in":1800}
   ```
3. **내 정보**　`GET /api/v1/users/me`. 요청 본문 없이 헤더에 토큰을 넣는다. Unity에서는 아래 한 줄을 SendWebRequest 호출 전에 적용한다.
   ```csharp
   request.SetRequestHeader("Authorization", "Bearer " + accessToken);
   ```
   성공은 200이며 가입과 동일한 프로필을 받는다. 계정 식별에는 정수 user_id, 표기에는 서버가 반환한 username을 사용한다. created_at은 오프셋을 포함할 수 있는 ISO 8601 문자열이다.

## 입력과 세션

- 아이디는 공백·제어 문자 없이 가입 1~8자, 기존 계정 로그인 1~50자. 서버는 PostgreSQL lower() 기준으로 비교하고 가입 시 표기를 보존한다.
- 가입·로그인 모두 비밀번호를 한 글자부터 받으며 글자 수 상한은 없다. 앱은 입력을 그대로 HTTPS로 전송하며 서버에서 Argon2id로 해시한다. 로컬 루프백 개발 환경에서는 HTTP를 쓴다.
- Unity는 로그인 요청에 `renewable: true`를 보내고, 응답의 갱신 토큰을 앱 메모리에 보관한다. 접속 토큰은 기본 30분이며 `POST /api/v1/auth/refresh`에 `refresh_token`을 보내면 새 접속 토큰을 받는다. 최초 로그인 후 7일이 지나거나 앱을 다시 시작하면 다시 로그인한다. PlayerPrefs와 로그에 비밀번호나 토큰을 넣지 않는다.

## 오류와 화면 처리

| 호출 | HTTP와 본문 | Unity 동작 |
|---|---|---|
| 가입 | 400, `username_too_long` | 아이디를 8자 이내로 수정 |
| 가입 | 409, `{"detail":"username_taken"}` | 아이디 입력란에 ‘이미 사용 중인 아이디입니다’ 표시 |
| 로그인 | 401, `{"detail":"invalid_credentials"}` | 아이디와 비밀번호 확인 안내. 비활성 계정도 같은 응답 |
| 인증 요청 | 401, `{"detail":"invalid_token"}` | 세션을 갱신하고 요청을 한 번 다시 보낸다. 갱신이 거부되면 로그인 화면으로 이동 |
| 가입·로그인 | 422, detail 배열. 항목은 loc, type, msg | loc의 필드명을 확인해 입력 오류 표시 |
| 연결 실패·시간 초과·서버 오류 | 응답 없음 또는 5xx | 자격 증명을 지우지 않고 연결 상태와 재시도 안내 |

UnityWebRequest에서는 responseCode로 HTTP 오류를 구분한다. 첫 연동 확인 순서는 가입 → 대소문자를 바꿔 로그인 → 내 정보에서 최초 표기 확인 → 같은 아이디 재가입 시 409 → 토큰 없이 내 정보 요청 시 401이다. 각 팀원은 자신의 로컬 테스트 계정을 사용한다.

Swagger UI는 기본 주소 뒤에 `/docs`, 실시간 계약은 `/openapi.json`에 있다. 팀에 공유할 것은 위 문서와 환경별 API 주소다. 서버 .env, JWT 서명 키, DB 비밀번호, 발급받은 토큰은 공유 자료에서 제외한다.
