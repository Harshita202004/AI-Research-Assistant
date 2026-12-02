import hashlib
import html
import os
import uuid
from datetime import datetime

import requests
import streamlit as st
from dotenv import load_dotenv


load_dotenv(override=False)
API = os.getenv("API_BASE_URL", "http://localhost:8000").rstrip("/")
if not API.startswith(("http://", "https://")):
    API = f"http://{API}"
st.set_page_config(page_title="AI Research Assistant", page_icon="✳", layout="wide", initial_sidebar_state="auto")

THEMES = {
    "Dark": {"bg": "#090d18", "bg_glow": "#111932", "surface": "#111827", "surface_2": "#172236", "surface_3": "#1c2940", "ink": "#eef2ff", "muted": "#a0acc3", "subtle": "#8491a8", "line": "#28354c", "accent": "#9a7bff", "accent_2": "#62b8ff", "accent_soft": "#292344", "good": "#66d7a6", "warning": "#f3bd62", "danger": "#ff7c8b", "shadow": "0 16px 44px rgba(0,0,0,.20)", "input": "#101827"},
    "Light": {"bg": "#f5f6fb", "bg_glow": "#eef0ff", "surface": "#ffffff", "surface_2": "#f8f9fd", "surface_3": "#eef1fa", "ink": "#182033", "muted": "#58647b", "subtle": "#657187", "line": "#e0e4ef", "accent": "#6949d7", "accent_2": "#287ac3", "accent_soft": "#f0edff", "good": "#13845c", "warning": "#9b650d", "danger": "#c1394d", "shadow": "0 14px 38px rgba(32,42,76,.08)", "input": "#ffffff"},
}

query_theme = st.query_params.get("theme", "Dark").title()
if "theme_choice" not in st.session_state:
    st.session_state.theme_choice = query_theme if query_theme in THEMES else "Dark"


def sync_theme():
    st.query_params["theme"] = st.session_state.theme_choice.lower()


