const bookChapters = {
  unix:'1 · 操作系统接口',first:'2 · 内核组织',mem:'3 · 页表',trap:'4 · 陷阱与系统调用',
  pgfault:'5 · 缺页',interrupt:'6 · 中断与驱动',lock:'7 · 锁',sched:'8 · 调度',
  sleep:'9 · 睡眠与唤醒',fs:'10 · 文件系统',log:'11 · 日志',lock2:'12 · 并发再探'
};
const paths = [
 ['echo','sys_write','consolewrite','open'],
 ['_entry','mret','main','forkret'],
 ['ecall','uservec','syscall','userret'],
 ['PX','walk','walkaddr','copyin'],
 ['kalloc','sys_sbrk','vmfault','usertrap'],
 ['uvmcopy','kfork','kexit','kwait'],
 ['scheduler','swtch','yield','sched'],
 ['piperead','sleep_prepare','wakeup','piperead'],
 ['PLIC','uartintr','consoleintr','consoleread'],
 ['namex','sys_open','readi','iput'],
 ['begin_op','write_log','write_head','install_trans'],
 ['readi','read_shebang','namei','kexec']
];
let readingMode = 'detailed';
try { if (localStorage.getItem('xv6-atlas-reading-mode') === 'brief') readingMode='brief'; } catch {}
function setupReadingMode(){
  document.querySelectorAll('[data-mode]').forEach(button=>{
    button.addEventListener('click',()=>{
      if(readingMode===button.dataset.mode)return;
      readingMode=button.dataset.mode;
      try{localStorage.setItem('xv6-atlas-reading-mode',readingMode);}catch{}
      drawStep(step);
    });
  });
}
function renderDepth() {
  const expanded=readingMode==='detailed';
  document.body.dataset.depth=readingMode;
  document.querySelectorAll('[data-mode]').forEach(b=>b.setAttribute('aria-pressed',String(b.dataset.mode===readingMode)));
  const [title,example,explanation]=depthReadings[current][step];
  $('annotation').hidden=!expanded;
  $('annotationTitle').textContent=title;
  $('exampleValue').textContent=example;
  $('annotationText').textContent=explanation;
  $('caseStudy').hidden=!expanded;
  $('caseJump').hidden=!expanded;
  const [refs,heading,opening,...rows]=chapterCases[current];
  $('caseTitle').textContent=heading;
  $('caseIntro').textContent=opening;
  $('caseRows').innerHTML=[0,2,4].map(i=>'<dt>'+esc(rows[i])+'</dt><dd>'+esc(rows[i+1])+'</dd>').join('');
  const caseAnchors=['user/sh.c:120','kernel/proc.c:146','kernel/sysfile.c:474','kernel/vm.c:398','kernel/vm.c:357','kernel/proc.c:287','kernel/proc.c:453','kernel/spinlock.c:41','kernel/uart.c:86','kernel/bio.c:67','kernel/log.c:138','kernel/exec.c:101'];
  const [file,line]=caseAnchors[current].split(':');
  const n=Number(line), start=Math.max(1,n-3);
  $('caseFile').textContent=file+' · L'+line;
  $('caseSource').innerHTML=codeLines(parts(file).slice(start-1,n+4),start,n,file);
  const extra = furtherReading[current];
  $('furtherNotes').innerHTML = [0,2].map(i=>'<section><h3>'+esc(extra[i])+'</h3><p>'+esc(extra[i+1])+'</p></section>').join('');
  $('bookrefs').innerHTML=refs.split(',').map(key=>'<a href="https://mit-pdos.github.io/xv6-riscv-book/'+key+'.html" target="_blank" rel="noopener">'+bookChapters[key]+' ↗</a>').join('');
}
function renderDiagram(){
  const items=paths[current];
  const svg=$('plate');
  svg.setAttribute('viewBox','0 0 400 250');
  svg.setAttribute('aria-label','本章源码索引：'+items.join('、')+'。当前步骤 '+items[step]);
  const traces=items.map((name,i)=>{
    const y=67+i*35, x=168+i*38, active=i===step;
    const color=active?'#c5fb9b':'#91a2c8';
    return '<g fill="none" stroke="'+color+'"><path opacity="'+(active?1:.48)+'" stroke-width="'+(active?2:1.3)+'" d="M143 '+y+' H'+(x-8)+' l8 -10 h34 l8 10 H371"/><circle cx="'+(x+18)+'" cy="'+(y-10)+'" r="'+(active?4:2.5)+'" fill="'+color+'"/></g><text x="18" y="'+(y+4)+'" fill="'+color+'" font-size="12">'+pad(i+1)+'</text><text x="45" y="'+(y+4)+'" fill="'+(active?'#ffffff':'#b7c4dc')+'" font-size="13">'+name+'</text>';
  }).join('');
  svg.innerHTML='<defs><pattern id="gridTrace" width="16" height="16" patternUnits="userSpaceOnUse"><circle cx="1" cy="1" r=".8" fill="#6d7f9d"/></pattern></defs><rect x="138" y="41" width="240" height="147" fill="url(#gridTrace)" opacity=".44"/><g font-family="Consolas,monospace"><text x="18" y="24" fill="#c5fb9b" font-size="11" letter-spacing="1.2">SOURCE TRACE</text><text x="375" y="24" text-anchor="end" fill="#b7c4dc" font-size="11">RV64 / '+pad(current+1)+'</text><path d="M18 36h360 M18 197h360" stroke="#4a556a"/>'+traces+'<text x="18" y="221" fill="#c5fb9b" font-size="13">'+esc(anchors[current][step])+'</text><text x="375" y="221" text-anchor="end" fill="#a2b2d0" font-size="12">'+pad(step+1)+' / 04</text></g>';
}
