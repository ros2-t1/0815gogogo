#!/usr/bin/env python3
# ros_bridge.py - 웹서버와 ROSA 시스템 간 브리지 (통합 버전)

"""
요양원 웹 시스템과 ROSA 로봇 시스템 간의 통신 브리지
- 기존 ROSA 시스템과의 완전 호환성 보장
- 웹 인터페이스 → ROSA TaskQueue 통합
- 실시간 배송 알림 및 수령확인
"""

import time
import threading
from datetime import datetime
from typing import Dict, Any, Optional

# 같은 디렉토리의 web_integration 임포트
try:
    from web_integration import create_web_integration_bridge
    ROS_AVAILABLE = True
except ImportError:
    print("⚠️ ROS2 환경이 아님 - 독립 모드로 실행")
    ROS_AVAILABLE = False

class WebROSABridge:
    """웹서버와 ROSA 시스템 간의 간소화된 브리지"""
    
    def __init__(self, socketio_instance):
        self.socketio = socketio_instance
        self.integration_bridge = None
        self.connection_status = "connecting"
        
        # 통계
        self.stats = {
            'orders_processed': 0,
            'confirmations_sent': 0,
            'notifications_delivered': 0,
            'start_time': datetime.now(),
            'last_activity': datetime.now()
        }
        
        # ROS2 통합 브리지 초기화
        if ROS_AVAILABLE:
            self._initialize_ros_integration()
        else:
            print("🔄 Mock 모드로 실행 - ROS2 연결 없음")
            self.connection_status = "mock_mode"
            self._start_mock_mode()
    
    def _initialize_ros_integration(self):
        """ROS2 통합 브리지 초기화"""
        try:
            self.integration_bridge = create_web_integration_bridge(self.socketio)
            if self.integration_bridge:
                # ROS2 스핀을 별도 스레드에서 실행 (개선된 버전)
                def ros_spin():
                    try:
                        import rclpy
                        from rclpy.executors import SingleThreadedExecutor
                        
                        print("🔄 ROS2 스핀 스레드 시작...")
                        executor = SingleThreadedExecutor()
                        executor.add_node(self.integration_bridge)
                        
                        try:
                            executor.spin()
                        except KeyboardInterrupt:
                            pass
                        finally:
                            executor.shutdown()
                            print("🔄 ROS2 스핀 스레드 종료")
                            
                    except Exception as e:
                        print(f"❌ ROS2 스핀 오류: {e}")
                        self.connection_status = "error"
                
                ros_thread = threading.Thread(target=ros_spin, daemon=True)
                ros_thread.start()
                
                # 스핀 시작 대기
                import time
                time.sleep(1)
                print("✅ ROS2 스핀 스레드 실행 중")
                
                self.connection_status = "connected"
                print("✅ ROSA 시스템 연결 성공")
            else:
                raise Exception("Integration bridge creation failed")
                
        except Exception as e:
            print(f"❌ ROSA 시스템 연결 실패: {e}")
            self.connection_status = "disconnected" 
            self._start_mock_mode()
    
    def _start_mock_mode(self):
        """Mock 모드 (ROS2 없이 테스트용)"""
        def mock_delivery_simulation():
            """Mock 배송 시뮬레이션"""
            time.sleep(30)  # 30초 후 가상 배송 완료
            while True:
                try:
                    # 테스트용 가상 배송 알림
                    mock_notification = {
                        'type': 'delivery_notification',
                        'order_id': f"MOCK_{int(time.time())}",
                        'customer_id': 'customer1',
                        'robot_name': 'Mock Robot',
                        'destination': '왼쪽방',
                        'item': '테스트 주문',
                        'order_time': time.time() - 300,
                        'delivery_time': time.time(),
                        'delivery_duration': 5.0,
                        'message': '테스트 배송이 완료되었습니다.',
                        'timestamp': datetime.now().isoformat()
                    }
                    
                    self.socketio.emit('delivery_notification', mock_notification, 
                                     room='customer1')
                    print("📱 Mock 배송 알림 전송")
                    
                    time.sleep(120)  # 2분마다 반복
                    
                except Exception as e:
                    print(f"❌ Mock 시뮬레이션 오류: {e}")
                    time.sleep(60)
        
        mock_thread = threading.Thread(target=mock_delivery_simulation, daemon=True)
        mock_thread.start()
    
    def place_order(self, customer_id: str, item_name: str, room_name: str) -> Dict[str, Any]:
        """
        고객 주문을 ROSA 시스템으로 전송
        
        Args:
            customer_id: 고객 ID
            item_name: 주문 물품명
            room_name: 배송지 방 이름
            
        Returns:
            처리 결과
        """
        try:
            order_id = f"WEB_{customer_id}_{int(time.time())}"
            
            if self.integration_bridge and self.connection_status == "connected":
                # 실제 ROSA 시스템으로 주문 전송
                import json
                from std_msgs.msg import String
                
                order_data = {
                    'customer_id': customer_id,
                    'item_name': item_name,
                    'room_name': room_name,
                    'order_id': order_id,
                    'timestamp': time.time(),
                    'source': 'web_interface'
                }
                
                # ROS2 토픽으로 발송 - Publisher 사용
                order_msg = String()
                order_msg.data = json.dumps(order_data)
                
                # customer_order 토픽으로 발행
                if hasattr(self.integration_bridge, 'customer_order_publisher'):
                    self.integration_bridge.customer_order_publisher.publish(order_msg)
                else:
                    # 임시로 직접 처리 (기존 방식)
                    self.integration_bridge.customer_order_subscription.callback(order_msg)
                
                success_message = f'{item_name} 주문이 ROSA 시스템에 전달되었습니다.'
                
            else:
                # Mock 모드 또는 연결 실패
                success_message = f'{item_name} 주문이 접수되었습니다. (테스트 모드)'
                print(f"🧪 Mock 주문: {customer_id} → {item_name} ({room_name})")
            
            # 통계 업데이트
            self.stats['orders_processed'] += 1
            self.stats['last_activity'] = datetime.now()
            
            return {
                'success': True,
                'message': success_message,
                'order_id': order_id,
                'estimated_delivery': '약 5-10분 소요됩니다.'
            }
            
        except Exception as e:
            print(f"❌ 주문 처리 실패: {e}")
            
            return {
                'success': False,
                'message': '주문 처리 중 오류가 발생했습니다. 잠시 후 다시 시도해주세요.',
                'error': str(e)
            }
    
    def send_confirmation_response(self, order_id: str, customer_id: str, response: str) -> bool:
        """
        수령확인 응답을 ROSA 시스템으로 전송
        
        Args:
            order_id: 주문 ID
            customer_id: 고객 ID (웹 시스템용)
            response: 응답 (YES/NO)
            
        Returns:
            전송 성공 여부
        """
        try:
            if self.integration_bridge and self.connection_status == "connected":
                # 모든 웹 주문은 ROSA에서 user123으로 처리되므로 고정값 사용
                # 실제 고객 구분은 배송 목적지(방)로 이미 처리됨
                rosa_user_id = "user123"
                
                print(f"🔄 확인 응답 전송: {customer_id} ({order_id}) → ROSA user_id: {rosa_user_id}")
                
                # GUI Example과 동일한 형식으로 직접 전송
                # 형식: "업무ID|사용자ID|YES/NO"
                from std_msgs.msg import String
                
                confirmation_msg = String()
                confirmation_msg.data = f"{order_id}|{rosa_user_id}|{response}"
                
                # /rosa/delivery_confirmation_response 토픽으로 직접 발행 (GUI Example과 동일)
                self.integration_bridge.confirmation_publisher.publish(confirmation_msg)
                
                print(f"📨 ROSA 확인 응답 전송: {confirmation_msg.data}")
                
                # 사용된 매핑 정리 (불필요하지만 정리)
                if order_id in self.integration_bridge.order_user_mapping:
                    del self.integration_bridge.order_user_mapping[order_id]
                
            else:
                # Mock 모드
                response_text = "수령 완료" if response == "YES" else "수령 거부"
                print(f"🧪 Mock 응답: {customer_id} → {response_text}")
            
            # 통계 업데이트
            self.stats['confirmations_sent'] += 1
            self.stats['last_activity'] = datetime.now()
            
            return True
            
        except Exception as e:
            print(f"❌ 수령확인 응답 전송 실패: {e}")
            return False
    
    def get_bridge_stats(self) -> Dict[str, Any]:
        """
        브리지 통계 정보 반환
        
        Returns:
            통계 딕셔너리
        """
        uptime = datetime.now() - self.stats['start_time']
        
        return {
            'connection_status': self.connection_status,
            'ros_integration': self.integration_bridge is not None,
            'uptime': str(uptime).split('.')[0],
            'orders_processed': self.stats['orders_processed'],
            'confirmations_sent': self.stats['confirmations_sent'],
            'notifications_delivered': self.stats['notifications_delivered'],
            'last_activity': self.stats['last_activity'].strftime('%H:%M:%S'),
            'mode': 'ROS2_Integrated' if self.connection_status == "connected" else 'Mock_Mode'
        }
    
    def shutdown(self):
        """브리지 정상 종료"""
        print("🔄 웹-ROSA 브리지 종료 중...")
        try:
            if self.integration_bridge:
                self.integration_bridge.destroy_node()
                
            # 마지막 상태 전송
            final_stats = self.get_bridge_stats()
            self.socketio.emit('bridge_shutdown', final_stats)
            
            print("✅ 브리지 정상 종료 완료")
        except Exception as e:
            print(f"❌ 브리지 종료 중 오류: {e}")

