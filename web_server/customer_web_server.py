#!/usr/bin/env python3
# customer_web_server.py - 요양원 고객용 Flask 웹서버

"""
요양원 환경에 최적화된 모바일 웹 인터페이스
- 고령 친화적 UI/UX
- 간단하고 직관적인 조작
- 실시간 알림 시스템
- 케어 스태프용 관리 기능
"""

from flask import Flask, render_template, request, session, jsonify, redirect, url_for
from flask_socketio import SocketIO, emit, join_room, leave_room, disconnect
import os
import sys
import threading
import time
from datetime import datetime

# 현재 디렉토리를 Python 경로에 추가
current_dir = os.path.dirname(os.path.abspath(__file__))
sys.path.append(current_dir)

from customer_session import customer_session_manager
from ros_bridge import create_ros_bridge

# Flask 앱 설정
app = Flask(__name__)
app.secret_key = 'nursing_home_rosa_2024_secure_key'
app.config['SECRET_KEY'] = 'nursing_home_rosa_2024_secure_key'

# SocketIO 설정 (CORS 허용)
socketio = SocketIO(app, cors_allowed_origins="*", async_mode='threading')

# 전역 변수
ros_bridge = None
server_stats = {
    'start_time': datetime.now(),
    'total_connections': 0,
    'active_connections': 0,
    'total_orders': 0,
    'total_confirmations': 0
}

# ================== 웹 라우트 ==================

@app.route('/')
def home():
    """홈페이지 - 로그인 페이지로 리다이렉트"""
    return redirect(url_for('login_page'))

@app.route('/login')
def login_page():
    """로그인 페이지"""
    customer_options = customer_session_manager.get_customer_options()
    return render_template('login.html', customer_options=customer_options)

@app.route('/api/login', methods=['POST'])
def api_login():
    """로그인 API"""
    try:
        customer_id = request.json.get('customer_id') if request.is_json else request.form.get('customer_id')
        password = request.json.get('password') if request.is_json else request.form.get('password')
        
        if not customer_id:
            return jsonify({'success': False, 'error': '고객을 선택해주세요.'})
        
        if not password:
            return jsonify({'success': False, 'error': '비밀번호를 입력해주세요.'})
        
        # 세션 로그인 처리 (ID + 비밀번호 검증)
        session_info = customer_session_manager.login(customer_id, password)
        
        if session_info:
            # Flask 세션에 저장
            session['customer_id'] = customer_id
            session['assigned_room'] = session_info['assigned_room']
            session['display_name'] = session_info['display_name']
            session['login_time'] = datetime.now().isoformat()
            
            # 통계 업데이트
            server_stats['total_connections'] += 1
            
            return jsonify({
                'success': True,
                'customer_id': customer_id,
                'assigned_room': session_info['assigned_room'],
                'display_name': session_info['display_name'],
                'message': f"{session_info['display_name']} 환영합니다!"
            })
        else:
            return jsonify({'success': False, 'error': '아이디 또는 비밀번호가 올바르지 않습니다.'})
            
    except Exception as e:
        app.logger.error(f"❌ 로그인 오류: {e}")
        return jsonify({'success': False, 'error': '시스템 오류가 발생했습니다.'})

@app.route('/order')
def order_page():
    """주문 페이지"""
    if 'customer_id' not in session:
        return redirect(url_for('login_page'))
    
    # 세션 활성화 상태 확인
    session_info = customer_session_manager.get_session(session['customer_id'])
    if not session_info:
        session.clear()
        return redirect(url_for('login_page'))
    
    return render_template('order.html',
                         customer_id=session['customer_id'],
                         display_name=session['display_name'],
                         assigned_room=session['assigned_room'])

@app.route('/notification')
def notification_page():
    """수령확인 페이지"""
    if 'customer_id' not in session:
        return redirect(url_for('login_page'))
    
    # 세션 활성화 상태 확인
    session_info = customer_session_manager.get_session(session['customer_id'])
    if not session_info:
        session.clear()
        return redirect(url_for('login_page'))
    
    return render_template('notification.html',
                         customer_id=session['customer_id'],
                         display_name=session['display_name'],
                         assigned_room=session['assigned_room'])

