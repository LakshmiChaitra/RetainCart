from datetime import timedelta
import pytest
from uuid import uuid4
from test_commerce_pipeline import clients, ITEMS
from app.commerce_models import FitCreditOffer
from app.fit_credit import utcnow
from app.models import SKUFitProfile
from app.services.model_service import model_service


def save(client,items=ITEMS):
    response=client.put('/api/v1/customer/cart',json={'items':items})
    assert response.status_code==200,response.text


def choose(client,**changes):
    return client.post('/api/v1/customer/fit-choice',json={'sku_id':'SKU_1078','selected_size':'M',**changes})


def quote(client,items):
    result=client.post('/api/v1/customer/checkout-quote',json={'items':items})
    assert result.status_code==200,result.text
    return result.json()


def order_request(items,total):
    return {'items':items,'expected_total':total,'session_id':'fit-credit-test','idempotency_key':str(uuid4())}


@pytest.mark.parametrize('sku,price', [('DEMO_MEN_SHIRT_01',2490), ('DEMO_MEN_TROUSERS_01',2990), ('DEMO_WOMEN_KURTA_01',2190), ('DEMO_MEN_KURTA_01',2290)])
def test_sample_collection_prediction_and_checkout(clients, sku, price):
    alice,_,_,_=clients
    items=[dict(sku_id=sku,size=size,quantity=1) for size in ['M','L']]
    result=alice.post('/api/v1/evaluate-cart',json=dict(session_id='mens-collection',user_id='ignored',
        history_source='actual',user_hist_return_rate=.15,items=items))
    assert result.status_code==200,result.text
    assert result.json()['cart_summary']['bracketing_detected'] is True
    save(alice,items)
    response=choose(alice,sku_id=sku)
    assert response.status_code==200,response.text
    selection=response.json()
    assert selection['items']==items[:1]
    assert selection['quote']['total']==price-50
    order=alice.post('/api/v1/customer/orders',json=order_request(selection['items'],price-50))
    assert order.status_code==200,order.text
    assert order.json()['discount']==50


def test_choose_one_size_awards_exactly_50_and_redeems_once(clients):
    alice,bob,merchant,sessions=clients
    save(alice)
    chosen=choose(alice)
    assert chosen.status_code==200,chosen.text
    data=chosen.json();cart=data['items'];price=data['quote']
    assert cart==ITEMS[:1]
    assert price['discount']==50 and price['subtotal']-price['total']==50
    assert quote(bob,cart)['discount']==0
    # A repeated choice is idempotent, not a second credit.
    assert choose(alice).json()['quote']['offer']['id']==price['offer']['id']
    request=order_request(cart,price['total'])
    saved=alice.post('/api/v1/customer/orders',json=request)
    assert saved.status_code==200,saved.text
    assert saved.json()['discount']==50 and saved.json()['subtotal']==price['subtotal']
    assert saved.json()['total']==price['total']
    assert alice.post('/api/v1/customer/orders',json=request).json()['id']==saved.json()['id']
    assert quote(alice,cart)['discount']==0
    second=alice.post('/api/v1/customer/orders',json=order_request(cart,price['total']))
    assert second.status_code==409
    assert len(alice.get('/api/v1/customer/orders').json()['orders'])==1
    assert merchant.get('/api/v1/merchant/activity').json()['stats']['fit_credits_applied']==50


def test_no_discount_for_one_size_or_ordinary_cart_removal(clients):
    alice,bob,merchant,sessions=clients
    save(alice,[{**ITEMS[0],'quantity':2}])
    assert choose(alice).status_code==409
    assert quote(alice,ITEMS[:1])['discount']==0
    save(alice)
    save(alice,ITEMS[:1])
    assert choose(alice).status_code==409
    assert quote(alice,ITEMS[:1])['discount']==0
    assert merchant.post('/api/v1/customer/fit-choice',json={'sku_id':'SKU_1078','selected_size':'M'}).status_code==403


def test_adding_another_size_or_different_size_removes_credit(clients):
    alice,bob,merchant,sessions=clients
    save(alice);assert choose(alice).status_code==200
    assert quote(alice,ITEMS)['discount']==0
    assert quote(alice,ITEMS[1:])['discount']==0
    assert quote(alice,[])['discount']==0
    assert quote(alice,ITEMS[:1])['discount']==50


def test_foreign_evaluation_and_non_selected_size_rejected(clients):
    alice,bob,merchant,sessions=clients
    save(alice)
    evaluated=alice.post('/api/v1/evaluate-cart',json={'items':ITEMS,'user_id':'alice','session_id':'offer-test','history_source':'actual','user_hist_return_rate':.15}).json()
    save(bob)
    assert choose(bob,evaluation_id=evaluated['evaluation_id']).status_code==404
    assert quote(bob,ITEMS[:1])['discount']==0
    assert choose(alice,selected_size='XL').status_code==422
    assert choose(alice,evaluation_id=evaluated['evaluation_id']).status_code==200
    assert merchant.get('/api/v1/merchant/activity').json()['stats']['guidance_actions']['kept_size']==1


def test_expired_credit_and_changed_total_require_checkout_review(clients):
    alice,bob,merchant,sessions=clients
    save(alice);data=choose(alice).json()
    with sessions() as db:
        db.get(FitCreditOffer,data['quote']['offer']['id']).expires_at=utcnow()-timedelta(seconds=1)
        db.commit()
    assert quote(alice,ITEMS[:1])['discount']==0
    response=alice.post('/api/v1/customer/orders',json=order_request(ITEMS[:1],data['quote']['total']))
    assert response.status_code==409
    assert alice.get('/api/v1/customer/orders').json()['orders']==[]
    assert alice.post('/api/v1/customer/checkout-quote',json={'items':ITEMS[:1],'discount':50}).status_code==422


def test_credit_works_during_model_outage(clients,monkeypatch):
    alice,bob,merchant,sessions=clients
    monkeypatch.setattr(model_service,'predict_and_explain',lambda *args,**kwargs:(_ for _ in ()).throw(RuntimeError('unavailable')))
    save(alice);response=choose(alice)
    assert response.status_code==200
    data=response.json()
    saved=alice.post('/api/v1/customer/orders',json=order_request(data['items'],data['quote']['total']))
    assert saved.status_code==200,saved.text
    assert saved.json()['analysis_available'] is False and saved.json()['discount']==50


def test_multiple_product_offers_are_capped_at_50_per_order(clients):
    alice,bob,merchant,sessions=clients
    with sessions() as db:
        original=db.get(SKUFitProfile,'SKU_1078')
        values={column.name:getattr(original,column.name) for column in SKUFitProfile.__table__.columns if column.name!='updated_at'}
        values['sku_id']='SKU_OTHER';db.add(SKUFitProfile(**values));db.commit()
    extra=[{**item,'sku_id':'SKU_OTHER'} for item in ITEMS]
    save(alice,ITEMS+extra)
    assert choose(alice).status_code==200
    result=choose(alice,sku_id='SKU_OTHER')
    assert result.status_code==200,result.text
    assert len(result.json()['items'])==2
    assert result.json()['quote']['discount']==50
