from uuid import uuid4
import pytest
from fastapi.testclient import TestClient
from sqlalchemy import create_engine
from sqlalchemy.orm import sessionmaker
from sqlalchemy.pool import StaticPool
from app.main import app
from app.database import Base, get_db, SessionLocal
from app.models import SKUFitProfile
from app.commerce_models import Account, AccountSession
from app.auth import password_hash
from app.services.model_service import model_service

PASSWORD = 'Test-only-password-482!'
ITEMS = [dict(sku_id='SKU_1078', size=size, quantity=1) for size in ['M','L']]


@pytest.fixture()
def clients():
    engine = create_engine('sqlite://', connect_args={'check_same_thread':False}, poolclass=StaticPool)
    Base.metadata.create_all(engine)
    sessions = sessionmaker(bind=engine)
    with SessionLocal() as source, sessions() as db:
        for sku_id in ['SKU_1078', 'DEMO_MEN_SHIRT_01', 'DEMO_MEN_TROUSERS_01', 'DEMO_WOMEN_KURTA_01', 'DEMO_MEN_KURTA_01']:
            sku = source.get(SKUFitProfile,sku_id)
            db.add(SKUFitProfile(**{column.name:getattr(sku,column.name) for column in SKUFitProfile.__table__.columns if column.name!='updated_at'}))
        db.add(Account(id=str(uuid4()),email='merchant@test.local',name='Merchant',role='merchant',password_hash=password_hash(PASSWORD)))
        db.commit()
    def get_test_db():
        with sessions() as db:
            yield db
    app.dependency_overrides[get_db]=get_test_db
    try:
        with TestClient(app) as alice:
            bob,merchant=TestClient(app),TestClient(app)
            for client,email in [(alice,'alice@test.local'),(bob,'bob@test.local')]:
                response=client.post('/api/v1/auth/register',json=dict(name=email.split('@')[0],email=email,password=PASSWORD))
                assert response.status_code==200,response.text
            assert merchant.post('/api/v1/auth/login',json=dict(email='merchant@test.local',password=PASSWORD)).status_code==200
            yield alice,bob,merchant,sessions
            bob.close();merchant.close()
    finally:
        app.dependency_overrides.pop(get_db,None)
        engine.dispose()


def cart_request(**changes):
    return dict(session_id='pipeline-session',user_id='ignored-user-id',user_hist_return_rate=.95,
                history_source='actual',items=ITEMS,**changes)


def create_order(client,key=None):
    return client.post('/api/v1/customer/orders',json=dict(items=ITEMS,
        idempotency_key=key or str(uuid4()),session_id='pipeline-session'))


def test_sessions_and_merchant_authorization(clients):
    alice,bob,merchant,sessions=clients
    assert alice.get('/api/v1/auth/me').json()['role']=='customer'
    assert alice.get('/api/v1/merchant/activity').status_code==403
    assert bob.post('/api/v1/auth/register',json=dict(name='Escalate',email='admin@test.local',password=PASSWORD,role='merchant')).status_code==422
    assert merchant.get('/api/v1/merchant/activity').status_code==200
    cookie=alice.cookies.get('retaincart_session')
    with sessions() as db:
        assert db.query(AccountSession).filter_by(token_hash=cookie).first() is None
        assert all(record.password_hash!=PASSWORD for record in db.query(Account).all())
    assert alice.post('/api/v1/auth/logout').status_code==200
    assert alice.get('/api/v1/auth/me').status_code==401
    assert alice.post('/api/v1/auth/login',json=dict(email='alice@test.local',password=PASSWORD)).status_code==200