palette = THEMES[st.session_state.theme_choice]
tokens = ";".join(f"--{key.replace('_', '-')}: {value}" for key, value in palette.items())
st.markdown(f"""
<style>
@import url('https://fonts.googleapis.com/css2?family=DM+Sans:wght@400;500;600;700&family=Manrope:wght@500;600;700;800&display=swap');
:root{{{tokens};--radius:18px;--radius-sm:12px;--focus:0 0 0 3px color-mix(in srgb,var(--accent) 26%,transparent)}}
html,body,[class*="css"],button,input,textarea{{font-family:'DM Sans',Arial,sans-serif;color:var(--ink)}}
body{{background:var(--bg)}}
[data-testid="stAppViewContainer"]{{background:radial-gradient(ellipse at 82% -8%,var(--bg-glow),transparent 31%),var(--bg);color:var(--ink);transition:background-color .22s ease,color .22s ease}}
[data-testid="stHeader"]{{background:transparent}}
.block-container{{max-width:1320px;padding:2.2rem clamp(1rem,4vw,3.5rem) 5rem}}
h1,h2,h3,h4{{font-family:'Manrope',Arial,sans-serif!important;letter-spacing:-.04em;color:var(--ink)!important}}
h1{{font-size:clamp(1.8rem,3.2vw,2.65rem)!important;line-height:1.12!important}}
h2{{font-size:clamp(1.35rem,2.4vw,1.85rem)!important}}
p,li{{color:var(--ink)}}
[data-testid="stSidebar"]{{background:var(--surface);border-right:1px solid var(--line);transition:background-color .22s ease}}
[data-testid="stSidebar"] [data-testid="stVerticalBlock"]{{gap:.55rem}}
[data-testid="stSidebar"] .block-container{{padding:1.3rem 1rem 2rem}}
[data-testid="stSidebar"] [data-testid="stMarkdownContainer"] p{{color:var(--muted)}}
.brand{{display:flex;align-items:center;gap:11px;margin:5px 0 17px;font:800 19px 'Manrope',Arial,sans-serif;letter-spacing:-.04em;color:var(--ink)}}
.brand-mark{{display:grid;place-items:center;width:37px;height:37px;border-radius:12px;background:linear-gradient(145deg,var(--accent),var(--accent-2));color:#fff;font-size:19px;box-shadow:0 7px 20px color-mix(in srgb,var(--accent) 24%,transparent)}}
.brand-name span{{color:var(--accent)}}
.brand-subtitle{{display:block;color:var(--muted);font:500 11px 'DM Sans',Arial,sans-serif;letter-spacing:.03em;margin-top:2px}}
.hero{{position:relative;isolation:isolate;overflow:hidden;background:linear-gradient(112deg,var(--surface) 0%,color-mix(in srgb,var(--accent) 11%,var(--surface)) 56%,color-mix(in srgb,var(--accent-2) 9%,var(--surface)) 100%);border:1px solid var(--line);border-radius:26px;padding:clamp(25px,4vw,46px);margin:3px 0 25px;box-shadow:var(--shadow)}}
.hero:after{{content:'';position:absolute;z-index:-1;width:290px;height:290px;border-radius:50%;right:-110px;top:-145px;background:radial-gradient(circle,color-mix(in srgb,var(--accent) 22%,transparent),transparent 68%);pointer-events:none}}
.hero h1{{font-size:clamp(2rem,4vw,3.25rem)!important;max-width:740px;margin:.15rem 0 .8rem!important}}
.hero p{{color:var(--muted);font-size:1rem;max-width:680px;line-height:1.7;margin:0}}
.eyebrow{{font-size:11px;font-weight:700;letter-spacing:.15em;text-transform:uppercase;color:var(--accent);margin-bottom:11px}}
.page-heading{{margin:4px 0 22px}}
.page-heading p{{color:var(--muted);margin:.35rem 0 0}}
.topbar{{display:flex;align-items:center;justify-content:space-between;gap:16px;background:color-mix(in srgb,var(--surface) 86%,transparent);border:1px solid var(--line);border-radius:15px;padding:11px 15px;margin:0 0 22px;box-shadow:var(--shadow)}}
.topbar-crumb{{font-size:11px;letter-spacing:.08em;text-transform:uppercase;color:var(--muted)}}
.topbar-current{{font:700 14px 'Manrope',Arial,sans-serif;color:var(--ink);margin-top:3px}}
.topbar-badge{{white-space:nowrap}}
[data-testid="stDeployButton"]{{display:none!important}}
.st-key-summary_paper_select [role="combobox"],[data-testid="stSelectbox"] [role="combobox"],[data-testid="stMultiSelect"] [role="combobox"]{{background-color:var(--input)!important;color:var(--ink)!important;-webkit-text-fill-color:var(--ink)!important;border-color:var(--line)!important}}
.st-key-summary_paper_select [role="combobox"] *,[data-testid="stSelectbox"] [role="combobox"] *,[data-testid="stMultiSelect"] [role="combobox"] *{{background-color:transparent!important;color:var(--ink)!important;-webkit-text-fill-color:var(--ink)!important}}
.st-key-summary_paper_select [role="combobox"] input,[data-testid="stSelectbox"] [role="combobox"] input,[data-testid="stMultiSelect"] [role="combobox"] input{{background:transparent!important;color:var(--ink)!important;-webkit-text-fill-color:var(--ink)!important}}
[data-testid="stSelectbox"] [data-baseweb="select"],[data-testid="stMultiSelect"] [data-baseweb="select"],[data-testid="stSelectbox"] [role="button"],[data-testid="stMultiSelect"] [role="button"]{{background:var(--input)!important;color:var(--ink)!important;-webkit-text-fill-color:var(--ink)!important}}
[data-testid="stSelectbox"] [data-baseweb="select"] *,[data-testid="stMultiSelect"] [data-baseweb="select"] *{{color:var(--ink)!important;-webkit-text-fill-color:var(--ink)!important}}
[data-testid="stMultiSelect"] input::placeholder{{color:var(--subtle)!important;-webkit-text-fill-color:var(--subtle)!important;opacity:1!important}}

.st-key-theme_switcher button{{background:linear-gradient(110deg,var(--accent),var(--accent-2))!important;color:#fff!important;-webkit-text-fill-color:#fff!important;border:0!important;border-radius:999px!important;box-shadow:0 8px 22px color-mix(in srgb,var(--accent) 26%,transparent)!important}}
.st-key-theme_switcher button:hover{{filter:brightness(1.08);transform:translateY(-1px)}}
header [data-testid="stToolbar"]{{background:transparent!important;z-index:10000!important}}
button[data-testid="stExpandSidebarButton"],button[data-testid="stSidebarCollapseButton"]{{display:flex!important;align-items:center;justify-content:center;width:42px!important;height:42px!important;border:1px solid var(--line)!important;border-radius:13px!important;background:var(--surface-2)!important;color:var(--ink)!important;box-shadow:var(--shadow)!important;transition:background-color .16s ease,border-color .16s ease,transform .16s ease}}
button[data-testid="stExpandSidebarButton"]:hover,button[data-testid="stSidebarCollapseButton"]:hover{{background:var(--accent-soft)!important;border-color:var(--accent)!important;transform:translateY(-1px)}}
button[data-testid="stExpandSidebarButton"] svg,button[data-testid="stSidebarCollapseButton"] svg{{fill:var(--ink)!important;color:var(--ink)!important}}
[data-testid="stSidebarContent"]{{min-width:0;overflow-x:hidden;overflow-y:auto}}
[data-testid="stSidebar"] [data-testid="stButton"]{{min-width:0}}
[data-testid="stSidebar"] button{{overflow-wrap:anywhere}}
.dashboard-hero{{position:relative;overflow:hidden;display:grid;grid-template-columns:minmax(0,1.6fr) minmax(220px,.7fr);gap:28px;align-items:center;padding:clamp(27px,4vw,48px);border-radius:28px;margin:2px 0 22px;background:linear-gradient(125deg,color-mix(in srgb,var(--accent) 17%,var(--surface)),var(--surface) 56%,color-mix(in srgb,var(--accent-2) 14%,var(--surface)));border:1px solid var(--line);box-shadow:var(--shadow);isolation:isolate}}
.dashboard-hero:after{{content:'';position:absolute;width:340px;height:340px;border-radius:50%;right:14%;top:-240px;background:color-mix(in srgb,var(--accent) 14%,transparent);filter:blur(8px);z-index:-1}}
.dashboard-hero h1{{font-size:clamp(2.1rem,4.7vw,3.6rem)!important;max-width:680px;margin:.1rem 0 .8rem!important}}
.dashboard-hero p{{color:var(--muted);font-size:1rem;line-height:1.7;max-width:650px;margin:0}}
.dashboard-signal{{position:relative;background:color-mix(in srgb,var(--surface) 83%,transparent);border:1px solid var(--line);border-radius:22px;padding:22px;backdrop-filter:blur(12px)}}
.dashboard-signal-label{{font-size:11px;text-transform:uppercase;letter-spacing:.12em;color:var(--muted);font-weight:700}}
.dashboard-signal-value{{font:800 46px 'Manrope',sans-serif;letter-spacing:-.07em;color:var(--ink);margin:8px 0 0}}
.dashboard-signal-note{{font-size:12px;color:var(--muted)}}
.dashboard-stat{{height:100%;position:relative;overflow:hidden;background:var(--surface);border:1px solid var(--line);border-radius:18px;padding:18px 20px;box-shadow:var(--shadow)}}
.dashboard-stat:after{{content:'';position:absolute;right:-24px;bottom:-40px;width:105px;height:105px;border-radius:50%;background:color-mix(in srgb,var(--stat-accent,var(--accent)) 12%,transparent)}}
.dashboard-stat-label{{font-size:12px;color:var(--muted);font-weight:600}}
.dashboard-stat-value{{font:800 30px 'Manrope',sans-serif;color:var(--ink);letter-spacing:-.05em;margin-top:5px}}
.dashboard-stat-icon{{float:right;font-size:20px;color:var(--stat-accent,var(--accent))}}
.dashboard-action{{min-height:184px;display:flex;flex-direction:column;background:var(--surface);border:1px solid var(--line);border-radius:19px;padding:19px;box-shadow:var(--shadow);transition:transform .18s ease,border-color .18s ease}}
.dashboard-action:hover{{transform:translateY(-3px);border-color:color-mix(in srgb,var(--accent) 48%,var(--line))}}
.dashboard-action-icon{{display:grid;place-items:center;width:42px;height:42px;border-radius:14px;color:var(--accent);background:var(--accent-soft);font-size:20px;margin-bottom:17px}}
.recent-paper{{height:100%;background:var(--surface);border:1px solid var(--line);border-radius:17px;padding:17px;box-shadow:var(--shadow)}}
.recent-paper-title{{font:700 15px 'Manrope',sans-serif;color:var(--ink);line-height:1.4;overflow-wrap:anywhere;margin:8px 0 3px}}
.recent-meta{{display:flex;gap:7px;flex-wrap:wrap;margin-top:12px}}
@media(max-width:760px){{.dashboard-hero{{grid-template-columns:1fr;gap:20px}}.dashboard-signal{{max-width:none}}}}
.nav-section{{font-size:10px;font-weight:700;letter-spacing:.14em;color:var(--subtle);margin:24px 0 8px;padding:14px 0 0 5px;border-top:1px solid var(--line)}}
.nav-section-first{{margin-top:5px;padding-top:0;border-top:0}}
.section-title{{font:700 18px 'Manrope',Arial,sans-serif;letter-spacing:-.025em;margin:27px 0 12px;color:var(--ink)}}
.card{{height:100%;background:var(--surface);border:1px solid var(--line);border-radius:var(--radius);padding:21px 22px;box-shadow:var(--shadow);transition:transform .18s ease,border-color .18s ease,background-color .22s ease}}
.card:hover{{border-color:color-mix(in srgb,var(--accent) 38%,var(--line));transform:translateY(-2px)}}
.card-title{{font:700 16px 'Manrope',Arial,sans-serif;letter-spacing:-.02em;color:var(--ink);margin-bottom:5px}}
.card-title{{overflow-wrap:anywhere;word-break:normal}}
.card-copy,.small-muted{{color:var(--muted)!important;font-size:13px;line-height:1.6}}
.label{{font-size:11px;letter-spacing:.1em;text-transform:uppercase;color:var(--subtle);font-weight:700}}
.badge{{display:inline-flex;align-items:center;gap:6px;border:1px solid var(--line);background:var(--surface-2);border-radius:999px;padding:5px 10px;color:var(--muted);font-size:12px;font-weight:600}}
.badge-good{{border-color:color-mix(in srgb,var(--good) 32%,var(--line));color:var(--good);background:color-mix(in srgb,var(--good) 8%,var(--surface))}}
.badge-warning{{border-color:color-mix(in srgb,var(--warning) 32%,var(--line));color:var(--warning)}}
.grounded{{display:flex;align-items:center;gap:9px;background:var(--surface-2);border:1px solid var(--line);border-radius:12px;padding:11px 12px;color:var(--muted);font-size:12px;line-height:1.5}}
.upload-empty-notice{{display:flex;align-items:center;gap:11px;margin:.5rem 0;padding:14px 16px;border:1px solid color-mix(in srgb,var(--accent) 28%,var(--line));border-left:3px solid var(--accent);border-radius:12px;background:var(--surface-2)!important;color:var(--ink)!important;font-size:14px;font-weight:600;line-height:1.55}}
.upload-empty-notice *{{color:var(--ink)!important;-webkit-text-fill-color:var(--ink)!important}}
.upload-empty-notice-icon{{display:grid;place-items:center;flex:0 0 24px;width:24px;height:24px;border-radius:50%;background:var(--accent-soft);color:var(--accent)!important;font-weight:800}}
.upload-empty-notice-icon{{-webkit-text-fill-color:var(--accent)!important}}

.status-dot{{width:8px;height:8px;flex:0 0 8px;border-radius:50%;background:var(--good);box-shadow:0 0 0 4px color-mix(in srgb,var(--good) 12%,transparent)}}
div.stButton>button,div[data-testid="stFormSubmitButton"]>button,div[data-testid="stLinkButton"]>a{{min-height:42px;border-radius:11px;border:1px solid var(--line);background:var(--surface-2);color:var(--ink);font-weight:600;transition:transform .16s ease,border-color .16s ease,background-color .16s ease}}
div.stButton>button:hover,div[data-testid="stFormSubmitButton"]>button:hover,div[data-testid="stLinkButton"]>a:hover{{border-color:var(--accent);color:var(--accent);transform:translateY(-1px)}}
div.stButton>button[kind="primary"],div[data-testid="stFormSubmitButton"]>button[kind="primary"]{{background:linear-gradient(105deg,var(--accent),var(--accent-2))!important;border:0!important;color:#fff!important;-webkit-text-fill-color:#fff!important;opacity:1}}
div.stButton>button:focus-visible,input:focus-visible,textarea:focus-visible{{box-shadow:var(--focus)!important;outline:none!important}}
div.stButton>button[kind="primary"]:hover,div[data-testid="stFormSubmitButton"]>button[kind="primary"]:hover{{color:#fff!important;-webkit-text-fill-color:#fff!important;filter:brightness(1.07)}}
.st-key-theme_switcher button:hover{{color:#fff!important;-webkit-text-fill-color:#fff!important;filter:brightness(1.07);border-color:transparent!important}}
[role="tooltip"],[data-testid="stTooltipContent"],[data-baseweb="tooltip"]{{background:var(--surface-3)!important;color:var(--ink)!important;border:1px solid var(--line)!important;border-radius:10px!important;box-shadow:var(--shadow)!important}}
[role="tooltip"] *,[data-testid="stTooltipContent"] *,[data-baseweb="tooltip"] *{{background-color:transparent!important;color:var(--ink)!important;-webkit-text-fill-color:var(--ink)!important}}
[role="listbox"],[role="menu"],[data-baseweb="popover"],[data-baseweb="menu"]{{background:var(--surface)!important;color:var(--ink)!important;border:1px solid var(--line)!important;box-shadow:var(--shadow)!important}}
[role="option"],[role="menuitem"]{{background:var(--surface)!important;color:var(--ink)!important;-webkit-text-fill-color:var(--ink)!important}}
[role="option"]:hover,[role="option"][aria-selected="true"],[role="option"][data-focused="true"],[role="menuitem"]:hover,[role="menuitem"][aria-selected="true"]{{background:var(--accent-soft)!important;color:var(--ink)!important;-webkit-text-fill-color:var(--ink)!important}}
button:focus-visible,a:focus-visible,[role="button"]:focus-visible,[role="combobox"]:focus-visible,[role="option"]:focus-visible,[role="menuitem"]:focus-visible,input:focus-visible,textarea:focus-visible{{outline:2px solid var(--accent)!important;outline-offset:2px!important;box-shadow:var(--focus)!important}}
[data-testid="stAlert"]{{background:var(--surface-2)!important;color:var(--ink)!important;border:1px solid var(--line)!important}}
[data-testid="stAlert"] [data-testid="stMarkdownContainer"], [data-testid="stAlert"] [data-testid="stMarkdownContainer"] *{{color:var(--ink)!important;-webkit-text-fill-color:var(--ink)!important}}
[data-testid="stExpander"] summary,[data-testid="stExpander"] summary *{{color:var(--ink)!important}}
[data-testid="stChatInput"] textarea,[data-testid="stChatInput"] input{{background:transparent!important;color:var(--ink)!important;-webkit-text-fill-color:var(--ink)!important}}
[data-testid="stChatInput"] textarea::placeholder,[data-testid="stChatInput"] input::placeholder{{color:var(--subtle)!important;-webkit-text-fill-color:var(--subtle)!important;opacity:1}}
[disabled],[aria-disabled="true"]{{opacity:.78}}

[data-testid="stMetric"]{{height:100%;background:var(--surface);border:1px solid var(--line);border-radius:16px;padding:17px 18px;box-shadow:var(--shadow)}}
[data-testid="stMetricLabel"]{{color:var(--muted)}} [data-testid="stMetricValue"]{{color:var(--ink);font-family:'Manrope',sans-serif;font-weight:700}}
[data-testid="stChatMessage"]{{background:var(--surface);border:1px solid var(--line);border-radius:18px;padding:17px 20px;margin:.65rem 0}}
[data-testid="stChatMessage"]:has([data-testid="chatAvatarIcon-user"] ){{background:var(--accent-soft)}}
[data-testid="stChatInput"]{{border:1px solid var(--line);border-radius:16px;background:var(--surface);box-shadow:var(--shadow)}}
[data-testid="stBottom"],[data-testid="stBottom"]>div,.stChatFloatingInputContainer{{background:var(--bg)!important;background-image:none!important}}
[data-testid="stBottom"] [data-testid="stChatInput"],.stChatFloatingInputContainer [data-testid="stChatInput"]{{background:var(--surface)!important}}
[data-testid="stChatInput"]>div{{background:var(--input)!important}}

[data-testid="stFileUploader"]{{background:var(--surface-2);border:1px dashed color-mix(in srgb,var(--accent) 55%,var(--line));border-radius:18px;padding:18px}}
[data-testid="stFileUploader"] section{{background:transparent;color:var(--ink)!important}}
[data-testid="stFileUploader"] button{{background:var(--surface-3)!important;border-color:var(--line)!important;color:var(--ink)!important;-webkit-text-fill-color:var(--ink)!important}}
[data-testid="stFileUploader"] button *{{color:var(--ink)!important;-webkit-text-fill-color:var(--ink)!important;fill:var(--ink)!important}}
[data-testid="stFileUploader"] [data-testid="stFileUploaderDropzoneInstructions"], [data-testid="stFileUploader"] small, [data-testid="stFileUploader"] label{{color:var(--muted)!important;-webkit-text-fill-color:var(--muted)!important}}
[data-testid="stExpander"]{{background:var(--surface);border:1px solid var(--line);border-radius:13px}}
[data-testid="stAlert"],.stAlert{{border-radius:13px;background:var(--surface-2)!important;color:var(--ink)!important;border:1px solid var(--line)!important}}
[data-testid="stAlert"] *, .stAlert *{{color:var(--ink)!important;-webkit-text-fill-color:var(--ink)!important}}
[data-baseweb="input"]>div,[data-baseweb="textarea"]>div,[data-baseweb="select"]>div{{background:var(--input)!important;color:var(--ink)!important;border-color:var(--line)!important;border-radius:11px}}
[data-baseweb="input"] input,[data-baseweb="textarea"] textarea,[data-baseweb="select"] input{{background:transparent!important;color:var(--ink)!important;-webkit-text-fill-color:var(--ink)!important}}
[data-baseweb="select"] *{{color:var(--ink)!important}}
input,textarea{{color:var(--ink)!important;-webkit-text-fill-color:var(--ink)!important}}
input::placeholder,textarea::placeholder,[data-baseweb="select"] input::placeholder{{color:var(--subtle)!important;-webkit-text-fill-color:var(--subtle)!important;opacity:1}}
[data-baseweb="popover"],[data-baseweb="popover"]>div,[data-baseweb="menu"],[role="listbox"]{{background:var(--surface)!important;color:var(--ink)!important;border:1px solid var(--line)!important;box-shadow:var(--shadow)!important}}
[data-baseweb="popover"] [role="option"],[role="listbox"] [role="option"]{{background:var(--surface)!important;color:var(--ink)!important;-webkit-text-fill-color:var(--ink)!important}}
[data-baseweb="popover"] [role="option"]:hover,[role="listbox"] [role="option"]:hover,[data-baseweb="popover"] [role="option"][aria-selected="true"],[role="listbox"] [role="option"][aria-selected="true"]{{background:var(--accent-soft)!important;color:var(--ink)!important;-webkit-text-fill-color:var(--ink)!important}}
[data-baseweb="tag"]{{background:var(--surface-3)!important;color:var(--ink)!important;border:1px solid var(--line)!important}}
[data-baseweb="tag"] *{{color:var(--ink)!important;fill:var(--ink)!important}}
[data-testid="stMultiSelect"] [data-baseweb="tag"]{{background:var(--surface-3)!important;color:var(--ink)!important;border-color:var(--line)!important}}
[data-testid="stMultiSelect"] [data-baseweb="tag"] *{{color:var(--ink)!important;-webkit-text-fill-color:var(--ink)!important;fill:var(--ink)!important}}
[data-testid="stMultiSelect"] [data-tag]{{background-color:var(--surface-3)!important;color:var(--ink)!important;-webkit-text-fill-color:var(--ink)!important;border:1px solid var(--line)!important;border-radius:8px!important}}
[data-testid="stMultiSelect"] [data-tag] *{{background-color:transparent!important;color:var(--ink)!important;-webkit-text-fill-color:var(--ink)!important;fill:var(--ink)!important}}
[data-testid="stMultiSelect"] [data-tag]:hover,[data-testid="stMultiSelect"] [data-tag]:focus-visible{{background-color:var(--accent-soft)!important;color:var(--ink)!important;-webkit-text-fill-color:var(--ink)!important}}

[data-baseweb="select"]:focus-within>div,[data-baseweb="input"]:focus-within>div,[data-baseweb="textarea"]:focus-within>div{{border-color:var(--accent)!important;box-shadow:var(--focus)!important}}
[data-testid="stDataFrame"],table{{max-width:100%}}
[data-testid="stMarkdownContainer"] a{{color:var(--accent);text-underline-offset:3px}}
hr{{border-color:var(--line)}}
[data-testid="stSegmentedControl"]{{background:var(--surface-2);border:1px solid var(--line);border-radius:11px;padding:3px}}
[data-testid="stSegmentedControl"] button{{border-radius:8px!important;color:var(--ink)!important}}
#MainMenu,[data-testid="stMainMenu"],button[aria-label="Main menu"],button[data-testid="stMainMenuButton"]{{display:none!important;visibility:hidden!important}}
.stProgress>div>div>div>div{{background:linear-gradient(90deg,var(--accent),var(--accent-2))}}
@keyframes rise-in{{from{{opacity:0;transform:translateY(7px)}}to{{opacity:1;transform:translateY(0)}}}}
.hero,.card,[data-testid="stMetric"]{{animation:rise-in .35s ease both}}
@media(max-width:960px){{.block-container{{padding:1.45rem clamp(1rem,3vw,2rem) 4rem}}.topbar-badge{{display:none}}[data-testid="stHorizontalBlock"]:has(.dashboard-action)>[data-testid="column"]{{flex:1 1 calc(50% - .65rem)!important;width:calc(50% - .65rem)!important;min-width:calc(50% - .65rem)!important}}}}
@media(max-width:640px){{
  html,body,[data-testid="stAppViewContainer"]{{max-width:100%;overflow-x:hidden}}
  .block-container{{width:100%;max-width:100%;padding:3.55rem .85rem 3.5rem}}
  button[data-testid="stExpandSidebarButton"]{{position:fixed!important;top:.55rem!important;left:.65rem!important;z-index:10002!important}}
  [data-testid="stSidebar"]{{max-width:min(88vw,340px)}}
  [data-testid="stSidebar"] .block-container{{padding:1rem .85rem 1.5rem}}
  .brand{{font-size:17px;margin-bottom:13px}}
  .topbar{{min-width:0;padding:9px 10px;margin-bottom:18px;gap:8px}}
  .topbar-crumb{{font-size:9px;letter-spacing:.05em}}
  .topbar-current{{font-size:13px;overflow-wrap:anywhere}}
  .topbar-badge{{display:none}}
  [data-testid="stHorizontalBlock"]{{flex-wrap:wrap;gap:.65rem}}
  [data-testid="stHorizontalBlock"]>[data-testid="column"]{{flex:1 1 100%!important;width:100%!important;min-width:0!important}}
  [data-testid="stHorizontalBlock"]:has(.st-key-theme_switcher){{flex-wrap:nowrap!important;align-items:center;gap:.5rem}}
  [data-testid="stHorizontalBlock"]:has(.st-key-theme_switcher)>[data-testid="column"]:first-child{{flex:1 1 auto!important;width:auto!important;min-width:0!important}}
  [data-testid="stHorizontalBlock"]:has(.st-key-theme_switcher)>[data-testid="column"]:last-child{{flex:0 0 88px!important;width:88px!important;min-width:88px!important}}
  .st-key-theme_switcher button{{min-height:40px!important;padding:0 .6rem!important;font-size:12px!important;white-space:nowrap}}
  .hero{{padding:23px 19px;margin:0 0 18px;border-radius:20px}}
  .hero h1{{font-size:2rem!important}}
  .dashboard-hero{{grid-template-columns:minmax(0,1fr);padding:22px 18px;border-radius:20px;gap:17px}}
  .dashboard-hero h1{{font-size:2.05rem!important;overflow-wrap:anywhere}}
  .dashboard-signal{{padding:17px;border-radius:17px}}
  .dashboard-signal-value{{font-size:38px}}
  .section-title{{font-size:17px;margin:22px 0 10px}}
  .page-heading{{margin:2px 0 18px}}
  .page-heading h1{{overflow-wrap:anywhere}}
  .card{{height:auto;min-width:0;padding:16px;border-radius:15px}}
  .dashboard-stat{{min-height:92px;padding:14px 16px}}
  .dashboard-action{{min-height:0;padding:16px}}
  .recent-paper{{min-width:0;padding:15px}}
  .recent-paper-title{{overflow-wrap:anywhere;word-break:break-word}}
  [data-testid="stMetric"]{{padding:13px}}
  [data-testid="stChatMessage"]{{padding:13px}}
  [data-testid="stChatInput"]{{margin:0 .2rem}}
  [data-testid="stFileUploader"]{{padding:12px}}
  [data-testid="stFileUploader"] section{{padding:.65rem}}
  [data-testid="stFileUploader"] button,div.stButton>button,div[data-testid="stFormSubmitButton"]>button,div[data-testid="stLinkButton"]>a{{min-height:44px}}
  [data-testid="stDataFrame"],[data-testid="stTable"]{{max-width:100%;overflow-x:auto}}
  .upload-empty-notice{{align-items:flex-start;padding:12px;font-size:13px}}
  [data-testid="stExpander"]{{min-width:0}}
}}
@media(prefers-reduced-motion:reduce){{*,*::before,*::after{{animation-duration:.01ms!important;transition-duration:.01ms!important;scroll-behavior:auto!important}}}}
</style>
""", unsafe_allow_html=True)


