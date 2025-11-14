#include <linux/module.h>
#include <linux/kernel.h>
#include <linux/proc_fs.h>
#include <linux/seq_file.h>
#include <linux/slab.h>
#include <linux/fs.h>

MODULE_LICENSE("GPL");
MODULE_AUTHOR("Your Name");
MODULE_DESCRIPTION("Jetson GPU Monitor");

static struct proc_dir_entry *proc_entry;

// GPU stats structure
struct gpu_stats {
    unsigned long gpu_freq;       // GPU frequency (MHz)
    unsigned int gpu_load;        // GPU utilization (%)
    unsigned long mem_used;       // Memory used (KB)
    unsigned long mem_total;      // Total memory (KB)
    unsigned int temperature;     // Temperature (C)
};

static struct gpu_stats current_stats;

// Read GPU frequency from sysfs
static unsigned long read_gpu_freq(void) {
    struct file *fp;
    char buf[32];
    unsigned long freq = 0;
    loff_t pos = 0;
    
    // Path for Jetson GPU frequency
    fp = filp_open("/sys/kernel/debug/bpmp/debug/clk/gpu/rate", O_RDONLY, 0);
    if (IS_ERR(fp))
        return 0;
    
    kernel_read(fp, buf, sizeof(buf) - 1, &pos);
    buf[sizeof(buf) - 1] = '\0';
    
    kstrtoul(buf, 10, &freq);
    filp_close(fp, NULL);
    
    return freq / 1000000; // Convert to MHz
}

// Read GPU load
static unsigned int read_gpu_load(void) {
    struct file *fp;
    char buf[32];
    unsigned int load = 0;
    loff_t pos = 0;
    
    // Path for Jetson GPU load
    fp = filp_open("/sys/devices/gpu.0/load", O_RDONLY, 0);
    if (IS_ERR(fp))
        return 0;
    
    kernel_read(fp, buf, sizeof(buf) - 1, &pos);
    buf[sizeof(buf) - 1] = '\0';
    
    kstrtouint(buf, 10, &load);
    filp_close(fp, NULL);
    
    return load / 10; // Convert to percentage
}

// Read GPU temperature
static unsigned int read_gpu_temp(void) {
    struct file *fp;
    char buf[32];
    unsigned int temp = 0;
    loff_t pos = 0;
    
    fp = filp_open("/sys/devices/virtual/thermal/thermal_zone0/temp", O_RDONLY, 0);
    if (IS_ERR(fp))
        return 0;
    
    kernel_read(fp, buf, sizeof(buf) - 1, &pos);
    buf[sizeof(buf) - 1] = '\0';
    
    kstrtouint(buf, 10, &temp);
    filp_close(fp, NULL);
    
    return temp / 1000; // Convert to Celsius
}

// Update GPU stats
static void update_gpu_stats(void) {
    current_stats.gpu_freq = read_gpu_freq();
    current_stats.gpu_load = read_gpu_load();
    current_stats.temperature = read_gpu_temp();
    
    // Note: Memory stats would require CUDA/nvml access
    current_stats.mem_used = 0;
    current_stats.mem_total = 0;
}

static int gpu_show(struct seq_file *m, void *v) {
    update_gpu_stats();
    
    seq_printf(m, "Jetson GPU Statistics\n");
    seq_printf(m, "=====================\n");
    seq_printf(m, "GPU Frequency:    %lu MHz\n", current_stats.gpu_freq);
    seq_printf(m, "GPU Load:         %u%%\n", current_stats.gpu_load);
    seq_printf(m, "Temperature:      %u°C\n", current_stats.temperature);
    seq_printf(m, "Memory Used:      %lu KB\n", current_stats.mem_used);
    seq_printf(m, "Memory Total:     %lu KB\n", current_stats.mem_total);
    
    return 0;
}

static int gpu_open(struct inode *inode, struct file *file) {
    return single_open(file, gpu_show, NULL);
}

static const struct proc_ops gpu_fops = {
    .proc_open = gpu_open,
    .proc_read = seq_read,
    .proc_lseek = seq_lseek,
    .proc_release = single_release,
};

static int __init gpu_monitor_init(void) {
    proc_entry = proc_create("gpu_monitor", 0444, NULL, &gpu_fops);
    if (!proc_entry)
        return -ENOMEM;
    
    printk(KERN_INFO "GPU Monitor: Module loaded\n");
    return 0;
}

static void __exit gpu_monitor_exit(void) {
    proc_remove(proc_entry);
    printk(KERN_INFO "GPU Monitor: Module unloaded\n");
}

module_init(gpu_monitor_init);
module_exit(gpu_monitor_exit);