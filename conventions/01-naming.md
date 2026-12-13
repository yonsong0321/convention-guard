# 01. 이름 짓기 규칙

코드를 읽는 사람이 이름만 보고 역할을 알 수 있게 짓는다.

### 1.1 함수와 변수는 snake_case로 쓴다
함수, 메서드, 변수 이름은 소문자와 밑줄(snake_case)로 쓴다. camelCase는 쓰지 않는다.
- 나쁜 예: `def calcTotal(priceList):`
- 좋은 예: `def calc_total(prices):`

### 1.2 클래스는 PascalCase로 쓴다
클래스 이름은 단어 첫 글자를 대문자로 붙여 쓴다.
- 나쁜 예: `class order_item:`
- 좋은 예: `class OrderItem:`

### 1.3 상수는 대문자 UPPER_SNAKE_CASE로 쓴다
바뀌지 않는 값은 대문자 상수로 선언한다. 업무 규칙을 담은 상수가 어디에 있어야 하는지는 3.6을 따른다.
- 나쁜 예: `max_retry = 3` (소문자라 변수처럼 보인다)
- 좋은 예: `MAX_RETRY = 3`

### 1.4 불리언 변수와 함수는 is_, has_, can_ 으로 시작한다
참/거짓을 담는 이름은 질문 형태로 짓는다.
- 나쁜 예: `shipped = order.status == "SHIPPED"`
- 좋은 예: `is_shipped = order.status == "SHIPPED"`

### 1.5 한 글자 변수 이름을 쓰지 않는다
반복문 인덱스(i, j)를 제외하면 한 글자 이름은 금지한다. 무엇을 담는지 드러나게 짓는다.
- 나쁜 예: `t = sum(prices)`
- 좋은 예: `total = sum(prices)`
