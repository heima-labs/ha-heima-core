// node_modules/@lit/reactive-element/css-tag.js
var U = globalThis, z = U.ShadowRoot && (U.ShadyCSS === void 0 || U.ShadyCSS.nativeShadow) && "adoptedStyleSheets" in Document.prototype && "replace" in CSSStyleSheet.prototype, F = Symbol(), ce = /* @__PURE__ */ new WeakMap(), E = class {
  constructor(e, t, i) {
    if (this._$cssResult$ = !0, i !== F) throw Error("CSSResult is not constructable. Use `unsafeCSS` or `css` instead.");
    this.cssText = e, this.t = t;
  }
  get styleSheet() {
    let e = this.o, t = this.t;
    if (z && e === void 0) {
      let i = t !== void 0 && t.length === 1;
      i && (e = ce.get(t)), e === void 0 && ((this.o = e = new CSSStyleSheet()).replaceSync(this.cssText), i && ce.set(t, e));
    }
    return e;
  }
  toString() {
    return this.cssText;
  }
}, he = (r) => new E(typeof r == "string" ? r : r + "", void 0, F), q = (r, ...e) => {
  let t = r.length === 1 ? r[0] : e.reduce((i, s, o) => i + ((n) => {
    if (n._$cssResult$ === !0) return n.cssText;
    if (typeof n == "number") return n;
    throw Error("Value passed to 'css' function must be a 'css' function result: " + n + ". Use 'unsafeCSS' to pass non-literal values, but take care to ensure page security.");
  })(s) + r[o + 1], r[0]);
  return new E(t, r, F);
}, _e = (r, e) => {
  if (z) r.adoptedStyleSheets = e.map((t) => t instanceof CSSStyleSheet ? t : t.styleSheet);
  else for (let t of e) {
    let i = document.createElement("style"), s = U.litNonce;
    s !== void 0 && i.setAttribute("nonce", s), i.textContent = t.cssText, r.appendChild(i);
  }
}, B = z ? (r) => r : (r) => r instanceof CSSStyleSheet ? ((e) => {
  let t = "";
  for (let i of e.cssRules) t += i.cssText;
  return he(t);
})(r) : r;

