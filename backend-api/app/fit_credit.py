from collections import defaultdict
from datetime import datetime, timezone
from decimal import Decimal
from fastapi import HTTPException
from app.commerce_models import FitCreditOffer, OrderFitDiscount

FIT_CREDIT = Decimal('50.00')


def utcnow():
    return datetime.now(timezone.utc).replace(tzinfo=None)


def checkout_quote(db, account_id, items, catalog):
    subtotal = sum((Decimal(str(catalog[item.sku_id].price))*item.quantity for item in items), Decimal('0.00'))
    sizes = defaultdict(set)
    for item in items:
        sizes[item.sku_id].add(item.size)
    offers = db.query(FitCreditOffer).filter(
        FitCreditOffer.account_id == account_id,
        FitCreditOffer.redeemed_order_id.is_(None), FitCreditOffer.expires_at > utcnow(),
        FitCreditOffer.sku_id.in_(sizes),
    ).order_by(FitCreditOffer.created_at.desc(), FitCreditOffer.id).all() if sizes else []
    offer = next((candidate for candidate in offers if sizes[candidate.sku_id] == {candidate.selected_size}), None)
    credit = min(FIT_CREDIT, subtotal) if offer else Decimal('0.00')
    return dict(subtotal=float(subtotal), discount=float(credit), total=float(subtotal-credit), currency='INR',
        offer=dict(id=offer.id, sku_id=offer.sku_id, selected_size=offer.selected_size,
                   expires_at=offer.expires_at.isoformat()+'Z') if offer else None)


def redeem_credit(db, account_id, order, quote):
    if not quote['offer']:
        return
    changed = db.query(FitCreditOffer).filter(
        FitCreditOffer.id == quote['offer']['id'], FitCreditOffer.account_id == account_id,
        FitCreditOffer.sku_id == quote['offer']['sku_id'],
        FitCreditOffer.selected_size == quote['offer']['selected_size'],
        FitCreditOffer.redeemed_order_id.is_(None), FitCreditOffer.expires_at > utcnow(),
    ).update({'redeemed_order_id':order.id}, synchronize_session=False)
    if not changed:
        raise HTTPException(409, 'The fit offer changed or was already used. Refresh checkout before placing this order.')
    db.add(OrderFitDiscount(order_id=order.id, offer_id=quote['offer']['id'], amount=Decimal(str(quote['discount']))))