def api(method, path, **kwargs):
    try:
        response = requests.request(method, f"{API}{path}", timeout=180, **kwargs)
        response.raise_for_status()
        return response.json()
    except requests.ConnectionError as exc:
        raise RuntimeError(f"Can't reach the API at {API}. Start FastAPI and try again.") from exc
    except requests.Timeout as exc:
        raise RuntimeError("The request timed out. Large papers can take longer to process; retry in a moment.") from exc
    except requests.HTTPError as exc:
        try:
            message = response.json().get("detail", response.text)
        except Exception:
            message = response.text
        raise RuntimeError(str(message)) from exc


def page_heading(title, description, eyebrow="RESEARCH WORKSPACE"):
    st.markdown(f"<div class='page-heading'><div class='eyebrow'>{html.escape(eyebrow)}</div><h1>{html.escape(title)}</h1><p>{html.escape(description)}</p></div>", unsafe_allow_html=True)


def get_documents():
    return api("GET", "/documents")["documents"]


def format_size(size):
    size = max(0, int(size or 0))
    if size < 1024:
        return f"{size} B"
    if size < 1024 * 1024:
        return f"{size / 1024:.1f} KB"
    return f"{size / (1024 * 1024):.1f} MB"


def format_date(value):
    if not value:
        return "Date unavailable"
    try:
        return datetime.fromisoformat(value.replace("Z", "+00:00")).strftime("%b %d, %Y")
    except (ValueError, AttributeError):
        return str(value)[:10]


