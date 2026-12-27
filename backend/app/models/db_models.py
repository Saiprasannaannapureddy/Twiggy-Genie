
from sqlalchemy import Column, Integer, String, Float, Text, UniqueConstraint
from backend.app.core.database import Base


class UserDB(Base):
    __tablename__ = "users"

    id = Column(Integer, primary_key=True, index=True)
    user_id = Column(String, unique=True, index=True, nullable=False)
    name = Column(String, nullable=False)
    email = Column(String, unique=True, index=True, nullable=False)
    password = Column(String, nullable=False)
    address = Column(String, nullable=True)
    diet = Column(String, default="non-veg")
    allergens = Column(Text, default="[]")
    default_budget = Column(Float, default=1000)


class CartDB(Base):
    __tablename__ = "cart_items"

    id = Column(Integer, primary_key=True, index=True)
    user_id = Column(String, nullable=False, index=True)
    dish_id = Column(String, nullable=False)
    quantity = Column(Integer, default=1)

    __table_args__ = (
        UniqueConstraint("user_id", "dish_id"),
    )


class OrderDB(Base):
    __tablename__ = "orders"

    id = Column(Integer, primary_key=True, index=True)
    order_id = Column(String, unique=True, index=True, nullable=False)
    user_id = Column(String, nullable=False, index=True)
    restaurant_id = Column(String, nullable=False)
    items = Column(Text, nullable=False)
    total_amount = Column(Float, nullable=False)
    status = Column(String, default="PLACED")
    created_at = Column(String, nullable=False)


class ConfirmationDB(Base):
    __tablename__ = "confirmations"

    id = Column(Integer, primary_key=True, index=True)
    confirmation_id = Column(String, unique=True, index=True, nullable=False)
    user_id = Column(String, nullable=False, index=True)
    restaurant_id = Column(String, nullable=False)
    items = Column(Text, nullable=False)
    total_amount = Column(Float, nullable=False)
    expires_at = Column(String, nullable=False)


class GenieConversationDB(Base):
    __tablename__ = "genie_conversations"

    id = Column(Integer, primary_key=True, index=True)
    user_id = Column(String, unique=True, index=True, nullable=False)
    conversation_data = Column(Text, default="{}")
    updated_at = Column(String, nullable=True)
