# 요양원 웹 통합 시스템 (ROSA Web Integration)

## 🏥 개요

요양원 환경에 최적화된 모바일 웹 기반 ROSA 로봇 배송 서비스 시스템입니다. 고령 친화적 UI/UX와 기존 ROSA 시스템과의 완전한 통합을 제공합니다.

## 🎯 주요 특징

### 💻 고령 친화적 웹 인터페이스
- **모바일 최적화**: 터치 친화적 디자인 (최소 44px 터치 타겟)
- **접근성 지원**: WCAG 2.1 AA 준수, 고대비 모드, 큰 글씨 지원
- **직관적 UI**: 간단한 3단계 프로세스 (로그인 → 주문 → 수령확인)
- **전문적 디자인**: 요양원 환경에 적합한 색상 팔레트와 레이아웃

### 🔗 완전한 시스템 통합
- **기존 ROSA 시스템 호환**: config.py, command_parser.py와 완전 호환
- **실시간 통신**: ROS2 토픽을 통한 양방향 실시간 통신
- **무중단 통합**: 기존 시스템 변경 최소화로 안전한 통합

### 📱 사용자 경험
- **2명 고객 지원**: customer1(왼쪽방), customer2(오른쪽방) 고정 배정
- **개별 알림**: 각 고객은 자신의 주문에 대한 알림만 수신
- **실시간 수령확인**: WebSocket 기반 즉시 응답 시스템

## 📁 시스템 구조

```
├── web_integration.py              # 🌉 웹-ROSA 통합 브리지
├── main_web_integrated.py          # 🤖 웹 통합 메인 시스템
├── test_web_integration.py         # 🧪 통합 테스트 스크립트
├── web_server/                     # 📱 웹서버 디렉토리
│   ├── customer_web_server.py      # 🌐 Flask 웹서버
│   ├── ros_bridge.py               # 🔗 ROS2-웹 브리지
│   ├── customer_session.py         # 👤 고객 세션 관리
│   ├── templates/                  # 📄 HTML 템플릿
│   │   ├── login.html              # 🔐 로그인 페이지
│   │   ├── order.html              # 🛒 주문 페이지
│   │   └── notification.html       # 🔔 수령확인 페이지
│   └── static/css/                 # 🎨 스타일시트
│       └── nursing_home.css        # 🏥 요양원 전용 CSS (1461줄)
```

## 🚀 설치 및 실행

### 1. 의존성 설치

```bash
# Flask 웹서버 의존성
pip install flask flask-socketio

# ROS2 의존성 (이미 설치되어 있어야 함)
# rclpy, std_msgs 등
```

### 2. 시스템 실행

#### 옵션 A: 통합 시스템 실행 (권장)
```bash
# 웹서버와 ROSA 시스템을 함께 실행
python3 main_web_integrated.py

# 실행 시 선택사항:
# - 실행 모드: 1(실제 로봇) / 2(시뮬레이션)
# - 웹서버 시작 여부: y/n
```

#### 옵션 B: 웹서버만 독립 실행
```bash
cd web_server
python3 customer_web_server.py --host 0.0.0.0 --port 5000
```

### 3. 웹 인터페이스 접속

```
http://localhost:5000      # 로컬 접속
http://[서버IP]:5000       # 네트워크 접속 (모바일)
```

## 🔧 시스템 통합 방식

### ROS2 토픽 구조

```yaml
웹 → ROSA:
  /rosa/customer_order:              # 고객 주문
  /rosa/confirmation_response:       # 수령확인 응답
  /rosa/gui_command:                 # GUI 명령어 (기존 호환)

ROSA → 웹:
  /rosa/delivery_confirmation_request: # 배송 완료 알림
  /rosa/status_log:                   # 시스템 상태 로그
```

### 데이터 플로우

```
[고객 모바일] → [Flask 웹서버] → [웹 통합 브리지] → [ROSA TaskQueue]
     ↑                                                      ↓
[WebSocket 알림] ← [배송 완료 감지] ← [TaskManager] ← [로봇 배송 완료]
```

## 📱 사용자 워크플로우

### 1. 로그인 (login.html)
- 드롭다운에서 거주자 선택 (customer1/customer2)
- 세션 생성 및 방 배정

### 2. 주문 (order.html)  
- 3가지 물품 선택: 도시락 🍱, 물 💧, 영양제 💊
- 주문 확인 모달로 최종 확인
- ROSA 시스템으로 주문 전송

### 3. 수령확인 (notification.html)
- 실시간 WebSocket 연결 상태 표시
- 배송 완료 시 자동 알림 팝업
- 수령 여부 응답 (예/아니오)

## 🔐 고객 매핑 시스템

