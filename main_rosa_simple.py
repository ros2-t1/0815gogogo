#!/usr/bin/env python3
# main_rosa_simple.py - 순수 ROSA 시스템 (웹 통합 없음)

"""
순수 ROSA 시스템 - 웹 브리지 없이 터미널/GUI만 지원
- 터미널 명령어 입력
- 관리자 GUI 연동
- 안정적인 단일 노드 실행
"""

import rclpy
import threading
from std_msgs.msg import String

from task_manager import TaskManager
from command_parser import CommandParser

class SimpleROSASystem:
    """순수 ROSA 시스템"""
    
    def __init__(self, simulation_mode=False):
        self.sim_mode = simulation_mode
        self.task_manager = None
        self.command_parser = None
        
        # 구독자들
        self.gui_command_subscription = None
        
    def setup_system(self):
        """시스템 설정"""
        # TaskManager와 CommandParser 생성
        self.task_manager = TaskManager(simulation_mode=self.sim_mode)
        self.command_parser = CommandParser(self.task_manager)
        
        # GUI 명령어 구독
        self.gui_command_subscription = self.task_manager.create_subscription(
            String, '/rosa/gui_command', self.gui_command_callback, 10
        )
        
        print("✅ GUI 명령어 수신 준비 완료")
        
    def gui_command_callback(self, msg: String):
        """GUI 명령어 처리"""
        command = msg.data.strip()
        if command:
            print(f"🎮 [GUI 명령어] {command}")
            try:
                self.command_parser.parse_command(command)
            except Exception as e:
                print(f"❌ 명령어 처리 오류: {e}")
    
    def get_user_input_from_terminal(self):
        """터미널에서 사용자 입력 받기"""
        print("\n💡 명령어 입력 방법:")
        print("   - 이 터미널 창에서 직접 입력")
        print("   - 관리자 GUI에서 입력 (python3 admin_gui_0815.py)")
        print("   - 두 방법 모두 동일하게 작동합니다\n")
        
        while True:
            try:
                command = input("명령어 입력 > ").strip()
                if command:
                    print(f"💻 [터미널 명령어] {command}")
                    self.command_parser.parse_command(command)
            except (KeyboardInterrupt, EOFError):
                print("\n🛑 터미널 입력 종료")
                break
            except UnicodeDecodeError:
                print("❌ 입력 오류가 발생했습니다. 다시 입력해주세요.")
                continue
            except Exception as e:
                print(f"❌ 명령어 처리 중 오류가 발생했습니다: {e}")
                continue

def main():
    """순수 ROSA 시스템의 메인 실행 함수"""

    print("🤖 ROSA 시스템 - 순수 버전")
    print("=" * 50)

    # 시작 모드 선택
    sim_mode = False
    while True:
        mode = input("실행 모드를 선택하세요 (1: 실제 로봇, 2: 시뮬레이션): ")
        if mode == '1':
            sim_mode = False
            print("\n[실제 로봇 모드]로 시작합니다.")
            break
        elif mode == '2':
            sim_mode = True
            print("\n[시뮬레이션 모드]로 시작합니다.")
            break
        else:
            print("잘못된 입력입니다. 1 또는 2를 입력해주세요.")

    # ROS 2 시스템 초기화
    rclpy.init()

    try:
        # ROSA 시스템 생성 및 설정
        rosa_system = SimpleROSASystem(simulation_mode=sim_mode)
        rosa_system.setup_system()

        print(f"\n✅ ROSA 시스템 초기화 완료!")
        print(f"📡 GUI 명령어 토픽: /rosa/gui_command")
        print(f"🎯 관리자 GUI: python3 admin_gui_0815.py")
        print(f"🌐 웹 시스템: 별도 터미널에서 실행")
        
        # 사용자 입력을 별도 스레드에서 처리
        input_thread = threading.Thread(
            target=rosa_system.get_user_input_from_terminal, 
            daemon=True
        )
        input_thread.start()

        # 메인 스레드에서 ROS2 스핀
        rclpy.spin(rosa_system.task_manager)

    except KeyboardInterrupt:
        print("\n🛑 시스템 종료 신호 받음")
    except Exception as e:
        print(f"❌ 시스템 실행 중 오류: {e}")
    finally:
        try:
            print("\n🔄 시스템 정리 중...")
            
            # ROS2 정리
            if rclpy.ok():
                rclpy.shutdown()
            
            print("✅ ROSA 시스템 정상 종료")
            
        except Exception as cleanup_error:
            print(f"❌ 정리 중 오류: {cleanup_error}")

if __name__ == '__main__':
    main()