import torch
import torchvision
import torchvision.transforms as transforms
import threading
import queue
import time
import numpy as np
import matplotlib.pyplot as plt
from collections import defaultdict
import yaml
# import psutil # Không dùng psutil nữa
import os
import re # Thêm re để phân tích văn bản từ /proc

# ==================== KERNEL MONITOR HELPERS ====================
# Các hàm này đọc và phân tích dữ liệu từ /proc

def read_proc_file(filepath):
    """Hàm trợ giúp để đọc nội dung từ một file trong /proc."""
    try:
        with open(filepath, 'r') as f:
            return f.read()
    except FileNotFoundError:
        # Không in cảnh báo khi không tìm thấy file, vì đây có thể là trường hợp
        # module không được nạp (ví dụ: chạy trên VM)
        return None
    except Exception as e:
        print(f"[Monitor Error] Could not read {filepath}: {e}")
        return None

def parse_proc_data(content):
    """Phân tích nội dung text thô từ /proc thành dictionary."""
    metrics = {}
    if content is None:
        return metrics
    
    for line in content.split('\n'):
        if ':' in line:
            try:
                key, value = line.split(':', 1)
                key = key.strip().lower().replace(' ', '_')
                value = value.strip()
                
                # Trích xuất số từ value (ví dụ: "1234 KB" -> 1234)
                match = re.search(r'^[0-9\.]+', value)
                if match:
                    metrics[key] = float(match.group(0))
            except Exception as e:
                # Không in lỗi phân tích, vì file có thể trống
                pass
                
    return metrics

def get_kernel_metrics():
    """Thu thập tất cả số liệu từ các module kernel."""
    all_metrics = {}
    
    # 1. RAM Monitor
    ram_content = read_proc_file("/proc/ram_monitor")
    ram_metrics = parse_proc_data(ram_content)
    if 'rss' in ram_metrics:
        all_metrics['ram_rss_kb'] = ram_metrics['rss']
    
    # 2. Perf Counter
    perf_content = read_proc_file("/proc/perf_counter")
    perf_metrics = parse_proc_data(perf_content)
    if 'page_faults' in perf_metrics:
        all_metrics['page_faults'] = perf_metrics['page_faults']
    
    # 3. GPU Monitor
    gpu_content = read_proc_file("/proc/gpu_monitor")
    gpu_metrics = parse_proc_data(gpu_content)
    if 'gpu_load' in gpu_metrics:
        all_metrics['gpu_load_percent'] = gpu_metrics['gpu_load']
    if 'temperature' in gpu_metrics:
        all_metrics['gpu_temp_c'] = gpu_metrics['temperature']
        
    return all_metrics

# ==================== CONFIGURATION ====================
class Config:
    def __init__(self):
        self.batch_size = 32
        self.num_workers = 2
        self.queue_size = 10
        self.device = 'cuda' if torch.cuda.is_available() else 'cpu'
        self.data_path = './data'
        self.use_gpu = torch.cuda.is_available()

config = Config()

# ==================== SHARED QUEUES ====================
load_queue = queue.Queue(maxsize=config.queue_size)
preprocess_queue = queue.Queue(maxsize=config.queue_size)
inference_queue = queue.Queue(maxsize=config.queue_size)

# ==================== METRICS COLLECTION ====================
metrics = defaultdict(list)
metrics_lock = threading.Lock()

def log_metric(name, value):
    with metrics_lock:
        metrics[name].append(value)

# ==================== THREAD 1: DATA LOADER ====================
class LoaderThread(threading.Thread):
    def __init__(self, dataset, stop_event):
        super().__init__()
        self.dataset = dataset
        self.stop_event = stop_event
        self.daemon = True
        
    def run(self):
        print("[LOADER] Started")
        for idx in range(len(self.dataset)):
            if self.stop_event.is_set():
                break
                
            start_time = time.time()
            image, label = self.dataset[idx]
            load_time = time.time() - start_time
            
            load_queue.put((image, label, idx))
            log_metric('load_time', load_time)
            
            if idx % 100 == 0:
                print(f"[LOADER] Loaded {idx}/{len(self.dataset)}")
        
        load_queue.put(None)  # Sentinel
        print("[LOADER] Finished")

