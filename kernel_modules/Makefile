KDIR := /lib/modules/$(shell uname -r)/build
PWD := $(shell pwd)
PID ?= 0

obj-m += gpu_monitor.o perf_counter.o ram_monitor.o rr_scheduler.o

.PHONY: all clean install uninstall status test

all:
	$(MAKE) -C $(KDIR) M=$(PWD) modules
	@echo "✓ Build complete"

clean:
	$(MAKE) -C $(KDIR) M=$(PWD) clean
	@rm -f *.o *.ko *.mod.c *.mod *.order *.symvers

# Các mục install/uninstall này rất tốt để dọn dẹp
install: all
	@sudo insmod gpu_monitor.ko 2>/dev/null || echo "gpu_monitor skip"
	@sudo insmod perf_counter.ko target_pid=$(PID) 2>/dev/null || echo "perf_counter skip"
	@sudo insmod ram_monitor.ko target_pid=$(PID) 2>/dev/null || echo "ram_monitor skip"
	@sudo insmod rr_scheduler.ko 2>/dev/null || echo "rr_scheduler skip"
	@echo "✓ Modules loaded"

uninstall:
	@sudo rmmod gpu_monitor 2>/dev/null || true
	@sudo rmmod perf_counter 2>/dev/null || true
	@sudo rmmod ram_monitor 2>/dev/null || true
	@sudo rmmod rr_scheduler 2>/dev/null || true
	@echo "✓ Modules unloaded"

status:
	@echo "=== Loaded Modules ==="
	@lsmod | grep -E '(gpu|perf|ram|rr_)' || echo "None"
	@echo "\n=== Proc Files ==="
	@ls -la /proc/ | grep -E '(gpu|perf|ram|rr)' || echo "None"

test:
	@echo "=== RAM Monitor ==="; cat /proc/ram_monitor 2>/dev/null || echo "N/A"
	@echo "\n=== Perf Counter ==="; cat /proc/perf_counter 2>/dev/null || echo "N/A"
	@echo "\n=== RR Scheduler ==="; cat /proc/rr_scheduler 2>/dev/null || echo "N/A"
	@echo "\n=== GPU Monitor ==="; cat /proc/gpu_monitor 2>/dev/null || echo "N/A"