"""AirPulse design system: theme, floating tab dock and loading states."""
from contextlib import contextmanager
from pathlib import Path

import streamlit as st

ROOT = Path(__file__).resolve().parent

# Muted tones for the six categories returned by alert_system.get_category
AQI_COLORS = {
    "Good": "#4F7358", "Satisfactory": "#737B45", "Moderate": "#94691F",
    "Poor": "#A65F3E", "Very Poor": "#8E4444", "Severe": "#5E3450",
}

CSS = """
@import url('https://fonts.googleapis.com/css2?family=Young+Serif&family=Figtree:wght@400;500;600&family=IBM+Plex+Mono:wght@400;500&display=swap');
:root{--paper:#EDF0EF;--card:#FAFBFA;--ink:#1F2B30;--line:#CFD7D6;--slate:#35586B;--sage:#6F8A78}
.stApp{background:var(--paper);color:var(--ink);font-family:'Figtree',sans-serif}
.stApp p,.stApp label,.stApp button,.stApp input{font-family:'Figtree',sans-serif}
.stApp h1,.stApp h2,.stApp h3{font-family:'Young Serif',Georgia,serif;font-weight:400;letter-spacing:-.015em;color:var(--ink)}
.stApp h1{font-size:clamp(2.4rem,6vw,4.2rem);line-height:1.1}
.block-container{max-width:1120px;padding-top:4.5rem;padding-bottom:4rem}
[data-testid="stMetric"],[data-testid="stPlotlyChart"],[data-testid="stVegaLiteChart"],[data-testid="stDataFrame"]{
 background:var(--card);border:1px solid var(--line);border-radius:16px;padding:1.2rem;
 box-shadow:0 1px 2px rgba(31,43,48,.05),0 10px 24px -18px rgba(31,43,48,.35)}
[data-testid="stMetric"]{transition:transform .2s,border-color .2s}
[data-testid="stMetric"]:hover{transform:translateY(-3px);border-color:var(--slate)}
[data-testid="stMetricValue"],[data-testid="stMetricValue"] *{font-family:'IBM Plex Mono',monospace;font-variant-numeric:tabular-nums;font-size:1.65rem}
[data-testid="stAlert"]{border:1px solid var(--line);border-left:4px solid var(--slate);border-radius:10px}
.stApp a:focus-visible,.stApp button:focus-visible{outline:2px solid var(--slate);outline-offset:2px}
.st-key-dock{position:sticky;top:3.75rem;z-index:99;background:rgba(250,251,250,.78);
 backdrop-filter:blur(14px);border:1px solid var(--line);border-radius:999px;padding:5px;
 box-shadow:0 2px 4px rgba(31,43,48,.06),0 16px 32px -20px rgba(31,43,48,.45)}
.st-key-dock [data-testid="stHorizontalBlock"]{position:relative;gap:0;flex-wrap:nowrap}
.st-key-dock [data-testid="stColumn"]{min-width:0;flex:1 1 0;z-index:1}
.st-key-dock a{justify-content:center;border-radius:999px;background:transparent!important}
.st-key-dock a:hover{box-shadow:inset 0 0 0 1px var(--line)}
.st-key-dock a p{font-size:.88rem;font-weight:600;white-space:normal;line-height:1.2;text-align:center}
.sk{display:grid;grid-template-columns:repeat(6,1fr);gap:14px;margin:1rem 0}
.sk i{display:block;border-radius:16px;border:1px solid var(--line);
 background:linear-gradient(100deg,#E2E7E6 30%,#FAFBFA 50%,#E2E7E6 70%) 0 0/300% 100%;animation:shimmer 1.5s infinite}
.morph{width:30px;height:30px;background:var(--sage);animation:morph 1.8s ease-in-out infinite}
@keyframes shimmer{from{background-position:100% 0}to{background-position:0 0}}
@keyframes morph{0%,100%{border-radius:50%}33%{border-radius:30% 70% 60% 40%;transform:rotate(120deg)}66%{border-radius:65% 35% 30% 70%;transform:rotate(240deg)}}
@keyframes reveal{from{opacity:0;clip-path:inset(0 0 12% 0)}to{opacity:1;clip-path:inset(0)}}
[data-testid="stMain"] .block-container{animation:reveal .45s ease-out}
@media(max-width:640px){.st-key-dock a p{font-size:.7rem}.sk{gap:8px}}
@media(prefers-reduced-motion:reduce){.stApp *{animation:none!important;transition:none!important}}
"""

# (column span out of 6, height in px) for each skeleton block
SKELETONS = {
    "alerts": [(6, 96)] * 4,
    "forecast": [(2, 110)] * 3 + [(6, 340)],
    "history": [(3, 260)] * 2 + [(6, 240)],
    "neighbourhood": [(4, 380), (2, 380)] + [(2, 110)] * 3,
}


def apply_theme(current_file):
    """Call once on every page, right after set_page_config: apply_theme(__file__)."""
    pages = [ROOT / "APP.py"] + sorted((ROOT / "pages").glob("*.py"))
    names = [p.name for p in pages]
    now = names.index(Path(current_file).name) if Path(current_file).name in names else 0
    before = st.session_state.get("_tab", now)
    st.session_state["_tab"] = now
    n = len(pages)
    slider = f"""
.st-key-dock [data-testid="stHorizontalBlock"]::before{{content:"";position:absolute;top:0;bottom:0;
 width:{100/n}%;left:{now*100/n}%;background:#DCE5E5;border-radius:999px;
 animation:slide{before}{now} .45s cubic-bezier(.3,1.2,.4,1)}}
@keyframes slide{before}{now}{{from{{left:{before*100/n}%}}to{{left:{now*100/n}%}}}}"""
    st.markdown(f"<style>{CSS}{slider}</style>", unsafe_allow_html=True)

    with st.container(key="dock"):
        for i, (column, page) in enumerate(zip(st.columns(n), pages)):
            label = page.stem.lstrip("0123456789_- ").replace("_", " ")
            label = "AirPulse" if i == 0 else label.capitalize()
            column.page_link(page.relative_to(ROOT).as_posix(), label=label,
                             use_container_width=True)


@contextmanager
def loading(kind):
    """Skeleton shaped like the page: with loading("forecast"): load data."""
    holder = st.empty()
    blocks = "".join(
        f'<i style="grid-column:span {span};height:{height}px;animation-delay:{i*.12}s"></i>'
        for i, (span, height) in enumerate(SKELETONS[kind])
    )
    holder.markdown(
        f'<div role="status" aria-label="Loading"><div class="morph"></div>'
        f'<div class="sk">{blocks}</div></div>',
        unsafe_allow_html=True,
    )
    try:
        yield
    finally:
        holder.empty()
