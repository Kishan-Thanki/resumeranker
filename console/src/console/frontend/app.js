"use strict";
// No sample report, browser storage, analytics, or external JS packages.
let report = null;
let busy = false;
const $ = id => document.getElementById(id);
const esc = value => String(value ?? "").replace(/[&<>"']/g, c => ({'&':'&amp;','<':'&lt;','>':'&gt;','"':'&quot;',"'":'&#39;'}[c]));
const labels = {strong:'Strong',partial:'Partial',weak:'Weak',none:'No match'};
const number = value => Number.isFinite(value) ? value : 0;
const allReqs = () => (report?.sections ?? []).flatMap(s => (s.requirements ?? []).map(r => ({...r, section:s.id,sectionLabel:s.label})));
const isMatched = r => r.match_strength === 'strong' || r.match_strength === 'partial';
function setStatus(message, error=false){$('statusLine').textContent=message;$('statusLine').classList.toggle('error',error)}
function activate(page){
 if((page==='overview'||page==='requirements')&&!report) page='new';
 document.querySelectorAll('.page').forEach(x=>x.classList.toggle('active',x.id==='page-'+page));
 document.querySelectorAll('.nav-button[data-page]').forEach(x=>x.classList.toggle('active',x.dataset.page===page));
 $('crumb').textContent=({overview:'Overview',requirements:'Requirements',new:'New analysis'})[page];
 $('sidebar').classList.remove('show');window.scrollTo({top:0,behavior:'smooth'});
 if(page==='requirements')renderRequirements();
}
function syncNav(){for(const page of ['overview','requirements']){const b=document.querySelector(`[data-page="${page}"]`);b.disabled=!report;b.setAttribute('aria-disabled',String(!report));}}
function syncAnalyze() {
  const ready = $('resumeInput').files.length &&
                $('jdInput').files.length &&
                $('consentCheck').checked &&
                !$('consentCheck').disabled;

  $('analyzeBtn').disabled = busy || !ready;
  $('clearBtn').disabled = busy;
  $('resumeInput').disabled = busy;
  $('jdInput').disabled = busy;

  for (const id of ['resumeDrop', 'jdDrop']) {
    $(id).classList.toggle('processing', busy);
    $(id).setAttribute('aria-disabled', String(busy));
  }
}
function summaryCard(label,value,note,symbol){return `<article class="card stat"><div class="label">${esc(label)}</div><span class="stat-icon">${symbol}</span><div class="value">${esc(value)}</div><div class="note">${esc(note)}</div></article>`}
function renderOverview(){
 if(!report) return;
 const reqs=allReqs();const counts={strong:0,partial:0,weak:0,none:0};reqs.forEach(r=>{if(Object.hasOwn(counts,r.match_strength))counts[r.match_strength]++});
 const matched=reqs.filter(isMatched).length;const total=reqs.length;const pct=total?Math.round(matched*100/total):0;
 const position=key => total ? 100*counts[key]/total : 0;
 const sections=(report.sections||[]).map(s=>{const score=typeof s.score==='number'?Math.min(100,Math.max(0,s.score)):null;const m=(s.requirements||[]).filter(isMatched).length;return `<div class="score-row"><div class="meta"><span>${esc(s.label)}</span><small>${score===null?'Not scored':score+'%'} · ${m}/${(s.requirements||[]).length} covered</small></div><div class="track"><div class="fill ${score!==null&&score<40?'low':''}" style="width:${score??0}%"></div></div></div>`}).join('');
 const gaps=reqs.filter(r=>r.priority==='required' && !isMatched(r));
 const gapMarkup=gaps.length?gaps.slice(0,3).map(r=>`<div class="mini-row"><div><b>${esc(r.requirement)}</b><small>${esc(r.note)}</small></div><span class="tag ${esc(r.match_strength)}">${esc(labels[r.match_strength]||'Unmatched')}</span></div>`).join(''):'<p>No unmatched required requirements.</p>';
 $('overviewContent').innerHTML=`<div class="head"><div><div class="eyebrow">EVALUATION REPORT</div><h1>Candidate overview</h1><p>Evidence-backed assessment of this resume against the job description.</p></div><button class="btn" id="exploreButton">Explore requirements ↗</button></div><div class="stat-grid">${summaryCard('Overall score',report.overall_score==null?'—':report.overall_score+' / 100','Analysis service score','◈')}${summaryCard('Requirements covered',matched+' / '+total,'Strong or partial matches','✓')}${summaryCard('Strong evidence',counts.strong,'Direct supporting evidence','✦')}${summaryCard('Unmatched',counts.none+counts.weak,'Weak or absent evidence','!')}</div><div class="section-grid"><article class="card panel"><div class="panel-head"><div><h2 class="section-title">Requirement coverage</h2><p class="section-subtitle">Match strength across ${total} requirements</p></div></div><div class="coverage-wrap"><div class="donut" role="img" aria-label="${counts.strong} strong, ${counts.partial} partial, ${counts.weak} weak, ${counts.none} no match" style="background:conic-gradient(#6758da 0 ${position('strong')}%,#e7b967 ${position('strong')}% ${position('strong')+position('partial')}%,#72a6ee ${position('strong')+position('partial')}% ${position('strong')+position('partial')+position('weak')}%,#d98177 ${position('strong')+position('partial')+position('weak')}% 100%)"><div class="donut-hole"><b>${pct}%</b><small>covered</small></div></div><div class="coverage-list">${[['strong','Strong evidence'],['partial','Partial evidence'],['weak','Weak evidence'],['none','No match']].map(([key,name])=>`<div class="coverage-row"><span>${esc(name)}</span><b>${counts[key]}</b></div>`).join('')}</div></div></article><article class="card panel"><div class="panel-head"><div><h2 class="section-title">Section performance</h2><p class="section-subtitle">Scores provided by the analysis service</p></div></div><div class="score-list">${sections||'<p>No sections returned.</p>'}</div></article></div><div class="summary"><article class="card panel"><h2 class="section-title">Executive summary</h2><p>${esc(report.summary)}</p></article><article class="card panel"><h2 class="section-title">Priority gaps</h2>${gapMarkup}</article></div><p class="footnote">Informational analysis, not a hiring decision. Results are not saved in the browser.</p>`;
 $('exploreButton').addEventListener('click',()=>activate('requirements'));
 const selector=$('sectionFilter');selector.innerHTML='<option value="all">All sections</option>'+(report.sections||[]).map(s=>`<option value="${esc(s.id)}">${esc(s.label)}</option>`).join('');
}
function renderRequirements(){
 if(!report)return;
 const q=$('reqSearch').value.trim().toLowerCase(),strength=$('strengthFilter').value,section=$('sectionFilter').value;
 const reqs=allReqs();const matching=reqs.filter(r=>(strength==='all'||r.match_strength===strength)&&(section==='all'||r.section===section)&&[r.requirement,r.note,r.sectionLabel].join(' ').toLowerCase().includes(q));
 const host=$('reqList');host.replaceChildren();if(!matching.length){host.innerHTML='<div class="empty">No requirements match these filters.</div>';return}
 const quotes=(items,empty)=>items?.length?items.map(e=>`<div class="quote"><span>${esc(e.location||e.document_id||'Evidence')}</span>${esc(e.text)}</div>`).join(''):`<div class="quote">${esc(empty)}</div>`;
 matching.forEach(r=>{const a=document.createElement('article');a.className='requirement';a.innerHTML=`<button class="requirement-toggle" aria-expanded="false"><span class="num">${String(reqs.findIndex(x=>x.id===r.id && x.section===r.section)+1).padStart(2,'0')}</span><span class="req-body"><b>${esc(r.requirement)}</b><small>${esc(r.sectionLabel)} · ${esc(r.priority)} · ${(r.resume_evidence||[]).length} resume evidence references</small></span><span class="tag ${esc(r.match_strength)}">${esc(labels[r.match_strength]||r.match_strength)}</span><span class="chev">›</span></button><div class="req-detail"><p>${esc(r.note)}</p><div class="evidence-grid"><div class="evidence-col"><h3>Job description evidence</h3>${quotes(r.jd_evidence,'No JD evidence available.')}</div><div class="evidence-col"><h3>Resume evidence</h3>${quotes(r.resume_evidence,'No verified supporting resume evidence.')}</div></div></div>`;
 a.querySelector('button').addEventListener('click',()=>{const open=a.classList.toggle('open');a.querySelector('button').setAttribute('aria-expanded',String(open))});host.append(a);
 });
}
function clear(){if(busy)return;report=null;syncNav();for(const key of ['resume','jd']){$(key+'Input').value='';$(key+'Name').textContent='PDF document'}$('consentCheck').checked=false;syncAnalyze();setStatus('');$('overviewContent').replaceChildren();$('reqList').replaceChildren();activate('new')}
async function analyze(){
 if(busy || $('analyzeBtn').disabled)return;
 const data=new FormData();data.append('resume',$('resumeInput').files[0]);data.append('job_description',$('jdInput').files[0]);data.append('terms_version','2026-09-02-v3');
 busy=true;syncAnalyze();setStatus('Analyzing documents. This may take some time…');
 try{
  // Endpoint implemented by the upcoming Console HTTP gateway. No local data persistence.
  const response=await fetch('/api/analyze',{method:'POST',body:data,headers:{'X-ResumeRanker-Consent':'accepted'},cache:'no-store'});
  const payload=await response.json().catch(()=>({}));
  if(!response.ok || payload.error)throw new Error(payload?.error?.message || payload?.detail || `Analysis failed (HTTP ${response.status}).`);
  const result=payload.result||payload;
  if(!Array.isArray(result.sections) || typeof result.summary!=='string')throw new Error('Server returned an invalid report.');
  report=result;renderOverview();syncNav();setStatus('Analysis complete.');activate('overview');
 }catch(error){setStatus(error.message||'Unable to complete analysis.',true)}finally{busy=false;syncAnalyze()}
}
for(const b of document.querySelectorAll('.nav-button[data-page]'))b.addEventListener('click',()=>activate(b.dataset.page));
for(const id of ['reqSearch','strengthFilter','sectionFilter'])$(id).addEventListener(id==='reqSearch'?'input':'change',renderRequirements);
$('mobileMenu').addEventListener('click',()=>$('sidebar').classList.toggle('show'));

// Load the authoritative privacy notice before allowing analysis.
$('consentCheck').checked = false;
$('consentCheck').disabled = true;
syncAnalyze();

fetch('/api/terms', {cache:'no-store'})
  .then(response => {
    if (!response.ok) throw new Error('Unable to load privacy notice.');
    return response.json();
  })
  .then(terms => {
    if (terms.version !== '2026-09-02-v3' ||
        typeof terms.html !== 'string' ||
        !terms.html.trim()) {
      throw new Error('Invalid privacy notice.');
    }

    $('termsBody').innerHTML = terms.html;
    $('consentCheck').disabled = false;
    syncAnalyze();
  })
  .catch(() => {
    $('termsBody').textContent =
      'Unable to load the privacy notice. Please refresh the page.';
    setStatus('Privacy notice unavailable. Analysis is disabled.', true);
  });

const dialog=$('termsDialog');for(const id of ['termsButton','topHelp','viewTermsInline'])$(id).addEventListener('click',()=>dialog.showModal());
$('consentCheck').addEventListener('change',syncAnalyze);$('analyzeBtn').addEventListener('click',analyze);$('clearBtn').addEventListener('click',clear);
for(const type of ['resume','jd']){
 const input=$(type+'Input'),area=$(type+'Drop');input.addEventListener('change',()=>{$(type+'Name').textContent=input.files[0]?.name||'PDF document';syncAnalyze()});
 for(const evt of ['dragenter','dragover'])area.addEventListener(evt,e=>{e.preventDefault();area.classList.add('drag')});
 for(const evt of ['dragleave','drop'])area.addEventListener(evt,e=>{e.preventDefault();area.classList.remove('drag')});
 area.addEventListener('drop',e=>{if(busy){e.preventDefault();return;}const file=e.dataTransfer.files[0];if(!file)return;if(!file.name.toLowerCase().endsWith('.pdf')){$(type+'Name').textContent='Please select a PDF';return}const dt=new DataTransfer();dt.items.add(file);input.files=dt.files;input.dispatchEvent(new Event('change'))});
}
syncNav();syncAnalyze();activate('new');
