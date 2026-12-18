'use strict';
const el = id => document.getElementById(id);
const send = (type, extra) => parent.postMessage({isStreamlitMessage:true,type:'streamlit:'+type,...extra}, location.origin);
let ar=true, keys=null, rows=[], readable=[], generation=0, timer, signature='', pending=null;
const tr=(en,arabic)=>ar?arabic:en;
function message(text, error=false){
  el('message').setAttribute('role',error?'alert':'status');
  el('message').textContent=text;
}
function labels(){
  document.documentElement.lang=ar?'ar':'en';
  document.documentElement.dir=ar?'rtl':'ltr';
  const words={
    filterLabel:['Status','الحالة'],noResults:['No matches on this page.','لا توجد نتائج مطابقة في هذه الصفحة.'],
    hintText:['Unlock on this device. The file and passphrase stay in this browser.','افتح الطلبات على هذا الجهاز. يبقى الملف وعبارة المرور في المتصفح.'],
    fileLabel:['Office key file','ملف مفتاح المكتب'],passLabel:['Passphrase','عبارة المرور'],
    unlock:['Unlock locally','فتح على هذا الجهاز'],lock:['Lock','قفل'],
    searchLabel:['Search this page by name, phone, service or subject','بحث في هذه الصفحة بالاسم أو الجوال أو الخدمة أو الموضوع'],
    selectLabel:['Consultation','الاستشارة'],statusLabel:['Status','الحالة'],notesLabel:['Private notes','الملاحظات الخاصة'],
    save:['Encrypt and save','تشفير وحفظ'],remove:['Request deletion','طلب الحذف']
  };
  for(const [id,pair] of Object.entries(words)) el(id).textContent=pair[Number(ar)];
  el('status').options[0].text=tr('Open','مفتوح');
  el('status').options[1].text=tr('Closed','مغلق');
  const filter=el('statusFilter');
  filter.options[0].text=tr('All','الكل');
  filter.options[1].text=el('status').options[0].text;
  filter.options[2].text=el('status').options[1].text;
}
function lock(){
  clearTimeout(timer);
  generation++; keys=null; readable=[]; pending=null;
  for(const id of ['pass','file','search','notes']) el(id).value='';
  el('statusFilter').value='all';
  el('pick').replaceChildren(); el('fields').replaceChildren(); el('identifier').textContent='';
  el('unlocked').hidden=true; el('locked').hidden=false; el('unlock').disabled=false;
  message('');
}
function resetTimer(){
  clearTimeout(timer);
  timer=setTimeout(lock, 10*60*1000);
}
for(const event of ['pointerdown','keydown','input']) document.addEventListener(event,resetTimer);
window.addEventListener('pagehide',lock);
el('lock').onclick=lock;
function show(){
  const row=readable.find(r=>r.id===el('pick').value);
  el('record').hidden=!row;
  el('fields').replaceChildren(); el('notes').value='';
  if(!row)return;
  const stamp=new Date(row.created_at).toLocaleString(ar?'ar-SA-u-ca-gregory-nu-latn':'en-GB',
    {timeZone:'Asia/Riyadh',dateStyle:'medium',timeStyle:'short'});
  el('identifier').textContent=stamp+tr(' Riyadh · ',' بتوقيت الرياض · ')+row.id;
  el('status').value=row.status;
  el('save').disabled=!row.fields||!!pending;
  el('notes').disabled=el('status').disabled=!row.fields;
  if(!row.fields)return;
  el('notes').value=row.note;
  const titles={name:['Name','الاسم'],mobile:['Phone','الجوال'],email:['Email','البريد'],service:['Service','الخدمة'],language:['Language','اللغة'],subject:['Subject','الموضوع'],details:['Details','التفاصيل']};
  for(const [key,title] of Object.entries(titles)){
    const label=document.createElement('dt'), value=document.createElement('dd');
    label.textContent=title[Number(ar)]; value.dir='auto';
    value.textContent=key==='language'?(row.language==='ar'?'العربية':'English'):row.fields[key];
    const pair=document.createElement('div');
    pair.append(label,value);
    el('fields').append(pair);
  }
}
function filter(selected, refresh=false){
  const needle=el('search').value.trim().toLowerCase();
  const pick=el('pick'); pick.replaceChildren();
  for(const row of readable){
    if(el('statusFilter').value!=='all' && row.status!==el('statusFilter').value)continue;
    const f=row.fields;
    if(needle && ![row.id,f?.name,f?.mobile,f?.service,f?.subject].join(' ').toLowerCase().includes(needle))continue;
    const text=f?f.name+' · '+f.service:tr('Unreadable or different key','تعذر الفتح أو المفتاح مختلف');
    pick.add(new Option(text+' · '+row.id.slice(0,8)+' · '+(row.status==='open'?tr('Open','مفتوح'):tr('Closed','مغلق')),row.id));
  }
  el('noResults').hidden=pick.options.length>0;
  el('selector').hidden=!pick.options.length;
  if(Array.from(pick.options).some(o=>o.value===selected))pick.value=selected;
  if(refresh || pick.value!==selected)show();
}
el('statusFilter').onchange=el('search').oninput=()=>filter(el('pick').value);
el('pass').onkeydown=event=>{if(event.key==='Enter')el('unlock').click()};
el('pick').onchange=show;
async function render(){
  const turn=++generation, active=keys;
  const result=[];
  for(const row of rows){
    if(turn!==generation)return;
    try{
      const fields=await ConsultationBox.open(active,row.id,'form',row.payload);
      const note=row.notes?await ConsultationBox.open(active,row.id,'notes',row.notes):'';
      if(!['name','mobile','email','service','subject','details'].every(k=>typeof fields[k]==='string')||typeof note!=='string')throw Error();
      result.push({...row,fields,note});
    }catch{result.push({...row,fields:null})}
  }
  if(turn!==generation)return;
  readable=result;
  el('locked').hidden=true; el('unlocked').hidden=false;
  filter(el('pick').value,true);
  if(!result.some(r=>r.fields))message(tr('No readable requests. Check the key file.','لا توجد طلبات قابلة للقراءة. تحقق من ملف المفتاح.'));
}
el('unlock').onclick=async()=>{
  const file=el('file').files[0], password=el('pass').value, turn=++generation;
  el('pass').value=''; el('file').value=''; el('unlock').disabled=true;
  try{
    if(!file||file.size>10000)throw Error();
    const active=await ConsultationBox.unlock(JSON.parse(await file.text()),password);
    if(turn!==generation)return;
    keys=active;resetTimer();message('');await render();
  }catch{
    if(turn===generation)message(tr('Check the file and passphrase.','تحقق من ملف المفتاح وعبارة المرور.'),true);
  }finally{el('unlock').disabled=false}
};
function action(value){
  send('setComponentValue',{dataType:'json',value:{...value,token:value.token||crypto.randomUUID()}});
}
el('remove').onclick=()=>action({action:'delete',id:el('pick').value});
el('save').onclick=async()=>{
  const row=readable.find(r=>r.id===el('pick').value), turn=generation;
  if(!row?.fields||pending)return;
  const status=el('status').value;
  pending=crypto.randomUUID();el('save').disabled=true;
  try{
    const notes=await ConsultationBox.seal(keys.spki,row.id,'notes',el('notes').value);
    if(turn!==generation)return;
    message(tr('Saving…','جارٍ الحفظ…'));
    action({action:'save',token:pending,id:row.id,status,revision:row.revision,notes});
  }catch{pending=null;el('save').disabled=false;message(tr('Could not encrypt notes.','تعذر تشفير الملاحظات.'),true)}
};
window.addEventListener('message',event=>{
  if(event.source!==parent||event.origin!==location.origin||event.data?.type!=='streamlit:render')return;
  const args=event.data.args;
  ar=args.language==='ar';labels();
  const next=JSON.stringify(args.rows);
  if(args.receipt && pending===args.receipt.token){
    pending=null;el('save').disabled=false;
    message(args.receipt.ok?tr('Saved','تم الحفظ'):tr('Could not save. Refresh and retry.','تعذر الحفظ. حدّث الصفحة وأعد المحاولة.'));
  }
  if(next!==signature){
    signature=next;rows=args.rows;
    if(keys)render();
  }
});
new ResizeObserver(()=>send('setFrameHeight',{height:document.querySelector('main').offsetHeight+4})).observe(document.querySelector('main'));
send('componentReady',{apiVersion:1});