def source_cards(sources):
    if not sources:
        return
    st.markdown("<div class='section-title'>Sources</div>", unsafe_allow_html=True)
    cols = st.columns(min(2, len(sources)))
    for idx, source in enumerate(sources, 1):
        title = f"[{idx}] {source.get('filename', 'Document')} · page {source.get('page', '?')}"
        with cols[(idx - 1) % len(cols)]:
            st.markdown(f"<div class='card'><div class='label'>SOURCE {idx} · PAGE {html.escape(str(source.get('page', '?')))}</div><div class='card-title' style='margin-top:8px'>{html.escape(str(source.get('filename', 'Document')))}</div><div class='card-copy'>{html.escape(str(source.get('text', ''))[:600])}</div></div>", unsafe_allow_html=True)
            doc_id = source.get("document_id")
            if doc_id:
                st.link_button("Open source PDF ↗", f"{API}/documents/{doc_id}/file#page={source.get('page', 1)}", use_container_width=True)


def render_history(session):
    for message in session.get("messages", []):
        with st.chat_message(message["role"]):
            st.markdown(message["content"])
            if message["role"] == "assistant":
                source_cards(message.get("sources", []))


def documents_panel(documents, show_filter=False):
    if show_filter and documents:
        query, status = st.columns([3, 1])
        search = query.text_input("Search papers", placeholder="Search by title or filename", label_visibility="collapsed")
        status_filter = status.selectbox("Status", ["All statuses", "Indexed", "Processing", "Needs attention"], label_visibility="collapsed")
        state_labels = {"ready": "Indexed", "processing": "Processing", "error": "Needs attention"}
        documents = [doc for doc in documents if search.casefold() in f"{doc.get('filename','')} {doc.get('title') or ''}".casefold() and (status_filter == "All statuses" or state_labels.get(doc.get("status"), doc.get("status")) == status_filter)]
    if not documents:
        if show_filter:
            st.markdown("<div class='card'><div class='card-title'>No matching papers</div><div class='card-copy'>Try a different search or add a paper to your library.</div></div>", unsafe_allow_html=True)
        else:
            st.markdown("<div class='card'><div class='eyebrow'>YOUR LIBRARY</div><div class='card-title'>Your AI Research Assistant is ready</div><div class='card-copy'>Upload a paper to create your first searchable, source-grounded workspace.</div></div>", unsafe_allow_html=True)
            if st.button("Upload your first paper", type="primary", key="empty_upload_action"):
                st.session_state.workspace_page = "Upload Papers"
                st.rerun()
        return
    for doc in documents:
        state = doc.get("status", "unknown")
        status_class = "badge-good" if state == "ready" else "badge-warning" if state in {"error", "processing"} else ""
        state_label = {"ready": "Indexed", "processing": "Processing", "error": "Needs attention"}.get(state, state.title())
        title = html.escape(str(doc.get("title") or doc.get("filename", "Untitled paper")))
        filename = html.escape(str(doc.get("filename", "Document")))
        st.markdown(f"<div class='card' style='margin:9px 0;padding:18px 21px'><div style='display:flex;align-items:flex-start;justify-content:space-between;gap:16px;flex-wrap:wrap'><div style='min-width:220px;flex:1'><div class='card-title'>{title}</div><div class='card-copy'>{filename}</div><div style='display:flex;gap:8px;flex-wrap:wrap;margin-top:12px'><span class='badge {status_class}'>{state_label}</span><span class='badge'>{doc.get('page_count',0)} pages</span><span class='badge'>{format_size(doc.get('file_size_bytes'))}</span><span class='badge'>{format_date(doc.get('created_at'))}</span></div></div></div></div>", unsafe_allow_html=True)
        action, delete = st.columns([5, 1])
        with action:
            if state == "ready":
                st.link_button("Open paper ↗", f"{API}/documents/{doc['id']}/file", key=f"open_paper_{doc['id']}")
        with delete:
            if st.button("Remove", key=f"del_{doc['id']}"):
                try:
                    api("DELETE", f"/documents/{doc['id']}")
                    st.toast("Paper removed from your library.")
                    st.rerun()
                except RuntimeError as exc:
                    st.error(str(exc))
        if doc.get("error"):
            st.error(doc["error"])


