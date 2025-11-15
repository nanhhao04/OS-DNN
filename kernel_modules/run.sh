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

# SỬA LỖI: Thêm 'make clean' để luôn build lại code mới nhất
echo "--- (1/8) Cleaning up old build files ---"
make clean > /dev/null 2>&1

# 2. Build các module kernel (Makefile đã được cập nhật để build cả 5)
echo "--- (2/8) Building Kernel Modules ---"
make all
if [ $? -ne 0 ]; then
    echo "LỖI: Build Kernel Modules thất bại!"
    exit 1
fi

# 3. Dọn dẹp các module cũ (nếu có)
echo "--- (3/8) Cleaning up old modules (if any) ---"
# Makefile đã được cập nhật để gỡ cả 5
make uninstall > /dev/null 2>&1

# 4. Chạy script Python ở chế độ nền (background)
echo "--- (4/8) Starting Python Benchmark in Background ---"
# SỬA LỖI: Thêm ../ để tìm file benchmark.py ở thư mục cha
# Sử dụng python3 -u để output không bị buffer (xuất hiện ngay lập tức)
python3 -u ../benchmark.py &
PY_PID=$!
echo "Python script đã bắt đầu với PID: $PY_PID"

# 5. Chờ một chút để Python khởi tạo (tùy chọn)
sleep 2

# 6. Nạp (load) các module kernel với PID chính xác
echo "--- (5/8) Loading Kernel Modules with PID: $PY_PID ---"
if ! insmod gpu_monitor.ko; then echo "Cảnh báo: Không thể nạp gpu_monitor"; fi
if ! insmod rr_scheduler.ko; then echo "Cảnh báo: Không thể nạp rr_scheduler"; fi
if ! insmod perf_counter.ko target_pid=$PY_PID; then echo "Cảnh báo: Không thể nạp perf_counter"; fi
if ! insmod ram_monitor.ko target_pid=$PY_PID; then echo "Cảnh báo: Không thể nạp ram_monitor"; fi

# SỬA LỖI: Sửa tên .ko cho đúng
if ! insmod scheduler_booster.ko; then echo "Cảnh báo: Không thể nạp scheduler_booster"; fi

echo "Các module đã được nạp. Kiểm tra /proc:"
make test

# 7. Đợi script Python chạy xong
echo "--- (6/8) Monitoring... Đang đợi Python (PID: $PY_PID) chạy xong ---"
# Lệnh 'wait' sẽ tạm dừng script .sh cho đến khi PY_PID kết thúc
wait $PY_PID
echo "--- (7/8) Python Benchmark Finished ---"

# 8. Gỡ các module kernel (Makefile đã được cập nhật nên sẽ gỡ cả 5)
echo "--- (8/8) Unloading Kernel Modules ---"
make uninstall

echo "=============================================="
echo "Benchmark Hoàn tất. Kiểm tra các file .png"
echo "=============================================="