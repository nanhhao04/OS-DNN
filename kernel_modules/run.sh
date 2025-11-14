#!/bin/bash
# Yêu cầu chạy bằng sudo để có thể nạp/gỡ module kernel

# 0. Đảm bảo script được chạy với quyền sudo
if [ "$EUID" -ne 0 ]; then
  echo "Vui lòng chạy script này bằng sudo."
  exit 1
fi

# 1. Build các module kernel
echo "--- (1/7) Building Kernel Modules ---"
make all
if [ $? -ne 0 ]; then
    echo "Build thất bại!"
    exit 1
fi

# 2. Dọn dẹp các module cũ (nếu có)
echo "--- (2/7) Cleaning up old modules (if any) ---"
make uninstall > /dev/null 2>&1

# 3. Chạy script Python ở chế độ nền (background)
echo "--- (3/7) Starting Python Benchmark in Background ---"
python3 benchmark.py &
PY_PID=$!
echo "Python script đã bắt đầu với PID: $PY_PID"

# 4. Chờ một chút để Python khởi tạo
sleep 2

# 5. Nạp (load) các module kernel với PID chính xác
echo "--- (4/7) Loading Kernel Modules with PID: $PY_PID ---"
if ! insmod gpu_monitor.ko; then echo "Failed to load gpu_monitor"; fi
if ! insmod rr_scheduler.ko; then echo "Failed to load rr_scheduler"; fi
if ! insmod perf_counter.ko target_pid=$PY_PID; then echo "Failed to load perf_counter"; fi
if ! insmod ram_monitor.ko target_pid=$PY_PID; then echo "Failed to load ram_monitor"; fi

echo "Các module đã được nạp. Kiểm tra /proc:"
make test

# 6. Đợi script Python chạy xong
echo "--- (5/7) Monitoring... Đang đợi Python (PID: $PY_PID) chạy xong ---"
wait $PY_PID
echo "--- (6/7) Python Benchmark Finished ---"

# 7. Gỡ các module kernel
echo "--- (7/7) Unloading Kernel Modules ---"
make uninstall

echo "--- Benchmark Hoàn tất. Kiểm tra các file .png ---"