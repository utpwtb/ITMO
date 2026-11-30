/*The xv6 software is:

Copyright (c) 2006-2024 Frans Kaashoek, Robert Morris, Russ Cox,
                        Massachusetts Institute of Technology

Permission is hereby granted, free of charge, to any person obtaining
a copy of this software and associated documentation files (the
"Software"), to deal in the Software without restriction, including
without limitation the rights to use, copy, modify, merge, publish,
distribute, sublicense, and/or sell copies of the Software, and to
permit persons to whom the Software is furnished to do so, subject to
the following conditions:

The above copyright notice and this permission notice shall be
included in all copies or substantial portions of the Software.

THE SOFTWARE IS PROVIDED "AS IS", WITHOUT WARRANTY OF ANY KIND,
EXPRESS OR IMPLIED, INCLUDING BUT NOT LIMITED TO THE WARRANTIES OF
MERCHANTABILITY, FITNESS FOR A PARTICULAR PURPOSE AND
NONINFRINGEMENT. IN NO EVENT SHALL THE AUTHORS OR COPYRIGHT HOLDERS BE
LIABLE FOR ANY CLAIM, DAMAGES OR OTHER LIABILITY, WHETHER IN AN ACTION
OF CONTRACT, TORT OR OTHERWISE, ARISING FROM, OUT OF OR IN CONNECTION
WITH THE SOFTWARE OR THE USE OR OTHER DEALINGS IN THE SOFTWARE.

*/
const source = {
  "user/sh.c:runcmd": {
    "code": "void\nruncmd(struct cmd *cmd)\n{\n  int p[2];\n  struct backcmd *bcmd;\n  struct execcmd *ecmd;\n  struct listcmd *lcmd;\n  struct pipecmd *pcmd;\n  struct redircmd *rcmd;\n\n  if (cmd == 0)\n    exit(1);\n\n  switch (cmd->type) {\n  default:\n    panic(\"runcmd\");\n\n  case EXEC:\n    ecmd = (struct execcmd *)cmd;\n    if (ecmd->argv[0] == 0)\n      exit(1);\n    exec(ecmd->argv[0], ecmd->argv);\n    fprintf(2, \"exec %s failed\\n\", ecmd->argv[0]);\n    break;\n\n  case REDIR:\n    rcmd = (struct redircmd *)cmd;\n    close(rcmd->fd);\n    if (open(rcmd->file, rcmd->mode) < 0) {\n      fprintf(2, \"open %s failed\\n\", rcmd->file);\n      exit(1);\n    }\n    runcmd(rcmd->cmd);\n    break;\n\n  case LIST:\n    lcmd = (struct listcmd *)cmd;\n    if (fork1() == 0)\n      runcmd(lcmd->left);\n    wait(0);\n    runcmd(lcmd->right);\n    break;\n\n  case PIPE:\n    pcmd = (struct pipecmd *)cmd;\n    if (pipe(p) < 0)\n      panic(\"pipe\");\n    if (fork1() == 0) {\n      close(1);\n      dup(p[1]);\n      close(p[0]);\n      close(p[1]);\n      runcmd(pcmd->left);\n    }\n    if (fork1() == 0) {\n      close(0);\n      dup(p[0]);\n      close(p[0]);\n      close(p[1]);\n      runcmd(pcmd->right);\n    }\n    close(p[0]);\n    close(p[1]);\n    wait(0);\n    wait(0);\n    break;\n\n  case BACK:\n    bcmd = (struct backcmd *)cmd;\n    if (fork1() == 0)\n      runcmd(bcmd->cmd);\n    break;\n  }\n  exit(0);\n}",
    "start": 58
  },
  "kernel/file.c:filewrite": {
    "code": "int\nfilewrite(struct file *f, uint64 addr, int n)\n{\n  int r, ret = 0;\n\n  if (f->writable == 0 || n < 0)\n    return -1;\n\n  if (f->type == FD_PIPE) {\n    ret = pipewrite(f->pipe, addr, n);\n  } else if (f->type == FD_DEVICE) {\n    if (f->major < 0 || f->major >= NDEV || !devsw[f->major].write)\n      return -1;\n    ret = devsw[f->major].write(1, addr, n);\n  } else if (f->type == FD_INODE) {\n    // write a few blocks at a time to avoid exceeding\n    // the maximum log transaction size, including\n    // i-node, indirect block, allocation blocks,\n    // and 2 blocks of slop for non-aligned writes.\n    int max = ((MAXOPBLOCKS - 1 - 1 - 2) / 2) * BSIZE;\n    int i = 0;\n    while (i < n) {\n      int n1 = n - i;\n      if (n1 > max)\n        n1 = max;\n\n      begin_op();\n      ilock(f->ip);\n      if ((r = writei(f->ip, 1, addr + i, f->off, n1)) > 0)\n        f->off += r;\n      iunlock(f->ip);\n      end_op();\n\n      if (r != n1) {\n        // error from writei\n        break;\n      }\n      i += r;\n    }\n    ret = (i == n ? n : -1);\n  } else {\n    panic(\"filewrite\");\n  }\n\n  return ret;\n}",
    "start": 134
  },
  "kernel/start.c:start": {
    "code": "void\nstart()\n{\n  // set M Previous Privilege mode to Supervisor, for mret.\n  unsigned long x = r_mstatus();\n  x &= ~MSTATUS_MPP_MASK;\n  x |= MSTATUS_MPP_S;\n  w_mstatus(x);\n\n  // set M Exception Program Counter to main, for mret.\n  // requires gcc -mcmodel=medany\n  w_mepc((uint64)main);\n\n  // disable paging for now.\n  w_satp(0);\n\n  // delegate all interrupts and exceptions to supervisor mode.\n  w_medeleg(0xffff);\n  w_mideleg(0xffff);\n  w_sie(r_sie() | SIE_SEIE | SIE_STIE);\n\n  // configure Physical Memory Protection to give supervisor mode\n  // access to all of physical memory.\n  w_pmpaddr0(0x3fffffffffffffull);\n  w_pmpcfg0(0xf);\n\n  // enable hardware updates of page table A and D bits\n  w_menvcfg(r_menvcfg() | MENVCFG_ADUE);\n\n  // ask for clock interrupts.\n  timerinit();\n\n  // keep each CPU's hartid in its tp register, for cpuid().\n  int id = r_mhartid();\n  w_tp(id);\n\n  // switch to supervisor mode and jump to main().\n  asm volatile(\"mret\");\n}",
    "start": 14
  },
  "kernel/proc.c:forkret": {
    "code": "void\nforkret(void)\n{\n  extern char userret[];\n  static int first = 1;\n  struct proc *p = myproc();\n\n  // Still holding p->lock from scheduler.\n  release(&p->lock);\n\n  if (__atomic_load_n(&first, __ATOMIC_ACQUIRE)) {\n    // File system initialization must be run in the context of a\n    // regular process (e.g., because it calls sleep), and thus cannot\n    // be run from main().\n    fsinit(ROOTDEV);\n\n    // ensure other cores see first=0.\n    __atomic_store_n(&first, 0, __ATOMIC_RELEASE);\n\n    // We can invoke kexec() now that file system is initialized.\n    // Put the return value (argc) of kexec into a0.\n    p->trapframe->a0 = kexec(\"/init\", (char *[]){\"/init\", 0});\n    if (p->trapframe->a0 == -1) {\n      panic(\"exec\");\n    }\n  }\n\n  // return to user space, mimicing usertrap()'s return.\n  prepare_return();\n  uint64 satp = MAKE_SATP(p->pagetable);\n  uint64 trampoline_userret = TRAMPOLINE + (userret - trampoline);\n  ((void (*)(uint64))trampoline_userret)(satp);\n}",
    "start": 512
  },
  "kernel/trap.c:usertrap": {
    "code": "uint64\nusertrap(void)\n{\n  int which_dev = 0;\n\n  if ((r_sstatus() & SSTATUS_SPP) != 0)\n    panic(\"usertrap: not from user mode\");\n\n  // send interrupts and exceptions to kerneltrap(),\n  // since we're now in the kernel.\n  w_stvec((uint64)kernelvec); //DOC: kernelvec\n\n  struct proc *p = myproc();\n\n  // save user program counter.\n  p->trapframe->epc = r_sepc();\n\n  if (r_scause() == 8) {\n    // system call\n\n    if (killed(p))\n      kexit(-1);\n\n    // sepc points to the ecall instruction,\n    // but we want to return to the next instruction.\n    p->trapframe->epc += 4;\n\n    // an interrupt will change sepc, scause, and sstatus,\n    // so enable only now that we're done with those registers.\n    intr_on();\n\n    syscall();\n  } else if ((which_dev = devintr()) != 0) {\n    // ok\n  } else if ((r_scause() == 15 || r_scause() == 13) &&\n             vmfault(p->pagetable, p->sz, r_stval(),\n                     (r_scause() == 13) ? 1 : 0) != 0) {\n    // page fault on lazily-allocated page\n  } else {\n    printk(\"usertrap(): unexpected scause 0x%lx pid=%d\\n\", r_scause(), p->pid);\n    printk(\"            sepc=0x%lx stval=0x%lx\\n\", r_sepc(), r_stval());\n    setkilled(p);\n  }\n\n  if (killed(p))\n    kexit(-1);\n\n  // give up the CPU if this is a timer interrupt.\n  if (which_dev == 2)\n    yield();\n\n  prepare_return();\n\n  // the user page table to switch to, for trampoline.S\n  uint64 satp = MAKE_SATP(p->pagetable);\n\n  // return to trampoline.S; satp value in a0.\n  return satp;\n}",
    "start": 37
  },
  "kernel/syscall.c:syscall": {
    "code": "void\nsyscall(void)\n{\n  int num;\n  struct proc *p = myproc();\n\n  num = p->trapframe->a7;\n  if (num > 0 && num < NELEM(syscalls) && syscalls[num]) {\n    // Use num to lookup the system call function for num, call it,\n    // and store its return value in p->trapframe->a0\n    p->trapframe->a0 = syscalls[num]();\n  } else {\n    printk(\"%d %s: unknown sys call %d\\n\", p->pid, p->name, num);\n    p->trapframe->a0 = -1;\n  }\n}",
    "start": 136
  },
  "kernel/vm.c:walk": {
    "code": "pte_t *\nwalk(pagetable_t pagetable, uint64 va, int alloc)\n{\n  if (va >= MAXVA)\n    panic(\"walk\");\n\n  for (int level = 2; level > 0; level--) {\n    pte_t *pte = &pagetable[PX(level, va)];\n    if (*pte & PTE_V) {\n      pagetable = (pagetable_t)PTE2PA(*pte);\n    } else {\n      if (!alloc || (pagetable = (pde_t *)kalloc()) == 0)\n        return 0;\n      memset(pagetable, 0, PGSIZE);\n      *pte = PA2PTE(pagetable) | PTE_V;\n    }\n  }\n  return &pagetable[PX(0, va)];\n}",
    "start": 98
  },
  "kernel/vm.c:mappages": {
    "code": "int\nmappages(pagetable_t pagetable, uint64 va, uint64 size, uint64 pa, int perm)\n{\n  uint64 a, last;\n  pte_t *pte;\n\n  if ((va % PGSIZE) != 0)\n    panic(\"mappages: va not aligned\");\n\n  if ((size % PGSIZE) != 0)\n    panic(\"mappages: size not aligned\");\n\n  if (size == 0)\n    panic(\"mappages: size\");\n\n  a = va;\n  last = va + size - PGSIZE;\n  for (;;) {\n    if ((pte = walk(pagetable, a, 1)) == 0)\n      return -1;\n    if (*pte & PTE_V)\n      panic(\"mappages: remap\");\n    *pte = PA2PTE(pa) | perm | PTE_V;\n    if (a == last)\n      break;\n    a += PGSIZE;\n    pa += PGSIZE;\n  }\n  return 0;\n}",
    "start": 146
  },
  "kernel/kalloc.c:kalloc": {
    "code": "void *\nkalloc(void)\n{\n  struct run *r;\n\n  acquire(&kmem.lock);\n  r = kmem.freelist;\n  if (r)\n    kmem.freelist = r->next;\n  release(&kmem.lock);\n\n  if (r)\n    memset((char *)r, 5, PGSIZE); // fill with junk\n  return (void *)r;\n}",
    "start": 68
  },
  "kernel/vm.c:vmfault": {
    "code": "uint64\nvmfault(pagetable_t pagetable, uint64 psz, uint64 va, int read)\n{\n  uint64 mem;\n\n  if (va >= psz)\n    return 0;\n  va = PGROUNDDOWN(va);\n  if (ismapped(pagetable, va)) {\n    return 0;\n  }\n  mem = (uint64)kalloc();\n  if (mem == 0)\n    return 0;\n  memset((void *)mem, 0, PGSIZE);\n  if (mappages(pagetable, va, PGSIZE, mem, PTE_W | PTE_U | PTE_R) != 0) {\n    kfree((void *)mem);\n    return 0;\n  }\n  return mem;\n}",
    "start": 458
  },
  "kernel/proc.c:kfork": {
    "code": "int\nkfork(void)\n{\n  int i, pid;\n  struct proc *np;\n  struct proc *p = myproc();\n\n  // Allocate process.\n  if ((np = allocproc()) == 0) {\n    return -1;\n  }\n\n  // Copy user memory from parent to child.\n  if (uvmcopy(p->pagetable, np->pagetable, p->sz) < 0) {\n    freeproc(np);\n    release(&np->lock);\n    return -1;\n  }\n  np->sz = p->sz;\n\n  // copy saved user registers.\n  *(np->trapframe) = *(p->trapframe);\n\n  // Cause fork to return 0 in the child.\n  np->trapframe->a0 = 0;\n\n  // increment reference counts on open file descriptors.\n  for (i = 0; i < NOFILE; i++)\n    if (p->ofile[i])\n      np->ofile[i] = filedup(p->ofile[i]);\n  np->cwd = idup(p->cwd);\n\n  safestrcpy(np->name, p->name, sizeof(p->name));\n\n  pid = np->pid;\n\n  release(&np->lock);\n\n  acquire(&wait_lock);\n  np->parent = p;\n  release(&wait_lock);\n\n  acquire(&np->lock);\n  np->state = RUNNABLE;\n  release(&np->lock);\n\n  return pid;\n}",
    "start": 258
  },
  "kernel/proc.c:kwait": {
    "code": "int\nkwait(uint64 addr)\n{\n  struct proc *pp;\n  int havekids, pid;\n  struct proc *p = myproc();\n\n  acquire(&wait_lock);\n\n  for (;;) {\n    // Scan through table looking for exited children.\n    havekids = 0;\n    for (pp = proc; pp < &proc[NPROC]; pp++) {\n      if (pp->parent == p) {\n        // make sure the child isn't still in exit() or swtch().\n        acquire(&pp->lock);\n\n        havekids = 1;\n        if (pp->state == ZOMBIE) {\n          // Found one.\n          pid = pp->pid;\n          if (addr != 0 &&\n              copyout(p->pagetable, p->sz, addr, (char *)&pp->xstate,\n                      sizeof(pp->xstate)) < 0) {\n            release(&pp->lock);\n            release(&wait_lock);\n            return -1;\n          }\n          pp->parent = 0;\n          freeproc(pp);\n          release(&pp->lock);\n          release(&wait_lock);\n          return pid;\n        }\n        release(&pp->lock);\n      }\n    }\n\n    // No point waiting if we don't have any children.\n    if (!havekids || killed(p)) {\n      release(&wait_lock);\n      return -1;\n    }\n\n    // Wait for a child to exit.\n    sleep_prepare(p); //DOC: wait-sleep\n    release(&wait_lock);\n    sleep();\n    acquire(&wait_lock);\n  }\n}",
    "start": 369
  },
  "kernel/proc.c:scheduler": {
    "code": "void\nscheduler(void)\n{\n  struct proc *p;\n  struct cpu *c = mycpu();\n\n  c->proc = 0;\n  for (;;) {\n    // The most recent process to run may have had interrupts\n    // turned off; enable them to avoid a deadlock if all\n    // processes are waiting. Then turn them back off\n    // to avoid a possible race between an interrupt\n    // and wfi.\n    intr_on();\n    intr_off();\n\n    int found = 0;\n    for (p = proc; p < &proc[NPROC]; p++) {\n      acquire(&p->lock);\n      if (p->state == RUNNABLE) {\n        // Switch to chosen process.  It is the process's job\n        // to release its lock and then reacquire it\n        // before jumping back to us.\n        p->state = RUNNING;\n        c->proc = p;\n        swtch(&c->context, &p->context);\n\n        // Don't re-enable interrupts on release.\n        mycpu()->intena = 0;\n\n        // Process is done running for now.\n        // It should have changed its p->state before coming back.\n        c->proc = 0;\n        found = 1;\n      }\n      release(&p->lock);\n    }\n    if (found == 0) {\n      // nothing to run; stop running on this core until an interrupt.\n      asm volatile(\"wfi\");\n    }\n  }\n}",
    "start": 428
  },
  "kernel/proc.c:yield": {
    "code": "void\nyield(void)\n{\n  struct proc *p = myproc();\n  acquire(&p->lock);\n  p->state = RUNNABLE;\n  sched();\n  release(&p->lock);\n}",
    "start": 500
  },
  "kernel/pipe.c:piperead": {
    "code": "int\npiperead(struct pipe *pi, uint64 addr, int n)\n{\n  int i;\n  struct proc *pr = myproc();\n  char ch;\n\n  acquire(&pi->lock);\n  while (pi->nread == pi->nwrite && pi->writeopen) { //DOC: pipe-empty\n    if (killed(pr)) {\n      release(&pi->lock);\n      return -1;\n    }\n    sleep_prepare(&pi->nread); //DOC: piperead-sleep\n    release(&pi->lock);\n    sleep();\n    acquire(&pi->lock);\n  }\n  for (i = 0; i < n; i++) { //DOC: piperead-copy\n    if (pi->nread == pi->nwrite)\n      break;\n    ch = pi->data[pi->nread % PIPESIZE];\n    if (copyout(pr->pagetable, pr->sz, addr + i, &ch, 1) == -1) {\n      if (i == 0)\n        i = -1;\n      break;\n    }\n    pi->nread++;\n  }\n  wakeup(&pi->nwrite); //DOC: piperead-wakeup\n  release(&pi->lock);\n  return i;\n}",
    "start": 111
  },
  "kernel/proc.c:sleep_prepare": {
    "code": "void\nsleep_prepare(void *chan)\n{\n  struct proc *p = myproc();\n\n  acquire(&p->lock);\n  if (chan == 0)\n    panic(\"sleep_prepare: zero chan\");\n  p->chan = chan;\n  release(&p->lock);\n}",
    "start": 547
  },
  "kernel/proc.c:sleep": {
    "code": "void\nsleep(void)\n{\n  struct proc *p = myproc();\n\n  acquire(&p->lock);\n  if (p->chan != 0) {\n    p->state = SLEEPING;\n    sched();\n  }\n  release(&p->lock);\n}",
    "start": 562
  },
  "kernel/trap.c:devintr": {
    "code": "int\ndevintr()\n{\n  uint64 scause = r_scause();\n\n  if (scause == 0x8000000000000009L) {\n    // this is a supervisor external interrupt, via PLIC.\n\n    // irq indicates which device interrupted.\n    int irq = plic_claim();\n\n    if (irq == UART0_IRQ) {\n      uartintr();\n    } else if (irq == VIRTIO0_IRQ) {\n      virtio_disk_intr();\n    } else if (irq) {\n      printk(\"unexpected interrupt irq=%d\\n\", irq);\n    }\n\n    // the PLIC allows each device to raise at most one\n    // interrupt at a time; tell the PLIC the device is\n    // now allowed to interrupt again.\n    if (irq)\n      plic_complete(irq);\n\n    return 1;\n  } else if (scause == 0x8000000000000005L) {\n    // timer interrupt.\n    clockintr();\n    return 2;\n  } else {\n    return 0;\n  }\n}",
    "start": 187
  },
  "kernel/console.c:consoleintr": {
    "code": "void\nconsoleintr(int c)\n{\n  acquire(&cons.lock);\n\n  switch (c) {\n  case C('P'): // Print process list.\n    procdump();\n    break;\n  case C('U'): // Kill line.\n    while (cons.e != cons.w &&\n           cons.buf[(cons.e - 1) % INPUT_BUF_SIZE] != '\\n') {\n      cons.e--;\n      consputc(BACKSPACE);\n    }\n    break;\n  case C('H'): // Backspace\n  case '\\x7f': // Delete key\n    if (cons.e != cons.w) {\n      cons.e--;\n      consputc(BACKSPACE);\n    }\n    break;\n  default:\n    if (c != 0 && cons.e - cons.r < INPUT_BUF_SIZE) {\n      c = (c == '\\r') ? '\\n' : c;\n\n      // echo back to the user.\n      consputc(c);\n\n      // store for consumption by consoleread().\n      cons.buf[cons.e++ % INPUT_BUF_SIZE] = c;\n\n      if (c == '\\n' || c == C('D') || cons.e - cons.r == INPUT_BUF_SIZE) {\n        // wake up consoleread() if a whole line (or end-of-file)\n        // has arrived.\n        cons.w = cons.e;\n        wakeup(&cons.r);\n      }\n    }\n    break;\n  }\n\n  release(&cons.lock);\n}",
    "start": 146
  },
  "kernel/fs.c:namex": {
    "code": "static struct inode *\nnamex(char *path, int nameiparent, char *name)\n{\n  struct inode *ip, *next;\n\n  if (*path == '/')\n    ip = iget(ROOTDEV, ROOTINO);\n  else\n    ip = idup(myproc()->cwd);\n\n  while ((path = skipelem(path, name)) != 0) {\n    ilock(ip);\n    if (ip->type != T_DIR) {\n      iunlockput(ip);\n      return 0;\n    }\n    if (ip->nlink == 0) {\n      iunlockput(ip);\n      return 0;\n    }\n    if (nameiparent && *path == '\\0') {\n      // Stop one level early.\n      iunlock(ip);\n      return ip;\n    }\n    if ((next = dirlookup(ip, name, 0)) == 0) {\n      iunlockput(ip);\n      return 0;\n    }\n    iunlockput(ip);\n    ip = next;\n  }\n  if (nameiparent) {\n    iput(ip);\n    return 0;\n  }\n  return ip;\n}",
    "start": 691
  },
  "kernel/fs.c:readi": {
    "code": "int\nreadi(struct inode *ip, int user_dst, uint64 dst, uint off, uint n)\n{\n  uint tot, m;\n  struct buf *bp;\n\n  if (off > ip->size || off + n < off)\n    return 0;\n  if (off + n > ip->size)\n    n = ip->size - off;\n\n  for (tot = 0; tot < n; tot += m, off += m, dst += m) {\n    uint addr = bmap(ip, off / BSIZE);\n    if (addr == 0)\n      break;\n    bp = bread(ip->dev, addr);\n    m = min(n - tot, BSIZE - off % BSIZE);\n    if (either_copyout(user_dst, dst, bp->data + (off % BSIZE), m) == -1) {\n      brelse(bp);\n      tot = -1;\n      break;\n    }\n    brelse(bp);\n  }\n  return tot;\n}",
    "start": 509
  },
  "kernel/bio.c:bread": {
    "code": "struct buf *\nbread(uint dev, uint blockno)\n{\n  struct buf *b;\n\n  b = bget(dev, blockno);\n  if (!b->valid) {\n    virtio_disk_rw(b, 0);\n    b->valid = 1;\n  }\n  return b;\n}",
    "start": 91
  },
  "kernel/log.c:commit": {
    "code": "static void\ncommit()\n{\n  if (log.lh.n > 0) {\n    write_log();      // Write modified blocks from cache to log\n    write_head();     // Write header to disk -- the real commit\n    install_trans(0); // Now install writes to home locations\n    log.lh.n = 0;\n    write_head(); // Erase the transaction from the log\n  }\n}",
    "start": 202
  },
  "kernel/log.c:recover_from_log": {
    "code": "static void\nrecover_from_log(void)\n{\n  read_head();\n  install_trans(1); // if committed, copy from log to disk\n  log.lh.n = 0;\n  write_head(); // clear the log\n}",
    "start": 118
  },
  "kernel/exec.c:read_shebang": {
    "code": "static int\nread_shebang(struct inode *ip, char *line, char **args)\n{\n  int n = readi(ip, 0, (uint64)line, 0, MAXPATH);\n  int argc = 0;\n\n  for (int i = 2; i < n; i++) { // skip \"#!\"\n    char c = line[i];\n    if (c == '\\n' || (c == '\\r' && i + 1 < n && line[i + 1] == '\\n')) {\n      line[i] = 0;\n      return argc;\n    }\n    if (c == 0 || c == '\\r')\n      return -1;\n    if (c == ' ' || c == '\\t') {\n      line[i] = 0;\n    } else if (i == 2 || line[i - 1] == 0) {\n      if (argc == 2)\n        return -1;\n      args[argc++] = &line[i];\n    }\n  }\n  return -1; // no newline within the first MAXPATH bytes\n}",
    "start": 25
  },
  "kernel/exec.c:kexec": {
    "code": "int\nkexec(char *path, char **argv)\n{\n  char *s, *last;\n  char line[MAXPATH], *script_argv[MAXARG];\n  int i, off;\n  uint64 argc, sz = 0, sp, ustack[MAXARG], stackbase;\n  struct elfhdr elf;\n  struct inode *ip;\n  struct proghdr ph;\n  pagetable_t pagetable = 0, oldpagetable;\n  struct proc *p = myproc();\n\n  begin_op();\n\n  // Open the executable file.\n  if ((ip = namei(path)) == 0) {\n    end_op();\n    return -1;\n  }\n  ilock(ip);\n\n  int n = readi(ip, 0, (uint64)&elf, 0, sizeof(elf));\n  if (n >= 2 && memcmp(&elf, \"#!\", 2) == 0) {\n    int count = read_shebang(ip, line, script_argv);\n    if (count < 1)\n      goto bad;\n\n    // interpreter [option] script argv[1] ... argv[argc-1]\n    script_argv[count++] = path;\n    if (*argv)\n      argv++;\n    while (*argv) {\n      if (count == MAXARG - 1)\n        goto bad;\n      script_argv[count++] = *argv++;\n    }\n    script_argv[count] = 0;\n    argv = script_argv;\n\n    iunlockput(ip);\n    if ((ip = namei(argv[0])) == 0) {\n      end_op();\n      return -1;\n    }\n    ilock(ip);\n    n = readi(ip, 0, (uint64)&elf, 0, sizeof(elf));\n  }\n  if (n != sizeof(elf) || elf.magic != ELF_MAGIC)\n    goto bad;\n\n  if ((pagetable = proc_pagetable(p)) == 0)\n    goto bad;\n\n  // Load program into memory.\n  for (i = 0, off = elf.phoff; i < elf.phnum; i++, off += sizeof(ph)) {\n    if (readi(ip, 0, (uint64)&ph, off, sizeof(ph)) != sizeof(ph))\n      goto bad;\n    if (ph.type != ELF_PROG_LOAD)\n      continue;\n    if (ph.memsz < ph.filesz)\n      goto bad;\n    if (ph.vaddr + ph.memsz < ph.vaddr)\n      goto bad;\n    if (ph.vaddr % PGSIZE != 0)\n      goto bad;\n    uint64 sz1;\n    if ((sz1 = uvmalloc(pagetable, sz, ph.vaddr + ph.memsz,\n                        flags2perm(ph.flags))) == 0)\n      goto bad;\n    sz = sz1;\n    if (loadseg(pagetable, ph.vaddr, ip, ph.off, ph.filesz) < 0)\n      goto bad;\n  }\n  iunlockput(ip);\n  end_op();\n  ip = 0;\n\n  p = myproc();\n  uint64 oldsz = p->sz;\n\n  // Allocate some pages at the next page boundary.\n  // Make the first inaccessible as a stack guard.\n  // Use the rest as the user stack.\n  sz = PGROUNDUP(sz);\n  uint64 sz1;\n  if ((sz1 = uvmalloc(pagetable, sz, sz + (USERSTACK + 1) * PGSIZE, PTE_W)) ==\n      0)\n    goto bad;\n  sz = sz1;\n  uvmclear(pagetable, sz - (USERSTACK + 1) * PGSIZE);\n  sp = sz;\n  stackbase = sp - USERSTACK * PGSIZE;\n\n  // Copy argument strings into new stack, remember their\n  // addresses in ustack[].\n  for (argc = 0; argv[argc]; argc++) {\n    sp -= strlen(argv[argc]) + 1;\n    sp -= sp % 16; // riscv sp must be 16-byte aligned\n    if (sp < stackbase)\n      goto bad;\n    if (copyout(pagetable, sz, sp, argv[argc], strlen(argv[argc]) + 1) < 0)\n      goto bad;\n    ustack[argc] = sp;\n  }\n  ustack[argc] = 0;\n\n  // push a copy of ustack[], the array of argv[] pointers.\n  sp -= (argc + 1) * sizeof(uint64);\n  sp -= sp % 16;\n  if (sp < stackbase)\n    goto bad;\n  if (copyout(pagetable, sz, sp, (char *)ustack, (argc + 1) * sizeof(uint64)) <\n      0)\n    goto bad;\n\n  // a0 and a1 contain arguments to user main(argc, argv)\n  // argc is returned via the system call return\n  // value, which goes in a0.\n  p->trapframe->a1 = sp;\n\n  // Save program name for debugging.\n  for (last = s = path; *s; s++)\n    if (*s == '/')\n      last = s + 1;\n  safestrcpy(p->name, last, sizeof(p->name));\n\n  // Commit to the user image.\n  oldpagetable = p->pagetable;\n  p->pagetable = pagetable;\n  p->sz = sz;\n  p->trapframe->epc = elf.entry; // initial program counter = ulib.c:start()\n  p->trapframe->sp = sp;         // initial stack pointer\n  proc_freepagetable(oldpagetable, oldsz);\n\n  return argc; // this ends up in a0, the first argument to main(argc, argv)\n\nbad:\n  if (pagetable)\n    proc_freepagetable(pagetable, sz);\n  if (ip) {\n    iunlockput(ip);\n    end_op();\n  }\n  return -1;\n}",
    "start": 53
  }
};
