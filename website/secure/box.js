'use strict';
const ConsultationBox = (() => {
  const utf = new TextEncoder(), decoder = new TextDecoder('utf-8', {fatal:true});
  const rsa = {name:'RSA-OAEP', hash:'SHA-256'};
  const encode = bytes => btoa(Array.from(new Uint8Array(bytes), n => String.fromCharCode(n)).join(''));
  const decode = str => Uint8Array.from(atob(str), c => c.charCodeAt(0));
  const random = n => crypto.getRandomValues(new Uint8Array(n));
  const fingerprint = async spki => encode(await crypto.subtle.digest('SHA-256', decode(spki)));
  const context = (id, purpose, kid) => utf.encode(JSON.stringify(['consultation-v1',id,purpose,kid]));

  async function seal(spki, id, purpose, value) {
    const key = await crypto.subtle.importKey('spki', decode(spki), rsa, false, ['wrapKey']);
    if (key.algorithm.modulusLength !== 3072) throw Error('Invalid recipient');
    const kid = await fingerprint(spki), iv = random(12);
    const aes = await crypto.subtle.generateKey({name:'AES-GCM',length:256}, true, ['encrypt']);
    const additionalData = context(id,purpose,kid);
    const data = await crypto.subtle.encrypt({name:'AES-GCM',iv,additionalData}, aes, utf.encode(JSON.stringify(value)));
    const wrapped = await crypto.subtle.wrapKey('raw', aes, key, {name:'RSA-OAEP',label:additionalData});
    return {v:1,kid,iv:encode(iv),wrapped:encode(wrapped),data:encode(data)};
  }

  async function open(keys, id, purpose, box) {
    if (box.v !== 1 || box.kid !== keys.kid) throw Error('Wrong key');
    const additionalData = context(id,purpose,keys.kid);
    const aes = await crypto.subtle.unwrapKey('raw',decode(box.wrapped),keys.privateKey,
      {name:'RSA-OAEP',label:additionalData},{name:'AES-GCM'},false,['decrypt']);
    const data = await crypto.subtle.decrypt({name:'AES-GCM',iv:decode(box.iv),additionalData},aes,decode(box.data));
    return JSON.parse(decoder.decode(data));
  }

  async function passwordKey(password, salt, use) {
    const base = await crypto.subtle.importKey('raw',utf.encode(password),'PBKDF2',false,['deriveKey']);
    return crypto.subtle.deriveKey({name:'PBKDF2',hash:'SHA-256',salt,iterations:600000},
      base,{name:'AES-GCM',length:256},false,[use]);
  }

  async function create(password) {
    if (password.trim().length < 16) throw Error('Short passphrase');
    const keys = await crypto.subtle.generateKey({...rsa,modulusLength:3072,publicExponent:new Uint8Array([1,0,1])},
      true,['wrapKey','unwrapKey']);
    const spki = encode(await crypto.subtle.exportKey('spki',keys.publicKey));
    const salt = random(16), iv = random(12);
    const encrypted = await crypto.subtle.wrapKey('pkcs8',keys.privateKey,await passwordKey(password,salt,'wrapKey'),
      {name:'AES-GCM',iv,additionalData:utf.encode(spki)});
    return {v:1,spki,salt:encode(salt),iv:encode(iv),encrypted:encode(encrypted)};
  }

  async function unlock(file,password) {
    if (file.v !== 1) throw Error('Invalid key file');
    const privateKey = await crypto.subtle.unwrapKey('pkcs8',decode(file.encrypted),
      await passwordKey(password,decode(file.salt),'unwrapKey'),
      {name:'AES-GCM',iv:decode(file.iv),additionalData:utf.encode(file.spki)},rsa,false,['unwrapKey']);
    return {privateKey,spki:file.spki,kid:await fingerprint(file.spki)};
  }
  return {seal,open,create,unlock};
})();
