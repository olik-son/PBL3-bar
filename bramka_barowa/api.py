import json
import secrets
import time
from pathlib import Path
from uuid import UUID

from flask import Blueprint, Flask, abort, request, send_from_directory
from sqlalchemy import select
from sqlalchemy.dialects.postgresql import insert
from sqlalchemy.exc import SQLAlchemyError
from werkzeug.exceptions import HTTPException

import database as db
import localization
import szklanki
from config import STAFF_USER, STAFF_PASSWORD

# ================= LOGOWANIE OBSLUGI =================

app = Flask(__name__)
staff = Blueprint("staff", __name__, url_prefix="/api")


@staff.before_request
def require_staff():
    if not STAFF_USER or not STAFF_PASSWORD:
        abort(503, description="Uzupelnij STAFF_USER i STAFF_PASSWORD w .env.")
    credentials = request.authorization
    if credentials is not None and credentials.type == "basic":
        user_ok = secrets.compare_digest((credentials.username or "").encode(), STAFF_USER.encode())
        password_ok = secrets.compare_digest((credentials.password or "").encode(), STAFF_PASSWORD.encode())
        if user_ok and password_ok:
            return
    return {"detail": "Wymagane logowanie obslugi."}, 401, {"WWW-Authenticate": "Basic"}


@app.errorhandler(HTTPException)
def http_error(error):
    response = error.get_response()
    response.data = json.dumps({"detail": error.description})
    response.content_type = "application/json"
    return response


@app.errorhandler(SQLAlchemyError)
def database_error(error):
    return {"detail": "Blad zapisu lub odczytu bazy danych."}, 503


# ================= ODCZYT JSON =================

def read_json(required, optional=()):
    data = request.get_json()
    if not isinstance(data, dict):
        abort(400, description="Dane musza byc obiektem JSON.")
    for field in required:
        if field not in data:
            abort(400, description=f"Brak pola {field}.")
    for field in data:
        if field not in required and field not in optional:
            abort(400, description=f"Nieznane pole {field}.")
    return data


# ================= MENU =================

def read_drink():
    data = read_json(("name", "price_grosz"), ("available",))
    name = data["name"]
    price = data["price_grosz"]
    available = data.get("available", True)
    if not isinstance(name, str) or not 1 <= len(name.strip()) <= 80:
        abort(400, description="Nazwa napoju musi miec od 1 do 80 znakow.")
    if type(price) is not int or price < 0:
        abort(400, description="Cena musi byc nieujemna liczba calkowita w groszach.")
    if type(available) is not bool:
        abort(400, description="Dostepnosc musi miec wartosc true lub false.")
    return {"name": name.strip(), "price_grosz": price, "available": available}


def drink_data(drink):
    return {"drink_id": drink.drink_id, "name": drink.name,
            "price_grosz": drink.price_grosz, "available": drink.available}


@app.get("/api/menu")
async def get_menu():
    async with db.Session() as session:
        drinks = await session.scalars(select(db.Drink).where(
            db.Drink.available.is_(True)).order_by(db.Drink.drink_id))
        return [drink_data(drink) for drink in drinks]


@staff.get("/bar/menu")
async def get_staff_menu():
    async with db.Session() as session:
        drinks = await session.scalars(select(db.Drink).order_by(db.Drink.drink_id))
        return [drink_data(drink) for drink in drinks]


@staff.post("/bar/menu")
async def add_drink():
    data = read_drink()
    async with db.Session.begin() as session:
        drink = db.Drink(name=data["name"], price_grosz=data["price_grosz"], available=data["available"])
        session.add(drink)
        await session.flush()
        return drink_data(drink)


@staff.put("/bar/menu/<int:drink_id>")
async def edit_drink(drink_id):
    data = read_drink()
    async with db.Session.begin() as session:
        drink = await session.get(db.Drink, drink_id, with_for_update=True)
        if drink is None:
            abort(404, description="Nie ma takiego napoju.")
        drink.name = data["name"]
        drink.price_grosz = data["price_grosz"]
        drink.available = data["available"]
        return drink_data(drink)


# ================= ZAPIS ZAMOWIENIA Z WEBOWKI =================

@app.post("/api/orders")
async def save_order():
    data = read_json(("table_id", "items"))
    try:
        order_id = str(UUID(request.headers.get("Idempotency-Key", "")))
    except ValueError:
        abort(400, description="Naglowek Idempotency-Key musi zawierac UUID.")
    if type(data["table_id"]) is not int or data["table_id"] < 1:
        abort(400, description="Niepoprawny numer stolika.")
    if not isinstance(data["items"], list) or not data["items"]:
        abort(400, description="Koszyk musi zawierac przynajmniej jedna pozycje.")
    for item in data["items"]:
        if not isinstance(item, dict) or set(item) != {"drink_id", "quantity"}:
            abort(400, description="Pozycja musi zawierac drink_id i quantity.")
        if type(item["drink_id"]) is not int or item["drink_id"] < 1:
            abort(400, description="Niepoprawny identyfikator napoju.")
        if type(item["quantity"]) is not int or item["quantity"] < 1:
            abort(400, description="Liczba napojow musi byc dodatnia i calkowita.")
    request_data = json.dumps(data)
    async with db.Session.begin() as session:
        statement = insert(db.Order).values(
            order_id=order_id, table_id=data["table_id"], request_data=request_data,
            created_at_ms=int(time.time() * 1000))
        statement = statement.on_conflict_do_nothing().returning(db.Order.order_id)
        if await session.scalar(statement) is None:
            existing = await session.get(db.Order, order_id)
            if json.loads(existing.request_data) != data:
                abort(409, description="Ten klucz dotyczy innego koszyka.")
            return {"order_id": order_id}
        for item in data["items"]:
            drink = await session.get(db.Drink, item["drink_id"])
            if drink is None or not drink.available:
                abort(400, description="Wybrany napoj jest niedostepny.")
            # Cene pobieramy z bazy. Kazdy napoj ma osobny wiersz i status.
            for _ in range(item["quantity"]):
                session.add(db.OrderItem(order_id=order_id, drink_id=drink.drink_id,
                                         name=drink.name, price_grosz=drink.price_grosz))
    return {"order_id": order_id}


