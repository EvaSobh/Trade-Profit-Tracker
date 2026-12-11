"""One CSS block: right-to-left, phone-first, big tiles, fixed colours."""
import streamlit as st

CSS = """
<style>
@import url('https://fonts.googleapis.com/css2?family=Cairo:wght@400;600;800&display=swap');
html, body, [data-testid="stAppViewContainer"], [data-testid="stMain"], .stMarkdown, button, a {
    font-family: 'Cairo', sans-serif !important;
    direction: rtl; text-align: right;
}
[data-testid="stHeader"] { background: transparent; }
.block-container { max-width: 560px; padding: 3.5rem 1rem 3rem 1rem; }
h1, h2, h3 { text-align: right; font-weight: 800 !important; }

/* top title */
.top { display:flex; justify-content:space-between; align-items:center; margin-bottom:.8rem; }
.top .name { font-size:1.9rem; font-weight:800; color:#0F4C47; }
.top .date { color:#6B7280; font-size:.95rem; }

/* demo banner */
.demo-banner {
    background:#FEF3C7; border:1px solid #F59E0B; color:#78350F;
    border-radius:12px; padding:.5rem .9rem; font-weight:600; font-size:.95rem; margin-bottom:.8rem;
}

/* hero card */
.hero {
    background: linear-gradient(135deg,#0F766E,#115E59); color:#fff;
    border-radius:22px; padding:1.2rem 1.3rem; margin-bottom:1rem;
    box-shadow:0 6px 18px rgba(15,118,110,.25);
}
.hero .label { opacity:.85; font-size:1rem; }
.hero .value { font-size:2.6rem; font-weight:800; direction:ltr; text-align:right; line-height:1.2; }
.hero .sub { opacity:.9; font-size:.95rem; margin-top:.2rem; }
.hero .sub b { direction:ltr; unicode-bidi:isolate; }

/* tiles */
[data-testid="stPageLink"] { width:100%; }
[data-testid="stPageLink"] a {
    display:flex; justify-content:center; align-items:center; width:100%;
    min-height:5.2rem; border-radius:18px; font-size:1.2rem; font-weight:800;
    background:#fff; border:1px solid #E5E7EB; text-decoration:none;
    box-shadow:0 2px 8px rgba(0,0,0,.06);
}
[data-testid="stPageLink"] a, [data-testid="stPageLink"] a * { color:#0F4C47 !important; }
[data-testid="stPageLink"] a:hover { background:#E6F4F1; border-color:#0F766E; }

/* section title */
.section { font-size:1.15rem; font-weight:800; margin:1.3rem 0 .5rem 0; color:#1F2937; }

/* attention items */
.item {
    background:#fff; border-radius:14px; padding:.75rem 1rem; margin-bottom:.5rem;
    border-right:6px solid #F59E0B; box-shadow:0 1px 6px rgba(0,0,0,.06);
    color:#1F2937; font-size:1.05rem;
}
.item.red { border-right-color:#DC2626; }
.ok { background:#ECFDF5; color:#065F46; border-radius:14px; padding:.8rem 1rem; font-weight:600; }

/* simple info card */
.card {
    display:flex; justify-content:space-between; align-items:center;
    background:#fff; border-radius:14px; padding:.9rem 1rem; box-shadow:0 1px 6px rgba(0,0,0,.06);
    color:#1F2937;
}
.card .v { font-weight:800; font-size:1.3rem; direction:ltr; unicode-bidi:isolate; }
/* main save button */
[data-testid="stBaseButton-primary"] { min-height:3.4rem; font-size:1.3rem; font-weight:800; border-radius:14px; }
[data-testid="stBaseButton-primary"] * { color:#fff !important; }
.total-card {
    display:flex; justify-content:space-between; align-items:center; margin:.6rem 0 1rem 0;
    background:#E6F4F1; border-radius:14px; padding:.9rem 1rem; color:#0F4C47; font-weight:800; font-size:1.2rem;
}
.total-card .v { direction:ltr; unicode-bidi:isolate; font-size:1.8rem; }
.debt {
    display:flex; justify-content:space-between; align-items:center; background:#fff;
    border-radius:14px; padding:.8rem 1rem; margin-bottom:.5rem; border-right:6px solid #9CA3AF;
    box-shadow:0 1px 6px rgba(0,0,0,.06); color:#1F2937;
}
.debt.warn { border-right-color:#F59E0B; }
.debt.late { border-right-color:#DC2626; }
.debt .nm { font-weight:800; font-size:1.1rem; }
.debt .meta { color:#6B7280; font-size:.9rem; }
.debt .amt { font-weight:800; font-size:1.25rem; direction:ltr; unicode-bidi:isolate; }
.debt .promise { font-size:.88rem; color:#92400E; margin-top:.2rem; }
.debt .promise.late { color:#B91C1C; font-weight:700; }
.line {
    display:flex; justify-content:space-between; gap:.6rem; padding:.55rem .2rem;
    border-bottom:1px solid #E5E7EB; color:#1F2937;
}
.line small { color:#6B7280; }
.line .amt { text-align:left; direction:ltr; unicode-bidi:isolate; white-space:nowrap; }
.line .plus { color:#B91C1C; font-weight:700; }
.line .minus { color:#047857; font-weight:700; }
/* the section switch: pill buttons instead of radio circles */
[data-testid="stRadio"] [role="radiogroup"] { gap:.5rem; flex-wrap:wrap; }
[data-testid="stRadio"] label {
    background:#fff; border:1px solid #D1D5DB; border-radius:999px; padding:.35rem 1.1rem;
    cursor:pointer;
}
[data-testid="stRadio"] label:has(input:checked) { background:#0F766E; border-color:#0F766E; }
[data-testid="stRadio"] label:has(input:checked) * { color:#fff !important; }
.item.calm { border-right-color:#9CA3AF; }
.item small { color:#6B7280; }
.line .amt.out { color:#B91C1C; font-weight:800; }
.line .amt.low { color:#B45309; font-weight:800; }
.line small.out { color:#B91C1C; }
.line small.low { color:#B45309; }
.kvbox { background:#fff; border-radius:14px; padding:.3rem 1rem; box-shadow:0 1px 6px rgba(0,0,0,.06); margin-bottom:1rem; }
.kv { display:flex; justify-content:space-between; align-items:center; padding:.65rem 0; border-bottom:1px solid #E5E7EB; color:#1F2937; }
.kv:last-child { border-bottom:none; }
.kv .val { direction:ltr; unicode-bidi:isolate; font-weight:800; text-align:left; }
.kv .val small { display:block; font-weight:700; }
.chg.good { color:#047857; } .chg.bad { color:#B91C1C; } .chg.flat { color:#6B7280; }
.hero .chg { color:#fff !important; opacity:.95; direction:ltr; unicode-bidi:isolate; }
.footer { color:#9CA3AF; font-size:.8rem; margin-top:2rem; text-align:center; }
</style>
"""


def apply():
    st.markdown(CSS, unsafe_allow_html=True)