# ==================== THREAD 2: PREPROCESSOR ====================
class PreprocessThread(threading.Thread):
    def __init__(self, stop_event):
        super().__init__()
        self.stop_event = stop_event
        self.daemon = True
        self.transform = transforms.Compose([
            transforms.Normalize((0.5, 0.5, 0.5), (0.5, 0.5, 0.5))
        ])
        
    def run(self):
        print("[PREPROCESS] Started")
        batch_images = []
        batch_labels = []
        batch_indices = []
        
        while not self.stop_event.is_set():
            try:
                item = load_queue.get(timeout=1)
                if item is None:  # Sentinel
                    if batch_images:
                        self._send_batch(batch_images, batch_labels, batch_indices)
                    preprocess_queue.put(None)
                    break
                
                image, label, idx = item
                start_time = time.time()
                
                # Normalize
                image = self.transform(image)
                batch_images.append(image)
                batch_labels.append(label)
                batch_indices.append(idx)
                
                preprocess_time = time.time() - start_time
                log_metric('preprocess_time', preprocess_time)
                
                # Send batch when ready
                if len(batch_images) >= config.batch_size:
                    self._send_batch(batch_images, batch_labels, batch_indices)
                    batch_images = []
                    batch_labels = []
                    batch_indices = []
                    
            except queue.Empty:
                continue
        
        print("[PREPROCESS] Finished")
    
    def _send_batch(self, images, labels, indices):
        batch = torch.stack(images)
        labels_tensor = torch.tensor(labels)
        preprocess_queue.put((batch, labels_tensor, indices))

# ==================== THREAD 3: INFERENCE ====================
class InferenceThread(threading.Thread):
    def __init__(self, model, stop_event):
        super().__init__()
        self.model = model
        self.stop_event = stop_event
        self.daemon = True
        
    def register_with_kernel_booster(self):
        # Lấy TID (Thread ID) của CHÍNH LUỒNG NÀY
        tid = threading.get_ident() 
        try:
            with open("/proc/scheduler_booster", "w") as f:
                f.write(str(tid))
            print(f"[INFERENCE] Đã đăng ký TID {tid} với Kernel Booster.")
        except Exception as e:
            # Có thể module chưa được nạp, hoặc không có quyền
            print(f"[INFERENCE] Cảnh báo: Không thể đăng ký với Kernel Booster: {e}")

    def run(self):
        # HÀNH ĐỘNG CHÍNH: Đăng ký ngay khi bắt đầu
        self.register_with_kernel_booster() 
        
        print(f"[INFERENCE] Started on {config.device}")
        self.model.eval()
        
        with torch.no_grad():
            while not self.stop_event.is_set():
                try:
                    item = preprocess_queue.get(timeout=1) # <- Đây là lúc nó BLOCK (nghỉ)
                    if item is None:
                        break
                    
                    batch, labels, indices = item
                    batch = batch.to(config.device)
                    
                    start_time = time.time()
                    
                    # === KERNEL MONITORING ===
                    # Thu thập số liệu từ kernel TRƯỚC khi suy luận
                    k_metrics = get_kernel_metrics()
                    if 'ram_rss_kb' in k_metrics:
                        log_metric('ram_rss_kb', k_metrics['ram_rss_kb'])
                    if 'page_faults' in k_metrics:
                        log_metric('page_faults', k_metrics['page_faults'])
                    if 'gpu_load_percent' in k_metrics:
                        log_metric('gpu_load_percent', k_metrics['gpu_load_percent'])
                    if 'gpu_temp_c' in k_metrics:
                        log_metric('gpu_temp_c', k_metrics['gpu_temp_c'])
                    # ===========================
                    
                    outputs = self.model(batch)
                    _, predicted = torch.max(outputs, 1)
                    
                    inference_time = time.time() - start_time
                    log_metric('inference_time', inference_time)
                    
                    inference_queue.put((predicted.cpu(), labels, indices))
                    
                except queue.Empty:
                    continue
        
        print("[INFERENCE] Finished")

