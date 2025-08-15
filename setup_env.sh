#!/bin/bash
# ROSA 시스템 환경 설정

# rosa_interfaces 경로 추가
export PYTHONPATH="/home/addinedu/jeong/src:$PYTHONPATH"

# ROS2 환경 설정 (필요한 경우)
# source /opt/ros/humble/setup.bash

# UTF-8 인코딩 설정
export PYTHONIOENCODING=utf-8

echo "✅ ROSA 시스템 환경 설정 완료"
echo "PYTHONPATH: $PYTHONPATH"