// SPDX-License-Identifier: MIT
// Copyright (c) 2026 Orefie
/* Panneau « LSB » : ouvre une session, puis affiche la page de la box. */
const RENEW_MS = 10 * 60 * 1000;

class LsbPanel extends HTMLElement {
  constructor() {
    super();
    this.attachShadow({ mode: "open" }).innerHTML = `
      <style>
        :host { display: flex; flex-direction: column; height: 100vh; height: 100dvh; background: #101418; }
        header { flex: none; display: none; align-items: center; height: 48px; color: #fff;
                 padding-top: env(safe-area-inset-top); }
        :host([narrow]) header { display: flex; }
        button { width: 48px; height: 48px; padding: 12px; border: 0; background: none; cursor: pointer; }
        svg { fill: #fff; display: block; }
        iframe { flex: 1; width: 100%; min-height: 0; border: 0; }
        p { color: #fff; font: 16px sans-serif; text-align: center; padding: 24px; }
      </style>
      <header><button aria-label="Menu"><svg viewBox="0 0 24 24"><path d="M3 6h18v2H3zm0 5h18v2H3zm0 5h18v2H3z"/></svg></button></header>
      <p hidden></p>`;
    this.shadowRoot.querySelector("button").onclick = () =>
      this.dispatchEvent(new Event("hass-toggle-menu", { bubbles: true, composed: true }));
    this._visible = () => { if (!document.hidden) this._renew(); };
  }

  set narrow(v) { this.toggleAttribute("narrow", !!v); }

  set hass(v) {
    const first = !this._hass;
    this._hass = v;
    if (first && this.isConnected) this._renew();
  }

  connectedCallback() {
    this._timer = setInterval(() => this._renew(), RENEW_MS);
    document.addEventListener("visibilitychange", this._visible);
    if (this._hass) this._renew();
  }

  disconnectedCallback() {
    clearInterval(this._timer);
    document.removeEventListener("visibilitychange", this._visible);
  }

  async _renew() {
    const msg = this.shadowRoot.querySelector("p");
    try {
      const r = await this._hass.fetchWithAuth("/api/lsb/session", { method: "POST" });
      if (!r.ok) throw new Error(r.status);
    } catch (e) {
      if (!this._frame) {
        msg.textContent = "Home Assistant ne répond pas, nouvel essai...";
        msg.hidden = false;
        setTimeout(() => this.isConnected && !this._frame && this._renew(), 5000);
      }
      return;
    }
    msg.hidden = true;
    if (this._frame) return;
    this._frame = document.createElement("iframe");
    this._frame.src = "/api/lsb/ui/";
    this._frame.title = "LOSSLESS SOUND BOX";
    this.shadowRoot.append(this._frame);
  }
}

customElements.define("lsb-panel", LsbPanel);
