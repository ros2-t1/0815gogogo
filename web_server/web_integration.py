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
        
        # ROSA로 확인 응답 발송
        self.confirmation_publisher = self.create_publisher(String, '/rosa/gui_confirmation', 10)
        
        # 웹 주문을 customer_order 토픽으로 발행하기 위한 Publisher 추가
        self.customer_order_publisher = self.create_publisher(String, '/rosa/customer_order', 10)
        
        # 통계 및 상태 관리
        self.bridge_stats = {
            'start_time': datetime.now(),
            'orders_processed': 0,
            'confirmations_sent': 0,
            'notifications_delivered': 0,
            'connected_clients': 0
        }
        
        self.get_logger().info("🌉 웹-ROSA 브리지 초기화 완료")
        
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
                
            # ROSA 확인 시스템으로 전달
            confirmation_msg = String()
            confirmation_msg.data = json.dumps({
                'order_id': order_id,
                'customer_id': customer_id,
                'response': response,
                'timestamp': time.time(),
                'source': 'web_interface'
            })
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
            # 알림 데이터 파싱
            notification_data = json.loads(msg.data)
            target_customer = notification_data.get('customer_id')
            
            if not target_customer:
                self.get_logger().error(f"❌ 알림 데이터 불완전: {notification_data}")
                return
                
            # WebSocket을 통해 특정 고객에게만 알림 전송
            if self.socketio:
                self.socketio.emit('delivery_notification', notification_data, room=target_customer)
                
                # 통계 업데이트
                self.bridge_stats['notifications_delivered'] += 1
                
                self.get_logger().info(f"🔔 ROSA → 웹: {target_customer} | {notification_data.get('item', 'Unknown')} 배송완료")
            else:
                self.get_logger().warning("⚠️ WebSocket 연결 없음 - 알림 전송 실패")
                
        except Exception as e:
            self.get_logger().error(f"❌ 알림 처리 오류: {e}")
            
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