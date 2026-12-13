import {api, ApiError, addButton, addText, errorMessage, getElement, money, preview, setupPage, statusNames} from "../common";
import {sampleMenu} from "../preview";
import type {Drink, Glass, Order, Status} from "../types";

// ================= LOGOWANIE I API =================

let auth = "";
let glasses: Glass[] = [];
let orders: Order[] = [];
let menu: Drink[] = [];
let connected = false;
let refreshing = false;
let busy = false;
const message = getElement("message");
const dashboard = getElement("dashboard");
const loginForm = getElement<HTMLFormElement>("login-form");

function staffApi<T>(url: string, options: RequestInit = {}): Promise<T> {
  return api<T>(url, {...options, headers: {"Content-Type": "application/json", "Authorization": auth}});
}

loginForm.addEventListener("submit", async event => {
  event.preventDefault();
  if (busy) return;
  busy = true;
  const info = getElement("login-message");
  let text = "";
  const login = getElement<HTMLInputElement>("user").value + ":" + getElement<HTMLInputElement>("password").value;
  for (const byte of new TextEncoder().encode(login)) text += String.fromCharCode(byte);
  auth = "Basic " + btoa(text);
  try {
    menu = await staffApi<Drink[]>("/api/bar/menu");
    getElement<HTMLInputElement>("password").value = "";
    info.textContent = "";
    loginForm.hidden = true;
    dashboard.hidden = false;
    renderMenu();
    await refresh();
  } catch (error) { auth = ""; info.textContent = errorMessage(error); }
  finally { busy = false; render(); }
});

function logout() {
  auth = ""; // dane logowania sa tylko w pamieci, nie zapisujemy ich w przegladarce
  glasses = []; orders = []; menu = [];
  connected = false;
  dashboard.hidden = true;
  loginForm.hidden = false;
  getElement<HTMLInputElement>("password").value = "";
  getElement("glass-list").textContent = "";
  getElement("order-list").textContent = "";
  getElement("menu-list").textContent = "";
  getElement<HTMLFormElement>("menu-form").reset();
}

// ================= ODSWIEZANIE DANYCH =================

async function refresh() {
  if (preview || !auth || refreshing) return;
  refreshing = true;
  const currentAuth = auth;
  try {
    const data = await Promise.all([staffApi<Glass[]>("/api/glasses"), staffApi<Order[]>("/api/bar/orders")]);
    if (auth !== currentAuth) return;
    [glasses, orders] = data;
    connected = true;
    message.textContent = "Ostatnia aktualizacja: " + new Date().toLocaleTimeString("pl-PL");
  } catch (error) {
    if (auth !== currentAuth) return;
    connected = false;
    message.textContent = errorMessage(error) + " Wyświetlone dane mogą być nieaktualne.";
    if (error instanceof ApiError && error.status === 401) logout();
  } finally { refreshing = false; render(); }
}

async function change(url: string, body: unknown, method = "PATCH") {
  if (preview || busy || !connected) return;
  busy = true;
  render();
  try {
    await staffApi(url, {method, body: body === null ? undefined : JSON.stringify(body)});
    await refresh();
  } catch (error) { message.textContent = errorMessage(error); }
  finally { busy = false; render(); }
}

function visibleTable(tableId: number | null) {
  const filter = getElement<HTMLInputElement>("table-filter").value;
  return !filter || Number(filter) === tableId;
}

// ================= STAN SZKLANEK =================

function renderGlasses() {
  const list = getElement("glass-list");
  list.textContent = "";
  for (const glass of glasses) {
    if (!visibleTable(glass.table_id)) continue;
    const stale = glass.stale || !connected;
    const low = !stale && glass.present && glass.fill_percent !== null && glass.fill_percent < 20;
    const card = addText(list, "article", "");
    card.className = "card" + (stale ? " stale" : low ? " low" : "");
    addText(card, "h3", `Stolik ${glass.table_id ?? "—"} / szklanka ${glass.glass_id}`);
    let status = "Wymaga tarowania";
    if (glass.present === false) status = "Brak szklanki";
    if (glass.present === true) status = low ? "Mało napoju" : "Szklanka na stoliku";
    if (stale) status = "Pomiar nieaktualny";
    addText(card, "span", status).className = "badge";
    if (glass.fill_percent !== null) {
      addText(card, "p", `${stale ? "Ostatnie napełnienie" : "Napełnienie"}: ${glass.fill_percent}%`);
      const meter = document.createElement("meter");
      meter.min = 0; meter.max = 100; meter.value = glass.fill_percent;
      meter.setAttribute("aria-label", "Napełnienie szklanki");
      card.appendChild(meter);
    }
    addText(card, "p", `Masa: ${glass.mass_g.toFixed(1)} g · tara: ${glass.tare_g === null ? "brak" : glass.tare_g.toFixed(1) + " g"}`);
    const controls = addText(card, "div", "");
    controls.className = "row";
    addButton(controls, "Taruj", () => {
      if (confirm("Postaw pustą szklankę na podstawce. Zapisać tarę?")) change(`/api/glasses/${glass.glass_id}/tare`, null, "POST");
    }, busy || stale);
    addButton(controls, "Zmień stolik", () => {
      const value = prompt("Numer stolika:", String(glass.table_id ?? ""));
      if (value === null) return;
      const tableId = Number(value);
      if (!Number.isSafeInteger(tableId) || tableId < 1) { message.textContent = "Podaj poprawny numer stolika."; return; }
      change(`/api/glasses/${glass.glass_id}/table`, {table_id: tableId});
    }, busy || !connected);
    if (glass.manual_table_id !== null) addButton(controls, "Przywróć automat", () => change(
      `/api/glasses/${glass.glass_id}/table`, {table_id: null}), busy || !connected);
  }
  if (!list.children.length) addText(list, "p", "Brak szklanek dla tego widoku.");
}