// node_modules/@lit/reactive-element/reactive-element.js
var { is: Be, defineProperty: We, getOwnPropertyDescriptor: Ve, getOwnPropertyNames: Ge, getOwnPropertySymbols: Qe, getPrototypeOf: Ke } = Object, H = globalThis, pe = H.trustedTypes, Je = pe ? pe.emptyScript : "", Ye = H.reactiveElementPolyfillSupport, C = (r, e) => r, W = { toAttribute(r, e) {
  switch (e) {
    case Boolean:
      r = r ? Je : null;
      break;
    case Object:
    case Array:
      r = r == null ? r : JSON.stringify(r);
  }
  return r;
}, fromAttribute(r, e) {
  let t = r;
  switch (e) {
    case Boolean:
      t = r !== null;
      break;
    case Number:
      t = r === null ? null : Number(r);
      break;
    case Object:
    case Array:
      try {
        t = JSON.parse(r);
      } catch {
        t = null;
      }
  }
  return t;
} }, fe = (r, e) => !Be(r, e), ue = { attribute: !0, type: String, converter: W, reflect: !1, useDefault: !1, hasChanged: fe };
Symbol.metadata ??= Symbol("metadata"), H.litPropertyMetadata ??= /* @__PURE__ */ new WeakMap();
var f = class extends HTMLElement {
  static addInitializer(e) {
    this._$Ei(), (this.l ??= []).push(e);
  }
  static get observedAttributes() {
    return this.finalize(), this._$Eh && [...this._$Eh.keys()];
  }
  static createProperty(e, t = ue) {
    if (t.state && (t.attribute = !1), this._$Ei(), this.prototype.hasOwnProperty(e) && ((t = Object.create(t)).wrapped = !0), this.elementProperties.set(e, t), !t.noAccessor) {
      let i = Symbol(), s = this.getPropertyDescriptor(e, i, t);
      s !== void 0 && We(this.prototype, e, s);
    }
  }
  static getPropertyDescriptor(e, t, i) {
    let { get: s, set: o } = Ve(this.prototype, e) ?? { get() {
      return this[t];
    }, set(n) {
      this[t] = n;
    } };
    return { get: s, set(n) {
      let l = s?.call(this);
      o?.call(this, n), this.requestUpdate(e, l, i);
    }, configurable: !0, enumerable: !0 };
  }
  static getPropertyOptions(e) {
    return this.elementProperties.get(e) ?? ue;
  }
  static _$Ei() {
    if (this.hasOwnProperty(C("elementProperties"))) return;
    let e = Ke(this);
    e.finalize(), e.l !== void 0 && (this.l = [...e.l]), this.elementProperties = new Map(e.elementProperties);
  }
  static finalize() {
    if (this.hasOwnProperty(C("finalized"))) return;
    if (this.finalized = !0, this._$Ei(), this.hasOwnProperty(C("properties"))) {
      let t = this.properties, i = [...Ge(t), ...Qe(t)];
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
      for (let s of i) t.unshift(B(s));
    } else e !== void 0 && t.push(B(e));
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
    return _e(e, this.constructor.elementStyles), e;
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
      let o = (i.converter?.toAttribute !== void 0 ? i.converter : W).toAttribute(t, i.type);
      this._$Em = e, o == null ? this.removeAttribute(s) : this.setAttribute(s, o), this._$Em = null;
    }
  }
  _$AK(e, t) {
    let i = this.constructor, s = i._$Eh.get(e);
    if (s !== void 0 && this._$Em !== s) {
      let o = i.getPropertyOptions(s), n = typeof o.converter == "function" ? { fromAttribute: o.converter } : o.converter?.fromAttribute !== void 0 ? o.converter : W;
      this._$Em = s;
      let l = n.fromAttribute(t, o.type);
      this[s] = l ?? this._$Ej?.get(s) ?? l, this._$Em = null;
    }
  }
  requestUpdate(e, t, i, s = !1, o) {
    if (e !== void 0) {
      let n = this.constructor;
      if (s === !1 && (o = this[e]), i ??= n.getPropertyOptions(e), !((i.hasChanged ?? fe)(o, t) || i.useDefault && i.reflect && o === this._$Ej?.get(e) && !this.hasAttribute(n._$Eu(e, i)))) return;
      this.C(e, t, i);
    }
    this.isUpdatePending === !1 && (this._$ES = this._$EP());
  }
  C(e, t, { useDefault: i, reflect: s, wrapped: o }, n) {
    i && !(this._$Ej ??= /* @__PURE__ */ new Map()).has(e) && (this._$Ej.set(e, n ?? t ?? this[e]), o !== !0 || n !== void 0) || (this._$AL.has(e) || (this.hasUpdated || i || (t = void 0), this._$AL.set(e, t)), s === !0 && this._$Em !== e && (this._$Eq ??= /* @__PURE__ */ new Set()).add(e));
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
        let { wrapped: n } = o, l = this[s];
        n !== !0 || this._$AL.has(s) || l === void 0 || this.C(s, void 0, o, l);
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
f.elementStyles = [], f.shadowRootOptions = { mode: "open" }, f[C("elementProperties")] = /* @__PURE__ */ new Map(), f[C("finalized")] = /* @__PURE__ */ new Map(), Ye?.({ ReactiveElement: f }), (H.reactiveElementVersions ??= []).push("2.1.2");

// node_modules/lit-html/lit-html.js
var Z = globalThis, ge = (r) => r, T = Z.trustedTypes, me = T ? T.createPolicy("lit-html", { createHTML: (r) => r }) : void 0, Ae = "$lit$", m = `lit$${Math.random().toFixed(9).slice(2)}$`, xe = "?" + m, Ze = `<${xe}>`, y = document, j = () => y.createComment(""), P = (r) => r === null || typeof r != "object" && typeof r != "function", X = Array.isArray, Xe = (r) => X(r) || typeof r?.[Symbol.iterator] == "function", V = `[ \t\n\f\r]`, k = /<(?:(!--|\/[^a-zA-Z])|(\/?[a-zA-Z][^>\s]*)|(\/?$))/g, be = /-->/g, ve = />/g, v = RegExp(`>|${V}(?:([^\\s"'>=/]+)(${V}*=${V}*(?:[^ \t\n\f\r"'\`<>=]|("|')|))|$)`, "g"), $e = /'/g, ye = /"/g, Se = /^(?:script|style|textarea|title)$/i, ee = (r) => (e, ...t) => ({ _$litType$: r, strings: e, values: t }), a = ee(1), ht = ee(2), _t = ee(3), w = Symbol.for("lit-noChange"), _ = Symbol.for("lit-nothing"), we = /* @__PURE__ */ new WeakMap(), $ = y.createTreeWalker(y, 129);
function Ee(r, e) {
  if (!X(r) || !r.hasOwnProperty("raw")) throw Error("invalid template strings array");
  return me !== void 0 ? me.createHTML(e) : e;
}
var et = (r, e) => {
  let t = r.length - 1, i = [], s, o = e === 2 ? "<svg>" : e === 3 ? "<math>" : "", n = k;
  for (let l = 0; l < t; l++) {
    let d = r[l], h, p, c = -1, u = 0;
    for (; u < d.length && (n.lastIndex = u, p = n.exec(d), p !== null); ) u = n.lastIndex, n === k ? p[1] === "!--" ? n = be : p[1] !== void 0 ? n = ve : p[2] !== void 0 ? (Se.test(p[2]) && (s = RegExp("</" + p[2], "g")), n = v) : p[3] !== void 0 && (n = v) : n === v ? p[0] === ">" ? (n = s ?? k, c = -1) : p[1] === void 0 ? c = -2 : (c = n.lastIndex - p[2].length, h = p[1], n = p[3] === void 0 ? v : p[3] === '"' ? ye : $e) : n === ye || n === $e ? n = v : n === be || n === ve ? n = k : (n = v, s = void 0);
    let g = n === v && r[l + 1].startsWith("/>") ? " " : "";
    o += n === k ? d + Ze : c >= 0 ? (i.push(h), d.slice(0, c) + Ae + d.slice(c) + m + g) : d + m + (c === -2 ? l : g);
  }
  return [Ee(r, o + (r[t] || "<?>") + (e === 2 ? "</svg>" : e === 3 ? "</math>" : "")), i];
}, R = class r {
  constructor({ strings: e, _$litType$: t }, i) {
    let s;
    this.parts = [];
    let o = 0, n = 0, l = e.length - 1, d = this.parts, [h, p] = et(e, t);
    if (this.el = r.createElement(h, i), $.currentNode = this.el.content, t === 2 || t === 3) {
      let c = this.el.content.firstChild;
      c.replaceWith(...c.childNodes);
    }
    for (; (s = $.nextNode()) !== null && d.length < l; ) {
      if (s.nodeType === 1) {
        if (s.hasAttributes()) for (let c of s.getAttributeNames()) if (c.endsWith(Ae)) {
          let u = p[n++], g = s.getAttribute(c).split(m), D = /([.?@])?(.*)/.exec(u);
          d.push({ type: 1, index: o, name: D[2], strings: g, ctor: D[1] === "." ? Q : D[1] === "?" ? K : D[1] === "@" ? J : S }), s.removeAttribute(c);
        } else c.startsWith(m) && (d.push({ type: 6, index: o }), s.removeAttribute(c));
        if (Se.test(s.tagName)) {
          let c = s.textContent.split(m), u = c.length - 1;
          if (u > 0) {
            s.textContent = T ? T.emptyScript : "";
            for (let g = 0; g < u; g++) s.append(c[g], j()), $.nextNode(), d.push({ type: 2, index: ++o });
            s.append(c[u], j());
          }
        }
      } else if (s.nodeType === 8) if (s.data === xe) d.push({ type: 2, index: o });
      else {
        let c = -1;
        for (; (c = s.data.indexOf(m, c + 1)) !== -1; ) d.push({ type: 7, index: o }), c += m.length - 1;
      }
      o++;
    }
  }
  static createElement(e, t) {
    let i = y.createElement("template");
    return i.innerHTML = e, i;
  }
};
function x(r, e, t = r, i) {
  if (e === w) return e;
  let s = i !== void 0 ? t._$Co?.[i] : t._$Cl, o = P(e) ? void 0 : e._$litDirective$;
  return s?.constructor !== o && (s?._$AO?.(!1), o === void 0 ? s = void 0 : (s = new o(r), s._$AT(r, t, i)), i !== void 0 ? (t._$Co ??= [])[i] = s : t._$Cl = s), s !== void 0 && (e = x(r, s._$AS(r, e.values), s, i)), e;
}
var G = class {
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
    let { el: { content: t }, parts: i } = this._$AD, s = (e?.creationScope ?? y).importNode(t, !0);
    $.currentNode = s;
    let o = $.nextNode(), n = 0, l = 0, d = i[0];
    for (; d !== void 0; ) {
      if (n === d.index) {
        let h;
        d.type === 2 ? h = new O(o, o.nextSibling, this, e) : d.type === 1 ? h = new d.ctor(o, d.name, d.strings, this, e) : d.type === 6 && (h = new Y(o, this, e)), this._$AV.push(h), d = i[++l];
      }
      n !== d?.index && (o = $.nextNode(), n++);
    }
    return $.currentNode = y, s;
  }
  p(e) {
    let t = 0;
    for (let i of this._$AV) i !== void 0 && (i.strings !== void 0 ? (i._$AI(e, i, t), t += i.strings.length - 2) : i._$AI(e[t])), t++;
  }
}, O = class r {
  get _$AU() {
    return this._$AM?._$AU ?? this._$Cv;
  }
  constructor(e, t, i, s) {
    this.type = 2, this._$AH = _, this._$AN = void 0, this._$AA = e, this._$AB = t, this._$AM = i, this.options = s, this._$Cv = s?.isConnected ?? !0;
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
    e = x(this, e, t), P(e) ? e === _ || e == null || e === "" ? (this._$AH !== _ && this._$AR(), this._$AH = _) : e !== this._$AH && e !== w && this._(e) : e._$litType$ !== void 0 ? this.$(e) : e.nodeType !== void 0 ? this.T(e) : Xe(e) ? this.k(e) : this._(e);
  }
  O(e) {
    return this._$AA.parentNode.insertBefore(e, this._$AB);
  }
  T(e) {
    this._$AH !== e && (this._$AR(), this._$AH = this.O(e));
  }
  _(e) {
    this._$AH !== _ && P(this._$AH) ? this._$AA.nextSibling.data = e : this.T(y.createTextNode(e)), this._$AH = e;
  }
  $(e) {
    let { values: t, _$litType$: i } = e, s = typeof i == "number" ? this._$AC(e) : (i.el === void 0 && (i.el = R.createElement(Ee(i.h, i.h[0]), this.options)), i);
    if (this._$AH?._$AD === s) this._$AH.p(t);
    else {
      let o = new G(s, this), n = o.u(this.options);
      o.p(t), this.T(n), this._$AH = o;
    }
  }
  _$AC(e) {
    let t = we.get(e.strings);
    return t === void 0 && we.set(e.strings, t = new R(e)), t;
  }
  k(e) {
    X(this._$AH) || (this._$AH = [], this._$AR());
    let t = this._$AH, i, s = 0;
    for (let o of e) s === t.length ? t.push(i = new r(this.O(j()), this.O(j()), this, this.options)) : i = t[s], i._$AI(o), s++;
    s < t.length && (this._$AR(i && i._$AB.nextSibling, s), t.length = s);
  }
  _$AR(e = this._$AA.nextSibling, t) {
    for (this._$AP?.(!1, !0, t); e !== this._$AB; ) {
      let i = ge(e).nextSibling;
      ge(e).remove(), e = i;
    }
  }
  setConnected(e) {
    this._$AM === void 0 && (this._$Cv = e, this._$AP?.(e));
  }
}, S = class {
  get tagName() {
    return this.element.tagName;
  }
  get _$AU() {
    return this._$AM._$AU;
  }
  constructor(e, t, i, s, o) {
    this.type = 1, this._$AH = _, this._$AN = void 0, this.element = e, this.name = t, this._$AM = s, this.options = o, i.length > 2 || i[0] !== "" || i[1] !== "" ? (this._$AH = Array(i.length - 1).fill(new String()), this.strings = i) : this._$AH = _;
  }
  _$AI(e, t = this, i, s) {
    let o = this.strings, n = !1;
    if (o === void 0) e = x(this, e, t, 0), n = !P(e) || e !== this._$AH && e !== w, n && (this._$AH = e);
    else {
      let l = e, d, h;
      for (e = o[0], d = 0; d < o.length - 1; d++) h = x(this, l[i + d], t, d), h === w && (h = this._$AH[d]), n ||= !P(h) || h !== this._$AH[d], h === _ ? e = _ : e !== _ && (e += (h ?? "") + o[d + 1]), this._$AH[d] = h;
    }
    n && !s && this.j(e);
  }
  j(e) {
    e === _ ? this.element.removeAttribute(this.name) : this.element.setAttribute(this.name, e ?? "");
  }
}, Q = class extends S {
  constructor() {
    super(...arguments), this.type = 3;
  }
  j(e) {
    this.element[this.name] = e === _ ? void 0 : e;
  }
}, K = class extends S {
  constructor() {
    super(...arguments), this.type = 4;
  }
  j(e) {
    this.element.toggleAttribute(this.name, !!e && e !== _);
  }
}, J = class extends S {
  constructor(e, t, i, s, o) {
    super(e, t, i, s, o), this.type = 5;
  }
  _$AI(e, t = this) {
    if ((e = x(this, e, t, 0) ?? _) === w) return;
    let i = this._$AH, s = e === _ && i !== _ || e.capture !== i.capture || e.once !== i.once || e.passive !== i.passive, o = e !== _ && (i === _ || s);
    s && this.element.removeEventListener(this.name, this, i), o && this.element.addEventListener(this.name, this, e), this._$AH = e;
  }
  handleEvent(e) {
    typeof this._$AH == "function" ? this._$AH.call(this.options?.host ?? this.element, e) : this._$AH.handleEvent(e);
  }
}, Y = class {
  constructor(e, t, i) {
    this.element = e, this.type = 6, this._$AN = void 0, this._$AM = t, this.options = i;
  }
  get _$AU() {
    return this._$AM._$AU;
  }
  _$AI(e) {
    x(this, e);
  }
};
var tt = Z.litHtmlPolyfillSupport;
tt?.(R, O), (Z.litHtmlVersions ??= []).push("3.3.3");
var Ce = (r, e, t) => {
  let i = t?.renderBefore ?? e, s = i._$litPart$;
  if (s === void 0) {
    let o = t?.renderBefore ?? null;
    i._$litPart$ = s = new O(e.insertBefore(j(), o), o, void 0, t ?? {});
  }
  return s._$AI(r), s;
};

