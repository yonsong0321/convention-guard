# 02. 에러 처리 규칙

에러는 숨기지 않고, 원인을 알 수 있게 다룬다.

### 2.1 bare except를 쓰지 않는다
`except:` 처럼 예외 타입 없이 잡지 않는다. KeyboardInterrupt까지 삼켜 버그를 숨긴다.
- 나쁜 예: `except:`
- 좋은 예: `except KeyError:`

### 2.2 예외를 삼키지 않는다
예외를 잡고 `pass`로 무시하지 않는다. 처리할 수 없으면 로그를 남기고 다시 던지거나, 맥락을 붙인 예외로 바꿔 던진다.
- 나쁜 예: `except KeyError: pass`
- 좋은 예: `except KeyError as error: raise OrderNotFoundError(f"주문 번호 없음: {order_id}") from error`

### 2.3 가장 구체적인 예외 타입을 잡는다
`except Exception:` 은 최상위 진입점(main, 요청 핸들러)에서만 허용한다. 그 외에는 실제로 날 수 있는 예외만 잡는다.

### 2.4 에러 메시지에 맥락을 넣는다
어떤 값 때문에 실패했는지 메시지에 포함한다.
- 나쁜 예: `raise ValueError("잘못된 값")`
- 좋은 예: `raise ValueError(f"수량은 1 이상이어야 합니다: {quantity}")`

### 2.5 실패를 None으로 돌려주지 않는다
실패했을 때 None이나 -1 같은 특수값을 반환하지 않고 예외를 던진다. 호출자가 실패를 놓치기 쉽기 때문이다.