// ================= STATUSY ZAMOWIEN =================

const nextStatus: Partial<Record<Status, Status>> = {new: "preparing", preparing: "ready", ready: "delivered"};
const nextLabel: Partial<Record<Status, string>> = {new: "Przygotuj", preparing: "Gotowe", ready: "Dostarczono"};

function renderOrders() {
  const list = getElement("order-list");
  list.textContent = "";
  for (const order of orders) {
    if (!visibleTable(order.table_id)) continue;
    const active = order.items.some(item => nextStatus[item.status]);
    if (!active && !getElement<HTMLInputElement>("show-finished").checked) continue;
    const card = addText(list, "article", "");
    card.className = "card";
    addText(card, "h3", `Stolik ${order.table_id} / ${order.order_id.slice(0, 8)}`);
    addText(card, "small", new Date(order.created_at_ms).toLocaleString("pl-PL"));
    const items = addText(card, "ul", "");
    items.className = "lines";
    for (const item of order.items) {
      const line = addText(items, "li", "");
      addText(line, "span", `${item.name} · ${money(item.price_grosz)}`);
      addText(line, "span", statusNames[item.status]).className = "badge";
      const controls = addText(line, "div", "");
      controls.className = "row";
      const url = `/api/order-items/${item.item_id}/status`;
      if (nextStatus[item.status]) {
        addButton(controls, nextLabel[item.status]!, () => change(url, {status: nextStatus[item.status]}), busy || !connected);
        addButton(controls, "Anuluj", () => {
          if (confirm(`Anulować: ${item.name}?`)) change(url, {status: "cancelled"});
        }, busy || !connected);
      }
    }
  }
  if (!list.children.length) addText(list, "p", "Brak zamówień dla tego widoku.");
}

function render() { if (auth || preview) { renderGlasses(); renderOrders(); } }

// ================= EDYCJA MENU =================

function renderMenu() {
  const select = getElement<HTMLSelectElement>("drink-select");
  select.textContent = "";
  addText(select, "option", "Nowy napój").value = "";
  const list = getElement("menu-list");
  list.textContent = "";
  for (const drink of menu) {
    addText(select, "option", drink.name).value = String(drink.drink_id);
    const line = addText(list, "li", "");
    addText(line, "span", drink.name + (drink.available ? "" : " · niedostępny"));
    addText(line, "span", money(drink.price_grosz));
  }
  if (!menu.length) addText(list, "li", "Menu jest puste.");
}

getElement<HTMLSelectElement>("drink-select").addEventListener("change", () => {
  const drink = menu.find(item => item.drink_id === Number(getElement<HTMLSelectElement>("drink-select").value));
  getElement<HTMLInputElement>("drink-name").value = drink ? drink.name : "";
  getElement<HTMLInputElement>("drink-price").value = drink ? (drink.price_grosz / 100).toFixed(2) : "";
  getElement<HTMLInputElement>("drink-available").checked = drink ? drink.available : true;
});

getElement<HTMLFormElement>("menu-form").addEventListener("submit", async event => {
  event.preventDefault();
  if (preview || busy || !connected) return;
  busy = true;
  const info = getElement("menu-message");
  const drinkId = getElement<HTMLSelectElement>("drink-select").value;
  const data = {name: getElement<HTMLInputElement>("drink-name").value.trim(),
    price_grosz: Math.round(Number(getElement<HTMLInputElement>("drink-price").value) * 100),
    available: getElement<HTMLInputElement>("drink-available").checked};
  try {
    await staffApi("/api/bar/menu" + (drinkId ? `/${drinkId}` : ""), {method: drinkId ? "PUT" : "POST", body: JSON.stringify(data)});
    menu = await staffApi<Drink[]>("/api/bar/menu");
    renderMenu();
    getElement<HTMLFormElement>("menu-form").reset();
    info.textContent = "Zapisano menu.";
  } catch (error) { info.textContent = errorMessage(error); }
  finally { busy = false; render(); }
});

getElement("logout").addEventListener("click", logout);
getElement("refresh").addEventListener("click", refresh);
getElement<HTMLInputElement>("table-filter").addEventListener("input", render);
getElement<HTMLInputElement>("show-finished").addEventListener("change", renderOrders);
setupPage();
if (preview) {
  menu = sampleMenu;
  loginForm.hidden = true;
  dashboard.hidden = false;
  getElement("logout").hidden = true;
  getElement("refresh").hidden = true;
  for (const element of getElement<HTMLFormElement>("menu-form").elements) {
    if (element instanceof HTMLInputElement || element instanceof HTMLSelectElement || element instanceof HTMLButtonElement) element.disabled = true;
  }
  message.textContent = "Podgląd panelu. Szklanki i zamówienia pojawią się po podłączeniu API.";
  renderMenu();
  render();
} else setInterval(refresh, 3000); // polling co 3 sekundy zgodnie z dokumentacja
