// 동기발전기 과도안정도 시뮬레이션 - 프론트엔드
'use strict';

const FIELDS = ['Ra','Ll','Lad','Laq','Rfd','Lfd','H','KD','Pg','Qg','Et',
  'Beta_deg','Rt1','Xt1','a','fault_start','fault_cycles','tm_step_pct',
  'efd_step_pct','KA','TA','sec'];
const BOOLS = ['fault_on','exciter_on'];

// 시나리오 프리셋 (DEFAULTS 위에 덮어쓰는 값)
const PRESETS = {
  base:     {fault_on:false, sec:10},
  fault:    {fault_on:true, fault_cycles:35, a:2, H:5, KD:5, tm_step_pct:0, efd_step_pct:0, sec:10},
  tm:       {fault_on:true, fault_cycles:1, fault_start:4, tm_step_pct:30, a:2, sec:30},
  efd:      {fault_on:true, fault_cycles:1, fault_start:4, efd_step_pct:30, a:2, sec:30},
  lowH:     {fault_on:true, fault_cycles:35, H:0.5, KD:5, a:2, sec:12},
  lowKD:    {fault_on:true, fault_cycles:60, KD:0.5, H:5, a:3, sec:15},
  critical: {fault_on:true, fault_cycles:300, a:2, H:5, KD:5, sec:15},
  unstable: {fault_on:true, fault_cycles:150, a:5, H:3, KD:2, sec:15},
  avr:      {fault_on:true, fault_cycles:35, exciter_on:true, KA:50, TA:0.05, a:2, sec:12},
};

function setForm(vals){
  FIELDS.forEach(k=>{ if(document.getElementById(k) && vals[k]!==undefined)
    document.getElementById(k).value = vals[k]; });
  BOOLS.forEach(k=>{ if(document.getElementById(k) && vals[k]!==undefined)
    document.getElementById(k).checked = !!vals[k]; });
}
function readForm(){
  const o = {};
  FIELDS.forEach(k=>{ o[k] = parseFloat(document.getElementById(k).value); });
  BOOLS.forEach(k=>{ o[k] = document.getElementById(k).checked; });
  return o;
}
function applyPreset(name){
  const v = Object.assign({}, DEFAULTS, PRESETS[name] || {});
  setForm(v);
}

// ---------- Chart.js 설정 ----------
const COLORS = {delta:'#1f6fd0', omega:'#0f8a4d', Te:'#c07000',
  Et:'#c53b78', P:'#6144c4', Q:'#0b8b93'};
const TITLES = {delta:'δ  로터각 (deg)', omega:'ω  각속도 (p.u.)',
  Te:'Te  전기토크 (p.u.)', Et:'Et  단자전압 (p.u.)',
  P:'P  유효전력 (p.u.)', Q:'Q  무효전력 (p.u.)'};
const charts = {};

function makeChart(canvasId, key){
  const ctx = document.getElementById(canvasId).getContext('2d');
  return new Chart(ctx, {
    type:'line',
    data:{datasets:[{label:TITLES[key], data:[], borderColor:COLORS[key],
      borderWidth:1.6, pointRadius:0, tension:0.1}]},
    options:{
      animation:false, responsive:true, maintainAspectRatio:false,
      parsing:false, normalized:true,
      scales:{
        x:{type:'linear', title:{display:true,text:'time (s)',color:'#5c6b7a'},
           ticks:{color:'#5c6b7a'}, grid:{color:'#e6ecf3'}},
        y:{ticks:{color:'#5c6b7a'}, grid:{color:'#e6ecf3'}}
      },
      plugins:{legend:{labels:{color:'#17222e',boxWidth:12}}}
    }
  });
}

function initCharts(){
  charts.delta = makeChart('c_delta','delta');
  charts.omega = makeChart('c_omega','omega');
  charts.Te = makeChart('c_Te','Te');
  charts.Et = makeChart('c_Et','Et');
  charts.P = makeChart('c_P','P');
  charts.Q = makeChart('c_Q','Q');
}

function updateCharts(s){
  const t = s.t;
  const mk = key => t.map((tv,i)=>({x:tv, y:s[key][i]}));
  for(const key of ['delta','omega','Te','Et','P','Q']){
    charts[key].data.datasets[0].data = mk(key);
    charts[key].update('none');
  }
}

// ---------- 블록도 강조 ----------
function highlightDiagram(faultOn, excOn){
  document.querySelectorAll('.blk').forEach(b=>b.classList.add('active'));
  const fm = document.getElementById('fault-mark');
  if(fm) fm.classList.toggle('on', !!faultOn);
  const ex = document.getElementById('blk-exc');
  if(ex) ex.classList.toggle('active', !!excOn);
}

// ---------- 실행 ----------
async function run(){
  const btn = document.getElementById('run');
  const badge = document.getElementById('status-badge');
  btn.disabled = true; badge.className='badge run'; badge.textContent='계산 중...';
  const params = readForm();
  highlightDiagram(params.fault_on, params.exciter_on);
  try{
    const r = await fetch('/api/simulate', {method:'POST',
      headers:{'Content-Type':'application/json'}, body:JSON.stringify(params)});
    const j = await r.json();
    if(!j.ok){ throw new Error(j.error || '시뮬레이션 오류'); }
    updateCharts(j.series);
    const d = j.diag;
    badge.className = 'badge ' + (d.stable ? 'stable':'unstable');
    badge.textContent = d.stable ? '✓ 안정 (Stable)' : '✗ 불안정 (Unstable)';
    document.getElementById('diag').textContent =
      `[초기치 검증]\n`+
      `로터각 δ₀ = ${d.delta0_deg.toFixed(3)}°  (내부각 ${d.Delta_int_deg.toFixed(2)}°)\n`+
      `P = ${d.P_cal.toFixed(4)},  Q = ${d.Q_cal.toFixed(4)},  Et = ${d.Et_cal.toFixed(4)}\n`+
      `Ifd = ${d.Ifd.toFixed(4)},  Te₀ = ${d.Te0.toFixed(4)}\n`+
      (j.events.fault_start!=null ?
        `[고장] ${j.events.fault_start.toFixed(2)}s 발생 → ` +
        (j.events.fault_clear!=null ? `${j.events.fault_clear.toFixed(2)}s 제거` : '시뮬레이션 종료까지 미제거') + `\n` : '') +
      (d.diverged ? `[발산] 적분 발산 감지 → 조기 종료\n` : '') +
      `샘플 ${j.samples}점, 스텝 Ts=${j.Ts.toExponential(3)}s`;
  }catch(e){
    badge.className='badge unstable'; badge.textContent='오류';
    document.getElementById('diag').textContent = '오류: '+e.message;
  }finally{ btn.disabled=false; }
}

// ---------- 초기화 ----------
window.addEventListener('DOMContentLoaded', ()=>{
  initCharts();
  applyPreset('fault');
  document.getElementById('preset').addEventListener('change', e=>{
    applyPreset(e.target.value);
  });
  document.getElementById('run').addEventListener('click', run);
  run(); // 첫 실행
});
