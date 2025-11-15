#include <linux/module.h>
#include <linux/kernel.h>
#include <linux/proc_fs.h>
#include <linux/seq_file.h>
#include <linux/sched.h>
#include <linux/kthread.h>
#include <linux/delay.h>

MODULE_LICENSE("GPL");
MODULE_AUTHOR("Your Name");
MODULE_DESCRIPTION("Round-Robin Scheduler Monitor");

#define MAX_THREADS 10
#define TIME_QUANTUM_MS 100

static struct proc_dir_entry *proc_entry;
static struct task_struct *monitor_thread;
static bool running = false;

// Thread tracking structure
// SỬA LỖI: Đổi tên struct 'thread_info' thành 'rr_thread_info'
// để tránh xung đột với struct 'thread_info' của kernel.
struct rr_thread_info {
    pid_t pid;
    unsigned long exec_time;      // Total execution time
    unsigned long wait_time;      // Total wait time
    unsigned long turnaround_time;
    int context_switches;
    bool active;
};

// SỬA LỖI: Sử dụng tên struct mới
static struct rr_thread_info threads[MAX_THREADS];
static int thread_count = 0;
static DEFINE_SPINLOCK(thread_lock);

// Add thread to monitor
static int add_thread(pid_t pid) {
    unsigned long flags;
    
    spin_lock_irqsave(&thread_lock, flags);
    
    if (thread_count >= MAX_THREADS) {
        spin_unlock_irqrestore(&thread_lock, flags);
        return -ENOMEM;
    }
    
    threads[thread_count].pid = pid;
    threads[thread_count].exec_time = 0;
    threads[thread_count].wait_time = 0;
    threads[thread_count].turnaround_time = 0;
    threads[thread_count].context_switches = 0;
    threads[thread_count].active = true;
    thread_count++;
    
    spin_unlock_irqrestore(&thread_lock, flags);
    
    printk(KERN_INFO "RR_Scheduler: Added PID %d\n", pid);
    return 0;
}

// Monitor thread function
static int monitor_function(void *data) {
    struct task_struct *task;
    int i;
    unsigned long flags;
    
    printk(KERN_INFO "RR_Scheduler: Monitor thread started\n");
    
    while (!kthread_should_stop() && running) {
        spin_lock_irqsave(&thread_lock, flags);
        
        for (i = 0; i < thread_count; i++) {
            if (!threads[i].active)
                continue;
                
            task = pid_task(find_vpid(threads[i].pid), PIDTYPE_PID);
            
            if (!task) {
                threads[i].active = false;
                continue;
            }
            
            // Update execution time (simplified)
            threads[i].exec_time += TIME_QUANTUM_MS;
            
            // Count context switches
            threads[i].context_switches = task->nvcsw + task->nivcsw;
        }
        
        spin_unlock_irqrestore(&thread_lock, flags);
        
        msleep(TIME_QUANTUM_MS);
    }
    
    printk(KERN_INFO "RR_Scheduler: Monitor thread stopped\n");
    return 0;
}

// Proc file show function
static int rr_show(struct seq_file *m, void *v) {
    int i;
    unsigned long flags;
    
    seq_printf(m, "Round-Robin Scheduler Statistics\n");
    seq_printf(m, "=================================\n");
    seq_printf(m, "Time Quantum: %d ms\n", TIME_QUANTUM_MS);
    seq_printf(m, "Active Threads: %d\n\n", thread_count);
    
    seq_printf(m, "%-8s %-12s %-12s %-15s\n", 
               "PID", "ExecTime(ms)", "CtxSwitches", "Status");
    seq_printf(m, "%-8s %-12s %-12s %-15s\n", 
               "---", "-----------", "-----------", "------");
    
    spin_lock_irqsave(&thread_lock, flags);
    
    for (i = 0; i < thread_count; i++) {
        seq_printf(m, "%-8d %-12lu %-12d %-15s\n",
                   threads[i].pid,
                   threads[i].exec_time,
                   threads[i].context_switches,
                   threads[i].active ? "Active" : "Inactive");
    }
    
    spin_unlock_irqrestore(&thread_lock, flags);
    
    return 0;
}

// Proc file write function to add PIDs
static ssize_t rr_write(struct file *file, const char __user *buffer,
                        size_t count, loff_t *ppos) {
    char input[32];
    pid_t pid;
    
    if (count >= sizeof(input))
        return -EINVAL;
    
    if (copy_from_user(input, buffer, count))
        return -EFAULT;
    
    input[count] = '\0';
    
    if (kstrtoint(input, 10, &pid) == 0) {
        add_thread(pid);
    }
    
    return count;
}

static int rr_open(struct inode *inode, struct file *file) {
    return single_open(file, rr_show, NULL);
}

static const struct proc_ops rr_fops = {
    .proc_open = rr_open,
    .proc_read = seq_read,
    .proc_write = rr_write,
    .proc_lseek = seq_lseek,
    .proc_release = single_release,
};

static int __init rr_scheduler_init(void) {
    proc_entry = proc_create("rr_scheduler", 0666, NULL, &rr_fops);
    if (!proc_entry)
        return -ENOMEM;
    
    running = true;
    monitor_thread = kthread_run(monitor_function, NULL, "rr_monitor");
    if (IS_ERR(monitor_thread)) {
        proc_remove(proc_entry);
        return PTR_ERR(monitor_thread);
    }
    
    printk(KERN_INFO "RR_Scheduler: Module loaded\n");
    return 0;
}

static void __exit rr_scheduler_exit(void) {
    running = false;
    if (monitor_thread)
        kthread_stop(monitor_thread);
    
    proc_remove(proc_entry);
    printk(KERN_INFO "RR_Scheduler: Module unloaded\n");
}

module_init(rr_scheduler_init);
module_exit(rr_scheduler_exit);