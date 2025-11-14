# OS-DNN: Giám sát & Tăng tốc Pipeline DNN bằng Kernel Module

**OS–DNN** là hệ thống hybrid giữa:

* **User-space:** Python chạy mô hình VGG16 + CIFAR10 đa luồng.

* **Kernel-space:** các Linux kernel module cung cấp cảm biến và bộ điều khiển hệ điều hành.

Mục tiêu: đánh giá ảnh hưởng của kernel scheduler, CPU affinity, I/O pressure, interrupt load,… lên hiệu năng inference thực tế của mô hình deep learning.

## 1. Chuẩn bị môi trường

### 1.1. Cài đặt Dependencies (Chỉ làm 1 lần)

```bash
# 1. Cập nhật và cài đặt các công cụ build
sudo apt-get update
sudo apt-get install -y build-essential python3-pip

# 2. Cài đặt Linux Headers (RẤT QUAN TRỌNGB để build module)
sudo apt-get install -y linux-headers-$(uname -r)

# 3. Cài đặt các thư viện Python
pip3 install torch torchvision matplotlib numpy

# 4. Cấp quyền thực thi cho script (chỉ làm 1 lần)
# (Giả định bạn đã di chuyển run.sh ra thư mục gốc)
chmod +x run.sh

# 5. Chạy toàn bộ quá trình (Cần sudo để nạp/gỡ module kernel)
sudo ./run.sh