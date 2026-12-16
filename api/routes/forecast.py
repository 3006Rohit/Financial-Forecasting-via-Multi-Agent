"""
api/routes/forecast.py
POST /forecast — Full debate pipeline trigger
POST /debate  — Debate only (requires pre-collected context)
"""

from __future__ import annotations

import dataclasses

from fastapi import APIRouter, HTTPException, BackgroundTasks
from fastapi.responses import JSONResponse

from api.schemas import ForecastRequest, ForecastResponse, DebateRequest
from debate.engine import DebateEngine
from config.config import settings
from database.db import db
from utils.logger import get_logger

logger = get_logger(__name__)
router = APIRouter()


def require_llm_configuration() -> None:
    if key := settings.missing_llm_key:
        raise HTTPException(status_code=503, detail=f"Set {key} in the backend environment.")


@router.post(
    "/forecast",
    response_model=ForecastResponse,
    summary="Run full debate pipeline",
    description="Collect market data, run 3-agent debate, and return investment recommendation.",
    tags=["Analysis"],
)
def run_forecast(request: ForecastRequest) -> ForecastResponse:
    """
    Full pipeline: data collection → technical analysis → sentiment → AI debate → decision.
    
    This endpoint may take 2-5 minutes depending on the LLM and number of rounds.
    """
    require_llm_configuration()
    logger.info("POST /forecast | ticker={} | model={} | rounds={}", 
                request.ticker, request.model, request.rounds)
    
    try:
        engine = DebateEngine()
        result = engine.run(
            ticker=request.ticker,
            model=request.model,
            rounds=request.rounds,
        )

        if not result.success:
            raise HTTPException(status_code=500, detail=result.error or "Debate engine failed")

        # Save to database
        pred_id = None
        try:
            import dataclasses as dc
            result_dict = {
                "final_decision": dc.asdict(result.final_decision) if result.final_decision else {},
                "market_data": result.market_data,
                "full_transcript": result.full_transcript,
            }
            pred_id = db.save_prediction(
                ticker=request.ticker,
                result_dict=result_dict,
                model_used=request.model or settings.default_llm_model,
                rounds=result.final_decision.debate_rounds_completed,
                duration_seconds=result.total_duration_seconds,
            )
        except Exception as db_exc:
            logger.warning("Failed to save prediction to DB: {}", db_exc)

        # Build response
        fd = result.final_decision
        fd_dict = dataclasses.asdict(fd) if fd else {}

        return ForecastResponse(
            success=True,
            ticker=request.ticker,
            prediction_id=pred_id,
            final_decision=fd_dict,
            market_data=result.market_data,
            fundamentals=result.fundamentals,
            indicators=result.indicators,
            technical_score=result.technical_score,
            technical_overall=result.technical_overall,
            sentiment=result.sentiment,
            news_articles=result.news_articles,
            full_transcript=result.full_transcript,
            debate_history=result.debate_history,
            total_duration_seconds=result.total_duration_seconds,
        )

    except HTTPException:
        raise
    except Exception as exc:
        logger.error("POST /forecast error: {}", exc, exc_info=True)
        raise HTTPException(status_code=500, detail=str(exc))


@router.post(
    "/debate",
    summary="Run debate only",
    description="Run the AI debate given a pre-collected market_context dict.",
    tags=["Analysis"],
)
def run_debate(request: DebateRequest):
    """
    Debate-only endpoint. Requires a market_context dict to be provided.
    Useful when you've already collected data and just want fresh agent opinions.
    """
    require_llm_configuration()
    logger.info("POST /debate | ticker={}", request.ticker)
    
    from graph.debate_graph import build_debate_graph
    from graph.state import DebateState
    from utils.helpers import utc_now_str
    from config.config import settings

    try:
        rounds = request.rounds or settings.debate_rounds
        model = request.model or settings.default_llm_model

        graph = build_debate_graph(rounds)
        initial_state: DebateState = {
            "ticker": request.ticker,
            "model_name": model,
            "debate_rounds": rounds,
            "current_round": 0,
            "market_context": request.market_context,
            "bull_responses": [],
            "bear_responses": [],
            "neutral_responses": [],
            "debate_history": [],
            "full_transcript": [],
            "final_decision": {},
            "started_at": utc_now_str(),
            "status": "running",
        }

        final_state = graph.invoke(initial_state)
        
        return {
            "success": True,
            "ticker": request.ticker,
            "final_decision": final_state.get("final_decision", {}),
            "full_transcript": final_state.get("full_transcript", []),
            "debate_history": final_state.get("debate_history", []),
        }

    except Exception as exc:
        logger.error("POST /debate error: {}", exc, exc_info=True)
        raise HTTPException(status_code=500, detail=str(exc))
