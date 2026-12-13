# 05. 보안 규칙

비밀값과 사용자 입력은 항상 의심한다.

### 5.1 비밀값을 코드에 하드코딩하지 않는다
API 키, 비밀번호, 토큰은 환경변수나 .env 파일에서 읽는다. .env는 커밋하지 않는다.
- 나쁜 예: `PAYMENT_TOKEN = "pk-live-..."`
- 좋은 예: `PAYMENT_TOKEN = os.environ["PAYMENT_TOKEN"]`

### 5.2 SQL을 문자열 포매팅으로 만들지 않는다
f-string이나 + 로 SQL을 조립하면 SQL 인젝션에 뚫린다. 파라미터 바인딩을 쓴다.
- 나쁜 예: `cursor.execute(f"SELECT * FROM orders WHERE customer = '{customer}'")`
- 좋은 예: `cursor.execute("SELECT * FROM orders WHERE customer = ?", (customer,))`

### 5.3 eval과 exec를 쓰지 않는다
문자열을 숫자로 바꿀 때는 int(), float()를 쓴다. eval은 임의 코드를 실행할 수 있다.
- 나쁜 예: `quantity = eval(text)`
- 좋은 예: `quantity = int(text)`

### 5.4 외부 입력은 범위를 검증한다
사용자나 파일에서 들어온 값은 쓰기 전에 형식과 범위를 확인한다.

### 5.5 로그에 개인정보를 남기지 않는다
학번, 전화번호, 이메일은 로그에 그대로 찍지 않고 가린다.
