import {api, ApiError, addButton, addText, errorMessage, getElement, money, preview, setupPage, statusNames} from "../common";
import {sampleMenu} from "../preview";
import type {Drink, Order} from "../types";

type CartItem = Drink & {quantity: number};
type Cart = Record<number, CartItem>;
type LastOrder = {order_id: string; table_id: number};
type PendingOrder = {key: string; cart: Cart; body: {table_id: number; items: {drink_id: number; quantity: number}[]}};

// ================= STAN APLIKACJI =================

let menu: Drink[] = [];
let cart: Cart = {};
let tableId: number | null = null;
let sending = false;
let orderLoading = false;
const message = getElement("message");
const tableInput = getElement<HTMLInputElement>("table-input");
const sendButton = getElement<HTMLButtonElement>("send-order");

function readStorage<T>(key: string): T | null {
  try { return JSON.parse(localStorage.getItem(key) || "null") as T | null; } catch { return null; }
}

let pending = preview ? null : readStorage<PendingOrder>("pbl3-pending-order");
let lastOrder = preview ? null : readStorage<LastOrder>("pbl3-last-order");
if (pending) {
  tableId = pending.body.table_id;
  tableInput.value = String(tableId);
  cart = pending.cart;
  message.textContent = "Poprzednie wysłanie nie zostało potwierdzone. Ponów to samo zamówienie.";
}

// ================= STOLIK I MENU =================

getElement("table-form").addEventListener("submit", event => {
  event.preventDefault();
  if (pending || sending) return;
  const selected = Number(tableInput.value);
  if (!Number.isSafeInteger(selected) || selected < 1) return;
  if (selected !== tableId && Object.keys(cart).length && !confirm("Zmiana stolika wyczyści koszyk. Kontynuować?")) return;
  if (selected !== tableId) cart = {};
  tableId = selected;
  message.textContent = "";
  render();
});

async function loadMenu() {
  const info = getElement("menu-message");
  try {
    menu = preview ? sampleMenu : await api<Drink[]>("/api/menu");
    info.textContent = menu.length ? "" : "Menu jest obecnie puste.";
    render();
  } catch (error) { info.textContent = errorMessage(error); }
}

function changeQuantity(drink: Drink, amount: number) {
  if (!tableId || pending || sending) return;
  if (!cart[drink.drink_id]) cart[drink.drink_id] = {...drink, quantity: 0};
  cart[drink.drink_id].quantity += amount;
  if (cart[drink.drink_id].quantity <= 0) delete cart[drink.drink_id];
  render();
}

// ================= WYSWIETLANIE =================

function render() {
  const locked = sending || Boolean(pending);
  const tableSelected = tableId && Number(tableInput.value) === tableId;
  tableInput.disabled = locked;
  document.querySelector<HTMLButtonElement>("#table-form button")!.disabled = locked;
  getElement("table-message").textContent = tableSelected ? `Zamawiasz do stolika ${tableId}.` : "Wybierz i zatwierdź numer swojego stolika.";
  const menuList = getElement("menu-list");
  menuList.textContent = "";
  for (const drink of menu) {
    const card = addText(menuList, "article", "");
    card.className = "card drink-card";
    addText(card, "span", "MENU / NAPOJE").className = "eyebrow";
    addText(card, "h3", drink.name);
    addText(card, "p", money(drink.price_grosz)).className = "price";
    addButton(card, "Dodaj do koszyka +", () => changeQuantity(drink, 1), !tableSelected || locked);
  }
  const cartList = getElement("cart-list");
  cartList.textContent = "";
  let total = 0;
  for (const drink of Object.values(cart)) {
    const line = addText(cartList, "li", "");
    addText(line, "span", `${drink.name} · ${money(drink.price_grosz * drink.quantity)}`);
    const controls = addText(line, "div", "");
    controls.className = "row";
    addButton(controls, "−", () => changeQuantity(drink, -1), locked).setAttribute("aria-label", `Zmniejsz ilość: ${drink.name}`);
    addText(controls, "span", `${drink.quantity} szt.`);
    addButton(controls, "+", () => changeQuantity(drink, 1), locked).setAttribute("aria-label", `Zwiększ ilość: ${drink.name}`);
    total += drink.price_grosz * drink.quantity;
  }
  if (!Object.keys(cart).length) addText(cartList, "li", "Koszyk jest pusty.");
  getElement("total").textContent = `Razem: ${money(total)}`;
  sendButton.disabled = preview || sending || !tableSelected || !Object.keys(cart).length;
  sendButton.textContent = preview ? "Zamawianie wymaga API" : sending ? "Wysyłanie…" : pending ? "Ponów wysłanie" : "Zamów";
}

// ================= WYSYLANIE ZAMOWIENIA =================

sendButton.addEventListener("click", async () => {
  if (preview || sending || !tableId || Number(tableInput.value) !== tableId || !Object.keys(cart).length) return;
  sending = true;
  try {
    if (!pending) {
      pending = {key: crypto.randomUUID(), cart, body: {table_id: tableId,
        items: Object.values(cart).map(drink => ({drink_id: drink.drink_id, quantity: drink.quantity}))}};
    }
    // Klucz i koszyk zostaja w przegladarce do potwierdzenia odbioru.
    localStorage.setItem("pbl3-pending-order", JSON.stringify(pending));
    render();
    const order = await api<{order_id: string}>("/api/orders", {method: "POST",
      headers: {"Content-Type": "application/json", "Idempotency-Key": pending.key},
      body: JSON.stringify(pending.body)});
    lastOrder = {order_id: order.order_id, table_id: tableId};
    localStorage.setItem("pbl3-last-order", JSON.stringify(lastOrder));
    localStorage.removeItem("pbl3-pending-order");
    pending = null;
    cart = {};
    message.textContent = "Zamówienie zostało przyjęte.";
    await refreshOrder();
  } catch (error) {
    // Przy bledzie danych mozna poprawic koszyk. Przy braku odpowiedzi zachowujemy klucz.
    if (error instanceof ApiError && error.status === 400) {
      pending = null;
      localStorage.removeItem("pbl3-pending-order");
    }
    message.textContent = errorMessage(error);
  } finally { sending = false; render(); }
});

// ================= STATUS ZAMOWIENIA =================

async function refreshOrder() {
  if (!lastOrder || orderLoading) return;
  orderLoading = true;
  const info = getElement("order-message");
  try {
    const order = await api<Order>(`/api/orders/${lastOrder.order_id}`);
    info.textContent = `Stolik ${order.table_id} · ${new Date(order.created_at_ms).toLocaleString("pl-PL")}`;
    const list = getElement("order-list");
    list.textContent = "";
    for (const item of order.items) {
      const line = addText(list, "li", "");
      addText(line, "span", `${item.name} · ${money(item.price_grosz)}`);
      addText(line, "span", statusNames[item.status]).className = "badge";
    }
  } catch (error) { info.textContent = `Nie odświeżono statusu. ${errorMessage(error)}`; }
  finally { orderLoading = false; }
}

getElement("refresh-menu").addEventListener("click", loadMenu);
tableInput.addEventListener("input", render);
setupPage();
render();
loadMenu();
if (!preview) { refreshOrder(); setInterval(refreshOrder, 3000); } // polling co 3 sekundy zgodnie z dokumentacja