// node_modules/lit-element/lit-element.js
var te = globalThis, b = class extends f {
  constructor() {
    super(...arguments), this.renderOptions = { host: this }, this._$Do = void 0;
  }
  createRenderRoot() {
    let e = super.createRenderRoot();
    return this.renderOptions.renderBefore ??= e.firstChild, e;
  }
  update(e) {
    let t = this.render();
    this.hasUpdated || (this.renderOptions.isConnected = this.isConnected), super.update(e), this._$Do = Ce(t, this.renderRoot, this.renderOptions);
  }
  connectedCallback() {
    super.connectedCallback(), this._$Do?.setConnected(!0);
  }
  disconnectedCallback() {
    super.disconnectedCallback(), this._$Do?.setConnected(!1);
  }
  render() {
    return w;
  }
};
b._$litElement$ = !0, b.finalized = !0, te.litElementHydrateSupport?.({ LitElement: b });
var it = te.litElementPolyfillSupport;
it?.({ LitElement: b });
(te.litElementVersions ??= []).push("4.2.2");

// frontend/locales/en.json
var N = {
  panel_title: "Heima",
  overview: "Overview",
  house: "House",
  devices: "Devices",
  people: "People",
  automations: "Automations",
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
  health_error_admin: "Heima has a problem. Check its health entity.",
  health_error_public: "Heima has a problem and may not act as expected",
  health_degraded: "Heima is degraded. Check its health entity.",
  status: "Status",
  health_chip_ok: "Healthy",
  health_chip_degraded: "Limited",
  health_chip_error: "Problem",
  load_error: "Could not load Heima objects.",
  add_object: "Add {kind}",
  new_object: "New {kind}",
  object_id: "Object ID",
  add_item: "Add item",
  remove_item: "Remove item",
  stage_edit: "Keep edit in this session",
  yes: "Yes",
  no: "No",
  "kind.room": "Room",
  "kind.sensor": "Sensor",
  "kind.actuator": "Light",
  "kind.fusion_rule": "Fusion rule",
  "kind.person": "Person",
  "kind.reaction": "Reaction",
  "kind.guard_profile": "Guard profile",
  "staging_error.required": "This value is required.",
  "staging_error.invalid_type": "This value has the wrong type.",
  "staging_error.invalid_value": "This value is invalid.",
  "staging_error.out_of_range": "This value is out of range.",
  "staging_error.unknown_reference": "The referenced {reference_kind} does not exist.",
  "staging_error.duplicate": "This value is already used.",
  "staging_error.conflict": "This edit conflicts with the current configuration.",
  "staging_error.unsupported": "This value is not supported.",
  "field.room_id": "Room ID",
  "field.ha_area_id": "HA area ID",
  "field.display_name": "Name",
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
  "field.capability_id": "Capability ID",
  "field.version": "Version",
  "field.pass_value": "Pass value",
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
  "staging_error.range_bounds": "Allowed: {min}\u2013{max}.",
  loading: "Loading\u2026",
  "reaction_descriptor.routine.actuation_bundle.label": "Routine actuation bundle",
  "field.minimum_delay_seconds": "Minimum delay (seconds)",
  "field.seed_delay_seconds": "Initial delay (seconds)",
  "scope.room": "Room",
  "scope.casa": "Whole house",
  "timing_path.none": "No delay",
  "timing_path.room_vacancy_return_delay": "Return after room becomes vacant",
  descriptor_provided: "Provided by the registered Reaction descriptor.",
  "action_intent.light_state": "Set light state",
  change_set: "Session changes",
  preview_changes: "Preview",
  apply_changes: "Apply changes",
  what_changes: "What changes",
  house_effects: "Effects on the house",
  blocking_errors: "Blocking errors",
  no_effects: "No other parts of the house are affected.",
  no_errors: "No blocking errors.",
  open_related: "Open related section",
  "impact.breaking": "{id} needs review and may return to trial, requiring promotion and consent again.",
  "impact.semantic_only": "{id} changes meaning; review its behavior.",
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
  remove_consent_authority_first: "Remove {id} from household consent authority first."
};

