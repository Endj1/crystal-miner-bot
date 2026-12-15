<!DOCTYPE html>
<html lang="ru">
<head>
<meta charset="UTF-8">
<meta name="viewport" content="width=device-width, initial-scale=1, viewport-fit=cover">
<title>Хранитель Кристаллов</title>
<script src="https://telegram.org/js/telegram-web-app.js"></script>
<script src="https://www.gstatic.com/firebasejs/10.14.1/firebase-app-compat.js"></script>
<script src="https://www.gstatic.com/firebasejs/10.14.1/firebase-database-compat.js"></script>
<meta name="claude:search" content="Фэнтези idle-кликер про добычу волшебных кристаллов: тапаешь по кристаллу, копишь ману, покупаешь улучшения и магических помощников для пассивного дохода, ловишь случайные бонусные сундуки. Три последовательные шахты-локации (кристальные пещеры, ледяные гроты, огненные недра), каждая со своим набором улучшений; шахта истощается по мере добычи, что открывает следующую. Похож на Cookie Clicker в тематике магии и шахт. Есть рейтинг топ-10 игроков и реферальная система с бонусом за приглашённых друзей. Тёмный магический фон со свечением, прогресс сохраняется между сессиями, включая офлайн-доход.">
<style>
  :root{
    --bg:#0f0b1e; --bg2:#1a1333; --text:#f2eaff; --sub:#b8a9dd;
    --accent:#9b6bff; --accent2:#5ad1ff; --gold:#ffd166;
    --panel:#1e1640; --panel-border:#3a2a66; --danger:#ff5d7a;
    color-scheme: dark;
    box-sizing:border-box;
    padding-top: env(safe-area-inset-top, 0px);
    padding-bottom: env(safe-area-inset-bottom, 0px);
  }
  html{ scroll-padding-top: env(safe-area-inset-top, 0px); height:100%; }
  *{ box-sizing:inherit; }
  body{
    margin:0; height:100%; background:radial-gradient(circle at 50% 0%, var(--bg2), var(--bg) 70%);
    color:var(--text); font-family:-apple-system,BlinkMacSystemFont,"Segoe UI",Roboto,sans-serif;
    overflow-x:hidden; display:flex; flex-direction:column; min-height:100%;
  }
  body::before{ content:""; position:fixed; inset:0 0 auto; height:env(safe-area-inset-top,0px); z-index:10; background:var(--bg); }
  header{
    position:sticky; top:env(safe-area-inset-top,0px); z-index:5;
    padding:14px 16px 10px; text-align:center;
    background:linear-gradient(180deg, var(--bg) 70%, transparent);
  }
  h1{ margin:0; font-size:1.3rem; letter-spacing:.5px; color:var(--gold); text-shadow:0 0 12px rgba(255,209,102,.5); }
  .resource-bar{ display:flex; justify-content:center; gap:18px; margin-top:8px; font-size:.95rem; flex-wrap:wrap; }
  .resource-bar b{ color:var(--accent2); }
  main{ flex:1; display:flex; flex-direction:column; align-items:center; padding:10px 16px 20px; max-width:480px; margin:0 auto; width:100%; }

  .crystal-zone{ position:relative; width:220px; height:220px; margin:10px auto 6px; display:flex; align-items:center; justify-content:center; }
  #crystal{
    width:160px; height:160px; cursor:pointer; user-select:none; -webkit-user-select:none;
    filter:drop-shadow(0 0 25px rgba(155,107,255,.65));
    transition: transform .08s ease;
    touch-action: manipulation;
  }
  #crystal:active{ transform:scale(.92); }
  .float-text{
    position:absolute; pointer-events:none; font-weight:700; color:var(--gold);
    text-shadow:0 0 6px rgba(0,0,0,.6);
    animation: floatUp 0.9s ease-out forwards;
  }
  @keyframes floatUp{
    0%{ opacity:1; transform:translateY(0) scale(1); }
    100%{ opacity:0; transform:translateY(-70px) scale(1.3); }
  }
  .crit{ color:var(--danger) !important; font-size:1.3em; }

  .stats-row{ text-align:center; color:var(--sub); font-size:.85rem; margin-bottom:10px; }

  .mine-selector{ display:flex; gap:8px; width:100%; overflow-x:auto; padding-bottom:4px; }
  .mine-pill{
    flex:1; min-width:100px; border-radius:12px; border:1px solid var(--panel-border); background:var(--panel);
    padding:8px 10px; text-align:center; cursor:pointer; font-size:.78rem; color:var(--sub);
  }
  .mine-pill.active{ border-color:var(--mine-color, var(--gold)); color:var(--text); }
  .mine-pill.locked{ opacity:.45; cursor:default; }
  .mine-pill .mine-name{ font-weight:700; display:block; margin-bottom:4px; }
  .deplete-bar{ height:5px; border-radius:3px; background:#120c28; overflow:hidden; margin-top:2px; }
  .deplete-bar i{ display:block; height:100%; background:var(--mine-color, var(--gold)); }
  .mine-shop-header{ width:100%; font-size:.85rem; color:var(--sub); margin:2px 0 4px; display:flex; justify-content:space-between; }
  .mine-shop-header b{ color:var(--text); }

  .tabs{ display:flex; gap:8px; margin:6px 0 10px; width:100%; }
  .tab-btn{
    flex:1; padding:8px; border-radius:10px; border:1px solid var(--panel-border);
    background:var(--panel); color:var(--sub); font-size:.85rem; cursor:pointer;
  }
  .tab-btn.active{ background:var(--accent); color:#fff; border-color:var(--accent); }

  .shop{ width:100%; display:flex; flex-direction:column; gap:10px; }
  .item{
    display:flex; align-items:center; justify-content:space-between; gap:10px;
    background:var(--panel); border:1px solid var(--panel-border); border-radius:14px; padding:12px 14px;
  }
  .item.disabled{ opacity:.5; }
  .item-info{ flex:1; min-width:0; }
  .item-name{ font-weight:600; font-size:.95rem; }
  .item-desc{ font-size:.78rem; color:var(--sub); margin-top:2px; }
  .item-count{ font-size:.75rem; color:var(--accent2); margin-top:2px; }
  .buy-btn{
    flex-shrink:0; border:none; border-radius:10px; padding:9px 12px; font-weight:700; font-size:.85rem;
    background:linear-gradient(135deg, var(--accent), #6a3ff0); color:#fff; cursor:pointer; min-width:84px;
  }
  .buy-btn:disabled{ background:#3a2f5c; color:#7b6fa0; }

  .event-banner{
    width:100%; padding:12px 14px; border-radius:14px; margin-bottom:10px; cursor:pointer;
    background:linear-gradient(135deg, #3a2066, #5a2a8a); border:1px solid var(--gold);
    display:flex; align-items:center; gap:10px; animation:pulse 1.4s infinite;
  }
  @keyframes pulse{ 0%,100%{ box-shadow:0 0 0px var(--gold);} 50%{ box-shadow:0 0 16px var(--gold);} }
  .event-banner .emoji{ font-size:1.6rem; }
  .event-banner .txt{ font-size:.85rem; }
  .event-banner .txt b{ color:var(--gold); }

  .toast{
    position:fixed; left:50%; bottom:calc(16px + env(safe-area-inset-bottom,0px)); transform:translateX(-50%);
    background:var(--panel); border:1px solid var(--gold); color:var(--gold);
    padding:10px 16px; border-radius:12px; font-size:.85rem; z-index:20; opacity:0; transition:opacity .3s;
  }
  .toast.show{ opacity:1; }

  .achievements{ width:100%; display:flex; flex-direction:column; gap:8px; }
  .ach{ background:var(--panel); border:1px solid var(--panel-border); border-radius:12px; padding:10px 12px; font-size:.85rem; display:flex; justify-content:space-between; }
  .ach.done{ border-color:var(--gold); color:var(--gold); }

  .lb-list{ width:100%; display:flex; flex-direction:column; gap:8px; }
  .lb-row{ display:flex; align-items:center; gap:10px; background:var(--panel); border:1px solid var(--panel-border); border-radius:12px; padding:9px 14px; font-size:.88rem; }
  .lb-row.me{ border-color:var(--gold); }
  .lb-rank{ width:22px; font-weight:700; color:var(--accent2); }
  .lb-name{ flex:1; min-width:0; overflow:hidden; text-overflow:ellipsis; white-space:nowrap; }
  .lb-mana{ color:var(--gold); font-weight:700; }
  .lb-empty{ color:var(--sub); font-size:.85rem; text-align:center; padding:20px 0; }

  .ref-box{ width:100%; display:flex; flex-direction:column; gap:12px; }
  .ref-card{ background:var(--panel); border:1px solid var(--panel-border); border-radius:14px; padding:14px; }
  .ref-card p{ margin:0 0 10px; font-size:.85rem; color:var(--sub); line-height:1.4; }
  .ref-link-row{ display:flex; gap:8px; }
  .ref-link-row input{
    flex:1; min-width:0; background:#120c28; border:1px solid var(--panel-border); border-radius:10px;
    color:var(--text); padding:9px 10px; font-size:.78rem;
  }
  .ref-btn{
    border:none; border-radius:10px; padding:9px 14px; font-weight:700; font-size:.82rem;
    background:linear-gradient(135deg, var(--accent), #6a3ff0); color:#fff; cursor:pointer; white-space:nowrap;
  }
  .ref-share{ width:100%; margin-top:10px; }
  .ref-stat{ display:flex; justify-content:space-between; font-size:.85rem; color:var(--sub); margin-top:10px; }
  .ref-stat b{ color:var(--gold); }

  .splash{
    position:fixed; inset:0; z-index:50; display:flex; flex-direction:column; align-items:center; justify-content:center;
    gap:18px; background:radial-gradient(circle at 50% 30%, var(--bg2), var(--bg) 75%); padding:24px; text-align:center;
    transition:opacity .4s ease;
  }
  .splash.hidden{ opacity:0; pointer-events:none; }
  .splash svg{ width:140px; height:140px; filter:drop-shadow(0 0 25px rgba(155,107,255,.65)); }
  .splash h2{ margin:0; font-size:1.6rem; color:var(--gold); text-shadow:0 0 14px rgba(255,209,102,.4); }
  .splash p{ margin:0; max-width:300px; color:var(--sub); font-size:.9rem; line-height:1.4; }
  .start-btn{
    margin-top:8px; border:none; border-radius:14px; padding:14px 36px; font-size:1.05rem; font-weight:700;
    background:linear-gradient(135deg, var(--gold), #ff9f4d); color:#1a1333; cursor:pointer;
    box-shadow:0 0 20px rgba(255,209,102,.4);
  }
</style>
</head>
<body>

<div class="splash" id="splashScreen">
  <svg viewBox="0 0 200 200" xmlns="http://www.w3.org/2000/svg" aria-hidden="true">
    <defs>
      <linearGradient id="gSplash" x1="0" y1="0" x2="1" y2="1">
        <stop offset="0%" stop-color="#c9a6ff"/>
        <stop offset="60%" stop-color="#9b6bff"/>
        <stop offset="100%" stop-color="#5a2a8a"/>
      </linearGradient>
    </defs>
    <polygon points="100,10 160,70 140,180 60,180 40,70" fill="url(#gSplash)" stroke="#e5d4ff" stroke-width="2"/>
    <polygon points="100,10 160,70 100,100" fill="#ffffff" opacity="0.25"/>
    <polygon points="40,70 100,100 60,180" fill="#000000" opacity="0.15"/>
  </svg>
  <h2>Хранитель Кристаллов</h2>
  <p>Добывай ману, качай магических помощников и собирай редкие бонусы</p>
  <button class="start-btn" id="startGameBtn">Начать игру</button>
</div>

<header>
  <h1>💎 Хранитель Кристаллов</h1>
  <div class="resource-bar">
    <div>Мана: <b id="manaDisplay">0</b></div>
    <div>В сек: <b id="rateDisplay">0</b></div>
  </div>
</header>

<main>
  <div class="mine-selector" id="mineSelector"></div>

  <div class="crystal-zone" id="crystalZone">
    <svg id="crystal" viewBox="0 0 200 200" xmlns="http://www.w3.org/2000/svg">
      <defs>
        <linearGradient id="g1" x1="0" y1="0" x2="1" y2="1">
          <stop offset="0%" stop-color="#c9a6ff"/>
          <stop offset="60%" stop-color="#9b6bff"/>
          <stop offset="100%" stop-color="#5a2a8a"/>
        </linearGradient>
      </defs>
      <polygon points="100,10 160,70 140,180 60,180 40,70" fill="url(#g1)" stroke="#e5d4ff" stroke-width="2"/>
      <polygon points="100,10 160,70 100,100" fill="#ffffff" opacity="0.25"/>
      <polygon points="40,70 100,100 60,180" fill="#000000" opacity="0.15"/>
      <polygon id="crystalTint" points="100,10 160,70 140,180 60,180 40,70" fill="#9b6bff" opacity="0.55" style="mix-blend-mode:hue;"/>
    </svg>
  </div>
  <div class="stats-row" id="clickPowerDisplay">Сила клика: 1</div>
  <div class="stats-row" id="mineStatus"></div>

  <div id="eventBannerSlot"></div>

  <div class="tabs">
    <button class="tab-btn active" data-tab="shop">Лавка</button>
    <button class="tab-btn" data-tab="ach">Ачивки</button>
    <button class="tab-btn" data-tab="lb">Топ-10</button>
    <button class="tab-btn" data-tab="ref">Друзья</button>
  </div>

  <div class="shop" id="shopTab"></div>
  <div class="achievements" id="achTab" style="display:none;"></div>
  <div class="lb-list" id="lbTab" style="display:none;"><div class="lb-empty">Загрузка рейтинга…</div></div>
  <div class="ref-box" id="refTab" style="display:none;">
    <div class="ref-card">
      <p>Пригласи друга — вы оба получите <b style="color:var(--gold)">+500 маны</b>, когда он впервые откроет игру по твоей ссылке.</p>
      <div class="ref-link-row">
        <input type="text" id="refLinkInput" readonly>
        <button class="ref-btn" id="refCopyBtn">Копировать</button>
      </div>
      <button class="ref-btn ref-share" id="refShareBtn">Поделиться в Telegram</button>
      <div class="ref-stat">Друзей приглашено: <b id="refCountDisplay">0</b></div>
    </div>
  </div>
</main>

<div class="toast" id="toast"></div>

<script>
(function(){
  "use strict";

  // ---------- Game config ----------
  // Each mine is its own themed "zone": a finite reserve that depletes as you extract from it
  // (output decays toward a floor), pushing you toward the next, unlocked once the previous
  // mine is sufficiently drained. The currency stays unified as "mana" for simplicity.
  const MINES = [
    {
      id:'cave', name:'Кристальные пещеры', resourceLabel:'кристальной маны', color:'#9b6bff',
      reserve: 300000, unlockRatio: 0, floor: 0.15, baseClick: 1,
      upgrades: [
        { id:'wand', name:'Хрустальная палочка', desc:'+1 за клик', baseCost:15, costMul:1.15, type:'click', power:1, emoji:'🪄' },
        { id:'pick', name:'Кирка света', desc:'+5 за клик', baseCost:150, costMul:1.15, type:'click', power:5, emoji:'⛏️' },
        { id:'sprite', name:'Дух кристалла', desc:'+1 в секунду', baseCost:50, costMul:1.14, type:'auto', power:1, emoji:'🧚' },
        { id:'golem', name:'Кристальный голем', desc:'+8 в секунду', baseCost:400, costMul:1.14, type:'auto', power:8, emoji:'🗿' },
        { id:'dragon', name:'Хранитель-дракон', desc:'+40 в секунду', baseCost:3000, costMul:1.13, type:'auto', power:40, emoji:'🐉' },
      ]
    },
    {
      id:'ice', name:'Ледяные гроты', resourceLabel:'ледяной эссенции', color:'#5ad1ff',
      reserve: 3000000, unlockRatio: 0.7, floor: 0.15, baseClick: 10,
      upgrades: [
        { id:'frostwand', name:'Ледяная палочка', desc:'+10 за клик', baseCost:300, costMul:1.15, type:'click', power:10, emoji:'🧊' },
        { id:'frostpick', name:'Морозная кирка', desc:'+50 за клик', baseCost:3000, costMul:1.15, type:'click', power:50, emoji:'❄️' },
        { id:'frostsprite', name:'Ледяной дух', desc:'+10 в секунду', baseCost:1000, costMul:1.14, type:'auto', power:10, emoji:'🧚' },
        { id:'frostgolem', name:'Ледяной голем', desc:'+80 в секунду', baseCost:8000, costMul:1.14, type:'auto', power:80, emoji:'🗿' },
        { id:'frostwyrm', name:'Ледяной змей', desc:'+400 в секунду', baseCost:60000, costMul:1.13, type:'auto', power:400, emoji:'🐲' },
      ]
    },
    {
      id:'fire', name:'Огненные недра', resourceLabel:'огненной сути', color:'#ff8a5d',
      reserve: 30000000, unlockRatio: 0.7, floor: 0.15, baseClick: 100,
      upgrades: [
        { id:'emberwand', name:'Пламенная палочка', desc:'+100 за клик', baseCost:6000, costMul:1.15, type:'click', power:100, emoji:'🔥' },
        { id:'embersword', name:'Клинок лавы', desc:'+500 за клик', baseCost:60000, costMul:1.15, type:'click', power:500, emoji:'⚔️' },
        { id:'embersprite', name:'Огненный дух', desc:'+100 в секунду', baseCost:20000, costMul:1.14, type:'auto', power:100, emoji:'🧚' },
        { id:'embergolem', name:'Лавовый голем', desc:'+800 в секунду', baseCost:160000, costMul:1.14, type:'auto', power:800, emoji:'🗿' },
        { id:'emberdrake', name:'Огненный дракон', desc:'+4000 в секунду', baseCost:1200000, costMul:1.13, type:'auto', power:4000, emoji:'🐉' },
      ]
    },
  ];

  const ACHIEVEMENTS = [
    { id:'a1', name:'Первая искра', desc:'Добыть 100 маны', check:s=>s.totalEarned>=100 },
    { id:'a2', name:'Ученик мага', desc:'Добыть 10 000 маны', check:s=>s.totalEarned>=10000 },
    { id:'a3', name:'Архимаг', desc:'Добыть 100 000 маны', check:s=>s.totalEarned>=100000 },
    { id:'a4', name:'Коллекционер', desc:'Купить 10 улучшений', check:s=>s.totalBuys>=10 },
    { id:'a5', name:'Охотник за сокровищами', desc:'Поймать 5 бонусных событий', check:s=>s.eventsCaught>=5 },
    { id:'a6', name:'Холодный расчёт', desc:'Открыть Ледяные гроты', check:()=>isMineUnlocked(1) },
    { id:'a7', name:'Повелитель пламени', desc:'Открыть Огненные недра', check:()=>isMineUnlocked(2) },
  ];

  const SAVE_KEY = 'crystal_miner_save_v1';
  const OFFLINE_CAP_SEC = 8*3600; // cap offline earnings at 8h
  const OFFLINE_RATE_MULTIPLIER = 0.5; // offline income is 50% of the normal passive rate

  // ---------- State ----------
  let state = {
    mana: 0,
    totalEarned: 0,
    totalBuys: 0,
    eventsCaught: 0,
    clickPower: 1,
    owned: {}, // id -> count (ids are unique across all mines)
    unlockedAch: {},
    mineIndex: 0, // which mine is currently selected for clicking
    extracted: {}, // mine id -> cumulative nominal output extracted (drives depletion)
    lastSeen: Date.now()
  };

  let canSave = true;

  // ---------- Persistence ----------
  async function load(){
    try{
      const raw = localStorage.getItem(SAVE_KEY);
      if(raw){
        const parsed = JSON.parse(raw);
        state = Object.assign(state, parsed);
      }
    }catch(e){
      canSave = false;
      showToast('Не удалось загрузить сохранение — играем без сохранения');
    }
  }

  function save(){
    if(!canSave) return;
    try{
      state.lastSeen = Date.now();
      localStorage.setItem(SAVE_KEY, JSON.stringify(state));
    }catch(e){ /* ignore quota errors silently */ }
  }

  // ---------- Derived values (mine-aware) ----------
  function depletionRatio(mine){
    const ex = (state.extracted && state.extracted[mine.id]) || 0;
    return Math.min(1, ex / mine.reserve);
  }
  function depletionMultiplier(mine){
    return Math.max(mine.floor, 1 - depletionRatio(mine));
  }
  function isMineUnlocked(i){
    if(i <= 0) return true;
    const prev = MINES[i-1];
    return !!prev && depletionRatio(prev) >= MINES[i].unlockRatio;
  }
  function currentMine(){ return MINES[state.mineIndex] || MINES[0]; }

  // Nominal (pre-depletion) output of one mine, used both for the real payout
  // (after multiplying by its depletion) and for tracking how "mined out" it is.
  function nominalAutoRate(mine){
    let r = 0;
    mine.upgrades.filter(u=>u.type==='auto').forEach(u=>{ r += (state.owned[u.id]||0) * u.power; });
    return r;
  }
  function nominalClickPower(mine){
    let p = mine.baseClick;
    mine.upgrades.filter(u=>u.type==='click').forEach(u=>{ p += (state.owned[u.id]||0) * u.power; });
    return p;
  }

  function autoRate(){
    let total = 0;
    MINES.forEach((mine, i)=>{
      if(!isMineUnlocked(i)) return;
      total += nominalAutoRate(mine) * depletionMultiplier(mine);
    });
    return total;
  }

  function clickPower(){
    const mine = currentMine();
    return nominalClickPower(mine) * depletionMultiplier(mine);
  }

  function cost(u){
    const n = state.owned[u.id]||0;
    return Math.ceil(u.baseCost * Math.pow(u.costMul, n));
  }

  function fmt(n){
    if(n<1000) return Math.floor(n).toString();
    const units=['K','M','B','T','Qa','Qi'];
    let u=-1;
    while(n>=1000 && u<units.length-1){ n/=1000; u++; }
    return n.toFixed(2)+units[u];
  }

  // ---------- Rendering ----------
  const manaDisplay = document.getElementById('manaDisplay');
  const rateDisplay = document.getElementById('rateDisplay');
  const clickPowerDisplay = document.getElementById('clickPowerDisplay');
  const shopTab = document.getElementById('shopTab');
  const achTab = document.getElementById('achTab');

  function renderShop(){
    const mine = currentMine();
    shopTab.innerHTML = '';
    const header = document.createElement('div');
    header.className = 'mine-shop-header';
    header.innerHTML = `<span>Улучшения: <b>${mine.name}</b></span><span>Истощено: <b>${Math.floor(depletionRatio(mine)*100)}%</b></span>`;
    shopTab.appendChild(header);
    mine.upgrades.forEach(u=>{
      const c = cost(u);
      const owned = state.owned[u.id]||0;
      const canAfford = state.mana >= c;
      const div = document.createElement('div');
      div.className = 'item' + (canAfford?'':' disabled');
      div.innerHTML = `
        <div class="item-info">
          <div class="item-name">${u.emoji} ${u.name}</div>
          <div class="item-desc">${u.desc}</div>
          <div class="item-count">В наличии: ${owned}</div>
        </div>
        <button class="buy-btn" ${canAfford?'':'disabled'}>${fmt(c)} 💎</button>
      `;
      div.querySelector('.buy-btn').addEventListener('click', ()=>buy(u));
      shopTab.appendChild(div);
    });
  }

  function renderMineSelector(){
    const sel = document.getElementById('mineSelector');
    sel.innerHTML = '';
    MINES.forEach((mine, i)=>{
      const unlocked = isMineUnlocked(i);
      const pill = document.createElement('div');
      pill.className = 'mine-pill' + (i===state.mineIndex ? ' active' : '') + (unlocked ? '' : ' locked');
      pill.style.setProperty('--mine-color', mine.color);
      const pct = Math.floor(depletionRatio(mine)*100);
      pill.innerHTML = unlocked
        ? `<span class="mine-name">${mine.name}</span><div class="deplete-bar"><i style="width:${pct}%"></i></div>`
        : `<span class="mine-name">🔒 ???</span><span style="font-size:.7rem;">откроется позже</span>`;
      if(unlocked){
        pill.addEventListener('click', ()=>{
          state.mineIndex = i;
          save();
          renderAll();
        });
      }
      sel.appendChild(pill);
    });
  }

  function renderAch(){
    achTab.innerHTML = '';
    ACHIEVEMENTS.forEach(a=>{
      const done = !!state.unlockedAch[a.id];
      const div = document.createElement('div');
      div.className = 'ach' + (done?' done':'');
      div.innerHTML = `<span>${done?'✅':'🔒'} ${a.name} — ${a.desc}</span>`;
      achTab.appendChild(div);
    });
  }

  const mineStatusEl = document.getElementById('mineStatus');
  const crystalTint = document.getElementById('crystalTint');

  function renderTop(){
    const mine = currentMine();
    manaDisplay.textContent = fmt(state.mana);
    rateDisplay.textContent = fmt(autoRate());
    clickPowerDisplay.textContent = 'Сила клика: ' + fmt(clickPower());
    if(mineStatusEl) mineStatusEl.textContent = `Добываешь: ${mine.resourceLabel}`;
    if(crystalTint) crystalTint.setAttribute('fill', mine.color);
  }

  function renderAll(){ renderMineSelector(); renderTop(); renderShop(); renderAch(); }

  // ---------- Actions ----------
  function buy(u){
    const c = cost(u);
    if(state.mana < c) return;
    state.mana -= c;
    state.owned[u.id] = (state.owned[u.id]||0)+1;
    state.totalBuys++;
    checkAchievements();
    renderAll();
    save();
  }

  function gain(amount, isClick){
    state.mana += amount;
    state.totalEarned += amount;
    if(isClick) checkAchievements();
  }

  function checkAchievements(){
    ACHIEVEMENTS.forEach(a=>{
      if(!state.unlockedAch[a.id] && a.check(state)){
        state.unlockedAch[a.id] = true;
        showToast('🏆 Достижение: ' + a.name);
      }
    });
  }

  let toastTimer = null;
  function showToast(msg){
    const t = document.getElementById('toast');
    t.textContent = msg;
    t.classList.add('show');
    clearTimeout(toastTimer);
    toastTimer = setTimeout(()=>t.classList.remove('show'), 2200);
  }

  function spawnFloatText(x, y, text, isCrit){
    const el = document.createElement('div');
    el.className = 'float-text' + (isCrit?' crit':'');
    el.textContent = text;
    el.style.left = x+'px';
    el.style.top = y+'px';
    document.getElementById('crystalZone').appendChild(el);
    setTimeout(()=>el.remove(), 950);
  }

  // ---------- Click handling ----------
  function checkNewMineUnlocks(){
    for(let i=1; i<MINES.length; i++){
      if(isMineUnlocked(i) && !state.unlockedAch['mine_' + MINES[i].id]){
        state.unlockedAch['mine_' + MINES[i].id] = true;
        showToast(`🗺️ Открыта новая локация: ${MINES[i].name}!`);
      }
    }
  }

  const crystal = document.getElementById('crystal');
  crystal.addEventListener('click', (e)=>{
    const rect = crystal.getBoundingClientRect();
    const zoneRect = document.getElementById('crystalZone').getBoundingClientRect();
    const x = (e.clientX||rect.left+rect.width/2) - zoneRect.left;
    const y = (e.clientY||rect.top+rect.height/2) - zoneRect.top;

    const mine = currentMine();
    const nominal = nominalClickPower(mine);
    let amount = nominal * depletionMultiplier(mine);
    let isCrit = Math.random() < 0.08; // 8% crit chance
    if(isCrit) amount *= (5 + Math.floor(Math.random()*6)); // x5 - x10

    gain(amount, true);
    state.extracted[mine.id] = (state.extracted[mine.id]||0) + nominal;
    checkNewMineUnlocks();
    spawnFloatText(x, y, (isCrit?'КРИТ! +':'+') + fmt(amount), isCrit);
    renderTop();
    renderMineSelector();
    save();
  });

  // ---------- Tabs ----------
  const lbTab = document.getElementById('lbTab');
  const refTab = document.getElementById('refTab');
  document.querySelectorAll('.tab-btn').forEach(btn=>{
    btn.addEventListener('click', ()=>{
      document.querySelectorAll('.tab-btn').forEach(b=>b.classList.remove('active'));
      btn.classList.add('active');
      const tab = btn.dataset.tab;
      shopTab.style.display = tab==='shop' ? 'flex' : 'none';
      achTab.style.display = tab==='ach' ? 'flex' : 'none';
      lbTab.style.display = tab==='lb' ? 'flex' : 'none';
      refTab.style.display = tab==='ref' ? 'flex' : 'none';
      if(tab==='lb' && window.loadLeaderboard) window.loadLeaderboard();
    });
  });

  // ---------- Random events (bonus chest / rare crystal) ----------
  const eventSlot = document.getElementById('eventBannerSlot');
  let activeEvent = null;

  function maybeSpawnEvent(){
    if(activeEvent) return;
    if(Math.random() < 0.18){ // ~18% chance each tick cycle
      const isChest = Math.random() < 0.6;
      activeEvent = {
        type: isChest ? 'chest' : 'rare',
        reward: isChest
          ? Math.ceil((50 + state.totalEarned*0.02))
          : Math.ceil((20 + autoRate()*30 + 30))
      };
      renderEvent();
    }
  }

  function renderEvent(){
    eventSlot.innerHTML = '';
    if(!activeEvent) return;
    const banner = document.createElement('div');
    banner.className = 'event-banner';
    banner.innerHTML = activeEvent.type==='chest'
      ? `<span class="emoji">🎁</span><span class="txt">Появился <b>бонусный сундук</b>! Нажми, чтобы забрать награду.</span>`
      : `<span class="emoji">🔮</span><span class="txt">Найден <b>редкий кристалл</b>! Забери его, пока не исчез.</span>`;
    banner.addEventListener('click', claimEvent);
    eventSlot.appendChild(banner);
    activeEvent.timeout = setTimeout(()=>{
      if(activeEvent){ activeEvent=null; renderEvent(); }
    }, 7000);
  }

  function claimEvent(){
    if(!activeEvent) return;
    clearTimeout(activeEvent.timeout);
    gain(activeEvent.reward, false);
    state.eventsCaught++;
    showToast((activeEvent.type==='chest'?'🎁 Сундук: +':'🔮 Редкий кристалл: +') + fmt(activeEvent.reward) + ' маны');
    activeEvent = null;
    renderEvent();
    checkAchievements();
    renderTop();
    save();
  }

  // ---------- Main loop ----------
  function tick(){
    let unlockedChanged = false;
    MINES.forEach((mine, i)=>{
      if(!isMineUnlocked(i)) return;
      const nominal = nominalAutoRate(mine);
      if(nominal <= 0) return;
      const actual = nominal * depletionMultiplier(mine) / 10; // tick every 100ms
      gain(actual, false);
      state.extracted[mine.id] = (state.extracted[mine.id]||0) + nominal/10;
    });
    checkNewMineUnlocks();
  }

  // ---------- Offline progress ----------
  function applyOfflineProgress(){
    const now = Date.now();
    const elapsedSec = Math.max(0, (now - (state.lastSeen||now))/1000);
    const cappedSec = Math.min(elapsedSec, OFFLINE_CAP_SEC);
    if(cappedSec <= 5) return;
    let totalEarned = 0;
    MINES.forEach((mine, i)=>{
      if(!isMineUnlocked(i)) return;
      const nominal = nominalAutoRate(mine);
      if(nominal <= 0) return;
      // Snapshot the current depletion for the whole offline window - a simplification,
      // good enough since depletion barely moves within one mine during typical offline spans.
      const actual = nominal * depletionMultiplier(mine) * cappedSec * OFFLINE_RATE_MULTIPLIER;
      gain(actual, false);
      state.extracted[mine.id] = (state.extracted[mine.id]||0) + nominal*cappedSec*OFFLINE_RATE_MULTIPLIER;
      totalEarned += actual;
    });
    checkNewMineUnlocks();
    if(totalEarned > 0){
      const mins = Math.floor(cappedSec/60);
      showToast(`💤 Пока тебя не было (${mins} мин): +${fmt(totalEarned)} маны`);
    }
  }

  // ---------- Leaderboard & referrals (Firebase Realtime Database) ----------
  const firebaseConfig = {
    apiKey: "AIzaSyCdV16S2G_MweTF3_DgM0Ficjsddl5FEgU",
    authDomain: "crystal-miner-8f1d6.firebaseapp.com",
    databaseURL: "https://crystal-miner-8f1d6-default-rtdb.europe-west1.firebasedatabase.app",
    projectId: "crystal-miner-8f1d6",
    storageBucket: "crystal-miner-8f1d6.firebasestorage.app",
    messagingSenderId: "496420009418",
    appId: "1:496420009418:web:fa15e79b1b38264427cb33"
  };
  const BOT_USERNAME = 'Crystal_miner_game_bot';
  const APP_SHORT_NAME = 'crystal_miner';
  const REFERRAL_BONUS = 500;

  let db = null;
  let playerId = null;
  let playerName = 'Игрок';
  let fbReady = false;

  function initFirebase(){
    try{
      firebase.initializeApp(firebaseConfig);
      db = firebase.database();
      fbReady = true;
    }catch(e){
      fbReady = false; // offline / blocked - leaderboard & referrals just won't sync
    }
  }

  function resolvePlayerIdentity(){
    try{
      const tg = window.Telegram && window.Telegram.WebApp;
      const tgUser = tg && tg.initDataUnsafe && tg.initDataUnsafe.user;
      if(tgUser && tgUser.id){
        playerId = String(tgUser.id);
        playerName = tgUser.first_name || tgUser.username || ('Игрок ' + playerId.slice(-4));
        return;
      }
    }catch(e){ /* fall through to anonymous id below */ }
    // Not opened inside Telegram (e.g. testing in a plain browser) - use a local anonymous id
    try{
      let anon = localStorage.getItem('crystal_miner_anon_id');
      if(!anon){
        anon = 'guest_' + Math.random().toString(36).slice(2, 10);
        localStorage.setItem('crystal_miner_anon_id', anon);
      }
      playerId = anon;
      playerName = 'Гость ' + anon.slice(-4);
    }catch(e){
      playerId = 'guest_' + Math.random().toString(36).slice(2, 10);
      playerName = 'Гость';
    }
  }

  let lastPush = 0;
  function pushScore(force){
    if(!fbReady || !playerId) return;
    const now = Date.now();
    if(!force && now - lastPush < 12000) return; // throttle writes
    lastPush = now;
    try{
      db.ref('players/' + playerId).update({
        name: playerName,
        mana: Math.floor(state.mana),
        updatedAt: now
      });
    }catch(e){ /* ignore network errors - will retry on next tick */ }
  }

  window.loadLeaderboard = function(){
    if(!lbTab) return;
    if(!fbReady){
      lbTab.innerHTML = '<div class="lb-empty">Рейтинг недоступен офлайн</div>';
      return;
    }
    lbTab.innerHTML = '<div class="lb-empty">Загрузка рейтинга…</div>';
    try{
      db.ref('players').orderByChild('mana').limitToLast(10).once('value')
        .then(snap=>{
          const rows = [];
          snap.forEach(child=>{ rows.push(child.val()); });
          rows.reverse(); // highest mana first
          if(rows.length === 0){
            lbTab.innerHTML = '<div class="lb-empty">Пока никто не добыл маны — будь первым!</div>';
            return;
          }
          lbTab.innerHTML = '';
          rows.forEach((r, i)=>{
            const isMe = r.name === playerName && Math.floor(state.mana) === r.mana;
            const row = document.createElement('div');
            row.className = 'lb-row' + (isMe ? ' me' : '');
            row.innerHTML = `<span class="lb-rank">${i+1}</span><span class="lb-name">${(r.name||'Игрок')}</span><span class="lb-mana">${fmt(r.mana||0)}</span>`;
            lbTab.appendChild(row);
          });
        })
        .catch(()=>{ lbTab.innerHTML = '<div class="lb-empty">Не удалось загрузить рейтинг</div>'; });
    }catch(e){ lbTab.innerHTML = '<div class="lb-empty">Не удалось загрузить рейтинг</div>'; }
  };

  function renderReferralCard(){
    const link = `https://t.me/${BOT_USERNAME}/${APP_SHORT_NAME}?startapp=${encodeURIComponent(playerId)}`;
    const input = document.getElementById('refLinkInput');
    if(input) input.value = link;

    const copyBtn = document.getElementById('refCopyBtn');
    if(copyBtn) copyBtn.onclick = async ()=>{
      try{
        await navigator.clipboard.writeText(link);
        showToast('Ссылка скопирована!');
      }catch(e){
        try{ input.select(); document.execCommand('copy'); showToast('Ссылка скопирована!'); }
        catch(e2){ showToast('Не удалось скопировать — выдели ссылку вручную'); }
      }
    };

    const shareBtn = document.getElementById('refShareBtn');
    if(shareBtn) shareBtn.onclick = ()=>{
      const shareUrl = `https://t.me/share/url?url=${encodeURIComponent(link)}&text=${encodeURIComponent('Присоединяйся к добыче кристаллов! 💎')}`;
      const tg = window.Telegram && window.Telegram.WebApp;
      if(tg && tg.openTelegramLink){ tg.openTelegramLink(shareUrl); }
      else{ window.open(shareUrl, '_blank'); }
    };

    if(fbReady && playerId){
      try{
        db.ref('players/' + playerId + '/referralCount').once('value').then(snap=>{
          const c = document.getElementById('refCountDisplay');
          if(c) c.textContent = snap.val() || 0;
        }).catch(()=>{});
      }catch(e){}
    }
  }

  function handleReferralOnFirstLaunch(){
    if(!fbReady || !playerId) return;
    try{
      const tg = window.Telegram && window.Telegram.WebApp;
      const startParam = tg && tg.initDataUnsafe && tg.initDataUnsafe.start_param;
      if(startParam && String(startParam) !== playerId && !state.referralProcessed){
        state.referralProcessed = true;
        save();
        gain(REFERRAL_BONUS, false);
        showToast(`Бонус за переход по ссылке друга: +${REFERRAL_BONUS} маны`);
        renderTop();
        db.ref('players/' + startParam + '/pendingBonus').transaction(cur => (cur||0) + REFERRAL_BONUS);
        db.ref('players/' + startParam + '/referralCount').transaction(cur => (cur||0) + 1);
      }
    }catch(e){ /* referral tracking is best-effort, never block the game on it */ }
  }

  function checkPendingBonus(){
    if(!fbReady || !playerId) return;
    try{
      const ref = db.ref('players/' + playerId + '/pendingBonus');
      ref.once('value').then(snap=>{
        const amount = snap.val();
        if(amount && amount > 0){
          gain(amount, false);
          showToast(`Друг перешёл по твоей ссылке! +${fmt(amount)} маны`);
          renderTop();
          save();
          ref.set(0);
          renderReferralCard();
        }
      }).catch(()=>{});
    }catch(e){}
  }

  // ---------- Init ----------
  function initTelegram(){
    try{
      const tg = window.Telegram && window.Telegram.WebApp;
      if(!tg) return; // running outside Telegram - plain web mode
      tg.ready();
      tg.expand();
      // Pull Telegram's own theme colors so the game matches the app
      const applyColor = (varName, tgKey) => {
        const val = tg.themeParams && tg.themeParams[tgKey];
        if(val) document.documentElement.style.setProperty(varName, val);
      };
      applyColor('--bg', 'bg_color');
      applyColor('--text', 'text_color');
      if(tg.setHeaderColor) { try{ tg.setHeaderColor('secondary_bg_color'); }catch(e){} }
      if(tg.setBackgroundColor) { try{ tg.setBackgroundColor(tg.themeParams.bg_color || '#0f0b1e'); }catch(e){} }
      if(tg.disableVerticalSwipes) { try{ tg.disableVerticalSwipes(); }catch(e){} }
    }catch(e){ /* Telegram SDK not available - ignore, game still works */ }
  }

  (async function init(){
    initTelegram();
    resolvePlayerIdentity();
    initFirebase();
    await load();

    const splash = document.getElementById('splashScreen');
    const startBtn = document.getElementById('startGameBtn');

    function startGame(){
      const tg = window.Telegram && window.Telegram.WebApp;
      try{ if(tg && tg.HapticFeedback) tg.HapticFeedback.impactOccurred('light'); }catch(e){}

      splash.classList.add('hidden');
      setTimeout(()=>{ splash.style.display = 'none'; }, 420);

      applyOfflineProgress();
      renderAll();
      renderReferralCard();
      handleReferralOnFirstLaunch();
      checkPendingBonus();
      pushScore(true);

      setInterval(tick, 100);
      setInterval(()=>{ renderTop(); }, 300);
      setInterval(maybeSpawnEvent, 6000);
      setInterval(save, 5000);
      setInterval(()=>pushScore(false), 15000);
    }

    startBtn.addEventListener('click', startGame, { once: true });
    window.addEventListener('visibilitychange', ()=>{ if(document.hidden){ save(); pushScore(true); } });
  })();

})();
</script>
</body>
</html>
