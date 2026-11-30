const $ = id => document.getElementById(id);
const esc = value => String(value).replace(/[&<>"]/g, c => ({'&':'&amp;','<':'&lt;','>':'&gt;','"':'&quot;'}[c]));
const pad = n => String(n).padStart(2,'0');
const anchors = [
 ['user/echo.c:11','kernel/file.c:147','kernel/console.c:74','user/sh.c:86'],
 ['kernel/entry.S:19','kernel/start.c:20','kernel/main.c:24','kernel/proc.c:533'],
 ['user/usys.pl:20','kernel/trampoline.S:22','kernel/trap.c:62','kernel/trampoline.S:101'],
 ['kernel/riscv.h:411','kernel/vm.c:105','kernel/vm.c:135','kernel/vm.c:398'],
 ['kernel/kalloc.c:73','kernel/sysproc.c:57','kernel/vm.c:463','kernel/trap.c:72'],
 ['kernel/proc.c:271','kernel/proc.c:282','kernel/proc.c:358','kernel/proc.c:398'],
 ['kernel/proc.c:451','kernel/swtch.S:10','kernel/proc.c:505','kernel/proc.c:495'],
 ['kernel/pipe.c:119','kernel/pipe.c:124','kernel/proc.c:586','kernel/pipe.c:128'],
 ['kernel/trap.c:196','kernel/uart.c:153','kernel/console.c:182','kernel/console.c:123'],
 ['kernel/fs.c:716','kernel/sysfile.c:381','kernel/fs.c:524','kernel/fs.c:357'],
 ['kernel/log.c:129','kernel/log.c:206','kernel/log.c:207','kernel/log.c:208'],
 ['kernel/exec.c:76','kernel/exec.c:82','kernel/exec.c:101','kernel/exec.c:182']
];
const guides = [
 ['在 runcmd 找到 EXEC 和 REDIR 两个分支。在 filewrite 对照 FD_PIPE、FD_DEVICE 和 FD_INODE 的分派条件。','运行 echo hi > out，再运行 cat out。预测两次 stdout 的目的地；回到 REDIR 分支找出关闭 fd 与重新打开文件的先后顺序。'],
 ['先从 start 找到 mret 的目的地址，再在 forkret 找出载入第一个 ELF 的调用。','在 main.c 中按调用顺序写出 kinit、kvminit、userinit；再解释为什么 userinit 返回时 /init 还没有执行第一条用户指令。'],
 ['在 usertrap 的 ecall 分支看 epc，再到 syscall 末尾看 a0 被谁填写。','在源码库搜索 syscalls[num]，追踪 write 的调用号如何找到处理函数。比较正常返回和非法调用号时的 a0。'],
 ['walk 的 alloc 决定能否新建中间页表；mappages 写入叶项时把物理地址、权限和有效位组合起来。','把实验地址从 0x40403fff 加到 0x40404000，先预测哪一级索引改变，再输入验证。示例 PA 仅由选定的物理页决定。'],
 ['对照 kalloc 尾部的填充值和 vmfault 中的清零动作。分配物理页、初始化内容、建立映射是三个操作。','在 vmfault 找出两条拒绝路径。说明给已映射的保护页盲目再分配一页如何破坏权限边界。'],
 ['在 kfork 找到内存复制、文件引用和 a0 设置；在 kwait 找到 freeproc 的调用条件。','在读到 wait 前停下：子进程刚退出，哪些信息还在？对照 kexit 和 kwait，分别找出写入和读取退出状态的位置。'],
 ['在 scheduler 比较 swtch 的两个参数。在 yield 沿 sched 跳到相反方向的调用。','画出 P → scheduler → Q 的两次切换。分别标出旧 sp 存进哪个 context、随后从哪里取回 ra。'],
 ['把 piperead 中的等待循环和 sleep_prepare 对照起来。进入 proc.c 搜索 wakeup，查看先清 chan 再判断 state 的顺序。','在管道实验里先读再关闭写端；重置后先写再关闭写端。说明为什么后一种情况下第一次 read 仍返回一个字节。'],
 ['devintr 负责识别来源，consoleintr 负责行编辑。注意 cons.e、cons.w 与读取位置代表不同进度。','在 consoleintr 找到使 cons.w 前进的三个条件。预测依次输入 a、退格、b、回车后，等待的程序收到哪些字节。'],
 ['先看 namex 如何从一个 inode 走向下一个。再看 readi 的循环为什么需要按块内剩余长度限制每次复制。','设文件偏移为 BSIZE−2，准备读取四字节。沿 readi 逐次计算两轮块号、块内偏移和复制长度。假设文件足够长。'],
 ['把 commit 的四步与 recover_from_log 对读。关注掉电后仍保留的日志头，区分内存中的计数与已写入磁盘的计数。','在只安装目录块时断电并模拟重启。解释为什么恢复时允许重复安装已经写好的块；再比较提交头落盘之前的结果。'],
 ['从 read_shebang 返回的词数出发，跟踪 kexec 中每一次 count++，直到 a1、epc 和 sp 写入 trapframe。','综合验收：用 #!/echo tag 的短脚本 demo hi，写出两次 namei 的参数、新 argv、argc 与输出。再将行尾改为无换行，指出谁返回 −1、谁清理 inode、为何旧映像仍可继续。']
];
let current=0, step=0, shownFile='', shownStart=1;
let passed=new Set();
try { const saved=JSON.parse(localStorage.getItem('xv6-atlas-passed')||'[]'); if(Array.isArray(saved)) passed=new Set(saved.filter(n=>Number.isInteger(n)&&n>=0&&n<lessons.length)); } catch {}
const parts = libraryFile => library[libraryFile].split('\n');
function codeLines(lines,start,focus,file) {
  return lines.map((line,i)=>{
    const n=start+i;
    const html=tokens(line,file);
    return '<span class="line'+(n===focus?' hit':'')+'" data-ln="'+n+'"><i>'+n+'</i>'+html+'</span>';
  }).join('');
}
function nav(){
  $('nav').innerHTML=lessons.map((l,i)=>([0,3,7,9].includes(i)?'<div class="group">'+({0:'起步 · 机器与接口',3:'核心 · 内存与进程',7:'协作 · 并发与设备',9:'综合 · 持久化与加载'}[i])+'</div>':'')+'<a href="#c'+(i+1)+'" class="'+(i===current?'on':'')+'" '+(i===current?'aria-current="page"':'')+'><span>'+pad(i+1)+'</span>'+l.name+(passed.has(i)?'<b aria-label="已通过">✓</b>':'')+'</a>').join('');
  $('score').textContent=passed.size+' / '+lessons.length;
  document.querySelector('progress').value=passed.size;
}
function drawStep(index) {
  step=index;
  const l=lessons[current];
  $('steps').innerHTML=l.steps.map(([name],i)=>'<button class="step '+(i===index?'active':'')+'" aria-pressed="'+(i===index)+'" data-step="'+i+'"><span class="stepno">'+pad(i+1)+'</span>'+name+'</button>').join('');
  $('stepcode').textContent=pad(index+1);$('stepname').textContent=l.steps[index][0];$('steptext').textContent=l.steps[index][1];
  $('prev').disabled=index===0;$('next').disabled=index===l.steps.length-1;
  const [file,line]=anchors[current][step].split(':');
  const n=Number(line), radius=readingMode==="detailed"?5:2, start=Math.max(n-radius,1);
  $('spot').textContent=file+' · L'+n;
  $('sample').innerHTML=codeLines(parts(file).slice(start-1,n+radius),start,n,file);
  renderDepth();
  renderDiagram();
}
function showFile(file,focus=1,full=true) {
  shownFile=file;shownStart=focus;
  const lines=parts(file);const block=$('code');
  block.innerHTML=codeLines(lines,1,focus,file);
  $('filename').textContent=file;
  $('libselect').value=file;
  $('codebox').open=full;
  const line=block.querySelector('[data-ln="'+focus+'"]');
  if(line)block.scrollTop=Math.max(0,line.offsetTop-50);
  $('files').querySelectorAll('button').forEach(b=>b.classList.toggle('sel',b.dataset.file===file&&Number(b.dataset.pos)===focus));
}
function render(){
  const [term,meaning,topic,deep]=teachingNotes[current];
  $('termname').textContent='概念预习 · '+term;$('terms').textContent=meaning;
  $('deepname').textContent=topic;$('deep').textContent=deep;
  document.querySelectorAll('details').forEach(el=>el.open=false);
  readerHistory.length=0; document.getElementById('returncode').hidden=true;
  const l=lessons[current];
  $('topic').textContent=l.name;$('edition').textContent='CHAPTER '+pad(current+1)+' / '+pad(lessons.length)+'　'+l.group;
  document.title=l.name+' · xv6 内核图谱';$('title').textContent=l.title;if(current===0)$('title').innerHTML='<span>一条命令，</span><span>怎样穿过内核？</span>';$('lead').textContent=l.lead;
  $('guide').textContent=guides[current][0];$('exercise').textContent=guides[current][1];
  $('question').textContent=l.question;$('feedback').textContent='';
  $('answers').innerHTML=l.choices.map((a,i)=>'<button data-answer="'+i+'">'+String.fromCharCode(65+i)+'　'+esc(a)+'</button>').join('');
  $('files').innerHTML=l.files.map(key=>{const [file,fn]=key.split(':');return '<button data-file="'+file+'" data-pos="'+source[key].start+'">'+esc(fn)+'()</button>';}).join('');
  const [f]=l.files[0].split(':');showFile(f,source[l.files[0]].start,false);
  $('needle').value='';$('matchstatus').textContent='';
  $('back').hidden=current===0;$('back').href='#c'+current;
  $('forward').hidden=current===lessons.length-1;$('forward').href='#c'+(current+2);
  $('forward').textContent='下一章 · '+(lessons[current+1]?.name||'')+' →';
  nav();drawStep(0);buildLab(current);
  $('rail').classList.remove('open');$('menu').setAttribute('aria-expanded','false');
}
function route(){
  const m=location.hash.match(/^#c(\d+)$/);
  if(m){current=Math.max(0,Math.min(lessons.length-1,Number(m[1])-1));}
  render();window.scrollTo(0,0);
}
document.querySelector('.explain').insertAdjacentHTML('afterend','<div class="snippet"><div class="codehead"><span id="spot"></span><button id="expand">查看上下文 ↗</button></div><pre id="sample" tabindex="0"></pre></div>');
$('code').classList.add('fullcode');
$('code').insertAdjacentHTML('beforebegin','<div class="libbar"><button id="returncode" hidden>← 返回调用处</button><label>源码文件 <select id="libselect" class="libselect"></select></label> <label>文件内查找 <input id="needle" type="search" placeholder="函数名或代码"></label> <button id="find">下一个</button> <output id="matchstatus" aria-live="polite"></output></div>');
$('libselect').innerHTML=Object.keys(library).sort().map(f=>'<option>'+esc(f)+'</option>').join('');
$('libselect').onchange=e=>{showFile(e.target.value);$('matchstatus').textContent='';};
$('find').onclick=()=>{
  const term=$('needle').value.trim(), lines=parts(shownFile);if(!term){$('matchstatus').textContent='请输入要查找的内容。';return;}
  for(let offset=0;offset<lines.length;offset++){
    const i=(shownStart+offset)%lines.length;
    if(lines[i].includes(term)){showFile(shownFile,i+1);$('matchstatus').textContent='第 '+(i+1)+' 行';return;}
  }
  $('matchstatus').textContent='当前文件未找到。';
};
$('needle').onkeydown=e=>{if(e.key==='Enter')$('find').click();};
$('expand').onclick=()=>{const [file,line]=anchors[current][step].split(':');showFile(file,Number(line));$('reading').scrollIntoView();};
$('files').onclick=e=>{const b=e.target.closest('[data-file]');if(b)showFile(b.dataset.file,Number(b.dataset.pos));};
$('steps').onclick=e=>{const b=e.target.closest('[data-step]');if(b)drawStep(Number(b.dataset.step));};
$('prev').onclick=()=>drawStep(step-1);$('next').onclick=()=>drawStep(step+1);
$('answers').onclick=e=>{
  const b=e.target.closest('[data-answer]');if(!b)return;
  const ok=Number(b.dataset.answer)===lessons[current].correct;
  $('answers').querySelectorAll('button').forEach(el=>el.classList.remove('good','miss'));b.classList.add(ok?'good':'miss');
  $('feedback').textContent=(ok?'答对了。':'再想一步。')+lessons[current].why;
  if(ok){passed.add(current);try{localStorage.setItem('xv6-atlas-passed',JSON.stringify([...passed]));}catch{}nav();}
};
$('menu').onclick=()=>{const open=$('rail').classList.toggle('open');$('menu').setAttribute('aria-expanded',String(open));};
document.addEventListener('click',e=>{const a=e.target.closest('a[href^="#"]');if(!a)return;
  const id=a.getAttribute('href').slice(1);if(/^c\d+$/.test(id)){if(location.hash==='#'+id){route();}return;}
  if($(id)){e.preventDefault();$(id).scrollIntoView();if(id==='lesson')$('lesson').focus({preventScroll:true});}
});
$('returncode').onclick=()=>{
  const origin=readerHistory.pop();
  $('returncode').hidden=readerHistory.length===0;
  if(!origin)return;
  if(origin.caseStudy){$('caseStudy').scrollIntoView();return;}
  if(origin.trace){$('trace').scrollIntoView();return;}
  showFile(origin.file,origin.line);
};
setupReadingMode();
window.addEventListener('hashchange',route);route();


