import json

import pandas as pd
import streamlit as st

from ui import AQI_COLORS, ROOT, apply_theme

st.set_page_config(
    page_title="AirPulse",
    page_icon="😋",
    layout="wide"
)

apply_theme(__file__)


def read_zones():
    """Read-only: first forecast hour per neighbourhood from prediction.py output."""
    try:
        data = pd.read_csv(ROOT / "data" / "forecast_aqi.csv", encoding="utf-8-sig")
        data["forecast_time"] = pd.to_datetime(data["forecast_time"], utc=True, errors="coerce")
        data = data.sort_values("forecast_time").drop_duplicates("location_id")
    except (OSError, ValueError, KeyError):
        return []
    try:
        est = pd.read_csv(ROOT / "data" / "neighborhood_estimates.csv", encoding="utf-8-sig")
        names = dict(zip(est["zone_id"].astype(str), est["zone_name"].astype(str)))
    except (OSError, ValueError, KeyError):
        names = {}

    def text(value):
        return "Not available" if pd.isna(value) else str(value)

    zones = []
    for _, row in data.iterrows():
        aqi = pd.to_numeric(row.get("predicted_aqi"), errors="coerce")
        zones.append({
            "name": names.get(str(row["location_id"]), str(row["location_id"])),
            "aqi": None if pd.isna(aqi) else round(float(aqi)),
            "category": text(row.get("category")),
            "color": AQI_COLORS.get(str(row.get("category")), "#35586B"),
            "pollutant": text(row.get("prominent_pollutant")),
            "freshness": text(row.get("data_status")),
            "age": text(row.get("input_data_age_minutes")),
            "count": text(row.get("input_pollutant_count")),
            "time": "Not available" if pd.isna(row["forecast_time"]) else
                    row["forecast_time"].tz_convert("Asia/Kolkata").strftime("%d %b, %H:%M IST"),
        })
    return sorted(zones, key=lambda z: -1 if z["aqi"] is None else z["aqi"], reverse=True)


