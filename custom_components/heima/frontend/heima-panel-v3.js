// node_modules/@lit/reactive-element/css-tag.js
var fe = globalThis, ge = fe.ShadowRoot && (fe.ShadyCSS === void 0 || fe.ShadyCSS.nativeShadow) && "adoptedStyleSheets" in Document.prototype && "replace" in CSSStyleSheet.prototype, De = Symbol(), ft = /* @__PURE__ */ new WeakMap(), ee = class {
  constructor(e, t, i) {
    if (this._$cssResult$ = !0, i !== De) throw Error("CSSResult is not constructable. Use `unsafeCSS` or `css` instead.");
    this.cssText = e, this.t = t;
  }
  get styleSheet() {
    let e = this.o, t = this.t;
    if (ge && e === void 0) {
      let i = t !== void 0 && t.length === 1;
      i && (e = ft.get(t)), e === void 0 && ((this.o = e = new CSSStyleSheet()).replaceSync(this.cssText), i && ft.set(t, e));
    }
    return e;
  }
  toString() {
    return this.cssText;
  }
}, gt = (n) => new ee(typeof n == "string" ? n : n + "", void 0, De), ze = (n, ...e) => {
  let t = n.length === 1 ? n[0] : e.reduce((i, a, o) => i + ((s) => {
    if (s._$cssResult$ === !0) return s.cssText;
    if (typeof s == "number") return s;
    throw Error("Value passed to 'css' function must be a 'css' function result: " + s + ". Use 'unsafeCSS' to pass non-literal values, but take care to ensure page security.");
  })(a) + n[o + 1], n[0]);
  return new ee(t, n, De);
}, mt = (n, e) => {
  if (ge) n.adoptedStyleSheets = e.map((t) => t instanceof CSSStyleSheet ? t : t.styleSheet);
  else for (let t of e) {
    let i = document.createElement("style"), a = fe.litNonce;
    a !== void 0 && i.setAttribute("nonce", a), i.textContent = t.cssText, n.appendChild(i);
  }
}, Re = ge ? (n) => n : (n) => n instanceof CSSStyleSheet ? ((e) => {
  let t = "";
  for (let i of e.cssRules) t += i.cssText;
  return gt(t);
})(n) : n;

