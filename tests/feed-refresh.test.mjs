import assert from 'node:assert/strict';
import fs from 'node:fs';
import vm from 'node:vm';
import path from 'node:path';
import {fileURLToPath} from 'node:url';
const root=path.dirname(path.dirname(fileURLToPath(import.meta.url)));
const page=fs.readFileSync(path.join(root,'index.html'),'utf8');
const js=page.match(/<script>([\s\S]*?)<\/script>/)?.[1];
assert.ok(js);
new vm.Script(js);
const canonical=js.slice(js.indexOf('function canonicalClub('),js.indexOf('function verifiedFixture('));
const helpers=js.slice(js.indexOf('const PUBLIC_FEEDS='),js.indexOf('function lineupFixtures('));
const research=js.slice(js.indexOf('let researchFeed='),js.indexOf("$('researchReload').onclick=loadResearch"));
let seen=[],planned=[];
const now=Date.now();
const timestamp=(offset=0)=>new Date(now+offset).toISOString();
const origOfficial=JSON.parse(fs.readFileSync(path.join(root,'official-availability.json'),'utf8'));
const origNews=JSON.parse(fs.readFileSync(path.join(root,'football-news.json'),'utf8'));
const origTeam=JSON.parse(fs.readFileSync(path.join(root,'team-news.json'),'utf8'));
const official=(stamp=timestamp())=>({updatedAt:stamp,sourceUrl:'https://www.bundesliga.com/official',teams:{Bremen:{out:['Beispielspieler (knee)'],doubtful:[]}}});
const news=(stamp=timestamp())=>({updatedAt:stamp,teams:{'Werder Bremen':[]},candidates:{}});
const teamFeed=(stamp=timestamp())=>({updatedAt:stamp,matches:{one:{homeTeam:'Werder Bremen',awayTeam:'Bayern München',kickoff:timestamp(3600000)}}});
const makeNode=()=>({children:[],textContent:'',style:{},_html:'',appendChild(n){this.children.push(n)},set innerHTML(x){this._html=x;this.children=[]},get innerHTML(){return this._html}});
const els={home:{value:'bremen'},away:{value:'schalke'},researchStatus:makeNode(),researchResults:makeNode(),researchReload:{disabled:false}};
const context=vm.createContext({
 console,Date,URL,AbortController,setTimeout,clearTimeout,
 fetch:async(url,options)=>{
  seen.push({url,options});
  const item=planned.shift();
  if(!item)throw Error('Unexpected request');
  if(item.throw)throw Error('Network failed');
  return {ok:item.ok!==false,status:item.ok===false?404:200,json:async()=>item.data};
 },
 $:id=>els[id],
 document:{createElement:()=>makeNode()},
 teams:[{id:'bremen',name:'SV Werder Bremen'},{id:'schalke',name:'FC Schalke 04'}]
});
vm.runInContext(canonical+helpers+research,context);
const run=(code)=>vm.runInContext(code,context);
const call=(name,prior=null)=>{context.prior=prior;return run(`loadPublicFeed(${JSON.stringify(name)},prior)`)};
const assertEqual=(actual,expected)=>assert.deepEqual(JSON.parse(JSON.stringify(actual)),expected);
let count=0;
function check(name,fn){return Promise.resolve().then(fn).then(()=>{count++;console.log('PASS',name)})}
await check('JavaScript parses; known public feed URLs only',async()=>{
 await assert.rejects(call('https://untrusted.invalid'),/Unbekannter Feed/);
 assert.equal(seen.length,0);
});
await check('Direct public repository data preferred and no user credentials or referrer',async()=>{
 seen=[];planned=[{data:official()}];const r=await call('official-availability.json');
 assert.equal(r.origin,'repository');assertEqual(r.data,official());
 assert.match(seen[0].url,/^https:\/\/raw\.githubusercontent\.com\/Thomasb43\/matchpredict-ai\/main\/official-availability\.json\?t=/);
 assert.equal(seen[0].options.credentials,'omit');assert.equal(seen[0].options.referrerPolicy,'no-referrer');assert.equal(seen[0].options.cache,'no-store');assert.equal(seen.length,1);
});
await check('Network failure falls back to deployed snapshot',async()=>{
 seen=[];planned=[{throw:true},{data:news()}];const r=await call('football-news.json');
 assert.equal(r.origin,'snapshot');assert.equal(seen.length,2);assert.match(seen[1].url,/^\.\/football-news\.json\?t=/);
});
await check('404 and malformed payload do not replace good data',async()=>{
 planned=[{ok:false},{data:{updatedAt:timestamp(),teams:[]}}];const prior={data:news(),origin:'repository'};
 const r=await call('football-news.json',prior);assert.equal(r.origin,'memory');assertEqual(r.data,prior.data);
});
await check('Older replacement cannot overwrite a newer valid in-memory feed',async()=>{
 planned=[{data:news(timestamp(-10000))},{data:news(timestamp(-20000))}];
 const prior={data:news(),origin:'repository'};const r=await call('football-news.json',prior);
 assert.equal(r.origin,'memory');assertEqual(r.data,prior.data);
});
await check('Future, missing and malformed timestamps are rejected',async()=>{
 planned=[{data:official(timestamp(7200000))},{data:{teams:{Bremen:{out:[],doubtful:[]}}}}];
 assert.equal(await call('official-availability.json'),null);
});
await check('All three actual repository JSON files pass schema validation',()=>{
 context.origOfficial=origOfficial; context.origNews=origNews; context.origTeam=origTeam;
 assert.ok(run("validPublicFeed('official-availability.json',origOfficial)"));
 assert.ok(run("validPublicFeed('football-news.json',origNews)"));
 assert.ok(run("validPublicFeed('team-news.json',origTeam)"));
});
await check('Bremen, Union, Paderborn, Elversberg, Schalke and original teams match both source spellings',()=>{
 const pairs=[['Bremen','SV Werder Bremen'],['Union','1. FC Union Berlin'],['Paderborn','SC Paderborn 07'],['Elversberg','SV Elversberg'],['Schalke','FC Schalke 04'],['Bayern','FC Bayern München'],['Dortmund','Borussia Dortmund'],['Cologne','1. FC Köln'],['Leipzig','RB Leipzig'],['Hamburg','Hamburger SV'],['Gladbach','Borussia Mönchengladbach'],['Heidenheim','1. FC Heidenheim 1846']];
 for(const [a,b] of pairs){context.a=a;context.b=b;assert.equal(run('canonicalClub(a)'),run('canonicalClub(b)'),a);}
 assert.notEqual(run("canonicalClub('Bayern')"),run("canonicalClub('Bremen')"));
});
await check('Invalid source URL is not rendered as executable or foreign link',()=>{
 for(const bad of ['javascript:alert(1)','https://example.net/fake','http://www.bundesliga.com/no']){context.bad=bad;assert.equal(run('safeBundesligaUrl(bad)'),null)}
 assert.equal(run("safeBundesligaUrl('https://www.bundesliga.com/news')"),'https://www.bundesliga.com/news');
});
await check('Official preview survives independent RSS failure and displays source/time',async()=>{
 // Both first requests are made before either request resolves; fallback is third.
 planned=[{throw:true},{data:official()},{ok:false}];await run('loadResearch()');
 assert.equal(run('researchFeed'),null);assert.ok(run('officialAvailability'));
 const bremen=els.researchResults.children[0];assert.ok(bremen.children.some(x=>x.textContent.includes('Beispielspieler (knee)')));
 assert.ok(els.researchStatus.textContent.includes('Nachrichtenfeed nicht verfügbar'));
 assert.ok(els.researchStatus.textContent.includes('Bundesliga-Vorschau'));
 assert.equal(els.researchReload.disabled,false);
});
await check('If both feeds fail, only previously valid data stays visible and marked',async()=>{
 planned=[{throw:true},{throw:true},{throw:true},{throw:true}];await run('loadResearch()');
 assert.ok(run('officialAvailability'));assert.equal(run('officialState.origin'),'memory');assert.ok(els.researchStatus.textContent.includes('Zuletzt geladener Stand'));
});
await check('A successful official feed does not assert availability for an unmatched team',()=>{
 const schalke=els.researchResults.children[1];
 assert.ok(schalke.children.some(x=>x.textContent.includes('Nachrichtenfeed nicht verfügbar')));
 assert.ok(!schalke.children.some(x=>x.textContent.includes('Ausfälle:')));
});
await check('Legacy and malformed source metadata never inherit the retrieval date',()=>{
 const bad=[{}, {sourceDate:'2026-02-31',sourceDateKind:'article'}, {sourceDate:'2099-12-31',sourceDateKind:'modified'}, {sourceDate:'2026-12-18',sourceDateKind:'arbitrary'}, {sourceDate:'2026-12-18',sourceDateKind:{toString:null}}, {sourceDate:'2026-12-20',sourceDateKind:'article'}];
 for(const d of bad){context.d={...official(),...d};assert.match(run("officialSourceLabel(d,Date.parse('2026-12-19T12:00:00Z'))"),/Quellstand unbekannt/)}
});
await check('Old article remains possibly stale after fresh download',()=>{
 context.d={...official(),matchday:14,sourceDate:'2026-12-10',sourceDateKind:'article'};
 const label=run("officialSourceLabel(d,Date.parse('2026-12-19T12:00:00Z'))");
 assert.match(label,/Spieltag 14/);assert.match(label,/Artikeldatum: 10.12.2026/);assert.match(label,/Quelle möglicherweise veraltet/);
});
await check('Known recent article is not called a confirmed live line-up',()=>{
 context.d={...official(),matchday:14,sourceDate:'2026-12-18',sourceDateKind:'modified'};
 const label=run("officialSourceLabel(d,Date.parse('2026-12-19T12:00:00Z'))");
 assert.match(label,/Quellaktualisierung: 18.12.2026/);assert.doesNotMatch(label,/veraltet|bestätigt/);
});
await check('Berlin calendar day handles the source date just after local midnight',()=>{
 context.d={...official(),matchday:14,sourceDate:'2026-12-19',sourceDateKind:'article'};
 assert.match(run("officialSourceLabel(d,Date.parse('2026-12-18T23:30:00Z'))"),/Artikeldatum: 19.12.2026/);
});
await check('Unknown source and repository arrival shown separately in legacy team view',()=>{
 context.d=official();run('officialAvailability=d;renderResearch()');
 const text=els.researchResults.children[0].children.map(x=>x.textContent).join(' ');
 assert.match(text,/Quellstand unbekannt/);assert.match(text,/Stand des Abrufs:/);assert.match(text,/keine Live-Bestätigung/);
 assert.match(els.researchStatus.textContent,/Quellstand unbekannt.*Abruf:/);
});
await check('Known old source date and matchday displayed with separate retrieval status',()=>{
 context.d={...official(),matchday:14,sourceDate:'2026-12-01',sourceDateKind:'published'};run('officialAvailability=d;renderResearch()');
 const text=els.researchResults.children[0].children.map(x=>x.textContent).join(' ');
 assert.match(text,/Spieltag 14.*Veröffentlichungsdatum: 01.12.2026.*Quelle möglicherweise veraltet/);
 assert.match(text,/Stand des Abrufs:/);
 assert.match(els.researchStatus.textContent,/Veröffentlichungsdatum: 01.12.2026.*Abruf:/);
});
await check('RSS coverage explicitly distinguishes missing club from a completed empty search',()=>{
 context.d={...news(),teams:{'Werder Bremen':[]}};
 run('researchFeed=d;officialAvailability=null;renderResearch()');
 const bremen=els.researchResults.children[0].children.map(x=>x.textContent).join(' ');
 const schalke=els.researchResults.children[1].children.map(x=>x.textContent).join(' ');
 assert.match(bremen,/keine passenden Meldungen gefunden/);
 assert.match(schalke,/Keine RSS-Abdeckung für dieses Team/);
 assert.doesNotMatch(schalke,/keine passenden Meldungen gefunden/);
 assert.match(schalke,/nicht.*alle Spieler verfügbar/);
});
console.log(count+' regression tests passed');
