// One Infinite Bus Simulation - 프론트엔드
'use strict';

const FIELDS = ['Ra','Ll','Lad','Laq','R1d','L1d','Rfd','Lfd','L1q','R1q','L2q','R2q',
  'H','KD','Rt1','Xt1','Rt2','Xt2','Pg','Qg','Et','Beta_deg','sec',
  'FaultStart','FaultPeriod','a','Tm_factor','Efd_factor'];
const BOOLS = ['fault_on'];

function setForm(v){
  FIELDS.forEach(k=>{const el=document.getElementById(k); if(el&&v[k]!==undefined) el.value=v[k];});
  BOOLS.forEach(k=>{const el=document.getElementById(k); if(el&&v[k]!==undefined) el.checked=!!v[k];});
}
function readForm(){
  const o={};
  FIELDS.forEach(k=>{o[k]=parseFloat(document.getElementById(k).value);});
  BOOLS.forEach(k=>{o[k]=document.getElementById(k).checked;});
  return o;
}

const TITLES={Delta:'Delta (deg)',W:'W (pu)',Te:'Te (pu)',Et:'Et (pu)',P:'P (pu)',Q:'Q (pu)'};
const COLORS={Delta:'#3ea6ff',W:'#2ecc71',Te:'#ffb020',Et:'#ff7ab6',P:'#9b8cff',Q:'#46d6d6'};
const charts={};
function makeChart(id,key){
  return new Chart(document.getElementById(id).getContext('2d'),{
    type:'line',
    data:{datasets:[{label:TITLES[key],data:[],borderColor:COLORS[key],borderWidth:1.6,pointRadius:0}]},
    options:{animation:false,responsive:true,maintainAspectRatio:false,parsing:false,normalized:true,
      scales:{x:{type:'linear',title:{display:true,text:'time (sec)',color:'#9fb0c0'},
        ticks:{color:'#7f93a8'},grid:{color:'#1c2735'}},
        y:{ticks:{color:'#7f93a8'},grid:{color:'#1c2735'}}},
      plugins:{legend:{labels:{color:'#cfe0f0',boxWidth:12}}}}});
}
function initCharts(){['Delta','W','Te','Et','P','Q'].forEach(k=>charts[k]=makeChart('c_'+k,k));}
function updateCharts(s){
  const t=s.t;
  ['Delta','W','Te','Et','P','Q'].forEach(k=>{
    charts[k].data.datasets[0].data=t.map((tv,i)=>({x:tv,y:s[k][i]}));
    charts[k].update('none');
  });
}

function isStable(s,diverged){
  const d=s.Delta; if(diverged) return false;
  if(!d.every(Number.isFinite)) return false;
  const mx=Math.max(...d);
  const half=Math.floor(d.length/2);
  const ptp=arr=>Math.max(...arr)-Math.min(...arr);
  return mx<360 && Math.abs(d[d.length-1])<200 && ptp(d.slice(half))<=ptp(d.slice(0,half))+5;
}

async function run(){
  const btn=document.getElementById('run'), badge=document.getElementById('badge');
  btn.disabled=true; badge.className='badge run'; badge.textContent='계산 중...';
  try{
    const r=await fetch('/api/simulate',{method:'POST',headers:{'Content-Type':'application/json'},
      body:JSON.stringify(readForm())});
    const j=await r.json();
    if(!j.ok) throw new Error(j.error||'오류');
    updateCharts(j.series);
    const stable=isStable(j.series,j.diag.diverged);
    badge.className='badge '+(stable?'stable':'unstable');
    badge.textContent=stable?'✓ 안정 (Stable)':'✗ 불안정 (Unstable)';
    const d=j.diag, e=j.events;
    document.getElementById('diag').textContent=
      `[초기치 검증]\n`+
      `내부각 δ_int=${d.Delta_int1_deg.toFixed(2)}°, 로터각 δ₀=${d.Delta0_deg.toFixed(3)}°\n`+
      `P=${d.P_cal.toFixed(4)}, Q=${d.Q_cal.toFixed(4)}, Et=${d.Et_cal.toFixed(4)}\n`+
      `Ifd=${d.Ifd.toFixed(4)}, Te₀=${d.Te0.toFixed(4)}\n`+
      (e.fault_start!=null ?
        `[고장] ${e.fault_start.toFixed(2)}s 발생 → `+
        (e.fault_clear!=null?`${e.fault_clear.toFixed(2)}s 제거`:'미제거')+`\n`:'') +
      (d.diverged?`[발산] 적분 발산 감지 → 조기 종료\n`:'') +
      `샘플 ${j.samples}점, Ts=${j.Ts.toExponential(3)}s`;
  }catch(err){
    badge.className='badge unstable'; badge.textContent='오류';
    document.getElementById('diag').textContent='오류: '+err.message;
  }finally{ btn.disabled=false; }
}

window.addEventListener('DOMContentLoaded',()=>{
  initCharts(); setForm(DEFAULTS);
  document.getElementById('run').addEventListener('click',run);
  run();
});
