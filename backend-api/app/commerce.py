import hashlib
import json
from collections import Counter, defaultdict
from datetime import datetime, timezone, timedelta
from decimal import Decimal
from uuid import uuid4

from fastapi import APIRouter, Depends, HTTPException
from pydantic import BaseModel, ConfigDict, Field
from sqlalchemy.exc import IntegrityError
from sqlalchemy.orm import Session
from typing import Literal

from app.auth import guard_origin, require_customer, require_merchant, customer_history, public_account
from app.database import get_db
from app.models import SKUFitProfile
from app.commerce_models import (Account, SavedCart, CartEvaluation, GuidanceDecision,
                                 ProjectOrder, ProjectOrderLine, RecordedReturn, FitCreditOffer, OrderFitDiscount)
from app.schemas import CartItemRequest, CartEvaluationRequest
from app.config import settings
from app.fit_credit import checkout_quote, redeem_credit, utcnow

SIZES = {'XS', 'S', 'M', 'L', 'XL'}


def validate_items(db, items, allow_empty=False):
    if not items and not allow_empty:
        raise HTTPException(422, 'Add at least one item.')
    pairs = [(i.sku_id, i.size) for i in items]
    if len(set(pairs)) != len(pairs) or any(i.size not in SIZES for i in items):
        raise HTTPException(422, 'Use a supported size and combine duplicate items into one quantity.')
    records = db.query(SKUFitProfile).filter(SKUFitProfile.sku_id.in_({i.sku_id for i in items})).all() if items else []
    mapping = {record.sku_id: record for record in records}
    if any(i.sku_id not in mapping for i in items):
        raise HTTPException(404, 'A product is no longer available.')
    return mapping


def store_evaluation(db, account, payload, result, history_used, history_source):
    if payload.context == 'integration_sandbox' or account is None or account.role != 'customer':
        return None
    body = dict(items=[i.model_dump() for i in payload.items], history=history_used, source=history_source)
    fingerprint = hashlib.sha256(json.dumps(body, sort_keys=True).encode()).hexdigest()
    record = db.query(CartEvaluation).filter_by(account_id=account.id, session_id=payload.session_id, input_hash=fingerprint).first()
    if record:
        return record.id
    record = CartEvaluation(id=str(uuid4()), account_id=account.id, session_id=payload.session_id,
                            input_hash=fingerprint, cart_json=json.dumps(body['items']),
                            response_json=json.dumps(result), history_used=history_used, history_source=history_source)
    db.add(record)
    try:
        db.commit()
    except IntegrityError:
        db.rollback()
        return db.query(CartEvaluation).filter_by(account_id=account.id, session_id=payload.session_id, input_hash=fingerprint).one().id
    return record.id


def serialize_orders(db, orders):
    ids = [order.id for order in orders]
    grouped = defaultdict(list)
    for line in db.query(ProjectOrderLine).filter(ProjectOrderLine.order_id.in_(ids)).all() if ids else []:
        grouped[line.order_id].append(dict(id=line.id, sku_id=line.sku_id, name=line.name, size=line.size,
            quantity=line.quantity, returned_quantity=line.returned_quantity,
            price=float(line.price), predicted_risk=line.predicted_risk))
    discounts = {entry.order_id:float(entry.amount) for entry in db.query(OrderFitDiscount).filter(OrderFitDiscount.order_id.in_(ids)).all()} if ids else {}
    return [dict(id=o.id, status=o.status, total=float(o.total), subtotal=round(float(o.total)+discounts.get(o.id,0),2),
                 discount=discounts.get(o.id,0), currency='INR',
                 created_at=o.created_at.isoformat()+'Z', delivered_at=o.delivered_at.isoformat()+'Z' if o.delivered_at else None,
                 items=grouped[o.id], project_order=True, analysis_available=bool(o.evaluation_id)) for o in orders]


class SavedCartRequest(BaseModel):
    model_config = ConfigDict(extra='forbid')
    account_id: str | None = Field(default=None, max_length=36)
    items: list[CartItemRequest] = Field(max_length=100)


class OrderRequest(BaseModel):
    model_config = ConfigDict(extra='forbid')
    items: list[CartItemRequest] = Field(min_length=1, max_length=100)
    expected_total: Decimal | None = Field(default=None, ge=0)
    idempotency_key: str = Field(min_length=16, max_length=128)
    session_id: str = Field(min_length=1, max_length=128)
    history_source: Literal['actual', 'simulated'] = 'actual'
    user_hist_return_rate: float = Field(default=0.15, ge=0, le=1)


