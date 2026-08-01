"""
reports/report_generator.py
==============================================================================
Generates HTML reports from DebateResult objects.

The HTML report includes:
  - Company overview
  - Price and technical summary
  - Fundamental KPIs
  - Agent debate summary
  - Final recommendation

Saved to: reports_output/{ticker}_{timestamp}.html
==============================================================================
"""

from __future__ import annotations

import dataclasses
from datetime import datetime, timezone
from pathlib import Path
from typing import Any, Dict, Optional

from config.config import settings
from utils.helpers import format_large_number, format_number, signal_to_color
from utils.logger import get_logger

logger = get_logger(__name__)

HTML_TEMPLATE = """<!DOCTYPE html>
<html lang="en">
<head>
<meta charset="UTF-8">
<meta name="viewport" content="width=device-width, initial-scale=1.0">
<title>AI Analysis Report — {ticker}</title>
<style>
* {{ box-sizing: border-box; margin: 0; padding: 0; }}
body {{ background: #0a0e1a; color: #e8eaf6; font-family: 'Segoe UI', system-ui, sans-serif; padding: 30px; }}
.report-header {{ background: linear-gradient(135deg, #0f1629, #1a2540); border: 1px solid #1e2d4d; border-radius: 16px; padding: 30px; margin-bottom: 24px; }}
.ticker {{ font-size: 42px; font-weight: 900; color: #1e90ff; }}
.company {{ font-size: 20px; color: #c8d6e5; margin: 6px 0; }}
.generated {{ font-size: 12px; color: #4a5568; }}
.signal-box {{ background: {signal_color}22; border: 2px solid {signal_color}; border-radius: 12px; padding: 20px; text-align: center; margin: 20px 0; }}
.signal-label {{ font-size: 36px; font-weight: 900; color: {signal_color}; }}
.score {{ font-size: 16px; color: #8892b0; margin-top: 6px; }}
.section {{ background: #131d35; border: 1px solid #1e2d4d; border-radius: 12px; padding: 24px; margin-bottom: 20px; }}
.section-title {{ font-size: 16px; font-weight: 700; color: #1e90ff; letter-spacing: 1px; text-transform: uppercase; border-bottom: 1px solid #1e2d4d; padding-bottom: 10px; margin-bottom: 16px; }}
.metrics-grid {{ display: grid; grid-template-columns: repeat(4, 1fr); gap: 12px; }}
.metric {{ background: #0f1629; border-radius: 8px; padding: 12px; }}
.metric-label {{ font-size: 10px; color: #8892b0; text-transform: uppercase; letter-spacing: 0.8px; }}
.metric-value {{ font-size: 18px; font-weight: 700; color: #e8eaf6; margin-top: 4px; font-family: monospace; }}
.agent-grid {{ display: grid; grid-template-columns: repeat(3, 1fr); gap: 16px; }}
.agent-card {{ background: #0f1629; border-radius: 10px; padding: 16px; }}
.agent-bull {{ border-top: 3px solid #00d4aa; }}
.agent-bear {{ border-top: 3px solid #ff4757; }}
.agent-neutral {{ border-top: 3px solid #ffd32a; }}
.agent-name {{ font-weight: 700; font-size: 14px; margin-bottom: 8px; }}
.agent-bull .agent-name {{ color: #00d4aa; }}
.agent-bear .agent-name {{ color: #ff4757; }}
.agent-neutral .agent-name {{ color: #ffd32a; }}
.agent-score {{ font-size: 28px; font-weight: 900; font-family: monospace; }}
.reasoning {{ font-size: 12px; color: #8892b0; line-height: 1.6; margin-top: 8px; }}
.news-item {{ border-bottom: 1px solid #1e2d4d; padding: 10px 0; }}
.news-title {{ font-size: 13px; font-weight: 600; }}
.news-meta {{ font-size: 11px; color: #4a5568; margin-top: 4px; }}
.pill {{ display: inline-block; padding: 2px 8px; border-radius: 10px; font-size: 10px; font-weight: 700; }}
.pill-positive {{ background: rgba(0,212,170,0.2); color: #00d4aa; }}
.pill-negative {{ background: rgba(255,71,87,0.2); color: #ff4757; }}
.pill-neutral {{ background: rgba(255,211,42,0.2); color: #ffd32a; }}
.explanation {{ font-size: 14px; color: #c8d6e5; line-height: 1.7; white-space: pre-wrap; }}
ul {{ color: #8892b0; font-size: 13px; padding-left: 20px; line-height: 2; }}
</style>
</head>
<body>

<div class="report-header">
    <div class="ticker">{ticker}</div>
    <div class="company">{company_name}</div>
    <div class="generated">Generated: {generated_at} | Model: {model} | Rounds: {rounds}</div>
</div>

<div class="signal-box">
    <div class="signal-label">{signal}</div>
    <div class="score">Overall Score: {score:.1f}/100 | Confidence: {confidence:.1f}% | Risk: {risk_label}</div>
</div>

<div class="section">
    <div class="section-title">Market Overview</div>
    <div class="metrics-grid">
        <div class="metric"><div class="metric-label">Current Price</div><div class="metric-value">${price:.2f}</div></div>
        <div class="metric"><div class="metric-label">Change</div><div class="metric-value" style="color:{change_color};">{change_str}</div></div>
        <div class="metric"><div class="metric-label">Market Cap</div><div class="metric-value">{market_cap}</div></div>
        <div class="metric"><div class="metric-label">Sector</div><div class="metric-value">{sector}</div></div>
    </div>
</div>

<div class="section">
    <div class="section-title">Agent Debate Results</div>
    <div class="agent-grid">
        <div class="agent-card agent-bull">
            <div class="agent-name">🐂 Bullish Agent</div>
            <div class="agent-score" style="color:#00d4aa;">{bull_score:.0f}</div>
            <div style="font-size:11px;color:#8892b0;">Score (Bull) | Confidence: {bull_conf:.1f}%</div>
            <div class="reasoning">{bull_summary}</div>
        </div>
        <div class="agent-card agent-bear">
            <div class="agent-name">🐻 Bearish Agent</div>
            <div class="agent-score" style="color:#ff4757;">{bear_score:.0f}</div>
            <div style="font-size:11px;color:#8892b0;">Score (Bear) | Confidence: {bear_conf:.1f}%</div>
            <div class="reasoning">{bear_summary}</div>
        </div>
        <div class="agent-card agent-neutral">
            <div class="agent-name">⚖️ Neutral Agent</div>
            <div class="agent-score" style="color:#ffd32a;">{neutral_score:.0f}</div>
            <div style="font-size:11px;color:#8892b0;">Score (Neutral) | Confidence: {neutral_conf:.1f}%</div>
            <div class="reasoning">{neutral_summary}</div>
        </div>
    </div>
</div>

<div class="section">
    <div class="section-title">AI Analysis</div>
    <div class="explanation">{long_explanation}</div>
</div>

{catalysts_section}
{risks_section}
{news_section}

</body>
</html>
"""