def create_ros_bridge(socketio_instance):
    """
    웹-ROSA 브리지 생성 및 시작
    
    Args:
        socketio_instance: Flask-SocketIO 인스턴스
        
    Returns:
        WebROSABridge 인스턴스
    """
    try:
        bridge = WebROSABridge(socketio_instance)
        print("✅ 웹-ROSA 브리지 초기화 완료")
        return bridge
        
    except Exception as e:
        print(f"❌ 웹-ROSA 브리지 초기화 실패: {e}")
        # 브리지 없이도 웹서버는 동작할 수 있도록 None 반환
        return None

if __name__ == "__main__":
    # 단독 테스트
    print("🧪 웹-ROSA 브리지 단독 테스트")
    
    # Mock SocketIO for testing
    class MockSocketIO:
        def emit(self, event, data, room=None):
            print(f"📡 WebSocket 이벤트: {event}, 데이터: {data}, 룸: {room}")
    
    mock_socketio = MockSocketIO()
    bridge = create_ros_bridge(mock_socketio)
    
    if bridge:
        # 테스트 주문
        result = bridge.place_order("customer1", "도시락", "왼쪽방")
        print(f"주문 결과: {result}")
        
        # 테스트 응답
        success = bridge.send_confirmation_response("test_order", "customer1", "YES")
        print(f"응답 결과: {success}")
        
        # 통계 조회
        stats = bridge.get_bridge_stats()
        print(f"브리지 통계: {stats}")
        
        time.sleep(2)
        bridge.shutdown()
    else:
        print("❌ 브리지 초기화 실패")