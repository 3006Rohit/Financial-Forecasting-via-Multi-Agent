"""
dashboard/styles.py
==============================================================================
Custom CSS for the Streamlit dashboard.
Dark theme with Bloomberg/TradingView-inspired design.
==============================================================================
"""

DARK_THEME_CSS = """
<style>
/* ── Import Fonts ── */
@import url('https://fonts.googleapis.com/css2?family=Inter:wght@300;400;500;600;700&family=JetBrains+Mono:wght@400;600&display=swap');

/* ── Root Variables ── */
:root {
    --bg-primary:     #0a0e1a;
    --bg-secondary:   #0f1629;
    --bg-card:        #131d35;
    --bg-card-hover:  #1a2540;
    --bg-sidebar:     #0c1220;
    --accent-blue:    #1e90ff;
    --accent-green:   #00d4aa;
    --accent-red:     #ff4757;
    --accent-yellow:  #ffd32a;
    --accent-purple:  #a55eea;
    --text-primary:   #e8eaf6;
    --text-secondary: #8892b0;
    --text-muted:     #4a5568;
    --border-color:   #1e2d4d;
    --bull-color:     #00d4aa;
    --bear-color:     #ff4757;
    --neutral-color:  #ffd32a;
    --gold:           #ffd700;
    --font-main:      'Inter', sans-serif;
    --font-mono:      'JetBrains Mono', monospace;
}

/* ── Base ── */
.stApp {
    background-color: var(--bg-primary) !important;
    font-family: var(--font-main) !important;
    color: var(--text-primary) !important;
}

/* ── Sidebar ── */
section[data-testid="stSidebar"] {
    background: var(--bg-sidebar) !important;
    border-right: 1px solid var(--border-color) !important;
}
section[data-testid="stSidebar"] .stMarkdown,
section[data-testid="stSidebar"] label,
section[data-testid="stSidebar"] p {
    color: var(--text-primary) !important;
}

/* ── Hide Streamlit Branding ── */
#MainMenu, footer, header { visibility: hidden; }

/* ── Tabs ── */
.stTabs [data-baseweb="tab-list"] {
    background: var(--bg-secondary) !important;
    border-bottom: 2px solid var(--border-color) !important;
    gap: 4px;
}
.stTabs [data-baseweb="tab"] {
    background: transparent !important;
    color: var(--text-secondary) !important;
    border-radius: 8px 8px 0 0 !important;
    font-weight: 500 !important;
    padding: 10px 20px !important;
    transition: all 0.2s ease !important;
}
.stTabs [aria-selected="true"] {
    background: var(--bg-card) !important;
    color: var(--accent-blue) !important;
    border-bottom: 2px solid var(--accent-blue) !important;
}

/* ── KPI Cards ── */
.kpi-card {
    background: var(--bg-card);
    border: 1px solid var(--border-color);
    border-radius: 12px;
    padding: 18px 20px;
    transition: all 0.3s ease;
    position: relative;
    overflow: hidden;
}
.kpi-card::before {
    content: '';
    position: absolute;
    top: 0; left: 0;
    width: 3px; height: 100%;
    background: var(--accent-blue);
    border-radius: 12px 0 0 12px;
}
.kpi-card:hover {
    border-color: var(--accent-blue);
    transform: translateY(-2px);
    box-shadow: 0 8px 25px rgba(30, 144, 255, 0.15);
}
.kpi-label {
    font-size: 11px;
    font-weight: 600;
    letter-spacing: 1.2px;
    text-transform: uppercase;
    color: var(--text-secondary);
    margin-bottom: 6px;
}
.kpi-value {
    font-size: 24px;
    font-weight: 700;
    color: var(--text-primary);
    font-family: var(--font-mono);
    line-height: 1.1;
}
.kpi-change {
    font-size: 12px;
    font-weight: 500;
    margin-top: 4px;
}
.kpi-change.positive { color: var(--bull-color); }
.kpi-change.negative { color: var(--bear-color); }

/* ── Agent Cards ── */
.agent-card {
    background: var(--bg-card);
    border: 1px solid var(--border-color);
    border-radius: 16px;
    padding: 20px;
    height: 100%;
    transition: all 0.3s ease;
}
.agent-card.bull { border-top: 3px solid var(--bull-color); }
.agent-card.bear { border-top: 3px solid var(--bear-color); }
.agent-card.neutral { border-top: 3px solid var(--neutral-color); }
.agent-card:hover { box-shadow: 0 8px 30px rgba(0,0,0,0.3); }

.agent-header {
    display: flex; align-items: center; gap: 10px;
    margin-bottom: 14px;
}
.agent-avatar {
    width: 40px; height: 40px;
    border-radius: 50%;
    display: flex; align-items: center; justify-content: center;
    font-size: 18px; font-weight: bold;
}
.agent-avatar.bull { background: rgba(0, 212, 170, 0.2); }
.agent-avatar.bear { background: rgba(255, 71, 87, 0.2); }
.agent-avatar.neutral { background: rgba(255, 211, 42, 0.2); }

.agent-name { font-weight: 700; font-size: 16px; }
.bull .agent-name { color: var(--bull-color); }
.bear .agent-name { color: var(--bear-color); }
.neutral .agent-name { color: var(--neutral-color); }

.score-badge {
    display: inline-block;
    padding: 4px 12px;
    border-radius: 20px;
    font-size: 13px;
    font-weight: 700;
    font-family: var(--font-mono);
}

/* ── Signal Banner ── */
.signal-banner {
    background: var(--bg-card);
    border: 2px solid;
    border-radius: 20px;
    padding: 30px;
    text-align: center;
    transition: all 0.3s ease;
    position: relative;
    overflow: hidden;
}
.signal-banner::after {
    content: '';
    position: absolute;
    inset: 0;
    background: radial-gradient(ellipse at center, rgba(255,255,255,0.03) 0%, transparent 70%);
}
.signal-text {
    font-size: 42px;
    font-weight: 900;
    letter-spacing: 3px;
    text-transform: uppercase;
    margin-bottom: 8px;
}
.signal-score {
    font-size: 18px;
    font-family: var(--font-mono);
    color: var(--text-secondary);
}

/* ── News Cards ── */
.news-card {
    background: var(--bg-card);
    border: 1px solid var(--border-color);
    border-radius: 12px;
    padding: 16px 18px;
    margin-bottom: 10px;
    transition: all 0.2s ease;
    cursor: pointer;
}
.news-card:hover {
    border-color: var(--accent-blue);
    background: var(--bg-card-hover);
}
.news-title {
    font-size: 14px;
    font-weight: 600;
    color: var(--text-primary);
    line-height: 1.4;
    margin-bottom: 8px;
}
.news-meta {
    display: flex; align-items: center; gap: 12px;
    font-size: 11px;
    color: var(--text-muted);
}
.sentiment-pill {
    display: inline-block;
    padding: 2px 8px;
    border-radius: 10px;
    font-size: 10px;
    font-weight: 700;
    letter-spacing: 0.5px;
}
.sentiment-pill.POSITIVE { background: rgba(0,212,170,0.2); color: var(--bull-color); }
.sentiment-pill.NEGATIVE { background: rgba(255,71,87,0.2); color: var(--bear-color); }
.sentiment-pill.NEUTRAL  { background: rgba(255,211,42,0.2); color: var(--neutral-color); }

/* ── Indicator Cards ── */
.indicator-grid {
    display: grid;
    grid-template-columns: repeat(auto-fill, minmax(180px, 1fr));
    gap: 10px;
}
.indicator-card {
    background: var(--bg-card);
    border: 1px solid var(--border-color);
    border-radius: 10px;
    padding: 12px 14px;
    transition: all 0.2s ease;
}
.indicator-card:hover { transform: translateY(-2px); }
.indicator-name { font-size: 10px; font-weight: 600; color: var(--text-secondary); text-transform: uppercase; letter-spacing: 0.8px; }
.indicator-value { font-size: 16px; font-weight: 700; font-family: var(--font-mono); margin: 4px 0; }
.indicator-signal { font-size: 10px; font-weight: 700; letter-spacing: 0.5px; }

/* ── Metric Cards ── */
.metric-card {
    background: var(--bg-card);
    border: 1px solid var(--border-color);
    border-radius: 10px;
    padding: 14px 16px;
    transition: all 0.2s ease;
}
.metric-card:hover { border-color: var(--accent-blue); }
.metric-label { font-size: 11px; color: var(--text-muted); text-transform: uppercase; letter-spacing: 0.8px; }
.metric-value { font-size: 18px; font-weight: 700; font-family: var(--font-mono); color: var(--text-primary); margin-top: 4px; }

/* ── Debate Transcript ── */
.debate-round {
    background: var(--bg-secondary);
    border: 1px solid var(--border-color);
    border-radius: 12px;
    padding: 16px;
    margin-bottom: 12px;
}
.round-header {
    font-size: 12px;
    font-weight: 700;
    letter-spacing: 1px;
    text-transform: uppercase;
    color: var(--accent-blue);
    margin-bottom: 10px;
    padding-bottom: 8px;
    border-bottom: 1px solid var(--border-color);
}
.agent-message {
    background: var(--bg-card);
    border-radius: 8px;
    padding: 12px 14px;
    margin-bottom: 8px;
}

/* ── Progress Bars ── */
.progress-wrapper {
    background: var(--bg-secondary);
    border-radius: 100px;
    height: 8px;
    overflow: hidden;
}
.progress-fill {
    height: 100%;
    border-radius: 100px;
    transition: width 0.5s ease;
}

/* ── Scrollbar ── */
::-webkit-scrollbar { width: 6px; }
::-webkit-scrollbar-track { background: var(--bg-primary); }
::-webkit-scrollbar-thumb { background: var(--border-color); border-radius: 3px; }
::-webkit-scrollbar-thumb:hover { background: var(--text-muted); }

/* ── Button Overrides ── */
.stButton button {
    background: linear-gradient(135deg, var(--accent-blue), #6c5ce7) !important;
    color: white !important;
    border: none !important;
    border-radius: 8px !important;
    font-weight: 600 !important;
    font-family: var(--font-main) !important;
    transition: all 0.3s ease !important;
}
.stButton button:hover {
    transform: translateY(-1px) !important;
    box-shadow: 0 4px 15px rgba(30, 144, 255, 0.4) !important;
}

/* ── Select/Input ── */
.stSelectbox > div > div,
.stTextInput > div > div > input {
    background: var(--bg-card) !important;
    border: 1px solid var(--border-color) !important;
    color: var(--text-primary) !important;
    border-radius: 8px !important;
}

/* ── Expander ── */
.streamlit-expanderHeader {
    background: var(--bg-card) !important;
    border: 1px solid var(--border-color) !important;
    border-radius: 8px !important;
    color: var(--text-primary) !important;
    font-weight: 600 !important;
}

/* ── Divider ── */
hr { border-color: var(--border-color) !important; }

/* ── Animation ── */
@keyframes pulse-green {
    0%, 100% { opacity: 1; }
    50% { opacity: 0.5; }
}
.live-dot {
    width: 8px; height: 8px;
    background: var(--bull-color);
    border-radius: 50%;
    display: inline-block;
    animation: pulse-green 2s infinite;
    margin-right: 6px;
}

/* ── Toast-like banner ── */
.stAlert {
    background: var(--bg-card) !important;
    border: 1px solid var(--border-color) !important;
    border-radius: 10px !important;
}
</style>
"""


def inject_css() -> str:
    """Return the full CSS string for injection into the Streamlit page."""
    return DARK_THEME_CSS