@app.route('/api/place_order', methods=['POST'])
def api_place_order():
    """주문 접수 API"""
    try:
        if 'customer_id' not in session:
            return jsonify({'success': False, 'error': '로그인이 필요합니다.'})
        
        customer_id = session['customer_id']
        assigned_room = session['assigned_room']
        
        # 요청 데이터 디버깅
        print(f"🔍 주문 요청 디버깅:")
        print(f"   Content-Type: {request.content_type}")
        print(f"   Request JSON: {request.json}")
        print(f"   Request Data: {request.data}")
        print(f"   Request Form: {request.form}")
        
        item_name = request.json.get('item_name') if request.json else None
        
        print(f"   추출된 item_name: '{item_name}'")
        print(f"   customer_id: {customer_id}")
        print(f"   assigned_room: {assigned_room}")
        
        if not item_name:
            return jsonify({'success': False, 'error': '주문할 물품을 선택해주세요.'})
        
        # 세션 활성화 확인
        customer_session_manager.update_activity(customer_id)
        
        # ROS2 브리지를 통해 주문 전송
        if ros_bridge:
            result = ros_bridge.place_order(customer_id, item_name, assigned_room)
            
            # 주문 성공시 통계 업데이트
            if result['success']:
                server_stats['total_orders'] += 1
            
            return jsonify(result)
        else:
            return jsonify({
                'success': False,
                'error': '로봇 시스템과 연결되지 않았습니다. 잠시 후 다시 시도해주세요.'
            })
            
    except Exception as e:
        app.logger.error(f"❌ 주문 처리 오류: {e}")
        return jsonify({'success': False, 'error': '주문 처리 중 오류가 발생했습니다.'})

@app.route('/api/logout', methods=['POST'])
def api_logout():
    """로그아웃 API"""
    try:
        if 'customer_id' in session:
            customer_id = session['customer_id']
            customer_session_manager.logout(customer_id)
            
            # SocketIO 룸에서 나가기
            leave_room(customer_id)
        
        session.clear()
        return jsonify({'success': True, 'message': '로그아웃되었습니다.'})
        
    except Exception as e:
        app.logger.error(f"❌ 로그아웃 오류: {e}")
        return jsonify({'success': False, 'error': '로그아웃 처리 중 오류가 발생했습니다.'})

@app.route('/api/check_session')
def api_check_session():
    """세션 유효성 확인 API"""
    try:
        if 'customer_id' not in session:
            return jsonify({'valid': False})
        
        session_info = customer_session_manager.get_session(session['customer_id'])
        if session_info:
            return jsonify({'valid': True, 'session_info': session_info})
        else:
            session.clear()
            return jsonify({'valid': False})
            
    except Exception as e:
        app.logger.error(f"❌ 세션 확인 오류: {e}")
        return jsonify({'valid': False})

@app.route('/admin/test_notification/<customer_id>')
def admin_test_notification(customer_id):
    """관리자용 강제 알림 테스트"""
    try:
        test_notification = {
            'order_id': 'ADMIN_TEST',
            'customer_id': customer_id,
            'robot_name': 'DP_03',
            'destination': '왼쪽방' if customer_id == 'soonja' else '오른쪽방',
            'item': '관리자 테스트',
            'order_time': time.time() - 300,
            'delivery_time': time.time(),
            'message': '관리자 테스트 알림입니다.',
            'timestamp': datetime.now().isoformat()
        }
        
        socketio.emit('delivery_notification', test_notification, room=customer_id)
        app.logger.info(f"🧪 관리자 테스트 알림 전송: {customer_id}")
        
        return f"테스트 알림을 {customer_id}에게 전송했습니다."
        
    except Exception as e:
        app.logger.error(f"❌ 테스트 알림 오류: {e}")
        return f"오류: {e}", 500

@app.route('/admin/stats')
def admin_stats():
    """관리자용 통계 페이지"""
    try:
        # 현재 시스템 상태
        uptime = datetime.now() - server_stats['start_time']
        active_sessions = customer_session_manager.get_active_sessions()
        
        stats_data = {
            'server': {
                'uptime': str(uptime).split('.')[0],
                'total_connections': server_stats['total_connections'],
                'active_connections': len(active_sessions),
                'total_orders': server_stats['total_orders'],
                'total_confirmations': server_stats['total_confirmations']
            },
            'sessions': active_sessions,
            'customer_stats': customer_session_manager.get_customer_stats()
        }
        
        # ROS 브리지 통계 추가
        if ros_bridge:
            stats_data['ros_bridge'] = ros_bridge.get_bridge_stats()
        
        return render_template('admin_stats.html', stats=stats_data)
        
    except Exception as e:
        app.logger.error(f"❌ 관리자 통계 오류: {e}")
        return f"통계 조회 오류: {e}", 500

# ================== SocketIO 이벤트 ==================

@socketio.on('connect')
def handle_connect():
    """WebSocket 연결 처리 - 단순화된 버전"""
    try:
        app.logger.info(f"🔗 WebSocket 연결 시도")
        
        # 세션 확인 없이 무조건 연결 허용 (단순화)
        emit('connected', {'message': 'WebSocket 연결됨'})
        
        # 🧪 자동 테스트 알림 비활성화 (실제 운영용)
        # 테스트가 완료되었으므로 비활성화
        
        app.logger.info("✅ WebSocket 연결 완료 (단순화)")
        
    except Exception as e:
        app.logger.error(f"❌ WebSocket 연결 오류: {e}")

