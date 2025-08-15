#!/usr/bin/env python3
# customer_session.py - 요양원 고객 세션 관리

"""
요양원 환경에 최적화된 고객 세션 관리 시스템
- 간단하고 안전한 로그인
- 고객-방 고정 할당
- 세션 상태 추적
"""

import time
from datetime import datetime, timedelta
from typing import Dict, Optional, Tuple

class CustomerSession:
    """요양원 고객 로그인 및 세션 관리"""
    
    def __init__(self):
        # 고객 계정 정보 (ID, 비밀번호, 방, 이름)
        self.customer_accounts = {
            "soonja": {
                "password": "1234",
                "room": "왼쪽방", 
                "display_name": "김순자",
                "room_number": "101호"
            },
            "bokja": {
                "password": "1234",
                "room": "오른쪽방",
                "display_name": "김복자", 
                "room_number": "102호"
            }
        }
        
        # 활성 세션 추적
        self.active_sessions = {}
        
        # 세션 만료 시간 (4시간)
        self.session_timeout = timedelta(hours=4)
        
        print("✅ 요양원 고객 세션 관리 시스템 초기화 완료")
    
    def get_customer_options(self) -> list:
        """로그인 페이지용 고객 선택 옵션 반환"""
        options = []
        for customer_id, info in self.customer_accounts.items():
            options.append({
                'value': customer_id,
                'display': f"{info['display_name']} ({info['room_number']})",
                'room': info['room']
            })
        return options
    
    def login(self, customer_id: str, password: str, session_id: str = None) -> Optional[Dict]:
        """
        고객 로그인 처리 (ID + 비밀번호 인증)
        
        Args:
            customer_id: 고객 ID 
            password: 비밀번호
            session_id: 세션 ID (옵션)
            
        Returns:
            로그인 성공시 고객 정보, 실패시 None
        """
        # 계정 존재 확인
        if customer_id not in self.customer_accounts:
            print(f"❌ 유효하지 않은 고객 ID: {customer_id}")
            return None
        
        # 비밀번호 확인
        if self.customer_accounts[customer_id]['password'] != password:
            print(f"❌ 비밀번호 불일치: {customer_id}")
            return None
        
        account_info = self.customer_accounts[customer_id]
        # 세션 정보 생성
        session_info = {
            'customer_id': customer_id,
            'assigned_room': account_info['room'],
            'display_name': account_info['display_name'],
            'room_number': account_info['room_number'],
            'login_time': datetime.now(),
            'last_activity': datetime.now(),
            'session_id': session_id or f"session_{customer_id}_{int(time.time())}"
        }
        
        # 기존 세션이 있으면 갱신, 없으면 새로 생성
        self.active_sessions[customer_id] = session_info
        
        print(f"✅ {session_info['display_name']} 로그인 성공 → {session_info['assigned_room']}")
        return session_info
    
    def logout(self, customer_id: str) -> bool:
        """
        고객 로그아웃 처리
        
        Args:
            customer_id: 고객 ID
            
        Returns:
            로그아웃 성공 여부
        """
        if customer_id in self.active_sessions:
            session_info = self.active_sessions[customer_id]
            display_name = session_info.get('display_name', customer_id)
            
            del self.active_sessions[customer_id]
            
            print(f"✅ {display_name} 로그아웃 완료")
            return True
        
        print(f"⚠️ 활성 세션이 없는 고객: {customer_id}")
        return False
    
    def get_session(self, customer_id: str) -> Optional[Dict]:
        """
        고객 세션 정보 조회
        
        Args:
            customer_id: 고객 ID
            
        Returns:
            세션 정보 또는 None
        """
        session_info = self.active_sessions.get(customer_id)
        
        if not session_info:
            return None
        
        # 세션 만료 확인
        if self._is_session_expired(session_info):
            print(f"⏰ {session_info['display_name']} 세션 만료")
            del self.active_sessions[customer_id]
            return None
        
        # 마지막 활동 시간 갱신
        session_info['last_activity'] = datetime.now()
        return session_info
    
    def update_activity(self, customer_id: str) -> bool:
        """
        고객 활동 시간 갱신
        
        Args:
            customer_id: 고객 ID
            
        Returns:
            갱신 성공 여부
        """
        if customer_id in self.active_sessions:
            self.active_sessions[customer_id]['last_activity'] = datetime.now()
            return True
        return False
    
    def get_assigned_room(self, customer_id: str) -> Optional[str]:
        """
        고객의 할당된 방 조회
        
        Args:
            customer_id: 고객 ID
            
        Returns:
            방 이름 또는 None
        """
        return self.customer_accounts.get(customer_id, {}).get('room')
    
    def get_room_customer(self, room_name: str) -> Optional[str]:
        """
        방에 할당된 고객 조회
        
        Args:
            room_name: 방 이름
            
        Returns:
            고객 ID 또는 None
        """
        for customer_id, info in self.customer_accounts.items():
            if info['room'] == room_name:
                return customer_id
        return None
    
    def get_active_sessions(self) -> Dict:
        """
        모든 활성 세션 조회 (관리자용)
        
        Returns:
            활성 세션 정보 딕셔너리
        """
        # 만료된 세션 정리
        self._cleanup_expired_sessions()
        
        return {
            customer_id: {
                'display_name': session['display_name'],
                'assigned_room': session['assigned_room'],
                'login_time': session['login_time'].strftime('%H:%M'),
                'last_activity': session['last_activity'].strftime('%H:%M')
            }
            for customer_id, session in self.active_sessions.items()
        }
    
    def _is_session_expired(self, session_info: Dict) -> bool:
        """
        세션 만료 여부 확인
        
        Args:
            session_info: 세션 정보
            
        Returns:
            만료 여부
        """
        last_activity = session_info.get('last_activity', datetime.now())
        return datetime.now() - last_activity > self.session_timeout
    
    def _cleanup_expired_sessions(self) -> int:
        """
        만료된 세션 정리
        
        Returns:
            정리된 세션 수
        """
        expired_sessions = []
        
        for customer_id, session_info in self.active_sessions.items():
            if self._is_session_expired(session_info):
                expired_sessions.append(customer_id)
        
        for customer_id in expired_sessions:
            display_name = self.active_sessions[customer_id].get('display_name', customer_id)
            print(f"🧹 만료된 세션 정리: {display_name}")
            del self.active_sessions[customer_id]
        
        return len(expired_sessions)
    
    def get_customer_stats(self) -> Dict:
        """
        고객 사용 통계 (관리자용)
        
        Returns:
            통계 정보
        """
        total_customers = len(self.customer_accounts)
        active_customers = len(self.active_sessions)
        
        return {
            'total_customers': total_customers,
            'active_customers': active_customers,
            'rooms': [info['room'] for info in self.customer_accounts.values()],
            'uptime': 'System Active'
        }

# 전역 세션 관리자 인스턴스
customer_session_manager = CustomerSession()

if __name__ == "__main__":
    # 테스트 코드
    print("🧪 요양원 고객 세션 관리 테스트")
    
    # 로그인 테스트
    session1 = customer_session_manager.login("customer1")
    print(f"세션1: {session1}")
    
    session2 = customer_session_manager.login("customer2")
    print(f"세션2: {session2}")
    
    # 활성 세션 조회
    active = customer_session_manager.get_active_sessions()
    print(f"활성 세션: {active}")
    
    # 통계 조회
    stats = customer_session_manager.get_customer_stats()
    print(f"통계: {stats}")
    
    # 로그아웃 테스트
    customer_session_manager.logout("customer1")
    
    final_active = customer_session_manager.get_active_sessions()
    print(f"최종 활성 세션: {final_active}")