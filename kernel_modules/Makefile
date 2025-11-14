KDIR := /lib/modules/$(shell uname -r)/build
PWD := $(shell pwd)
PID ?= 0

# CẬP NHẬT: Thêm C_scheduler_booster.o vào danh sách các module cần build
# (Tôi giả định file C của bạn tên là C_scheduler_booster.c)
obj-m += gpu_monitor.o perf_counter.o ram_monitor.o rr_scheduler.o C_scheduler_booster.o

# .PHONY khai báo các target không phải là file
.PHONY: all clean install uninstall status test

# Target 'all': Build tất cả các module
# LƯU Ý: Dòng lệnh bên dưới PHẢI bắt đầu bằng một ký tự TAB
all:
	$(MAKE) -C $(KDIR) M=$(PWD) modules
	@echo "✓ Build complete (Đã build 5 modules)"

# Target 'clean': Dọn dẹp các file rác sau khi build
clean:
	$(MAKE) -C $(KDIR) M=$(PWD) clean
	@rm -f *.o *.ko *.mod.c *.mod *.order *.symvers

# Target 'install': Nạp các module vào kernel (chủ yếu để test)
install: all
	@sudo insmod gpu_monitor.ko 2>/dev/null || echo "gpu_monitor skip"
	@sudo insmod perf_counter.ko target_pid=$(PID) 2>/dev/null || echo "perf_counter skip"
	@sudo insmod ram_monitor.ko target_pid=$(PID) 2>/dev/null || echo "ram_monitor skip"
	@sudo insmod rr_scheduler.ko 2>/dev/null || echo "rr_scheduler skip"
	# CẬP NHẬT: Thêm module booster
	@sudo insmod C_scheduler_booster.ko 2>/dev/null || echo "C_scheduler_booster skip"
	@echo "✓ Modules loaded"

# Target 'uninstall': Gỡ tất cả các module khỏi kernel
uninstall:
	@sudo rmmod gpu_monitor 2>/dev/null || true
	@sudo rmmod perf_counter 2>/dev/null || true
	@sudo rmmod ram_monitor 2>/dev/null || true
	@sudo rmmod rr_scheduler 2>/dev/null || true
	# CẬP NHẬT: Gỡ module booster
	@sudo rmmod C_scheduler_booster 2>/dev/null || true
	@echo "✓ Modules unloaded"

# Target 'status': Kiểm tra xem module đã được nạp chưa
status:
	@echo "=== Loaded Modules ==="
	# CẬP NHẬT: Thêm 'booster' vào lệnh grep
	@lsmod | grep -E '(gpu|perf|ram|rr_|booster)' || echo "None"
	@echo "\n=== Proc Files ==="
	# CẬP NHẬT: Thêm 'booster' (hoặc tên /proc của bạn) vào lệnh grep
	@ls -la /proc/ | grep -E '(gpu|perf|ram|rr|booster)' || echo "None"

# Target 'test': Đọc nhanh dữ liệu từ /proc
test:
	@echo "=== RAM Monitor ==="; cat /proc/ram_monitor 2>/dev/null || echo "N/A"
	@echo "\n=== Perf Counter ==="; cat /proc/perf_counter 2>/dev/null || echo "N/A"
	@echo "\n=== RR Scheduler ==="; cat /proc/rr_scheduler 2>/dev/null || echo "N/A"
	@echo "\n=== GPU Monitor ==="; cat /proc/gpu_monitor 2>/dev/null || echo "N/A"
	# CẬP NHẬT: Kiểm tra file /proc của booster (dùng ls vì nó là write-only)
	# (Giả sử file /proc của bạn tên là 'scheduler_booster')
	@echo "\n=== Scheduler Booster ==="; ls -l /proc/scheduler_booster 2>/dev/null || echo "N/A"