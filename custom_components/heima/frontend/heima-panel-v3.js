// node_modules/@lit/reactive-element/css-tag.js
var ae = globalThis, se = ae.ShadowRoot && (ae.ShadyCSS === void 0 || ae.ShadyCSS.nativeShadow) && "adoptedStyleSheets" in Document.prototype && "replace" in CSSStyleSheet.prototype, ge = Symbol(), Xe = /* @__PURE__ */ new WeakMap(), W = class {
  constructor(e, t, i) {
    if (this._$cssResult$ = !0, i !== ge) throw Error("CSSResult is not constructable. Use `unsafeCSS` or `css` instead.");
    this.cssText = e, this.t = t;
  }
  get styleSheet() {
    let e = this.o, t = this.t;
    if (se && e === void 0) {
      let i = t !== void 0 && t.length === 1;
      i && (e = Xe.get(t)), e === void 0 && ((this.o = e = new CSSStyleSheet()).replaceSync(this.cssText), i && Xe.set(t, e));
    }
    return e;
  }
  toString() {
    return this.cssText;
  }
}, et = (o) => new W(typeof o == "string" ? o : o + "", void 0, ge), be = (o, ...e) => {
  let t = o.length === 1 ? o[0] : e.reduce((i, a, s) => i + ((n) => {
    if (n._$cssResult$ === !0) return n.cssText;
    if (typeof n == "number") return n;
    throw Error("Value passed to 'css' function must be a 'css' function result: " + n + ". Use 'unsafeCSS' to pass non-literal values, but take care to ensure page security.");
  })(a) + o[s + 1], o[0]);
  return new W(t, o, ge);
}, tt = (o, e) => {
  if (se) o.adoptedStyleSheets = e.map((t) => t instanceof CSSStyleSheet ? t : t.styleSheet);
  else for (let t of e) {
    let i = document.createElement("style"), a = ae.litNonce;
    a !== void 0 && i.setAttribute("nonce", a), i.textContent = t.cssText, o.appendChild(i);
  }
}, ve = se ? (o) => o : (o) => o instanceof CSSStyleSheet ? ((e) => {
  let t = "";
  for (let i of e.cssRules) t += i.cssText;
  return et(t);
})(o) : o;

