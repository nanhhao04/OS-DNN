#include <linux/module.h>
#include <linux/kernel.h>
#include <linux/proc_fs.h>
#include <linux/sched.h> // Cần cho sched_setscheduler
#include <linux/sched/task.h> // Cần cho pid_task
#include <linux/uaccess.h> // Cần cho copy_from_user

static struct proc_dir_entry *proc_entry;

// Hàm này được gọi khi Python ghi vào file /proc
static ssize_t proc_write(struct file *file, const char __user *buffer, size_t count, loff_t *ppos) {
    char kbuf[32];
    pid_t tid; // TID trong Linux cũng được coi là PID
    struct task_struct *task;
    struct sched_param param;

    if (count > sizeof(kbuf) - 1)
        return -EINVAL;

    if (copy_from_user(kbuf, buffer, count))
        return -EFAULT;

    kbuf[count] = '\0';
    
    // 1. Lấy TID từ Python
    if (kstrtoint(kbuf, 10, &tid) != 0)
        return -EINVAL;

    rcu_read_lock(); // Cần thiết khi tìm task
    
    // 2. Tìm cấu trúc task (task_struct) của TID đó
    task = pid_task(find_vpid(tid), PIDTYPE_PID);
    if (!task) {
        rcu_read_unlock();
        printk(KERN_INFO "Booster: Không tìm thấy TID %d\n", tid);
        return -ESRCH;
    }
    
    // 3. Đặt chính sách lập lịch
    // Đặt ưu tiên FIFO cao nhất (99)
    param.sched_priority = 99; 
    
    // HÀNH ĐỘNG CHÍNH: Thay đổi bộ lập lịch!
    if (sched_setscheduler(task, SCHED_FIFO, &param) != 0) {
        rcu_read_unlock();
        printk(KERN_INFO "Booster: Không thể set SCHED_FIFO cho TID %d\n", tid);
        return -EPERM;
    }

    rcu_read_unlock();
    printk(KERN_INFO "Booster: ĐÃ TĂNG ƯU TIÊN cho TID %d!\n", tid);

    return count;
}

// Định nghĩa file /proc là có thể ghi
static const struct proc_ops booster_fops = {
    .proc_write = proc_write,
};

static int __init booster_init(void) {
    proc_entry = proc_create("scheduler_booster", 0222, NULL, &booster_fops); // 0222 = write-only
    if (!proc_entry)
        return -ENOMEM;
    printk(KERN_INFO "Scheduler Booster: Module đã tải, chờ TID tại /proc/scheduler_booster\n");
    return 0;
}
// ... (phần exit để xóa proc_entry)