if "session_id" not in st.session_state:
    st.session_state.session_id = str(uuid.uuid4())
if "active_session" not in st.session_state:
    st.session_state.active_session = None
if "workspace_page" not in st.session_state:
    st.session_state.workspace_page = "Dashboard"
if st.session_state.get("_navigate_to_library", False):
    st.session_state.workspace_page = "Paper Library"
    st.session_state._navigate_to_library = False

try:
    docs = get_documents()
    api_available = True
except RuntimeError as exc:
    docs = []
    api_available = False
    api_error = str(exc)
ready_docs = [doc for doc in docs if doc.get("status") == "ready"]

NAV = {
    "Dashboard": "⌂", "Upload Papers": "↑", "Paper Library": "▤", "AI Summary": "✦",
    "Ask AI": "◉", "Compare Papers": "⇄", "Research Gaps": "⌕", "Chat History": "◷",
}
NAV_GROUPS = {
    "WORKSPACE": ["Dashboard", "Upload Papers", "Paper Library"],
    "AI TOOLS": ["AI Summary", "Ask AI", "Compare Papers", "Research Gaps"],
    "HISTORY": ["Chat History"],
}

with st.sidebar:
    st.markdown("<div class='brand'><div class='brand-mark'>AI</div><div class='brand-name'>AI Research<span class='brand-subtitle'>Assistant · evidence workspace</span></div></div>", unsafe_allow_html=True)
    for group_index, (group_name, group_pages) in enumerate(NAV_GROUPS.items()):
        group_class = 'nav-section nav-section-first' if group_index == 0 else 'nav-section'
        st.markdown(f"<div class='{group_class}'>{group_name}</div>", unsafe_allow_html=True)
        for nav_page in group_pages:
            nav_icon = NAV[nav_page]
            if st.button(f"{nav_icon}   {nav_page}", key=f"nav_{nav_page}", use_container_width=True, type="primary" if st.session_state.workspace_page == nav_page else "secondary"):
                st.session_state.workspace_page = nav_page
                st.rerun()
    page = st.session_state.workspace_page
    if st.button("＋   Start a new chat", use_container_width=True, type="primary"):
        st.session_state.session_id = str(uuid.uuid4())
        st.session_state.active_session = None
        st.session_state.workspace_page = "Ask AI"
        st.rerun()