// node_modules/@lit/reactive-element/reactive-element.js
var { is: ei, defineProperty: ti, getOwnPropertyDescriptor: ii, getOwnPropertyNames: ai, getOwnPropertySymbols: si, getPrototypeOf: oi } = Object, oe = globalThis, it = oe.trustedTypes, ni = it ? it.emptyScript : "", ri = oe.reactiveElementPolyfillSupport, G = (o, e) => o, ye = { toAttribute(o, e) {
  switch (e) {
    case Boolean:
      o = o ? ni : null;
      break;
    case Object:
    case Array:
      o = o == null ? o : JSON.stringify(o);
  }
  return o;
}, fromAttribute(o, e) {
  let t = o;
  switch (e) {
    case Boolean:
      t = o !== null;
      break;
    case Number:
      t = o === null ? null : Number(o);
      break;
    case Object:
    case Array:
      try {
        t = JSON.parse(o);
      } catch {
        t = null;
      }
  }
  return t;
} }, st = (o, e) => !ei(o, e), at = { attribute: !0, type: String, converter: ye, reflect: !1, useDefault: !1, hasChanged: st };
Symbol.metadata ??= Symbol("metadata"), oe.litPropertyMetadata ??= /* @__PURE__ */ new WeakMap();
var C = class extends HTMLElement {
  static addInitializer(e) {
    this._$Ei(), (this.l ??= []).push(e);
  }
  static get observedAttributes() {
    return this.finalize(), this._$Eh && [...this._$Eh.keys()];
  }
  static createProperty(e, t = at) {
    if (t.state && (t.attribute = !1), this._$Ei(), this.prototype.hasOwnProperty(e) && ((t = Object.create(t)).wrapped = !0), this.elementProperties.set(e, t), !t.noAccessor) {
      let i = Symbol(), a = this.getPropertyDescriptor(e, i, t);
      a !== void 0 && ti(this.prototype, e, a);
    }
  }
  static getPropertyDescriptor(e, t, i) {
    let { get: a, set: s } = ii(this.prototype, e) ?? { get() {
      return this[t];
    }, set(n) {
      this[t] = n;
    } };
    return { get: a, set(n) {
      let l = a?.call(this);
      s?.call(this, n), this.requestUpdate(e, l, i);
    }, configurable: !0, enumerable: !0 };
  }
  static getPropertyOptions(e) {
    return this.elementProperties.get(e) ?? at;
  }
  static _$Ei() {
    if (this.hasOwnProperty(G("elementProperties"))) return;
    let e = oi(this);
    e.finalize(), e.l !== void 0 && (this.l = [...e.l]), this.elementProperties = new Map(e.elementProperties);
  }
  static finalize() {
    if (this.hasOwnProperty(G("finalized"))) return;
    if (this.finalized = !0, this._$Ei(), this.hasOwnProperty(G("properties"))) {
      let t = this.properties, i = [...ai(t), ...si(t)];
      for (let a of i) this.createProperty(a, t[a]);
    }
    let e = this[Symbol.metadata];
    if (e !== null) {
      let t = litPropertyMetadata.get(e);
      if (t !== void 0) for (let [i, a] of t) this.elementProperties.set(i, a);
    }
    this._$Eh = /* @__PURE__ */ new Map();
    for (let [t, i] of this.elementProperties) {
      let a = this._$Eu(t, i);
      a !== void 0 && this._$Eh.set(a, t);
    }
    this.elementStyles = this.finalizeStyles(this.styles);
  }
  static finalizeStyles(e) {
    let t = [];
    if (Array.isArray(e)) {
      let i = new Set(e.flat(1 / 0).reverse());
      for (let a of i) t.unshift(ve(a));
    } else e !== void 0 && t.push(ve(e));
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
    return tt(e, this.constructor.elementStyles), e;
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
    let i = this.constructor.elementProperties.get(e), a = this.constructor._$Eu(e, i);
    if (a !== void 0 && i.reflect === !0) {
      let s = (i.converter?.toAttribute !== void 0 ? i.converter : ye).toAttribute(t, i.type);
      this._$Em = e, s == null ? this.removeAttribute(a) : this.setAttribute(a, s), this._$Em = null;
    }
  }
  _$AK(e, t) {
    let i = this.constructor, a = i._$Eh.get(e);
    if (a !== void 0 && this._$Em !== a) {
      let s = i.getPropertyOptions(a), n = typeof s.converter == "function" ? { fromAttribute: s.converter } : s.converter?.fromAttribute !== void 0 ? s.converter : ye;
      this._$Em = a;
      let l = n.fromAttribute(t, s.type);
      this[a] = l ?? this._$Ej?.get(a) ?? l, this._$Em = null;
    }
  }
  requestUpdate(e, t, i, a = !1, s) {
    if (e !== void 0) {
      let n = this.constructor;
      if (a === !1 && (s = this[e]), i ??= n.getPropertyOptions(e), !((i.hasChanged ?? st)(s, t) || i.useDefault && i.reflect && s === this._$Ej?.get(e) && !this.hasAttribute(n._$Eu(e, i)))) return;
      this.C(e, t, i);
    }
    this.isUpdatePending === !1 && (this._$ES = this._$EP());
  }
  C(e, t, { useDefault: i, reflect: a, wrapped: s }, n) {
    i && !(this._$Ej ??= /* @__PURE__ */ new Map()).has(e) && (this._$Ej.set(e, n ?? t ?? this[e]), s !== !0 || n !== void 0) || (this._$AL.has(e) || (this.hasUpdated || i || (t = void 0), this._$AL.set(e, t)), a === !0 && this._$Em !== e && (this._$Eq ??= /* @__PURE__ */ new Set()).add(e));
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
        for (let [a, s] of this._$Ep) this[a] = s;
        this._$Ep = void 0;
      }
      let i = this.constructor.elementProperties;
      if (i.size > 0) for (let [a, s] of i) {
        let { wrapped: n } = s, l = this[a];
        n !== !0 || this._$AL.has(a) || l === void 0 || this.C(a, void 0, s, l);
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
C.elementStyles = [], C.shadowRootOptions = { mode: "open" }, C[G("elementProperties")] = /* @__PURE__ */ new Map(), C[G("finalized")] = /* @__PURE__ */ new Map(), ri?.({ ReactiveElement: C }), (oe.reactiveElementVersions ??= []).push("2.1.2");

// node_modules/lit-html/lit-html.js
var je = globalThis, ot = (o) => o, ne = je.trustedTypes, nt = ne ? ne.createPolicy("lit-html", { createHTML: (o) => o }) : void 0, ht = "$lit$", E = `lit$${Math.random().toFixed(9).slice(2)}$`, ut = "?" + E, li = `<${ut}>`, R = document, K = () => R.createComment(""), Q = (o) => o === null || typeof o != "object" && typeof o != "function", Ce = Array.isArray, ci = (o) => Ce(o) || typeof o?.[Symbol.iterator] == "function", $e = `[ \t\n\f\r]`, V = /<(?:(!--|\/[^a-zA-Z])|(\/?[a-zA-Z][^>\s]*)|(\/?$))/g, rt = /-->/g, lt = />/g, N = RegExp(`>|${$e}(?:([^\\s"'>=/]+)(${$e}*=${$e}*(?:[^ \t\n\f\r"'\`<>=]|("|')|))|$)`, "g"), ct = /'/g, dt = /"/g, pt = /^(?:script|style|textarea|title)$/i, Ee = (o) => (e, ...t) => ({ _$litType$: o, strings: e, values: t }), c = Ee(1), Ci = Ee(2), Ei = Ee(3), F = Symbol.for("lit-noChange"), y = Symbol.for("lit-nothing"), _t = /* @__PURE__ */ new WeakMap(), z = R.createTreeWalker(R, 129);
function ft(o, e) {
  if (!Ce(o) || !o.hasOwnProperty("raw")) throw Error("invalid template strings array");
  return nt !== void 0 ? nt.createHTML(e) : e;
}
var di = (o, e) => {
  let t = o.length - 1, i = [], a, s = e === 2 ? "<svg>" : e === 3 ? "<math>" : "", n = V;
  for (let l = 0; l < t; l++) {
    let r = o[l], d, h, _ = -1, u = 0;
    for (; u < r.length && (n.lastIndex = u, h = n.exec(r), h !== null); ) u = n.lastIndex, n === V ? h[1] === "!--" ? n = rt : h[1] !== void 0 ? n = lt : h[2] !== void 0 ? (pt.test(h[2]) && (a = RegExp("</" + h[2], "g")), n = N) : h[3] !== void 0 && (n = N) : n === N ? h[0] === ">" ? (n = a ?? V, _ = -1) : h[1] === void 0 ? _ = -2 : (_ = n.lastIndex - h[2].length, d = h[1], n = h[3] === void 0 ? N : h[3] === '"' ? dt : ct) : n === dt || n === ct ? n = N : n === rt || n === lt ? n = V : (n = N, a = void 0);
    let p = n === N && o[l + 1].startsWith("/>") ? " " : "";
    s += n === V ? r + li : _ >= 0 ? (i.push(d), r.slice(0, _) + ht + r.slice(_) + E + p) : r + E + (_ === -2 ? l : p);
  }
  return [ft(o, s + (o[t] || "<?>") + (e === 2 ? "</svg>" : e === 3 ? "</math>" : "")), i];
}, J = class o {
  constructor({ strings: e, _$litType$: t }, i) {
    let a;
    this.parts = [];
    let s = 0, n = 0, l = e.length - 1, r = this.parts, [d, h] = di(e, t);
    if (this.el = o.createElement(d, i), z.currentNode = this.el.content, t === 2 || t === 3) {
      let _ = this.el.content.firstChild;
      _.replaceWith(..._.childNodes);
    }
    for (; (a = z.nextNode()) !== null && r.length < l; ) {
      if (a.nodeType === 1) {
        if (a.hasAttributes()) for (let _ of a.getAttributeNames()) if (_.endsWith(ht)) {
          let u = h[n++], p = a.getAttribute(_).split(E), m = /([.?@])?(.*)/.exec(u);
          r.push({ type: 1, index: s, name: m[2], strings: p, ctor: m[1] === "." ? ke : m[1] === "?" ? Se : m[1] === "@" ? Ae : H }), a.removeAttribute(_);
        } else _.startsWith(E) && (r.push({ type: 6, index: s }), a.removeAttribute(_));
        if (pt.test(a.tagName)) {
          let _ = a.textContent.split(E), u = _.length - 1;
          if (u > 0) {
            a.textContent = ne ? ne.emptyScript : "";
            for (let p = 0; p < u; p++) a.append(_[p], K()), z.nextNode(), r.push({ type: 2, index: ++s });
            a.append(_[u], K());
          }
        }
      } else if (a.nodeType === 8) if (a.data === ut) r.push({ type: 2, index: s });
      else {
        let _ = -1;
        for (; (_ = a.data.indexOf(E, _ + 1)) !== -1; ) r.push({ type: 7, index: s }), _ += E.length - 1;
      }
      s++;
    }
  }
  static createElement(e, t) {
    let i = R.createElement("template");
    return i.innerHTML = e, i;
  }
};
function B(o, e, t = o, i) {
  if (e === F) return e;
  let a = i !== void 0 ? t._$Co?.[i] : t._$Cl, s = Q(e) ? void 0 : e._$litDirective$;
  return a?.constructor !== s && (a?._$AO?.(!1), s === void 0 ? a = void 0 : (a = new s(o), a._$AT(o, t, i)), i !== void 0 ? (t._$Co ??= [])[i] = a : t._$Cl = a), a !== void 0 && (e = B(o, a._$AS(o, e.values), a, i)), e;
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
    let { el: { content: t }, parts: i } = this._$AD, a = (e?.creationScope ?? R).importNode(t, !0);
    z.currentNode = a;
    let s = z.nextNode(), n = 0, l = 0, r = i[0];
    for (; r !== void 0; ) {
      if (n === r.index) {
        let d;
        r.type === 2 ? d = new Z(s, s.nextSibling, this, e) : r.type === 1 ? d = new r.ctor(s, r.name, r.strings, this, e) : r.type === 6 && (d = new xe(s, this, e)), this._$AV.push(d), r = i[++l];
      }
      n !== r?.index && (s = z.nextNode(), n++);
    }
    return z.currentNode = R, a;
  }
  p(e) {
    let t = 0;
    for (let i of this._$AV) i !== void 0 && (i.strings !== void 0 ? (i._$AI(e, i, t), t += i.strings.length - 2) : i._$AI(e[t])), t++;
  }
}, Z = class o {
  get _$AU() {
    return this._$AM?._$AU ?? this._$Cv;
  }
  constructor(e, t, i, a) {
    this.type = 2, this._$AH = y, this._$AN = void 0, this._$AA = e, this._$AB = t, this._$AM = i, this.options = a, this._$Cv = a?.isConnected ?? !0;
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
    e = B(this, e, t), Q(e) ? e === y || e == null || e === "" ? (this._$AH !== y && this._$AR(), this._$AH = y) : e !== this._$AH && e !== F && this._(e) : e._$litType$ !== void 0 ? this.$(e) : e.nodeType !== void 0 ? this.T(e) : ci(e) ? this.k(e) : this._(e);
  }
  O(e) {
    return this._$AA.parentNode.insertBefore(e, this._$AB);
  }
  T(e) {
    this._$AH !== e && (this._$AR(), this._$AH = this.O(e));
  }
  _(e) {
    this._$AH !== y && Q(this._$AH) ? this._$AA.nextSibling.data = e : this.T(R.createTextNode(e)), this._$AH = e;
  }
  $(e) {
    let { values: t, _$litType$: i } = e, a = typeof i == "number" ? this._$AC(e) : (i.el === void 0 && (i.el = J.createElement(ft(i.h, i.h[0]), this.options)), i);
    if (this._$AH?._$AD === a) this._$AH.p(t);
    else {
      let s = new we(a, this), n = s.u(this.options);
      s.p(t), this.T(n), this._$AH = s;
    }
  }
  _$AC(e) {
    let t = _t.get(e.strings);
    return t === void 0 && _t.set(e.strings, t = new J(e)), t;
  }
  k(e) {
    Ce(this._$AH) || (this._$AH = [], this._$AR());
    let t = this._$AH, i, a = 0;
    for (let s of e) a === t.length ? t.push(i = new o(this.O(K()), this.O(K()), this, this.options)) : i = t[a], i._$AI(s), a++;
    a < t.length && (this._$AR(i && i._$AB.nextSibling, a), t.length = a);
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
}, H = class {
  get tagName() {
    return this.element.tagName;
  }
  get _$AU() {
    return this._$AM._$AU;
  }
  constructor(e, t, i, a, s) {
    this.type = 1, this._$AH = y, this._$AN = void 0, this.element = e, this.name = t, this._$AM = a, this.options = s, i.length > 2 || i[0] !== "" || i[1] !== "" ? (this._$AH = Array(i.length - 1).fill(new String()), this.strings = i) : this._$AH = y;
  }
  _$AI(e, t = this, i, a) {
    let s = this.strings, n = !1;
    if (s === void 0) e = B(this, e, t, 0), n = !Q(e) || e !== this._$AH && e !== F, n && (this._$AH = e);
    else {
      let l = e, r, d;
      for (e = s[0], r = 0; r < s.length - 1; r++) d = B(this, l[i + r], t, r), d === F && (d = this._$AH[r]), n ||= !Q(d) || d !== this._$AH[r], d === y ? e = y : e !== y && (e += (d ?? "") + s[r + 1]), this._$AH[r] = d;
    }
    n && !a && this.j(e);
  }
  j(e) {
    e === y ? this.element.removeAttribute(this.name) : this.element.setAttribute(this.name, e ?? "");
  }
}, ke = class extends H {
  constructor() {
    super(...arguments), this.type = 3;
  }
  j(e) {
    this.element[this.name] = e === y ? void 0 : e;
  }
}, Se = class extends H {
  constructor() {
    super(...arguments), this.type = 4;
  }
  j(e) {
    this.element.toggleAttribute(this.name, !!e && e !== y);
  }
}, Ae = class extends H {
  constructor(e, t, i, a, s) {
    super(e, t, i, a, s), this.type = 5;
  }
  _$AI(e, t = this) {
    if ((e = B(this, e, t, 0) ?? y) === F) return;
    let i = this._$AH, a = e === y && i !== y || e.capture !== i.capture || e.once !== i.once || e.passive !== i.passive, s = e !== y && (i === y || a);
    a && this.element.removeEventListener(this.name, this, i), s && this.element.addEventListener(this.name, this, e), this._$AH = e;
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
    B(this, e);
  }
};
var _i = je.litHtmlPolyfillSupport;
_i?.(J, Z), (je.litHtmlVersions ??= []).push("3.3.3");
var mt = (o, e, t) => {
  let i = t?.renderBefore ?? e, a = i._$litPart$;
  if (a === void 0) {
    let s = t?.renderBefore ?? null;
    i._$litPart$ = a = new Z(e.insertBefore(K(), s), s, void 0, t ?? {});
  }
  return a._$AI(o), a;
};

// node_modules/lit-element/lit-element.js
var De = globalThis, D = class extends C {
  constructor() {
    super(...arguments), this.renderOptions = { host: this }, this._$Do = void 0;
  }
  createRenderRoot() {
    let e = super.createRenderRoot();
    return this.renderOptions.renderBefore ??= e.firstChild, e;
  }
  update(e) {
    let t = this.render();
    this.hasUpdated || (this.renderOptions.isConnected = this.isConnected), super.update(e), this._$Do = mt(t, this.renderRoot, this.renderOptions);
  }
  connectedCallback() {
    super.connectedCallback(), this._$Do?.setConnected(!0);
  }
  disconnectedCallback() {
    super.disconnectedCallback(), this._$Do?.setConnected(!1);
  }
  render() {
    return F;
  }
};
D._$litElement$ = !0, D.finalized = !0, De.litElementHydrateSupport?.({ LitElement: D });
var hi = De.litElementPolyfillSupport;
hi?.({ LitElement: D });
(De.litElementVersions ??= []).push("4.2.2");

// frontend/locales/en.json
var re = {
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
  system_guard_profiles: "Guard profiles",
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
  goal_step_counter: "Step {step} of {total}",
  goal_which: "Which {step}?",
  goal_use_this: "Use this {step}",
  goal_use_selection: "Use selection ({count})",
  goal_back: "Back",
  change: "Change",
  "choice.channel_kind.light": "Light",
  goal_step_need: "Device {count}",
  goal_need_presence_sensor: "Presence sensor",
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
  "group.choice": "How should these members act?",
  "group.together": "Together \u2014 one all-or-nothing automation; a held member blocks the others",
  "group.each": "Each on its own",
  "group.automatic_notice": "{count} automations will be created, one per {member}",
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
var gt = {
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
  system_guard_profiles: "Profili di guardia",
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
  goal_step_counter: "Passo {step} di {total}",
  goal_which: "Quale {step}?",
  goal_use_this: "Usa questa {step}",
  goal_use_selection: "Usa la selezione ({count})",
  goal_back: "Indietro",
  change: "Cambia",
  "choice.channel_kind.light": "Luce",
  goal_step_need: "Dispositivo {count}",
  goal_need_presence_sensor: "Sensore di presenza",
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
  "group.choice": "Come devono agire questi membri?",
  "group.together": "Insieme \u2014 un'unica automazione; un membro bloccato blocca gli altri",
  "group.each": "Ognuna per conto suo",
  "group.automatic_notice": "Saranno create {count} automazioni, una per {member}",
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
var I = Object.freeze({
  overview: {},
  todo: {},
  house: { room: !0, opening: !0, zone: !0, map: !1 },
  devices: { sensor: !0, actuator: !0, fusion_rule: !0, actuator_defaults: !0 },
  people: { person: !0, consent_authority: !1 },
  automations: { reaction: !0, proposal: !0 },
  notifications: { recipient: !0 },
  system: { info: !1, health: !1, guard_profile: !0 }
}), bt = Object.freeze(Object.keys(I).filter((o) => o !== "todo"));
function le(o) {
  let e;
  try {
    e = new URL(o, "http://heima.local");
  } catch {
    return { section: "overview" };
  }
  let t = e.pathname.split("/").filter(Boolean);
  if (t[0] !== "heima" || t.length > 4 || !Object.hasOwn(I, t[1])) return { section: "overview" };
  let i = t[1];
  if (t.length === 2) return { section: i };
  let a = t[2];
  if (!Object.hasOwn(I[i], a)) return { section: "overview" };
  if (t.length === 3) return { section: i, type: a };
  if (!I[i][a]) return { section: "overview" };
  let s;
  try {
    s = decodeURIComponent(t[3]);
  } catch {
    return { section: "overview" };
  }
  return s ? { section: i, type: a, id: s } : { section: "overview" };
}
function vt(o, e, t) {
  return Object.hasOwn(I, o) ? e === void 0 ? `/heima/${o}` : Object.hasOwn(I[o], e) ? t === void 0 ? `/heima/${o}/${e}` : !I[o][e] || !t ? "/heima/overview" : `/heima/${o}/${e}/${encodeURIComponent(t)}` : "/heima/overview" : "/heima/overview";
}

// frontend/src/state.js
function yt(o, e) {
  return e ? o.composed_generation_id === null ? "unconfigured" : "ready" : "unreachable";
}
function $t(o, e, t, i) {
  return o === "error" ? e.includes("administrator") ? "health_error_admin" : "health_error_public" : t && i && t !== i ? "panel_outdated" : o === "degraded" && e.includes("administrator") ? "health_degraded" : null;
}
function Pe(o) {
  let e = Object.entries(o?.entities || {}).find(
    ([, i]) => i.platform === "heima" && i.translation_key === "health"
  ), t = e?.[1].entity_id || e?.[0];
  return t ? o?.states?.[t]?.state : void 0;
}

// frontend/src/suggestions.js
function fi(o) {
  return o.object_kind === "room" || o.object_kind === "zone" ? "house" : o.object_kind === "person" ? "people" : "devices";
}
function wt(o, e, t = /* @__PURE__ */ new Set()) {
  let i = o.filter((l) => fi(l) === e), a = /* @__PURE__ */ new Map(), s = (l, r) => {
    a.has(l) || a.set(l, /* @__PURE__ */ new Map()), a.get(l).set(`${r.key.source}\0${r.key.source_id}`, r);
  };
  for (let l of i) {
    let r = ["discovery_entity", "actuator_entity", "device_sibling"].includes(l.key.source), d = e === "devices" && r ? l.room_id ? `room:${l.room_id}` : "no-room" : l.key.source === "actuator_entity" && l.grouping_key ? `actuator:${l.grouping_key}` : l.key.source === "device_sibling" && l.device_id ? `device:${l.device_id}` : l.suggested_location?.room_id ? `room:${l.suggested_location.room_id}:${l.object_kind}` : l.object_kind === "room" && l.key.source === "ha_area" ? "rooms:areas" : `single:${l.key.source}:${l.key.source_id}`;
    s(d, l), e === "devices" && l.device_id && t.has(l.device_id) && s(`device:${l.device_id}`, l);
  }
  let n = [...a.entries()];
  return e === "devices" && n.sort(([l], [r]) => {
    let d = (h) => h === "no-room" ? 1 : h.startsWith("room:") ? 0 : 2;
    return d(l) - d(r) || l.localeCompare(r);
  }), n.map(([l, r]) => ({ key: l, items: [...r.values()] }));
}
function ce(o, e) {
  return o.some((t) => t === e || t === "/" || e.startsWith(`${t}/`) || t.startsWith(`${e}/`));
}
function de(o) {
  return structuredClone(o.definition);
}
function _e(o, e) {
  let t = {
    room: "room_id",
    zone: "zone_id",
    sensor: "sensor_id",
    actuator: "actuator_id",
    person: "ha_person_id"
  }, i = o.definition[t[o.object_kind]];
  return e.some((a) => a.object_kind === o.object_kind && (a.object_id === i || o.object_kind === "actuator" && a.payload?.entity_id === o.definition.entity_id || o.object_kind === "sensor" && JSON.stringify(a.payload?.binding) === JSON.stringify(o.definition.binding)));
}
function Y(o, e) {
  if (!e.has(o))
    return e.add(o), o;
  let t = 2;
  for (; e.has(`${o}_${t}`); ) t += 1;
  let i = `${o}_${t}`;
  return e.add(i), i;
}
function O(o, e, t, i = !1, a = !1, s = void 0) {
  let n = e.where?.room_id, l = e.where?.scope;
  if (i) return e;
  let r = structuredClone(e);
  if (o.object_kind === "actuator" && n) {
    let d = o.definition.channels?.[0]?.channel_kind;
    d && (r.actuator_id = Y(`${n}_${d}`, t));
  } else if (o.object_kind === "sensor") {
    let d = o.template_id?.startsWith("layer2.environmental."), h = d ? o.template_id.split(".").at(-1) : s === void 0 ? o.definition.fact_type?.split(".")[2] : s;
    if (!h) return r;
    if (n || d && l === "casa") {
      let _ = Y(n ? `${n}_${h}` : `outdoor_${h}`, t);
      r.sensor_id = _, a || (r.fact_type = d ? `${n ? "room_signal" : "external"}.${h}.${_}` : `occupancy.evidence.${h}.${_}`), !d && o.definition.correlation_group?.startsWith("sensor:") && (r.correlation_group = `sensor:${_}`);
    }
  }
  return r;
}
function kt(o, e, t = /* @__PURE__ */ new Set()) {
  let i = new Set(t);
  return o.map((a) => {
    let s = de(a);
    if (s.where = structuredClone(e.where), s.hold_duration = structuredClone(e.hold_duration), s.channels = structuredClone(e.channels), s.where?.room_id !== a.definition.where?.room_id) {
      let n = s.channels?.[0]?.channel_kind || a.definition.channels?.[0]?.channel_kind;
      n && s.where?.room_id && (s.actuator_id = Y(`${s.where.room_id}_${n}`, i));
    }
    return {
      owner_layer: "layer2",
      object_kind: "actuator",
      object_id: s.actuator_id,
      operation: "add",
      expected_fingerprint: null,
      payload: s
    };
  });
}
function Ne(o, e = /* @__PURE__ */ new Set()) {
  let t = new Set(e);
  return o.flatMap((i) => i.rows.map((a) => {
    let s = O(
      a.suggestion,
      { ...structuredClone(a.payload), where: structuredClone(i.where) },
      t,
      !1,
      !1,
      i.kind === "evidence" ? a.kind || a.suggestion.definition.fact_type?.split(".")[2] : void 0
    );
    return {
      owner_layer: "layer2",
      object_kind: "sensor",
      object_id: s.sensor_id,
      operation: "add",
      expected_fingerprint: null,
      payload: s
    };
  }));
}

// frontend/src/forms.js
var Re = Object.freeze({
  house: ["room", "zone"],
  devices: ["sensor", "actuator", "fusion_rule", "actuator_defaults"],
  people: ["person"],
  automations: ["reaction", "sensor", "fusion_rule"],
  system: ["guard_profile"],
  notifications: ["recipient"]
});
function At(o) {
  let e = o.canonical_descriptor_configuration || {}, t = [
    ...Object.entries(o).filter(([a]) => a !== "canonical_descriptor_configuration").map(([a, s]) => [a, s, `/${a}`]),
    ...Object.entries(e).map(([a, s]) => [a, s, `/canonical_descriptor_configuration/${a}`])
  ], i = /* @__PURE__ */ new Set([
    "/display_name",
    "/subject",
    "/canonical_descriptor_configuration/trigger",
    "/canonical_descriptor_configuration/bundle"
  ]);
  return {
    visible: t.filter(([, , a]) => i.has(a)),
    advanced: t.filter(([, , a]) => !i.has(a))
  };
}
var St = Object.freeze({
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
]), Fe = Object.freeze([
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
function Ie(o) {
  return o === "recipient" ? "layer6" : o === "reaction" || o === "guard_profile" ? "layer5" : "layer2";
}
var ze = "numeric.hysteresis_condition.v1", gi = "physical_evidence.weighted_evidence", Ki = Object.freeze({ sensor: ["numeric"], fusion_rule: ["hysteresis"] });
function he(o) {
  if (o.default !== null && o.default !== void 0) {
    let e = structuredClone(o.default);
    if (o.widget === "list" && o.length !== null && o.length !== void 0) {
      for (; e.length < o.length; ) e.push(ee(o.item_fields || []));
      e.length = o.length;
    }
    return e;
  }
  if (o.widget === "object") return Object.fromEntries((o.item_fields || []).filter((e) => e.field_path).map((e) => [e.field_path.slice(1), he(e)]));
  if (o.widget === "list") {
    let e = Array.isArray(o.default) ? structuredClone(o.default) : [];
    if (o.length !== null && o.length !== void 0) {
      for (; e.length < o.length; ) e.push(ee(o.item_fields || []));
      e.length = o.length;
    }
    return e;
  }
  return o.widget === "map" ? {} : o.widget === "text" ? o.required_decision ? "" : null : o.default ?? null;
}
function ie(o) {
  return Object.fromEntries(o.fields.map((e) => [e.field_path.slice(1), he(e)]));
}
function ee(o) {
  let e = o.find((t) => t.field_path === "");
  return e ? he(e) : Object.fromEntries(o.map((t) => [t.field_path.slice(1), he(t)]));
}
function Oe(o, e) {
  return (o.variants || []).find((t) => Object.keys(t.match || {}).length ? Object.entries(t.match).every(([i, a]) => (i.startsWith("/") ? i.slice(1).split("/").reduce((n, l) => n?.[l.replaceAll("~1", "/").replaceAll("~0", "~")], e) : e?.[i]) === a) : t.variant === "null" ? e === null : e == null ? !1 : t.widget === "object" || t.widget === "duration" ? typeof e == "object" && !Array.isArray(e) : t.widget === "list" ? Array.isArray(e) : t.widget === "text" ? typeof e == "string" : t.widget === "number" ? typeof e == "number" : t.widget === "boolean" ? typeof e == "boolean" : !1) || null;
}
function A(o) {
  return Array.isArray(o) ? `[${o.map(A).join(",")}]` : o !== null && typeof o == "object" ? `{${Object.keys(o).sort().map((e) => `${JSON.stringify(e)}:${A(o[e])}`).join(",")}}` : JSON.stringify(o);
}
function xt(o, e, t = {}, i = []) {
  let a = /* @__PURE__ */ new Set();
  if (o.reference === "state_producer")
    for (let h of i.filter((_) => ["remove", "replace"].includes(_.operation) && ["sensor", "fusion_rule"].includes(_.object_kind))) {
      let u = (t[h.object_kind] || []).find((m) => m.object_id === h.object_id)?.definition;
      if (!u) continue;
      let p = h.object_kind === "sensor" ? u.fact_type : u.produces;
      a.add(A(o.choice_values ? { fact_type: p, where: u.where } : p));
    }
  let s = (o.choices || []).map((h, _) => ({
    choice: h,
    fields: o.choice_values?.[_]
  })).filter(({ choice: h, fields: _ }) => !a.has(
    A(o.choice_values ? { fact_type: _?.["/fact_type"], where: _?.["/where"] } : h)
  )), n = s.map((h) => h.choice), l = s.map((h) => h.fields), r = (h, _ = null) => {
    n.includes(h) || (n.push(h), o.choice_values && l.push(_));
  };
  if (o.reference === "state_producer")
    for (let h of i.filter((_) => ["add", "replace"].includes(_.operation) && ["sensor", "fusion_rule"].includes(_.object_kind))) {
      let _ = h.payload || {};
      if (o.requirement && !bi(h.object_kind, _, o.requirement)) continue;
      let u = h.object_kind === "sensor" ? _.fact_type : _.produces;
      if (u) {
        if (!o.choice_values) r(u);
        else if (_.where) {
          let p = { fact_type: u, where: _.where, previous_cycle: !1 };
          r(A(p), {
            "/fact_type": u,
            "/where": _.where,
            "/previous_cycle": !1
          });
        }
      }
    }
  else if (o.reference)
    for (let h of i.filter((_) => _.operation === "add" && _.object_kind === o.reference))
      r(h.object_id);
  let d = o.choice_values ? e == null ? "" : A(e) : e;
  return d != null && d !== "" && r(d, o.choice_values ? {
    "/fact_type": e.fact_type,
    "/where": e.where,
    "/previous_cycle": e.previous_cycle
  } : null), { choices: n, values: o.choice_values ? l : null, selected: d ?? "" };
}
function x(o, e = {}, t = []) {
  let i = new Map((e[o] || []).map((a) => [
    a.object_id,
    { id: a.object_id, definition: a.definition }
  ]));
  for (let a of t.filter((s) => s.object_kind === o))
    a.operation === "remove" ? i.delete(a.object_id) : (a.operation === "add" || a.operation === "replace") && i.set(a.object_id, { id: a.object_id, definition: a.payload });
  return [...i.values()];
}
function jt(o, e = {}, t = []) {
  return o?.scope === "room" ? [o.room_id] : o?.scope === "zone" ? x("zone", e, t).find((i) => i.id === o.zone_id)?.definition?.room_ids || [] : o?.scope === "casa" ? x("room", e, t).map((i) => i.id) : [];
}
function qe(o, e, t, i = {}, a = [], s = () => "") {
  let n = t?.member_channel_pairs?.[o.action_intent] || [], l = new Set(jt(e, i, a)), r = x("actuator", i, a).flatMap((d) => {
    if (d.definition?.where?.scope !== "room" || e?.scope !== "casa" && !l.has(d.definition.where.room_id)) return [];
    let h = d.definition.channels || [];
    return h.filter((_) => n.some((u) => u.channel_kind === _.channel_kind && u.actuation_adapter_id === _.actuation_adapter_id)).map((_) => ({
      actuator_id: d.id,
      controlled_channel: _.controlled_channel,
      label: `${d.definition.display_name || s(d.definition.entity_id) || d.id}${h.length > 1 ? ` \xB7 ${_.controlled_channel}` : ""}`
    }));
  });
  if (o.actuator_id && !r.some((d) => d.actuator_id === o.actuator_id && d.controlled_channel === o.controlled_channel)) {
    let d = x("actuator", i, a).find((h) => h.id === o.actuator_id)?.definition;
    r.push({
      actuator_id: o.actuator_id,
      controlled_channel: o.controlled_channel,
      label: `${d?.display_name || s(d?.entity_id) || o.actuator_id}${(d?.channels?.length || 0) > 1 ? ` \xB7 ${o.controlled_channel}` : ""}`
    });
  }
  return r;
}
function Te(o, e, t, i, a, s = {}, n = []) {
  let l = t?.member_channel_pairs?.[o.action_intent] || [], r = new Set(l.map((_) => _.actuation_adapter_id)), d = new Set(jt(e, s, n)), h = (_) => _?.startsWith("layer2.channel.") && r.has(_.slice(15));
  return {
    suggestions: i.filter((_) => _.key?.source === "actuator_entity" && d.has(_.room_id) && h(_.template_id) && !_e(_, n)),
    templates: Ct(o, t, a).filter((_) => _.question)
  };
}
function Ct(o, e, t) {
  let i = new Set((e?.member_channel_pairs?.[o.action_intent] || []).map((a) => a.actuation_adapter_id));
  return (t || []).filter((a) => a.template_id?.startsWith("layer2.channel.") && i.has(a.template_id.slice(15)));
}
function Et(o, e, t, i, a) {
  return Ct(o, e, t).find(({ picker: s = {} }) => (!s.domains?.length || s.domains.includes(i.split(".")[0])) && (!s.device_classes?.length || s.device_classes.includes(a)));
}
function X(o, e) {
  let t = (o.channels || []).find((i) => e.some((a) => a.channel_kind === i.channel_kind && a.actuation_adapter_id === i.actuation_adapter_id));
  return t ? {
    actuator_id: o.actuator_id,
    controlled_channel: t.controlled_channel
  } : null;
}
function Dt(o, e, t) {
  let i = o.canonical_descriptor_configuration.bundle, a = (_) => e?.member_channel_pairs?.[_] || [], s = i.findIndex((_) => !_.actuator_id && X(t, a(_.action_intent))), n = s < 0 && (e?.legal_action_intents || []).find((_) => X(t, a(_)));
  if (s < 0 && !n) return o;
  let l = s < 0 ? {
    action_intent: n,
    actuator_id: "",
    controlled_channel: "",
    parameters: {}
  } : i[s], r = X(t, a(l.action_intent)), d = [...i], h = { ...l, ...r };
  return s < 0 ? d.push(h) : d[s] = h, { ...o, canonical_descriptor_configuration: {
    ...o.canonical_descriptor_configuration,
    bundle: d
  } };
}
function Ue(o, e, t) {
  return !o || o.met ? { suggestions: [], templates: [] } : {
    suggestions: (o.suggestion_keys || []).map((i) => e.find((a) => a.key?.source === i.source && a.key?.source_id === i.source_id)).filter(Boolean),
    templates: (t || []).filter((i) => (o.template_ids || []).includes(i.template_id))
  };
}
function bi(o, e, t) {
  let i = e.where;
  if (!i || !t.location_kinds?.includes(i.scope)) return !1;
  let a = o === "sensor" ? e.fact_type : e.produces;
  if (!a || t.fact_type && a !== t.fact_type) return !1;
  if (t.fusion) {
    let s = e.strategy;
    return o === "fusion_rule" && s?.kind === "formula_strategy" && s.formula_id === t.fusion.strategy_id && Object.entries(t.fusion.parameters || {}).every(([n, l]) => A(s.configuration?.[n]) === A(l));
  }
  return A(e.value_contract) === A(t.value_contract);
}
function Le(o, e, t, i) {
  return o?.scope === "casa" ? t("scope.casa") : o?.scope === "room" ? e("room", o.room_id) : o?.scope === "zone" ? e("zone", o.zone_id) : o?.scope === "rooms" ? new Intl.ListFormat(i).format(
    (o.room_ids || []).map((a) => e("room", a))
  ) : "";
}
function q(o, e, t, i, a, s, n, l = () => "") {
  if (o.reference === "state_producer") {
    if (!o.choice_values) return e;
    let d = JSON.parse(e), h = Le(
      d.where,
      (_, u) => vi(_, u, i, a),
      s,
      n
    );
    return [d.fact_type, h, d.previous_cycle ? s("choice.previous_cycle.true") : ""].filter(Boolean).join(" \xB7 ");
  }
  let r = [...i[o.reference] || [], ...a.filter((d) => d.operation === "add" && d.object_kind === o.reference).map((d) => ({ object_id: d.object_id, definition: d.payload }))].find((d) => d.object_id === e);
  return r ? r.definition?.display_name || l(o.reference, r.definition) || e : s(`choice.${t}.${e}`);
}
function vi(o, e, t, i) {
  return q({ reference: o }, e, "", t, i, () => e, "en");
}
function yi(o) {
  return {
    capability: { capability_id: "ambient_dark", version: "1" },
    canonical_binding: { fact_type: "", where: {
      scope: "room",
      room_id: o?.room_id ?? "",
      zone_id: null,
      room_ids: null
    } }
  };
}
function Pt(o) {
  if (o.bindings.some((t) => t.capability.capability_id === "ambient_dark")) return o;
  let e = structuredClone(o);
  return e.bindings.unshift(yi(e.subject)), e;
}
function Nt(o) {
  if (o.bindings.some((t) => t.capability.capability_id === "occupancy")) return o;
  let e = structuredClone(o);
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
function ue(o, e, t = null) {
  let i = { scope: "room", room_id: "", zone_id: null, room_ids: null }, a = {
    kind: "mapping_interpretation",
    mapping: { on: !0, off: !1 },
    default: { kind: "no_default" }
  };
  if (o === "sensor" && t === "numeric") {
    let s = ue(o);
    return s.interpretation = { kind: "numeric_interpretation" }, s.unit = "lx", s.unit_contract = {
      source_unit: "lx",
      canonical_unit: "lx",
      source_unit_authority: "ha_state_metadata",
      conversion_ref: null
    }, s.physical_evidence_admission = null, s.physical_evidence_vacancy = null, s.recovery_observation = "none", s;
  }
  if (o === "fusion_rule" && t === "hysteresis") {
    let s = ue(o);
    return s.inputs.push({ fact_type: s.produces, where: structuredClone(s.where), previous_cycle: !0 }), s.produces = "occupancy.physical", s.inputs[1].fact_type = s.produces, s.strategy = {
      kind: "formula_strategy",
      formula_id: ze,
      configuration: { source_unit: "lx", direction: "below", entry_threshold: 20, exit_threshold: 40 }
    }, s;
  }
  switch (o) {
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
        interpretation: a,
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
function T(o, e = null, t = null) {
  if (Array.isArray(t) && !t.some((a) => o === a || o.startsWith(`${a}/`))) return !0;
  let i = o.slice(o.lastIndexOf("/") + 1);
  return e && o === `/${i}` && $i.includes(i) ? !0 : o === "/display_name" && e === "reaction";
}
function zt(o, e) {
  let t = e?.stability;
  if (o !== "fusion_rule" || t?.kind !== "stability") return e;
  let i = structuredClone(e);
  for (let a of ["to_true", "to_false", "unavailable_grace"])
    typeof t[a] == "number" && (i.stability[a] = { seconds: t[a] });
  return i;
}
function U(o, e, t) {
  return {
    owner_layer: Ie(o),
    object_kind: o,
    object_id: e,
    operation: "add",
    expected_fingerprint: null,
    payload: zt(o, t)
  };
}
function w(o) {
  return Array.isArray(o) ? o.map(w) : o === null || typeof o != "object" ? o : Object.hasOwn(o, "$fields") ? w(o.$fields) : Object.hasOwn(o, "$map") ? Object.fromEntries(
    o.$map.map(([e, t]) => [e, w(t)])
  ) : Object.hasOwn(o, "$set") ? o.$set.map(w) : o.$type === "PreparedPayload" ? w(o.value) : Object.fromEntries(Object.entries(o).map(([e, t]) => [e, w(t)]));
}
function Rt(o, e) {
  if (Ie(o) === "layer2" || o === "reaction" || o === "guard_profile" || o === "recipient") return w(e);
  let t = e?.$fields || e, i = w(t);
  return o === "room" || o === "person" ? i : o === "sensor" && i.sensor_input.unit_contract ? {
    sensor_id: i.sensor_input.read.sensor_id,
    entity_id: i.sensor_input.read.binding.entity_id,
    where: { scope: i.where.scope, room_id: i.where.room_id },
    fact_type: i.fact_type,
    unit: i.sensor_input.unit_contract.canonical_unit
  } : o === "fusion_rule" && i.strategy.formula_id === ze ? {
    fusion_id: i.fusion_id,
    formula_id: ze,
    input: {
      fact_type: i.inputs[0].fact_type,
      where: { scope: i.inputs[0].where.scope, room_id: i.inputs[0].where.room_id }
    },
    configuration: i.strategy.configuration,
    produces: i.produces
  } : o === "sensor" ? {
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
  } : o === "actuator" ? {
    actuator_id: i.actuator_id,
    entity_id: i.entity_id,
    where: { scope: i.where.scope, room_id: i.where.room_id },
    hold_duration: i.hold_duration?.seconds ?? null,
    channels: i.channels
  } : o === "fusion_rule" ? {
    fusion_id: i.fusion_id,
    inputs: i.inputs.map((a) => ({
      fact_type: a.fact_type,
      where: { scope: a.where.scope, room_id: a.where.room_id }
    })),
    configuration: i.strategy.configuration,
    where: { scope: i.where.scope, room_id: i.where.room_id },
    stability: Object.fromEntries(["to_true", "to_false", "unavailable_grace"].map((a) => [a, i.stability[a]?.seconds ?? null]))
  } : null;
}
function L(o, e, t = null) {
  return {
    owner_layer: Ie(o.object_kind),
    object_kind: o.object_kind,
    object_id: o.object_id,
    operation: e,
    expected_fingerprint: o.fingerprint,
    payload: e === "remove" ? null : zt(o.object_kind, t)
  };
}
function pe(o, e) {
  return {
    owner_layer: "layer5",
    object_kind: "reaction",
    object_id: o.object_id,
    operation: "rename",
    expected_fingerprint: o.fingerprint,
    payload: {
      display_name: e === "" ? null : e,
      group_label: o.definition?.group_label ?? null
    }
  };
}
function P(o, e, t = "") {
  return St[o] ? e[St[o]] : o === "reaction" ? e.reaction_id : o === "guard_profile" ? e.guard_profile_id : t;
}
function $(o, e, t) {
  let i = structuredClone(o);
  if (e === "/hold_duration" && i.hold_duration === null)
    return i.hold_duration = t === "" ? null : { seconds: Number(t) }, i;
  if (e === "/interpretation/default") {
    let r = i.interpretation.default;
    return i.interpretation.default = t === "no_default" ? { kind: "no_default" } : t === "boolean_default" ? !1 : t === "string_default" ? "" : typeof r == "boolean" ? t === !0 || t === "true" : t, i;
  }
  if (e === "/stability/kind" && i.stability === null)
    return i.stability = t === "window" ? { kind: "window", seconds: 1 } : { kind: "stability", to_true: null, to_false: null, unavailable_grace: null }, i;
  let a = e.slice(1).split("/").map((r) => r.replaceAll("~1", "/").replaceAll("~0", "~")), s = i;
  for (let r of a.slice(0, -1)) s = s[r];
  let n = a.at(-1), l = s[n];
  if (n === "kind") {
    let r = {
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
    }, d = e.slice(0, e.lastIndexOf("/"));
    if (r[d]?.[t]) {
      let h = d === "/interpretation/default" ? i.interpretation : i;
      return d === "/interpretation/default" ? h.default = structuredClone(r[d][t]) : d === "/stability" && i.stability === null ? i.stability = structuredClone(r[d][t]) : h[n === "kind" ? d.split("/").at(-1) : n] = structuredClone(r[d][t]), i;
    }
  }
  if (s[n] = t === "" && mi.includes(n) ? null : typeof l == "boolean" ? t === "true" : typeof l == "number" ? t === "" ? null : Number(t) : l === null ? t === "" ? null : Fe.includes(n) || e.startsWith("/strategy/configuration/weights/") ? Number(t) : t : t, n === "scope" && Object.hasOwn(s, "room_id") && (t === "casa" ? s.room_id = null : t === "room" && s.room_id === null && (s.room_id = "")), a[0] === "subject" && i.canonical_descriptor_configuration?.trigger && (i.canonical_descriptor_configuration.trigger.where = structuredClone(i.subject)), e === "/canonical_descriptor_configuration/timing_path_id") {
    let r = i.canonical_descriptor_configuration;
    t ? (r.minimum_delay_seconds ??= null, r.seed_delay_seconds ??= null, r.trigger.from_value = "present", r.trigger.to_value = "absent") : (r.timing_path_id = null, delete r.minimum_delay_seconds, delete r.seed_delay_seconds, r.maximum_delay_seconds = null);
  }
  return i;
}
function k(o, e) {
  let t = (i) => [i.owner_layer, i.object_kind, i.object_id].join("\0");
  return [...o.filter((i) => t(i) !== t(e)), e].sort((i, a) => t(i) < t(a) ? -1 : t(i) > t(a) ? 1 : 0);
}
function S(o, e) {
  return { base_composed_generation_id: o, edits: e };
}
function Be(o) {
  let e = o[0]?.composed_generation_id;
  if (e === void 0 || o.some((t) => t.composed_generation_id !== e))
    throw new Error("Inconsistent object query generation");
  return e;
}
function fe(o, e) {
  return o.object_kind !== e.kind || o.object_id !== e.id;
}
function He(o, e, t) {
  return o.filter((i) => !fe(i, t) && i.field_path === e);
}
function te(o, e = "", t = /* @__PURE__ */ new Set()) {
  for (let [i, a] of Object.entries(o)) {
    let s = `${e}/${i}`;
    t.add(s), !(i === "canonical_envelope" || a === null || typeof a != "object") && (Array.isArray(a) ? a.forEach((n, l) => {
      t.add(`${s}/${l}`), n !== null && typeof n == "object" && te(n, `${s}/${l}`, t);
    }) : te(a, s, t));
  }
  return t;
}
function me(o, e, t, i = null) {
  let a = te(e), s = i && new Set(i.map((n) => n.field_path.split("/")[1]));
  return o.filter((n) => fe(n, t) || n.field_path === null || !a.has(n.field_path) || s && !s.has(n.field_path.split("/")[1]));
}

// frontend/src/change-set.js
function Ft(o) {
  return o.length > 0;
}
function Me(o) {
  return !!o?.impact && o.errors.length === 0;
}
function It(o) {
  return o.impact.entries.length ? o.impact_fingerprint : null;
}
function Ot(o, e = globalThis.crypto) {
  return o || (e.randomUUID ? e.randomUUID() : Array.from(e.getRandomValues(new Uint8Array(16)), (t) => t.toString(16).padStart(2, "0")).join(""));
}
function qt(o, e) {
  let t = [];
  return { edits: o.map((a) => {
    let s = (e[a.object_kind] || []).find(
      (n) => n.object_id === a.object_id
    );
    return a.operation === "add" ? (s && t.push({ edit: a, current: s }), a) : ((!s || s.fingerprint !== a.expected_fingerprint) && t.push({ edit: a, current: s || null }), a);
  }), conflicts: t };
}
function Tt(o, e) {
  return o.filter((t) => !(t.owner_layer === e.owner_layer && t.object_kind === e.object_kind && t.object_id === e.object_id));
}
function Ut(o, e) {
  let t = new Set((e || []).map((i) => i.object_id));
  return [...new Set((o || []).filter((i) => i.layer === "layer5" && i.classification === "breaking" && t.has(i.consumer_id)).map((i) => i.consumer_id))];
}

// frontend/src/governance.js
function We(o, e, t) {
  let i = new Set(o.person_ids.filter((s) => !e.includes(s))), a = o.current_grants.filter((s) => i.has(s.granted_by_person_id));
  return a.some((s) => !t[`${s.reaction_id}\0${s.granted_by}`]) ? null : a.map((s) => ({
    reaction_id: s.reaction_id,
    granted_by: s.granted_by,
    disposition: t[`${s.reaction_id}\0${s.granted_by}`]
  }));
}
function Ge(o, e, t, i, a, s) {
  let n = { operation_id: s, correlation_id: s };
  return o === "stage_authority" ? {
    type: "heima/v3/consent_authority/stage",
    ...n,
    expected_authority_generation_id: t.authority_generation_id,
    person_ids: i,
    dispositions: a
  } : {
    type: `heima/v3/reactions/${o === "grant" || o === "revoke" ? "set_consent" : o === "disable" ? "disable" : "promote"}`,
    ...n,
    reaction_id: e.reaction_id,
    expected_configuration_generation_id: e.configuration_generation_id,
    expected_authority_transition_id: e.authority_transition_id,
    ...o === "grant" || o === "revoke" ? { household_consent: o === "grant" } : {}
  };
}
function Lt(o) {
  return o.mode === "notification_only" && !!o.configuration_generation_id;
}
function Bt(o) {
  return !!o.configuration_generation_id && (o.mode === "automatic" || o.mode === "authorized_awaiting_household_consent");
}
function Ht(o) {
  return !!o.configuration_generation_id && o.authority_transition_id != null;
}
function Mt(o) {
  return {
    automatic: "on",
    notification_only: "held",
    authorized_awaiting_household_consent: "held",
    configuration_invalid: "bad"
  }[o] || "off";
}

// frontend/src/setup.js
var Ve = Object.freeze(["house", "automations", "devices", "people"]);
function Wt(o, e = !1) {
  return (o.room || []).length ? !(o.reaction || []).length && !e ? "automations" : ["sensor", "actuator", "fusion_rule"].some((t) => (o[t] || []).length) ? (o.person || []).length ? null : "people" : "devices" : "house";
}

// frontend/src/avatar.js
var Gt = "/heima_static/avatar/";
function Vt(o) {
  return { still: `${Gt}${o.season}_${o.state}.webp`, animated: `${Gt}${o.state}.gif` };
}
function Kt(o, e) {
  return e("avatar_alt", { state: e(`avatar_state.${o.state}`), season: e(`avatar_season.${o.season}`) });
}

// frontend/src/groups.js
function Ke(o) {
  let e = [], t = /* @__PURE__ */ new Map();
  for (let i of o) {
    if (i.group_key == null) {
      e.push({ key: null, label: null, members: [i] });
      continue;
    }
    let a = t.get(i.group_key);
    a || (a = { key: i.group_key, label: i.group_label, members: [] }, t.set(i.group_key, a), e.push(a)), a.members.push(i);
  }
  return e;
}
function Jt(o, e) {
  return o.map((t) => ({
    ...pe(t, t.definition.display_name ?? ""),
    payload: { display_name: t.definition.display_name ?? null, group_label: e || null }
  }));
}
function Zt(o, e, t, i, a = []) {
  let s = new Set(t);
  return o.canonical_descriptor_configuration.bundle.map((n, l) => {
    let r = structuredClone(o);
    return r.reaction_id = Y(`${e}_${n.actuator_id}`, s), r.display_name = a[l] ?? `${o.group_label} \xB7 ${i(n.actuator_id)}`, r.canonical_descriptor_configuration.bundle = [structuredClone(n)], U("reaction", r.reaction_id, r);
  });
}
function Qe(o) {
  if (!o.length) return null;
  let e = w(o[0].definition);
  if (!o.every((a) => {
    let s = w(a.definition);
    return s.reaction_descriptor_id === e.reaction_descriptor_id && s.reaction_descriptor_version === e.reaction_descriptor_version;
  })) return null;
  let t = o.find((a) => a.editable_fields == null);
  if (!t) return null;
  let i = structuredClone(w(t.definition));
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
function Qt(o, e) {
  return e.slice(1).split("/").map((t) => t.replaceAll("~1", "/").replaceAll("~0", "~")).reduce((t, i) => t?.[i], o);
}
function Je(o, e = []) {
  if (!o.length) return null;
  let t = o.map((n) => {
    let l = e.find((r) => r.object_kind === "reaction" && r.object_id === n.object_id && r.operation === "replace");
    return w(l?.payload ?? n.definition);
  }), { reaction_descriptor_id: i, reaction_descriptor_version: a } = t[0];
  return t.some((n) => n.reaction_descriptor_id !== i || n.reaction_descriptor_version !== a) ? null : [...new Set(t.flatMap((n) => [...te(n)]))].filter((n) => !wi.has(n) && !n.startsWith("/canonical_descriptor_configuration/bundle") && t.every((l) => {
    let r = Qt(l, n);
    return r !== void 0 && (r === null || typeof r != "object");
  })).map((n) => {
    let l = o.flatMap((h, _) => T(n, "reaction", h.editable_fields) ? [] : [_]), d = (l.length ? l : o.map((h, _) => _)).map((h) => Qt(t[h], n));
    return {
      path: n,
      value: d[0],
      different: d.some((h) => A(h) !== A(d[0])),
      editableMemberIds: l.map((h) => o[h].object_id),
      readonlyMemberIds: o.filter((h, _) => !l.includes(_)).map((h) => h.object_id)
    };
  });
}
function Yt(o, e, t, i) {
  let a = o.filter((n) => !T(t, "reaction", n.editable_fields) && !e.some((l) => l.object_kind === "reaction" && l.object_id === n.object_id && l.operation === "remove")), s = (n) => {
    let l = e.find((d) => d.object_kind === "reaction" && d.object_id === n.object_id), r = structuredClone(l?.operation === "replace" ? l.payload : w(n.definition));
    return l?.operation === "rename" && (r.display_name = l.payload.display_name, r.group_label = l.payload.group_label), r;
  };
  return a.length ? a.map((n) => L(n, "replace", $(s(n), t, i))) : [];
}

// frontend/src/panel.js
var ki = { en: re, it: gt }, Ze = "HEIMA_BUNDLE_ID:bc51e39be97bcbde".slice(16), Xt = {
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
}, Ye = class extends D {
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
    _goalChangeStep: { state: !0 },
    _goalCheckedPairs: { state: !0 },
    _draftNeedsLoading: { state: !0 },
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
    super(), this._session = null, this._info = null, this._infoError = !1, this._health = null, this._healthError = !1, this._healthLoading = !1, this._diagnosticsWindow = "24h", this._diagnosticsBusy = !1, this._diagnosticsError = !1, this._reachable = !1, this._address = le(window.location.href), this._loading = !1, this._items = {}, this._suggestions = [], this._showDismissed = !1, this._suggestionSelection = [], this._goalsByRoom = {}, this._goalsError = !1, this._goalsSerial = 0, this._draftNeeds = [], this._reactionItems = [], this._selected = null, this._renameName = "", this._renameGroup = "", this._groupLabels = {}, this._openGroupKey = null, this._draft = null, this._producerFlow = null, this._deviceFlow = null, this._draftNeed = null, this._needSerial = 0, this._deviceEntities = [], this._producerEntities = [], this._errors = [], this._addedToConsumer = null, this._dataError = !1, this._descriptors = [], this._formSchemas = {}, this._haPersons = [], this._haUsers = [], this._personPickerItems = () => this._haPersons.map((e) => ({ id: e.id, primary: e.name })), this._validationUnavailable = !1, this._loadingData = !1, this._edits = [], this._baseGeneration = void 0, this._loadSerial = 0, this._validateSerial = 0, this._preview = null, this._changeError = null, this._conflicts = [], this._busyChange = !1, this._showChanges = !1, this._goalStep = 0, this._goalCheckedPairs = {}, this._operationId = null, this._overview = null, this._todo = null, this._readError = !1, this._setupStep = void 0, this._setupActive = !1, this._goalsSkipped = !1, this._authoritySelection = null, this._dispositionChoices = {}, this._pendingAction = null, this._actionError = null, this._busyAction = !1, this._toast = null, this._onBeforeUnload = (e) => {
      Ft(this._edits) && (e.preventDefault(), e.returnValue = "");
    }, this._onPopState = () => {
      this._selected = null, this._address = le(window.location.href);
    }, this._onOnline = () => this._loadSession();
  }
  connectedCallback() {
    super.connectedCallback(), window.addEventListener("popstate", this._onPopState), window.addEventListener("online", this._onOnline), window.addEventListener("beforeunload", this._onBeforeUnload), this._loadSession();
  }
  disconnectedCallback() {
    window.removeEventListener("popstate", this._onPopState), window.removeEventListener("online", this._onOnline), window.removeEventListener("beforeunload", this._onBeforeUnload), super.disconnectedCallback();
  }
  updated(e) {
    this._syncHaControls(), e.has("hass") && (this.hass?.connection?.connected === !1 ? this._reachable = !1 : (!this._session || !this._reachable) && this._loadSession()), (e.has("_address") || e.has("_session")) && this._loadObjects(), (e.has("_address") || e.has("_session")) && this._loadInfo(), (e.has("_session") || e.has("hass")) && this._loadHealth(), e.has("_address") && this._address.type === "health" && this._loadHealth(!0), e.has("_session") && (this._loadPanelReads(), this._loadSetupProgress()), (e.has("_items") || e.has("_edits")) && this._loadGoals();
  }
  _syncHaControls() {
    let e = (t) => {
      let i = t.closest("label");
      return (t.getAttribute("aria-label") || [...i?.childNodes || []].filter((s) => s.nodeType === 3).map((s) => s.textContent.trim()).filter(Boolean).join(" ")).replace(` \xB7 ${this._t("required_field")}`, "");
    };
    for (let t of this.shadowRoot.querySelectorAll("ha-select"))
      t.label || (t.label = e(t)), t.options = [...t.querySelectorAll("option")].map((i) => ({ value: i.value, label: i.textContent.trim() })), t.hasAttribute("data-selected-listener") || (t.addEventListener("selected", (i) => {
        t.value = i.detail.value, t.dispatchEvent(new Event("change", { bubbles: !0 }));
      }), t.setAttribute("data-selected-listener", ""));
    for (let t of this.shadowRoot.querySelectorAll("ha-input"))
      t.label || (t.label = e(t)), Promise.resolve(t.updateComplete).then(async () => {
        let i = t.shadowRoot?.querySelector("wa-input");
        await i?.updateComplete, i?.shadowRoot?.querySelector("input")?.setAttribute("aria-label", t.label);
      });
    for (let t of this.shadowRoot.querySelectorAll("ha-checkbox, ha-switch"))
      t.hasAttribute("aria-label") || t.setAttribute("aria-label", e(t)), Promise.resolve(t.updateComplete).then(() => {
        t.shadowRoot?.querySelector("input")?.setAttribute(
          "aria-label",
          t.getAttribute("aria-label")
        );
      });
    for (let t of this.shadowRoot.querySelectorAll("ha-button"))
      t.appearance = t.classList.contains("primary") ? "filled" : "outlined";
    for (let t of this.shadowRoot.querySelectorAll("ha-expansion-panel"))
      t.header = t.querySelector("summary")?.textContent.trim() || "", t.hasAttribute("open") && (t.expanded = !0);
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
    return ((ki[i] || re)[e] || Xt[i]?.[e] || re[e] || Xt.en[e] || "").replace(/\{([a-z_]+)\}/g, (s, n) => String(t[n] ?? ""));
  }
  _showToast() {
    this._toast = this._t("toast_done"), clearTimeout(this._toastTimer), this._toastTimer = setTimeout(() => {
      this._toast = null;
    }, 2800);
  }
  _navigate(e, t, i) {
    let a = vt(e, t, i);
    window.history.pushState({}, "", a), this._address = le(a), this._selected = null, this._draft = null, this._producerFlow = null, this._deviceFlow = null, this._errors = [], (e === "overview" || e === "todo" || e === "automations") && this._loadPanelReads();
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
    let t = Pe(this.hass);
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
        let e = this._diagnosticsWindow, t = await this.hass.callWS({ type: "heima/v3/diagnostics", window: e }), i = new Blob([JSON.stringify(t)], { type: "application/json" }), a = URL.createObjectURL(i);
        try {
          let s = document.createElement("a");
          s.href = a, s.download = `heima-diagnostics-${e}-${t.generated_at.replaceAll(":", "-")}.json`, document.body.appendChild(s);
          try {
            s.click();
          } finally {
            s.remove();
          }
        } finally {
          URL.revokeObjectURL(a);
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
        this._setupStep = Wt(Object.fromEntries(e.map((i, a) => [i, t[a].objects])), this._goalsSkipped), this._setupActive && this._setupStep && this._navigate(this._setupStep), this._setupStep || (this._setupActive = !1);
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
    let e = ++this._goalsSerial, t = new Set(this._edits.filter((a) => a.object_kind === "reaction" && a.operation === "add" && a.payload?.subject?.scope === "room").map((a) => a.payload.subject.room_id)), i = x("room", this._items, this._edits).filter((a) => this._address.section === "automations" || t.has(a.id));
    try {
      let a = await Promise.all(i.map((s) => this.hass.callWS({
        type: "heima/v3/goals/list",
        room_id: s.id,
        change_set: S(this._baseGeneration, this._edits)
      })));
      e === this._goalsSerial && (this._goalsByRoom = Object.fromEntries(i.map((s, n) => [s.id, a[n]])), this._goalsError = !1);
    } catch {
      e === this._goalsSerial && (this._goalsError = !0);
    }
  }
  _chooseGoal(e, t) {
    let i = this._descriptors.find((d) => d.reaction_descriptor_id === t.reaction_descriptor_id && d.version === t.version);
    if (!i) return;
    let a = x("guard_profile", this._items, this._edits), s = a.filter((d) => d.definition?.subject?.scope === "room" && d.definition.subject.room_id === e), n;
    if (s.length === 1) n = s[0].id;
    else {
      let d = new Set(a.map((_) => _.id)), h = `${e}_guards`;
      n = h;
      for (let _ = 2; d.has(n); _++)
        n = `${h}_${_}`;
      this._edits = k(this._edits, U("guard_profile", n, {
        guard_profile_id: n,
        subject: { scope: "room", room_id: e, zone_id: null, room_ids: null },
        bindings: t.required_guard_bindings
      }));
    }
    this._startDraft("reaction", i), this._goalStep = 0, this._goalCheckedPairs = {}, this._draft = { ...this._draft, goalLabel: this._t(t.label_key) };
    let l = { scope: "room", room_id: e, zone_id: null, room_ids: null }, r = structuredClone(this._draft.payload.canonical_descriptor_configuration);
    r.trigger?.where?.room_id === "" && (r.trigger.where = { ...l }), r.guard_profile_id = n, this._setDraftPayload("/subject", {
      ...this._draft.payload,
      subject: l,
      canonical_descriptor_configuration: r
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
    let i = this._overview?.consent_authority, a = this._authoritySelection || [], s = e === "stage_authority" ? We(i, a, this._dispositionChoices) : null;
    if (e === "stage_authority" && s === null) return;
    let n = crypto.randomUUID();
    this._pendingAction = { action: e, item: t, command: Ge(
      e,
      t,
      i,
      a,
      s,
      n
    ) }, this._actionError = null;
  }
  _prepareGroupAction(e, t) {
    let i = t.filter((a) => this._canOfferAction(e, a)).map((a) => ({
      member: a,
      command: Ge(e, a, null, null, null, crypto.randomUUID())
    }));
    this._pendingAction = { action: e, members: t, commands: i, results: null }, this._actionError = null;
  }
  _canOfferAction(e, t) {
    let i = this._session?.roles || [], a = i.includes("administrator");
    if (e === "promote") return a && Lt(t);
    if (e === "disable") return a && Bt(t);
    let s = i.includes("resident") && this._session?.consent_authority, n = this._overview?.consent_authority?.current_grants || [];
    return e === "revoke" && s && Ht(t) && (!a || n.some((l) => l.reaction_id === t.reaction_id));
  }
  async _confirmAction() {
    if (!(!this._pendingAction || this._pendingAction.results || this._busyAction)) {
      if (this._busyAction = !0, this._actionError = null, this._pendingAction.members) {
        let e = this._pendingAction, t = [];
        for (let { member: i, command: a } of e.commands)
          try {
            let s = await this.hass.callWS(a);
            t.push({
              reaction_id: i.reaction_id,
              outcome: s.outcome,
              code: (s.rejection_codes || []).join(", ")
            });
          } catch (s) {
            t.push({
              reaction_id: i.reaction_id,
              outcome: "rejected",
              code: s.code || "action_failed"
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
      let a = [.../* @__PURE__ */ new Set([...t, "room", "zone", "opening", "sensor", "fusion_rule", "actuator"])], s = await Promise.all(a.map((p) => this.hass.callWS({ type: "heima/v3/objects/list", object_kind: p }))), n = await Promise.all(t.filter((p) => p !== "reaction").map((p) => this.hass.callWS({ type: "heima/v3/forms/schema", object_kind: p }))), l = await this.hass.callWS({
        type: "heima/v3/suggestions/list",
        show_dismissed: this._showDismissed,
        ...this._edits.length ? { change_set: {
          base_composed_generation_id: this._baseGeneration,
          edits: this._edits
        } } : {}
      }), r = this._address.section === "automations" ? (await this.hass.callWS({ type: "heima/v3/reactions/descriptors" })).descriptors : [], d = await this.hass.callWS({ type: "config/area_registry/list" }).catch(() => []), h = ["people", "notifications"].includes(this._address.section) ? await this.hass.callWS({ type: "person/list" }) : null, _ = this._address.section === "people" ? await this.hass.callWS({ type: "config/auth/list" }).catch(() => []) : [];
      if (i !== this._loadSerial) return;
      let u = Be(s);
      if (l.composed_generation_id !== u) throw new Error("Stale suggestion query");
      if (this._edits.length || (this._baseGeneration = u), this._items = Object.fromEntries(a.map((p, m) => [p, s[m].objects])), this._formSchemas = Object.fromEntries(n.map((p) => [p.object_kind, p])), this._suggestions = l.suggestions, this._descriptors = r, this._haAreas = d, this._haPersons = h ? [...h.storage || [], ...h.config || []] : [], this._haUsers = Array.isArray(_) ? _ : _.users || [], this._selected = null, this._address.id) {
        let p = await this.hass.callWS({
          type: "heima/v3/objects/get",
          object_kind: this._address.type,
          object_id: this._address.id
        });
        if (p.composed_generation_id !== u) throw new Error("Stale object query");
        i === this._loadSerial && (this._selected = p.object, this._renameName = p.object?.definition?.display_name ?? "", this._renameGroup = p.object?.definition?.group_label ?? "");
      }
    } catch {
      i === this._loadSerial && (this._dataError = !0);
    } finally {
      i === this._loadSerial && (this._loadingData = !1);
    }
  }
  _startDraft(e, t = null, i = null) {
    this._deviceFlow = null, this._addedToConsumer = null;
    let a = this._formSchemas[e], s = a ? ie(a) : ue(e, t, i);
    s && (this._draft = {
      kind: e,
      id: "",
      payload: s,
      descriptor: t,
      schema: a,
      templateChoice: a?.templates?.length ? "" : null,
      touchedPaths: [],
      saveAttempted: !1
    }, this._errors = [], this._validationUnavailable = !1, this._revealDraft(), this._loadDraftNeed());
  }
  _startGroupMember(e) {
    this._deviceFlow = null;
    let t = e.members.map((s) => (this._items.reaction || []).find((n) => n.object_id === s.reaction_id));
    if (t.some((s) => !s)) return;
    let i = Qe(t);
    if (!i) return;
    let a = this._descriptors.find((s) => s.reaction_descriptor_id === i.reaction_descriptor_id && s.version === i.reaction_descriptor_version);
    this._draft = {
      kind: "reaction",
      id: "",
      payload: i,
      descriptor: a,
      schema: null,
      touchedPaths: [],
      saveAttempted: !1
    }, this._errors = [], this._validationUnavailable = !1, this._revealDraft(), this._loadDraftNeed();
  }
  _setGroupMode(e) {
    let t = this._draft.goalLabel ? `${this._draft.goalLabel} \xB7 ${this._roomName(
      this._draft.payload.subject.room_id
    )}` : this._draft.payload.display_name || "";
    this._draft = {
      ...this._draft,
      groupCreate: e,
      groupBaseId: e ? this._draft.groupBaseId || this._draft.payload.reaction_id : "",
      memberNames: e ? this._draft.memberNames || [] : [],
      payload: {
        ...this._draft.payload,
        group_label: e ? this._draft.payload.group_label || t : null
      }
    }, this._errors = [];
  }
  _groupChoice() {
    let e = this._draft, i = (e?.payload?.canonical_descriptor_configuration?.bundle || []).filter((l) => l.actuator_id).length, a = e?.kind === "reaction" && !!e.descriptor && !e.current && i >= 2, s = e?.payload?.canonical_descriptor_configuration?.timing_path_id, n = a && (e.descriptor.max_actuation_members === 1 || e.descriptor.single_member_timing_paths?.includes(s));
    return { show: a, forced: n };
  }
  _syncGroupChoice() {
    if (!this._draft.descriptor) return;
    let { show: e, forced: t } = this._groupChoice();
    if (!e) {
      this._draft.groupCreate && this._setGroupMode(!1);
      return;
    }
    (t || this._draft.groupCreate === void 0) && this._setGroupMode(!0), this._draft.groupCreate && !this._draft.groupBaseId && this._draft.payload.reaction_id && (this._draft = { ...this._draft, groupBaseId: this._draft.payload.reaction_id });
  }
  _revealDraft() {
    this.isConnected && this.updateComplete.then(() => {
      let e = this.renderRoot.querySelector("aside");
      e.scrollIntoView({ block: "start" }), e.querySelector("input, select, textarea, ha-entity-picker, ha-area-picker, ha-device-picker, ha-generic-picker, button")?.focus();
    });
  }
  _startSuggestion(e) {
    this._deviceFlow = null, this._addedToConsumer = null;
    let t = de(e), i = null;
    if (e.operation === "replace") {
      let a = e.definition.ha_person_id, s = (this._items.person || []).find((n) => n.object_id === a);
      if (!s) return;
      i = { ...s, fingerprint: e.expected_fingerprint };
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
    let i = `${e.key.source}\0${e.key.source_id}`, a = new Set(this._suggestionSelection);
    t ? a.add(i) : a.delete(i), this._suggestionSelection = [...a];
  }
  _isSuggestionStaged(e) {
    return _e(e, this._edits);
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
      payload: ie(t.schema),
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
      payload: ie(t.schema),
      suggestion: null,
      requiredDecisions: [],
      confirmedDecisions: [],
      question: null,
      questionAnswer: null
    }, this._errors = [], !e) return;
    let a = new Set(this._edits.filter((s) => s.object_kind === t.kind && s.operation === "add").map((s) => s.object_id));
    try {
      let s = await this.hass.callWS({
        type: "heima/v3/forms/template_prefill",
        template_id: i,
        entity_id: e
      });
      if (this._draft.templateChoice !== i || this._draft.templateEntityId !== e) return;
      let n = structuredClone(s.definition), l = P(t.kind, n);
      if (a.has(l) && (n = O(s, n, a)), this._producerFlow?.step === "sensor") {
        let h = this._producerFlow.consumer.payload.subject;
        this._producerFlow.requirement.location_kinds.includes(h?.scope) && (n.where = structuredClone(h), n = O(s, n, this._takenSuggestionIds("sensor")));
      }
      this._draft.deviceFlow === !0 && this._deviceFlow?.kind === "sensor" && (n.where = structuredClone(this._deviceFlow.consumer.payload.subject), n = O(s, n, this._takenSuggestionIds("sensor")));
      let r = (s.required_decisions || []).filter((h) => h !== "/where"), d = n.where?.scope === "room" && n.where.room_id || n.where?.scope === "casa" || n.where?.scope === "zone" && n.where.zone_id || n.where?.scope === "room_group" && n.where.room_ids?.length ? r : [...r, "/where"];
      this._draft = {
        ...this._draft,
        payload: n,
        suggestion: s,
        decisionBaseline: structuredClone(n),
        requiredDecisions: d,
        question: s.question || null,
        questionAnswer: s.question ? "" : null,
        templateLoading: !1
      }, this._validateDraft();
    } catch (s) {
      if (this._draft.templateChoice === i && this._draft.templateEntityId === e) {
        let n = [
          "template_not_applicable.entity_missing",
          "template_not_applicable.rule_mismatch"
        ].includes(s.message) ? s.message : "template_not_applicable";
        this._draft = { ...this._draft, templateLoading: !1, templateError: this._t(n) };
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
    let t = e.definition.display_name || (e.key.source === "floor" ? this._t("suggestion.floor_zone", { level: e.key.source_id }) : this._entityName(this._suggestionEntityId(e)) || this._suggestionEntityId(e) || e.key.source_id);
    return `${this._t(`kind.${e.object_kind}`)} \xB7 ${t}`;
  }
  _suggestionSummary(e) {
    let { source: t } = e.key, i = e.definition, a = this.hass?.locale?.language || "en", s = (n, l) => q(
      { reference: n },
      l,
      "",
      this._items,
      this._edits,
      (r) => this._t(r),
      a,
      (r, d) => this._objectName(r, d, "")
    );
    if (t === "ha_area") return [
      i.display_name || e.key.source_id,
      i.floor == null ? this._t("suggestion.floor_undecided") : `${this._t("field.floor")} ${i.floor}`
    ].join(" \xB7 ");
    if (t === "ha_label" || t === "floor") return new Intl.ListFormat(a).format(
      (i.room_ids || []).map((n) => s("room", n))
    );
    if (["discovery_entity", "device_sibling", "actuator_entity"].includes(t)) {
      let n = this._suggestionEntityId(e);
      return [
        this._entityName(n) || n,
        e.template_id ? this._t(`template.${e.template_id}`) : "",
        e.suggested_location ? Le(
          e.suggested_location,
          s,
          (l) => this._t(l),
          a
        ) : ""
      ].filter(Boolean).join(" \xB7 ");
    }
    return t === "person_user" ? [
      this._haPersons.find((n) => n.id === i.ha_person_id)?.name || i.display_name || e.key.source_id,
      this._haUsers.find((n) => n.id === i.ha_user_id)?.name || i.ha_user_id
    ].filter(Boolean).join(" \xB7 ") : "";
  }
  _renderSuggestions(e) {
    let t = new Set(["sensor", "actuator"].flatMap((a) => (this._items[a] || []).map((s) => s.definition?.device_id).filter(Boolean))), i = wt(this._suggestions, e, t);
    return ["house", "devices", "people"].includes(e) ? e === "devices" ? c`<ha-card><section class="suggestions">
      <h3>${this._t("suggestions")}</h3>
      <label class="suggestion-toggle"><ha-checkbox aria-label=${this._t("show_dismissed")}
        .checked=${this._showDismissed}
        @change=${(a) => {
      this._showDismissed = a.target.checked, this._loadObjects();
    }}></ha-checkbox>
        ${this._t("show_dismissed")}</label>
      ${i.length ? i.map((a) => this._renderDeviceSuggestionGroup(a)) : c`<p class="hint">${this._t("no_suggestions")}</p>`}</section></ha-card>` : c`<ha-card><section class="suggestions"><h3>${this._t("suggestions")}</h3>
      <label class="suggestion-toggle"><ha-checkbox aria-label=${this._t("show_dismissed")}
        .checked=${this._showDismissed}
        @change=${(a) => {
      this._showDismissed = a.target.checked, this._loadObjects();
    }}></ha-checkbox>
        ${this._t("show_dismissed")}</label>
      ${i.length ? i.map((a) => c`<article class="suggestion-group">
        ${a.key.startsWith("room:") ? c`<h4>${this._t(
      "suggested_room",
      { id: this._roomName(a.key.split(":")[1]) }
    )}</h4>` : a.key.startsWith("device:") ? c`<h4>${this._t("suggested_device", { id: a.key.slice(7) })}</h4>` : a.key.startsWith("actuator:") ? c`<h4>${this._t("suggested_actuator_group", {
      room: this._roomName(a.items[0].suggested_location?.room_id || "")
    })}</h4>` : ""}
        ${a.items.map((s) => c`<div class="suggestion">
          ${a.key === "rooms:areas" || a.key.startsWith("actuator:") || a.key.startsWith("room:") && a.key.endsWith(":sensor") && s.key.source === "discovery_entity" && (s.template_id === "layer2.occupancy_evidence" || s.template_id?.startsWith("layer2.environmental.")) ? c`<ha-checkbox ?disabled=${this._isSuggestionStaged(s)}
              .checked=${this._suggestionSelection.includes(
      `${s.key.source}\0${s.key.source_id}`
    )}
              aria-label=${this._t("select_suggestion")}
              @change=${(n) => this._toggleSuggestion(s, n.target.checked)}></ha-checkbox>` : ""}
          <strong>${this._suggestionTitle(s)}</strong>
          <p>${this._suggestionSummary(s)}</p>
          ${(s.required_decisions || []).map((n) => c`<p>
            ${this._t("confirm_decision", { field: this._t(`field.${n.split("/").filter(Boolean).at(-1)}`) })}
          </p>`)}
          ${s.question ? c`<p>${this._t(s.question)}</p>` : ""}
          ${s.dismissed ? c`<ha-button class="primary" @click=${() => this._dismissSuggestion(s, !0)}>
            ${this._t("restore_suggestion")}</ha-button>` : c`<ha-button
            class="primary"
            ?disabled=${this._isSuggestionStaged(s)}
            @click=${() => this._startSuggestion(s)}>${this._t(this._isSuggestionStaged(s) ? "suggestion_staged" : "accept_suggestion")}</ha-button><ha-button @click=${() => this._dismissSuggestion(s)}>
            ${this._t("dismiss_suggestion")}</ha-button>`}
        </div>`)}
        ${a.items.length > 1 && (a.key.startsWith("actuator:") || a.key === "rooms:areas" || a.key.startsWith("room:") && a.key.endsWith(":sensor")) ? (() => {
      let s = a.items.filter((n) => !this._isSuggestionStaged(n) && (a.key.endsWith(":sensor") ? n.key.source === "discovery_entity" && (n.template_id === "layer2.occupancy_evidence" || n.template_id?.startsWith("layer2.environmental.")) : !0) && this._suggestionSelection.includes(`${n.key.source}\0${n.key.source_id}`));
      return c`<ha-button ?disabled=${s.length < 2}
            @click=${() => a.key.startsWith("actuator:") ? this._startSuggestionBatch(s) : a.key.endsWith(":sensor") ? this._startSensorBatch(s) : this._startSuggestionQueue(s)}>
            ${this._t("accept_group", { count: s.length })}</ha-button>`;
    })() : ""}
      </article>`) : c`<p class="hint">${this._t("no_suggestions")}</p>`}</section></ha-card>` : "";
  }
  _renderDeviceSuggestionCard(e, t = !1) {
    return c`<div class="suggestion">
      ${t ? c`<ha-checkbox ?disabled=${this._isSuggestionStaged(e)}
        .checked=${this._suggestionSelection.includes(
      `${e.key.source}\0${e.key.source_id}`
    )}
        aria-label=${this._t("select_suggestion")}
        @change=${(i) => this._toggleSuggestion(e, i.target.checked)}></ha-checkbox>` : ""}
      <strong>${this._suggestionTitle(e)}</strong>
      <p>${this._suggestionSummary(e)}</p>
      ${(e.required_decisions || []).map((i) => c`<p>${this._t(
      "confirm_decision",
      { field: this._t(`field.${i.split("/").filter(Boolean).at(-1)}`) }
    )}</p>`)}
      ${e.question ? c`<p>${this._t(e.question)}</p>` : ""}
      ${e.dismissed ? c`<ha-button class="primary" @click=${() => this._dismissSuggestion(e, !0)}
        >${this._t("restore_suggestion")}</ha-button>` : c`<ha-button
        class="primary"
        ?disabled=${this._isSuggestionStaged(e)}
        @click=${() => this._startSuggestion(e)}>${this._t(this._isSuggestionStaged(e) ? "suggestion_staged" : "accept_suggestion")}</ha-button><ha-button
        @click=${() => this._dismissSuggestion(e)}>${this._t("dismiss_suggestion")}</ha-button>`}
    </div>`;
  }
  _renderDeviceSuggestionGroup(e) {
    let t = e.key.startsWith("room:") ? e.key.slice(5) : null, i = t ? this._goalsByRoom?.[t]?.staged_reactions || [] : [], a = new Set(this._edits.filter((u) => u.object_kind === "reaction" && u.operation === "add" && u.payload?.subject?.scope === "room" && u.payload.subject.room_id === t).map((u) => u.object_id)), s = new Set(i.filter((u) => a.has(u.reaction_id)).flatMap((u) => u.needs || []).flatMap((u) => u.suggestion_keys || []).map((u) => `${u.source}\0${u.source_id}`)), n = e.items.filter((u) => t && !u.dismissed && s.has(`${u.key.source}\0${u.key.source_id}`)), l = e.items.filter((u) => !n.includes(u)), r = (u) => !u.dismissed && (u.key.source === "actuator_entity" || t && u.key.source === "discovery_entity" && (u.template_id === "layer2.occupancy_evidence" || u.template_id?.startsWith("layer2.environmental."))), d = l.filter((u) => r(u) && this._suggestionSelection.includes(`${u.key.source}\0${u.key.source_id}`)), h = d.length > 1 && !!d[0].grouping_key && d.every((u) => u.key.source === "actuator_entity" && u.grouping_key === d[0].grouping_key), _ = t && d.length > 1 && d.every((u) => u.key.source === "discovery_entity");
    return c`<article class="suggestion-group">
      <h4>${t ? this._t("suggested_room", { id: this._roomName(t) }) : e.key === "no-room" ? this._t("no_room") : e.key.startsWith("device:") ? this._t("suggested_device", { id: e.key.slice(7) }) : ""}</h4>
      ${n.map((u) => this._renderDeviceSuggestionCard(u))}
      ${e.key.startsWith("room:") || e.key === "no-room" ? c`<ha-expansion-panel><summary>${this._t(
      "other_devices_in_room",
      { count: l.filter((u) => !u.dismissed).length }
    )}</summary>
        ${l.map((u) => this._renderDeviceSuggestionCard(u, r(u)))}
        <ha-button ?disabled=${!(h || _)} @click=${() => h ? this._startSuggestionBatch(d) : this._startSensorBatch(d)}
          >${this._t("accept_group", { count: d.length })}</ha-button>
        <ha-button @click=${() => this._dismissAllSuggestions(l)}
          >${this._t("dismiss_all")}</ha-button></ha-expansion-panel>` : l.map((u) => this._renderDeviceSuggestionCard(u))}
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
    return t.slice(1).split("/").reduce((i, a) => i?.[a.replaceAll("~1", "/").replaceAll("~0", "~")], e);
  }
  _decisionChanged(e) {
    return JSON.stringify(this._decisionValue(this._draft.decisionBaseline, e)) !== JSON.stringify(this._decisionValue(this._draft.payload, e));
  }
  _decisionNeedsConfirmation(e) {
    if (this._decisionChanged(e)) return !1;
    let t = this._decisionValue(this._draft.payload, e);
    if (t != null && t !== "" && (!Array.isArray(t) || t.length)) return !0;
    let i = this._draft.schema?.fields.find((a) => a.field_path === e);
    return i?.widget === "variant" && Oe(i, t)?.variant === "null";
  }
  _startSuggestionBatch(e) {
    let t = e[0];
    this._startSuggestion(t), this._draft && (this._draft = { ...this._draft, suggestionBatch: e });
  }
  _startSensorBatch(e) {
    let t = ["environmental", "evidence"].map((i) => {
      let a = e.filter((s) => i === "environmental" ? s.template_id?.startsWith("layer2.environmental.") : s.template_id === "layer2.occupancy_evidence");
      return a.length ? {
        kind: i,
        where: structuredClone(a[0].suggested_location),
        confirmed: !1,
        rows: a.map((s) => {
          let n = de(s);
          return i === "evidence" && (n.physical_evidence_admission = null, n.physical_evidence_vacancy = "required"), { suggestion: s, payload: n, kind: i === "evidence" ? s.definition.fact_type?.split(".")[2] || "" : null, confirmed: [] };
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
    let a = structuredClone(this._draft.sensorBatch);
    a[e].rows[t].kind = i, this._draft = { ...this._draft, sensorBatch: a }, this._errors = [];
  }
  _setSensorBatchRow(e, t, i, a) {
    let s = structuredClone(this._draft.sensorBatch);
    s[e].rows[t].payload[i] = a, this._draft = { ...this._draft, sensorBatch: s }, this._errors = [];
  }
  async _stageSensorBatch() {
    ++this._validateSerial;
    let e = this._draft.sensorBatch, t = Ne(e, this._takenSuggestionIds("sensor")), i = [], a = 0, s = (n, l) => i.push({
      object_kind: "sensor",
      object_id: n,
      field_path: l,
      code: "required",
      params: {}
    });
    for (let n of e) {
      let l = t.slice(a, a + n.rows.length);
      a += n.rows.length, (!(n.where?.scope === "room" ? !!n.where.room_id : n.kind === "environmental" && n.where?.scope === "casa") || !n.confirmed && JSON.stringify(n.where) === JSON.stringify(n.rows[0].suggestion.suggested_location)) && s(l[0].object_id, "/where"), n.rows.forEach((d, h) => {
        if (n.kind !== "evidence") return;
        let _ = l[h].object_id;
        d.kind.trim() || s(_, "/fact_type"), d.payload.physical_evidence_admission || s(
          _,
          "/physical_evidence_admission"
        );
        for (let u of d.suggestion.required_decisions || []) {
          if (u === "/where" || u === "/physical_evidence_admission" || u === "/fact_type" && !d.kind.trim()) continue;
          !(u === "/fact_type" ? d.kind !== d.suggestion.definition.fact_type?.split(".")[2] : JSON.stringify(this._decisionValue(d.payload, u)) !== JSON.stringify(this._decisionValue(d.suggestion.definition, u))) && !d.confirmed.includes(u) && s(_, u);
        }
      });
    }
    if (i.length) {
      this._errors = i;
      return;
    }
    try {
      let n = this._edits;
      for (let l of t) {
        n = k(n, l);
        let r = await this.hass.callWS({
          type: "heima/v3/change_set/validate_edit",
          edit: l,
          change_set: S(this._baseGeneration, n)
        });
        if (r.errors.length) {
          this._errors = r.errors;
          return;
        }
      }
      this._edits = n, this._preview = null, this._operationId = null, this._changeError = null, this._draft = null, this._errors = [], this._validationUnavailable = !1;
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
        let a = kt(e, t, this._takenSuggestionIds("actuator")), s = this._edits;
        for (let n of a) {
          s = k(s, n);
          let l = await this.hass.callWS({
            type: "heima/v3/change_set/validate_edit",
            edit: n,
            change_set: S(this._baseGeneration, s)
          });
          if (l.errors.length) {
            this._errors = l.errors;
            return;
          }
        }
        this._edits = s, this._preview = null, this._operationId = null, this._changeError = null, this._draft = null, this._errors = [], this._validationUnavailable = !1;
      } catch {
        this._validationUnavailable = !0;
      }
  }
  _editSelected() {
    this._deviceFlow = null;
    let e = this._selected;
    if (!e) return;
    let t = e.object_kind === "reaction" ? this._descriptors.find((a) => a.reaction_descriptor_id === e.definition.reaction_descriptor_id) : null, i = Rt(e.object_kind, e.definition);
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
      let i = Ke(this._overview?.automations || []).find((a) => a.key === this._openGroupKey);
      i && this._stageGroupField(i, e, t);
      return;
    }
    this._setDraftPayload(e, $(this._draft.payload, e, t));
  }
  _setDraftPayload(e, t) {
    let i = this._draft, a = i.idEdited || e === `/${i.kind}_id`, s = i.factTypeEdited || e === "/fact_type";
    i.suggestion && !i.suggestionBatch && (e === "/where" || e.startsWith("/where/")) && JSON.stringify(t.where) !== JSON.stringify(i.payload.where) && (t = O(
      i.suggestion,
      t,
      this._takenSuggestionIds(i.kind),
      a,
      s
    )), this._draft = {
      ...i,
      payload: t,
      idEdited: a,
      factTypeEdited: s,
      touchedPaths: [.../* @__PURE__ */ new Set([...i.touchedPaths || [], e])]
    }, this._syncGroupChoice(), this._validateDraft();
  }
  _unionKinds(e) {
    return e === "/interpretation" ? ["mapping_interpretation", "numeric_interpretation", "bucket_interpretation"] : e === "/strategy" ? ["formula_strategy"] : e === "/binding" ? ["state_read_binding", "attribute_read_binding"] : e === "/interpretation/default" ? ["no_default"] : e === "/stability" ? ["window", "stability"] : [];
  }
  _changeArray(e, t) {
    let i = structuredClone(this._draft), a = e.slice(1).split("/"), s = i.payload;
    for (let n of a) s = s[n];
    t === null ? s.push(structuredClone(s[0])) : (s.splice(t, 1), i.groupCreate && e === "/canonical_descriptor_configuration/bundle" && i.memberNames.splice(t, 1)), this._draft = i, this._syncGroupChoice(), this._validateDraft();
  }
  async _validateDraft() {
    let e = this._draft;
    if (this._loadDraftNeed(), e?.groupCreate) {
      this._errors = [];
      return;
    }
    let t = e && P(e.kind, e.payload, e.id);
    if (!t) {
      this._errors = [];
      return;
    }
    let i = e.current ? L(e.current, "replace", e.payload) : U(e.kind, t, e.payload), a = k(this._edits, i), s = ++this._validateSerial;
    this._validationUnavailable = !1;
    try {
      let n = await this.hass.callWS({
        type: "heima/v3/change_set/validate_edit",
        edit: i,
        change_set: S(this._baseGeneration, a)
      });
      s === this._validateSerial && (this._errors = n.errors);
    } catch {
      s === this._validateSerial && (this._validationUnavailable = !0);
    }
  }
  async _loadDraftNeed() {
    let e = this._draft, t = ++this._needSerial;
    if (e?.kind !== "reaction" || e.current || e.payload.subject?.scope !== "room" || !e.payload.subject.room_id) {
      this._draftNeed = null, this._draftNeeds = [], this._draftNeedsLoading = !1, this._draftNeedBinding = null;
      return;
    }
    let i = e.payload, a = { reaction_id: i.reaction_id, room_id: i.subject.room_id };
    this._needMatchesDraft(this._draftNeedBinding) || (this._draftNeed = null), this._draftNeedBinding = a, this._draftNeedsLoading = !!e.goalLabel && !e.needsAnswered;
    let s = U("reaction", i.reaction_id, i);
    try {
      let n = await this.hass.callWS({
        type: "heima/v3/goals/list",
        room_id: i.subject.room_id,
        change_set: S(this._baseGeneration, k(this._edits, s))
      });
      if (t !== this._needSerial || !this._needMatchesDraft(a)) return;
      let l = !this._draft.needsAnswered;
      if (this._draft = { ...this._draft, needsAnswered: !0 }, n.errors?.length || n.goals == null) {
        this._draftNeed = null, this._draftNeeds = [], this._draftNeedsLoading = !1;
        return;
      }
      this._draftNeeds = n.staged_reactions?.find((r) => r.reaction_id === i.reaction_id)?.needs || [], this._draftNeed = this._draftNeeds.find((r) => r.kind === "generated_producer") || null, this._draftNeedsLoading = !1;
      for (let r of this._draftNeeds.filter((d) => d.kind === "channel")) {
        if (this._goalNeedMember(r).actuator_id || this._goalStepMembers(r).some((_) => _.actuator_id)) continue;
        let h = this._goalChannelChoices(r);
        if (h.length === 1) {
          this._bindGoalNeedChoice(r, h[0]);
          break;
        }
      }
      if (l && e.goalLabel) {
        let r = this._goalStepNeeds();
        this._goalStep = r.findIndex((d) => !this._goalStepDone(d)), this._goalStep < 0 && (this._goalStep = r.length);
      }
    } catch {
      t === this._needSerial && this._needMatchesDraft(a) && (this._draft = { ...this._draft, needsAnswered: !0 }, this._draftNeed = null, this._draftNeeds = [], this._draftNeedsLoading = !1);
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
  async _startDeviceFlow(e, t, i = [], a = null) {
    if (await this._ensureDeviceSchema(t)) {
      this._deviceFlow = {
        path: e,
        kind: t,
        pairs: i,
        showAll: !1,
        goalNeed: !!a,
        need: a,
        goalStep: this._draft?.goalLabel ? this._goalStep : null
      };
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
    if (this._deviceFlow.kind === "sensor") return Ue(
      this._needMatchesDraft(this._draftNeedBinding) ? this._draftNeed : null,
      this._suggestions,
      this._formSchemas.sensor?.templates
    ).templates;
    let { path: e, need: t } = this._deviceFlow, i = t ? this._goalNeedMember(t) : e.slice(1).split("/").reduce((a, s) => a?.[s], this._draft.payload);
    return Te(
      i,
      this._draft.payload.subject,
      this._draft.descriptor,
      this._suggestions,
      this._formSchemas.actuator?.templates,
      this._items,
      this._edits
    ).templates;
  }
  _deviceTemplateFor(e) {
    let t = this.hass?.states?.[e.entity_id], i = e.device_class || t?.attributes?.device_class, a = this._deviceFlow;
    if (a.kind === "actuator") {
      let s = a.need ? this._goalNeedMember(a.need) : a.path.slice(1).split("/").reduce((n, l) => n?.[l], this._draft.payload);
      return Et(
        s,
        this._draft.descriptor,
        this._formSchemas.actuator?.templates,
        e.entity_id,
        i
      );
    }
    return this._deviceTemplates().find(({ picker: s = {} }) => (!s.domains?.length || s.domains.includes(e.entity_id.split(".")[0])) && (!s.device_classes?.length || s.device_classes.includes(i)));
  }
  _chooseDeviceSuggestion(e) {
    let t = { ...this._deviceFlow, consumer: this._draft };
    if (this._startSuggestion(e), this._draft && this._draft !== t.consumer) {
      if (t.kind === "sensor" && t.consumer.payload.subject?.scope === "room") {
        let i = O(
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
          requiredDecisions: this._draft.requiredDecisions.filter((a) => a !== "/where")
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
      goalNeed: !0,
      goalStep: this._goalStep
    }, this._chooseDeviceSuggestion(e);
  }
  _goalNeedMember(e) {
    let t = this._draft?.payload?.canonical_descriptor_configuration?.bundle || [], i = e?.actuation_adapter_ids || [], a = t.filter((n) => (this._draft?.descriptor?.member_channel_pairs?.[n.action_intent] || []).some((l) => i.includes(l.actuation_adapter_id))), s = (this._draftNeeds || []).slice(0, (this._draftNeeds || []).indexOf(e)).filter((n) => n.kind === "channel" && n.actuation_adapter_ids?.some((l) => i.includes(l)));
    return a[s.length] || { action_intent: (this._draft?.descriptor?.legal_action_intents || []).find((n) => (this._draft?.descriptor?.member_channel_pairs?.[n] || []).some((l) => i.includes(l.actuation_adapter_id))) };
  }
  _goalNeedLabel(e) {
    return e.kind === "generated_producer" ? this._t("goal_need_presence_sensor") : this._memberKindLabel(this._goalNeedMember(e));
  }
  _goalStepNeeds() {
    let e = /* @__PURE__ */ new Set();
    return (this._draftNeeds || []).filter((t) => {
      if (t.kind !== "channel") return !0;
      let i = this._goalNeedMember(t).action_intent;
      return e.has(i) ? !1 : (e.add(i), !0);
    });
  }
  _goalStepMembers(e) {
    let t = this._goalNeedMember(e).action_intent;
    return (this._draft.payload.canonical_descriptor_configuration.bundle || []).filter((i) => i.action_intent === t);
  }
  _goalStepDone(e) {
    return e.kind === "channel" ? this._goalStepMembers(e).some((t) => t.actuator_id) : e.met;
  }
  _goalPairKey(e) {
    return JSON.stringify([e.actuator_id, e.controlled_channel]);
  }
  _goalChecked(e, t) {
    return this._goalCheckedPairs?.[t] || this._goalStepMembers(e).filter((i) => i.actuator_id).map((i) => this._goalPairKey(i));
  }
  _setGoalChecked(e, t) {
    this._goalCheckedPairs = { ...this._goalCheckedPairs, [e]: t };
  }
  _memberKindLabel(e) {
    return new Intl.ListFormat(this.hass?.locale?.language || "en", { type: "disjunction" }).format([...new Set((this._draft?.descriptor?.member_channel_pairs?.[e.action_intent] || []).map((t) => t.channel_kind))].map((t) => this._t(`choice.channel_kind.${t}`) || t));
  }
  _goalChannelChoices(e) {
    return qe(
      this._goalNeedMember(e),
      this._draft.payload.subject,
      this._draft.descriptor,
      this._items,
      this._edits,
      (t) => this._entityName(t)
    );
  }
  _goalActuatorName(e) {
    let t = x("actuator", this._items, this._edits).find((i) => i.id === e);
    return this._objectName("actuator", t?.definition, e);
  }
  _bindGoalNeedChoice(e, t) {
    let i = this._draft.payload.canonical_descriptor_configuration.bundle, a = this._goalNeedMember(e), s = i.indexOf(a);
    if (s < 0) return;
    let n = [...i];
    n[s] = {
      ...a,
      actuator_id: t.actuator_id,
      controlled_channel: t.controlled_channel
    }, this._setDraftPayload(
      "/canonical_descriptor_configuration/bundle",
      $(this._draft.payload, "/canonical_descriptor_configuration/bundle", n)
    );
  }
  _bindGoalNeedChoices(e, t, i = !0) {
    if (!t.length) return;
    let a = this._draft.payload.canonical_descriptor_configuration.bundle, s = this._goalStepMembers(e), n = a.indexOf(s[0]);
    if (n < 0 || a.length - s.length + t.length > this._draft.descriptor.max_actuation_members) return;
    let l = new Map(s.filter((_) => _.actuator_id).map((_) => [this._goalPairKey(_), _])), r = s[0], d = t.map((_) => l.get(this._goalPairKey(_)) || {
      ...r,
      actuator_id: _.actuator_id,
      controlled_channel: _.controlled_channel,
      parameters: structuredClone(r.parameters)
    }), h = [...a];
    h.splice(n, s.length, ...d), this._setDraftPayload(
      "/canonical_descriptor_configuration/bundle",
      $(this._draft.payload, "/canonical_descriptor_configuration/bundle", h)
    ), this._goalChangeStep = null, this._goalCheckedPairs = {}, i && (this._goalStep += 1);
  }
  _renderGoalNeedCards() {
    if (!this._draft?.goalLabel) return "";
    if (this._draftNeedsLoading) return c`<section class="goal-steps"><p>${this._t("loading")}</p></section>`;
    let e = this._goalStepNeeds(), t = Math.min(this._goalStep || 0, e.length), i = e[t], a = new Set((i?.suggestion_keys || []).map((f) => `${f.source}\0${f.source_id}`)), s = (this._suggestions || []).filter((f) => !f.dismissed && f.room_id === this._draft.payload.subject.room_id && a.has(`${f.key.source}\0${f.key.source_id}`)), n = i?.kind === "generated_producer" ? "/canonical_descriptor_configuration/trigger" : null, l = i?.kind === "channel" ? this._goalNeedMember(i) : null, r = l ? this._goalChannelChoices(i) : [], d = l ? this._goalStepMembers(i) : [], h = d.filter((f) => f.actuator_id), _ = this._goalChangeStep === t, u = i ? this._goalNeedLabel(i) : "", p = l ? this._goalChecked(i, t) : [], m = r.filter((f) => p.includes(this._goalPairKey(f))), b = l ? this._draft.descriptor.max_actuation_members - (this._draft.payload.canonical_descriptor_configuration.bundle.length - d.length) : 0, v = t > 0 ? c`<ha-button @click=${() => {
      this._goalStep = t - 1, this._goalChangeStep = null, this._goalCheckedPairs = {};
    }}>${this._t("goal_back")}</ha-button>` : "";
    return c`<section class="goal-steps"><nav aria-label=${this._t("goal_steps")}>
      <p>${this._t("goal_step_counter", { step: t + 1, total: e.length + 1 })}</p>
      ${e.map((f, g) => c`<ha-button aria-current=${g === t ? "step" : "false"}
        @click=${() => {
      this._goalStep = g, this._goalChangeStep = null, this._goalCheckedPairs = {};
    }}>${this._goalNeedLabel(f)}
        ${this._goalStepDone(f) ? this._t("goal_step_done") : ""}</ha-button>`)}
      <ha-button aria-current=${t === e.length ? "step" : "false"}
        @click=${() => {
      this._goalStep = e.length;
    }}>${this._t("goal_step_review")}</ha-button></nav>
      ${i ? c`<div class="suggestions"><h3>${h.length ? `${u}: ${new Intl.ListFormat(
      this.hass?.locale?.language || "en",
      { type: "conjunction" }
    ).format(h.map((f) => this._goalActuatorName(f.actuator_id)))}` : l && r.length > 1 ? this._t("goal_which", { step: u }) : u}</h3>
      ${l && (_ || !h.length && r.length > 1) ? c`${r.map((f) => c`<label><ha-checkbox
          .checked=${p.includes(this._goalPairKey(f))}
          ?disabled=${!p.includes(this._goalPairKey(f)) && p.length >= b}
          @change=${(g) => {
      let j = this._goalPairKey(f);
      this._setGoalChecked(t, g.target.checked ? [...p, j] : p.filter((M) => M !== j));
    }}></ha-checkbox>
          ${f.label}</label>`)}
          <ha-button class="primary" ?disabled=${!m.length}
            @click=${() => this._bindGoalNeedChoices(i, m)}>
            ${this._t(
      m.length > 1 ? "goal_use_selection" : "goal_use_this",
      m.length > 1 ? { count: m.length } : { step: u }
    )}</ha-button>${v}` : h.length ? c`<p>${this._t("goal_step_done")}</p>
          <ha-button @click=${() => {
      this._goalChangeStep = t, this._goalCheckedPairs = {};
    }}
            >${this._t("change")}</ha-button>
          <ha-button class="primary" @click=${() => {
      this._goalStep = t + 1;
    }}
            >${this._t("goal_step_next")}</ha-button>${v}` : i.met && !l ? c`<p>${this._t("goal_step_done")}</p>
          <ha-button class="primary" @click=${() => {
      this._goalStep = t + 1;
    }}
            >${this._t("goal_step_next")}</ha-button>${v}` : s.map((f, g) => c`<div class="suggestion"><strong>${this._suggestionTitle(f)}</strong>
        <p>${this._suggestionSummary(f)}</p><ha-button
        class=${g === 0 ? "primary" : ""}
        ?disabled=${this._isSuggestionStaged(f)}
        @click=${() => this._chooseGoalNeedSuggestion(f)}>${this._t(this._isSuggestionStaged(f) ? "suggestion_staged" : "accept_suggestion")}</ha-button>
      </div>`)}
      ${!h.length && !r.length && !s.length && !i.met ? c`<ha-button class="primary"
        @click=${() => {
      this._startDeviceFlow(
        n,
        i.kind === "generated_producer" ? "sensor" : "actuator",
        this._draft.descriptor?.member_channel_pairs?.[this._goalNeedMember(i).action_intent] || [],
        i.kind === "channel" ? i : null
      );
    }}>
        ${this._t("create_from_ha_entity")}</ha-button>` : ""}
      ${this._deviceFlow && (this._deviceFlow.goalNeed ? this._deviceFlow.need === i : this._deviceFlow.path === n) ? this._renderDeviceOffers() : ""}
      ${!h.length && !r.length ? v : ""}</div>` : v}</section>`;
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
        let a = X(e, t.pairs);
        a && (i = $(i, `${t.path}/actuator_id`, a.actuator_id), i = $(
          i,
          `${t.path}/controlled_channel`,
          a.controlled_channel
        ));
      }
    this._deviceFlow = null, this._draft = { ...t.consumer, payload: i }, t.goalStep != null && t.consumer.goalLabel && (this._goalStep = t.goalStep + 1), this._syncGroupChoice(), this._addedToConsumer = this._t(
      "added_to_consumer",
      { object: e.display_name || this._entityName(e.entity_id || e.binding?.entity_id) || e.entity_id || e.binding?.entity_id || e.sensor_id || e.actuator_id }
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
        object_id: P(this._draft.kind, this._draft.payload),
        field_path: e,
        code: "required",
        params: {}
      }];
      return;
    }
    if (this._draft.question && !this._draft.questionAnswer) {
      this._errors = [{ object_kind: this._draft.kind, object_id: P(
        this._draft.kind,
        this._draft.payload
      ), field_path: "/channels", code: "required", params: {} }];
      return;
    }
    let { kind: t, id: i, payload: a } = this._draft, s = P(t, a, i);
    if (!s) {
      this._errors = [{ object_kind: t, object_id: s, field_path: null, code: "required", params: {} }];
      return;
    }
    let n = this._draft.current ? L(this._draft.current, "replace", a) : U(t, s, a), l = k(this._edits, n);
    try {
      let r = await this.hass.callWS({
        type: "heima/v3/change_set/validate_edit",
        edit: n,
        change_set: S(this._baseGeneration, l)
      });
      if (this._errors = r.errors, r.errors.length) return;
      if (this._edits = l, this._preview = null, this._operationId = null, this._changeError = null, this._validationUnavailable = !1, t === "reaction" && (this._deviceFlow = null), this._deviceFlow && this._draft.deviceFlow === !0) {
        this._finishDeviceFlow(a);
        return;
      }
      if (this._producerFlow?.step === "sensor") {
        this._startFusionProducer({
          fact_type: a.fact_type,
          where: a.where,
          unit: a.unit
        });
        return;
      }
      if (this._producerFlow?.step === "fusion") {
        this._finishProducerFlow(a);
        return;
      }
      let [d, ...h] = this._draft.suggestionQueue || [];
      this._draft = null, d && (this._startSuggestion(d), this._draft = { ...this._draft, suggestionQueue: h }), this.requestUpdate();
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
    let e = this._producerTemplates().flatMap((a) => a.picker?.device_classes || []), t = (this._items.sensor || []).map((a) => ({
      id: a.object_id,
      definition: a.definition
    })), i = this._edits.filter((a) => a.operation === "add" && a.object_kind === "sensor").map((a) => ({ id: a.object_id, definition: a.payload }));
    return [...t, ...i].filter((a) => e.includes(a.definition?.expected_device_class));
  }
  _producerTemplateFor(e) {
    let t = this.hass?.states?.[e.entity_id], i = e.device_class || t?.attributes?.device_class;
    return this._producerTemplates().find(({ picker: a = {} }) => (!a.domains?.length || a.domains.includes(e.entity_id.split(".")[0])) && (!a.device_classes?.length || a.device_classes.includes(i)));
  }
  _producerEntityChoices() {
    return this._producerEntities.filter((e) => this._producerTemplateFor(e) && (this._producerFlow.showAll || !e.disabled_by && !e.hidden_by && !e.entity_category));
  }
  _groupMembers(e) {
    let t = this.hass?.states?.[e]?.attributes || {};
    for (let i of ["entity_id", "group_entities"]) {
      let a = t[i], s = a instanceof Set ? [...a] : a;
      if (Array.isArray(s) && s.length && s.every((n) => typeof n == "string" && n.includes(".")))
        return s;
    }
    return null;
  }
  _actuatorGroupOverlaps() {
    let e = this._draft?.payload?.entity_id;
    if (!e) return [];
    let t = this._groupMembers(e), i = (this._items.actuator || []).map((s) => ({
      id: s.object_id,
      definition: s.definition
    })), a = this._edits.filter((s) => s.object_kind === "actuator" && s.operation === "add").map((s) => ({ id: s.object_id, definition: s.payload }));
    return [...i, ...a].filter((s) => s.id !== this._draft.id && s.definition?.entity_id && (t?.includes(s.definition.entity_id) || this._groupMembers(s.definition.entity_id)?.includes(e))).map((s) => s.definition.display_name || s.id);
  }
  _createProducerSensor(e) {
    let t = this._producerEntities.find((a) => a.entity_id === e) || { entity_id: e }, i = this._producerTemplateFor(t);
    if (i)
      return this._producerFlow = { ...this._producerFlow, step: "sensor" }, this._startDraft("sensor"), this._chooseTemplate(i.template_id), this._prefillTemplateEntity(e);
  }
  _startFusionProducer(e) {
    this._deviceFlow = null;
    let t = this._producerFlow, i = t.requirement, a = this._formSchemas.fusion_rule, s = ie(a), n = t.consumer.payload.subject;
    s.strategy = {
      kind: "formula_strategy",
      formula_id: i.fusion.strategy_id,
      configuration: {
        ...i.fusion.parameters,
        source_unit: e.unit,
        entry_threshold: null,
        exit_threshold: null
      }
    }, s.inputs = [{
      fact_type: e.fact_type,
      where: structuredClone(e.where),
      previous_cycle: !1
    }], s.where = i.location_kinds.includes(n?.scope) ? structuredClone(n) : s.where, s.produces = i.fact_type || "", s.fusion_id = "", this._producerFlow = { ...t, step: "fusion", input: e }, this._draft = {
      kind: "fusion_rule",
      id: "",
      payload: s,
      schema: a,
      requiredDecisions: [
        "/fusion_id",
        ...i.fact_type ? [] : ["/produces"],
        "/strategy/configuration/entry_threshold",
        "/strategy/configuration/exit_threshold",
        ...i.location_kinds.includes(n?.scope) ? [] : ["/where"]
      ],
      decisionBaseline: structuredClone(s)
    }, this._errors = [], this._revealDraft();
  }
  _finishProducerFlow(e) {
    let { consumer: t, path: i } = this._producerFlow, a = $(t.payload, i, e.produces);
    a = $(a, i.replace(/\/fact_type$/, "/where"), e.where), this._producerFlow = null, this._draft = { ...t, payload: a }, this._addedToConsumer = this._t(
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
    let a = (l) => q(
      { reference: "actuator" },
      l,
      "",
      this._items,
      this._edits,
      () => l,
      this.hass?.locale?.language || "en",
      (r, d) => this._objectName(r, d, l)
    ), s = Zt(
      e,
      t,
      this._takenSuggestionIds("reaction"),
      a,
      i
    ), n = this._edits;
    this._validationUnavailable = !1;
    try {
      for (let l of s) {
        n = k(n, l);
        let r = await this.hass.callWS({
          type: "heima/v3/change_set/validate_edit",
          edit: l,
          change_set: S(this._baseGeneration, n)
        });
        if (r.errors.length) {
          this._errors = r.errors;
          return;
        }
      }
      this._edits = n, this._preview = null, this._operationId = null, this._changeError = null, this._draft = null, this._errors = [], this.requestUpdate();
    } catch {
      this._validationUnavailable = !0;
    }
  }
  async _stageReactionRename() {
    if (this._address.type !== "reaction" || !this._selected) return;
    let e = pe(this._selected, this._renameName);
    e.payload.group_label = this._renameGroup || null;
    let t = k(this._edits, e);
    this._validationUnavailable = !1;
    try {
      let i = await this.hass.callWS({
        type: "heima/v3/change_set/validate_edit",
        edit: e,
        change_set: S(this._baseGeneration, t)
      });
      if (this._errors = i.errors, i.errors.length) return;
      this._edits = t, this._preview = null, this._operationId = null, this._changeError = null, this.requestUpdate();
    } catch {
      this._validationUnavailable = !0;
    }
  }
  async _stageGroupRename(e) {
    let t = e.members.map((s) => (this._items.reaction || []).find((n) => n.object_id === s.reaction_id));
    if (t.some((s) => !s)) return;
    let i = Jt(t, this._groupLabels[e.key] ?? e.label), a = this._edits;
    try {
      for (let s of i) {
        a = k(a, s);
        let n = await this.hass.callWS({
          type: "heima/v3/change_set/validate_edit",
          edit: s,
          change_set: S(this._baseGeneration, a)
        });
        if (n.errors.length) {
          this._errors = n.errors;
          return;
        }
      }
      this._edits = a, this._preview = null, this._operationId = null, this._changeError = null, this._errors = [], this.requestUpdate();
    } catch {
      this._validationUnavailable = !0;
    }
  }
  async _stageGroupField(e, t, i) {
    let a = e.members.map((l) => (this._items.reaction || []).find((r) => r.object_id === l.reaction_id));
    if (a.some((l) => !l) || !Je(a, this._edits)?.some((l) => l.path === t && l.editableMemberIds.length)) return;
    let s = Yt(a, this._edits, t, i), n = this._edits;
    this._validationUnavailable = !1;
    try {
      for (let l of s) {
        n = k(n, l);
        let r = await this.hass.callWS({
          type: "heima/v3/change_set/validate_edit",
          edit: l,
          change_set: S(this._baseGeneration, n)
        });
        if (r.errors.length) {
          this._errors = r.errors;
          return;
        }
      }
      this._edits = n, this._preview = null, this._operationId = null, this._changeError = null, this._errors = [], this.requestUpdate();
    } catch {
      this._validationUnavailable = !0;
    }
  }
  async _stageRemove(e = this._selected) {
    if (!e) return;
    let t = L(e, "remove"), i = k(this._edits, t);
    this._validationUnavailable = !1;
    try {
      let a = await this.hass.callWS({
        type: "heima/v3/change_set/validate_edit",
        edit: t,
        change_set: S(this._baseGeneration, i)
      });
      if (this._errors = a.errors, a.errors.length) return;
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
    let i = this._descriptors.find((a) => a.reaction_descriptor_id === e.payload?.reaction_descriptor_id) || null;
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
          change_set: S(this._baseGeneration, this._edits)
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
          this._edits = k(
            this._edits,
            L(i.object, "replace", i.object.definition)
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
      let e = [...new Set(this._edits.map((l) => l.object_kind))], t = await Promise.all(e.map((l) => this.hass.callWS({ type: "heima/v3/objects/list", object_kind: l }))), i = Be(t), a = Object.fromEntries(e.map((l, r) => [l, t[r].objects])), { edits: s, conflicts: n } = qt(this._edits, a);
      this._edits = s, this._conflicts = n, this._baseGeneration = i, this._preview = null, this._operationId = null, n.length ? this._changeError = "resolve_conflicts" : (this._changeError = null, this._busyChange = !1, await this._previewChanges()), this.requestUpdate();
    } catch {
      this._changeError = "rebase_failed";
    }
  }
  async _applyChanges() {
    if (!(!Me(this._preview) || this._conflicts.length || this._busyChange)) {
      this._busyChange = !0, this._changeError = null, this._operationId = Ot(this._operationId);
      try {
        await this.hass.callWS({
          type: "heima/v3/change_set/apply",
          change_set: S(this._baseGeneration, this._edits),
          impact_fingerprint: It(this._preview),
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
    return c`<ha-card class="change-set" aria-label=${this._t("change_set")}>
      <ha-button class="change-summary" aria-expanded=${String(this._showChanges)}
        @click=${() => {
      this._showChanges = !this._showChanges;
    }}>
        ${this._t("review_changes", { count: this._edits.length })}</ha-button>
      ${this._showChanges ? c`
      <ul class="rows">${this._edits.map((t) => c`<li class="row">
        <span class="nm">${this._t(`operation.${t.operation}`)} ${this._t(`kind.${t.object_kind}`)}
          <code>${t.object_id}</code></span>
        ${t.operation === "add" ? c`<ha-button @click=${() => this._editStagedAdd(t)}>
          ${this._t("edit_again")}</ha-button>` : ""}
        <ha-button @click=${() => this._discardEdit(t)}>${this._t("discard_edit")}</ha-button>
      </li>`)}</ul>
      <ha-button ?disabled=${this._busyChange || !!this._conflicts.length}
        @click=${() => this._previewChanges()}>${this._t("preview_changes")}</ha-button>
      ${this._changeError ? c`<p role="alert">${this._t(this._changeError)}</p>` : ""}
      ${this._conflicts.map(({ edit: t, current: i }) => c`<p role="alert">
        ${this._t("edit_conflict", { kind: this._t(`kind.${t.object_kind}`), id: t.object_id })}
        ${i ? this._t("current_definition", { value: JSON.stringify(i.definition) }) : this._t("object_removed")}
        ${t.operation === "add" ? c`<ha-button @click=${() => this._editStagedAdd(t)}>
          ${this._t("edit_again")}</ha-button>` : ""}
        <ha-button @click=${() => this._discardEdit(t)}>${this._t("discard_edit")}</ha-button></p>`)}
      ${e ? c`<div class="preview">
        <section><h3>${this._t("what_changes")}</h3>
          ${(e.changes || []).map((t) => c`<article><strong>${this._t(`kind.${t.object_kind}`)} ${t.object_id}</strong>
            <span>${this._t(`operation.${t.operation}`)}</span>
            ${t.operation === "replace" && !t.fields.length ? c`<p>${this._t("preview_no_field_change")}</p>` : c`<ul>${t.fields.map((i) => c`<li>${i.field_path}:
                ${JSON.stringify(i.old)} → ${JSON.stringify(i.new)}</li>`)}</ul>`}
            ${t.object_kind === "reaction" && t.operation === "replace" ? c`<p>${this._t("reaction_adopted_trial", { id: t.object_id })}</p>` : ""}
          </article>`)}</section>
        <section><h3>${this._t("house_effects")}</h3>
          ${e.impact?.entries.length ? c`${(() => {
      let t = Ut(e.impact.entries, this._reactionItems);
      return c`${e.impact.entries.map((i) => {
        let a = t.includes(i.consumer_id);
        return c`<p>
              ${this._t(a ? `impact.${i.classification}_reaction` : `impact.${i.classification}`, { id: i.consumer_id })}
              ${a ? c`<ha-button ?disabled=${this._busyChange}
                @click=${() => this._adoptReactions([i.consumer_id])}>${this._t("adopt_change")}</ha-button>` : ""}
            <ha-button @click=${() => this._navigate(i.layer === "layer5" ? "automations" : "devices")}>
              ${this._t("open_related")}</ha-button></p>`;
      })}${t.length > 0 ? c`<ha-button ?disabled=${this._busyChange}
              @click=${() => this._adoptReactions(t)}>${this._t("adopt_all")}</ha-button>` : ""}`;
    })()}` : c`<p class="hint">${this._t("no_effects")}</p>`}</section>
        <section><h3>${this._t("blocking_errors")}</h3>
          ${e.errors.length ? e.errors.map((t) => c`<p role="alert">
            ${t.params?.reference_kind === "household_consent_authority" ? c`${this._t("remove_consent_authority_first", { id: t.object_id })}
                <ha-button @click=${() => this._navigate("people")}>${this._t("open_related")}</ha-button>` : c`${this._errorObject(t)} ${this._errorText(t)}`}
            ${t.field_path || ""}</p>`) : c`<p class="ok-item">${this._t("no_errors")}</p>`}</section>
        <ha-button class="primary" ?disabled=${this._busyChange || !Me(e)}
          @click=${() => this._applyChanges()}>${this._t("apply_changes")}</ha-button>
      </div>` : ""}` : ""}
    </ha-card>`;
  }
  // The object whose form shows the errors; others keep their own reference (Layer 8 §6.3).
  _errorOwner() {
    if (this._draft) {
      let { kind: e, id: t, payload: i } = this._draft;
      return { kind: e, id: P(e, i, t) };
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
      let i = e.slice(1).split("/").reduce((a, s) => a?.[s], this._draft.payload);
      return i === null || i === "" || i === void 0 ? { ...t, code: "required" } : t;
    }) : He(this._errors, e, this._errorOwner());
  }
  _renderErrors(e) {
    return this._visibleFieldErrors(e).map((t) => this._renderError(t));
  }
  _producerRequirementCard(e, t, i) {
    if (!this._visibleFieldErrors(e).some((d) => d.code === "unknown_reference")) return "";
    let { kind: a, id: s } = this._errorOwner(), n = q(
      { reference: a },
      s,
      "",
      this._items,
      this._edits,
      (d) => this._t(d),
      this.hass?.locale?.language || "en",
      (d, h) => this._objectName(d, h, s)
    ), l = t.fact_type || (t.slot ? `slot.${t.slot}` : i), r = { source: "producer_requirement", source_id: `${a}:${s}:${e}` };
    return c`<div class="suggestion producer-requirement" data-source=${r.source}
      data-source-id=${r.source_id}>
      <p>${l} · ${n}</p>
      <ha-button @click=${() => this._startProducerFlow(e, t)}>${this._t("accept_suggestion")}</ha-button>
    </div>`;
  }
  _schemaPath(e, t) {
    return `${e}${t}` || e || "";
  }
  _schemaFieldName(e, t) {
    return this._schemaPath(t, e.field_path).split("/").filter(Boolean).at(-1) || this._draft.kind;
  }
  _setSchemaField(e, t, i) {
    let a = this._draft.payload, s;
    if (i.choice_values) {
      let n = i.choices.indexOf(t), l = i.choice_values[n];
      if (s = a, i.field_path === "") {
        let r = a;
        for (let d of e.slice(1).split("/"))
          r = r?.[d.replaceAll("~1", "/").replaceAll("~0", "~")];
        r === null && (s = $(s, e, {}));
      }
      for (let [r, d] of Object.entries(l || {}))
        s = $(s, `${e}${r}`, d);
    } else i.widget === "number" ? s = $(a, e, t === "" ? null : Number(t)) : i.widget === "boolean" ? s = $(a, e, t === "" ? null : t === "true") : s = $(a, e, t);
    this._setDraftPayload(e, s);
  }
  _renderSchemaFields(e, t, i = "", a = !1, s = "", n = !1, l = "") {
    let r = (p) => {
      let m = this._schemaPath(i, p.field_path), b = p.field_path.split("/").at(-1), v = this._draft?.suggestion && this._draft?.decisionBaseline && m.slice(1).split("/").reduce(
        (g, j) => g?.[j],
        this._draft.decisionBaseline
      ) != null;
      return !(this._draft?.deviceFlow && m === "/hold_duration" || p.widget === "variant" && t?.[b]?.scope === "room" || t?.scope === "room" && ["room_id", "scope"].includes(b)) && !ce(this._draft?.requiredDecisions || [], m) && (!!p.advanced || !!v);
    }, h = e.filter((p) => r(p) === a).map((p) => this._renderSchemaField(
      p,
      t,
      i,
      !1,
      s,
      n,
      l
    )), _ = a ? [] : e.filter(r);
    if (!_.length) return h;
    let u = _.some((p) => {
      let m = this._schemaPath(i, p.field_path);
      return this._errors.some((b) => (b.field_path === m || b.field_path?.startsWith(`${m}/`)) && (this._draft?.saveAttempted || (this._draft?.touchedPaths || []).some((v) => v === m || v.startsWith(`${m}/`))));
    });
    return [...h, c`<ha-expansion-panel ?open=${u}><summary>${this._t("advanced")}</summary>
      ${_.map((p) => this._renderSchemaField(
      p,
      t,
      i,
      !0,
      s,
      n,
      l
    ))}</ha-expansion-panel>`];
  }
  _renderSchemaField(e, t, i, a = !1, s = "", n = !1, l = "") {
    let r = this._schemaPath(i, e.field_path), d = e.field_path === "" ? s : this._schemaFieldName(e, i), h = e.required_decision || ce(this._draft?.requiredDecisions || [], r), _ = e.field_path === "" ? t : t?.[d], u = `${this._t(`field.${d}`)}${h ? ` \xB7 ${this._t("required_field")}` : ""}`, p = T(
      r,
      this._draft?.current?.object_kind,
      this._draft?.current?.editable_fields
    );
    if (e.widget === "object") return c`<fieldset><legend>${u}</legend>
      ${this._renderErrors(r)}${this._renderSchemaFields(
      e.item_fields || [],
      _ || {},
      r,
      !1,
      d,
      !1,
      l
    )}</fieldset>`;
    if (e.widget === "list") {
      let m = Array.isArray(_) ? _ : [], b = e.length !== null && e.length !== void 0;
      return c`<fieldset><legend>${u}</legend>${this._renderErrors(r)}
        ${m.map((v, f) => {
        let g = `${r}/${f}`;
        return c`<div class="array-item">${this._renderErrors(g)}
            ${this._renderSchemaFields(e.item_fields || [], v, g, !1, d, !1, l)}
            ${!p && !b ? c`<ha-button @click=${() => this._removeSchemaItem(r, f)}>${this._t("remove_item")}</ha-button>` : ""}
          </div>`;
      })}
        ${!p && !b ? c`<ha-button @click=${() => this._addSchemaItem(r, e.item_fields || [])}>${this._t("add_item")}</ha-button>` : ""}
      </fieldset>`;
    }
    if (e.widget === "map") return c`<fieldset><legend>${u}</legend>${this._renderErrors(r)}
      ${Object.entries(_ || {}).map(([m, b]) => {
      let v = `${r}/${m.replaceAll("~", "~0").replaceAll("/", "~1")}`;
      return c`<div class="array-item"><ha-input aria-label=${this._t("map_key")}
          .value=${m} ?readonly=${p} @change=${(f) => this._renameMapKey(r, m, f.target.value)}></ha-input>
          ${this._renderSchemaFields(e.item_fields || [], b, v, !1, d, !0, l)}
          ${p ? "" : c`<ha-button @click=${() => this._removeMapItem(r, m)}>${this._t("remove_item")}</ha-button>`}</div>`;
    })}
      ${p ? "" : c`<ha-button @click=${() => this._addMapItem(r, e.item_fields || [])}>${this._t("add_item")}</ha-button>`}
    </fieldset>`;
    if (e.widget === "variant") {
      let m = Oe(e, _);
      if (_?.scope === "room" && _.room_id && m?.widget === "object") {
        let f = r === "/where" && this._draft?.kind === "sensor" && [this._draft.suggestion?.template_id, this._draft.templateChoice].some((g) => g?.startsWith("layer2.environmental."));
        return c`<ha-expansion-panel><summary>${this._t(
          "room_summary",
          { room: this._roomName(_.room_id) }
        )} · ${this._t("change_room")}</summary>
          <ha-select .label=${this._t(`field.${d}`)} .value=${m.variant}
            @change=${(g) => this._replaceSchemaValue(
          r,
          e.variants.find((j) => j.variant === g.target.value)?.default ?? null
        )}>
            ${(e.variants || []).map((g) => c`<option value=${g.variant}
              ?selected=${m.variant === g.variant}>${this._t(f && g.variant === "casa" ? "scope.casa.outdoor" : `variant.${d}.${g.variant}`) || this._t(`variant.${g.variant}`)}</option>`)}</ha-select>
          ${f ? c`<p class="hint">${this._t("scope.casa.outdoor.help")}</p>` : ""}
          ${this._renderSchemaFields((m.item_fields || []).filter((g) => !["/zone_id", "/room_ids"].includes(g.field_path)), _, r, !1, d)}
          ${this._renderErrors(r)}</ha-expansion-panel>`;
      }
      let b = r === "/where" && this._draft?.kind === "sensor" && [this._draft.suggestion?.template_id, this._draft.templateChoice].some((f) => f?.startsWith("layer2.environmental.")), v = (f) => b && f === "casa" ? "scope.casa.outdoor" : `variant.${d}.${f}`;
      return c`<fieldset>${n ? "" : c`<legend>${u}</legend>`}
        <ha-select .label=${this._t(`field.${d}`)} .value=${m?.variant || ""} ?disabled=${p}
          @change=${(f) => this._replaceSchemaValue(
        r,
        e.variants.find((g) => g.variant === f.target.value)?.default ?? null
      )}>
          <option value="">${this._t("choose_variant")}</option>${(e.variants || []).map((f) => c`
            <option value=${f.variant} ?selected=${m?.variant === f.variant}>
              ${this._t(v(f.variant)) || this._t(`variant.${f.variant}`)}</option>`)}</ha-select>
        ${b ? c`<p class="hint">${this._t("scope.casa.outdoor.help")}</p>` : ""}
        ${m?.widget === "list" ? this._renderSchemaField({
        ...e,
        widget: "list",
        item_fields: m.item_fields,
        default: m.default
      }, t, i) : ""}
        ${m?.widget === "object" && m.item_fields ? this._renderSchemaFields(
        m.item_fields.filter((f) => !Object.keys(m.match || {}).some((g) => (g.startsWith("/") ? g.slice(1).split("/")[0].replaceAll("~1", "/").replaceAll("~0", "~") : g) === f.field_path.slice(1))),
        _,
        r,
        !1,
        d,
        !1,
        this._t(v(m.variant))
      ) : ""}
        ${m && m.variant !== "null" && !m.item_fields && m.widget !== "object" ? this._renderSchemaScalar(m, _, r, d, h, p, u, !0) : ""}
        ${this._renderErrors(r)}</fieldset>`;
    }
    return this._renderSchemaScalar(
      e,
      _,
      r,
      d,
      h,
      p,
      u,
      n,
      l
    );
  }
  _replaceSchemaValue(e, t) {
    let i = structuredClone(this._draft.payload), a = e.slice(1).split("/").map((n) => n.replaceAll("~1", "/").replaceAll("~0", "~")), s = i;
    for (let n of a.slice(0, -1)) s = s[n];
    s[a.at(-1)] = structuredClone(t), this._setDraftPayload(e, i);
  }
  _renderSchemaScalar(e, t, i, a, s, n, l = this._t(`field.${a}`), r = !1, d = "") {
    let h = this._t(`field.${a}`);
    if (this._draft?.templateChoice && (this._draft.kind === "sensor" && i === "/binding/entity_id" || this._draft.kind === "actuator" && i === "/entity_id")) return "";
    if (e.widget === "choice") {
      let _ = e.reference ? xt(e, t, this._items, this._edits) : { choices: e.choices || [], values: e.choice_values, selected: t ?? "" }, u = this.hass?.locale?.language || "en";
      return c`<label>${r ? "" : l}<ha-select .label=${h}
         .value=${_.selected}
        ?required=${s} ?disabled=${n} @change=${(p) => this._setSchemaField(
        i,
        p.target.value,
        { ...e, choices: _.choices, choice_values: _.values }
      )}>
        <option value=""></option>${_.choices.map((p) => c`<option value=${p}
          ?selected=${p === _.selected}>
          ${e.reference ? q(
        e,
        p,
        a,
        this._items || {},
        this._edits || [],
        (m) => this._t(m),
        u,
        (m, b) => this._objectName(m, b, p)
      ) : this._t(`choice.${a}.${p}`) || p}</option>`)}</ha-select>
        ${this._renderErrors(i)}</label>${e.requirement?.fusion && !n ? c`
          <ha-button @click=${() => this._startProducerFlow(i, e.requirement)}
            >${this._t("create_from_ha_entity")}</ha-button>` : ""}
        ${e.requirement && !n ? this._producerRequirementCard(
        i,
        e.requirement,
        d
      ) : ""}`;
    }
    if (e.widget === "ha_picker") {
      let _ = e.picker?.registry, u = e.picker || {}, p = (m) => this._setHAPickerField(
        i,
        m.detail?.value ?? m.target.value ?? null,
        _
      );
      return _ === "entity" ? c`<label>${r ? "" : l}<ha-entity-picker
        aria-label=${l}
        .hass=${this.hass} .value=${t ?? ""}
        .includeDomains=${u.domains?.length ? u.domains : void 0}
        .includeDeviceClasses=${u.device_classes?.length ? u.device_classes : void 0}
        ?disabled=${n}
        ?required=${s} @value-changed=${p} @change=${p}></ha-entity-picker>
        ${this._renderErrors(i)}</label>` : _ === "area" ? c`<label>${r ? "" : l}<ha-area-picker
        aria-label=${l} .hass=${this.hass}
        .value=${t ?? ""} ?disabled=${n} ?required=${s}
        @value-changed=${p} @change=${p}></ha-area-picker>${this._renderErrors(i)}</label>` : _ === "device" ? c`<label>${r ? "" : l}<ha-device-picker
        aria-label=${l} .hass=${this.hass}
        .value=${t ?? ""} ?disabled=${n} ?required=${s}
        @value-changed=${p} @change=${p}></ha-device-picker>${this._renderErrors(i)}</label>` : c`<label>${r ? "" : l}<ha-generic-picker
        aria-label=${l} .label=${l} .value=${t ?? ""}
        .getItems=${this._personPickerItems} .valueRenderer=${(m) => this._haPersons.find((b) => b.id === m)?.name || m}
        ?disabled=${n} ?required=${s} @value-changed=${p}>
        </ha-generic-picker>${this._renderErrors(i)}</label>`;
    }
    return e.widget === "boolean" ? c`<label>${r ? "" : l}<ha-select
      .label=${h}  .value=${t === null ? "" : String(t)}
      ?required=${s} ?disabled=${n} @change=${(_) => this._setSchemaField(i, _.target.value, e)}>
      <option value=""></option><option value="true">${this._t("yes")}</option><option value="false">${this._t("no")}</option>
      </ha-select>${this._renderErrors(i)}</label>` : e.widget === "duration" ? c`<label>${r ? "" : l}<ha-input type="number"
      .label=${h}
      .value=${t?.seconds ?? ""} ?readonly=${n} @input=${(_) => this._setField(
      `${i}/seconds`,
      _.target.value === "" ? null : Number(_.target.value)
    )}></ha-input>${this._renderErrors(i)}</label>` : c`<label>${r ? "" : l}<ha-input type=${e.widget === "number" ? "number" : "text"}
      .label=${h}
      .value=${t ?? ""} ?required=${s} ?readonly=${n}
      @input=${(_) => this._setSchemaField(i, _.target.value, e)}></ha-input>${this._renderErrors(i)}</label>`;
  }
  async _setHAPickerField(e, t, i) {
    if (this._setField(e, t), !t) {
      i === "person" && e === "/ha_person_id" && Object.hasOwn(this._draft.payload, "ha_user_id") && this._replaceSchemaValue("/ha_user_id", null), i === "entity" && Object.hasOwn(this._draft.payload, "device_id") && this._replaceSchemaValue("/device_id", null);
      return;
    }
    if (!this.hass) return;
    let a, s;
    try {
      if (i === "person" && e === "/ha_person_id" && Object.hasOwn(this._draft.payload, "ha_user_id")) {
        let l = await this.hass.callWS({ type: "person/list" }), r = [...l.storage || [], ...l.config || []].find((d) => d.id === t);
        a = "/ha_user_id", s = r?.user_id ?? null;
      } else if (i === "entity") {
        let l = await this.hass.callWS({ type: "config/entity_registry/list" });
        Object.hasOwn(this._draft.payload, "device_id") && (a = "/device_id", s = l.find((r) => r.entity_id === t)?.device_id ?? null);
      } else if (i === "area" && e === "/ha_area_id") {
        let [l, r] = await Promise.all([
          this.hass.callWS({ type: "config/area_registry/list" }),
          this.hass.callWS({ type: "config/floor_registry/list" })
        ]), d = l.find((h) => h.area_id === t);
        s = r.find((h) => h.floor_id === d?.floor_id)?.level, typeof s == "number" && (a = "/floor");
      }
      let n = e.slice(1).split("/").reduce(
        (l, r) => l?.[r],
        this._draft?.payload
      );
      a && n === t && this._replaceSchemaValue(a, s);
    } catch {
      this._validationUnavailable = !0;
    }
  }
  _changeSchemaList(e, t) {
    let i = structuredClone(this._draft.payload), a = i;
    for (let s of e.slice(1).split("/")) a = a[s.replaceAll("~1", "/").replaceAll("~0", "~")];
    t(a), this._draft = { ...this._draft, payload: i }, this._validateDraft();
  }
  _addSchemaItem(e, t) {
    this._changeSchemaList(e, (i) => i.push(ee(t)));
  }
  _removeSchemaItem(e, t) {
    this._changeSchemaList(e, (i) => i.splice(t, 1));
  }
  _addMapItem(e, t) {
    let i = structuredClone(this._draft.payload), a = i;
    for (let l of e.slice(1).split("/")) a = a[l.replaceAll("~1", "/").replaceAll("~0", "~")];
    let s = "", n = 2;
    for (; Object.hasOwn(a, s); ) s = `key_${n++}`;
    a[s] = ee(t), this._draft = { ...this._draft, payload: i }, this._validateDraft();
  }
  _removeMapItem(e, t) {
    let i = structuredClone(this._draft.payload), a = i;
    for (let s of e.slice(1).split("/")) a = a[s.replaceAll("~1", "/").replaceAll("~0", "~")];
    delete a[t], this._draft = { ...this._draft, payload: i }, this._validateDraft();
  }
  _renameMapKey(e, t, i) {
    if (!i || i === t) return;
    let a = structuredClone(this._draft.payload), s = a;
    for (let n of e.slice(1).split("/")) s = s[n.replaceAll("~1", "/").replaceAll("~0", "~")];
    Object.hasOwn(s, i) || (s[i] = s[t], delete s[t], this._draft = { ...this._draft, payload: a }, this._validateDraft());
  }
  _renderError(e, t = !1) {
    let i = e.field_path && this._draft?.schema?.fields?.find((s) => s.field_path === e.field_path), a = i?.label_key ? this._t(i.label_key) : e.field_path ? this._t(`field.${e.field_path.split("/").filter(Boolean).at(-1)}`) : "";
    return c`<span class="field-error" role="alert">${fe(e, this._errorOwner()) ? c`${this._errorObject(e)} ` : ""}${t && e.field_path ? c`${a}: ` : ""}${this._errorText(e)}
      ${e.code === "out_of_range" && e.params?.min !== void 0 && e.params?.max !== void 0 ? this._t("staging_error.range_bounds", e.params) : ""}</span>`;
  }
  _renderDeviceOffers() {
    let e = this._deviceFlow;
    if (!e || e.consumer || this._draft?.kind !== "reaction") return "";
    let t = this._deviceTemplates(), i = e.kind === "sensor" ? Ue(
      this._needMatchesDraft(this._draftNeedBinding) ? this._draftNeed : null,
      this._suggestions,
      this._formSchemas.sensor?.templates
    ).suggestions : (() => {
      let s = e.need ? this._goalNeedMember(e.need) : e.path.slice(1).split("/").reduce((n, l) => n?.[l], this._draft.payload);
      return Te(
        s,
        this._draft.payload.subject,
        this._draft.descriptor,
        this._suggestions,
        this._formSchemas.actuator?.templates,
        this._items,
        this._edits
      ).suggestions;
    })(), a = e.showAll ? this._deviceEntities.filter((s) => this._deviceTemplateFor(s)) : [];
    return c`<div class="device-offers">
      ${i.map((s) => c`<ha-button @click=${() => this._chooseDeviceSuggestion(s)}
        >${s.definition.display_name || s.key.source_id}</ha-button>`)}
      ${t.map((s) => c`<ha-button @click=${() => this._chooseDeviceTemplate(s.template_id)}
        >${this._t(`template.${s.template_id}`)}</ha-button>`)}
      <label><ha-checkbox aria-label=${this._t("producer_show_all")} .checked=${e.showAll}
        @change=${(s) => {
      this._deviceFlow = { ...e, showAll: s.target.checked };
    }}
        ></ha-checkbox>${this._t("producer_show_all")}</label>
      ${e.showAll ? c`<ha-select .label=${this._t("create_from_ha_entity")}
        @change=${(s) => {
      let n = this._deviceEntities.find((r) => r.entity_id === s.target.value), l = n && this._deviceTemplateFor(n);
      l && this._chooseDeviceTemplate(l.template_id, n.entity_id);
    }}><option value=""></option>${a.map((s) => c`<option value=${s.entity_id}
        >${s.name || s.entity_id}</option>`)}</ha-select>` : ""}
      <ha-button @click=${() => {
      this._deviceFlow = null;
    }}>${this._t("cancel")}</ha-button>
    </div>`;
  }
  _renderMemberChannel(e) {
    let t = e.split("/"), i = t.slice(0, -1).join("/"), a = t.slice(1, -1).reduce((r, d) => r?.[d], this._draft.payload), s = qe(
      a,
      this._draft.payload.subject,
      this._draft.descriptor,
      this._items,
      this._edits,
      (r) => this._entityName(r)
    ), n = s.findIndex((r) => r.actuator_id === a.actuator_id && r.controlled_channel === a.controlled_channel), l = T(
      e,
      this._draft?.current?.object_kind,
      this._draft?.current?.editable_fields
    );
    return c`<label>${this._t("field.actuator_channel")}<ha-select
      ?disabled=${l} @change=${(r) => {
      let d = s[Number(r.target.value)];
      if (!d) return;
      let h = $(this._draft.payload, `${i}/actuator_id`, d.actuator_id);
      h = $(h, `${i}/controlled_channel`, d.controlled_channel), this._setDraftPayload(i, h);
    }}><option value="-1" ?selected=${n < 0}></option>${s.map((r, d) => c`
        <option value=${String(d)} ?selected=${n === d}>${r.label}</option>`)}</ha-select>
      ${this._renderErrors(e)}${this._renderErrors(`${i}/controlled_channel`)}
      ${this._renderErrors(i)}</label>
      ${l ? "" : c`<ha-button @click=${() => this._startDeviceFlow(
      i,
      "actuator",
      this._draft.descriptor?.member_channel_pairs?.[a.action_intent] || []
    )}
        >${this._t("create_from_ha_entity")}</ha-button>`}
      ${this._deviceFlow?.path === i ? this._renderDeviceOffers() : ""}`;
  }
  _renderTriggerNeed() {
    if (this._draft?.kind !== "reaction" || this._draft.current || this._draft.payload.subject?.scope !== "room" || !this._draftNeed || this._draftNeedBinding && !this._needMatchesDraft(this._draftNeedBinding)) return "";
    let e = this._draftNeed, t = "/canonical_descriptor_configuration/trigger";
    return c`<p>${this._t(e.met ? "generated_producer_met" : "generated_producer_unmet")}</p>
      ${e.met ? "" : c`<ha-button @click=${() => this._startDeviceFlow(t, "sensor")}
        >${this._t("create_from_ha_entity")}</ha-button>`}
      ${this._deviceFlow?.path === t ? this._renderDeviceOffers() : ""}`;
  }
  _renderSensorBatch() {
    let e = x("room", this._items, this._edits), t = this._draft.sensorBatch, i = this._formSchemas.sensor?.fields?.find((d) => d.field_path === "/where"), a = this._formSchemas.sensor?.fields?.find((d) => d.field_path === "/physical_evidence_admission")?.choices || [], s = this._formSchemas.sensor?.fields?.find((d) => d.field_path === "/physical_evidence_vacancy")?.choices || [], n = Ne(t, this._takenSuggestionIds("sensor")), l = 0, r = (d, h) => this._errors.filter((_) => d.includes(_.object_id) && _.field_path === h).map((_) => c`<span class="field-error" role="alert">${this._errorText(_)}</span>`);
    return c`<h2>${this._t("sensor_batch_title")}</h2>
      ${t.map((d, h) => {
      let _ = n.slice(l, l + d.rows.length);
      l += d.rows.length;
      let u = _.map((p) => p.object_id);
      return c`<section class="sensor-batch-section">
        <h3>${this._t(`sensor_batch.${d.kind}`)}</h3>
        ${i?.widget === "variant" ? c`<label>${this._t("field.where")}
          <ha-select .value=${d.where?.scope || ""}
            @change=${(p) => this._setSensorBatchWhere(
        h,
        structuredClone(i.variants.find((m) => m.variant === p.target.value)?.default || null)
      )}>
            ${(i.variants || []).filter((p) => p.variant === "room" || d.kind === "environmental" && p.variant === "casa").map((p) => c`<option value=${p.variant}
              ?selected=${d.where?.scope === p.variant}>${this._t(p.variant === "casa" && d.kind === "environmental" ? "scope.casa.outdoor" : `variant.where.${p.variant}`)}</option>`)}
          </ha-select>${d.where?.scope === "room" ? "" : r(u, "/where")}</label>` : ""}
        ${d.where?.scope === "room" ? c`
        <label>${this._t("field.where")} · ${this._t("required_field")}
          <ha-select .value=${d.where?.room_id || ""} required
            @change=${(p) => this._setSensorBatchWhere(
        h,
        { ...d.where, scope: "room", room_id: p.target.value }
      )}>
            <option value=""></option>${e.map((p) => c`<option value=${p.id}
              ?selected=${p.id === d.where?.room_id}>${p.definition?.display_name || p.id}</option>`)}
          </ha-select>${r(u, "/where")}</label>` : ""}
        <label class="suggestion-decision"><ha-checkbox
          aria-label=${this._t("confirm_decision", { field: this._t("field.where") })} required
          .checked=${d.confirmed} @change=${(p) => {
        let m = structuredClone(this._draft.sensorBatch);
        m[h].confirmed = p.target.checked, this._draft = { ...this._draft, sensorBatch: m };
      }}></ha-checkbox>${this._t("confirm_decision", { field: this._t("field.where") })}</label>
        ${d.rows.map((p, m) => {
        let b = _[m].object_id, v = this._errors.filter((f) => f.object_id === b && ![
          "/where",
          "/fact_type",
          "/physical_evidence_admission",
          "/physical_evidence_vacancy"
        ].includes(f.field_path));
        return c`<div class="sensor-batch-row">
          <strong>${this._suggestionTitle(p.suggestion)}</strong>
          ${v.map((f) => c`<p role="alert">${this._errorText(f)}</p>`)}
          ${d.kind === "evidence" ? c`
            <label>${this._t("sensor_batch.kind")}
              <ha-input type="text" .value=${p.kind} required
                @input=${(f) => this._setSensorBatchKind(h, m, f.target.value)}></ha-input>
              ${r([b], "/fact_type")}</label>
            ${(p.suggestion.required_decisions || []).filter((f) => f !== "/where" && f !== "/physical_evidence_admission" && !(f === "/fact_type" && p.kind !== p.suggestion.definition.fact_type?.split(".")[2])).map((f) => c`
              <label class="suggestion-decision"><ha-checkbox
                aria-label=${this._t("confirm_decision", { field: this._t(`field.${f.split("/").at(-1)}`) })}
                required
                .checked=${p.confirmed.includes(f)} @change=${(g) => {
          let j = structuredClone(this._draft.sensorBatch), M = new Set(j[h].rows[m].confirmed);
          g.target.checked ? M.add(f) : M.delete(f), j[h].rows[m].confirmed = [...M], this._draft = { ...this._draft, sensorBatch: j };
        }}></ha-checkbox>${this._t("confirm_decision", { field: this._t(`field.${f.split("/").at(-1)}`) })}</label>`)}
            <label>${this._t("field.physical_evidence_admission")} · ${this._t("required_field")}
              <ha-select .value=${p.payload.physical_evidence_admission || ""} required
                @change=${(f) => this._setSensorBatchRow(
          h,
          m,
          "physical_evidence_admission",
          f.target.value || null
        )}>
                <option value=""></option>${a.map((f) => c`<option value=${f}
                  ?selected=${f === p.payload.physical_evidence_admission}
                  >${this._t(`choice.physical_evidence_admission.${f}`)}</option>`)}
              </ha-select>${r([b], "/physical_evidence_admission")}</label>
            <label>${this._t("field.physical_evidence_vacancy")}
              <ha-select .value=${p.payload.physical_evidence_vacancy}
                @change=${(f) => this._setSensorBatchRow(
          h,
          m,
          "physical_evidence_vacancy",
          f.target.value
        )}>
                ${s.map((f) => c`<option value=${f}
                  ?selected=${f === p.payload.physical_evidence_vacancy}
                  >${this._t(`choice.physical_evidence_vacancy.${f}`)}</option>`)}
              </ha-select>${r([b], "/physical_evidence_vacancy")}</label>` : ""}
        </div>`;
      })}
      </section>`;
    })}
      ${this._validationUnavailable ? c`<p role="alert">${this._t("validation_unavailable")}</p>` : ""}
      <ha-button class="primary" @click=${() => this._stageSensorBatch()}>${this._t("stage_add")}</ha-button>
      <ha-button @click=${() => this._cancelDraft()}>${this._t("cancel")}</ha-button>`;
  }
  _renderField(e, t, i, a = null, s = !1) {
    if (this._draft?.kind === "reaction" && /^\/canonical_descriptor_configuration\/bundle\/\d+\/actuator_id$/.test(i))
      return this._renderMemberChannel(i);
    if (this._draft?.kind === "reaction" && /^\/canonical_descriptor_configuration\/bundle\/\d+\/controlled_channel$/.test(i))
      return "";
    let n = t;
    s && (t = null);
    let l = !this._draft && this._openGroupKey !== null, r = ce(this._draft?.requiredDecisions || [], i), d = this._t(`field.${e}`), h = `${d}${r ? ` \xB7 ${this._t("required_field")}` : ""}`, _ = T(
      i,
      this._draft?.current?.object_kind,
      this._draft?.current?.editable_fields
    );
    if (t?.scope === "room" && t.room_id && (e === "subject" || e === "where")) return c`<ha-expansion-panel>
        <summary>${this._t("room_summary", { room: this._roomName(t.room_id) })} ·
          ${this._t("change_room")}</summary>
        ${this._renderField("scope", t.scope, `${i}/scope`)}
        ${this._renderField("room_id", t.room_id, `${i}/room_id`)}
        ${this._renderErrors(i)}</ha-expansion-panel>`;
    if (e === "default" && i === "/interpretation/default") return c`<label>${h}
      <ha-select .label=${d} 
        .value=${t && typeof t == "object" ? "no_default" : typeof t == "boolean" ? "boolean_default" : "string_default"}
        ?disabled=${_}
        @change=${(u) => this._setField(i, u.target.value)}>
        <option value="no_default">${this._t("kind.no_default")}</option>
        <option value="boolean_default">${this._t("yes_no_default")}</option>
        <option value="string_default">${this._t("text_default")}</option></ha-select>
      ${t && typeof t == "object" ? "" : typeof t == "boolean" ? c`<ha-select .label=${this._t("yes_no_default")}
          .value=${String(t)}
          ?disabled=${_} @change=${(u) => this._setField(i, u.target.value === "true")}>
          <option value="true">${this._t("yes")}</option><option value="false">${this._t("no")}</option></ha-select>` : c`<ha-input .label=${d} 
          .value=${String(t)} ?readonly=${_} @input=${(u) => this._setField(i, u.target.value)}></ha-input>`}
      ${this._renderErrors(i)}</label>`;
    if (e === "kind") {
      let u = i.slice(0, i.lastIndexOf("/")), p = this._unionKinds(u);
      if (p.length) return c`<label>${h}<ha-select
        .label=${d}  .value=${t} ?required=${r}
        ?disabled=${_}
        @change=${(m) => this._setField(i, m.target.value)}>
        ${p.map((m) => c`<option value=${m} ?selected=${m === t}>${this._t(`kind.${m}`)}</option>`)}</ha-select>
        ${this._renderErrors(i)}</label>`;
    }
    return e === "stability" && t === null && i === "/stability" ? c`<label>${h}
      <ha-select .label=${d} 
        .value="" ?disabled=${_} @change=${(u) => u.target.value && this._setField("/stability/kind", u.target.value)}>
        <option value=""></option><option value="window">${this._t("kind.window")}</option>
        <option value="stability">${this._t("kind.stability")}</option></ha-select></label>` : Array.isArray(t) ? c`<fieldset><legend>${this._t(`field.${e}`)}</legend>
      ${this._renderErrors(i)}
      ${t.map((u, p) => c`<div class="array-item">
        ${this._renderErrors(`${i}/${p}`)}
        ${u !== null && typeof u == "object" ? this._renderFields(u, `${i}/${p}`) : this._renderField(e, u, `${i}/${p}`)}
        ${!_ && (t.length > 1 || i === "/bindings") ? c`<ha-button @click=${() => this._changeArray(i, p)}>${this._t("remove_item")}</ha-button>` : ""}</div>`)}
      ${!_ && t.length && i !== "/bindings" && (i !== "/canonical_descriptor_configuration/bundle" || this._draft?.groupCreate || t.length < this._draft?.descriptor?.max_actuation_members) ? c`<ha-button @click=${() => this._changeArray(i, null)}>${this._t("add_item")}</ha-button>` : ""}
    </fieldset>` : e === "canonical_envelope" ? c`<fieldset><legend>${this._t(`field.${e}`)}</legend>
      <p>${this._t("descriptor_provided")}</p>${this._renderErrors(i)}</fieldset>` : t !== null && typeof t == "object" ? c`<fieldset>
      <legend>${this._t(`field.${e}`)}</legend>${this._renderErrors(i)}
      ${this._renderFields(t, i)}
      ${i === "/canonical_descriptor_configuration/trigger" ? this._renderTriggerNeed() : ""}</fieldset>` : c`<label>${h}
      ${_ ? c`<ha-input .label=${d} 
          .value=${t === null ? "" : String(t)} readonly></ha-input>` : e === "action_intent" ? c`<ha-select .label=${d}
           .value=${t}
          @change=${(u) => this._setField(i, u.target.value)}>
          ${s ? c`<option value=""></option>` : ""}
          ${(this._draft?.descriptor?.legal_action_intents || a?.legal_action_intents || []).map((u) => c`
            <option value=${u} ?selected=${u === t}>${this._t(`action_intent.${u}`)}</option>`)}</ha-select>` : e === "timing_path_id" ? c`<ha-select .label=${d}
           .value=${t || ""}
        @change=${(u) => this._setField(i, u.target.value)}>
        <option value="">${this._t("timing_path.none")}</option>
        ${Object.keys(this._draft?.descriptor?.delay_timer_paths || a?.delay_timer_paths || {}).map((u) => c`
          <option value=${u} ?selected=${u === t}>${this._t(`timing_path.${u}`)}</option>`)}</ha-select>` : e === "scope" ? c`<ha-select .label=${d}
           .value=${t} ?required=${r}
          @change=${(u) => this._setField(i, u.target.value)}>
          ${s ? c`<option value=""></option>` : ""}
          <option value="room">${this._t("scope.room")}</option>
          <option value="casa">${this._t("scope.casa")}</option></ha-select>` : e === "physical_evidence_vacancy" && n !== null ? c`<ha-select
          .label=${d}  .value=${t ?? ""} ?required=${r}
          @change=${(u) => this._setField(i, u.target.value)}>
          ${s ? c`<option value=""></option>` : ""}
          <option value="required">${this._t("vacancy.required")}</option>
          <option value="sufficient">${this._t("vacancy.sufficient")}</option></ha-select>` : typeof n == "boolean" ? c`<ha-select .label=${d}
           .value=${t === null ? "" : String(t)} ?required=${r}
        @change=${(u) => this._setField(i, u.target.value)}>
        ${s ? c`<option value=""></option>` : ""}
        <option value="true">${this._t("yes")}</option><option value="false">${this._t("no")}</option></ha-select>` : c`<ha-input .label=${d} 
          .value=${t === null ? "" : String(t)} ?required=${r}
          type=${typeof n == "number" || Fe.includes(e) ? "number" : "text"}
          @input=${(u) => {
      l || this._setField(i, u.target.value);
    }}
          @change=${(u) => {
      l && this._setField(i, u.target.value);
    }}></ha-input>`}
      ${this._renderErrors(i)}</label>`;
  }
  _renderFields(e, t = "") {
    return Object.entries(e).filter(([i]) => !this._draft?.groupCreate || t || i !== "reaction_id" && i !== "display_name").map(([i, a]) => this._renderField(i, a, `${t}/${i}`));
  }
  _roomName(e) {
    let t = x("room", this._items, this._edits).find((i) => i.id === e);
    return this._objectName("room", t?.definition, e);
  }
  _entityName(e) {
    let t = this.hass?.states?.[e];
    return t?.attributes?.friendly_name || t?.name || "";
  }
  _objectName(e, t, i) {
    return t?.display_name ? t.display_name : e === "room" ? this._haAreas?.find((a) => a.area_id === t?.ha_area_id)?.name || i : (e === "sensor" || e === "actuator") && this._entityName(t?.entity_id || t?.binding?.entity_id) || i;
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
    let t = e.kind === "reaction" ? e.payload.display_name || e.goalLabel || e.descriptor?.label_key && this._t(e.descriptor.label_key) : e.payload.display_name || e.current?.definition?.display_name || P(e.kind, e.payload, e.id), i = this._nestedConsumerKind(e), a = this._t(`kind.${this._draft?.kind || "sensor"}`), s = e.payload.subject?.scope === "room" ? e.payload.subject.room_id : null, n = s !== null ? "nested_heading_room" : "nested_heading";
    return c`<h2>${this._t(n, {
      consumer: i,
      label: t || this._t("new_object", { kind: this._t(`kind.${e.kind}`) }),
      room: s ? this._roomName(s) : this._t("no_room"),
      kind: a
    })}</h2>
      ${this._draft?.suggestion ? c`<p><strong>${this._suggestionTitle(this._draft.suggestion)}</strong></p>
        <p>${this._suggestionSummary(this._draft.suggestion)}</p>` : ""}`;
  }
  _nestedBackLabel() {
    let e = this._nestedFlow()?.consumer;
    return e?.kind === "reaction" ? this._t("back_to_automation") : this._t("back_to_consumer", { consumer: this._t(`kind.${e.kind}`).toLocaleLowerCase(this.hass?.locale?.language || "en") });
  }
  _nestedSaveLabel() {
    return this._nestedFlow()?.consumer?.kind === "reaction" ? this._t("add_to_consumer") : this._t("add");
  }
  _renderReactionFields() {
    let e = this._draft.payload, { visible: t, advanced: i } = At(e), a = i.some(([, , s]) => this._errors.some((n) => (n.field_path === s || n.field_path?.startsWith(`${s}/`)) && (this._draft.saveAttempted || (this._draft.touchedPaths || []).some((l) => l === s || l.startsWith(`${s}/`)))));
    return c`${t.map(([s, n, l]) => this._renderField(s, n, l))}
      <ha-expansion-panel ?open=${a}><summary>${this._t("advanced")}</summary>
        ${i.map(([s, n, l]) => this._renderField(s, n, l))}
      </ha-expansion-panel>`;
  }
  _renderInfo() {
    if (this._infoError) return c`<p role="alert">${this._t("info_load_error")}
      <ha-button @click=${() => this._loadInfo()}>${this._t("retry")}</ha-button></p>`;
    let e = this._info;
    if (!e) return c`<p>${this._t("info_loading")}</p>`;
    let t = this.hass?.locale?.language || "en", i = (n) => n ? new Intl.DateTimeFormat(
      t,
      { dateStyle: "medium", timeStyle: "medium" }
    ).format(new Date(n)) : null, a = [
      ["core_version", e.core_version],
      ["build_fingerprint", e.build_fingerprint],
      ["source_revision", e.source_revision],
      ["home_assistant_version", e.home_assistant_version],
      ["python_version", e.python_version],
      ["served_panel_bundle", e.panel_bundle_id],
      ["loaded_panel_bundle", Ze],
      ["panel_bundle_match", e.panel_bundle_id === Ze],
      ["process_start", i(e.process_start)],
      ["uptime_seconds", e.uptime_seconds == null ? null : new Intl.NumberFormat(t, { maximumFractionDigits: 0 }).format(e.uptime_seconds)],
      ["restart_required", e.restart_required],
      ["last_system_commit", e.last_system_commit?.manifest_id],
      ["last_system_instant", i(e.last_system_commit?.instant)],
      ["invalidated_dependents", e.last_system_commit?.invalidated_dependents],
      ["active_generation", e.active_generation?.manifest_id],
      ["active_generation_instant", i(e.active_generation?.instant)],
      ["active_generation_actor", e.active_generation?.actor_role]
    ], s = (n) => n === !0 ? this._t("yes") : n === !1 ? this._t("no") : n == null ? this._t("info_unknown") : String(n);
    return c`<ha-card class="object-list"><dl>${a.map(([n, l]) => c`
      <dt>${this._t(`info_${n}`)}</dt><dd><code>${s(l)}</code></dd>`)}</dl>
      <h3>${this._t("info_persisted_schemas")}</h3>
      <ul>${Object.entries(e.persisted_schemas || {}).map(([n, l]) => c`
        <li><code>${n}: ${l}</code></li>`)}</ul>
      <h3>${this._t("info_code_upgrade_versions")}</h3>
      ${Object.entries(e.code_upgrade_versions || {}).map(([n, l]) => c`
        <h3>${this._t(`info_${n}`)}</h3><ul>${Object.entries(l).map(([r, d]) => c`
          <li><code>${r}: ${d}</code></li>`)}</ul>`)}
      ${Object.entries(e.errors || {}).map(([n]) => c`
        <p role="alert">${this._t(`info_error_${n}`)}</p>`)}
    </ha-card>`;
  }
  _renderDiagnosticsDownload() {
    return c`<ha-card class="object-list">
      <label>${this._t("diagnostics_window")}
        <ha-select .value=${this._diagnosticsWindow}
          @change=${(e) => {
      this._diagnosticsWindow = e.target.value;
    }}>
          <option value="24h">${this._t("diagnostics_24h")}</option>
          <option value="7d">${this._t("diagnostics_7d")}</option>
        </ha-select></label>
      <ha-button ?disabled=${this._diagnosticsBusy}
        @click=${() => this._downloadDiagnostics()}>${this._t("diagnostics_download")}</ha-button>
      ${this._diagnosticsError ? c`<p role="alert">${this._t("diagnostics_error")}
        <ha-button @click=${() => this._downloadDiagnostics()}>${this._t("retry")}</ha-button></p>` : ""}
    </ha-card>`;
  }
  _renderHealth() {
    return this._healthError ? c`<p role="alert">${this._t("health_load_error")}
      <ha-button @click=${() => this._loadHealth(!0)}>${this._t("retry")}</ha-button></p>` : this._health ? c`<ha-card class="object-list"><h3>${this._t("system_health")}</h3>
      <p>${this._t(`health_chip_${this._health.state}`) || this._health.state}</p>
      ${this._healthSentences().map((e) => c`<p>${e}</p>`)}</ha-card>` : c`<p>${this._t("health_loading")}</p>`;
  }
  _renderAdmin(e) {
    let t = Re[e];
    if (!t) return c`<div class="empty"><p>${this._t("section_later")}</p></div>`;
    if (this._dataError) return c`<div role="alert">${this._t("load_error")}
      <ha-button @click=${() => this._loadObjects()}>${this._t("retry")}</ha-button></div>`;
    let i = e === "automations" ? t.filter((h) => h === "reaction") : t, a = i.flatMap((h) => (h === "reaction" ? [] : this._items[h] || []).map((_) => ({ kind: h, item: _ }))), s = a.length > 0 || e === "automations" && (this._overview?.automations || []).length > 0, n = i.flatMap((h) => h === "reaction" ? this._descriptors.map((_) => ({ kind: h, descriptor: _ })) : h === "actuator_defaults" ? [] : [{ kind: h }]), l = ({ kind: h, descriptor: _ }, u) => c`<ha-button
      class=${u ? "primary" : ""}
      ?disabled=${this._loadingData || this._baseGeneration === void 0}
      @click=${() => this._startDraft(h, _)}>${this._t(
      "add_object",
      { kind: _ ? this._t(_.label_key) : this._t(`kind.${h}`) }
    )}</ha-button>`, r = /* @__PURE__ */ new Map();
    for (let h of a) {
      let _ = h.item.definition?.where || h.item.definition?.subject, u = _?.scope === "room" ? _.room_id : null;
      r.has(u) || r.set(u, []), r.get(u).push(h);
    }
    let d = [...r.keys()].sort((h, _) => h === null ? 1 : _ === null ? -1 : this._roomName(h).localeCompare(this._roomName(_)));
    return c`${a.length ? c`<ha-card class="object-list">
      ${d.map((h) => c`<div class="room-group"><h3>${h === null ? this._t("no_room") : this._roomName(h)}</h3>
        ${r.get(h).map(({ kind: _, item: u }) => c`<ha-button class="item"
          @click=${() => this._navigate(e, _, u.object_id)}>
          ${this._objectName(_, u.definition, u.object_id)}</ha-button>`)}</div>`)}</ha-card>` : s ? "" : c`<div class="empty"><p>${this._t("nothing_configured")}</p>
        ${n.length ? l(n[0], !0) : ""}</div>`}
      ${this._renderSuggestions(e)}${e === "automations" ? this._renderGoals() : ""}
      ${n.length > (s ? 0 : 1) ? c`<ha-card class="object-list">
        <h3>${this._t("add")}</h3>${n.slice(s ? 0 : 1).map((h, _) => l(h, s && _ === 0))}</ha-card>` : ""}`;
  }
  _renderGoals() {
    let e = x("room", this._items, this._edits).filter((t) => this._goalsByRoom?.[t.id]?.goals?.length > 0);
    return c`<ha-card class="object-list"><h3>${this._t("add_goal_for_room")}</h3>
      ${this._goalsError ? c`<div role="alert">${this._t("goals.load_error")}
        <ha-button @click=${() => this._loadGoals()}>${this._t("retry")}</ha-button></div>` : e.length ? e.map((t) => c`<div><h4>${this._roomName(t.id)}</h4>
        ${(this._goalsByRoom?.[t.id]?.goals || []).map((i, a) => c`<ha-button
          class=${a === 0 ? "primary" : ""}
          @click=${() => this._chooseGoal(t.id, i)}>${this._t(i.label_key)}</ha-button>`)}
      </div>`) : c`<p>${this._t("goals.none_offered")}</p>`}
      ${this._setupActive && this._setupStep === "automations" ? c`<ha-button @click=${() => this._skipGoals()}>${this._t("skip_goals")}</ha-button>` : ""}
    </ha-card>`;
  }
  _hasInspector(e, t) {
    return !!(t && (e !== "system" || this._address.type === "guard_profile") && (this._selected || this._draft || this._producerFlow || this._deviceFlow));
  }
  _renderInspector() {
    return this._producerFlow?.step === "input" ? c`
      ${this._nestedHeading()}
      <h3>${this._t("producer_choose_input")}</h3>
      ${this._producerInputs().map((e) => c`<ha-button class="item"
        @click=${() => this._startFusionProducer({
      fact_type: e.definition.fact_type,
      where: e.definition.where,
      unit: e.definition.unit
    })}
        >${e.definition.fact_type}</ha-button>`)}
      <label>${this._t("create_from_ha_entity")}<ha-select
        @change=${(e) => {
      e.target.value && this._createProducerSensor(e.target.value);
    }}>
        <option value=""></option>
        ${this._producerEntityChoices().map((e) => c`<option value=${e.entity_id}
          >${e.name || e.entity_id}</option>`)}</ha-select></label>
      <label><ha-checkbox aria-label=${this._t("producer_show_all")}
        .checked=${this._producerFlow.showAll}
        @change=${(e) => {
      this._producerFlow = {
        ...this._producerFlow,
        showAll: e.target.checked
      };
    }}></ha-checkbox>${this._t("producer_show_all")}</label>
      <ha-button @click=${() => this._cancelProducerFlow()}>${this._nestedBackLabel()}</ha-button>` : this._draft?.sensorBatch ? this._renderSensorBatch() : this._draft ? c`${this._nestedHeading() || c`<h2>${this._draft.goalLabel ? `${this._draft.goalLabel} \xB7 ${this._roomName(this._draft.payload.subject.room_id)}` : this._draft.current ? this._t(
      "edit_object",
      { kind: this._t(`kind.${this._draft.kind}`) }
    ) : this._t(
      "new_object",
      { kind: this._t(`kind.${this._draft.kind}`) }
    )}</h2>`}
      ${this._addedToConsumer ? c`<p role="status">${this._addedToConsumer}</p>` : ""}
      ${this._draft.kind === "reaction" && this._draft.descriptor && this._draft.goalLabel !== this._t(this._draft.descriptor.label_key) ? c`<p>${this._t(this._draft.descriptor.label_key)}</p>` : ""}
      ${this._renderGoalNeedCards()}
      ${!this._draft.goalLabel || !this._draftNeedsLoading && this._goalStep >= this._goalStepNeeds().length ? c`
      ${this._groupChoice().show ? this._groupChoice().forced ? c`<p>${this._t("group.automatic_notice", {
      count: this._draft.payload.canonical_descriptor_configuration.bundle.filter((e) => e.actuator_id).length,
      member: this._memberKindLabel(this._draft.payload.canonical_descriptor_configuration.bundle[0])
    })}</p>` : c`<label>${this._t("group.choice")}<ha-select
          .value=${this._draft.groupCreate ? "each" : "together"}
          @change=${(e) => this._setGroupMode(e.target.value === "each")}>
          <option value="together">${this._t("group.together")}</option>
          <option value="each">${this._t("group.each")}</option>
        </ha-select></label>` : ""}
      ${this._draft.templateChoice !== null && this._draft.templateChoice !== void 0 ? c`
        <label>${this._t("purpose_template")}<ha-select .value=${this._draft.templateChoice}
          @change=${(e) => this._chooseTemplate(e.target.value)}>
          <option value="">${this._t("empty_form")}</option>
          ${(this._draft.schema.templates || []).map((e) => c`<option value=${e.template_id}
            ?selected=${e.template_id === this._draft.templateChoice}>
            ${this._t(`template.${e.template_id}`)}</option>`)}</ha-select></label>
        ${this._draft.templateChoice ? (() => {
      let e = this._draft.schema.templates.find((t) => t.template_id === this._draft.templateChoice)?.picker || {};
      return c`<label>${this._t("field.entity_id")}<ha-entity-picker
            aria-label=${this._t("field.entity_id")} .hass=${this.hass}
            .value=${this._draft.templateEntityId || ""}
            .includeDomains=${e.domains?.length ? e.domains : void 0}
            .includeDeviceClasses=${e.device_classes?.length ? e.device_classes : void 0}
            @value-changed=${(t) => this._prefillTemplateEntity(t.detail?.value ?? null)}
            ></ha-entity-picker>${this._renderErrors(this._draft.kind === "sensor" ? "/binding/entity_id" : "/entity_id")}${this._draft.templateError ? c`<span role="alert">${this._draft.templateError}</span>` : ""}</label>`;
    })() : ""}` : ""}
      ${this._draft.question ? c`<p>${this._t(this._draft.question)}</p><label>
        ${this._t("suggestion_answer")}<ha-select .value=${this._draft.questionAnswer || ""}
          required @change=${(e) => this._answerSuggestionQuestion(e.target.value)}>
          <option value=""></option><option value="yes">${this._t("yes")}</option>
          <option value="no">${this._t("no")}</option></ha-select></label>` : ""}
      ${this._draft.suggestionBatch ? c`<p>${this._t(
      "suggestion_batch_count",
      { count: this._draft.suggestionBatch.length }
    )}</p>` : ""}
      ${(this._draft.requiredDecisions || []).filter((e) => this._decisionNeedsConfirmation(e)).map((e) => c`<label class="suggestion-decision">
        <ha-checkbox aria-label=${this._t(
      "confirm_decision",
      { field: this._t(`field.${e.split("/").filter(Boolean).at(-1)}`) }
    )}
          .checked=${(this._draft.confirmedDecisions || []).includes(e)}
          required @change=${(t) => this._confirmSuggestionDecision(e, t.target.checked)}></ha-checkbox>
        ${this._t("confirm_decision", { field: this._t(`field.${e.split("/").filter(Boolean).at(-1)}`) })}
        ${this._renderErrors(e)}</label>`)}
      ${this._draft.kind === "guard_profile" || this._draft.groupCreate ? c`
        <label>${this._t(this._draft.groupCreate ? "group.base_id" : "object_id")}<ha-input
          .value=${this._draft.groupCreate ? this._draft.groupBaseId : this._draft.id}
          ?readonly=${!!this._draft.current} @input=${this._setId}></ha-input>
          ${this._draft.groupCreate ? this._renderErrors("/reaction_id") : ""}</label>` : ""}
      ${this._draft.kind === "guard_profile" && this._draft.current ? c`
        <section class="guard-profile-impact"><h3>${this._t("guard_profile_used_by")}</h3>
          ${(this._draft.current.used_by || []).length ? c`<ul>${this._draft.current.used_by.map((e) => c`<li>${e}</li>`)}</ul>` : c`<p>${this._t("guard_profile_unused")}</p>`}
          <p>${this._t("guard_profile_adoption_consequence")}</p></section>` : ""}
      ${this._validationUnavailable ? c`<p role="alert">${this._t("validation_unavailable")}</p>` : ""}
      ${((e) => e.length ? c`<p>${this._t("actuator_group_overlap", {
      actuators: e.join(", ")
    })}</p>` : "")(
      this._draft.kind === "actuator" ? this._actuatorGroupOverlaps() : []
    )}
      ${me(
      this._errors,
      this._draft.payload,
      this._errorOwner(),
      this._draft.schema?.fields
    ).map((e) => this._renderError(e, !0))}
      ${this._draft.schema ? this._renderSchemaFields(this._draft.schema.fields, this._draft.payload) : this._draft.kind === "reaction" ? this._renderReactionFields() : this._renderFields(this._draft.payload)}
      ${this._draft.groupCreate ? this._draft.payload.canonical_descriptor_configuration.bundle.map(
      (e, t) => c`<label>${this._t("group.member_name", { id: e.actuator_id })}
          <ha-input .value=${this._draft.memberNames[t] ?? `${this._draft.payload.group_label || ""} \xB7 ${q(
        { reference: "actuator" },
        e.actuator_id,
        "",
        this._items,
        this._edits,
        () => e.actuator_id,
        this.hass?.locale?.language || "en",
        (i, a) => this._objectName(i, a, e.actuator_id)
      )}`}
            @input=${(i) => {
        let a = [...this._draft.memberNames];
        a[t] = i.target.value, this._draft = { ...this._draft, memberNames: a };
      }}></ha-input></label>`
    ) : ""}
      ${this._draft.kind === "guard_profile" && !this._draft.payload.bindings.some((e) => e.capability.capability_id === "ambient_dark") ? c`<ha-button @click=${() => {
      this._draft = { ...this._draft, payload: Pt(this._draft.payload) }, this._validateDraft();
    }}>${this._t("add_ambient_dark")}</ha-button>` : ""}
      ${this._draft.kind === "guard_profile" && !this._draft.payload.bindings.some((e) => e.capability.capability_id === "occupancy") ? c`<ha-button @click=${() => {
      this._draft = { ...this._draft, payload: Nt(this._draft.payload) }, this._validateDraft();
    }}>${this._t("add_occupancy")}</ha-button>` : ""}
      <ha-button class="primary" ?disabled=${this._draft.templateLoading || !!(this._draft.templateChoice && !this._draft.suggestion)}
        @click=${() => this._stageDraft()}>${this._nestedFlow() ? this._nestedSaveLabel() : this._t(this._draft.current ? "stage_replace" : "stage_add")}</ha-button>
      <ha-button @click=${() => this._cancelDraft()}>${this._nestedFlow() ? this._nestedBackLabel() : this._t("cancel")}</ha-button>` : ""}` : this._address.id && !this._selected ? c`<h2>${this._t("inspector")}</h2>
      <p class="hint">${this._t(this._loadingData ? "loading" : "unavailable_item")}</p>` : this._selected ? c`<h2>${this._t("inspector")}</h2>
      <p><code>${this._selected.object_id}</code></p>
      <h3>${this._t("saved_definition")}</h3>
      <pre class="saved-definition">${JSON.stringify(w(this._selected.definition), null, 2)}</pre>
      <ha-button @click=${() => this._editSelected()}>${this._t("edit_object_button")}</ha-button>
      ${this._selected.authored === !1 ? "" : c`<ha-button @click=${() => this._stageRemove()}>${this._t("remove_object_button")}</ha-button>`}
      ${this._validationUnavailable ? c`<p role="alert">${this._t("validation_unavailable")}</p>` : ""}
      ${me(this._errors, {}, this._errorOwner()).map((e) => this._renderError(e))}
      ${this._address.type === "reaction" ? c`
        <label>${this._t("field.display_name")}
          <ha-input .value=${this._renameName} @input=${(e) => {
      this._renameName = e.target.value, this._errors = [];
    }}></ha-input>
          ${this._renderErrors("/display_name")}</label>
        <label>${this._t("group.label")}
          <ha-input .value=${this._renameGroup} @input=${(e) => {
      this._renameGroup = e.target.value, this._errors = [];
    }}></ha-input>
          ${this._renderErrors("/group_label")}</label>
        ${this._validationUnavailable ? c`<p role="alert">${this._t("validation_unavailable")}</p>` : ""}
        ${me(this._errors, { display_name: this._renameName }, this._errorOwner()).map((e) => this._renderError(e))}
        <ha-button @click=${() => this._stageReactionRename()}>${this._t("stage_rename")}</ha-button>` : ""}` : c`<h2>${this._t("inspector")}</h2><p class="hint">${this._t("select_item")}</p>
      ${this._edits.length ? c`<p class="hint">${this._t("staged_count", { count: this._edits.length })}</p>` : ""}`;
  }
  _renderAutomationCard(e, t) {
    return c`<ha-card class="auto">
      <div class="hd"><span class="pill ${Mt(e.mode)}">${this._t(`mode.${e.mode}`)}</span>
        <strong>${e.display_name}</strong></div>
      <div>${this._t(`why.${e.mode}`)}</div>
      ${t ? c`<code class="tech">${e.reaction_id} · ${e.mode}</code>` : ""}
      <div class="actions">
      ${t ? c`<ha-button @click=${() => this._navigate("automations", "reaction", e.reaction_id)}>
        ${this._t("open_related")}</ha-button>` : ""}
      ${this._canOfferAction("promote", e) ? c`<ha-button
        @click=${() => this._prepareAction("promote", e)}>${this._t("promote")}</ha-button>` : ""}
      ${this._canOfferAction("disable", e) ? c`<ha-button
        @click=${() => this._prepareAction("disable", e)}>${this._t("disable")}</ha-button>` : ""}
      ${this._canOfferAction("revoke", e) ? c`<ha-button
        @click=${() => this._prepareAction("revoke", e)}>${this._t("revoke_consent")}</ha-button>` : ""}
      </div></ha-card>`;
  }
  _renderGroupFields(e, t) {
    let i = Je(t, this._edits);
    if (!i) return "";
    let a = (this._descriptors || []).find((s) => s.reaction_descriptor_id === t[0].definition.reaction_descriptor_id && s.version === t[0].definition.reaction_descriptor_version);
    return c`<section class="group-fields"><ha-button @click=${() => {
      this._openGroupKey = this._openGroupKey === e.key ? null : e.key;
    }}>${this._t(this._openGroupKey === e.key ? "group.close_form" : "group.edit_common")}</ha-button>
      ${this._openGroupKey === e.key ? c`<div>${i.map((s) => {
      let n = s.path.split("/").at(-1);
      return c`<div>${s.different ? c`<span>${this._t("group.different_values")}</span>` : ""}
          ${s.editableMemberIds.length ? this._renderField(n, s.value, s.path, a, s.different) : c`<label>${this._t(`field.${n}`)}<ha-input readonly
              .value=${s.different ? "" : s.value ?? ""}></ha-input></label>`}
          ${s.readonlyMemberIds.length ? c`<p>${this._t(
        "group.read_only_for",
        { members: s.readonlyMemberIds.join(", ") }
      )}</p>` : ""}</div>`;
    })}</div>` : ""}</section>`;
  }
  _renderAutomations(e) {
    let t = e.includes("administrator"), i = this._overview?.automations || [];
    if (!i.length && t && this._address.section === "automations") return "";
    let a = Ke(i), s = /* @__PURE__ */ new Map();
    for (let l of a) {
      let d = (this._items?.reaction || []).find((_) => _.object_id === l.members[0].reaction_id)?.definition?.subject, h = d?.scope === "room" ? d.room_id : null;
      s.has(h) || s.set(h, []), s.get(h).push(l);
    }
    let n = [...s.keys()].sort((l, r) => l === null ? 1 : r === null ? -1 : this._roomName(l).localeCompare(this._roomName(r)));
    return c`<ha-card class="object-list"><h3>${this._t("automations")}</h3>
      ${i.length ? c`${n.map((l) => c`<div class="cards">
        ${t && this._address.section === "automations" ? c`<h4>${l === null ? this._t("no_room") : this._roomName(l)}</h4>` : ""}
        ${s.get(l).map((r) => r.key === null ? this._renderAutomationCard(r.members[0], t) : c`<ha-card class="auto"><ha-expansion-panel><summary><strong>${r.label}</strong>
            <span>${this._t("group.member_count", { count: r.members.length })}</span></summary>
            <div class="cards">${r.members.map((d) => c`${this._renderAutomationCard(
      d,
      t
    )}${t && this._address.section === "automations" ? c`<ha-button @click=${() => this._stageRemove((this._items.reaction || []).find(
      (h) => h.object_id === d.reaction_id
    ) || null)}>${this._t("group.remove_member")}</ha-button>` : ""}`)}</div>
          </ha-expansion-panel><div class="actions">
            ${r.members.some((d) => this._canOfferAction("promote", d)) ? c`<ha-button
              @click=${() => this._prepareGroupAction("promote", r.members)}>
              ${this._t("group.promote_all")}</ha-button>` : ""}
            ${r.members.some((d) => this._canOfferAction("disable", d)) ? c`<ha-button
              @click=${() => this._prepareGroupAction("disable", r.members)}>
              ${this._t("group.disable_all")}</ha-button>` : ""}
            ${r.members.some((d) => this._canOfferAction("revoke", d)) ? c`<ha-button
              @click=${() => this._prepareGroupAction("revoke", r.members)}>
              ${this._t("group.revoke_all")}</ha-button>` : ""}
          </div>${t && this._address.section === "automations" ? c`
            ${(() => {
      let d = r.members.map((h) => (this._items?.reaction || []).find((_) => _.object_id === h.reaction_id));
      return d.every(Boolean) ? c`${this._renderGroupFields(r, d)}
                ${Qe(d) ? c`<ha-button
                  @click=${() => this._startGroupMember(r)}>${this._t("group.add_member")}</ha-button>` : ""}` : "";
    })()}
            <label>${this._t("group.rename")}<ha-input
              .value=${this._groupLabels[r.key] ?? r.label}
              @input=${(d) => {
      this._groupLabels = {
        ...this._groupLabels,
        [r.key]: d.target.value
      };
    }}></ha-input></label>
            <ha-button @click=${() => this._stageGroupRename(r)}>${this._t("stage_rename")}</ha-button>` : ""}
          ${this._errors.filter((d) => r.members.some((h) => h.reaction_id === d.object_id)).map((d) => c`<p role="alert">
              ${this._errorObject(d)} ${this._errorText(d)}</p>`)}</ha-card>`)}</div>`)}` : c`<p class="hint">${this._t("no_automations")}</p>`}
    </ha-card>`;
  }
  _renderAuthority() {
    let e = this._overview?.consent_authority;
    if (!e) return "";
    let t = this._authoritySelection || e.person_ids, i = (this._items.person || []).filter((l) => {
      let r = l.definition || {};
      return r.household_role === "resident" && !!r.ha_user_id;
    }), a = new Set(e.person_ids.filter((l) => !t.includes(l))), s = e.current_grants.filter((l) => a.has(l.granted_by_person_id)), n = t.length !== e.person_ids.length || t.some((l) => !e.person_ids.includes(l));
    return c`<ha-card class="object-list"><h3>${this._t("consent_authority")}</h3>
      <p class="hint">${this._t("authority_help")}</p>
      ${i.map((l) => c`<label><ha-checkbox aria-label=${l.object_id}
        .checked=${t.includes(l.object_id)}
        @change=${(r) => this._setAuthorityPerson(l.object_id, r.target.checked)}></ha-checkbox>
        ${l.object_id}</label>`)}
      ${s.map((l) => c`<label>${this._t("grant_disposition", { id: l.reaction_id })}
        <ha-select .value=${this._dispositionChoices[`${l.reaction_id}\0${l.granted_by}`] || ""}
          @change=${(r) => this._setDisposition(l, r.target.value)}>
          <option value="">${this._t("choose_disposition")}</option>
          <option value="retain_current_consent">${this._t("retain_current_consent")}</option>
          <option value="revoke_current_consent">${this._t("revoke_current_consent")}</option>
        </ha-select></label>`)}
      <ha-button ?disabled=${!n || We(
      e,
      t,
      this._dispositionChoices
    ) === null}
        @click=${() => this._prepareAction("stage_authority")}>
        ${this._t("stage_authority")}</ha-button>
    </ha-card>`;
  }
  _renderTodo() {
    let e = this._todo?.items || [];
    return c`<ha-card class="object-list">${e.length ? c`<div class="cards">${e.map((t) => c`
      <ha-card class="auto"><div class="hd"><span class="pill held">${this._t(
      "mode.authorized_awaiting_household_consent"
    )}</span><strong>${t.display_name}</strong></div>
        <div>${this._t("why.authorized_awaiting_household_consent")}</div>
        <div class="actions"><ha-button class="primary" @click=${() => this._prepareAction("grant", t)}>
          ${this._t("grant_consent")}</ha-button></div>
      </ha-card>`)}</div>` : c`<p class="hint">${this._t("no_consent_requests")}</p>`}</ha-card>`;
  }
  _renderActionDialog() {
    let e = this._pendingAction;
    return e ? c`<div class="dialog-backdrop"><section class="action-dialog" role="dialog"
      aria-modal="true" aria-label=${this._t("confirm_action")}>
      <h2>${this._t(`action.${e.action}`)}</h2>
      ${e.members ? c`<ul>${e.members.map((t) => c`<li>
        <strong>${t.display_name}</strong>:
        ${e.commands.some((i) => i.member.reaction_id === t.reaction_id) ? this._t(`consequence.${e.action}`, { name: t.display_name }) : c`<span>${this._t("group.not_applicable")}</span>`}
        ${e.results?.some((i) => i.reaction_id === t.reaction_id) ? c`<span role="status">${this._t(
      "group.action_result",
      {
        result: e.results.find((i) => i.reaction_id === t.reaction_id)?.outcome,
        code: e.results.find((i) => i.reaction_id === t.reaction_id)?.code || ""
      }
    )}</span>` : ""}
      </li>`)}</ul>` : c`<p>${this._t(
      `consequence.${e.action}`,
      { name: e.item?.display_name || "" }
    )}</p>`}
      ${this._actionError ? c`<p role="alert">${this._t(
      "action_rejected",
      { code: this._actionError }
    )}</p>` : ""}
      <div class="actions"><ha-button ?disabled=${this._busyAction} @click=${() => {
      this._pendingAction = null;
    }}>
        ${this._t("cancel")}</ha-button>
      ${e.results ? "" : c`<ha-button class="primary" ?disabled=${this._busyAction}
        @click=${() => this._confirmAction()}>${this._t("confirm_action")}</ha-button>`}</div>
    </section></div>` : "";
  }
  _renderAvatar() {
    let e = this._overview?.avatar;
    if (!e) return "";
    let t = Vt(e);
    return c`<picture class="avatar">
      <source srcset=${t.animated} media="(prefers-reduced-motion: no-preference)">
      <img src=${t.still} width="96" height="96" alt=${Kt(e, this._t.bind(this))}></picture>`;
  }
  render() {
    let e = yt(this._session, this._reachable), t = this._session?.roles || [], i = t.includes("administrator"), a = t.includes("resident"), s = i ? this._address.section : a && ["overview", "todo", "automations"].includes(this._address.section) ? this._address.section : "overview", n = Pe(this.hass), l = e === "unreachable" ? null : $t(n, t, Ze, this._session?.panel_bundle_id);
    if (e === "unreachable") return c`
      <main class="center" role="alert"><h1>${this._t("unreachable")}</h1>
        <ha-button @click=${() => this._loadSession()}>${this._t("retry")}</ha-button></main>`;
    let r = this._overview?.automations || [], d = r.filter((_) => _.mode === "automatic").length, h = this._todo?.items?.length || 0;
    return c`<div class="app">
      <header>${this._renderAvatar()}<h1>${this._t("panel_title")}</h1>
        <div class="chips">
        ${["ok", "degraded", "error"].includes(n) ? c`<span class="chip ${n}"><span class="dot"></span>${this._t("status")}: ${this._t(`health_chip_${n}`)}</span>` : ""}
        ${i && r.length ? c`<span class="chip todo"><span class="dot"></span>${this._t(
      "chip_automations",
      { active: d, stopped: r.length - d }
    )}</span>` : ""}
        ${a && h ? c`<span class="chip todo"><span class="dot"></span>${this._t(
      "chip_todo",
      { count: h }
    )}</span>` : ""}</div></header>
      ${i || a ? c`<nav role="tablist" aria-label=${this._t("panel_title")}>
        ${(i ? bt : ["overview", "todo", "automations"]).concat(i && a ? ["todo"] : []).map((_) => c`<button
          role="tab" class="tab" aria-selected=${s === _ ? "true" : "false"}
          @click=${() => this._navigate(_, _ === "system" ? "info" : void 0)}>${this._t(_)}</button>`)}</nav>` : ""}
      ${l ? c`<div class="banner" role="status">${this._t(l)}
        ${i && (l === "health_degraded" || l === "health_error_admin") ? c`
          ${this._healthSentences().map((_) => c`<p>${_}</p>`)}
          <a href="/heima/system/health" @click=${(_) => {
      _.preventDefault(), this._navigate("system", "health");
    }}>${this._t("system_health")}</a>` : ""}
        ${l === "panel_outdated" ? c`<ha-button @click=${() => window.location.reload()}>
          ${this._t("reload_page")}</ha-button>` : ""}</div>` : ""}
      ${i ? this._renderChanges() : ""}
      <div class="layout ${this._hasInspector(s, i) ? "" : "single-column"}"><main>
        <h2>${this._t(s)}</h2>
        ${this._actionError && !this._pendingAction ? c`<p role="alert">${this._t(
      "action_rejected",
      { code: this._actionError }
    )}</p>` : ""}
        ${i && this._setupActive && this._setupStep === s ? c`<div class="banner" role="status">${this._t(
      "setup_current",
      { step: this._t(s), order: Ve.indexOf(s) + 1 }
    )}</div>` : ""}
        ${s !== "system" && this._readError ? c`<p role="alert">${this._t("load_error")}
          <ha-button @click=${() => this._loadPanelReads()}>${this._t("retry")}</ha-button></p>` : ""}
        ${i && s === "system" ? c`
          <nav><ha-button @click=${() => this._navigate("system", "health")}>${this._t("system_health")}</ha-button>
            <ha-button @click=${() => this._navigate("system", "info")}>${this._t("system_info")}</ha-button>
            <ha-button @click=${() => this._navigate("system", "guard_profile")}>${this._t("system_guard_profiles")}</ha-button></nav>
          ${this._address.type === "guard_profile" ? this._renderAdmin("system") : this._address.type === "health" ? this._renderHealth() : this._renderInfo()}
          ${this._address.type === "guard_profile" ? "" : this._renderDiagnosticsDownload()}` : !i && e === "unconfigured" ? c`<div class="empty"><p>${this._t("unconfigured_public")}</p></div>` : s === "overview" ? c`
            ${i && this._setupStep ? c`<div class="empty"><p>${this._t("setup_intro")}</p>
              <p>${Ve.map((_) => this._t(_)).join(" \u2192 ")}</p>
              <ha-button @click=${() => this._startSetup()}>${this._t("continue_setup")}</ha-button></div>` : ""}
            ${this._renderAutomations(t)}` : s === "todo" ? this._renderTodo() : s === "automations" ? c`${this._renderAutomations(t)}
                ${i ? this._renderAdmin(s) : ""}` : s === "people" ? c`${this._renderAdmin(s)}${this._renderAuthority()}` : this._renderAdmin(s)}
      </main>${this._hasInspector(s, i) ? c`<aside><ha-card class="form-card">${this._renderInspector()}</ha-card></aside>` : ""}</div>
      ${this._renderActionDialog()}
      ${this._toast ? c`<div class="toast" role="status">${this._toast}</div>` : ""}</div>`;
  }
  // Mockup tokens of D-I6-5 mapped onto HA theme variables; map-only tokens wait for the map.
  static styles = be`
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
    ha-button { margin:2px; }
    .change-summary { width:100%; text-align:left; }
    .goal-steps { margin-bottom:12px; } .goal-steps nav { margin-bottom:12px; }
    ha-button:focus-visible { outline:2px solid var(--primary-color); outline-offset:2px; }
    nav .tab { border:0; border-radius:0; background:none; color:var(--secondary-text-color); font-size:.95rem; font-weight:600; letter-spacing:.06em; text-transform:uppercase; padding:8px 14px; border-bottom:3px solid transparent; margin-bottom:-1px; }
    nav .tab[aria-selected="true"] { color:var(--primary-text-color); border-bottom-color:var(--primary-color); }
    .layout { display:grid; grid-template-columns:minmax(0,1fr) 320px; gap:16px; align-items:start; }
    .layout.single-column { grid-template-columns:minmax(0,1fr); }
    main, aside { min-width:0; }
    aside, .empty, .object-list, .change-set, .suggestions { background:var(--card-background-color); border:1px solid var(--divider-color); border-radius:12px; padding:16px; }
    aside { position:sticky; top:0; max-height:100vh; overflow:auto; padding:0; }
    .form-card { display:block; padding:16px; }
    .object-list { margin-bottom:14px; } .object-list ha-button { margin:0 6px 6px 0; }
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
    ha-input, ha-select { display:block; width:100%; margin-top:4px; }
    ha-checkbox, ha-switch { margin-right:8px; }
    ha-expansion-panel > summary { display:none; }
    fieldset { border:1px solid var(--divider-color); border-radius:8px; margin:12px 0; min-width:0; }
    legend { font-size:.9rem; } .array-item { border-bottom:1px solid var(--divider-color); padding-bottom:8px; }
    .field-error { display:block; color:var(--error-color); font-size:.8rem; margin-top:3px; }
    aside > ha-button { margin:8px 8px 0 0; }
    .dialog-backdrop { position:fixed; inset:0; z-index:10; background:var(--mdc-dialog-scrim-color, rgba(0,0,0,.45)); display:grid; place-items:center; padding:16px; }
    .action-dialog { background:var(--card-background-color); border:1px solid var(--divider-color); border-radius:14px; padding:18px; width:min(420px,100%); box-sizing:border-box; display:flex; flex-direction:column; gap:14px; box-shadow:0 18px 50px rgba(0,0,0,.25); }
    .action-dialog h2, .action-dialog p { margin:0; }
    .toast { position:fixed; left:50%; bottom:18px; transform:translateX(-50%); z-index:11; max-width:calc(100% - 32px); padding:8px 14px; border-radius:8px; background:var(--primary-text-color); color:var(--card-background-color); font-size:.85rem; }
    .change-set .actions, .change-set > ha-button { margin-top:8px; }
    .preview { display:grid; grid-template-columns:repeat(3,minmax(0,1fr)); gap:12px; margin-top:12px; }
    .preview section { padding:10px; border:1px solid var(--divider-color); border-radius:8px; overflow-wrap:anywhere; }
    .preview ul { padding-left:20px; }
    .saved-definition { white-space:pre-wrap; }
    @media(max-width:899px) { .layout, .preview { grid-template-columns:1fr; } aside { position:static; max-height:none; } }
  `;
};
customElements.define("heima-v3-panel", Ye);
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
