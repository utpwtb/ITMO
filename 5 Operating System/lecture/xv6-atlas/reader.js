// Definition links are resolved within the local snapshot.
const definitions = new Map();
for(const [file,text] of Object.entries(library)){
  if(!file.endsWith('.c') && !file.endsWith('.S'))continue;
  const lines=text.split('\n');
  lines.forEach((line,i)=>{
    const c=line.match(/^([A-Za-z_]\w*)\s*\(/);
    const asm=line.match(/^([A-Za-z_]\w*):/);
    const name=c?.[1]||asm?.[1];
    if(!name)return;
    if(!definitions.has(name))definitions.set(name,[]);
    definitions.get(name).push({file,line:i+1});
  });
}
function tokens(line,file){
  return line.split(/(\/\/.*$|"(?:[^"\\]|\\.)*"|\b[A-Za-z_]\w*\b)/g).map((word,i,all)=>{
    if(word.startsWith('//'))return '<span class="comment">'+esc(word)+'</span>';
    if(/^\s*\(/.test(all[i+1]||'') && definitions.has(word)){
      const targets=definitions.get(word);
      const local=targets.find(t=>t.file===file);
      const domain=targets.filter(t=>t.file.split('/')[0]===file.split('/')[0]);
      const dest=local||(domain.length===1?domain[0]:targets.length===1?targets[0]:null);
      if(dest)return '<a class="def" href="#reading" data-src="'+dest.file+'" data-line="'+dest.line+'" title="查看 '+dest.file+' 第 '+dest.line+' 行">'+esc(word)+'</a>';
    }
    if(/^(return|if|else|while|void|struct|int|for|static|uint64|break)$/.test(word))return '<span class="kw">'+word+'</span>';
    return esc(word);
  }).join('');
}
const readerHistory=[];
function jumpSource(file,line,origin){
  readerHistory.push(origin);
  $('returncode').hidden=false;
  showFile(file,line);$('reading').scrollIntoView();
}
document.addEventListener('click',e=>{
  const a=e.target.closest('a.def');if(!a)return;
  e.preventDefault();
  const inSample=a.closest('#sample')!==null;
  const inCase=a.closest('#caseSource')!==null;
  jumpSource(a.dataset.src,Number(a.dataset.line),inCase?{caseStudy:true}:inSample?{trace:true}:{file:shownFile,line:Number(a.closest('.line').dataset.ln)});
});