class ReportGenerator:
    """Generates HTML analysis reports from DebateResult objects."""

    def generate_html(self, result: Any) -> str:
        """
        Generate an HTML report from a DebateResult.

        Args:
            result: DebateResult object.

        Returns:
            HTML string.
        """
        fd = result.final_decision
        md = result.market_data
        fd_dict = dataclasses.asdict(fd) if fd and dataclasses.is_dataclass(fd) else {}

        # Final round agent summaries
        transcript = result.full_transcript or []
        final_round = transcript[-1] if transcript else {}
        bull_data = final_round.get("bull", {})
        bear_data = final_round.get("bear", {})
        neutral_data = final_round.get("neutral", {})

        signal = fd_dict.get("investment_signal", "HOLD")
        signal_color = signal_to_color(signal)
        score = fd_dict.get("overall_score", 50.0)
        change_pct = md.get("price_change_pct", 0.0)

        # Catalysts section
        catalysts = fd_dict.get("key_catalysts", [])
        catalysts_section = ""
        if catalysts:
            items = "\n".join(f"<li>{c}</li>" for c in catalysts)
            catalysts_section = f'<div class="section"><div class="section-title">🚀 Key Catalysts</div><ul>{items}</ul></div>'

        # Risks section
        risks = fd_dict.get("key_risks", [])
        risks_section = ""
        if risks:
            items = "\n".join(f"<li>{r}</li>" for r in risks)
            risks_section = f'<div class="section"><div class="section-title">⚠️ Key Risks</div><ul>{items}</ul></div>'

        # News section
        news = result.news_articles or []
        news_html = ""
        for article in news[:5]:
            sent = article.get("sentiment", "NEUTRAL").upper()
            pill_class = f"pill-{sent.lower()}"
            news_html += f"""
            <div class="news-item">
                <div class="news-title">{article.get('title', 'N/A')}</div>
                <div class="news-meta">
                    {article.get('source', 'N/A')} |
                    {article.get('published_at', 'N/A')[:16]} |
                    <span class="pill {pill_class}">{sent}</span>
                </div>
            </div>"""
        news_section = f'<div class="section"><div class="section-title">📰 Recent News</div>{news_html}</div>' if news_html else ""

        html = HTML_TEMPLATE.format(
            ticker=result.ticker,
            company_name=md.get("company_name", result.ticker),
            generated_at=datetime.now(tz=timezone.utc).strftime("%Y-%m-%d %H:%M UTC"),
            model=settings.ollama_model,
            rounds=len(transcript),
            signal=signal,
            score=score,
            confidence=fd_dict.get("overall_confidence", 50.0),
            risk_label=fd_dict.get("risk_label", "MEDIUM"),
            signal_color=signal_color,
            price=md.get("current_price", 0.0),
            change_str=f"{change_pct:+.2f}%",
            change_color="#00d4aa" if change_pct >= 0 else "#ff4757",
            market_cap=format_large_number(md.get("market_cap", 0)),
            sector=md.get("sector", "N/A"),
            bull_score=fd_dict.get("bull_score", 50.0),
            bull_conf=fd_dict.get("bull_confidence", 50.0),
            bull_summary=bull_data.get("summary", "N/A")[:300],
            bear_score=fd_dict.get("bear_score", 50.0),
            bear_conf=fd_dict.get("bear_confidence", 50.0),
            bear_summary=bear_data.get("summary", "N/A")[:300],
            neutral_score=fd_dict.get("neutral_score", 50.0),
            neutral_conf=fd_dict.get("neutral_confidence", 50.0),
            neutral_summary=neutral_data.get("summary", "N/A")[:300],
            long_explanation=fd_dict.get("long_explanation", "")[:2000],
            catalysts_section=catalysts_section,
            risks_section=risks_section,
            news_section=news_section,
        )
        return html

    def save_report(self, result: Any) -> Path:
        """
        Save an HTML report to the reports_output directory.

        Args:
            result: DebateResult object.

        Returns:
            Path to the saved HTML file.
        """
        html = self.generate_html(result)
        ts = datetime.now(tz=timezone.utc).strftime("%Y%m%d_%H%M%S")
        filename = f"{result.ticker}_{ts}.html"
        report_path = settings.reports_dir / filename

        report_path.write_text(html, encoding="utf-8")
        logger.info("✓ Report saved to {}", report_path)
        return report_path
