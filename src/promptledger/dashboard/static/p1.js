/* Local prompt editing and explicitly approved model evaluation. */
let editorBase=0, editorBusy=false, runBusy=false, runVersionGeneration=0, preferredRunVersion=null, loadedRunPrompt=null;
const goPage=name=>document.querySelector(`[data-page="${name}"]`).click();
const editor=el('p1-editor');
let editorSnapshot='', editorReturnFocus=null;
const editorFields=['id','reason','content','collection','role','author','env','tags'];
const snapshotEditor=()=>JSON.stringify(editorFields.map(k=>el('p1-'+k).value));
function resizeEditor(){const area=el('p1-content');area.style.height='auto';area.style.height=`${Math.min(420,Math.max(164,area.scrollHeight))}px`;el('p1-content-count').textContent=`${area.value.length.toLocaleString()} characters`;}
function startEditor(record=null, returnFocus=null){
  if(editor.open||editorBusy)return;
  editorReturnFocus=returnFocus||document.activeElement;
  editorBase=record?.version||0;
  el('p1-editor-title').textContent=record?`Edit ${record.prompt_id} · v${record.version}`:'New prompt';
  el('p1-editor-hint').textContent=record?'Save a new version. Previous content, metadata and scores stay unchanged.':'Create your first version. Everything stays on this computer.';
  el('p1-save').textContent=record?'Save new version':'Save prompt';
  el('p1-id').value=record?.prompt_id||'';el('p1-id').readOnly=!!record;
  el('p1-reason').value='';el('p1-content').value=record?.content||'';el('p1-secret').checked=false;el('p1-secret-warning').hidden=true;
  ['collection','role','author','env','tags'].forEach(k=>el('p1-'+k).value='');
  enhanceSelect(el('p1-role'));refreshCustomSelect(el('p1-role'));
  el('p1-create-meta').hidden=!!record;el('p1-create-meta').open=false;
  el('p1-save-status').textContent='';editorSnapshot=snapshotEditor();editor.showModal();document.body.classList.add('editor-open');resizeEditor();el(record?'p1-content':'p1-id').focus();
}
function closeEditor(){if(editorBusy)return;if(snapshotEditor()!==editorSnapshot&&!confirm('Discard unsaved changes?'))return;editor.close();}
editor.addEventListener('cancel',e=>{e.preventDefault();closeEditor();});
editor.addEventListener('close',()=>{document.body.classList.remove('editor-open');if(editorReturnFocus?.isConnected&&editorReturnFocus.getClientRects().length)editorReturnFocus.focus();else el('p1-new').focus();});
el('p1-content').addEventListener('input',()=>{resizeEditor();el('p1-secret').checked=false;el('p1-secret-warning').hidden=true;});
el('p1-new').addEventListener('click',()=>startEditor());
el('p1-cancel').addEventListener('click',closeEditor);
el('p1-close').addEventListener('click',closeEditor);
el('p1-edit').addEventListener('click',async()=>{if(editorBusy||editor.open||!state.selectedPrompt)return;try{const p=await getJson(`/api/prompts/${encodeURIComponent(state.selectedPrompt)}`);closeModal();startEditor(p.latest,el('p1-new'));}catch(e){showToast(e.message);}});
el('p1-save').addEventListener('click',async()=>{
 if(editorBusy)return;editorBusy=true;['p1-save','p1-cancel','p1-close'].forEach(id=>el(id).disabled=true);el('p1-save-status').textContent='Saving locally…';
 try{const data={id:el('p1-id').value,base_version:editorBase,content:el('p1-content').value,reason:el('p1-reason').value,allow_secret:el('p1-secret').checked};['collection','role','author','env','tags'].forEach(k=>data[k]=el('p1-'+k).value);
 const result=await workspacePost('/api/prompts/save',data);editorBase=result.version;el('p1-id').readOnly=true;el('p1-create-meta').hidden=true;editorSnapshot=snapshotEditor();
 const msg=result.created?`Saved ${result.prompt_id} · v${result.version}`:`No content change; v${result.version} retained`;
 el('p1-save-status').textContent=msg;state.workspacePrompt=result.prompt_id;editor.close();
 try{await refreshDashboardData();[['collection-filter','collections','All collections'],['role-filter','roles','All roles'],['env-filter','envs','All envs'],['marker-filter','markers','All markers']].forEach(([id,key,label])=>setOptions(el(id),state.facets[key]||[],label));el('search').value='';await applyFilters();await openPrompt(result.prompt_id);showToast(msg);}catch(e){showToast(`${msg}. Refresh the workspace: ${e.message}`);}
 }catch(e){el('p1-save-status').textContent=e.message;if(e.message.startsWith('Possible secret detected')){el('p1-secret-warning').hidden=false;el('p1-secret').focus();}}finally{editorBusy=false;['p1-save','p1-cancel','p1-close'].forEach(id=>el(id).disabled=false);}
});
function showEvaluationResults(){el('ev-results-view').hidden=false;el('p1-run-panel').hidden=true;el('ev-new-run').hidden=false;el('ev-refresh').hidden=false;}
async function openEvaluationRunner(mode){el('ev-results-view').hidden=true;el('p1-run-panel').hidden=false;el('ev-new-run').hidden=true;el('ev-refresh').hidden=true;el('p1-run').disabled=true;el('p1-models').disabled=true;el('p1-provider-status').textContent='Checking model providers…';el('p1-provider-status').dataset.kind='neutral';el('ev-mode-local').disabled=true;el('ev-mode-cloud').disabled=true;try{await loadEvaluationForm(mode);}catch(e){el('p1-provider-status').textContent='Could not load providers';el('p1-run-status').textContent=e.message;}finally{el('ev-mode-local').disabled=false;el('ev-mode-cloud').disabled=false;}}
el('ev-new-run').addEventListener('click',()=>{preferredRunVersion=null;openEvaluationRunner();});
el('ev-back').addEventListener('click',()=>{showEvaluationResults();el('ev-new-run').focus();});
function selectValue(id,value){if([...el(id).options].some(o=>o.value===String(value))){el(id).value=String(value);refreshCustomSelect(el(id));}}
async function loadRunVersions(){const gen=++runVersionGeneration,id=el('p1-run-prompt').value,prior=loadedRunPrompt===id?el('p1-run-version').value:null;optionsFor('p1-run-version',[]);providerControls();if(!id)return;const data=await getJson(`/api/prompts/${encodeURIComponent(id)}/versions`);if(gen!==runVersionGeneration)return;optionsFor('p1-run-version',data.versions.map(v=>({value:String(v.version),label:`v${v.version}`})));loadedRunPrompt=id;if(preferredRunVersion!==null){selectValue('p1-run-version',preferredRunVersion);preferredRunVersion=null;}else if(prior)selectValue('p1-run-version',prior);providerControls();}
let modelProviders=[], catalogBusy=false, catalogGeneration=0, evaluationMode='local', formGeneration=0;
const providerConnections=new Map(), modelCatalogs=new Map();
const currentProvider=()=>modelProviders.find(p=>p.id===el('p1-run-provider').value);
const modelHints={ollama:'e.g. qwen3.5:4b',deepseek:'e.g. deepseek-flash',openrouter:'e.g. openrouter/free',openai:'e.g. gpt-4o-mini',groq:'Enter a Groq model ID',lmstudio:'Enter your loaded model ID',vllm:'Enter your served model ID'};
function connectionResult(p,ok,message=''){providerConnections.set(p.id,{ok,message});if(currentProvider()?.id===p.id)providerControls();}
function providerControls(){
 const p=currentProvider(),ready=!!p?.ready,remote=!!p?.remote,connection=providerConnections.get(p?.id),status=el('p1-provider-status');
 el('ev-api-settings').hidden=!p||p.id==='ollama';el('ev-thinking-field').hidden=!p||!['deepseek','openrouter'].includes(p.id);el('ev-remote-warning').hidden=!remote;
 let title='Provider unavailable',detail='Install or enable the provider in Integrations.',tone='error';
 if(p&&['available','enabled'].includes(p.status)){
  if(remote&&!p.credential_set){title='API key missing';detail=`Set ${p.credential_env} in your terminal, then restart the dashboard. Keys are never entered here.`;}
  else if(connection&&!connection.ok){const code=connection.message.match(/HTTP (\d{3})/)?.[1];title=code==='401'?'API key rejected · 401':code==='429'?'Rate limit / capacity · 429':code==='402'?'Billing restriction · 402':code?`Last request failed · ${code}`:'Last request failed';detail=connection.message+(code==='401'&&p.credential_env?` Update ${p.credential_env} in your terminal and restart the dashboard.`:'');}
  else if(connection?.ok){title=p.id==='ollama'?'Local service responded · use local models only':'Last request succeeded';detail='The service responded successfully. Future requests may still fail.';tone='good';}
  else if(remote){title='API key detected · not verified';detail=`${p.credential_env} is set in the server environment. Use Find models to check access without sending a prompt.`;tone='neutral';}
  else{title=p.id==='ollama'?'Local models only · not checked':'Local service · not checked';detail=p.id==='ollama'?'Use downloaded local models only; cloud-backed Ollama models may forward data.':'Uses a fixed loopback endpoint. API key optional.';tone='neutral';}
 }else if(p){detail=`${p.title}: ${p.status}. Manage integrations first.`;}
 status.textContent=title;status.dataset.kind=tone;el('ev-connection-details').textContent=detail;
 el('p1-models').textContent=catalogBusy?'Finding…':modelCatalogs.has(p?.id)?'Choose model':'Find models';
 const selected=modelCatalogs.get(p?.id)?.find(m=>m.id===el('p1-run-model').value.trim());const info=el('ev-selected-model-info');info.hidden=!selected||!remote;info.textContent=selected?modelSummary(selected):'';const complete=selected?.selectable!==false&&!!el('p1-run-prompt').value&&!!el('p1-run-version').value&&!!el('p1-run-model').value.trim()&&!!el('p1-run-expected').value.trim();const limit=Number(el('p1-max-tokens').value),validLimit=p?.id==='ollama'||(Number.isInteger(limit)&&limit>=1&&limit<=32768);
 el('p1-run').disabled=runBusy||!ready||!complete||!validLimit||(remote&&!el('p1-remote-consent').checked);el('p1-models').disabled=runBusy||catalogBusy||!ready;
}
function closeConnectionDetails(){el('ev-connection-details').hidden=true;el('ev-connection-help').setAttribute('aria-expanded','false');}
el('ev-connection-help').addEventListener('click',()=>{const d=el('ev-connection-details');d.hidden=!d.hidden;el('ev-connection-help').setAttribute('aria-expanded',String(!d.hidden));});
function resetProvider(){catalogGeneration++;catalogBusy=false;if(el('ev-model-dialog').open)el('ev-model-dialog').close();el('p1-run-model').value='';el('p1-run-model').placeholder=modelHints[currentProvider()?.id]||'Enter model ID';el('p1-remote-consent').checked=false;el('p1-thinking').value='default';el('ev-api-settings').querySelector('details').open=false;closeConnectionDetails();el('p1-run-status').textContent='';providerControls();}
function setEvaluationMode(mode,preferred){evaluationMode=mode;const remote=mode==='cloud';el('ev-mode-local').setAttribute('aria-pressed',String(!remote));el('ev-mode-cloud').setAttribute('aria-pressed',String(remote));const providers=modelProviders.filter(p=>p.remote===remote);optionsFor('p1-run-provider',providers.map(p=>({value:p.id,label:p.title})));const chosen=providers.find(p=>p.id===preferred)||providers.find(p=>p.ready)||providers[0];if(chosen)selectValue('p1-run-provider',chosen.id);resetProvider();}
async function loadEvaluationForm(mode){const gen=++formGeneration;const [data,providers]=await Promise.all([getJson('/api/prompts'),getJson('/api/evaluations/providers')]);if(gen!==formGeneration)return;optionsFor('p1-run-prompt',data.prompts.map(p=>p.prompt_id).sort());if(state.workspacePrompt)selectValue('p1-run-prompt',state.workspacePrompt);modelProviders=providers.providers;const prior=currentProvider(),next=mode||evaluationMode;setEvaluationMode(next,prior&&prior.remote===(next==='cloud')?prior.id:undefined);await loadRunVersions();}
el('ev-mode-local').addEventListener('click',()=>{if(evaluationMode!=='local')setEvaluationMode('local');});el('ev-mode-cloud').addEventListener('click',()=>{if(evaluationMode!=='cloud')setEvaluationMode('cloud');});
el('p1-run-provider').addEventListener('change',resetProvider);el('p1-remote-consent').addEventListener('change',providerControls);
['p1-run-model','p1-run-expected','p1-max-tokens'].forEach(id=>el(id).addEventListener('input',providerControls));

