# main.py - GUI 명령어 통합 버전

import rclpy
import threading
from std_msgs.msg import String

from task_manager import TaskManager
from command_parser import CommandParser

class ROSASystemWithGUI:
    """GUI 명령어를 지원하는 ROSA 시스템"""
    
    def __init__(self, simulation_mode=False):
        self.sim_mode = simulation_mode
        self.task_manager = None
        self.command_parser = None
        self.gui_command_subscription = None
        
    def setup_system(self):
        """시스템 설정"""
        # TaskManager와 CommandParser 생성
        self.task_manager = TaskManager(simulation_mode=self.sim_mode)
        self.command_parser = CommandParser(self.task_manager)
        
        # 🎯 GUI 명령어 구독 추가
        self.gui_command_subscription = self.task_manager.create_subscription(
            String, '/rosa/gui_command', self.gui_command_callback, 10
        )
        print("✅ GUI 명령어 수신 준비 완료")
        
    def gui_command_callback(self, msg: String):
        """🎯 GUI에서 전송된 명령어 처리"""
        command = msg.data.strip()
        if command:
            print(f"🎮 [GUI 명령어] {command}")
            try:
                self.command_parser.parse_command(command)
            except Exception as e:
                print(f"❌ GUI 명령어 처리 오류: {e}")
        
    def get_user_input_from_terminal(self):
        """터미널에서 사용자 입력 받기 (기존 방식 유지)"""
        print("\n💡 명령어 입력 방법:")
        print("   - 이 터미널 창에서 직접 입력")
        print("   - 관리자 GUI에서 입력 (더 편리!)")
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
    """ROSA 시스템의 메인 실행 함수"""

    print("🤖 ROSA 시스템 - GUI 명령어 통합 버전")
    print("=" * 50)

    # 0. 시작 모드 선택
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

    # 1. ROS 2 시스템을 초기화합니다.
    rclpy.init()

    try:
        # 2. ROSA 시스템 생성 및 설정
        rosa_system = ROSASystemWithGUI(simulation_mode=sim_mode)
        rosa_system.setup_system()

        print(f"\n✅ ROSA 시스템 초기화 완료!")
        print(f"📡 GUI 명령어 토픽: /rosa/gui_command")
        print(f"🎯 관리자 GUI를 실행하면 더 편리하게 사용할 수 있습니다!")
        print("   -> python3 admin_gui_with_commands.py")
        
        # 3. 사용자 입력을 별도의 스레드에서 계속 받도록 처리합니다.
        input_thread = threading.Thread(
            target=rosa_system.get_user_input_from_terminal, 
            daemon=True
        )
        input_thread.start()

        # 4. ROS 2 노드를 실행합니다.
        print(f"\n🚀 ROSA 시스템 실행 중... (Ctrl+C로 종료)")
        print("-" * 50)
        
        rclpy.spin(rosa_system.task_manager)
        
    except KeyboardInterrupt:
        print("\n🛑 시스템 종료 요청")
    except Exception as e:
        print(f"\n❌ 시스템 오류: {e}")
    finally:
        # 5. 정리 작업
        if 'rosa_system' in locals() and rosa_system.task_manager:
            rosa_system.task_manager.destroy_node()
        rclpy.shutdown()
        print("✅ ROSA 시스템 정상 종료")

if __name__ == '__main__':
    main()