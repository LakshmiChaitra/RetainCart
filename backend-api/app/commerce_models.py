from sqlalchemy import Column, String, Integer, Float, Numeric, DateTime, ForeignKey, Text, UniqueConstraint, func
from app.database import Base


class Account(Base):
    __tablename__ = 'accounts'
    id = Column(String(36), primary_key=True)
    email = Column(String(254), unique=True, nullable=False, index=True)
    name = Column(String(80), nullable=False)
    password_hash = Column(String(512), nullable=False)
    role = Column(String(16), nullable=False, default='customer')
    created_at = Column(DateTime, server_default=func.current_timestamp(), nullable=False)


class AccountSession(Base):
    __tablename__ = 'account_sessions'
    token_hash = Column(String(64), primary_key=True)
    account_id = Column(String(36), ForeignKey('accounts.id'), nullable=False, index=True)
    expires_at = Column(DateTime, nullable=False)


class SavedCart(Base):
    __tablename__ = 'saved_carts'
    account_id = Column(String(36), ForeignKey('accounts.id'), primary_key=True)
    items_json = Column(Text, nullable=False, default='[]')


class CartEvaluation(Base):
    __tablename__ = 'cart_evaluations'
    __table_args__ = (UniqueConstraint('account_id', 'session_id', 'input_hash'),)
    id = Column(String(36), primary_key=True)
    account_id = Column(String(36), ForeignKey('accounts.id'), nullable=False, index=True)
    session_id = Column(String(128), nullable=False)
    input_hash = Column(String(64), nullable=False)
    cart_json = Column(Text, nullable=False)
    response_json = Column(Text, nullable=False)
    history_used = Column(Float, nullable=False)
    history_source = Column(String(32), nullable=False)
    created_at = Column(DateTime, server_default=func.current_timestamp(), nullable=False)


class GuidanceDecision(Base):
    __tablename__ = 'guidance_decisions'
    id = Column(String(36), primary_key=True)
    account_id = Column(String(36), ForeignKey('accounts.id'), nullable=False, index=True)
    evaluation_id = Column(String(36), ForeignKey('cart_evaluations.id'), nullable=False)
    sku_id = Column(String(32), nullable=False)
    action = Column(String(32), nullable=False)
    selected_size = Column(String(16))
    created_at = Column(DateTime, server_default=func.current_timestamp(), nullable=False)


class ProjectOrder(Base):
    __tablename__ = 'project_orders'
    __table_args__ = (UniqueConstraint('account_id', 'idempotency_key'),)
    id = Column(String(36), primary_key=True)
    account_id = Column(String(36), ForeignKey('accounts.id'), nullable=False, index=True)
    idempotency_key = Column(String(128), nullable=False)
    status = Column(String(16), nullable=False, default='placed')
    total = Column(Numeric(12, 2), nullable=False)
    evaluation_id = Column(String(36), ForeignKey('cart_evaluations.id'))
    created_at = Column(DateTime, server_default=func.current_timestamp(), nullable=False)
    delivered_at = Column(DateTime)


class ProjectOrderLine(Base):
    __tablename__ = 'project_order_lines'
    id = Column(String(36), primary_key=True)
    order_id = Column(String(36), ForeignKey('project_orders.id'), nullable=False, index=True)
    sku_id = Column(String(32), nullable=False)
    name = Column(String(255), nullable=False)
    size = Column(String(16), nullable=False)
    quantity = Column(Integer, nullable=False)
    returned_quantity = Column(Integer, nullable=False, default=0)
    price = Column(Numeric(10, 2), nullable=False)
    unit_cost = Column(Numeric(10, 2), nullable=False)
    predicted_risk = Column(Float)


class RecordedReturn(Base):
    __tablename__ = 'recorded_returns'
    id = Column(String(36), primary_key=True)
    line_id = Column(String(36), ForeignKey('project_order_lines.id'), nullable=False, index=True)
    quantity = Column(Integer, nullable=False)
    reason = Column(String(40), nullable=False)
    created_at = Column(DateTime, server_default=func.current_timestamp(), nullable=False)


class FitCreditOffer(Base):
    __tablename__ = 'fit_credit_offers'
    id = Column(String(36), primary_key=True)
    account_id = Column(String(36), ForeignKey('accounts.id'), nullable=False, index=True)
    sku_id = Column(String(32), nullable=False)
    selected_size = Column(String(16), nullable=False)
    source_cart_json = Column(Text, nullable=False)
    expires_at = Column(DateTime, nullable=False)
    redeemed_order_id = Column(String(36), ForeignKey('project_orders.id'), unique=True)
    created_at = Column(DateTime, server_default=func.current_timestamp(), nullable=False)


class OrderFitDiscount(Base):
    __tablename__ = 'order_fit_discounts'
    order_id = Column(String(36), ForeignKey('project_orders.id'), primary_key=True)
    offer_id = Column(String(36), ForeignKey('fit_credit_offers.id'), unique=True, nullable=False)
    amount = Column(Numeric(10, 2), nullable=False)