@socketio.on('disconnect')
def handle_disconnect():
    """WebSocket 연결 해제 처리"""
    try:
        if 'customer_id' in session:
            customer_id = session['customer_id']
            leave_room(customer_id)
            
            # 통계 업데이트
            server_stats['active_connections'] = max(0, server_stats['active_connections'] - 1)
            
            app.logger.info(f"🔌 WebSocket 연결 해제: {session.get('display_name', customer_id)}")
            
    except Exception as e:
        app.logger.error(f"❌ WebSocket 연결 해제 오류: {e}")

@socketio.on('confirmation_response')
def handle_confirmation_response(data):
    """수령확인 응답 처리"""
    try:
        if 'customer_id' not in session:
            emit('error', {'message': '로그인이 필요합니다.'})
            return
        
        customer_id = session['customer_id']
        order_id = data.get('order_id')
        response = data.get('response')  # 'YES' 또는 'NO'
        
        if not order_id or not response:
            emit('error', {'message': '잘못된 응답 데이터입니다.'})
            return
        
        # 세션 활성화 확인
        customer_session_manager.update_activity(customer_id)
        
        # ROS2 브리지를 통해 응답 전송
        if ros_bridge:
            success = ros_bridge.send_confirmation_response(order_id, customer_id, response)
            
            if success:
                # 통계 업데이트
                server_stats['total_confirmations'] += 1
                
                # 응답 확인 메시지
                response_text = "수령 완료" if response == "YES" else "수령 거부"
                emit('confirmation_sent', {
                    'message': f'{response_text} 처리되었습니다.',
                    'response': response,
                    'timestamp': datetime.now().isoformat()
                })
                
                app.logger.info(f"📨 수령확인 응답: {session.get('display_name')} → {response_text}")
            else:
                emit('error', {'message': '응답 전송에 실패했습니다.'})
        else:
            emit('error', {'message': '로봇 시스템과 연결되지 않았습니다.'})
            
    except Exception as e:
        app.logger.error(f"❌ 수령확인 응답 오류: {e}")
        emit('error', {'message': '응답 처리 중 오류가 발생했습니다.'})

@socketio.on('ping')
def handle_ping():
    """연결 상태 확인 (하트비트)"""
    try:
        if 'customer_id' in session:
            customer_session_manager.update_activity(session['customer_id'])
            emit('pong', {'timestamp': datetime.now().isoformat()})
        
    except Exception as e:
        app.logger.error(f"❌ 핑 처리 오류: {e}")

# ================== 서버 시작 함수 ==================

def start_nursing_home_web_server(host='0.0.0.0', port=5000, debug=False):
    """
    요양원 웹서버 시작
    
    Args:
        host: 바인딩 호스트
        port: 포트 번호
        debug: 디버그 모드
    """
    global ros_bridge
    
    try:
        print("🏥 요양원 고객 웹서버 시작 중...")
        
        # ROS2 브리지 초기화
        ros_bridge = create_ros_bridge(socketio)
        if ros_bridge:
            print("✅ ROS2 브리지 연결 성공")
        else:
            print("⚠️ ROS2 브리지 연결 실패 - 독립 모드로 실행")
        
        # 서버 시작
        print(f"🌐 웹서버 주소: http://{host}:{port}")
        print("📱 모바일에서 위 주소로 접속하세요")
        print("👥 지원 고객: 101호, 102호 거주자")
        print("🛍️ 주문 가능 물품: 도시락, 물, 영양제")
        print("")
        
        # Flask-SocketIO 서버 실행
        socketio.run(app, host=host, port=port, debug=debug, allow_unsafe_werkzeug=True)
        
    except KeyboardInterrupt:
        print("\n🔄 서버 종료 중...")
        if ros_bridge:
            ros_bridge.shutdown()
        print("✅ 요양원 웹서버 정상 종료")
        
    except Exception as e:
        print(f"❌ 웹서버 시작 실패: {e}")
        if ros_bridge:
            ros_bridge.shutdown()

if __name__ == '__main__':
    import argparse
    
    parser = argparse.ArgumentParser(description='요양원 고객 웹서버')
    parser.add_argument('--host', default='0.0.0.0', help='바인딩 호스트 (기본: 0.0.0.0)')
    parser.add_argument('--port', type=int, default=5000, help='포트 번호 (기본: 5000)')
    parser.add_argument('--debug', action='store_true', help='디버그 모드')
    
    args = parser.parse_args()
    
    start_nursing_home_web_server(
        host=args.host,
        port=args.port,
        debug=args.debug
    )