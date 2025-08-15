#!/usr/bin/env python3
# web_integration.py - 웹 시스템과 ROSA 시스템 통합 브리지

"""
웹 고객 인터페이스와 기존 ROSA 시스템 간의 통합 브리지
- 웹 주문을 ROSA TaskQueue로 변환
- 배송 확인 알림을 웹소켓으로 전달
- 기존 시스템 변경 최소화
"""

import rclpy
from rclpy.node import Node
from std_msgs.msg import String
import json
import time
from datetime import datetime
from typing import Optional, Dict, Any

class WebROSABridge(Node):
    """웹 시스템과 ROSA 시스템 간의 브리지"""
    
    def __init__(self, socketio=None):
        super().__init__('web_rosa_bridge')
        self.socketio = socketio
        
        # 웹 → ROSA: 고객 주문 구독
        self.customer_order_subscription = self.create_subscription(
            String, '/rosa/customer_order', self.handle_customer_order, 10
        )
        
        # 웹 → ROSA: 수령확인 응답 구독  
        self.confirmation_response_subscription = self.create_subscription(
            String, '/rosa/confirmation_response', self.handle_confirmation_response, 10
        )
        
        # ROSA → 웹: 배송 완료 알림 구독
        self.delivery_notification_subscription = self.create_subscription(
            String, '/rosa/delivery_confirmation_request', self.handle_delivery_notification, 10
        )
        
        # ROSA로 GUI 명령어 발송
        self.gui_command_publisher = self.create_publisher(String, '/rosa/gui_command', 10)
        
        # ROSA로 확인 응답 발송 (GUI Example과 동일한 토픽 사용)
        self.confirmation_publisher = self.create_publisher(String, '/rosa/delivery_confirmation_response', 10)
        
        # 웹에서 온 수령확인 응답을 ROSA 내부 시스템으로 전달하는 Publisher
        self.web_confirmation_publisher = self.create_publisher(String, '/rosa/confirmation_response', 10)
        
        # 웹 주문을 customer_order 토픽으로 발행하기 위한 Publisher 추가
        self.customer_order_publisher = self.create_publisher(String, '/rosa/customer_order', 10)
        
        # 배달 목적지를 기반으로 고객 매핑 (고객 구분은 방으로)
        self.room_to_customer = {
            "왼쪽방": "soonja",
            "오른쪽방": "bokja"
        }
        
        # 통계 및 상태 관리
        self.bridge_stats = {
            'start_time': datetime.now(),
            'orders_processed': 0,
            'confirmations_sent': 0,
            'notifications_delivered': 0,
            'connected_clients': 0
        }
        
        # ROSA user_id 매핑 저장 (order_id별로)
        self.order_user_mapping = {}
        
        self.get_logger().info("🌉 웹-ROSA 브리지 초기화 완료")
        
        # 디버깅: 구독 확인용 타이머
        self.create_timer(10.0, self.debug_subscription_status)
        
    def handle_customer_order(self, msg: String):
        """웹에서 온 고객 주문을 ROSA 시스템으로 전달"""
        try:
            # 주문 데이터 파싱
            order_data = json.loads(msg.data)
            customer_id = order_data.get('customer_id')
            item_name = order_data.get('item_name') 
            room_name = order_data.get('room_name')
            order_id = order_data.get('order_id')
            
            if not all([customer_id, item_name, room_name]):
                self.get_logger().error(f"❌ 주문 데이터 불완전: {order_data}")
                return
            
            # 모든 웹 주문은 ROSA에서 user123으로 통일 처리
            # 고객 구분은 배송 목적지(방)로 구분됨
                
            # ROSA 명령어 형식으로 변환 (기존 CommandParser와 호환)
            rosa_command = f"{item_name} {room_name}"
            
            # GUI 명령어로 발송
            gui_msg = String()
            gui_msg.data = rosa_command
            self.gui_command_publisher.publish(gui_msg)
            
            # 통계 업데이트
            self.bridge_stats['orders_processed'] += 1
            
            self.get_logger().info(f"📦 웹 주문 → ROSA: {customer_id} | {rosa_command} | Order ID: {order_id}")
            
        except Exception as e:
            self.get_logger().error(f"❌ 주문 처리 오류: {e}")
            
    def handle_confirmation_response(self, msg: String):
        """웹에서 온 수령확인 응답을 ROSA 시스템으로 전달"""
        try:
            # 응답 데이터 파싱
            response_data = json.loads(msg.data)
            order_id = response_data.get('order_id')
            customer_id = response_data.get('customer_id')
            response = response_data.get('response')  # 'YES' or 'NO'
            
            if not all([order_id, customer_id, response]):
                self.get_logger().error(f"❌ 응답 데이터 불완전: {response_data}")
                return
                
            # ROSA 확인 시스템으로 전달 (GUI Example과 동일한 형식)
            # 형식: "업무ID|사용자ID|YES/NO"
            confirmation_msg = String()
            confirmation_msg.data = f"{order_id}|{customer_id}|{response}"
            self.confirmation_publisher.publish(confirmation_msg)
            
            # 통계 업데이트
            self.bridge_stats['confirmations_sent'] += 1
            
            response_text = "수령 완료" if response == "YES" else "수령 거부"
            self.get_logger().info(f"✅ 웹 응답 → ROSA: {customer_id} | {response_text} | Order ID: {order_id}")
            
        except Exception as e:
            self.get_logger().error(f"❌ 응답 처리 오류: {e}")
            
    def handle_delivery_notification(self, msg: String):
        """ROSA에서 온 배송 완료 알림을 웹 클라이언트로 전달"""
        try:
            self.get_logger().info(f"🔔 Web Integration 알림 수신: {msg.data}")
            
            # 파이프 구분자 형식으로 알림 데이터 파싱
            # 형식: "업무ID|사용자ID|로봇명|목적지|물품명|주문시간|배달완료시간"
            parts = msg.data.split('|')
            if len(parts) < 7:
                self.get_logger().error(f"❌ 알림 데이터 형식 오류: {msg.data} (부분 수: {len(parts)})")
                return
            
            order_id, user_id, robot_name, destination, item, order_time, delivery_time = parts[:7]
            
            # 배달 목적지를 기반으로 고객 매핑 (사용자-방 고정 매핑)
            target_customer = self.room_to_customer.get(destination)
            if not target_customer:
                self.get_logger().warning(f"⚠️ 알 수 없는 목적지: {destination} - 알림 전송 생략")
                return
            
            # order_id 저장 (확인 응답 검증용)
            self.order_user_mapping[order_id] = user_id  # 실제로는 모두 user123이지만 일관성 유지
            
            # JSON 형태로 변환하여 웹 클라이언트에 전송
            notification_data = {
                'order_id': order_id,
                'customer_id': target_customer,  # 목적지 기반으로 고객 결정
                'user_id': user_id,  # 원본 ROSA user_id 보존
                'robot_name': robot_name,
                'destination': destination,
                'item': item,
                'order_time': float(order_time) if order_time.replace('.', '').isdigit() else 0,
                'delivery_time': float(delivery_time) if delivery_time.replace('.', '').isdigit() else 0,
                'message': f'{item} 배송이 완료되었습니다.',
                'timestamp': datetime.now().isoformat()
            }
            
            # WebSocket을 통해 알림 전송 (전체 브로드캐스트로 변경)
            if self.socketio:
                self.socketio.emit('delivery_notification', notification_data)
                
                # 통계 업데이트
                self.bridge_stats['notifications_delivered'] += 1
                
                self.get_logger().info(f"🔔 ROSA → 웹: {destination} 배송완료 → {target_customer}에게 알림 전송")
            else:
                self.get_logger().warning("⚠️ WebSocket 연결 없음 - 알림 전송 실패")
                
        except Exception as e:
            self.get_logger().error(f"❌ 알림 처리 오류: {e}")
            self.get_logger().error(f"❌ 원본 메시지: {msg.data}")
            
    def get_bridge_stats(self) -> Dict[str, Any]:
        """브리지 통계 반환"""
        uptime = datetime.now() - self.bridge_stats['start_time']
        return {
            'uptime': str(uptime).split('.')[0],
            'orders_processed': self.bridge_stats['orders_processed'],
            'confirmations_sent': self.bridge_stats['confirmations_sent'], 
            'notifications_delivered': self.bridge_stats['notifications_delivered'],
            'ros_connection': self.get_node_name() is not None
        }
        
    def update_connected_clients(self, count: int):
        """연결된 클라이언트 수 업데이트"""
        self.bridge_stats['connected_clients'] = count
    
    def debug_subscription_status(self):
        """구독 상태 디버깅용 타이머 콜백"""
        self.get_logger().info(f"🔍 Web Integration 상태 체크: 노드명={self.get_name()}, 클라이언트 수={self.bridge_stats['connected_clients']}")

def create_web_integration_bridge(socketio=None) -> Optional[WebROSABridge]:
    """웹 통합 브리지 생성 (ROS2 환경에서만)"""
    try:
        # ROS2가 초기화되어 있는지 확인
        if not rclpy.ok():
            rclpy.init()
            
        bridge = WebROSABridge(socketio)
        return bridge
        
    except Exception as e:
        print(f"❌ 웹 통합 브리지 생성 실패: {e}")
        print("⚠️ ROS2 환경이 아니거나 rclpy 초기화 실패")
        return None

def main():
    """독립 실행 테스트"""
    print("🌉 웹-ROSA 브리지 독립 실행")
    
    rclpy.init()
    try:
        bridge = WebROSABridge()
        rclpy.spin(bridge)
    except KeyboardInterrupt:
        print("\n🛑 브리지 종료")
    finally:
        if rclpy.ok():
            rclpy.shutdown()

if __name__ == '__main__':
    main()