el('p1-run-version').addEventListener('change',()=>{el('p1-remote-consent').checked=false;providerControls();});
el('p1-run-prompt').addEventListener('change',()=>{state.workspacePrompt=el('p1-run-prompt').value;preferredRunVersion=null;el('p1-remote-consent').checked=false;loadRunVersions().catch(e=>el('p1-run-status').textContent=e.message);});
el('p1-evaluate').addEventListener('click',()=>{if(!state.selectedVersionDetail)return;state.workspacePrompt=state.selectedVersionDetail.prompt_id;preferredRunVersion=state.selectedVersionDetail.version;closeModal();goPage('evaluations');openEvaluationRunner();});
el('p1-release').addEventListener('click',()=>{state.workspacePrompt=state.selectedPrompt;closeModal();goPage('releases');});
el('p1-integrations').addEventListener('click',()=>goPage('integrations'));
const catalogNode=(tag,cls,text)=>node(tag,text,cls);
const modelDialog=el('ev-model-dialog');
let modelFilter='all',modelPage=0,catalogError='';
const modelPageSize=12;
const categories=[['all','All'],['free','Free'],['paid','Paid'],['batch','Batch'],['unknown','Price unknown']];
function priceLabel(m){return m.pricing==='free'?'Free':m.pricing==='paid'?'Paid':'Price unknown';}
function priceAmount(n){return '$'+Number(n).toLocaleString('en-US',{maximumSignificantDigits:5});}
function priceDetails(m){const bits=[];if(m.input_per_million!=null)bits.push(priceAmount(m.input_per_million)+'/M input');if(m.output_per_million!=null)bits.push(priceAmount(m.output_per_million)+'/M output');if(m.per_request>0)bits.push(priceAmount(m.per_request)+'/request');return bits.join(' · ');}
function modelSummary(m){return [priceLabel(m),priceDetails(m),m.batch==='only'?'Batch only — not supported here':m.batch==='supported'?'Batch available · standard evaluation only':m.selectable===false?'Chat completions unavailable':''].filter(Boolean).join(' · ');}
function renderModelCatalog(){
 const p=currentProvider(),all=modelCatalogs.get(p?.id)||[],q=el('ev-model-search').value.trim().toLowerCase(),matches=(m,f)=>f==='all'||(f==='batch'?['only','supported'].includes(m.batch):m.pricing===f);
 const searched=all.filter(m=>(m.name+' '+m.id).toLowerCase().includes(q)),filtered=searched.filter(m=>matches(m,modelFilter));
 el('ev-model-filters').replaceChildren(...(p?.remote?categories:[['all','All']]).map(([id,label])=>{const b=catalogNode('button','ghost-button');b.type='button';b.textContent=`${label} ${searched.filter(m=>matches(m,id)).length}`;b.setAttribute('aria-pressed',String(modelFilter===id));b.onclick=()=>{modelFilter=id;modelPage=0;renderModelCatalog();};return b;}));
 const pages=Math.max(1,Math.ceil(filtered.length/modelPageSize));modelPage=Math.min(modelPage,pages-1);const start=modelPage*modelPageSize;
 el('ev-model-count').textContent=catalogBusy?'Loading model catalog…':catalogError?catalogError:`${filtered.length} of ${all.length} models`;
 el('ev-model-page').textContent=filtered.length?`${start+1}–${Math.min(start+modelPageSize,filtered.length)} of ${filtered.length}`:'0 models';el('ev-model-prev').disabled=modelPage===0||catalogBusy;el('ev-model-next').disabled=modelPage>=pages-1||catalogBusy;el('ev-model-refresh').disabled=catalogBusy;
 const list=el('ev-model-results');list.replaceChildren();
 if(!filtered.length){list.append(catalogNode('p','muted',catalogBusy?'Fetching available models…':catalogError?'Use Refresh to try again, or close and enter a model ID manually.':all.length?'No matching models. Change the search or category.':'No models returned. Enter a model ID manually.'));return;}
 for(const m of filtered.slice(start,start+modelPageSize)){
  const row=catalogNode('div','model-picker-row'),main=catalogNode('div','model-picker-main'),head=catalogNode('div','model-picker-name');head.append(catalogNode('strong','',m.name||m.id));
  if(p?.remote){const tag=catalogNode('span','model-price-tag',priceLabel(m));tag.dataset.price=m.pricing;head.append(tag);if(['only','supported'].includes(m.batch))head.append(catalogNode('span','model-price-tag',m.batch==='only'?'Batch only':'Batch available'));}
  main.append(head);if(m.name!==m.id)main.append(catalogNode('div','model-picker-id',m.id));const detail=priceDetails(m);if(detail)main.append(catalogNode('div','model-picker-cost',detail));if(m.selectable===false)main.append(catalogNode('div','muted',m.batch==='only'?'Batch execution is not supported by this evaluator.':'Not a chat completions model.'));
  const b=catalogNode('button','ghost-button',m.selectable===false?'Unavailable':m.id===el('p1-run-model').value?'Selected':'Select');b.type='button';b.disabled=m.selectable===false||catalogBusy;b.setAttribute('aria-label',`Select ${m.id}`);b.onclick=()=>{el('p1-run-model').value=m.id;el('p1-remote-consent').checked=false;el('p1-run-status').textContent='';modelDialog.close();providerControls();};row.append(main,b);list.append(row);
 }
}
async function fetchModelCatalog(){const p=currentProvider();if(!p?.ready||catalogBusy)return;if(!confirm(`Load trusted ${p.plugin} plugin and request the model catalog from ${p.title}? No prompt is sent.`)){if(!modelCatalogs.has(p.id))modelDialog.close();return;}const gen=++catalogGeneration;catalogBusy=true;catalogError='';providerControls();renderModelCatalog();try{const r=await workspacePost('/api/evaluations/models',{provider:p.id,confirmed:true,allow_remote:p.remote});if(gen!==catalogGeneration)return;modelCatalogs.set(p.id,r.catalog||r.models.map(id=>({id,name:id,pricing:'unknown',batch:'unknown',selectable:true})));connectionResult(p,true);el('p1-run-status').textContent='';}catch(e){if(gen===catalogGeneration){connectionResult(p,false,e.message);catalogError='Could not load models. '+e.message;el('p1-run-status').textContent='Could not load models. See connection details.';}}finally{if(gen===catalogGeneration){catalogBusy=false;providerControls();if(modelDialog.open)renderModelCatalog();}}}
el('p1-models').addEventListener('click',()=>{const p=currentProvider();if(!p?.ready||catalogBusy)return;modelFilter='all';modelPage=0;catalogError='';el('ev-model-search').value='';el('ev-model-title').textContent=`Choose a model · ${p.title}`;el('ev-model-note').textContent=p.remote?'Browse the provider catalog.':'Choose an available local model.';el('ev-model-disclaimer').textContent=p.remote?'Catalog prices are indicative USD rates, not a quote. Unknown does not mean free. Batch is informational; this evaluator uses standard chat requests only.':'Select downloaded local models only.';modelDialog.showModal();renderModelCatalog();el('ev-model-search').focus();if(!modelCatalogs.has(p.id))fetchModelCatalog();});
el('ev-model-close').onclick=()=>modelDialog.close();el('ev-model-refresh').onclick=()=>{modelPage=0;fetchModelCatalog();};el('ev-model-search').oninput=()=>{modelPage=0;renderModelCatalog();};el('ev-model-prev').onclick=()=>{modelPage--;renderModelCatalog();};el('ev-model-next').onclick=()=>{modelPage++;renderModelCatalog();};
modelDialog.addEventListener('close',()=>el('p1-models').focus());