# ================= ODCZYT I STATUSY ZAMOWIEN =================

async def read_orders(order_id=None):
    async with db.Session() as session:
        query = select(db.Order).order_by(db.Order.created_at_ms)
        if order_id is not None:
            query = query.where(db.Order.order_id == order_id)
        rows = (await session.scalars(query)).all()
        result = {}
        for order in rows:
            result[order.order_id] = {"order_id": order.order_id, "table_id": order.table_id,
                                      "created_at_ms": order.created_at_ms, "items": []}
        if result:
            items = await session.scalars(select(db.OrderItem).where(
                db.OrderItem.order_id.in_(result)).order_by(db.OrderItem.item_id))
            for item in items:
                result[item.order_id]["items"].append({
                    "item_id": item.item_id, "name": item.name,
                    "price_grosz": item.price_grosz, "status": item.status})
        return list(result.values())


@app.get("/api/orders/<uuid:order_id>")
async def get_order(order_id):
    orders = await read_orders(str(order_id))
    if not orders:
        abort(404, description="Nie ma takiego zamowienia.")
    return orders[0]


@staff.get("/bar/orders")
async def get_staff_orders():
    return await read_orders()


@staff.patch("/order-items/<int:item_id>/status")
async def set_status(item_id):
    data = read_json(("status",))
    status = data["status"]
    if status not in ("new", "preparing", "ready", "delivered", "cancelled"):
        abort(400, description="Nieznany status.")
    async with db.Session.begin() as session:
        item = await session.get(db.OrderItem, item_id, with_for_update=True)
        if item is None:
            abort(404, description="Nie ma takiej pozycji.")
        # Kolejnosc statusow wybiera webowka, API zapisuje wskazana wartosc.
        item.status = status
    return {"status": status}


# ================= SZKLANKI =================

def glass_data(glass_id):
    return {"glass_id": glass_id, **szklanki.glasses[glass_id],
            "table_id": localization.get_table(glass_id),
            "manual_table_id": localization.locations.get(glass_id, {}).get("manual_table_id"),
            **szklanki.get_state(glass_id)}


@staff.get("/glasses")
async def get_glasses():
    return [glass_data(glass_id) for glass_id in szklanki.glasses]


@staff.get("/tables/<int:table_id>/glasses")
async def get_table_glasses(table_id):
    return [glass_data(glass_id) for glass_id in szklanki.glasses
            if localization.get_table(glass_id) == table_id]


@staff.post("/glasses/<int:glass_id>/tare")
async def tare_glass(glass_id):
    async with szklanki.state_lock:
        glass = szklanki.glasses.get(glass_id)
        if glass is None:
            abort(404, description="Nie ma takiej szklanki.")
        if szklanki.is_stale(glass_id):
            abort(409, description="Nie mozna tarowac nieaktualnego pomiaru.")
        location = localization.locations.get(glass_id, {})
        new_tare = glass["mass_g"]
        await db.save_glass(glass_id, glass["mass_g"], new_tare, glass["received_at_ms"],
                            location.get("table_id"), location.get("manual_table_id"))
        glass["tare_g"] = new_tare
        return glass_data(glass_id)


@staff.patch("/glasses/<int:glass_id>/table")
async def set_table(glass_id):
    data = read_json((), ("table_id",))
    table_id = data.get("table_id")
    if table_id is not None and (type(table_id) is not int or table_id < 1):
        abort(400, description="Numer stolika musi byc dodatnia liczba calkowita lub null.")
    async with szklanki.state_lock:
        glass = szklanki.glasses.get(glass_id)
        location = localization.locations.get(glass_id)
        if glass is None or location is None:
            abort(404, description="Brak szklanki lub jej lokalizacji.")
        await db.save_glass(glass_id, glass["mass_g"], glass["tare_g"], glass["received_at_ms"],
                            location["table_id"], table_id)
        localization.set_manual_table(glass_id, table_id)
        return glass_data(glass_id)


# ================= PLIKI APLIKACJI PWA =================

readers_dir = Path(__file__).resolve().parent.parent / "odbiorniki" / "dist"


@app.get("/<filename>")
def shared_file(filename):
    if filename not in ("mark.svg", "leaves.svg", "icon-192.png", "icon-512.png"):
        abort(404)
    return send_from_directory(readers_dir, filename)


@app.get("/assets/<path:filename>")
def built_file(filename):
    return send_from_directory(readers_dir / "assets", filename)


@app.get("/<panel>/", defaults={"filename": "index.html"})
@app.get("/<panel>/<path:filename>")
def panel_file(panel, filename):
    if panel not in ("klient", "bar"):
        abort(404)
    if not (readers_dir / panel / "index.html").exists():
        abort(503, description="Najpierw wykonaj npm run build w katalogu odbiorniki.")
    mimetype = "application/manifest+json" if filename == "manifest.webmanifest" else None
    return send_from_directory(readers_dir / panel, filename, mimetype=mimetype)


app.register_blueprint(staff)
