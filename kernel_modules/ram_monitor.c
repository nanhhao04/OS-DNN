#include <linux/module.h>
#include <linux/kernel.h>
#include <linux/proc_fs.h>
#include <linux/sched/signal.h>
#include <linux/mm.h>
#include <linux/seq_file.h>
#include <linux/sched/mm.h>

MODULE_LICENSE("GPL");

static struct proc_dir_entry *proc_entry;
static pid_t target_pid = 0;

module_param(target_pid, int, 0);
MODULE_PARM_DESC(target_pid, "PID to monitor");

static int ram_show(struct seq_file *m, void *v) {
    struct task_struct *task;
    struct mm_struct *mm;
    unsigned long rss = 0;
    
    if (target_pid == 0) {
        seq_printf(m, "No target PID set\n");
        return 0;
    }
    
    task = pid_task(find_vpid(target_pid), PIDTYPE_PID);
    if (!task) {
        seq_printf(m, "Process not found\n");
        return 0;
    }
    
    mm = get_task_mm(task);
    if (mm) {
        rss = get_mm_rss(mm) << (PAGE_SHIFT - 10);
        seq_printf(m, "PID: %d\n", target_pid);
        seq_printf(m, "RSS: %lu KB\n", rss);
        seq_printf(m, "VMS: %lu KB\n", mm->total_vm << (PAGE_SHIFT - 10));
        mmput(mm);
    }
    
    return 0;
}

static int ram_open(struct inode *inode, struct file *file) {
    return single_open(file, ram_show, NULL);
}

static const struct proc_ops ram_fops = {
    .proc_open = ram_open,
    .proc_read = seq_read,
    .proc_lseek = seq_lseek,
    .proc_release = single_release,
};

static int __init ram_monitor_init(void) {
    proc_entry = proc_create("ram_monitor", 0444, NULL, &ram_fops);
    if (!proc_entry)
        return -ENOMEM;
    printk(KERN_INFO "RAM Monitor loaded\n");
    return 0;
}

static void __exit ram_monitor_exit(void) {
    proc_remove(proc_entry);
    printk(KERN_INFO "RAM Monitor unloaded\n");
}

module_init(ram_monitor_init);
module_exit(ram_monitor_exit);