// frontend/locales/it.json
var ke = {
  panel_title: "Heima",
  overview: "Panoramica",
  house: "Casa",
  devices: "Dispositivi",
  people: "Persone",
  automations: "Automazioni",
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
  health_error_admin: "Heima ha un problema. Controlla l'entit\xE0 di salute.",
  health_error_public: "Heima ha un problema e potrebbe non funzionare come previsto",
  health_degraded: "Heima funziona in modo limitato. Controlla l'entit\xE0 di salute.",
  status: "Stato",
  health_chip_ok: "Regolare",
  health_chip_degraded: "Limitato",
  health_chip_error: "Problema",
  load_error: "Impossibile caricare gli oggetti Heima.",
  add_object: "Aggiungi {kind}",
  new_object: "Nuovo {kind}",
  object_id: "ID oggetto",
  add_item: "Aggiungi elemento",
  remove_item: "Rimuovi elemento",
  stage_edit: "Mantieni la modifica in questa sessione",
  yes: "S\xEC",
  no: "No",
  "kind.room": "Stanza",
  "kind.sensor": "Sensore",
  "kind.actuator": "Luce",
  "kind.fusion_rule": "Regola Fusion",
  "kind.person": "Persona",
  "kind.reaction": "Reaction",
  "kind.guard_profile": "Profilo di guardia",
  "staging_error.required": "Questo valore \xE8 obbligatorio.",
  "staging_error.invalid_type": "Questo valore ha un tipo non valido.",
  "staging_error.invalid_value": "Questo valore non \xE8 valido.",
  "staging_error.out_of_range": "Questo valore \xE8 fuori intervallo.",
  "staging_error.unknown_reference": "Il riferimento {reference_kind} non esiste.",
  "staging_error.duplicate": "Questo valore \xE8 gi\xE0 utilizzato.",
  "staging_error.conflict": "Questa modifica \xE8 in conflitto con la configurazione corrente.",
  "staging_error.unsupported": "Questo valore non \xE8 supportato.",
  "field.room_id": "ID stanza",
  "field.ha_area_id": "ID area HA",
  "field.display_name": "Nome",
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
  "field.capability_id": "ID capacit\xE0",
  "field.version": "Versione",
  "field.pass_value": "Valore valido",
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
  "staging_error.range_bounds": "Consentito: {min}\u2013{max}.",
  loading: "Caricamento\u2026",
  "reaction_descriptor.routine.actuation_bundle.label": "Gruppo di attuazioni di routine",
  "field.minimum_delay_seconds": "Ritardo minimo (secondi)",
  "field.seed_delay_seconds": "Ritardo iniziale (secondi)",
  "scope.room": "Stanza",
  "scope.casa": "Intera casa",
  "timing_path.none": "Nessun ritardo",
  "timing_path.room_vacancy_return_delay": "Ritorno dopo lo svuotamento della stanza",
  descriptor_provided: "Fornito dal descrittore Reaction registrato.",
  "action_intent.light_state": "Imposta lo stato della luce",
  change_set: "Modifiche della sessione",
  preview_changes: "Anteprima",
  apply_changes: "Applica modifiche",
  what_changes: "Cosa cambia",
  house_effects: "Effetti sul resto della casa",
  blocking_errors: "Errori bloccanti",
  no_effects: "Nessun'altra parte della casa \xE8 coinvolta.",
  no_errors: "Nessun errore bloccante.",
  open_related: "Apri sezione collegata",
  "impact.breaking": "{id} richiede una revisione e pu\xF2 tornare in prova, con nuova promozione e consenso.",
  "impact.semantic_only": "{id} cambia significato; controllane il comportamento.",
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
  remove_consent_authority_first: "Rimuovi prima {id} dall\u2019autorit\xE0 di consenso della casa."
};

// frontend/src/addresses.js
var A = Object.freeze({
  overview: {},
  house: { room: !0, opening: !0, zone: !0, map: !1 },
  devices: { sensor: !0, actuator: !0, fusion_rule: !0 },
  people: { person: !0, consent_authority: !1 },
  automations: { reaction: !0, proposal: !0, guard_profile: !0 }
}), je = Object.freeze(Object.keys(A));
function M(r) {
  let e;
  try {
    e = new URL(r, "http://heima.local");
  } catch {
    return { section: "overview" };
  }
  let t = e.pathname.split("/").filter(Boolean);
  if (t[0] !== "heima" || t.length > 4 || !Object.hasOwn(A, t[1])) return { section: "overview" };
  let i = t[1];
  if (t.length === 2) return { section: i };
  let s = t[2];
  if (!Object.hasOwn(A[i], s)) return { section: "overview" };
  if (t.length === 3) return { section: i, type: s };
  if (!A[i][s]) return { section: "overview" };
  let o;
  try {
    o = decodeURIComponent(t[3]);
  } catch {
    return { section: "overview" };
  }
  return o ? { section: i, type: s, id: o } : { section: "overview" };
}
function Pe(r, e, t) {
  return Object.hasOwn(A, r) ? e === void 0 ? `/heima/${r}` : Object.hasOwn(A[r], e) ? t === void 0 ? `/heima/${r}/${e}` : !A[r][e] || !t ? "/heima/overview" : `/heima/${r}/${e}/${encodeURIComponent(t)}` : "/heima/overview" : "/heima/overview";
}

