// Interactive models use only local state. Values labelled 示例 are teaching inputs.
function buildLab(chapter) {
  const host = document.querySelector('#controls');
  const section = document.querySelector('#lab');
  const title = document.querySelector('#labtitle');
  const result = () => host.querySelector('output');
  const setResult = text => { result().textContent = text; };
  const frame = (heading, intro, form) => {
    title.textContent = heading;
    host.innerHTML = '<p>' + intro + '</p>' + form + '<div class="labresult"><output aria-live="polite"></output></div>';
  };
  const visible = [0,3,7,10,11].includes(chapter);
  section.hidden = !visible;
  document.querySelector('#labjump').hidden = !visible;
  host.replaceChildren();
  host.oninput = null;
  host.onclick = null;
  if (!visible) return;
  if (chapter === 0) {
    frame('改变 echo 的输出目的地','为同一个 write(1, …) 选择目标，观察调用链在哪一层分叉。',
      '<label>shell 命令<select><option>echo hi</option><option>echo hi &gt; out</option><option>echo hi | cat</option></select></label>');
    const render = () => setResult([
      'fd 1 → FD_DEVICE → consolewrite → UART\n终端显示 hi。',
      'fd 1 → FD_INODE → writei → 缓存块与日志\nout 中出现 hi 和换行，echo 本身没有向屏幕写这行字。',
      'fd 1 → FD_PIPE → pipewrite → cat 的 fd 0\ncat 再向自己的 fd 1 写出 hi，终端仍能看到输出。'
    ][host.querySelector('select').selectedIndex]);
    host.oninput = render; render();
  }
  if (chapter === 3) {
    frame('拆开一个 Sv39 地址','输入 xv6 低半区的虚拟地址。示例假定末级 PTE 有效且允许访问，并把它映射到下方指定的物理页。',
      '<label>虚拟地址（十六进制）<input id="va" value="0x40403038" maxlength="14" spellcheck="false"></label><label>示例物理页基址<select id="pa"><option>0x80210000</option><option>0x81300000</option></select></label>');
    const render = () => {
      const raw = host.querySelector('#va').value.trim();
      if (!/^(0x)?[0-9a-f]+$/i.test(raw)) return setResult('请输入十六进制地址，例如 0x40403038。');
      const va = BigInt('0x' + raw.replace(/^0x/i,''));
      if (va >= (1n<<38n)) return setResult('该值超出 xv6 接受的低半区 VA 范围。');
      const offset = va & 4095n;
      const idx = [30n,21n,12n].map(shift => String((va >> shift) & 511n));
      const pa = BigInt(host.querySelector('#pa').value) + offset;
      setResult('L2 ['+idx[0]+']   →   L1 ['+idx[1]+']   →   L0 ['+idx[2]+']\n页内偏移 0x'+offset.toString(16)+'   ·   翻译结果 PA = 0x'+pa.toString(16));
    };
    host.oninput = render; render();
  }
  if (chapter === 7) {
    frame('操作一根管道','单读者、单写端模型。每次读写一个字节；等待中的 read 会在数据可读或 EOF 时完成。模型省略调度延迟。',
      '<button data-op="read">读 1 字节</button><button data-op="write">写入 A</button><button data-op="close">关闭写端</button><button data-op="reset">重新开始</button>');
    let bytes = 0, waiting = false, open = true;
    const render = note => {
      host.querySelector('[data-op=write]').disabled = !open || bytes===512;
      host.querySelector('[data-op=close]').disabled = !open;
      host.querySelector('[data-op=read]').disabled = waiting;
      setResult('缓冲 '+bytes+' / 512 字节　·　写端'+(open?'打开':'关闭')+'　·　读者'+(waiting?'等待中':'可继续')+'\n'+note);
    };
    host.onclick = e => {
      switch(e.target.dataset.op) {
        case 'reset': bytes=0; waiting=false; open=true; return render('缓冲为空。先发起 read，再写入一个字节。');
        case 'read':
          if (bytes) { bytes--; return render('read 返回 1，取走 A。'); }
          if (!open) return render('没有写端且缓冲已空，read 返回 0（EOF）。');
          waiting=true; return render('登记等待通道，读者睡眠。');
        case 'write':
          if (waiting) {waiting=false;return render('写入并唤醒读者；读者重新取得锁，先前的 read 收到 A。');}
          bytes++;return render('字节已进入管道，等待读取。');
        case 'close':open=false;
          if(waiting){waiting=false;return render('最后的写端关闭，等待读者醒来，read 返回 0。');}
          return render(bytes?'还有缓冲数据，下一次 read 仍可读到字节。':'下一次 read 将返回 EOF。');
      }
    };
    render('缓冲为空。先发起 read，再写入一个字节。');
  }
  if (chapter === 10) {
    frame('在提交途中断电','事务要同时更新目录块 D 和 inode 块 I。选择断电位置，再看重启时恢复代码能依据什么作决定。',
      '<label>断电时刻<select><option>已写日志数据</option><option>已写非空日志头</option><option>只安装了 D</option><option>已清空日志头</option></select></label><button data-reboot>模拟重启</button>');
    const disk=['日志头为空　·　D 旧 / I 旧','日志头有 D、I　·　D 旧 / I 旧','日志头有 D、I　·　D 新 / I 旧','日志头为空　·　D 新 / I 新'];
    const stage=()=>host.querySelector('select').selectedIndex;
    host.oninput=()=>setResult('断电时磁盘状态\n'+disk[stage()]);
    host.onclick=e=>{if(e.target.hasAttribute('data-reboot'))setResult(['没有已提交事务，保留 D 旧 / I 旧。','重放两个日志块，再清空日志头。得到 D 新 / I 新。','重新安装 D，再安装 I。重复写相同内容，得到 D 新 / I 新。','没有事务要重放，正式位置已经是 D 新 / I 新。'][stage()]);};
    host.oninput();
  }
  if (chapter === 11) {
    frame('亲手构造解释器的 argv','固定脚本路径为 demo，原参数为 hi。输入首行并选择行尾。模型中 /echo、/sh 是可用的 ELF；demo 指向脚本自身。',
      '<label>首行<input id="bang" value="#!/echo tag" size="30" spellcheck="false"></label><label>行尾<select><option>LF</option><option>CRLF</option><option>无换行</option></select></label>');
    const render=()=>{
      const line=host.querySelector('input').value;
      const end=['\n','\r\n',''][host.querySelector('select').selectedIndex];
      if(!line.startsWith('#!'))return setResult('没有进入 #! 分支。这个文本样本也不满足 ELF 头检查，返回 −1。');
      if(!end||new TextEncoder().encode(line+end).length>128)return setResult('前 128 字节内没有完整行尾，返回 −1。');
      const args=line.slice(2).split(/[ \t]+/).filter(Boolean);
      if(!args.length||args.length>2||/[\0\r]/.test(line))return setResult('需要一个解释器路径，后面最多一个词。解析失败，返回 −1。');
      if(args[0]==='demo')return setResult('第二次读头要求 ELF；解释器仍是文本脚本，返回 −1。');
      if(!['/echo','/sh'].includes(args[0]))return setResult('示例文件系统找不到此解释器，namei 失败，返回 −1。');
      const argv=[...args,'demo','hi'];
      setResult('argc = '+argv.length+'　 argv = ['+argv.map(v=>JSON.stringify(v)).join(', ')+', NULL]\n'+(args[0]==='/echo'?'echo 输出 '+argv.slice(1).join(' '):'本地 sh 读取标准输入。把脚本名放进 argv 本身不会让它打开 demo。'));
    };
    host.oninput=render; render();
  }
}
