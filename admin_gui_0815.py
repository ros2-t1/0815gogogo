#!/usr/bin/env python3
# admin_gui_0815.py - 개선된 레이아웃 및 버그 수정 버전

"""
ROSA 시스템 관리자용 GUI - 개선된 레이아웃
왼쪽: 시설맵 | 가운데: 로봇상태+글로벌캠+업무대기열 | 오른쪽: 로그(컴팩트)
"""

import tkinter as tk
from tkinter import ttk, scrolledtext
import rclpy
from rclpy.node import Node
from std_msgs.msg import String
import threading
import time
import numpy as np
from PIL import Image, ImageTk
import os
import cv2
import socket
import pickle
import json
from config import LOCATIONS, ROBOT_NAMES, ROBOT_CHARGE_STATIONS

class GlobalCamReceiver:
    """글로벌캠 UDP 영상 수신 클래스 - 비율 개선"""
    def __init__(self, callback_func):
        self.callback_func = callback_func
        self.running = False
        self.sock = None
        
        # UDP Multicast 설정
        self.MCAST_GRP = '224.1.1.1'
        self.MCAST_PORT = 5000
        self.BUFFER_SIZE = 65536
        
    def start_receiving(self):
        """영상 수신 시작"""
        try:
            self.sock = socket.socket(socket.AF_INET, socket.SOCK_DGRAM, socket.IPPROTO_UDP)
            self.sock.setsockopt(socket.SOL_SOCKET, socket.SO_REUSEADDR, 1)
            self.sock.settimeout(2.0)
            
            self.sock.bind(('', self.MCAST_PORT))
            
            mreq = socket.inet_aton(self.MCAST_GRP) + socket.inet_aton('0.0.0.0')
            self.sock.setsockopt(socket.IPPROTO_IP, socket.IP_ADD_MEMBERSHIP, mreq)
            
            self.running = True
            print(f"✅ 글로벌캠 수신 시작: {self.MCAST_GRP}:{self.MCAST_PORT}")
            
            while self.running:
                try:
                    packed_data, _ = self.sock.recvfrom(self.BUFFER_SIZE)
                    data = pickle.loads(packed_data)
                    encoded_frame = data['frame']
                    frame = cv2.imdecode(encoded_frame, cv2.IMREAD_COLOR)
                    
                    if frame is not None:
                        frame_rgb = cv2.cvtColor(frame, cv2.COLOR_BGR2RGB)
                        self.callback_func(frame_rgb)
                        
                except socket.timeout:
                    continue
                except Exception as e:
                    print(f"⚠️ 글로벌캠 수신 오류: {e}")
                    continue
                    
        except Exception as e:
            print(f"❌ 글로벌캠 소켓 설정 실패: {e}")
        finally:
            if self.sock:
                self.sock.close()
    
    def stop_receiving(self):
        """영상 수신 중지"""
        self.running = False

