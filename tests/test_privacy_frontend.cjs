// Browser-independent checks; no network or real customer data.
const fs=require('fs'),vm=require('vm'),assert=require('assert'),crypto=require('crypto');
const html=fs.readFileSync(require('path').join(__dirname,'../website/index.html'),'utf8');
for(const m of html.matchAll(/<script(?:\s[^>]*)?>([\s\S]*?)<\/script>/g))new vm.Script(m[1]);
const context={L:'en',t:{waText:'hello'},CONTACT:{whatsRaw:'966583077488'}};
vm.createContext(context);
const start=html.indexOf('function waLink(');
vm.runInContext(html.slice(start,html.indexOf('function refreshWhatsAppLinks',start)),context);
const url=new URL(context.waLink('sensitive service','PRIVATE email@example.com'));
assert.equal(url.searchParams.get('phone'),'966583077488');
assert(!url.href.includes('PRIVATE'));assert(!url.href.includes('email'));
assert(!html.includes('href="#my-data"'));
assert(!html.includes('id="my-data"'));
assert(!html.includes('deleteMyData'));
assert(!html.includes('type="file"'));
assert(!html.includes('readFiles'));
assert(!html.includes('buildFiles'));
assert(!html.includes('fields.attachments'));
assert(html.includes('href="#privacy" data-i="privacyLink"'));
assert(html.includes('id="privacyFacts"'));
// Consent wording no longer claims WhatsApp sharing; sensitive-data warning present.
assert(!/fConsent:"[^"]*(واتساب|WhatsApp)/.test(html));
assert(html.includes('aria-describedby="details-hint"'));
assert((html.match(/fDetailsHint:/g)||[]).length===2);
// WhatsApp opens normally while collection is disabled.
assert(/if\(!privacyPolicy\.approved\)return;\s*e\.preventDefault\(\);/.test(html));
// Analytics events use the separate analytics key, never the consultation key.
assert(/kind:'visit',owner_token:analyticsToken\(\)/.test(html));
assert(/kind:'consent',id:crypto\.randomUUID\(\),owner_token:analyticsToken\(\)/.test(html));
assert(!/(مجهولة|anonymous identifiers|anonymous browser)/.test(html));
// Privacy policy states legal basis and required fields.
for(const s of ['الأساس النظامي للمعالجة','Legal basis for processing','الحقول الإلزامية','Required fields','بريد الخصوصية','Privacy email'])assert(html.includes(s),s);
console.log('Frontend passed: syntax, generic WhatsApp handoff, privacy links, and removal of public data controls/document uploads.');
