/*
 * scheduler_booster.c — phiên bản không dùng sched_setscheduler
 * → không còn lỗi undefined symbol
 */

#include <linux/module.h>
#include <linux/kernel.h>
#include <linux/proc_fs.h>
#include <linux/uaccess.h>

MODULE_LICENSE("GPL");
MODULE_AUTHOR("Hao");
MODULE_DESCRIPTION("Module nhận TID để user-space boost");

static pid_t last_tid = -1;
static struct proc_dir_entry *proc_entry;

static ssize_t proc_write(struct file *file, const char __user *buffer,
                          size_t count, loff_t *pos)
{
    char kbuf[32];

    if (count >= sizeof(kbuf))
        return -EINVAL;

    if (copy_from_user(kbuf, buffer, count))
        return -EFAULT;

    kbuf[count] = 0;

    if (kstrtoint(kbuf, 10, &last_tid) != 0)
        return -EINVAL;

    printk(KERN_INFO "Booster: nhận TID %d (user-space sẽ boost)\n", last_tid);

    return count;
}

static const struct proc_ops booster_fops = {
    .proc_write = proc_write,
    .proc_lseek = no_llseek,
};

static int __init booster_init(void)
{
    proc_entry = proc_create("scheduler_booster", 0222, NULL, &booster_fops);
    if (!proc_entry)
        return -ENOMEM;

    printk(KERN_INFO "Booster module loaded\n");
    return 0;
}

static void __exit booster_exit(void)
{
    if (proc_entry)
        proc_remove(proc_entry);
    printk(KERN_INFO "Booster module removed\n");
}

module_init(booster_init);
module_exit(booster_exit);
