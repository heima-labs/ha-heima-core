// node_modules/@lit/reactive-element/css-tag.js
var ie = globalThis, se = ie.ShadowRoot && (ie.ShadyCSS === void 0 || ie.ShadyCSS.nativeShadow) && "adoptedStyleSheets" in Document.prototype && "replace" in CSSStyleSheet.prototype, ge = Symbol(), Ye = /* @__PURE__ */ new WeakMap(), W = class {
  constructor(e, t, i) {
    if (this._$cssResult$ = !0, i !== ge) throw Error("CSSResult is not constructable. Use `unsafeCSS` or `css` instead.");
    this.cssText = e, this.t = t;
  }
  get styleSheet() {
    let e = this.o, t = this.t;
    if (se && e === void 0) {
      let i = t !== void 0 && t.length === 1;
      i && (e = Ye.get(t)), e === void 0 && ((this.o = e = new CSSStyleSheet()).replaceSync(this.cssText), i && Ye.set(t, e));
    }
    return e;
  }
  toString() {
    return this.cssText;
  }
}, Xe = (n) => new W(typeof n == "string" ? n : n + "", void 0, ge), ve = (n, ...e) => {
  let t = n.length === 1 ? n[0] : e.reduce((i, s, o) => i + ((a) => {
    if (a._$cssResult$ === !0) return a.cssText;
    if (typeof a == "number") return a;
    throw Error("Value passed to 'css' function must be a 'css' function result: " + a + ". Use 'unsafeCSS' to pass non-literal values, but take care to ensure page security.");
  })(s) + n[o + 1], n[0]);
  return new W(t, n, ge);
}, et = (n, e) => {
  if (se) n.adoptedStyleSheets = e.map((t) => t instanceof CSSStyleSheet ? t : t.styleSheet);
  else for (let t of e) {
    let i = document.createElement("style"), s = ie.litNonce;
    s !== void 0 && i.setAttribute("nonce", s), i.textContent = t.cssText, n.appendChild(i);
  }
}, be = se ? (n) => n : (n) => n instanceof CSSStyleSheet ? ((e) => {
  let t = "";
  for (let i of e.cssRules) t += i.cssText;
  return Xe(t);
})(n) : n;

// node_modules/@lit/reactive-element/reactive-element.js
var { is: ei, defineProperty: ti, getOwnPropertyDescriptor: ii, getOwnPropertyNames: si, getOwnPropertySymbols: oi, getPrototypeOf: ni } = Object, oe = globalThis, tt = oe.trustedTypes, ai = tt ? tt.emptyScript : "", ri = oe.reactiveElementPolyfillSupport, L = (n, e) => n, ye = { toAttribute(n, e) {
  switch (e) {
    case Boolean:
      n = n ? ai : null;
      break;
    case Object:
    case Array:
      n = n == null ? n : JSON.stringify(n);
  }
  return n;
}, fromAttribute(n, e) {
  let t = n;
  switch (e) {
    case Boolean:
      t = n !== null;
      break;
    case Number:
      t = n === null ? null : Number(n);
      break;
    case Object:
    case Array:
      try {
        t = JSON.parse(n);
      } catch {
        t = null;
      }
  }
  return t;
} }, st = (n, e) => !ei(n, e), it = { attribute: !0, type: String, converter: ye, reflect: !1, useDefault: !1, hasChanged: st };
Symbol.metadata ??= Symbol("metadata"), oe.litPropertyMetadata ??= /* @__PURE__ */ new WeakMap();
var x = class extends HTMLElement {
  static addInitializer(e) {
    this._$Ei(), (this.l ??= []).push(e);
  }
  static get observedAttributes() {
    return this.finalize(), this._$Eh && [...this._$Eh.keys()];
  }
  static createProperty(e, t = it) {
    if (t.state && (t.attribute = !1), this._$Ei(), this.prototype.hasOwnProperty(e) && ((t = Object.create(t)).wrapped = !0), this.elementProperties.set(e, t), !t.noAccessor) {
      let i = Symbol(), s = this.getPropertyDescriptor(e, i, t);
      s !== void 0 && ti(this.prototype, e, s);
    }
  }
  static getPropertyDescriptor(e, t, i) {
    let { get: s, set: o } = ii(this.prototype, e) ?? { get() {
      return this[t];
    }, set(a) {
      this[t] = a;
    } };
    return { get: s, set(a) {
      let r = s?.call(this);
      o?.call(this, a), this.requestUpdate(e, r, i);
    }, configurable: !0, enumerable: !0 };
  }
  static getPropertyOptions(e) {
    return this.elementProperties.get(e) ?? it;
  }
  static _$Ei() {
    if (this.hasOwnProperty(L("elementProperties"))) return;
    let e = ni(this);
    e.finalize(), e.l !== void 0 && (this.l = [...e.l]), this.elementProperties = new Map(e.elementProperties);
  }
  static finalize() {
    if (this.hasOwnProperty(L("finalized"))) return;
    if (this.finalized = !0, this._$Ei(), this.hasOwnProperty(L("properties"))) {
      let t = this.properties, i = [...si(t), ...oi(t)];
      for (let s of i) this.createProperty(s, t[s]);
    }
    let e = this[Symbol.metadata];
    if (e !== null) {
      let t = litPropertyMetadata.get(e);
      if (t !== void 0) for (let [i, s] of t) this.elementProperties.set(i, s);
    }
    this._$Eh = /* @__PURE__ */ new Map();
    for (let [t, i] of this.elementProperties) {
      let s = this._$Eu(t, i);
      s !== void 0 && this._$Eh.set(s, t);
    }
    this.elementStyles = this.finalizeStyles(this.styles);
  }
  static finalizeStyles(e) {
    let t = [];
    if (Array.isArray(e)) {
      let i = new Set(e.flat(1 / 0).reverse());
      for (let s of i) t.unshift(be(s));
    } else e !== void 0 && t.push(be(e));
    return t;
  }
  static _$Eu(e, t) {
    let i = t.attribute;
    return i === !1 ? void 0 : typeof i == "string" ? i : typeof e == "string" ? e.toLowerCase() : void 0;
  }
  constructor() {
    super(), this._$Ep = void 0, this.isUpdatePending = !1, this.hasUpdated = !1, this._$Em = null, this._$Ev();
  }
  _$Ev() {
    this._$ES = new Promise((e) => this.enableUpdating = e), this._$AL = /* @__PURE__ */ new Map(), this._$E_(), this.requestUpdate(), this.constructor.l?.forEach((e) => e(this));
  }
  addController(e) {
    (this._$EO ??= /* @__PURE__ */ new Set()).add(e), this.renderRoot !== void 0 && this.isConnected && e.hostConnected?.();
  }
  removeController(e) {
    this._$EO?.delete(e);
  }
  _$E_() {
    let e = /* @__PURE__ */ new Map(), t = this.constructor.elementProperties;
    for (let i of t.keys()) this.hasOwnProperty(i) && (e.set(i, this[i]), delete this[i]);
    e.size > 0 && (this._$Ep = e);
  }
  createRenderRoot() {
    let e = this.shadowRoot ?? this.attachShadow(this.constructor.shadowRootOptions);
    return et(e, this.constructor.elementStyles), e;
  }
  connectedCallback() {
    this.renderRoot ??= this.createRenderRoot(), this.enableUpdating(!0), this._$EO?.forEach((e) => e.hostConnected?.());
  }
  enableUpdating(e) {
  }
  disconnectedCallback() {
    this._$EO?.forEach((e) => e.hostDisconnected?.());
  }
  attributeChangedCallback(e, t, i) {
    this._$AK(e, i);
  }
  _$ET(e, t) {
    let i = this.constructor.elementProperties.get(e), s = this.constructor._$Eu(e, i);
    if (s !== void 0 && i.reflect === !0) {
      let o = (i.converter?.toAttribute !== void 0 ? i.converter : ye).toAttribute(t, i.type);
      this._$Em = e, o == null ? this.removeAttribute(s) : this.setAttribute(s, o), this._$Em = null;
    }
  }
  _$AK(e, t) {
    let i = this.constructor, s = i._$Eh.get(e);
    if (s !== void 0 && this._$Em !== s) {
      let o = i.getPropertyOptions(s), a = typeof o.converter == "function" ? { fromAttribute: o.converter } : o.converter?.fromAttribute !== void 0 ? o.converter : ye;
      this._$Em = s;
      let r = a.fromAttribute(t, o.type);
      this[s] = r ?? this._$Ej?.get(s) ?? r, this._$Em = null;
    }
  }
  requestUpdate(e, t, i, s = !1, o) {
    if (e !== void 0) {
      let a = this.constructor;
      if (s === !1 && (o = this[e]), i ??= a.getPropertyOptions(e), !((i.hasChanged ?? st)(o, t) || i.useDefault && i.reflect && o === this._$Ej?.get(e) && !this.hasAttribute(a._$Eu(e, i)))) return;
      this.C(e, t, i);
    }
    this.isUpdatePending === !1 && (this._$ES = this._$EP());
  }
  C(e, t, { useDefault: i, reflect: s, wrapped: o }, a) {
    i && !(this._$Ej ??= /* @__PURE__ */ new Map()).has(e) && (this._$Ej.set(e, a ?? t ?? this[e]), o !== !0 || a !== void 0) || (this._$AL.has(e) || (this.hasUpdated || i || (t = void 0), this._$AL.set(e, t)), s === !0 && this._$Em !== e && (this._$Eq ??= /* @__PURE__ */ new Set()).add(e));
  }
  async _$EP() {
    this.isUpdatePending = !0;
    try {
      await this._$ES;
    } catch (t) {
      Promise.reject(t);
    }
    let e = this.scheduleUpdate();
    return e != null && await e, !this.isUpdatePending;
  }
  scheduleUpdate() {
    return this.performUpdate();
  }
  performUpdate() {
    if (!this.isUpdatePending) return;
    if (!this.hasUpdated) {
      if (this.renderRoot ??= this.createRenderRoot(), this._$Ep) {
        for (let [s, o] of this._$Ep) this[s] = o;
        this._$Ep = void 0;
      }
      let i = this.constructor.elementProperties;
      if (i.size > 0) for (let [s, o] of i) {
        let { wrapped: a } = o, r = this[s];
        a !== !0 || this._$AL.has(s) || r === void 0 || this.C(s, void 0, o, r);
      }
    }
    let e = !1, t = this._$AL;
    try {
      e = this.shouldUpdate(t), e ? (this.willUpdate(t), this._$EO?.forEach((i) => i.hostUpdate?.()), this.update(t)) : this._$EM();
    } catch (i) {
      throw e = !1, this._$EM(), i;
    }
    e && this._$AE(t);
  }
  willUpdate(e) {
  }
  _$AE(e) {
    this._$EO?.forEach((t) => t.hostUpdated?.()), this.hasUpdated || (this.hasUpdated = !0, this.firstUpdated(e)), this.updated(e);
  }
  _$EM() {
    this._$AL = /* @__PURE__ */ new Map(), this.isUpdatePending = !1;
  }
  get updateComplete() {
    return this.getUpdateComplete();
  }
  getUpdateComplete() {
    return this._$ES;
  }
  shouldUpdate(e) {
    return !0;
  }
  update(e) {
    this._$Eq &&= this._$Eq.forEach((t) => this._$ET(t, this[t])), this._$EM();
  }
  updated(e) {
  }
  firstUpdated(e) {
  }
};
x.elementStyles = [], x.shadowRootOptions = { mode: "open" }, x[L("elementProperties")] = /* @__PURE__ */ new Map(), x[L("finalized")] = /* @__PURE__ */ new Map(), ri?.({ ReactiveElement: x }), (oe.reactiveElementVersions ??= []).push("2.1.2");

// node_modules/lit-html/lit-html.js
var je = globalThis, ot = (n) => n, ne = je.trustedTypes, nt = ne ? ne.createPolicy("lit-html", { createHTML: (n) => n }) : void 0, _t = "$lit$", C = `lit$${Math.random().toFixed(9).slice(2)}$`, ht = "?" + C, ci = `<${ht}>`, R = document, V = () => R.createComment(""), K = (n) => n === null || typeof n != "object" && typeof n != "function", Ce = Array.isArray, li = (n) => Ce(n) || typeof n?.[Symbol.iterator] == "function", $e = `[ \t\n\f\r]`, G = /<(?:(!--|\/[^a-zA-Z])|(\/?[a-zA-Z][^>\s]*)|(\/?$))/g, at = /-->/g, rt = />/g, P = RegExp(`>|${$e}(?:([^\\s"'>=/]+)(${$e}*=${$e}*(?:[^ \t\n\f\r"'\`<>=]|("|')|))|$)`, "g"), ct = /'/g, lt = /"/g, ut = /^(?:script|style|textarea|title)$/i, Ee = (n) => (e, ...t) => ({ _$litType$: n, strings: e, values: t }), l = Ee(1), Ci = Ee(2), Ei = Ee(3), I = Symbol.for("lit-noChange"), b = Symbol.for("lit-nothing"), dt = /* @__PURE__ */ new WeakMap(), F = R.createTreeWalker(R, 129);
function pt(n, e) {
  if (!Ce(n) || !n.hasOwnProperty("raw")) throw Error("invalid template strings array");
  return nt !== void 0 ? nt.createHTML(e) : e;
}
var di = (n, e) => {
  let t = n.length - 1, i = [], s, o = e === 2 ? "<svg>" : e === 3 ? "<math>" : "", a = G;
  for (let r = 0; r < t; r++) {
    let c = n[r], _, h, d = -1, u = 0;
    for (; u < c.length && (a.lastIndex = u, h = a.exec(c), h !== null); ) u = a.lastIndex, a === G ? h[1] === "!--" ? a = at : h[1] !== void 0 ? a = rt : h[2] !== void 0 ? (ut.test(h[2]) && (s = RegExp("</" + h[2], "g")), a = P) : h[3] !== void 0 && (a = P) : a === P ? h[0] === ">" ? (a = s ?? G, d = -1) : h[1] === void 0 ? d = -2 : (d = a.lastIndex - h[2].length, _ = h[1], a = h[3] === void 0 ? P : h[3] === '"' ? lt : ct) : a === lt || a === ct ? a = P : a === at || a === rt ? a = G : (a = P, s = void 0);
    let p = a === P && n[r + 1].startsWith("/>") ? " " : "";
    o += a === G ? c + ci : d >= 0 ? (i.push(_), c.slice(0, d) + _t + c.slice(d) + C + p) : c + C + (d === -2 ? r : p);
  }
  return [pt(n, o + (n[t] || "<?>") + (e === 2 ? "</svg>" : e === 3 ? "</math>" : "")), i];
}, Q = class n {
  constructor({ strings: e, _$litType$: t }, i) {
    let s;
    this.parts = [];
    let o = 0, a = 0, r = e.length - 1, c = this.parts, [_, h] = di(e, t);
    if (this.el = n.createElement(_, i), F.currentNode = this.el.content, t === 2 || t === 3) {
      let d = this.el.content.firstChild;
      d.replaceWith(...d.childNodes);
    }
    for (; (s = F.nextNode()) !== null && c.length < r; ) {
      if (s.nodeType === 1) {
        if (s.hasAttributes()) for (let d of s.getAttributeNames()) if (d.endsWith(_t)) {
          let u = h[a++], p = s.getAttribute(d).split(C), f = /([.?@])?(.*)/.exec(u);
          c.push({ type: 1, index: o, name: f[2], strings: p, ctor: f[1] === "." ? ke : f[1] === "?" ? Se : f[1] === "@" ? Ae : M }), s.removeAttribute(d);
        } else d.startsWith(C) && (c.push({ type: 6, index: o }), s.removeAttribute(d));
        if (ut.test(s.tagName)) {
          let d = s.textContent.split(C), u = d.length - 1;
          if (u > 0) {
            s.textContent = ne ? ne.emptyScript : "";
            for (let p = 0; p < u; p++) s.append(d[p], V()), F.nextNode(), c.push({ type: 2, index: ++o });
            s.append(d[u], V());
          }
        }
      } else if (s.nodeType === 8) if (s.data === ht) c.push({ type: 2, index: o });
      else {
        let d = -1;
        for (; (d = s.data.indexOf(C, d + 1)) !== -1; ) c.push({ type: 7, index: o }), d += C.length - 1;
      }
      o++;
    }
  }
  static createElement(e, t) {
    let i = R.createElement("template");
    return i.innerHTML = e, i;
  }
};
function H(n, e, t = n, i) {
  if (e === I) return e;
  let s = i !== void 0 ? t._$Co?.[i] : t._$Cl, o = K(e) ? void 0 : e._$litDirective$;
  return s?.constructor !== o && (s?._$AO?.(!1), o === void 0 ? s = void 0 : (s = new o(n), s._$AT(n, t, i)), i !== void 0 ? (t._$Co ??= [])[i] = s : t._$Cl = s), s !== void 0 && (e = H(n, s._$AS(n, e.values), s, i)), e;
}
var we = class {
  constructor(e, t) {
    this._$AV = [], this._$AN = void 0, this._$AD = e, this._$AM = t;
  }
  get parentNode() {
    return this._$AM.parentNode;
  }
  get _$AU() {
    return this._$AM._$AU;
  }
  u(e) {
    let { el: { content: t }, parts: i } = this._$AD, s = (e?.creationScope ?? R).importNode(t, !0);
    F.currentNode = s;
    let o = F.nextNode(), a = 0, r = 0, c = i[0];
    for (; c !== void 0; ) {
      if (a === c.index) {
        let _;
        c.type === 2 ? _ = new J(o, o.nextSibling, this, e) : c.type === 1 ? _ = new c.ctor(o, c.name, c.strings, this, e) : c.type === 6 && (_ = new xe(o, this, e)), this._$AV.push(_), c = i[++r];
      }
      a !== c?.index && (o = F.nextNode(), a++);
    }
    return F.currentNode = R, s;
  }
  p(e) {
    let t = 0;
    for (let i of this._$AV) i !== void 0 && (i.strings !== void 0 ? (i._$AI(e, i, t), t += i.strings.length - 2) : i._$AI(e[t])), t++;
  }
}, J = class n {
  get _$AU() {
    return this._$AM?._$AU ?? this._$Cv;
  }
  constructor(e, t, i, s) {
    this.type = 2, this._$AH = b, this._$AN = void 0, this._$AA = e, this._$AB = t, this._$AM = i, this.options = s, this._$Cv = s?.isConnected ?? !0;
  }
  get parentNode() {
    let e = this._$AA.parentNode, t = this._$AM;
    return t !== void 0 && e?.nodeType === 11 && (e = t.parentNode), e;
  }
  get startNode() {
    return this._$AA;
  }
  get endNode() {
    return this._$AB;
  }
  _$AI(e, t = this) {
    e = H(this, e, t), K(e) ? e === b || e == null || e === "" ? (this._$AH !== b && this._$AR(), this._$AH = b) : e !== this._$AH && e !== I && this._(e) : e._$litType$ !== void 0 ? this.$(e) : e.nodeType !== void 0 ? this.T(e) : li(e) ? this.k(e) : this._(e);
  }
  O(e) {
    return this._$AA.parentNode.insertBefore(e, this._$AB);
  }
  T(e) {
    this._$AH !== e && (this._$AR(), this._$AH = this.O(e));
  }
  _(e) {
    this._$AH !== b && K(this._$AH) ? this._$AA.nextSibling.data = e : this.T(R.createTextNode(e)), this._$AH = e;
  }
  $(e) {
    let { values: t, _$litType$: i } = e, s = typeof i == "number" ? this._$AC(e) : (i.el === void 0 && (i.el = Q.createElement(pt(i.h, i.h[0]), this.options)), i);
    if (this._$AH?._$AD === s) this._$AH.p(t);
    else {
      let o = new we(s, this), a = o.u(this.options);
      o.p(t), this.T(a), this._$AH = o;
    }
  }
  _$AC(e) {
    let t = dt.get(e.strings);
    return t === void 0 && dt.set(e.strings, t = new Q(e)), t;
  }
  k(e) {
    Ce(this._$AH) || (this._$AH = [], this._$AR());
    let t = this._$AH, i, s = 0;
    for (let o of e) s === t.length ? t.push(i = new n(this.O(V()), this.O(V()), this, this.options)) : i = t[s], i._$AI(o), s++;
    s < t.length && (this._$AR(i && i._$AB.nextSibling, s), t.length = s);
  }
  _$AR(e = this._$AA.nextSibling, t) {
    for (this._$AP?.(!1, !0, t); e !== this._$AB; ) {
      let i = ot(e).nextSibling;
      ot(e).remove(), e = i;
    }
  }
  setConnected(e) {
    this._$AM === void 0 && (this._$Cv = e, this._$AP?.(e));
  }
}, M = class {
  get tagName() {
    return this.element.tagName;
  }
  get _$AU() {
    return this._$AM._$AU;
  }
  constructor(e, t, i, s, o) {
    this.type = 1, this._$AH = b, this._$AN = void 0, this.element = e, this.name = t, this._$AM = s, this.options = o, i.length > 2 || i[0] !== "" || i[1] !== "" ? (this._$AH = Array(i.length - 1).fill(new String()), this.strings = i) : this._$AH = b;
  }
  _$AI(e, t = this, i, s) {
    let o = this.strings, a = !1;
    if (o === void 0) e = H(this, e, t, 0), a = !K(e) || e !== this._$AH && e !== I, a && (this._$AH = e);
    else {
      let r = e, c, _;
      for (e = o[0], c = 0; c < o.length - 1; c++) _ = H(this, r[i + c], t, c), _ === I && (_ = this._$AH[c]), a ||= !K(_) || _ !== this._$AH[c], _ === b ? e = b : e !== b && (e += (_ ?? "") + o[c + 1]), this._$AH[c] = _;
    }
    a && !s && this.j(e);
  }
  j(e) {
    e === b ? this.element.removeAttribute(this.name) : this.element.setAttribute(this.name, e ?? "");
  }
}, ke = class extends M {
  constructor() {
    super(...arguments), this.type = 3;
  }
  j(e) {
    this.element[this.name] = e === b ? void 0 : e;
  }
}, Se = class extends M {
  constructor() {
    super(...arguments), this.type = 4;
  }
  j(e) {
    this.element.toggleAttribute(this.name, !!e && e !== b);
  }
}, Ae = class extends M {
  constructor(e, t, i, s, o) {
    super(e, t, i, s, o), this.type = 5;
  }
  _$AI(e, t = this) {
    if ((e = H(this, e, t, 0) ?? b) === I) return;
    let i = this._$AH, s = e === b && i !== b || e.capture !== i.capture || e.once !== i.once || e.passive !== i.passive, o = e !== b && (i === b || s);
    s && this.element.removeEventListener(this.name, this, i), o && this.element.addEventListener(this.name, this, e), this._$AH = e;
  }
  handleEvent(e) {
    typeof this._$AH == "function" ? this._$AH.call(this.options?.host ?? this.element, e) : this._$AH.handleEvent(e);
  }
}, xe = class {
  constructor(e, t, i) {
    this.element = e, this.type = 6, this._$AN = void 0, this._$AM = t, this.options = i;
  }
  get _$AU() {
    return this._$AM._$AU;
  }
  _$AI(e) {
    H(this, e);
  }
};
var _i = je.litHtmlPolyfillSupport;
_i?.(Q, J), (je.litHtmlVersions ??= []).push("3.3.3");
var ft = (n, e, t) => {
  let i = t?.renderBefore ?? e, s = i._$litPart$;
  if (s === void 0) {
    let o = t?.renderBefore ?? null;
    i._$litPart$ = s = new J(e.insertBefore(V(), o), o, void 0, t ?? {});
  }
  return s._$AI(n), s;
};

// node_modules/lit-element/lit-element.js
var De = globalThis, E = class extends x {
  constructor() {
    super(...arguments), this.renderOptions = { host: this }, this._$Do = void 0;
  }
  createRenderRoot() {
    let e = super.createRenderRoot();
    return this.renderOptions.renderBefore ??= e.firstChild, e;
  }
  update(e) {
    let t = this.render();
    this.hasUpdated || (this.renderOptions.isConnected = this.isConnected), super.update(e), this._$Do = ft(t, this.renderRoot, this.renderOptions);
  }
  connectedCallback() {
    super.connectedCallback(), this._$Do?.setConnected(!0);
  }
  disconnectedCallback() {
    super.disconnectedCallback(), this._$Do?.setConnected(!1);
  }
  render() {
    return I;
  }
};
E._$litElement$ = !0, E.finalized = !0, De.litElementHydrateSupport?.({ LitElement: E });
var hi = De.litElementPolyfillSupport;
hi?.({ LitElement: E });
(De.litElementVersions ??= []).push("4.2.2");

