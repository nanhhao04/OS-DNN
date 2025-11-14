"""""""""
import threading
import time
from collections import deque
from pipeline import LoaderThread, PreprocessThread, InferenceThread, PostprocessThread
import torchvision
import torchvision.transforms as transforms

class RoundRobinScheduler:
    
    
    def __init__(self, time_quantum=0.1):
        self.time_quantum = time_quantum
        self.ready_queue = deque()
        self.lock = threading.Lock()
        self.running = False
        
    def add_thread(self, thread, priority=1):
        
        with self.lock:
            self.ready_queue.append({
                'thread': thread,
                'priority': priority,
                'start_time': None
            })
    
    def schedule(self):
        
        self.running = True
        print("[SCHEDULER] Started Round-Robin scheduling")
        
        while self.running and self.ready_queue:
            with self.lock:
                if not self.ready_queue:
                    break
                    
                task = self.ready_queue.popleft()
                thread = task['thread']
                
                if not thread.is_alive() and not task['start_time']:
                    # Start thread
                    task['start_time'] = time.time()
                    thread.start()
                    print(f"[SCHEDULER] Started thread: {thread.name}")
                
                # Check if thread is still alive
                if thread.is_alive():
                    # Add back to queue for next round
                    self.ready_queue.append(task)
            
            # Time quantum
            time.sleep(self.time_quantum)
        
        print("[SCHEDULER] Finished scheduling")
    
    def stop(self):
        
        self.running = False

# Example usage with pipeline
def run_with_scheduler(model):
    
    
    # Prepare data
    transform = transforms.Compose([transforms.ToTensor()])
    testset = torchvision.datasets.CIFAR10(root='./data', train=False, download=True, transform=transform)
    testset = torch.utils.data.Subset(testset, range(1000))
    
    stop_event = threading.Event()
    
    # Create threads
    loader = LoaderThread(testset, stop_event)
    preprocess = PreprocessThread(stop_event)
    inference = InferenceThread(model, stop_event)
    postprocess = PostprocessThread(stop_event)
    
    # Create scheduler
    scheduler = RoundRobinScheduler(time_quantum=0.05)
    
    # Add threads with priorities
    scheduler.add_thread(loader, priority=1)
    scheduler.add_thread(preprocess, priority=2)
    scheduler.add_thread(inference, priority=3)
    scheduler.add_thread(postprocess, priority=1)
    
    # Run scheduler
    scheduler_thread = threading.Thread(target=scheduler.schedule)
    scheduler_thread.start()
    
    # Wait for all threads
    loader.join()
    preprocess.join()
    inference.join()
    postprocess.join()
    
    scheduler.stop()
    scheduler_thread.join()

"""""""""