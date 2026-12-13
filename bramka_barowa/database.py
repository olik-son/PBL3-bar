from sqlalchemy import BigInteger, Boolean, CheckConstraint, Column, Float, ForeignKey, Integer, String, Text, select
from sqlalchemy.dialects.postgresql import insert
from sqlalchemy.ext.asyncio import create_async_engine, async_sessionmaker
from sqlalchemy.orm import declarative_base

from config import DATABASE_URL, DATABASE_PASSWORD

# ================= BAZA DANYCH =================

Base = declarative_base()
engine = None
Session = None


class Glass(Base):
    __tablename__ = "glasses"

    glass_id = Column(BigInteger, primary_key=True, autoincrement=False)
    mass_g = Column(Float, nullable=False)
    tare_g = Column(Float)  # None oznacza, ze szklanka nie byla jeszcze tarowana
    received_at_ms = Column(BigInteger, nullable=False)
    table_id = Column(Integer)
    manual_table_id = Column(Integer)


# ================= MENU I ZAMOWIENIA =================

class Drink(Base):
    __tablename__ = "drinks"

    drink_id = Column(Integer, primary_key=True)
    name = Column(String(80), nullable=False)
    price_grosz = Column(Integer, nullable=False)
    available = Column(Boolean, nullable=False, default=True)
    __table_args__ = (CheckConstraint("price_grosz >= 0"),)


class Order(Base):
    __tablename__ = "orders"

    order_id = Column(String(36), primary_key=True)  # klucz zadania chroni przed podwojnym zamowieniem
    table_id = Column(Integer, nullable=False)
    created_at_ms = Column(BigInteger, nullable=False)
    request_data = Column(Text, nullable=False)  # koszyk do porownania przy ponowieniu zadania


class OrderItem(Base):
    __tablename__ = "order_items"

    item_id = Column(Integer, primary_key=True)
    order_id = Column(String(36), ForeignKey("orders.order_id"), nullable=False, index=True)
    drink_id = Column(Integer, ForeignKey("drinks.drink_id"), nullable=False)
    name = Column(String(80), nullable=False)
    price_grosz = Column(Integer, nullable=False)  # cena z chwili zlozenia zamowienia
    status = Column(String(16), nullable=False, default="new")
    # Kazdy napoj ma osobny wiersz i osobny status.
    __table_args__ = (
        CheckConstraint("price_grosz >= 0"),
        CheckConstraint("status IN ('new', 'preparing', 'ready', 'delivered', 'cancelled')"),
    )


# ================= POLACZENIE =================

async def init_database():
    global engine, Session
    engine = create_async_engine(DATABASE_URL, pool_pre_ping=True,
                                 connect_args={"password": DATABASE_PASSWORD})
    Session = async_sessionmaker(engine, expire_on_commit=False)
    # Tworzymy brakujace tabele w istniejacej bazie PostgreSQL.
    async with engine.begin() as connection:
        await connection.run_sync(Base.metadata.create_all)
    # Przykladowe napoje dodajemy tylko przy pustym menu; potem edytuje je obsluga.
    async with Session.begin() as session:
        if await session.scalar(select(Drink.drink_id).limit(1)) is None:
            session.add_all([
                Drink(name="Sok pomarańczowy", price_grosz=1200),
                Drink(name="Sok jabłkowy", price_grosz=1200),
                Drink(name="Sok arbuzowy", price_grosz=1500),
            ])


async def close_database():
    if engine is not None:
        await engine.dispose()


# ================= ZAPIS I ODCZYT =================

async def save_glass(glass_id, mass_g, tare_g, received_at_ms, table_id=None, manual_table_id=None):
    values = {"mass_g": mass_g, "tare_g": tare_g, "received_at_ms": received_at_ms,
              "table_id": table_id, "manual_table_id": manual_table_id}
    statement = insert(Glass).values(glass_id=glass_id, **values)
    # Ta sama szklanka ma zawsze jeden wiersz; kolejny zapis go aktualizuje.
    statement = statement.on_conflict_do_update(index_elements=["glass_id"], set_=values)
    async with Session.begin() as session:
        await session.execute(statement)


async def load_glasses():
    async with Session() as session:
        result = await session.scalars(select(Glass))
        return result.all()