// frontend/locales/en.json
var ae = {
  panel_title: "Heima",
  create_from_ha_entity: "Create from an HA entity",
  "field.actuator_channel": "Actuator channel",
  generated_producer_met: "Occupancy producer ready",
  generated_producer_unmet: "Occupancy producer needed",
  producer_choose_input: "Choose an input Sensor",
  producer_show_all: "Show all entities",
  actuator_group_overlap: "This Actuator and the following Actuators command the same endpoints: {actuators}.",
  overview: "Overview",
  house: "House",
  devices: "Devices",
  people: "People",
  automations: "Automations",
  notifications: "Notifications",
  system: "System",
  system_info: "Info",
  system_health: "Health",
  health_loading: "Loading health\u2026",
  health_load_error: "Could not load health.",
  "runtime_error.no_active_manifest": "No active configuration is available.",
  "runtime_error.persistence_write_failing": "Persistent writes are failing.",
  "runtime_error.stored_composition_restage_mismatch": "The stored configuration could not be restored.",
  "degradation.clock_discontinuity": "The runtime clock has a discontinuity.",
  "degradation.continuity_metadata_unknown": "Continuity metadata is unavailable.",
  "degradation.follow_up_durability_degraded": "Notification follow-up durability is degraded.",
  "degradation.probe_stale": "The resource health probe is stale.",
  "degradation.process_interruption": "A process interruption is unresolved.",
  "degradation.queue_overflow": "The retry queue overflowed.",
  "degradation.storage_pressure": "Storage is under pressure.",
  panel_outdated: "Heima was updated: reload the page",
  reload_page: "Reload page",
  info_loading: "Loading build and runtime info\u2026",
  info_load_error: "Could not load build and runtime info.",
  info_unknown: "Unknown",
  info_core_version: "Core version",
  info_build_fingerprint: "Build fingerprint",
  info_source_revision: "Source revision",
  info_home_assistant_version: "Home Assistant version",
  info_python_version: "Python version",
  info_served_panel_bundle: "Served panel bundle",
  info_loaded_panel_bundle: "Loaded panel bundle",
  info_panel_bundle_match: "Panel bundles match",
  info_process_start: "Process start",
  info_uptime_seconds: "Uptime (seconds)",
  info_restart_required: "Restart required",
  info_last_system_commit: "Last System commit",
  info_last_system_instant: "System commit time",
  info_invalidated_dependents: "Invalidated dependents",
  info_active_generation: "Active generation",
  info_active_generation_instant: "Generation commit time",
  info_active_generation_actor: "Generation actor role",
  info_persisted_schemas: "Persisted schema versions",
  info_code_upgrade_versions: "Code upgrade versions",
  info_formulas: "Formulas",
  info_resolver_kinds: "Resolver kinds",
  info_reaction_descriptors: "Reaction descriptors",
  info_reaction_profiles: "Reaction profiles",
  info_extensions: "Extensions",
  info_error_restart_required: "Package files could not be read.",
  info_error_last_system_commit: "System commit could not be read.",
  info_error_persisted_schemas: "Persisted schemas could not be read.",
  info_error_core_version: "Core manifest could not be read.",
  unreachable: "Heima is not reachable",
  retry: "Retry",
  unconfigured_admin: "Heima is not set up yet",
  unconfigured_public: "Heima is not set up yet; ask an administrator",
  start_setup: "Start setup",
  setup_later: "Setup opens here in the next release.",
  section_later: "This section opens here in the next release.",
  inspector: "Details",
  select_item: "Select an item to see its details.",
  unavailable_item: "This item is no longer available",
  health_error_admin: "Heima has a problem.",
  health_error_public: "Heima has a problem and may not act as expected",
  health_degraded: "Heima is degraded.",
  status: "Status",
  health_chip_ok: "Healthy",
  health_chip_degraded: "Limited",
  health_chip_error: "Problem",
  avatar_alt: "Heima: {state} ({season})",
  "avatar_state.vacation": "on vacation",
  "avatar_state.away": "away",
  "avatar_state.guest": "guests",
  "avatar_state.sleeping": "sleeping",
  "avatar_state.working": "working",
  "avatar_state.relax": "relaxing",
  "avatar_state.home": "home",
  "avatar_season.spring": "spring",
  "avatar_season.summer": "summer",
  "avatar_season.autumn": "autumn",
  "avatar_season.winter": "winter",
  load_error: "Could not load Heima objects.",
  add_object: "Add {kind}",
  suggestions: "Suggestions",
  show_dismissed: "Show dismissed",
  no_suggestions: "No suggestions right now.",
  accept_suggestion: "Accept",
  suggestion_staged: "Already staged",
  dismiss_suggestion: "Dismiss",
  dismiss_all: "Dismiss all",
  no_room: "No room",
  other_devices_in_room: "Other devices in this room ({count})",
  goal_needs: "Devices for this goal",
  goal_steps: "Goal steps",
  goal_step_need: "Device {count}",
  goal_step_done: "Done",
  goal_step_review: "Review",
  goal_step_next: "Next",
  nothing_configured: "Nothing configured yet.",
  add_goal_for_room: "Add a goal for a Room",
  "goals.none_offered": "No goal is available yet: add a device to a room.",
  "goals.load_error": "Could not load goals.",
  skip_goals: "Skip",
  restore_suggestion: "Restore",
  accept_group: "Accept all {count}",
  suggestion_answer: "Answer",
  select_suggestion: "Select suggestion",
  suggested_room: "Room {id}",
  suggested_device: "Device {id}",
  suggested_actuator_group: "Actuators in Room {room}",
  suggestion_batch_count: "Apply these shared choices to {count} actuators.",
  required_field: "required",
  advanced: "Advanced",
  choose_variant: "Choose a variant",
  purpose_template: "Template",
  empty_form: "Empty form",
  template_not_applicable: "This entity does not match the template.",
  "template_not_applicable.entity_missing": "This entity is no longer in Home Assistant.",
  "template_not_applicable.rule_mismatch": "This entity does not match the template rule.",
  map_key: "Map key",
  confirm_decision: "Confirm {field}",
  "suggestion.floor_zone": "Zone on floor {level}",
  "suggestion.floor_undecided": "Floor undecided",
  "question.layer2.channel.ha_switch_v1": "Does this switch control a light?",
  new_object: "New {kind}",
  object_id: "Object ID",
  add_item: "Add item",
  remove_item: "Remove item",
  stage_edit: "Keep edit in this session",
  stage_add: "Add to changes",
  stage_replace: "Save to changes",
  add_to_consumer: "Add to the automation",
  add: "Add",
  back_to_automation: "Back to the automation",
  back_to_consumer: "Back to {consumer}",
  "consumer_kind.reaction": "automation",
  "consumer_kind.guard_profile": "guard profile",
  nested_heading: "For {consumer} \xAB{label}\xBB: add {kind}",
  nested_heading_room: "For {consumer} \xAB{label}\xBB \xB7 {room}: add {kind}",
  added_to_consumer: "{object} added",
  room_summary: "Room: {room}",
  change_room: "Change",
  stage_rename: "Keep rename in this session",
  yes: "Yes",
  no: "No",
  "kind.room": "Room",
  "kind.zone": "Zone",
  "kind.sensor": "Sensor",
  "kind.actuator": "Light",
  "kind.actuator_defaults": "Default light hold duration",
  "kind.fusion_rule": "Fusion rule",
  "kind.person": "Person",
  "kind.recipient": "Recipient",
  "field.recipient_id": "Recipient ID",
  "field.endpoints": "Endpoints",
  "field.service": "Notify service",
  "field.supports_actions": "Supports actions",
  "field.administrator": "Administrator",
  "kind.reaction": "Reaction",
  "kind.guard_profile": "Guard profile",
  "staging_error.required": "This value is required.",
  "staging_error.invalid_type": "This value has the wrong type.",
  "staging_error.invalid_value": "This value is invalid.",
  "staging_error.out_of_range": "This value is out of range.",
  "staging_error.unknown_reference": "Missing referenced item: {reference_kind}.",
  "staging_error.duplicate": "This value is already used.",
  "staging_error.conflict": "This edit conflicts with the current configuration.",
  "staging_error.unsupported": "This value is not supported.",
  error_object: "{kind} {id}:",
  "reference_kind.actuator": "light",
  "reference_kind.channel": "light channel",
  "reference_kind.formula": "fusion formula",
  "reference_kind.guard_profile": "guard profile",
  "reference_kind.ha_area": "Home Assistant area",
  "reference_kind.ha_person": "Home Assistant person",
  "reference_kind.person": "classified person",
  "reference_kind.notify_service": "Home Assistant notify service",
  "reference_kind.ha_user": "Home Assistant user",
  "reference_kind.household_consent_authority": "household consent authority",
  "reference_kind.occupancy_claim": "occupancy fusion rule for this place",
  "reference_kind.room": "room",
  "reference_kind.state_producer": "sensor or fusion rule that provides this input",
  "reference_kind.value_contract": "value type of this input",
  "reference_kind.zone": "zone",
  "field.room_id": "Room ID",
  "field.ha_area_id": "HA area ID",
  "field.display_name": "Name",
  "field.group_label": "Group label",
  "field.floor": "Floor",
  "field.enclosure": "Enclosure",
  "field.sensor_id": "Sensor ID",
  "field.entity_id": "HA entity ID",
  "field.where": "Location",
  "field.scope": "Scope",
  "field.fact_type": "Fact type",
  "field.mapping": "State mapping",
  "field.on": "On",
  "field.off": "Off",
  "field.default": "Default",
  "field.physical_evidence_admission": "Physical evidence admission",
  "field.physical_evidence_vacancy": "Physical evidence vacancy",
  "vacancy.required": "Required with other evidence",
  "vacancy.sufficient": "Sufficient for vacancy",
  "field.correlation_group": "Correlation group",
  "field.recovery_observation": "Recovery observation",
  "field.actuator_id": "Actuator ID",
  "field.channels": "Channels",
  "field.controlled_channel": "Controlled channel",
  "field.channel_kind": "Channel kind",
  "field.observable_state_contract_id": "Observable state contract",
  "field.actuation_adapter_id": "Actuation adapter",
  "field.hold_scope": "Hold scope",
  "field.fusion_id": "Fusion ID",
  "field.inputs": "Inputs",
  "field.configuration": "Configuration",
  "field.bindings": "Bindings",
  "field.input_index": "Input index",
  "field.role": "Role",
  "field.true_weight": "True weight",
  "field.false_weight": "False weight",
  "field.required_for_false": "Required for false",
  "field.true_threshold": "True threshold",
  "field.false_threshold": "False threshold",
  "field.stability": "Stability",
  "field.to_true": "To true delay",
  "field.to_false": "To false delay",
  "field.unavailable_grace": "Unavailable grace",
  "field.ha_person_id": "HA person ID",
  "field.household_role": "Household role",
  "field.ha_user_id": "HA user ID",
  "field.subject": "Subject",
  "field.reaction_id": "Reaction ID",
  "field.capability": "Capability",
  "field.canonical_binding": "Fact binding",
  "field.relation_profile": "Relation profile",
  "field.canonical_descriptor_configuration": "Descriptor configuration",
  "field.capability_id": "Capability ID",
  "field.version": "Version",
  "field.reaction_descriptor_id": "Reaction descriptor",
  "field.reaction_descriptor_version": "Descriptor version",
  "field.trigger": "Trigger",
  "field.kind": "Kind",
  "field.from_value": "From value",
  "field.to_value": "To value",
  "field.canonical_envelope": "Permitted envelope",
  "field.axes": "Axes",
  "field.supported_cells": "Supported cells",
  "field.axis_values": "Axis values",
  "field.support": "Support",
  "field.calibrated": "Calibrated",
  "field.bundle": "Actions",
  "field.action_intent": "Action intent",
  "field.parameters": "Parameters",
  "field.power": "Power",
  "field.guard_profile_id": "Guard profile ID",
  "field.timing_path_id": "Timing path",
  "field.maximum_delay_seconds": "Maximum delay (seconds)",
  "field.hold_duration": "Hold duration (seconds)",
  validation_unavailable: "Validation is unavailable. Try again.",
  staged_count: "{count} edits kept in this session.",
  review_changes: "Review changes ({count})",
  "staging_error.range_bounds": "Allowed: {min}\u2013{max}.",
  loading: "Loading\u2026",
  "reaction_descriptor.routine.actuation_bundle.label": "Turn on lights when someone enters",
  "field.minimum_delay_seconds": "Minimum delay (seconds)",
  "field.seed_delay_seconds": "Initial delay (seconds)",
  "scope.room": "Room",
  "scope.casa": "Whole house",
  "scope.casa.outdoor": "Outdoor (whole house)",
  "scope.casa.outdoor.help": "An outdoor reading. An indoor reading belongs to its room.",
  "choice.previous_cycle.true": "previous cycle",
  "timing_path.none": "No delay",
  "timing_path.room_vacancy_return_delay": "Return after room becomes vacant",
  descriptor_provided: "Provided by the registered Reaction descriptor.",
  "action_intent.light_state": "Set light state",
  change_set: "Session changes",
  preview_changes: "Preview",
  apply_changes: "Apply changes",
  what_changes: "What changes",
  preview_no_field_change: "No field changes.",
  house_effects: "Effects on the house",
  blocking_errors: "Blocking errors",
  no_effects: "No other parts of the house are affected.",
  no_errors: "No blocking errors.",
  open_related: "Open related section",
  "impact.breaking": "{id} is affected and needs review.",
  "impact.breaking_reaction": "Adopting this change returns Reaction {id} to trial. Promotion and consent are needed again.",
  reaction_adopted_trial: "Reaction {id} returns to trial. Promotion and consent are needed again.",
  "impact.semantic_only": "{id} changes meaning; review its behavior.",
  adopt_change: "Adopt this change",
  adopt_all: "Adopt in all",
  adopt_failed: "Could not adopt the affected Reactions. Preview the changes again.",
  guard_profile_used_by: "Reactions using this guard profile",
  guard_profile_unused: "No Reactions use this guard profile.",
  guard_profile_adoption_consequence: "Changing this guard profile stops its users until each Reaction is adopted. Adoption returns each Reaction to trial; promotion and consent are needed again.",
  "operation.add": "Add",
  "operation.replace": "Replace",
  "operation.remove": "Remove",
  "operation.rename": "Rename",
  base_changed: "The house changed. Review the rebased edits and preview again.",
  preview_failed: "Preview is unavailable. Try again.",
  apply_failed: "Apply did not complete. Retry with the same operation ID.",
  rebase_failed: "Could not reload the current configuration. Try again.",
  resolve_conflicts: "Resolve these edits before previewing again.",
  edit_conflict: "{kind} {id} changed on the server.",
  current_definition: "Current definition: {value}",
  object_removed: "This object was removed.",
  discard_edit: "Discard edit",
  edit_again: "Edit this add",
  remove_consent_authority_first: "Remove {id} from household consent authority first.",
  todo: "To do",
  setup_intro: "Set up the house in this order. Each step is saved through preview and apply.",
  continue_setup: "Continue setup",
  setup_current: "Step {order}: {step}. Add items here, then preview and apply to continue.",
  consent_authority: "Household consent authority",
  authority_help: "Choose residents who may grant or revoke household consent. Removing someone requires a choice for each consent they granted.",
  grant_disposition: "Consent for {id}",
  choose_disposition: "Choose what happens",
  retain_current_consent: "Keep current consent",
  revoke_current_consent: "Revoke current consent",
  stage_authority: "Update consent authority",
  promote: "Promote",
  disable: "Disable",
  grant_consent: "Grant consent",
  revoke_consent: "Revoke consent",
  "group.label": "Group label (blank to leave)",
  "group.one_per_member": "One Reaction per member",
  "group.base_id": "Group base ID",
  "group.member_name": "Display name for {id}",
  "group.add_member": "Add member",
  "group.remove_member": "Remove member",
  "group.member_count": "{count} members",
  "group.edit_common": "Edit common fields",
  "group.close_form": "Close common fields",
  "group.different_values": "Different values",
  "group.read_only_for": "Read-only for {members}",
  "group.rename": "Group name",
  "group.promote_all": "Promote all",
  "group.disable_all": "Disable all",
  "group.revoke_all": "Revoke consent for all",
  "group.not_applicable": "Not applicable",
  "group.action_result": "Result: {result} {code}",
  no_automations: "No automations yet.",
  no_consent_requests: "No consent requests.",
  confirm_action: "Confirm action",
  cancel: "Cancel",
  action_rejected: "Action did not complete: {code}. Review the current state and try again.",
  "action.promote": "Promote automation",
  "action.disable": "Disable automation",
  "action.grant": "Grant household consent",
  "action.revoke": "Revoke household consent",
  "action.stage_authority": "Change consent authority",
  "consequence.promote": "Promoting {name} authorizes its configured behavior. Household consent may still be required before automatic action.",
  "consequence.disable": "Disabling {name} returns it to trial and stops it from acting. Future actions are cancelled. Enabling it again requires a new promotion.",
  "consequence.grant": "Granting consent lets {name} act automatically when its other conditions are met.",
  "consequence.revoke": "Revoking consent stops {name} from acting automatically until consent is granted again.",
  "consequence.stage_authority": "This changes who can grant or revoke household consent. Your choices for existing grants take effect immediately.",
  "mode.notification_only": "Trial",
  "mode.authorized_awaiting_household_consent": "Waiting",
  "mode.automatic": "Active",
  "mode.configuration_invalid": "Needs review",
  "mode.disabled": "Off",
  edit_object: "Edit {kind}",
  saved_definition: "Saved definition",
  edit_object_button: "Edit",
  remove_object_button: "Remove",
  "why.notification_only": "For now Heima only sends a notification; it does not control any device.",
  "why.authorized_awaiting_household_consent": "Ready to act, but it waits for the household's consent.",
  "why.automatic": "Heima acts on its own when the conditions are met.",
  "why.configuration_invalid": "Something in its configuration does not fit; review it before it can act.",
  "why.disabled": "It is switched off; Heima does not use it.",
  chip_automations: "Automations: {active} active, {stopped} stopped",
  chip_todo: "To do: {count}",
  toast_done: "Done.",
  "reference_kind.fusion_rule": "Fusion rule",
  "field.unit": "Unit",
  "field.actuator_role": "Actuator role (optional)",
  "field.binding": "HA reading",
  "field.canonical_unit": "Canonical unit",
  "field.conversion_ref": "Unit conversion (optional)",
  "field.device_id": "HA device ID (optional)",
  "field.expected_device_class": "Expected HA device class (optional)",
  "field.expected_state_class": "Expected HA state class (optional)",
  "field.interpretation": "State interpretation",
  "field.is_external": "External actuator (optional)",
  "field.max_source_age": "Maximum reading age (optional)",
  "field.numeric_bounds": "Numeric bounds (optional)",
  "field.opening_id": "Opening ID (optional)",
  "field.power_recovery_policy": "Recovery after power loss",
  "field.previous_cycle": "Read previous cycle",
  "field.related_opening_id": "Related opening ID (optional)",
  "field.reliability": "Reliability (0\u20131)",
  "field.room_ids": "Room IDs",
  "field.seconds": "Seconds",
  "field.source": "Read source",
  "field.source_unit_authority": "Source unit authority",
  "field.strategy": "Fusion strategy",
  "field.unit_contract": "Unit contract (optional)",
  "field.zone_id": "Zone ID",
  "field.formula_id": "Formula",
  "field.input": "Input",
  "field.produces": "Output fact type",
  "field.source_unit": "Source unit",
  "field.direction": "Direction",
  "field.entry_threshold": "Entry threshold",
  "field.exit_threshold": "Exit threshold",
  add_ambient_dark: "Act only when dark",
  add_occupancy: "Require someone at home",
  "choice.capability_id.ambient_dark": "Ambient darkness",
  "choice.capability_id.ambient_dark.help": "Checks whether ambient light is dark enough for a routine.",
  "choice.capability_id.occupancy": "Occupancy",
  "choice.capability_id.occupancy.help": "Checks occupancy at the selected location.",
  "choice.channels.ha_light_v1": "Home Assistant light",
  "choice.channels.ha_light_v1.help": "Controls a Home Assistant light entity.",
  "choice.channels.ha_switch_v1": "Home Assistant switch",
  "choice.channels.ha_switch_v1.help": "Controls a Home Assistant switch entity as a light.",
  "choice.direction.above": "Above",
  "choice.direction.below": "Below",
  "choice.enclosure.exterior": "Outside",
  "choice.enclosure.interior": "Inside",
  "choice.fact_type.household.guest_stay": "Guest stay",
  "choice.fact_type.household.planned_absence": "Planned absence",
  "choice.hold_scope.changed_facets": "Changed properties",
  "choice.hold_scope.channel": "Channel",
  "choice.household_role.guest": "Guest",
  "choice.household_role.resident": "Resident",
  "choice.mode.geometry_proxy": "Geometry estimate",
  "choice.mode.incident_irradiance": "Incident irradiance",
  "choice.orientation.east": "East",
  "choice.orientation.north": "North",
  "choice.orientation.northeast": "Northeast",
  "choice.orientation.northwest": "Northwest",
  "choice.orientation.south": "South",
  "choice.orientation.southeast": "Southeast",
  "choice.orientation.southwest": "Southwest",
  "choice.orientation.west": "West",
  "choice.other_side.outside": "Outside",
  "choice.physical_evidence_admission.corroborating": "Corroborating",
  "choice.physical_evidence_admission.immediate": "Immediate",
  "choice.physical_evidence_vacancy.required": "Required",
  "choice.physical_evidence_vacancy.sufficient": "Sufficient",
  "choice.power_recovery_policy.never": "Never",
  "choice.power_recovery_policy.reconcile": "Reconcile",
  "choice.power_recovery_policy.require_confirmation": "Require confirmation",
  "choice.recovery_observation.none": "None",
  "choice.recovery_observation.observed": "Observed",
  "choice.recovery_observation.power_evidence": "Power evidence",
  "choice.role.primary": "Primary",
  "choice.role.security_perimeter": "Security perimeter",
  "choice.role.supporting": "Supporting",
  "choice.role.thermal_envelope": "Thermal envelope",
  "choice.source.attribute": "Attribute",
  "choice.source.state": "State",
  "choice.source_unit_authority.declared_attribute_contract": "Declared attribute contract",
  "choice.source_unit_authority.ha_state_metadata": "HA state metadata",
  "choice.type.door": "Door",
  "choice.type.door_window": "Door window",
  "choice.type.passage": "Passage",
  "choice.type.window": "Window",
  "choice.version.1": "Version 1",
  "field.attribute": "Attribute",
  "field.buckets": "Buckets",
  "field.calendar_entity_ids": "Calendar entities",
  "field.conversion_id": "Conversion",
  "field.guest_room_ids": "Guest rooms",
  "field.key": "Key",
  "field.keywords": "Keywords",
  "field.label": "Label",
  "field.min_available": "Minimum available",
  "field.min_available_weight": "Minimum available weight",
  "field.mode": "Mode",
  "field.orientation": "Orientation",
  "field.other_side": "Other side",
  "field.solar_binding_id": "Solar binding ID",
  "field.threshold": "Threshold",
  "field.type": "Type",
  "field.upper_bound": "Upper bound",
  "field.value": "Value",
  "field.weights": "Weights",
  "template.layer2.channel.ha_light_v1": "Home Assistant light",
  "template.layer2.channel.ha_switch_v1": "Home Assistant switch",
  "template.layer2.environmental.absolute_humidity": "Absolute humidity sensor",
  "template.layer2.environmental.carbon_dioxide": "Carbon dioxide sensor",
  "template.layer2.environmental.illuminance": "Illuminance sensor",
  "template.layer2.environmental.irradiance": "Irradiance sensor",
  "template.layer2.environmental.pm25": "Fine particles (PM2.5) sensor",
  "template.layer2.environmental.precipitation": "Precipitation sensor",
  "template.layer2.environmental.pressure": "Pressure sensor",
  "template.layer2.environmental.relative_humidity": "Relative humidity sensor",
  "template.layer2.environmental.temperature": "Temperature sensor",
  "template.layer2.environmental.wind": "Wind sensor",
  "template.layer2.occupancy_evidence": "Occupancy evidence",
  "variant.binding.attribute_read_binding": "Attribute read",
  "variant.binding.attribute_read_binding.help": "Read a named attribute from the HA entity.",
  "variant.binding.state_read_binding": "State read",
  "variant.binding.state_read_binding.help": "Read the HA entity state.",
  "variant.bindings.ambient_dark": "Ambient darkness",
  "variant.bindings.ambient_dark.help": "Choose a staged darkness condition for this guard.",
  "variant.bindings.occupancy": "Occupancy",
  "variant.bindings.occupancy.help": "Use the fixed whole-house occupancy guard.",
  "variant.boolean": "Boolean",
  "variant.default.no_default": "No default",
  "variant.default.no_default.help": "Leave the value unset when no mapping matches.",
  "variant.interpretation.bucket_interpretation": "Bucket ranges",
  "variant.interpretation.bucket_interpretation.help": "Map numeric ranges to named values.",
  "variant.interpretation.mapping_interpretation": "State mapping",
  "variant.interpretation.mapping_interpretation.help": "Map exact HA states to values.",
  "variant.interpretation.numeric_interpretation": "Numeric value",
  "variant.interpretation.numeric_interpretation.help": "Use the reading as a number.",
  "variant.null": "Empty",
  "variant.stability.stability": "Stability",
  "variant.stability.stability.help": "Apply the configured stability rule to changes.",
  "variant.stability.window": "Window",
  "variant.stability.window.help": "Wait for a fixed duration before confirming a change.",
  "variant.strategy.direct_strategy": "Direct",
  "variant.strategy.direct_strategy.help": "Use the direct input value.",
  "variant.strategy.environment.solar_incidence.v1": "Solar incidence",
  "variant.strategy.environment.solar_incidence.v1.help": "Estimate solar incidence for this location.",
  "variant.strategy.numeric.difference.v1": "Difference",
  "variant.strategy.numeric.difference.v1.help": "Calculate the difference between numeric inputs.",
  "variant.strategy.numeric.hysteresis_condition.v1": "Hysteresis condition",
  "variant.strategy.numeric.hysteresis_condition.v1.help": "Switch at separate enter and exit thresholds.",
  "variant.strategy.physical_evidence.weighted_evidence": "Weighted evidence",
  "variant.strategy.physical_evidence.weighted_evidence.help": "Combine weighted physical evidence of occupancy.",
  "variant.strategy.precedence_strategy": "Precedence",
  "variant.strategy.precedence_strategy.help": "Use the first available input in priority order.",
  "variant.strategy.unanimity_strategy": "Unanimity",
  "variant.strategy.unanimity_strategy.help": "Require all available inputs to agree.",
  "variant.strategy.weighted_quorum_strategy": "Weighted quorum",
  "variant.strategy.weighted_quorum_strategy.help": "Require the configured total input weight.",
  "variant.string": "Text",
  "variant.subject.casa": "House",
  "variant.subject.casa.help": "Apply to the whole house.",
  "variant.subject.room": "Room",
  "variant.subject.room.help": "Apply to one room.",
  "variant.subject.rooms": "Rooms",
  "variant.subject.rooms.help": "Apply to a set of rooms.",
  "variant.subject.zone": "Zone",
  "variant.subject.zone.help": "Apply to one zone.",
  "variant.value": "Value",
  "variant.where.casa": "House",
  "variant.where.casa.help": "Locate this definition in the whole house.",
  "variant.where.room": "Room",
  "variant.where.room.help": "Locate this definition in one room.",
  "variant.where.rooms": "Rooms",
  "variant.where.rooms.help": "Locate this definition in a set of rooms.",
  "variant.where.zone": "Zone",
  "variant.where.zone.help": "Locate this definition in one zone.",
  sensor_batch_title: "Add selected sensors",
  "sensor_batch.environmental": "Environmental sensors",
  "sensor_batch.evidence": "Occupancy evidence sensors",
  "sensor_batch.kind": "Evidence kind",
  diagnostics_window: "Diagnostics window",
  diagnostics_24h: "24 hours",
  diagnostics_7d: "7 days",
  diagnostics_download: "Download",
  diagnostics_error: "Could not download diagnostics."
};

// frontend/locales/it.json
var mt = {
  panel_title: "Heima",
  create_from_ha_entity: "Crea da un'entit\xE0 HA",
  "field.actuator_channel": "Canale attuatore",
  generated_producer_met: "Produttore di occupazione pronto",
  generated_producer_unmet: "Produttore di occupazione necessario",
  producer_choose_input: "Scegli un Sensore di ingresso",
  producer_show_all: "Mostra tutte le entit\xE0",
  actuator_group_overlap: "Questo Attuatore e i seguenti Attuatori comandano gli stessi dispositivi: {actuators}.",
  overview: "Panoramica",
  house: "Casa",
  devices: "Dispositivi",
  people: "Persone",
  automations: "Automazioni",
  notifications: "Notifiche",
  system: "Sistema",
  system_info: "Informazioni",
  system_health: "Salute",
  health_loading: "Caricamento dello stato di salute\u2026",
  health_load_error: "Impossibile caricare lo stato di salute.",
  "runtime_error.no_active_manifest": "Nessuna configurazione attiva disponibile.",
  "runtime_error.persistence_write_failing": "Le scritture persistenti non riescono.",
  "runtime_error.stored_composition_restage_mismatch": "Impossibile ripristinare la configurazione salvata.",
  "degradation.clock_discontinuity": "L'orologio del sistema ha una discontinuit\xE0.",
  "degradation.continuity_metadata_unknown": "I metadati di continuit\xE0 non sono disponibili.",
  "degradation.follow_up_durability_degraded": "La persistenza delle notifiche successive \xE8 limitata.",
  "degradation.probe_stale": "La verifica delle risorse non \xE8 aggiornata.",
  "degradation.process_interruption": "Un'interruzione del processo non \xE8 risolta.",
  "degradation.queue_overflow": "La coda dei tentativi \xE8 traboccata.",
  "degradation.storage_pressure": "Lo spazio di archiviazione \xE8 sotto pressione.",
  panel_outdated: "Heima \xE8 stato aggiornato: ricarica la pagina",
  reload_page: "Ricarica la pagina",
  info_loading: "Caricamento delle informazioni di versione\u2026",
  info_load_error: "Impossibile caricare le informazioni di versione.",
  info_unknown: "Sconosciuto",
  info_core_version: "Versione core",
  info_build_fingerprint: "Impronta della build",
  info_source_revision: "Revisione sorgente",
  info_home_assistant_version: "Versione Home Assistant",
  info_python_version: "Versione Python",
  info_served_panel_bundle: "Pannello servito",
  info_loaded_panel_bundle: "Pannello caricato",
  info_panel_bundle_match: "I pannelli coincidono",
  info_process_start: "Avvio del processo",
  info_uptime_seconds: "Tempo attivo (secondi)",
  info_restart_required: "Riavvio necessario",
  info_last_system_commit: "Ultimo commit di sistema",
  info_last_system_instant: "Ora del commit di sistema",
  info_invalidated_dependents: "Dipendenze invalidate",
  info_active_generation: "Generazione attiva",
  info_active_generation_instant: "Ora del commit della generazione",
  info_active_generation_actor: "Ruolo dell'autore",
  info_persisted_schemas: "Versioni degli schemi salvati",
  info_code_upgrade_versions: "Versioni di aggiornamento del codice",
  info_formulas: "Formule",
  info_resolver_kinds: "Tipi di risolutori",
  info_reaction_descriptors: "Descrittori delle reazioni",
  info_reaction_profiles: "Profili delle reazioni",
  info_extensions: "Estensioni",
  info_error_restart_required: "Impossibile leggere i file del pacchetto.",
  info_error_last_system_commit: "Impossibile leggere il commit di sistema.",
  info_error_persisted_schemas: "Impossibile leggere gli schemi salvati.",
  info_error_core_version: "Impossibile leggere il manifest del core.",
  unreachable: "Heima non \xE8 raggiungibile",
  retry: "Riprova",
  unconfigured_admin: "Heima non \xE8 ancora configurata",
  unconfigured_public: "Heima non \xE8 ancora configurata; chiedi a un amministratore",
  start_setup: "Inizia la configurazione",
  setup_later: "La configurazione sar\xE0 disponibile qui nella prossima versione.",
  section_later: "Questa sezione sar\xE0 disponibile qui nella prossima versione.",
  inspector: "Dettagli",
  select_item: "Seleziona un elemento per vederne i dettagli.",
  unavailable_item: "Questo elemento non \xE8 pi\xF9 disponibile",
  health_error_admin: "Heima ha un problema.",
  health_error_public: "Heima ha un problema e potrebbe non funzionare come previsto",
  health_degraded: "Heima funziona in modo limitato.",
  status: "Stato",
  health_chip_ok: "Regolare",
  health_chip_degraded: "Limitato",
  health_chip_error: "Problema",
  avatar_alt: "Heima: {state} ({season})",
  "avatar_state.vacation": "in vacanza",
  "avatar_state.away": "fuori casa",
  "avatar_state.guest": "ospiti",
  "avatar_state.sleeping": "riposo notturno",
  "avatar_state.working": "lavoro",
  "avatar_state.relax": "relax",
  "avatar_state.home": "a casa",
  "avatar_season.spring": "primavera",
  "avatar_season.summer": "estate",
  "avatar_season.autumn": "autunno",
  "avatar_season.winter": "inverno",
  load_error: "Impossibile caricare gli oggetti Heima.",
  add_object: "Aggiungi {kind}",
  suggestions: "Suggerimenti",
  show_dismissed: "Mostra ignorati",
  no_suggestions: "Nessun suggerimento al momento.",
  accept_suggestion: "Accetta",
  suggestion_staged: "Gi\xE0 preparato",
  dismiss_suggestion: "Ignora",
  dismiss_all: "Ignora tutti",
  no_room: "Nessuna stanza",
  other_devices_in_room: "Altri dispositivi in questa stanza ({count})",
  goal_needs: "Dispositivi per questo obiettivo",
  goal_steps: "Passi dell'obiettivo",
  goal_step_need: "Dispositivo {count}",
  goal_step_done: "Fatto",
  goal_step_review: "Rivedi",
  goal_step_next: "Avanti",
  nothing_configured: "Ancora nessuna configurazione.",
  add_goal_for_room: "Aggiungi un obiettivo per una stanza",
  "goals.none_offered": "Nessun obiettivo disponibile: aggiungi un dispositivo a una stanza.",
  "goals.load_error": "Impossibile caricare gli obiettivi.",
  skip_goals: "Salta",
  restore_suggestion: "Ripristina",
  accept_group: "Accetta tutti: {count}",
  suggestion_answer: "Risposta",
  select_suggestion: "Seleziona suggerimento",
  suggested_room: "Stanza {id}",
  suggested_device: "Dispositivo {id}",
  suggested_actuator_group: "Attuatori nella stanza {room}",
  suggestion_batch_count: "Applica queste scelte condivise a {count} attuatori.",
  required_field: "obbligatorio",
  advanced: "Avanzate",
  choose_variant: "Scegli una variante",
  purpose_template: "Modello",
  empty_form: "Modulo vuoto",
  template_not_applicable: "Questa entit\xE0 non corrisponde al modello.",
  "template_not_applicable.entity_missing": "Questa entit\xE0 non \xE8 pi\xF9 in Home Assistant.",
  "template_not_applicable.rule_mismatch": "Questa entit\xE0 non corrisponde alla regola del modello.",
  map_key: "Chiave mappa",
  confirm_decision: "Conferma {field}",
  "suggestion.floor_zone": "Zona al piano {level}",
  "suggestion.floor_undecided": "Piano da decidere",
  "question.layer2.channel.ha_switch_v1": "Questo interruttore controlla una luce?",
  new_object: "Nuovo {kind}",
  object_id: "ID oggetto",
  add_item: "Aggiungi elemento",
  remove_item: "Rimuovi elemento",
  stage_edit: "Mantieni la modifica in questa sessione",
  stage_add: "Aggiungi alle modifiche",
  stage_replace: "Salva nelle modifiche",
  add_to_consumer: "Aggiungi all'automazione",
  add: "Aggiungi",
  back_to_automation: "Torna all'automazione",
  back_to_consumer: "Torna al {consumer}",
  "consumer_kind.reaction": "l'automazione",
  "consumer_kind.guard_profile": "il profilo di guardia",
  nested_heading: "Per {consumer} \xAB{label}\xBB: aggiungi {kind}",
  nested_heading_room: "Per {consumer} \xAB{label}\xBB \xB7 {room}: aggiungi {kind}",
  added_to_consumer: "{object} aggiunto",
  room_summary: "Stanza: {room}",
  change_room: "Cambia",
  stage_rename: "Mantieni la rinomina in questa sessione",
  yes: "S\xEC",
  no: "No",
  "kind.room": "Stanza",
  "kind.zone": "Zona",
  "kind.sensor": "Sensore",
  "kind.actuator": "Luce",
  "kind.actuator_defaults": "Durata predefinita della sospensione luci",
  "kind.fusion_rule": "Regola Fusion",
  "kind.person": "Persona",
  "kind.recipient": "Destinatario",
  "field.recipient_id": "ID destinatario",
  "field.endpoints": "Endpoint",
  "field.service": "Servizio di notifica",
  "field.supports_actions": "Supporta azioni",
  "field.administrator": "Amministratore",
  "kind.reaction": "Reaction",
  "kind.guard_profile": "Profilo di guardia",
  "staging_error.required": "Questo valore \xE8 obbligatorio.",
  "staging_error.invalid_type": "Questo valore ha un tipo non valido.",
  "staging_error.invalid_value": "Questo valore non \xE8 valido.",
  "staging_error.out_of_range": "Questo valore \xE8 fuori intervallo.",
  "staging_error.unknown_reference": "Elemento di riferimento mancante: {reference_kind}.",
  "staging_error.duplicate": "Questo valore \xE8 gi\xE0 utilizzato.",
  "staging_error.conflict": "Questa modifica \xE8 in conflitto con la configurazione corrente.",
  "staging_error.unsupported": "Questo valore non \xE8 supportato.",
  error_object: "{kind} {id}:",
  "reference_kind.actuator": "luce",
  "reference_kind.channel": "canale della luce",
  "reference_kind.formula": "formula Fusion",
  "reference_kind.guard_profile": "profilo di guardia",
  "reference_kind.ha_area": "area di Home Assistant",
  "reference_kind.ha_person": "persona di Home Assistant",
  "reference_kind.person": "persona classificata",
  "reference_kind.notify_service": "servizio di notifica Home Assistant",
  "reference_kind.ha_user": "utente di Home Assistant",
  "reference_kind.household_consent_authority": "autorit\xE0 di consenso della casa",
  "reference_kind.occupancy_claim": "regola Fusion di occupazione per questo luogo",
  "reference_kind.room": "stanza",
  "reference_kind.state_producer": "sensore o regola Fusion che fornisce questo ingresso",
  "reference_kind.value_contract": "tipo di valore di questo ingresso",
  "reference_kind.zone": "zona",
  "field.room_id": "ID stanza",
  "field.ha_area_id": "ID area HA",
  "field.display_name": "Nome",
  "field.group_label": "Etichetta del gruppo",
  "field.floor": "Piano",
  "field.enclosure": "Ambiente",
  "field.sensor_id": "ID sensore",
  "field.entity_id": "ID entit\xE0 HA",
  "field.where": "Posizione",
  "field.scope": "Ambito",
  "field.fact_type": "Tipo di fatto",
  "field.mapping": "Mappatura stati",
  "field.on": "Acceso",
  "field.off": "Spento",
  "field.default": "Predefinito",
  "field.physical_evidence_admission": "Ammissione evidenza fisica",
  "field.physical_evidence_vacancy": "Sufficienza evidenza di assenza",
  "vacancy.required": "Richiesta insieme ad altre evidenze",
  "vacancy.sufficient": "Sufficiente per l'assenza",
  "field.correlation_group": "Gruppo di correlazione",
  "field.recovery_observation": "Osservazione di recupero",
  "field.actuator_id": "ID attuatore",
  "field.channels": "Canali",
  "field.controlled_channel": "Canale controllato",
  "field.channel_kind": "Tipo di canale",
  "field.observable_state_contract_id": "Contratto stato osservabile",
  "field.actuation_adapter_id": "Adattatore di attuazione",
  "field.hold_scope": "Ambito sospensione",
  "field.fusion_id": "ID Fusion",
  "field.inputs": "Ingressi",
  "field.configuration": "Configurazione",
  "field.bindings": "Associazioni",
  "field.input_index": "Indice ingresso",
  "field.role": "Ruolo",
  "field.true_weight": "Peso vero",
  "field.false_weight": "Peso falso",
  "field.required_for_false": "Necessario per falso",
  "field.true_threshold": "Soglia vero",
  "field.false_threshold": "Soglia falso",
  "field.stability": "Stabilit\xE0",
  "field.to_true": "Ritardo verso vero",
  "field.to_false": "Ritardo verso falso",
  "field.unavailable_grace": "Tolleranza indisponibilit\xE0",
  "field.ha_person_id": "ID persona HA",
  "field.household_role": "Ruolo nella casa",
  "field.ha_user_id": "ID utente HA",
  "field.subject": "Soggetto",
  "field.reaction_id": "ID Reaction",
  "field.capability": "Capacit\xE0",
  "field.canonical_binding": "Associazione Fact",
  "field.relation_profile": "Profilo relazione",
  "field.canonical_descriptor_configuration": "Configurazione descrittore",
  "field.capability_id": "ID capacit\xE0",
  "field.version": "Versione",
  "field.reaction_descriptor_id": "Descrittore Reaction",
  "field.reaction_descriptor_version": "Versione descrittore",
  "field.trigger": "Attivazione",
  "field.kind": "Tipo",
  "field.from_value": "Valore iniziale",
  "field.to_value": "Valore finale",
  "field.canonical_envelope": "Insieme consentito",
  "field.axes": "Assi",
  "field.supported_cells": "Celle supportate",
  "field.axis_values": "Valori degli assi",
  "field.support": "Supporto",
  "field.calibrated": "Calibrato",
  "field.bundle": "Azioni",
  "field.action_intent": "Intento azione",
  "field.parameters": "Parametri",
  "field.power": "Accensione",
  "field.guard_profile_id": "ID profilo di guardia",
  "field.timing_path_id": "Percorso temporale",
  "field.maximum_delay_seconds": "Ritardo massimo (secondi)",
  "field.hold_duration": "Durata sospensione (secondi)",
  validation_unavailable: "La validazione non \xE8 disponibile. Riprova.",
  staged_count: "{count} modifiche mantenute in questa sessione.",
  review_changes: "Rivedi modifiche ({count})",
  "staging_error.range_bounds": "Consentito: {min}\u2013{max}.",
  loading: "Caricamento\u2026",
  "reaction_descriptor.routine.actuation_bundle.label": "Accendi le luci quando entra qualcuno",
  "field.minimum_delay_seconds": "Ritardo minimo (secondi)",
  "field.seed_delay_seconds": "Ritardo iniziale (secondi)",
  "scope.room": "Stanza",
  "scope.casa": "Intera casa",
  "scope.casa.outdoor": "Esterno (intera casa)",
  "scope.casa.outdoor.help": "Una misura esterna. Una misura interna va nella sua stanza.",
  "choice.previous_cycle.true": "ciclo precedente",
  "timing_path.none": "Nessun ritardo",
  "timing_path.room_vacancy_return_delay": "Ritorno dopo lo svuotamento della stanza",
  descriptor_provided: "Fornito dal descrittore Reaction registrato.",
  "action_intent.light_state": "Imposta lo stato della luce",
  change_set: "Modifiche della sessione",
  preview_changes: "Anteprima",
  apply_changes: "Applica modifiche",
  what_changes: "Cosa cambia",
  preview_no_field_change: "Nessun campo cambia.",
  house_effects: "Effetti sul resto della casa",
  blocking_errors: "Errori bloccanti",
  no_effects: "Nessun'altra parte della casa \xE8 coinvolta.",
  no_errors: "Nessun errore bloccante.",
  open_related: "Apri sezione collegata",
  "impact.breaking": "{id} \xE8 coinvolto e richiede una revisione.",
  "impact.breaking_reaction": "Adottare questa modifica riporta la Reaction {id} in prova. Servono di nuovo promozione e consenso.",
  reaction_adopted_trial: "La Reaction {id} torna in prova. Servono di nuovo promozione e consenso.",
  "impact.semantic_only": "{id} cambia significato; controllane il comportamento.",
  adopt_change: "Adotta questa modifica",
  adopt_all: "Adotta per tutte",
  adopt_failed: "Impossibile adottare le Reaction coinvolte. Rivedi di nuovo le modifiche.",
  guard_profile_used_by: "Reaction che usano questo profilo di guardia",
  guard_profile_unused: "Nessuna Reaction usa questo profilo di guardia.",
  guard_profile_adoption_consequence: "La modifica di questo profilo di guardia interrompe le Reaction che lo usano finch\xE9 non vengono adottate. L'adozione riporta ogni Reaction in prova; servono di nuovo promozione e consenso.",
  "operation.add": "Aggiungi",
  "operation.replace": "Sostituisci",
  "operation.remove": "Rimuovi",
  "operation.rename": "Rinomina",
  base_changed: "La casa \xE8 cambiata. Controlla le modifiche ribasate e rivedi l'anteprima.",
  preview_failed: "Anteprima non disponibile. Riprova.",
  apply_failed: "Applicazione non completata. Riprova con lo stesso ID operazione.",
  rebase_failed: "Impossibile caricare la configurazione attuale. Riprova.",
  resolve_conflicts: "Risolvi queste modifiche prima di vedere l\u2019anteprima.",
  edit_conflict: "{kind} {id} \xE8 cambiato sul server.",
  current_definition: "Definizione attuale: {value}",
  object_removed: "Questo oggetto \xE8 stato rimosso.",
  discard_edit: "Scarta modifica",
  edit_again: "Modifica questa aggiunta",
  remove_consent_authority_first: "Rimuovi prima {id} dall\u2019autorit\xE0 di consenso della casa.",
  todo: "Da fare",
  setup_intro: "Configura la casa in quest\u2019ordine. Ogni passo viene salvato con anteprima e applicazione.",
  continue_setup: "Continua la configurazione",
  setup_current: "Passo {order}: {step}. Aggiungi gli elementi, poi controlla l\u2019anteprima e applica per continuare.",
  consent_authority: "Autorit\xE0 di consenso della casa",
  authority_help: "Scegli i residenti che possono concedere o revocare il consenso. Se rimuovi una persona, scegli cosa fare con ogni consenso che ha concesso.",
  grant_disposition: "Consenso per {id}",
  choose_disposition: "Scegli cosa accade",
  retain_current_consent: "Mantieni il consenso attuale",
  revoke_current_consent: "Revoca il consenso attuale",
  stage_authority: "Aggiorna l\u2019autorit\xE0 di consenso",
  promote: "Promuovi",
  disable: "Disabilita",
  grant_consent: "Concedi il consenso",
  revoke_consent: "Revoca il consenso",
  "group.label": "Etichetta del gruppo (vuoto per uscire)",
  "group.one_per_member": "Una Reaction per membro",
  "group.base_id": "ID base del gruppo",
  "group.member_name": "Nome visualizzato per {id}",
  "group.add_member": "Aggiungi membro",
  "group.remove_member": "Rimuovi membro",
  "group.member_count": "{count} membri",
  "group.edit_common": "Modifica i campi comuni",
  "group.close_form": "Chiudi i campi comuni",
  "group.different_values": "Valori diversi",
  "group.read_only_for": "Sola lettura per {members}",
  "group.rename": "Nome del gruppo",
  "group.promote_all": "Promuovi tutte",
  "group.disable_all": "Disabilita tutte",
  "group.revoke_all": "Revoca il consenso a tutte",
  "group.not_applicable": "Non applicabile",
  "group.action_result": "Esito: {result} {code}",
  no_automations: "Nessuna automazione.",
  no_consent_requests: "Nessuna richiesta di consenso.",
  confirm_action: "Conferma l\u2019azione",
  cancel: "Annulla",
  action_rejected: "Azione non completata: {code}. Controlla lo stato attuale e riprova.",
  "action.promote": "Promuovi l\u2019automazione",
  "action.disable": "Disabilita l\u2019automazione",
  "action.grant": "Concedi il consenso della casa",
  "action.revoke": "Revoca il consenso della casa",
  "action.stage_authority": "Modifica l\u2019autorit\xE0 di consenso",
  "consequence.promote": "Promuovere {name} autorizza il comportamento configurato. Pu\xF2 essere ancora necessario il consenso della casa prima dell\u2019azione automatica.",
  "consequence.disable": "Disabilitare {name} la riporta in prova e le impedisce di agire. Le azioni future vengono annullate. Per riattivarla serve una nuova promozione.",
  "consequence.grant": "Concedere il consenso permette a {name} di agire automaticamente quando le altre condizioni sono soddisfatte.",
  "consequence.revoke": "Revocare il consenso impedisce a {name} di agire automaticamente finch\xE9 non viene concesso di nuovo.",
  "consequence.stage_authority": "Cambia chi pu\xF2 concedere o revocare il consenso della casa. Le scelte sui consensi esistenti hanno effetto immediato.",
  "mode.notification_only": "Prova",
  "mode.authorized_awaiting_household_consent": "In attesa",
  "mode.automatic": "Attiva",
  "mode.configuration_invalid": "Da rivedere",
  "mode.disabled": "Spenta",
  edit_object: "Modifica {kind}",
  saved_definition: "Definizione salvata",
  edit_object_button: "Modifica",
  remove_object_button: "Rimuovi",
  "why.notification_only": "Per ora Heima manda solo un avviso: non comanda nessun dispositivo.",
  "why.authorized_awaiting_household_consent": "\xC8 pronta ad agire, ma aspetta il consenso della casa.",
  "why.automatic": "Heima agisce da sola quando le condizioni si verificano.",
  "why.configuration_invalid": "Qualcosa nella configurazione non torna: va rivista prima che possa agire.",
  "why.disabled": "\xC8 spenta: Heima non la usa.",
  chip_automations: "Automazioni: {active} attive, {stopped} ferme",
  chip_todo: "Da fare: {count}",
  toast_done: "Fatto.",
  "reference_kind.fusion_rule": "Regola Fusion",
  "field.unit": "Unit\xE0",
  "field.actuator_role": "Ruolo attuatore (facoltativo)",
  "field.binding": "Lettura HA",
  "field.canonical_unit": "Unit\xE0 canonica",
  "field.conversion_ref": "Conversione unit\xE0 (facoltativa)",
  "field.device_id": "ID dispositivo HA (facoltativo)",
  "field.expected_device_class": "Device class HA attesa (facoltativa)",
  "field.expected_state_class": "State class HA attesa (facoltativa)",
  "field.interpretation": "Interpretazione dello stato",
  "field.is_external": "Attuatore esterno (facoltativo)",
  "field.max_source_age": "Et\xE0 massima della lettura (facoltativa)",
  "field.numeric_bounds": "Limiti numerici (facoltativi)",
  "field.opening_id": "ID apertura (facoltativo)",
  "field.power_recovery_policy": "Ripristino dopo mancanza di corrente",
  "field.previous_cycle": "Leggi il ciclo precedente",
  "field.related_opening_id": "ID apertura collegata (facoltativo)",
  "field.reliability": "Affidabilit\xE0 (0\u20131)",
  "field.room_ids": "ID stanze",
  "field.seconds": "Secondi",
  "field.source": "Sorgente della lettura",
  "field.source_unit_authority": "Origine dell'unit\xE0 sorgente",
  "field.strategy": "Strategia di fusione",
  "field.unit_contract": "Contratto unit\xE0 (facoltativo)",
  "field.zone_id": "ID zona",
  "field.formula_id": "Formula",
  "field.input": "Ingresso",
  "field.produces": "Tipo di fatto in uscita",
  "field.source_unit": "Unit\xE0 sorgente",
  "field.direction": "Direzione",
  "field.entry_threshold": "Soglia di entrata",
  "field.exit_threshold": "Soglia di uscita",
  add_ambient_dark: "Agisci solo quando \xE8 buio",
  add_occupancy: "Richiedi qualcuno in casa",
  "choice.capability_id.ambient_dark": "Buio ambientale",
  "choice.capability_id.ambient_dark.help": "Verifica se la luce ambientale \xE8 abbastanza bassa per una routine.",
  "choice.capability_id.occupancy": "Occupazione",
  "choice.capability_id.occupancy.help": "Verifica l'occupazione della posizione scelta.",
  "choice.channels.ha_light_v1": "Luce Home Assistant",
  "choice.channels.ha_light_v1.help": "Controlla una luce di Home Assistant.",
  "choice.channels.ha_switch_v1": "Interruttore Home Assistant",
  "choice.channels.ha_switch_v1.help": "Controlla un interruttore di Home Assistant come luce.",
  "choice.direction.above": "Sopra",
  "choice.direction.below": "Sotto",
  "choice.enclosure.exterior": "Esterno",
  "choice.enclosure.interior": "Interno",
  "choice.fact_type.household.guest_stay": "Soggiorno ospite",
  "choice.fact_type.household.planned_absence": "Assenza programmata",
  "choice.hold_scope.changed_facets": "Propriet\xE0 modificate",
  "choice.hold_scope.channel": "Canale",
  "choice.household_role.guest": "Ospite",
  "choice.household_role.resident": "Residente",
  "choice.mode.geometry_proxy": "Stima geometrica",
  "choice.mode.incident_irradiance": "Irradianza incidente",
  "choice.orientation.east": "Est",
  "choice.orientation.north": "Nord",
  "choice.orientation.northeast": "Nordest",
  "choice.orientation.northwest": "Nordovest",
  "choice.orientation.south": "Sud",
  "choice.orientation.southeast": "Sudest",
  "choice.orientation.southwest": "Sudovest",
  "choice.orientation.west": "Ovest",
  "choice.other_side.outside": "Esterno",
  "choice.physical_evidence_admission.corroborating": "Di conferma",
  "choice.physical_evidence_admission.immediate": "Immediata",
  "choice.physical_evidence_vacancy.required": "Obbligatoria",
  "choice.physical_evidence_vacancy.sufficient": "Sufficiente",
  "choice.power_recovery_policy.never": "Mai",
  "choice.power_recovery_policy.reconcile": "Riconcilia",
  "choice.power_recovery_policy.require_confirmation": "Richiedi conferma",
  "choice.recovery_observation.none": "Nessuna",
  "choice.recovery_observation.observed": "Osservato",
  "choice.recovery_observation.power_evidence": "Prova di alimentazione",
  "choice.role.primary": "Principale",
  "choice.role.security_perimeter": "Perimetro di sicurezza",
  "choice.role.supporting": "Di supporto",
  "choice.role.thermal_envelope": "Involucro termico",
  "choice.source.attribute": "Attributo",
  "choice.source.state": "Stato",
  "choice.source_unit_authority.declared_attribute_contract": "Contratto attributo dichiarato",
  "choice.source_unit_authority.ha_state_metadata": "Metadati stato HA",
  "choice.type.door": "Porta",
  "choice.type.door_window": "Portafinestra",
  "choice.type.passage": "Passaggio",
  "choice.type.window": "Finestra",
  "choice.version.1": "Versione 1",
  "field.attribute": "Attributo",
  "field.buckets": "Fasce",
  "field.calendar_entity_ids": "Entit\xE0 calendario",
  "field.conversion_id": "Conversione",
  "field.guest_room_ids": "Stanze ospiti",
  "field.key": "Chiave",
  "field.keywords": "Parole chiave",
  "field.label": "Etichetta",
  "field.min_available": "Minimo disponibile",
  "field.min_available_weight": "Peso minimo disponibile",
  "field.mode": "Modalit\xE0",
  "field.orientation": "Orientamento",
  "field.other_side": "Lato opposto",
  "field.solar_binding_id": "ID associazione solare",
  "field.threshold": "Soglia",
  "field.type": "Tipo",
  "field.upper_bound": "Limite superiore",
  "field.value": "Valore",
  "field.weights": "Pesi",
  "template.layer2.channel.ha_light_v1": "Luce Home Assistant",
  "template.layer2.channel.ha_switch_v1": "Interruttore Home Assistant",
  "template.layer2.environmental.absolute_humidity": "Umidit\xE0 assoluta \xB7 sensore",
  "template.layer2.environmental.carbon_dioxide": "Anidride carbonica \xB7 sensore",
  "template.layer2.environmental.illuminance": "Illuminamento \xB7 sensore",
  "template.layer2.environmental.irradiance": "Irradianza \xB7 sensore",
  "template.layer2.environmental.pm25": "Particolato fine (PM2,5) \xB7 sensore",
  "template.layer2.environmental.precipitation": "Precipitazioni \xB7 sensore",
  "template.layer2.environmental.pressure": "Pressione \xB7 sensore",
  "template.layer2.environmental.relative_humidity": "Umidit\xE0 relativa \xB7 sensore",
  "template.layer2.environmental.temperature": "Temperatura \xB7 sensore",
  "template.layer2.environmental.wind": "Vento \xB7 sensore",
  "template.layer2.occupancy_evidence": "Prova di occupazione",
  "variant.binding.attribute_read_binding": "Lettura attributo",
  "variant.binding.attribute_read_binding.help": "Legge un attributo specifico dell'entit\xE0 HA.",
  "variant.binding.state_read_binding": "Lettura stato",
  "variant.binding.state_read_binding.help": "Legge lo stato dell'entit\xE0 HA.",
  "variant.bindings.ambient_dark": "Buio ambientale",
  "variant.bindings.ambient_dark.help": "Scegli una condizione di buio configurata per questa guardia.",
  "variant.bindings.occupancy": "Occupazione",
  "variant.bindings.occupancy.help": "Usa la guardia di occupazione fissa per tutta la casa.",
  "variant.boolean": "Booleano",
  "variant.default.no_default": "Nessun valore predefinito",
  "variant.default.no_default.help": "Lascia il valore non impostato se nessuna mappatura corrisponde.",
  "variant.interpretation.bucket_interpretation": "Fasce di valori",
  "variant.interpretation.bucket_interpretation.help": "Associa intervalli numerici a valori con nome.",
  "variant.interpretation.mapping_interpretation": "Mappatura stati",
  "variant.interpretation.mapping_interpretation.help": "Associa gli stati HA esatti ai valori.",
  "variant.interpretation.numeric_interpretation": "Valore numerico",
  "variant.interpretation.numeric_interpretation.help": "Usa la lettura come numero.",
  "variant.null": "Vuoto",
  "variant.stability.stability": "Stabilit\xE0",
  "variant.stability.stability.help": "Applica la regola di stabilit\xE0 configurata ai cambiamenti.",
  "variant.stability.window": "Finestra",
  "variant.stability.window.help": "Attende una durata fissa prima di confermare un cambiamento.",
  "variant.strategy.direct_strategy": "Diretta",
  "variant.strategy.direct_strategy.help": "Usa direttamente il valore dell'ingresso.",
  "variant.strategy.environment.solar_incidence.v1": "Incidenza solare",
  "variant.strategy.environment.solar_incidence.v1.help": "Stima l'incidenza solare per questa posizione.",
  "variant.strategy.numeric.difference.v1": "Differenza",
  "variant.strategy.numeric.difference.v1.help": "Calcola la differenza fra ingressi numerici.",
  "variant.strategy.numeric.hysteresis_condition.v1": "Condizione con isteresi",
  "variant.strategy.numeric.hysteresis_condition.v1.help": "Cambia stato con soglie distinte di ingresso e uscita.",
  "variant.strategy.physical_evidence.weighted_evidence": "Prove ponderate",
  "variant.strategy.physical_evidence.weighted_evidence.help": "Combina le prove fisiche di occupazione con pesi.",
  "variant.strategy.precedence_strategy": "Precedenza",
  "variant.strategy.precedence_strategy.help": "Usa il primo ingresso disponibile in ordine di priorit\xE0.",
  "variant.strategy.unanimity_strategy": "Unanimit\xE0",
  "variant.strategy.unanimity_strategy.help": "Richiede che tutti gli ingressi disponibili concordino.",
  "variant.strategy.weighted_quorum_strategy": "Quorum ponderato",
  "variant.strategy.weighted_quorum_strategy.help": "Richiede il peso totale configurato degli ingressi.",
  "variant.string": "Testo",
  "variant.subject.casa": "Casa",
  "variant.subject.casa.help": "Applica a tutta la casa.",
  "variant.subject.room": "Stanza",
  "variant.subject.room.help": "Applica a una stanza.",
  "variant.subject.rooms": "Stanze",
  "variant.subject.rooms.help": "Applica a un insieme di stanze.",
  "variant.subject.zone": "Zona",
  "variant.subject.zone.help": "Applica a una zona.",
  "variant.value": "Valore",
  "variant.where.casa": "Casa",
  "variant.where.casa.help": "Colloca questa definizione in tutta la casa.",
  "variant.where.room": "Stanza",
  "variant.where.room.help": "Colloca questa definizione in una stanza.",
  "variant.where.rooms": "Stanze",
  "variant.where.rooms.help": "Colloca questa definizione in un insieme di stanze.",
  "variant.where.zone": "Zona",
  "variant.where.zone.help": "Colloca questa definizione in una zona.",
  sensor_batch_title: "Aggiungi i sensori selezionati",
  "sensor_batch.environmental": "Sensori ambientali",
  "sensor_batch.evidence": "Sensori di evidenza di occupazione",
  "sensor_batch.kind": "Tipo di evidenza",
  diagnostics_window: "Intervallo della diagnostica",
  diagnostics_24h: "24 ore",
  diagnostics_7d: "7 giorni",
  diagnostics_download: "Scarica",
  diagnostics_error: "Impossibile scaricare la diagnostica."
};

