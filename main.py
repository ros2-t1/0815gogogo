# main.py

import rclpy
import threading
import signal
import sys
import os

# rosa_interfaces 경로 추가
sys.path.insert(0, '/home/addinedu/jeong/src')

from task_manager import TaskManager
from command_parser import CommandParser

# 이 함수는 rclpy가 종료될 때 호출되도록 수정합니다.
def signal_handler(signum, frame):
    """시그널 핸들러 - 안전한 종료를 위해 rclpy에 신호 전달"""
    print("\n\n🛑 종료 신호(Ctrl+C) 수신! 시스템을 안전하게 종료합니다...")
    # rclpy.ok()를 체크하여 이미 종료 중인 경우 중복 호출 방지
    if rclpy.ok():
        rclpy.try_shutdown()

def main():
    """ROSA 시스템의 메인 실행 함수 (시작 순서 오류 수정된 최종 버전)"""
    
    # 1. ROS 2 초기화 전에, 먼저 사용자로부터 실행 모드를 입력받습니다.
    #    이렇게 하면 input() 대기 중 ROS 시스템이 불안정해지는 것을 막을 수 있습니다.
    sim_mode = False
    try:
        while True:
            mode = input("실행 모드를 선택하세요 (1: 실제 로봇, 2: 시뮬레이션): ")
            if mode == '1':
                sim_mode = False
                print("\n[실제 로봇 모드]로 시작합니다.\n")
                break
            elif mode == '2':
                sim_mode = True
                print("\n[시뮬레이션 모드]로 시작합니다.\n")
                break
            else:
                print("잘못된 입력입니다. 1 또는 2를 입력해주세요.")
    except KeyboardInterrupt:
        print("\n프로그램 시작 전 종료되었습니다.")
        return # 프로그램 즉시 종료

    # 2. 모드 선택이 끝난 후, ROS 2 시스템을 초기화합니다.
    rclpy.init()

    # 3. 시그널 핸들러를 등록합니다.
    signal.signal(signal.SIGINT, signal_handler)
    signal.signal(signal.SIGTERM, signal_handler)

    # 4. TaskManager와 CommandParser를 생성합니다.
    task_manager = TaskManager(simulation_mode=sim_mode)
    command_parser = CommandParser(task_manager)
    
    # 5. 사용자 입력을 위한 별도 스레드를 실행합니다.
    def get_user_input():
        while rclpy.ok():
            try:
                command = input("명령어 입력 > ").strip()
                if command:
                    cleaned_command = "".join(dict.fromkeys(command))
                    if cleaned_command != command:
                        print(f"🔧 입력 정리: '{command}' → '{cleaned_command}'")
                    command_parser.parse_command(cleaned_command)
            except (EOFError, KeyboardInterrupt):
                if rclpy.ok(): rclpy.try_shutdown()
                break
            except Exception as e:
                if rclpy.ok(): print(f"❌ 명령어 처리 중 오류: {e}")
    
    input_thread = threading.Thread(target=get_user_input, daemon=True)
    input_thread.start()

    # 6. ROS 2 노드를 실행하고, 종료 시 안전하게 정리합니다.
    try:
        rclpy.spin(task_manager)
    except Exception as e:
        task_manager.get_logger().error(f"rclpy.spin 중 에러 발생: {e}")
    finally:
        task_manager.get_logger().info("시스템 종료 절차를 시작합니다...")
        task_manager.destroy_node()
        if rclpy.ok():
            rclpy.shutdown()
        task_manager.get_logger().info("모든 시스템이 안전하게 종료되었습니다.")

if __name__ == '__main__':
    main()