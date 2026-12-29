'use strict';
const el = id => document.getElementById(id);
const enc = new TextEncoder(), dec = new TextDecoder('utf-8',{fatal:true});
const limit=10*1024*1024, historyByRoom=new Map(), unseen=new Map();
let socket, me, active='ALL', users=[], stored=0;
el('address').textContent='Laptop · '+location.host;
const statusLine = text => {el('status').textContent=text;};
const ready = () => socket?.readyState===WebSocket.OPEN;
function roster(){
  const options=[new Option('Group chat','ALL')];
  for (const name of new Set([...users,...historyByRoom.keys(),active])){
    if(name==='ALL'||name===me)continue;
    options.push(new Option(name+(users.includes(name)?'':' · offline'),name));
  }
  for (const o of options) if(unseen.get(o.value))o.text+=' ('+unseen.get(o.value)+')';
  el('target').replaceChildren(...options);
  el('target').value=active;
  el('online').textContent=users.length+' online';
  const allowed=ready() && (active==='ALL'?users.length>1:users.includes(active));
  el('message').disabled=el('choose').disabled=el('send').disabled=!allowed;
  statusLine(allowed?'':active==='ALL'?'Waiting for someone else to join':'This person is offline');
}
function entry(m){
  const box=document.createElement('article');
  if(m.who===me)box.className='mine';
  else if(active==='ALL'){
    const label=document.createElement('strong');label.textContent=m.who;box.append(label);
  }
  if(m.url){
    const link=document.createElement('a');
    link.textContent='Download '+m.text;link.download=m.text;link.href=m.url;box.append(link);
  }else box.append(document.createTextNode(m.text));
  const stamp=document.createElement('time');stamp.textContent=m.time;box.append(stamp);
  return box;
}
function render(){
  const view=el('thread');
  view.replaceChildren(...(historyByRoom.get(active)||[]).map(entry));
  view.scrollTop=view.scrollHeight;
}
function add(who,room,text,data){
  const list=historyByRoom.get(room)||[];
  const item={who,text,time:new Date().toLocaleTimeString([],{hour:'2-digit',minute:'2-digit'})};
  if(data){
    if(stored+data.length>32*1024*1024){statusLine('File memory full. Save your files and rejoin.');return;}
    item.size=data.length;
    item.url=URL.createObjectURL(new Blob([data],{type:'application/octet-stream'}));
    stored+=item.size;
  }
  list.push(item);
  if(list.length>250){
    const old=list.shift();if(old.url){stored-=old.size;URL.revokeObjectURL(old.url);}
  }
  historyByRoom.set(room,list);
  if(room===active)render();
  else{unseen.set(room,(unseen.get(room)||0)+1);roster();}
}
function incoming(frame){
  const bytes=new Uint8Array(frame),kind=bytes[0];
  if(kind===3){
    users=dec.decode(bytes.subarray(1)).split(';').slice(1);
    el('lobby').hidden=true;el('room').hidden=false;roster();return;
  }
  if(kind===5){
    const reason=dec.decode(bytes.subarray(1));
    if(el('room').hidden)el('error').textContent=reason;
    else statusLine(reason);
    return;
  }
  const i=bytes.indexOf(59,1),j=bytes.indexOf(59,i+1);
  if(i<2||j<=i)throw Error();
  const who=dec.decode(bytes.subarray(1,i)),dest=dec.decode(bytes.subarray(i+1,j));
  const room=dest==='ALL'?'ALL':who;
  if(kind===1)add(who,room,dec.decode(bytes.subarray(j+1)));
  else if(kind===2){
    const k=bytes.indexOf(58,j+1);
    if(k<=j||bytes[k+1]!==58)throw Error();
    add(who,room,dec.decode(bytes.subarray(j+1,k)),bytes.subarray(k+2));
  }
}
el('login').onsubmit=e=>{
  e.preventDefault();
  if(!location.host.endsWith(':8890')){el('error').textContent='Open the room at the address shown on the laptop.';return;}
  me=el('name').value.trim();
  if(!me||me==='ALL'||me.includes(';')||enc.encode(me).length>64){el('error').textContent='Choose a short name without semicolons.';return;}
  el('error').textContent='';el('join').disabled=true;
  socket=new WebSocket('ws://'+location.host+'/socket');socket.binaryType='arraybuffer';
  socket.onopen=()=>socket.send(new Blob([Uint8Array.of(3),me]));
  socket.onmessage=e=>{try{incoming(e.data);}catch{statusLine('Invalid message received.');}};
  socket.onclose=()=>{
    el('join').disabled=false;
    if(el('room').hidden)el('error').textContent||='Could not connect. Check the laptop server.';
    else{
      statusLine('Disconnected. Save your files, then leave and rejoin.');
      el('choose').disabled=el('send').disabled=el('message').disabled=true;
    }
  };
};
el('target').onchange=()=>{
  active=el('target').value;unseen.delete(active);el('message').value='';roster();render();
};
el('composer').onsubmit=e=>{
  e.preventDefault();const text=el('message').value.trim();
  if(!text||!ready())return;
  socket.send(new Blob([Uint8Array.of(1),active+';'+text]));
  add(me,active,text);el('message').value='';el('message').focus();
};
el('choose').onclick=()=>el('file').click();
el('file').onchange=()=>{
  const f=el('file').files[0];el('file').value='';
  if(!f||!ready())return;
  if(f.size>limit||enc.encode(f.name).length>240||/[\\/:\p{C}]/u.test(f.name)){
    statusLine('Choose a file up to 10 MiB with a short, simple name.');return;
  }
  socket.send(new Blob([Uint8Array.of(2),active+';'+f.name+'::',f]));
  add(me,active,'Sent file · '+f.name);
};
el('leave').onclick=()=>{socket?.close();location.reload();};
window.addEventListener('pagehide',()=>socket?.close());