// frontend/src/addresses.js
var O = Object.freeze({
  overview: {},
  todo: {},
  house: { room: !0, opening: !0, zone: !0, map: !1 },
  devices: { sensor: !0, actuator: !0, fusion_rule: !0, actuator_defaults: !0 },
  people: { person: !0, consent_authority: !1 },
  automations: { reaction: !0, proposal: !0, guard_profile: !0 },
  notifications: { recipient: !0 },
  system: { info: !1, health: !1 }
}), gt = Object.freeze(Object.keys(O).filter((n) => n !== "todo"));
function re(n) {
  let e;
  try {
    e = new URL(n, "http://heima.local");
  } catch {
    return { section: "overview" };
  }
  let t = e.pathname.split("/").filter(Boolean);
  if (t[0] !== "heima" || t.length > 4 || !Object.hasOwn(O, t[1])) return { section: "overview" };
  let i = t[1];
  if (t.length === 2) return { section: i };
  let s = t[2];
  if (!Object.hasOwn(O[i], s)) return { section: "overview" };
  if (t.length === 3) return { section: i, type: s };
  if (!O[i][s]) return { section: "overview" };
  let o;
  try {
    o = decodeURIComponent(t[3]);
  } catch {
    return { section: "overview" };
  }
  return o ? { section: i, type: s, id: o } : { section: "overview" };
}
function vt(n, e, t) {
  return Object.hasOwn(O, n) ? e === void 0 ? `/heima/${n}` : Object.hasOwn(O[n], e) ? t === void 0 ? `/heima/${n}/${e}` : !O[n][e] || !t ? "/heima/overview" : `/heima/${n}/${e}/${encodeURIComponent(t)}` : "/heima/overview" : "/heima/overview";
}

// frontend/src/state.js
function bt(n, e) {
  return e ? n.composed_generation_id === null ? "unconfigured" : "ready" : "unreachable";
}
function yt(n, e, t, i) {
  return n === "error" ? e.includes("administrator") ? "health_error_admin" : "health_error_public" : t && i && t !== i ? "panel_outdated" : n === "degraded" && e.includes("administrator") ? "health_degraded" : null;
}
function ze(n) {
  let e = Object.entries(n?.entities || {}).find(
    ([, i]) => i.platform === "heima" && i.translation_key === "health"
  ), t = e?.[1].entity_id || e?.[0];
  return t ? n?.states?.[t]?.state : void 0;
}

// frontend/src/suggestions.js
function fi(n) {
  return n.object_kind === "room" || n.object_kind === "zone" ? "house" : n.object_kind === "person" ? "people" : "devices";
}
function $t(n, e, t = /* @__PURE__ */ new Set()) {
  let i = n.filter((r) => fi(r) === e), s = /* @__PURE__ */ new Map(), o = (r, c) => {
    s.has(r) || s.set(r, /* @__PURE__ */ new Map()), s.get(r).set(`${c.key.source}\0${c.key.source_id}`, c);
  };
  for (let r of i) {
    let c = ["discovery_entity", "actuator_entity", "device_sibling"].includes(r.key.source), _ = e === "devices" && c ? r.room_id ? `room:${r.room_id}` : "no-room" : r.key.source === "actuator_entity" && r.grouping_key ? `actuator:${r.grouping_key}` : r.key.source === "device_sibling" && r.device_id ? `device:${r.device_id}` : r.suggested_location?.room_id ? `room:${r.suggested_location.room_id}:${r.object_kind}` : r.object_kind === "room" && r.key.source === "ha_area" ? "rooms:areas" : `single:${r.key.source}:${r.key.source_id}`;
    o(_, r), e === "devices" && r.device_id && t.has(r.device_id) && o(`device:${r.device_id}`, r);
  }
  let a = [...s.entries()];
  return e === "devices" && a.sort(([r], [c]) => {
    let _ = (h) => h === "no-room" ? 1 : h.startsWith("room:") ? 0 : 2;
    return _(r) - _(c) || r.localeCompare(c);
  }), a.map(([r, c]) => ({ key: r, items: [...c.values()] }));
}
function ce(n, e) {
  return n.some((t) => t === e || t === "/" || e.startsWith(`${t}/`) || t.startsWith(`${e}/`));
}
function le(n) {
  return structuredClone(n.definition);
}
function de(n, e) {
  let t = {
    room: "room_id",
    zone: "zone_id",
    sensor: "sensor_id",
    actuator: "actuator_id",
    person: "ha_person_id"
  }, i = n.definition[t[n.object_kind]];
  return e.some((s) => s.object_kind === n.object_kind && (s.object_id === i || n.object_kind === "actuator" && s.payload?.entity_id === n.definition.entity_id || n.object_kind === "sensor" && JSON.stringify(s.payload?.binding) === JSON.stringify(n.definition.binding)));
}
function Z(n, e) {
  if (!e.has(n))
    return e.add(n), n;
  let t = 2;
  for (; e.has(`${n}_${t}`); ) t += 1;
  let i = `${n}_${t}`;
  return e.add(i), i;
}
function q(n, e, t, i = !1, s = !1, o = void 0) {
  let a = e.where?.room_id, r = e.where?.scope;
  if (i) return e;
  let c = structuredClone(e);
  if (n.object_kind === "actuator" && a) {
    let _ = n.definition.channels?.[0]?.channel_kind;
    _ && (c.actuator_id = Z(`${a}_${_}`, t));
  } else if (n.object_kind === "sensor") {
    let _ = n.template_id?.startsWith("layer2.environmental."), h = _ ? n.template_id.split(".").at(-1) : o === void 0 ? n.definition.fact_type?.split(".")[2] : o;
    if (!h) return c;
    if (a || _ && r === "casa") {
      let d = Z(a ? `${a}_${h}` : `outdoor_${h}`, t);
      c.sensor_id = d, s || (c.fact_type = _ ? `${a ? "room_signal" : "external"}.${h}.${d}` : `occupancy.evidence.${h}.${d}`), !_ && n.definition.correlation_group?.startsWith("sensor:") && (c.correlation_group = `sensor:${d}`);
    }
  }
  return c;
}
function wt(n, e, t = /* @__PURE__ */ new Set()) {
  let i = new Set(t);
  return n.map((s) => {
    let o = le(s);
    if (o.where = structuredClone(e.where), o.hold_duration = structuredClone(e.hold_duration), o.channels = structuredClone(e.channels), o.where?.room_id !== s.definition.where?.room_id) {
      let a = o.channels?.[0]?.channel_kind || s.definition.channels?.[0]?.channel_kind;
      a && o.where?.room_id && (o.actuator_id = Z(`${o.where.room_id}_${a}`, i));
    }
    return {
      owner_layer: "layer2",
      object_kind: "actuator",
      object_id: o.actuator_id,
      operation: "add",
      expected_fingerprint: null,
      payload: o
    };
  });
}
function Pe(n, e = /* @__PURE__ */ new Set()) {
  let t = new Set(e);
  return n.flatMap((i) => i.rows.map((s) => {
    let o = q(
      s.suggestion,
      { ...structuredClone(s.payload), where: structuredClone(i.where) },
      t,
      !1,
      !1,
      i.kind === "evidence" ? s.kind || s.suggestion.definition.fact_type?.split(".")[2] : void 0
    );
    return {
      owner_layer: "layer2",
      object_kind: "sensor",
      object_id: o.sensor_id,
      operation: "add",
      expected_fingerprint: null,
      payload: o
    };
  }));
}

