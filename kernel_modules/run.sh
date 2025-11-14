#!/bin/bash
# Script điều phối toàn bộ quá trình:
# 1. Build modules C
# 2. Chạy app Python
# 3. Nạp modules C để giám sát app
# 4. Chờ app chạy xong
# 5. Dọn dẹp (gỡ modules)

# 0. Đảm bảo script được chạy với quyền sudo
if [ "$EUID" -ne 0 ]; then
  echo "Vui lòng chạy script này bằng sudo."
  exit 1
fi

echo "=============================================="
echo "BẮT ĐẦU QUÁ TRÌNH BENCHMARK VÀ GIÁM SÁT KERNEL"
echo "=============================================="

# 1. Build các module kernel (Makefile đã được cập nhật để build cả 5)
echo "--- (1/7) Building Kernel Modules ---"
make all
if [ $? -ne 0 ]; then
    echo "LỖI: Build Kernel Modules thất bại!"
    exit 1
fi

# 2. Dọn dẹp các module cũ (nếu có)
echo "--- (2/7) Cleaning up old modules (if any) ---"
# Makefile đã được cập nhật để gỡ cả 5
make uninstall > /dev/null 2>&1

# 3. Chạy script Python ở chế độ nền (background)
echo "--- (3/7) Starting Python Benchmark in Background ---"
# Sử dụng python3 -u để output không bị buffer (xuất hiện ngay lập tức)
python3 -u benchmark.py &
PY_PID=$!
echo "Python script đã bắt đầu với PID: $PY_PID"

# 4. Chờ một chút để Python khởi tạo (tùy chọn)
sleep 2

# 5. Nạp (load) các module kernel với PID chính xác
echo "--- (4/7) Loading Kernel Modules with PID: $PY_PID ---"
if ! insmod gpu_monitor.ko; then echo "Cảnh báo: Không thể nạp gpu_monitor"; fi
if ! insmod rr_scheduler.ko; then echo "Cảnh báo: Không thể nạp rr_scheduler"; fi
if ! insmod perf_counter.ko target_pid=$PY_PID; then echo "Cảnh báo: Không thể nạp perf_counter"; fi
if ! insmod ram_monitor.ko target_pid=$PY_PID; then echo "Cảnh báo: Không thể nạp ram_monitor"; fi

# CẬP NHẬT: Nạp module booster mới
# (Giả sử tên file .ko của bạn là C_scheduler_booster.ko)
if ! insmod C_scheduler_booster.ko; then echo "Cảnh báo: Không thể nạp C_scheduler_booster"; fi

echo "Các module đã được nạp. Kiểm tra /proc:"
make test

# 6. Đợi script Python chạy xong
echo "--- (5/7) Monitoring... Đang đợi Python (PID: $PY_PID) chạy xong ---"
# Lệnh 'wait' sẽ tạm dừng script .sh cho đến khi PY_PID kết thúc
wait $PY_PID
echo "--- (6/7) Python Benchmark Finished ---"

# 7. Gỡ các module kernel (Makefile đã được cập nhật nên sẽ gỡ cả 5)
echo "--- (7/7) Unloading Kernel Modules ---"
make uninstall

echo "=============================================="
echo "Benchmark Hoàn tất. Kiểm tra các file .png"
echo "=============================================="