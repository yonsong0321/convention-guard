# 03. 함수 구조 규칙

함수는 작고, 한 가지 일만 하게 만든다.

### 3.1 함수는 40줄 이하로 쓴다
40줄을 넘으면 의미 단위로 나눈다.

### 3.2 매개변수는 4개 이하로 둔다
5개 이상이 필요하면 dataclass로 묶는다.

### 3.3 중첩 깊이는 3단계 이하로 둔다
if/for가 3단계를 넘으면 early return이나 함수 분리로 펴낸다.

### 3.4 매직 넘버를 쓰지 않는다
의미 있는 숫자는 이름 붙은 상수로 뺀다. 0, 1처럼 뜻이 분명한 값은 예외다.
- 나쁜 예: `if len(items) > 20:`
- 좋은 예: `if len(items) > MAX_CART_ITEMS:`

### 3.5 가변 객체를 기본 인자로 쓰지 않는다
리스트나 딕셔너리를 기본값으로 두면 호출 사이에 값이 공유된다. None을 기본값으로 두고 함수 안에서 만든다.
- 나쁜 예: `def create_order(customer, items=[]):`
- 좋은 예: `def create_order(customer, items=None): items = items or []`

### 3.6 업무 규칙 상수는 `<모듈>_config.py`에만 둔다
할인율, 기준 금액, 등급 경계처럼 업무 규칙을 담은 상수는 같은 폴더의 `<모듈 이름>_config.py`에만 정의하고, 쓰는 곳에서는 import한다. 규칙이 바뀌었을 때 고칠 곳을 한 파일로 모으기 위해서다. 우리 팀 규칙으로, 1.3보다 우선한다.
- 나쁜 예: `orders.py` 맨 위에 `FREE_SHIPPING_MIN = 50000`
- 좋은 예: `orders_config.py`에 `FREE_SHIPPING_MIN = 50000`, `orders.py`에서 `from orders_config import FREE_SHIPPING_MIN`
