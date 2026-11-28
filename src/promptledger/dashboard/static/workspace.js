/* Optional workspace tools; all writes use same-origin session authorization. */
let sessionPromise;
function dashboardToken() {
  if (!sessionPromise) sessionPromise = getJson('/api/session').then(x => x.token).catch(e => { sessionPromise = null; throw e; });
  return sessionPromise;
}
async function workspacePost(url, data) {
  const response = await fetch(url, {method:'POST', headers:{'Content-Type':'application/json','X-PromptLedger-Token':await dashboardToken()},body:JSON.stringify(data)});
  const result = await response.json();
  if (!response.ok && !('promoted' in result)) throw new Error(result.error || `HTTP ${response.status}`);
  return result;
}
const node = (tag, text, cls) => {const e=document.createElement(tag); if(text!==undefined)e.textContent=String(text); if(cls)e.className=cls; return e;};
// Only dismiss introductory guidance, never errors or actual gate results.
function dismissibleHelp(key, message) {
  const storageKey=`promptledger.help.v1.${key}`;
  const wrap=node('div',undefined,'p0-help-wrap');
  const panel=node('div',undefined,'p0-summary p0-help');
  const dismiss=node('button','×','p0-help-dismiss');dismiss.type='button';dismiss.setAttribute('aria-label','Dismiss guidance');
  panel.append(node('p',message),dismiss);
  let hidden=false;try{hidden=localStorage.getItem(storageKey)==='1';}catch(_){}
  wrap.hidden=hidden;
  dismiss.addEventListener('click',()=>{try{localStorage.setItem(storageKey,'1');}catch(_){}wrap.hidden=true;});
  wrap.append(panel);return wrap;
}
function optionsFor(id, values, placeholder) {
  const s=el(id), prior=s.value; s.replaceChildren();
  if(placeholder!==undefined)s.add(new Option(placeholder,''));
  values.forEach(v=>s.add(new Option(v.label??v, v.value??v)));
  if([...s.options].some(o=>o.value===prior))s.value=prior;
  enhanceSelect(s); refreshCustomSelect(s);
}
function tableAt(id, headers, rows) {
  const table=node('table'); const head=table.createTHead().insertRow(); headers.forEach(h=>head.append(node('th',h)));
  const body=table.createTBody(); rows.forEach(values=>{const row=body.insertRow();values.forEach(v=>row.insertCell().textContent=v==null?'—':String(v));});
  el(id).replaceChildren(rows.length?table:node('p','No records found.'));
}
function action(id, fn, statusId) {
  el(id).addEventListener('click',async()=>{const btn=el(id);btn.disabled=true;try{await fn();}catch(e){el(statusId).textContent=e.message;}finally{btn.disabled=false;if(id.startsWith('release-'))updatePolicy();}});
}
let runs=[],evalView=[],evalPage=0;
const evalPageSize=10;
const datasetKey=r=>r.dataset_hash||'(unknown)';
const metricInfo={prompt_tokens:{label:'Input tokens',direction:'lower'},completion_tokens:{label:'Output tokens',direction:'lower'},total_tokens:{label:'Total tokens',direction:'lower'},cost_usd:{label:'Reported API cost (USD)',direction:'lower'},contains_expected:{label:'Expected text found',direction:'higher'},pass_rate:{label:'Pass rate',direction:'higher'},duration_ms:{label:'Duration',direction:'lower'},errors:{label:'Errors',direction:'lower'},failed:{label:'Failed tests',direction:'lower'},passed:{label:'Passed tests'}};
const metricLabel=k=>metricInfo[k]?.label||k;
function metricValue(k,v){if(typeof v!=='number'||!Number.isFinite(v))return v==null?'—':String(v);if(k==='contains_expected'&&(v===0||v===1))return v===1?'Pass':'Fail';if(k==='cost_usd')return '$'+Number(v.toPrecision(6));if(k==='pass_rate')return `${Number((v*100).toPrecision(5))}%`;if(k==='duration_ms')return v>=1000?`${Number((v/1000).toPrecision(5))} s`:`${Number(v.toPrecision(5))} ms`;return String(Number(v.toPrecision(6)));}
const simulatedRun=r=>r.metadata?.simulated===true||r.suite==='demo-simulated';
async function loadRuns({preservePrompt=false}={}) {
  const data=await getJson('/api/evaluations?limit=2000');runs=data.evaluations;
  optionsFor('ev-prompt',[...new Set(runs.map(r=>r.prompt_id))].sort());
  if (!preservePrompt && state.workspacePrompt && [...el('ev-prompt').options].some(o=>o.value===state.workspacePrompt)) { el('ev-prompt').value=state.workspacePrompt;refreshCustomSelect(el('ev-prompt')); }
  updateEvaluation('prompt');
  el('ev-status').textContent=`${runs.length} saved runs${runs.length>=2000?' · latest 2,000':''}`;
}
function openRunDetails(r,trigger){
  const dialog=el('ev-run-dialog');el('ev-run-title').textContent=`Run #${r.id} · v${r.version}`;const body=el('ev-run-body');body.replaceChildren();
  const context=node('p',`${r.prompt_id} · ${r.suite} · ${r.model??'No model'} · ${formatDate(r.created_at)}`,'ev-detail-context');body.append(context);
  if(simulatedRun(r))body.append(node('p','Simulated demo result, not measured performance.','ev-demo-note'));
  const metrics=node('div',undefined,'ev-kpis');Object.entries(r.metrics).forEach(([key,value])=>{const card=node('div',undefined,'ev-kpi');const cls=key==='contains_expected'&&[0,1].includes(value)?(value===1?'ev-good':'ev-bad'):'';card.append(node('span',metricLabel(key)),node('strong',metricValue(key,value),cls));metrics.append(card);});body.append(metrics);if(r.metadata?.adapter==='openai-compatible'){body.append(node('p',r.metrics.cost_usd==null?'API cost not reported by provider.':'API cost as reported by provider.','ev-detail-context'));if(r.metadata.actual_model)body.append(node('p',`Reported model: ${r.metadata.actual_model}`,'ev-detail-context'));}
  if(r.metrics.contains_expected===0)body.append(node('p','The response did not contain the expected text.','ev-detail-context'));
  const technical=node('details',undefined,'ev-run-technical');technical.append(node('summary','Technical details'),node('pre',JSON.stringify({metrics:r.metrics,dataset_hash:r.dataset_hash,metadata:r.metadata},null,2),'p0-output'));body.append(technical);dialog.showModal();el('ev-run-close').focus();
  dialog.addEventListener('close',()=>{if(trigger.isConnected)trigger.focus();},{once:true});
}
el('ev-run-close').addEventListener('click',()=>el('ev-run-dialog').close());
function renderEvalHistory(){
  const metric=el('ev-metric').value,total=evalView.length;evalPage=Math.min(evalPage,Math.max(0,Math.ceil(total/evalPageSize)-1));const start=evalPage*evalPageSize,visible=evalView.slice(start,start+evalPageSize);
  const table=node('table');const head=table.createTHead().insertRow();['Version',metricLabel(metric)||'Result','Date','Details'].forEach(h=>head.append(node('th',h)));const body=table.createTBody();
  visible.forEach(r=>{const row=body.insertRow();row.insertCell().append(node('strong',`v${r.version}`));const val=row.insertCell();val.textContent=metricValue(metric,r.metrics[metric]);if(metric==='contains_expected'&&[0,1].includes(r.metrics[metric]))val.className=r.metrics[metric]===1?'ev-good':'ev-bad';row.insertCell().textContent=formatDate(r.created_at);const button=node('button',`Run #${r.id}${simulatedRun(r)?' · demo':''}`,'ghost-button ev-run-link');button.type='button';button.setAttribute('aria-label',`View run ${r.id}`);button.onclick=()=>openRunDetails(r,button);row.insertCell().append(button);});
  el('ev-table').replaceChildren(total?table:node('p','No saved runs match these filters.','release-empty'));el('ev-history-count').textContent=`${total} matching runs`;el('ev-page-count').textContent=total?`${start+1}–${Math.min(start+evalPageSize,total)} of ${total}`:'0 runs';el('ev-prev').disabled=evalPage===0;el('ev-next').disabled=start+evalPageSize>=total;
}
function updateEvaluation(changed) {
  let view=runs.filter(r=>r.prompt_id===el('ev-prompt').value);
  if(changed==='prompt')optionsFor('ev-suite',[...new Set(view.map(r=>r.suite))].sort());
  view=view.filter(r=>r.suite===el('ev-suite').value);
  const modelKey=r=>JSON.stringify(r.model??null);
  if(['prompt','suite'].includes(changed))optionsFor('ev-model',[...new Map(view.map(r=>[modelKey(r),{value:modelKey(r),label:r.model??'(no model)'}])).values()]);
  view=view.filter(r=>modelKey(r)===el('ev-model').value);
  if(['prompt','suite','model'].includes(changed))optionsFor('ev-dataset',[...new Set(view.map(datasetKey))].map(x=>({value:x,label:x==='(unknown)'?'Unknown':x.length>16?x.slice(0,12)+'…':x})));
  view=view.filter(r=>datasetKey(r)===el('ev-dataset').value);
  if(changed!=='metric')optionsFor('ev-metric',[...new Set(view.flatMap(r=>Object.keys(r.metrics)))].sort().map(k=>({value:k,label:metricLabel(k)})));
  const metric=el('ev-metric').value;evalView=view;evalPage=0;renderEvalHistory();
  el('ev-context').textContent=el('ev-dataset').selectedOptions[0]?.textContent||'—';
  const plot=el('ev-chart');plot.replaceChildren();
  if(!view.length){plot.append(node('p','No saved results yet. Run an evaluation or import an external report using the CLI.','release-empty'));return;}
  if(view.some(simulatedRun))plot.append(node('p','Simulated demo results are included. These are not measured model performance.','ev-demo-note'));
  if(el('ev-dataset').value==='(unknown)'){plot.append(node('p','Dataset identity unknown. Individual runs are shown below; no comparison is claimed.','release-empty'));return;}
  const latest=new Map();view.forEach(r=>{if(typeof r.metrics[metric]==='number'&&Number.isFinite(r.metrics[metric])&&!latest.has(r.version))latest.set(r.version,r);});
  const points=[...latest.values()].sort((a,b)=>a.version-b.version);if(!points.length){plot.append(node('p','This metric has no numeric values to compare.'));return;}
  if(new Set(points.map(simulatedRun)).size>1){plot.append(node('p','Measured and simulated results cannot be compared. See individual runs below.','release-empty'));return;}
  const first=points[0],last=points[points.length-1],delta=last.metrics[metric]-first.metrics[metric],direction=metricInfo[metric]?.direction;
  const trend=delta===0?'unchanged':!direction?'neutral':(direction==='higher'?delta>0:delta<0)?'good':'bad';
  const cards=node('div',undefined,'ev-kpis');const add=(label,value,cls)=>{const c=node('div',undefined,'ev-kpi');c.append(node('span',label),node('strong',value,cls));cards.append(c);};
  add(`Latest tested · v${last.version}`,metricValue(metric,last.metrics[metric]));
  if(points.length>1){add(`First tested · v${first.version}`,metricValue(metric,first.metrics[metric]));const change=metric==='contains_expected'&&[0,1].includes(first.metrics[metric])&&[0,1].includes(last.metrics[metric])?`${metricValue(metric,first.metrics[metric])} → ${metricValue(metric,last.metrics[metric])}`:metric==='pass_rate'?`${delta>0?'+':''}${Number((delta*100).toPrecision(5))} pp`:`${delta>0?'+':''}${Number(delta.toPrecision(5))}${metric==='duration_ms'?' ms':''}`;add('Change',change,trend==='good'?'ev-good':trend==='bad'?'ev-bad':'');}
  else add('Comparable versions','1');
  plot.append(cards);
  const title=points.length===1?'Test another version to compare.':trend==='good'?'Improved':trend==='bad'?'Regressed':trend==='unchanged'?'No change':'Metric changed';
  plot.append(node('p',points.length===1?title:`${title} · v${first.version} → v${last.version}${!direction&&delta!==0?' (direction not defined)':''}`,`ev-trend ${trend==='good'?'ev-good':trend==='bad'?'ev-bad':''}`));
  if(points.length===1)return;
  const min=Math.min(...points.map(r=>r.metrics[metric])),max=Math.max(...points.map(r=>r.metrics[metric]));
  const ns='http://www.w3.org/2000/svg',svg=document.createElementNS(ns,'svg');svg.setAttribute('viewBox','0 0 640 200');svg.setAttribute('role','img');svg.setAttribute('aria-label',`${metricLabel(metric)} trend, latest run per version`);svg.classList.add('p0-chart');
  const make=(tag,attrs,text)=>{const a=document.createElementNS(ns,tag);Object.entries(attrs).forEach(([k,v])=>a.setAttribute(k,v));if(text!==undefined)a.textContent=text;svg.append(a);return a;};
  const x=i=>84+i*520/(points.length-1),y=v=>max===min?90:154-(v-min)*125/(max-min),color=trend==='bad'?'#fca5a5':trend==='good'?'#58d6a2':'#9baabb';
  [29,154].forEach((yy,i)=>{make('line',{x1:80,y1:yy,x2:610,y2:yy,stroke:'currentColor',opacity:'.18'});make('text',{x:72,y:yy+4,'text-anchor':'end',fill:'currentColor','font-size':11},metricValue(metric,i?min:max));});
  make('polyline',{points:points.map((r,i)=>`${x(i)},${y(r.metrics[metric])}`).join(' '),fill:'none',stroke:color,'stroke-width':2});
  points.forEach((r,i)=>{const c=make('circle',{cx:x(i),cy:y(r.metrics[metric]),r:4,fill:color});const t=document.createElementNS(ns,'title');t.textContent=`v${r.version}: ${metricValue(metric,r.metrics[metric])}`;c.append(t);if(points.length<=12||i===0||i===points.length-1)make('text',{x:x(i),y:177,'text-anchor':'middle',fill:'currentColor','font-size':11},`v${r.version}`);});plot.append(svg,node('p','Latest saved run per version · same suite, model and dataset. Not a release decision.','release-note'));
}
['prompt','suite','model','dataset','metric'].forEach(k=>el('ev-'+k).addEventListener('change',()=>{if(k==='prompt')state.workspacePrompt=el('ev-prompt').value;updateEvaluation(k);}));
el('ev-prev').addEventListener('click',()=>{evalPage--;renderEvalHistory();});el('ev-next').addEventListener('click',()=>{evalPage++;renderEvalHistory();});
action('ev-refresh',()=>loadRuns(),'ev-status');
let releaseLabels=[],releaseRuns=[],releaseGeneration=0,releaseListGeneration=0,releasePage=0,releaseBusy=false;
const releasePageSize=12;
function releaseListView(){++releaseGeneration;el('release-detail').hidden=true;el('release-list-view').hidden=false;el('release-result').replaceChildren();releaseRuns=[];}
function renderReleaseList(){
  const q=el('release-search').value.trim().toLowerCase(),filter=el('release-filter').value;
  const rows=releaseLabels.filter(r=>(!q||`${r.prompt_id} ${r.label}`.toLowerCase().includes(q))&&(!filter||r.label===filter));
  const pages=Math.max(1,Math.ceil(rows.length/releasePageSize));releasePage=Math.max(0,Math.min(releasePage,pages-1));
  const start=releasePage*releasePageSize, visible=rows.slice(start,start+releasePageSize);
  const table=node('table');const head=table.createTHead().insertRow();['Prompt','Label','Version','Updated',''].forEach(h=>head.append(node('th',h)));
  const body=table.createTBody();visible.forEach(r=>{const row=body.insertRow();row.insertCell().append(node('strong',r.prompt_id));row.insertCell().append(node('span',r.label,'release-label-pill'));row.insertCell().textContent=`v${r.version}`;row.insertCell().textContent=formatDate(r.updated_at);const button=node('button','Review','ghost-button release-review');button.type='button';button.setAttribute('aria-label',`Review ${r.prompt_id} ${r.label}`);button.addEventListener('click',()=>openRelease(r).catch(e=>{el('release-result').textContent=e.message;}));row.insertCell().append(button);});
  el('release-labels').replaceChildren(visible.length?table:node('p',releaseLabels.length?'No releases match your filters.':'No release labels yet. Create a label with the CLI first.','release-empty'));
  el('release-count').textContent=String(releaseLabels.length);el('release-page-count').textContent=rows.length?`${start+1}–${start+visible.length} of ${rows.length}`:'0 releases';el('release-prev').disabled=releasePage===0;el('release-next').disabled=releasePage>=pages-1;
}
async function loadReleases({keepSearch=false}={}){const generation=++releaseListGeneration;releaseListView();el('release-list-status').textContent='Loading releases…';const data=await getJson('/api/releases');if(generation!==releaseListGeneration)return;releaseLabels=data.labels;optionsFor('release-filter',[...new Set(releaseLabels.map(r=>r.label))].sort(),'All labels');if(!keepSearch){el('release-search').value=releaseLabels.some(r=>r.prompt_id===state.workspacePrompt)?state.workspacePrompt:'';el('release-filter').value='';refreshCustomSelect(el('release-filter'));}releasePage=0;renderReleaseList();el('release-list-status').textContent='';}
async function openRelease(row){const generation=++releaseGeneration;state.workspacePrompt=row.prompt_id;el('release-list-view').hidden=true;el('release-detail').hidden=false;el('release-title').textContent=`${row.prompt_id} · ${row.label}`;el('release-current').textContent=`v${row.version}`;el('release-baseline').textContent='Review a different version before updating this label.';el('policy-settings').open=false;el('policy-advanced').open=false;el('policy-use-json').checked=false;el('policy-tolerance').value='0';releaseRuns=[];optionsFor('release-prompt',[row.prompt_id]);optionsFor('release-label',[row.label]);optionsFor('release-candidate',[],'Choose version');updateBaseline();el('policy-help').textContent='Loading saved evaluations…';el('release-back').focus();
  const [v,e]=await Promise.all([getJson(`/api/prompts/${encodeURIComponent(row.prompt_id)}/versions`),getJson(`/api/evaluations?limit=2000&id=${encodeURIComponent(row.prompt_id)}`)]);if(generation!==releaseGeneration)return;releaseRuns=e.evaluations;optionsFor('release-candidate',v.versions.filter(x=>x.version!==row.version).map(x=>({value:String(x.version),label:`v${x.version}`})),'Choose version');updateBaseline();}
