import type {Status} from "./types";

// ================= WSPOLNE FUNKCJE =================

export const preview = new URLSearchParams(location.search).get("podglad") === "1";
export const statusNames: Record<Status, string> = {
  new: "Nowe", preparing: "W przygotowaniu", ready: "Gotowe", delivered: "Dostarczone", cancelled: "Anulowane"
};

export function getElement<T extends HTMLElement = HTMLElement>(id: string): T {
  const element = document.getElementById(id);
  if (!element) throw new Error(`Brak elementu strony: ${id}`);
  return element as T;
}

export function money(grosz: number): string {
  return (grosz / 100).toLocaleString("pl-PL", {style: "currency", currency: "PLN"});
}

export function addText<K extends keyof HTMLElementTagNameMap>(parent: HTMLElement, tag: K, text: string): HTMLElementTagNameMap[K] {
  const element = document.createElement(tag);
  element.textContent = text;
  parent.appendChild(element);
  return element;
}

export function addButton(parent: HTMLElement, text: string, action: () => void, disabled = false): HTMLButtonElement {
  const button = addText(parent, "button", text);
  button.type = "button";
  button.disabled = disabled;
  button.addEventListener("click", action);
  return button;
}

export class ApiError extends Error {
  status: number;
  constructor(message: string, status: number) { super(message); this.status = status; }
}

export function errorMessage(error: unknown): string {
  return error instanceof Error ? error.message : "Nie udało się wykonać operacji.";
}

export async function api<T>(url: string, options: RequestInit = {}): Promise<T> {
  if (preview) throw new Error("To jest podgląd strony. Zapis wymaga połączenia z API.");
  let response: Response;
  try { response = await fetch(url, {cache: "no-store", ...options}); }
  catch { throw new Error("Brak połączenia z serwerem."); }
  let data: unknown;
  try { data = await response.json(); }
  catch { throw new Error("Serwer nie zwrócił poprawnej odpowiedzi."); }
  if (!response.ok) {
    const detail = data && typeof data === "object" && "detail" in data ? String(data.detail) : "Błąd serwera.";
    throw new ApiError(detail, response.status);
  }
  return data as T;
}

// ================= INSTALACJA I PODGLAD =================

interface InstallEvent extends Event { prompt(): Promise<void>; }

export function setupPage(): void {
  getElement("preview-note").hidden = !preview;
  if (preview) {
    for (const link of document.querySelectorAll<HTMLAnchorElement>("a[data-panel]")) {
      link.search = "?podglad=1";
    }
  }
  let installEvent: InstallEvent | null = null;
  const button = getElement<HTMLButtonElement>("install");
  window.addEventListener("beforeinstallprompt", event => {
    event.preventDefault();
    installEvent = event as InstallEvent;
    button.hidden = false;
  });
  button.addEventListener("click", async () => {
    if (!installEvent) return;
    await installEvent.prompt();
    installEvent = null;
    button.hidden = true;
  });
  window.addEventListener("appinstalled", () => { button.hidden = true; });
}
