#include <linux/module.h>
#include <linux/kernel.h>
#include <linux/proc_fs.h>
#include <linux/seq_file.h>
#include <linux/sched.h>
#include <linux/sched/signal.h>
#include <linux/time.h>

MODULE_LICENSE("GPL");
MODULE_AUTHOR("Your Name");
MODULE_DESCRIPTION("Performance Counter for ML Pipeline");

static struct proc_dir_entry *proc_entry;
static pid_t target_pid = 0;
module_param(target_pid, int, 0);

// Performance counters
struct perf_counters {
    unsigned long cpu_time;           // CPU time used (jiffies)
    unsigned long user_time;          // User mode time
    unsigned long system_time;        // Kernel mode time
    unsigned long voluntary_switches; // Voluntary context switches
    unsigned long involuntary_switches; // Involuntary context switches
    unsigned long page_faults;        // Page faults
    unsigned long io_read_bytes;      // Bytes read from disk
    unsigned long io_write_bytes;     // Bytes written to disk
};

static void get_perf_counters(struct task_struct *task, struct perf_counters *counters) {
    if (!task || !counters)
        return;
    
    counters->user_time = task->utime;
    counters->system_time = task->stime;
    counters->cpu_time = task->utime + task->stime;
    counters->voluntary_switches = task->nvcsw;
    counters->involuntary_switches = task->nivcsw;
    counters->page_faults = task->maj_flt + task->min_flt;
    
    // IO stats (simplified)
    counters->io_read_bytes = 0;
    counters->io_write_bytes = 0;
}

static int perf_show(struct seq_file *m, void *v) {
    struct task_struct *task;
    struct perf_counters counters;
    
    if (target_pid == 0) {
        seq_printf(m, "No target PID set\n");
        return 0;
    }
    
    task = pid_task(find_vpid(target_pid), PIDTYPE_PID);
    if (!task) {
        seq_printf(m, "Process not found\n");
        return 0;
    }
    
    get_perf_counters(task, &counters);
    
    seq_printf(m, "Performance Counters for PID %d\n", target_pid);
    seq_printf(m, "==================================\n");
    seq_printf(m, "Process Name:         %s\n", task->comm);
    seq_printf(m, "CPU Time:             %lu jiffies\n", counters.cpu_time);
    seq_printf(m, "User Time:            %lu jiffies\n", counters.user_time);
    seq_printf(m, "System Time:          %lu jiffies\n", counters.system_time);
    seq_printf(m, "Voluntary Switches:   %lu\n", counters.voluntary_switches);
    seq_printf(m, "Involuntary Switches: %lu\n", counters.involuntary_switches);
    seq_printf(m, "Page Faults:          %lu\n", counters.page_faults);
    seq_printf(m, "State:                %ld\n", task->__state);
    
    return 0;
}

static int perf_open(struct inode *inode, struct file *file) {
    return single_open(file, perf_show, NULL);
}

static const struct proc_ops perf_fops = {
    .proc_open = perf_open,
    .proc_read = seq_read,
    .proc_lseek = seq_lseek,
    .proc_release = single_release,
};

static int __init perf_counter_init(void) {
    proc_entry = proc_create("perf_counter", 0444, NULL, &perf_fops);
    if (!proc_entry)
        return -ENOMEM;
    
    printk(KERN_INFO "Performance Counter: Module loaded (PID: %d)\n", target_pid);
    return 0;
}

static void __exit perf_counter_exit(void) {
    proc_remove(proc_entry);
    printk(KERN_INFO "Performance Counter: Module unloaded\n");
}

module_init(perf_counter_init);
module_exit(perf_counter_exit);