function releaseRow(){return releaseLabels.find(r=>r.prompt_id===el('release-prompt').value&&r.label===el('release-label').value);}
el('release-search').addEventListener('input',()=>{releasePage=0;renderReleaseList();});el('release-filter').addEventListener('change',()=>{releasePage=0;renderReleaseList();});el('release-prev').addEventListener('click',()=>{releasePage--;renderReleaseList();});el('release-next').addEventListener('click',()=>{releasePage++;renderReleaseList();});el('release-back').addEventListener('click',()=>{releaseListView();renderReleaseList();el('release-search').focus();});action('release-refresh',()=>loadReleases({keepSearch:true}),'release-list-status');
function policyPairs(){const row=releaseRow(),candidate=Number(el('release-candidate').value);if(!row||!candidate)return [];const latest=new Map();releaseRuns.filter(r=>r.prompt_id===row.prompt_id&&r.model&&r.suite).forEach(r=>{const key=JSON.stringify([r.version,r.suite,r.model]);if(!latest.has(key))latest.set(key,r);});return [...latest.values()].filter(r=>r.version===row.version).map(left=>[left,latest.get(JSON.stringify([candidate,left.suite,left.model]))]).filter(([left,right])=>right&&![left,right].some(r=>r.metadata?.dynamic_routing===true||(r.suite==='openai-compatible:openrouter'&&['openrouter/free','openrouter/auto'].includes(r.model)))&&left.dataset_hash&&left.dataset_hash===right.dataset_hash&&Object.keys(left.metrics).some(k=>typeof left.metrics[k]==='number'&&typeof right.metrics[k]==='number'));}
function updatePolicyFields(){clearPolicyStatus();const pairs=policyPairs();optionsFor('policy-suite',[...new Set(pairs.map(([r])=>r.suite))].sort());const suite=el('policy-suite').value,bySuite=pairs.filter(([r])=>r.suite===suite);optionsFor('policy-model',[...new Set(bySuite.map(([r])=>r.model))].sort());const pair=bySuite.find(([r])=>r.model===el('policy-model').value);optionsFor('policy-metric',pair?Object.keys(pair[0].metrics).filter(k=>typeof pair[0].metrics[k]==='number'&&typeof pair[1].metrics[k]==='number').sort():[]);el('policy-direction').value=metricInfo[el('policy-metric').value]?.direction==='lower'?'lower':'higher';refreshCustomSelect(el('policy-direction'));updatePolicy();}
function updatePolicy(){const advanced=el('policy-use-json').checked;el('release-policy').readOnly=!advanced;const suite=el('policy-suite').value,model=el('policy-model').value,metric=el('policy-metric').value,tolerance=el('policy-tolerance').value;const valid=!!(suite&&model&&metric&&tolerance.trim()!==''&&Number.isFinite(Number(tolerance))&&Number(tolerance)>=0);if(!advanced)el('release-policy').value=valid?JSON.stringify({suite,model,metrics:{[metric]:{direction:el('policy-direction').value,max_regression:Number(tolerance)}}},null,2):'';const candidate=Number(el('release-candidate').value),row=releaseRow();el('policy-help').textContent=!candidate?'Choose a candidate version.':advanced?'Custom JSON active.':!policyPairs().length?'No comparable evaluations. Run tests on both versions with the same model, suite and dataset.':valid?'Ready to check.':'Choose a metric and enter a non-negative tolerance.';el('release-rule-summary').textContent=advanced?'Custom JSON':`${el('policy-direction').value==='higher'?'Higher':'Lower'} is better · tolerance ${tolerance||'—'}`;const ready=!!row&&!!candidate&&candidate!==row.version&&(advanced?isPolicyObject():valid)&&!releaseBusy;el('release-check').disabled=!ready;el('release-promote').disabled=!ready;}
function isPolicyObject(){try{const p=JSON.parse(el('release-policy').value);return p!==null&&typeof p==='object'&&!Array.isArray(p);}catch(_){return false;}}
const policyExample={suite:'ollama',model:'qwen3.5:4b',metrics:{contains_expected:{direction:'higher',max_regression:0}}};
function clearPolicyStatus(){el('policy-json-status').textContent='';}
el('policy-example').addEventListener('click',()=>{
  const field=el('release-policy');if(el('policy-use-json').checked&&field.value.trim()&&!confirm('Replace your custom JSON with an example?'))return;
  // Reuse the generated policy when possible; otherwise use the documented example.
  const example=!el('policy-use-json').checked&&isPolicyObject()?JSON.parse(field.value):policyExample;
  el('policy-use-json').checked=true;field.value=JSON.stringify(example,null,2);updatePolicy();
  el('policy-json-status').textContent='Example loaded. Adjust the suite, model and metric to match your saved runs.';field.focus();
});
el('release-policy').addEventListener('input',()=>{clearPolicyStatus();updatePolicy();});
el('policy-use-json').addEventListener('change',clearPolicyStatus);
action('policy-validate',async()=>{const text=el('release-policy').value;const policy=JSON.parse(text);await workspacePost('/api/releases/validate-policy',{policy});if(text===el('release-policy').value)el('policy-json-status').textContent='Valid policy format. Run Check quality to evaluate the selected versions.';},'policy-json-status');
action('policy-copy',async()=>{const text=el('release-policy').value;if(!text.trim())throw new Error('Load an example or choose a quality rule first.');await copyText(text,'Copied policy JSON');},'policy-json-status');
function updateBaseline(){el('release-result').replaceChildren();updatePolicyFields();}
function releaseRequest(){const row=releaseRow(),candidate=Number(el('release-candidate').value);if(!row||!candidate||candidate===row.version)throw new Error('Choose a different candidate version.');return {id:row.prompt_id,label:row.label,baseline:row.version,candidate,policy:JSON.parse(el('release-policy').value)};}
function displayGate(result){const gate=result.gate||result;const left=gate.comparison?.baseline_run?.dataset_hash,right=gate.comparison?.candidate_run?.dataset_hash;const comparable=!!left&&left===right;const pass=gate.passed&&comparable,heading=result.promoted?'Release updated':('promoted' in result||!pass?'Promotion blocked':'Quality check passed');const area=el('release-result');area.replaceChildren();const summary=node('div',undefined,`release-outcome ${result.promoted||pass?'release-pass':'release-fail'}`);summary.append(node('strong',heading),node('p',result.reason||(!comparable?'Dataset identity missing or different.':pass?'The selected rule passed.':'The candidate did not meet the selected rule.')));area.append(summary);if((gate.metrics||[]).length){const details=node('details');details.append(node('summary','Metric details'));const lines=(gate.metrics||[]).map(m=>`${m.passed?'PASS':'FAIL'} ${m.metric}: ${m.message}`);lines.push(comparable?'Dataset hashes match.':'Dataset identity missing or different.');details.append(node('pre',lines.join('\n'),'p0-output'));area.append(details);}}
['policy-direction','policy-suite','policy-model','policy-metric'].forEach(id=>enhanceSelect(el(id)));
el('release-candidate').addEventListener('change',updateBaseline);
['policy-suite','policy-model','policy-metric'].forEach(id=>el(id).addEventListener('change',()=>{el('release-result').replaceChildren();updatePolicyFields();}));
['policy-direction','policy-use-json'].forEach(id=>el(id).addEventListener('change',()=>{el('release-result').replaceChildren();clearPolicyStatus();updatePolicy();}));el('policy-tolerance').addEventListener('input',()=>{el('release-result').replaceChildren();clearPolicyStatus();updatePolicy();});el('release-policy').addEventListener('input',()=>el('release-result').replaceChildren());
async function runRelease(promote){if(releaseBusy)return;const r=releaseRequest(),generation=releaseGeneration;if(promote&&!confirm(`Check gate and promote ${r.id} ${r.label} from v${r.baseline} to v${r.candidate}?`))return;releaseBusy=true;updatePolicy();el('release-result').textContent='Checking quality…';try{const q=new URLSearchParams({from:String(r.baseline),to:String(r.candidate),policy:JSON.stringify(r.policy)});const result=promote?await workspacePost('/api/releases/promote',r):await getJson(`/api/prompts/${encodeURIComponent(r.id)}/evaluation-gate?${q}`);if(result.promoted){await loadReleases({keepSearch:true});el('release-list-status').textContent=`Updated ${r.id} · ${r.label} to v${r.candidate}.`;await refreshDashboardData();}else if(generation===releaseGeneration&&JSON.stringify(r)===JSON.stringify(releaseRequest()))displayGate(result);}catch(e){if(generation===releaseGeneration)el('release-result').textContent=e.message;}finally{releaseBusy=false;updatePolicy();}}
el('release-check').addEventListener('click',()=>runRelease(false));el('release-promote').addEventListener('click',()=>runRelease(true));
const providerInfo={'openai-compatible':{title:'Universal API Provider',description:'Evaluate with cloud APIs and local OpenAI-compatible models.'},ollama:{title:'Ollama',description:'Run prompt evaluations on local language models and import or export Modelfiles.'},promptfoo:{title:'Promptfoo',description:'Import saved benchmark reports and compare test metrics.'},mlflow:{title:'MLflow',description:'Import and publish prompts to a configured Prompt Registry.'},huggingface:{title:'Hugging Face',description:'Publish prompt artifacts to an existing private dataset.'}};
async function loadPlugins(){const cards=el('plugin-cards');let result;try{result=await getJson('/api/plugins');}catch(e){cards.replaceChildren();el('plugin-status').textContent=`Could not discover providers: ${e.message}. Check promptledger plugins doctor in the same terminal.`;return;}cards.replaceChildren();el('plugin-status').textContent=result.state_error?`Plugin preferences unavailable: ${result.state_error}. Actions are disabled until repaired.`:`${result.plugins.length} installed · SDK API ${result.api_version} · No automatic execution`;
  const installed=new Map(result.plugins.map(p=>[p.name,p]));const names=[...new Set([...Object.keys(providerInfo),...installed.keys()])];
  names.forEach(name=>{const p=installed.get(name)||{name,status:'not-installed'},info=providerInfo[name]||{title:name,description:'Third-party provider. Validate its manifest to see supported capabilities.'};const card=node('article',undefined,'panel p0-plugin');const head=node('div',undefined,'p0-plugin-head');head.append(node('h3',info.title),node('span',({'available':'Installed','enabled':'Enabled','disabled':'Disabled','conflict':'Name conflict','unknown':'State unknown','not-installed':'Not installed'})[p.status]||p.status,`p0-pill p0-state-${p.status}`));head.lastChild.title=p.status==='available'?'Installed · default allowed':head.lastChild.textContent;card.append(head,node('p',info.description,'plugin-description'));const controls=node('div',undefined,'p0-actions'),output=node('pre','','p0-output'),feedback=node('p','','p0-plugin-feedback'),details=node('details',undefined,'p0-plugin-details');details.hidden=true;details.append(node('summary','Technical details'),output);const showResult=(label,result)=>{feedback.textContent=label;feedback.classList.remove('p0-error');output.textContent=JSON.stringify(result,null,2);details.hidden=false;details.open=false;};const blocked=!!result.state_error||['conflict','unknown'].includes(p.status);const add=(label,fn,disabled=false)=>{const b=node('button',label,'ghost-button');b.type='button';b.disabled=disabled;b.addEventListener('click',async()=>{b.disabled=true;try{await fn();}catch(e){feedback.textContent=e.message;feedback.classList.add('p0-error');details.hidden=true;output.textContent='';}finally{b.disabled=disabled;}});controls.append(b);return b;};
    if(p.status==='not-installed'){const cmd=`python -m pip install -e ./plugins/${name}`;card.append(node('p','From the PromptLedger source checkout:'),node('pre',cmd,'p0-output'));add('Copy install command',()=>copyText(cmd,'Copied install command'));}
    else{add(p.status==='disabled'?'Enable':'Disable',async()=>{await workspacePost('/api/plugins/state',{name:p.name,enabled:p.status==='disabled'});await loadPlugins();},blocked);add('Validate SDK',async()=>{if(confirm(`Load trusted Python code for ${p.name}?`)){const r=await workspacePost('/api/plugins/validate',{name:p.name,confirmed:true});showResult(`SDK compatible · v${r.version} · ${(r.capabilities||[]).join(', ')}`,r);}},blocked||p.status==='disabled');if(name==='openai-compatible'){add('Models',()=>{goPage('evaluations');openEvaluationRunner('cloud');},blocked||p.status==='disabled');}else add('Health check',async()=>{if(confirm(`Run trusted code for ${p.name}? This may contact its configured service.`)){const r=await workspacePost('/api/plugins/healthcheck',{name:p.name,confirmed:true});showResult(`Health check: ${r.status||'completed'}${r.note?' · '+r.note:''}`,r);}},blocked||p.status==='disabled');}
    card.append(controls,feedback,details);cards.append(card);});}