// node_modules/@lit/reactive-element/reactive-element.js
var { is: pi, defineProperty: fi, getOwnPropertyDescriptor: gi, getOwnPropertyNames: mi, getOwnPropertySymbols: bi, getPrototypeOf: vi } = Object, me = globalThis, bt = me.trustedTypes, yi = bt ? bt.emptyScript : "", $i = me.reactiveElementPolyfillSupport, te = (n, e) => n, Ie = { toAttribute(n, e) {
  switch (e) {
    case Boolean:
      n = n ? yi : null;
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
} }, yt = (n, e) => !pi(n, e), vt = { attribute: !0, type: String, converter: Ie, reflect: !1, useDefault: !1, hasChanged: yt };
Symbol.metadata ??= Symbol("metadata"), me.litPropertyMetadata ??= /* @__PURE__ */ new WeakMap();
var R = class extends HTMLElement {
  static addInitializer(e) {
    this._$Ei(), (this.l ??= []).push(e);
  }
  static get observedAttributes() {
    return this.finalize(), this._$Eh && [...this._$Eh.keys()];
  }
  static createProperty(e, t = vt) {
    if (t.state && (t.attribute = !1), this._$Ei(), this.prototype.hasOwnProperty(e) && ((t = Object.create(t)).wrapped = !0), this.elementProperties.set(e, t), !t.noAccessor) {
      let i = Symbol(), a = this.getPropertyDescriptor(e, i, t);
      a !== void 0 && fi(this.prototype, e, a);
    }
  }
  static getPropertyDescriptor(e, t, i) {
    let { get: a, set: o } = gi(this.prototype, e) ?? { get() {
      return this[t];
    }, set(s) {
      this[t] = s;
    } };
    return { get: a, set(s) {
      let r = a?.call(this);
      o?.call(this, s), this.requestUpdate(e, r, i);
    }, configurable: !0, enumerable: !0 };
  }
  static getPropertyOptions(e) {
    return this.elementProperties.get(e) ?? vt;
  }
  static _$Ei() {
    if (this.hasOwnProperty(te("elementProperties"))) return;
    let e = vi(this);
    e.finalize(), e.l !== void 0 && (this.l = [...e.l]), this.elementProperties = new Map(e.elementProperties);
  }
  static finalize() {
    if (this.hasOwnProperty(te("finalized"))) return;
    if (this.finalized = !0, this._$Ei(), this.hasOwnProperty(te("properties"))) {
      let t = this.properties, i = [...mi(t), ...bi(t)];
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
      for (let a of i) t.unshift(Re(a));
    } else e !== void 0 && t.push(Re(e));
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
    return mt(e, this.constructor.elementStyles), e;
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
      let o = (i.converter?.toAttribute !== void 0 ? i.converter : Ie).toAttribute(t, i.type);
      this._$Em = e, o == null ? this.removeAttribute(a) : this.setAttribute(a, o), this._$Em = null;
    }
  }
  _$AK(e, t) {
    let i = this.constructor, a = i._$Eh.get(e);
    if (a !== void 0 && this._$Em !== a) {
      let o = i.getPropertyOptions(a), s = typeof o.converter == "function" ? { fromAttribute: o.converter } : o.converter?.fromAttribute !== void 0 ? o.converter : Ie;
      this._$Em = a;
      let r = s.fromAttribute(t, o.type);
      this[a] = r ?? this._$Ej?.get(a) ?? r, this._$Em = null;
    }
  }
  requestUpdate(e, t, i, a = !1, o) {
    if (e !== void 0) {
      let s = this.constructor;
      if (a === !1 && (o = this[e]), i ??= s.getPropertyOptions(e), !((i.hasChanged ?? yt)(o, t) || i.useDefault && i.reflect && o === this._$Ej?.get(e) && !this.hasAttribute(s._$Eu(e, i)))) return;
      this.C(e, t, i);
    }
    this.isUpdatePending === !1 && (this._$ES = this._$EP());
  }
  C(e, t, { useDefault: i, reflect: a, wrapped: o }, s) {
    i && !(this._$Ej ??= /* @__PURE__ */ new Map()).has(e) && (this._$Ej.set(e, s ?? t ?? this[e]), o !== !0 || s !== void 0) || (this._$AL.has(e) || (this.hasUpdated || i || (t = void 0), this._$AL.set(e, t)), a === !0 && this._$Em !== e && (this._$Eq ??= /* @__PURE__ */ new Set()).add(e));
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
        for (let [a, o] of this._$Ep) this[a] = o;
        this._$Ep = void 0;
      }
      let i = this.constructor.elementProperties;
      if (i.size > 0) for (let [a, o] of i) {
        let { wrapped: s } = o, r = this[a];
        s !== !0 || this._$AL.has(a) || r === void 0 || this.C(a, void 0, o, r);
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
R.elementStyles = [], R.shadowRootOptions = { mode: "open" }, R[te("elementProperties")] = /* @__PURE__ */ new Map(), R[te("finalized")] = /* @__PURE__ */ new Map(), $i?.({ ReactiveElement: R }), (me.reactiveElementVersions ??= []).push("2.1.2");

// node_modules/lit-html/lit-html.js
var Be = globalThis, $t = (n) => n, be = Be.trustedTypes, wt = be ? be.createPolicy("lit-html", { createHTML: (n) => n }) : void 0, xt = "$lit$", F = `lit$${Math.random().toFixed(9).slice(2)}$`, Et = "?" + F, wi = `<${Et}>`, K = document, ae = () => K.createComment(""), oe = (n) => n === null || typeof n != "object" && typeof n != "function", Ke = Array.isArray, ki = (n) => Ke(n) || typeof n?.[Symbol.iterator] == "function", qe = `[ \t\n\f\r]`, ie = /<(?:(!--|\/[^a-zA-Z])|(\/?[a-zA-Z][^>\s]*)|(\/?$))/g, kt = /-->/g, St = />/g, T = RegExp(`>|${qe}(?:([^\\s"'>=/]+)(${qe}*=${qe}*(?:[^ \t\n\f\r"'\`<>=]|("|')|))|$)`, "g"), jt = /'/g, Ct = /"/g, Pt = /^(?:script|style|textarea|title)$/i, Me = (n) => (e, ...t) => ({ _$litType$: n, strings: e, values: t }), c = Me(1), Ui = Me(2), Ti = Me(3), M = Symbol.for("lit-noChange"), A = Symbol.for("lit-nothing"), At = /* @__PURE__ */ new WeakMap(), B = K.createTreeWalker(K, 129);
function Gt(n, e) {
  if (!Ke(n) || !n.hasOwnProperty("raw")) throw Error("invalid template strings array");
  return wt !== void 0 ? wt.createHTML(e) : e;
}
var Si = (n, e) => {
  let t = n.length - 1, i = [], a, o = e === 2 ? "<svg>" : e === 3 ? "<math>" : "", s = ie;
  for (let r = 0; r < t; r++) {
    let d = n[r], l, _, h = -1, u = 0;
    for (; u < d.length && (s.lastIndex = u, _ = s.exec(d), _ !== null); ) u = s.lastIndex, s === ie ? _[1] === "!--" ? s = kt : _[1] !== void 0 ? s = St : _[2] !== void 0 ? (Pt.test(_[2]) && (a = RegExp("</" + _[2], "g")), s = T) : _[3] !== void 0 && (s = T) : s === T ? _[0] === ">" ? (s = a ?? ie, h = -1) : _[1] === void 0 ? h = -2 : (h = s.lastIndex - _[2].length, l = _[1], s = _[3] === void 0 ? T : _[3] === '"' ? Ct : jt) : s === Ct || s === jt ? s = T : s === kt || s === St ? s = ie : (s = T, a = void 0);
    let p = s === T && n[r + 1].startsWith("/>") ? " " : "";
    o += s === ie ? d + wi : h >= 0 ? (i.push(l), d.slice(0, h) + xt + d.slice(h) + F + p) : d + F + (h === -2 ? r : p);
  }
  return [Gt(n, o + (n[t] || "<?>") + (e === 2 ? "</svg>" : e === 3 ? "</math>" : "")), i];
}, se = class n {
  constructor({ strings: e, _$litType$: t }, i) {
    let a;
    this.parts = [];
    let o = 0, s = 0, r = e.length - 1, d = this.parts, [l, _] = Si(e, t);
    if (this.el = n.createElement(l, i), B.currentNode = this.el.content, t === 2 || t === 3) {
      let h = this.el.content.firstChild;
      h.replaceWith(...h.childNodes);
    }
    for (; (a = B.nextNode()) !== null && d.length < r; ) {
      if (a.nodeType === 1) {
        if (a.hasAttributes()) for (let h of a.getAttributeNames()) if (h.endsWith(xt)) {
          let u = _[s++], p = a.getAttribute(h).split(F), f = /([.?@])?(.*)/.exec(u);
          d.push({ type: 1, index: o, name: f[2], strings: p, ctor: f[1] === "." ? Oe : f[1] === "?" ? Le : f[1] === "@" ? Ue : Y }), a.removeAttribute(h);
        } else h.startsWith(F) && (d.push({ type: 6, index: o }), a.removeAttribute(h));
        if (Pt.test(a.tagName)) {
          let h = a.textContent.split(F), u = h.length - 1;
          if (u > 0) {
            a.textContent = be ? be.emptyScript : "";
            for (let p = 0; p < u; p++) a.append(h[p], ae()), B.nextNode(), d.push({ type: 2, index: ++o });
            a.append(h[u], ae());
          }
        }
      } else if (a.nodeType === 8) if (a.data === Et) d.push({ type: 2, index: o });
      else {
        let h = -1;
        for (; (h = a.data.indexOf(F, h + 1)) !== -1; ) d.push({ type: 7, index: o }), h += F.length - 1;
      }
      o++;
    }
  }
  static createElement(e, t) {
    let i = K.createElement("template");
    return i.innerHTML = e, i;
  }
};
function Z(n, e, t = n, i) {
  if (e === M) return e;
  let a = i !== void 0 ? t._$Co?.[i] : t._$Cl, o = oe(e) ? void 0 : e._$litDirective$;
  return a?.constructor !== o && (a?._$AO?.(!1), o === void 0 ? a = void 0 : (a = new o(n), a._$AT(n, t, i)), i !== void 0 ? (t._$Co ??= [])[i] = a : t._$Cl = a), a !== void 0 && (e = Z(n, a._$AS(n, e.values), a, i)), e;
}
var Fe = class {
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
    let { el: { content: t }, parts: i } = this._$AD, a = (e?.creationScope ?? K).importNode(t, !0);
    B.currentNode = a;
    let o = B.nextNode(), s = 0, r = 0, d = i[0];
    for (; d !== void 0; ) {
      if (s === d.index) {
        let l;
        d.type === 2 ? l = new ne(o, o.nextSibling, this, e) : d.type === 1 ? l = new d.ctor(o, d.name, d.strings, this, e) : d.type === 6 && (l = new Te(o, this, e)), this._$AV.push(l), d = i[++r];
      }
      s !== d?.index && (o = B.nextNode(), s++);
    }
    return B.currentNode = K, a;
  }
  p(e) {
    let t = 0;
    for (let i of this._$AV) i !== void 0 && (i.strings !== void 0 ? (i._$AI(e, i, t), t += i.strings.length - 2) : i._$AI(e[t])), t++;
  }
}, ne = class n {
  get _$AU() {
    return this._$AM?._$AU ?? this._$Cv;
  }
  constructor(e, t, i, a) {
    this.type = 2, this._$AH = A, this._$AN = void 0, this._$AA = e, this._$AB = t, this._$AM = i, this.options = a, this._$Cv = a?.isConnected ?? !0;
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
    e = Z(this, e, t), oe(e) ? e === A || e == null || e === "" ? (this._$AH !== A && this._$AR(), this._$AH = A) : e !== this._$AH && e !== M && this._(e) : e._$litType$ !== void 0 ? this.$(e) : e.nodeType !== void 0 ? this.T(e) : ki(e) ? this.k(e) : this._(e);
  }
  O(e) {
    return this._$AA.parentNode.insertBefore(e, this._$AB);
  }
  T(e) {
    this._$AH !== e && (this._$AR(), this._$AH = this.O(e));
  }
  _(e) {
    this._$AH !== A && oe(this._$AH) ? this._$AA.nextSibling.data = e : this.T(K.createTextNode(e)), this._$AH = e;
  }
  $(e) {
    let { values: t, _$litType$: i } = e, a = typeof i == "number" ? this._$AC(e) : (i.el === void 0 && (i.el = se.createElement(Gt(i.h, i.h[0]), this.options)), i);
    if (this._$AH?._$AD === a) this._$AH.p(t);
    else {
      let o = new Fe(a, this), s = o.u(this.options);
      o.p(t), this.T(s), this._$AH = o;
    }
  }
  _$AC(e) {
    let t = At.get(e.strings);
    return t === void 0 && At.set(e.strings, t = new se(e)), t;
  }
  k(e) {
    Ke(this._$AH) || (this._$AH = [], this._$AR());
    let t = this._$AH, i, a = 0;
    for (let o of e) a === t.length ? t.push(i = new n(this.O(ae()), this.O(ae()), this, this.options)) : i = t[a], i._$AI(o), a++;
    a < t.length && (this._$AR(i && i._$AB.nextSibling, a), t.length = a);
  }
  _$AR(e = this._$AA.nextSibling, t) {
    for (this._$AP?.(!1, !0, t); e !== this._$AB; ) {
      let i = $t(e).nextSibling;
      $t(e).remove(), e = i;
    }
  }
  setConnected(e) {
    this._$AM === void 0 && (this._$Cv = e, this._$AP?.(e));
  }
}, Y = class {
  get tagName() {
    return this.element.tagName;
  }
  get _$AU() {
    return this._$AM._$AU;
  }
  constructor(e, t, i, a, o) {
    this.type = 1, this._$AH = A, this._$AN = void 0, this.element = e, this.name = t, this._$AM = a, this.options = o, i.length > 2 || i[0] !== "" || i[1] !== "" ? (this._$AH = Array(i.length - 1).fill(new String()), this.strings = i) : this._$AH = A;
  }
  _$AI(e, t = this, i, a) {
    let o = this.strings, s = !1;
    if (o === void 0) e = Z(this, e, t, 0), s = !oe(e) || e !== this._$AH && e !== M, s && (this._$AH = e);
    else {
      let r = e, d, l;
      for (e = o[0], d = 0; d < o.length - 1; d++) l = Z(this, r[i + d], t, d), l === M && (l = this._$AH[d]), s ||= !oe(l) || l !== this._$AH[d], l === A ? e = A : e !== A && (e += (l ?? "") + o[d + 1]), this._$AH[d] = l;
    }
    s && !a && this.j(e);
  }
  j(e) {
    e === A ? this.element.removeAttribute(this.name) : this.element.setAttribute(this.name, e ?? "");
  }
}, Oe = class extends Y {
  constructor() {
    super(...arguments), this.type = 3;
  }
  j(e) {
    this.element[this.name] = e === A ? void 0 : e;
  }
}, Le = class extends Y {
  constructor() {
    super(...arguments), this.type = 4;
  }
  j(e) {
    this.element.toggleAttribute(this.name, !!e && e !== A);
  }
}, Ue = class extends Y {
  constructor(e, t, i, a, o) {
    super(e, t, i, a, o), this.type = 5;
  }
  _$AI(e, t = this) {
    if ((e = Z(this, e, t, 0) ?? A) === M) return;
    let i = this._$AH, a = e === A && i !== A || e.capture !== i.capture || e.once !== i.once || e.passive !== i.passive, o = e !== A && (i === A || a);
    a && this.element.removeEventListener(this.name, this, i), o && this.element.addEventListener(this.name, this, e), this._$AH = e;
  }
  handleEvent(e) {
    typeof this._$AH == "function" ? this._$AH.call(this.options?.host ?? this.element, e) : this._$AH.handleEvent(e);
  }
}, Te = class {
  constructor(e, t, i) {
    this.element = e, this.type = 6, this._$AN = void 0, this._$AM = t, this.options = i;
  }
  get _$AU() {
    return this._$AM._$AU;
  }
  _$AI(e) {
    Z(this, e);
  }
};
var ji = Be.litHtmlPolyfillSupport;
ji?.(se, ne), (Be.litHtmlVersions ??= []).push("3.3.3");
var Nt = (n, e, t) => {
  let i = t?.renderBefore ?? e, a = i._$litPart$;
  if (a === void 0) {
    let o = t?.renderBefore ?? null;
    i._$litPart$ = a = new ne(e.insertBefore(ae(), o), o, void 0, t ?? {});
  }
  return a._$AI(n), a;
};

// node_modules/lit-element/lit-element.js
var We = globalThis, O = class extends R {
  constructor() {
    super(...arguments), this.renderOptions = { host: this }, this._$Do = void 0;
  }
  createRenderRoot() {
    let e = super.createRenderRoot();
    return this.renderOptions.renderBefore ??= e.firstChild, e;
  }
  update(e) {
    let t = this.render();
    this.hasUpdated || (this.renderOptions.isConnected = this.isConnected), super.update(e), this._$Do = Nt(t, this.renderRoot, this.renderOptions);
  }
  connectedCallback() {
    super.connectedCallback(), this._$Do?.setConnected(!0);
  }
  disconnectedCallback() {
    super.disconnectedCallback(), this._$Do?.setConnected(!1);
  }
  render() {
    return M;
  }
};
O._$litElement$ = !0, O.finalized = !0, We.litElementHydrateSupport?.({ LitElement: O });
var Ci = We.litElementPolyfillSupport;
Ci?.({ LitElement: O });
(We.litElementVersions ??= []).push("4.2.2");

// frontend/locales/en.json
var ve = {
  panel_title: "Heima",
  add_variant: "Add variant",
  variant_replace_source: "Use the complementary scenario for the original routine",
  "when.label": "When",
  "when.always": "Always",
  "when.variant_axis": "Change scenario axis",
  "when.choose_axis": "Choose an axis",
  "when.axis.quiet_hours": "Quiet hours",
  "when.axis.privacy": "Privacy",
  "when.quiet_hours.true": "Only during quiet hours",
  "when.quiet_hours.false": "Only outside quiet hours",
  "when.privacy.true": "Only while the room is private",
  "when.privacy.false": "Only while the room is not private",
  "when.producer_needed": "A producer for {fact} is needed.",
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
  "avatar_state.home": "home",
  "avatar_season.spring": "spring",
  "avatar_season.summer": "summer",
  "avatar_season.autumn": "autumn",
  "avatar_season.winter": "winter",
  load_error: "Could not load Heima objects.",
  add_object: "Add {kind}",
  suggestions: "Suggestions",
  show_dismissed: "Show dismissed",
  excluded_derived_object: "Excluded",
  no_suggestions: "No suggestions right now.",
  accept_suggestion: "Accept",
  suggestion_staged: "Already staged",
  dismiss_suggestion: "Dismiss",
  dismiss_all: "Dismiss all",
  no_room: "No room",
  other_devices_in_room: "Other devices in this room ({count})",
  goal_needs: "Devices for this goal",
  goal_steps: "Goal steps",
  goal_trail_separator: "\u203A",
  new_goal: "New goal",
  goal_step_goal: "Goal",
  goal_step_conditions: "Conditions",
  goal_step_settings: "Settings",
  goal_whole_house: "Whole house",
  goal_other_automations: "Other automations",
  goal_choose_place: "Choose a place",
  goal_choose_goal: "Choose a goal",
  goal_exit: "Exit",
  goal_reopen: "Reopen",
  goal_discard: "Discard",
  goal_cancel: "Cancel",
  goal_open_prompt: "A goal draft is still open. Reopen or discard it?",
  goal_switch_prompt: "Discard the open goal draft and start a different goal?",
  goal_reopen_group_prompt: "Reopen the current goal draft or discard it and reopen this goal?",
  goal_kept_edits: "Kept because another automation still needs them: {names}",
  goal_required_by_goal: "Required by the goal",
  "choice.capability.occupancy": "Someone is home",
  "choice.capability.opening_security": "Opening is safe to open",
  "choice.capability.ambient_dark": "It is dark enough",
  "choice.capability.quiet_hours.v1": "Quiet hours are off",
  goal_conditions_shared: "Also used by {names}. Changing these conditions returns those automations to trial until promoted again.",
  goal_producer_threshold: "Threshold",
  goal_conditions_intro: "Heima acts only when all these conditions are true.",
  goal_trial_notice: "Automations start in trial (notification only). Nothing changes before Apply.",
  goal_apply_draft_notice: "The open goal draft was discarded; its staged devices were applied.",
  session_reload_discarded: "Unapplied changes from before the reload were discarded.",
  goal_apply_draft_warning: "Applying discards the open goal draft and applies its staged devices.",
  goal_needs_devices: "Needs: {devices}",
  goal_step_counter: "Step {step} of {total}",
  goal_which: "Which {step}?",
  goal_use_this: "Use this {step}",
  goal_use_this_sensor: "Use this {step}",
  goal_use_selection: "Use selection ({count})",
  goal_add_another_sensor: "Add another sensor",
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
  "kind.opening": "Opening",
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
  "kind.guard_profile": "Conditions",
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
  "reference_kind.reaction": "automation",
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
  "field.producer": "Producer",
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
  changes: "Changes",
  change_group_goal: "Goal \xB7 {name}",
  change_group_object: "{name}",
  change_group_batch: "Suggested items",
  change_group_reaction: "Reaction group \xB7 {name}",
  change_group_adoptions: "Adoptions",
  change_group_remove: "Removals",
  new_change: "New",
  change_change: "Change",
  remove_change: "Remove",
  reopen_change: "Reopen",
  discard_change: "Discard",
  discard_all: "Discard all",
  empty_value: "empty",
  current_value: "Current: {value}",
  edited_value: "Edit: {value}",
  no_staged_changes: "There are no changes in this session.",
  change_kept_edits: "Kept because another change still needs them: {names}",
  "staging_error.range_bounds": "Allowed: {min}\u2013{max}.",
  loading: "Loading\u2026",
  "reaction_descriptor.routine.actuation_bundle.label": "Turn on lights when someone enters",
  "goal_preset.routine.actuation_bundle.room_entry_light": "Light on when someone enters",
  "goal_preset.routine.actuation_bundle.room_vacancy_off": "Light off when the room empties",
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
  apply_changes: "Apply changes",
  what_changes: "What changes",
  preview_no_field_change: "No field changes.",
  house_effects: "Effects on the house",
  reaction_overlap_warning: "{name} and {other} can act on the same light at the same moment: Heima then blocks both",
  blocking_errors: "Blocking errors",
  no_effects: "No other parts of the house are affected.",
  no_errors: "No blocking errors.",
  open_related: "Open related section",
  "impact.breaking": "{id} is affected and needs review.",
  "impact.breaking_reaction": "Adopting this change returns Reaction {id} to trial. Promotion and consent are needed again.",
  reaction_adopted_trial: "{name} returns to trial. Promotion and consent are needed again.",
  "impact.semantic_only": "{id} changes meaning; review its behavior.",
  adopt_change: "Adopt this change",
  adopt_all: "Adopt in all",
  adopt_failed: "Could not adopt the affected Reactions. Preview the changes again.",
  guard_profile_used_by: "Reactions using this guard profile",
  guard_profile_unused: "No Reactions use this guard profile.",
  guard_profile_adoption_consequence: "Changing this guard profile stops its users until each Reaction is adopted. Adoption returns each Reaction to trial; promotion and consent are needed again.",
  used_by: "Used by",
  used_by_none: "No automations use this item.",
  actuator_removal_consequence: "Removing this device can make these automations invalid. Review their effects before applying.",
  guard_profile_removal_consequence: "Removing these Conditions affects the automations that use them. Review those changes before applying.",
  "group.member_of": "Group: {group}",
  base_changed: "The house changed. Review the rebased edits and preview again.",
  preview_failed: "Preview is unavailable. Try again.",
  apply_failed: "Apply did not complete. Retry with the same operation ID.",
  rebase_failed: "Could not reload the current configuration. Try again.",
  resolve_conflicts: "Resolve these edits before previewing again.",
  edit_conflict: "{kind} {name} changed on the server.",
  object_removed: "This object was removed.",
  remove_consent_authority_first: "Remove {id} from household consent authority first.",
  todo: "To do",
  setup_intro: "Set up the house in this order. Each step is saved through preview and apply.",
  continue_setup: "Continue setup",
  continue_devices: "Continue",
  "setup_step.topology": "Topology",
  "setup_step.goals": "Goals",
  "setup_step.devices": "Other devices",
  "setup_step.people": "People and notifications",
  "opening_type.door": "door",
  "opening_type.window": "window",
  "opening_type.door_window": "door window",
  "opening_type.passage": "passage",
  "opening_orientation.north": "North",
  "opening_orientation.northeast": "Northeast",
  "opening_orientation.east": "East",
  "opening_orientation.southeast": "Southeast",
  "opening_orientation.south": "South",
  "opening_orientation.southwest": "Southwest",
  "opening_orientation.west": "West",
  "opening_orientation.northwest": "Northwest",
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
  settings: "Settings",
  edit_object_button: "Change",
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
  "field.limit": "Limit",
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
  "choice.capability_id.precipitation": "Precipitation",
  "choice.capability_id.precipitation.help": "Checks a rain reading or hazard state before a routine acts.",
  "choice.capability_id.wind": "Wind",
  "choice.capability_id.wind.help": "Checks a wind reading or hazard state before a routine acts.",
  "choice.capability_id.quiet_hours.v1": "Quiet hours",
  "choice.capability_id.quiet_hours.v1.help": "Allows action only when quiet hours are inactive.",
  "choice.capability_id.occupancy": "Occupancy",
  "choice.capability_id.opening_security": "Opening security",
  "choice.capability_id.opening_security.help": "Requires someone at home and the alarm disarmed when installed.",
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
  "template.layer2.boolean_state": "Boolean state",
  "variant.binding.attribute_read_binding": "Attribute read",
  "variant.binding.attribute_read_binding.help": "Read a named attribute from the HA entity.",
  "variant.binding.state_read_binding": "State read",
  "variant.binding.state_read_binding.help": "Read the HA entity state.",
  "variant.bindings.ambient_dark": "Ambient darkness",
  "variant.bindings.wind": "Wind",
  "variant.bindings.wind.help": "Bind a wind reading with a limit or a wind hazard state.",
  "variant.bindings.precipitation": "Precipitation",
  "variant.bindings.precipitation.help": "Bind a precipitation reading with a limit or a precipitation hazard state.",
  "variant.canonical_binding.reading": "Reading",
  "variant.canonical_binding.reading.help": "Veto action at or above the required limit.",
  "variant.canonical_binding.hazard_state": "Hazard state",
  "variant.canonical_binding.hazard_state.help": "Veto action while the hazard is active or unavailable.",
  "variant.bindings.ambient_dark.help": "Choose a staged darkness condition for this guard.",
  "variant.bindings.quiet_hours.v1": "Quiet hours",
  "variant.bindings.quiet_hours.v1.help": "Use a staged whole-house quiet-hours state.",
  "variant.bindings.occupancy": "Occupancy",
  "variant.bindings.opening_security": "Opening security",
  "variant.bindings.opening_security.help": "Someone must be home and the alarm disarmed when installed.",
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
  "template.layer2.attribute.weather.wind_speed": "Weather wind speed",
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
var Dt = {
  panel_title: "Heima",
  add_variant: "Aggiungi variante",
  variant_replace_source: "Usa lo scenario complementare per la routine originale",
  "when.label": "Quando",
  "when.always": "Sempre",
  "when.variant_axis": "Cambia l'asse dello scenario",
  "when.choose_axis": "Scegli un asse",
  "when.axis.quiet_hours": "Ore di silenzio",
  "when.axis.privacy": "Privacy",
  "when.quiet_hours.true": "Solo durante le ore di silenzio",
  "when.quiet_hours.false": "Solo fuori dalle ore di silenzio",
  "when.privacy.true": "Solo quando la stanza \xE8 privata",
  "when.privacy.false": "Solo quando la stanza non \xE8 privata",
  "when.producer_needed": "Serve una fonte per {fact}.",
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
  "avatar_state.home": "a casa",
  "avatar_season.spring": "primavera",
  "avatar_season.summer": "estate",
  "avatar_season.autumn": "autunno",
  "avatar_season.winter": "inverno",
  load_error: "Impossibile caricare gli oggetti Heima.",
  add_object: "Aggiungi {kind}",
  suggestions: "Suggerimenti",
  show_dismissed: "Mostra ignorati",
  excluded_derived_object: "Escluso",
  no_suggestions: "Nessun suggerimento al momento.",
  accept_suggestion: "Accetta",
  suggestion_staged: "Gi\xE0 preparato",
  dismiss_suggestion: "Ignora",
  dismiss_all: "Ignora tutti",
  no_room: "Nessuna stanza",
  other_devices_in_room: "Altri dispositivi in questa stanza ({count})",
  goal_needs: "Dispositivi per questo obiettivo",
  goal_steps: "Passi dell'obiettivo",
  goal_trail_separator: "\u203A",
  new_goal: "Nuovo obiettivo",
  goal_step_goal: "Obiettivo",
  goal_step_conditions: "Condizioni",
  goal_step_settings: "Impostazioni",
  goal_whole_house: "Tutta la casa",
  goal_other_automations: "Altre automazioni",
  goal_choose_place: "Scegli un luogo",
  goal_choose_goal: "Scegli un obiettivo",
  goal_exit: "Esci",
  goal_reopen: "Riapri",
  goal_discard: "Scarta",
  goal_cancel: "Annulla",
  goal_open_prompt: "Un obiettivo \xE8 ancora aperto. Riaprirlo o scartarlo?",
  goal_switch_prompt: "Scartare l'obiettivo aperto e iniziarne un altro?",
  goal_reopen_group_prompt: "Riaprire l'obiettivo attuale o scartarlo e riaprire questo obiettivo?",
  goal_kept_edits: "Conservati perch\xE9 un'altra automazione ne ha bisogno: {names}",
  goal_required_by_goal: "Richiesto dall'obiettivo",
  "choice.capability.occupancy": "Qualcuno \xE8 in casa",
  "choice.capability.opening_security": "L'apertura pu\xF2 essere aperta in sicurezza",
  "choice.capability.ambient_dark": "\xC8 abbastanza buio",
  "choice.capability.quiet_hours.v1": "Le ore di silenzio sono disattivate",
  goal_conditions_shared: "Usato anche da {names}. Cambiare queste condizioni riporta quelle automazioni in prova finch\xE9 non vengono promosse di nuovo.",
  goal_producer_threshold: "Soglia",
  goal_conditions_intro: "Heima agisce solo quando tutte queste condizioni sono vere.",
  goal_trial_notice: "Le automazioni iniziano in prova (solo notifiche). Nulla cambia prima di Applica.",
  goal_apply_draft_notice: "L'obiettivo aperto \xE8 stato scartato; i dispositivi preparati sono stati applicati.",
  session_reload_discarded: "Le modifiche non applicate prima del ricaricamento sono state scartate.",
  goal_apply_draft_warning: "Applicare scarta l'obiettivo aperto e applica i dispositivi preparati.",
  goal_needs_devices: "Ti serve: {devices}",
  goal_step_counter: "Passo {step} di {total}",
  goal_which: "Quale {step}?",
  goal_use_this: "Usa questa {step}",
  goal_use_this_sensor: "Usa questo {step}",
  goal_use_selection: "Usa la selezione ({count})",
  goal_add_another_sensor: "Aggiungi un altro sensore",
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
  "kind.opening": "Apertura",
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
  "kind.guard_profile": "Condizioni",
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
  "reference_kind.reaction": "automazione",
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
  "field.producer": "Produttore",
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
  changes: "Modifiche",
  change_group_goal: "Obiettivo \xB7 {name}",
  change_group_object: "{name}",
  change_group_batch: "Elementi suggeriti",
  change_group_reaction: "Gruppo di Reaction \xB7 {name}",
  change_group_adoptions: "Adozioni",
  change_group_remove: "Rimozioni",
  new_change: "Nuovo",
  change_change: "Modifica",
  remove_change: "Rimuovi",
  reopen_change: "Riapri",
  discard_change: "Scarta",
  discard_all: "Scarta tutto",
  empty_value: "vuoto",
  current_value: "Attuale: {value}",
  edited_value: "Modifica: {value}",
  no_staged_changes: "Non ci sono modifiche in questa sessione.",
  change_kept_edits: "Mantenute perch\xE9 servono a un'altra modifica: {names}",
  "staging_error.range_bounds": "Consentito: {min}\u2013{max}.",
  loading: "Caricamento\u2026",
  "reaction_descriptor.routine.actuation_bundle.label": "Accendi le luci quando entra qualcuno",
  "goal_preset.routine.actuation_bundle.room_entry_light": "Luce accesa quando entra qualcuno",
  "goal_preset.routine.actuation_bundle.room_vacancy_off": "Luce spenta quando la stanza si svuota",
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
  apply_changes: "Applica modifiche",
  what_changes: "Cosa cambia",
  preview_no_field_change: "Nessun campo cambia.",
  house_effects: "Effetti sul resto della casa",
  reaction_overlap_warning: "{name} e {other} possono agire sulla stessa luce nello stesso momento: Heima blocca entrambi",
  blocking_errors: "Errori bloccanti",
  no_effects: "Nessun'altra parte della casa \xE8 coinvolta.",
  no_errors: "Nessun errore bloccante.",
  open_related: "Apri sezione collegata",
  "impact.breaking": "{id} \xE8 coinvolto e richiede una revisione.",
  "impact.breaking_reaction": "Adottare questa modifica riporta la Reaction {id} in prova. Servono di nuovo promozione e consenso.",
  reaction_adopted_trial: "{name} torna in prova. Servono di nuovo promozione e consenso.",
  "impact.semantic_only": "{id} cambia significato; controllane il comportamento.",
  adopt_change: "Adotta questa modifica",
  adopt_all: "Adotta per tutte",
  adopt_failed: "Impossibile adottare le Reaction coinvolte. Rivedi di nuovo le modifiche.",
  guard_profile_used_by: "Reaction che usano questo profilo di guardia",
  guard_profile_unused: "Nessuna Reaction usa questo profilo di guardia.",
  guard_profile_adoption_consequence: "La modifica di questo profilo di guardia interrompe le Reaction che lo usano finch\xE9 non vengono adottate. L'adozione riporta ogni Reaction in prova; servono di nuovo promozione e consenso.",
  used_by: "Usato da",
  used_by_none: "Nessuna automazione usa questo elemento.",
  actuator_removal_consequence: "Rimuovere questo dispositivo pu\xF2 rendere non valide queste automazioni. Controlla i loro effetti prima di applicare.",
  guard_profile_removal_consequence: "Rimuovere queste Condizioni influisce sulle automazioni che le usano. Controlla le modifiche prima di applicarle.",
  "group.member_of": "Gruppo: {group}",
  base_changed: "La casa \xE8 cambiata. Controlla le modifiche ribasate e rivedi l'anteprima.",
  preview_failed: "Anteprima non disponibile. Riprova.",
  apply_failed: "Applicazione non completata. Riprova con lo stesso ID operazione.",
  rebase_failed: "Impossibile caricare la configurazione attuale. Riprova.",
  resolve_conflicts: "Risolvi queste modifiche prima di vedere l\u2019anteprima.",
  edit_conflict: "{kind} {name} \xE8 cambiato sul server.",
  object_removed: "Questo oggetto \xE8 stato rimosso.",
  remove_consent_authority_first: "Rimuovi prima {id} dall\u2019autorit\xE0 di consenso della casa.",
  todo: "Da fare",
  setup_intro: "Configura la casa in quest\u2019ordine. Ogni passo viene salvato con anteprima e applicazione.",
  continue_setup: "Continua la configurazione",
  continue_devices: "Continua",
  "setup_step.topology": "Topologia",
  "setup_step.goals": "Obiettivi",
  "setup_step.devices": "Altri dispositivi",
  "setup_step.people": "Persone e notifiche",
  "opening_type.door": "porta",
  "opening_type.window": "finestra",
  "opening_type.door_window": "portafinestra",
  "opening_type.passage": "passaggio",
  "opening_orientation.north": "nord",
  "opening_orientation.northeast": "nord-est",
  "opening_orientation.east": "est",
  "opening_orientation.southeast": "sud-est",
  "opening_orientation.south": "sud",
  "opening_orientation.southwest": "sud-ovest",
  "opening_orientation.west": "ovest",
  "opening_orientation.northwest": "nord-ovest",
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
  settings: "Impostazioni",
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
  "field.limit": "Limite",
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
  "choice.capability_id.precipitation": "Precipitazioni",
  "choice.capability_id.precipitation.help": "Controlla una lettura o uno stato di pericolo prima di una routine.",
  "choice.capability_id.wind": "Vento",
  "choice.capability_id.wind.help": "Controlla una lettura o uno stato di pericolo prima di una routine.",
  "choice.capability_id.quiet_hours.v1": "Ore di silenzio",
  "choice.capability_id.quiet_hours.v1.help": "Consente l'azione solo quando le ore di silenzio sono disattivate.",
  "choice.capability_id.occupancy": "Occupazione",
  "choice.capability_id.opening_security": "Sicurezza dell'apertura",
  "choice.capability_id.opening_security.help": "Richiede qualcuno in casa e l'allarme disinserito, se presente.",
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
  "template.layer2.boolean_state": "Stato booleano",
  "variant.binding.attribute_read_binding": "Lettura attributo",
  "variant.binding.attribute_read_binding.help": "Legge un attributo specifico dell'entit\xE0 HA.",
  "variant.binding.state_read_binding": "Lettura stato",
  "variant.binding.state_read_binding.help": "Legge lo stato dell'entit\xE0 HA.",
  "variant.bindings.ambient_dark": "Buio ambientale",
  "variant.bindings.wind": "Vento",
  "variant.bindings.wind.help": "Collega una lettura del vento con limite o uno stato di pericolo.",
  "variant.bindings.precipitation": "Precipitazioni",
  "variant.bindings.precipitation.help": "Collega una lettura delle precipitazioni con limite o uno stato di pericolo.",
  "variant.canonical_binding.reading": "Lettura",
  "variant.canonical_binding.reading.help": "Blocca l'azione al limite richiesto o sopra di esso.",
  "variant.canonical_binding.hazard_state": "Stato di pericolo",
  "variant.canonical_binding.hazard_state.help": "Blocca l'azione quando il pericolo \xE8 attivo o non disponibile.",
  "variant.bindings.ambient_dark.help": "Scegli una condizione di buio configurata per questa guardia.",
  "variant.bindings.quiet_hours.v1": "Ore di silenzio",
  "variant.bindings.quiet_hours.v1.help": "Usa uno stato configurato per le ore di silenzio della casa.",
  "variant.bindings.occupancy": "Occupazione",
  "variant.bindings.opening_security": "Sicurezza dell'apertura",
  "variant.bindings.opening_security.help": "Qualcuno deve essere in casa e l'allarme disinserito, se presente.",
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
  "template.layer2.attribute.weather.wind_speed": "Velocit\xE0 del vento meteo",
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
var W = Object.freeze({
  overview: {},
  todo: {},
  house: { room: !0, opening: !0, zone: !0, map: !1 },
  devices: { sensor: !0, actuator: !0, fusion_rule: !0, actuator_defaults: !0 },
  people: { person: !0, consent_authority: !1 },
  automations: { reaction: !0, proposal: !0, guard_profile: !0, goal: !1 },
  notifications: { recipient: !0 },
  system: { info: !1, health: !1 },
  changes: {}
}), zt = Object.freeze(Object.keys(W).filter((n) => n !== "todo" && n !== "changes"));
function H(n) {
  let e;
  try {
    e = new URL(n, "http://heima.local");
  } catch {
    return { section: "overview" };
  }
  let t = e.pathname.split("/").filter(Boolean);
  if (t[0] !== "heima" || t.length > 4 || !Object.hasOwn(W, t[1])) return { section: "overview" };
  let i = t[1];
  if (t.length === 2) return { section: i };
  let a = t[2];
  if (!Object.hasOwn(W[i], a)) return { section: "overview" };
  if (t.length === 3)
    return i === "automations" && a === "goal" ? {
      section: i,
      type: a,
      ...e.searchParams.has("room") ? { room: e.searchParams.get("room") } : {},
      ...e.searchParams.has("step") ? { step: e.searchParams.get("step") } : {}
    } : { section: i, type: a };
  if (!W[i][a]) return { section: "overview" };
  let o;
  try {
    o = decodeURIComponent(t[3]);
  } catch {
    return { section: "overview" };
  }
  return o ? { section: i, type: a, id: o } : { section: "overview" };
}
function He(n, e, t, i = {}) {
  if (!Object.hasOwn(W, n)) return "/heima/overview";
  if (e === void 0) return `/heima/${n}`;
  if (!Object.hasOwn(W[n], e)) return "/heima/overview";
  if (t === void 0) {
    let a = `/heima/${n}/${e}`;
    if (n !== "automations" || e !== "goal") return a;
    let o = new URLSearchParams();
    return i.room && o.set("room", i.room), i.step && o.set("step", i.step), `${a}${o.size ? `?${o}` : ""}`;
  }
  return !W[n][e] || !t ? "/heima/overview" : `/heima/${n}/${e}/${encodeURIComponent(t)}`;
}

// frontend/src/state.js
function Rt(n, e) {
  return e ? n.composed_generation_id === null ? "unconfigured" : "ready" : "unreachable";
}
function It(n, e, t, i) {
  return n === "error" ? e.includes("administrator") ? "health_error_admin" : "health_error_public" : t && i && t !== i ? "panel_outdated" : n === "degraded" && e.includes("administrator") ? "health_degraded" : null;
}
function Ve(n) {
  let e = Object.entries(n?.entities || {}).find(
    ([, i]) => i.platform === "heima" && i.translation_key === "health"
  ), t = e?.[1].entity_id || e?.[0];
  return t ? n?.states?.[t]?.state : void 0;
}

// frontend/src/suggestions.js
function Ei(n) {
  return n.object_kind === "zone" ? "house" : n.object_kind === "person" ? "people" : "devices";
}
function qt(n, e, t = /* @__PURE__ */ new Set()) {
  let i = n.filter((r) => Ei(r) === e), a = /* @__PURE__ */ new Map(), o = (r, d) => {
    a.has(r) || a.set(r, /* @__PURE__ */ new Map()), a.get(r).set(`${d.key.source}\0${d.key.source_id}`, d);
  };
  for (let r of i) {
    let d = ["discovery_entity", "actuator_entity", "device_sibling"].includes(r.key.source), l = e === "devices" && d ? r.room_id ? `room:${r.room_id}` : "no-room" : r.key.source === "actuator_entity" && r.grouping_key ? `actuator:${r.grouping_key}` : r.key.source === "device_sibling" && r.device_id ? `device:${r.device_id}` : r.suggested_location?.room_id ? `room:${r.suggested_location.room_id}:${r.object_kind}` : `single:${r.key.source}:${r.key.source_id}`;
    o(l, r), e === "devices" && r.device_id && t.has(r.device_id) && o(`device:${r.device_id}`, r);
  }
  let s = [...a.entries()];
  return e === "devices" && s.sort(([r], [d]) => {
    let l = (_) => _ === "no-room" ? 1 : _.startsWith("room:") ? 0 : 2;
    return l(r) - l(d) || r.localeCompare(d);
  }), s.map(([r, d]) => ({ key: r, items: [...d.values()] }));
}
function ye(n, e) {
  return n.some((t) => t === e || t === "/" || e.startsWith(`${t}/`) || t.startsWith(`${e}/`));
}
function $e(n) {
  return structuredClone(n.definition);
}
function we(n, e) {
  let t = {
    room: "room_id",
    zone: "zone_id",
    sensor: "sensor_id",
    actuator: "actuator_id",
    person: "ha_person_id"
  }, i = n.definition[t[n.object_kind]];
  return e.some((a) => a.object_kind === n.object_kind && (a.object_id === i || n.object_kind === "actuator" && a.payload?.entity_id === n.definition.entity_id || n.object_kind === "sensor" && JSON.stringify(a.payload?.binding) === JSON.stringify(n.definition.binding)));
}
function I(n, e) {
  if (!e.has(n))
    return e.add(n), n;
  let t = 2;
  for (; e.has(`${n}_${t}`); ) t += 1;
  let i = `${n}_${t}`;
  return e.add(i), i;
}
function V(n, e, t, i = !1, a = !1, o = void 0, s = null) {
  let r = e.where?.room_id, d = e.where?.scope;
  if (i) return e;
  let l = structuredClone(e);
  if (n.object_kind === "actuator" && r) {
    let _ = n.definition.channels?.[0]?.channel_kind;
    _ && (l.actuator_id = I(`${r}_${_}`, t));
  } else if (n.object_kind === "sensor") {
    let _ = s !== null, h = s || (o === void 0 ? n.definition.fact_type?.split(".")[2] : o);
    if (!h) return l;
    if (r || _ && d === "casa") {
      let u = I(r ? `${r}_${h}` : `outdoor_${h}`, t);
      l.sensor_id = u, a || (l.fact_type = _ ? `${r ? "room_signal" : "external"}.${h}.${u}` : `occupancy.evidence.${h}.${u}`), !_ && n.definition.correlation_group?.startsWith("sensor:") && (l.correlation_group = `sensor:${u}`);
    }
  }
  return l;
}
function Ft(n, e, t = /* @__PURE__ */ new Set()) {
  let i = new Set(t);
  return n.map((a) => {
    let o = $e(a);
    if (o.where = structuredClone(e.where), o.hold_duration = structuredClone(e.hold_duration), o.channels = structuredClone(e.channels), o.where?.room_id !== a.definition.where?.room_id) {
      let s = o.channels?.[0]?.channel_kind || a.definition.channels?.[0]?.channel_kind;
      s && o.where?.room_id && (o.actuator_id = I(`${o.where.room_id}_${s}`, i));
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
function Qe(n, e = /* @__PURE__ */ new Set(), t = []) {
  let i = new Set(e);
  return n.flatMap((a) => a.rows.map((o) => {
    let s = V(
      o.suggestion,
      { ...structuredClone(o.payload), where: structuredClone(a.where) },
      i,
      !1,
      !1,
      a.kind === "evidence" ? o.kind || o.suggestion.definition.fact_type?.split(".")[2] : void 0,
      t.find((r) => r.template_id === o.suggestion.template_id)?.slot ?? null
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
var Ze = Object.freeze({
  house: ["room", "zone", "opening"],
  devices: ["sensor", "actuator", "fusion_rule", "actuator_defaults"],
  people: ["person"],
  automations: ["reaction", "guard_profile", "sensor", "fusion_rule"],
  notifications: ["recipient"]
});
function je(n) {
  let e = n.canonical_descriptor_configuration || {}, t = [
    ...Object.entries(n).filter(([a]) => a !== "canonical_descriptor_configuration").map(([a, o]) => [a, o, `/${a}`]),
    ...Object.entries(e).map(([a, o]) => [a, o, `/canonical_descriptor_configuration/${a}`])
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
var Ot = Object.freeze({
  room: "room_id",
  zone: "zone_id",
  sensor: "sensor_id",
  actuator: "actuator_id",
  fusion_rule: "fusion_id",
  person: "ha_person_id",
  recipient: "recipient_id"
}), Pi = Object.freeze([
  "physical_evidence_admission",
  "physical_evidence_vacancy",
  "correlation_group"
]), Ye = Object.freeze([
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
function Xe(n) {
  return n === "recipient" ? "layer6" : n === "reaction" || n === "guard_profile" ? "layer5" : "layer2";
}
var Je = "numeric.hysteresis_condition.v1", Gi = "physical_evidence.weighted_evidence", ra = Object.freeze({ sensor: ["numeric"], fusion_rule: ["hysteresis"] });
function ke(n) {
  if (n.default !== null && n.default !== void 0) {
    let e = structuredClone(n.default);
    if (n.widget === "list" && n.length !== null && n.length !== void 0) {
      for (; e.length < n.length; ) e.push(le(n.item_fields || []));
      e.length = n.length;
    }
    return e;
  }
  if (n.widget === "object") return Object.fromEntries((n.item_fields || []).filter((e) => e.field_path).map((e) => [e.field_path.slice(1), ke(e)]));
  if (n.widget === "list") {
    let e = Array.isArray(n.default) ? structuredClone(n.default) : [];
    if (n.length !== null && n.length !== void 0) {
      for (; e.length < n.length; ) e.push(le(n.item_fields || []));
      e.length = n.length;
    }
    return e;
  }
  return n.widget === "map" ? {} : n.widget === "text" ? n.required_decision ? "" : null : n.default ?? null;
}
function de(n) {
  return Object.fromEntries(n.fields.map((e) => [e.field_path.slice(1), ke(e)]));
}
function le(n) {
  let e = n.find((t) => t.field_path === "");
  return e ? ke(e) : Object.fromEntries(n.map((t) => [t.field_path.slice(1), ke(t)]));
}
function Ce(n, e) {
  return (n.variants || []).find((t) => Object.keys(t.match || {}).length ? Object.entries(t.match).every(([i, a]) => (i.startsWith("/") ? i.slice(1).split("/").reduce((s, r) => s?.[r.replaceAll("~1", "/").replaceAll("~0", "~")], e) : e?.[i]) === a) : t.variant === "null" ? e === null : e == null ? !1 : t.widget === "object" || t.widget === "duration" ? typeof e == "object" && !Array.isArray(e) : t.widget === "list" ? Array.isArray(e) : t.widget === "text" ? typeof e == "string" : t.widget === "number" ? typeof e == "number" : t.widget === "boolean" ? typeof e == "boolean" : !1) || null;
}
function P(n) {
  return Array.isArray(n) ? `[${n.map(P).join(",")}]` : n !== null && typeof n == "object" ? `{${Object.keys(n).sort().map((e) => `${JSON.stringify(e)}:${P(n[e])}`).join(",")}}` : JSON.stringify(n);
}
function Lt(n, e, t = {}, i = []) {
  let a = /* @__PURE__ */ new Set();
  if (n.reference === "state_producer")
    for (let _ of i.filter((h) => ["remove", "replace"].includes(h.operation) && ["sensor", "fusion_rule"].includes(h.object_kind))) {
      let u = (t[_.object_kind] || []).find((f) => f.object_id === _.object_id)?.definition;
      if (!u) continue;
      let p = _.object_kind === "sensor" ? u.fact_type : u.produces;
      a.add(P(n.choice_values ? { fact_type: p, where: u.where } : p));
    }
  let o = (n.choices || []).map((_, h) => ({
    choice: _,
    fields: n.choice_values?.[h]
  })).filter(({ choice: _, fields: h }) => !a.has(
    P(n.choice_values ? { fact_type: h?.["/fact_type"], where: h?.["/where"] } : _)
  )), s = o.map((_) => _.choice), r = o.map((_) => _.fields), d = (_, h = null) => {
    s.includes(_) || (s.push(_), n.choice_values && r.push(h));
  };
  if (n.reference === "state_producer")
    for (let _ of i.filter((h) => ["add", "replace"].includes(h.operation) && ["sensor", "fusion_rule"].includes(h.object_kind))) {
      let h = _.payload || {};
      if (n.requirement && !ot(_.object_kind, h, n.requirement)) continue;
      let u = _.object_kind === "sensor" ? h.fact_type : h.produces;
      if (u) {
        if (!n.choice_values) d(u);
        else if (h.where) {
          let p = { fact_type: u, where: h.where, previous_cycle: !1 };
          d(P(p), {
            "/fact_type": u,
            "/where": h.where,
            "/previous_cycle": !1
          });
        }
      }
    }
  else if (n.reference)
    for (let _ of i.filter((h) => h.operation === "add" && h.object_kind === n.reference))
      d(_.object_id);
  let l = n.choice_values ? e == null ? "" : P(e) : e;
  return l != null && l !== "" && d(l, n.choice_values ? {
    "/fact_type": e.fact_type,
    "/where": e.where,
    "/previous_cycle": e.previous_cycle
  } : null), { choices: s, values: n.choice_values ? r : null, selected: l ?? "" };
}
function S(n, e = {}, t = []) {
  let i = new Map((e[n] || []).map((a) => [
    a.object_id,
    { id: a.object_id, definition: a.definition }
  ]));
  for (let a of t.filter((o) => o.object_kind === n))
    a.operation === "remove" ? i.delete(a.object_id) : (a.operation === "add" || a.operation === "replace") && i.set(a.object_id, { id: a.object_id, definition: a.payload });
  return [...i.values()];
}
function et(n = {}, e = []) {
  let t = { scope: "casa", room_id: null, zone_id: null, room_ids: null }, i = S("sensor", n, e).find((a) => a.definition?.fact_type === "security.alarm_mode" && a.definition?.where?.scope === "casa");
  return {
    occupancy: { fact_type: "occupancy", where: t },
    alarm_mode: i ? { fact_type: "security.alarm_mode", where: t } : null
  };
}
function Ut(n, e = {}, t = []) {
  return n?.scope === "room" ? [n.room_id] : n?.scope === "zone" ? S("zone", e, t).find((i) => i.id === n.zone_id)?.definition?.room_ids || [] : n?.scope === "casa" ? S("room", e, t).map((i) => i.id) : [];
}
function tt(n, e, t, i = {}, a = [], o = () => "") {
  let s = t?.member_channel_pairs?.[n.action_intent] || [], r = new Set(Ut(e, i, a)), d = S("actuator", i, a).flatMap((l) => {
    if (l.definition?.where?.scope !== "room" || e?.scope !== "casa" && !r.has(l.definition.where.room_id)) return [];
    let _ = l.definition.channels || [];
    return _.filter((h) => s.some((u) => u.channel_kind === h.channel_kind && u.actuation_adapter_id === h.actuation_adapter_id)).map((h) => ({
      actuator_id: l.id,
      controlled_channel: h.controlled_channel,
      label: `${l.definition.display_name || o(l.definition.entity_id) || l.id}${_.length > 1 ? ` \xB7 ${h.controlled_channel}` : ""}`
    }));
  });
  if (n.actuator_id && !d.some((l) => l.actuator_id === n.actuator_id && l.controlled_channel === n.controlled_channel)) {
    let l = S("actuator", i, a).find((_) => _.id === n.actuator_id)?.definition;
    d.push({
      actuator_id: n.actuator_id,
      controlled_channel: n.controlled_channel,
      label: `${l?.display_name || o(l?.entity_id) || n.actuator_id}${(l?.channels?.length || 0) > 1 ? ` \xB7 ${n.controlled_channel}` : ""}`
    });
  }
  return d;
}
function it(n, e, t, i, a, o = {}, s = []) {
  let r = t?.member_channel_pairs?.[n.action_intent] || [], d = new Set(r.map((h) => h.actuation_adapter_id)), l = new Set(Ut(e, o, s)), _ = (h) => h?.startsWith("layer2.channel.") && d.has(h.slice(15));
  return {
    suggestions: i.filter((h) => h.key?.source === "actuator_entity" && l.has(h.room_id) && _(h.template_id) && !we(h, s)),
    templates: Tt(n, t, a).filter((h) => h.question)
  };
}
function Tt(n, e, t) {
  let i = new Set((e?.member_channel_pairs?.[n.action_intent] || []).map((a) => a.actuation_adapter_id));
  return (t || []).filter((a) => a.template_id?.startsWith("layer2.channel.") && i.has(a.template_id.slice(15)));
}
function Bt(n, e, t, i, a) {
  return Tt(n, e, t).find(({ picker: o = {} }) => (!o.domains?.length || o.domains.includes(i.split(".")[0])) && (!o.device_classes?.length || o.device_classes.includes(a)));
}
function re(n, e) {
  let t = (n.channels || []).find((i) => e.some((a) => a.channel_kind === i.channel_kind && a.actuation_adapter_id === i.actuation_adapter_id));
  return t ? {
    actuator_id: n.actuator_id,
    controlled_channel: t.controlled_channel
  } : null;
}
function Kt(n, e, t) {
  let i = n.canonical_descriptor_configuration.bundle, a = (h) => e?.member_channel_pairs?.[h] || [], o = i.findIndex((h) => !h.actuator_id && re(t, a(h.action_intent))), s = o < 0 && (e?.legal_action_intents || []).find((h) => re(t, a(h)));
  if (o < 0 && !s) return n;
  let r = o < 0 ? {
    action_intent: s,
    actuator_id: "",
    controlled_channel: "",
    parameters: {}
  } : i[o], d = re(t, a(r.action_intent)), l = [...i], _ = { ...r, ...d };
  return o < 0 ? l.push(_) : l[o] = _, { ...n, canonical_descriptor_configuration: {
    ...n.canonical_descriptor_configuration,
    bundle: l
  } };
}
function at(n, e, t) {
  return !n || n.met ? { suggestions: [], templates: [] } : {
    suggestions: (n.suggestion_keys || []).map((i) => e.find((a) => a.key?.source === i.source && a.key?.source_id === i.source_id)).filter(Boolean),
    templates: (t || []).filter((i) => (n.template_ids || []).includes(i.template_id))
  };
}
function ot(n, e, t) {
  let i = e.where;
  if (!i || !t.location_kinds?.includes(i.scope)) return !1;
  let a = n === "sensor" ? e.fact_type : e.produces;
  if (!a || t.fact_type && a !== t.fact_type) return !1;
  if (t.fusion) {
    let o = e.strategy;
    return n === "fusion_rule" && o?.kind === "formula_strategy" && o.formula_id === t.fusion.strategy_id && Object.entries(t.fusion.parameters || {}).every(([s, r]) => P(o.configuration?.[s]) === P(r));
  }
  return P(e.value_contract) === P(t.value_contract);
}
function Ae(n, e, t, i) {
  return n?.scope === "casa" ? t("scope.casa") : n?.scope === "room" ? e("room", n.room_id) : n?.scope === "zone" ? e("zone", n.zone_id) : n?.scope === "rooms" ? new Intl.ListFormat(i).format(
    (n.room_ids || []).map((a) => e("room", a))
  ) : "";
}
function L(n, e, t, i, a, o, s, r = () => "") {
  if (n.reference === "state_producer") {
    if (!n.choice_values) return e;
    let l = JSON.parse(e), _ = Ae(
      l.where,
      (h, u) => Ni(h, u, i, a),
      o,
      s
    );
    return [l.fact_type, _, l.previous_cycle ? o("choice.previous_cycle.true") : ""].filter(Boolean).join(" \xB7 ");
  }
  let d = [...i[n.reference] || [], ...a.filter((l) => l.operation === "add" && l.object_kind === n.reference).map((l) => ({ object_id: l.object_id, definition: l.payload }))].find((l) => l.object_id === e);
  return d ? d.definition?.display_name || r(n.reference, d.definition) || e : o(`choice.${t}.${e}`);
}
function Ni(n, e, t, i) {
  return L({ reference: n }, e, "", t, i, () => e, "en");
}
function Di(n) {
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
function Mt(n) {
  if (n.bindings.some((t) => t.capability.capability_id === "ambient_dark")) return n;
  let e = structuredClone(n);
  return e.bindings.unshift(Di(e.subject)), e;
}
function Wt(n) {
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
function Se(n, e, t = null) {
  let i = { scope: "room", room_id: "", zone_id: null, room_ids: null }, a = {
    kind: "mapping_interpretation",
    mapping: { on: !0, off: !1 },
    default: { kind: "no_default" }
  };
  if (n === "sensor" && t === "numeric") {
    let o = Se(n);
    return o.interpretation = { kind: "numeric_interpretation" }, o.unit = "lx", o.unit_contract = {
      source_unit: "lx",
      canonical_unit: "lx",
      source_unit_authority: "ha_state_metadata",
      conversion_ref: null
    }, o.physical_evidence_admission = null, o.physical_evidence_vacancy = null, o.recovery_observation = "none", o;
  }
  if (n === "fusion_rule" && t === "hysteresis") {
    let o = Se(n);
    return o.inputs.push({ fact_type: o.produces, where: structuredClone(o.where), previous_cycle: !0 }), o.produces = "occupancy.physical", o.inputs[1].fact_type = o.produces, o.strategy = {
      kind: "formula_strategy",
      formula_id: Je,
      configuration: { source_unit: "lx", direction: "below", entry_threshold: 20, exit_threshold: 40 }
    }, o;
  }
  switch (n) {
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
        strategy: { kind: "formula_strategy", formula_id: Gi, configuration: {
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
var zi = Object.freeze([
  "reaction_id",
  "guard_profile_id",
  "reaction_descriptor_id",
  "reaction_descriptor_version"
]);
function Q(n, e = null, t = null) {
  if (Array.isArray(t) && !t.some((a) => n === a || n.startsWith(`${a}/`))) return !0;
  let i = n.slice(n.lastIndexOf("/") + 1);
  return e && n === `/${i}` && zi.includes(i) ? !0 : n === "/display_name" && e === "reaction";
}
function Ht(n, e) {
  let t = e?.stability;
  if (n !== "fusion_rule" || t?.kind !== "stability") return e;
  let i = structuredClone(e);
  for (let a of ["to_true", "to_false", "unavailable_grace"])
    typeof t[a] == "number" && (i.stability[a] = { seconds: t[a] });
  return i;
}
function q(n, e, t) {
  return {
    owner_layer: Xe(n),
    object_kind: n,
    object_id: e,
    operation: "add",
    expected_fingerprint: null,
    payload: Ht(n, t)
  };
}
function x(n) {
  return Array.isArray(n) ? n.map(x) : n === null || typeof n != "object" ? n : Object.hasOwn(n, "$fields") ? x(n.$fields) : Object.hasOwn(n, "$map") ? Object.fromEntries(
    n.$map.map(([e, t]) => [e, x(t)])
  ) : Object.hasOwn(n, "$set") ? n.$set.map(x) : n.$type === "PreparedPayload" ? x(n.value) : Object.fromEntries(Object.entries(n).map(([e, t]) => [e, x(t)]));
}
function Vt(n, e) {
  if (Xe(n) === "layer2" || n === "reaction" || n === "guard_profile" || n === "recipient") return x(e);
  let t = e?.$fields || e, i = x(t);
  return n === "room" || n === "person" ? i : n === "sensor" && i.sensor_input.unit_contract ? {
    sensor_id: i.sensor_input.read.sensor_id,
    entity_id: i.sensor_input.read.binding.entity_id,
    where: { scope: i.where.scope, room_id: i.where.room_id },
    fact_type: i.fact_type,
    unit: i.sensor_input.unit_contract.canonical_unit
  } : n === "fusion_rule" && i.strategy.formula_id === Je ? {
    fusion_id: i.fusion_id,
    formula_id: Je,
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
    inputs: i.inputs.map((a) => ({
      fact_type: a.fact_type,
      where: { scope: a.where.scope, room_id: a.where.room_id }
    })),
    configuration: i.strategy.configuration,
    where: { scope: i.where.scope, room_id: i.where.room_id },
    stability: Object.fromEntries(["to_true", "to_false", "unavailable_grace"].map((a) => [a, i.stability[a]?.seconds ?? null]))
  } : null;
}
function G(n, e, t = null) {
  return {
    owner_layer: Xe(n.object_kind),
    object_kind: n.object_kind,
    object_id: n.object_id,
    operation: e,
    expected_fingerprint: n.fingerprint,
    payload: e === "remove" ? null : Ht(n.object_kind, t)
  };
}
function _e(n, e) {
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
function U(n, e, t = "") {
  return Ot[n] ? e[Ot[n]] : n === "reaction" ? e.reaction_id : n === "guard_profile" ? e.guard_profile_id : t;
}
function w(n, e, t) {
  let i = structuredClone(n);
  if (e === "/hold_duration" && i.hold_duration === null)
    return i.hold_duration = t === "" ? null : { seconds: Number(t) }, i;
  if (e === "/interpretation/default") {
    let d = i.interpretation.default;
    return i.interpretation.default = t === "no_default" ? { kind: "no_default" } : t === "boolean_default" ? !1 : t === "string_default" ? "" : typeof d == "boolean" ? t === !0 || t === "true" : t, i;
  }
  if (e === "/stability/kind" && i.stability === null)
    return i.stability = t === "window" ? { kind: "window", seconds: 1 } : { kind: "stability", to_true: null, to_false: null, unavailable_grace: null }, i;
  let a = e.slice(1).split("/").map((d) => d.replaceAll("~1", "/").replaceAll("~0", "~")), o = i;
  for (let d of a.slice(0, -1)) o = o[d];
  let s = a.at(-1), r = o[s];
  if (s === "kind") {
    let d = {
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
    }, l = e.slice(0, e.lastIndexOf("/"));
    if (d[l]?.[t]) {
      let _ = l === "/interpretation/default" ? i.interpretation : i;
      return l === "/interpretation/default" ? _.default = structuredClone(d[l][t]) : l === "/stability" && i.stability === null ? i.stability = structuredClone(d[l][t]) : _[s === "kind" ? l.split("/").at(-1) : s] = structuredClone(d[l][t]), i;
    }
  }
  if (o[s] = t === "" && Pi.includes(s) ? null : typeof r == "boolean" ? t === "true" : typeof r == "number" ? t === "" ? null : Number(t) : r === null ? t === "" ? null : Ye.includes(s) || e.startsWith("/strategy/configuration/weights/") ? Number(t) : t : t, s === "scope" && Object.hasOwn(o, "room_id") && (t === "casa" ? o.room_id = null : t === "room" && o.room_id === null && (o.room_id = "")), a[0] === "subject" && i.canonical_descriptor_configuration?.trigger && (i.canonical_descriptor_configuration.trigger.where = structuredClone(i.subject)), e === "/canonical_descriptor_configuration/timing_path_id") {
    let d = i.canonical_descriptor_configuration;
    t ? (d.minimum_delay_seconds ??= null, d.seed_delay_seconds ??= null, d.trigger.from_value = "present", d.trigger.to_value = "absent") : (d.timing_path_id = null, delete d.minimum_delay_seconds, delete d.seed_delay_seconds, d.maximum_delay_seconds = null);
  }
  return i;
}
function k(n, e) {
  let t = (i) => [i.owner_layer, i.object_kind, i.object_id].join("\0");
  return [...n.filter((i) => t(i) !== t(e)), e].sort((i, a) => t(i) < t(a) ? -1 : t(i) > t(a) ? 1 : 0);
}
function j(n, e) {
  return { base_composed_generation_id: n, edits: e };
}
function st(n) {
  let e = n[0]?.composed_generation_id;
  if (e === void 0 || n.some((t) => t.composed_generation_id !== e))
    throw new Error("Inconsistent object query generation");
  return e;
}
function xe(n, e) {
  return n.object_kind !== e.kind || n.object_id !== e.id;
}
function nt(n, e, t) {
  return n.filter((i) => !xe(i, t) && i.field_path === e);
}
function ce(n, e = "", t = /* @__PURE__ */ new Set()) {
  for (let [i, a] of Object.entries(n)) {
    let o = `${e}/${i}`;
    t.add(o), !(i === "canonical_envelope" || a === null || typeof a != "object") && (Array.isArray(a) ? a.forEach((s, r) => {
      t.add(`${o}/${r}`), s !== null && typeof s == "object" && ce(s, `${o}/${r}`, t);
    }) : ce(a, o, t));
  }
  return t;
}
function Ee(n, e, t, i = null) {
  let a = ce(e), o = i && new Set(i.map((s) => s.field_path.split("/")[1]));
  return n.filter((s) => xe(s, t) || s.field_path === null || !a.has(s.field_path) || o && !o.has(s.field_path.split("/")[1]));
}

// frontend/src/change-set.js
function Qt(n) {
  return n.length > 0;
}
function rt(n) {
  return !!n?.impact && n.errors.length === 0;
}
function Jt(n) {
  return n.impact.entries.length ? n.impact_fingerprint : null;
}
function Zt(n, e = globalThis.crypto) {
  return n || (e.randomUUID ? e.randomUUID() : Array.from(e.getRandomValues(new Uint8Array(16)), (t) => t.toString(16).padStart(2, "0")).join(""));
}
function Yt(n, e) {
  let t = [];
  return { edits: n.map((a) => {
    let o = (e[a.object_kind] || []).find(
      (s) => s.object_id === a.object_id
    );
    return a.operation === "add" ? (o && t.push({ edit: a, current: o }), a) : ((!o || o.fingerprint !== a.expected_fingerprint) && t.push({ edit: a, current: o || null }), a);
  }), conflicts: t };
}
function Pe(n, e) {
  return n.filter((t) => !(t.owner_layer === e.owner_layer && t.object_kind === e.object_kind && t.object_id === e.object_id));
}
function C(n) {
  return `${n.owner_layer}\0${n.object_kind}\0${n.object_id}`;
}
function lt(n, e) {
  let t = new Set(e?.editKeys || []);
  return n.filter((i) => t.has(C(i)));
}
function Xt(n, e) {
  let t = new Set((e || []).map((i) => i.object_id));
  return [...new Set((n || []).filter((i) => i.layer === "layer5" && i.classification === "breaking" && t.has(i.consumer_id)).map((i) => i.consumer_id))];
}

// frontend/src/governance.js
function ct(n, e, t) {
  let i = new Set(n.person_ids.filter((o) => !e.includes(o))), a = n.current_grants.filter((o) => i.has(o.granted_by_person_id));
  return a.some((o) => !t[`${o.reaction_id}\0${o.granted_by}`]) ? null : a.map((o) => ({
    reaction_id: o.reaction_id,
    granted_by: o.granted_by,
    disposition: t[`${o.reaction_id}\0${o.granted_by}`]
  }));
}
function dt(n, e, t, i, a, o) {
  let s = { operation_id: o, correlation_id: o };
  return n === "stage_authority" ? {
    type: "heima/v3/consent_authority/stage",
    ...s,
    expected_authority_generation_id: t.authority_generation_id,
    person_ids: i,
    dispositions: a
  } : {
    type: `heima/v3/reactions/${n === "grant" || n === "revoke" ? "set_consent" : n === "disable" ? "disable" : "promote"}`,
    ...s,
    reaction_id: e.reaction_id,
    expected_configuration_generation_id: e.configuration_generation_id,
    expected_authority_transition_id: e.authority_transition_id,
    ...n === "grant" || n === "revoke" ? { household_consent: n === "grant" } : {}
  };
}
function ei(n) {
  return n.mode === "notification_only" && !!n.configuration_generation_id;
}
function ti(n) {
  return !!n.configuration_generation_id && (n.mode === "automatic" || n.mode === "authorized_awaiting_household_consent");
}
function ii(n) {
  return !!n.configuration_generation_id && n.authority_transition_id != null;
}
function ai(n) {
  return {
    automatic: "on",
    notification_only: "held",
    authorized_awaiting_household_consent: "held",
    configuration_invalid: "bad"
  }[n] || "off";
}

// frontend/src/setup.js
var _t = Object.freeze(["topology", "goals", "devices", "people"]);
function Ge(n) {
  return {
    topology: "house",
    goals: "automations",
    devices: "devices",
    people: "people"
  }[n];
}
function oi(n, e = !1, t = !1) {
  return (n.opening || []).length ? !(n.reaction || []).length && !e ? "goals" : !["sensor", "actuator", "fusion_rule"].some((i) => (n[i] || []).length) && !t ? "devices" : (n.person || []).length ? null : "people" : "topology";
}

// frontend/src/avatar.js
var si = "/heima_static/avatar/";
function ni(n) {
  return { still: `${si}${n.season}_${n.state}.webp`, animated: `${si}${n.state}.gif` };
}
function ri(n, e) {
  return e("avatar_alt", { state: e(`avatar_state.${n.state}`), season: e(`avatar_season.${n.season}`) });
}

// frontend/src/groups.js
function he(n) {
  let e = [], t = /* @__PURE__ */ new Map();
  for (let i of n) {
    if (i.group_key == null) {
      e.push({ key: null, label: null, members: [i] });
      continue;
    }
    let a = t.get(i.group_key);
    a || (a = { key: i.group_key, label: i.group_label, members: [] }, t.set(i.group_key, a), e.push(a)), a.members.push(i);
  }
  return e;
}
function ci(n, e) {
  return n.map((t) => ({
    ..._e(t, t.definition.display_name ?? ""),
    payload: { display_name: t.definition.display_name ?? null, group_label: e || null }
  }));
}
function di(n, e, t, i, a = []) {
  let o = new Set(t);
  return n.canonical_descriptor_configuration.bundle.map((s, r) => {
    let d = structuredClone(n);
    return d.reaction_id = I(`${e}_${s.actuator_id}`, o), d.display_name = a[r] ?? `${n.group_label} \xB7 ${i(s.actuator_id)}`, d.canonical_descriptor_configuration.bundle = [structuredClone(s)], q("reaction", d.reaction_id, d);
  });
}
function ht(n) {
  if (!n.length) return null;
  let e = x(n[0].definition);
  if (!n.every((a) => {
    let o = x(a.definition);
    return o.reaction_descriptor_id === e.reaction_descriptor_id && o.reaction_descriptor_version === e.reaction_descriptor_version;
  })) return null;
  let t = n.find((a) => a.editable_fields == null);
  if (!t) return null;
  let i = structuredClone(x(t.definition));
  return !Array.isArray(i.canonical_descriptor_configuration?.bundle) || !i.canonical_descriptor_configuration.bundle.length ? null : (i.reaction_id = "", i.display_name = null, i.canonical_descriptor_configuration.bundle = [
    { ...structuredClone(i.canonical_descriptor_configuration.bundle[0]), actuator_id: "" }
  ], i);
}
function Ne(n, e) {
  let t = structuredClone(n.permitted_direct_envelope);
  for (let i of n.optional_direct_axes || [])
    e[i.slot_id] != null && (t.axes.push({
      slot_id: i.slot_id,
      partition_id: i.partition_id,
      value_kind: i.value_kind
    }), t.supported_cells = t.supported_cells.map((a) => ({
      ...a,
      axis_values: [...a.axis_values, { kind: "boolean", value: e[i.slot_id] }]
    })));
  return t;
}
function ue(n, e, t, i) {
  return [n, ...(e.optional_direct_axes || []).flatMap((a) => {
    let o = a.buckets.find((s) => s.value === t[a.slot_id]);
    return o ? [i(o.label_key)] : [];
  })].join(" \xB7 ");
}
function _i(n, e, t) {
  let i = structuredClone(x(n.definition));
  return i.reaction_id = I(`${n.object_id}_variant`, new Set(t)), i.group_label = e, i.display_name = null, i;
}
var Ri = /* @__PURE__ */ new Set([
  "/reaction_id",
  "/reaction_descriptor_id",
  "/reaction_descriptor_version",
  "/display_name",
  "/group_label"
]);
function li(n, e) {
  return e.slice(1).split("/").map((t) => t.replaceAll("~1", "/").replaceAll("~0", "~")).reduce((t, i) => t?.[i], n);
}
function ut(n, e = []) {
  if (!n.length) return null;
  let t = n.map((s) => {
    let r = e.find((d) => d.object_kind === "reaction" && d.object_id === s.object_id && d.operation === "replace");
    return x(r?.payload ?? s.definition);
  }), { reaction_descriptor_id: i, reaction_descriptor_version: a } = t[0];
  return t.some((s) => s.reaction_descriptor_id !== i || s.reaction_descriptor_version !== a) ? null : [...new Set(t.flatMap((s) => [...ce(s)]))].filter((s) => !Ri.has(s) && !s.startsWith("/canonical_descriptor_configuration/bundle") && t.every((r) => {
    let d = li(r, s);
    return d !== void 0 && (d === null || typeof d != "object");
  })).map((s) => {
    let r = n.flatMap((_, h) => Q(s, "reaction", _.editable_fields) ? [] : [h]), l = (r.length ? r : n.map((_, h) => h)).map((_) => li(t[_], s));
    return {
      path: s,
      value: l[0],
      different: l.some((_) => P(_) !== P(l[0])),
      editableMemberIds: r.map((_) => n[_].object_id),
      readonlyMemberIds: n.filter((_, h) => !r.includes(h)).map((_) => _.object_id)
    };
  });
}
function hi(n, e, t, i) {
  let a = n.filter((s) => !Q(t, "reaction", s.editable_fields) && !e.some((r) => r.object_kind === "reaction" && r.object_id === s.object_id && r.operation === "remove")), o = (s) => {
    let r = e.find((l) => l.object_kind === "reaction" && l.object_id === s.object_id), d = structuredClone(r?.operation === "replace" ? r.payload : x(s.definition));
    return r?.operation === "rename" && (d.display_name = r.payload.display_name, d.group_label = r.payload.group_label), d;
  };
  return a.length ? a.map((s) => G(s, "replace", w(o(s), t, i))) : [];
}

// frontend/src/panel.js
var Ii = { en: ve, it: Dt }, pe = "HEIMA_BUNDLE_ID:9841c90a195f1642".slice(16), X = "heima:v3:panel:session", ui = {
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
}, pt = class extends O {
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
    _groupPageKey: { state: !0 },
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
    _changeGroups: { state: !0 },
    _goalPrompt: { state: !0 },
    _goalPlace: { state: !0 },
    _goalStep: { state: !0 },
    _goalChangeStep: { state: !0 },
    _goalCheckedPairs: { state: !0 },
    _goalCheckedSensors: { state: !0 },
    _goalAddSensorStep: { state: !0 },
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
    super(), this._session = null, this._info = null, this._infoError = !1, this._health = null, this._healthError = !1, this._healthLoading = !1, this._diagnosticsWindow = "24h", this._diagnosticsBusy = !1, this._diagnosticsError = !1, this._reachable = !1, this._address = H(window.location.href), this._loading = !1, this._items = {}, this._suggestions = [], this._showDismissed = !1, this._suggestionSelection = [], this._goalsByRoom = {}, this._goalsError = !1, this._goalsSerial = 0, this._draftNeeds = [], this._reactionItems = [], this._selected = null, this._renameName = "", this._renameGroup = "", this._groupLabels = {}, this._openGroupKey = null, this._groupPageKey = null, this._draft = null, this._openGoalDraft = null, this._goalPlace = null, this._goalPrompt = null, this._goalKeptEdits = [], this._producerFlow = null, this._deviceFlow = null, this._nestedStack = [], this._draftNeed = null, this._needSerial = 0, this._deviceEntities = [], this._producerEntities = [], this._errors = [], this._addedToConsumer = null, this._dataError = !1, this._descriptors = [], this._formSchemas = {}, this._haPersons = [], this._haUsers = [], this._personPickerItems = () => this._haPersons.map((e) => ({ id: e.id, primary: e.name })), this._validationUnavailable = !1, this._loadingData = !1, this._edits = [], this._baseGeneration = void 0, this._loadSerial = 0, this._validateSerial = 0, this._preview = null, this._changeError = null, this._conflicts = [], this._busyChange = !1, this._changeGroups = [], this._sessionRecordRestored = !1, this._lastSessionRecord = void 0, this._changeGroupSerial = 0, this._changeKeptEdits = [], this._changesReturnAddress = null, this._goalStep = 0, this._goalCheckedPairs = {}, this._goalCheckedSensors = {}, this._goalAddSensorStep = null, this._operationId = null, this._overview = null, this._todo = null, this._readError = !1, this._setupStep = void 0, this._setupActive = !1, this._goalsSkipped = !1, this._devicesContinued = !1, this._authoritySelection = null, this._dispositionChoices = {}, this._pendingAction = null, this._actionError = null, this._busyAction = !1, this._toast = null, this._onBeforeUnload = (e) => {
      Qt(this._edits) && (e.preventDefault(), e.returnValue = "");
    }, this._onPopState = () => this._handlePopState(), this._onOnline = () => this._loadSession();
  }
  connectedCallback() {
    super.connectedCallback(), window.addEventListener("popstate", this._onPopState), window.addEventListener("online", this._onOnline), window.addEventListener("beforeunload", this._onBeforeUnload), this._loadSession();
  }
  disconnectedCallback() {
    window.removeEventListener("popstate", this._onPopState), window.removeEventListener("online", this._onOnline), window.removeEventListener("beforeunload", this._onBeforeUnload), super.disconnectedCallback();
  }
  updated(e) {
    this._syncHaControls(), this._writeSessionRecord(), (e.has("_goalStep") || e.has("_draftNeeds")) && this._setGoalAddress(), e.has("hass") && (this.hass?.connection?.connected === !1 ? this._reachable = !1 : (!this._session || !this._reachable) && this._loadSession()), (e.has("_address") || e.has("_session")) && this._loadObjects(), (e.has("_address") || e.has("_session")) && this._loadInfo(), (e.has("_session") || e.has("hass")) && this._loadHealth(), e.has("_address") && this._address.type === "health" && this._loadHealth(!0), e.has("_session") && (this._loadPanelReads(), this._loadSetupProgress()), (e.has("_items") || e.has("_edits")) && this._loadGoals();
  }
  _syncHaControls() {
    let e = (t) => {
      let i = t.closest("label");
      return (t.getAttribute("aria-label") || [...i?.childNodes || []].filter((o) => o.nodeType === 3).map((o) => o.textContent.trim()).filter(Boolean).join(" ")).replace(` \xB7 ${this._t("required_field")}`, "");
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
        let e = await this.hass.callWS({ type: "heima/v3/session" }), t = !this._sessionRecordRestored;
        t && this._restoreSessionRecord(), this._session = e, t && this._draft?.goalLabel && !this._draft.otherAutomation && this._loadDraftNeed(!0), this._reachable = !0;
      } catch {
        this._reachable = !1;
      } finally {
        this._loading = !1;
      }
    }
  }
  _restoreSessionRecord() {
    this._sessionRecordRestored = !0;
    try {
      let e = window.sessionStorage?.getItem(X);
      if (!e) return;
      let t;
      try {
        t = JSON.parse(e);
      } catch {
        window.sessionStorage.removeItem(X);
        return;
      }
      if (!t || typeof t != "object" || !Array.isArray(t.edits) || !Array.isArray(t.changeGroups)) {
        window.sessionStorage.removeItem(X);
        return;
      }
      if (t.userId !== this.hass?.user?.id || t.panelBundleId !== pe) {
        window.sessionStorage.removeItem(X), (t.edits?.length || t.openGoalDraft) && (this._toast = this._t("session_reload_discarded"));
        return;
      }
      this._baseGeneration = t.baseGeneration, this._edits = t.edits || [], this._changeGroups = t.changeGroups || [], this._openGoalDraft = t.openGoalDraft || null, this._changeGroupSerial = Math.max(0, ...this._changeGroups.map((i) => Number(i.id?.match(/^changes-(\d+)$/)?.[1]) || 0)), this._lastSessionRecord = e, this._address.type === "goal" && this._openGoalDraft && !this._openGoalDraft.otherAutomation ? this._draft = this._openGoalDraft : this._restoreGoalPage(), this._edits.length && this._validateRestoredEdits();
    } catch {
    }
  }
  async _validateRestoredEdits() {
    try {
      let e = this._edits, t = j(this._baseGeneration, e), i = await Promise.all(e.map((a) => this.hass.callWS({
        type: "heima/v3/change_set/validate_edit",
        edit: a,
        change_set: t
      })));
      if (this._edits !== e) return;
      this._errors = i.flatMap((a) => a.errors || []), this._validationUnavailable = !1;
    } catch {
      this._validationUnavailable = !0;
    }
  }
  _writeSessionRecord() {
    if (!(!this._sessionRecordRestored || !this.hass?.user?.id))
      try {
        let e = this._edits.length || this._openGoalDraft ? JSON.stringify({
          userId: this.hass.user.id,
          panelBundleId: pe,
          baseGeneration: this._baseGeneration,
          edits: this._edits,
          changeGroups: this._changeGroups,
          openGoalDraft: this._openGoalDraft,
          goalStep: this._goalStep
        }) : null;
        if (e === this._lastSessionRecord) return;
        e === null ? window.sessionStorage?.removeItem(X) : window.sessionStorage?.setItem(X, e), this._lastSessionRecord = e;
      } catch {
      }
  }
  _t(e, t = {}) {
    let i = this.hass?.locale?.language?.split("-")[0] || "en";
    return ((Ii[i] || ve)[e] || ui[i]?.[e] || ve[e] || ui.en[e] || "").replace(/\{([a-z_]+)\}/g, (o, s) => String(t[s] ?? ""));
  }
  _showToast() {
    this._toast = this._t("toast_done"), clearTimeout(this._toastTimer), this._toastTimer = setTimeout(() => {
      this._toast = null;
    }, 2800);
  }
  _newChangeGroup(e, t = {}) {
    this._changeGroups ||= [], this._changeGroupSerial ||= 0;
    let i = { id: `changes-${++this._changeGroupSerial}`, type: e, editKeys: [], ...t };
    return this._changeGroups = [...this._changeGroups, i], i.id;
  }
  _recordChangeGroup(e, t, i = {}) {
    if (this._changeGroups ||= [], !e) return;
    let a = this._changeGroups.find((s) => s.id === e);
    if (!a) return;
    let o = [.../* @__PURE__ */ new Set([...a.editKeys || [], ...t.map(C)])];
    this._changeGroups = this._changeGroups.map((s) => s.id === e ? { ...s, ...i, editKeys: o } : s);
  }
  _draftGroupId(e = this._draft) {
    if (e?.changeGroupId) return e.changeGroupId;
    let t = e?.goalLabel ? e.changeGroupId : this._consumerChangeGroupId();
    if (t) return t;
    let i = e?.goalLabel ? "goal" : e?.suggestionBatch || e?.sensorBatch ? "batch" : e?.suggestion ? "suggestion" : "object", a = this._newChangeGroup(i, {
      draft: e ? structuredClone(e) : null,
      rowEdits: []
    });
    return e && (this._draft = { ...e, changeGroupId: a }), a;
  }
  _consumerChangeGroupId() {
    return (this._nestedStack?.[0]?.consumer || this._deviceFlow?.consumer || this._producerFlow?.consumer)?.changeGroupId;
  }
  _openChanges(e = null) {
    this._changesReturnAddress = e ? structuredClone(e) : this._address.section === "changes" ? null : structuredClone(this._address), this._navigate("changes");
  }
  async _reopenChangeGroup(e) {
    if (e.type === "goal") {
      let s = structuredClone(e.draft);
      if (!s) return;
      if (this._openGoalDraft && this._openGoalDraft.changeGroupId !== e.id) {
        this._goalPrompt = { kind: "reopen_group", group: e };
        return;
      }
      this._openGoalDraft = s, this._navigate("automations", "goal"), this._goalStep = e.addedToChanges ? this._goalStepTokens(s).length - 1 : this._firstIncompleteGoalStep(), this._setGoalAddress();
      return;
    }
    if (e.type === "reaction_group") {
      this._draft = null, this._navigate("automations"), this._groupPageKey = e.groupKey;
      return;
    }
    let t = lt(this._edits, e), i = t.find((s) => s.object_kind === e.objectKind && s.object_id === e.objectId) || t[0];
    if (!i) return;
    if (e.type === "adoptions" || e.type === "remove") {
      this._draft = null, this._navigate(
        e.section || this._sectionForKind(i.object_kind),
        i.object_kind,
        i.object_id
      ), this._selected = (this._items[i.object_kind] || []).find((s) => s.object_id === i.object_id) || null;
      return;
    }
    if (e.type === "batch" && e.rowEdits?.length > 1) {
      this._reopenBatchRow(e, i);
      return;
    }
    if (!["remove", "replace", "add"].includes(i.operation)) return;
    let a = i.object_kind === "reaction" ? null : this._formSchemas[i.object_kind], o = {
      kind: i.object_kind,
      id: i.operation === "add" ? "" : i.object_id,
      payload: structuredClone(i.payload),
      current: i.operation === "add" ? null : (this._items[i.object_kind] || []).find((s) => s.object_id === i.object_id),
      schema: a,
      descriptor: this._descriptors.find((s) => s.reaction_descriptor_id === i.payload?.reaction_descriptor_id) || null,
      changeGroupId: e.id
    };
    this._navigate(
      e.section || this._sectionForKind(i.object_kind),
      i.operation === "add" ? void 0 : i.object_kind,
      i.operation === "add" ? void 0 : i.object_id
    ), this._draft = o, this._selected = o.current || null, this._revealDraft();
  }
  _sectionForKind(e) {
    return {
      room: "house",
      opening: "house",
      zone: "house",
      sensor: "devices",
      actuator: "devices",
      fusion_rule: "devices",
      person: "people",
      reaction: "automations",
      guard_profile: "automations"
    }[e] || "overview";
  }
  _reopenBatchRow(e, t) {
    let i = {
      kind: t.object_kind,
      id: "",
      payload: structuredClone(t.payload),
      schema: this._formSchemas[t.object_kind],
      changeGroupId: e.id,
      batchRow: !0
    };
    this._selected = null, this._navigate(e.section || this._sectionForKind(t.object_kind)), this._draft = i, this._revealDraft();
  }
  async _discardChangeGroup(e) {
    this._changeGroups ||= [], this._conflicts ||= [];
    let t = new Set(e.editKeys || []), i = new Set(this._changeGroups.filter((_) => _.id !== e.id).flatMap((_) => _.editKeys || [])), a = this._edits, o = a, s = /* @__PURE__ */ new Map(), r;
    try {
      do {
        r = !1;
        for (let _ of o.filter((h) => t.has(C(h)) && !i.has(C(h)))) {
          let h = Pe(o, _), u = [];
          for (let p of h) {
            let f = await this.hass.callWS({
              type: "heima/v3/change_set/validate_edit",
              edit: p,
              change_set: j(this._baseGeneration, o)
            }), m = await this.hass.callWS({
              type: "heima/v3/change_set/validate_edit",
              edit: p,
              change_set: j(this._baseGeneration, h)
            });
            !f.errors.length && m.errors.length && u.push(C(p));
          }
          if (u.length) {
            let p = s.get(C(_)) || /* @__PURE__ */ new Set();
            u.forEach((f) => p.add(f)), s.set(C(_), p);
          } else
            o = h, r = !0;
        }
      } while (r);
      this._validationUnavailable = !1;
    } catch {
      o = a.filter((_) => !t.has(C(_)) || i.has(C(_))), this._validationUnavailable = !0;
    }
    let d = o.filter((_) => t.has(C(_)));
    this._goalKeptEdits = d.map((_) => this._objectName(
      _.object_kind,
      _.payload,
      _.object_id
    )), this._changeKeptEdits = [.../* @__PURE__ */ new Set([
      ...this._changeKeptEdits || [],
      ...d.map((_) => this._effectiveEditName(_))
    ])], this._edits = o;
    let l = new Set(o.map(C));
    this._changeGroups = this._changeGroups.filter((_) => _.id !== e.id).map((_) => {
      let h = new Set(_.editKeys || []);
      for (let [u, p] of s)
        l.has(u) && [...p].some((f) => l.has(f) && h.has(f)) && h.add(u);
      return { ..._, editKeys: [...h] };
    }), this._conflicts = this._conflicts.filter((_) => !t.has(C(_.edit))), this._preview = null, this._operationId = null, this._conflicts.length || (this._changeError = null), e.type === "goal" && this._openGoalDraft?.changeGroupId === e.id && (this._openGoalDraft = null, this._draft = null, this._draftNeeds = [], this._goalStep = 0), this.requestUpdate(), this._address.section === "changes" && this._edits.length && await this._previewChanges();
  }
  async _discardAllChanges() {
    this._edits = [], this._changeGroups = [], this._openGoalDraft = null, this._draft = null, this._preview = null, this._conflicts = [], this._operationId = null, this._changeKeptEdits = [], this._goalKeptEdits = [], this._draftNeeds = [], this._goalStep = 0, this._goalPrompt = null, this._validationUnavailable = !1, this.requestUpdate();
  }
  _navigate(e, t, i, a = {}, o = {}) {
    this._saveOpenGoalDraft();
    let s = He(e, t, i, a);
    window.history.pushState({}, "", s), this._address = H(s), this._selected = null, this._groupPageKey = null, this._draft = null, this._nestedStack = [], this._syncNestedFlows(), this._errors = [], this._restoreGoalPage(), o.loadReads !== !1 && (e === "overview" || e === "todo" || e === "automations") && this._loadPanelReads(), o.loadReads !== !1 && e === "changes" && this._edits.length && this._previewChanges();
  }
  _handlePopState() {
    this._saveOpenGoalDraft(), this._nestedStack = [], this._syncNestedFlows(), this._selected = null, this._groupPageKey = null, this._address = H(window.location.href), this._restoreGoalPage(), this._address.section === "changes" && this._edits.length && this._previewChanges();
  }
  _saveOpenGoalDraft() {
    if (this._draft?.goalLabel) this._openGoalDraft = this._draft;
    else if (this._nestedStack?.length) {
      let e = this._nestedStack[0].consumer, t = this._changeGroups?.find((i) => i.id === e?.changeGroupId);
      e?.goalLabel && !t?.addedToChanges && (this._openGoalDraft = e);
    }
  }
  _pushNested(e) {
    this._nestedStack = [...this._nestedStack || [], e], this._syncNestedFlows();
  }
  _replaceNested(e) {
    this._nestedStack = [...this._nestedStack.slice(0, -1), e], this._syncNestedFlows();
  }
  _popNested() {
    this._nestedStack = (this._nestedStack || []).slice(0, -1), this._syncNestedFlows();
  }
  _syncNestedFlows() {
    let e = this._nestedStack.at(-1);
    this._deviceFlow = e?.type === "device" ? e : null, this._producerFlow = e?.type === "producer" ? e : null;
  }
  _restoreGoalPage() {
    if (this._address.type !== "goal") {
      this._draft = null;
      return;
    }
    if (this._draft = this._openGoalDraft, this._draft) {
      let e = this._address.step, t = this._goalStepTokens();
      this._goalStep = t.includes(e) ? t.indexOf(e) : this._firstIncompleteGoalStep();
    } else {
      let e = (this._items?.room || []).find((t) => t.object_id === this._address.room && t.active !== !1 && t.definition?.active !== !1);
      this._goalPlace = e ? {
        scope: "room",
        room_id: e.object_id,
        zone_id: null,
        room_ids: null
      } : null, this._goalStep = 0;
    }
  }
  _activeGoalRooms() {
    let e = new Set((this._items?.room || []).filter((i) => i.active !== !1 && i.definition?.active !== !1).map((i) => i.object_id)), t = new Set((this._edits || []).filter((i) => i.object_kind === "room" && i.operation === "add").map((i) => i.object_id));
    return S("room", this._items, this._edits).filter((i) => e.has(i.id) || t.has(i.id));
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
    let t = Ve(this.hass);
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
          let o = document.createElement("a");
          o.href = a, o.download = `heima-diagnostics-${e}-${t.generated_at.replaceAll(":", "-")}.json`, document.body.appendChild(o);
          try {
            o.click();
          } finally {
            o.remove();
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
        let e = ["room", "opening", "sensor", "actuator", "fusion_rule", "person", "reaction"], t = await Promise.all(e.map((i) => this.hass.callWS({ type: "heima/v3/objects/list", object_kind: i })));
        this._setupStep = oi(Object.fromEntries(e.map((i, a) => [i, t[a].objects])), this._goalsSkipped, this._devicesContinued), this._setupActive && this._setupStep && this._navigate(Ge(this._setupStep)), this._setupStep || (this._setupActive = !1);
      } catch {
        this._setupStep = void 0;
      }
  }
  _startSetup() {
    this._setupStep && (this._setupActive = !0, this._navigate(Ge(this._setupStep)));
  }
  _skipGoals() {
    return this._goalsSkipped = !0, this._loadSetupProgress();
  }
  _continueDevices() {
    return this._devicesContinued = !0, this._loadSetupProgress();
  }
  async _loadGoals() {
    if (!this.hass || !this._session?.roles?.includes("administrator") || !["automations", "devices"].includes(this._address.section) || this._baseGeneration === void 0) return;
    let e = ++this._goalsSerial, t = new Set(this._edits.filter((a) => a.object_kind === "reaction" && a.operation === "add" && a.payload?.subject?.scope === "room").map((a) => a.payload.subject.room_id)), i = this._activeGoalRooms().filter((a) => this._address.section === "automations" || t.has(a.id));
    try {
      let a = await Promise.all(i.map((o) => this.hass.callWS({
        type: "heima/v3/goals/list",
        room_id: o.id,
        change_set: j(this._baseGeneration, this._edits)
      })));
      e === this._goalsSerial && (this._goalsByRoom = Object.fromEntries(i.map((o, s) => [o.id, a[s]])), this._goalsError = !1);
    } catch {
      e === this._goalsSerial && (this._goalsError = !0);
    }
  }
  _chooseGoal(e, t) {
    this._goalPlace = { scope: "room", room_id: e, zone_id: null, room_ids: null };
    let i = this._descriptors.find((l) => l.reaction_descriptor_id === t.reaction_descriptor_id && l.version === t.version);
    if (!i) return;
    let a = structuredClone(t.configuration), o = a.canonical_descriptor_configuration.guard_profile_id, r = S("guard_profile", this._items, this._edits).some((l) => l.id === o);
    r || (this._edits = k(this._edits, q("guard_profile", o, {
      guard_profile_id: o,
      subject: { scope: "room", room_id: e, zone_id: null, room_ids: null },
      bindings: t.required_guard_bindings
    }))), this._startDraft("reaction", i, null, !1, a), this._goalStep = 1, this._goalCheckedPairs = {}, this._goalCheckedSensors = {}, this._goalAddSensorStep = null, this._draft = {
      ...this._draft,
      goalLabel: this._t(t.label_key),
      goalKey: `${e}\0${t.reaction_descriptor_id}\0${t.version}\0${t.preset_id ?? ""}`,
      goal: t,
      stagedEditKeys: r ? [] : [`guard_profile\0${o}`]
    }, this._setDraftPayload("/subject", this._draft.payload), this._draft = { ...this._draft, touchedPaths: [] };
    let d = this._draft.changeGroupId;
    this._changeGroups ||= [], this._changeGroups = this._changeGroups.map((l) => l.id === d ? { ...l, type: "goal", section: "automations" } : l), this._recordChangeGroup(d, this._edits.filter((l) => this._draft.stagedEditKeys.includes(this._goalEditKey(l))), { draft: structuredClone(this._draft) }), this._openGoalDraft = this._draft, this._setGoalAddress();
  }
  _goalStepTokens(e = this._draft?.goalLabel ? this._draft : this._openGoalDraft) {
    if (!e?.goalLabel) return ["goal"];
    let t = e.otherAutomation ? [] : this._goalStepNeeds(e);
    return [
      "goal",
      ...e.otherAutomation ? ["settings"] : t.map((i) => i.kind === "channel" ? this._goalNeedMember(i, e).action_intent : i.fact_ref?.fact_type || "fact_type"),
      "conditions",
      "review"
    ];
  }
  _firstIncompleteGoalStep() {
    let e = this._draft?.goalLabel ? this._draft : this._openGoalDraft;
    if (!e) return 0;
    if (e.otherAutomation) return e.guardCapabilities ? 2 : 1;
    let t = this._goalStepNeeds(e).findIndex((i) => !this._goalStepDone(i, e));
    return t >= 0 ? t + 1 : this._goalStepNeeds(e).length + 1;
  }
  _setGoalAddress() {
    if (!this._draft?.goalLabel) return;
    let e = this._goalStepTokens()[this._goalStep] || "goal", t = He("automations", "goal", void 0, {
      room: this._draft.payload.subject?.room_id,
      step: e
    }), i = new URL(window.location.href, "http://heima.local");
    `${i.pathname}${i.search}` !== t && (window.history?.replaceState?.({}, "", t), this._address = H(t));
  }
  _goalPlaceKey(e) {
    return e?.scope === "room" ? `room:${e.room_id}` : e?.scope === "zone" ? `zone:${e.zone_id}` : e?.scope || "";
  }
  _goalPlaceName(e) {
    return e?.scope === "room" ? this._roomName(e.room_id) : e?.scope === "zone" ? this._objectName(
      "zone",
      S("zone", this._items, this._edits).find((t) => t.id === e.zone_id)?.definition,
      e.zone_id
    ) : this._t("goal_whole_house");
  }
  _selectGoalPlace(e) {
    if (this._openGoalDraft && this._goalPlaceKey(e) !== this._goalPlaceKey(this._openGoalDraft.payload.subject)) {
      this._goalPrompt = { kind: "switch", place: e };
      return;
    }
    this._goalPlace = e;
  }
  _selectGoalChoice(e) {
    let t = e.goal ? `${e.roomId}\0${e.goal.reaction_descriptor_id}\0${e.goal.version}\0${e.goal.preset_id ?? ""}` : `other\0${e.descriptor.reaction_descriptor_id}\0${e.descriptor.version}\0${this._goalPlaceKey(e.place)}`;
    if (this._openGoalDraft) {
      if (this._openGoalDraft.goalKey === t) return;
      this._goalPrompt = { kind: "switch", choice: { ...e, key: t } };
      return;
    }
    this._startGoalChoice({ ...e, key: t });
  }
  _startGoalChoice(e) {
    if (e.goal) this._chooseGoal(e.roomId, e.goal);
    else {
      this._startDraft("reaction", e.descriptor, null, !1);
      let t = e.place.scope === "room" ? e.place.room_id : e.place.scope === "zone" ? e.place.zone_id : "casa", i = I(
        `${t}_${e.descriptor.reaction_descriptor_id.replaceAll(".", "_")}`,
        new Set(S("reaction", this._items, this._edits).map((s) => s.id))
      ), a = {
        ...this._draft.payload,
        reaction_id: i,
        subject: structuredClone(e.place)
      };
      this._draft = {
        ...this._draft,
        payload: a,
        goalLabel: this._t(e.descriptor.label_key) || this._t("kind.reaction"),
        goalKey: e.key,
        otherAutomation: !0,
        stagedEditKeys: [],
        touchedPaths: ["/subject"]
      };
      let o = this._draft.changeGroupId;
      this._changeGroups ||= [], this._changeGroups = this._changeGroups.map((s) => s.id === o ? { ...s, type: "goal", section: "automations" } : s), this._goalStep = 1, this._openGoalDraft = this._draft, this._setGoalAddress(), this._validateDraft();
    }
  }
  _newGoal() {
    if (this._openGoalDraft) {
      this._goalPrompt = { kind: "reopen" };
      return;
    }
    this._navigate("automations", "goal");
  }
  _reopenGoal() {
    this._goalPrompt = null, this._goalStep = this._firstIncompleteGoalStep(), this._navigate("automations", "goal"), this._setGoalAddress();
  }
  _goalEditKey(e) {
    return `${e.object_kind}\0${e.object_id}`;
  }
  _rememberGoalEdit(e) {
    let t = this._draft?.goalLabel ? this._draft : this._nestedStack?.[0]?.consumer?.goalLabel ? this._nestedStack[0].consumer : this._producerFlow?.consumer?.goalLabel ? this._producerFlow.consumer : null;
    if (!t) return;
    let i = [.../* @__PURE__ */ new Set([...t.stagedEditKeys || [], this._goalEditKey(e)])], a = { ...t, stagedEditKeys: i };
    this._recordChangeGroup(a.changeGroupId, [e], { draft: structuredClone(a) }), t === this._draft && (this._draft = a), this._nestedStack?.length && (this._nestedStack = this._nestedStack.map((o) => o.consumer === t ? { ...o, consumer: a } : o), this._syncNestedFlows()), this._openGoalDraft = a;
  }
  async _discardOpenGoal() {
    let e = this._openGoalDraft;
    if (!e) return;
    this._changeGroups ||= [];
    let t = this._changeGroups.find((i) => i.id === e.changeGroupId);
    if (!t) {
      let i = new Set(e.stagedEditKeys || []);
      t = { id: "open-goal", type: "goal", editKeys: this._edits.filter((a) => i.has(this._goalEditKey(a))).map(C) };
    }
    await this._discardChangeGroup(t), this._openGoalDraft = null, this._draft = null, this._draftNeeds = [], this._goalStep = 0;
  }
  async _confirmGoalPrompt() {
    let e = this._goalPrompt;
    if (e) {
      try {
        await this._discardOpenGoal();
      } catch {
        this._validationUnavailable = !0;
        return;
      }
      this._goalPrompt = null, e.kind === "reopen_group" ? await this._reopenChangeGroup(e.group) : e.choice ? (this._goalPlace = e.choice.place || {
        scope: "room",
        room_id: e.choice.roomId,
        zone_id: null,
        room_ids: null
      }, this._selectGoalChoice(e.choice)) : (this._navigate("automations", "goal"), this._goalPlace = e.place || null);
    }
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
    let i = this._overview?.consent_authority, a = this._authoritySelection || [], o = e === "stage_authority" ? ct(i, a, this._dispositionChoices) : null;
    if (e === "stage_authority" && o === null) return;
    let s = crypto.randomUUID();
    this._pendingAction = { action: e, item: t, command: dt(
      e,
      t,
      i,
      a,
      o,
      s
    ) }, this._actionError = null;
  }
  _prepareGroupAction(e, t) {
    let i = t.filter((a) => this._canOfferAction(e, a)).map((a) => ({
      member: a,
      command: dt(e, a, null, null, null, crypto.randomUUID())
    }));
    this._pendingAction = { action: e, members: t, commands: i, results: null }, this._actionError = null;
  }
  _canOfferAction(e, t) {
    let i = this._session?.roles || [], a = i.includes("administrator");
    if (e === "promote") return a && ei(t);
    if (e === "disable") return a && ti(t);
    let o = i.includes("resident") && this._session?.consent_authority, s = this._overview?.consent_authority?.current_grants || [];
    return e === "revoke" && o && ii(t) && (!a || s.some((r) => r.reaction_id === t.reaction_id));
  }
  async _confirmAction() {
    if (!(!this._pendingAction || this._pendingAction.results || this._busyAction)) {
      if (this._busyAction = !0, this._actionError = null, this._pendingAction.members) {
        let e = this._pendingAction, t = [];
        for (let { member: i, command: a } of e.commands)
          try {
            let o = await this.hass.callWS(a);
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
  _isFirstStartPeopleStep() {
    return this._address.section === "people" && this._setupActive && this._setupStep === "people";
  }
  async _loadObjects() {
    this._suggestionSelection = [], this._suggestions = [];
    let e = this._session?.roles || [], t = Ze[this._address.section];
    if (!this.hass || !e.includes("administrator") || !t) {
      ++this._loadSerial, this._selected = null, this._suggestions = [];
      return;
    }
    let i = ++this._loadSerial;
    this._dataError = !1, this._loadingData = !0;
    try {
      let a = this._isFirstStartPeopleStep() ? [...t, "recipient"] : t, o = [.../* @__PURE__ */ new Set([
        ...a,
        "room",
        "zone",
        "opening",
        "sensor",
        "fusion_rule",
        "actuator",
        "derivation_exclusion",
        "reconciliation_hold",
        ...this._address.section === "devices" ? ["reaction"] : []
      ])], s = await Promise.all(o.map((f) => this.hass.callWS({ type: "heima/v3/objects/list", object_kind: f }))), r = await Promise.all(a.filter((f) => f !== "reaction").map((f) => this.hass.callWS({ type: "heima/v3/forms/schema", object_kind: f }))), d = await this.hass.callWS({
        type: "heima/v3/suggestions/list",
        show_dismissed: this._showDismissed,
        ...this._edits.length ? { change_set: {
          base_composed_generation_id: this._baseGeneration,
          edits: this._edits
        } } : {}
      }), l = this._address.section === "automations" ? (await this.hass.callWS({ type: "heima/v3/reactions/descriptors" })).descriptors : [], _ = await this.hass.callWS({ type: "config/area_registry/list" }).catch(() => []), h = ["people", "notifications"].includes(this._address.section) ? await this.hass.callWS({ type: "person/list" }) : null, u = this._address.section === "people" ? await this.hass.callWS({ type: "config/auth/list" }).catch(() => []) : [];
      if (i !== this._loadSerial) return;
      let p = st(s);
      if (d.composed_generation_id !== p) throw new Error("Stale suggestion query");
      if (this._edits.length || (this._baseGeneration = p), this._items = Object.fromEntries(o.map((f, m) => [f, s[m].objects])), this._formSchemas = Object.fromEntries(r.map((f) => [f.object_kind, f])), this._suggestions = d.suggestions, this._descriptors = l, this._haAreas = _, this._haPersons = h ? [...h.storage || [], ...h.config || []] : [], this._haUsers = Array.isArray(u) ? u : u.users || [], this._selected = null, this._address.id) {
        let f = await this.hass.callWS({
          type: "heima/v3/objects/get",
          object_kind: this._address.type,
          object_id: this._address.id
        });
        if (f.composed_generation_id !== p) throw new Error("Stale object query");
        i === this._loadSerial && (this._selected = f.object, this._renameName = f.object?.definition?.display_name ?? "", this._renameGroup = f.object?.definition?.group_label ?? "");
      }
    } catch {
      i === this._loadSerial && (this._dataError = !0);
    } finally {
      i === this._loadSerial && (this._loadingData = !1);
    }
  }
  _startDraft(e, t = null, i = null, a = !0, o = null) {
    !this._nestedStack?.length && !this._deviceFlow?.consumer && (this._deviceFlow = null), this._addedToConsumer = null;
    let s = this._formSchemas[e], r = o || (s ? de(s) : Se(e, t, i));
    if (!r) return;
    let l = this._consumerChangeGroupId() || this._newChangeGroup("object", {
      objectKind: e,
      section: this._sectionForKind(e)
    });
    this._draft = {
      kind: e,
      id: "",
      payload: r,
      descriptor: t,
      schema: s,
      changeGroupId: l,
      templateChoice: s?.templates?.length ? "" : null,
      touchedPaths: [],
      saveAttempted: !1
    }, this._errors = [], this._validationUnavailable = !1, this._revealDraft(), a && this._loadDraftNeed();
  }
  _startGroupMember(e) {
    this._deviceFlow = null;
    let t = e.members.map((s) => (this._items.reaction || []).find((r) => r.object_id === s.reaction_id));
    if (t.some((s) => !s)) return;
    let i = ht(t);
    if (!i) return;
    let a = this._descriptors.find((s) => s.reaction_descriptor_id === i.reaction_descriptor_id && s.version === i.reaction_descriptor_version), o = this._newChangeGroup("object", {
      objectKind: "reaction",
      section: "automations"
    });
    this._draft = {
      kind: "reaction",
      id: "",
      payload: i,
      descriptor: a,
      schema: null,
      changeGroupId: o,
      touchedPaths: [],
      saveAttempted: !1
    }, this._errors = [], this._validationUnavailable = !1, this._revealDraft(), this._loadDraftNeed();
  }
  _startVariant(e) {
    let t = this._descriptors.find((s) => s.reaction_descriptor_id === e.definition.reaction_descriptor_id && s.version === e.definition.reaction_descriptor_version);
    if (!t?.optional_direct_axes?.length || e.authored === !1) return;
    let i = e.definition.group_label || e.definition.display_name || (this._overview?.automations || []).find((s) => s.reaction_id === e.object_id)?.display_name || this._objectName("reaction", e.definition, e.object_id), a = _i(
      e,
      i,
      (this._items.reaction || []).map((s) => s.object_id).concat(
        this._edits.filter((s) => s.object_kind === "reaction").map((s) => s.object_id)
      )
    ), o = a.canonical_descriptor_configuration.canonical_envelope.axes;
    this._draft = {
      kind: "reaction",
      id: "",
      payload: a,
      descriptor: t,
      schema: null,
      changeGroupId: this._newChangeGroup("object", { objectKind: "reaction", section: "automations" }),
      variantSource: e,
      variantAxis: null,
      variantReplaceSource: !0,
      touchedPaths: [],
      saveAttempted: !1
    }, o.length === 1 && this._setVariantAxis(o[0].slot_id), this._errors = [], this._preview = null, this._validationUnavailable = !1, this._revealDraft(), this._loadDraftNeed();
  }
  _variantSourceEdit(e) {
    if (!e.variantSource) return null;
    let t = e.variantSource, i = structuredClone(x(t.definition)), a = this._whenChoices({ payload: i }), o = this._whenChoices(e), s = this._whenAxes(e).find((r) => r.slot_id === e.variantAxis);
    return s && a[s.slot_id] == null && e.variantReplaceSource && o[s.slot_id] != null ? (i.canonical_descriptor_configuration.canonical_envelope = Ne(
      e.descriptor,
      { ...a, [s.slot_id]: !o[s.slot_id] }
    ), i.group_label = e.payload.group_label, i.display_name || (i.display_name = ue(
      e.payload.group_label,
      e.descriptor,
      { ...a, [s.slot_id]: !o[s.slot_id] },
      (r) => this._t(r)
    )), G(t, "replace", i)) : i.group_label ? null : {
      ..._e(t, i.display_name || ""),
      payload: {
        display_name: i.display_name,
        group_label: e.payload.group_label
      }
    };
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
    let e = this._draft, i = (e?.payload?.canonical_descriptor_configuration?.bundle || []).filter((r) => r.actuator_id).length, a = e?.kind === "reaction" && !!e.descriptor && !e.current && i >= 2, o = e?.payload?.canonical_descriptor_configuration?.timing_path_id, s = a && (e.descriptor.max_actuation_members === 1 || e.descriptor.single_member_timing_paths?.includes(o));
    return { show: a, forced: s };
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
      let e = this.renderRoot.querySelector("main .form-card");
      e?.scrollIntoView({ block: "start" }), e?.querySelector("input, select, textarea, ha-entity-picker, ha-area-picker, ha-device-picker, ha-generic-picker, button")?.focus();
    });
  }
  _startSuggestion(e) {
    this._addedToConsumer = null;
    let t = $e(e), i = null;
    if (e.operation === "replace") {
      let o = e.definition.ha_person_id, s = (this._items.person || []).find((r) => r.object_id === o);
      if (!s) return;
      i = { ...s, fingerprint: e.expected_fingerprint };
    }
    let a = this._consumerChangeGroupId() || this._newChangeGroup("suggestion", {
      objectKind: e.object_kind,
      section: this._sectionForKind(e.object_kind)
    });
    this._draft = {
      kind: e.object_kind,
      id: "",
      payload: t,
      current: i,
      changeGroupId: a,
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
    return we(e, this._edits);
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
      payload: de(t.schema),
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
      payload: de(t.schema),
      suggestion: null,
      requiredDecisions: [],
      confirmedDecisions: [],
      question: null,
      questionAnswer: null
    }, this._errors = [], !e) return;
    let a = new Set(this._edits.filter((o) => o.object_kind === t.kind && o.operation === "add").map((o) => o.object_id));
    try {
      let o = await this.hass.callWS({
        type: "heima/v3/forms/template_prefill",
        template_id: i,
        entity_id: e
      });
      if (this._draft.templateChoice !== i || this._draft.templateEntityId !== e) return;
      let s = structuredClone(o.definition), r = U(t.kind, s);
      if (a.has(r) && (s = V(
        o,
        s,
        a,
        !1,
        !1,
        void 0,
        this._suggestionSlot(o)
      )), this._producerFlow?.step === "sensor") {
        let _ = this._producerFlow.consumer.payload.subject;
        this._producerFlow.requirement.location_kinds.includes(_?.scope) && (s.where = structuredClone(_), s = V(
          o,
          s,
          this._takenSuggestionIds("sensor"),
          !1,
          !1,
          void 0,
          this._suggestionSlot(o)
        )), this._producerFlow.requirement.fact_type && (!this._producerFlow.requirement.fusion || this._draft.templateChoice === "layer2.boolean_state") && (s.fact_type = this._producerFlow.requirement.fact_type);
      }
      this._draft.deviceFlow === !0 && this._deviceFlow?.kind === "sensor" && (s.where = structuredClone(this._deviceFlow.consumer.payload.subject), s = V(
        o,
        s,
        this._takenSuggestionIds("sensor"),
        !1,
        !1,
        void 0,
        this._suggestionSlot(o)
      ));
      let d = (o.required_decisions || []).filter((_) => _ !== "/where" && !(this._producerFlow?.step === "sensor" && !this._producerFlow.requirement.fusion && _ === "/fact_type")), l = s.where?.scope === "room" && s.where.room_id || s.where?.scope === "casa" || s.where?.scope === "zone" && s.where.zone_id || s.where?.scope === "room_group" && s.where.room_ids?.length ? d : [...d, "/where"];
      this._draft = {
        ...this._draft,
        payload: s,
        suggestion: o,
        decisionBaseline: structuredClone(s),
        requiredDecisions: l,
        question: o.question || null,
        questionAnswer: o.question ? "" : null,
        templateLoading: !1
      }, this._validateDraft();
    } catch (o) {
      if (this._draft.templateChoice === i && this._draft.templateEntityId === e) {
        let s = [
          "template_not_applicable.entity_missing",
          "template_not_applicable.rule_mismatch"
        ].includes(o.message) ? o.message : "template_not_applicable";
        this._draft = { ...this._draft, templateLoading: !1, templateError: this._t(s) };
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
    let { source: t } = e.key, i = e.definition, a = this.hass?.locale?.language || "en", o = (s, r) => L(
      { reference: s },
      r,
      "",
      this._items,
      this._edits,
      (d) => this._t(d),
      a,
      (d, l) => this._objectName(d, l, "")
    );
    if (t === "ha_label" || t === "floor") return new Intl.ListFormat(a).format(
      (i.room_ids || []).map((s) => o("room", s))
    );
    if (["discovery_entity", "device_sibling", "actuator_entity"].includes(t)) {
      let s = this._suggestionEntityId(e);
      return [
        this._entityName(s) || s,
        e.template_id ? this._t(`template.${e.template_id}`) : "",
        e.suggested_location ? Ae(
          e.suggested_location,
          o,
          (r) => this._t(r),
          a
        ) : ""
      ].filter(Boolean).join(" \xB7 ");
    }
    return t === "person_user" ? [
      this._haPersons.find((s) => s.id === i.ha_person_id)?.name || i.display_name || e.key.source_id,
      this._haUsers.find((s) => s.id === i.ha_user_id)?.name || i.ha_user_id
    ].filter(Boolean).join(" \xB7 ") : "";
  }
  _renderSuggestions(e) {
    let t = new Set(["sensor", "actuator"].flatMap((a) => (this._items[a] || []).map((o) => o.definition?.device_id).filter(Boolean))), i = qt(this._suggestions, e, t);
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
      ${e === "house" && this._showDismissed ? (this._items.derivation_exclusion || []).map((a) => c`<div class="suggestion">
          <strong>${a.definition.key.source === "ha_area" && this._haAreas?.find((o) => o.area_id === a.definition.key.source_id)?.name || a.definition.key.source_id}</strong>
          <p>${this._t("excluded_derived_object")}</p>
          <ha-button @click=${() => this._restoreExclusion(a)}>${this._t("restore_suggestion")}</ha-button>
        </div>`) : ""}
      ${i.length ? i.map((a) => c`<article class="suggestion-group">
        ${a.key.startsWith("room:") ? c`<h4>${this._t(
      "suggested_room",
      { id: this._roomName(a.key.split(":")[1]) }
    )}</h4>` : a.key.startsWith("device:") ? c`<h4>${this._t("suggested_device", { id: a.key.slice(7) })}</h4>` : a.key.startsWith("actuator:") ? c`<h4>${this._t("suggested_actuator_group", {
      room: this._roomName(a.items[0].suggested_location?.room_id || "")
    })}</h4>` : ""}
        ${a.items.map((o) => c`<div class="suggestion">
          ${a.key.startsWith("actuator:") || a.key.startsWith("room:") && a.key.endsWith(":sensor") && o.key.source === "discovery_entity" && (o.template_id === "layer2.occupancy_evidence" || o.template_id?.startsWith("layer2.environmental.")) ? c`<ha-checkbox ?disabled=${this._isSuggestionStaged(o)}
              .checked=${this._suggestionSelection.includes(
      `${o.key.source}\0${o.key.source_id}`
    )}
              aria-label=${this._t("select_suggestion")}
              @change=${(s) => this._toggleSuggestion(o, s.target.checked)}></ha-checkbox>` : ""}
          <strong>${this._suggestionTitle(o)}</strong>
          <p>${this._suggestionSummary(o)}</p>
          ${(o.required_decisions || []).map((s) => c`<p>
            ${this._t("confirm_decision", { field: this._t(`field.${s.split("/").filter(Boolean).at(-1)}`) })}
          </p>`)}
          ${o.question ? c`<p>${this._t(o.question)}</p>` : ""}
          ${o.dismissed ? c`<ha-button class="primary" @click=${() => this._dismissSuggestion(o, !0)}>
            ${this._t("restore_suggestion")}</ha-button>` : c`<ha-button
            class="primary"
            ?disabled=${this._isSuggestionStaged(o)}
            @click=${() => this._startSuggestion(o)}>${this._t(this._isSuggestionStaged(o) ? "suggestion_staged" : "accept_suggestion")}</ha-button><ha-button @click=${() => this._dismissSuggestion(o)}>
            ${this._t("dismiss_suggestion")}</ha-button>`}
        </div>`)}
        ${a.items.length > 1 && (a.key.startsWith("actuator:") || a.key.startsWith("room:") && a.key.endsWith(":sensor")) ? (() => {
      let o = a.items.filter((s) => !this._isSuggestionStaged(s) && (a.key.endsWith(":sensor") ? s.key.source === "discovery_entity" && (s.template_id === "layer2.occupancy_evidence" || s.template_id?.startsWith("layer2.environmental.")) : !0) && this._suggestionSelection.includes(`${s.key.source}\0${s.key.source_id}`));
      return c`<ha-button ?disabled=${o.length < 2}
            @click=${() => a.key.startsWith("actuator:") ? this._startSuggestionBatch(o) : a.key.endsWith(":sensor") ? this._startSensorBatch(o) : this._startSuggestionQueue(o)}>
            ${this._t("accept_group", { count: o.length })}</ha-button>`;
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
    let t = e.key.startsWith("room:") ? e.key.slice(5) : null, i = t ? this._goalsByRoom?.[t]?.staged_reactions || [] : [], a = new Set(this._edits.filter((u) => u.object_kind === "reaction" && u.operation === "add" && u.payload?.subject?.scope === "room" && u.payload.subject.room_id === t).map((u) => u.object_id)), o = new Set(i.filter((u) => a.has(u.reaction_id)).flatMap((u) => u.needs || []).flatMap((u) => u.suggestion_keys || []).map((u) => `${u.source}\0${u.source_id}`)), s = e.items.filter((u) => t && !u.dismissed && o.has(`${u.key.source}\0${u.key.source_id}`)), r = e.items.filter((u) => !s.includes(u)), d = (u) => !u.dismissed && (u.key.source === "actuator_entity" || t && u.key.source === "discovery_entity" && (u.template_id === "layer2.occupancy_evidence" || u.template_id?.startsWith("layer2.environmental."))), l = r.filter((u) => d(u) && this._suggestionSelection.includes(`${u.key.source}\0${u.key.source_id}`)), _ = l.length > 1 && !!l[0].grouping_key && l.every((u) => u.key.source === "actuator_entity" && u.grouping_key === l[0].grouping_key), h = t && l.length > 1 && l.every((u) => u.key.source === "discovery_entity");
    return c`<article class="suggestion-group">
      <h4>${t ? this._t("suggested_room", { id: this._roomName(t) }) : e.key === "no-room" ? this._t("no_room") : e.key.startsWith("device:") ? this._t("suggested_device", { id: e.key.slice(7) }) : ""}</h4>
      ${s.map((u) => this._renderDeviceSuggestionCard(u))}
      ${e.key.startsWith("room:") || e.key === "no-room" ? c`<ha-expansion-panel><summary>${this._t(
      "other_devices_in_room",
      { count: r.filter((u) => !u.dismissed).length }
    )}</summary>
        ${r.map((u) => this._renderDeviceSuggestionCard(u, d(u)))}
        <ha-button ?disabled=${!(_ || h)} @click=${() => _ ? this._startSuggestionBatch(l) : this._startSensorBatch(l)}
          >${this._t("accept_group", { count: l.length })}</ha-button>
        <ha-button @click=${() => this._dismissAllSuggestions(r)}
          >${this._t("dismiss_all")}</ha-button></ha-expansion-panel>` : r.map((u) => this._renderDeviceSuggestionCard(u))}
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
    return i?.widget === "variant" && Ce(i, t)?.variant === "null";
  }
  _startSuggestionBatch(e) {
    let t = e[0];
    this._startSuggestion(t), this._draft && (this._draft = { ...this._draft, suggestionBatch: e }, this._changeGroups = this._changeGroups.map((i) => i.id === this._draft.changeGroupId ? { ...i, type: "batch" } : i));
  }
  _startSensorBatch(e, t = null) {
    let i = ["environmental", "evidence"].map((o) => {
      let s = e.filter((r) => o === "environmental" ? r.template_id?.startsWith("layer2.environmental.") : r.template_id === "layer2.occupancy_evidence");
      return s.length ? {
        kind: o,
        where: structuredClone(s[0].suggested_location),
        confirmed: !1,
        rows: s.map((r) => {
          let d = $e(r);
          return o === "evidence" && (d.physical_evidence_admission = "immediate", d.physical_evidence_vacancy = "required"), { suggestion: r, payload: d, kind: o === "evidence" ? r.definition.fact_type?.split(".")[2] || "" : null, confirmed: [] };
        })
      } : null;
    }).filter(Boolean), a = t || this._newChangeGroup("batch", { section: "devices" });
    this._draft = {
      kind: "sensor",
      sensorBatch: i,
      payload: {},
      changeGroupId: a,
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
    let o = structuredClone(this._draft.sensorBatch);
    o[e].rows[t].payload[i] = a, this._draft = { ...this._draft, sensorBatch: o }, this._errors = [];
  }
  async _stageSensorBatch() {
    ++this._validateSerial, this._draftGroupId();
    let e = this._draft.sensorBatch, t = Qe(
      e,
      this._takenSuggestionIds("sensor"),
      this._formSchemas.sensor?.templates || []
    ), i = [], a = 0, o = (s, r) => i.push({
      object_kind: "sensor",
      object_id: s,
      field_path: r,
      code: "required",
      params: {}
    });
    for (let s of e) {
      let r = t.slice(a, a + s.rows.length);
      a += s.rows.length, (!(s.where?.scope === "room" ? !!s.where.room_id : s.kind === "environmental" && s.where?.scope === "casa") || !s.confirmed && JSON.stringify(s.where) === JSON.stringify(s.rows[0].suggestion.suggested_location)) && o(r[0].object_id, "/where"), s.rows.forEach((l, _) => {
        if (s.kind !== "evidence") return;
        let h = r[_].object_id;
        l.kind.trim() || o(h, "/fact_type"), l.payload.physical_evidence_admission || o(
          h,
          "/physical_evidence_admission"
        );
        for (let u of l.suggestion.required_decisions || []) {
          if (u === "/where" || u === "/physical_evidence_admission" || u === "/fact_type" && !l.kind.trim()) continue;
          !(u === "/fact_type" ? l.kind !== l.suggestion.definition.fact_type?.split(".")[2] : JSON.stringify(this._decisionValue(l.payload, u)) !== JSON.stringify(this._decisionValue(l.suggestion.definition, u))) && !l.confirmed.includes(u) && o(h, u);
        }
      });
    }
    if (i.length) {
      this._errors = i;
      return;
    }
    try {
      let s = this._edits;
      for (let d of t) {
        s = k(s, d);
        let l = await this.hass.callWS({
          type: "heima/v3/change_set/validate_edit",
          edit: d,
          change_set: j(this._baseGeneration, s)
        });
        if (l.errors.length) {
          this._errors = l.errors;
          return;
        }
      }
      this._edits = s, this._nestedStack?.at(-1)?.type === "goal_sensor_batch" && t.forEach((d) => this._rememberGoalEdit(d));
      let r = this._nestedStack?.at(-1)?.type === "goal_sensor_batch" ? this._nestedStack.at(-1) : null;
      this._recordChangeGroup(this._draft.changeGroupId, t, r ? { draft: structuredClone(r.consumer) } : { rowEdits: t.map(C), section: "devices" }), this._preview = null, this._operationId = null, this._changeError = null, this._draft = r?.consumer || null, r && (this._popNested(), this._goalStep = r.goalStep + 1, this._goalAddSensorStep = null, this._goalCheckedSensors = {}, this._loadDraftNeed()), this._errors = [], this._validationUnavailable = !1;
    } catch {
      this._validationUnavailable = !0;
    }
  }
  async _stageSuggestionBatch() {
    ++this._validateSerial, this._draftGroupId();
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
        let a = Ft(e, t, this._takenSuggestionIds("actuator")), o = this._edits;
        for (let s of a) {
          o = k(o, s);
          let r = await this.hass.callWS({
            type: "heima/v3/change_set/validate_edit",
            edit: s,
            change_set: j(this._baseGeneration, o)
          });
          if (r.errors.length) {
            this._errors = r.errors;
            return;
          }
        }
        this._edits = o, this._recordChangeGroup(this._draft.changeGroupId, a, {
          rowEdits: a.map(C),
          section: this._sectionForKind("actuator")
        }), this._preview = null, this._operationId = null, this._changeError = null, this._draft = null, this._errors = [], this._validationUnavailable = !1;
      } catch {
        this._validationUnavailable = !0;
      }
  }
  _editSelected() {
    this._deviceFlow = null;
    let e = this._selected;
    if (!e) return;
    let t = e.object_kind === "reaction" ? this._descriptors.find((a) => a.reaction_descriptor_id === e.definition.reaction_descriptor_id) : null, i = Vt(e.object_kind, e.definition);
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
      let i = he(this._overview?.automations || []).find((a) => a.key === this._openGroupKey);
      i && this._stageGroupField(i, e, t);
      return;
    }
    this._setDraftPayload(e, w(this._draft.payload, e, t));
  }
  _setDraftPayload(e, t) {
    let i = this._draft, a = this._producerFlow?.step === "fusion" && i.kind === "fusion_rule";
    e === "/group_label" && i.variantSource && !(i.touchedPaths || []).includes("/display_name") && i.variantAxis && this._whenChoices({ payload: t })[i.variantAxis] != null && (t.display_name = ue(
      t.group_label,
      i.descriptor,
      this._whenChoices({ payload: t }),
      (d) => this._t(d)
    ));
    let o = i.idEdited || e === `/${i.kind}_id` || a && e === "/fusion_id", s = i.factTypeEdited || e === "/fact_type", r = i.producesEdited || a && e === "/produces";
    if (a && (e === "/where" || e.startsWith("/where/")) && JSON.stringify(t.where) !== JSON.stringify(i.payload.where)) {
      let d = this._fusionProducerPrefill(t.where);
      o || (t.fusion_id = d.fusion_id), !this._producerFlow.requirement.fact_type && !r && (t.produces = d.produces);
    }
    i.suggestion && !i.suggestionBatch && (e === "/where" || e.startsWith("/where/")) && JSON.stringify(t.where) !== JSON.stringify(i.payload.where) && (t = V(
      i.suggestion,
      t,
      this._takenSuggestionIds(i.kind),
      o,
      s,
      void 0,
      this._suggestionSlot(i.suggestion)
    )), a && (e === "/where" || e.startsWith("/where/") || e === "/produces") && (t.inputs[1] = {
      fact_type: t.produces,
      where: structuredClone(t.where),
      previous_cycle: !0
    }), this._draft = {
      ...i,
      payload: t,
      idEdited: o,
      factTypeEdited: s,
      producesEdited: r,
      touchedPaths: [.../* @__PURE__ */ new Set([...i.touchedPaths || [], e])]
    }, this._syncGroupChoice(), this._validateDraft();
  }
  _unionKinds(e) {
    return e === "/interpretation" ? ["mapping_interpretation", "numeric_interpretation", "bucket_interpretation"] : e === "/strategy" ? ["formula_strategy"] : e === "/binding" ? ["state_read_binding", "attribute_read_binding"] : e === "/interpretation/default" ? ["no_default"] : e === "/stability" ? ["window", "stability"] : [];
  }
  _changeArray(e, t) {
    let i = structuredClone(this._draft), a = e.slice(1).split("/"), o = i.payload;
    for (let s of a) o = o[s];
    t === null ? o.push(structuredClone(o[0])) : (o.splice(t, 1), i.groupCreate && e === "/canonical_descriptor_configuration/bundle" && i.memberNames.splice(t, 1)), this._draft = i, this._syncGroupChoice(), this._validateDraft();
  }
  async _validateDraft() {
    let e = this._draft;
    if (this._loadDraftNeed(), e?.groupCreate) {
      this._errors = [];
      return;
    }
    let t = e && U(e.kind, e.payload, e.id);
    if (!t) {
      this._errors = [];
      return;
    }
    let i = e.current ? G(e.current, "replace", e.payload) : q(e.kind, t, e.payload), a = this._variantSourceEdit(e), o = a ? k(k(this._edits, i), a) : k(this._edits, i), s = ++this._validateSerial;
    this._validationUnavailable = !1;
    try {
      let r = await this.hass.callWS({
        type: "heima/v3/change_set/validate_edit",
        edit: i,
        change_set: j(this._baseGeneration, o)
      });
      s === this._validateSerial && (this._errors = r.errors, e.goalLabel && e.kind === "reaction" && this._receiveGoalGuardCapabilities(r));
    } catch {
      s === this._validateSerial && (this._validationUnavailable = !0);
    }
  }
  _receiveGoalGuardCapabilities(e) {
    let t = this._draft;
    if (!Array.isArray(e.permitted_guard_capabilities) || !Array.isArray(e.required_guard_capabilities)) {
      this._draft = { ...t, guardCapabilities: null };
      return;
    }
    let i = e.required_guard_capabilities, a = e.permitted_guard_capabilities, o = new Set(a.map((y) => y.capability_id)), s = t.payload.subject, r = S("guard_profile", this._items, this._edits), d = this._goalPlaceKey(s), l = r.filter((y) => this._goalPlaceKey(y.definition?.subject) === d && (y.definition?.bindings || []).every(($) => o.has($.capability.capability_id))), _ = t.payload.canonical_descriptor_configuration.guard_profile_id, p = (t.guardCapabilities && (t.stagedEditKeys || []).includes(`guard_profile\0${_}`) ? l.find((y) => y.id === _) : l.length === 1 ? l[0] : null)?.id, f = this._edits, m = !1;
    if (!p) {
      let y = new Set(r.map((D) => D.id)), z = `${s.scope === "room" ? s.room_id : s.scope === "zone" ? s.zone_id : "casa"}_guards`;
      p = z;
      for (let D = 2; y.has(p); D++) p = `${z}_${D}`;
      let J = {
        guard_profile_id: p,
        subject: structuredClone(s),
        bindings: i.map((D) => D.default_binding).filter(Boolean)
      };
      f = k(f, q("guard_profile", p, J)), m = !0;
    }
    if (_ && _ !== p) {
      let y = f.find(($) => $.object_kind === "guard_profile" && $.object_id === _ && $.operation === "add");
      y && !f.some(($) => $.object_kind === "reaction" && $.object_id !== t.id && $.payload?.canonical_descriptor_configuration?.guard_profile_id === _) && (f = Pe(f, y));
    }
    let b = {
      ...t.payload.canonical_descriptor_configuration,
      guard_profile_id: p
    }, g = S("guard_profile", this._items, f).find((y) => y.id === p)?.definition, v = t.conditionsProfile, E = v?.guard_profile_id === p ? structuredClone(v.bindings) : structuredClone(g?.bindings || []);
    for (let y of i)
      if (!E.some(($) => $.capability.capability_id === y.capability.capability_id)) {
        let $ = this._conditionVariants().find((J) => J.variant === y.capability.capability_id), z = y.default_binding || $?.default;
        z && E.push(structuredClone(z));
      }
    for (let y of t.goal?.preset_guard_bindings || []) {
      let $ = y.capability.capability_id;
      if (E.some((D) => D.capability.capability_id === $)) continue;
      let z = this._conditionVariants().find((D) => D.variant === $), J = y.binding || z?.default;
      J && E.push(structuredClone(J));
    }
    E.sort((y, $) => y.capability.capability_id.localeCompare($.capability.capability_id));
    let N = [.../* @__PURE__ */ new Set([
      ...t.stagedEditKeys || [],
      ...m ? [`guard_profile\0${p}`] : []
    ])].filter((y) => y !== `guard_profile\0${_}` || _ === p || f.some(($) => this._goalEditKey($) === y));
    this._edits = f, this._draft = {
      ...t,
      payload: { ...t.payload, canonical_descriptor_configuration: b },
      guardCapabilities: { required: i, permitted: a },
      stagedEditKeys: N,
      guardUsers: _ === p ? t.guardUsers : [],
      conditionsProfile: {
        ...structuredClone(g || {}),
        guard_profile_id: p,
        subject: structuredClone(s),
        bindings: E
      }
    }, this._recordChangeGroup(t.changeGroupId, f.filter((y) => N.includes(this._goalEditKey(y))), { draft: structuredClone(this._draft) }), this._openGoalDraft = this._draft, !m && (this._items.guard_profile || []).some((y) => y.object_id === p) && !t.guardUsersLoadedFor?.includes(p) && this._loadGoalProfileUsers(p), _ !== p && this._validateDraft();
  }
  _conditionVariants() {
    return this._formSchemas?.guard_profile?.fields?.find((e) => e.field_path === "/bindings")?.item_fields?.[0]?.variants || [];
  }
  async _loadGoalProfileUsers(e) {
    let t = this._draft;
    this._draft = { ...t, guardUsersLoadedFor: [...t.guardUsersLoadedFor || [], e] }, this._openGoalDraft = this._draft;
    try {
      let i = await this.hass.callWS({
        type: "heima/v3/objects/get",
        object_kind: "guard_profile",
        object_id: e
      });
      if (i.composed_generation_id !== this._baseGeneration || this._draft?.payload.canonical_descriptor_configuration.guard_profile_id !== e) return;
      this._draft = { ...this._draft, guardUsers: (i.object?.used_by || []).filter((a) => a !== this._draft.payload.reaction_id) }, this._openGoalDraft = this._draft;
    } catch {
    }
  }
  _setConditionProfile(e) {
    this._draft = { ...this._draft, conditionsProfile: e }, this._openGoalDraft = this._draft;
  }
  async _loadDraftNeed(e = !1) {
    let t = this._draft;
    if (this._nestedStack?.length && t?.kind !== "reaction") return;
    let i = ++this._needSerial;
    if (t?.kind !== "reaction" || t.current || t.otherAutomation || t.payload.subject?.scope !== "room" || !t.payload.subject.room_id) {
      this._draftNeed = null, this._draftNeeds = [], this._draftNeedsLoading = !1, this._draftNeedBinding = null;
      return;
    }
    let a = t.payload, o = { reaction_id: a.reaction_id, room_id: a.subject.room_id };
    this._needMatchesDraft(this._draftNeedBinding) || (this._draftNeed = null), this._draftNeedBinding = o, this._draftNeedsLoading = !!t.goalLabel && !t.needsAnswered;
    let s = q("reaction", a.reaction_id, a);
    try {
      let r = await this.hass.callWS({
        type: "heima/v3/goals/list",
        room_id: a.subject.room_id,
        change_set: j(this._baseGeneration, k(this._edits, s))
      });
      if (i !== this._needSerial || !this._needMatchesDraft(o)) return;
      let d = !this._draft.needsAnswered;
      if (this._draft = { ...this._draft, needsAnswered: !0 }, r.errors?.length || r.goals == null) {
        this._draftNeed = null, this._draftNeeds = [], this._draftNeedsLoading = !1;
        return;
      }
      this._draftNeeds = r.staged_reactions?.find((l) => l.reaction_id === a.reaction_id)?.needs || [], this._draftNeed = this._draftNeeds.find((l) => l.kind === "generated_producer") || null, this._draftNeedsLoading = !1;
      for (let l of this._draftNeeds.filter((_) => _.kind === "channel")) {
        if (this._goalNeedMember(l).actuator_id || this._goalStepMembers(l).some((u) => u.actuator_id)) continue;
        let h = this._goalChannelChoices(l);
        if (h.length === 1) {
          this._bindGoalNeedChoice(l, h[0]);
          break;
        }
      }
      if (e)
        this._openGoalDraft = this._draft, this._restoreGoalPage();
      else if (d && t.goalLabel) {
        let l = this._goalStepNeeds(), _ = l.findIndex((h) => !this._goalStepDone(h));
        this._goalStep = _ < 0 ? l.length + 1 : _ + 1;
      }
    } catch {
      i === this._needSerial && this._needMatchesDraft(o) && (this._draft = { ...this._draft, needsAnswered: !0 }, this._draftNeed = null, this._draftNeeds = [], this._draftNeedsLoading = !1);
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
      this._pushNested({
        type: "device",
        path: e,
        kind: t,
        pairs: i,
        showAll: !1,
        goalNeed: !!a,
        need: a,
        consumer: this._draft,
        goalStep: this._draft?.goalLabel ? this._goalStep : null
      });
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
    if (this._deviceFlow.kind === "sensor") return at(
      this._needMatchesDraft(this._draftNeedBinding) ? this._draftNeed : null,
      this._suggestions,
      this._formSchemas.sensor?.templates
    ).templates;
    let { path: e, need: t } = this._deviceFlow, i = t ? this._goalNeedMember(t) : e.slice(1).split("/").reduce((a, o) => a?.[o], this._draft.payload);
    return it(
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
      let o = a.need ? this._goalNeedMember(a.need) : a.path.slice(1).split("/").reduce((s, r) => s?.[r], this._draft.payload);
      return Bt(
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
        let i = V(
          e,
          {
            ...this._draft.payload,
            where: structuredClone(t.consumer.payload.subject)
          },
          this._takenSuggestionIds("sensor"),
          !1,
          !1,
          void 0,
          this._suggestionSlot(e)
        );
        this._draft = {
          ...this._draft,
          payload: i,
          decisionBaseline: structuredClone(i),
          requiredDecisions: this._draft.requiredDecisions.filter((a) => a !== "/where")
        };
      }
      this._replaceNested(t), this._draft = { ...this._draft, deviceFlow: !0 };
    }
  }
  _chooseGoalNeedSuggestion(e) {
    this._pushNested({
      type: "device",
      path: null,
      kind: e.object_kind,
      pairs: [],
      showAll: !1,
      goalNeed: !0,
      goalStep: this._goalStep,
      consumer: this._draft
    }), this._chooseDeviceSuggestion(e);
  }
  _goalNeedMember(e, t = this._draft) {
    let i = t?.payload?.canonical_descriptor_configuration?.bundle || [], a = e?.actuation_adapter_ids || [], o = i.filter((r) => (t?.descriptor?.member_channel_pairs?.[r.action_intent] || []).some((d) => a.includes(d.actuation_adapter_id))), s = (this._draftNeeds || []).slice(0, (this._draftNeeds || []).indexOf(e)).filter((r) => r.kind === "channel" && r.actuation_adapter_ids?.some((d) => a.includes(d)));
    return o[s.length] || { action_intent: (t?.descriptor?.legal_action_intents || []).find((r) => (t?.descriptor?.member_channel_pairs?.[r] || []).some((d) => a.includes(d.actuation_adapter_id))) };
  }
  _goalNeedLabel(e, t = this._draft) {
    return e.kind === "generated_producer" ? this._t("goal_need_presence_sensor") : this._memberKindLabel(this._goalNeedMember(e, t));
  }
  _goalStepNeeds(e = this._draft) {
    let t = /* @__PURE__ */ new Set();
    return (this._draftNeeds || []).filter((i) => {
      if (i.kind !== "channel") return !0;
      let a = this._goalNeedMember(i, e).action_intent;
      return t.has(a) ? !1 : (t.add(a), !0);
    });
  }
  _goalStepMembers(e, t = this._draft) {
    let i = this._goalNeedMember(e, t).action_intent;
    return (t.payload.canonical_descriptor_configuration.bundle || []).filter((a) => a.action_intent === i);
  }
  _goalStepDone(e, t = this._draft) {
    return e.kind === "channel" ? this._goalStepMembers(e, t).some((i) => i.actuator_id) : e.met;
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
  _goalSensorKey(e) {
    return `${e.key.source}\0${e.key.source_id}`;
  }
  _goalSensorChecked(e) {
    return this._goalCheckedSensors?.[e] || [];
  }
  _setGoalSensorChecked(e, t) {
    this._goalCheckedSensors = { ...this._goalCheckedSensors, [e]: t };
  }
  _showGoalSensorOffers(e) {
    this._goalAddSensorStep = e;
  }
  _goalEvidenceSensors(e) {
    let t = new Map((this._items.sensor || []).filter((i) => i.active !== !1 && i.definition?.active !== !1).map((i) => [i.object_id, i.definition]));
    for (let i of this._edits.filter((a) => a.object_kind === "sensor"))
      i.operation === "remove" ? t.delete(i.object_id) : (i.operation === "add" || i.operation === "replace") && t.set(i.object_id, i.payload);
    return [...t].filter(([, i]) => i?.fact_type?.startsWith("occupancy.evidence.") && i.where?.scope === "room" && i.where.room_id === e).map(([i, a]) => ({ id: i, definition: a }));
  }
  _startGoalSensorBatch(e) {
    this._pushNested({
      type: "goal_sensor_batch",
      consumer: this._draft,
      goalStep: this._goalStep
    }), this._startSensorBatch(e, this._draft.changeGroupId);
  }
  _renderGoalSensorStep(e, t, i, a, o) {
    let s = this._goalEvidenceSensors(this._draft.payload.subject.room_id), r = this._goalAddSensorStep === t, d = i.filter((f) => !this._isSuggestionStaged(f) && !s.some((m) => m.definition?.binding?.entity_id === f.definition?.binding?.entity_id)), l = this._goalSensorChecked(t), h = d.filter((f) => f.key.source !== "device_sibling").filter((f) => l.includes(this._goalSensorKey(f))), u = !e.met || r, p = s.map((f) => this._objectName("sensor", f.definition, f.id));
    return c`<section class="goal-steps"><div class="suggestions">
      <h3>${e.met && p.length ? `${a}: ${new Intl.ListFormat(
      this.hass?.locale?.language || "en",
      { type: "conjunction" }
    ).format(p)}` : a}</h3>
      ${e.met ? c`<p>${this._t("goal_step_done")}</p>` : ""}
      ${u ? c`${d.map((f) => f.key.source === "device_sibling" ? c`<div class="suggestion"><strong>${this._suggestionTitle(f)}</strong>
          <p>${this._suggestionSummary(f)}</p><ha-button
            @click=${() => this._chooseGoalNeedSuggestion(f)}
            >${this._t("accept_suggestion")}</ha-button></div>` : c`<label><ha-checkbox .checked=${l.includes(this._goalSensorKey(f))}
          @change=${(m) => {
      let b = this._goalSensorKey(f);
      this._setGoalSensorChecked(t, m.target.checked ? [...l, b] : l.filter((g) => g !== b));
    }}></ha-checkbox>
          ${this._suggestionTitle(f)}</label>`)}
        <ha-button class="primary" ?disabled=${!h.length}
          @click=${() => this._startGoalSensorBatch(h)}>${this._t(h.length > 1 ? "goal_use_selection" : "goal_use_this_sensor", h.length > 1 ? { count: h.length } : { step: a })}</ha-button>
        <ha-button @click=${() => this._startDeviceFlow(
      "/canonical_descriptor_configuration/trigger",
      "sensor"
    )}
          >${this._t("create_from_ha_entity")}</ha-button>` : c`<ha-button class="primary" @click=${() => {
      this._goalStep = t + 2;
    }}
          >${this._t("goal_step_next")}</ha-button>
          <ha-button @click=${() => this._showGoalSensorOffers(t)}
          >${this._t("goal_add_another_sensor")}</ha-button>`}
      ${this._deviceFlow?.path === "/canonical_descriptor_configuration/trigger" ? this._renderDeviceOffers() : ""}${o}
    </div></section>`;
  }
  _memberKindLabel(e) {
    return new Intl.ListFormat(this.hass?.locale?.language || "en", { type: "disjunction" }).format([...new Set((this._draft?.descriptor?.member_channel_pairs?.[e.action_intent] || []).map((t) => t.channel_kind))].map((t) => this._t(`choice.channel_kind.${t}`) || t));
  }
  _goalChannelChoices(e) {
    return tt(
      this._goalNeedMember(e),
      this._draft.payload.subject,
      this._draft.descriptor,
      this._items,
      this._edits,
      (t) => this._entityName(t)
    );
  }
  _goalActuatorName(e) {
    let t = S("actuator", this._items, this._edits).find((i) => i.id === e);
    return this._objectName("actuator", t?.definition, e);
  }
  _bindGoalNeedChoice(e, t) {
    let i = this._draft.payload.canonical_descriptor_configuration.bundle, a = this._goalNeedMember(e), o = i.indexOf(a);
    if (o < 0) return;
    let s = [...i];
    s[o] = {
      ...a,
      actuator_id: t.actuator_id,
      controlled_channel: t.controlled_channel
    }, this._setDraftPayload(
      "/canonical_descriptor_configuration/bundle",
      w(this._draft.payload, "/canonical_descriptor_configuration/bundle", s)
    );
  }
  _bindGoalNeedChoices(e, t, i = !0) {
    if (!t.length) return;
    let a = this._draft.payload.canonical_descriptor_configuration.bundle, o = this._goalStepMembers(e), s = a.indexOf(o[0]);
    if (s < 0 || a.length - o.length + t.length > this._draft.descriptor.max_actuation_members) return;
    let r = new Map(o.filter((h) => h.actuator_id).map((h) => [this._goalPairKey(h), h])), d = o[0], l = t.map((h) => r.get(this._goalPairKey(h)) || {
      ...d,
      actuator_id: h.actuator_id,
      controlled_channel: h.controlled_channel,
      parameters: structuredClone(d.parameters)
    }), _ = [...a];
    _.splice(s, o.length, ...l), this._setDraftPayload(
      "/canonical_descriptor_configuration/bundle",
      w(this._draft.payload, "/canonical_descriptor_configuration/bundle", _)
    ), this._goalChangeStep = null, this._goalCheckedPairs = {}, i && (this._goalStep += 1);
  }
  _renderGoalGroupChoice() {
    return this._groupChoice().forced ? c`<p>${this._t("group.automatic_notice", {
      count: this._draft.payload.canonical_descriptor_configuration.bundle.length,
      member: this._memberKindLabel(this._draft.payload.canonical_descriptor_configuration.bundle[0])
    })}</p>` : c`<label>${this._t("group.choice")}<ha-select
        .value=${this._draft.groupCreate === !1 ? "together" : "each"}
        @change=${(t) => this._setGroupMode(t.target.value === "each")}>
        <option value="each">${this._t("group.each")}</option>
        <option value="together">${this._t("group.together")}</option>
      </ha-select></label>`;
  }
  _renderGoalNeedCards() {
    if (!this._draft?.goalLabel) return "";
    if (this._draftNeedsLoading) return c`<section class="goal-steps"><p>${this._t("loading")}</p></section>`;
    let e = this._goalStepNeeds(), t = Math.min(Math.max((this._goalStep || 1) - 1, 0), e.length), i = e[t], a = new Set((i?.suggestion_keys || []).map((g) => `${g.source}\0${g.source_id}`)), o = (this._suggestions || []).filter((g) => !g.dismissed && g.room_id === this._draft.payload.subject.room_id && a.has(`${g.key.source}\0${g.key.source_id}`)), s = i?.kind === "generated_producer" ? "/canonical_descriptor_configuration/trigger" : null, r = i?.kind === "channel" ? this._goalNeedMember(i) : null, d = r ? this._goalChannelChoices(i) : [], l = r ? this._goalStepMembers(i) : [], _ = l.filter((g) => g.actuator_id), h = this._goalChangeStep === t, u = i ? this._goalNeedLabel(i) : "", p = r ? this._goalChecked(i, t) : [], f = d.filter((g) => p.includes(this._goalPairKey(g))), m = r ? this._draft.descriptor.max_actuation_members - (this._draft.payload.canonical_descriptor_configuration.bundle.length - l.length) : 0, b = c`<ha-button @click=${() => {
      this._goalStep = t, this._goalChangeStep = null, this._goalCheckedPairs = {};
    }}>${this._t("goal_back")}</ha-button>`;
    return i?.kind === "generated_producer" ? this._renderGoalSensorStep(i, t, o, u, b) : c`<section class="goal-steps">
      ${i ? c`<div class="suggestions"><h3>${_.length ? `${u}: ${new Intl.ListFormat(
      this.hass?.locale?.language || "en",
      { type: "conjunction" }
    ).format(_.map((g) => this._goalActuatorName(g.actuator_id)))}` : r && d.length > 1 ? this._t("goal_which", { step: u }) : u}</h3>
      ${r && (h || !_.length && d.length > 1) ? c`${d.map((g) => c`<label><ha-checkbox
          .checked=${p.includes(this._goalPairKey(g))}
          ?disabled=${!p.includes(this._goalPairKey(g)) && p.length >= m}
          @change=${(v) => {
      let E = this._goalPairKey(g);
      this._setGoalChecked(t, v.target.checked ? [...p, E] : p.filter((N) => N !== E));
    }}></ha-checkbox>
          ${g.label}</label>`)}
          ${f.length > 1 || this._groupChoice().show ? this._renderGoalGroupChoice() : ""}
          <ha-button class="primary" ?disabled=${!f.length}
            @click=${() => this._bindGoalNeedChoices(i, f)}>
            ${this._t(
      f.length > 1 ? "goal_use_selection" : "goal_use_this",
      f.length > 1 ? { count: f.length } : { step: u }
    )}</ha-button>${b}` : _.length ? c`<p>${this._t("goal_step_done")}</p>
          <ha-button @click=${() => {
      this._goalChangeStep = t, this._goalCheckedPairs = {};
    }}
            >${this._t("change")}</ha-button>
          <ha-button class="primary" @click=${() => {
      this._goalStep = t + 2;
    }}
            >${this._t("goal_step_next")}</ha-button>${b}` : i.met && !r ? c`<p>${this._t("goal_step_done")}</p>
          <ha-button class="primary" @click=${() => {
      this._goalStep = t + 2;
    }}
            >${this._t("goal_step_next")}</ha-button>${b}` : o.map((g, v) => c`<div class="suggestion"><strong>${this._suggestionTitle(g)}</strong>
        <p>${this._suggestionSummary(g)}</p><ha-button
        class=${v === 0 ? "primary" : ""}
        ?disabled=${this._isSuggestionStaged(g)}
        @click=${() => this._chooseGoalNeedSuggestion(g)}>${this._t(this._isSuggestionStaged(g) ? "suggestion_staged" : "accept_suggestion")}</ha-button>
      </div>`)}
      ${!_.length && !d.length && !o.length && !i.met ? c`<ha-button class="primary"
        @click=${() => {
      this._startDeviceFlow(
        s,
        i.kind === "generated_producer" ? "sensor" : "actuator",
        this._draft.descriptor?.member_channel_pairs?.[this._goalNeedMember(i).action_intent] || [],
        i.kind === "channel" ? i : null
      );
    }}>
        ${this._t("create_from_ha_entity")}</ha-button>` : ""}
      ${this._deviceFlow && (this._deviceFlow.goalNeed ? this._deviceFlow.need === i : this._deviceFlow.path === s) ? this._renderDeviceOffers() : ""}
      ${!_.length && !d.length ? b : ""}</div>` : b}</section>`;
  }
  _chooseDeviceTemplate(e, t = null) {
    let i = { ...this._deviceFlow, consumer: this._draft };
    this._startDraft(i.kind), this._replaceNested(i), this._draft = { ...this._draft, deviceFlow: !0 }, this._chooseTemplate(e), t && this._prefillTemplateEntity(t);
  }
  _finishDeviceFlow(e) {
    let t = this._deviceFlow, i = t.consumer.payload;
    if (t.kind === "actuator")
      if (t.goalNeed) i = Kt(
        i,
        t.consumer.descriptor,
        e
      );
      else {
        let a = re(e, t.pairs);
        a && (i = w(i, `${t.path}/actuator_id`, a.actuator_id), i = w(
          i,
          `${t.path}/controlled_channel`,
          a.controlled_channel
        ));
      }
    this._popNested(), this._draft = { ...t.consumer, payload: i }, t.goalStep != null && t.consumer.goalLabel && (this._goalStep = t.goalStep + 1), this._syncGroupChoice(), this._addedToConsumer = this._t(
      "added_to_consumer",
      { object: e.display_name || this._entityName(e.entity_id || e.binding?.entity_id) || e.entity_id || e.binding?.entity_id || e.sensor_id || e.actuator_id }
    ), this._errors = [], this._validateDraft();
  }
  _cancelDeviceFlow() {
    this._draft = this._deviceFlow.consumer, this._popNested(), this._addedToConsumer = null, this._errors = [], this._validateDraft();
  }
  _cancelDraft() {
    this._validateSerial += 1;
    let e = this._nestedStack?.at(-1);
    if (this._draft?.sensorBatch && e?.type === "goal_sensor_batch") {
      this._draft = e.consumer, this._popNested(), this._goalStep = e.goalStep, this._errors = [], this._validationUnavailable = !1;
      return;
    }
    if (this._producerFlow) {
      this._cancelProducerFlow();
      return;
    }
    if (this._draft?.deviceFlow === !0 && this._deviceFlow) {
      this._cancelDeviceFlow();
      return;
    }
    this._draftNeed = null, this._draftNeeds = [], this._draftNeedBinding = null, ++this._needSerial, this._nestedStack = [], this._deviceFlow = null, this._draft = null, this._errors = [], this._validationUnavailable = !1;
  }
  async _stageDraft() {
    if (++this._validateSerial, this._draft = { ...this._draft, saveAttempted: !0 }, this._draftGroupId(), this._draft.sensorBatch) return this._stageSensorBatch();
    if (this._draft.suggestionBatch) return this._stageSuggestionBatch();
    if (this._draft.groupCreate) return this._stageGroupCreate();
    let e = this._missingSuggestionDecision();
    if (e) {
      this._errors = [{
        object_kind: this._draft.kind,
        object_id: U(this._draft.kind, this._draft.payload),
        field_path: e,
        code: "required",
        params: {}
      }];
      return;
    }
    if (this._draft.question && !this._draft.questionAnswer) {
      this._errors = [{ object_kind: this._draft.kind, object_id: U(
        this._draft.kind,
        this._draft.payload
      ), field_path: "/channels", code: "required", params: {} }];
      return;
    }
    let { kind: t, id: i, payload: a } = this._draft;
    if (this._draft.variantSource && (!this._draft.variantAxis || this._whenChoices()[this._draft.variantAxis] == null)) {
      this._errors = [{
        object_kind: "reaction",
        object_id: a.reaction_id,
        field_path: "/canonical_envelope",
        code: "required",
        params: {}
      }];
      return;
    }
    let o = !!this._draft.goalLabel, s = U(t, a, i);
    if (!s) {
      this._errors = [{ object_kind: t, object_id: s, field_path: null, code: "required", params: {} }];
      return;
    }
    let r = this._draft.current ? G(this._draft.current, "replace", a) : q(t, s, a), d = this._variantSourceEdit(this._draft), l = d ? k(k(this._edits, r), d) : k(this._edits, r);
    try {
      let _ = await this.hass.callWS({
        type: "heima/v3/change_set/validate_edit",
        edit: r,
        change_set: j(this._baseGeneration, l)
      });
      if (this._errors = _.errors, _.errors.length) return;
      this._edits = l;
      let h = this._draft.changeGroupId;
      if (this._rememberGoalEdit(r), this._recordChangeGroup(
        h,
        d ? [r, d] : [r],
        { draft: structuredClone(this._draft) }
      ), this._preview = null, this._operationId = null, this._changeError = null, this._validationUnavailable = !1, t === "reaction" && (this._deviceFlow = null), this._deviceFlow && this._draft.deviceFlow === !0) {
        this._finishDeviceFlow(a);
        return;
      }
      if (this._producerFlow?.step === "sensor") {
        this._producerFlow.requirement.fusion && this._draft.templateChoice !== "layer2.boolean_state" ? this._startFusionProducer({
          fact_type: a.fact_type,
          where: a.where,
          unit: a.unit
        }) : this._finishProducerFlow({
          produces: a.fact_type,
          where: a.where,
          display_name: a.display_name,
          unit: a.unit
        });
        return;
      }
      if (this._producerFlow?.step === "fusion") {
        this._finishProducerFlow(a);
        return;
      }
      let u = this._draft, [p, ...f] = this._draft.suggestionQueue || [];
      if (this._draft = null, o) {
        let m = u.changeGroupId;
        this._changeGroups = this._changeGroups.map((b) => b.id === m ? { ...b, addedToChanges: !0, draft: structuredClone(u) } : b), this._openGoalDraft = null;
      }
      p && (this._startSuggestion(p), this._draft = { ...this._draft, suggestionQueue: f }), this.requestUpdate(), o && !p && !(this._setupActive && this._setupStep === "goals") && (this._nestedStack = [], this._syncNestedFlows(), this._openChanges(H("/heima/automations")));
    } catch {
      this._validationUnavailable = !0;
    }
  }
  _startProducerFlow(e, t) {
    this._pushNested({
      type: "producer",
      consumer: this._draft,
      path: e,
      requirement: t,
      step: "input",
      showAll: !1
    }), this._draft = null, this._errors = [], this.hass.callWS({ type: "config/entity_registry/list" }).then((i) => {
      this._producerFlow?.step === "input" && (this._producerEntities = i);
    }).catch(() => {
      this._producerEntities = [];
    });
  }
  _suggestionSlot(e) {
    return (this._formSchemas.sensor?.templates || []).find((t) => t.template_id === e.template_id)?.slot ?? null;
  }
  _producerTemplates() {
    let e = this._producerFlow?.requirement, t = e?.fusion?.input_slots || (e?.slot ? [e.slot] : []);
    return (this._formSchemas.sensor?.templates || []).filter((i) => t.includes(i.slot) || e?.value_contract?.kind === "boolean" && e?.fact_type != null && i.template_id === "layer2.boolean_state");
  }
  _producerInputs() {
    let e = this._producerTemplates(), t = (this._items.sensor || []).map((a) => ({
      id: a.object_id,
      definition: a.definition
    })), i = this._edits.filter((a) => a.operation === "add" && a.object_kind === "sensor").map((a) => ({ id: a.object_id, definition: a.payload }));
    return [...t, ...i].filter((a) => e.some((o) => {
      if (o.template_id.startsWith("layer2.attribute.")) {
        let s = a.definition?.binding;
        return s?.kind === "attribute_read_binding" && o.picker?.domains?.includes(s.entity_id?.split(".")[0]) && s.attribute === o.template_id.split(".").at(-1);
      }
      return (o.picker?.device_classes || []).includes(a.definition?.expected_device_class);
    }));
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
      let a = t[i], o = a instanceof Set ? [...a] : a;
      if (Array.isArray(o) && o.length && o.every((s) => typeof s == "string" && s.includes(".")))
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
    })), a = this._edits.filter((o) => o.object_kind === "actuator" && o.operation === "add").map((o) => ({ id: o.object_id, definition: o.payload }));
    return [...i, ...a].filter((o) => o.id !== this._draft.id && o.definition?.entity_id && (t?.includes(o.definition.entity_id) || this._groupMembers(o.definition.entity_id)?.includes(e))).map((o) => o.definition.display_name || o.id);
  }
  _createProducerSensor(e) {
    let t = this._producerEntities.find((a) => a.entity_id === e) || { entity_id: e }, i = this._producerTemplateFor(t);
    if (i)
      return this._replaceNested({ ...this._producerFlow, step: "sensor" }), this._startDraft("sensor"), this._chooseTemplate(i.template_id), this._prefillTemplateEntity(e);
  }
  _startFusionProducer(e) {
    let t = this._producerFlow, i = t.requirement, a = this._formSchemas.fusion_rule, o = de(a);
    o.strategy = {
      kind: "formula_strategy",
      formula_id: i.fusion.strategy_id,
      configuration: {
        ...i.fusion.parameters,
        source_unit: e.unit,
        entry_threshold: null,
        exit_threshold: null
      }
    }, o.where = structuredClone(e.where);
    let s = this._fusionProducerPrefill(e.where);
    o.produces = s.produces, o.inputs = [
      {
        fact_type: e.fact_type,
        where: structuredClone(e.where),
        previous_cycle: !1
      },
      { fact_type: o.produces, where: structuredClone(o.where), previous_cycle: !0 }
    ], o.fusion_id = s.fusion_id, this._pushNested({
      ...t,
      step: "fusion",
      input: e,
      parentDraft: this._draft,
      headingConsumer: this._draft?.kind === "sensor" ? this._draft : null
    }), this._draft = {
      kind: "fusion_rule",
      id: "",
      payload: o,
      schema: a,
      requiredDecisions: [
        ...o.fusion_id ? [] : ["/fusion_id"],
        ...o.produces ? [] : ["/produces"],
        "/strategy/configuration/entry_threshold",
        "/strategy/configuration/exit_threshold"
      ],
      decisionBaseline: structuredClone(o),
      idEdited: !1,
      producesEdited: !1
    }, this._errors = [], this._revealDraft();
  }
  _fusionProducerPrefill(e) {
    let t = this._producerFlow, i = t.requirement, a = t.path || "", o = t.consumer || this._draft, s = o?.goalLabel && a.startsWith("/bindings/") ? o.conditionsProfile : o?.payload, r = a.match(/^\/bindings\/(\d+)\//), d = i.fact_type?.split(".").at(-1) || (r ? s?.bindings?.[Number(r[1])]?.capability?.capability_id : null), l = e?.scope, _ = l === "room" ? e.room_id : l === "zone" ? e.zone_id : l === "casa" ? "outdoor" : null;
    if (!d || !_) return { fusion_id: "", produces: i.fact_type || "" };
    let h = `${_}_${d}`, u = I(h, this._takenSuggestionIds("fusion_rule")), p = i.fact_type || `${l === "room" ? "room_signal" : l === "zone" ? "zone_signal" : "external"}.${d}.${u}`;
    return { fusion_id: u, produces: p };
  }
  _finishProducerFlow(e) {
    let { consumer: t, path: i } = this._producerFlow;
    if (i === "/canonical_envelope") {
      this._popNested(), this._producerFlow && this._popNested(), this._draft = t, this._addedToConsumer = this._t(
        "added_to_consumer",
        { object: e.display_name || e.produces }
      ), this._errors = [], this._validateDraft();
      return;
    }
    let a = t.goalLabel && i.startsWith("/bindings/"), o = w(
      a ? t.conditionsProfile : t.payload,
      i,
      e.produces
    );
    o = w(o, i.replace(/\/fact_type$/, "/where"), e.where), this._producerFlow.requirement.value_contract?.kind === "numeric" && (o = w(o, i.replace(/\/fact_type$/, "/unit"), e.unit)), this._popNested(), this._producerFlow && this._popNested(), this._draft = a ? { ...t, conditionsProfile: o } : { ...t, payload: o }, t.goalLabel && !a && (this._goalStep += 1), a && (this._openGoalDraft = this._draft), this._addedToConsumer = this._t(
      "added_to_consumer",
      { object: e.display_name || e.produces }
    ), this._errors = [], a || this._validateDraft();
  }
  _cancelProducerFlow() {
    if (!this._producerFlow) return;
    let e = this._producerFlow;
    this._draft = e.step === "fusion" && e.parentDraft ? e.parentDraft : e.consumer, this._popNested(), this._addedToConsumer = null, this._errors = [], this._validateDraft();
  }
  async _stageGroupCreate() {
    this._draftGroupId();
    let e = this._draft, { payload: t, groupBaseId: i, memberNames: a } = e, o = !!e.goalLabel;
    if (!i || !t.group_label) {
      this._errors = [{
        object_kind: "reaction",
        object_id: "",
        field_path: i ? "/group_label" : "/reaction_id",
        code: "required",
        params: {}
      }];
      return;
    }
    let s = (l) => L(
      { reference: "actuator" },
      l,
      "",
      this._items,
      this._edits,
      () => l,
      this.hass?.locale?.language || "en",
      (_, h) => this._objectName(_, h, l)
    ), r = di(
      t,
      i,
      this._takenSuggestionIds("reaction"),
      s,
      a
    ), d = this._edits;
    this._validationUnavailable = !1;
    try {
      for (let l of r) {
        d = k(d, l);
        let _ = await this.hass.callWS({
          type: "heima/v3/change_set/validate_edit",
          edit: l,
          change_set: j(this._baseGeneration, d)
        });
        if (_.errors.length) {
          this._errors = _.errors;
          return;
        }
      }
      if (this._edits = d, this._recordChangeGroup(e.changeGroupId, r, { section: "automations" }), this._preview = null, this._operationId = null, this._changeError = null, this._draft = null, o) {
        let l = e.changeGroupId;
        this._changeGroups = this._changeGroups.map((_) => _.id === l ? { ..._, addedToChanges: !0, draft: structuredClone(e) } : _), this._openGoalDraft = null;
      }
      this._errors = [], this.requestUpdate(), o && !(this._setupActive && this._setupStep === "goals") && (this._nestedStack = [], this._syncNestedFlows(), this._openChanges(H("/heima/automations")));
    } catch {
      this._validationUnavailable = !0;
    }
  }
  async _stageReactionRename() {
    if (this._address.type !== "reaction" || !this._selected) return;
    let e = _e(this._selected, this._renameName);
    e.payload.group_label = this._renameGroup || null;
    let t = k(this._edits, e);
    this._validationUnavailable = !1;
    try {
      let i = await this.hass.callWS({
        type: "heima/v3/change_set/validate_edit",
        edit: e,
        change_set: j(this._baseGeneration, t)
      });
      if (this._errors = i.errors, i.errors.length) return;
      this._edits = t;
      let a = this._changeGroups.find((o) => o.type === "object" && o.objectKind === "reaction" && o.objectId === this._selected.object_id) || { id: this._newChangeGroup("object", {
        objectKind: "reaction",
        objectId: this._selected.object_id,
        section: "automations"
      }) };
      this._recordChangeGroup(a.id, [e], {
        objectKind: "reaction",
        objectId: this._selected.object_id,
        section: "automations"
      }), this._preview = null, this._operationId = null, this._changeError = null, this.requestUpdate();
    } catch {
      this._validationUnavailable = !0;
    }
  }
  async _stageGroupRename(e) {
    let t = e.members.map((o) => (this._items.reaction || []).find((s) => s.object_id === o.reaction_id));
    if (t.some((o) => !o)) return;
    let i = ci(t, this._groupLabels[e.key] ?? e.label), a = this._edits;
    try {
      for (let s of i) {
        a = k(a, s);
        let r = await this.hass.callWS({
          type: "heima/v3/change_set/validate_edit",
          edit: s,
          change_set: j(this._baseGeneration, a)
        });
        if (r.errors.length) {
          this._errors = r.errors;
          return;
        }
      }
      this._edits = a;
      let o = this._changeGroups.find((s) => s.type === "reaction_group" && s.groupKey === e.key)?.id || this._newChangeGroup("reaction_group", {
        groupKey: e.key,
        objectKind: "reaction",
        objectId: e.members[0]?.reaction_id,
        section: "automations",
        label: e.label
      });
      this._recordChangeGroup(o, i, {
        groupKey: e.key,
        objectKind: "reaction",
        objectId: e.members[0]?.reaction_id,
        section: "automations",
        label: e.label
      }), this._preview = null, this._operationId = null, this._changeError = null, this._errors = [], this.requestUpdate();
    } catch {
      this._validationUnavailable = !0;
    }
  }
  async _stageGroupField(e, t, i) {
    let a = e.members.map((r) => (this._items.reaction || []).find((d) => d.object_id === r.reaction_id));
    if (a.some((r) => !r) || !ut(a, this._edits)?.some((r) => r.path === t && r.editableMemberIds.length)) return;
    let o = hi(a, this._edits, t, i), s = this._edits;
    this._validationUnavailable = !1;
    try {
      for (let d of o) {
        s = k(s, d);
        let l = await this.hass.callWS({
          type: "heima/v3/change_set/validate_edit",
          edit: d,
          change_set: j(this._baseGeneration, s)
        });
        if (l.errors.length) {
          this._errors = l.errors;
          return;
        }
      }
      this._edits = s;
      let r = this._changeGroups.find((d) => d.type === "reaction_group" && d.groupKey === e.key)?.id || this._newChangeGroup("reaction_group", {
        groupKey: e.key,
        objectKind: "reaction",
        objectId: e.members[0]?.reaction_id,
        section: "automations",
        label: e.label
      });
      this._recordChangeGroup(r, o, {
        groupKey: e.key,
        objectKind: "reaction",
        objectId: e.members[0]?.reaction_id,
        section: "automations",
        label: e.label
      }), this._preview = null, this._operationId = null, this._changeError = null, this._errors = [], this.requestUpdate();
    } catch {
      this._validationUnavailable = !0;
    }
  }
  async _stageRemove(e = this._selected) {
    if (!e) return;
    let t = e.derivation_key, i = t ? {
      owner_layer: "layer2",
      object_kind: "derivation_exclusion",
      object_id: `${t.source}:${t.source_id}`,
      operation: "add",
      expected_fingerprint: null,
      payload: { key: t }
    } : G(e, "remove"), a = t ? (this._items.reconciliation_hold || []).find((r) => r.object_id === `${e.object_kind}:${e.object_id}`) : null, o = a ? [i, G(a, "remove")] : [i], s = o.reduce((r, d) => k(r, d), this._edits);
    this._validationUnavailable = !1;
    try {
      let r = await this.hass.callWS({
        type: "heima/v3/change_set/validate_edit",
        edit: i,
        change_set: j(this._baseGeneration, s)
      });
      if (this._errors = r.errors, r.errors.length) return;
      this._edits = s;
      let d = this._newChangeGroup("remove", {
        objectKind: i.object_kind,
        objectId: i.object_id,
        section: this._address.section
      });
      this._recordChangeGroup(d, o), this._preview = null, this._operationId = null, this._changeError = null, this.requestUpdate();
    } catch {
      this._validationUnavailable = !0;
    }
  }
  async _restoreExclusion(e) {
    let t = G(e, "remove"), i = k(this._edits, t);
    this._validationUnavailable = !1;
    try {
      let a = await this.hass.callWS({
        type: "heima/v3/change_set/validate_edit",
        edit: t,
        change_set: j(this._baseGeneration, i)
      });
      if (this._errors = a.errors, a.errors.length) return;
      this._edits = i;
      let o = this._newChangeGroup("remove", {
        objectKind: t.object_kind,
        objectId: t.object_id,
        section: "house"
      });
      this._recordChangeGroup(o, [t]), this._preview = null, this._operationId = null, this._changeError = null, this.requestUpdate();
    } catch {
      this._validationUnavailable = !0;
    }
  }
  _discardEdit(e) {
    this._edits = Pe(this._edits, e), this._conflicts = (this._conflicts || []).filter((t) => t.edit !== e), this._conflicts.length || (this._changeError = null), this._preview = null, this._operationId = null, this.requestUpdate(), this._address?.section === "changes" && this._edits.length && this._previewChanges();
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
    let i = this._descriptors.find((s) => s.reaction_descriptor_id === e.payload?.reaction_descriptor_id) || null, a = this._changeGroups?.find((s) => (s.editKeys || []).includes(C(e))), o = {
      kind: e.object_kind,
      id: e.object_id,
      payload: structuredClone(e.payload),
      descriptor: i,
      schema: t
    };
    a && (o.changeGroupId = a.id), this._discardEdit(e), this._address?.section === "changes" && this._navigate(a?.section || this._sectionForKind(e.object_kind)), this._draft = o, this._revealDraft(), this._loadDraftNeed();
  }
  async _previewChanges() {
    if (!(!this._edits.length || this._busyChange)) {
      this._busyChange = !0, this._changeError = null, this._preview = null;
      try {
        for (; this._edits.length; ) {
          let e = structuredClone(this._edits), t = JSON.stringify(e), i = await this.hass.callWS({
            type: "heima/v3/change_set/preview",
            change_set: j(this._baseGeneration, e)
          }), a = await this.hass.callWS({ type: "heima/v3/objects/list", object_kind: "reaction" });
          if (a.composed_generation_id !== this._baseGeneration)
            throw Object.assign(new Error("Reaction list changed since the preview"), { code: "conflict" });
          if (this._reactionItems = a.objects, JSON.stringify(this._edits) === t) {
            this._preview = i, this._lastPreviewWarnings = i.warnings || [];
            break;
          }
        }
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
        let t = this._changeGroups.find((o) => o.type === "adoptions")?.id || this._newChangeGroup("adoptions", { section: "automations" }), i = [], a = await Promise.all(e.map((o) => this.hass.callWS({ type: "heima/v3/objects/get", object_kind: "reaction", object_id: o })));
        if (a.some((o) => o.composed_generation_id !== this._baseGeneration || !o.object))
          throw new Error("Reaction changed since the preview");
        for (let o of a) {
          let s = G(o.object, "replace", o.object.definition);
          this._edits = k(this._edits, s), i.push(s);
        }
        this._recordChangeGroup(t, i, {
          rowEdits: i.map(C),
          section: "automations"
        }), this._preview = null, this._operationId = null, this._busyChange = !1, await this._previewChanges();
      } catch {
        this._changeError = "adopt_failed";
      } finally {
        this._busyChange = !1, this.requestUpdate();
      }
    }
  }
  async _rebaseChanges() {
    try {
      let e = [...new Set(this._edits.map((r) => r.object_kind))], t = await Promise.all(e.map((r) => this.hass.callWS({ type: "heima/v3/objects/list", object_kind: r }))), i = st(t), a = Object.fromEntries(e.map((r, d) => [r, t[d].objects])), { edits: o, conflicts: s } = Yt(this._edits, a);
      this._edits = o, this._conflicts = s, this._baseGeneration = i, this._preview = null, this._operationId = null, s.length ? this._changeError = "resolve_conflicts" : (this._changeError = null, this._busyChange = !1, await this._previewChanges()), this.requestUpdate();
    } catch {
      this._changeError = "rebase_failed";
    }
  }
  async _applyChanges() {
    if (!rt(this._preview) || this._conflicts.length || this._busyChange) return;
    this._busyChange = !0, this._changeError = null, this._operationId = Zt(this._operationId);
    let e = !!this._openGoalDraft;
    try {
      await this.hass.callWS({
        type: "heima/v3/change_set/apply",
        change_set: j(this._baseGeneration, this._edits),
        impact_fingerprint: Jt(this._preview),
        operation_id: this._operationId
      }), this._edits = [], this._changeGroups = [], this._changeKeptEdits = [], this._openGoalDraft = null, this._draft?.goalLabel && (this._draft = null), this._preview = null, this._conflicts = [], this._operationId = null;
      let t = this._changesReturnAddress;
      this._changesReturnAddress = null, this._navigate(
        t?.section || "overview",
        t?.type,
        t?.id,
        { room: t?.room, step: t?.step },
        { loadReads: !1 }
      ), this._showToast(), e && (this._toast = this._t("goal_apply_draft_notice")), await this._loadSession(), await this._loadObjects(), await this._loadSetupProgress(), await this._loadPanelReads();
    } catch (t) {
      this._changeError = t.code === "conflict" ? "base_changed" : "apply_failed", t.code === "conflict" && await this._rebaseChanges();
    } finally {
      this._busyChange = !1, this.requestUpdate();
    }
  }
  _renderChangesLink() {
    return this._edits.length ? c`<ha-button class="change-summary" @click=${() => this._openChanges()}>
      ${this._t("review_changes", { count: this._edits.length })}</ha-button>` : "";
  }
  _changeVerb(e) {
    return e === "add" ? this._t("new_change") : e === "remove" ? this._t("remove_change") : this._t("change_change");
  }
  _effectiveEditName(e) {
    let t = (this._items?.[e.object_kind] || []).find((a) => a.object_id === e.object_id), i = this._objectName(e.object_kind, e.payload || t?.definition, "");
    return i || "";
  }
  _warningReactionName(e) {
    let t = this._edits.find((a) => a.object_kind === "reaction" && a.object_id === e);
    if (t) return this._effectiveEditName(t) || e;
    let i = (this._items?.reaction || []).find((a) => a.object_id === e);
    return this._objectName("reaction", i?.definition, "") || e;
  }
  _schemaFieldFor(e, t) {
    let i = this._formSchemas?.[e]?.fields || [], a = t.split("/").filter(Boolean), o = a.at(-1), s = /^\d+$/.test(o || "");
    s && (o = a.at(-2));
    let r = (l) => (l || []).flatMap((_) => [
      _,
      ...r(_.item_fields),
      ...r(_.variants?.flatMap((h) => h.fields || []))
    ]), d = r(i).find((l) => l.field_path?.split("/").filter(Boolean).at(-1) === o);
    return s && d?.widget === "list" && (d.item_fields?.find((l) => l.field_path === "") || d.item_fields?.[0]) || d;
  }
  _changeFieldLabel(e) {
    let t = e.split("/").filter(Boolean), i = t.at(-1);
    return /^\d+$/.test(i || "") && (i = t.at(-2)), this._t(`field.${i || ""}`);
  }
  _changeValue(e, t, i) {
    if (i == null) return this._t("empty_value");
    let a = this._schemaFieldFor(e, t);
    if (a?.widget === "location" || t.endsWith("/where") || t.endsWith("/subject"))
      return Ae(
        i,
        (o, s) => this._objectName(
          o,
          (this._items[o] || []).find((r) => r.object_id === s)?.definition,
          s
        ),
        (o) => this._t(o),
        this.hass?.locale?.language || "en"
      );
    if (Array.isArray(i)) return i.map((o, s) => this._changeValue(e, `${t}/${s}`, o)).join(", ");
    if (typeof i == "object")
      return Object.entries(i).map(([s, r]) => `${this._t(`field.${s}`)}: ${this._changeValue(e, `${t}/${s}`, r)}`).join(", ");
    if (e === "reaction") {
      let o = t.split("/").filter(Boolean).at(-1), s = this._reactionValueLabel(o, i);
      if (s !== void 0) return s;
    }
    if (a?.widget === "choice") {
      if (a.reference) return L(
        a,
        i,
        t.split("/").filter(Boolean).at(-1),
        this._items,
        this._edits,
        (r) => this._t(r),
        this.hass?.locale?.language || "en",
        (r, d) => this._objectName(r, d, "")
      );
      let o = a.choices || [], s = o.findIndex((r, d) => r === i || a.choice_values?.[d]?.[""] === i);
      if (s >= 0) return this._t(`choice.${t.split("/").filter(Boolean).at(-1)}.${i}`) || this._t(o[s]) || String(i);
    }
    return typeof i == "boolean" ? this._t(i ? "yes" : "no") : String(i);
  }
  _reactionValueLabel(e, t) {
    let i = {
      actuator_id: "actuator",
      guard_profile_id: "guard_profile",
      sensor_id: "sensor",
      room_id: "room",
      zone_id: "zone"
    }[e];
    if (i) {
      let a = S(i, this._items, this._edits).find((o) => o.id === t);
      return this._objectName(i, a?.definition, this._t(`kind.${i}`));
    }
    if (e === "action_intent") return this._t(`action_intent.${t}`) || t;
  }
  _leafValueRows(e, t, i = "") {
    return t && typeof t == "object" && !Array.isArray(t) ? Object.entries(t).flatMap(([a, o]) => this._leafValueRows(e, o, `${i}/${a}`)) : Array.isArray(t) ? t.flatMap((a, o) => this._leafValueRows(e, a, `${i}/${o}`)) : [{
      path: i,
      label: this._changeFieldLabel(i) || this._t(`kind.${e}`),
      value: this._changeValue(e, i, t)
    }];
  }
  _conflictRows(e, t) {
    if (!t) return [];
    let i = new Map(this._leafValueRows(e.object_kind, t.definition).map((o) => [o.path, o])), a = new Map(this._leafValueRows(e.object_kind, e.payload).map((o) => [o.path, o]));
    return [.../* @__PURE__ */ new Set([...i.keys(), ...a.keys()])].filter((o) => i.get(o)?.value !== a.get(o)?.value).map((o) => ({
      label: this._changeFieldLabel(o),
      current: i.get(o)?.value ?? this._t("empty_value"),
      edited: a.get(o)?.value ?? this._t("empty_value")
    }));
  }
  _renderChangeSetPage() {
    let e = this._validationUnavailable ? c`<p role="alert">${this._t("validation_unavailable")}</p>` : "";
    if (!this._edits.length) return c`<div class="empty">${e}
      <p>${this._t("no_staged_changes")}</p></div>`;
    let t = this._preview, i = (this._changeGroups || []).map((a) => ({
      ...a,
      edits: lt(this._edits, a)
    })).filter((a) => a.edits.length);
    return c`<section class="change-set" aria-label=${this._t("change_set")}>
      ${e}
      ${this._goalPrompt ? this._renderGoalPrompt() : ""}
      ${this._openGoalDraft ? c`<p role="status">${this._t("goal_apply_draft_warning")}</p>` : ""}
      ${this._changeKeptEdits?.length ? c`<p role="status">${this._t(
      "change_kept_edits",
      { names: this._changeKeptEdits.join(", ") }
    )}</p>` : ""}
      <div class="change-groups">${i.map((a) => {
      let o = a.type === "goal" ? this._t("change_group_goal", { name: a.draft?.goalLabel || this._t("kind.reaction") }) : a.type === "adoptions" ? this._t("change_group_adoptions") : a.type === "reaction_group" ? this._t("change_group_reaction", { name: a.label || this._effectiveEditName(a.edits[0]) }) : a.type === "remove" ? this._t("change_group_remove") : a.type === "batch" ? this._t("change_group_batch") : this._t("change_group_object", { name: this._effectiveEditName(a.edits[0]) }), s = a.edits.map((r) => {
        let d = (t?.changes || []).find((l) => l.object_kind === r.object_kind && l.object_id === r.object_id);
        return c`<li class="row">
          <span class="nm">${this._changeVerb(r.operation)} ${this._t(`kind.${r.object_kind}`)}${this._effectiveEditName(r) ? ` ${this._effectiveEditName(r)}` : ""}</span>
          ${r.operation === "replace" ? c`<ul class="change-fields">${(d?.fields || []).map((l) => c`<li>${this._changeFieldLabel(l.field_path)}:
              ${this._changeValue(r.object_kind, l.field_path, l.old)} →
              ${this._changeValue(r.object_kind, l.field_path, l.new)}</li>`)}</ul>
            ${d && !d.fields?.length ? c`<p class="hint">${this._t("preview_no_field_change")}</p>` : ""}` : ""}
          ${a.type === "batch" || a.type === "adoptions" ? c`<ha-button
            @click=${() => this._reopenChangeGroup({ ...a, editKeys: [C(r)] })}
            >${this._t("reopen_change")}</ha-button>` : ""}
        </li>`;
      });
      return c`<article class="change-group"><h3>${o}</h3><ul class="rows">${s}</ul>
          <div class="actions">
            ${a.type !== "batch" && a.type !== "adoptions" ? c`<ha-button
              @click=${() => this._reopenChangeGroup(a)}>${this._t("reopen_change")}</ha-button>` : ""}
            <ha-button @click=${() => this._discardChangeGroup(a)}>${this._t("discard_change")}</ha-button>
          </div></article>`;
    })}</div>
      ${this._changeError ? c`<p role="alert">${this._t(this._changeError)}</p>` : ""}
      ${(this._conflicts || []).map(({ edit: a, current: o }) => c`<section class="change-conflict" role="alert">
        <h3>${this._t("edit_conflict", {
      kind: this._t(`kind.${a.object_kind}`),
      name: this._effectiveEditName(a)
    })}</h3>
        ${o ? c`<ul>${this._conflictRows(a, o).map((s) => c`<li>
          ${s.label}: ${this._t("current_value", { value: s.current })} ·
          ${this._t("edited_value", { value: s.edited })}</li>`)}</ul>` : c`<p>${this._t("object_removed")}</p>`}
        ${a.operation === "add" ? c`<ha-button @click=${() => this._editStagedAdd(a)}>${this._t("reopen_change")}</ha-button>` : ""}
        <ha-button @click=${() => this._discardEdit(a)}>${this._t("discard_change")}</ha-button></section>`)}
      ${t ? c`<div class="preview">
        <section><h3>${this._t("house_effects")}</h3>
          ${(t.warnings || []).map((a) => c`<p class="banner">
            ${this._t("reaction_overlap_warning", {
      name: this._warningReactionName(a.object_id),
      other: this._warningReactionName(a.params.reference_id)
    })}
            <ha-button @click=${() => this._navigate("automations", "reaction", a.object_id)}
              >${this._warningReactionName(a.object_id)}</ha-button>
            <ha-button @click=${() => this._navigate("automations", "reaction", a.params.reference_id)}
              >${this._warningReactionName(a.params.reference_id)}</ha-button></p>`)}
          ${this._edits.filter((a) => a.object_kind === "reaction" && a.operation === "replace").map((a) => c`<p>${this._t("reaction_adopted_trial", { name: this._effectiveEditName(a) })}</p>`)}
          ${t.impact?.entries.length ? c`${(() => {
      let a = Xt(t.impact.entries, this._reactionItems);
      return c`${t.impact.entries.map((o) => {
        let s = a.includes(o.consumer_id);
        return c`<p>${this._t(s ? `impact.${o.classification}_reaction` : `impact.${o.classification}`, { id: o.consumer_id })}
                ${s ? c`<ha-button ?disabled=${this._busyChange}
                  @click=${() => this._adoptReactions([o.consumer_id])}>${this._t("adopt_change")}</ha-button>` : ""}
                <ha-button @click=${() => this._navigate(o.layer === "layer5" ? "automations" : "devices")}
                  >${this._t("open_related")}</ha-button></p>`;
      })}${a.length ? c`<ha-button ?disabled=${this._busyChange}
              @click=${() => this._adoptReactions(a)}>${this._t("adopt_all")}</ha-button>` : ""}`;
    })()}` : (t.warnings || []).length ? "" : c`<p class="hint">${this._t("no_effects")}</p>`}</section>
        <section><h3>${this._t("blocking_errors")}</h3>
          ${t.errors.length ? t.errors.map((a) => c`<p role="alert">
            ${a.params?.reference_kind === "household_consent_authority" ? c`${this._t("remove_consent_authority_first", { id: a.object_id })}
                <ha-button @click=${() => this._navigate("people")}>${this._t("open_related")}</ha-button>` : c`${this._errorObject(a)} ${this._errorText(a)}`}</p>`) : c`<p class="ok-item">${this._t("no_errors")}</p>`}</section>
        <div class="actions"><ha-button class="outlined" ?disabled=${this._busyChange}
          @click=${() => this._discardAllChanges()}>${this._t("discard_all")}</ha-button>
          <ha-button class="primary" ?disabled=${this._busyChange || !rt(t) || !!(this._conflicts || []).length} @click=${() => this._applyChanges()}>${this._t("apply_changes")}</ha-button></div>
      </div>` : c`<p class="hint">${this._t("loading")}</p>`}
    </section>`;
  }
  // The object whose form shows the errors; others keep their own reference (Layer 8 §6.3).
  _errorOwner() {
    if (this._draft) {
      let { kind: e, id: t, payload: i } = this._draft;
      return { kind: e, id: U(e, i, t) };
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
    return this._draft ? !this._draft.saveAttempted && !(this._draft.touchedPaths || []).some((t) => t === e || e.startsWith(`${t}/`) || t.startsWith(`${e}/`)) ? [] : nt(this._errors, e, this._errorOwner()).map((t) => {
      if (t.code !== "invalid_type") return t;
      let i = e.slice(1).split("/").reduce((a, o) => a?.[o], this._draft.payload);
      return i === null || i === "" || i === void 0 ? { ...t, code: "required" } : t;
    }) : nt(this._errors, e, this._errorOwner());
  }
  _renderErrors(e) {
    return this._visibleFieldErrors(e).map((t) => this._renderError(t));
  }
  _producerRequirementCard(e, t, i) {
    if (!this._visibleFieldErrors(e).some((l) => l.code === "unknown_reference")) return "";
    let { kind: a, id: o } = this._errorOwner(), s = L(
      { reference: a },
      o,
      "",
      this._items,
      this._edits,
      (l) => this._t(l),
      this.hass?.locale?.language || "en",
      (l, _) => this._objectName(l, _, o)
    ), r = t.fact_type || (t.slot ? `slot.${t.slot}` : i), d = { source: "producer_requirement", source_id: `${a}:${o}:${e}` };
    return c`<div class="suggestion producer-requirement" data-source=${d.source}
      data-source-id=${d.source_id}>
      <p>${r} · ${s}</p>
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
    let a = e.startsWith("/bindings/") && this._draft?.goalLabel, o = a ? this._draft.conditionsProfile : this._draft.payload, s;
    if (i.choice_values) {
      let r = i.choices.indexOf(t), d = i.choice_values[r];
      if (s = o, i.field_path === "") {
        let l = o;
        for (let _ of e.slice(1).split("/"))
          l = l?.[_.replaceAll("~1", "/").replaceAll("~0", "~")];
        l === null && (s = w(s, e, {}));
      }
      for (let [l, _] of Object.entries(d || {}))
        s = w(s, `${e}${l}`, _);
    } else i.widget === "number" ? s = w(o, e, t === "" ? null : Number(t)) : i.widget === "boolean" ? s = w(o, e, t === "" ? null : t === "true") : s = w(o, e, t);
    if (e.endsWith("/canonical_binding/fact_type") && e.startsWith("/bindings/")) {
      let r = e.replace(/\/fact_type$/, ""), d = e.slice(1).split("/");
      if (o?.bindings?.[Number(d[1])]?.canonical_binding?.kind === "reading") {
        let h = [
          ...(this._items.sensor || []).map((u) => u.definition),
          ...this._edits.filter((u) => u.object_kind === "sensor" && u.operation === "add").map((u) => u.payload)
        ].find((u) => u?.fact_type === t && u?.where?.scope === "casa");
        s = w(s, `${r}/unit`, h?.unit_contract?.canonical_unit || h?.unit || null);
      }
    }
    a ? this._setConditionProfile(s) : this._setDraftPayload(e, s);
  }
  _renderSchemaFields(e, t, i = "", a = !1, o = "", s = !1, r = "") {
    let d = (p) => {
      let f = this._schemaPath(i, p.field_path);
      if (/^\/bindings\/\d+\/canonical_binding\/where$/.test(f)) return !0;
      let m = p.field_path.split("/").at(-1), b = f.slice(1).split("/"), g = b.pop(), v = b.reduce(
        ($, z) => $?.[z],
        this._draft?.decisionBaseline
      ), E = v != null && Object.hasOwn(v, g) && (v[g] !== null || !p.required_decision), N = this._draft?.suggestion && this._draft?.decisionBaseline && E;
      return !(this._draft?.deviceFlow && f === "/hold_duration" || p.widget === "variant" && t?.[m]?.scope === "room" || t?.scope === "room" && ["room_id", "scope"].includes(m)) && !ye(this._draft?.requiredDecisions || [], f) && (!!p.advanced || !!N);
    }, _ = e.filter((p) => d(p) === a).map((p) => this._renderSchemaField(
      p,
      t,
      i,
      !1,
      o,
      s,
      r
    )), h = a ? [] : e.filter(d);
    if (!h.length) return _;
    let u = h.some((p) => {
      let f = this._schemaPath(i, p.field_path);
      return this._errors.some((m) => (m.field_path === f || m.field_path?.startsWith(`${f}/`)) && (this._draft?.saveAttempted || (this._draft?.touchedPaths || []).some((b) => b === f || b.startsWith(`${f}/`))));
    });
    return [..._, c`<ha-expansion-panel ?open=${u}><summary>${this._t("advanced")}</summary>
      ${h.map((p) => this._renderSchemaField(
      p,
      t,
      i,
      !0,
      o,
      s,
      r
    ))}</ha-expansion-panel>`];
  }
  _variantDefault(e, t) {
    return e.startsWith("/bindings/") && t?.variant === "opening_security" ? {
      ...structuredClone(t.default),
      canonical_binding: et(this._items, this._edits)
    } : t?.default ?? null;
  }
  _renderSchemaField(e, t, i, a = !1, o = "", s = !1, r = "") {
    let d = this._schemaPath(i, e.field_path), l = e.field_path === "" ? o : this._schemaFieldName(e, i), _ = e.required_decision || ye(this._draft?.requiredDecisions || [], d), h = e.field_path === "" ? t : t?.[l], u = `${this._t(`field.${l}`)}${_ ? ` \xB7 ${this._t("required_field")}` : ""}`, p = this._readonlyPage || Q(
      d,
      this._draft?.current?.object_kind,
      this._draft?.current?.editable_fields
    );
    if (e.widget === "object") return c`<fieldset><legend>${u}</legend>
      ${this._renderErrors(d)}${this._renderSchemaFields(
      e.item_fields || [],
      h || {},
      d,
      !1,
      l,
      !1,
      r
    )}</fieldset>`;
    if (e.widget === "list") {
      let f = Array.isArray(h) ? h : [], m = e.length !== null && e.length !== void 0;
      return c`<fieldset><legend>${u}</legend>${this._renderErrors(d)}
        ${f.map((b, g) => {
        let v = `${d}/${g}`;
        return c`<div class="array-item">${this._renderErrors(v)}
            ${this._renderSchemaFields(e.item_fields || [], b, v, !1, l, !1, r)}
            ${!p && !m ? c`<ha-button @click=${() => this._removeSchemaItem(d, g)}>${this._t("remove_item")}</ha-button>` : ""}
          </div>`;
      })}
        ${!p && !m ? c`<ha-button @click=${() => this._addSchemaItem(d, e.item_fields || [])}>${this._t("add_item")}</ha-button>` : ""}
      </fieldset>`;
    }
    if (e.widget === "map") return c`<fieldset><legend>${u}</legend>${this._renderErrors(d)}
      ${Object.entries(h || {}).map(([f, m]) => {
      let b = `${d}/${f.replaceAll("~", "~0").replaceAll("/", "~1")}`;
      return c`<div class="array-item"><ha-input aria-label=${this._t("map_key")}
          .value=${f} ?readonly=${p} @change=${(g) => this._renameMapKey(d, f, g.target.value)}></ha-input>
          ${this._renderSchemaFields(e.item_fields || [], m, b, !1, l, !0, r)}
          ${p ? "" : c`<ha-button @click=${() => this._removeMapItem(d, f)}>${this._t("remove_item")}</ha-button>`}</div>`;
    })}
      ${p ? "" : c`<ha-button @click=${() => this._addMapItem(d, e.item_fields || [])}>${this._t("add_item")}</ha-button>`}
    </fieldset>`;
    if (e.widget === "variant") {
      let f = Ce(e, h);
      if (!this._readonlyPage && h?.scope === "room" && h.room_id && f?.widget === "object") {
        let g = d === "/where" && this._draft?.kind === "sensor" && [this._draft.suggestion?.template_id, this._draft.templateChoice].some((v) => v?.startsWith("layer2.environmental."));
        return c`<ha-expansion-panel><summary>${this._t(
          "room_summary",
          { room: this._roomName(h.room_id) }
        )} · ${this._t("change_room")}</summary>
          <ha-select .label=${this._t(`field.${l}`)} .value=${f.variant}
            @change=${(v) => this._replaceSchemaValue(
          d,
          e.variants.find((E) => E.variant === v.target.value)?.default ?? null
        )}>
            ${(e.variants || []).map((v) => c`<option value=${v.variant}
              ?selected=${f.variant === v.variant}>${this._t(g && v.variant === "casa" ? "scope.casa.outdoor" : `variant.${l}.${v.variant}`) || this._t(`variant.${v.variant}`)}</option>`)}</ha-select>
          ${g ? c`<p class="hint">${this._t("scope.casa.outdoor.help")}</p>` : ""}
          ${this._renderSchemaFields((f.item_fields || []).filter((v) => !["/zone_id", "/room_ids"].includes(v.field_path)), h, d, !1, l)}
          ${this._renderErrors(d)}</ha-expansion-panel>`;
      }
      let m = d === "/where" && this._draft?.kind === "sensor" && [this._draft.suggestion?.template_id, this._draft.templateChoice].some((g) => g?.startsWith("layer2.environmental.")), b = (g) => m && g === "casa" ? "scope.casa.outdoor" : `variant.${l}.${g}`;
      return c`<fieldset>${s ? "" : c`<legend>${u}</legend>`}
        <ha-select .label=${this._t(`field.${l}`)} .value=${f?.variant || ""} ?disabled=${p}
          @change=${(g) => this._replaceSchemaValue(
        d,
        this._variantDefault(d, e.variants.find((v) => v.variant === g.target.value))
      )}>
          <option value="">${this._t("choose_variant")}</option>${(e.variants || []).map((g) => c`
            <option value=${g.variant} ?selected=${f?.variant === g.variant}>
              ${this._t(b(g.variant)) || this._t(`variant.${g.variant}`)}</option>`)}</ha-select>
        ${m ? c`<p class="hint">${this._t("scope.casa.outdoor.help")}</p>` : ""}
        ${f?.widget === "list" ? this._renderSchemaField({
        ...e,
        widget: "list",
        item_fields: f.item_fields,
        default: f.default
      }, t, i) : ""}
        ${f?.widget === "object" && f.item_fields ? this._renderSchemaFields(
        f.item_fields.filter((g) => !Object.keys(f.match || {}).some((v) => (v.startsWith("/") ? v.slice(1).split("/")[0].replaceAll("~1", "/").replaceAll("~0", "~") : v) === g.field_path.slice(1))),
        h,
        d,
        !1,
        l,
        !1,
        this._t(b(f.variant))
      ) : ""}
        ${f && f.variant !== "null" && !f.item_fields && f.widget !== "object" ? this._renderSchemaScalar(f, h, d, l, _, p, u, !0) : ""}
        ${this._renderErrors(d)}</fieldset>`;
    }
    return this._renderSchemaScalar(
      e,
      h,
      d,
      l,
      _,
      p,
      u,
      s,
      r
    );
  }
  _replaceSchemaValue(e, t) {
    let i = e.startsWith("/bindings/") && this._draft?.goalLabel, a = structuredClone(i ? this._draft.conditionsProfile : this._draft.payload), o = e.slice(1).split("/").map((r) => r.replaceAll("~1", "/").replaceAll("~0", "~")), s = a;
    for (let r of o.slice(0, -1)) s = s[r];
    s[o.at(-1)] = structuredClone(t), i ? this._setConditionProfile(a) : this._setDraftPayload(e, a);
  }
  _renderSchemaScalar(e, t, i, a, o, s, r = this._t(`field.${a}`), d = !1, l = "") {
    let _ = this._t(`field.${a}`);
    if (e.requirement && /^\/bindings\/\d+\/canonical_binding\/fact_type$/.test(i)) {
      let h = this._draft?.goalLabel ? this._draft.conditionsProfile?.bindings?.[Number(i.split("/")[2])]?.canonical_binding?.where : this._draft?.payload?.bindings?.[Number(i.split("/")[2])]?.canonical_binding?.where, u = this._requirementProducers(e.requirement), p = u.find((f) => (f.kind === "sensor" ? f.definition.fact_type : f.definition.produces) === t && this._goalPlaceKey(f.definition.where) === this._goalPlaceKey(h));
      return c`<label>${d ? "" : this._t("field.producer")}<ha-select
        .label=${this._t("field.producer")} .value=${p ? `${p.kind}:${p.id}` : ""}
        ?required=${o} ?disabled=${s}
        @change=${(f) => this._selectRequirementProducer(i, u.find((m) => `${m.kind}:${m.id}` === f.target.value))}>
        <option value=""></option>${u.map((f) => c`<option value=${`${f.kind}:${f.id}`}
          ?selected=${f === p}>${this._objectName(f.kind, f.definition, f.id)}</option>`)}
        </ha-select>${this._renderErrors(i)}</label>${s ? "" : c`<ha-button
          @click=${() => this._startProducerFlow(i, e.requirement)}>${this._t("create_from_ha_entity")}</ha-button>`}
        ${e.requirement && !s ? this._producerRequirementCard(
        i,
        e.requirement,
        l
      ) : ""}`;
    }
    if (this._draft?.templateChoice && (this._draft.kind === "sensor" && i === "/binding/entity_id" || this._draft.kind === "actuator" && i === "/entity_id")) return "";
    if (e.widget === "choice") {
      let h = e.reference ? Lt(e, t, this._items, this._edits) : { choices: e.choices || [], values: e.choice_values, selected: t ?? "" }, u = this.hass?.locale?.language || "en";
      return c`<label>${d ? "" : r}<ha-select .label=${_}
         .value=${h.selected}
        ?required=${o} ?disabled=${s} @change=${(p) => this._setSchemaField(
        i,
        p.target.value,
        { ...e, choices: h.choices, choice_values: h.values }
      )}>
        <option value=""></option>${h.choices.map((p) => c`<option value=${p}
          ?selected=${p === h.selected}>
          ${e.reference ? L(
        e,
        p,
        a,
        this._items || {},
        this._edits || [],
        (f) => this._t(f),
        u,
        (f, m) => this._objectName(f, m, p)
      ) : this._t(`choice.${a}.${p}`) || p}</option>`)}</ha-select>
        ${this._renderErrors(i)}</label>${e.requirement?.fusion && !s ? c`
          <ha-button @click=${() => this._startProducerFlow(i, e.requirement)}
            >${this._t("create_from_ha_entity")}</ha-button>` : ""}
        ${e.requirement && !s ? this._producerRequirementCard(
        i,
        e.requirement,
        l
      ) : ""}`;
    }
    if (e.widget === "ha_picker") {
      let h = e.picker?.registry, u = e.picker || {}, p = (f) => this._setHAPickerField(
        i,
        f.detail?.value ?? f.target.value ?? null,
        h
      );
      return h === "entity" ? c`<label>${d ? "" : r}<ha-entity-picker
        aria-label=${r}
        .hass=${this.hass} .value=${t ?? ""}
        .includeDomains=${u.domains?.length ? u.domains : void 0}
        .includeDeviceClasses=${u.device_classes?.length ? u.device_classes : void 0}
        ?disabled=${s}
        ?required=${o} @value-changed=${p} @change=${p}></ha-entity-picker>
        ${this._renderErrors(i)}</label>` : h === "area" ? c`<label>${d ? "" : r}<ha-area-picker
        aria-label=${r} .hass=${this.hass}
        .value=${t ?? ""} ?disabled=${s} ?required=${o}
        @value-changed=${p} @change=${p}></ha-area-picker>${this._renderErrors(i)}</label>` : h === "device" ? c`<label>${d ? "" : r}<ha-device-picker
        aria-label=${r} .hass=${this.hass}
        .value=${t ?? ""} ?disabled=${s} ?required=${o}
        @value-changed=${p} @change=${p}></ha-device-picker>${this._renderErrors(i)}</label>` : c`<label>${d ? "" : r}<ha-generic-picker
        aria-label=${r} .label=${r} .value=${t ?? ""}
        .getItems=${this._personPickerItems} .valueRenderer=${(f) => this._haPersons.find((m) => m.id === f)?.name || f}
        ?disabled=${s} ?required=${o} @value-changed=${p}>
        </ha-generic-picker>${this._renderErrors(i)}</label>`;
    }
    return e.widget === "boolean" ? c`<label>${d ? "" : r}<ha-select
      .label=${_}  .value=${t === null ? "" : String(t)}
      ?required=${o} ?disabled=${s} @change=${(h) => this._setSchemaField(i, h.target.value, e)}>
      <option value=""></option><option value="true">${this._t("yes")}</option><option value="false">${this._t("no")}</option>
      </ha-select>${this._renderErrors(i)}</label>` : e.widget === "duration" ? c`<label>${d ? "" : r}<ha-input type="number"
      .label=${_}
      .value=${t?.seconds ?? ""} ?readonly=${s} @input=${(h) => this._setField(
      `${i}/seconds`,
      h.target.value === "" ? null : Number(h.target.value)
    )}></ha-input>${this._renderErrors(i)}</label>` : c`<label>${d ? "" : r}<ha-input type=${e.widget === "number" ? "number" : "text"}
      .label=${_}
      .value=${t ?? ""} ?required=${o} ?readonly=${s}
      @input=${(h) => this._setSchemaField(i, h.target.value, e)}></ha-input>${this._renderErrors(i)}</label>`;
  }
  async _setHAPickerField(e, t, i) {
    if (this._setField(e, t), !t) {
      i === "person" && e === "/ha_person_id" && Object.hasOwn(this._draft.payload, "ha_user_id") && this._replaceSchemaValue("/ha_user_id", null), i === "entity" && Object.hasOwn(this._draft.payload, "device_id") && this._replaceSchemaValue("/device_id", null);
      return;
    }
    if (!this.hass) return;
    let a, o;
    try {
      if (i === "person" && e === "/ha_person_id" && Object.hasOwn(this._draft.payload, "ha_user_id")) {
        let r = await this.hass.callWS({ type: "person/list" }), d = [...r.storage || [], ...r.config || []].find((l) => l.id === t);
        a = "/ha_user_id", o = d?.user_id ?? null;
      } else if (i === "entity") {
        let r = await this.hass.callWS({ type: "config/entity_registry/list" });
        Object.hasOwn(this._draft.payload, "device_id") && (a = "/device_id", o = r.find((d) => d.entity_id === t)?.device_id ?? null);
      }
      let s = e.slice(1).split("/").reduce(
        (r, d) => r?.[d],
        this._draft?.payload
      );
      a && s === t && this._replaceSchemaValue(a, o);
    } catch {
      this._validationUnavailable = !0;
    }
  }
  _changeSchemaList(e, t) {
    let i = structuredClone(this._draft.payload), a = i;
    for (let o of e.slice(1).split("/")) a = a[o.replaceAll("~1", "/").replaceAll("~0", "~")];
    t(a), this._draft = { ...this._draft, payload: i }, this._validateDraft();
  }
  _addSchemaItem(e, t) {
    this._changeSchemaList(e, (i) => i.push(le(t)));
  }
  _removeSchemaItem(e, t) {
    this._changeSchemaList(e, (i) => i.splice(t, 1));
  }
  _addMapItem(e, t) {
    let i = structuredClone(this._draft.payload), a = i;
    for (let r of e.slice(1).split("/")) a = a[r.replaceAll("~1", "/").replaceAll("~0", "~")];
    let o = "", s = 2;
    for (; Object.hasOwn(a, o); ) o = `key_${s++}`;
    a[o] = le(t), this._draft = { ...this._draft, payload: i }, this._validateDraft();
  }
  _removeMapItem(e, t) {
    let i = structuredClone(this._draft.payload), a = i;
    for (let o of e.slice(1).split("/")) a = a[o.replaceAll("~1", "/").replaceAll("~0", "~")];
    delete a[t], this._draft = { ...this._draft, payload: i }, this._validateDraft();
  }
  _renameMapKey(e, t, i) {
    if (!i || i === t) return;
    let a = structuredClone(this._draft.payload), o = a;
    for (let s of e.slice(1).split("/")) o = o[s.replaceAll("~1", "/").replaceAll("~0", "~")];
    Object.hasOwn(o, i) || (o[i] = o[t], delete o[t], this._draft = { ...this._draft, payload: a }, this._validateDraft());
  }
  _renderError(e, t = !1) {
    let i = e.field_path && this._draft?.schema?.fields?.find((o) => o.field_path === e.field_path), a = i?.label_key ? this._t(i.label_key) : e.field_path ? this._t(`field.${e.field_path.split("/").filter(Boolean).at(-1)}`) : "";
    return c`<span class="field-error" role="alert">${xe(e, this._errorOwner()) ? c`${this._errorObject(e)} ` : ""}${t && e.field_path ? c`${a}: ` : ""}${this._errorText(e)}
      ${e.code === "out_of_range" && e.params?.min !== void 0 && e.params?.max !== void 0 ? this._t("staging_error.range_bounds", e.params) : ""}</span>`;
  }
  _renderDeviceOffers() {
    let e = this._deviceFlow;
    if (!e || this._draft?.kind !== "reaction") return "";
    let t = this._deviceTemplates(), i = e.kind === "sensor" ? at(
      this._needMatchesDraft(this._draftNeedBinding) ? this._draftNeed : null,
      this._suggestions,
      this._formSchemas.sensor?.templates
    ).suggestions : (() => {
      let o = e.need ? this._goalNeedMember(e.need) : e.path.slice(1).split("/").reduce((s, r) => s?.[r], this._draft.payload);
      return it(
        o,
        this._draft.payload.subject,
        this._draft.descriptor,
        this._suggestions,
        this._formSchemas.actuator?.templates,
        this._items,
        this._edits
      ).suggestions;
    })(), a = e.showAll ? this._deviceEntities.filter((o) => this._deviceTemplateFor(o)) : [];
    return c`<div class="device-offers">
      ${i.map((o) => c`<ha-button @click=${() => this._chooseDeviceSuggestion(o)}
        >${o.definition.display_name || o.key.source_id}</ha-button>`)}
      ${t.map((o) => c`<ha-button @click=${() => this._chooseDeviceTemplate(o.template_id)}
        >${this._t(`template.${o.template_id}`)}</ha-button>`)}
      <label><ha-checkbox aria-label=${this._t("producer_show_all")} .checked=${e.showAll}
        @change=${(o) => this._replaceNested({ ...e, showAll: o.target.checked })}
        ></ha-checkbox>${this._t("producer_show_all")}</label>
      ${e.showAll ? c`<ha-select .label=${this._t("create_from_ha_entity")}
        @change=${(o) => {
      let s = this._deviceEntities.find((d) => d.entity_id === o.target.value), r = s && this._deviceTemplateFor(s);
      r && this._chooseDeviceTemplate(r.template_id, s.entity_id);
    }}><option value=""></option>${a.map((o) => c`<option value=${o.entity_id}
        >${o.name || o.entity_id}</option>`)}</ha-select>` : ""}
      <ha-button @click=${() => this._cancelDeviceFlow()}>${this._t("cancel")}</ha-button>
    </div>`;
  }
  _renderMemberChannel(e) {
    let t = e.split("/"), i = t.slice(0, -1).join("/"), a = t.slice(1, -1).reduce((d, l) => d?.[l], this._draft.payload), o = tt(
      a,
      this._draft.payload.subject,
      this._draft.descriptor,
      this._items,
      this._edits,
      (d) => this._entityName(d)
    ), s = o.findIndex((d) => d.actuator_id === a.actuator_id && d.controlled_channel === a.controlled_channel), r = this._readonlyPage || Q(
      e,
      this._draft?.current?.object_kind,
      this._draft?.current?.editable_fields
    );
    return c`<label>${this._t("field.actuator_channel")}<ha-select
      ?disabled=${r} @change=${(d) => {
      let l = o[Number(d.target.value)];
      if (!l) return;
      let _ = w(this._draft.payload, `${i}/actuator_id`, l.actuator_id);
      _ = w(_, `${i}/controlled_channel`, l.controlled_channel), this._setDraftPayload(i, _);
    }}><option value="-1" ?selected=${s < 0}></option>${o.map((d, l) => c`
        <option value=${String(l)} ?selected=${s === l}>${d.label}</option>`)}</ha-select>
      ${this._renderErrors(e)}${this._renderErrors(`${i}/controlled_channel`)}
      ${this._renderErrors(i)}</label>
      ${r ? "" : c`<ha-button @click=${() => this._startDeviceFlow(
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
    let e = S("room", this._items, this._edits), t = this._draft.sensorBatch, i = this._formSchemas.sensor?.fields?.find((l) => l.field_path === "/where"), a = this._formSchemas.sensor?.fields?.find((l) => l.field_path === "/physical_evidence_admission")?.choices || [], o = this._formSchemas.sensor?.fields?.find((l) => l.field_path === "/physical_evidence_vacancy")?.choices || [], s = Qe(
      t,
      this._takenSuggestionIds("sensor"),
      this._formSchemas.sensor?.templates || []
    ), r = 0, d = (l, _) => this._errors.filter((h) => l.includes(h.object_id) && h.field_path === _).map((h) => c`<span class="field-error" role="alert">${this._errorText(h)}</span>`);
    return c`<h2>${this._t("sensor_batch_title")}</h2>
      ${t.map((l, _) => {
      let h = s.slice(r, r + l.rows.length);
      r += l.rows.length;
      let u = h.map((p) => p.object_id);
      return c`<section class="sensor-batch-section">
        <h3>${this._t(`sensor_batch.${l.kind}`)}</h3>
        ${i?.widget === "variant" ? c`<label>${this._t("field.where")}
          <ha-select .value=${l.where?.scope || ""}
            @change=${(p) => this._setSensorBatchWhere(
        _,
        structuredClone(i.variants.find((f) => f.variant === p.target.value)?.default || null)
      )}>
            ${(i.variants || []).filter((p) => p.variant === "room" || l.kind === "environmental" && p.variant === "casa").map((p) => c`<option value=${p.variant}
              ?selected=${l.where?.scope === p.variant}>${this._t(p.variant === "casa" && l.kind === "environmental" ? "scope.casa.outdoor" : `variant.where.${p.variant}`)}</option>`)}
          </ha-select>${l.where?.scope === "room" ? "" : d(u, "/where")}</label>` : ""}
        ${l.where?.scope === "room" ? c`
        <label>${this._t("field.where")} · ${this._t("required_field")}
          <ha-select .value=${l.where?.room_id || ""} required
            @change=${(p) => this._setSensorBatchWhere(
        _,
        { ...l.where, scope: "room", room_id: p.target.value }
      )}>
            <option value=""></option>${e.map((p) => c`<option value=${p.id}
              ?selected=${p.id === l.where?.room_id}>${p.definition?.display_name || p.id}</option>`)}
          </ha-select>${d(u, "/where")}</label>` : ""}
        <label class="suggestion-decision"><ha-checkbox
          aria-label=${this._t("confirm_decision", { field: this._t("field.where") })} required
          .checked=${l.confirmed} @change=${(p) => {
        let f = structuredClone(this._draft.sensorBatch);
        f[_].confirmed = p.target.checked, this._draft = { ...this._draft, sensorBatch: f };
      }}></ha-checkbox>${this._t("confirm_decision", { field: this._t("field.where") })}</label>
        ${l.rows.map((p, f) => {
        let m = h[f].object_id, b = this._errors.filter((g) => g.object_id === m && ![
          "/where",
          "/fact_type",
          "/physical_evidence_admission",
          "/physical_evidence_vacancy"
        ].includes(g.field_path));
        return c`<div class="sensor-batch-row">
          <strong>${this._suggestionTitle(p.suggestion)}</strong>
          ${b.map((g) => c`<p role="alert">${this._errorText(g)}</p>`)}
          ${l.kind === "evidence" ? c`
            <label>${this._t("sensor_batch.kind")}
              <ha-input type="text" .value=${p.kind} required
                @input=${(g) => this._setSensorBatchKind(_, f, g.target.value)}></ha-input>
              ${d([m], "/fact_type")}</label>
            ${(p.suggestion.required_decisions || []).filter((g) => g !== "/where" && g !== "/physical_evidence_admission" && !(g === "/fact_type" && p.kind !== p.suggestion.definition.fact_type?.split(".")[2])).map((g) => c`
              <label class="suggestion-decision"><ha-checkbox
                aria-label=${this._t("confirm_decision", { field: this._t(`field.${g.split("/").at(-1)}`) })}
                required
                .checked=${p.confirmed.includes(g)} @change=${(v) => {
          let E = structuredClone(this._draft.sensorBatch), N = new Set(E[_].rows[f].confirmed);
          v.target.checked ? N.add(g) : N.delete(g), E[_].rows[f].confirmed = [...N], this._draft = { ...this._draft, sensorBatch: E };
        }}></ha-checkbox>${this._t("confirm_decision", { field: this._t(`field.${g.split("/").at(-1)}`) })}</label>`)}
            <label>${this._t("field.physical_evidence_admission")} · ${this._t("required_field")}
              <ha-select .value=${p.payload.physical_evidence_admission || ""} required
                @change=${(g) => this._setSensorBatchRow(
          _,
          f,
          "physical_evidence_admission",
          g.target.value || null
        )}>
                <option value=""></option>${a.map((g) => c`<option value=${g}
                  ?selected=${g === p.payload.physical_evidence_admission}
                  >${this._t(`choice.physical_evidence_admission.${g}`)}</option>`)}
              </ha-select>${d([m], "/physical_evidence_admission")}</label>
            <label>${this._t("field.physical_evidence_vacancy")}
              <ha-select .value=${p.payload.physical_evidence_vacancy}
                @change=${(g) => this._setSensorBatchRow(
          _,
          f,
          "physical_evidence_vacancy",
          g.target.value
        )}>
                ${o.map((g) => c`<option value=${g}
                  ?selected=${g === p.payload.physical_evidence_vacancy}
                  >${this._t(`choice.physical_evidence_vacancy.${g}`)}</option>`)}
              </ha-select>${d([m], "/physical_evidence_vacancy")}</label>` : ""}
        </div>`;
      })}
      </section>`;
    })}
      ${this._validationUnavailable ? c`<p role="alert">${this._t("validation_unavailable")}</p>` : ""}
      <ha-button class="primary" @click=${() => this._stageSensorBatch()}>${this._t(
      this._nestedStack?.at(-1)?.type === "goal_sensor_batch" ? "add_to_consumer" : "stage_add"
    )}</ha-button>
      <ha-button @click=${() => this._cancelDraft()}>${this._t(
      this._nestedStack?.at(-1)?.type === "goal_sensor_batch" ? "back_to_automation" : "cancel"
    )}</ha-button>`;
  }
  _renderField(e, t, i, a = null, o = !1) {
    if (this._draft?.kind === "reaction" && /^\/canonical_descriptor_configuration\/bundle\/\d+\/actuator_id$/.test(i))
      return this._renderMemberChannel(i);
    if (this._draft?.kind === "reaction" && /^\/canonical_descriptor_configuration\/bundle\/\d+\/controlled_channel$/.test(i))
      return "";
    let s = t;
    o && (t = null);
    let r = !this._draft && this._openGroupKey !== null, d = ye(this._draft?.requiredDecisions || [], i), l = this._t(`field.${e}`), _ = `${l}${d ? ` \xB7 ${this._t("required_field")}` : ""}`, h = this._readonlyPage || Q(
      i,
      this._draft?.current?.object_kind,
      this._draft?.current?.editable_fields
    );
    if (this._readonlyPage && typeof t == "string") {
      let u = this._reactionValueLabel(e, t);
      if (u !== void 0) return c`<label>${_}<ha-input .value=${u}
        readonly></ha-input></label>`;
    }
    if (t?.scope === "room" && t.room_id && (e === "subject" || e === "where")) return c`<ha-expansion-panel>
        <summary>${this._t("room_summary", { room: this._roomName(t.room_id) })}${this._readonlyPage ? "" : ` \xB7 ${this._t("change_room")}`}</summary>
        ${this._renderField("scope", t.scope, `${i}/scope`)}
        ${this._renderField("room_id", t.room_id, `${i}/room_id`)}
        ${this._renderErrors(i)}</ha-expansion-panel>`;
    if (e === "default" && i === "/interpretation/default") return c`<label>${_}
      <ha-select .label=${l}
        .value=${t && typeof t == "object" ? "no_default" : typeof t == "boolean" ? "boolean_default" : "string_default"}
        ?disabled=${h}
        @change=${(u) => this._setField(i, u.target.value)}>
        <option value="no_default">${this._t("kind.no_default")}</option>
        <option value="boolean_default">${this._t("yes_no_default")}</option>
        <option value="string_default">${this._t("text_default")}</option></ha-select>
      ${t && typeof t == "object" ? "" : typeof t == "boolean" ? c`<ha-select .label=${this._t("yes_no_default")}
          .value=${String(t)}
          ?disabled=${h} @change=${(u) => this._setField(i, u.target.value === "true")}>
          <option value="true">${this._t("yes")}</option><option value="false">${this._t("no")}</option></ha-select>` : c`<ha-input .label=${l}
          .value=${String(t)} ?readonly=${h} @input=${(u) => this._setField(i, u.target.value)}></ha-input>`}
      ${this._renderErrors(i)}</label>`;
    if (e === "kind") {
      let u = i.slice(0, i.lastIndexOf("/")), p = this._unionKinds(u);
      if (p.length) return c`<label>${_}<ha-select
        .label=${l}  .value=${t} ?required=${d}
        ?disabled=${h}
        @change=${(f) => this._setField(i, f.target.value)}>
        ${p.map((f) => c`<option value=${f} ?selected=${f === t}>${this._t(`kind.${f}`)}</option>`)}</ha-select>
        ${this._renderErrors(i)}</label>`;
    }
    return e === "stability" && t === null && i === "/stability" ? c`<label>${_}
      <ha-select .label=${l}
        .value="" ?disabled=${h} @change=${(u) => u.target.value && this._setField("/stability/kind", u.target.value)}>
        <option value=""></option><option value="window">${this._t("kind.window")}</option>
        <option value="stability">${this._t("kind.stability")}</option></ha-select></label>` : Array.isArray(t) ? c`<fieldset><legend>${this._t(`field.${e}`)}</legend>
      ${this._renderErrors(i)}
      ${t.map((u, p) => c`<div class="array-item">
        ${this._renderErrors(`${i}/${p}`)}
        ${u !== null && typeof u == "object" ? this._renderFields(u, `${i}/${p}`) : this._renderField(e, u, `${i}/${p}`)}
        ${!h && (t.length > 1 || i === "/bindings") ? c`<ha-button @click=${() => this._changeArray(i, p)}>${this._t("remove_item")}</ha-button>` : ""}</div>`)}
      ${!h && t.length && i !== "/bindings" && (i !== "/canonical_descriptor_configuration/bundle" || this._draft?.groupCreate || t.length < this._draft?.descriptor?.max_actuation_members) ? c`<ha-button @click=${() => this._changeArray(i, null)}>${this._t("add_item")}</ha-button>` : ""}
    </fieldset>` : e === "canonical_envelope" ? this._draft?.kind === "reaction" ? this._renderWhen() : c`<fieldset><legend>${this._t(`field.${e}`)}</legend>
        <p>${this._t("descriptor_provided")}</p>${this._renderErrors(i)}</fieldset>` : t !== null && typeof t == "object" ? c`<fieldset>
      <legend>${this._t(`field.${e}`)}</legend>${this._renderErrors(i)}
      ${this._renderFields(t, i)}
      ${i === "/canonical_descriptor_configuration/trigger" ? this._renderTriggerNeed() : ""}</fieldset>` : c`<label>${_}
      ${h ? c`<ha-input .label=${l}
          .value=${t === null ? "" : String(t)} readonly></ha-input>` : e === "action_intent" ? c`<ha-select .label=${l}
           .value=${t}
          @change=${(u) => this._setField(i, u.target.value)}>
          ${o ? c`<option value=""></option>` : ""}
          ${(this._draft?.descriptor?.legal_action_intents || a?.legal_action_intents || []).map((u) => c`
            <option value=${u} ?selected=${u === t}>${this._t(`action_intent.${u}`)}</option>`)}</ha-select>` : e === "timing_path_id" ? c`<ha-select .label=${l}
           .value=${t || ""}
        @change=${(u) => this._setField(i, u.target.value)}>
        <option value="">${this._t("timing_path.none")}</option>
        ${Object.keys(this._draft?.descriptor?.delay_timer_paths || a?.delay_timer_paths || {}).map((u) => c`
          <option value=${u} ?selected=${u === t}>${this._t(`timing_path.${u}`)}</option>`)}</ha-select>` : e === "scope" ? c`<ha-select .label=${l}
           .value=${t} ?required=${d}
          @change=${(u) => this._setField(i, u.target.value)}>
          ${o ? c`<option value=""></option>` : ""}
          <option value="room">${this._t("scope.room")}</option>
          <option value="casa">${this._t("scope.casa")}</option></ha-select>` : e === "physical_evidence_vacancy" && s !== null ? c`<ha-select
          .label=${l}  .value=${t ?? ""} ?required=${d}
          @change=${(u) => this._setField(i, u.target.value)}>
          ${o ? c`<option value=""></option>` : ""}
          <option value="required">${this._t("vacancy.required")}</option>
          <option value="sufficient">${this._t("vacancy.sufficient")}</option></ha-select>` : typeof s == "boolean" ? c`<ha-select .label=${l}
           .value=${t === null ? "" : String(t)} ?required=${d}
        @change=${(u) => this._setField(i, u.target.value)}>
        ${o ? c`<option value=""></option>` : ""}
        <option value="true">${this._t("yes")}</option><option value="false">${this._t("no")}</option></ha-select>` : c`<ha-input .label=${l}
          .value=${t === null ? "" : String(t)} ?required=${d}
          type=${typeof s == "number" || Ye.includes(e) ? "number" : "text"}
          @input=${(u) => {
      r || this._setField(i, u.target.value);
    }}
          @change=${(u) => {
      r && this._setField(i, u.target.value);
    }}></ha-input>`}
      ${this._renderErrors(i)}</label>`;
  }
  _renderFields(e, t = "") {
    return Object.entries(e).filter(([i]) => !this._draft?.groupCreate || t || i !== "reaction_id" && i !== "display_name").map(([i, a]) => this._renderField(i, a, `${t}/${i}`));
  }
  _roomName(e) {
    let t = S("room", this._items, this._edits).find((i) => i.id === e);
    return this._objectName("room", t?.definition, e);
  }
  _entityName(e) {
    let t = this.hass?.states?.[e];
    return t?.attributes?.friendly_name || t?.name || "";
  }
  _objectName(e, t, i) {
    if (t?.display_name) return t.display_name;
    if (e === "person") return this._haPersons?.find((a) => a.id === t?.ha_person_id)?.name || "";
    if (e === "reaction") {
      let a = this._descriptors?.find((r) => r.reaction_descriptor_id === t?.reaction_descriptor_id), o = a?.label_key ? this._t(a.label_key) : "", s = t?.subject ? this._changeValue("reaction", "/subject", t.subject) : "";
      return [o, s].filter(Boolean).join(" \xB7 ");
    }
    if (e === "room") return this._haAreas?.find((a) => a.area_id === t?.ha_area_id)?.name || i;
    if (e === "opening") {
      let a = this.hass?.locale?.language?.split("-")[0] || "en", o = this._t(`opening_type.${t?.type}`), s = t?.orientation ? this._t(`opening_orientation.${t.orientation}`) : "", r = s ? a === "it" ? `${o[0]?.toLocaleUpperCase("it")}${o.slice(1)} ${s}` : `${s} ${o}` : `${o[0]?.toLocaleUpperCase(a)}${o.slice(1)}`, d = S("room", this._items, this._edits).find((_) => _.id === t?.room_id), l = d?.definition?.display_name?.trim() || this._haAreas?.find((_) => _.area_id === d?.definition?.ha_area_id)?.name?.trim();
      return t?.display_name?.trim() || (l ? `${r} \xB7 ${l}` : "");
    }
    return (e === "sensor" || e === "actuator") && this._entityName(t?.entity_id || t?.binding?.entity_id) || i;
  }
  _nestedFlow() {
    return this._nestedStack?.at(-1) || (this._draft?.deviceFlow ? this._deviceFlow : this._producerFlow);
  }
  _nestedConsumerKind(e) {
    return this._t(`consumer_kind.${e.kind}`) || this._t(`kind.${e.kind}`).toLocaleLowerCase(this.hass?.locale?.language || "en");
  }
  _nestedHeading() {
    let e = this._nestedFlow()?.headingConsumer || this._nestedFlow()?.consumer;
    if (!e) return null;
    let t = e.kind === "reaction" ? e.payload.display_name || e.goalLabel || e.descriptor?.label_key && this._t(e.descriptor.label_key) : e.payload.display_name || e.current?.definition?.display_name || U(e.kind, e.payload, e.id), i = this._nestedConsumerKind(e), a = this._t(`kind.${this._draft?.kind || "sensor"}`), o = e.payload.subject?.scope === "room" ? e.payload.subject.room_id : null, s = o !== null ? "nested_heading_room" : "nested_heading";
    return c`<h2>${this._t(s, {
      consumer: i,
      label: t || this._t("new_object", { kind: this._t(`kind.${e.kind}`) }),
      room: o ? this._roomName(o) : this._t("no_room"),
      kind: a
    })}</h2>
      ${this._draft?.suggestion?.key ? c`<p><strong>${this._suggestionTitle(this._draft.suggestion)}</strong></p>
        <p>${this._suggestionSummary(this._draft.suggestion)}</p>` : ""}`;
  }
  _nestedBackLabel() {
    let e = this._nestedFlow()?.headingConsumer || this._nestedFlow()?.consumer;
    return e?.kind === "reaction" ? this._t("back_to_automation") : this._t("back_to_consumer", { consumer: this._t(`kind.${e.kind}`).toLocaleLowerCase(this.hass?.locale?.language || "en") });
  }
  _nestedSaveLabel() {
    return (this._nestedFlow()?.headingConsumer || this._nestedFlow()?.consumer)?.kind === "reaction" ? this._t("add_to_consumer") : this._t("add");
  }
  _renderReactionFields() {
    let e = this._draft.payload, { visible: t, advanced: i } = je(e), a = !!this._draft.descriptor?.optional_direct_axes?.length, o = a ? i.filter(([, , r]) => r !== "/canonical_descriptor_configuration/canonical_envelope") : i, s = i.some(([, , r]) => this._errors.some((d) => (d.field_path === r || d.field_path?.startsWith(`${r}/`)) && (this._draft.saveAttempted || (this._draft.touchedPaths || []).some((l) => l === r || l.startsWith(`${r}/`)))));
    return c`${a ? this._renderWhen() : ""}
      ${t.map(([r, d, l]) => this._renderField(r, d, l))}
      <ha-expansion-panel ?open=${s}><summary>${this._t("advanced")}</summary>
        ${o.map(([r, d, l]) => this._renderField(r, d, l))}
      </ha-expansion-panel>`;
  }
  _renderInfo() {
    if (this._infoError) return c`<p role="alert">${this._t("info_load_error")}
      <ha-button @click=${() => this._loadInfo()}>${this._t("retry")}</ha-button></p>`;
    let e = this._info;
    if (!e) return c`<p>${this._t("info_loading")}</p>`;
    let t = this.hass?.locale?.language || "en", i = (s) => s ? new Intl.DateTimeFormat(
      t,
      { dateStyle: "medium", timeStyle: "medium" }
    ).format(new Date(s)) : null, a = [
      ["core_version", e.core_version],
      ["build_fingerprint", e.build_fingerprint],
      ["source_revision", e.source_revision],
      ["home_assistant_version", e.home_assistant_version],
      ["python_version", e.python_version],
      ["served_panel_bundle", e.panel_bundle_id],
      ["loaded_panel_bundle", pe],
      ["panel_bundle_match", e.panel_bundle_id === pe],
      ["process_start", i(e.process_start)],
      ["uptime_seconds", e.uptime_seconds == null ? null : new Intl.NumberFormat(t, { maximumFractionDigits: 0 }).format(e.uptime_seconds)],
      ["restart_required", e.restart_required],
      ["last_system_commit", e.last_system_commit?.manifest_id],
      ["last_system_instant", i(e.last_system_commit?.instant)],
      ["invalidated_dependents", e.last_system_commit?.invalidated_dependents],
      ["active_generation", e.active_generation?.manifest_id],
      ["active_generation_instant", i(e.active_generation?.instant)],
      ["active_generation_actor", e.active_generation?.actor_role]
    ], o = (s) => s === !0 ? this._t("yes") : s === !1 ? this._t("no") : s == null ? this._t("info_unknown") : String(s);
    return c`<ha-card class="object-list"><dl>${a.map(([s, r]) => c`
      <dt>${this._t(`info_${s}`)}</dt><dd><code>${o(r)}</code></dd>`)}</dl>
      <h3>${this._t("info_persisted_schemas")}</h3>
      <ul>${Object.entries(e.persisted_schemas || {}).map(([s, r]) => c`
        <li><code>${s}: ${r}</code></li>`)}</ul>
      <h3>${this._t("info_code_upgrade_versions")}</h3>
      ${Object.entries(e.code_upgrade_versions || {}).map(([s, r]) => c`
        <h3>${this._t(`info_${s}`)}</h3><ul>${Object.entries(r).map(([d, l]) => c`
          <li><code>${d}: ${l}</code></li>`)}</ul>`)}
      ${Object.entries(e.errors || {}).map(([s]) => c`
        <p role="alert">${this._t(`info_error_${s}`)}</p>`)}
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
    let t = Ze[e], i = this._isFirstStartPeopleStep(), a = e === "automations" && this._setupActive && this._setupStep === "goals", o = e === "house" && this._setupActive && this._setupStep === "topology", s = e === "devices" && this._setupActive && this._setupStep === "devices";
    if (!t) return c`<div class="empty"><p>${this._t("section_later")}</p></div>`;
    if (this._dataError) return c`<div role="alert">${this._t("load_error")}
      <ha-button @click=${() => this._loadObjects()}>${this._t("retry")}</ha-button></div>`;
    let r = e === "automations" ? t.filter((m) => m === "reaction" || m === "guard_profile") : i ? [...t, "recipient"] : t, d = r.flatMap((m) => (m === "reaction" ? [] : this._items[m] || []).map((b) => ({ kind: m, item: b }))), l = d.length > 0 || e === "automations" && (this._overview?.automations || []).length > 0, _ = r.filter((m) => m !== "room").flatMap((m) => m === "reaction" ? [] : m === "actuator_defaults" ? [] : [{ kind: m }]), h = o ? "opening" : _[0]?.kind, u = ({ kind: m, descriptor: b }, g) => c`<ha-button
      class=${g ? "primary" : ""}
      ?disabled=${this._loadingData || this._baseGeneration === void 0}
      @click=${() => this._startDraft(m, b)}>${this._t(
      "add_object",
      { kind: b ? this._t(b.label_key) : this._t(`kind.${m}`) }
    )}</ha-button>`, p = /* @__PURE__ */ new Map();
    for (let m of d) {
      let b = m.item.definition?.where || m.item.definition?.subject, g = m.kind === "opening" ? m.item.definition?.room_id : b?.scope === "room" ? b.room_id : null;
      p.has(g) || p.set(g, []), p.get(g).push(m);
    }
    let f = [...p.keys()].sort((m, b) => m === null ? 1 : b === null ? -1 : this._roomName(m).localeCompare(this._roomName(b)));
    return c`${d.length ? c`<ha-card class="object-list">
      ${f.map((m) => c`<div class="room-group"><h3>${m === null ? this._t("no_room") : this._roomName(m)}</h3>
        ${p.get(m).map(({ kind: b, item: g }) => c`<ha-button class="item"
          @click=${() => this._navigate(e, b, g.object_id)}>
          ${this._objectName(b, g.definition, g.object_id)}</ha-button>`)}</div>`)}</ha-card>` : l ? "" : c`<div class="empty"><p>${this._t("nothing_configured")}</p>
        ${e === "automations" && !a ? c`<ha-button class="primary"
          @click=${() => this._newGoal()}>${this._t("new_goal")}</ha-button>` : _.length ? u(_.find((m) => m.kind === h) || _[0], !0) : ""}</div>`}
      ${this._renderSuggestions(e)}${e === "automations" ? c`
        ${a ? this._renderGoals() : ""}
        ${l && !a ? c`<ha-button class="primary" @click=${() => this._newGoal()}
          >${this._t("new_goal")}</ha-button>` : ""}` : ""}
      ${_.filter((m) => l || e === "automations" || m.kind !== h).length ? c`<ha-card class="object-list">
        <h3>${this._t("add")}</h3>${_.filter((m) => l || e === "automations" || m.kind !== h).map((m) => u(m, o ? m.kind === "opening" : l && m.kind === _[0]?.kind))}</ha-card>` : ""}
      ${s ? c`<ha-button @click=${() => this._continueDevices()}>${this._t("continue_devices")}</ha-button>` : ""}
      ${e === "automations" ? this._renderGoalPrompt() : ""}`;
  }
  _renderGoals() {
    let e = this._activeGoalRooms().filter((t) => this._goalsByRoom?.[t.id]?.goals?.length > 0);
    return c`<ha-card class="object-list"><h3>${this._t("add_goal_for_room")}</h3>
      ${this._goalsError ? c`<div role="alert">${this._t("goals.load_error")}
        <ha-button @click=${() => this._loadGoals()}>${this._t("retry")}</ha-button></div>` : e.length ? e.map((t) => c`<div><h4>${this._roomName(t.id)}</h4>
        ${(this._goalsByRoom?.[t.id]?.goals || []).map((i, a) => c`<ha-button
          class=${a === 0 ? "primary" : ""}
          @click=${() => this._chooseGoal(t.id, i)}>${this._t(i.label_key)}</ha-button>`)}
      </div>`) : c`<p>${this._t("goals.none_offered")}</p>`}
      ${this._setupActive && this._setupStep === "goals" ? c`<ha-button @click=${() => this._skipGoals()}>${this._t("skip_goals")}</ha-button>` : ""}
    </ha-card>`;
  }
  _renderGoalStep() {
    let e = this._activeGoalRooms().filter((l) => this._goalsByRoom?.[l.id]?.goals?.length > 0), t = S("zone", this._items, this._edits), i = [
      ...e.map((l) => ({
        scope: "room",
        room_id: l.id,
        zone_id: null,
        room_ids: null
      })),
      { scope: "casa", room_id: null, zone_id: null, room_ids: null },
      ...t.map((l) => ({
        scope: "zone",
        room_id: null,
        zone_id: l.id,
        room_ids: null
      }))
    ], a = (this._items?.room || []).find((l) => l.object_id === this._address.room && l.active !== !1 && l.definition?.active !== !1), o = this._goalPlace || this._draft?.payload.subject || (a ? {
      scope: "room",
      room_id: a.object_id,
      zone_id: null,
      room_ids: null
    } : null), s = o?.scope === "room" ? this._goalsByRoom?.[o.room_id]?.goals || [] : [], r = new Set(s.map((l) => `${l.reaction_descriptor_id}\0${l.version}`)), d = this._descriptors.filter((l) => !r.has(`${l.reaction_descriptor_id}\0${l.version}`));
    return c`<section class="goal-choice"><h3>${this._t("goal_choose_place")}</h3>
      ${this._goalsError ? c`<p role="alert">${this._t("goals.load_error")}
        <ha-button @click=${() => this._loadGoals()}>${this._t("retry")}</ha-button></p>` : ""}
      ${!this._goalsError && !e.length ? c`<p>${this._t("goals.none_offered")}</p>` : ""}
      ${i.map((l) => c`<ha-button aria-current=${this._goalPlaceKey(l) === this._goalPlaceKey(o) ? "true" : "false"}
        @click=${() => this._selectGoalPlace(l)}>${this._goalPlaceName(l)}</ha-button>`)}
      ${o ? c`<h3>${this._t("goal_choose_goal")}</h3>
        ${s.map((l) => {
      let _ = `${o.room_id}\0${l.reaction_descriptor_id}\0${l.version}\0${l.preset_id ?? ""}`;
      return c`<ha-button aria-current=${this._openGoalDraft?.goalKey === _ ? "true" : "false"} @click=${() => this._selectGoalChoice({
        goal: l,
        roomId: o.room_id,
        place: o
      })}><span>${this._t(l.label_key)}</span>
            ${l.needs?.length ? c`<span class="goal-needs">${this._t("goal_needs_devices", {
        devices: l.needs.map((h) => this._offeredGoalNeedName(l, h)).join(", ")
      })}
            </span>` : ""}</ha-button>`;
    })}
        <h3>${this._t("goal_other_automations")}</h3>
        ${d.map((l) => c`<ha-button
          @click=${() => this._selectGoalChoice({ descriptor: l, place: o })}
          >${this._t(l.label_key)}</ha-button>`)}
      ` : ""}
      ${this._goalKeptEdits?.length ? c`<p role="status">${this._t(
      "goal_kept_edits",
      { names: this._goalKeptEdits.join(", ") }
    )}</p>` : ""}</section>`;
  }
  _offeredGoalNeedName(e, t) {
    if (t.kind !== "channel") return this._t("kind.sensor");
    let i = this._descriptors.find((o) => o.reaction_descriptor_id === e.reaction_descriptor_id && o.version === e.version), a = new Set(Object.values(i?.member_channel_pairs || {}).flat().filter((o) => t.actuation_adapter_ids?.includes(o.actuation_adapter_id)).map((o) => this._t(`choice.channel_kind.${o.channel_kind}`) || o.channel_kind));
    return a.size ? new Intl.ListFormat(
      this.hass?.locale?.language || "en",
      { type: "disjunction" }
    ).format([...a]) : this._t("kind.actuator");
  }
  _renderGoalPrompt() {
    return this._goalPrompt ? c`<section role="dialog" aria-modal="true"><p>${this._t(
      this._goalPrompt.kind === "reopen" ? "goal_open_prompt" : this._goalPrompt.kind === "reopen_group" ? "goal_reopen_group_prompt" : "goal_switch_prompt"
    )}</p>
      ${["reopen", "reopen_group"].includes(this._goalPrompt.kind) ? c`<ha-button class="primary"
        @click=${() => this._reopenGoal()}>${this._t("goal_reopen")}</ha-button>` : ""}
      <ha-button @click=${() => this._confirmGoalPrompt()}>${this._t("goal_discard")}</ha-button>
      <ha-button @click=${() => {
      this._goalPrompt = null;
    }}>${this._t("goal_cancel")}</ha-button>
    </section>` : "";
  }
  _goalConditionsDone(e = this._draft) {
    if (!e?.guardCapabilities) return !1;
    let t = e.conditionsProfile?.bindings || [];
    return e.guardCapabilities.required.every((i) => t.some((a) => a.capability?.capability_id === i.capability.capability_id)) && t.every((i) => i.capability?.capability_id === "opening_security" || i.canonical_binding?.fact_type && i.canonical_binding?.where?.scope && (!this._conditionRequirement(i) || this._conditionProducer(i, this._conditionRequirement(i)))) && this._whenAxes(e).every((i) => this._whenChoices(e)[i.slot_id] == null || this._whenProducer(i, e));
  }
  _goalConditionsChanged(e = this._draft) {
    let t = e?.conditionsProfile;
    if (!t) return !1;
    let i = S("guard_profile", this._items, this._edits).find((a) => a.id === t.guard_profile_id)?.definition;
    return JSON.stringify(i) !== JSON.stringify(t);
  }
  _toggleGoalCondition(e, t) {
    if (!this._draft.guardCapabilities || this._draft.guardCapabilities.required.some((a) => a.capability.capability_id === e)) return;
    let i = structuredClone(this._draft.conditionsProfile);
    if (t) {
      let a = this._conditionVariants().find((o) => o.variant === e);
      a && !i.bindings.some((o) => o.capability.capability_id === e) && i.bindings.push({
        ...structuredClone(a.default),
        ...e === "opening_security" ? { canonical_binding: et(this._items, this._edits) } : {}
      });
    } else i.bindings = i.bindings.filter((a) => a.capability.capability_id !== e);
    i.bindings.sort((a, o) => a.capability.capability_id.localeCompare(o.capability.capability_id)), this._setConditionProfile(i);
  }
  async _stageGoalConditions() {
    if (!this._goalConditionsDone()) return;
    let e = this._draft.conditionsProfile, t = (this._items.guard_profile || []).find((o) => o.object_id === e.guard_profile_id), i = this._edits.find((o) => o.object_kind === "guard_profile" && o.object_id === e.guard_profile_id), a = this._goalConditionsChanged();
    if (a || i?.operation === "add") {
      let o = i?.operation === "add" || !t ? q("guard_profile", e.guard_profile_id, e) : G(t, "replace", e), s = k(this._edits, o), r = /* @__PURE__ */ new Set([
        ...this._draft.stagedEditKeys || [],
        this._goalEditKey(o)
      ]);
      if (a && (this._draft.guardUsers || []).length)
        try {
          let d = await Promise.all(this._draft.guardUsers.map((l) => this.hass.callWS({ type: "heima/v3/objects/get", object_kind: "reaction", object_id: l })));
          if (d.some((l) => l.composed_generation_id !== this._baseGeneration || !l.object)) throw new Error("Stale Reaction");
          for (let l of d) {
            let _ = G(l.object, "replace", l.object.definition);
            s = k(s, _), r.add(this._goalEditKey(_));
          }
        } catch {
          this._validationUnavailable = !0;
          return;
        }
      try {
        let l = (await this.hass.callWS({
          type: "heima/v3/change_set/validate_edit",
          edit: o,
          change_set: j(this._baseGeneration, s)
        })).errors.filter((_) => _.object_kind === "guard_profile" && _.object_id === e.guard_profile_id);
        if (l.length) {
          this._errors = l;
          return;
        }
      } catch {
        this._validationUnavailable = !0;
        return;
      }
      this._edits = s, this._draft = { ...this._draft, stagedEditKeys: [...r] }, this._recordChangeGroup(this._draft.changeGroupId, s.filter((d) => r.has(this._goalEditKey(d))), { draft: structuredClone(this._draft) }), this._openGoalDraft = this._draft;
    }
    this._goalStep += 1;
  }
  _conditionRequirement(e) {
    let t = this._conditionVariants().find((a) => a.variant === e.capability?.capability_id)?.item_fields || [], i = (a, o) => a.map((s) => {
      if (s.requirement) return s.requirement;
      let r = s.field_path?.slice(1), d = r ? o?.[r] : o, l = s.widget === "variant" ? Ce(s, d)?.item_fields : s.item_fields;
      return i(l || [], d);
    }).find(Boolean);
    return i(t, e);
  }
  _requirementProducers(e) {
    return ["sensor", "fusion_rule"].flatMap((t) => S(t, this._items, this._edits).filter((i) => ot(t, i.definition, e)).map((i) => ({ ...i, kind: t })));
  }
  _selectRequirementProducer(e, t) {
    let i = e.startsWith("/bindings/") && this._draft?.goalLabel, a = i ? this._draft.conditionsProfile : this._draft.payload, o = t && (t.kind === "sensor" ? t.definition.fact_type : t.definition.produces), s = w(a, e, o || null);
    s = w(
      s,
      e.replace(/\/fact_type$/, "/where"),
      t ? structuredClone(t.definition.where) : null
    ), i ? this._setConditionProfile(s) : this._setDraftPayload(e, s);
  }
  _conditionProducer(e, t = null) {
    let i = e.canonical_binding?.fact_type, a = e.canonical_binding?.where;
    if (!i || !a) return null;
    if (t) return this._requirementProducers(t).find((o) => (o.kind === "sensor" ? o.definition.fact_type : o.definition.produces) === i && this._goalPlaceKey(o.definition.where) === this._goalPlaceKey(a)) || null;
    for (let o of ["sensor", "fusion_rule"]) {
      let s = S(o, this._items, this._edits).find((r) => (o === "sensor" ? r.definition?.fact_type : r.definition?.produces) === i && this._goalPlaceKey(r.definition?.where) === this._goalPlaceKey(a));
      if (s) return { ...s, kind: o };
    }
    return null;
  }
  _whenAxes(e = this._draft) {
    return (e?.descriptor?.optional_direct_axes || []).filter((t) => t.legal_subject_scopes.includes(e.payload.subject?.scope));
  }
  _whenChoices(e = this._draft) {
    let t = e?.payload.canonical_descriptor_configuration?.canonical_envelope;
    return Object.fromEntries((t?.axes || []).map((i, a) => [i.slot_id, t.supported_cells[0].axis_values[a].value]));
  }
  _whenPlace(e, t = this._draft) {
    return e.slot_id === "privacy" ? t.payload.subject : { scope: "casa", room_id: null, zone_id: null, room_ids: null };
  }
  _whenProducer(e, t = this._draft) {
    let i = this._conditionProducer({ canonical_binding: {
      fact_type: e.producer_requirement.fact_type,
      where: this._whenPlace(e, t)
    } });
    return i?.kind !== "sensor" || i.definition?.interpretation?.kind === "mapping_interpretation" && Object.values(i.definition.interpretation.mapping || {}).every((a) => typeof a == "boolean") ? i : null;
  }
  _setVariantAxis(e) {
    let t = this._draft, i = this._whenChoices({ payload: t.variantSource.definition }), a = { ...i };
    i[e] != null && (a[e] = !i[e]);
    let o = structuredClone(t.payload);
    o.canonical_descriptor_configuration.canonical_envelope = Ne(
      t.descriptor,
      a
    ), o.display_name = e && a[e] != null ? ue(
      o.group_label,
      t.descriptor,
      a,
      (s) => this._t(s)
    ) : null, this._draft = { ...t, variantAxis: e, variantReplaceSource: !0, payload: o }, this._validateDraft();
  }
  _setWhen(e, t) {
    if (this._draft.variantSource && this._draft.variantAxis !== e || this._draft.variantSource && this._whenChoices({ payload: this._draft.variantSource.definition })[e] != null) return;
    let i = { ...this._whenChoices(), [e]: t === "" ? null : t === "true" }, a = Ne(this._draft.descriptor, i), o = w(
      this._draft.payload,
      "/canonical_descriptor_configuration/canonical_envelope",
      a
    );
    this._draft.variantSource && !(this._draft.touchedPaths || []).includes("/display_name") && (o.display_name = i[e] != null ? ue(
      o.group_label,
      this._draft.descriptor,
      i,
      (s) => this._t(s)
    ) : null), this._setDraftPayload("/canonical_envelope", o);
  }
  _renderWhen() {
    let e = this._whenChoices();
    return c`<fieldset><legend>${this._t("when.label")}</legend>
      ${this._draft.variantSource ? c`<label>${this._t("when.variant_axis")}
        <ha-select .value=${this._draft.variantAxis || ""}
          @change=${(t) => this._setVariantAxis(t.target.value)}>
          <option value="">${this._t("when.choose_axis")}</option>
          ${this._whenAxes().map((t) => c`<option value=${t.slot_id}
            ?selected=${this._draft.variantAxis === t.slot_id}>
            ${this._t(`when.axis.${t.slot_id}`)}</option>`)}
        </ha-select></label>` : ""}
      ${this._whenAxes().map((t) => {
      let i = e[t.slot_id] == null ? null : this._whenProducer(t);
      return c`<label>${this._t(`when.axis.${t.slot_id}`)}
          <ha-select .value=${e[t.slot_id] == null ? "" : String(e[t.slot_id])}
            ?disabled=${this._draft.variantSource && (this._draft.variantAxis !== t.slot_id || this._whenChoices({ payload: this._draft.variantSource.definition })[t.slot_id] != null)}
            @change=${(a) => this._setWhen(t.slot_id, a.target.value)}>
            <option value="">${this._t("when.always")}</option>
            ${t.buckets.map((a) => c`<option value=${String(a.value)}
              ?selected=${e[t.slot_id] === a.value}>${this._t(a.label_key)}</option>`)}
          </ha-select></label>
          ${e[t.slot_id] != null ? i ? c`<p>${this._objectName(i.kind, i.definition, i.id)}</p>` : c`<p>${this._t(
        "when.producer_needed",
        { fact: t.producer_requirement.fact_type }
      )}</p><ha-button
              @click=${() => this._startProducerFlow(
        "/canonical_envelope",
        t.producer_requirement
      )}>${this._t("create_from_ha_entity")}</ha-button>` : ""}`;
    })}
      ${this._renderErrors("/canonical_envelope")}
      ${(this._preview?.warnings || this._lastPreviewWarnings || []).filter((t) => t.object_kind === "reaction" && t.object_id === this._draft?.payload.reaction_id && t.field_path === "/canonical_envelope").map((t) => c`<p class="banner">
          ${this._t("reaction_overlap_warning", {
      name: this._warningReactionName(t.object_id),
      other: this._warningReactionName(t.params.reference_id)
    })}</p>`)}
    </fieldset>`;
  }
  _renderGoalConditions() {
    let e = this._draft.guardCapabilities?.required || [], t = new Set(e.map((o) => o.capability.capability_id)), i = this._draft.conditionsProfile?.bindings || [], a = this._conditionVariants();
    return c`<section class="goal-conditions"><h3>${this._t("goal_step_conditions")}</h3>
      <p>${this._t("goal_conditions_intro")}</p>
      ${a.map((o) => {
      let s = o.variant, r = i.findIndex((h) => h.capability.capability_id === s), d = i[r], l = t.has(s), _ = d && this._conditionProducer(d, this._conditionRequirement(d));
      return c`<div class="condition"><label><ha-checkbox .checked=${r >= 0}
          ?disabled=${l || !this._draft.guardCapabilities}
          @change=${(h) => this._toggleGoalCondition(s, h.target.checked)}
          ></ha-checkbox>${this._t(`choice.capability.${s}`) || s}
          ${l ? ` \xB7 ${this._t("goal_required_by_goal")}` : ""}</label>
          ${d ? c`${this._renderSchemaFields(
        (o.item_fields || []).filter((h) => h.field_path !== "/capability"),
        d,
        `/bindings/${r}`,
        !1,
        "binding"
      )}
            ${this._errors.filter((h) => h.object_kind === "guard_profile" && h.field_path?.startsWith(`/bindings/${r}`)).map((h) => c`<p role="alert">${this._errorText(h)}</p>`)}
            ${_ ? c`<p>${this._objectName(_.kind, _.definition, _.id)}
              ${_.kind === "fusion_rule" ? c` · ${this._t("goal_producer_threshold")}: ${_.definition.strategy?.configuration?.entry_threshold ?? ""} / ${_.definition.strategy?.configuration?.exit_threshold ?? ""}` : ""}
              <ha-button @click=${() => this._navigate("devices", _.kind, _.id)}
                >${this._t("open_related")}</ha-button></p>` : ""}` : ""}</div>`;
    })}
      ${this._renderWhen()}
      ${(this._draft.guardUsers || []).length ? c`<p>${this._t(
      "goal_conditions_shared",
      { names: this._draft.guardUsers.map((o) => this._objectName(
        "reaction",
        (this._items.reaction || []).find((s) => s.object_id === o)?.definition,
        o
      )).join(", ") }
    )}</p>` : ""}
      ${this._errors.filter((o) => o.object_kind === "guard_profile" && !o.field_path?.startsWith("/bindings/")).map((o) => c`<p role="alert">${this._errorText(o)} ${o.field_path || ""}</p>`)}
      <ha-button class="primary" ?disabled=${!this._goalConditionsDone()}
        @click=${() => this._stageGoalConditions()}
        >${this._t("goal_step_next")}</ha-button>
      <ha-button @click=${() => {
      this._goalStep -= 1;
    }}>${this._t("goal_back")}</ha-button>
    </section>`;
  }
  _renderGoalReview() {
    let e = this._goalStepTokens(), t = this._draft.payload, { advanced: i } = je(t);
    return c`<section class="goal-review"><h3>${this._t("goal_step_review")}</h3>
      ${e.slice(0, -1).map((a, o) => c`<div class="row">
        <span>${this._goalStepLabel(a, o)}: ${this._goalStepSummary(a, o)}</span>
        <ha-button @click=${() => {
      this._goalStep = o;
    }}
          >${this._t("change")}</ha-button></div>`)}
      <label>${this._t("field.display_name")}<ha-input .value=${t.display_name || ""}
        @input=${(a) => this._setField("/display_name", a.target.value)}></ha-input>
        ${this._renderErrors("/display_name")}</label>
      ${this._draft.groupCreate ? c`<label>${this._t("group.label")}<ha-input
        .value=${t.group_label || ""}
        @input=${(a) => this._setField("/group_label", a.target.value)}></ha-input></label>
        ${(t.canonical_descriptor_configuration.bundle || []).map((a, o) => c`<label>
          ${this._t("group.member_name", { id: this._goalActuatorName(a.actuator_id) })}
          <ha-input .value=${this._draft.memberNames?.[o] ?? `${t.group_label || ""} \xB7 ${this._goalActuatorName(a.actuator_id)}`}
            @input=${(s) => {
      let r = [...this._draft.memberNames];
      r[o] = s.target.value, this._draft = { ...this._draft, memberNames: r };
    }}></ha-input></label>`)}` : ""}
      <ha-expansion-panel><summary>${this._t("advanced")}</summary>
        ${i.filter(([, , a]) => a !== "/group_label").map(([a, o, s]) => this._renderField(a, o, s))}
      </ha-expansion-panel>
      <p>${this._t("goal_trial_notice")}</p>
      ${this._validationUnavailable ? c`<p role="alert">${this._t("validation_unavailable")}</p>` : ""}
      ${Ee(this._errors, t, this._errorOwner()).map((a) => this._renderError(a, !0))}
      <ha-button class="primary" @click=${() => this._stageDraft()}
        >${this._t("stage_add")}</ha-button>
      <ha-button @click=${() => {
      this._goalStep -= 1;
    }}>${this._t("goal_back")}</ha-button>
    </section>`;
  }
  _goalStepLabel(e, t, i = this._draft) {
    return e === "goal" ? this._t("goal_step_goal") : e === "settings" ? this._t("goal_step_settings") : e === "conditions" ? this._t("goal_step_conditions") : e === "review" ? this._t("goal_step_review") : this._goalNeedLabel(this._goalStepNeeds(i)[t - 1], i);
  }
  _goalStepSummary(e, t) {
    if (e === "goal") return `${this._draft.goalLabel} \xB7 ${this._goalPlaceName(
      this._draft.payload.subject
    )}`;
    if (e === "settings") return this._draft.goalLabel;
    if (e === "conditions") return (this._draft.goal?.required_guard_bindings || []).map((a) => this._t(`choice.capability.${a.capability.capability_id}`) || a.capability.capability_id).join(", ");
    let i = this._goalStepNeeds()[t - 1];
    return i.kind === "channel" ? this._goalStepMembers(i).filter((a) => a.actuator_id).map((a) => this._goalActuatorName(a.actuator_id)).join(", ") : this._t("kind.sensor");
  }
  _renderGoalPage() {
    let e = this._draft?.goalLabel ? this._draft : this._nestedStack?.[0]?.consumer?.goalLabel ? this._nestedStack[0].consumer : this._producerFlow?.consumer?.goalLabel ? this._producerFlow.consumer : this._openGoalDraft, t = e ? this._goalStepTokens(e) : ["goal"], i = Math.min(this._goalStep || 0, t.length - 1), a = (this._nestedStack || []).length > 0 || this._producerFlow?.step === "input";
    return c`<div class="goal-flow"><header class="goal-bar">
      <ha-button @click=${() => this._navigate("automations")}>${this._t("automations")}</ha-button>
      <h2>${e?.goalLabel ? `${e.goalLabel} \xB7 ${this._goalPlaceName(e.payload.subject)}` : this._t("new_goal")}</h2>
      <ha-button @click=${() => this._navigate("automations")}>${this._t("goal_exit")}</ha-button>
      </header><div class="goal-layout"><nav aria-label=${this._t("goal_steps")}>
      <p>${this._t("goal_step_counter", { step: i + 1, total: t.length })}</p>
      ${t.map((o, s) => c`<div><ha-button
        aria-current=${s === i ? "step" : "false"}
        ?disabled=${a}
        @click=${() => {
      this._goalStep = s;
    }}>${this._goalStepLabel(o, s, e)}
        ${s > 0 && s < t.length - 2 && !e?.otherAutomation && this._goalStepDone(this._goalStepNeeds(e)[s - 1], e) ? this._t("goal_step_done") : ""}
        ${o === "conditions" && this._goalConditionsDone(e) ? this._t("goal_step_done") : ""}
        </ha-button>${a && s === i ? this._nestedStack.map((r) => c`
          <div class="nested-step">${this._t(`kind.${r.kind || (r.step === "fusion" ? "fusion_rule" : "sensor")}`)}</div>`) : ""}</div>`)}
      </nav><div class="goal-step-body">
      ${this._draft?.goalLabel && this._draftNeedsLoading ? this._renderGoalNeedCards() : a ? c`<nav class="page-trail"><span>${this._t("goal_step_goal")}</span>
        <span>${this._t("goal_trail_separator")}</span><span>${this._goalStepLabel(t[i], i, e)}</span>
        ${this._nestedStack.map((o) => c`<span>${this._t("goal_trail_separator")}</span><span>${this._t(`kind.${o.kind || (o.step === "fusion" ? "fusion_rule" : "sensor")}`)}</span>`)}</nav>
        ${this._deviceFlow && this._draft === e ? c`<h3>${this._t(`kind.${this._deviceFlow.kind}`)}</h3>${this._renderDeviceOffers()}` : this._renderFormPage()}` : !e || i === 0 ? this._renderGoalStep() : e.otherAutomation && i === 1 ? c`<h3>${this._t("goal_step_settings")}</h3>
            ${this._renderReactionFields()}
            <ha-button class="primary" @click=${() => {
      this._goalStep += 1;
    }}
              >${this._t("goal_step_next")}</ha-button>
            <ha-button @click=${() => {
      this._goalStep = 0;
    }}>${this._t("goal_back")}</ha-button>` : i <= this._goalStepNeeds().length ? this._renderGoalNeedCards() : t[i] === "conditions" ? this._renderGoalConditions() : this._renderGoalReview()}
      ${this._renderGoalPrompt()}</div></div></div>`;
  }
  _hasPage(e) {
    return !!(this._groupPageKey && this._address.section === "automations" || e && this._address.section !== "system" && (this._address.id || this._draft || this._producerFlow || this._deviceFlow || this._groupPageKey || this._address.type === "goal"));
  }
  _renderObjectSettings() {
    let e = this._selected, t = x(e.definition);
    this._readonlyPage = !0;
    let i;
    if (this._formSchemas[e.object_kind])
      i = this._renderSchemaFields(this._formSchemas[e.object_kind].fields.filter((a) => a.field_path !== `/${e.object_kind}_id`), t);
    else if (e.object_kind === "reaction") {
      let { visible: a, advanced: o } = je(t), s = (r) => r.filter(([d]) => ![
        "reaction_id",
        "reaction_descriptor_id",
        "reaction_descriptor_version"
      ].includes(d)).map(([d, l, _]) => this._renderField(d, l, _));
      i = c`${s(a.filter(([, , r]) => r !== "/canonical_descriptor_configuration/trigger"))}
        <ha-expansion-panel><summary>${this._t("advanced")}</summary>
          ${s([...o, ...a.filter(([, , r]) => r === "/canonical_descriptor_configuration/trigger")])}</ha-expansion-panel>`;
    } else
      i = this._renderFields(Object.fromEntries(Object.entries(t).filter(([a]) => a !== `${e.object_kind}_id`)));
    return this._readonlyPage = !1, i;
  }
  _openGroup(e) {
    (this._address.section !== "automations" || this._address.type) && this._navigate("automations"), this._groupPageKey = e.key, this._openGroupKey = null;
  }
  _renderObjectPage() {
    let e = this._selected, t = e.object_kind, i = e.definition, a = (i.where || i.subject)?.room_id, o = t === "reaction" && i.group_label ? he(this._overview?.automations || []).find((s) => s.key !== null && s.members.some((r) => r.reaction_id === e.object_id)) : null;
    return c`<nav class="page-trail"><ha-button @click=${() => this._navigate(this._address.section)}
      >${this._t(this._address.section)}</ha-button>
      ${a ? c`<span>${this._roomName(a)}</span>` : ""}</nav>
      <h2>${this._objectName(t, i, e.object_id)}</h2>
      ${o ? c`<p><ha-button @click=${() => this._openGroup(o)}
        >${this._t("group.member_of", { group: o.label })}</ha-button></p>` : ""}
      <div class="actions"><ha-button class="primary" @click=${() => this._editSelected()}
        >${this._t("edit_object_button")}</ha-button>
        ${t === "reaction" && e.authored !== !1 && this._descriptors?.find((s) => s.reaction_descriptor_id === i.reaction_descriptor_id && s.version === i.reaction_descriptor_version)?.optional_direct_axes?.length ? c`<ha-button @click=${() => this._startVariant(e)}
            >${this._t("add_variant")}</ha-button>` : ""}
        ${e.authored === !1 ? "" : c`<ha-button @click=${() => this._stageRemove()}
          >${this._t("remove_object_button")}</ha-button>`}</div>
      <h3>${this._t("settings")}</h3>${this._renderObjectSettings()}
      ${Array.isArray(e.used_by) ? c`<section class="used-by"><h3>${this._t("used_by")}</h3>
        ${e.used_by.length ? c`<ul>${e.used_by.map((s) => c`<li><ha-button
          @click=${() => this._navigate("automations", "reaction", s)}>${this._objectName(
      "reaction",
      this._items.reaction?.find((r) => r.object_id === s)?.definition,
      this._t("kind.reaction")
    )}</ha-button></li>`)}</ul>` : c`<p>${this._t("used_by_none")}</p>`}
        <p>${this._t(t === "actuator" ? "actuator_removal_consequence" : "guard_profile_removal_consequence")}</p></section>` : ""}
      ${t === "reaction" ? c`
        <label>${this._t("field.display_name")}
          <ha-input .value=${this._renameName} @input=${(s) => {
      this._renameName = s.target.value, this._errors = [];
    }}></ha-input>
          ${this._renderErrors("/display_name")}</label>
        <label>${this._t("group.label")}
          <ha-input .value=${this._renameGroup} @input=${(s) => {
      this._renameGroup = s.target.value, this._errors = [];
    }}></ha-input>
          ${this._renderErrors("/group_label")}</label>
        <ha-button @click=${() => this._stageReactionRename()}>${this._t("stage_rename")}</ha-button>` : ""}
      ${this._validationUnavailable ? c`<p role="alert">${this._t("validation_unavailable")}</p>` : ""}
      ${Ee(this._errors, {}, this._errorOwner()).map((s) => this._renderError(s))}`;
  }
  _renderPage() {
    return this._address.type === "goal" && this._setupActive && this._setupStep === "goals" && !this._draft ? this._renderGoals() : this._address.type === "goal" ? this._renderGoalPage() : this._draft || this._producerFlow || this._deviceFlow ? this._renderFormPage() : this._groupPageKey ? this._renderGroupPage() : this._renderFormPage();
  }
  _renderFormPage() {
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
        @change=${(e) => this._replaceNested({
      ...this._producerFlow,
      showAll: e.target.checked
    })}></ha-checkbox>${this._t("producer_show_all")}</label>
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
      ${!this._draft.goalLabel && this._groupChoice().show ? this._groupChoice().forced ? c`<p>${this._t("group.automatic_notice", {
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
      ${Ee(
      this._errors,
      this._draft.payload,
      this._errorOwner(),
      this._draft.schema?.fields
    ).map((e) => this._renderError(e, !0))}
      ${this._draft.schema ? this._renderSchemaFields(this._draft.schema.fields, this._draft.payload) : this._draft.kind === "reaction" ? this._renderReactionFields() : this._renderFields(this._draft.payload)}
      ${this._draft.variantSource && this._draft.variantAxis && this._whenChoices({ payload: this._draft.variantSource.definition })[this._draft.variantAxis] == null ? c`<label><ha-checkbox .checked=${this._draft.variantReplaceSource}
          @change=${(e) => {
      this._draft = {
        ...this._draft,
        variantReplaceSource: e.target.checked
      };
    }}></ha-checkbox>
          ${this._t("variant_replace_source")}</label>` : ""}
      ${this._draft.groupCreate ? this._draft.payload.canonical_descriptor_configuration.bundle.map(
      (e, t) => c`<label>${this._t("group.member_name", { id: e.actuator_id })}
          <ha-input .value=${this._draft.memberNames[t] ?? `${this._draft.payload.group_label || ""} \xB7 ${L(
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
      this._draft = { ...this._draft, payload: Mt(this._draft.payload) }, this._validateDraft();
    }}>${this._t("add_ambient_dark")}</ha-button>` : ""}
      ${this._draft.kind === "guard_profile" && !this._draft.payload.bindings.some((e) => e.capability.capability_id === "occupancy") ? c`<ha-button @click=${() => {
      this._draft = { ...this._draft, payload: Wt(this._draft.payload) }, this._validateDraft();
    }}>${this._t("add_occupancy")}</ha-button>` : ""}
      <ha-button class="primary" ?disabled=${this._draft.templateLoading || !!(this._draft.templateChoice && !this._draft.suggestion)}
        @click=${() => this._stageDraft()}>${this._nestedFlow() ? this._nestedSaveLabel() : this._t(this._draft.current ? "stage_replace" : "stage_add")}</ha-button>
      <ha-button @click=${() => this._cancelDraft()}>${this._nestedFlow() ? this._nestedBackLabel() : this._t("cancel")}</ha-button>` : ""}` : this._address.id && !this._selected ? c`<h2>${this._t("inspector")}</h2>
      <p class="hint">${this._t(this._loadingData ? "loading" : "unavailable_item")}</p>` : this._selected ? this._renderObjectPage() : "";
  }
  _renderAutomationCard(e, t) {
    return c`<ha-card class="auto">
      <div class="hd"><span class="pill ${ai(e.mode)}">${this._t(`mode.${e.mode}`)}</span>
        <strong>${e.display_name}</strong></div>
      <div>${this._t(`why.${e.mode}`)}</div>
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
    let i = ut(t, this._edits);
    if (!i) return "";
    let a = (this._descriptors || []).find((o) => o.reaction_descriptor_id === t[0].definition.reaction_descriptor_id && o.version === t[0].definition.reaction_descriptor_version);
    return c`<section class="group-fields"><ha-button @click=${() => {
      this._openGroupKey = this._openGroupKey === e.key ? null : e.key;
    }}>${this._t(this._openGroupKey === e.key ? "group.close_form" : "group.edit_common")}</ha-button>
      ${this._openGroupKey === e.key ? c`<div>${i.map((o) => {
      let s = o.path.split("/").at(-1);
      return c`<div>${o.different ? c`<span>${this._t("group.different_values")}</span>` : ""}
          ${o.editableMemberIds.length ? this._renderField(s, o.value, o.path, a, o.different) : c`<label>${this._t(`field.${s}`)}<ha-input readonly
              .value=${o.different ? "" : o.value ?? ""}></ha-input></label>`}
          ${o.readonlyMemberIds.length ? c`<p>${this._t(
        "group.read_only_for",
        { members: o.readonlyMemberIds.join(", ") }
      )}</p>` : ""}</div>`;
    })}</div>` : ""}</section>`;
  }
  _renderGroupPage() {
    let e = he(this._overview?.automations || []).find((a) => a.key === this._groupPageKey);
    if (!e) return c`<p class="hint">${this._t("unavailable_item")}</p>`;
    let t = e.members.map((a) => (this._items?.reaction || []).find((o) => o.object_id === a.reaction_id)), i = (this._session?.roles || []).includes("administrator");
    return c`<nav class="page-trail"><ha-button @click=${() => {
      this._groupPageKey = null;
    }}
      >${this._t("automations")}</ha-button></nav><h2>${e.label}</h2>
      <div class="cards">${e.members.map((a) => c`${this._renderAutomationCard(a, i)}
        ${i ? c`<ha-button @click=${() => this._stageRemove(t.find((o) => o?.object_id === a.reaction_id) || null)}>${this._t("group.remove_member")}</ha-button>` : ""}`)}</div>
      <div class="actions">
        ${e.members.some((a) => this._canOfferAction("promote", a)) ? c`<ha-button
          @click=${() => this._prepareGroupAction("promote", e.members)}
          >${this._t("group.promote_all")}</ha-button>` : ""}
        ${e.members.some((a) => this._canOfferAction("disable", a)) ? c`<ha-button
          @click=${() => this._prepareGroupAction("disable", e.members)}
          >${this._t("group.disable_all")}</ha-button>` : ""}
        ${e.members.some((a) => this._canOfferAction("revoke", a)) ? c`<ha-button
          @click=${() => this._prepareGroupAction("revoke", e.members)}
          >${this._t("group.revoke_all")}</ha-button>` : ""}
      </div>
      ${i && t.every(Boolean) ? c`${this._renderGroupFields(e, t)}
        ${t[0]?.authored !== !1 && t.every((a) => a.definition.reaction_descriptor_id === t[0].definition.reaction_descriptor_id && a.definition.reaction_descriptor_version === t[0].definition.reaction_descriptor_version) && this._descriptors?.find((a) => a.reaction_descriptor_id === t[0].definition.reaction_descriptor_id && a.version === t[0].definition.reaction_descriptor_version)?.optional_direct_axes?.length ? c`<ha-button @click=${() => this._startVariant(t[0])}
            >${this._t("add_variant")}</ha-button>` : ""}
        ${ht(t) ? c`<ha-button @click=${() => this._startGroupMember(e)}
          >${this._t("group.add_member")}</ha-button>` : ""}
        <label>${this._t("group.rename")}<ha-input
          .value=${this._groupLabels[e.key] ?? e.label}
          @input=${(a) => {
      this._groupLabels = {
        ...this._groupLabels,
        [e.key]: a.target.value
      };
    }}></ha-input></label>
        <ha-button @click=${() => this._stageGroupRename(e)}>${this._t("stage_rename")}</ha-button>` : ""}
      ${this._errors.filter((a) => e.members.some((o) => o.reaction_id === a.object_id)).map((a) => c`<p role="alert">
          ${this._errorObject(a)} ${this._errorText(a)}</p>`)}`;
  }
  _renderAutomations(e) {
    let t = e.includes("administrator"), i = this._overview?.automations || [];
    if (!i.length && t && this._address.section === "automations") return "";
    let a = he(i), o = /* @__PURE__ */ new Map();
    for (let r of a) {
      let l = (this._items?.reaction || []).find((h) => h.object_id === r.members[0].reaction_id)?.definition?.subject, _ = l?.scope === "room" ? l.room_id : null;
      o.has(_) || o.set(_, []), o.get(_).push(r);
    }
    let s = [...o.keys()].sort((r, d) => r === null ? 1 : d === null ? -1 : this._roomName(r).localeCompare(this._roomName(d)));
    return c`<ha-card class="object-list"><h3>${this._t("automations")}</h3>
      ${i.length ? c`${s.map((r) => c`<div class="cards">
        ${t && this._address.section === "automations" ? c`<h4>${r === null ? this._t("no_room") : this._roomName(r)}</h4>` : ""}
        ${o.get(r).map((d) => d.key === null ? this._renderAutomationCard(d.members[0], t) : c`<ha-card class="auto"><ha-button @click=${() => this._openGroup(d)}
          ><strong>${d.label}</strong> · ${this._t(
      "group.member_count",
      { count: d.members.length }
    )}</ha-button></ha-card>`)}</div>`)}` : c`<p class="hint">${this._t("no_automations")}</p>`}
    </ha-card>`;
  }
  _renderAuthority() {
    let e = this._overview?.consent_authority;
    if (!e) return "";
    let t = this._authoritySelection || e.person_ids, i = (this._items.person || []).filter((r) => {
      let d = r.definition || {};
      return d.household_role === "resident" && !!d.ha_user_id;
    }), a = new Set(e.person_ids.filter((r) => !t.includes(r))), o = e.current_grants.filter((r) => a.has(r.granted_by_person_id)), s = t.length !== e.person_ids.length || t.some((r) => !e.person_ids.includes(r));
    return c`<ha-card class="object-list"><h3>${this._t("consent_authority")}</h3>
      <p class="hint">${this._t("authority_help")}</p>
      ${i.map((r) => c`<label><ha-checkbox aria-label=${r.object_id}
        .checked=${t.includes(r.object_id)}
        @change=${(d) => this._setAuthorityPerson(r.object_id, d.target.checked)}></ha-checkbox>
        ${r.object_id}</label>`)}
      ${o.map((r) => c`<label>${this._t("grant_disposition", { id: r.reaction_id })}
        <ha-select .value=${this._dispositionChoices[`${r.reaction_id}\0${r.granted_by}`] || ""}
          @change=${(d) => this._setDisposition(r, d.target.value)}>
          <option value="">${this._t("choose_disposition")}</option>
          <option value="retain_current_consent">${this._t("retain_current_consent")}</option>
          <option value="revoke_current_consent">${this._t("revoke_current_consent")}</option>
        </ha-select></label>`)}
      <ha-button ?disabled=${!s || ct(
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
    let t = ni(e);
    return c`<picture class="avatar">
      <source srcset=${t.animated} media="(prefers-reduced-motion: no-preference)">
      <img src=${t.still} width="96" height="96" alt=${ri(e, this._t.bind(this))}></picture>`;
  }
  render() {
    let e = Rt(this._session, this._reachable), t = this._session?.roles || [], i = t.includes("administrator"), a = t.includes("resident"), o = i ? this._address.section : a && ["overview", "todo", "automations"].includes(this._address.section) && this._address.type !== "goal" ? this._address.section : "overview", s = Ve(this.hass), r = e === "unreachable" ? null : It(s, t, pe, this._session?.panel_bundle_id);
    if (e === "unreachable") return c`
      <main class="center" role="alert"><h1>${this._t("unreachable")}</h1>
        <ha-button @click=${() => this._loadSession()}>${this._t("retry")}</ha-button></main>`;
    let d = this._overview?.automations || [], l = d.filter((h) => h.mode === "automatic").length, _ = this._todo?.items?.length || 0;
    return c`<div class="app">
      <header>${this._renderAvatar()}<h1>${this._t("panel_title")}</h1>
        <div class="chips">
        ${["ok", "degraded", "error"].includes(s) ? c`<span class="chip ${s}"><span class="dot"></span>${this._t("status")}: ${this._t(`health_chip_${s}`)}</span>` : ""}
        ${i && d.length ? c`<span class="chip todo"><span class="dot"></span>${this._t(
      "chip_automations",
      { active: l, stopped: d.length - l }
    )}</span>` : ""}
        ${a && _ ? c`<span class="chip todo"><span class="dot"></span>${this._t(
      "chip_todo",
      { count: _ }
    )}</span>` : ""}</div></header>
      ${i || a ? c`<nav role="tablist" aria-label=${this._t("panel_title")}>
        ${(i ? zt : ["overview", "todo", "automations"]).concat(i && a ? ["todo"] : []).map((h) => c`<button
          role="tab" class="tab" aria-selected=${o === h ? "true" : "false"}
          @click=${() => this._navigate(h, h === "system" ? "info" : void 0)}>${this._t(h)}</button>`)}</nav>` : ""}
      ${r ? c`<div class="banner" role="status">${this._t(r)}
        ${i && (r === "health_degraded" || r === "health_error_admin") ? c`
          ${this._healthSentences().map((h) => c`<p>${h}</p>`)}
          <a href="/heima/system/health" @click=${(h) => {
      h.preventDefault(), this._navigate("system", "health");
    }}>${this._t("system_health")}</a>` : ""}
        ${r === "panel_outdated" ? c`<ha-button @click=${() => window.location.reload()}>
          ${this._t("reload_page")}</ha-button>` : ""}</div>` : ""}
      ${i ? this._renderChangesLink() : ""}
      <div class="layout"><main>
        <h2>${this._t(o)}</h2>
        ${this._actionError && !this._pendingAction ? c`<p role="alert">${this._t(
      "action_rejected",
      { code: this._actionError }
    )}</p>` : ""}
        ${i && this._setupActive && Ge(this._setupStep) === o ? c`<div class="banner" role="status">${this._t(
      "setup_current",
      {
        step: this._t(`setup_step.${this._setupStep}`),
        order: _t.indexOf(this._setupStep) + 1
      }
    )}</div>` : ""}
        ${o !== "system" && this._readError ? c`<p role="alert">${this._t("load_error")}
          <ha-button @click=${() => this._loadPanelReads()}>${this._t("retry")}</ha-button></p>` : ""}
        ${i && o === "changes" ? this._renderChangeSetPage() : this._hasPage(i) ? c`<ha-card class="form-card">${this._renderPage()}</ha-card>` : i && o === "system" ? c`
          <nav><ha-button @click=${() => this._navigate("system", "health")}>${this._t("system_health")}</ha-button>
            <ha-button @click=${() => this._navigate("system", "info")}>${this._t("system_info")}</ha-button></nav>
          ${this._address.type === "health" ? this._renderHealth() : this._renderInfo()}
          ${this._renderDiagnosticsDownload()}` : !i && e === "unconfigured" ? c`<div class="empty"><p>${this._t("unconfigured_public")}</p></div>` : o === "overview" ? c`
            ${i && this._setupStep ? c`<div class="empty"><p>${this._t("setup_intro")}</p>
              <p>${_t.map((h) => this._t(`setup_step.${h}`)).join(" \u2192 ")}</p>
              <ha-button @click=${() => this._startSetup()}>${this._t("continue_setup")}</ha-button></div>` : ""}
            ${this._renderAutomations(t)}` : o === "todo" ? this._renderTodo() : o === "automations" ? c`${this._renderAutomations(t)}
                ${i ? this._renderAdmin(o) : ""}` : o === "people" ? c`${this._renderAdmin(o)}${this._renderAuthority()}` : this._renderAdmin(o)}
      </main></div>
      ${this._renderActionDialog()}
      ${this._toast ? c`<div class="toast" role="status">${this._toast}</div>` : ""}</div>`;
  }
  // Mockup tokens of D-I6-5 mapped onto HA theme variables; map-only tokens wait for the map.
  static styles = ze`
    :host { display:block; min-height:100%; color:var(--primary-text-color); background:var(--primary-background-color); font-family:var(--paper-font-body1_-_font-family, inherit); font-size:15px; line-height:1.45; }
    .app { max-width:1280px; margin:0 auto; padding:18px 16px 28px; display:flex; flex-direction:column; gap:14px; }
    header { display:flex; flex-wrap:wrap; align-items:center; gap:12px 18px; }
    h1 { font-size:1.9rem; font-weight:600; letter-spacing:.02em; text-transform:uppercase; margin:0; }
    h2 { font-size:1.35rem; font-weight:600; margin:0 0 12px; }
    h3 { font-size:.8rem; font-weight:600; letter-spacing:.08em; text-transform:uppercase; color:var(--secondary-text-color); margin:0 0 8px; }
    code { font-family:var(--code-font-family, ui-monospace, monospace); font-size:.78rem; color:var(--secondary-text-color); overflow-wrap:anywhere; }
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
    .goal-bar { display:flex; align-items:center; gap:12px; justify-content:space-between;
      border-bottom:1px solid var(--divider-color); margin-bottom:16px; }
    .goal-bar h2 { margin:0; }
    .goal-layout { display:grid; grid-template-columns:minmax(180px, 240px) minmax(0, 1fr);
      gap:24px; }
    .goal-layout > nav { display:flex; flex-direction:column; align-items:stretch;
      border:0; border-right:1px solid var(--divider-color); padding-right:12px; }
    .goal-layout > nav ha-button { display:block; text-align:left; }
    .goal-step-body { min-width:0; }
    .goal-choice ha-button { display:block; }
    .goal-choice ha-button[aria-current="true"] {
      background:var(--primary-color); color:var(--text-primary-color, var(--primary-text-color));
    }
    .goal-choice .goal-needs { display:block; }
    .nested-step { padding:4px 12px 4px 24px; color:var(--secondary-text-color); }
    @media (max-width: 700px) { .goal-layout { grid-template-columns:1fr; }
      .goal-layout > nav { border-right:0; border-bottom:1px solid var(--divider-color); } }
    ha-button:focus-visible { outline:2px solid var(--primary-color); outline-offset:2px; }
    nav .tab { border:0; border-radius:0; background:none; color:var(--secondary-text-color); font-size:.95rem; font-weight:600; letter-spacing:.06em; text-transform:uppercase; padding:8px 14px; border-bottom:3px solid transparent; margin-bottom:-1px; }
    nav .tab[aria-selected="true"] { color:var(--primary-text-color); border-bottom-color:var(--primary-color); }
    .layout { display:block; }
    main { min-width:0; }
    .empty, .object-list, .change-set, .suggestions { background:var(--card-background-color); border:1px solid var(--divider-color); border-radius:12px; padding:16px; }
    .form-card { display:block; padding:16px; }
    .object-list { margin-bottom:14px; } .object-list ha-button { margin:0 6px 6px 0; }
    .suggestions { margin-bottom:14px; } .suggestion-group { border-top:1px solid var(--divider-color); padding:10px 0; }
    .suggestion { display:flex; flex-wrap:wrap; align-items:center; gap:8px; margin:8px 0; }
    .suggestion strong { margin-right:auto; } .suggestion p { width:100%; margin:0; }
    .suggestion-toggle { margin:0 0 8px; } .suggestion-decision { display:flex; align-items:center; gap:6px; }
    .hint, .empty p { color:var(--secondary-text-color); font-size:.87rem; margin:0 0 8px; }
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
    .dialog-backdrop { position:fixed; inset:0; z-index:10; background:var(--mdc-dialog-scrim-color, rgba(0,0,0,.45)); display:grid; place-items:center; padding:16px; }
    .action-dialog { background:var(--card-background-color); border:1px solid var(--divider-color); border-radius:14px; padding:18px; width:min(420px,100%); box-sizing:border-box; display:flex; flex-direction:column; gap:14px; box-shadow:0 18px 50px rgba(0,0,0,.25); }
    .action-dialog h2, .action-dialog p { margin:0; }
    .toast { position:fixed; left:50%; bottom:18px; transform:translateX(-50%); z-index:11; max-width:calc(100% - 32px); padding:8px 14px; border-radius:8px; background:var(--primary-text-color); color:var(--card-background-color); font-size:.85rem; }
    .change-set .actions, .change-set > ha-button { margin-top:8px; }
    .change-group, .change-conflict { border-bottom:1px solid var(--divider-color); padding:8px 0; }
    .change-group h3, .change-conflict h3 { margin:.4em 0; }
    .change-fields { width:100%; padding-left:22px; color:var(--secondary-text-color); }
    @media(max-width:600px) { .change-summary { position:fixed; z-index:8; left:0; bottom:0;
      width:100%; margin:0; padding:12px 16px; border-radius:0; box-shadow:0 -2px 10px rgba(0,0,0,.18); }
      .app { padding-bottom:70px; } }
    .preview { display:grid; grid-template-columns:repeat(3,minmax(0,1fr)); gap:12px; margin-top:12px; }
    .preview section { padding:10px; border:1px solid var(--divider-color); border-radius:8px; overflow-wrap:anywhere; }
    .preview ul { padding-left:20px; }
    @media(max-width:899px) { .preview { grid-template-columns:1fr; } }
  `;
};
customElements.define("heima-v3-panel", pt);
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