PAGE = r"""<!doctype html><meta charset="utf-8">
<link href="https://fonts.googleapis.com/css2?family=Young+Serif&family=Figtree:wght@400;500;600&family=IBM+Plex+Mono:wght@500&display=swap" rel="stylesheet">
<style>
*{box-sizing:border-box}
body{margin:0;font:15px/1.55 Figtree,sans-serif;color:#1F2B30;background:linear-gradient(160deg,#DCE6E6,#EEF0EC 50%,#DDE1E8);min-height:100vh;overflow-x:hidden}
.orb{position:fixed;border-radius:50%;z-index:-1;filter:blur(8px);opacity:.55}
h1,h2,h3{font-family:'Young Serif',serif;font-weight:400;margin:0 0 .6rem}
h1{font-size:clamp(2.4rem,8vw,4.4rem)}
main{max-width:1050px;margin:auto;padding:28px 20px 60px}
.glass{background:rgba(255,255,255,.42);border:1px solid rgba(255,255,255,.8);border-radius:20px;backdrop-filter:blur(18px) saturate(130%);-webkit-backdrop-filter:blur(18px) saturate(130%);box-shadow:0 18px 40px -26px rgba(31,43,48,.55);padding:20px}
section{margin-bottom:28px}
.reveal{opacity:0;transform:translateY(28px);transition:.6s}.reveal.in{opacity:1;transform:none}
.grid{display:grid;grid-template-columns:repeat(auto-fit,minmax(200px,1fr));gap:14px}
button{font:inherit;color:inherit;cursor:pointer;transition:transform .18s,background .18s,box-shadow .18s}
button:hover{transform:translateY(-4px);background:rgba(255,255,255,.75)}
button:active{transform:scale(.96)}
button:focus-visible,input:focus-visible,summary:focus-visible{outline:2px solid #35586B;outline-offset:2px}
.zone{text-align:left;border-top:5px solid var(--c)}
.num{display:block;font:500 2.6rem 'IBM Plex Mono',monospace;font-variant-numeric:tabular-nums}
.chip{border:1px solid #fff;border-radius:99px;padding:7px 15px;background:rgba(255,255,255,.4);margin:0 6px 8px 0}
.chip[aria-pressed=true]{background:#35586B;color:#fff}
.tick{overflow:hidden;white-space:nowrap;padding:10px 0}.tick div{display:inline-block;animation:t 30s linear infinite}.tick:hover div{animation-play-state:paused}.tick span{margin-right:48px}
@keyframes t{to{transform:translateX(-50%)}}
.sk{height:150px;border-radius:20px;background:linear-gradient(100deg,#ffffff55 30%,#fff 50%,#ffffff55 70%) 0 0/300% 100%;animation:s 1.2s infinite}
@keyframes s{from{background-position:100% 0}to{background-position:0 0}}
aside{position:fixed;top:10px;right:10px;bottom:10px;width:min(340px,92vw);overflow:auto;transform:translateX(115%);visibility:hidden;transition:.35s;z-index:5;background:rgba(245,247,246,.82)}
aside.open{transform:none;visibility:visible}
#pal{position:fixed;inset:0;display:none;background:#1F2B3055;z-index:9;padding:80px 16px}#pal.open{display:block}
#pal .glass{max-width:460px;margin:auto;max-height:420px;overflow:auto;background:rgba(248,249,248,.9)}
#pal input{width:100%;font:inherit;padding:10px;border-radius:10px;border:1px solid #CFD7D6}
#list button{display:block;width:100%;text-align:left;border:0;background:none;padding:9px;border-radius:8px}
#toast{position:fixed;left:50%;bottom:18px;transform:translate(-50%,90px);opacity:0;transition:.35s;background:#1F2B30;color:#fff;padding:10px 18px;border-radius:99px;z-index:10}
#toast.show{transform:translate(-50%,0);opacity:1}
@media(prefers-reduced-motion:reduce){*{animation:none!important;transition:none!important}}
</style>
<i class="orb" data-speed=".35" style="width:340px;height:340px;background:#8FA895;top:-60px;left:-90px"></i>
<i class="orb" data-speed="-.2" style="width:280px;height:280px;background:#C9A66B;top:340px;right:-70px"></i>
<i class="orb" data-speed=".15" style="width:420px;height:420px;background:#8299AD;top:640px;left:20%"></i>
<main>
<section class="glass reveal"><h1>🌍 AirPulse</h1>
<h3>Hyperlocal Air Quality Monitoring, Prediction and Early Warning</h3>
<p>Welcome to AirPulse! Monitor pollution, explore neighbourhood forecasts and receive early pollution warnings.</p>
<p>Check your neighbourhood’s air before you head out.</p>
<button class="chip" id="open">Search actions (Ctrl + K)</button></section>
<div class="tick" id="tick"></div>
<section class="reveal" id="zones"><h2>Neighbourhood forecast AQI</h2><input id="zf" placeholder="Search neighbourhoods" aria-label="Search neighbourhoods" style="width:100%;margin-bottom:14px;font:inherit;padding:10px;border-radius:12px;border:1px solid #CFD7D6"><div class="grid" id="cards"><div class="sk"></div><div class="sk"></div><div class="sk"></div></div></section>
<section class="glass reveal">Select Forecast or Alerts from the sidebar to explore the application.</section>
<section class="glass reveal" id="topics"><h2>Explore topics</h2><div id="chips"></div><div id="info" aria-live="polite"></div></section>
<section class="reveal" id="features"><h2>Project Features</h2><div class="grid">
<div class="glass">Forecast Duration<span class="num"><span data-n="48">0</span> Hours</span></div>
<div class="glass">Prediction Method<span class="num" style="font-size:1.6rem">Persistence</span></div>
<div class="glass">Monitoring<span class="num" style="font-size:1.6rem">Hyperlocal</span></div></div></section>
</main>
<aside class="glass" id="side" aria-label="Neighbourhood details"></aside>
<div id="pal" role="dialog" aria-label="Command palette"><div class="glass"><input id="q" placeholder="Search actions" aria-label="Search actions"><div id="list"></div></div></div>
<div id="toast" role="status"></div>
<script>
const Z=__DATA__, $=id=>document.getElementById(id);
const esc=s=>String(s).replace(/[&<>"]/g,c=>({'&':'&amp;','<':'&lt;','>':'&gt;','"':'&quot;'}[c]));
let timer;
function toast(m){const t=$('toast');t.textContent=m;t.className='show';clearTimeout(timer);timer=setTimeout(()=>t.className='',2500)}
function count(el){const end=+el.dataset.n,start=performance.now();(function step(now){const p=Math.max(0,Math.min((now-start)/1100,1));el.textContent=Math.round(end*(1-(1-p)**3));if(p<1)requestAnimationFrame(step)})(start)}
const seen=new IntersectionObserver(es=>es.forEach(e=>{if(!e.isIntersecting)return;e.target.classList.add('in');e.target.querySelectorAll('[data-n]').forEach(count);seen.unobserve(e.target)}),{threshold:.1});
addEventListener('scroll',()=>document.querySelectorAll('.orb').forEach(o=>o.style.transform=`translateY(${-scrollY*o.dataset.speed}px)`),{passive:true});

const news=['48-hour outlook for neighbourhoods with recent data','Early warnings flag Poor or worse air','Rises of 50 AQI points within 6 hours are flagged','Readings are grouped into six air quality categories'].map(n=>`<span>● ${n}</span>`).join('');
$('tick').innerHTML=`<div>${news}${news}</div>`;

let last;
function openZone(z){last=document.activeElement;
$('side').innerHTML=`<button class="chip" id="x">Close</button><h2>${esc(z.name)}</h2><span class="num">${z.aqi??'No AQI'}</span><p>${esc(z.category)}<br>Forecast time: ${esc(z.time)}</p><details><summary>Advanced details</summary><p>Prominent pollutant: ${esc(z.pollutant)}<br>Pollutants used: ${esc(z.count)}<br>Input freshness when calculated: ${esc(z.freshness)}<br>Oldest input age in minutes: ${esc(z.age)}</p></details>`;
$('side').classList.add('open');$('x').onclick=closeZone;setTimeout(()=>$('x').focus(),360)}
function closeZone(){$('side').classList.remove('open');last&&last.focus()}

function cards(f=''){const box=$('cards');box.innerHTML='';
if(!Z.length){box.innerHTML='<div class="glass">No readings yet. Run prediction.py to create data/forecast_aqi.csv.</div>';return}
const shown=Z.filter(z=>z.name.toLowerCase().includes(f.trim().toLowerCase()));
if(!shown.length){box.innerHTML='<div class="glass">No neighbourhood matches your search.</div>';return}
shown.forEach(z=>{const b=document.createElement('button');b.className='glass zone';b.style.setProperty('--c',z.color);
b.innerHTML=`<strong>${esc(z.name)}</strong>`+(z.aqi===null?'<span class="num">No AQI</span>':`<span class="num" data-n="${z.aqi}">0</span>`)+`${esc(z.category)}<br><small>View details</small>`;
b.onclick=()=>openZone(z);box.appendChild(b);b.querySelectorAll('[data-n]').forEach(count)})}
setTimeout(()=>{cards();toast('Forecast data loaded')},700);
$('zf').oninput=e=>cards(e.target.value);

const topics={'Forecast':'The 48-hour outlook carries the latest estimates forward. It is a baseline, not a trained prediction.','Alerts':'By default, a warning appears when AQI reaches 201, the category worsens, or AQI rises 50 points in 6 hours.','Neighbourhoods':'Pollution in each zone is estimated from monitoring stations using inverse distance weighting (IDW).','Data freshness':'Inputs up to 3 hours old are fresh, 3 to 6 hours are delayed, and older ones are not used.','AQI scale':'Good 0–50, Satisfactory 51–100, Moderate 101–200, Poor 201–300, Very Poor 301–400, Severe above 400.'};
const picked=new Set(['Forecast']);
function draw(){$('info').innerHTML=[...picked].map(k=>`<p><strong>✓ ${k}</strong><br>${topics[k]}</p>`).join('')||'<p>Select a topic to read about it.</p>';
document.querySelectorAll('[data-t]').forEach(b=>b.setAttribute('aria-pressed',picked.has(b.dataset.t)))}
Object.keys(topics).forEach(k=>{const b=document.createElement('button');b.className='chip';b.dataset.t=k;b.textContent=k;
b.onclick=()=>{const had=picked.delete(k);if(!had)picked.add(k);draw();toast(k+(had?' removed':' selected'))};$('chips').appendChild(b)});
draw();document.querySelectorAll('.reveal').forEach(s=>seen.observe(s));

let host=null;try{host=parent.document}catch(e){}
function actions(){const a=[['Go to neighbourhood forecast AQI',()=>$('zones').scrollIntoView({behavior:'smooth'})],['Go to topics',()=>$('topics').scrollIntoView({behavior:'smooth'})],['Go to project features',()=>$('features').scrollIntoView({behavior:'smooth'})]];
if(host)host.querySelectorAll('.st-key-dock a').forEach(l=>a.push(['Open page: '+l.textContent.trim(),()=>l.click()]));
Z.forEach(z=>a.push(['Show details: '+z.name,()=>openZone(z)]));return a}
function list(){const q=$('q').value.toLowerCase();$('list').innerHTML='';
actions().filter(a=>a[0].toLowerCase().includes(q)).forEach(([n,run])=>{const b=document.createElement('button');b.textContent=n;b.onclick=()=>{palette(false);run()};$('list').appendChild(b)})}
function palette(on){$('pal').classList.toggle('open',on);if(on){$('q').value='';list();$('q').focus()}}
function keys(e){if((e.ctrlKey||e.metaKey)&&e.key.toLowerCase()==='k'){e.preventDefault();window.focus();palette(true)}else if(e.key==='Escape'){palette(false);if($('side').classList.contains('open'))closeZone()}}
addEventListener('keydown',keys);
if(host){host.addEventListener('keydown',keys);addEventListener('pagehide',()=>host.removeEventListener('keydown',keys))}
$('q').oninput=list;$('q').onkeydown=e=>{if(e.key==='Enter')$('list').firstChild?.click()};
$('open').onclick=()=>palette(true);$('pal').onclick=e=>{if(e.target===$('pal'))palette(false)};
</script>"""

html = PAGE.replace("__DATA__", json.dumps(read_zones()).replace("<", "\\u003c"))

if hasattr(st, "iframe"):
    st.iframe(html, height=780)
else:  # Streamlit versions older than st.iframe
    import streamlit.components.v1 as components
    components.html(html, height=780, scrolling=True)