action('plugins-refresh',loadPlugins,'plugin-status');
const devCapabilities=[
  {name:'Import prompts',api:'PromptImporter',description:'Read a prompt from another tool and return its content to the local workspace.',signature:'import_prompt(ImportRequest) → ImportedPrompt',icon:'↓'},
  {name:'Export prompts',api:'PromptExporter',description:'Convert a stored prompt into another tool’s format or file.',signature:'export_prompt(ExportRequest) → OperationResult',icon:'↑'},
  {name:'Run evaluations',api:'EvaluationProvider',description:'Run tests or import benchmark results and return numeric metrics. The starter includes a simple character-count example.',signature:'evaluate(EvaluationRequest) → EvaluationResult',icon:'≈'},
  {name:'Publish artifacts',api:'ArtifactPublisher',description:'Send a prompt artifact to an explicitly chosen external destination.',signature:'publish(PublishRequest) → OperationResult',icon:'↗'},
  {name:'Health checks',api:'HealthcheckProvider',description:'Report provider availability or connection status. The starter includes a minimal example.',signature:'healthcheck(options) → dict',icon:'✓'}
];
let devCommandLines=[];
function devSelectCapability(index){
  const cap=devCapabilities[index];
  el('dev-capabilities').querySelectorAll('button').forEach((b,i)=>b.setAttribute('aria-pressed',String(i===index)));
  el('dev-cap-title').textContent=cap.api;el('dev-cap-description').textContent=cap.description;el('dev-cap-signature').textContent=cap.signature;
  el('dev-cap-detail').querySelector('details').open=false;
}
function devCommands(){
  const n=el('dev-name').value,valid=/^[a-z][a-z0-9-]{0,63}$/.test(n)&&!n.endsWith('-');
  const output=el('dev-commands');output.replaceChildren();el('dev-copy').disabled=!valid;el('dev-name').setAttribute('aria-invalid',String(!valid));
  el('dev-package-name').textContent=valid?'promptledger-'+n:'—';el('dev-path').textContent=valid?'./plugins/'+n:'—';
  el('dev-status').textContent=valid?'':'Enter a lowercase name, starting with a letter and ending with a letter or digit.';
  if(!valid){devCommandLines=[];return;}
  const path='./plugins/'+n;
  const steps=[['Scaffold',`promptledger plugins scaffold ${n} --out ${path}`],['Install locally',`python -m pip install -e ${path}`],['Check SDK contract',`promptledger plugins conformance ${n} --confirm`],['Run example tests',`python -m unittest discover -s ${path}/tests`]];
  devCommandLines=steps.map(s=>s[1]);
  steps.forEach(([label,cmd],i)=>{const item=node('div',undefined,'dev-command');const header=node('div',undefined,'dev-command-label');const copy=node('button','Copy','ghost-button');copy.type='button';copy.setAttribute('aria-label','Copy '+label+' command');copy.addEventListener('click',()=>devCopy(cmd));header.append(node('span',`${i+1} · ${label}`),copy);item.append(header,node('code',cmd));output.append(item);});
}
async function devCopy(text){try{if(!navigator.clipboard)throw new Error('Clipboard unavailable');await navigator.clipboard.writeText(text);el('dev-status').textContent='Copied to clipboard.';showToast('Copied commands');}catch(e){el('dev-status').textContent='Clipboard unavailable. Select and copy the command manually.';}}
devCapabilities.forEach((cap,i)=>{const b=node('button',undefined,'dev-capability');b.type='button';b.setAttribute('aria-pressed','false');const icon=node('span',cap.icon,'dev-cap-icon');icon.setAttribute('aria-hidden','true');b.append(icon,node('span',cap.name),node('span','›','dev-cap-arrow'));b.addEventListener('click',()=>devSelectCapability(i));el('dev-capabilities').append(b);});
devSelectCapability(2);el('dev-name').addEventListener('input',devCommands);el('dev-copy').addEventListener('click',()=>devCopy(devCommandLines.join('\n')));devCommands();
const pages=['prompts','evaluations','releases','integrations','developer'];
document.querySelectorAll('[data-page]').forEach(b=>b.addEventListener('click',async()=>{const page=b.dataset.page;pages.forEach(p=>el('page-'+p).classList.toggle('is-hidden',p!==page));el('prompt-filters').classList.toggle('is-hidden',page!=='prompts');document.querySelectorAll('[data-page]').forEach(x=>{x.classList.toggle('active',x===b);if(x===b)x.setAttribute('aria-current','page');else x.removeAttribute('aria-current');});try{if(page==='evaluations'){showEvaluationResults();await loadRuns();}if(page==='releases')await loadReleases();if(page==='integrations')await loadPlugins();}catch(e){const target={evaluations:'ev-status',releases:'release-list-status',integrations:'plugin-status'}[page];if(target)el(target).textContent=e.message;}}));
