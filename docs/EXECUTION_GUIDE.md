# ROSA 시스템 실행 가이드

## 📋 개요

ROSA 시스템은 이제 3가지 구성요소로 분리되어 안정적으로 실행됩니다:

1. **ROSA 메인 시스템** - 로봇 제어 및 작업 관리
2. **웹 브리지** - ROS2와 웹 시스템 연결
3. **웹서버** - 고객용 모바일 인터페이스

## 🚀 실행 방법

### 방법 1: 전체 시스템 실행 (권장)

**터미널 1** - ROSA 메인 시스템
```bash
cd ~/sibal/src/0815gogogo
python3 main_rosa_simple.py
```

**터미널 2** - 웹 브리지 (선택적)
```bash
cd ~/sibal/src/0815gogogo
python3 web_integration.py
```

**터미널 3** - 웹서버 (선택적)
```bash
cd ~/sibal/src/0815gogogo/web_server
python3 customer_web_server.py
```

### 방법 2: ROSA만 실행 (최소 구성)

```bash
cd ~/sibal/src/0815gogogo
python3 main_rosa_simple.py
```

## 📱 사용 방법

### 1. ROSA 메인 시스템
- **터미널 입력**: 직접 명령어 입력
- **관리자 GUI**: `python3 admin_gui_0815.py`
- **지원 명령어**: 
  - `물 201호` (물 배송)
  - `약 202호` (약 배송)
  - `상태` (시스템 상태 확인)

### 2. 웹 인터페이스 (웹서버 실행 시)
- **URL**: http://localhost:5000
- **기능**: 모바일 친화적 주문 인터페이스
- **대상**: 요양원 고객

### 3. 웹 브리지 (웹 연동 시)
- **기능**: 웹 주문 → ROSA 시스템 전달
- **자동 실행**: 백그라운드에서 동작

## 🔧 시스템 구성

### ROSA 메인 시스템 (`main_rosa_simple.py`)
```
┌─────────────────┐
│   TaskManager   │ ← 작업 관리
├─────────────────┤
│ CommandParser   │ ← 명령어 해석
├─────────────────┤
│ DeliveryInterface│ ← 배송 처리
├─────────────────┤
│ LocationManager │ ← 위치 관리
└─────────────────┘
```

### 웹 브리지 (`web_integration.py`)
```
┌─────────────────┐
│  WebROSABridge  │
├─────────────────┤
│  /rosa/customer_order     │ ← 웹 주문 수신
│  /rosa/gui_command        │ → ROSA 전달
│  /rosa/delivery_notification │ ← 배송 완료
└─────────────────┘
```

### 웹서버 (`customer_web_server.py`)
```
┌─────────────────┐
│   Flask App     │
├─────────────────┤
│   SocketIO      │ ← 실시간 통신
├─────────────────┤
│  Mobile GUI     │ ← 고객 인터페이스
└─────────────────┘
```

## 📊 ROS2 토픽 구조

### 명령어 토픽
- `/rosa/gui_command` - GUI/터미널 명령어
- `/rosa/customer_order` - 웹 주문

### 알림 토픽
- `/rosa/delivery_confirmation_request` - 배송 완료 알림
- `/rosa/gui_confirmation` - 수령 확인 응답

## ⚡ 빠른 시작

1. **ROSA만 사용하는 경우**:
   ```bash
   python3 main_rosa_simple.py
   ```

2. **웹 기능까지 사용하는 경우**:
   ```bash
   # 터미널 1
   python3 main_rosa_simple.py
   
   # 터미널 2
   python3 web_integration.py
   
   # 터미널 3
   cd web_server && python3 customer_web_server.py
   ```

## 🛠️ 문제 해결

### "generator already executing" 오류
- **원인**: 여러 ROS2 노드가 동시에 스핀하려고 함
- **해결**: 별도 터미널에서 각각 실행

### 웹 브리지 연결 실패
- **확인사항**: ROSA 메인 시스템이 먼저 실행되어야 함
- **순서**: main_rosa_simple.py → web_integration.py

### 웹서버 접속 불가
- **확인사항**: 포트 5000 사용 중인지 확인
- **해결**: `lsof -i :5000`으로 확인 후 프로세스 종료

## 📝 로그 확인

각 구성요소별 로그 메시지:
- **🤖 ROSA**: 작업 처리 상태
- **🌉 웹브리지**: 주문 전달 상태  
- **🌐 웹서버**: 고객 접속 상태