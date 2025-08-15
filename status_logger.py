# status_logger.py (최종 수정)
#!/usr/bin/env python3

import rclpy
from rclpy.node import Node
from std_msgs.msg import String
from datetime import datetime
import os

class StatusLoggerNode(Node):
    """'/rosa/status_log' 토픽을 구독하여 이벤트 로그를 한 줄로 출력합니다."""
    def __init__(self):
        super().__init__('rosa_status_logger')
        self.subscription = self.create_subscription(
            String,
            '/rosa/status_log',
            self.log_callback,
            10)
        
        # 로그 파일 설정
        log_dir = "/home/sang/sibal/src/0815gogogo/logs"
        os.makedirs(log_dir, exist_ok=True)
        
        today = datetime.now().strftime("%Y%m%d")
        self.log_file_path = f"{log_dir}/rosa_log_{today}.txt"
        
        print("="*60)
        print("🤖 ROSA 실시간 이벤트 로그 모니터 시작")
        print(f"📁 로그 파일: {self.log_file_path}")
        print("="*60)

    def log_callback(self, msg: String):
        """로그 메시지를 수신하여 한 줄 형식으로 출력합니다."""
        try:
            robot_name, status, reason = msg.data.split('|', 2)
            timestamp = datetime.now().strftime("%Y-%m-%d %H:%M:%S")
            microseconds = datetime.now().strftime("%f")[:3]  # 밀리초 추가

            # 로그 메시지 생성
            log_message = f"✅ [{timestamp}.{microseconds}] {robot_name} | {status} | {reason}"
            
            # 콘솔 출력
            print(log_message)
            
            # 파일 저장
            try:
                with open(self.log_file_path, 'a', encoding='utf-8') as f:
                    f.write(log_message + '\n')
                    f.flush()  # 즉시 파일에 쓰기
            except Exception as file_error:
                print(f"❌ 로그 파일 저장 실패: {file_error}")

        except ValueError:
            self.get_logger().warn(f"잘못된 형식의 로그 메시지 수신: {msg.data}")

def main(args=None):
    rclpy.init(args=args)
    logger_node = StatusLoggerNode()
    rclpy.spin(logger_node)
    logger_node.destroy_node()
    rclpy.shutdown()

if __name__ == '__main__':
    main()