class QuoteRequest(BaseModel):
    model_config = ConfigDict(extra='forbid')
    items: list[CartItemRequest] = Field(max_length=100)


class FitChoiceRequest(BaseModel):
    model_config = ConfigDict(extra='forbid')
    sku_id: str = Field(min_length=1, max_length=32)
    selected_size: Literal['XS','S','M','L','XL']
    evaluation_id: str | None = Field(default=None, max_length=36)


class ReturnRequest(BaseModel):
    model_config = ConfigDict(extra='forbid')
    quantity: int = Field(ge=1, le=99)
    reason: Literal['too_small', 'too_large', 'different_from_expected', 'quality', 'changed_mind']


class DecisionRequest(BaseModel):
    model_config = ConfigDict(extra='forbid')
    evaluation_id: str = Field(min_length=1, max_length=36)
    sku_id: str = Field(min_length=1, max_length=32)
    action: Literal['viewed', 'dismissed', 'kept_size', 'kept_choices']
    selected_size: str | None = Field(default=None, max_length=16)


def create_router(evaluate):
    router = APIRouter(prefix='/api/v1', dependencies=[Depends(guard_origin)])

    @router.get('/customer/cart')
    def get_cart(account=Depends(require_customer), db: Session = Depends(get_db)):
        saved = db.get(SavedCart, account.id)
        return {'items': json.loads(saved.items_json) if saved else []}

    @router.put('/customer/cart')
    def save_cart(data: SavedCartRequest, account=Depends(require_customer), db: Session = Depends(get_db)):
        if data.account_id and data.account_id != account.id:
            raise HTTPException(403, 'The signed-in account changed. Reload the cart.')
        validate_items(db, data.items, allow_empty=True)
        saved = db.get(SavedCart, account.id)
        if not saved:
            saved = SavedCart(account_id=account.id)
            db.add(saved)
        saved.items_json = json.dumps([i.model_dump() for i in data.items])
        db.commit()
        return {'ok': True}

    @router.post('/customer/checkout-quote')
    def quote(data: QuoteRequest, account=Depends(require_customer), db: Session = Depends(get_db)):
        catalog = validate_items(db, data.items, allow_empty=True)
        return checkout_quote(db, account.id, data.items, catalog)

    @router.post('/customer/fit-choice')
    def fit_choice(data: FitChoiceRequest, account=Depends(require_customer), db: Session = Depends(get_db)):
        saved = db.query(SavedCart).filter_by(account_id=account.id).with_for_update().first()
        items = [CartItemRequest(**item) for item in json.loads(saved.items_json)] if saved else []
        catalog = validate_items(db, items)
        product_items = [item for item in items if item.sku_id == data.sku_id]
        if not any(item.size == data.selected_size for item in product_items):
            raise HTTPException(422, 'Choose a size present in your saved bag.')
        offer = db.query(FitCreditOffer).filter(FitCreditOffer.account_id==account.id,
            FitCreditOffer.sku_id==data.sku_id, FitCreditOffer.redeemed_order_id.is_(None),
            FitCreditOffer.expires_at>utcnow()).order_by(FitCreditOffer.created_at.desc()).first()
        if len({item.size for item in product_items}) < 2:
            if offer and offer.selected_size==data.selected_size:
                return {'items':[item.model_dump() for item in items], 'quote':checkout_quote(db,account.id,items,catalog)}
            raise HTTPException(409, 'The offer requires the same product in two different sizes in your saved bag.')
        evaluation = None
        if data.evaluation_id:
            evaluation = db.query(CartEvaluation).filter_by(id=data.evaluation_id,account_id=account.id).first()
            if not evaluation:
                raise HTTPException(404, 'Cart evaluation not found.')
            source_items=[item for item in json.loads(evaluation.cart_json) if item['sku_id']==data.sku_id]
            if len({item['size'] for item in source_items})<2 or not any(item['size']==data.selected_size for item in source_items):
                raise HTTPException(422, 'The evaluated cart must contain this product in different sizes.')
        source = json.dumps([item.model_dump() for item in items])
        if not offer:
            offer = FitCreditOffer(id=str(uuid4()), account_id=account.id, sku_id=data.sku_id,
                selected_size=data.selected_size, source_cart_json=source, expires_at=utcnow()+timedelta(hours=24))
            db.add(offer)
        else:
            offer.selected_size=data.selected_size
            offer.source_cart_json=source
        next_items = [item for item in items if item.sku_id!=data.sku_id or item.size==data.selected_size]
        saved.items_json = json.dumps([item.model_dump() for item in next_items])
        if evaluation:
            db.add(GuidanceDecision(id=str(uuid4()),account_id=account.id,evaluation_id=evaluation.id,
                sku_id=data.sku_id,action='kept_size',selected_size=data.selected_size))
        db.flush()
        result = checkout_quote(db,account.id,next_items,catalog)
        db.commit()
        return {'items':[item.model_dump() for item in next_items], 'quote':result}

    @router.get('/customer/summary')
    def summary(account=Depends(require_customer), db: Session = Depends(get_db)):
        return public_account(db, account)

    @router.get('/customer/orders')
    def orders(account=Depends(require_customer), db: Session = Depends(get_db)):
        rows = db.query(ProjectOrder).filter_by(account_id=account.id).order_by(ProjectOrder.created_at.desc()).limit(100).all()
        return {'orders': serialize_orders(db, rows)}

    @router.post('/customer/orders')
    def place_order(data: OrderRequest, account=Depends(require_customer), db: Session = Depends(get_db)):
        existing = db.query(ProjectOrder).filter_by(account_id=account.id, idempotency_key=data.idempotency_key).first()
        if existing:
            return serialize_orders(db, [existing])[0]
        catalog = validate_items(db, data.items)
        try:
            scored = evaluate(CartEvaluationRequest(session_id=data.session_id, user_id=account.id,
                items=data.items, user_hist_return_rate=data.user_hist_return_rate, history_source=data.history_source), db, account)
        except HTTPException as error:
            if error.status_code < 500:
                raise
            # Decision support must not prevent checkout when inference is unavailable.
            db.rollback()
            scored = None
        quote = checkout_quote(db, account.id, data.items, catalog)
        if data.expected_total is not None and data.expected_total != Decimal(str(quote['total'])):
            raise HTTPException(409, 'Your checkout total changed. Refresh your bag and review the new total.')
        order = ProjectOrder(id=str(uuid4()), account_id=account.id, idempotency_key=data.idempotency_key,
                             status='placed', total=Decimal(str(quote['total'])),
                             evaluation_id=scored.evaluation_id if scored else None)
        try:
            db.add(order)
            db.flush()
            redeem_credit(db, account.id, order, quote)
            for index, item in enumerate(data.items):
                result = scored.item_evaluations[index] if scored else None
                sku = catalog[item.sku_id]
                db.add(ProjectOrderLine(id=str(uuid4()), order_id=order.id, sku_id=item.sku_id,
                    name=sku.product_name, size=item.size, quantity=item.quantity, returned_quantity=0,
                    price=sku.price, unit_cost=sku.unit_cost, predicted_risk=result.return_probability if result else None))
            saved = db.get(SavedCart, account.id)
            if saved:
                saved.items_json = '[]'
            db.commit()
        except HTTPException:
            db.rollback()
            raise
        except IntegrityError:
            db.rollback()
            existing = db.query(ProjectOrder).filter_by(account_id=account.id, idempotency_key=data.idempotency_key).first()
            if existing:
                return serialize_orders(db, [existing])[0]
            raise HTTPException(409, 'Could not save this order. Please retry.')
        return serialize_orders(db, [order])[0]

    @router.post('/customer/orders/{order_id}/cancel')
    def cancel(order_id: str, account=Depends(require_customer), db: Session = Depends(get_db)):
        count = db.query(ProjectOrder).filter_by(id=order_id, account_id=account.id, status='placed').update({'status':'cancelled'})
        if not count:
            db.rollback()
            raise HTTPException(409, 'Only your placed orders can be cancelled.')
        db.commit()
        return {'ok':True}

    @router.post('/customer/order-lines/{line_id}/return')
    def record_return(line_id: str, data: ReturnRequest, account=Depends(require_customer), db: Session = Depends(get_db)):
        line = db.query(ProjectOrderLine).join(ProjectOrder).filter(ProjectOrderLine.id==line_id,
            ProjectOrder.account_id==account.id, ProjectOrder.status=='delivered').first()
        if line is None:
            raise HTTPException(404, 'A delivered item from your account is required.')
        changed = db.query(ProjectOrderLine).filter(ProjectOrderLine.id==line_id,
            ProjectOrderLine.returned_quantity <= ProjectOrderLine.quantity-data.quantity).update(
                {ProjectOrderLine.returned_quantity:ProjectOrderLine.returned_quantity+data.quantity}, synchronize_session=False)
        if not changed:
            db.rollback()
            raise HTTPException(409, 'That quantity has already been returned or exceeds the order.')
        db.add(RecordedReturn(id=str(uuid4()), line_id=line.id, quantity=data.quantity, reason=data.reason))
        db.commit()
        return {'ok':True, 'history':customer_history(db, account.id)}

    @router.post('/customer/guidance-decisions')
    def decision(data: DecisionRequest, account=Depends(require_customer), db: Session = Depends(get_db)):
        evaluation = db.query(CartEvaluation).filter_by(id=data.evaluation_id, account_id=account.id).first()
        if evaluation is None or not any(i['sku_id']==data.sku_id for i in json.loads(evaluation.cart_json)):
            raise HTTPException(404, 'Cart evaluation not found.')
        if data.action == 'kept_size' and not any(i['sku_id']==data.sku_id and i['size']==data.selected_size for i in json.loads(evaluation.cart_json)):
            raise HTTPException(422, 'Choose a size present in the evaluated cart.')
        if data.selected_size and data.selected_size not in SIZES:
            raise HTTPException(422, 'Invalid size.')
        db.add(GuidanceDecision(id=str(uuid4()), account_id=account.id, evaluation_id=evaluation.id,
                               sku_id=data.sku_id, action=data.action, selected_size=data.selected_size))
        db.commit()
        return {'ok':True}

    @router.get('/merchant/activity')
    def activity(account=Depends(require_merchant), db: Session = Depends(get_db)):
        orders = db.query(ProjectOrder).order_by(ProjectOrder.created_at.desc()).limit(100).all()
        evaluations = db.query(CartEvaluation).order_by(CartEvaluation.created_at.desc()).limit(50).all()
        customer_names = dict(db.query(Account.id, Account.name).filter(
            Account.id.in_({e.account_id for e in evaluations})).all())
        decisions = db.query(GuidanceDecision).all()
        delivered_lines = db.query(ProjectOrderLine).join(ProjectOrder).filter(ProjectOrder.status=='delivered').all()
        delivered_qty = sum(line.quantity for line in delivered_lines)
        returned_qty = sum(line.returned_quantity for line in delivered_lines)
        category_returns = defaultdict(lambda:dict(ordered=0,returned=0))
        sku_categories = dict(db.query(SKUFitProfile.sku_id, SKUFitProfile.category).all())
        for line in delivered_lines:
            category = sku_categories.get(line.sku_id,'Other')
            category_returns[category]['ordered'] += line.quantity
            category_returns[category]['returned'] += line.returned_quantity
        return dict(stats=dict(orders=db.query(ProjectOrder).count(), delivered_items=delivered_qty,
            returned_items=returned_qty, return_rate=round(returned_qty/delivered_qty,4) if delivered_qty else None,
            cart_checks=db.query(CartEvaluation).count(), decisions=len(decisions),
            guidance_actions=dict(Counter(d.action for d in decisions)),
            fit_credits_applied=round(sum(float(discount.amount) for discount in db.query(OrderFitDiscount).join(ProjectOrder).filter(ProjectOrder.status!='cancelled').all()),2)),
            categories=[dict(category=k,**v) for k,v in sorted(category_returns.items())],
            orders=serialize_orders(db,orders),
            evaluations=[dict(id=e.id,session_id=e.session_id,created_at=e.created_at.isoformat()+'Z',
                customer=dict(id=e.account_id, name=customer_names.get(e.account_id, 'Customer')),
                items=json.loads(e.cart_json), history_used=e.history_used,history_source=e.history_source,
                result=json.loads(e.response_json)) for e in evaluations])

    @router.post('/merchant/orders/{order_id}/deliver')
    def deliver(order_id: str, account=Depends(require_merchant), db: Session = Depends(get_db)):
        order = db.get(ProjectOrder,order_id)
        if not order:
            raise HTTPException(404,'Order not found.')
        if order.status=='delivered':
            return {'ok':True}
        changed = db.query(ProjectOrder).filter_by(id=order_id,status='placed').update(
            {'status':'delivered','delivered_at':datetime.now(timezone.utc).replace(tzinfo=None)})
        if not changed:
            db.rollback()
            raise HTTPException(409,'Only placed orders can be marked delivered.')
        db.commit()
        return {'ok':True}

    return router