class AdminGUI(Node):
    def __init__(self):
        super().__init__('admin_gui')

        # 맵 설정
        self.map_file = "./map/map_1753257471.pgm"
        self.map_yaml = "./map/map_1753257471.yaml"
        self.map_resolution = 0.05
        self.map_origin = [-0.683, -1.28, 0]
        
        self.target_canvas_width = 400
        self.map_image = None
        self.map_photo = None
        self.original_map_size = None

        # ROS 구독
        self.create_subscription(String, '/rosa/status_log', self.status_log_callback, 50)
        self.create_subscription(String, '/rosa/location_status_update', self.location_status_callback, 10)
        self.create_subscription(String, '/rosa/robot_position_update', self.robot_position_callback, 10)
        self.create_subscription(String, '/rosa/robot_realtime_pose', self.realtime_pose_callback, 10)
        self.create_subscription(String, '/rosa/db_log', self.db_log_callback, 50)
        self.create_subscription(String, '/rosa/task_status_update', self.task_status_callback, 10)
        self.create_subscription(String, '/rosa/task_queue_update', self.task_queue_callback, 10)

        # ROS 퍼블리셔
        self.command_publisher = self.create_publisher(String, '/rosa/gui_command', 10)
        self.get_logger().info("✅ GUI 명령어 퍼블리셔 생성 완료")

        # 상태 저장 변수
        self.robot_states = {name: {'state': 'UNKNOWN', 'location': '위치불명', 'battery': 100.0, 'task': '대기중'}
                           for name in ROBOT_NAMES + ['robot_arm']}
        self.location_states = {location: 'available' for location in LOCATIONS.keys()}
        self.robot_markers = {}
        self.robot_realtime_poses = {}
        self.realtime_markers = {}
        self.task_queue_data = {'pending_tasks': [], 'assigned_tasks': {}, 'completed_tasks': []}
        self.command_history = []
        self.history_index = -1
        self.globalcam_receiver = None
        self.globalcam_thread = None
        self.globalcam_photo = None

        # GUI 설정
        self.setup_improved_gui()
        self.load_and_optimize_map()
        self.setup_globalcam()
        self.get_logger().info("✅ 관리자 GUI 시작 - 개선된 레이아웃")

    def setup_improved_gui(self):
        self.root = tk.Tk()
        self.root.title("ROSA 관리자 모니터링 - 개선된 레이아웃")
        self.root.geometry("1600x900")

        main_frame = ttk.Frame(self.root)
        main_frame.pack(fill=tk.BOTH, expand=True, padx=10, pady=10)

        top_frame = ttk.Frame(main_frame)
        top_frame.pack(fill=tk.BOTH, expand=True)

        left_frame = ttk.Frame(top_frame)
        left_frame.pack(side=tk.LEFT, fill=tk.BOTH, expand=False, padx=(0, 10))
        self.setup_map_area(left_frame)

        center_frame = ttk.Frame(top_frame)
        center_frame.pack(side=tk.LEFT, fill=tk.BOTH, expand=True, padx=(0, 10))
        self.setup_center_area(center_frame)

        right_frame = ttk.Frame(top_frame)
        right_frame.pack(side=tk.RIGHT, fill=tk.BOTH, expand=False)
        self.setup_compact_log_area(right_frame)

        self.setup_command_area(main_frame)

    def setup_map_area(self, parent):
        map_frame = ttk.LabelFrame(parent, text="🗺️ 시설 맵 & 실시간 상태")
        map_frame.pack(fill=tk.BOTH, expand=True)
        self.map_canvas = tk.Canvas(map_frame, bg='white', width=self.target_canvas_width, height=350)
        self.map_canvas.pack(padx=10, pady=10)
        legend_frame = ttk.Frame(map_frame)
        legend_frame.pack(fill=tk.X, padx=10, pady=(0, 10))
        legend_items = [("🔵", "비어있음"), ("🟢", "예약중"), ("🟡", "작업중"), ("🔴", "비상상황"), ("🤖", "로봇위치"), ("🗺️", "실시간")]
        for icon, text in legend_items:
            item_frame = ttk.Frame(legend_frame)
            item_frame.pack(side=tk.LEFT, padx=3)
            ttk.Label(item_frame, text=icon).pack(side=tk.LEFT)
            ttk.Label(item_frame, text=text, font=("Arial", 7)).pack(side=tk.LEFT)

    def setup_center_area(self, parent):
        robot_frame = ttk.LabelFrame(parent, text="🤖 로봇 상태 모니터링")
        robot_frame.pack(fill=tk.X, pady=(0, 5))
        self.setup_robot_status_compact(robot_frame)

        globalcam_frame = ttk.LabelFrame(parent, text="🎥 글로벌 관제 카메라")
        globalcam_frame.pack(fill=tk.X, pady=(0, 5))
        self.setup_globalcam_compact(globalcam_frame)

        queue_frame = ttk.LabelFrame(parent, text="📋 업무 대기열 & 진행 상황")
        queue_frame.pack(fill=tk.BOTH, expand=True)
        self.setup_task_queue_expanded(queue_frame)
    
    # ========================================================== #
    # ===== ❗️❗️ 누락되었던 함수를 여기에 추가했습니다 ❗️❗️ ===== #
    # ========================================================== #
    def setup_robot_status_compact(self, parent):
        """로봇 상태 표시 - 컴팩트 버전"""
        self.robot_status_labels = {}
        
        container = ttk.Frame(parent)
        container.pack(fill=tk.X, padx=10, pady=5)
        
        all_robots = ROBOT_NAMES + ['robot_arm']
        
        for i, name in enumerate(all_robots):
            # 로봇 이름 라벨
            name_label = ttk.Label(container, text=f"{name}:", font=("Arial", 9, "bold"))
            name_label.grid(row=i, column=0, sticky='w', padx=(0, 5))
            
            # 로봇 상태 라벨
            status_label = ttk.Label(container, text="상태 정보 없음", font=("Arial", 9))
            status_label.grid(row=i, column=1, sticky='w')
            
            self.robot_status_labels[name] = status_label
            
        container.columnconfigure(1, weight=1) # 상태 라벨이 남은 공간을 차지하도록

    def setup_globalcam_compact(self, parent):
        cam_width, cam_height = 400, 225
        self.globalcam_canvas = tk.Canvas(parent, bg='black', width=cam_width, height=cam_height)
        self.globalcam_canvas.pack(padx=10, pady=5)
        control_frame = ttk.Frame(parent)
        control_frame.pack(fill=tk.X, padx=10, pady=(0, 5))
        self.cam_status_label = ttk.Label(control_frame, text="📹 상태: 연결 대기중", foreground="orange", font=("Arial", 8))
        self.cam_status_label.pack(side=tk.LEFT)
        btn_frame = ttk.Frame(control_frame)
        btn_frame.pack(side=tk.RIGHT)
        ttk.Button(btn_frame, text="▶️", command=self.start_globalcam, width=2).pack(side=tk.LEFT, padx=1)
        ttk.Button(btn_frame, text="⏹️", command=self.stop_globalcam, width=2).pack(side=tk.LEFT, padx=1)
        ttk.Button(btn_frame, text="🔄", command=self.restart_globalcam, width=2).pack(side=tk.LEFT, padx=1)
        self.globalcam_canvas.create_text(cam_width / 2, cam_height / 2, text="글로벌캠 연결 대기중...", fill="white", font=("Arial", 10))

    def setup_task_queue_expanded(self, parent):
        task_columns = ('순위', '상태', 'ID', '로봇', '목적지', '물품')
        self.task_tree = ttk.Treeview(parent, columns=task_columns, show='headings', height=8)
        col_widths = {'순위': 40, '상태': 65, 'ID': 75, '로봇': 60, '목적지': 75, '물품': 50}
        for col in task_columns:
            self.task_tree.heading(col, text=col)
            self.task_tree.column(col, width=col_widths[col], anchor='center')
        scrollbar = ttk.Scrollbar(parent, orient=tk.VERTICAL, command=self.task_tree.yview)
        self.task_tree.configure(yscrollcommand=scrollbar.set)
        self.task_tree.pack(side=tk.LEFT, fill=tk.BOTH, expand=True, padx=10, pady=10)
        scrollbar.pack(side=tk.RIGHT, fill=tk.Y, pady=10)

    def setup_compact_log_area(self, parent):
        log_frame = ttk.Frame(parent)
        log_frame.pack(fill=tk.BOTH, expand=True)
        notebook = ttk.Notebook(log_frame)
        notebook.pack(fill=tk.BOTH, expand=True, padx=5, pady=5)

        status_tab = ttk.Frame(notebook)
        db_tab = ttk.Frame(notebook)
        notebook.add(status_tab, text='🚨 주요 상태 로그')
        notebook.add(db_tab, text='📦 DB 작업 기록')

        self.status_log_text = scrolledtext.ScrolledText(status_tab, wrap=tk.WORD, font=("Arial", 8), height=10)
        self.status_log_text.pack(fill=tk.BOTH, expand=True, padx=5, pady=5)

        self.db_log_text = scrolledtext.ScrolledText(db_tab, wrap=tk.WORD, font=("Arial", 8), height=10)
        self.db_log_text.pack(fill=tk.BOTH, expand=True, padx=5, pady=5)

    def setup_command_area(self, parent):
        cmd_frame = ttk.LabelFrame(parent, text="🎮 명령어 입력")
        cmd_frame.pack(fill=tk.X, pady=(10, 0))

        entry_frame = ttk.Frame(cmd_frame)
        entry_frame.pack(fill=tk.X, padx=10, pady=5)
        self.command_entry = ttk.Entry(entry_frame, font=("Arial", 10))
        self.command_entry.pack(side=tk.LEFT, fill=tk.X, expand=True)
        self.command_entry.bind("<Return>", self.execute_command_from_entry)
        self.command_entry.bind("<Up>", self.command_history_up)
        self.command_entry.bind("<Down>", self.command_history_down)

        ttk.Button(entry_frame, text="전송", command=self.execute_command_from_entry).pack(side=tk.LEFT, padx=(5, 0))
        ttk.Button(entry_frame, text="지우기", command=self.clear_command_entry).pack(side=tk.LEFT, padx=(5, 0))

        quick_cmd_frame = ttk.Frame(cmd_frame)
        quick_cmd_frame.pack(fill=tk.X, padx=10, pady=(0, 5))
        quick_commands = [
            ("📋 상태확인", "robot_status all"),
            ("⏸️ 전체정지", "emergency_stop all"),
            ("🏠 전체복귀", "robot_return all"),
            ("❌ 작업취소", "task_cancel all"),
            ("📊 대기열", "task_queue show")
        ]

        # 위 리스트를 기반으로 버튼을 생성합니다.
        for display_text, command_text in quick_commands:
            btn = ttk.Button(quick_cmd_frame, text=display_text, 
                           command=lambda c=command_text: self.execute_quick_command(c))
            btn.pack(side=tk.LEFT, padx=3, pady=2)
            
        self.recent_commands_label = ttk.Label(quick_cmd_frame, text="최근 명령어 없음", font=("Arial", 8))
        self.recent_commands_label.pack(side=tk.RIGHT, padx=5)

    def update_globalcam_frame(self, frame):
        try:
            canvas_width, canvas_height = 400, 225
            frame_height, frame_width, _ = frame.shape
            scale = min(canvas_width / frame_width, canvas_height / frame_height)
            new_width, new_height = int(frame_width * scale), int(frame_height * scale)
            resized_frame = cv2.resize(frame, (new_width, new_height))
            pil_image = Image.fromarray(resized_frame)
            self.globalcam_photo = ImageTk.PhotoImage(pil_image)
            self.root.after(0, self._update_canvas_compact)
            self.root.after(0, lambda: self.cam_status_label.config(text="📹 상태: 연결됨 ✅", foreground="green"))
        except Exception as e:
            self.get_logger().error(f"❌ 글로벌캠 프레임 업데이트 오류: {e}")

    def _update_canvas_compact(self):
        if self.globalcam_photo:
            self.globalcam_canvas.delete("all")
            self.globalcam_canvas.create_image(200, 112, image=self.globalcam_photo)

    def execute_quick_command(self, command):
        self.command_entry.delete(0, tk.END)
        self.command_entry.insert(0, command)
        self.execute_command_from_entry()

    def execute_command_from_entry(self, event=None):
        command = self.command_entry.get().strip()
        if not command: return
        if command not in self.command_history:
            self.command_history.append(command)
            if len(self.command_history) > 10: self.command_history.pop(0)
        self.history_index = len(self.command_history)
        self.recent_commands_label.config(text=" | ".join(self.command_history[-2:]))
        try:
            msg = String()
            msg.data = command
            self.command_publisher.publish(msg)
            log_entry = f"[{time.strftime('%H:%M:%S')}] 🎮 {command}\n"
            self.status_log_text.insert(tk.END, log_entry)
            self.status_log_text.see(tk.END)
            self.get_logger().info(f"✅ GUI 명령어 전송: {command}")
        except Exception as e:
            self.get_logger().error(f"❌ 명령어 전송 실패: {e}")
        self.command_entry.delete(0, tk.END)

    def command_history_up(self, event):
        if self.command_history and self.history_index > 0:
            self.history_index -= 1
            self.command_entry.delete(0, tk.END)
            self.command_entry.insert(0, self.command_history[self.history_index])

    def command_history_down(self, event):
        if self.command_history and self.history_index < len(self.command_history) - 1:
            self.history_index += 1
            self.command_entry.delete(0, tk.END)
            self.command_entry.insert(0, self.command_history[self.history_index])
        elif self.history_index == len(self.command_history) - 1:
            self.history_index += 1
            self.command_entry.delete(0, tk.END)

    def clear_command_entry(self):
        self.command_entry.delete(0, tk.END)
        self.command_entry.focus_set()

    def setup_globalcam(self):
        self.globalcam_receiver = GlobalCamReceiver(self.update_globalcam_frame)
        self.start_globalcam()

    def start_globalcam(self):
        if self.globalcam_thread and self.globalcam_thread.is_alive(): return
        try:
            self.globalcam_thread = threading.Thread(target=self.globalcam_receiver.start_receiving, daemon=True)
            self.globalcam_thread.start()
            self.cam_status_label.config(text="📹 상태: 연결 시도중...", foreground="orange")
        except Exception as e:
            self.get_logger().error(f"❌ 글로벌캠 시작 실패: {e}")
            self.cam_status_label.config(text="📹 상태: 연결 실패", foreground="red")

    def stop_globalcam(self):
        if self.globalcam_receiver: self.globalcam_receiver.stop_receiving()
        self.cam_status_label.config(text="📹 상태: 중지됨", foreground="gray")
        self.globalcam_canvas.delete("all")
        self.globalcam_canvas.create_text(240, 135, text="글로벌캠 중지됨", fill="white", font=("Arial", 12))

    def restart_globalcam(self):
        self.stop_globalcam()
        time.sleep(1)
        self.start_globalcam()

    def convert_pgm_to_png(self, pgm_path):
        try:
            png_path = pgm_path.replace('.pgm', '_converted.png')
            if os.path.exists(png_path): return png_path
            with Image.open(pgm_path) as img:
                img.save(png_path, 'PNG', optimize=True, quality=95)
                self.get_logger().info(f"✅ PGM → PNG 변환 완료: {png_path}")
                return png_path
        except Exception as e:
            self.get_logger().warn(f"⚠️ PGM 변환 실패: {e}")
            return pgm_path

    def load_and_optimize_map(self):
        try:
            map_file_path = self.convert_pgm_to_png(self.map_file) if self.map_file.endswith('.pgm') else self.map_file
            if os.path.exists(map_file_path):
                self.map_image = Image.open(map_file_path)
                self.original_map_size = self.map_image.size
                w, h = self.original_map_size
                target_h = int(self.target_canvas_width * (h / w))
                optimized_image = self.map_image.resize((self.target_canvas_width, target_h), Image.Resampling.LANCZOS)
                self.map_photo = ImageTk.PhotoImage(optimized_image)
                self.map_canvas.config(width=self.target_canvas_width, height=target_h)
                self.map_canvas.create_image(self.target_canvas_width / 2, target_h / 2, image=self.map_photo)
                self.get_logger().info(f"✅ 맵 최적화 완료: {self.target_canvas_width}x{target_h}")
            else: self.draw_default_map()
        except Exception as e:
            self.get_logger().error(f"❌ 맵 로드 실패: {e}")
            self.draw_default_map()
        self.root.after(1000, self.force_draw_all_markers)

    def force_draw_all_markers(self):
        try:
            self.draw_location_markers()
            self.init_robot_positions()
            self.draw_robot_markers()
            self.update_all_robot_displays()
            self.update_all_location_displays()
            print("✅ 모든 마커 그리기 완료")
        except Exception as e:
            self.get_logger().error(f"❌ 마커 그리기 오류: {e}")

    def draw_default_map(self):
        canvas_h = int(self.target_canvas_width * 0.7)
        self.map_canvas.config(width=self.target_canvas_width, height=canvas_h)
        self.map_canvas.create_rectangle(25, 25, self.target_canvas_width - 25, canvas_h - 25, fill='lightgray', outline='black')

    def world_to_canvas(self, x, y, location_name="Unknown"):
        if not self.map_image or not self.original_map_size:
            scale = self.target_canvas_width / 700
            return (x * 50 * scale + self.target_canvas_width / 2), (300 * scale - y * 50 * scale)
        try:
            orig_w, orig_h = self.original_map_size
            map_px_x = (x - self.map_origin[0]) / self.map_resolution
            map_px_y = orig_h - ((y - self.map_origin[1]) / self.map_resolution)
            canvas_w = self.target_canvas_width
            canvas_h = int(canvas_w * (orig_h / orig_w))
            return (map_px_x / orig_w) * canvas_w, (map_px_y / orig_h) * canvas_h
        except Exception:
            return self.target_canvas_width / 2, 150

    def draw_location_markers(self):
        self.location_markers = {}
        for location, (x, y) in LOCATIONS.items():
            cx, cy = self.world_to_canvas(x, y)
            marker = self.map_canvas.create_oval(cx - 10, cy - 10, cx + 10, cy + 10, fill=self.get_status_color('available'), outline='black', width=2)
            text = self.map_canvas.create_text(cx, cy + 18, text=location, font=("Arial", 8, "bold"), fill='black')
            self.location_markers[location] = {'marker': marker, 'text': text}

    def init_robot_positions(self):
        for name in ROBOT_NAMES:
            station = ROBOT_CHARGE_STATIONS.get(name)
            if station in LOCATIONS:
                self.robot_states[name]['location'] = station

    def draw_robot_markers(self):
        for name in ROBOT_NAMES:
            info = self.robot_states[name]
            if info['location'] in LOCATIONS:
                x, y = LOCATIONS[info['location']]
                cx, cy = self.world_to_canvas(x, y)
                color = self.get_robot_status_color(info['state'])
                marker = self.map_canvas.create_rectangle(cx - 8, cy - 8, cx + 8, cy + 8, fill=color, outline='black', width=2)
                text = self.map_canvas.create_text(cx, cy - 15, text=name, font=("Arial", 8, "bold"), fill='white')
                self.robot_markers[name] = {'marker': marker, 'text': text}

    def update_robot_position(self, robot_name, new_location):
        if robot_name not in ROBOT_NAMES or new_location not in LOCATIONS: return
        self.robot_states[robot_name]['location'] = new_location
        x, y = LOCATIONS[new_location]
        cx, cy = self.world_to_canvas(x, y)
        color = self.get_robot_status_color(self.robot_states[robot_name]['state'])
        if robot_name in self.robot_markers:
            self.map_canvas.coords(self.robot_markers[robot_name]['marker'], cx - 8, cy - 8, cx + 8, cy + 8)
            self.map_canvas.coords(self.robot_markers[robot_name]['text'], cx, cy - 15)
            self.map_canvas.itemconfig(self.robot_markers[robot_name]['marker'], fill=color)

    def update_realtime_robot_marker(self, robot_name, world_x, world_y):
        if robot_name not in ROBOT_NAMES: return
        try:
            cx, cy = self.world_to_canvas(world_x, world_y, robot_name)
            color = self.get_robot_status_color(self.robot_states[robot_name]['state'])
            if robot_name in self.realtime_markers:
                self.map_canvas.coords(self.realtime_markers[robot_name]['marker'], cx - 9, cy - 9, cx + 9, cy + 9)
                self.map_canvas.coords(self.realtime_markers[robot_name]['text'], cx, cy - 20)
                self.map_canvas.itemconfig(self.realtime_markers[robot_name]['marker'], fill=color)
            else:
                marker = self.map_canvas.create_oval(cx - 9, cy - 9, cx + 9, cy + 9, fill=color, outline='red', width=3)
                text = self.map_canvas.create_text(cx, cy - 20, text=f"{robot_name}\n({world_x:.1f},{world_y:.1f})", font=("Arial", 7, "bold"), fill='red')
                self.realtime_markers[robot_name] = {'marker': marker, 'text': text}
            if robot_name in self.robot_markers:
                self.map_canvas.itemconfig(self.robot_markers[robot_name]['marker'], outline='gray', width=1)
        except Exception as e:
            self.get_logger().error(f"❌ 실시간 마커 업데이트 오류: {e}")

    def get_status_color(self, status):
        return {'available': '#87CEEB', 'reserved': '#90EE90', 'busy': '#FFD700', 'emergency': '#FF6B6B'}.get(status, '#D3D3D3')

    def get_robot_status_color(self, state):
        if state in ['CHARGING', 'RETURNING', 'OFF_DUTY']: return '#45B7D1'
        elif state in ['IDLE', 'WAITING', 'AWAITING_PICKUP_RESERVATION', 'MOVING_TO_PICKUP_WAIT', 'WAITING_AT_PICKUP_QUEUE', 'AWAITING_DEST_RESERVATION', 'MOVING_TO_DEST', 'AWAITING_CONFIRMATION']: return '#4ECDC4'
        elif state in ['PICKING_UP', 'DELIVERING']: return '#FFD700'
        elif state == 'EMERGENCY_STOP': return '#FF6B6B'
        else: return '#888888'

    def update_location_marker(self, location, status):
        if location in self.location_markers:
            self.map_canvas.itemconfig(self.location_markers[location]['marker'], fill=self.get_status_color(status))

    def robot_position_callback(self, msg: String):
        try:
            parts = msg.data.split('|')
            if len(parts) >= 2:
                robot_name, new_location = parts[0], parts[1]
                self.update_robot_position(robot_name, new_location)
                
                # 배터리 정보도 포함된 경우 업데이트
                if len(parts) >= 3:
                    try:
                        battery_level = float(parts[2])
                        if robot_name in self.robot_states:
                            self.robot_states[robot_name]['battery'] = battery_level
                            self.update_robot_status_display(robot_name)
                    except ValueError:
                        pass  # 배터리 정보 파싱 실패 시 무시
        except Exception as e:
            self.get_logger().error(f"❌ 로봇 위치 업데이트 오류: {e}")

    def realtime_pose_callback(self, msg: String):
        try:
            name, x, y, *_ = msg.data.split('|')
            self.robot_realtime_poses[name] = (float(x), float(y))
            self.update_realtime_robot_marker(name, float(x), float(y))
        except Exception as e:
            self.get_logger().error(f"❌ 실시간 로봇 좌표 처리 오류: {e}")

    def status_log_callback(self, msg: String):
        try:
            name, status, reason = msg.data.split('|', 2)
            if name in self.robot_states:
                self.update_robot_status_from_log(name, status, reason)
            if any(k in reason.lower() for k in ['오류', '실패', '타임아웃', '응답 없음', '통신 실패', '비상정지']):
                log_entry = f"[{time.strftime('%H:%M:%S')}] ⚠️ {name}: {reason}\n"
                self.status_log_text.insert(tk.END, log_entry)
                self.status_log_text.see(tk.END)
        except Exception as e:
            self.get_logger().error(f"❌ 상태 로그 처리 오류: {e}")

    def update_robot_status_from_log(self, robot_name, status, reason):
        if robot_name not in self.robot_states: return
        info = self.robot_states[robot_name]
        info['state'] = status.split("→")[-1].strip() if "→" in status else status
        self.update_robot_status_display(robot_name)
        if robot_name in self.robot_markers:
            self.map_canvas.itemconfig(self.robot_markers[robot_name]['marker'], fill=self.get_robot_status_color(info['state']))

    def update_robot_status_display(self, robot_name):
        if robot_name in self.robot_status_labels:
            info = self.robot_states[robot_name]
            text = f"{info['state']} | {info['task']}" if robot_name == 'robot_arm' else f"🔋{info['battery']:.0f}% {info['location']} {info['state']}"
            self.robot_status_labels[robot_name].config(text=text)

    def location_status_callback(self, msg: String):
        try:
            location, status, *_ = msg.data.split('|')
            self.location_states[location] = status
            self.update_location_marker(location, status)
        except Exception as e:
            self.get_logger().error(f"❌ 장소 상태 업데이트 오류: {e}")

    def db_log_callback(self, msg: String):
        try:
            if msg.data.startswith("DB_RECORD|"):
                fields = msg.data[10:].split('|')
                info = {k: v for f in fields if '=' in f for k, v in [f.split('=', 1)]}
                log_entry = f"[{time.strftime('%H:%M:%S')}] ✅ {info.get('ROBOT', '?')}: {info.get('ITEM', '?')} → {info.get('DESTINATION', '?')}\n"
                self.db_log_text.insert(tk.END, log_entry)
                self.db_log_text.see(tk.END)
        except Exception as e:
            self.get_logger().error(f"❌ DB 로그 처리 오류: {e}")

    def update_task_status_display(self):
        self.task_tree.delete(*self.task_tree.get_children())
        
        tasks = []
        for i, (task_id, info) in enumerate(self.task_queue_data.get('pending_tasks', [])):
            tasks.append((i + 1, "등록", task_id, info.get('robot_name', '할당전'), info.get('destination', ''), info.get('item', '-'), 'pending'))

        for robot, info in self.task_queue_data.get('assigned_tasks', {}).items():
            state = self.robot_states.get(robot, {}).get('state', 'UNKNOWN')
            status = "작업중" if state in ['MOVING_TO_DEST', 'PICKING_UP', 'AWAITING_CONFIRMATION'] else "배정완료"
            tasks.append((len(tasks) + 1, status, info.get('task_id', ''), robot, info.get('destination', ''), info.get('item', '-'), 'working' if status == "작업중" else 'assigned'))

        for task in tasks:
            self.task_tree.insert('', 'end', values=task[:-1], tags=(task[-1],))

        self.task_tree.tag_configure("pending", foreground="orange")
        self.task_tree.tag_configure("assigned", foreground="blue")
        self.task_tree.tag_configure("working", foreground="green")

    def task_queue_callback(self, msg: String):
        try:
            status = json.loads(msg.data)
            self.task_queue_data['pending_tasks'] = [(t['task_id'], t) for t in status.get('pending_tasks', [])]
            self.task_queue_data['assigned_tasks'] = status.get('assigned_tasks', {})
            self.update_task_status_display()
        except Exception as e:
            self.get_logger().error(f"❌ TaskQueue 상태 업데이트 오류: {e}")

    def task_status_callback(self, msg: String):
        try:
            parts = msg.data.split('|')
            self.handle_task_status_update(parts[0], parts[1], parts[2], parts[3], parts[4] if len(parts) > 4 else None)
        except Exception as e:
            self.get_logger().error(f"❌ 업무 상태 업데이트 오류: {e}")

    def handle_task_status_update(self, task_id, status, robot_name, destination, item=None):
        pending = self.task_queue_data['pending_tasks']
        assigned = self.task_queue_data['assigned_tasks']
        
        if status == 'PENDING':
            pending[:] = [(tid, tinfo) for tid, tinfo in pending if tid != task_id]
            pending.append((task_id, {'task_id': task_id, 'robot_name': robot_name if robot_name != '자동할당' else None, 'destination': destination, 'item': item}))
        elif status == 'ASSIGNED':
            pending[:] = [(tid, tinfo) for tid, tinfo in pending if tid != task_id]
            assigned[robot_name] = {'task_id': task_id, 'destination': destination, 'item': item}
        elif status == 'COMPLETED' and robot_name in assigned:
            del assigned[robot_name]
        
        self.update_task_status_display()

    def update_all_robot_displays(self):
        for name in ROBOT_NAMES + ['robot_arm']:
            self.update_robot_status_display(name)

    def update_all_location_displays(self):
        for location, status in self.location_states.items():
            self.update_location_marker(location, status)

    def run(self):
        ros_thread = threading.Thread(target=lambda: rclpy.spin(self), daemon=True)
        ros_thread.start()
        self.root.mainloop()
        if self.globalcam_receiver:
            self.globalcam_receiver.stop_receiving()

def main():
    rclpy.init()
    try:
        admin_gui = AdminGUI()
        admin_gui.run()
    except KeyboardInterrupt:
        print("🛑 GUI 종료 요청")
    finally:
        rclpy.shutdown()
        print("✅ GUI 정상 종료")

if __name__ == '__main__':
    main()