// frontend/src/forms.js
var Re = Object.freeze({
  house: ["room", "zone"],
  devices: ["sensor", "actuator", "fusion_rule", "actuator_defaults"],
  people: ["person"],
  automations: ["guard_profile", "reaction", "sensor", "fusion_rule"],
  notifications: ["recipient"]
});
function St(n) {
  let e = n.canonical_descriptor_configuration || {}, t = [
    ...Object.entries(n).filter(([s]) => s !== "canonical_descriptor_configuration").map(([s, o]) => [s, o, `/${s}`]),
    ...Object.entries(e).map(([s, o]) => [s, o, `/canonical_descriptor_configuration/${s}`])
  ], i = /* @__PURE__ */ new Set([
    "/display_name",
    "/subject",
    "/canonical_descriptor_configuration/trigger",
    "/canonical_descriptor_configuration/bundle"
  ]);
  return {
    visible: t.filter(([, , s]) => i.has(s)),
    advanced: t.filter(([, , s]) => !i.has(s))
  };
}
var kt = Object.freeze({
  room: "room_id",
  zone: "zone_id",
  sensor: "sensor_id",
  actuator: "actuator_id",
  fusion_rule: "fusion_id",
  person: "ha_person_id",
  recipient: "recipient_id"
}), mi = Object.freeze([
  "physical_evidence_admission",
  "physical_evidence_vacancy",
  "correlation_group"
]), Ie = Object.freeze([
  "to_true",
  "to_false",
  "unavailable_grace",
  "maximum_delay_seconds",
  "minimum_delay_seconds",
  "seed_delay_seconds",
  "hold_duration",
  "support",
  "seconds",
  "entry_threshold",
  "exit_threshold",
  "floor",
  "reliability",
  "input_index",
  "true_weight",
  "false_weight",
  "true_threshold",
  "false_threshold",
  "threshold",
  "min_available",
  "min_available_weight",
  "upper_bound"
]);
function Oe(n) {
  return n === "recipient" ? "layer6" : n === "reaction" || n === "guard_profile" ? "layer5" : "layer2";
}
var Fe = "numeric.hysteresis_condition.v1", gi = "physical_evidence.weighted_evidence", Ki = Object.freeze({ sensor: ["numeric"], fusion_rule: ["hysteresis"] });
function _e(n) {
  if (n.default !== null && n.default !== void 0) {
    let e = structuredClone(n.default);
    if (n.widget === "list" && n.length !== null && n.length !== void 0) {
      for (; e.length < n.length; ) e.push(X(n.item_fields || []));
      e.length = n.length;
    }
    return e;
  }
  if (n.widget === "object") return Object.fromEntries((n.item_fields || []).filter((e) => e.field_path).map((e) => [e.field_path.slice(1), _e(e)]));
  if (n.widget === "list") {
    let e = Array.isArray(n.default) ? structuredClone(n.default) : [];
    if (n.length !== null && n.length !== void 0) {
      for (; e.length < n.length; ) e.push(X(n.item_fields || []));
      e.length = n.length;
    }
    return e;
  }
  return n.widget === "map" ? {} : n.widget === "text" ? n.required_decision ? "" : null : n.default ?? null;
}
function te(n) {
  return Object.fromEntries(n.fields.map((e) => [e.field_path.slice(1), _e(e)]));
}
function X(n) {
  let e = n.find((t) => t.field_path === "");
  return e ? _e(e) : Object.fromEntries(n.map((t) => [t.field_path.slice(1), _e(t)]));
}
function qe(n, e) {
  return (n.variants || []).find((t) => Object.keys(t.match || {}).length ? Object.entries(t.match).every(([i, s]) => (i.startsWith("/") ? i.slice(1).split("/").reduce((a, r) => a?.[r.replaceAll("~1", "/").replaceAll("~0", "~")], e) : e?.[i]) === s) : t.variant === "null" ? e === null : e == null ? !1 : t.widget === "object" || t.widget === "duration" ? typeof e == "object" && !Array.isArray(e) : t.widget === "list" ? Array.isArray(e) : t.widget === "text" ? typeof e == "string" : t.widget === "number" ? typeof e == "number" : t.widget === "boolean" ? typeof e == "boolean" : !1) || null;
}
function A(n) {
  return Array.isArray(n) ? `[${n.map(A).join(",")}]` : n !== null && typeof n == "object" ? `{${Object.keys(n).sort().map((e) => `${JSON.stringify(e)}:${A(n[e])}`).join(",")}}` : JSON.stringify(n);
}
function At(n, e, t = {}, i = []) {
  let s = /* @__PURE__ */ new Set();
  if (n.reference === "state_producer")
    for (let h of i.filter((d) => ["remove", "replace"].includes(d.operation) && ["sensor", "fusion_rule"].includes(d.object_kind))) {
      let u = (t[h.object_kind] || []).find((f) => f.object_id === h.object_id)?.definition;
      if (!u) continue;
      let p = h.object_kind === "sensor" ? u.fact_type : u.produces;
      s.add(A(n.choice_values ? { fact_type: p, where: u.where } : p));
    }
  let o = (n.choices || []).map((h, d) => ({
    choice: h,
    fields: n.choice_values?.[d]
  })).filter(({ choice: h, fields: d }) => !s.has(
    A(n.choice_values ? { fact_type: d?.["/fact_type"], where: d?.["/where"] } : h)
  )), a = o.map((h) => h.choice), r = o.map((h) => h.fields), c = (h, d = null) => {
    a.includes(h) || (a.push(h), n.choice_values && r.push(d));
  };
  if (n.reference === "state_producer")
    for (let h of i.filter((d) => ["add", "replace"].includes(d.operation) && ["sensor", "fusion_rule"].includes(d.object_kind))) {
      let d = h.payload || {};
      if (n.requirement && !vi(h.object_kind, d, n.requirement)) continue;
      let u = h.object_kind === "sensor" ? d.fact_type : d.produces;
      if (u) {
        if (!n.choice_values) c(u);
        else if (d.where) {
          let p = { fact_type: u, where: d.where, previous_cycle: !1 };
          c(A(p), {
            "/fact_type": u,
            "/where": d.where,
            "/previous_cycle": !1
          });
        }
      }
    }
  else if (n.reference)
    for (let h of i.filter((d) => d.operation === "add" && d.object_kind === n.reference))
      c(h.object_id);
  let _ = n.choice_values ? e == null ? "" : A(e) : e;
  return _ != null && _ !== "" && c(_, n.choice_values ? {
    "/fact_type": e.fact_type,
    "/where": e.where,
    "/previous_cycle": e.previous_cycle
  } : null), { choices: a, values: n.choice_values ? r : null, selected: _ ?? "" };
}
function j(n, e = {}, t = []) {
  let i = new Map((e[n] || []).map((s) => [
    s.object_id,
    { id: s.object_id, definition: s.definition }
  ]));
  for (let s of t.filter((o) => o.object_kind === n))
    s.operation === "remove" ? i.delete(s.object_id) : (s.operation === "add" || s.operation === "replace") && i.set(s.object_id, { id: s.object_id, definition: s.payload });
  return [...i.values()];
}
function xt(n, e = {}, t = []) {
  return n?.scope === "room" ? [n.room_id] : n?.scope === "zone" ? j("zone", e, t).find((i) => i.id === n.zone_id)?.definition?.room_ids || [] : n?.scope === "casa" ? j("room", e, t).map((i) => i.id) : [];
}
function jt(n, e, t, i = {}, s = []) {
  let o = t?.member_channel_pairs?.[n.action_intent] || [], a = new Set(xt(e, i, s)), r = j("actuator", i, s).flatMap((c) => {
    if (c.definition?.where?.scope !== "room" || e?.scope !== "casa" && !a.has(c.definition.where.room_id)) return [];
    let _ = c.definition.channels || [];
    return _.filter((h) => o.some((d) => d.channel_kind === h.channel_kind && d.actuation_adapter_id === h.actuation_adapter_id)).map((h) => ({
      actuator_id: c.id,
      controlled_channel: h.controlled_channel,
      label: `${c.definition.display_name || c.id}${_.length > 1 ? ` \xB7 ${h.controlled_channel}` : ""}`
    }));
  });
  return n.actuator_id && !r.some((c) => c.actuator_id === n.actuator_id && c.controlled_channel === n.controlled_channel) && r.push({
    actuator_id: n.actuator_id,
    controlled_channel: n.controlled_channel,
    label: `${n.actuator_id} \xB7 ${n.controlled_channel}`
  }), r;
}
function Ne(n, e, t, i, s, o = {}, a = []) {
  let r = t?.member_channel_pairs?.[n.action_intent] || [], c = new Set(r.map((d) => d.actuation_adapter_id)), _ = new Set(xt(e, o, a)), h = (d) => d?.startsWith("layer2.channel.") && c.has(d.slice(15));
  return {
    suggestions: i.filter((d) => d.key?.source === "actuator_entity" && _.has(d.room_id) && h(d.template_id) && !de(d, a)),
    templates: Ct(n, t, s).filter((d) => d.question)
  };
}
function Ct(n, e, t) {
  let i = new Set((e?.member_channel_pairs?.[n.action_intent] || []).map((s) => s.actuation_adapter_id));
  return (t || []).filter((s) => s.template_id?.startsWith("layer2.channel.") && i.has(s.template_id.slice(15)));
}
function Et(n, e, t, i, s) {
  return Ct(n, e, t).find(({ picker: o = {} }) => (!o.domains?.length || o.domains.includes(i.split(".")[0])) && (!o.device_classes?.length || o.device_classes.includes(s)));
}
function Y(n, e) {
  let t = (n.channels || []).find((i) => e.some((s) => s.channel_kind === i.channel_kind && s.actuation_adapter_id === i.actuation_adapter_id));
  return t ? {
    actuator_id: n.actuator_id,
    controlled_channel: t.controlled_channel
  } : null;
}
function Dt(n, e, t) {
  let i = n.canonical_descriptor_configuration.bundle, s = (d) => e?.member_channel_pairs?.[d] || [], o = i.findIndex((d) => !d.actuator_id && Y(t, s(d.action_intent))), a = o < 0 && (e?.legal_action_intents || []).find((d) => Y(t, s(d)));
  if (o < 0 && !a) return n;
  let r = o < 0 ? {
    action_intent: a,
    actuator_id: "",
    controlled_channel: "",
    parameters: {}
  } : i[o], c = Y(t, s(r.action_intent)), _ = [...i], h = { ...r, ...c };
  return o < 0 ? _.push(h) : _[o] = h, { ...n, canonical_descriptor_configuration: {
    ...n.canonical_descriptor_configuration,
    bundle: _
  } };
}
function Te(n, e, t) {
  return !n || n.met ? { suggestions: [], templates: [] } : {
    suggestions: (n.suggestion_keys || []).map((i) => e.find((s) => s.key?.source === i.source && s.key?.source_id === i.source_id)).filter(Boolean),
    templates: (t || []).filter((i) => (n.template_ids || []).includes(i.template_id))
  };
}
function vi(n, e, t) {
  let i = e.where;
  if (!i || !t.location_kinds?.includes(i.scope)) return !1;
  let s = n === "sensor" ? e.fact_type : e.produces;
  if (!s || t.fact_type && s !== t.fact_type) return !1;
  if (t.fusion) {
    let o = e.strategy;
    return n === "fusion_rule" && o?.kind === "formula_strategy" && o.formula_id === t.fusion.strategy_id && Object.entries(t.fusion.parameters || {}).every(([a, r]) => A(o.configuration?.[a]) === A(r));
  }
  return A(e.value_contract) === A(t.value_contract);
}
function Ue(n, e, t, i) {
  return n?.scope === "casa" ? t("scope.casa") : n?.scope === "room" ? e("room", n.room_id) : n?.scope === "zone" ? e("zone", n.zone_id) : n?.scope === "rooms" ? new Intl.ListFormat(i).format(
    (n.room_ids || []).map((s) => e("room", s))
  ) : "";
}
function N(n, e, t, i, s, o, a) {
  if (n.reference === "state_producer") {
    if (!n.choice_values) return e;
    let c = JSON.parse(e), _ = Ue(
      c.where,
      (h, d) => bi(h, d, i, s),
      o,
      a
    );
    return [c.fact_type, _, c.previous_cycle ? o("choice.previous_cycle.true") : ""].filter(Boolean).join(" \xB7 ");
  }
  let r = [...i[n.reference] || [], ...s.filter((c) => c.operation === "add" && c.object_kind === n.reference).map((c) => ({ object_id: c.object_id, definition: c.payload }))].find((c) => c.object_id === e);
  return r ? r.definition?.display_name || e : o(`choice.${t}.${e}`);
}
function bi(n, e, t, i) {
  return N({ reference: n }, e, "", t, i, () => e, "en");
}
function yi(n) {
  return {
    capability: { capability_id: "ambient_dark", version: "1" },
    canonical_binding: { fact_type: "", where: {
      scope: "room",
      room_id: n?.room_id ?? "",
      zone_id: null,
      room_ids: null
    } }
  };
}
function zt(n) {
  if (n.bindings.some((t) => t.capability.capability_id === "ambient_dark")) return n;
  let e = structuredClone(n);
  return e.bindings.unshift(yi(e.subject)), e;
}
function Pt(n) {
  if (n.bindings.some((t) => t.capability.capability_id === "occupancy")) return n;
  let e = structuredClone(n);
  return e.bindings.push({
    capability: { capability_id: "occupancy", version: "1" },
    canonical_binding: { fact_type: "occupancy", where: {
      scope: "casa",
      room_id: null,
      zone_id: null,
      room_ids: null
    } }
  }), e;
}
function he(n, e, t = null) {
  let i = { scope: "room", room_id: "", zone_id: null, room_ids: null }, s = {
    kind: "mapping_interpretation",
    mapping: { on: !0, off: !1 },
    default: { kind: "no_default" }
  };
  if (n === "sensor" && t === "numeric") {
    let o = he(n);
    return o.interpretation = { kind: "numeric_interpretation" }, o.unit = "lx", o.unit_contract = {
      source_unit: "lx",
      canonical_unit: "lx",
      source_unit_authority: "ha_state_metadata",
      conversion_ref: null
    }, o.physical_evidence_admission = null, o.physical_evidence_vacancy = null, o.recovery_observation = "none", o;
  }
  if (n === "fusion_rule" && t === "hysteresis") {
    let o = he(n);
    return o.inputs.push({ fact_type: o.produces, where: structuredClone(o.where), previous_cycle: !0 }), o.produces = "occupancy.physical", o.inputs[1].fact_type = o.produces, o.strategy = {
      kind: "formula_strategy",
      formula_id: Fe,
      configuration: { source_unit: "lx", direction: "below", entry_threshold: 20, exit_threshold: 40 }
    }, o;
  }
  switch (n) {
    case "room":
      return { room_id: "", ha_area_id: null, display_name: null, floor: 0, enclosure: "interior" };
    case "zone":
      return { zone_id: "", display_name: null, room_ids: [""] };
    case "sensor":
      return {
        sensor_id: "",
        binding: { kind: "state_read_binding", entity_id: "", source: "state" },
        where: i,
        fact_type: "",
        interpretation: s,
        device_id: null,
        related_opening_id: null,
        unit: null,
        unit_contract: null,
        max_source_age: null,
        numeric_bounds: null,
        expected_device_class: null,
        expected_state_class: null,
        reliability: 1,
        physical_evidence_admission: "immediate",
        physical_evidence_vacancy: "required",
        recovery_observation: "observed",
        correlation_group: null,
        display_name: null
      };
    case "actuator":
      return {
        actuator_id: "",
        entity_id: "",
        where: i,
        opening_id: null,
        is_external: null,
        display_name: null,
        actuator_role: null,
        channels: [{
          controlled_channel: "on_off",
          channel_kind: "light",
          observable_state_contract_id: "light_state_v1",
          actuation_adapter_id: "ha_light_v1",
          hold_scope: "channel"
        }],
        device_id: null,
        hold_duration: { seconds: 1800 },
        power_recovery_policy: "never"
      };
    case "actuator_defaults":
      return { hold_duration: { seconds: 1800 } };
    case "fusion_rule":
      return {
        fusion_id: "",
        inputs: [{ fact_type: "", where: i, previous_cycle: !1 }],
        strategy: { kind: "formula_strategy", formula_id: gi, configuration: {
          bindings: [{
            input_index: 0,
            role: "primary",
            true_weight: 1,
            false_weight: 1,
            required_for_false: !0
          }],
          true_threshold: 1,
          false_threshold: 1
        } },
        produces: "occupancy.physical",
        where: i,
        stability: null
      };
    case "person":
      return { ha_person_id: "", household_role: "resident", ha_user_id: null };
    case "recipient":
      return { recipient_id: "", ha_person_id: null, endpoints: [], administrator: !1 };
    case "guard_profile":
      return { guard_profile_id: "", subject: i, bindings: [
        {
          capability: { capability_id: "occupancy", version: "1" },
          canonical_binding: { fact_type: "occupancy", where: {
            scope: "casa",
            room_id: null,
            zone_id: null,
            room_ids: null
          } }
        }
      ] };
    case "reaction":
      return e ? {
        reaction_id: "",
        reaction_descriptor_id: e.reaction_descriptor_id,
        reaction_descriptor_version: e.version,
        relation_profile: null,
        display_name: null,
        group_label: null,
        subject: i,
        canonical_descriptor_configuration: {
          trigger: {
            kind: "state_transition",
            fact_type: "occupancy",
            where: structuredClone(i),
            from_value: "absent",
            to_value: "present"
          },
          canonical_envelope: structuredClone(e.permitted_direct_envelope),
          bundle: [{
            actuator_id: "",
            controlled_channel: "on_off",
            action_intent: e.legal_action_intents[0],
            parameters: { power: !0 }
          }],
          guard_profile_id: "",
          timing_path_id: null,
          maximum_delay_seconds: null
        }
      } : null;
    default:
      return null;
  }
}
var $i = Object.freeze([
  "reaction_id",
  "guard_profile_id",
  "reaction_descriptor_id",
  "reaction_descriptor_version"
]);
function T(n, e = null, t = null) {
  if (Array.isArray(t) && !t.some((s) => n === s || n.startsWith(`${s}/`))) return !0;
  let i = n.slice(n.lastIndexOf("/") + 1);
  return e && n === `/${i}` && $i.includes(i) ? !0 : n === "/display_name" && e === "reaction";
}
function Ft(n, e) {
  let t = e?.stability;
  if (n !== "fusion_rule" || t?.kind !== "stability") return e;
  let i = structuredClone(e);
  for (let s of ["to_true", "to_false", "unavailable_grace"])
    typeof t[s] == "number" && (i.stability[s] = { seconds: t[s] });
  return i;
}
function U(n, e, t) {
  return {
    owner_layer: Oe(n),
    object_kind: n,
    object_id: e,
    operation: "add",
    expected_fingerprint: null,
    payload: Ft(n, t)
  };
}
function y(n) {
  return Array.isArray(n) ? n.map(y) : n === null || typeof n != "object" ? n : Object.hasOwn(n, "$fields") ? y(n.$fields) : Object.hasOwn(n, "$map") ? Object.fromEntries(
    n.$map.map(([e, t]) => [e, y(t)])
  ) : Object.hasOwn(n, "$set") ? n.$set.map(y) : n.$type === "PreparedPayload" ? y(n.value) : Object.fromEntries(Object.entries(n).map(([e, t]) => [e, y(t)]));
}
function Rt(n, e) {
  if (Oe(n) === "layer2" || n === "reaction" || n === "guard_profile" || n === "recipient") return y(e);
  let t = e?.$fields || e, i = y(t);
  return n === "room" || n === "person" ? i : n === "sensor" && i.sensor_input.unit_contract ? {
    sensor_id: i.sensor_input.read.sensor_id,
    entity_id: i.sensor_input.read.binding.entity_id,
    where: { scope: i.where.scope, room_id: i.where.room_id },
    fact_type: i.fact_type,
    unit: i.sensor_input.unit_contract.canonical_unit
  } : n === "fusion_rule" && i.strategy.formula_id === Fe ? {
    fusion_id: i.fusion_id,
    formula_id: Fe,
    input: {
      fact_type: i.inputs[0].fact_type,
      where: { scope: i.inputs[0].where.scope, room_id: i.inputs[0].where.room_id }
    },
    configuration: i.strategy.configuration,
    produces: i.produces
  } : n === "sensor" ? {
    sensor_id: i.sensor_input.read.sensor_id,
    entity_id: i.sensor_input.read.binding.entity_id,
    where: { scope: i.where.scope, room_id: i.where.room_id },
    fact_type: i.fact_type,
    mapping: i.sensor_input.interpretation.mapping,
    default: i.sensor_input.interpretation.default,
    physical_evidence_admission: i.physical_evidence_admission,
    physical_evidence_vacancy: i.physical_evidence_vacancy,
    correlation_group: i.correlation_group,
    recovery_observation: i.recovery_observation
  } : n === "actuator" ? {
    actuator_id: i.actuator_id,
    entity_id: i.entity_id,
    where: { scope: i.where.scope, room_id: i.where.room_id },
    hold_duration: i.hold_duration?.seconds ?? null,
    channels: i.channels
  } : n === "fusion_rule" ? {
    fusion_id: i.fusion_id,
    inputs: i.inputs.map((s) => ({
      fact_type: s.fact_type,
      where: { scope: s.where.scope, room_id: s.where.room_id }
    })),
    configuration: i.strategy.configuration,
    where: { scope: i.where.scope, room_id: i.where.room_id },
    stability: Object.fromEntries(["to_true", "to_false", "unavailable_grace"].map((s) => [s, i.stability[s]?.seconds ?? null]))
  } : null;
}
function B(n, e, t = null) {
  return {
    owner_layer: Oe(n.object_kind),
    object_kind: n.object_kind,
    object_id: n.object_id,
    operation: e,
    expected_fingerprint: n.fingerprint,
    payload: e === "remove" ? null : Ft(n.object_kind, t)
  };
}
function ue(n, e) {
  return {
    owner_layer: "layer5",
    object_kind: "reaction",
    object_id: n.object_id,
    operation: "rename",
    expected_fingerprint: n.fingerprint,
    payload: {
      display_name: e === "" ? null : e,
      group_label: n.definition?.group_label ?? null
    }
  };
}
function D(n, e, t = "") {
  return kt[n] ? e[kt[n]] : n === "reaction" ? e.reaction_id : n === "guard_profile" ? e.guard_profile_id : t;
}
function $(n, e, t) {
  let i = structuredClone(n);
  if (e === "/hold_duration" && i.hold_duration === null)
    return i.hold_duration = t === "" ? null : { seconds: Number(t) }, i;
  if (e === "/interpretation/default") {
    let c = i.interpretation.default;
    return i.interpretation.default = t === "no_default" ? { kind: "no_default" } : t === "boolean_default" ? !1 : t === "string_default" ? "" : typeof c == "boolean" ? t === !0 || t === "true" : t, i;
  }
  if (e === "/stability/kind" && i.stability === null)
    return i.stability = t === "window" ? { kind: "window", seconds: 1 } : { kind: "stability", to_true: null, to_false: null, unavailable_grace: null }, i;
  let s = e.slice(1).split("/").map((c) => c.replaceAll("~1", "/").replaceAll("~0", "~")), o = i;
  for (let c of s.slice(0, -1)) o = o[c];
  let a = s.at(-1), r = o[a];
  if (a === "kind") {
    let c = {
      "/interpretation": {
        mapping_interpretation: { kind: "mapping_interpretation", mapping: { on: !0, off: !1 }, default: { kind: "no_default" } },
        numeric_interpretation: { kind: "numeric_interpretation" },
        bucket_interpretation: { kind: "bucket_interpretation", buckets: [{ label: "", upper_bound: null }] }
      },
      "/binding": {
        state_read_binding: { kind: "state_read_binding", entity_id: "", source: "state" },
        attribute_read_binding: { kind: "attribute_read_binding", entity_id: "", attribute: "", source: "attribute" }
      },
      "/strategy": {
        direct_strategy: { kind: "direct_strategy" },
        unanimity_strategy: { kind: "unanimity_strategy", min_available: 1 },
        weighted_quorum_strategy: { kind: "weighted_quorum_strategy", weights: {}, threshold: 1, min_available_weight: 0 },
        precedence_strategy: { kind: "precedence_strategy" },
        formula_strategy: { kind: "formula_strategy", formula_id: "", configuration: {} }
      },
      "/stability": { window: { kind: "window", seconds: 1 }, stability: { kind: "stability", to_true: null, to_false: null, unavailable_grace: null } },
      "/interpretation/default": { no_default: { kind: "no_default" } }
    }, _ = e.slice(0, e.lastIndexOf("/"));
    if (c[_]?.[t]) {
      let h = _ === "/interpretation/default" ? i.interpretation : i;
      return _ === "/interpretation/default" ? h.default = structuredClone(c[_][t]) : _ === "/stability" && i.stability === null ? i.stability = structuredClone(c[_][t]) : h[a === "kind" ? _.split("/").at(-1) : a] = structuredClone(c[_][t]), i;
    }
  }
  if (o[a] = t === "" && mi.includes(a) ? null : typeof r == "boolean" ? t === "true" : typeof r == "number" ? t === "" ? null : Number(t) : r === null ? t === "" ? null : Ie.includes(a) || e.startsWith("/strategy/configuration/weights/") ? Number(t) : t : t, a === "scope" && Object.hasOwn(o, "room_id") && (t === "casa" ? o.room_id = null : t === "room" && o.room_id === null && (o.room_id = "")), s[0] === "subject" && i.canonical_descriptor_configuration?.trigger && (i.canonical_descriptor_configuration.trigger.where = structuredClone(i.subject)), e === "/canonical_descriptor_configuration/timing_path_id") {
    let c = i.canonical_descriptor_configuration;
    t ? (c.minimum_delay_seconds ??= null, c.seed_delay_seconds ??= null, c.trigger.from_value = "present", c.trigger.to_value = "absent") : (c.timing_path_id = null, delete c.minimum_delay_seconds, delete c.seed_delay_seconds, c.maximum_delay_seconds = null);
  }
  return i;
}
function w(n, e) {
  let t = (i) => [i.owner_layer, i.object_kind, i.object_id].join("\0");
  return [...n.filter((i) => t(i) !== t(e)), e].sort((i, s) => t(i) < t(s) ? -1 : t(i) > t(s) ? 1 : 0);
}
function k(n, e) {
  return { base_composed_generation_id: n, edits: e };
}
function Be(n) {
  let e = n[0]?.composed_generation_id;
  if (e === void 0 || n.some((t) => t.composed_generation_id !== e))
    throw new Error("Inconsistent object query generation");
  return e;
}
function pe(n, e) {
  return n.object_kind !== e.kind || n.object_id !== e.id;
}
function He(n, e, t) {
  return n.filter((i) => !pe(i, t) && i.field_path === e);
}
function ee(n, e = "", t = /* @__PURE__ */ new Set()) {
  for (let [i, s] of Object.entries(n)) {
    let o = `${e}/${i}`;
    t.add(o), !(i === "canonical_envelope" || s === null || typeof s != "object") && (Array.isArray(s) ? s.forEach((a, r) => {
      t.add(`${o}/${r}`), a !== null && typeof a == "object" && ee(a, `${o}/${r}`, t);
    }) : ee(s, o, t));
  }
  return t;
}
function fe(n, e, t, i = null) {
  let s = ee(e), o = i && new Set(i.map((a) => a.field_path.split("/")[1]));
  return n.filter((a) => pe(a, t) || a.field_path === null || !s.has(a.field_path) || o && !o.has(a.field_path.split("/")[1]));
}

// frontend/src/change-set.js
function It(n) {
  return n.length > 0;
}
function Me(n) {
  return !!n?.impact && n.errors.length === 0;
}
function Ot(n) {
  return n.impact.entries.length ? n.impact_fingerprint : null;
}
function qt(n, e = globalThis.crypto) {
  return n || (e.randomUUID ? e.randomUUID() : Array.from(e.getRandomValues(new Uint8Array(16)), (t) => t.toString(16).padStart(2, "0")).join(""));
}
function Nt(n, e) {
  let t = [];
  return { edits: n.map((s) => {
    let o = (e[s.object_kind] || []).find(
      (a) => a.object_id === s.object_id
    );
    return s.operation === "add" ? (o && t.push({ edit: s, current: o }), s) : ((!o || o.fingerprint !== s.expected_fingerprint) && t.push({ edit: s, current: o || null }), s);
  }), conflicts: t };
}
function Tt(n, e) {
  return n.filter((t) => !(t.owner_layer === e.owner_layer && t.object_kind === e.object_kind && t.object_id === e.object_id));
}
function Ut(n, e) {
  let t = new Set((e || []).map((i) => i.object_id));
  return [...new Set((n || []).filter((i) => i.layer === "layer5" && i.classification === "breaking" && t.has(i.consumer_id)).map((i) => i.consumer_id))];
}

// frontend/src/governance.js
function We(n, e, t) {
  let i = new Set(n.person_ids.filter((o) => !e.includes(o))), s = n.current_grants.filter((o) => i.has(o.granted_by_person_id));
  return s.some((o) => !t[`${o.reaction_id}\0${o.granted_by}`]) ? null : s.map((o) => ({
    reaction_id: o.reaction_id,
    granted_by: o.granted_by,
    disposition: t[`${o.reaction_id}\0${o.granted_by}`]
  }));
}
function Le(n, e, t, i, s, o) {
  let a = { operation_id: o, correlation_id: o };
  return n === "stage_authority" ? {
    type: "heima/v3/consent_authority/stage",
    ...a,
    expected_authority_generation_id: t.authority_generation_id,
    person_ids: i,
    dispositions: s
  } : {
    type: `heima/v3/reactions/${n === "grant" || n === "revoke" ? "set_consent" : n === "disable" ? "disable" : "promote"}`,
    ...a,
    reaction_id: e.reaction_id,
    expected_configuration_generation_id: e.configuration_generation_id,
    expected_authority_transition_id: e.authority_transition_id,
    ...n === "grant" || n === "revoke" ? { household_consent: n === "grant" } : {}
  };
}
function Bt(n) {
  return n.mode === "notification_only" && !!n.configuration_generation_id;
}
function Ht(n) {
  return !!n.configuration_generation_id && (n.mode === "automatic" || n.mode === "authorized_awaiting_household_consent");
}
function Mt(n) {
  return !!n.configuration_generation_id && n.authority_transition_id != null;
}
function Wt(n) {
  return {
    automatic: "on",
    notification_only: "held",
    authorized_awaiting_household_consent: "held",
    configuration_invalid: "bad"
  }[n] || "off";
}

// frontend/src/setup.js
var Ge = Object.freeze(["house", "automations", "devices", "people"]);
function Lt(n, e = !1) {
  return (n.room || []).length ? !(n.reaction || []).length && !e ? "automations" : ["sensor", "actuator", "fusion_rule"].some((t) => (n[t] || []).length) ? (n.person || []).length ? null : "people" : "devices" : "house";
}

// frontend/src/avatar.js
var Gt = "/heima_static/avatar/";
function Vt(n) {
  return { still: `${Gt}${n.season}_${n.state}.webp`, animated: `${Gt}${n.state}.gif` };
}
function Kt(n, e) {
  return e("avatar_alt", { state: e(`avatar_state.${n.state}`), season: e(`avatar_season.${n.season}`) });
}

// frontend/src/groups.js
function Ve(n) {
  let e = [], t = /* @__PURE__ */ new Map();
  for (let i of n) {
    if (i.group_key == null) {
      e.push({ key: null, label: null, members: [i] });
      continue;
    }
    let s = t.get(i.group_key);
    s || (s = { key: i.group_key, label: i.group_label, members: [] }, t.set(i.group_key, s), e.push(s)), s.members.push(i);
  }
  return e;
}
function Jt(n, e) {
  return n.map((t) => ({
    ...ue(t, t.definition.display_name ?? ""),
    payload: { display_name: t.definition.display_name ?? null, group_label: e || null }
  }));
}
function Zt(n, e, t, i, s = []) {
  let o = new Set(t);
  return n.canonical_descriptor_configuration.bundle.map((a, r) => {
    let c = structuredClone(n);
    return c.reaction_id = Z(`${e}_${a.actuator_id}`, o), c.display_name = s[r] ?? `${n.group_label} \xB7 ${i(a.actuator_id)}`, c.canonical_descriptor_configuration.bundle = [structuredClone(a)], U("reaction", c.reaction_id, c);
  });
}
function Ke(n) {
  if (!n.length) return null;
  let e = y(n[0].definition);
  if (!n.every((s) => {
    let o = y(s.definition);
    return o.reaction_descriptor_id === e.reaction_descriptor_id && o.reaction_descriptor_version === e.reaction_descriptor_version;
  })) return null;
  let t = n.find((s) => s.editable_fields == null);
  if (!t) return null;
  let i = structuredClone(y(t.definition));
  return !Array.isArray(i.canonical_descriptor_configuration?.bundle) || !i.canonical_descriptor_configuration.bundle.length ? null : (i.reaction_id = "", i.display_name = null, i.canonical_descriptor_configuration.bundle = [
    { ...structuredClone(i.canonical_descriptor_configuration.bundle[0]), actuator_id: "" }
  ], i);
}
var wi = /* @__PURE__ */ new Set([
  "/reaction_id",
  "/reaction_descriptor_id",
  "/reaction_descriptor_version",
  "/display_name",
  "/group_label"
]);
function Qt(n, e) {
  return e.slice(1).split("/").map((t) => t.replaceAll("~1", "/").replaceAll("~0", "~")).reduce((t, i) => t?.[i], n);
}
function Qe(n, e = []) {
  if (!n.length) return null;
  let t = n.map((a) => {
    let r = e.find((c) => c.object_kind === "reaction" && c.object_id === a.object_id && c.operation === "replace");
    return y(r?.payload ?? a.definition);
  }), { reaction_descriptor_id: i, reaction_descriptor_version: s } = t[0];
  return t.some((a) => a.reaction_descriptor_id !== i || a.reaction_descriptor_version !== s) ? null : [...new Set(t.flatMap((a) => [...ee(a)]))].filter((a) => !wi.has(a) && !a.startsWith("/canonical_descriptor_configuration/bundle") && t.every((r) => {
    let c = Qt(r, a);
    return c !== void 0 && (c === null || typeof c != "object");
  })).map((a) => {
    let r = n.flatMap((h, d) => T(a, "reaction", h.editable_fields) ? [] : [d]), _ = (r.length ? r : n.map((h, d) => d)).map((h) => Qt(t[h], a));
    return {
      path: a,
      value: _[0],
      different: _.some((h) => A(h) !== A(_[0])),
      editableMemberIds: r.map((h) => n[h].object_id),
      readonlyMemberIds: n.filter((h, d) => !r.includes(d)).map((h) => h.object_id)
    };
  });
}
function Yt(n, e, t, i) {
  let s = n.filter((a) => !T(t, "reaction", a.editable_fields) && !e.some((r) => r.object_kind === "reaction" && r.object_id === a.object_id && r.operation === "remove")), o = (a) => {
    let r = e.find((_) => _.object_kind === "reaction" && _.object_id === a.object_id), c = structuredClone(r?.operation === "replace" ? r.payload : y(a.definition));
    return r?.operation === "rename" && (c.display_name = r.payload.display_name, c.group_label = r.payload.group_label), c;
  };
  return s.length ? s.map((a) => B(a, "replace", $(o(a), t, i))) : [];
}

