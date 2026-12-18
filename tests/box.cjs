const fs=require('node:fs'),vm=require('node:vm'),assert=require('node:assert/strict');
const source=fs.readFileSync(require('node:path').join(__dirname,'../website/secure/box.js'),'utf8');
const api=vm.runInNewContext(source+'\nConsultationBox',{crypto:require('node:crypto').webcrypto,atob,btoa,TextEncoder,TextDecoder});
(async()=>{
  const password='temporary test passphrase', file=await api.create(password);
  await assert.rejects(api.unlock(file,'wrong-password'));
  const keys=await api.unlock(file,password);
  assert.equal(keys.privateKey.extractable,false);
  const value={details:'تفاصيل الاستشارة الخاصة'};
  const a=await api.seal(file.spki,'a','form',value);
  const b=await api.seal(file.spki,'a','form',value);
  assert.notEqual(a.data,b.data);
  assert.equal((await api.open(keys,'a','form',a)).details,value.details);
  await assert.rejects(api.open(keys,'b','form',a));
  await assert.rejects(api.open(keys,'a','notes',a));
  await assert.rejects(api.open(keys,'a','form',{...a,data:b.data}));
  console.log('Web Crypto round trip, password, record binding and tamper tests passed');
})().catch(e=>{console.error(e);process.exitCode=1});
