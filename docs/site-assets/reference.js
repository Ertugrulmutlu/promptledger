'use strict';
const search=document.querySelector('#ref-search');
const entries=[...document.querySelectorAll('.ref-entry')];
const sections=[...document.querySelectorAll('.ref-section')];
const groups=[...document.querySelectorAll('.side-group')];
const links=[...document.querySelectorAll('[data-ref-link]')];
const haystack=new Map(entries.map(el=>[el.id,el.textContent.toLowerCase()]));
function filter(){const words=search.value.toLowerCase().trim().split(/\s+/).filter(Boolean);let count=0;entries.forEach(el=>{const show=words.every(word=>haystack.get(el.id).includes(word));el.hidden=!show;if(show)count++;});sections.forEach(el=>el.hidden=![...el.querySelectorAll('.ref-entry')].some(entry=>!entry.hidden));links.forEach(el=>el.hidden=document.getElementById(el.dataset.refLink).hidden);groups.forEach(el=>el.hidden=![...el.querySelectorAll('[data-ref-link]')].some(link=>!link.hidden));document.querySelector('#search-count').textContent=words.length?`${count} matching entries`:`${count} reference entries`;document.querySelector('#no-results').hidden=count!==0;}
search.addEventListener('input',filter);filter();
function active(){const id=decodeURIComponent(location.hash.slice(1));links.forEach(link=>link.classList.toggle('active',link.dataset.refLink===id));const target=document.getElementById(id);if(target?.hidden){search.value='';filter();target.scrollIntoView();}}
window.addEventListener('hashchange',active);active();
async function copyText(value){if(navigator.clipboard&&window.isSecureContext){await navigator.clipboard.writeText(value);return;}const ta=document.createElement('textarea');ta.value=value;ta.style.position='fixed';ta.style.opacity='0';document.body.append(ta);ta.select();const ok=document.execCommand('copy');ta.remove();if(!ok)throw new Error('Clipboard unavailable');}
document.querySelectorAll('[data-copy-target]').forEach(button=>button.addEventListener('click',async()=>{try{await copyText(document.getElementById(button.dataset.copyTarget).textContent);button.textContent='Copied!';document.querySelector('#copy-status').textContent='Copied to clipboard.';}catch{button.textContent='Select text';document.querySelector('#copy-status').textContent='Clipboard unavailable; copy manually.';}setTimeout(()=>button.textContent='Copy',1500);}));