if not api_available:
    st.error(api_error)

top_left, top_theme = st.columns([7, 1.2], vertical_alignment="center")
with top_left:
    st.markdown(f"<div class='topbar'><div><div class='topbar-crumb'>AI Research Assistant · Workspace</div><div class='topbar-current'>{NAV[page]} &nbsp; {html.escape(page)}</div></div><span class='badge topbar-badge'>GEMINI · GROUNDED RAG</span></div>", unsafe_allow_html=True)
with top_theme:
    theme_label = "☼ Light" if st.session_state.theme_choice == "Dark" else "◐ Dark"
    next_theme = "Light" if st.session_state.theme_choice == "Dark" else "Dark"
    with st.container(key="theme_switcher"):
        if st.button(theme_label, key="theme_toggle", type="secondary", help=f"Switch the entire workspace to {next_theme.lower()} mode", use_container_width=True):
            st.session_state.theme_choice = next_theme
            sync_theme()
            st.rerun()


def upload_panel():
    st.markdown("<div class='card'><div class='eyebrow'>PDF INGESTION</div><div class='card-title'>Bring your papers into the workspace</div><div class='card-copy'>Files are checked, extracted page by page, and indexed for source-grounded search.</div></div>", unsafe_allow_html=True)
    try:
        usage = api("GET", "/usage/embeddings")
        st.caption(f"Gemini embedding budget · {usage['requests_last_24h']:,}/{usage['rpd_limit']:,} requests in the last 24 hours · paced at up to {usage['rpm_limit']} RPM")
    except RuntimeError as exc:
        st.warning(f"Embedding usage is unavailable: {exc}")
    uploads = st.file_uploader("Drop PDF files here or browse", type=["pdf"], accept_multiple_files=True, label_visibility="collapsed")
    if not uploads:
        st.markdown("<div class='upload-empty-notice' role='status'><span class='upload-empty-notice-icon' aria-hidden='true'>i</span><span>Select one or more PDFs to begin. Indexing starts as soon as Streamlit receives each file.</span></div>", unsafe_allow_html=True)
        return
    payloads = []
    valid = True
    signature_hash = hashlib.sha256()
    st.markdown("<div class='section-title'>Files ready to index</div>", unsafe_allow_html=True)
    for uploaded in uploads:
        data = uploaded.getvalue()
        reported = getattr(uploaded, "size", len(data))
        st.markdown(f"<div class='card' style='margin:7px 0;padding:13px 16px'><b>{html.escape(uploaded.name)}</b><div class='card-copy'>Streamlit received {len(data):,} bytes · {format_size(len(data))}</div></div>", unsafe_allow_html=True)
        signature_hash.update(uploaded.name.encode("utf-8", errors="replace"))
        signature_hash.update(len(data).to_bytes(8, "big"))
        signature_hash.update(hashlib.sha256(data).digest())
        if not data:
            st.error(f"{uploaded.name}: received 0 bytes. Check the local PDF and select it again.")
            valid = False
        elif reported != len(data):
            st.error(f"{uploaded.name}: Streamlit reports {reported:,} bytes but read {len(data):,} bytes. Re-select the file.")
            valid = False
        elif not data.startswith(b"%PDF-"):
            st.error(f"{uploaded.name}: the selected file does not have a valid PDF signature.")
            valid = False
        else:
            payloads.append((uploaded.name, data))
    if not valid:
        return
    signature = signature_hash.hexdigest()
    previous = st.session_state.get("last_upload_signature") == signature
    previous_result = st.session_state.get("last_upload_result") if previous else None
    if previous_result:
        show_upload_results(previous_result)
    has_errors = previous_result and any(item.get("status") in {"error", "rejected"} for item in previous_result.get("results", []))
    if previous and not has_errors:
        st.info("These exact files have already been sent. Clear the selection to choose other papers.")
        return
    should_upload = not previous
    if previous and has_errors:
        should_upload = st.button("Retry indexing", type="primary")
    if should_upload:
        try:
            with st.status("Indexing selected papers…", expanded=True) as progress:
                progress.write("PDFs are sent to FastAPI sequentially. Gemini embeds text chunks in batches.")
                prior_by_name = {item.get("filename"): item for item in (previous_result or {}).get("results", [])}
                results = []
                file_progress = st.progress(0, text="Waiting for FastAPI")
                for index, (name, data) in enumerate(payloads, start=1):
                    old = prior_by_name.get(name)
                    if old and old.get("status") in {"ready", "duplicate"}:
                        results.append(old)
                        progress.write(f"{name}: previously completed in this upload session.")
                        file_progress.progress(index / len(payloads), text=f"{index}/{len(payloads)} files complete")
                        continue
                    progress.write(f"{name}: sending {len(data):,} bytes to {API} for extraction and indexing…")
                    try:
                        response = api("POST", "/upload", files=[("files", (name, data, "application/pdf"))])
                        item = (response.get("results") or [{}])[0]
                        if not item:
                            item = {"filename": name, "status": "error", "received_bytes": 0, "error": "FastAPI returned no upload result."}
                    except RuntimeError as exc:
                        item = {"filename": name, "status": "error", "received_bytes": 0, "error": str(exc)}
                    results.append(item)
                    received = item.get("received_bytes", 0)
                    if item.get("status") == "ready":
                        progress.write(f"{name}: backend received {received:,} bytes, extracted {item.get('page_count', 0)} pages, and confirmed {item.get('chunk_count', 0)} stored chunks ({item.get('embedded_chunks', 0)} new, {item.get('reused_chunks', 0)} reused).")
                    elif item.get("status") == "duplicate":
                        progress.write(f"{name}: backend received {received:,} bytes; this paper is already indexed.")
                    else:
                        progress.write(f"{name}: {item.get('error', 'indexing failed')}.")
                    file_progress.progress(index / len(payloads), text=f"{index}/{len(payloads)} files complete")
                result = {"results": results}
                st.session_state.last_upload_signature = signature
                st.session_state.last_upload_result = result
                successful = any(item.get("status") in {"ready", "duplicate"} for item in results)
                all_successful = all(item.get("status") in {"ready", "duplicate"} for item in results)
                progress.update(label="All papers indexed" if all_successful else "Some papers need attention", state="complete" if all_successful else "error")
            show_upload_results(result)
            if successful:
                st.session_state._navigate_to_library = True
                st.session_state._show_upload_results = True
                st.rerun()
        except RuntimeError as exc:
            st.error(str(exc))


