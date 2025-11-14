import torch
from vgg16_model import VGG16
from pipeline import run_pipeline, config
import matplotlib.pyplot as plt
import time

def compare_all_modes():
    """Compare sequential vs parallel vs GPU"""
    model = VGG16(num_classes=10)
    
    results = {}
    
    # Test Sequential
    print("\n" + "="*60)
    print("TEST 1: SEQUENTIAL MODE")
    print("="*60)
    config.device = 'cpu'
    model = model.to('cpu')
    results['sequential'] = run_pipeline(model, mode='sequential')
    
    # Test Parallel (CPU)
    print("\n" + "="*60)
    print("TEST 2: PARALLEL MODE (CPU)")
    print("="*60)
    config.device = 'cpu'
    model = model.to('cpu')
    results['parallel_cpu'] = run_pipeline(model, mode='parallel')
    
    # Test GPU (if available)
    if torch.cuda.is_available():
        print("\n" + "="*60)
        print("TEST 3: PARALLEL MODE (GPU)")
        print("="*60)
        config.device = 'cuda'
        model = model.to('cuda')
        results['parallel_gpu'] = run_pipeline(model, mode='parallel')
    
    # Plot comparison
    plt.figure(figsize=(10, 6))
    plt.bar(results.keys(), results.values())
    plt.title('Pipeline Performance Comparison')
    plt.ylabel('Time (seconds)')
    plt.xlabel('Mode')
    plt.xticks(rotation=45)
    plt.grid(axis='y')
    plt.tight_layout()
    plt.savefig('benchmark_comparison.png', dpi=300)
    
    print("\n" + "="*60)
    print("BENCHMARK RESULTS")
    print("="*60)
    for mode, time_taken in results.items():
        print(f"{mode:20s}: {time_taken:6.2f}s")
    
    if 'sequential' in results and 'parallel_cpu' in results:
        speedup = results['sequential'] / results['parallel_cpu']
        print(f"\nSpeedup (CPU Parallel vs Sequential): {speedup:.2f}x")
    
    if 'parallel_cpu' in results and 'parallel_gpu' in results:
        speedup = results['parallel_cpu'] / results['parallel_gpu']
        print(f"Speedup (GPU vs CPU): {speedup:.2f}x")

if __name__ == "__main__":
    compare_all_modes()