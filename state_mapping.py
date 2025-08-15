#!/usr/bin/env python3
"""
ROSA 시스템 상태 매핑 모듈
GUI 표시용 상태와 내부 로봇 상태 간의 매핑을 관리
"""

from task_manager import RobotState

class StateMapping:
    """GUI 표시용 상태 매핑"""
    
    # 내부 상태 → GUI 표시 상태 매핑
    ROBOT_STATE_TO_GUI = {
        # [충전중]
        RobotState.CHARGING: "충전중",
        
        # [수면중] 
        RobotState.SLEEPING: "수면중",
        
        # [이동중] - 여러 내부 상태를 하나로 통합
        RobotState.MOVING_TO_PICKUP_WAIT: "이동중",
        RobotState.MOVING_TO_PICKUP: "이동중", 
        RobotState.DELIVERING: "이동중",
        
        # [주차중] - 여러 내부 상태를 하나로 통합
        RobotState.PARKING_AT_PICKUP: "주차중",
        RobotState.PARKING_AT_DEST: "주차중",
        
        # [픽업중]
        RobotState.PICKING_UP: "픽업중",
        
        # [배달중] - 실제로는 이동중이지만 배달 단계에서는 배달중으로 표시
        # 이 부분은 컨텍스트에 따라 처리
        
        # [확인중]
        RobotState.AWAITING_CONFIRMATION: "확인중",
        
        # [복귀중]
        RobotState.RETURNING: "복귀중",
        
        # [대기중]
        RobotState.WAITING: "대기중",
        RobotState.IDLE: "대기중",
        RobotState.WAITING_AT_PICKUP_QUEUE: "대기중",
        RobotState.AWAITING_PICKUP_RESERVATION: "대기중",
        RobotState.AWAITING_DEST_RESERVATION: "대기중",
    }
    
    # 장소 상태 매핑
    LOCATION_STATE_TO_GUI = {
        'available': "비어있음",
        'reserved': "예약중", 
        'busy': "작업중"
    }
    
    # 작업 상태 매핑 (task_queue.py의 TaskStatus와 매핑)
    TASK_STATE_TO_GUI = {
        'REGISTERED': "등록",
        'ASSIGNED': "할당완료",
        'IN_PROGRESS': "작업중",
        'COMPLETED': "작업완료"
    }
    
    @classmethod
    def get_robot_gui_state(cls, robot_state: RobotState, context: str = None) -> str:
        """
        로봇 상태를 GUI 표시용 상태로 변환
        
        Args:
            robot_state: 내부 로봇 상태
            context: 컨텍스트 정보 ("delivery" 등)
        
        Returns:
            GUI 표시용 상태 문자열
        """
        # 특별한 경우: 배달 중 이동은 "배달중"으로 표시
        if robot_state == RobotState.DELIVERING and context == "delivery":
            return "배달중"
        
        # 일반적인 매핑
        return cls.ROBOT_STATE_TO_GUI.get(robot_state, "알 수 없음")
    
    @classmethod 
    def get_location_gui_state(cls, location_state: str) -> str:
        """장소 상태를 GUI 표시용 상태로 변환"""
        return cls.LOCATION_STATE_TO_GUI.get(location_state, "알 수 없음")
    
    @classmethod
    def get_task_gui_state(cls, task_state: str) -> str:
        """작업 상태를 GUI 표시용 상태로 변환"""
        return cls.TASK_STATE_TO_GUI.get(task_state, "알 수 없음")