def show_upload_results(result):
    for item in result.get("results", []):
        name = item.get("filename", "Uploaded file")
        if item.get("status") == "ready":
            st.success(f"{name} indexed · {format_size(item.get('received_bytes'))} · {item.get('page_count', 0)} pages · {item.get('chunk_count', 0)} chunks")
        elif item.get("status") == "duplicate":
            st.info(f"{name} is already indexed.")
        else:
            st.error(f"{name}: {item.get('error', item.get('status', 'Upload failed'))}")


def ask_library():
    if not ready_docs:
        st.markdown("<div class='card'><div class='card-title'>Your sources are waiting</div><div class='card-copy'>Index a paper to start an evidence-backed conversation.</div></div>", unsafe_allow_html=True)
        if st.button("Upload a paper", type="primary"):
            st.session_state.workspace_page = "Upload Papers"
            st.rerun()
        return
    if st.session_state.active_session:
        try:
            sessions = api("GET", "/history")["sessions"]
            session = next((item for item in sessions if item["id"] == st.session_state.active_session), None)
            if session:
                render_history(session)
        except RuntimeError as exc:
            st.error(str(exc))
    else:
        st.markdown("<div class='grounded'><span class='status-dot'></span><span>Ask about methods, datasets, results, or limitations. Answers include page-level evidence from your library.</span></div>", unsafe_allow_html=True)
    question = st.chat_input("Ask a question about your papers…")
    if question:
        with st.chat_message("user"):
            st.markdown(question)
        with st.chat_message("assistant"):
            try:
                with st.spinner("Retrieving evidence from your papers…"):
                    answer = api("POST", "/ask", json={"question": question, "session_id": st.session_state.session_id})
                st.markdown(answer["answer"])
                source_cards(answer.get("sources", []))
                st.session_state.active_session = answer["session_id"]
            except RuntimeError as exc:
                st.error(str(exc))