```python
customer_room_mapping = {
    "customer1": "왼쪽방",    # config.py의 LOCATIONS와 연동
    "customer2": "오른쪽방"   # config.py의 LOCATIONS와 연동
}

customer_options = [
    {"value": "customer1", "display": "101호 거주자"},
    {"value": "customer2", "display": "102호 거주자"}
]
```

## 🎨 디자인 시스템

### 색상 팔레트 (요양원 친화적)
```css
--primary-green: #6B9080;      /* 차분한 세이지 그린 */
--primary-blue: #4A90A4;       /* 부드러운 블루 */
--accent-warm: #F4A261;        /* 따뜻한 오렌지 */
--background-light: #F8F8F8;   /* 부드러운 회색 */
--success-green: #52A868;      /* 성공 초록 */
```

### 접근성 기능
- **터치 타겟**: 최소 44px × 44px
- **폰트 크기**: 16px ~ 32px (고령자 친화적)
- **고대비 모드**: `@media (prefers-contrast: high)`
- **애니메이션 감소**: `@media (prefers-reduced-motion: reduce)`

## 🧪 테스트

### 통합 테스트 실행
```bash
python3 test_web_integration.py
```

### 테스트 항목
- ✅ 파일 구조 검증
- ✅ 모듈 임포트 테스트  
- ✅ 설정 호환성 확인
- ✅ 명령어 파서 통합
- 🔄 웹서버 독립 실행 (Flask 의존성 필요)

## 📊 관리자 기능

### 통계 API
```python
GET /admin/stats  # 시스템 통계 조회
```

### 관리 정보
- 서버 가동 시간
- 총 연결 수 / 활성 연결 수
- 주문 처리 수 / 수령확인 수
- 고객별 세션 정보
- ROS2 브리지 상태

## 🔧 설정 옵션

### 웹서버 설정
```python
# customer_web_server.py 실행 옵션
--host 0.0.0.0          # 바인딩 호스트
--port 5000             # 포트 번호  
--debug                 # 디버그 모드
```

### 세션 설정
```python
SESSION_TIMEOUT = 30 * 60        # 30분 세션 타임아웃
ACTIVITY_CHECK_INTERVAL = 5 * 60 # 5분마다 활성도 체크
```

## 🔄 시스템 호환성

### 기존 ROSA 시스템과의 호환성
- **config.py**: LOCATIONS, ITEM_ARUCO_MAP 동일 사용
- **command_parser.py**: 기존 명령어 형식 완전 호환
- **task_manager.py**: TaskQueue 시스템 직접 연동
- **delivery_interface.py**: 수령확인 시스템 확장

### 무중단 통합
- 기존 터미널/GUI 명령어 계속 사용 가능
- 웹 주문과 기존 주문 동시 처리
- 시스템 오류 시 자동 Mock 모드 전환

## 🚨 에러 처리

### 1. ROS2 연결 실패
- Mock 모드로 자동 전환
- 테스트용 가상 배송 시뮬레이션 제공

### 2. 웹서버 오류
- 자동 재연결 로직 (최대 5회 시도)
- 사용자 친화적 오류 메시지

### 3. 세션 관리
- 자동 세션 정리 (비활성 세션)
- 브라우저 새로고침 시 세션 복구

## 📈 성능 최적화

### 프론트엔드
- CSS Grid/Flexbox 기반 반응형 레이아웃
- 최소한의 JavaScript로 빠른 로딩
- WebSocket 연결 풀링으로 리소스 효율성

### 백엔드  
- ROS2 스핀을 별도 스레드로 분리
- 세션 데이터 메모리 캐싱
- 통계 데이터 실시간 업데이트

## 🎯 향후 개선 사항

### 단기 개선
- [ ] 다국어 지원 (영어, 중국어 등)
- [ ] 음성 안내 기능 추가
- [ ] 주문 히스토리 저장/조회

### 중기 개선  
- [ ] 관리자 대시보드 웹 버전
- [ ] 로봇 상태 실시간 모니터링
- [ ] 배송 경로 추적 표시

### 장기 개선
- [ ] AI 기반 주문 추천
- [ ] 건강 상태 연동 서비스
- [ ] 가족 알림 시스템

## 🤝 기여 방법

1. 버그 리포트: 재현 단계와 함께 이슈 제출
2. 기능 요청: 사용자 시나리오와 함께 제안
3. 코드 기여: 기존 코드 스타일 준수

## 📞 지원

- **시스템 통합**: web_integration.py 참조
- **웹 인터페이스**: web_server/ 디렉토리 참조  
- **테스트**: test_web_integration.py 실행

---

> **🏥 요양원 특화 설계**: 본 시스템은 요양원 환경의 특수성을 고려하여 설계되었습니다. 고령자의 신체적 특성, 인지적 부담 최소화, 케어 스태프의 업무 효율성을 모두 고려한 통합 솔루션입니다.