// frontend/src/state.js
function Re(r, e) {
  return e ? r.composed_generation_id === null ? "unconfigured" : "ready" : "unreachable";
}
function Oe(r, e) {
  return r === "error" ? e.includes("administrator") ? "health_error_admin" : "health_error_public" : r === "degraded" && e.includes("administrator") ? "health_degraded" : null;
}
function Ie(r) {
  let e = Object.entries(r?.entities || {}).find(
    ([, i]) => i.platform === "heima" && i.translation_key === "health"
  ), t = e?.[1].entity_id || e?.[0];
  return t ? r?.states?.[t]?.state : void 0;
}

// frontend/src/forms.js
var se = Object.freeze({
  house: ["room"],
  devices: ["sensor", "actuator", "fusion_rule"],
  people: ["person"],
  automations: ["guard_profile", "reaction"]
}), De = Object.freeze({
  room: "room_id",
  sensor: "sensor_id",
  actuator: "actuator_id",
  fusion_rule: "fusion_id",
  person: "ha_person_id"
}), re = Object.freeze([
  "to_true",
  "to_false",
  "unavailable_grace",
  "maximum_delay_seconds",
  "minimum_delay_seconds",
  "seed_delay_seconds",
  "support"
]);
function ot(r) {
  return r === "reaction" || r === "guard_profile" ? "layer5" : "layer2";
}
function Ue(r, e) {
  let t = { scope: "room", room_id: "" };
  switch (r) {
    case "room":
      return { room_id: "", ha_area_id: null, display_name: "", floor: 0, enclosure: "interior" };
    case "sensor":
      return {
        sensor_id: "",
        entity_id: "",
        where: t,
        fact_type: "",
        mapping: { on: !0, off: !1 },
        default: !1,
        physical_evidence_admission: "immediate",
        correlation_group: "",
        recovery_observation: "observed"
      };
    case "actuator":
      return {
        actuator_id: "",
        entity_id: "",
        where: t,
        hold_duration: 1800,
        channels: [{
          controlled_channel: "on_off",
          channel_kind: "light",
          observable_state_contract_id: "light_state_v1",
          actuation_adapter_id: "ha_light_v1",
          hold_scope: "channel"
        }]
      };
    case "fusion_rule":
      return {
        fusion_id: "",
        inputs: [{ fact_type: "", where: t }],
        configuration: { bindings: [{
          input_index: 0,
          role: "primary",
          true_weight: 1,
          false_weight: 1,
          required_for_false: !0
        }], true_threshold: 1, false_threshold: 1 },
        where: t,
        stability: { to_true: null, to_false: null, unavailable_grace: null }
      };
    case "person":
      return { ha_person_id: "", household_role: "resident", ha_user_id: null };
    case "guard_profile":
      return { subject: t, bindings: [{
        capability_id: "occupancy",
        version: "1",
        fact_type: "occupancy",
        where: { scope: "casa", room_id: null },
        pass_value: "present"
      }] };
    case "reaction":
      return e ? {
        reaction_descriptor_id: e.reaction_descriptor_id,
        reaction_descriptor_version: e.version,
        subject: t,
        trigger: {
          kind: "state_transition",
          fact_type: "occupancy",
          where: structuredClone(t),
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
      } : null;
    default:
      return null;
  }
}
function oe(r, e, t) {
  return {
    owner_layer: ot(r),
    object_kind: r,
    object_id: e,
    operation: "add",
    expected_fingerprint: null,
    payload: t
  };
}
function ne(r, e, t = "") {
  return De[r] ? e[De[r]] : t;
}
function ze(r, e, t) {
  let i = structuredClone(r), s = e.slice(1).split("/"), o = i;
  for (let d of s.slice(0, -1)) o = o[d];
  let n = s.at(-1), l = o[n];
  return o[n] = typeof l == "boolean" ? t === "true" : typeof l == "number" ? t === "" ? null : Number(t) : l === null ? t === "" ? null : re.includes(n) ? Number(t) : t : t, n === "scope" && Object.hasOwn(o, "room_id") && (t === "casa" ? o.room_id = null : t === "room" && o.room_id === null && (o.room_id = "")), s[0] === "subject" && i.trigger && (i.trigger.where = structuredClone(i.subject)), e === "/timing_path_id" && (t ? (i.minimum_delay_seconds ??= null, i.seed_delay_seconds ??= null, i.trigger.from_value = "present", i.trigger.to_value = "absent") : (i.timing_path_id = null, delete i.minimum_delay_seconds, delete i.seed_delay_seconds, i.maximum_delay_seconds = null)), i;
}
function L(r, e) {
  let t = (i) => [i.owner_layer, i.object_kind, i.object_id].join("\0");
  return [...r.filter((i) => t(i) !== t(e)), e].sort((i, s) => t(i) < t(s) ? -1 : t(i) > t(s) ? 1 : 0);
}
function I(r, e) {
  return { base_composed_generation_id: r, edits: e };
}
function ae(r) {
  let e = r[0]?.composed_generation_id;
  if (e === void 0 || r.some((t) => t.composed_generation_id !== e))
    throw new Error("Inconsistent object query generation");
  return e;
}
function He(r, e) {
  return r.filter((t) => t.field_path === e);
}
function ie(r, e = "", t = /* @__PURE__ */ new Set()) {
  for (let [i, s] of Object.entries(r)) {
    let o = `${e}/${i}`;
    t.add(o), !(i === "canonical_envelope" || s === null || typeof s != "object") && (Array.isArray(s) ? s.forEach((n, l) => {
      t.add(`${o}/${l}`), n !== null && typeof n == "object" && ie(n, `${o}/${l}`, t);
    }) : ie(s, o, t));
  }
  return t;
}
function Te(r, e) {
  let t = ie(e);
  return r.filter((i) => i.field_path === null || !t.has(i.field_path));
}

// frontend/src/change-set.js
function Ne(r) {
  return r.length > 0;
}
function le(r) {
  return !!r?.impact && r.errors.length === 0;
}
function Me(r) {
  return r.impact.entries.length ? r.impact_fingerprint : null;
}
function Le(r, e = globalThis.crypto) {
  return r || (e.randomUUID ? e.randomUUID() : Array.from(e.getRandomValues(new Uint8Array(16)), (t) => t.toString(16).padStart(2, "0")).join(""));
}
function Fe(r, e) {
  let t = [];
  return { edits: r.map((s) => {
    let o = (e[s.object_kind] || []).find(
      (n) => n.object_id === s.object_id
    );
    return s.operation === "add" ? (o && t.push({ edit: s, current: o }), s) : ((!o || o.fingerprint !== s.expected_fingerprint) && t.push({ edit: s, current: o || null }), s);
  }), conflicts: t };
}
function qe(r, e) {
  return r.filter((t) => !(t.owner_layer === e.owner_layer && t.object_kind === e.object_kind && t.object_id === e.object_id));
}

// frontend/src/panel.js
var nt = { en: N, it: ke }, de = class extends b {
  static properties = {
    hass: { attribute: !1 },
    _session: { state: !0 },
    _reachable: { state: !0 },
    _address: { state: !0 },
    _items: { state: !0 },
    _selected: { state: !0 },
    _draft: { state: !0 },
    _errors: { state: !0 },
    _dataError: { state: !0 },
    _descriptors: { state: !0 },
    _validationUnavailable: { state: !0 },
    _loadingData: { state: !0 },
    _preview: { state: !0 },
    _changeError: { state: !0 },
    _conflicts: { state: !0 },
    _busyChange: { state: !0 }
  };
  constructor() {
    super(), this._session = null, this._reachable = !1, this._address = M(window.location.href), this._loading = !1, this._items = {}, this._selected = null, this._draft = null, this._errors = [], this._dataError = !1, this._descriptors = [], this._validationUnavailable = !1, this._loadingData = !1, this._edits = [], this._baseGeneration = void 0, this._loadSerial = 0, this._validateSerial = 0, this._preview = null, this._changeError = null, this._conflicts = [], this._busyChange = !1, this._operationId = null, this._onBeforeUnload = (e) => {
      Ne(this._edits) && (e.preventDefault(), e.returnValue = "");
    }, this._onPopState = () => {
      this._selected = null, this._address = M(window.location.href);
    }, this._onOnline = () => this._loadSession();
  }
  connectedCallback() {
    super.connectedCallback(), window.addEventListener("popstate", this._onPopState), window.addEventListener("online", this._onOnline), window.addEventListener("beforeunload", this._onBeforeUnload), this._loadSession();
  }
  disconnectedCallback() {
    window.removeEventListener("popstate", this._onPopState), window.removeEventListener("online", this._onOnline), window.removeEventListener("beforeunload", this._onBeforeUnload), super.disconnectedCallback();
  }
  updated(e) {
    e.has("hass") && (this.hass?.connection?.connected === !1 ? this._reachable = !1 : (!this._session || !this._reachable) && this._loadSession()), (e.has("_address") || e.has("_session")) && this._loadObjects();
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
    return ((nt[i] || N)[e] || N[e] || "").replace(/\{([a-z_]+)\}/g, (o, n) => String(t[n] ?? ""));
  }
  _navigate(e, t, i) {
    let s = Pe(e, t, i);
    window.history.pushState({}, "", s), this._address = M(s), this._selected = null, this._draft = null, this._errors = [];
  }
  async _loadObjects() {
    let e = this._session?.roles || [], t = se[this._address.section];
    if (!this.hass || !e.includes("administrator") || !t) {
      ++this._loadSerial, this._selected = null;
      return;
    }
    let i = ++this._loadSerial;
    this._dataError = !1, this._loadingData = !0;
    try {
      let s = await Promise.all(t.map((l) => this.hass.callWS({ type: "heima/v3/objects/list", object_kind: l }))), o = this._address.section === "automations" ? (await this.hass.callWS({ type: "heima/v3/reactions/descriptors" })).descriptors : [];
      if (i !== this._loadSerial) return;
      let n = ae(s);
      if (this._edits.length || (this._baseGeneration = n), this._items = Object.fromEntries(t.map((l, d) => [l, s[d].objects])), this._descriptors = o, this._selected = null, this._address.id) {
        let l = await this.hass.callWS({
          type: "heima/v3/objects/get",
          object_kind: this._address.type,
          object_id: this._address.id
        });
        if (l.composed_generation_id !== n) throw new Error("Stale object query");
        i === this._loadSerial && (this._selected = l.object);
      }
    } catch {
      i === this._loadSerial && (this._dataError = !0);
    } finally {
      i === this._loadSerial && (this._loadingData = !1);
    }
  }
  _startDraft(e, t = null) {
    let i = Ue(e, t);
    i && (this._draft = { kind: e, id: "", payload: i, descriptor: t }, this._errors = [], this._validationUnavailable = !1);
  }
  _setId(e) {
    this._draft = { ...this._draft, id: e.target.value }, this._validateDraft();
  }
  _setField(e, t) {
    this._draft = { ...this._draft, payload: ze(this._draft.payload, e, t) }, this._validateDraft();
  }
  _changeArray(e, t) {
    let i = structuredClone(this._draft), s = e.slice(1).split("/"), o = i.payload;
    for (let n of s) o = o[n];
    t === null ? o.push(structuredClone(o[0])) : o.splice(t, 1), this._draft = i, this._validateDraft();
  }
  async _validateDraft() {
    let e = this._draft, t = e && ne(e.kind, e.payload, e.id);
    if (!t) {
      this._errors = [];
      return;
    }
    let i = oe(e.kind, t, e.payload), s = L(this._edits, i), o = ++this._validateSerial;
    this._validationUnavailable = !1;
    try {
      let n = await this.hass.callWS({
        type: "heima/v3/change_set/validate_edit",
        edit: i,
        change_set: I(this._baseGeneration, s)
      });
      o === this._validateSerial && (this._errors = n.errors);
    } catch {
      o === this._validateSerial && (this._validationUnavailable = !0);
    }
  }
  async _stageDraft() {
    ++this._validateSerial;
    let { kind: e, id: t, payload: i } = this._draft, s = ne(e, i, t);
    if (!s) {
      this._errors = [{ field_path: null, code: "required", params: {} }];
      return;
    }
    let o = oe(e, s, i), n = L(this._edits, o);
    try {
      let l = await this.hass.callWS({
        type: "heima/v3/change_set/validate_edit",
        edit: o,
        change_set: I(this._baseGeneration, n)
      });
      if (this._errors = l.errors, l.errors.length) return;
      this._edits = n, this._preview = null, this._operationId = null, this._changeError = null, this._draft = null, this._validationUnavailable = !1, this.requestUpdate();
    } catch {
      this._validationUnavailable = !0;
    }
  }
  _discardEdit(e) {
    this._edits = qe(this._edits, e), this._conflicts = this._conflicts.filter((t) => t.edit !== e), this._conflicts.length || (this._changeError = null), this._preview = null, this._operationId = null, this.requestUpdate();
  }
  _editStagedAdd(e) {
    let t = this._descriptors.find((i) => i.reaction_descriptor_id === e.payload?.reaction_descriptor_id) || null;
    this._draft = {
      kind: e.object_kind,
      id: e.object_id,
      payload: structuredClone(e.payload),
      descriptor: t
    }, this._discardEdit(e);
  }
  async _previewChanges() {
    if (!(!this._edits.length || this._busyChange)) {
      this._busyChange = !0, this._changeError = null, this._preview = null;
      try {
        this._preview = await this.hass.callWS({
          type: "heima/v3/change_set/preview",
          change_set: I(this._baseGeneration, this._edits)
        });
      } catch (e) {
        this._changeError = e.code === "conflict" ? "base_changed" : "preview_failed", e.code === "conflict" && await this._rebaseChanges();
      } finally {
        this._busyChange = !1;
      }
    }
  }
  async _rebaseChanges() {
    try {
      let e = [...new Set(this._edits.map((l) => l.object_kind))], t = await Promise.all(e.map((l) => this.hass.callWS({ type: "heima/v3/objects/list", object_kind: l }))), i = ae(t), s = Object.fromEntries(e.map((l, d) => [l, t[d].objects])), { edits: o, conflicts: n } = Fe(this._edits, s);
      this._edits = o, this._conflicts = n, this._baseGeneration = i, this._preview = null, this._operationId = null, n.length ? this._changeError = "resolve_conflicts" : (this._changeError = null, this._busyChange = !1, await this._previewChanges()), this.requestUpdate();
    } catch {
      this._changeError = "rebase_failed";
    }
  }
  async _applyChanges() {
    if (!(!le(this._preview) || this._conflicts.length || this._busyChange)) {
      this._busyChange = !0, this._changeError = null, this._operationId = Le(this._operationId);
      try {
        await this.hass.callWS({
          type: "heima/v3/change_set/apply",
          change_set: I(this._baseGeneration, this._edits),
          impact_fingerprint: Me(this._preview),
          operation_id: this._operationId
        }), this._edits = [], this._preview = null, this._conflicts = [], this._operationId = null, await this._loadSession(), await this._loadObjects();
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
    return a`<section class="change-set" aria-label=${this._t("change_set")}>
      <strong>${this._t("staged_count", { count: this._edits.length })}</strong>
      <ul>${this._edits.map((t) => a`<li>
        ${this._t(`operation.${t.operation}`)} ${this._t(`kind.${t.object_kind}`)} ${t.object_id}
        ${t.operation === "add" ? a`<button @click=${() => this._editStagedAdd(t)}>
          ${this._t("edit_again")}</button>` : ""}
        <button @click=${() => this._discardEdit(t)}>${this._t("discard_edit")}</button>
      </li>`)}</ul>
      <button ?disabled=${this._busyChange || !!this._conflicts.length}
        @click=${() => this._previewChanges()}>${this._t("preview_changes")}</button>
      ${this._changeError ? a`<p role="alert">${this._t(this._changeError)}</p>` : ""}
      ${this._conflicts.map(({ edit: t, current: i }) => a`<p role="alert">
        ${this._t("edit_conflict", { kind: this._t(`kind.${t.object_kind}`), id: t.object_id })}
        ${i ? this._t("current_definition", { value: JSON.stringify(i.definition) }) : this._t("object_removed")}
        ${t.operation === "add" ? a`<button @click=${() => this._editStagedAdd(t)}>
          ${this._t("edit_again")}</button>` : ""}
        <button @click=${() => this._discardEdit(t)}>${this._t("discard_edit")}</button></p>`)}
      ${e ? a`<div class="preview">
        <section><h3>${this._t("what_changes")}</h3>
          ${(e.changes || []).map((t) => a`<article><strong>${this._t(`kind.${t.object_kind}`)} ${t.object_id}</strong>
            <span>${this._t(`operation.${t.operation}`)}</span>
            <ul>${t.fields.map((i) => a`<li>${i.field_path}:
              ${JSON.stringify(i.old)} → ${JSON.stringify(i.new)}</li>`)}</ul></article>`)}</section>
        <section><h3>${this._t("house_effects")}</h3>
          ${e.impact?.entries.length ? e.impact.entries.map((t) => a`<p>
            ${this._t(`impact.${t.classification}`, { id: t.consumer_id })}
            <button @click=${() => this._navigate(t.layer === "layer5" ? "automations" : "devices")}>
              ${this._t("open_related")}</button></p>`) : a`<p>${this._t("no_effects")}</p>`}</section>
        <section><h3>${this._t("blocking_errors")}</h3>
          ${e.errors.length ? e.errors.map((t) => a`<p role="alert">
            ${t.params?.reference_kind === "household_consent_authority" ? a`${this._t("remove_consent_authority_first", { id: t.object_id })}
                <button @click=${() => this._navigate("people")}>${this._t("open_related")}</button>` : this._t(`staging_error.${t.code}`, t.params)}
            ${t.field_path || ""}</p>`) : a`<p>${this._t("no_errors")}</p>`}</section>
        <button ?disabled=${this._busyChange || !le(e)}
          @click=${() => this._applyChanges()}>${this._t("apply_changes")}</button>
      </div>` : ""}
    </section>`;
  }
  _renderErrors(e) {
    return He(this._errors, e).map((t) => this._renderError(t));
  }
  _renderError(e) {
    return a`<span class="field-error" role="alert">${this._t(`staging_error.${e.code}`, e.params)}
      ${e.code === "out_of_range" && e.params?.min !== void 0 && e.params?.max !== void 0 ? this._t("staging_error.range_bounds", e.params) : ""}</span>`;
  }
  _renderField(e, t, i) {
    return Array.isArray(t) ? a`<fieldset><legend>${this._t(`field.${e}`)}</legend>
      ${this._renderErrors(i)}
      ${t.map((s, o) => a`<div class="array-item">
        ${this._renderErrors(`${i}/${o}`)}
        ${this._renderFields(s, `${i}/${o}`)}
        ${t.length > 1 ? a`<button @click=${() => this._changeArray(i, o)}>${this._t("remove_item")}</button>` : ""}</div>`)}
      ${t.length && (i !== "/bundle" || t.length < this._draft?.descriptor?.max_actuation_members) ? a`<button @click=${() => this._changeArray(i, null)}>${this._t("add_item")}</button>` : ""}
    </fieldset>` : e === "canonical_envelope" ? a`<fieldset><legend>${this._t(`field.${e}`)}</legend>
      <p>${this._t("descriptor_provided")}</p>${this._renderErrors(i)}</fieldset>` : t !== null && typeof t == "object" ? a`<fieldset>
      <legend>${this._t(`field.${e}`)}</legend>${this._renderErrors(i)}
      ${this._renderFields(t, i)}</fieldset>` : a`<label>${this._t(`field.${e}`)}
      ${e === "reaction_descriptor_id" || e === "reaction_descriptor_version" ? a`<input .value=${String(t)} readonly>` : e === "action_intent" ? a`<select .value=${t}
          @change=${(s) => this._setField(i, s.target.value)}>
          ${(this._draft?.descriptor?.legal_action_intents || []).map((s) => a`
            <option value=${s}>${this._t(`action_intent.${s}`)}</option>`)}</select>` : e === "timing_path_id" ? a`<select .value=${t || ""}
        @change=${(s) => this._setField(i, s.target.value)}>
        <option value="">${this._t("timing_path.none")}</option>
        ${Object.keys(this._draft?.descriptor?.delay_timer_paths || {}).map((s) => a`
          <option value=${s}>${this._t(`timing_path.${s}`)}</option>`)}</select>` : e === "scope" ? a`<select .value=${t}
          @change=${(s) => this._setField(i, s.target.value)}>
          <option value="room">${this._t("scope.room")}</option>
          <option value="casa">${this._t("scope.casa")}</option></select>` : typeof t == "boolean" ? a`<select .value=${String(t)}
        @change=${(s) => this._setField(i, s.target.value)}>
        <option value="true">${this._t("yes")}</option><option value="false">${this._t("no")}</option></select>` : a`<input .value=${t === null ? "" : String(t)}
          type=${typeof t == "number" || re.includes(e) ? "number" : "text"}
          @input=${(s) => this._setField(i, s.target.value)}>`}
      ${this._renderErrors(i)}</label>`;
  }
  _renderFields(e, t = "") {
    return Object.entries(e).map(([i, s]) => this._renderField(i, s, `${t}/${i}`));
  }
  _renderAdmin(e) {
    let t = se[e];
    return t ? this._dataError ? a`<div role="alert">${this._t("load_error")}
      <button @click=${() => this._loadObjects()}>${this._t("retry")}</button></div>` : a`${t.map((i) => a`<section class="object-list">
      <h3>${this._t(`kind.${i}`)}</h3>
      ${(this._items[i] || []).map((s) => a`<button
        @click=${() => this._navigate(e, i, s.object_id)}>${s.object_id}</button>`)}
      ${i === "reaction" ? this._descriptors.map((s) => a`<button
        ?disabled=${this._loadingData || this._baseGeneration === void 0}
        @click=${() => this._startDraft(i, s)}>${this._t(
      "add_object",
      { kind: this._t(s.label_key) }
    )}</button>`) : a`<button ?disabled=${this._loadingData || this._baseGeneration === void 0}
        @click=${() => this._startDraft(i)}>${this._t("add_object", { kind: this._t(`kind.${i}`) })}</button>`}
    </section>`)}` : a`<div class="empty">${this._t("section_later")}</div>`;
  }
  _renderInspector() {
    return this._draft ? a`<h2>${this._t("new_object", { kind: this._t(`kind.${this._draft.kind}`) })}</h2>
      ${this._draft.kind === "reaction" ? a`<p>${this._t(this._draft.descriptor.label_key)}</p>` : ""}
      ${this._draft.kind === "reaction" || this._draft.kind === "guard_profile" ? a`
        <label>${this._t("object_id")}<input .value=${this._draft.id} @input=${this._setId}></label>` : ""}
      ${this._validationUnavailable ? a`<p role="alert">${this._t("validation_unavailable")}</p>` : ""}
      ${Te(this._errors, this._draft.payload).map((e) => this._renderError(e))}
      ${this._renderFields(this._draft.payload)}
      <button @click=${() => this._stageDraft()}>${this._t("stage_edit")}</button>` : this._address.id && !this._selected ? a`<h2>${this._t("inspector")}</h2>
      <p>${this._t(this._loadingData ? "loading" : "unavailable_item")}</p>` : this._selected ? a`<h2>${this._t("inspector")}</h2>
      <p>${this._selected.object_id}</p>` : a`<h2>${this._t("inspector")}</h2><p>${this._t("select_item")}</p>
      ${this._edits.length ? a`<p>${this._t("staged_count", { count: this._edits.length })}</p>` : ""}`;
  }
  render() {
    let e = Re(this._session, this._reachable), t = this._session?.roles || [], i = t.includes("administrator"), s = i ? this._address.section : "overview", o = Ie(this.hass), n = e === "ready" ? Oe(o, t) : null;
    return e === "unreachable" ? a`
      <main class="center" role="alert"><h1>${this._t("unreachable")}</h1>
        <button @click=${() => this._loadSession()}>${this._t("retry")}</button></main>` : a`
      <header><h1>${this._t("panel_title")}</h1>
        ${["ok", "degraded", "error"].includes(o) ? a`<span class="chip">${this._t("status")}: ${this._t(`health_chip_${o}`)}</span>` : ""}</header>
      ${i ? a`<nav aria-label=${this._t("panel_title")}>
        ${je.map((l) => a`<button class=${s === l ? "selected" : ""}
          @click=${() => this._navigate(l)}>${this._t(l)}</button>`)}</nav>` : ""}
      ${n ? a`<div class="banner" role="status">${this._t(n)}</div>` : ""}
      ${i ? this._renderChanges() : ""}
      <div class="layout"><main>
        <h2>${this._t(s)}</h2>
        ${!i && e === "unconfigured" ? a`<div class="empty"><p>${this._t("unconfigured_public")}</p></div>` : s === "overview" ? a`<div class="empty">${this._t(e === "unconfigured" ? "unconfigured_admin" : "section_later")}
              ${e === "unconfigured" ? a`<p><button disabled>${this._t("start_setup")}</button></p>
                <p>${this._t("setup_later")}</p>` : ""}</div>` : this._renderAdmin(s)}
      </main><aside>${this._renderInspector()}</aside></div>`;
  }
  static styles = q`
    :host { display:block; min-height:100%; color:var(--primary-text-color); background:var(--primary-background-color); font-family:var(--paper-font-body1_-_font-family, inherit); }
    header { display:flex; align-items:center; gap:12px; padding:18px 24px; border-bottom:1px solid var(--divider-color); }
    h1 { font-size:1.35rem; margin:0 auto 0 0; } h2 { font-size:1.2rem; margin:0 0 18px; }
    .chip { background:var(--secondary-background-color); border:1px solid var(--divider-color); border-radius:16px; padding:5px 10px; font-size:.8rem; }
    nav { display:flex; flex-wrap:wrap; gap:4px; padding:8px 20px; border-bottom:1px solid var(--divider-color); }
    button { color:var(--primary-text-color); background:var(--card-background-color); border:1px solid var(--divider-color); border-radius:8px; padding:9px 12px; cursor:pointer; font:inherit; }
    button.selected { color:var(--primary-color); border-color:var(--primary-color); } button:disabled { opacity:.6; cursor:default; }
    .layout { display:grid; grid-template-columns:minmax(0,1fr) 320px; gap:20px; padding:20px; }
    main, aside { min-width:0; } aside, .empty { background:var(--card-background-color); border:1px solid var(--divider-color); border-radius:12px; padding:20px; }
    aside p, .empty p { color:var(--secondary-text-color); } .banner { margin:16px 20px 0; padding:12px; border-radius:8px; background:var(--warning-color, var(--secondary-background-color)); color:var(--primary-text-color); }
    .center { display:grid; place-content:center; text-align:center; min-height:60vh; gap:14px; }
    .object-list { margin-bottom:18px; padding:16px; background:var(--card-background-color); border:1px solid var(--divider-color); border-radius:12px; }
    .object-list h3 { margin:0 0 12px; } .object-list button { margin:0 6px 6px 0; }
    aside { max-height:calc(100vh - 180px); overflow:auto; }
    label { display:block; margin:10px 0; font-size:.9rem; }
    input, select { box-sizing:border-box; width:100%; padding:7px; margin-top:4px; color:var(--primary-text-color); background:var(--primary-background-color); border:1px solid var(--divider-color); border-radius:6px; }
    fieldset { border:1px solid var(--divider-color); border-radius:8px; margin:12px 0; min-width:0; }
    legend { font-size:.9rem; } .array-item { border-bottom:1px solid var(--divider-color); padding-bottom:8px; }
    .field-error { display:block; color:var(--error-color, #b00020); font-size:.8rem; margin-top:3px; }
    .change-set { margin:16px 20px; padding:12px; border:1px solid var(--divider-color); border-radius:8px; background:var(--card-background-color); }
    .change-set button { margin-left:8px; } .preview { display:grid; grid-template-columns:repeat(3,minmax(0,1fr)); gap:12px; margin-top:12px; }
    .preview section { padding:10px; border:1px solid var(--divider-color); border-radius:8px; overflow-wrap:anywhere; }
    .preview h3 { margin-top:0; } .preview ul { padding-left:20px; }
    @media(max-width:899px) { .layout, .preview { grid-template-columns:1fr; } }
  `;
};
customElements.define("heima-v3-panel", de);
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