// frontend/src/panel.js
var ki = { en: ae, it: mt }, Je = "HEIMA_BUNDLE_ID:83b52ea26b32007f".slice(16), Xt = {
  en: {
    yes_no_default: "Boolean",
    text_default: "Text",
    "kind.no_default": "No default",
    "kind.formula_strategy": "Formula strategy",
    "kind.mapping_interpretation": "Mapping interpretation",
    "kind.numeric_interpretation": "Numeric interpretation",
    "kind.bucket_interpretation": "Bucket interpretation",
    "kind.state_read_binding": "State read",
    "kind.attribute_read_binding": "Attribute read",
    "kind.window": "Window",
    "kind.stability": "Stability"
  },
  it: {
    yes_no_default: "Booleano",
    text_default: "Testo",
    "kind.no_default": "Nessun valore predefinito",
    "kind.formula_strategy": "Strategia formula",
    "kind.mapping_interpretation": "Interpretazione mappa",
    "kind.numeric_interpretation": "Interpretazione numerica",
    "kind.bucket_interpretation": "Interpretazione fasce",
    "kind.state_read_binding": "Lettura stato",
    "kind.attribute_read_binding": "Lettura attributo",
    "kind.window": "Finestra",
    "kind.stability": "Stabilit\xE0"
  }
}, Ze = class extends E {
  static properties = {
    hass: { attribute: !1 },
    _session: { state: !0 },
    _reachable: { state: !0 },
    _address: { state: !0 },
    _items: { state: !0 },
    _suggestions: { state: !0 },
    _showDismissed: { state: !0 },
    _suggestionSelection: { state: !0 },
    _edits: { state: !0 },
    _goalsByRoom: { state: !0 },
    _goalsError: { state: !0 },
    _draftNeeds: { state: !0 },
    _selected: { state: !0 },
    _renameName: { state: !0 },
    _renameGroup: { state: !0 },
    _groupLabels: { state: !0 },
    _openGroupKey: { state: !0 },
    _draft: { state: !0 },
    _producerFlow: { state: !0 },
    _deviceFlow: { state: !0 },
    _draftNeed: { state: !0 },
    _producerEntities: { state: !0 },
    _errors: { state: !0 },
    _dataError: { state: !0 },
    _descriptors: { state: !0 },
    _formSchemas: { state: !0 },
    _haPersons: { state: !0 },
    _haUsers: { state: !0 },
    _validationUnavailable: { state: !0 },
    _loadingData: { state: !0 },
    _preview: { state: !0 },
    _changeError: { state: !0 },
    _conflicts: { state: !0 },
    _busyChange: { state: !0 },
    _showChanges: { state: !0 },
    _goalStep: { state: !0 },
    _overview: { state: !0 },
    _todo: { state: !0 },
    _readError: { state: !0 },
    _setupStep: { state: !0 },
    _setupActive: { state: !0 },
    _authoritySelection: { state: !0 },
    _dispositionChoices: { state: !0 },
    _pendingAction: { state: !0 },
    _actionError: { state: !0 },
    _busyAction: { state: !0 },
    _toast: { state: !0 },
    _info: { state: !0 },
    _infoError: { state: !0 },
    _health: { state: !0 },
    _healthError: { state: !0 },
    _diagnosticsWindow: { state: !0 },
    _diagnosticsBusy: { state: !0 },
    _diagnosticsError: { state: !0 }
  };
  constructor() {
    super(), this._session = null, this._info = null, this._infoError = !1, this._health = null, this._healthError = !1, this._healthLoading = !1, this._diagnosticsWindow = "24h", this._diagnosticsBusy = !1, this._diagnosticsError = !1, this._reachable = !1, this._address = re(window.location.href), this._loading = !1, this._items = {}, this._suggestions = [], this._showDismissed = !1, this._suggestionSelection = [], this._goalsByRoom = {}, this._goalsError = !1, this._goalsSerial = 0, this._draftNeeds = [], this._reactionItems = [], this._selected = null, this._renameName = "", this._renameGroup = "", this._groupLabels = {}, this._openGroupKey = null, this._draft = null, this._producerFlow = null, this._deviceFlow = null, this._draftNeed = null, this._needSerial = 0, this._deviceEntities = [], this._producerEntities = [], this._errors = [], this._addedToConsumer = null, this._dataError = !1, this._descriptors = [], this._formSchemas = {}, this._haPersons = [], this._haUsers = [], this._personPickerItems = () => this._haPersons.map((e) => ({ id: e.id, primary: e.name })), this._validationUnavailable = !1, this._loadingData = !1, this._edits = [], this._baseGeneration = void 0, this._loadSerial = 0, this._validateSerial = 0, this._preview = null, this._changeError = null, this._conflicts = [], this._busyChange = !1, this._showChanges = !1, this._goalStep = 0, this._operationId = null, this._overview = null, this._todo = null, this._readError = !1, this._setupStep = void 0, this._setupActive = !1, this._goalsSkipped = !1, this._authoritySelection = null, this._dispositionChoices = {}, this._pendingAction = null, this._actionError = null, this._busyAction = !1, this._toast = null, this._onBeforeUnload = (e) => {
      It(this._edits) && (e.preventDefault(), e.returnValue = "");
    }, this._onPopState = () => {
      this._selected = null, this._address = re(window.location.href);
    }, this._onOnline = () => this._loadSession();
  }
  connectedCallback() {
    super.connectedCallback(), window.addEventListener("popstate", this._onPopState), window.addEventListener("online", this._onOnline), window.addEventListener("beforeunload", this._onBeforeUnload), this._loadSession();
  }
  disconnectedCallback() {
    window.removeEventListener("popstate", this._onPopState), window.removeEventListener("online", this._onOnline), window.removeEventListener("beforeunload", this._onBeforeUnload), super.disconnectedCallback();
  }
  updated(e) {
    e.has("hass") && (this.hass?.connection?.connected === !1 ? this._reachable = !1 : (!this._session || !this._reachable) && this._loadSession()), (e.has("_address") || e.has("_session")) && this._loadObjects(), (e.has("_address") || e.has("_session")) && this._loadInfo(), (e.has("_session") || e.has("hass")) && this._loadHealth(), e.has("_address") && this._address.type === "health" && this._loadHealth(!0), e.has("_session") && (this._loadPanelReads(), this._loadSetupProgress()), (e.has("_items") || e.has("_edits")) && this._loadGoals();
  }
  async _loadSession() {
    if (!(!this.hass || this._loading)) {
      this._loading = !0;
      try {
        this._session = await this.hass.callWS({ type: "heima/v3/session" }), this._reachable = !0;
      } catch {
        this._reachable = !1;
      } finally {
        this._loading = !1;
      }
    }
  }
  _t(e, t = {}) {
    let i = this.hass?.locale?.language?.split("-")[0] || "en";
    return ((ki[i] || ae)[e] || Xt[i]?.[e] || ae[e] || Xt.en[e] || "").replace(/\{([a-z_]+)\}/g, (o, a) => String(t[a] ?? ""));
  }
  _showToast() {
    this._toast = this._t("toast_done"), clearTimeout(this._toastTimer), this._toastTimer = setTimeout(() => {
      this._toast = null;
    }, 2800);
  }
  _navigate(e, t, i) {
    let s = vt(e, t, i);
    window.history.pushState({}, "", s), this._address = re(s), this._selected = null, this._draft = null, this._producerFlow = null, this._deviceFlow = null, this._errors = [], (e === "overview" || e === "todo" || e === "automations") && this._loadPanelReads();
  }
  async _loadPanelReads() {
    if (!this.hass || !this._session) return;
    let e = this._session.roles || [];
    try {
      this._overview = await this.hass.callWS({ type: "heima/v3/overview" }), this._todo = e.includes("resident") ? await this.hass.callWS({ type: "heima/v3/todo" }) : null, this._readError = !1, this._authoritySelection || (this._authoritySelection = [...this._overview?.consent_authority?.person_ids || []]);
    } catch {
      this._readError = !0;
    }
  }
  async _loadInfo() {
    if (!(!this.hass || this._address.section !== "system" || !(this._session?.roles || []).includes("administrator")))
      try {
        this._info = (await this.hass.callWS({ type: "heima/v3/system/info" })).versions, this._infoError = !1;
      } catch {
        this._infoError = !0;
      }
  }
  async _loadHealth(e = !1) {
    if (!this.hass || !(this._session?.roles || []).includes("administrator") || this._healthLoading) return;
    let t = ze(this.hass);
    if (!(!e && this._health && this._health.state === t)) {
      this._healthLoading = !0;
      try {
        this._health = await this.hass.callWS({ type: "heima/v3/system/health" }), this._healthError = !1;
      } catch {
        this._healthError = !0;
      } finally {
        this._healthLoading = !1;
      }
    }
  }
  _healthSentences() {
    return [
      ...(this._health?.runtime_error_causes || []).map((e) => this._t(`runtime_error.${e}`) || e),
      ...(this._health?.degradation_codes || []).map((e) => this._t(`degradation.${e}`) || e)
    ];
  }
  async _downloadDiagnostics() {
    if (!this._diagnosticsBusy) {
      this._diagnosticsBusy = !0, this._diagnosticsError = !1;
      try {
        let e = this._diagnosticsWindow, t = await this.hass.callWS({ type: "heima/v3/diagnostics", window: e }), i = new Blob([JSON.stringify(t)], { type: "application/json" }), s = URL.createObjectURL(i);
        try {
          let o = document.createElement("a");
          o.href = s, o.download = `heima-diagnostics-${e}-${t.generated_at.replaceAll(":", "-")}.json`, document.body.appendChild(o);
          try {
            o.click();
          } finally {
            o.remove();
          }
        } finally {
          URL.revokeObjectURL(s);
        }
        this._showToast();
      } catch {
        this._diagnosticsError = !0;
      } finally {
        this._diagnosticsBusy = !1;
      }
    }
  }
  async _loadSetupProgress() {
    if (!(!this.hass || !(this._session?.roles || []).includes("administrator")))
      try {
        let e = ["room", "sensor", "actuator", "fusion_rule", "person", "reaction"], t = await Promise.all(e.map((i) => this.hass.callWS({ type: "heima/v3/objects/list", object_kind: i })));
        this._setupStep = Lt(Object.fromEntries(e.map((i, s) => [i, t[s].objects])), this._goalsSkipped), this._setupActive && this._setupStep && this._navigate(this._setupStep), this._setupStep || (this._setupActive = !1);
      } catch {
        this._setupStep = void 0;
      }
  }
  _startSetup() {
    this._setupStep && (this._setupActive = !0, this._navigate(this._setupStep));
  }
  _skipGoals() {
    return this._goalsSkipped = !0, this._loadSetupProgress();
  }
  async _loadGoals() {
    if (!this.hass || !this._session?.roles?.includes("administrator") || !["automations", "devices"].includes(this._address.section) || this._baseGeneration === void 0) return;
    let e = ++this._goalsSerial, t = new Set(this._edits.filter((s) => s.object_kind === "reaction" && s.operation === "add" && s.payload?.subject?.scope === "room").map((s) => s.payload.subject.room_id)), i = j("room", this._items, this._edits).filter((s) => this._address.section === "automations" || t.has(s.id));
    try {
      let s = await Promise.all(i.map((o) => this.hass.callWS({
        type: "heima/v3/goals/list",
        room_id: o.id,
        change_set: k(this._baseGeneration, this._edits)
      })));
      e === this._goalsSerial && (this._goalsByRoom = Object.fromEntries(i.map((o, a) => [o.id, s[a]])), this._goalsError = !1);
    } catch {
      e === this._goalsSerial && (this._goalsError = !0);
    }
  }
  _chooseGoal(e, t) {
    let i = this._descriptors.find((_) => _.reaction_descriptor_id === t.reaction_descriptor_id && _.version === t.version);
    if (!i) return;
    let s = j("guard_profile", this._items, this._edits), o = s.filter((_) => _.definition?.subject?.scope === "room" && _.definition.subject.room_id === e), a;
    if (o.length === 1) a = o[0].id;
    else {
      let _ = new Set(s.map((d) => d.id)), h = `${e}_guards`;
      a = h;
      for (let d = 2; _.has(a); d++)
        a = `${h}_${d}`;
      this._edits = w(this._edits, U("guard_profile", a, {
        guard_profile_id: a,
        subject: { scope: "room", room_id: e, zone_id: null, room_ids: null },
        bindings: t.required_guard_bindings
      }));
    }
    this._startDraft("reaction", i), this._goalStep = 0, this._draft = { ...this._draft, goalLabel: this._t(t.label_key) };
    let r = { scope: "room", room_id: e, zone_id: null, room_ids: null }, c = structuredClone(this._draft.payload.canonical_descriptor_configuration);
    c.trigger?.where?.room_id === "" && (c.trigger.where = { ...r }), c.guard_profile_id = a, this._setDraftPayload("/subject", {
      ...this._draft.payload,
      subject: r,
      canonical_descriptor_configuration: c
    }), this._draft = { ...this._draft, touchedPaths: [] };
  }
  _setAuthorityPerson(e, t) {
    let i = new Set(this._authoritySelection || []);
    t ? i.add(e) : i.delete(e), this._authoritySelection = [...i], this._pendingAction = null;
  }
  _setDisposition(e, t) {
    this._dispositionChoices = {
      ...this._dispositionChoices,
      [`${e.reaction_id}\0${e.granted_by}`]: t
    };
  }
  _prepareAction(e, t = null) {
    let i = this._overview?.consent_authority, s = this._authoritySelection || [], o = e === "stage_authority" ? We(i, s, this._dispositionChoices) : null;
    if (e === "stage_authority" && o === null) return;
    let a = crypto.randomUUID();
    this._pendingAction = { action: e, item: t, command: Le(
      e,
      t,
      i,
      s,
      o,
      a
    ) }, this._actionError = null;
  }
  _prepareGroupAction(e, t) {
    let i = t.filter((s) => this._canOfferAction(e, s)).map((s) => ({
      member: s,
      command: Le(e, s, null, null, null, crypto.randomUUID())
    }));
    this._pendingAction = { action: e, members: t, commands: i, results: null }, this._actionError = null;
  }
  _canOfferAction(e, t) {
    let i = this._session?.roles || [], s = i.includes("administrator");
    if (e === "promote") return s && Bt(t);
    if (e === "disable") return s && Ht(t);
    let o = i.includes("resident") && this._session?.consent_authority, a = this._overview?.consent_authority?.current_grants || [];
    return e === "revoke" && o && Mt(t) && (!s || a.some((r) => r.reaction_id === t.reaction_id));
  }
  async _confirmAction() {
    if (!(!this._pendingAction || this._pendingAction.results || this._busyAction)) {
      if (this._busyAction = !0, this._actionError = null, this._pendingAction.members) {
        let e = this._pendingAction, t = [];
        for (let { member: i, command: s } of e.commands)
          try {
            let o = await this.hass.callWS(s);
            t.push({
              reaction_id: i.reaction_id,
              outcome: o.outcome,
              code: (o.rejection_codes || []).join(", ")
            });
          } catch (o) {
            t.push({
              reaction_id: i.reaction_id,
              outcome: "rejected",
              code: o.code || "action_failed"
            });
          }
        this._pendingAction = { ...e, results: t }, this._busyAction = !1, await this._loadPanelReads();
        return;
      }
      try {
        let e = await this.hass.callWS(this._pendingAction.command);
        if (e.outcome !== "applied" && e.outcome !== "idempotent_replay") {
          this._actionError = (e.rejection_codes || []).join(", ") || e.outcome, this._pendingAction = null, await this._loadPanelReads();
          return;
        }
        this._pendingAction = null, this._authoritySelection = null, this._dispositionChoices = {}, this._showToast(), await this._loadSession(), await this._loadPanelReads();
      } catch (e) {
        this._actionError = e.code || "action_failed";
      } finally {
        this._busyAction = !1;
      }
    }
  }
  async _loadObjects() {
    this._suggestionSelection = [], this._suggestions = [];
    let e = this._session?.roles || [], t = Re[this._address.section];
    if (!this.hass || !e.includes("administrator") || !t) {
      ++this._loadSerial, this._selected = null, this._suggestions = [];
      return;
    }
    let i = ++this._loadSerial;
    this._dataError = !1, this._loadingData = !0;
    try {
      let s = [.../* @__PURE__ */ new Set([...t, "room", "zone", "opening", "sensor", "fusion_rule", "actuator"])], o = await Promise.all(s.map((u) => this.hass.callWS({ type: "heima/v3/objects/list", object_kind: u }))), a = await Promise.all(t.filter((u) => u !== "reaction").map((u) => this.hass.callWS({ type: "heima/v3/forms/schema", object_kind: u }))), r = await this.hass.callWS({
        type: "heima/v3/suggestions/list",
        show_dismissed: this._showDismissed,
        ...this._edits.length ? { change_set: {
          base_composed_generation_id: this._baseGeneration,
          edits: this._edits
        } } : {}
      }), c = this._address.section === "automations" ? (await this.hass.callWS({ type: "heima/v3/reactions/descriptors" })).descriptors : [], _ = ["people", "notifications"].includes(this._address.section) ? await this.hass.callWS({ type: "person/list" }) : null, h = this._address.section === "people" ? await this.hass.callWS({ type: "config/auth/list" }).catch(() => []) : [];
      if (i !== this._loadSerial) return;
      let d = Be(o);
      if (r.composed_generation_id !== d) throw new Error("Stale suggestion query");
      if (this._edits.length || (this._baseGeneration = d), this._items = Object.fromEntries(s.map((u, p) => [u, o[p].objects])), this._formSchemas = Object.fromEntries(a.map((u) => [u.object_kind, u])), this._suggestions = r.suggestions, this._descriptors = c, this._haPersons = _ ? [..._.storage || [], ..._.config || []] : [], this._haUsers = Array.isArray(h) ? h : h.users || [], this._selected = null, this._address.id) {
        let u = await this.hass.callWS({
          type: "heima/v3/objects/get",
          object_kind: this._address.type,
          object_id: this._address.id
        });
        if (u.composed_generation_id !== d) throw new Error("Stale object query");
        i === this._loadSerial && (this._selected = u.object, this._renameName = u.object?.definition?.display_name ?? "", this._renameGroup = u.object?.definition?.group_label ?? "");
      }
    } catch {
      i === this._loadSerial && (this._dataError = !0);
    } finally {
      i === this._loadSerial && (this._loadingData = !1);
    }
  }
  _startDraft(e, t = null, i = null) {
    this._deviceFlow = null, this._addedToConsumer = null;
    let s = this._formSchemas[e], o = s ? te(s) : he(e, t, i);
    o && (this._draft = {
      kind: e,
      id: "",
      payload: o,
      descriptor: t,
      schema: s,
      templateChoice: s?.templates?.length ? "" : null,
      touchedPaths: [],
      saveAttempted: !1
    }, this._errors = [], this._validationUnavailable = !1, this._revealDraft(), this._loadDraftNeed());
  }
  _startGroupMember(e) {
    this._deviceFlow = null;
    let t = e.members.map((o) => (this._items.reaction || []).find((a) => a.object_id === o.reaction_id));
    if (t.some((o) => !o)) return;
    let i = Ke(t);
    if (!i) return;
    let s = this._descriptors.find((o) => o.reaction_descriptor_id === i.reaction_descriptor_id && o.version === i.reaction_descriptor_version);
    this._draft = {
      kind: "reaction",
      id: "",
      payload: i,
      descriptor: s,
      schema: null,
      touchedPaths: [],
      saveAttempted: !1
    }, this._errors = [], this._validationUnavailable = !1, this._revealDraft(), this._loadDraftNeed();
  }
  _setGroupMode(e) {
    this._draft = { ...this._draft, groupCreate: e, groupBaseId: "", memberNames: [] }, this._errors = [];
  }
  _revealDraft() {
    this.isConnected && this.updateComplete.then(() => {
      let e = this.renderRoot.querySelector("aside");
      e.scrollIntoView({ block: "start" }), e.querySelector("input, select, textarea, ha-entity-picker, ha-area-picker, ha-device-picker, ha-generic-picker, button")?.focus();
    });
  }
  _startSuggestion(e) {
    this._deviceFlow = null, this._addedToConsumer = null;
    let t = le(e), i = null;
    if (e.operation === "replace") {
      let s = e.definition.ha_person_id, o = (this._items.person || []).find((a) => a.object_id === s);
      if (!o) return;
      i = { ...o, fingerprint: e.expected_fingerprint };
    }
    this._draft = {
      kind: e.object_kind,
      id: "",
      payload: t,
      current: i,
      decisionBaseline: structuredClone(t),
      requiredDecisions: e.required_decisions || [],
      question: e.question ? e.question : null,
      questionAnswer: e.question ? "" : null,
      suggestion: e,
      schema: this._formSchemas[e.object_kind]
    }, this._errors = [], this._validationUnavailable = !1, this._revealDraft();
  }
  _toggleSuggestion(e, t) {
    let i = `${e.key.source}\0${e.key.source_id}`, s = new Set(this._suggestionSelection);
    t ? s.add(i) : s.delete(i), this._suggestionSelection = [...s];
  }
  _isSuggestionStaged(e) {
    return de(e, this._edits);
  }
  _takenSuggestionIds(e) {
    return /* @__PURE__ */ new Set([
      ...(this._items[e] || []).map((t) => t.object_id),
      ...this._edits.filter((t) => t.object_kind === e).map((t) => t.object_id)
    ]);
  }
  _chooseTemplate(e) {
    let t = this._draft;
    this._draft = {
      ...t,
      payload: te(t.schema),
      templateChoice: e,
      templateEntityId: "",
      templateError: null,
      templateLoading: !1,
      suggestion: null,
      requiredDecisions: [],
      confirmedDecisions: [],
      question: null,
      questionAnswer: null,
      idEdited: !1,
      factTypeEdited: !1
    }, this._errors = [], this._validationUnavailable = !1;
  }
  async _prefillTemplateEntity(e) {
    let t = this._draft, i = t.templateChoice;
    if (this._draft = {
      ...t,
      templateEntityId: e,
      templateError: null,
      templateLoading: !!e,
      payload: te(t.schema),
      suggestion: null,
      requiredDecisions: [],
      confirmedDecisions: [],
      question: null,
      questionAnswer: null
    }, this._errors = [], !e) return;
    let s = new Set(this._edits.filter((o) => o.object_kind === t.kind && o.operation === "add").map((o) => o.object_id));
    try {
      let o = await this.hass.callWS({
        type: "heima/v3/forms/template_prefill",
        template_id: i,
        entity_id: e
      });
      if (this._draft.templateChoice !== i || this._draft.templateEntityId !== e) return;
      let a = structuredClone(o.definition), r = D(t.kind, a);
      if (s.has(r) && (a = q(o, a, s)), this._producerFlow?.step === "sensor") {
        let h = this._producerFlow.consumer.payload.subject;
        this._producerFlow.requirement.location_kinds.includes(h?.scope) && (a.where = structuredClone(h), a = q(o, a, this._takenSuggestionIds("sensor")));
      }
      this._draft.deviceFlow === !0 && this._deviceFlow?.kind === "sensor" && (a.where = structuredClone(this._deviceFlow.consumer.payload.subject), a = q(o, a, this._takenSuggestionIds("sensor")));
      let c = (o.required_decisions || []).filter((h) => h !== "/where"), _ = a.where?.scope === "room" && a.where.room_id || a.where?.scope === "casa" || a.where?.scope === "zone" && a.where.zone_id || a.where?.scope === "room_group" && a.where.room_ids?.length ? c : [...c, "/where"];
      this._draft = {
        ...this._draft,
        payload: a,
        suggestion: o,
        decisionBaseline: structuredClone(a),
        requiredDecisions: _,
        question: o.question || null,
        questionAnswer: o.question ? "" : null,
        templateLoading: !1
      }, this._validateDraft();
    } catch (o) {
      if (this._draft.templateChoice === i && this._draft.templateEntityId === e) {
        let a = [
          "template_not_applicable.entity_missing",
          "template_not_applicable.rule_mismatch"
        ].includes(o.message) ? o.message : "template_not_applicable";
        this._draft = { ...this._draft, templateLoading: !1, templateError: this._t(a) };
      }
    }
  }
  _startSuggestionQueue(e) {
    let [t, ...i] = e;
    this._startSuggestion(t), this._draft && (this._draft = { ...this._draft, suggestionQueue: i });
  }
  async _dismissSuggestion(e, t = !1) {
    try {
      await this.hass.callWS({
        type: `heima/v3/suggestions/${t ? "restore" : "dismiss"}`,
        key: e.key,
        operation_id: crypto.randomUUID()
      }), await this._loadObjects();
    } catch {
      this._dataError = !0;
    }
  }
  async _dismissAllSuggestions(e) {
    try {
      for (let t of e.filter((i) => !i.dismissed))
        await this.hass.callWS({
          type: "heima/v3/suggestions/dismiss",
          key: t.key,
          operation_id: crypto.randomUUID()
        });
      await this._loadObjects();
    } catch {
      this._dataError = !0;
    }
  }
  _suggestionEntityId(e) {
    return e.object_kind === "sensor" ? e.definition.binding?.entity_id : e.definition.entity_id;
  }
  _suggestionTitle(e) {
    let t = e.definition.display_name || (e.key.source === "floor" ? this._t("suggestion.floor_zone", { level: e.key.source_id }) : this._suggestionEntityId(e) || e.key.source_id);
    return `${this._t(`kind.${e.object_kind}`)} \xB7 ${t}`;
  }
  _suggestionSummary(e) {
    let { source: t } = e.key, i = e.definition, s = this.hass?.locale?.language || "en", o = (a, r) => N(
      { reference: a },
      r,
      "",
      this._items,
      this._edits,
      (c) => this._t(c),
      s
    );
    if (t === "ha_area") return [
      i.display_name || e.key.source_id,
      i.floor == null ? this._t("suggestion.floor_undecided") : `${this._t("field.floor")} ${i.floor}`
    ].join(" \xB7 ");
    if (t === "ha_label" || t === "floor") return new Intl.ListFormat(s).format(
      (i.room_ids || []).map((a) => o("room", a))
    );
    if (["discovery_entity", "device_sibling", "actuator_entity"].includes(t)) {
      let a = this._suggestionEntityId(e);
      return [
        this.hass?.states?.[a]?.attributes?.friendly_name || a,
        e.template_id ? this._t(`template.${e.template_id}`) : "",
        e.suggested_location ? Ue(
          e.suggested_location,
          o,
          (r) => this._t(r),
          s
        ) : ""
      ].filter(Boolean).join(" \xB7 ");
    }
    return t === "person_user" ? [
      this._haPersons.find((a) => a.id === i.ha_person_id)?.name || i.display_name || e.key.source_id,
      this._haUsers.find((a) => a.id === i.ha_user_id)?.name || i.ha_user_id
    ].filter(Boolean).join(" \xB7 ") : "";
  }
  _renderSuggestions(e) {
    let t = new Set(["sensor", "actuator"].flatMap((s) => (this._items[s] || []).map((o) => o.definition?.device_id).filter(Boolean))), i = $t(this._suggestions, e, t);
    return ["house", "devices", "people"].includes(e) ? e === "devices" ? l`<section class="suggestions">
      <h3>${this._t("suggestions")}</h3>
      <label class="suggestion-toggle"><input type="checkbox" .checked=${this._showDismissed}
        @change=${(s) => {
      this._showDismissed = s.target.checked, this._loadObjects();
    }}>
        ${this._t("show_dismissed")}</label>
      ${i.length ? i.map((s) => this._renderDeviceSuggestionGroup(s)) : l`<p class="hint">${this._t("no_suggestions")}</p>`}</section>` : l`<section class="suggestions"><h3>${this._t("suggestions")}</h3>
      <label class="suggestion-toggle"><input type="checkbox" .checked=${this._showDismissed}
        @change=${(s) => {
      this._showDismissed = s.target.checked, this._loadObjects();
    }}>
        ${this._t("show_dismissed")}</label>
      ${i.length ? i.map((s) => l`<article class="suggestion-group">
        ${s.key.startsWith("room:") ? l`<h4>${this._t(
      "suggested_room",
      { id: this._roomName(s.key.split(":")[1]) }
    )}</h4>` : s.key.startsWith("device:") ? l`<h4>${this._t("suggested_device", { id: s.key.slice(7) })}</h4>` : s.key.startsWith("actuator:") ? l`<h4>${this._t("suggested_actuator_group", {
      room: this._roomName(s.items[0].suggested_location?.room_id || "")
    })}</h4>` : ""}
        ${s.items.map((o) => l`<div class="suggestion">
          ${s.key === "rooms:areas" || s.key.startsWith("actuator:") || s.key.startsWith("room:") && s.key.endsWith(":sensor") && o.key.source === "discovery_entity" && (o.template_id === "layer2.occupancy_evidence" || o.template_id?.startsWith("layer2.environmental.")) ? l`<input type="checkbox" ?disabled=${this._isSuggestionStaged(o)}
              .checked=${this._suggestionSelection.includes(
      `${o.key.source}\0${o.key.source_id}`
    )}
              aria-label=${this._t("select_suggestion")}
              @change=${(a) => this._toggleSuggestion(o, a.target.checked)}>` : ""}
          <strong>${this._suggestionTitle(o)}</strong>
          <p>${this._suggestionSummary(o)}</p>
          ${(o.required_decisions || []).map((a) => l`<p>
            ${this._t("confirm_decision", { field: this._t(`field.${a.split("/").filter(Boolean).at(-1)}`) })}
          </p>`)}
          ${o.question ? l`<p>${this._t(o.question)}</p>` : ""}
          ${o.dismissed ? l`<button class="primary" @click=${() => this._dismissSuggestion(o, !0)}>
            ${this._t("restore_suggestion")}</button>` : l`<button
            class="primary"
            ?disabled=${this._isSuggestionStaged(o)}
            @click=${() => this._startSuggestion(o)}>${this._t(this._isSuggestionStaged(o) ? "suggestion_staged" : "accept_suggestion")}</button><button @click=${() => this._dismissSuggestion(o)}>
            ${this._t("dismiss_suggestion")}</button>`}
        </div>`)}
        ${s.items.length > 1 && (s.key.startsWith("actuator:") || s.key === "rooms:areas" || s.key.startsWith("room:") && s.key.endsWith(":sensor")) ? (() => {
      let o = s.items.filter((a) => !this._isSuggestionStaged(a) && (s.key.endsWith(":sensor") ? a.key.source === "discovery_entity" && (a.template_id === "layer2.occupancy_evidence" || a.template_id?.startsWith("layer2.environmental.")) : !0) && this._suggestionSelection.includes(`${a.key.source}\0${a.key.source_id}`));
      return l`<button ?disabled=${o.length < 2}
            @click=${() => s.key.startsWith("actuator:") ? this._startSuggestionBatch(o) : s.key.endsWith(":sensor") ? this._startSensorBatch(o) : this._startSuggestionQueue(o)}>
            ${this._t("accept_group", { count: o.length })}</button>`;
    })() : ""}
      </article>`) : l`<p class="hint">${this._t("no_suggestions")}</p>`}</section>` : "";
  }
  _renderDeviceSuggestionCard(e, t = !1) {
    return l`<div class="suggestion">
      ${t ? l`<input type="checkbox" ?disabled=${this._isSuggestionStaged(e)}
        .checked=${this._suggestionSelection.includes(
      `${e.key.source}\0${e.key.source_id}`
    )}
        aria-label=${this._t("select_suggestion")}
        @change=${(i) => this._toggleSuggestion(e, i.target.checked)}>` : ""}
      <strong>${this._suggestionTitle(e)}</strong>
      <p>${this._suggestionSummary(e)}</p>
      ${(e.required_decisions || []).map((i) => l`<p>${this._t(
      "confirm_decision",
      { field: this._t(`field.${i.split("/").filter(Boolean).at(-1)}`) }
    )}</p>`)}
      ${e.question ? l`<p>${this._t(e.question)}</p>` : ""}
      ${e.dismissed ? l`<button class="primary" @click=${() => this._dismissSuggestion(e, !0)}
        >${this._t("restore_suggestion")}</button>` : l`<button
        class="primary"
        ?disabled=${this._isSuggestionStaged(e)}
        @click=${() => this._startSuggestion(e)}>${this._t(this._isSuggestionStaged(e) ? "suggestion_staged" : "accept_suggestion")}</button><button
        @click=${() => this._dismissSuggestion(e)}>${this._t("dismiss_suggestion")}</button>`}
    </div>`;
  }
  _renderDeviceSuggestionGroup(e) {
    let t = e.key.startsWith("room:") ? e.key.slice(5) : null, i = t ? this._goalsByRoom?.[t]?.staged_reactions || [] : [], s = new Set(this._edits.filter((u) => u.object_kind === "reaction" && u.operation === "add" && u.payload?.subject?.scope === "room" && u.payload.subject.room_id === t).map((u) => u.object_id)), o = new Set(i.filter((u) => s.has(u.reaction_id)).flatMap((u) => u.needs || []).flatMap((u) => u.suggestion_keys || []).map((u) => `${u.source}\0${u.source_id}`)), a = e.items.filter((u) => t && !u.dismissed && o.has(`${u.key.source}\0${u.key.source_id}`)), r = e.items.filter((u) => !a.includes(u)), c = (u) => !u.dismissed && (u.key.source === "actuator_entity" || t && u.key.source === "discovery_entity" && (u.template_id === "layer2.occupancy_evidence" || u.template_id?.startsWith("layer2.environmental."))), _ = r.filter((u) => c(u) && this._suggestionSelection.includes(`${u.key.source}\0${u.key.source_id}`)), h = _.length > 1 && !!_[0].grouping_key && _.every((u) => u.key.source === "actuator_entity" && u.grouping_key === _[0].grouping_key), d = t && _.length > 1 && _.every((u) => u.key.source === "discovery_entity");
    return l`<article class="suggestion-group">
      <h4>${t ? this._t("suggested_room", { id: this._roomName(t) }) : e.key === "no-room" ? this._t("no_room") : e.key.startsWith("device:") ? this._t("suggested_device", { id: e.key.slice(7) }) : ""}</h4>
      ${a.map((u) => this._renderDeviceSuggestionCard(u))}
      ${e.key.startsWith("room:") || e.key === "no-room" ? l`<details><summary>${this._t(
      "other_devices_in_room",
      { count: r.filter((u) => !u.dismissed).length }
    )}</summary>
        ${r.map((u) => this._renderDeviceSuggestionCard(u, c(u)))}
        <button ?disabled=${!(h || d)} @click=${() => h ? this._startSuggestionBatch(_) : this._startSensorBatch(_)}
          >${this._t("accept_group", { count: _.length })}</button>
        <button @click=${() => this._dismissAllSuggestions(r)}
          >${this._t("dismiss_all")}</button></details>` : r.map((u) => this._renderDeviceSuggestionCard(u))}
    </article>`;
  }
  _answerSuggestionQuestion(e) {
    let t = e === "yes" ? this._draft.suggestion.definition.channels : [];
    this._draft = {
      ...this._draft,
      questionAnswer: e,
      payload: { ...this._draft.payload, channels: structuredClone(t) }
    };
  }
  _confirmSuggestionDecision(e, t) {
    let i = new Set(this._draft.confirmedDecisions || []);
    t ? i.add(e) : i.delete(e), this._draft = { ...this._draft, confirmedDecisions: [...i] };
  }
  _missingSuggestionDecision() {
    return (this._draft.requiredDecisions || []).find((e) => !(this._draft.confirmedDecisions || []).includes(e) && !this._decisionChanged(e));
  }
  _decisionValue(e, t) {
    return t.slice(1).split("/").reduce((i, s) => i?.[s.replaceAll("~1", "/").replaceAll("~0", "~")], e);
  }
  _decisionChanged(e) {
    return JSON.stringify(this._decisionValue(this._draft.decisionBaseline, e)) !== JSON.stringify(this._decisionValue(this._draft.payload, e));
  }
  _decisionNeedsConfirmation(e) {
    if (this._decisionChanged(e)) return !1;
    let t = this._decisionValue(this._draft.payload, e);
    if (t != null && t !== "" && (!Array.isArray(t) || t.length)) return !0;
    let i = this._draft.schema?.fields.find((s) => s.field_path === e);
    return i?.widget === "variant" && qe(i, t)?.variant === "null";
  }
  _startSuggestionBatch(e) {
    let t = e[0];
    this._startSuggestion(t), this._draft && (this._draft = { ...this._draft, suggestionBatch: e });
  }
  _startSensorBatch(e) {
    let t = ["environmental", "evidence"].map((i) => {
      let s = e.filter((o) => i === "environmental" ? o.template_id?.startsWith("layer2.environmental.") : o.template_id === "layer2.occupancy_evidence");
      return s.length ? {
        kind: i,
        where: structuredClone(s[0].suggested_location),
        confirmed: !1,
        rows: s.map((o) => {
          let a = le(o);
          return i === "evidence" && (a.physical_evidence_admission = null, a.physical_evidence_vacancy = "required"), { suggestion: o, payload: a, kind: i === "evidence" ? o.definition.fact_type?.split(".")[2] || "" : null, confirmed: [] };
        })
      } : null;
    }).filter(Boolean);
    this._draft = {
      kind: "sensor",
      sensorBatch: t,
      payload: {},
      schema: this._formSchemas.sensor
    }, this._errors = [], this._validationUnavailable = !1, this._revealDraft();
  }
  _setSensorBatchWhere(e, t) {
    let i = structuredClone(this._draft.sensorBatch);
    i[e].where = t, this._draft = { ...this._draft, sensorBatch: i }, this._errors = [];
  }
  _setSensorBatchKind(e, t, i) {
    let s = structuredClone(this._draft.sensorBatch);
    s[e].rows[t].kind = i, this._draft = { ...this._draft, sensorBatch: s }, this._errors = [];
  }
  _setSensorBatchRow(e, t, i, s) {
    let o = structuredClone(this._draft.sensorBatch);
    o[e].rows[t].payload[i] = s, this._draft = { ...this._draft, sensorBatch: o }, this._errors = [];
  }
  async _stageSensorBatch() {
    ++this._validateSerial;
    let e = this._draft.sensorBatch, t = Pe(e, this._takenSuggestionIds("sensor")), i = [], s = 0, o = (a, r) => i.push({
      object_kind: "sensor",
      object_id: a,
      field_path: r,
      code: "required",
      params: {}
    });
    for (let a of e) {
      let r = t.slice(s, s + a.rows.length);
      s += a.rows.length, (!(a.where?.scope === "room" ? !!a.where.room_id : a.kind === "environmental" && a.where?.scope === "casa") || !a.confirmed && JSON.stringify(a.where) === JSON.stringify(a.rows[0].suggestion.suggested_location)) && o(r[0].object_id, "/where"), a.rows.forEach((_, h) => {
        if (a.kind !== "evidence") return;
        let d = r[h].object_id;
        _.kind.trim() || o(d, "/fact_type"), _.payload.physical_evidence_admission || o(
          d,
          "/physical_evidence_admission"
        );
        for (let u of _.suggestion.required_decisions || []) {
          if (u === "/where" || u === "/physical_evidence_admission" || u === "/fact_type" && !_.kind.trim()) continue;
          !(u === "/fact_type" ? _.kind !== _.suggestion.definition.fact_type?.split(".")[2] : JSON.stringify(this._decisionValue(_.payload, u)) !== JSON.stringify(this._decisionValue(_.suggestion.definition, u))) && !_.confirmed.includes(u) && o(d, u);
        }
      });
    }
    if (i.length) {
      this._errors = i;
      return;
    }
    try {
      let a = this._edits;
      for (let r of t) {
        a = w(a, r);
        let c = await this.hass.callWS({
          type: "heima/v3/change_set/validate_edit",
          edit: r,
          change_set: k(this._baseGeneration, a)
        });
        if (c.errors.length) {
          this._errors = c.errors;
          return;
        }
      }
      this._edits = a, this._preview = null, this._operationId = null, this._changeError = null, this._draft = null, this._errors = [], this._validationUnavailable = !1;
    } catch {
      this._validationUnavailable = !0;
    }
  }
  async _stageSuggestionBatch() {
    ++this._validateSerial;
    let { suggestionBatch: e, payload: t } = this._draft, i = this._missingSuggestionDecision();
    if (i) {
      this._errors = [{
        object_kind: "actuator",
        object_id: t.actuator_id,
        field_path: i,
        code: "required",
        params: {}
      }];
      return;
    }
    if (!(this._draft.question && !this._draft.questionAnswer))
      try {
        let s = wt(e, t, this._takenSuggestionIds("actuator")), o = this._edits;
        for (let a of s) {
          o = w(o, a);
          let r = await this.hass.callWS({
            type: "heima/v3/change_set/validate_edit",
            edit: a,
            change_set: k(this._baseGeneration, o)
          });
          if (r.errors.length) {
            this._errors = r.errors;
            return;
          }
        }
        this._edits = o, this._preview = null, this._operationId = null, this._changeError = null, this._draft = null, this._errors = [], this._validationUnavailable = !1;
      } catch {
        this._validationUnavailable = !0;
      }
  }
  _editSelected() {
    this._deviceFlow = null;
    let e = this._selected;
    if (!e) return;
    let t = e.object_kind === "reaction" ? this._descriptors.find((s) => s.reaction_descriptor_id === e.definition.reaction_descriptor_id) : null, i = Rt(e.object_kind, e.definition);
    i && (this._draft = {
      kind: e.object_kind,
      id: e.object_id,
      payload: i,
      descriptor: t,
      current: e.authored === !1 ? null : e,
      schema: this._formSchemas[e.object_kind]
    }, this._errors = [], this._validationUnavailable = !1, this._revealDraft());
  }
  _setId(e) {
    if (this._draft.groupCreate) {
      this._draft = { ...this._draft, groupBaseId: e.target.value };
      return;
    }
    let t = structuredClone(this._draft.payload);
    t[this._draft.kind === "reaction" ? "reaction_id" : "guard_profile_id"] = e.target.value, this._draft = {
      ...this._draft,
      id: e.target.value,
      payload: t,
      touchedPaths: [.../* @__PURE__ */ new Set([
        ...this._draft.touchedPaths || [],
        this._draft.kind === "reaction" ? "/reaction_id" : "/guard_profile_id"
      ])]
    }, this._validateDraft();
  }
  _setField(e, t) {
    if (!this._draft && this._openGroupKey !== null) {
      let i = Ve(this._overview?.automations || []).find((s) => s.key === this._openGroupKey);
      i && this._stageGroupField(i, e, t);
      return;
    }
    this._setDraftPayload(e, $(this._draft.payload, e, t));
  }
  _setDraftPayload(e, t) {
    let i = this._draft, s = i.idEdited || e === `/${i.kind}_id`, o = i.factTypeEdited || e === "/fact_type";
    i.suggestion && !i.suggestionBatch && (e === "/where" || e.startsWith("/where/")) && JSON.stringify(t.where) !== JSON.stringify(i.payload.where) && (t = q(
      i.suggestion,
      t,
      this._takenSuggestionIds(i.kind),
      s,
      o
    )), this._draft = {
      ...i,
      payload: t,
      idEdited: s,
      factTypeEdited: o,
      touchedPaths: [.../* @__PURE__ */ new Set([...i.touchedPaths || [], e])]
    }, this._validateDraft();
  }
  _unionKinds(e) {
    return e === "/interpretation" ? ["mapping_interpretation", "numeric_interpretation", "bucket_interpretation"] : e === "/strategy" ? ["formula_strategy"] : e === "/binding" ? ["state_read_binding", "attribute_read_binding"] : e === "/interpretation/default" ? ["no_default"] : e === "/stability" ? ["window", "stability"] : [];
  }
  _changeArray(e, t) {
    let i = structuredClone(this._draft), s = e.slice(1).split("/"), o = i.payload;
    for (let a of s) o = o[a];
    t === null ? o.push(structuredClone(o[0])) : (o.splice(t, 1), i.groupCreate && e === "/canonical_descriptor_configuration/bundle" && i.memberNames.splice(t, 1)), this._draft = i, this._validateDraft();
  }
  async _validateDraft() {
    let e = this._draft;
    if (this._loadDraftNeed(), e?.groupCreate) {
      this._errors = [];
      return;
    }
    let t = e && D(e.kind, e.payload, e.id);
    if (!t) {
      this._errors = [];
      return;
    }
    let i = e.current ? B(e.current, "replace", e.payload) : U(e.kind, t, e.payload), s = w(this._edits, i), o = ++this._validateSerial;
    this._validationUnavailable = !1;
    try {
      let a = await this.hass.callWS({
        type: "heima/v3/change_set/validate_edit",
        edit: i,
        change_set: k(this._baseGeneration, s)
      });
      o === this._validateSerial && (this._errors = a.errors);
    } catch {
      o === this._validateSerial && (this._validationUnavailable = !0);
    }
  }
  async _loadDraftNeed() {
    let e = this._draft, t = ++this._needSerial;
    if (e?.kind !== "reaction" || e.current || e.payload.subject?.scope !== "room" || !e.payload.subject.room_id) {
      this._draftNeed = null, this._draftNeeds = [], this._draftNeedBinding = null;
      return;
    }
    let i = e.payload, s = { reaction_id: i.reaction_id, room_id: i.subject.room_id };
    this._needMatchesDraft(this._draftNeedBinding) || (this._draftNeed = null), this._draftNeedBinding = s;
    let o = U("reaction", i.reaction_id, i);
    try {
      let a = await this.hass.callWS({
        type: "heima/v3/goals/list",
        room_id: i.subject.room_id,
        change_set: k(this._baseGeneration, w(this._edits, o))
      });
      if (t !== this._needSerial || !this._needMatchesDraft(s)) return;
      if (a.errors?.length || a.goals == null) {
        this._draftNeed = null, this._draftNeeds = [];
        return;
      }
      this._draftNeeds = a.staged_reactions?.find((r) => r.reaction_id === i.reaction_id)?.needs || [], this._draftNeed = this._draftNeeds.find((r) => r.kind === "generated_producer") || null;
    } catch {
      t === this._needSerial && this._needMatchesDraft(s) && (this._draftNeed = null, this._draftNeeds = []);
    }
  }
  _needMatchesDraft(e) {
    return e && this._draft?.kind === "reaction" && !this._draft.current && this._draft.payload.reaction_id === e.reaction_id && this._draft.payload.subject?.scope === "room" && this._draft.payload.subject.room_id === e.room_id;
  }
  async _ensureDeviceSchema(e) {
    if (this._formSchemas[e]) return !0;
    try {
      let t = await this.hass.callWS({ type: "heima/v3/forms/schema", object_kind: e });
      return this._formSchemas = { ...this._formSchemas, [e]: t }, !0;
    } catch {
      return this._validationUnavailable = !0, !1;
    }
  }
  async _startDeviceFlow(e, t, i = []) {
    if (await this._ensureDeviceSchema(t)) {
      this._deviceFlow = { path: e, kind: t, pairs: i, showAll: !1 };
      try {
        this._deviceEntities = await this.hass.callWS({ type: "config/entity_registry/list" });
      } catch {
        this._deviceEntities = [];
      }
      this.requestUpdate();
    }
  }
  _deviceTemplates() {
    if (!this._deviceFlow) return [];
    if (this._deviceFlow.kind === "sensor") return Te(
      this._needMatchesDraft(this._draftNeedBinding) ? this._draftNeed : null,
      this._suggestions,
      this._formSchemas.sensor?.templates
    ).templates;
    let { path: e } = this._deviceFlow, t = e.slice(1).split("/").reduce((i, s) => i?.[s], this._draft.payload);
    return Ne(
      t,
      this._draft.payload.subject,
      this._draft.descriptor,
      this._suggestions,
      this._formSchemas.actuator?.templates,
      this._items,
      this._edits
    ).templates;
  }
  _deviceTemplateFor(e) {
    let t = this.hass?.states?.[e.entity_id], i = e.device_class || t?.attributes?.device_class, s = this._deviceFlow;
    if (s.kind === "actuator") {
      let o = s.path.slice(1).split("/").reduce(
        (a, r) => a?.[r],
        this._draft.payload
      );
      return Et(
        o,
        this._draft.descriptor,
        this._formSchemas.actuator?.templates,
        e.entity_id,
        i
      );
    }
    return this._deviceTemplates().find(({ picker: o = {} }) => (!o.domains?.length || o.domains.includes(e.entity_id.split(".")[0])) && (!o.device_classes?.length || o.device_classes.includes(i)));
  }
  _chooseDeviceSuggestion(e) {
    let t = { ...this._deviceFlow, consumer: this._draft };
    if (this._startSuggestion(e), this._draft && this._draft !== t.consumer) {
      if (t.kind === "sensor" && t.consumer.payload.subject?.scope === "room") {
        let i = q(
          e,
          {
            ...this._draft.payload,
            where: structuredClone(t.consumer.payload.subject)
          },
          this._takenSuggestionIds("sensor")
        );
        this._draft = {
          ...this._draft,
          payload: i,
          decisionBaseline: structuredClone(i),
          requiredDecisions: this._draft.requiredDecisions.filter((s) => s !== "/where")
        };
      }
      this._deviceFlow = t, this._draft = { ...this._draft, deviceFlow: !0 };
    }
  }
  _chooseGoalNeedSuggestion(e) {
    this._deviceFlow = {
      path: null,
      kind: e.object_kind,
      pairs: [],
      showAll: !1,
      goalNeed: !0
    }, this._chooseDeviceSuggestion(e);
  }
  _renderGoalNeedCards() {
    if (!this._draft?.goalLabel) return "";
    let e = this._draftNeeds || [], t = Math.min(this._goalStep || 0, e.length), i = e[t], s = new Set((i?.suggestion_keys || []).map((r) => `${r.source}\0${r.source_id}`)), o = (this._suggestions || []).filter((r) => !r.dismissed && r.room_id === this._draft.payload.subject.room_id && s.has(`${r.key.source}\0${r.key.source_id}`)), a = i?.kind === "generated_producer" ? "/canonical_descriptor_configuration/trigger" : `/canonical_descriptor_configuration/bundle/${t}`;
    return l`<section class="goal-steps"><nav aria-label=${this._t("goal_steps")}>
      ${e.map((r, c) => l`<button aria-current=${c === t ? "step" : "false"}
        @click=${() => {
      this._goalStep = c;
    }}>${this._t("goal_step_need", { count: c + 1 })}
        ${r.met ? this._t("goal_step_done") : ""}</button>`)}
      <button aria-current=${t === e.length ? "step" : "false"}
        @click=${() => {
      this._goalStep = e.length;
    }}>${this._t("goal_step_review")}</button></nav>
      ${i ? l`<div class="suggestions"><h3>${this._t("goal_step_need", { count: t + 1 })}</h3>
      ${i.met ? l`<p>${this._t("goal_step_done")}</p>` : o.map((r, c) => l`<div class="suggestion"><strong>${this._suggestionTitle(r)}</strong>
        <p>${this._suggestionSummary(r)}</p><button
        class=${c === 0 ? "primary" : ""}
        ?disabled=${this._isSuggestionStaged(r)}
        @click=${() => this._chooseGoalNeedSuggestion(r)}>${this._t(this._isSuggestionStaged(r) ? "suggestion_staged" : "accept_suggestion")}</button>
      </div>`)}
      ${i.met ? l`<button class="primary" @click=${() => {
      this._goalStep = t + 1;
    }}>
        ${this._t("goal_step_next")}</button>` : o.length ? "" : l`<button class="primary"
        @click=${() => {
      let r = this._draft.payload.canonical_descriptor_configuration?.bundle?.[t];
      this._startDeviceFlow(
        a,
        i.kind === "generated_producer" ? "sensor" : "actuator",
        this._draft.descriptor?.member_channel_pairs?.[r?.action_intent] || []
      );
    }}>
        ${this._t("create_from_ha_entity")}</button>`}
      ${this._deviceFlow?.path === a ? this._renderDeviceOffers() : ""}</div>` : ""}</section>`;
  }
  _chooseDeviceTemplate(e, t = null) {
    let i = { ...this._deviceFlow, consumer: this._draft };
    this._startDraft(i.kind), this._deviceFlow = i, this._draft = { ...this._draft, deviceFlow: !0 }, this._chooseTemplate(e), t && this._prefillTemplateEntity(t);
  }
  _finishDeviceFlow(e) {
    let t = this._deviceFlow, i = t.consumer.payload;
    if (t.kind === "actuator")
      if (t.goalNeed) i = Dt(
        i,
        t.consumer.descriptor,
        e
      );
      else {
        let s = Y(e, t.pairs);
        s && (i = $(i, `${t.path}/actuator_id`, s.actuator_id), i = $(
          i,
          `${t.path}/controlled_channel`,
          s.controlled_channel
        ));
      }
    this._deviceFlow = null, this._draft = { ...t.consumer, payload: i }, this._addedToConsumer = this._t(
      "added_to_consumer",
      { object: e.display_name || e.entity_id || e.sensor_id || e.actuator_id }
    ), this._errors = [], this._validateDraft();
  }
  _cancelDeviceFlow() {
    this._draft = this._deviceFlow.consumer, this._deviceFlow = null, this._addedToConsumer = null, this._errors = [], this._validateDraft();
  }
  _cancelDraft() {
    if (this._validateSerial += 1, this._draftNeed = null, this._draftNeeds = [], this._draftNeedBinding = null, ++this._needSerial, this._producerFlow) {
      this._cancelProducerFlow();
      return;
    }
    if (this._draft?.deviceFlow === !0 && this._deviceFlow) {
      this._cancelDeviceFlow();
      return;
    }
    this._deviceFlow = null, this._draft = null, this._errors = [], this._validationUnavailable = !1;
  }
  async _stageDraft() {
    if (++this._validateSerial, this._draft = { ...this._draft, saveAttempted: !0 }, this._draft.sensorBatch) return this._stageSensorBatch();
    if (this._draft.suggestionBatch) return this._stageSuggestionBatch();
    if (this._draft.groupCreate) return this._stageGroupCreate();
    let e = this._missingSuggestionDecision();
    if (e) {
      this._errors = [{
        object_kind: this._draft.kind,
        object_id: D(this._draft.kind, this._draft.payload),
        field_path: e,
        code: "required",
        params: {}
      }];
      return;
    }
    if (this._draft.question && !this._draft.questionAnswer) {
      this._errors = [{ object_kind: this._draft.kind, object_id: D(
        this._draft.kind,
        this._draft.payload
      ), field_path: "/channels", code: "required", params: {} }];
      return;
    }
    let { kind: t, id: i, payload: s } = this._draft, o = D(t, s, i);
    if (!o) {
      this._errors = [{ object_kind: t, object_id: o, field_path: null, code: "required", params: {} }];
      return;
    }
    let a = this._draft.current ? B(this._draft.current, "replace", s) : U(t, o, s), r = w(this._edits, a);
    try {
      let c = await this.hass.callWS({
        type: "heima/v3/change_set/validate_edit",
        edit: a,
        change_set: k(this._baseGeneration, r)
      });
      if (this._errors = c.errors, c.errors.length) return;
      if (this._edits = r, this._preview = null, this._operationId = null, this._changeError = null, this._validationUnavailable = !1, t === "reaction" && (this._deviceFlow = null), this._deviceFlow && this._draft.deviceFlow === !0) {
        this._finishDeviceFlow(s);
        return;
      }
      if (this._producerFlow?.step === "sensor") {
        this._startFusionProducer({
          fact_type: s.fact_type,
          where: s.where,
          unit: s.unit
        });
        return;
      }
      if (this._producerFlow?.step === "fusion") {
        this._finishProducerFlow(s);
        return;
      }
      let [_, ...h] = this._draft.suggestionQueue || [];
      this._draft = null, _ && (this._startSuggestion(_), this._draft = { ...this._draft, suggestionQueue: h }), this.requestUpdate();
    } catch {
      this._validationUnavailable = !0;
    }
  }
  _startProducerFlow(e, t) {
    this._deviceFlow = null, this._producerFlow = {
      consumer: this._draft,
      path: e,
      requirement: t,
      step: "input",
      showAll: !1
    }, this._draft = null, this._errors = [], this.hass.callWS({ type: "config/entity_registry/list" }).then((i) => {
      this._producerFlow?.step === "input" && (this._producerEntities = i);
    }).catch(() => {
      this._producerEntities = [];
    });
  }
  _producerTemplates() {
    let t = (this._producerFlow?.requirement.fusion?.input_slots || []).map((i) => `layer2.environmental.${i}`);
    return (this._formSchemas.sensor?.templates || []).filter((i) => t.includes(i.template_id));
  }
  _producerInputs() {
    let e = this._producerTemplates().flatMap((s) => s.picker?.device_classes || []), t = (this._items.sensor || []).map((s) => ({
      id: s.object_id,
      definition: s.definition
    })), i = this._edits.filter((s) => s.operation === "add" && s.object_kind === "sensor").map((s) => ({ id: s.object_id, definition: s.payload }));
    return [...t, ...i].filter((s) => e.includes(s.definition?.expected_device_class));
  }
  _producerTemplateFor(e) {
    let t = this.hass?.states?.[e.entity_id], i = e.device_class || t?.attributes?.device_class;
    return this._producerTemplates().find(({ picker: s = {} }) => (!s.domains?.length || s.domains.includes(e.entity_id.split(".")[0])) && (!s.device_classes?.length || s.device_classes.includes(i)));
  }
  _producerEntityChoices() {
    return this._producerEntities.filter((e) => this._producerTemplateFor(e) && (this._producerFlow.showAll || !e.disabled_by && !e.hidden_by && !e.entity_category));
  }
  _groupMembers(e) {
    let t = this.hass?.states?.[e]?.attributes || {};
    for (let i of ["entity_id", "group_entities"]) {
      let s = t[i], o = s instanceof Set ? [...s] : s;
      if (Array.isArray(o) && o.length && o.every((a) => typeof a == "string" && a.includes(".")))
        return o;
    }
    return null;
  }
  _actuatorGroupOverlaps() {
    let e = this._draft?.payload?.entity_id;
    if (!e) return [];
    let t = this._groupMembers(e), i = (this._items.actuator || []).map((o) => ({
      id: o.object_id,
      definition: o.definition
    })), s = this._edits.filter((o) => o.object_kind === "actuator" && o.operation === "add").map((o) => ({ id: o.object_id, definition: o.payload }));
    return [...i, ...s].filter((o) => o.id !== this._draft.id && o.definition?.entity_id && (t?.includes(o.definition.entity_id) || this._groupMembers(o.definition.entity_id)?.includes(e))).map((o) => o.definition.display_name || o.id);
  }
  _createProducerSensor(e) {
    let t = this._producerEntities.find((s) => s.entity_id === e) || { entity_id: e }, i = this._producerTemplateFor(t);
    if (i)
      return this._producerFlow = { ...this._producerFlow, step: "sensor" }, this._startDraft("sensor"), this._chooseTemplate(i.template_id), this._prefillTemplateEntity(e);
  }
  _startFusionProducer(e) {
    this._deviceFlow = null;
    let t = this._producerFlow, i = t.requirement, s = this._formSchemas.fusion_rule, o = te(s), a = t.consumer.payload.subject;
    o.strategy = {
      kind: "formula_strategy",
      formula_id: i.fusion.strategy_id,
      configuration: {
        ...i.fusion.parameters,
        source_unit: e.unit,
        entry_threshold: null,
        exit_threshold: null
      }
    }, o.inputs = [{
      fact_type: e.fact_type,
      where: structuredClone(e.where),
      previous_cycle: !1
    }], o.where = i.location_kinds.includes(a?.scope) ? structuredClone(a) : o.where, o.produces = i.fact_type || "", o.fusion_id = "", this._producerFlow = { ...t, step: "fusion", input: e }, this._draft = {
      kind: "fusion_rule",
      id: "",
      payload: o,
      schema: s,
      requiredDecisions: [
        "/fusion_id",
        ...i.fact_type ? [] : ["/produces"],
        "/strategy/configuration/entry_threshold",
        "/strategy/configuration/exit_threshold",
        ...i.location_kinds.includes(a?.scope) ? [] : ["/where"]
      ],
      decisionBaseline: structuredClone(o)
    }, this._errors = [], this._revealDraft();
  }
  _finishProducerFlow(e) {
    let { consumer: t, path: i } = this._producerFlow, s = $(t.payload, i, e.produces);
    s = $(s, i.replace(/\/fact_type$/, "/where"), e.where), this._producerFlow = null, this._draft = { ...t, payload: s }, this._addedToConsumer = this._t(
      "added_to_consumer",
      { object: e.display_name || e.produces }
    ), this._errors = [], this._validateDraft();
  }
  _cancelProducerFlow() {
    this._producerFlow && (this._draft = this._producerFlow.consumer, this._producerFlow = null, this._addedToConsumer = null, this._errors = [], this._validateDraft());
  }
  async _stageGroupCreate() {
    let { payload: e, groupBaseId: t, memberNames: i } = this._draft;
    if (!t || !e.group_label) {
      this._errors = [{
        object_kind: "reaction",
        object_id: "",
        field_path: t ? "/group_label" : "/reaction_id",
        code: "required",
        params: {}
      }];
      return;
    }
    let s = (r) => N(
      { reference: "actuator" },
      r,
      "",
      this._items,
      this._edits,
      () => r,
      this.hass?.locale?.language || "en"
    ), o = Zt(
      e,
      t,
      this._takenSuggestionIds("reaction"),
      s,
      i
    ), a = this._edits;
    this._validationUnavailable = !1;
    try {
      for (let r of o) {
        a = w(a, r);
        let c = await this.hass.callWS({
          type: "heima/v3/change_set/validate_edit",
          edit: r,
          change_set: k(this._baseGeneration, a)
        });
        if (c.errors.length) {
          this._errors = c.errors;
          return;
        }
      }
      this._edits = a, this._preview = null, this._operationId = null, this._changeError = null, this._draft = null, this._errors = [], this.requestUpdate();
    } catch {
      this._validationUnavailable = !0;
    }
  }
  async _stageReactionRename() {
    if (this._address.type !== "reaction" || !this._selected) return;
    let e = ue(this._selected, this._renameName);
    e.payload.group_label = this._renameGroup || null;
    let t = w(this._edits, e);
    this._validationUnavailable = !1;
    try {
      let i = await this.hass.callWS({
        type: "heima/v3/change_set/validate_edit",
        edit: e,
        change_set: k(this._baseGeneration, t)
      });
      if (this._errors = i.errors, i.errors.length) return;
      this._edits = t, this._preview = null, this._operationId = null, this._changeError = null, this.requestUpdate();
    } catch {
      this._validationUnavailable = !0;
    }
  }
  async _stageGroupRename(e) {
    let t = e.members.map((o) => (this._items.reaction || []).find((a) => a.object_id === o.reaction_id));
    if (t.some((o) => !o)) return;
    let i = Jt(t, this._groupLabels[e.key] ?? e.label), s = this._edits;
    try {
      for (let o of i) {
        s = w(s, o);
        let a = await this.hass.callWS({
          type: "heima/v3/change_set/validate_edit",
          edit: o,
          change_set: k(this._baseGeneration, s)
        });
        if (a.errors.length) {
          this._errors = a.errors;
          return;
        }
      }
      this._edits = s, this._preview = null, this._operationId = null, this._changeError = null, this._errors = [], this.requestUpdate();
    } catch {
      this._validationUnavailable = !0;
    }
  }
  async _stageGroupField(e, t, i) {
    let s = e.members.map((r) => (this._items.reaction || []).find((c) => c.object_id === r.reaction_id));
    if (s.some((r) => !r) || !Qe(s, this._edits)?.some((r) => r.path === t && r.editableMemberIds.length)) return;
    let o = Yt(s, this._edits, t, i), a = this._edits;
    this._validationUnavailable = !1;
    try {
      for (let r of o) {
        a = w(a, r);
        let c = await this.hass.callWS({
          type: "heima/v3/change_set/validate_edit",
          edit: r,
          change_set: k(this._baseGeneration, a)
        });
        if (c.errors.length) {
          this._errors = c.errors;
          return;
        }
      }
      this._edits = a, this._preview = null, this._operationId = null, this._changeError = null, this._errors = [], this.requestUpdate();
    } catch {
      this._validationUnavailable = !0;
    }
  }
  async _stageRemove(e = this._selected) {
    if (!e) return;
    let t = B(e, "remove"), i = w(this._edits, t);
    this._validationUnavailable = !1;
    try {
      let s = await this.hass.callWS({
        type: "heima/v3/change_set/validate_edit",
        edit: t,
        change_set: k(this._baseGeneration, i)
      });
      if (this._errors = s.errors, s.errors.length) return;
      this._edits = i, this._preview = null, this._operationId = null, this._changeError = null, this.requestUpdate();
    } catch {
      this._validationUnavailable = !0;
    }
  }
  _discardEdit(e) {
    this._edits = Tt(this._edits, e), this._conflicts = this._conflicts.filter((t) => t.edit !== e), this._conflicts.length || (this._changeError = null), this._preview = null, this._operationId = null, this.requestUpdate();
  }
  async _editStagedAdd(e) {
    this._deviceFlow = null;
    let t = null;
    if (e.object_kind !== "reaction" && (t = this._formSchemas[e.object_kind], !t)) {
      try {
        t = await this.hass.callWS({
          type: "heima/v3/forms/schema",
          object_kind: e.object_kind
        });
      } catch {
        this._validationUnavailable = !0;
        return;
      }
      this._formSchemas = { ...this._formSchemas, [e.object_kind]: t };
    }
    let i = this._descriptors.find((s) => s.reaction_descriptor_id === e.payload?.reaction_descriptor_id) || null;
    this._draft = {
      kind: e.object_kind,
      id: e.object_id,
      payload: structuredClone(e.payload),
      descriptor: i,
      schema: t
    }, this._discardEdit(e), this._revealDraft(), this._loadDraftNeed();
  }
  async _previewChanges() {
    if (!(!this._edits.length || this._busyChange)) {
      this._busyChange = !0, this._changeError = null, this._preview = null;
      try {
        let e = await this.hass.callWS({
          type: "heima/v3/change_set/preview",
          change_set: k(this._baseGeneration, this._edits)
        }), t = await this.hass.callWS({ type: "heima/v3/objects/list", object_kind: "reaction" });
        if (t.composed_generation_id !== this._baseGeneration)
          throw Object.assign(new Error("Reaction list changed since the preview"), { code: "conflict" });
        this._reactionItems = t.objects, this._preview = e;
      } catch (e) {
        this._changeError = e.code === "conflict" ? "base_changed" : "preview_failed", e.code === "conflict" && await this._rebaseChanges();
      } finally {
        this._busyChange = !1;
      }
    }
  }
  async _adoptReactions(e) {
    if (!(this._busyChange || !e.length)) {
      this._busyChange = !0, this._changeError = null;
      try {
        let t = await Promise.all(e.map((i) => this.hass.callWS({ type: "heima/v3/objects/get", object_kind: "reaction", object_id: i })));
        if (t.some((i) => i.composed_generation_id !== this._baseGeneration || !i.object))
          throw new Error("Reaction changed since the preview");
        for (let i of t)
          this._edits = w(
            this._edits,
            B(i.object, "replace", i.object.definition)
          );
        this._preview = null, this._operationId = null, this._busyChange = !1, await this._previewChanges();
      } catch {
        this._changeError = "adopt_failed";
      } finally {
        this._busyChange = !1, this.requestUpdate();
      }
    }
  }
  async _rebaseChanges() {
    try {
      let e = [...new Set(this._edits.map((r) => r.object_kind))], t = await Promise.all(e.map((r) => this.hass.callWS({ type: "heima/v3/objects/list", object_kind: r }))), i = Be(t), s = Object.fromEntries(e.map((r, c) => [r, t[c].objects])), { edits: o, conflicts: a } = Nt(this._edits, s);
      this._edits = o, this._conflicts = a, this._baseGeneration = i, this._preview = null, this._operationId = null, a.length ? this._changeError = "resolve_conflicts" : (this._changeError = null, this._busyChange = !1, await this._previewChanges()), this.requestUpdate();
    } catch {
      this._changeError = "rebase_failed";
    }
  }
  async _applyChanges() {
    if (!(!Me(this._preview) || this._conflicts.length || this._busyChange)) {
      this._busyChange = !0, this._changeError = null, this._operationId = qt(this._operationId);
      try {
        await this.hass.callWS({
          type: "heima/v3/change_set/apply",
          change_set: k(this._baseGeneration, this._edits),
          impact_fingerprint: Ot(this._preview),
          operation_id: this._operationId
        }), this._edits = [], this._showChanges = !1, this._preview = null, this._conflicts = [], this._operationId = null, this._showToast(), await this._loadSession(), await this._loadObjects(), await this._loadSetupProgress(), await this._loadPanelReads();
      } catch (e) {
        this._changeError = e.code === "conflict" ? "base_changed" : "apply_failed", e.code === "conflict" && await this._rebaseChanges();
      } finally {
        this._busyChange = !1, this.requestUpdate();
      }
    }
  }
  _renderChanges() {
    if (!this._edits.length) return "";
    let e = this._preview;
    return l`<section class="change-set" aria-label=${this._t("change_set")}>
      <button class="change-summary" aria-expanded=${String(this._showChanges)}
        @click=${() => {
      this._showChanges = !this._showChanges;
    }}>
        ${this._t("review_changes", { count: this._edits.length })}</button>
      ${this._showChanges ? l`
      <ul class="rows">${this._edits.map((t) => l`<li class="row">
        <span class="nm">${this._t(`operation.${t.operation}`)} ${this._t(`kind.${t.object_kind}`)}
          <code>${t.object_id}</code></span>
        ${t.operation === "add" ? l`<button @click=${() => this._editStagedAdd(t)}>
          ${this._t("edit_again")}</button>` : ""}
        <button @click=${() => this._discardEdit(t)}>${this._t("discard_edit")}</button>
      </li>`)}</ul>
      <button ?disabled=${this._busyChange || !!this._conflicts.length}
        @click=${() => this._previewChanges()}>${this._t("preview_changes")}</button>
      ${this._changeError ? l`<p role="alert">${this._t(this._changeError)}</p>` : ""}
      ${this._conflicts.map(({ edit: t, current: i }) => l`<p role="alert">
        ${this._t("edit_conflict", { kind: this._t(`kind.${t.object_kind}`), id: t.object_id })}
        ${i ? this._t("current_definition", { value: JSON.stringify(i.definition) }) : this._t("object_removed")}
        ${t.operation === "add" ? l`<button @click=${() => this._editStagedAdd(t)}>
          ${this._t("edit_again")}</button>` : ""}
        <button @click=${() => this._discardEdit(t)}>${this._t("discard_edit")}</button></p>`)}
      ${e ? l`<div class="preview">
        <section><h3>${this._t("what_changes")}</h3>
          ${(e.changes || []).map((t) => l`<article><strong>${this._t(`kind.${t.object_kind}`)} ${t.object_id}</strong>
            <span>${this._t(`operation.${t.operation}`)}</span>
            ${t.operation === "replace" && !t.fields.length ? l`<p>${this._t("preview_no_field_change")}</p>` : l`<ul>${t.fields.map((i) => l`<li>${i.field_path}:
                ${JSON.stringify(i.old)} → ${JSON.stringify(i.new)}</li>`)}</ul>`}
            ${t.object_kind === "reaction" && t.operation === "replace" ? l`<p>${this._t("reaction_adopted_trial", { id: t.object_id })}</p>` : ""}
          </article>`)}</section>
        <section><h3>${this._t("house_effects")}</h3>
          ${e.impact?.entries.length ? l`${(() => {
      let t = Ut(e.impact.entries, this._reactionItems);
      return l`${e.impact.entries.map((i) => {
        let s = t.includes(i.consumer_id);
        return l`<p>
              ${this._t(s ? `impact.${i.classification}_reaction` : `impact.${i.classification}`, { id: i.consumer_id })}
              ${s ? l`<button ?disabled=${this._busyChange}
                @click=${() => this._adoptReactions([i.consumer_id])}>${this._t("adopt_change")}</button>` : ""}
            <button @click=${() => this._navigate(i.layer === "layer5" ? "automations" : "devices")}>
              ${this._t("open_related")}</button></p>`;
      })}${t.length > 0 ? l`<button ?disabled=${this._busyChange}
              @click=${() => this._adoptReactions(t)}>${this._t("adopt_all")}</button>` : ""}`;
    })()}` : l`<p class="hint">${this._t("no_effects")}</p>`}</section>
        <section><h3>${this._t("blocking_errors")}</h3>
          ${e.errors.length ? e.errors.map((t) => l`<p role="alert">
            ${t.params?.reference_kind === "household_consent_authority" ? l`${this._t("remove_consent_authority_first", { id: t.object_id })}
                <button @click=${() => this._navigate("people")}>${this._t("open_related")}</button>` : l`${this._errorObject(t)} ${this._errorText(t)}`}
            ${t.field_path || ""}</p>`) : l`<p class="ok-item">${this._t("no_errors")}</p>`}</section>
        <button class="primary" ?disabled=${this._busyChange || !Me(e)}
          @click=${() => this._applyChanges()}>${this._t("apply_changes")}</button>
      </div>` : ""}` : ""}
    </section>`;
  }
  // The object whose form shows the errors; others keep their own reference (Layer 8 §6.3).
  _errorOwner() {
    if (this._draft) {
      let { kind: e, id: t, payload: i } = this._draft;
      return { kind: e, id: D(e, i, t) };
    }
    return { kind: this._address.type, id: this._selected?.object_id };
  }
  _errorObject(e) {
    return this._t("error_object", { kind: this._t(`kind.${e.object_kind}`), id: e.object_id });
  }
  _errorText(e) {
    let t = { ...e.params };
    return t.reference_kind && (t.reference_kind = this._t(`reference_kind.${t.reference_kind}`)), this._t(`staging_error.${e.code}`, t);
  }
  _visibleFieldErrors(e) {
    return this._draft ? !this._draft.saveAttempted && !(this._draft.touchedPaths || []).some((t) => t === e || e.startsWith(`${t}/`) || t.startsWith(`${e}/`)) ? [] : He(this._errors, e, this._errorOwner()).map((t) => {
      if (t.code !== "invalid_type") return t;
      let i = e.slice(1).split("/").reduce((s, o) => s?.[o], this._draft.payload);
      return i === null || i === "" || i === void 0 ? { ...t, code: "required" } : t;
    }) : He(this._errors, e, this._errorOwner());
  }
  _renderErrors(e) {
    return this._visibleFieldErrors(e).map((t) => this._renderError(t));
  }
  _producerRequirementCard(e, t, i) {
    if (!this._visibleFieldErrors(e).some((_) => _.code === "unknown_reference")) return "";
    let { kind: s, id: o } = this._errorOwner(), a = N(
      { reference: s },
      o,
      "",
      this._items,
      this._edits,
      (_) => this._t(_),
      this.hass?.locale?.language || "en"
    ), r = t.fact_type || (t.slot ? `slot.${t.slot}` : i), c = { source: "producer_requirement", source_id: `${s}:${o}:${e}` };
    return l`<div class="suggestion producer-requirement" data-source=${c.source}
      data-source-id=${c.source_id}>
      <p>${r} · ${a}</p>
      <button @click=${() => this._startProducerFlow(e, t)}>${this._t("accept_suggestion")}</button>
    </div>`;
  }
  _schemaPath(e, t) {
    return `${e}${t}` || e || "";
  }
  _schemaFieldName(e, t) {
    return this._schemaPath(t, e.field_path).split("/").filter(Boolean).at(-1) || this._draft.kind;
  }
  _setSchemaField(e, t, i) {
    let s = this._draft.payload, o;
    if (i.choice_values) {
      let a = i.choices.indexOf(t), r = i.choice_values[a];
      if (o = s, i.field_path === "") {
        let c = s;
        for (let _ of e.slice(1).split("/"))
          c = c?.[_.replaceAll("~1", "/").replaceAll("~0", "~")];
        c === null && (o = $(o, e, {}));
      }
      for (let [c, _] of Object.entries(r || {}))
        o = $(o, `${e}${c}`, _);
    } else i.widget === "number" ? o = $(s, e, t === "" ? null : Number(t)) : i.widget === "boolean" ? o = $(s, e, t === "" ? null : t === "true") : o = $(s, e, t);
    this._setDraftPayload(e, o);
  }
  _renderSchemaFields(e, t, i = "", s = !1, o = "", a = !1, r = "") {
    let c = (p) => {
      let f = this._schemaPath(i, p.field_path), v = p.field_path.split("/").at(-1), S = this._draft?.suggestion && this._draft?.decisionBaseline && f.slice(1).split("/").reduce(
        (g, z) => g?.[z],
        this._draft.decisionBaseline
      ) != null;
      return !(v === "display_name" || this._draft?.deviceFlow && f === "/hold_duration" || p.widget === "variant" && t?.[v]?.scope === "room" || t?.scope === "room" && ["room_id", "scope"].includes(v)) && !ce(this._draft?.requiredDecisions || [], f) && (!!p.advanced || !!S);
    }, h = e.filter((p) => c(p) === s).map((p) => this._renderSchemaField(
      p,
      t,
      i,
      !1,
      o,
      a,
      r
    )), d = s ? [] : e.filter(c);
    if (!d.length) return h;
    let u = d.some((p) => {
      let f = this._schemaPath(i, p.field_path);
      return this._errors.some((v) => (v.field_path === f || v.field_path?.startsWith(`${f}/`)) && (this._draft?.saveAttempted || (this._draft?.touchedPaths || []).some((S) => S === f || S.startsWith(`${f}/`))));
    });
    return [...h, l`<details ?open=${u}><summary>${this._t("advanced")}</summary>
      ${d.map((p) => this._renderSchemaField(
      p,
      t,
      i,
      !0,
      o,
      a,
      r
    ))}</details>`];
  }
  _renderSchemaField(e, t, i, s = !1, o = "", a = !1, r = "") {
    let c = this._schemaPath(i, e.field_path), _ = e.field_path === "" ? o : this._schemaFieldName(e, i), h = e.required_decision || ce(this._draft?.requiredDecisions || [], c), d = e.field_path === "" ? t : t?.[_], u = `${this._t(`field.${_}`)}${h ? ` \xB7 ${this._t("required_field")}` : ""}`, p = T(
      c,
      this._draft?.current?.object_kind,
      this._draft?.current?.editable_fields
    );
    if (e.widget === "object") return l`<fieldset><legend>${u}</legend>
      ${this._renderErrors(c)}${this._renderSchemaFields(
      e.item_fields || [],
      d || {},
      c,
      !1,
      _,
      !1,
      r
    )}</fieldset>`;
    if (e.widget === "list") {
      let f = Array.isArray(d) ? d : [], v = e.length !== null && e.length !== void 0;
      return l`<fieldset><legend>${u}</legend>${this._renderErrors(c)}
        ${f.map((S, m) => {
        let g = `${c}/${m}`;
        return l`<div class="array-item">${this._renderErrors(g)}
            ${this._renderSchemaFields(e.item_fields || [], S, g, !1, _, !1, r)}
            ${!p && !v ? l`<button @click=${() => this._removeSchemaItem(c, m)}>${this._t("remove_item")}</button>` : ""}
          </div>`;
      })}
        ${!p && !v ? l`<button @click=${() => this._addSchemaItem(c, e.item_fields || [])}>${this._t("add_item")}</button>` : ""}
      </fieldset>`;
    }
    if (e.widget === "map") return l`<fieldset><legend>${u}</legend>${this._renderErrors(c)}
      ${Object.entries(d || {}).map(([f, v]) => {
      let S = `${c}/${f.replaceAll("~", "~0").replaceAll("/", "~1")}`;
      return l`<div class="array-item"><input aria-label=${this._t("map_key")}
          .value=${f} ?readonly=${p} @change=${(m) => this._renameMapKey(c, f, m.target.value)}>
          ${this._renderSchemaFields(e.item_fields || [], v, S, !1, _, !0, r)}
          ${p ? "" : l`<button @click=${() => this._removeMapItem(c, f)}>${this._t("remove_item")}</button>`}</div>`;
    })}
      ${p ? "" : l`<button @click=${() => this._addMapItem(c, e.item_fields || [])}>${this._t("add_item")}</button>`}
    </fieldset>`;
    if (e.widget === "variant") {
      let f = qe(e, d);
      if (d?.scope === "room" && d.room_id && f?.widget === "object") {
        let m = c === "/where" && this._draft?.kind === "sensor" && [this._draft.suggestion?.template_id, this._draft.templateChoice].some((g) => g?.startsWith("layer2.environmental."));
        return l`<details><summary>${this._t(
          "room_summary",
          { room: this._roomName(d.room_id) }
        )} · ${this._t("change_room")}</summary>
          <select aria-label=${u} .value=${f.variant}
            @change=${(g) => this._replaceSchemaValue(
          c,
          e.variants.find((z) => z.variant === g.target.value)?.default ?? null
        )}>
            ${(e.variants || []).map((g) => l`<option value=${g.variant}
              ?selected=${f.variant === g.variant}>${this._t(m && g.variant === "casa" ? "scope.casa.outdoor" : `variant.${_}.${g.variant}`) || this._t(`variant.${g.variant}`)}</option>`)}</select>
          ${m ? l`<p class="hint">${this._t("scope.casa.outdoor.help")}</p>` : ""}
          ${this._renderSchemaFields((f.item_fields || []).filter((g) => !["/zone_id", "/room_ids"].includes(g.field_path)), d, c, !1, _)}
          ${this._renderErrors(c)}</details>`;
      }
      let v = c === "/where" && this._draft?.kind === "sensor" && [this._draft.suggestion?.template_id, this._draft.templateChoice].some((m) => m?.startsWith("layer2.environmental.")), S = (m) => v && m === "casa" ? "scope.casa.outdoor" : `variant.${_}.${m}`;
      return l`<fieldset>${a ? "" : l`<legend>${u}</legend>`}
        <select aria-label=${u} .value=${f?.variant || ""} ?disabled=${p}
          @change=${(m) => this._replaceSchemaValue(
        c,
        e.variants.find((g) => g.variant === m.target.value)?.default ?? null
      )}>
          <option value="">${this._t("choose_variant")}</option>${(e.variants || []).map((m) => l`
            <option value=${m.variant} ?selected=${f?.variant === m.variant}>
              ${this._t(S(m.variant)) || this._t(`variant.${m.variant}`)}</option>`)}</select>
        ${v ? l`<p class="hint">${this._t("scope.casa.outdoor.help")}</p>` : ""}
        ${f?.widget === "list" ? this._renderSchemaField({
        ...e,
        widget: "list",
        item_fields: f.item_fields,
        default: f.default
      }, t, i) : ""}
        ${f?.widget === "object" && f.item_fields ? this._renderSchemaFields(
        f.item_fields.filter((m) => !Object.keys(f.match || {}).some((g) => (g.startsWith("/") ? g.slice(1).split("/")[0].replaceAll("~1", "/").replaceAll("~0", "~") : g) === m.field_path.slice(1))),
        d,
        c,
        !1,
        _,
        !1,
        this._t(S(f.variant))
      ) : ""}
        ${f && f.variant !== "null" && !f.item_fields && f.widget !== "object" ? this._renderSchemaScalar(f, d, c, _, h, p, u, !0) : ""}
        ${this._renderErrors(c)}</fieldset>`;
    }
    return this._renderSchemaScalar(
      e,
      d,
      c,
      _,
      h,
      p,
      u,
      a,
      r
    );
  }
  _replaceSchemaValue(e, t) {
    let i = structuredClone(this._draft.payload), s = e.slice(1).split("/").map((a) => a.replaceAll("~1", "/").replaceAll("~0", "~")), o = i;
    for (let a of s.slice(0, -1)) o = o[a];
    o[s.at(-1)] = structuredClone(t), this._setDraftPayload(e, i);
  }
  _renderSchemaScalar(e, t, i, s, o, a, r = this._t(`field.${s}`), c = !1, _ = "") {
    if (this._draft?.templateChoice && (this._draft.kind === "sensor" && i === "/binding/entity_id" || this._draft.kind === "actuator" && i === "/entity_id")) return "";
    if (e.widget === "choice") {
      let h = e.reference ? At(e, t, this._items, this._edits) : { choices: e.choices || [], values: e.choice_values, selected: t ?? "" }, d = this.hass?.locale?.language || "en";
      return l`<label>${c ? "" : r}<select aria-label=${c ? r : void 0} .value=${h.selected}
        ?required=${o} ?disabled=${a} @change=${(u) => this._setSchemaField(
        i,
        u.target.value,
        { ...e, choices: h.choices, choice_values: h.values }
      )}>
        <option value=""></option>${h.choices.map((u) => l`<option value=${u}
          ?selected=${u === h.selected}>
          ${e.reference ? N(
        e,
        u,
        s,
        this._items || {},
        this._edits || [],
        (p) => this._t(p),
        d
      ) : this._t(`choice.${s}.${u}`) || u}</option>`)}</select>
        ${this._renderErrors(i)}</label>${e.requirement?.fusion && !a ? l`
          <button @click=${() => this._startProducerFlow(i, e.requirement)}
            >${this._t("create_from_ha_entity")}</button>` : ""}
        ${e.requirement && !a ? this._producerRequirementCard(
        i,
        e.requirement,
        _
      ) : ""}`;
    }
    if (e.widget === "ha_picker") {
      let h = e.picker?.registry, d = e.picker || {}, u = (p) => this._setHAPickerField(
        i,
        p.detail?.value ?? p.target.value ?? null,
        h
      );
      return h === "entity" ? l`<label>${c ? "" : r}<ha-entity-picker
        aria-label=${r}
        .hass=${this.hass} .value=${t ?? ""}
        .includeDomains=${d.domains?.length ? d.domains : void 0}
        .includeDeviceClasses=${d.device_classes?.length ? d.device_classes : void 0}
        ?disabled=${a}
        ?required=${o} @value-changed=${u} @change=${u}></ha-entity-picker>
        ${this._renderErrors(i)}</label>` : h === "area" ? l`<label>${c ? "" : r}<ha-area-picker
        aria-label=${r} .hass=${this.hass}
        .value=${t ?? ""} ?disabled=${a} ?required=${o}
        @value-changed=${u} @change=${u}></ha-area-picker>${this._renderErrors(i)}</label>` : h === "device" ? l`<label>${c ? "" : r}<ha-device-picker
        aria-label=${r} .hass=${this.hass}
        .value=${t ?? ""} ?disabled=${a} ?required=${o}
        @value-changed=${u} @change=${u}></ha-device-picker>${this._renderErrors(i)}</label>` : l`<label>${c ? "" : r}<ha-generic-picker
        aria-label=${r} .label=${r} .value=${t ?? ""}
        .getItems=${this._personPickerItems} .valueRenderer=${(p) => this._haPersons.find((f) => f.id === p)?.name || p}
        ?disabled=${a} ?required=${o} @value-changed=${u}>
        </ha-generic-picker>${this._renderErrors(i)}</label>`;
    }
    return e.widget === "boolean" ? l`<label>${c ? "" : r}<select
      aria-label=${c ? r : void 0} .value=${t === null ? "" : String(t)}
      ?required=${o} ?disabled=${a} @change=${(h) => this._setSchemaField(i, h.target.value, e)}>
      <option value=""></option><option value="true">${this._t("yes")}</option><option value="false">${this._t("no")}</option>
      </select>${this._renderErrors(i)}</label>` : e.widget === "duration" ? l`<label>${c ? "" : r}<input type="number"
      aria-label=${c ? r : void 0}
      .value=${t?.seconds ?? ""} ?readonly=${a} @input=${(h) => this._setField(
      `${i}/seconds`,
      h.target.value === "" ? null : Number(h.target.value)
    )}>${this._renderErrors(i)}</label>` : l`<label>${c ? "" : r}<input type=${e.widget === "number" ? "number" : "text"}
      aria-label=${c ? r : void 0}
      .value=${t ?? ""} ?required=${o} ?readonly=${a}
      @input=${(h) => this._setSchemaField(i, h.target.value, e)}>${this._renderErrors(i)}</label>`;
  }
  async _setHAPickerField(e, t, i) {
    if (this._setField(e, t), !t) {
      i === "person" && e === "/ha_person_id" && Object.hasOwn(this._draft.payload, "ha_user_id") && this._replaceSchemaValue("/ha_user_id", null), i === "entity" && Object.hasOwn(this._draft.payload, "device_id") && this._replaceSchemaValue("/device_id", null);
      return;
    }
    if (!this.hass) return;
    let s, o;
    try {
      if (i === "person" && e === "/ha_person_id" && Object.hasOwn(this._draft.payload, "ha_user_id")) {
        let r = await this.hass.callWS({ type: "person/list" }), c = [...r.storage || [], ...r.config || []].find((_) => _.id === t);
        s = "/ha_user_id", o = c?.user_id ?? null;
      } else if (i === "entity") {
        let r = await this.hass.callWS({ type: "config/entity_registry/list" });
        Object.hasOwn(this._draft.payload, "device_id") && (s = "/device_id", o = r.find((c) => c.entity_id === t)?.device_id ?? null);
      } else if (i === "area" && e === "/ha_area_id") {
        let [r, c] = await Promise.all([
          this.hass.callWS({ type: "config/area_registry/list" }),
          this.hass.callWS({ type: "config/floor_registry/list" })
        ]), _ = r.find((h) => h.area_id === t);
        o = c.find((h) => h.floor_id === _?.floor_id)?.level, typeof o == "number" && (s = "/floor");
      }
      let a = e.slice(1).split("/").reduce(
        (r, c) => r?.[c],
        this._draft?.payload
      );
      s && a === t && this._replaceSchemaValue(s, o);
    } catch {
      this._validationUnavailable = !0;
    }
  }
  _changeSchemaList(e, t) {
    let i = structuredClone(this._draft.payload), s = i;
    for (let o of e.slice(1).split("/")) s = s[o.replaceAll("~1", "/").replaceAll("~0", "~")];
    t(s), this._draft = { ...this._draft, payload: i }, this._validateDraft();
  }
  _addSchemaItem(e, t) {
    this._changeSchemaList(e, (i) => i.push(X(t)));
  }
  _removeSchemaItem(e, t) {
    this._changeSchemaList(e, (i) => i.splice(t, 1));
  }
  _addMapItem(e, t) {
    let i = structuredClone(this._draft.payload), s = i;
    for (let r of e.slice(1).split("/")) s = s[r.replaceAll("~1", "/").replaceAll("~0", "~")];
    let o = "", a = 2;
    for (; Object.hasOwn(s, o); ) o = `key_${a++}`;
    s[o] = X(t), this._draft = { ...this._draft, payload: i }, this._validateDraft();
  }
  _removeMapItem(e, t) {
    let i = structuredClone(this._draft.payload), s = i;
    for (let o of e.slice(1).split("/")) s = s[o.replaceAll("~1", "/").replaceAll("~0", "~")];
    delete s[t], this._draft = { ...this._draft, payload: i }, this._validateDraft();
  }
  _renameMapKey(e, t, i) {
    if (!i || i === t) return;
    let s = structuredClone(this._draft.payload), o = s;
    for (let a of e.slice(1).split("/")) o = o[a.replaceAll("~1", "/").replaceAll("~0", "~")];
    Object.hasOwn(o, i) || (o[i] = o[t], delete o[t], this._draft = { ...this._draft, payload: s }, this._validateDraft());
  }
  _renderError(e, t = !1) {
    let i = e.field_path && this._draft?.schema?.fields?.find((o) => o.field_path === e.field_path), s = i?.label_key ? this._t(i.label_key) : e.field_path ? this._t(`field.${e.field_path.split("/").filter(Boolean).at(-1)}`) : "";
    return l`<span class="field-error" role="alert">${pe(e, this._errorOwner()) ? l`${this._errorObject(e)} ` : ""}${t && e.field_path ? l`${s}: ` : ""}${this._errorText(e)}
      ${e.code === "out_of_range" && e.params?.min !== void 0 && e.params?.max !== void 0 ? this._t("staging_error.range_bounds", e.params) : ""}</span>`;
  }
  _renderDeviceOffers() {
    let e = this._deviceFlow;
    if (!e || e.consumer || this._draft?.kind !== "reaction") return "";
    let t = this._deviceTemplates(), i = e.kind === "sensor" ? Te(
      this._needMatchesDraft(this._draftNeedBinding) ? this._draftNeed : null,
      this._suggestions,
      this._formSchemas.sensor?.templates
    ).suggestions : (() => {
      let o = e.path.slice(1).split("/").reduce(
        (a, r) => a?.[r],
        this._draft.payload
      );
      return Ne(
        o,
        this._draft.payload.subject,
        this._draft.descriptor,
        this._suggestions,
        this._formSchemas.actuator?.templates,
        this._items,
        this._edits
      ).suggestions;
    })(), s = e.showAll ? this._deviceEntities.filter((o) => this._deviceTemplateFor(o)) : [];
    return l`<div class="device-offers">
      ${i.map((o) => l`<button @click=${() => this._chooseDeviceSuggestion(o)}
        >${o.definition.display_name || o.key.source_id}</button>`)}
      ${t.map((o) => l`<button @click=${() => this._chooseDeviceTemplate(o.template_id)}
        >${this._t(`template.${o.template_id}`)}</button>`)}
      <label><input type="checkbox" .checked=${e.showAll}
        @change=${(o) => {
      this._deviceFlow = { ...e, showAll: o.target.checked };
    }}
        >${this._t("producer_show_all")}</label>
      ${e.showAll ? l`<select @change=${(o) => {
      let a = this._deviceEntities.find((c) => c.entity_id === o.target.value), r = a && this._deviceTemplateFor(a);
      r && this._chooseDeviceTemplate(r.template_id, a.entity_id);
    }}><option value=""></option>${s.map((o) => l`<option value=${o.entity_id}
        >${o.name || o.entity_id}</option>`)}</select>` : ""}
      <button @click=${() => {
      this._deviceFlow = null;
    }}>${this._t("cancel")}</button>
    </div>`;
  }
  _renderMemberChannel(e) {
    let t = e.split("/"), i = t.slice(0, -1).join("/"), s = t.slice(1, -1).reduce((c, _) => c?.[_], this._draft.payload), o = jt(
      s,
      this._draft.payload.subject,
      this._draft.descriptor,
      this._items,
      this._edits
    ), a = o.findIndex((c) => c.actuator_id === s.actuator_id && c.controlled_channel === s.controlled_channel), r = T(
      e,
      this._draft?.current?.object_kind,
      this._draft?.current?.editable_fields
    );
    return l`<label>${this._t("field.actuator_channel")}<select
      ?disabled=${r} @change=${(c) => {
      let _ = o[Number(c.target.value)];
      if (!_) return;
      let h = $(this._draft.payload, `${i}/actuator_id`, _.actuator_id);
      h = $(h, `${i}/controlled_channel`, _.controlled_channel), this._setDraftPayload(i, h);
    }}><option value="-1" ?selected=${a < 0}></option>${o.map((c, _) => l`
        <option value=${String(_)} ?selected=${a === _}>${c.label}</option>`)}</select>
      ${this._renderErrors(e)}${this._renderErrors(`${i}/controlled_channel`)}
      ${this._renderErrors(i)}</label>
      ${r ? "" : l`<button @click=${() => this._startDeviceFlow(
      i,
      "actuator",
      this._draft.descriptor?.member_channel_pairs?.[s.action_intent] || []
    )}
        >${this._t("create_from_ha_entity")}</button>`}
      ${this._deviceFlow?.path === i ? this._renderDeviceOffers() : ""}`;
  }
  _renderTriggerNeed() {
    if (this._draft?.kind !== "reaction" || this._draft.current || this._draft.payload.subject?.scope !== "room" || !this._draftNeed || this._draftNeedBinding && !this._needMatchesDraft(this._draftNeedBinding)) return "";
    let e = this._draftNeed, t = "/canonical_descriptor_configuration/trigger";
    return l`<p>${this._t(e.met ? "generated_producer_met" : "generated_producer_unmet")}</p>
      ${e.met ? "" : l`<button @click=${() => this._startDeviceFlow(t, "sensor")}
        >${this._t("create_from_ha_entity")}</button>`}
      ${this._deviceFlow?.path === t ? this._renderDeviceOffers() : ""}`;
  }
  _renderSensorBatch() {
    let e = j("room", this._items, this._edits), t = this._draft.sensorBatch, i = this._formSchemas.sensor?.fields?.find((_) => _.field_path === "/where"), s = this._formSchemas.sensor?.fields?.find((_) => _.field_path === "/physical_evidence_admission")?.choices || [], o = this._formSchemas.sensor?.fields?.find((_) => _.field_path === "/physical_evidence_vacancy")?.choices || [], a = Pe(t, this._takenSuggestionIds("sensor")), r = 0, c = (_, h) => this._errors.filter((d) => _.includes(d.object_id) && d.field_path === h).map((d) => l`<span class="field-error" role="alert">${this._errorText(d)}</span>`);
    return l`<h2>${this._t("sensor_batch_title")}</h2>
      ${t.map((_, h) => {
      let d = a.slice(r, r + _.rows.length);
      r += _.rows.length;
      let u = d.map((p) => p.object_id);
      return l`<section class="sensor-batch-section">
        <h3>${this._t(`sensor_batch.${_.kind}`)}</h3>
        ${i?.widget === "variant" ? l`<label>${this._t("field.where")}
          <select .value=${_.where?.scope || ""}
            @change=${(p) => this._setSensorBatchWhere(
        h,
        structuredClone(i.variants.find((f) => f.variant === p.target.value)?.default || null)
      )}>
            ${(i.variants || []).filter((p) => p.variant === "room" || _.kind === "environmental" && p.variant === "casa").map((p) => l`<option value=${p.variant}
              ?selected=${_.where?.scope === p.variant}>${this._t(p.variant === "casa" && _.kind === "environmental" ? "scope.casa.outdoor" : `variant.where.${p.variant}`)}</option>`)}
          </select>${_.where?.scope === "room" ? "" : c(u, "/where")}</label>` : ""}
        ${_.where?.scope === "room" ? l`
        <label>${this._t("field.where")} · ${this._t("required_field")}
          <select .value=${_.where?.room_id || ""} required
            @change=${(p) => this._setSensorBatchWhere(
        h,
        { ..._.where, scope: "room", room_id: p.target.value }
      )}>
            <option value=""></option>${e.map((p) => l`<option value=${p.id}
              ?selected=${p.id === _.where?.room_id}>${p.definition?.display_name || p.id}</option>`)}
          </select>${c(u, "/where")}</label>` : ""}
        <label class="suggestion-decision"><input type="checkbox" required
          .checked=${_.confirmed} @change=${(p) => {
        let f = structuredClone(this._draft.sensorBatch);
        f[h].confirmed = p.target.checked, this._draft = { ...this._draft, sensorBatch: f };
      }}>${this._t("confirm_decision", { field: this._t("field.where") })}</label>
        ${_.rows.map((p, f) => {
        let v = d[f].object_id, S = this._errors.filter((m) => m.object_id === v && ![
          "/where",
          "/fact_type",
          "/physical_evidence_admission",
          "/physical_evidence_vacancy"
        ].includes(m.field_path));
        return l`<div class="sensor-batch-row">
          <strong>${this._suggestionTitle(p.suggestion)}</strong>
          ${S.map((m) => l`<p role="alert">${this._errorText(m)}</p>`)}
          ${_.kind === "evidence" ? l`
            <label>${this._t("sensor_batch.kind")}
              <input type="text" .value=${p.kind} required
                @input=${(m) => this._setSensorBatchKind(h, f, m.target.value)}>
              ${c([v], "/fact_type")}</label>
            ${(p.suggestion.required_decisions || []).filter((m) => m !== "/where" && m !== "/physical_evidence_admission" && !(m === "/fact_type" && p.kind !== p.suggestion.definition.fact_type?.split(".")[2])).map((m) => l`
              <label class="suggestion-decision"><input type="checkbox" required
                .checked=${p.confirmed.includes(m)} @change=${(g) => {
          let z = structuredClone(this._draft.sensorBatch), me = new Set(z[h].rows[f].confirmed);
          g.target.checked ? me.add(m) : me.delete(m), z[h].rows[f].confirmed = [...me], this._draft = { ...this._draft, sensorBatch: z };
        }}>${this._t("confirm_decision", { field: this._t(`field.${m.split("/").at(-1)}`) })}</label>`)}
            <label>${this._t("field.physical_evidence_admission")} · ${this._t("required_field")}
              <select .value=${p.payload.physical_evidence_admission || ""} required
                @change=${(m) => this._setSensorBatchRow(
          h,
          f,
          "physical_evidence_admission",
          m.target.value || null
        )}>
                <option value=""></option>${s.map((m) => l`<option value=${m}
                  ?selected=${m === p.payload.physical_evidence_admission}
                  >${this._t(`choice.physical_evidence_admission.${m}`)}</option>`)}
              </select>${c([v], "/physical_evidence_admission")}</label>
            <label>${this._t("field.physical_evidence_vacancy")}
              <select .value=${p.payload.physical_evidence_vacancy}
                @change=${(m) => this._setSensorBatchRow(
          h,
          f,
          "physical_evidence_vacancy",
          m.target.value
        )}>
                ${o.map((m) => l`<option value=${m}
                  ?selected=${m === p.payload.physical_evidence_vacancy}
                  >${this._t(`choice.physical_evidence_vacancy.${m}`)}</option>`)}
              </select>${c([v], "/physical_evidence_vacancy")}</label>` : ""}
        </div>`;
      })}
      </section>`;
    })}
      ${this._validationUnavailable ? l`<p role="alert">${this._t("validation_unavailable")}</p>` : ""}
      <button class="primary" @click=${() => this._stageSensorBatch()}>${this._t("stage_add")}</button>
      <button @click=${() => this._cancelDraft()}>${this._t("cancel")}</button>`;
  }
  _renderField(e, t, i, s = null, o = !1) {
    if (this._draft?.kind === "reaction" && /^\/canonical_descriptor_configuration\/bundle\/\d+\/actuator_id$/.test(i))
      return this._renderMemberChannel(i);
    if (this._draft?.kind === "reaction" && /^\/canonical_descriptor_configuration\/bundle\/\d+\/controlled_channel$/.test(i))
      return "";
    let a = t;
    o && (t = null);
    let r = !this._draft && this._openGroupKey !== null, c = ce(this._draft?.requiredDecisions || [], i), _ = `${this._t(`field.${e}`)}${c ? ` \xB7 ${this._t("required_field")}` : ""}`, h = T(
      i,
      this._draft?.current?.object_kind,
      this._draft?.current?.editable_fields
    );
    if (t?.scope === "room" && t.room_id && (e === "subject" || e === "where")) return l`<details>
        <summary>${this._t("room_summary", { room: this._roomName(t.room_id) })} ·
          ${this._t("change_room")}</summary>
        ${this._renderField("scope", t.scope, `${i}/scope`)}
        ${this._renderField("room_id", t.room_id, `${i}/room_id`)}
        ${this._renderErrors(i)}</details>`;
    if (e === "default" && i === "/interpretation/default") return l`<label>${_}
      <select .value=${t && typeof t == "object" ? "no_default" : typeof t == "boolean" ? "boolean_default" : "string_default"}
        ?disabled=${h}
        @change=${(d) => this._setField(i, d.target.value)}>
        <option value="no_default">${this._t("kind.no_default")}</option>
        <option value="boolean_default">${this._t("yes_no_default")}</option>
        <option value="string_default">${this._t("text_default")}</option></select>
      ${t && typeof t == "object" ? "" : typeof t == "boolean" ? l`<select .value=${String(t)} ?disabled=${h} @change=${(d) => this._setField(i, d.target.value === "true")}>
          <option value="true">${this._t("yes")}</option><option value="false">${this._t("no")}</option></select>` : l`<input .value=${String(t)} ?readonly=${h} @input=${(d) => this._setField(i, d.target.value)}>`}
      ${this._renderErrors(i)}</label>`;
    if (e === "kind") {
      let d = i.slice(0, i.lastIndexOf("/")), u = this._unionKinds(d);
      if (u.length) return l`<label>${_}<select .value=${t} ?required=${c}
        ?disabled=${h}
        @change=${(p) => this._setField(i, p.target.value)}>
        ${u.map((p) => l`<option value=${p} ?selected=${p === t}>${this._t(`kind.${p}`)}</option>`)}</select>
        ${this._renderErrors(i)}</label>`;
    }
    return e === "stability" && t === null && i === "/stability" ? l`<label>${_}
      <select .value="" ?disabled=${h} @change=${(d) => d.target.value && this._setField("/stability/kind", d.target.value)}>
        <option value=""></option><option value="window">${this._t("kind.window")}</option>
        <option value="stability">${this._t("kind.stability")}</option></select></label>` : Array.isArray(t) ? l`<fieldset><legend>${this._t(`field.${e}`)}</legend>
      ${this._renderErrors(i)}
      ${t.map((d, u) => l`<div class="array-item">
        ${this._renderErrors(`${i}/${u}`)}
        ${d !== null && typeof d == "object" ? this._renderFields(d, `${i}/${u}`) : this._renderField(e, d, `${i}/${u}`)}
        ${!h && (t.length > 1 || i === "/bindings") ? l`<button @click=${() => this._changeArray(i, u)}>${this._t("remove_item")}</button>` : ""}</div>`)}
      ${!h && t.length && i !== "/bindings" && (i !== "/canonical_descriptor_configuration/bundle" || this._draft?.groupCreate || t.length < this._draft?.descriptor?.max_actuation_members) ? l`<button @click=${() => this._changeArray(i, null)}>${this._t("add_item")}</button>` : ""}
    </fieldset>` : e === "canonical_envelope" ? l`<fieldset><legend>${this._t(`field.${e}`)}</legend>
      <p>${this._t("descriptor_provided")}</p>${this._renderErrors(i)}</fieldset>` : t !== null && typeof t == "object" ? l`<fieldset>
      <legend>${this._t(`field.${e}`)}</legend>${this._renderErrors(i)}
      ${this._renderFields(t, i)}
      ${i === "/canonical_descriptor_configuration/trigger" ? this._renderTriggerNeed() : ""}</fieldset>` : l`<label>${_}
      ${h ? l`<input .value=${t === null ? "" : String(t)} readonly>` : e === "action_intent" ? l`<select .value=${t}
          @change=${(d) => this._setField(i, d.target.value)}>
          ${o ? l`<option value=""></option>` : ""}
          ${(this._draft?.descriptor?.legal_action_intents || s?.legal_action_intents || []).map((d) => l`
            <option value=${d} ?selected=${d === t}>${this._t(`action_intent.${d}`)}</option>`)}</select>` : e === "timing_path_id" ? l`<select .value=${t || ""}
        @change=${(d) => this._setField(i, d.target.value)}>
        <option value="">${this._t("timing_path.none")}</option>
        ${Object.keys(this._draft?.descriptor?.delay_timer_paths || s?.delay_timer_paths || {}).map((d) => l`
          <option value=${d} ?selected=${d === t}>${this._t(`timing_path.${d}`)}</option>`)}</select>` : e === "scope" ? l`<select .value=${t} ?required=${c}
          @change=${(d) => this._setField(i, d.target.value)}>
          ${o ? l`<option value=""></option>` : ""}
          <option value="room">${this._t("scope.room")}</option>
          <option value="casa">${this._t("scope.casa")}</option></select>` : e === "physical_evidence_vacancy" && a !== null ? l`<select .value=${t ?? ""} ?required=${c}
          @change=${(d) => this._setField(i, d.target.value)}>
          ${o ? l`<option value=""></option>` : ""}
          <option value="required">${this._t("vacancy.required")}</option>
          <option value="sufficient">${this._t("vacancy.sufficient")}</option></select>` : typeof a == "boolean" ? l`<select .value=${t === null ? "" : String(t)} ?required=${c}
        @change=${(d) => this._setField(i, d.target.value)}>
        ${o ? l`<option value=""></option>` : ""}
        <option value="true">${this._t("yes")}</option><option value="false">${this._t("no")}</option></select>` : l`<input .value=${t === null ? "" : String(t)} ?required=${c}
          type=${typeof a == "number" || Ie.includes(e) ? "number" : "text"}
          @input=${(d) => {
      r || this._setField(i, d.target.value);
    }}
          @change=${(d) => {
      r && this._setField(i, d.target.value);
    }}>`}
      ${this._renderErrors(i)}</label>`;
  }
  _renderFields(e, t = "") {
    return Object.entries(e).filter(([i]) => !this._draft?.groupCreate || t || i !== "reaction_id" && i !== "display_name").map(([i, s]) => this._renderField(i, s, `${t}/${i}`));
  }
  _roomName(e) {
    return j("room", this._items, this._edits).find((i) => i.id === e)?.definition?.display_name || e;
  }
  _nestedFlow() {
    return this._draft?.deviceFlow ? this._deviceFlow : this._producerFlow;
  }
  _nestedConsumerKind(e) {
    return this._t(`consumer_kind.${e.kind}`) || this._t(`kind.${e.kind}`).toLocaleLowerCase(this.hass?.locale?.language || "en");
  }
  _nestedHeading() {
    let e = this._nestedFlow()?.consumer;
    if (!e) return null;
    let t = e.kind === "reaction" ? e.payload.display_name || e.goalLabel || e.descriptor?.label_key && this._t(e.descriptor.label_key) : e.payload.display_name || e.current?.definition?.display_name || D(e.kind, e.payload, e.id), i = this._nestedConsumerKind(e), s = this._t(`kind.${this._draft?.kind || "sensor"}`), o = e.payload.subject?.scope === "room" ? e.payload.subject.room_id : null, a = o !== null ? "nested_heading_room" : "nested_heading";
    return l`<h2>${this._t(a, {
      consumer: i,
      label: t || this._t("new_object", { kind: this._t(`kind.${e.kind}`) }),
      room: o ? this._roomName(o) : this._t("no_room"),
      kind: s
    })}</h2>`;
  }
  _nestedBackLabel() {
    let e = this._nestedFlow()?.consumer;
    return e?.kind === "reaction" ? this._t("back_to_automation") : this._t("back_to_consumer", { consumer: this._t(`kind.${e.kind}`).toLocaleLowerCase(this.hass?.locale?.language || "en") });
  }
  _nestedSaveLabel() {
    return this._nestedFlow()?.consumer?.kind === "reaction" ? this._t("add_to_consumer") : this._t("add");
  }
  _renderReactionFields() {
    let e = this._draft.payload, { visible: t, advanced: i } = St(e), s = i.some(([, , o]) => this._errors.some((a) => (a.field_path === o || a.field_path?.startsWith(`${o}/`)) && (this._draft.saveAttempted || (this._draft.touchedPaths || []).some((r) => r === o || r.startsWith(`${o}/`)))));
    return l`${t.map(([o, a, r]) => this._renderField(o, a, r))}
      <details ?open=${s}><summary>${this._t("advanced")}</summary>
        ${i.map(([o, a, r]) => this._renderField(o, a, r))}
      </details>`;
  }
  _renderInfo() {
    if (this._infoError) return l`<p role="alert">${this._t("info_load_error")}
      <button @click=${() => this._loadInfo()}>${this._t("retry")}</button></p>`;
    let e = this._info;
    if (!e) return l`<p>${this._t("info_loading")}</p>`;
    let t = this.hass?.locale?.language || "en", i = (a) => a ? new Intl.DateTimeFormat(
      t,
      { dateStyle: "medium", timeStyle: "medium" }
    ).format(new Date(a)) : null, s = [
      ["core_version", e.core_version],
      ["build_fingerprint", e.build_fingerprint],
      ["source_revision", e.source_revision],
      ["home_assistant_version", e.home_assistant_version],
      ["python_version", e.python_version],
      ["served_panel_bundle", e.panel_bundle_id],
      ["loaded_panel_bundle", Je],
      ["panel_bundle_match", e.panel_bundle_id === Je],
      ["process_start", i(e.process_start)],
      ["uptime_seconds", e.uptime_seconds == null ? null : new Intl.NumberFormat(t, { maximumFractionDigits: 0 }).format(e.uptime_seconds)],
      ["restart_required", e.restart_required],
      ["last_system_commit", e.last_system_commit?.manifest_id],
      ["last_system_instant", i(e.last_system_commit?.instant)],
      ["invalidated_dependents", e.last_system_commit?.invalidated_dependents],
      ["active_generation", e.active_generation?.manifest_id],
      ["active_generation_instant", i(e.active_generation?.instant)],
      ["active_generation_actor", e.active_generation?.actor_role]
    ], o = (a) => a === !0 ? this._t("yes") : a === !1 ? this._t("no") : a == null ? this._t("info_unknown") : String(a);
    return l`<div class="object-list"><dl>${s.map(([a, r]) => l`
      <dt>${this._t(`info_${a}`)}</dt><dd><code>${o(r)}</code></dd>`)}</dl>
      <h3>${this._t("info_persisted_schemas")}</h3>
      <ul>${Object.entries(e.persisted_schemas || {}).map(([a, r]) => l`
        <li><code>${a}: ${r}</code></li>`)}</ul>
      <h3>${this._t("info_code_upgrade_versions")}</h3>
      ${Object.entries(e.code_upgrade_versions || {}).map(([a, r]) => l`
        <h3>${this._t(`info_${a}`)}</h3><ul>${Object.entries(r).map(([c, _]) => l`
          <li><code>${c}: ${_}</code></li>`)}</ul>`)}
      ${Object.entries(e.errors || {}).map(([a]) => l`
        <p role="alert">${this._t(`info_error_${a}`)}</p>`)}
    </div>`;
  }
  _renderDiagnosticsDownload() {
    return l`<section class="object-list">
      <label>${this._t("diagnostics_window")}
        <select .value=${this._diagnosticsWindow}
          @change=${(e) => {
      this._diagnosticsWindow = e.target.value;
    }}>
          <option value="24h">${this._t("diagnostics_24h")}</option>
          <option value="7d">${this._t("diagnostics_7d")}</option>
        </select></label>
      <button ?disabled=${this._diagnosticsBusy}
        @click=${() => this._downloadDiagnostics()}>${this._t("diagnostics_download")}</button>
      ${this._diagnosticsError ? l`<p role="alert">${this._t("diagnostics_error")}
        <button @click=${() => this._downloadDiagnostics()}>${this._t("retry")}</button></p>` : ""}
    </section>`;
  }
  _renderHealth() {
    return this._healthError ? l`<p role="alert">${this._t("health_load_error")}
      <button @click=${() => this._loadHealth(!0)}>${this._t("retry")}</button></p>` : this._health ? l`<section class="object-list"><h3>${this._t("system_health")}</h3>
      <p>${this._t(`health_chip_${this._health.state}`) || this._health.state}</p>
      ${this._healthSentences().map((e) => l`<p>${e}</p>`)}</section>` : l`<p>${this._t("health_loading")}</p>`;
  }
  _renderAdmin(e) {
    let t = Re[e];
    if (!t) return l`<div class="empty"><p>${this._t("section_later")}</p></div>`;
    if (this._dataError) return l`<div role="alert">${this._t("load_error")}
      <button @click=${() => this._loadObjects()}>${this._t("retry")}</button></div>`;
    let i = e === "automations" ? t.filter((h) => h === "guard_profile" || h === "reaction") : t, s = i.flatMap((h) => (h === "reaction" ? [] : this._items[h] || []).map((d) => ({ kind: h, item: d }))), o = s.length > 0 || e === "automations" && (this._overview?.automations || []).length > 0, a = i.flatMap((h) => h === "reaction" ? this._descriptors.map((d) => ({ kind: h, descriptor: d })) : h === "actuator_defaults" ? [] : [{ kind: h }]), r = ({ kind: h, descriptor: d }, u) => l`<button
      class=${u ? "primary" : ""}
      ?disabled=${this._loadingData || this._baseGeneration === void 0}
      @click=${() => this._startDraft(h, d)}>${this._t(
      "add_object",
      { kind: d ? this._t(d.label_key) : this._t(`kind.${h}`) }
    )}</button>`, c = /* @__PURE__ */ new Map();
    for (let h of s) {
      let d = h.item.definition?.where || h.item.definition?.subject, u = d?.scope === "room" ? d.room_id : null;
      c.has(u) || c.set(u, []), c.get(u).push(h);
    }
    let _ = [...c.keys()].sort((h, d) => h === null ? 1 : d === null ? -1 : this._roomName(h).localeCompare(this._roomName(d)));
    return l`${s.length ? l`<section class="object-list">
      ${_.map((h) => l`<div class="room-group"><h3>${h === null ? this._t("no_room") : this._roomName(h)}</h3>
        ${c.get(h).map(({ kind: d, item: u }) => l`<button class="item"
          @click=${() => this._navigate(e, d, u.object_id)}>
          ${u.definition?.display_name || u.object_id}</button>`)}</div>`)}</section>` : o ? "" : l`<div class="empty"><p>${this._t("nothing_configured")}</p>
        ${a.length ? r(a[0], !0) : ""}</div>`}
      ${this._renderSuggestions(e)}${e === "automations" ? this._renderGoals() : ""}
      ${a.length > (o ? 0 : 1) ? l`<section class="object-list">
        <h3>${this._t("add")}</h3>${a.slice(o ? 0 : 1).map((h, d) => r(h, o && d === 0))}</section>` : ""}`;
  }
  _renderGoals() {
    let e = j("room", this._items, this._edits).filter((t) => this._goalsByRoom?.[t.id]?.goals?.length > 0);
    return l`<section class="object-list"><h3>${this._t("add_goal_for_room")}</h3>
      ${this._goalsError ? l`<div role="alert">${this._t("goals.load_error")}
        <button @click=${() => this._loadGoals()}>${this._t("retry")}</button></div>` : e.length ? e.map((t) => l`<div><h4>${t.definition?.display_name || t.id}</h4>
        ${(this._goalsByRoom?.[t.id]?.goals || []).map((i, s) => l`<button
          class=${s === 0 ? "primary" : ""}
          @click=${() => this._chooseGoal(t.id, i)}>${this._t(i.label_key)}</button>`)}
      </div>`) : l`<p>${this._t("goals.none_offered")}</p>`}
      ${this._setupActive && this._setupStep === "automations" ? l`<button @click=${() => this._skipGoals()}>${this._t("skip_goals")}</button>` : ""}
    </section>`;
  }
  _hasInspector(e, t) {
    return !!(t && e !== "system" && (this._selected || this._draft || this._producerFlow || this._deviceFlow));
  }
  _renderInspector() {
    return this._producerFlow?.step === "input" ? l`
      ${this._nestedHeading()}
      <h3>${this._t("producer_choose_input")}</h3>
      ${this._producerInputs().map((e) => l`<button class="item"
        @click=${() => this._startFusionProducer({
      fact_type: e.definition.fact_type,
      where: e.definition.where,
      unit: e.definition.unit
    })}
        >${e.definition.fact_type}</button>`)}
      <label>${this._t("create_from_ha_entity")}<select
        @change=${(e) => {
      e.target.value && this._createProducerSensor(e.target.value);
    }}>
        <option value=""></option>
        ${this._producerEntityChoices().map((e) => l`<option value=${e.entity_id}
          >${e.name || e.entity_id}</option>`)}</select></label>
      <label><input type="checkbox" .checked=${this._producerFlow.showAll}
        @change=${(e) => {
      this._producerFlow = {
        ...this._producerFlow,
        showAll: e.target.checked
      };
    }}>${this._t("producer_show_all")}</label>
      <button @click=${() => this._cancelProducerFlow()}>${this._nestedBackLabel()}</button>` : this._draft?.sensorBatch ? this._renderSensorBatch() : this._draft ? l`${this._nestedHeading() || l`<h2>${this._draft.current ? this._t(
      "edit_object",
      { kind: this._t(`kind.${this._draft.kind}`) }
    ) : this._t(
      "new_object",
      { kind: this._t(`kind.${this._draft.kind}`) }
    )}</h2>`}
      ${this._addedToConsumer ? l`<p role="status">${this._addedToConsumer}</p>` : ""}
      ${this._draft.kind === "reaction" && this._draft.descriptor ? l`<p>${this._t(this._draft.descriptor.label_key)}</p>` : ""}
      ${this._renderGoalNeedCards()}
      ${!this._draft.goalLabel || this._goalStep >= (this._draftNeeds || []).length ? l`
      ${this._draft.kind === "reaction" && this._draft.descriptor && !this._draft.current && Array.isArray(this._draft.payload.canonical_descriptor_configuration?.bundle) ? l`<label><input type="checkbox" .checked=${!!this._draft.groupCreate}
          @change=${(e) => this._setGroupMode(e.target.checked)}>
          ${this._t("group.one_per_member")}</label>` : ""}
      ${this._draft.templateChoice !== null && this._draft.templateChoice !== void 0 ? l`
        <label>${this._t("purpose_template")}<select .value=${this._draft.templateChoice}
          @change=${(e) => this._chooseTemplate(e.target.value)}>
          <option value="">${this._t("empty_form")}</option>
          ${(this._draft.schema.templates || []).map((e) => l`<option value=${e.template_id}
            ?selected=${e.template_id === this._draft.templateChoice}>
            ${this._t(`template.${e.template_id}`)}</option>`)}</select></label>
        ${this._draft.templateChoice ? (() => {
      let e = this._draft.schema.templates.find((t) => t.template_id === this._draft.templateChoice)?.picker || {};
      return l`<label>${this._t("field.entity_id")}<ha-entity-picker
            aria-label=${this._t("field.entity_id")} .hass=${this.hass}
            .value=${this._draft.templateEntityId || ""}
            .includeDomains=${e.domains?.length ? e.domains : void 0}
            .includeDeviceClasses=${e.device_classes?.length ? e.device_classes : void 0}
            @value-changed=${(t) => this._prefillTemplateEntity(t.detail?.value ?? null)}
            ></ha-entity-picker>${this._renderErrors(this._draft.kind === "sensor" ? "/binding/entity_id" : "/entity_id")}${this._draft.templateError ? l`<span role="alert">${this._draft.templateError}</span>` : ""}</label>`;
    })() : ""}` : ""}
      ${this._draft.question ? l`<p>${this._t(this._draft.question)}</p><label>
        ${this._t("suggestion_answer")}<select .value=${this._draft.questionAnswer || ""}
          required @change=${(e) => this._answerSuggestionQuestion(e.target.value)}>
          <option value=""></option><option value="yes">${this._t("yes")}</option>
          <option value="no">${this._t("no")}</option></select></label>` : ""}
      ${this._draft.suggestionBatch ? l`<p>${this._t(
      "suggestion_batch_count",
      { count: this._draft.suggestionBatch.length }
    )}</p>` : ""}
      ${(this._draft.requiredDecisions || []).filter((e) => this._decisionNeedsConfirmation(e)).map((e) => l`<label class="suggestion-decision">
        <input type="checkbox" .checked=${(this._draft.confirmedDecisions || []).includes(e)}
          required @change=${(t) => this._confirmSuggestionDecision(e, t.target.checked)}>
        ${this._t("confirm_decision", { field: this._t(`field.${e.split("/").filter(Boolean).at(-1)}`) })}
        ${this._renderErrors(e)}</label>`)}
      ${this._draft.kind === "guard_profile" || this._draft.groupCreate ? l`
        <label>${this._t(this._draft.groupCreate ? "group.base_id" : "object_id")}<input
          .value=${this._draft.groupCreate ? this._draft.groupBaseId : this._draft.id}
          ?readonly=${!!this._draft.current} @input=${this._setId}>
          ${this._draft.groupCreate ? this._renderErrors("/reaction_id") : ""}</label>` : ""}
      ${this._draft.kind === "guard_profile" && this._draft.current ? l`
        <section class="guard-profile-impact"><h3>${this._t("guard_profile_used_by")}</h3>
          ${(this._draft.current.used_by || []).length ? l`<ul>${this._draft.current.used_by.map((e) => l`<li>${e}</li>`)}</ul>` : l`<p>${this._t("guard_profile_unused")}</p>`}
          <p>${this._t("guard_profile_adoption_consequence")}</p></section>` : ""}
      ${this._validationUnavailable ? l`<p role="alert">${this._t("validation_unavailable")}</p>` : ""}
      ${((e) => e.length ? l`<p>${this._t("actuator_group_overlap", {
      actuators: e.join(", ")
    })}</p>` : "")(
      this._draft.kind === "actuator" ? this._actuatorGroupOverlaps() : []
    )}
      ${fe(
      this._errors,
      this._draft.payload,
      this._errorOwner(),
      this._draft.schema?.fields
    ).map((e) => this._renderError(e, !0))}
      ${this._draft.schema ? this._renderSchemaFields(this._draft.schema.fields, this._draft.payload) : this._draft.kind === "reaction" ? this._renderReactionFields() : this._renderFields(this._draft.payload)}
      ${this._draft.groupCreate ? this._draft.payload.canonical_descriptor_configuration.bundle.map(
      (e, t) => l`<label>${this._t("group.member_name", { id: e.actuator_id })}
          <input .value=${this._draft.memberNames[t] ?? `${this._draft.payload.group_label || ""} \xB7 ${N(
        { reference: "actuator" },
        e.actuator_id,
        "",
        this._items,
        this._edits,
        () => e.actuator_id,
        this.hass?.locale?.language || "en"
      )}`}
            @input=${(i) => {
        let s = [...this._draft.memberNames];
        s[t] = i.target.value, this._draft = { ...this._draft, memberNames: s };
      }}></label>`
    ) : ""}
      ${this._draft.kind === "guard_profile" && !this._draft.payload.bindings.some((e) => e.capability.capability_id === "ambient_dark") ? l`<button @click=${() => {
      this._draft = { ...this._draft, payload: zt(this._draft.payload) }, this._validateDraft();
    }}>${this._t("add_ambient_dark")}</button>` : ""}
      ${this._draft.kind === "guard_profile" && !this._draft.payload.bindings.some((e) => e.capability.capability_id === "occupancy") ? l`<button @click=${() => {
      this._draft = { ...this._draft, payload: Pt(this._draft.payload) }, this._validateDraft();
    }}>${this._t("add_occupancy")}</button>` : ""}
      <button class="primary" ?disabled=${this._draft.templateLoading || !!(this._draft.templateChoice && !this._draft.suggestion)}
        @click=${() => this._stageDraft()}>${this._nestedFlow() ? this._nestedSaveLabel() : this._t(this._draft.current ? "stage_replace" : "stage_add")}</button>
      <button @click=${() => this._cancelDraft()}>${this._nestedFlow() ? this._nestedBackLabel() : this._t("cancel")}</button>` : ""}` : this._address.id && !this._selected ? l`<h2>${this._t("inspector")}</h2>
      <p class="hint">${this._t(this._loadingData ? "loading" : "unavailable_item")}</p>` : this._selected ? l`<h2>${this._t("inspector")}</h2>
      <p><code>${this._selected.object_id}</code></p>
      <h3>${this._t("saved_definition")}</h3>
      <pre class="saved-definition">${JSON.stringify(y(this._selected.definition), null, 2)}</pre>
      <button @click=${() => this._editSelected()}>${this._t("edit_object_button")}</button>
      ${this._selected.authored === !1 ? "" : l`<button @click=${() => this._stageRemove()}>${this._t("remove_object_button")}</button>`}
      ${this._validationUnavailable ? l`<p role="alert">${this._t("validation_unavailable")}</p>` : ""}
      ${fe(this._errors, {}, this._errorOwner()).map((e) => this._renderError(e))}
      ${this._address.type === "reaction" ? l`
        <label>${this._t("field.display_name")}
          <input .value=${this._renameName} @input=${(e) => {
      this._renameName = e.target.value, this._errors = [];
    }}>
          ${this._renderErrors("/display_name")}</label>
        <label>${this._t("group.label")}
          <input .value=${this._renameGroup} @input=${(e) => {
      this._renameGroup = e.target.value, this._errors = [];
    }}>
          ${this._renderErrors("/group_label")}</label>
        ${this._validationUnavailable ? l`<p role="alert">${this._t("validation_unavailable")}</p>` : ""}
        ${fe(this._errors, { display_name: this._renameName }, this._errorOwner()).map((e) => this._renderError(e))}
        <button @click=${() => this._stageReactionRename()}>${this._t("stage_rename")}</button>` : ""}` : l`<h2>${this._t("inspector")}</h2><p class="hint">${this._t("select_item")}</p>
      ${this._edits.length ? l`<p class="hint">${this._t("staged_count", { count: this._edits.length })}</p>` : ""}`;
  }
  _renderAutomationCard(e, t) {
    return l`<article class="auto">
      <div class="hd"><span class="pill ${Wt(e.mode)}">${this._t(`mode.${e.mode}`)}</span>
        <strong>${e.display_name}</strong></div>
      <div>${this._t(`why.${e.mode}`)}</div>
      ${t ? l`<code class="tech">${e.reaction_id} · ${e.mode}</code>` : ""}
      <div class="actions">
      ${t ? l`<button @click=${() => this._navigate("automations", "reaction", e.reaction_id)}>
        ${this._t("open_related")}</button>` : ""}
      ${this._canOfferAction("promote", e) ? l`<button
        @click=${() => this._prepareAction("promote", e)}>${this._t("promote")}</button>` : ""}
      ${this._canOfferAction("disable", e) ? l`<button
        @click=${() => this._prepareAction("disable", e)}>${this._t("disable")}</button>` : ""}
      ${this._canOfferAction("revoke", e) ? l`<button
        @click=${() => this._prepareAction("revoke", e)}>${this._t("revoke_consent")}</button>` : ""}
      </div></article>`;
  }
  _renderGroupFields(e, t) {
    let i = Qe(t, this._edits);
    if (!i) return "";
    let s = (this._descriptors || []).find((o) => o.reaction_descriptor_id === t[0].definition.reaction_descriptor_id && o.version === t[0].definition.reaction_descriptor_version);
    return l`<section class="group-fields"><button @click=${() => {
      this._openGroupKey = this._openGroupKey === e.key ? null : e.key;
    }}>${this._t(this._openGroupKey === e.key ? "group.close_form" : "group.edit_common")}</button>
      ${this._openGroupKey === e.key ? l`<div>${i.map((o) => {
      let a = o.path.split("/").at(-1);
      return l`<div>${o.different ? l`<span>${this._t("group.different_values")}</span>` : ""}
          ${o.editableMemberIds.length ? this._renderField(a, o.value, o.path, s, o.different) : l`<label>${this._t(`field.${a}`)}<input readonly
              .value=${o.different ? "" : o.value ?? ""}></label>`}
          ${o.readonlyMemberIds.length ? l`<p>${this._t(
        "group.read_only_for",
        { members: o.readonlyMemberIds.join(", ") }
      )}</p>` : ""}</div>`;
    })}</div>` : ""}</section>`;
  }
  _renderAutomations(e) {
    let t = e.includes("administrator"), i = this._overview?.automations || [];
    if (!i.length && t && this._address.section === "automations") return "";
    let s = Ve(i), o = /* @__PURE__ */ new Map();
    for (let r of s) {
      let _ = (this._items?.reaction || []).find((d) => d.object_id === r.members[0].reaction_id)?.definition?.subject, h = _?.scope === "room" ? _.room_id : null;
      o.has(h) || o.set(h, []), o.get(h).push(r);
    }
    let a = [...o.keys()].sort((r, c) => r === null ? 1 : c === null ? -1 : this._roomName(r).localeCompare(this._roomName(c)));
    return l`<section class="object-list"><h3>${this._t("automations")}</h3>
      ${i.length ? l`${a.map((r) => l`<div class="cards">
        ${t && this._address.section === "automations" ? l`<h4>${r === null ? this._t("no_room") : this._roomName(r)}</h4>` : ""}
        ${o.get(r).map((c) => c.key === null ? this._renderAutomationCard(c.members[0], t) : l`<article class="auto"><details><summary><strong>${c.label}</strong>
            <span>${this._t("group.member_count", { count: c.members.length })}</span></summary>
            <div class="cards">${c.members.map((_) => l`${this._renderAutomationCard(
      _,
      t
    )}${t && this._address.section === "automations" ? l`<button @click=${() => this._stageRemove((this._items.reaction || []).find(
      (h) => h.object_id === _.reaction_id
    ) || null)}>${this._t("group.remove_member")}</button>` : ""}`)}</div>
          </details><div class="actions">
            ${c.members.some((_) => this._canOfferAction("promote", _)) ? l`<button
              @click=${() => this._prepareGroupAction("promote", c.members)}>
              ${this._t("group.promote_all")}</button>` : ""}
            ${c.members.some((_) => this._canOfferAction("disable", _)) ? l`<button
              @click=${() => this._prepareGroupAction("disable", c.members)}>
              ${this._t("group.disable_all")}</button>` : ""}
            ${c.members.some((_) => this._canOfferAction("revoke", _)) ? l`<button
              @click=${() => this._prepareGroupAction("revoke", c.members)}>
              ${this._t("group.revoke_all")}</button>` : ""}
          </div>${t && this._address.section === "automations" ? l`
            ${(() => {
      let _ = c.members.map((h) => (this._items?.reaction || []).find((d) => d.object_id === h.reaction_id));
      return _.every(Boolean) ? l`${this._renderGroupFields(c, _)}
                ${Ke(_) ? l`<button
                  @click=${() => this._startGroupMember(c)}>${this._t("group.add_member")}</button>` : ""}` : "";
    })()}
            <label>${this._t("group.rename")}<input
              .value=${this._groupLabels[c.key] ?? c.label}
              @input=${(_) => {
      this._groupLabels = {
        ...this._groupLabels,
        [c.key]: _.target.value
      };
    }}></label>
            <button @click=${() => this._stageGroupRename(c)}>${this._t("stage_rename")}</button>` : ""}
          ${this._errors.filter((_) => c.members.some((h) => h.reaction_id === _.object_id)).map((_) => l`<p role="alert">
              ${this._errorObject(_)} ${this._errorText(_)}</p>`)}</article>`)}</div>`)}` : l`<p class="hint">${this._t("no_automations")}</p>`}
    </section>`;
  }
  _renderAuthority() {
    let e = this._overview?.consent_authority;
    if (!e) return "";
    let t = this._authoritySelection || e.person_ids, i = (this._items.person || []).filter((r) => {
      let c = r.definition || {};
      return c.household_role === "resident" && !!c.ha_user_id;
    }), s = new Set(e.person_ids.filter((r) => !t.includes(r))), o = e.current_grants.filter((r) => s.has(r.granted_by_person_id)), a = t.length !== e.person_ids.length || t.some((r) => !e.person_ids.includes(r));
    return l`<section class="object-list"><h3>${this._t("consent_authority")}</h3>
      <p class="hint">${this._t("authority_help")}</p>
      ${i.map((r) => l`<label><input type="checkbox"
        .checked=${t.includes(r.object_id)}
        @change=${(c) => this._setAuthorityPerson(r.object_id, c.target.checked)}>
        ${r.object_id}</label>`)}
      ${o.map((r) => l`<label>${this._t("grant_disposition", { id: r.reaction_id })}
        <select .value=${this._dispositionChoices[`${r.reaction_id}\0${r.granted_by}`] || ""}
          @change=${(c) => this._setDisposition(r, c.target.value)}>
          <option value="">${this._t("choose_disposition")}</option>
          <option value="retain_current_consent">${this._t("retain_current_consent")}</option>
          <option value="revoke_current_consent">${this._t("revoke_current_consent")}</option>
        </select></label>`)}
      <button ?disabled=${!a || We(
      e,
      t,
      this._dispositionChoices
    ) === null}
        @click=${() => this._prepareAction("stage_authority")}>
        ${this._t("stage_authority")}</button>
    </section>`;
  }
  _renderTodo() {
    let e = this._todo?.items || [];
    return l`<section class="object-list">${e.length ? l`<div class="cards">${e.map((t) => l`
      <article class="auto"><div class="hd"><span class="pill held">${this._t(
      "mode.authorized_awaiting_household_consent"
    )}</span><strong>${t.display_name}</strong></div>
        <div>${this._t("why.authorized_awaiting_household_consent")}</div>
        <div class="actions"><button class="primary" @click=${() => this._prepareAction("grant", t)}>
          ${this._t("grant_consent")}</button></div>
      </article>`)}</div>` : l`<p class="hint">${this._t("no_consent_requests")}</p>`}</section>`;
  }
  _renderActionDialog() {
    let e = this._pendingAction;
    return e ? l`<div class="dialog-backdrop"><section class="action-dialog" role="dialog"
      aria-modal="true" aria-label=${this._t("confirm_action")}>
      <h2>${this._t(`action.${e.action}`)}</h2>
      ${e.members ? l`<ul>${e.members.map((t) => l`<li>
        <strong>${t.display_name}</strong>:
        ${e.commands.some((i) => i.member.reaction_id === t.reaction_id) ? this._t(`consequence.${e.action}`, { name: t.display_name }) : l`<span>${this._t("group.not_applicable")}</span>`}
        ${e.results?.some((i) => i.reaction_id === t.reaction_id) ? l`<span role="status">${this._t(
      "group.action_result",
      {
        result: e.results.find((i) => i.reaction_id === t.reaction_id)?.outcome,
        code: e.results.find((i) => i.reaction_id === t.reaction_id)?.code || ""
      }
    )}</span>` : ""}
      </li>`)}</ul>` : l`<p>${this._t(
      `consequence.${e.action}`,
      { name: e.item?.display_name || "" }
    )}</p>`}
      ${this._actionError ? l`<p role="alert">${this._t(
      "action_rejected",
      { code: this._actionError }
    )}</p>` : ""}
      <div class="actions"><button ?disabled=${this._busyAction} @click=${() => {
      this._pendingAction = null;
    }}>
        ${this._t("cancel")}</button>
      ${e.results ? "" : l`<button class="primary" ?disabled=${this._busyAction}
        @click=${() => this._confirmAction()}>${this._t("confirm_action")}</button>`}</div>
    </section></div>` : "";
  }
  _renderAvatar() {
    let e = this._overview?.avatar;
    if (!e) return "";
    let t = Vt(e);
    return l`<picture class="avatar">
      <source srcset=${t.animated} media="(prefers-reduced-motion: no-preference)">
      <img src=${t.still} width="96" height="96" alt=${Kt(e, this._t.bind(this))}></picture>`;
  }
  render() {
    let e = bt(this._session, this._reachable), t = this._session?.roles || [], i = t.includes("administrator"), s = t.includes("resident"), o = i ? this._address.section : s && ["overview", "todo", "automations"].includes(this._address.section) ? this._address.section : "overview", a = ze(this.hass), r = e === "unreachable" ? null : yt(a, t, Je, this._session?.panel_bundle_id);
    if (e === "unreachable") return l`
      <main class="center" role="alert"><h1>${this._t("unreachable")}</h1>
        <button @click=${() => this._loadSession()}>${this._t("retry")}</button></main>`;
    let c = this._overview?.automations || [], _ = c.filter((d) => d.mode === "automatic").length, h = this._todo?.items?.length || 0;
    return l`<div class="app">
      <header>${this._renderAvatar()}<h1>${this._t("panel_title")}</h1>
        <div class="chips">
        ${["ok", "degraded", "error"].includes(a) ? l`<span class="chip ${a}"><span class="dot"></span>${this._t("status")}: ${this._t(`health_chip_${a}`)}</span>` : ""}
        ${i && c.length ? l`<span class="chip todo"><span class="dot"></span>${this._t(
      "chip_automations",
      { active: _, stopped: c.length - _ }
    )}</span>` : ""}
        ${s && h ? l`<span class="chip todo"><span class="dot"></span>${this._t(
      "chip_todo",
      { count: h }
    )}</span>` : ""}</div></header>
      ${i || s ? l`<nav role="tablist" aria-label=${this._t("panel_title")}>
        ${(i ? gt : ["overview", "todo", "automations"]).concat(i && s ? ["todo"] : []).map((d) => l`<button
          role="tab" class="tab" aria-selected=${o === d ? "true" : "false"}
          @click=${() => this._navigate(d, d === "system" ? "info" : void 0)}>${this._t(d)}</button>`)}</nav>` : ""}
      ${r ? l`<div class="banner" role="status">${this._t(r)}
        ${i && (r === "health_degraded" || r === "health_error_admin") ? l`
          ${this._healthSentences().map((d) => l`<p>${d}</p>`)}
          <a href="/heima/system/health" @click=${(d) => {
      d.preventDefault(), this._navigate("system", "health");
    }}>${this._t("system_health")}</a>` : ""}
        ${r === "panel_outdated" ? l`<button @click=${() => window.location.reload()}>
          ${this._t("reload_page")}</button>` : ""}</div>` : ""}
      ${i ? this._renderChanges() : ""}
      <div class="layout ${this._hasInspector(o, i) ? "" : "single-column"}"><main>
        <h2>${this._t(o)}</h2>
        ${this._actionError && !this._pendingAction ? l`<p role="alert">${this._t(
      "action_rejected",
      { code: this._actionError }
    )}</p>` : ""}
        ${i && this._setupActive && this._setupStep === o ? l`<div class="banner" role="status">${this._t(
      "setup_current",
      { step: this._t(o), order: Ge.indexOf(o) + 1 }
    )}</div>` : ""}
        ${o !== "system" && this._readError ? l`<p role="alert">${this._t("load_error")}
          <button @click=${() => this._loadPanelReads()}>${this._t("retry")}</button></p>` : ""}
        ${i && o === "system" ? l`
          <nav><button @click=${() => this._navigate("system", "health")}>${this._t("system_health")}</button>
            <button @click=${() => this._navigate("system", "info")}>${this._t("system_info")}</button></nav>
          ${this._address.type === "health" ? this._renderHealth() : this._renderInfo()}
          ${this._renderDiagnosticsDownload()}` : !i && e === "unconfigured" ? l`<div class="empty"><p>${this._t("unconfigured_public")}</p></div>` : o === "overview" ? l`
            ${i && this._setupStep ? l`<div class="empty"><p>${this._t("setup_intro")}</p>
              <p>${Ge.map((d) => this._t(d)).join(" \u2192 ")}</p>
              <button @click=${() => this._startSetup()}>${this._t("continue_setup")}</button></div>` : ""}
            ${this._renderAutomations(t)}` : o === "todo" ? this._renderTodo() : o === "automations" ? l`${this._renderAutomations(t)}
                ${i ? this._renderAdmin(o) : ""}` : o === "people" ? l`${this._renderAdmin(o)}${this._renderAuthority()}` : this._renderAdmin(o)}
      </main>${this._hasInspector(o, i) ? l`<aside>${this._renderInspector()}</aside>` : ""}</div>
      ${this._renderActionDialog()}
      ${this._toast ? l`<div class="toast" role="status">${this._toast}</div>` : ""}</div>`;
  }
  // Mockup tokens of D-I6-5 mapped onto HA theme variables; map-only tokens wait for the map.
  static styles = ve`
    :host { display:block; min-height:100%; color:var(--primary-text-color); background:var(--primary-background-color); font-family:var(--paper-font-body1_-_font-family, inherit); font-size:15px; line-height:1.45; }
    .app { max-width:1280px; margin:0 auto; padding:18px 16px 28px; display:flex; flex-direction:column; gap:14px; }
    header { display:flex; flex-wrap:wrap; align-items:center; gap:12px 18px; }
    h1 { font-size:1.9rem; font-weight:600; letter-spacing:.02em; text-transform:uppercase; margin:0; }
    h2 { font-size:1.35rem; font-weight:600; margin:0 0 12px; }
    h3 { font-size:.8rem; font-weight:600; letter-spacing:.08em; text-transform:uppercase; color:var(--secondary-text-color); margin:0 0 8px; }
    code, .saved-definition { font-family:var(--code-font-family, ui-monospace, monospace); font-size:.78rem; color:var(--secondary-text-color); overflow-wrap:anywhere; }
    .avatar img { display:block; width:96px; height:96px; border-radius:16px; object-fit:cover; }
    @media (max-width: 600px) { .avatar img { width:72px; height:72px; } }
    .chips { display:flex; flex-wrap:wrap; gap:8px; }
    .chip { display:inline-flex; align-items:center; gap:6px; padding:3px 10px; border-radius:999px; background:var(--card-background-color); border:1px solid var(--divider-color); font-size:.85rem; }
    .chip .dot { width:8px; height:8px; border-radius:50%; background:var(--success-color); }
    .chip.degraded .dot { background:var(--warning-color); } .chip.error .dot { background:var(--error-color); }
    .chip.todo .dot { background:var(--primary-color); }
    nav { display:flex; flex-wrap:wrap; gap:4px; border-bottom:1px solid var(--divider-color); }
    button { color:var(--primary-text-color); background:var(--card-background-color); border:1px solid var(--divider-color); border-radius:8px; padding:6px 12px; cursor:pointer; font:inherit; font-size:.87rem; font-weight:500; }
    button.primary { background:var(--primary-color); border-color:var(--primary-color); color:var(--text-primary-color, #fff); }
    .auto .actions button:first-child { background:var(--primary-color); border-color:var(--primary-color); color:var(--text-primary-color, #fff); }
    .change-summary { width:100%; text-align:left; }
    .goal-steps { margin-bottom:12px; } .goal-steps nav { margin-bottom:12px; }
    button:disabled { opacity:.45; cursor:default; }
    button:focus-visible { outline:2px solid var(--primary-color); outline-offset:2px; }
    nav .tab { border:0; border-radius:0; background:none; color:var(--secondary-text-color); font-size:.95rem; font-weight:600; letter-spacing:.06em; text-transform:uppercase; padding:8px 14px; border-bottom:3px solid transparent; margin-bottom:-1px; }
    nav .tab[aria-selected="true"] { color:var(--primary-text-color); border-bottom-color:var(--primary-color); }
    .layout { display:grid; grid-template-columns:minmax(0,1fr) 320px; gap:16px; align-items:start; }
    .layout.single-column { grid-template-columns:minmax(0,1fr); }
    main, aside { min-width:0; }
    aside, .empty, .object-list, .change-set, .suggestions { background:var(--card-background-color); border:1px solid var(--divider-color); border-radius:12px; padding:16px; }
    aside { position:sticky; top:0; max-height:100vh; overflow:auto; }
    .object-list { margin-bottom:14px; } .object-list button { margin:0 6px 6px 0; }
    .suggestions { margin-bottom:14px; } .suggestion-group { border-top:1px solid var(--divider-color); padding:10px 0; }
    .suggestion { display:flex; flex-wrap:wrap; align-items:center; gap:8px; margin:8px 0; }
    .suggestion strong { margin-right:auto; } .suggestion p { width:100%; margin:0; }
    .suggestion-toggle { margin:0 0 8px; } .suggestion-decision { display:flex; align-items:center; gap:6px; }
    .hint, aside > p, .empty p { color:var(--secondary-text-color); font-size:.87rem; margin:0 0 8px; }
    .banner { padding:10px 12px; border-left:3px solid var(--warning-color); border-radius:0 8px 8px 0; background:var(--card-background-color); }
    p[role=alert], div[role=alert] { padding:6px 10px; border-left:3px solid var(--error-color); border-radius:0 8px 8px 0; background:var(--card-background-color); font-size:.9rem; }
    .ok-item { padding:6px 10px; border-left:3px solid var(--success-color); border-radius:0 8px 8px 0; font-size:.9rem; margin:0; }
    .center { display:grid; place-content:center; text-align:center; min-height:60vh; gap:14px; }
    .cards { display:flex; flex-direction:column; gap:8px; }
    .auto { display:flex; flex-direction:column; gap:4px; padding:10px 12px; border:1px solid var(--divider-color); border-radius:10px; background:var(--primary-background-color); }
    .auto .hd { display:flex; align-items:center; gap:8px; }
    .auto .actions:empty { display:none; }
    .actions { display:flex; flex-wrap:wrap; gap:8px; justify-content:flex-end; margin-top:4px; }
    .pill { font-size:.7rem; font-weight:600; letter-spacing:.06em; text-transform:uppercase; padding:2px 7px; border-radius:999px; white-space:nowrap; border:1px solid transparent; }
    .pill.on { color:var(--primary-color); background:color-mix(in srgb, var(--primary-color) 16%, transparent); }
    .pill.held { color:var(--warning-color); border-color:var(--warning-color); }
    .pill.bad { color:var(--error-color); border-color:var(--error-color); }
    .pill.off { color:var(--secondary-text-color); background:var(--secondary-background-color); border-color:var(--divider-color); }
    .rows { list-style:none; margin:8px 0; padding:0; }
    .row { display:flex; flex-wrap:wrap; align-items:center; gap:6px 10px; padding:6px 0; border-bottom:1px solid var(--divider-color); }
    .row:last-child { border-bottom:0; } .row .nm { margin-right:auto; min-width:0; }
    label { display:block; margin:10px 0; font-size:.9rem; }
    input, select { box-sizing:border-box; width:100%; padding:7px; margin-top:4px; color:var(--primary-text-color); background:var(--primary-background-color); border:1px solid var(--divider-color); border-radius:6px; font:inherit; }
    input[type=checkbox] { width:auto; margin-right:8px; }
    fieldset { border:1px solid var(--divider-color); border-radius:8px; margin:12px 0; min-width:0; }
    legend { font-size:.9rem; } .array-item { border-bottom:1px solid var(--divider-color); padding-bottom:8px; }
    .field-error { display:block; color:var(--error-color); font-size:.8rem; margin-top:3px; }
    aside > button { margin:8px 8px 0 0; }
    .dialog-backdrop { position:fixed; inset:0; z-index:10; background:var(--mdc-dialog-scrim-color, rgba(0,0,0,.45)); display:grid; place-items:center; padding:16px; }
    .action-dialog { background:var(--card-background-color); border:1px solid var(--divider-color); border-radius:14px; padding:18px; width:min(420px,100%); box-sizing:border-box; display:flex; flex-direction:column; gap:14px; box-shadow:0 18px 50px rgba(0,0,0,.25); }
    .action-dialog h2, .action-dialog p { margin:0; }
    .toast { position:fixed; left:50%; bottom:18px; transform:translateX(-50%); z-index:11; max-width:calc(100% - 32px); padding:8px 14px; border-radius:8px; background:var(--primary-text-color); color:var(--card-background-color); font-size:.85rem; }
    .change-set .actions, .change-set > button { margin-top:8px; }
    .preview { display:grid; grid-template-columns:repeat(3,minmax(0,1fr)); gap:12px; margin-top:12px; }
    .preview section { padding:10px; border:1px solid var(--divider-color); border-radius:8px; overflow-wrap:anywhere; }
    .preview ul { padding-left:20px; }
    .saved-definition { white-space:pre-wrap; }
    @media(max-width:899px) { .layout, .preview { grid-template-columns:1fr; } aside { position:static; max-height:none; } }
  `;
};
customElements.define("heima-v3-panel", Ze);
/*! Bundled license information:

@lit/reactive-element/css-tag.js:
  (**
   * @license
   * Copyright 2019 Google LLC
   * SPDX-License-Identifier: BSD-3-Clause
   *)

@lit/reactive-element/reactive-element.js:
lit-html/lit-html.js:
lit-element/lit-element.js:
  (**
   * @license
   * Copyright 2017 Google LLC
   * SPDX-License-Identifier: BSD-3-Clause
   *)

lit-html/is-server.js:
  (**
   * @license
   * Copyright 2022 Google LLC
   * SPDX-License-Identifier: BSD-3-Clause
   *)
*/