# ==================== THREAD 4: POSTPROCESSOR ====================
class PostprocessThread(threading.Thread):
    def __init__(self, stop_event):
        super().__init__()
        self.stop_event = stop_event
        self.daemon = True
        self.correct = 0
        self.total = 0
        
    def run(self):
        print("[POSTPROCESS] Started")
        
        while not self.stop_event.is_set():
            try:
                item = inference_queue.get(timeout=1)
                if item is None:  # Sentinel
                    break
                
                predicted, labels, indices = item
                
                start_time = time.time()
                
                # Calculate accuracy
                self.correct += (predicted == labels).sum().item()
                self.total += labels.size(0)
                
                postprocess_time = time.time() - start_time
                log_metric('postprocess_time', postprocess_time)
                
                if self.total > 0 and self.total % (100 // config.batch_size) == 0:
                    acc = 100 * self.correct / self.total
                    print(f"[POSTPROCESS] Processed {self.total} samples, Accuracy: {acc:.2f}%")
                    
            except queue.Empty:
                continue
        
        accuracy = 100 * self.correct / self.total if self.total > 0 else 0
        print(f"[POSTPROCESS] Final Accuracy: {accuracy:.2f}%")
        log_metric('final_accuracy', accuracy)
        
        # Generate plots
        self._plot_metrics()
        
    def _plot_metrics(self):
        print("[POSTPROCESS] Generating plots...")
        # Tăng số lượng biểu đồ
        fig, axes = plt.subplots(3, 2, figsize=(15, 15))
        
        # --- CÁC BIỂU ĐỒ NÀY LUÔN HOẠT ĐỘNG ---

        # Plot 1: Processing times
        if 'load_time' in metrics:
            axes[0, 0].plot(metrics['load_time'], label='Load', alpha=0.7)
            axes[0, 0].plot(metrics['preprocess_time'], label='Preprocess', alpha=0.7)
            axes[0, 0].plot(metrics['inference_time'], label='Inference', alpha=0.7)
            axes[0, 0].set_title('Processing Time per Stage')
            axes[0, 0].set_xlabel('Sample')
            axes[0, 0].set_ylabel('Time (s)')
            axes[0, 0].legend()
            axes[0, 0].grid(True)
        
        # Plot 2: RAM Usage (từ Kernel)
        if 'ram_rss_kb' in metrics and metrics['ram_rss_kb']:
            axes[0, 1].plot(metrics['ram_rss_kb'])
            axes[0, 1].set_title('RAM Usage (RSS) During Inference (from Kernel)')
            axes[0, 1].set_xlabel('Batch')
            axes[0, 1].set_ylabel('RAM (KB)')
            axes[0, 1].grid(True)
        else:
            axes[0, 1].text(0.5, 0.5, 'RAM Data (Kernel) N/A', horizontalalignment='center', verticalalignment='center')
        
        # Plot 3: Average times
        avg_times = {
            'Load': np.mean(metrics.get('load_time', [0])),
            'Preprocess': np.mean(metrics.get('preprocess_time', [0])),
            'Inference': np.mean(metrics.get('inference_time', [0])),
            'Postprocess': np.mean(metrics.get('postprocess_time', [0]))
        }
        axes[1, 0].bar(avg_times.keys(), avg_times.values())
        axes[1, 0].set_title('Average Time per Stage')
        axes[1, 0].set_ylabel('Time (s)')
        axes[1, 0].grid(True)

        # Plot 6: Page Faults (từ Kernel)
        if 'page_faults' in metrics and metrics['page_faults']:
            axes[2, 1].plot(metrics['page_faults'], color='purple')
            axes[2, 1].set_title('Page Faults (from Kernel)')
            axes[2, 1].set_xlabel('Batch')
            axes[2, 1].set_ylabel('Total Page Faults')
            axes[2, 1].grid(True)
        else:
            axes[2, 1].text(0.5, 0.5, 'Page Fault Data (Kernel) N/A', horizontalalignment='center', verticalalignment='center')

        # --- CÁC BIỂU ĐỒ CHỈ HOẠT ĐỘNG KHI CÓ GPU (JETSON) ---
        
        # Plot 4: GPU Load (từ Kernel)
        # SỬA Ở ĐÂY: Thêm kiểm tra `and metrics['gpu_load_percent']`
        if 'gpu_load_percent' in metrics and metrics['gpu_load_percent']:
            axes[1, 1].plot(metrics['gpu_load_percent'], color='red')
            axes[1, 1].set_title('GPU Load (from Kernel)')
            axes[1, 1].set_xlabel('Batch')
            axes[1, 1].set_ylabel('Load (%)')
            axes[1, 1].grid(True)
        else:
            # Nếu không có data (ví dụ: chạy trên VM), vẽ chữ thay thế
            axes[1, 1].text(0.5, 0.5, 'GPU Load Data N/A', horizontalalignment='center', verticalalignment='center')
            
        # Plot 5: GPU Temp (từ Kernel)
        # SỬA Ở ĐÂY: Thêm kiểm tra `and metrics['gpu_temp_c']`
        if 'gpu_temp_c' in metrics and metrics['gpu_temp_c']:
            axes[2, 0].plot(metrics['gpu_temp_c'], color='orange')
            axes[2, 0].set_title('GPU Temperature (from Kernel)')
            axes[2, 0].set_xlabel('Batch')
            axes[2, 0].set_ylabel('Temp (°C)')
            axes[2, 0].grid(True)
        else:
            # Nếu không có data, vẽ chữ thay thế
            axes[2, 0].text(0.5, 0.5, 'GPU Temp Data N/A', horizontalalignment='center', verticalalignment='center')

        plt.tight_layout()
        plt.savefig('pipeline_metrics.png', dpi=300)
        print("[POSTPROCESS] Plots saved to pipeline_metrics.png")

# ==================== MAIN PIPELINE ====================
def run_pipeline(model, mode='parallel'):
    """
    mode: 'sequential', 'parallel', or 'gpu'
    """
    print(f"\n{'='*60}")
    print(f"Running Pipeline in {mode.upper()} mode")
    print(f"{'='*60}\n")
    
    # Xóa metrics cũ cho mỗi lần chạy
    global metrics
    metrics = defaultdict(list)
    
    # Load CIFAR-10
    transform = transforms.Compose([transforms.ToTensor()])
    testset = torchvision.datasets.CIFAR10(
        root=config.data_path, 
        train=False,
        download=True, 
        transform=transform
    )
    
    # Giới hạn dataset để test nhanh
    testset_size = min(1000, len(testset))
    testset = torch.utils.data.Subset(testset, range(testset_size))
    print(f"Using a subset of {testset_size} images for testing.")
    
    stop_event = threading.Event()
    start_time = time.time()
    
    if mode == 'sequential':
        # Sequential execution
        run_sequential(model, testset)
    else:
        # Parallel execution
        loader_thread = LoaderThread(testset, stop_event)
        preprocess_thread = PreprocessThread(stop_event)
        inference_thread = InferenceThread(model, stop_event)
        postprocess_thread = PostprocessThread(stop_event)
        
        # Start all threads
        loader_thread.start()
        preprocess_thread.start()
        inference_thread.start()
        postprocess_thread.start()
        
        # Wait for completion
        loader_thread.join()
        preprocess_thread.join()
        inference_thread.join()
        postprocess_thread.join()
    
    total_time = time.time() - start_time
    print(f"\n{'='*60}")
    print(f"Total Pipeline Time: {total_time:.2f}s")
    print(f"{'='*60}\n")
    
    return total_time

def run_sequential(model, dataset):
    """Sequential baseline"""
    model.eval()
    correct = 0
    total = 0
    
    transform = transforms.Normalize((0.5, 0.5, 0.5), (0.5, 0.5, 0.5))
    
    with torch.no_grad():
        for idx in range(len(dataset)):
            image, label = dataset[idx]
            
            # Thu thập số liệu kernel
            k_metrics = get_kernel_metrics()
            if 'ram_rss_kb' in k_metrics:
                log_metric('ram_rss_kb', k_metrics['ram_rss_kb'])
            if 'page_faults' in k_metrics:
                log_metric('page_faults', k_metrics['page_faults'])
            
            image = transform(image).unsqueeze(0).to(config.device)
            
            output = model(image)
            _, predicted = torch.max(output, 1)
            
            total += 1
            correct += (predicted.item() == label)
            
            if idx % 100 == 0:
                print(f"[SEQUENTIAL] Processed {idx}/{len(dataset)}")
    
    accuracy = 100 * correct / total if total > 0 else 0
    print(f"[SEQUENTIAL] Final Accuracy: {accuracy:.2f}%")
    
    # Vẽ biểu đồ cho sequential mode
    postprocess_thread = PostprocessThread(threading.Event())
    postprocess_thread._plot_metrics()


if __name__ == "__main__":
    # File này có thể tự chạy để debug pipeline
    # Nhưng file chính để chạy benchmark là 'benchmark.py'
    
    from vgg16_model import VGG16
    
    print("--- DEBUG MODE (Running pipeline.py directly) ---")
    
    # Load model
    print("Loading VGG16 model...")
    model = VGG16(num_classes=10)
    
    # Test Sequential
    print("\n" + "="*60)
    print("TEST 1: SEQUENTIAL MODE")
    print("="*60)
    config.device = 'cpu'
    model = model.to('cpu')
    run_pipeline(model, mode='sequential')
    
    # Test Parallel (CPU)
    print("\n" + "="*60)
    print("TEST 2: PARALLEL MODE (CPU)")
    print("="*60)
    config.device = 'cpu'
    model = model.to('cpu')
    run_pipeline(model, mode='parallel')
    
    # Test GPU (if available)
    if torch.cuda.is_available():
        print("\n" + "="*60)
        print("TEST 3: PARALLEL MODE (GPU)")
        print("="*60)
        config.device = 'cuda'
        model = model.to('cuda')
        run_pipeline(model, mode='parallel')

    print("\n--- DEBUG MODE Finished ---")
    print("Để chạy benchmark đầy đủ, hãy chạy file 'benchmark.py'")