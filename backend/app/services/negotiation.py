# app/services/negotiation.py
from dataclasses import dataclass
from typing import List, Optional, Tuple
from sqlalchemy.orm import Session

from app.db import models
from app.db import crud


@dataclass
class NegotiationInput:
    buyer_offer: Optional[float]  # buyer min
    buyer_limit: Optional[float]  # buyer max
    seller_offer: Optional[float]  # seller min ask
    seller_reserve: Optional[float]  # seller max ask
    buyer_concession: float = 0.2
    seller_concession: float = 0.2


@dataclass
class NegotiationOutput:
    recommended_price: Optional[float]
    low: Optional[float]
    high: Optional[float]
    reason: str
    steps: List[str]


def negotiate(params: NegotiationInput) -> NegotiationOutput:
    steps: List[str] = []
    bmin = params.buyer_offer
    bmax = params.buyer_limit
    smin = params.seller_offer
    smax = params.seller_reserve

    # Validate minimal inputs
    if any(v is None for v in [bmin, bmax, smin, smax]):
        return NegotiationOutput(
            recommended_price=None,
            low=None,
            high=None,
            reason="Insufficient data: all negotiation bounds must be provided.",
            steps=["Missing one or more of buyer/seller min/max inputs."],
        )

    # Normalize to float
    bmin = float(bmin)
    bmax = float(bmax)
    smin = float(smin)
    smax = float(smax)

    # Ensure bounds consistency
    if bmin > bmax or smin > smax:
        return NegotiationOutput(
            recommended_price=None,
            low=None,
            high=None,
            reason="Invalid bounds: buyer min must be <= max and seller min ask must be <= max ask.",
            steps=["Bounds check failed."],
        )

    # Overlap check
    # Overlap exists if buyer max is >= seller min and seller max is >= buyer min
    if bmax >= smin and smax >= bmin:
        low = max(bmin, smin)
        high = min(bmax, smax)
        rec = round((low + high) / 2.0, 2)
        steps.append(f"Overlap detected between {low} and {high}. Midpoint chosen.")
        return NegotiationOutput(
            recommended_price=rec,
            low=round(low, 2),
            high=round(high, 2),
            reason="Overlap in acceptable ranges; midpoint provides a fair recommendation.",
            steps=steps,
        )

    # No overlap: bridge the gap using concessions
    # Case A: buyer max < seller min (buyer below seller)
    if bmax < smin:
        gap = smin - bmax
        buyer_move = gap * params.buyer_concession
        seller_move = gap * params.seller_concession
        buyer_prop = bmax + buyer_move
        seller_prop = smin - seller_move
        rec = round((buyer_prop + seller_prop) / 2.0, 2)
        low = round(min(buyer_prop, seller_prop), 2)
        high = round(max(buyer_prop, seller_prop), 2)
        steps.extend(
            [
                f"No overlap: buyer max {bmax} < seller min {smin}. Gap={gap:.2f}.",
                f"Buyer moves up by {buyer_move:.2f} to {buyer_prop:.2f}.",
                f"Seller moves down by {seller_move:.2f} to {seller_prop:.2f}.",
            ]
        )
        return NegotiationOutput(
            recommended_price=rec,
            low=low,
            high=high,
            reason="Concession-based bridge applied with configured buyer/seller concessions.",
            steps=steps,
        )

    # Case B: buyer min > seller max (buyer above seller, inverted gap)
    if bmin > smax:
        gap = bmin - smax
        buyer_move = gap * params.buyer_concession
        seller_move = gap * params.seller_concession
        buyer_prop = bmin - buyer_move
        seller_prop = smax + seller_move
        rec = round((buyer_prop + seller_prop) / 2.0, 2)
        low = round(min(buyer_prop, seller_prop), 2)
        high = round(max(buyer_prop, seller_prop), 2)
        steps.extend(
            [
                f"No overlap: buyer min {bmin} > seller max {smax}. Gap={gap:.2f}.",
                f"Buyer moves down by {buyer_move:.2f} to {buyer_prop:.2f}.",
                f"Seller moves up by {seller_move:.2f} to {seller_prop:.2f}.",
            ]
        )
        return NegotiationOutput(
            recommended_price=rec,
            low=low,
            high=high,
            reason="Concession-based bridge applied with configured buyer/seller concessions.",
            steps=steps,
        )

    # Fallback (should not be hit)
    return NegotiationOutput(
        recommended_price=None,
        low=None,
        high=None,
        reason="Unable to compute negotiation recommendation.",
        steps=steps or ["Reached fallback path."],
    )


def negotiate_and_persist_for_deal(
    db: Session,
    *,
    deal: models.Deal,
    buyer_concession: float = 0.2,
    seller_concession: float = 0.2,
) -> models.Deal:
    inp = NegotiationInput(
        buyer_offer=deal.buyer_offer_min,
        buyer_limit=deal.buyer_limit_max,
        seller_offer=deal.seller_offer_min_ask,
        seller_reserve=deal.seller_reserve_max_ask,
        buyer_concession=buyer_concession,
        seller_concession=seller_concession,
    )
    out = negotiate(inp)
    return crud.update_deal_recommendation(
        db,
        deal,
        recommended_price=out.recommended_price,
        recommended_low=out.low,
        recommended_high=out.high,
        reason=f"{out.reason} Steps: {' | '.join(out.steps)}",
    )
