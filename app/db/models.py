# app/db/models.py
import enum
from datetime import datetime
from typing import Optional

from sqlalchemy import (
    Column,
    Integer,
    String,
    DateTime,
    Enum,
    ForeignKey,
    Float,
    Text,
    JSON,
    Boolean,
    Numeric,
    Index,
)
from sqlalchemy.orm import relationship, Mapped, mapped_column
from app.db.base import Base
from app.core.config import settings


class RoleEnum(str, enum.Enum):
    buyer = "buyer"
    seller = "seller"
    admin = "admin"


class DealStatusEnum(str, enum.Enum):
    OPEN = "OPEN"
    NEGOTIATING = "NEGOTIATING"
    CLOSED = "CLOSED"
    CANCELLED = "CANCELLED"


class DocumentTypeEnum(str, enum.Enum):
    ICPO = "ICPO"
    SCO = "SCO"
    PROCEDURE = "PROCEDURE"


class TransactionTypeEnum(str, enum.Enum):
    COMMISSION = "COMMISSION"
    ESCROW = "ESCROW"
    DISBURSEMENT = "DISBURSEMENT"


class TransactionStatusEnum(str, enum.Enum):
    PENDING = "PENDING"
    SUCCESS = "SUCCESS"
    FAILED = "FAILED"


class User(Base):
    __tablename__ = "users"
    id: Mapped[int] = mapped_column(Integer, primary_key=True, index=True)
    email: Mapped[str] = mapped_column(String(255), unique=True, index=True, nullable=False)
    hashed_password: Mapped[str] = mapped_column(String(255), nullable=False)
    full_name: Mapped[Optional[str]] = mapped_column(String(255), nullable=True)
    role: Mapped[RoleEnum] = mapped_column(Enum(RoleEnum), default=RoleEnum.buyer, nullable=False)
    is_active: Mapped[bool] = mapped_column(Boolean, default=True, nullable=False)
    created_at: Mapped[datetime] = mapped_column(DateTime, default=datetime.utcnow, nullable=False)

    profile: Mapped["Profile"] = relationship("Profile", back_populates="user", uselist=False)
    deals_as_buyer: Mapped[list["Deal"]] = relationship("Deal", back_populates="buyer", foreign_keys="Deal.buyer_id")
    deals_as_seller: Mapped[list["Deal"]] = relationship("Deal", back_populates="seller", foreign_keys="Deal.seller_id")
    messages: Mapped[list["Message"]] = relationship("Message", back_populates="sender")


class Profile(Base):
    __tablename__ = "profiles"
    id: Mapped[int] = mapped_column(Integer, primary_key=True)
    user_id: Mapped[int] = mapped_column(Integer, ForeignKey("users.id", ondelete="CASCADE"), unique=True, nullable=False)
    company: Mapped[Optional[str]] = mapped_column(String(255))
    country: Mapped[str] = mapped_column(String(100), default=settings.DEFAULT_COUNTRY)
    province_state: Mapped[Optional[str]] = mapped_column(String(100))
    phone: Mapped[Optional[str]] = mapped_column(String(50))
    created_at: Mapped[datetime] = mapped_column(DateTime, default=datetime.utcnow, nullable=False)

    user: Mapped["User"] = relationship("User", back_populates="profile")


class Deal(Base):
    __tablename__ = "deals"
    id: Mapped[int] = mapped_column(Integer, primary_key=True, index=True)
    title: Mapped[str] = mapped_column(String(255), nullable=False)
    description: Mapped[Optional[str]] = mapped_column(Text)
    trade_type: Mapped[Optional[str]] = mapped_column(String(100))
    country: Mapped[str] = mapped_column(String(100), default=settings.DEFAULT_COUNTRY)
    province_state: Mapped[Optional[str]] = mapped_column(String(100))
    currency: Mapped[str] = mapped_column(String(10), default=settings.DEFAULT_CURRENCY)

    buyer_id: Mapped[int] = mapped_column(Integer, ForeignKey("users.id"), nullable=False)
    seller_id: Mapped[int] = mapped_column(Integer, ForeignKey("users.id"), nullable=False)

    # Negotiation inputs
    buyer_offer_min: Mapped[Optional[float]] = mapped_column(Float)       # buyer min offer
    buyer_limit_max: Mapped[Optional[float]] = mapped_column(Float)       # buyer max willingness
    seller_offer_min_ask: Mapped[Optional[float]] = mapped_column(Float)  # seller min ask
    seller_reserve_max_ask: Mapped[Optional[float]] = mapped_column(Float)# seller max ask

    # Computed
    recommended_price: Mapped[Optional[float]] = mapped_column(Float)
    recommended_low: Mapped[Optional[float]] = mapped_column(Float)
    recommended_high: Mapped[Optional[float]] = mapped_column(Float)
    recommendation_reason: Mapped[Optional[str]] = mapped_column(Text)

    # Commission
    commission_percentage: Mapped[float] = mapped_column(Float, default=settings.DEFAULT_COMMISSION_PERCENT)
    commission_amount: Mapped[Optional[float]] = mapped_column(Float)

    status: Mapped[DealStatusEnum] = mapped_column(Enum(DealStatusEnum), default=DealStatusEnum.OPEN)
    created_at: Mapped[datetime] = mapped_column(DateTime, default=datetime.utcnow, nullable=False)
    updated_at: Mapped[datetime] = mapped_column(DateTime, default=datetime.utcnow, nullable=False)

    buyer: Mapped["User"] = relationship("User", foreign_keys=[buyer_id], back_populates="deals_as_buyer")
    seller: Mapped["User"] = relationship("User", foreign_keys=[seller_id], back_populates="deals_as_seller")
    messages: Mapped[list["Message"]] = relationship("Message", back_populates="deal", cascade="all, delete-orphan")
    documents: Mapped[list["Document"]] = relationship("Document", back_populates="deal", cascade="all, delete-orphan")
    transactions: Mapped[list["Transaction"]] = relationship("Transaction", back_populates="deal", cascade="all, delete-orphan")

    __table_args__ = (
        Index("ix_deals_status_created", "status", "created_at"),
    )