def test_cart_saved_per_account_and_server_history(clients):
    alice,bob,merchant,sessions=clients
    assert alice.put('/api/v1/customer/cart',json=dict(items=ITEMS)).status_code==200
    assert alice.get('/api/v1/customer/cart').json()['items']==ITEMS
    assert bob.get('/api/v1/customer/cart').json()['items']==[]
    first=alice.post('/api/v1/evaluate-cart',json=cart_request()).json()
    assert first['history_source']=='new_customer_prior'
    assert first['history_used']==.15
    assert first['evaluation_id']
    again=alice.post('/api/v1/evaluate-cart',json=cart_request()).json()
    assert again['evaluation_id']==first['evaluation_id']
    activity = merchant.get('/api/v1/merchant/activity').json()
    assert activity['stats']['cart_checks']==1
    saved = activity['evaluations'][0]
    assert saved['customer']=={'id':alice.get('/api/v1/auth/me').json()['id'], 'name':'alice'}
    assert saved['history_source']=='new_customer_prior'
    assert saved['history_used']==.15
    event=dict(evaluation_id=first['evaluation_id'],sku_id='SKU_1078',action='kept_choices')
    assert bob.post('/api/v1/customer/guidance-decisions',json=event).status_code==404
    assert alice.post('/api/v1/customer/guidance-decisions',json=event).status_code==200
    assert merchant.get('/api/v1/merchant/activity').json()['stats']['guidance_actions']['kept_choices']==1
    response = bob.post('/api/v1/evaluate-cart', json=dict(
        session_id='bob-cart', user_id='bob', items=ITEMS, user_hist_return_rate=.6, history_source='simulated'))
    assert response.status_code==200
    checks = merchant.get('/api/v1/merchant/activity').json()['evaluations']
    by_customer = {check['customer']['name']:check for check in checks}
    assert by_customer['alice']['history_used']==.15
    assert by_customer['bob']['history_used']==.6
    assert by_customer['bob']['history_source']=='simulated'
    assert by_customer['alice']['customer']['id']!=by_customer['bob']['customer']['id']


def test_order_delivery_return_updates_next_prediction(clients):
    alice,bob,merchant,sessions=clients
    key=str(uuid4())
    response=create_order(alice,key)
    assert response.status_code==200,response.text
    order=response.json()
    assert order['project_order'] is True
    assert create_order(alice,key).json()['id']==order['id']
    assert len(alice.get('/api/v1/customer/orders').json()['orders'])==1
    assert bob.get('/api/v1/customer/orders').json()['orders']==[]
    line=order['items'][0]
    assert alice.post(f"/api/v1/customer/order-lines/{line['id']}/return",json=dict(quantity=1,reason='too_small')).status_code==404
    assert alice.post(f"/api/v1/merchant/orders/{order['id']}/deliver").status_code==403
    assert merchant.post(f"/api/v1/merchant/orders/{order['id']}/deliver").status_code==200
    assert bob.post(f"/api/v1/customer/order-lines/{line['id']}/return",json=dict(quantity=1,reason='too_small')).status_code==404
    returned=alice.post(f"/api/v1/customer/order-lines/{line['id']}/return",json=dict(quantity=1,reason='too_small'))
    assert returned.status_code==200,returned.text
    assert returned.json()['history']['return_rate']==.5
    assert alice.post(f"/api/v1/customer/order-lines/{line['id']}/return",json=dict(quantity=1,reason='too_small')).status_code==409
    result=alice.post('/api/v1/evaluate-cart',json=cart_request()).json()
    assert result['history_used']==.5 and result['history_source']=='recorded'
    stats=merchant.get('/api/v1/merchant/activity').json()['stats']
    assert stats['orders']==1 and stats['delivered_items']==2 and stats['returned_items']==1 and stats['return_rate']==.5


def test_checkout_survives_model_failure(clients,monkeypatch):
    alice,bob,merchant,sessions=clients
    def unavailable(*args,**kwargs):
        raise RuntimeError('model unavailable')
    monkeypatch.setattr(model_service,'predict_and_explain',unavailable)
    response=create_order(alice)
    assert response.status_code==200,response.text
    assert response.json()['analysis_available'] is False
    assert all(line['predicted_risk'] is None for line in response.json()['items'])


def test_integration_sandbox_does_not_pollute_merchant_activity(clients):
    alice,bob,merchant,sessions=clients
    payload=cart_request(context='integration_sandbox')
    payload.update(history_source='simulated',user_hist_return_rate=.35)
    two=alice.post('/api/v1/evaluate-cart',json=payload)
    assert two.status_code==200,two.text
    assert two.json()['evaluation_id'] is None
    assert two.json()['cart_summary']['bracketing_detected'] is True
    payload['items']=ITEMS[:1]
    one=alice.post('/api/v1/evaluate-cart',json=payload)
    assert one.status_code==200,one.text
    assert one.json()['cart_summary']['bracketing_detected'] is False
    assert one.json()['item_evaluations'][0]['return_probability'] != two.json()['item_evaluations'][0]['return_probability']
    assert merchant.get('/api/v1/merchant/activity').json()['stats']['cart_checks']==0
    assert alice.get('/api/v1/customer/orders').json()['orders']==[]