// A single in-flight request per dashboard tab. Navigation does not cancel it.
// The threaded local HTTP server continues serving other dashboard requests.
let lastEvaluation=null;
function evaluationActivity(kind,data,message){
 const task=el('ev-task'),nav=el('ev-nav-status');task.hidden=false;task.dataset.state=kind;
 el('ev-task-title').textContent=kind==='running'?'Evaluation running':kind==='error'?'Evaluation error':'Evaluation complete';
 el('ev-task-context').textContent=`${data.id} · v${data.version} · ${data.model}`;
 el('ev-task-message').textContent=message;
 el('ev-task-dismiss').hidden=kind==='running';el('ev-task-view').hidden=kind!=='done';
 nav.hidden=false;nav.dataset.state=kind;nav.textContent=kind==='running'?'Running':kind==='error'?'Error':'Done';
}
el('ev-task-dismiss').onclick=()=>{el('ev-task').hidden=true;el('ev-nav-status').hidden=true;};
function selectSavedRun(r){selectValue('ev-prompt',r.prompt_id);updateEvaluation('prompt');selectValue('ev-suite',r.suite);updateEvaluation('suite');selectValue('ev-model',JSON.stringify(r.model??null));updateEvaluation('model');selectValue('ev-dataset',datasetKey(r));updateEvaluation('dataset');selectValue('ev-metric','contains_expected');updateEvaluation('metric');}
el('ev-task-view').onclick=async()=>{if(!lastEvaluation)return;const r=lastEvaluation;state.workspacePrompt=r.prompt_id;goPage('evaluations');try{await loadRuns();if(el('page-evaluations').classList.contains('is-hidden')||!el('p1-run-panel').hidden)return;selectSavedRun(r);el('ev-task').hidden=true;el('ev-nav-status').hidden=true;}catch(e){el('ev-task-message').textContent=`Run saved. Refresh results: ${e.message}`;}};
el('p1-run').addEventListener('click',async()=>{
 const p=currentProvider();if(runBusy||!p?.ready||el('p1-run').disabled)return;const data={provider:p.id,id:el('p1-run-prompt').value,version:Number(el('p1-run-version').value),model:el('p1-run-model').value,expected:el('p1-run-expected').value,confirmed:true};
 if(!data.id||!data.version||!data.model.trim()||!data.expected.trim()){el('p1-run-status').textContent='Select a prompt/version, model and expected text.';return;}
 if(p.remote&&!el('p1-remote-consent').checked)return;
 if(p.id!=='ollama'){const limit=Number(el('p1-max-tokens').value);if(!Number.isInteger(limit)||limit<1||limit>32768){el('p1-run-status').textContent='Enter a token limit from 1 to 32768.';return;}data.max_tokens=limit;data.allow_remote=p.remote;if(['deepseek','openrouter'].includes(p.id)&&el('p1-thinking').value!=='default')data.thinking=el('p1-thinking').value==='on';}
 if(!confirm(`Run trusted ${p.plugin} for ${data.id} v${data.version} using ${data.model} on ${p.title}? ${p.remote?'Prompt content leaves your computer; API charges may apply.':'The prompt is sent to the local service. Use local models only.'}`))return;
 el('p1-remote-consent').checked=false;runBusy=true;lastEvaluation=null;providerControls();el('p1-run-status').textContent='Running evaluation…';
 evaluationActivity('running',data,'Keep working. Results will be saved here when ready.');
 showEvaluationResults();el('ev-new-run').disabled=true;
 try{
   const r=await workspacePost('/api/evaluations/run',data);lastEvaluation=r;
   const message=`Run #${r.id} saved · ${r.metrics.contains_expected===1?'PASS — expected text found':'FAIL — expected text not found'}${r.metrics.total_tokens!=null?' · '+r.metrics.total_tokens+' tokens':''}${r.metrics.cost_usd!=null?' · '+metricValue('cost_usd',r.metrics.cost_usd):''}`;
   connectionResult(p,true);el('p1-run-status').textContent=message;evaluationActivity('done',data,message);
   // Do not change the active page, open dialogs, selected prompt, or filters.
   // Refresh the saved list only when the results screen is already visible.
   if(!el('page-evaluations').classList.contains('is-hidden')&&!el('ev-results-view').hidden){
     await loadRuns({preservePrompt:true}).catch(()=>{});
   }
 }catch(e){connectionResult(p,false,e.message);el('p1-run-status').textContent='Evaluation failed. See connection details.';evaluationActivity('error',data,e.message);}
 finally{runBusy=false;el('ev-new-run').disabled=false;providerControls();}
});
window.addEventListener('beforeunload',event=>{if(runBusy){event.preventDefault();event.returnValue='';}});

el('p1-first-use').append(dismissibleHelp('first-workflow','Start with New prompt. Open a saved card to edit it or run an evaluation. Compare versions in Evaluations, then use Release gates to check a candidate against a labelled baseline. Integrations are optional.'));