class Message(Base):
    __tablename__ = "messages"
    id: Mapped[int] = mapped_column(Integer, primary_key=True)
    deal_id: Mapped[int] = mapped_column(Integer, ForeignKey("deals.id", ondelete="CASCADE"), index=True, nullable=False)
    sender_id: Mapped[int] = mapped_column(Integer, ForeignKey("users.id", ondelete="SET NULL"), nullable=False)
    body: Mapped[str] = mapped_column(Text, nullable=False)
    created_at: Mapped[datetime] = mapped_column(DateTime, default=datetime.utcnow, nullable=False)

    deal: Mapped["Deal"] = relationship("Deal", back_populates="messages")
    sender: Mapped["User"] = relationship("User", back_populates="messages")


class Document(Base):
    __tablename__ = "documents"
    id: Mapped[int] = mapped_column(Integer, primary_key=True)
    deal_id: Mapped[int] = mapped_column(Integer, ForeignKey("deals.id", ondelete="CASCADE"), index=True, nullable=False)
    doc_type: Mapped[DocumentTypeEnum] = mapped_column(Enum(DocumentTypeEnum), nullable=False)
    html_path: Mapped[Optional[str]] = mapped_column(String(512))
    pdf_path: Mapped[Optional[str]] = mapped_column(String(512))
    metadata: Mapped[Optional[dict]] = mapped_column(JSON)
    created_at: Mapped[datetime] = mapped_column(DateTime, default=datetime.utcnow, nullable=False)

    deal: Mapped["Deal"] = relationship("Deal", back_populates="documents")


class Transaction(Base):
    __tablename__ = "transactions"
    id: Mapped[int] = mapped_column(Integer, primary_key=True)
    deal_id: Mapped[int] = mapped_column(Integer, ForeignKey("deals.id", ondelete="CASCADE"), index=True, nullable=False)
    amount: Mapped[float] = mapped_column(Float, nullable=False)
    currency: Mapped[str] = mapped_column(String(10), default=settings.DEFAULT_CURRENCY)
    type: Mapped[TransactionTypeEnum] = mapped_column(Enum(TransactionTypeEnum), nullable=False)
    status: Mapped[TransactionStatusEnum] = mapped_column(Enum(TransactionStatusEnum), default=TransactionStatusEnum.PENDING)
    provider: Mapped[str] = mapped_column(String(50), default="MOCK")
    provider_ref: Mapped[Optional[str]] = mapped_column(String(255))
    created_at: Mapped[datetime] = mapped_column(DateTime, default=datetime.utcnow, nullable=False)

    deal: Mapped["Deal"] = relationship("Deal", back_populates="transactions")


class AuditLog(Base):
    __tablename__ = "audit_logs"
    id: Mapped[int] = mapped_column(Integer, primary_key=True)
    deal_id: Mapped[Optional[int]] = mapped_column(Integer, ForeignKey("deals.id", ondelete="SET NULL"), index=True)
    user_id: Mapped[Optional[int]] = mapped_column(Integer, ForeignKey("users.id", ondelete="SET NULL"), index=True)
    action: Mapped[str] = mapped_column(String(100), nullable=False)
    details: Mapped[Optional[dict]] = mapped_column(JSON)
    created_at: Mapped[datetime] = mapped_column(DateTime, default=datetime.utcnow, nullable=False)