if page == "Dashboard":
    try:
        sessions = api("GET", "/history")["sessions"]
    except RuntimeError:
        sessions = []
    st.markdown(f"<section class='dashboard-hero'><div><div class='eyebrow'>A CLEARER VIEW OF YOUR RESEARCH</div><h1>Find the signal across your papers.</h1><p>Your studies, connected in one evidence workspace. Summarize the details, compare findings, and ask questions with answers grounded in your sources.</p></div><div class='dashboard-signal'><div class='dashboard-signal-label'>Indexed and ready</div><div class='dashboard-signal-value'>{len(ready_docs):02d}</div><div class='dashboard-signal-note'>papers available for grounded analysis</div></div></section>", unsafe_allow_html=True)
    stats = [("Papers in library", len(docs), "▤", "var(--accent)"), ("Indexed papers", len(ready_docs), "✦", "var(--good)"), ("Research conversations", len(sessions), "◉", "var(--accent-2)")]
    metric_cols = st.columns(3, gap="medium")
    for col, (label, value, icon, accent) in zip(metric_cols, stats):
        with col:
            st.markdown(f"<div class='dashboard-stat' style='--stat-accent:{accent}'><span class='dashboard-stat-icon'>{icon}</span><div class='dashboard-stat-label'>{label}</div><div class='dashboard-stat-value'>{value:,}</div></div>", unsafe_allow_html=True)
    st.markdown("<div class='section-title'>Choose your next move</div>", unsafe_allow_html=True)
    actions = [("↑", "Add papers", "Bring new studies into your searchable library.", "Upload Papers"), ("◉", "Ask your library", "Get source-grounded answers with page citations.", "Ask AI"), ("✦", "Summarize a study", "Turn a dense paper into a structured overview.", "AI Summary"), ("⇄", "Compare research", "See methods and findings side by side.", "Compare Papers")]
    cols = st.columns(4, gap="medium")
    for col, (icon, title, copy, destination) in zip(cols, actions):
        with col:
            st.markdown(f"<div class='dashboard-action'><div class='dashboard-action-icon'>{icon}</div><div class='card-title'>{title}</div><div class='card-copy'>{copy}</div></div>", unsafe_allow_html=True)
            if st.button(f"Open {title} →", key=f"quick_{destination}", use_container_width=True):
                st.session_state.workspace_page = destination
                st.rerun()
    st.markdown("<div class='section-title'>Recently added</div>", unsafe_allow_html=True)
    recent = docs[:4]
    if not recent:
        documents_panel([])
    else:
        recent_cols = st.columns(min(2, len(recent)), gap="medium")
        for index, doc in enumerate(recent):
            with recent_cols[index % len(recent_cols)]:
                state = doc.get("status", "unknown")
                state_class = "badge-good" if state == "ready" else "badge-warning" if state in {"processing", "error"} else ""
                state_label = {"ready": "Indexed", "processing": "Processing", "error": "Needs attention"}.get(state, state.title())
                title = html.escape(str(doc.get("title") or doc.get("filename", "Untitled paper")))
                filename = html.escape(str(doc.get("filename", "Document")))
                st.markdown(f"<div class='recent-paper'><span class='badge {state_class}'>{state_label}</span><div class='recent-paper-title'>{title}</div><div class='card-copy'>{filename}</div><div class='recent-meta'><span class='badge'>{doc.get('page_count',0)} pages</span><span class='badge'>{format_size(doc.get('file_size_bytes'))}</span><span class='badge'>{format_date(doc.get('created_at'))}</span></div></div>", unsafe_allow_html=True)
                if state == "ready":
                    st.link_button("Open paper ↗", f"{API}/documents/{doc['id']}/file", use_container_width=True)

elif page == "Upload Papers":
    page_heading("Upload papers", "Add research papers to your searchable, citation-aware workspace.", "BUILD YOUR LIBRARY")
    upload_panel()

elif page == "Paper Library":
    page_heading("Paper library", f"{len(ready_docs)} indexed papers, ready for summaries, comparisons, and grounded questions.", "YOUR COLLECTION")
    if st.session_state.pop("_show_upload_results", False):
        show_upload_results(st.session_state.get("last_upload_result", {}))
    documents_panel(docs, show_filter=True)

elif page == "AI Summary":
    page_heading("AI paper summary", "A structured overview built from retrieved passages in the selected paper.", "SYNTHESIZE EVIDENCE")
    if not ready_docs:
        st.info("Upload and index a PDF to generate a summary.")
    else:
        with st.container(key="summary_paper_select"):
            chosen = st.selectbox("Choose a paper", ready_docs, format_func=lambda doc: doc.get("title") or doc["filename"], index=None, placeholder="Select a document")
        if chosen and st.button("Generate structured summary", type="primary"):
            try:
                with st.spinner("Retrieving evidence and drafting the summary…"):
                    result = api("POST", "/summarize", json={"document_id": chosen["id"]})
                st.markdown(f"<div class='card'><div class='eyebrow'>STRUCTURED OVERVIEW</div><div class='card-title'>{html.escape(str(chosen.get('title') or chosen['filename']))}</div></div>", unsafe_allow_html=True)
                st.markdown(result["summary"])
                source_cards(result.get("sources", []))
            except RuntimeError as exc:
                st.error(str(exc))

elif page == "Ask AI":
    page_heading("Ask AI", "Explore your library through questions grounded in the papers you have indexed.", "EVIDENCE-BASED CHAT")
    ask_library()

elif page in ("Compare Papers", "Research Gaps"):
    is_compare = page == "Compare Papers"
    page_heading("Compare papers" if is_compare else "Research gaps", "Review paper-supported evidence and research directions with page-linked sources." if not is_compare else "Compare study design, methods, datasets, results, and limitations across papers.", "CROSS-PAPER ANALYSIS" if is_compare else "DISCOVER OPPORTUNITIES")
    min_count = 2 if is_compare else 1
    if len(ready_docs) < min_count:
        st.info(f"Index at least {min_count} paper{'s' if min_count > 1 else ''} to use this workspace.")
    else:
        selected = st.multiselect("Select indexed papers", ready_docs, format_func=lambda doc: doc.get("title") or doc["filename"], max_selections=10, placeholder="Choose papers from your library")
        label = "Compare selected papers" if is_compare else "Analyze research gaps"
        if st.button(label, type="primary", disabled=len(selected) < min_count):
            try:
                endpoint = "/compare" if is_compare else "/research-gaps"
                with st.spinner("Retrieving evidence and analyzing selected papers…"):
                    result = api("POST", endpoint, json={"document_ids": [doc["id"] for doc in selected]})
                if not is_compare:
                    st.markdown("<div class='grounded'><span class='status-dot'></span><span>Paper-supported observations are grounded in citations. Suggested directions are AI-generated research opportunities.</span></div>", unsafe_allow_html=True)
                st.markdown(result.get("comparison", result.get("analysis")))
                source_cards(result.get("sources", []))
            except RuntimeError as exc:
                st.error(str(exc))

elif page == "Chat History":
    page_heading("Chat history", "Return to previous questions, answers, and their cited sources.", "RESEARCH THREADS")
    try:
        sessions = api("GET", "/history")["sessions"]
        if not sessions:
            st.markdown("<div class='card'><div class='card-title'>No conversations yet</div><div class='card-copy'>Your saved research chats will show up here after your first question.</div></div>", unsafe_allow_html=True)
        for session in sessions:
            col, action = st.columns([5, 1])
            with col:
                title = session.get("title") or "Research conversation"
                st.markdown(f"<div class='card' style='padding:15px 18px;margin:5px 0'><div class='card-title'>{html.escape(title)}</div><div class='card-copy'>Updated {format_date(session.get('updated_at'))} · {len(session.get('messages', []))} messages</div></div>", unsafe_allow_html=True)
            with action:
                if st.button("Open", key=f"open_{session['id']}", use_container_width=True):
                    st.session_state.active_session = session["id"]
                    st.session_state.session_id = session["id"]
                    st.session_state.history_session = session
            if st.session_state.get("history_session", {}).get("id") == session["id"]:
                with st.expander("Conversation and citations", expanded=True):
                    render_history(session)
    except RuntimeError as exc:
        st.error(str(exc))
