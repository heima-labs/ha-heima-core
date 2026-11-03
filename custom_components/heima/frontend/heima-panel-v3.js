// node_modules/@lit/reactive-element/css-tag.js
var T = globalThis, N = T.ShadowRoot && (T.ShadyCSS === void 0 || T.ShadyCSS.nativeShadow) && "adoptedStyleSheets" in Document.prototype && "replace" in CSSStyleSheet.prototype, D = Symbol(), et = /* @__PURE__ */ new WeakMap(), E = class {
  constructor(t, e, i) {
    if (this._$cssResult$ = !0, i !== D) throw Error("CSSResult is not constructable. Use `unsafeCSS` or `css` instead.");
    this.cssText = t, this.t = e;
  }
  get styleSheet() {
    let t = this.o, e = this.t;
    if (N && t === void 0) {
      let i = e !== void 0 && e.length === 1;
      i && (t = et.get(e)), t === void 0 && ((this.o = t = new CSSStyleSheet()).replaceSync(this.cssText), i && et.set(e, t));
    }
    return t;
  }
  toString() {
    return this.cssText;
  }
}, it = (r) => new E(typeof r == "string" ? r : r + "", void 0, D), B = (r, ...t) => {
  let e = r.length === 1 ? r[0] : t.reduce((i, s, o) => i + ((n) => {
    if (n._$cssResult$ === !0) return n.cssText;
    if (typeof n == "number") return n;
    throw Error("Value passed to 'css' function must be a 'css' function result: " + n + ". Use 'unsafeCSS' to pass non-literal values, but take care to ensure page security.");
  })(s) + r[o + 1], r[0]);
  return new E(e, r, D);
}, st = (r, t) => {
  if (N) r.adoptedStyleSheets = t.map((e) => e instanceof CSSStyleSheet ? e : e.styleSheet);
  else for (let e of t) {
    let i = document.createElement("style"), s = T.litNonce;
    s !== void 0 && i.setAttribute("nonce", s), i.textContent = e.cssText, r.appendChild(i);
  }
}, I = N ? (r) => r : (r) => r instanceof CSSStyleSheet ? ((t) => {
  let e = "";
  for (let i of t.cssRules) e += i.cssText;
  return it(e);
})(r) : r;

// node_modules/@lit/reactive-element/reactive-element.js
var { is: St, defineProperty: xt, getOwnPropertyDescriptor: Et, getOwnPropertyNames: Ct, getOwnPropertySymbols: Pt, getPrototypeOf: Ot } = Object, M = globalThis, rt = M.trustedTypes, Ht = rt ? rt.emptyScript : "", kt = M.reactiveElementPolyfillSupport, C = (r, t) => r, q = { toAttribute(r, t) {
  switch (t) {
    case Boolean:
      r = r ? Ht : null;
      break;
    case Object:
    case Array:
      r = r == null ? r : JSON.stringify(r);
  }
  return r;
}, fromAttribute(r, t) {
  let e = r;
  switch (t) {
    case Boolean:
      e = r !== null;
      break;
    case Number:
      e = r === null ? null : Number(r);
      break;
    case Object:
    case Array:
      try {
        e = JSON.parse(r);
      } catch {
        e = null;
      }
  }
  return e;
} }, nt = (r, t) => !St(r, t), ot = { attribute: !0, type: String, converter: q, reflect: !1, useDefault: !1, hasChanged: nt };
Symbol.metadata ??= Symbol("metadata"), M.litPropertyMetadata ??= /* @__PURE__ */ new WeakMap();
var m = class extends HTMLElement {
  static addInitializer(t) {
    this._$Ei(), (this.l ??= []).push(t);
  }
  static get observedAttributes() {
    return this.finalize(), this._$Eh && [...this._$Eh.keys()];
  }
  static createProperty(t, e = ot) {
    if (e.state && (e.attribute = !1), this._$Ei(), this.prototype.hasOwnProperty(t) && ((e = Object.create(e)).wrapped = !0), this.elementProperties.set(t, e), !e.noAccessor) {
      let i = Symbol(), s = this.getPropertyDescriptor(t, i, e);
      s !== void 0 && xt(this.prototype, t, s);
    }
  }
  static getPropertyDescriptor(t, e, i) {
    let { get: s, set: o } = Et(this.prototype, t) ?? { get() {
      return this[e];
    }, set(n) {
      this[e] = n;
    } };
    return { get: s, set(n) {
      let h = s?.call(this);
      o?.call(this, n), this.requestUpdate(t, h, i);
    }, configurable: !0, enumerable: !0 };
  }
  static getPropertyOptions(t) {
    return this.elementProperties.get(t) ?? ot;
  }
  static _$Ei() {
    if (this.hasOwnProperty(C("elementProperties"))) return;
    let t = Ot(this);
    t.finalize(), t.l !== void 0 && (this.l = [...t.l]), this.elementProperties = new Map(t.elementProperties);
  }
  static finalize() {
    if (this.hasOwnProperty(C("finalized"))) return;
    if (this.finalized = !0, this._$Ei(), this.hasOwnProperty(C("properties"))) {
      let e = this.properties, i = [...Ct(e), ...Pt(e)];
      for (let s of i) this.createProperty(s, e[s]);
    }
    let t = this[Symbol.metadata];
    if (t !== null) {
      let e = litPropertyMetadata.get(t);
      if (e !== void 0) for (let [i, s] of e) this.elementProperties.set(i, s);
    }
    this._$Eh = /* @__PURE__ */ new Map();
    for (let [e, i] of this.elementProperties) {
      let s = this._$Eu(e, i);
      s !== void 0 && this._$Eh.set(s, e);
    }
    this.elementStyles = this.finalizeStyles(this.styles);
  }
  static finalizeStyles(t) {
    let e = [];
    if (Array.isArray(t)) {
      let i = new Set(t.flat(1 / 0).reverse());
      for (let s of i) e.unshift(I(s));
    } else t !== void 0 && e.push(I(t));
    return e;
  }
  static _$Eu(t, e) {
    let i = e.attribute;
    return i === !1 ? void 0 : typeof i == "string" ? i : typeof t == "string" ? t.toLowerCase() : void 0;
  }
  constructor() {
    super(), this._$Ep = void 0, this.isUpdatePending = !1, this.hasUpdated = !1, this._$Em = null, this._$Ev();
  }
  _$Ev() {
    this._$ES = new Promise((t) => this.enableUpdating = t), this._$AL = /* @__PURE__ */ new Map(), this._$E_(), this.requestUpdate(), this.constructor.l?.forEach((t) => t(this));
  }
  addController(t) {
    (this._$EO ??= /* @__PURE__ */ new Set()).add(t), this.renderRoot !== void 0 && this.isConnected && t.hostConnected?.();
  }
  removeController(t) {
    this._$EO?.delete(t);
  }
  _$E_() {
    let t = /* @__PURE__ */ new Map(), e = this.constructor.elementProperties;
    for (let i of e.keys()) this.hasOwnProperty(i) && (t.set(i, this[i]), delete this[i]);
    t.size > 0 && (this._$Ep = t);
  }
  createRenderRoot() {
    let t = this.shadowRoot ?? this.attachShadow(this.constructor.shadowRootOptions);
    return st(t, this.constructor.elementStyles), t;
  }
  connectedCallback() {
    this.renderRoot ??= this.createRenderRoot(), this.enableUpdating(!0), this._$EO?.forEach((t) => t.hostConnected?.());
  }
  enableUpdating(t) {
  }
  disconnectedCallback() {
    this._$EO?.forEach((t) => t.hostDisconnected?.());
  }
  attributeChangedCallback(t, e, i) {
    this._$AK(t, i);
  }
  _$ET(t, e) {
    let i = this.constructor.elementProperties.get(t), s = this.constructor._$Eu(t, i);
    if (s !== void 0 && i.reflect === !0) {
      let o = (i.converter?.toAttribute !== void 0 ? i.converter : q).toAttribute(e, i.type);
      this._$Em = t, o == null ? this.removeAttribute(s) : this.setAttribute(s, o), this._$Em = null;
    }
  }
  _$AK(t, e) {
    let i = this.constructor, s = i._$Eh.get(t);
    if (s !== void 0 && this._$Em !== s) {
      let o = i.getPropertyOptions(s), n = typeof o.converter == "function" ? { fromAttribute: o.converter } : o.converter?.fromAttribute !== void 0 ? o.converter : q;
      this._$Em = s;
      let h = n.fromAttribute(e, o.type);
      this[s] = h ?? this._$Ej?.get(s) ?? h, this._$Em = null;
    }
  }
  requestUpdate(t, e, i, s = !1, o) {
    if (t !== void 0) {
      let n = this.constructor;
      if (s === !1 && (o = this[t]), i ??= n.getPropertyOptions(t), !((i.hasChanged ?? nt)(o, e) || i.useDefault && i.reflect && o === this._$Ej?.get(t) && !this.hasAttribute(n._$Eu(t, i)))) return;
      this.C(t, e, i);
    }
    this.isUpdatePending === !1 && (this._$ES = this._$EP());
  }
  C(t, e, { useDefault: i, reflect: s, wrapped: o }, n) {
    i && !(this._$Ej ??= /* @__PURE__ */ new Map()).has(t) && (this._$Ej.set(t, n ?? e ?? this[t]), o !== !0 || n !== void 0) || (this._$AL.has(t) || (this.hasUpdated || i || (e = void 0), this._$AL.set(t, e)), s === !0 && this._$Em !== t && (this._$Eq ??= /* @__PURE__ */ new Set()).add(t));
  }
  async _$EP() {
    this.isUpdatePending = !0;
    try {
      await this._$ES;
    } catch (e) {
      Promise.reject(e);
    }
    let t = this.scheduleUpdate();
    return t != null && await t, !this.isUpdatePending;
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
        let { wrapped: n } = o, h = this[s];
        n !== !0 || this._$AL.has(s) || h === void 0 || this.C(s, void 0, o, h);
      }
    }
    let t = !1, e = this._$AL;
    try {
      t = this.shouldUpdate(e), t ? (this.willUpdate(e), this._$EO?.forEach((i) => i.hostUpdate?.()), this.update(e)) : this._$EM();
    } catch (i) {
      throw t = !1, this._$EM(), i;
    }
    t && this._$AE(e);
  }
  willUpdate(t) {
  }
  _$AE(t) {
    this._$EO?.forEach((e) => e.hostUpdated?.()), this.hasUpdated || (this.hasUpdated = !0, this.firstUpdated(t)), this.updated(t);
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
  shouldUpdate(t) {
    return !0;
  }
  update(t) {
    this._$Eq &&= this._$Eq.forEach((e) => this._$ET(e, this[e])), this._$EM();
  }
  updated(t) {
  }
  firstUpdated(t) {
  }
};
m.elementStyles = [], m.shadowRootOptions = { mode: "open" }, m[C("elementProperties")] = /* @__PURE__ */ new Map(), m[C("finalized")] = /* @__PURE__ */ new Map(), kt?.({ ReactiveElement: m }), (M.reactiveElementVersions ??= []).push("2.1.2");

// node_modules/lit-html/lit-html.js
var G = globalThis, at = (r) => r, z = G.trustedTypes, lt = z ? z.createPolicy("lit-html", { createHTML: (r) => r }) : void 0, _t = "$lit$", f = `lit$${Math.random().toFixed(9).slice(2)}$`, mt = "?" + f, Ut = `<${mt}>`, b = document, O = () => b.createComment(""), H = (r) => r === null || typeof r != "object" && typeof r != "function", Z = Array.isArray, Rt = (r) => Z(r) || typeof r?.[Symbol.iterator] == "function", W = `[ \t\n\f\r]`, P = /<(?:(!--|\/[^a-zA-Z])|(\/?[a-zA-Z][^>\s]*)|(\/?$))/g, ht = /-->/g, ct = />/g, v = RegExp(`>|${W}(?:([^\\s"'>=/]+)(${W}*=${W}*(?:[^ \t\n\f\r"'\`<>=]|("|')|))|$)`, "g"), dt = /'/g, pt = /"/g, $t = /^(?:script|style|textarea|title)$/i, X = (r) => (t, ...e) => ({ _$litType$: r, strings: t, values: e }), u = X(1), Wt = X(2), Vt = X(3), A = Symbol.for("lit-noChange"), d = Symbol.for("lit-nothing"), ut = /* @__PURE__ */ new WeakMap(), y = b.createTreeWalker(b, 129);
function ft(r, t) {
  if (!Z(r) || !r.hasOwnProperty("raw")) throw Error("invalid template strings array");
  return lt !== void 0 ? lt.createHTML(t) : t;
}
var Tt = (r, t) => {
  let e = r.length - 1, i = [], s, o = t === 2 ? "<svg>" : t === 3 ? "<math>" : "", n = P;
  for (let h = 0; h < e; h++) {
    let a = r[h], c, p, l = -1, _ = 0;
    for (; _ < a.length && (n.lastIndex = _, p = n.exec(a), p !== null); ) _ = n.lastIndex, n === P ? p[1] === "!--" ? n = ht : p[1] !== void 0 ? n = ct : p[2] !== void 0 ? ($t.test(p[2]) && (s = RegExp("</" + p[2], "g")), n = v) : p[3] !== void 0 && (n = v) : n === v ? p[0] === ">" ? (n = s ?? P, l = -1) : p[1] === void 0 ? l = -2 : (l = n.lastIndex - p[2].length, c = p[1], n = p[3] === void 0 ? v : p[3] === '"' ? pt : dt) : n === pt || n === dt ? n = v : n === ht || n === ct ? n = P : (n = v, s = void 0);
    let $ = n === v && r[h + 1].startsWith("/>") ? " " : "";
    o += n === P ? a + Ut : l >= 0 ? (i.push(c), a.slice(0, l) + _t + a.slice(l) + f + $) : a + f + (l === -2 ? h : $);
  }
  return [ft(r, o + (r[e] || "<?>") + (t === 2 ? "</svg>" : t === 3 ? "</math>" : "")), i];
}, k = class r {
  constructor({ strings: t, _$litType$: e }, i) {
    let s;
    this.parts = [];
    let o = 0, n = 0, h = t.length - 1, a = this.parts, [c, p] = Tt(t, e);
    if (this.el = r.createElement(c, i), y.currentNode = this.el.content, e === 2 || e === 3) {
      let l = this.el.content.firstChild;
      l.replaceWith(...l.childNodes);
    }
    for (; (s = y.nextNode()) !== null && a.length < h; ) {
      if (s.nodeType === 1) {
        if (s.hasAttributes()) for (let l of s.getAttributeNames()) if (l.endsWith(_t)) {
          let _ = p[n++], $ = s.getAttribute(l).split(f), R = /([.?@])?(.*)/.exec(_);
          a.push({ type: 1, index: o, name: R[2], strings: $, ctor: R[1] === "." ? F : R[1] === "?" ? K : R[1] === "@" ? J : x }), s.removeAttribute(l);
        } else l.startsWith(f) && (a.push({ type: 6, index: o }), s.removeAttribute(l));
        if ($t.test(s.tagName)) {
          let l = s.textContent.split(f), _ = l.length - 1;
          if (_ > 0) {
            s.textContent = z ? z.emptyScript : "";
            for (let $ = 0; $ < _; $++) s.append(l[$], O()), y.nextNode(), a.push({ type: 2, index: ++o });
            s.append(l[_], O());
          }
        }
      } else if (s.nodeType === 8) if (s.data === mt) a.push({ type: 2, index: o });
      else {
        let l = -1;
        for (; (l = s.data.indexOf(f, l + 1)) !== -1; ) a.push({ type: 7, index: o }), l += f.length - 1;
      }
      o++;
    }
  }
  static createElement(t, e) {
    let i = b.createElement("template");
    return i.innerHTML = t, i;
  }
};
function S(r, t, e = r, i) {
  if (t === A) return t;
  let s = i !== void 0 ? e._$Co?.[i] : e._$Cl, o = H(t) ? void 0 : t._$litDirective$;
  return s?.constructor !== o && (s?._$AO?.(!1), o === void 0 ? s = void 0 : (s = new o(r), s._$AT(r, e, i)), i !== void 0 ? (e._$Co ??= [])[i] = s : e._$Cl = s), s !== void 0 && (t = S(r, s._$AS(r, t.values), s, i)), t;
}
var V = class {
  constructor(t, e) {
    this._$AV = [], this._$AN = void 0, this._$AD = t, this._$AM = e;
  }
  get parentNode() {
    return this._$AM.parentNode;
  }
  get _$AU() {
    return this._$AM._$AU;
  }
  u(t) {
    let { el: { content: e }, parts: i } = this._$AD, s = (t?.creationScope ?? b).importNode(e, !0);
    y.currentNode = s;
    let o = y.nextNode(), n = 0, h = 0, a = i[0];
    for (; a !== void 0; ) {
      if (n === a.index) {
        let c;
        a.type === 2 ? c = new U(o, o.nextSibling, this, t) : a.type === 1 ? c = new a.ctor(o, a.name, a.strings, this, t) : a.type === 6 && (c = new Q(o, this, t)), this._$AV.push(c), a = i[++h];
      }
      n !== a?.index && (o = y.nextNode(), n++);
    }
    return y.currentNode = b, s;
  }
  p(t) {
    let e = 0;
    for (let i of this._$AV) i !== void 0 && (i.strings !== void 0 ? (i._$AI(t, i, e), e += i.strings.length - 2) : i._$AI(t[e])), e++;
  }
}, U = class r {
  get _$AU() {
    return this._$AM?._$AU ?? this._$Cv;
  }
  constructor(t, e, i, s) {
    this.type = 2, this._$AH = d, this._$AN = void 0, this._$AA = t, this._$AB = e, this._$AM = i, this.options = s, this._$Cv = s?.isConnected ?? !0;
  }
  get parentNode() {
    let t = this._$AA.parentNode, e = this._$AM;
    return e !== void 0 && t?.nodeType === 11 && (t = e.parentNode), t;
  }
  get startNode() {
    return this._$AA;
  }
  get endNode() {
    return this._$AB;
  }
  _$AI(t, e = this) {
    t = S(this, t, e), H(t) ? t === d || t == null || t === "" ? (this._$AH !== d && this._$AR(), this._$AH = d) : t !== this._$AH && t !== A && this._(t) : t._$litType$ !== void 0 ? this.$(t) : t.nodeType !== void 0 ? this.T(t) : Rt(t) ? this.k(t) : this._(t);
  }
  O(t) {
    return this._$AA.parentNode.insertBefore(t, this._$AB);
  }
  T(t) {
    this._$AH !== t && (this._$AR(), this._$AH = this.O(t));
  }
  _(t) {
    this._$AH !== d && H(this._$AH) ? this._$AA.nextSibling.data = t : this.T(b.createTextNode(t)), this._$AH = t;
  }
  $(t) {
    let { values: e, _$litType$: i } = t, s = typeof i == "number" ? this._$AC(t) : (i.el === void 0 && (i.el = k.createElement(ft(i.h, i.h[0]), this.options)), i);
    if (this._$AH?._$AD === s) this._$AH.p(e);
    else {
      let o = new V(s, this), n = o.u(this.options);
      o.p(e), this.T(n), this._$AH = o;
    }
  }
  _$AC(t) {
    let e = ut.get(t.strings);
    return e === void 0 && ut.set(t.strings, e = new k(t)), e;
  }
  k(t) {
    Z(this._$AH) || (this._$AH = [], this._$AR());
    let e = this._$AH, i, s = 0;
    for (let o of t) s === e.length ? e.push(i = new r(this.O(O()), this.O(O()), this, this.options)) : i = e[s], i._$AI(o), s++;
    s < e.length && (this._$AR(i && i._$AB.nextSibling, s), e.length = s);
  }
  _$AR(t = this._$AA.nextSibling, e) {
    for (this._$AP?.(!1, !0, e); t !== this._$AB; ) {
      let i = at(t).nextSibling;
      at(t).remove(), t = i;
    }
  }
  setConnected(t) {
    this._$AM === void 0 && (this._$Cv = t, this._$AP?.(t));
  }
}, x = class {
  get tagName() {
    return this.element.tagName;
  }
  get _$AU() {
    return this._$AM._$AU;
  }
  constructor(t, e, i, s, o) {
    this.type = 1, this._$AH = d, this._$AN = void 0, this.element = t, this.name = e, this._$AM = s, this.options = o, i.length > 2 || i[0] !== "" || i[1] !== "" ? (this._$AH = Array(i.length - 1).fill(new String()), this.strings = i) : this._$AH = d;
  }
  _$AI(t, e = this, i, s) {
    let o = this.strings, n = !1;
    if (o === void 0) t = S(this, t, e, 0), n = !H(t) || t !== this._$AH && t !== A, n && (this._$AH = t);
    else {
      let h = t, a, c;
      for (t = o[0], a = 0; a < o.length - 1; a++) c = S(this, h[i + a], e, a), c === A && (c = this._$AH[a]), n ||= !H(c) || c !== this._$AH[a], c === d ? t = d : t !== d && (t += (c ?? "") + o[a + 1]), this._$AH[a] = c;
    }
    n && !s && this.j(t);
  }
  j(t) {
    t === d ? this.element.removeAttribute(this.name) : this.element.setAttribute(this.name, t ?? "");
  }
}, F = class extends x {
  constructor() {
    super(...arguments), this.type = 3;
  }
  j(t) {
    this.element[this.name] = t === d ? void 0 : t;
  }
}, K = class extends x {
  constructor() {
    super(...arguments), this.type = 4;
  }
  j(t) {
    this.element.toggleAttribute(this.name, !!t && t !== d);
  }
}, J = class extends x {
  constructor(t, e, i, s, o) {
    super(t, e, i, s, o), this.type = 5;
  }
  _$AI(t, e = this) {
    if ((t = S(this, t, e, 0) ?? d) === A) return;
    let i = this._$AH, s = t === d && i !== d || t.capture !== i.capture || t.once !== i.once || t.passive !== i.passive, o = t !== d && (i === d || s);
    s && this.element.removeEventListener(this.name, this, i), o && this.element.addEventListener(this.name, this, t), this._$AH = t;
  }
  handleEvent(t) {
    typeof this._$AH == "function" ? this._$AH.call(this.options?.host ?? this.element, t) : this._$AH.handleEvent(t);
  }
}, Q = class {
  constructor(t, e, i) {
    this.element = t, this.type = 6, this._$AN = void 0, this._$AM = e, this.options = i;
  }
  get _$AU() {
    return this._$AM._$AU;
  }
  _$AI(t) {
    S(this, t);
  }
};
var Nt = G.litHtmlPolyfillSupport;
Nt?.(k, U), (G.litHtmlVersions ??= []).push("3.3.3");
var gt = (r, t, e) => {
  let i = e?.renderBefore ?? t, s = i._$litPart$;
  if (s === void 0) {
    let o = e?.renderBefore ?? null;
    i._$litPart$ = s = new U(t.insertBefore(O(), o), o, void 0, e ?? {});
  }
  return s._$AI(r), s;
};

// node_modules/lit-element/lit-element.js
var Y = globalThis, g = class extends m {
  constructor() {
    super(...arguments), this.renderOptions = { host: this }, this._$Do = void 0;
  }
  createRenderRoot() {
    let t = super.createRenderRoot();
    return this.renderOptions.renderBefore ??= t.firstChild, t;
  }
  update(t) {
    let e = this.render();
    this.hasUpdated || (this.renderOptions.isConnected = this.isConnected), super.update(t), this._$Do = gt(e, this.renderRoot, this.renderOptions);
  }
  connectedCallback() {
    super.connectedCallback(), this._$Do?.setConnected(!0);
  }
  disconnectedCallback() {
    super.disconnectedCallback(), this._$Do?.setConnected(!1);
  }
  render() {
    return A;
  }
};
g._$litElement$ = !0, g.finalized = !0, Y.litElementHydrateSupport?.({ LitElement: g });
var Mt = Y.litElementPolyfillSupport;
Mt?.({ LitElement: g });
(Y.litElementVersions ??= []).push("4.2.2");

// frontend/locales/en.json
var L = {
  panel_title: "Heima",
  overview: "Overview",
  house: "House",
  devices: "Devices",
  people: "People",
  automations: "Automations",
  live: "Live",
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
  why: "Why?",
  technical_detail: "Technical detail",
  confirm: "Confirm",
  cancel: "Cancel",
  close: "Close",
  warning: "Warning",
  automation_preview: "Automation card preview",
  status_pending: "No automation selected",
  why_placeholder: "Select an automation to see why it acts.",
  technical_placeholder: "Technical details appear for the selected automation.",
  warning_placeholder: "Warnings appear here when available."
};

// frontend/locales/it.json
var vt = {
  panel_title: "Heima",
  overview: "Panoramica",
  house: "Casa",
  devices: "Dispositivi",
  people: "Persone",
  automations: "Automazioni",
  live: "In tempo reale",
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
  why: "Perch\xE9?",
  technical_detail: "Dettaglio tecnico",
  confirm: "Conferma",
  cancel: "Annulla",
  close: "Chiudi",
  warning: "Avviso",
  automation_preview: "Anteprima scheda automazione",
  status_pending: "Nessuna automazione selezionata",
  why_placeholder: "Seleziona un'automazione per sapere perch\xE9 interviene.",
  technical_placeholder: "I dettagli tecnici appaiono per l'automazione selezionata.",
  warning_placeholder: "Gli avvisi appariranno qui quando disponibili."
};

// frontend/src/addresses.js
var w = Object.freeze({
  overview: {},
  house: { room: !0, opening: !0, zone: !0, map: !1 },
  devices: { sensor: !0, actuator: !0, fusion_rule: !0 },
  people: { person: !0, consent_authority: !1 },
  automations: { reaction: !0, proposal: !0 }
}), yt = Object.freeze(Object.keys(w));
function j(r) {
  let t;
  try {
    t = new URL(r, "http://heima.local");
  } catch {
    return { section: "overview" };
  }
  let e = t.pathname.split("/").filter(Boolean);
  if (e[0] !== "heima" || e.length > 4 || !Object.hasOwn(w, e[1])) return { section: "overview" };
  let i = e[1];
  if (e.length === 2) return { section: i };
  let s = e[2];
  if (!Object.hasOwn(w[i], s)) return { section: "overview" };
  if (e.length === 3) return { section: i, type: s };
  if (!w[i][s]) return { section: "overview" };
  let o;
  try {
    o = decodeURIComponent(e[3]);
  } catch {
    return { section: "overview" };
  }
  return o ? { section: i, type: s, id: o } : { section: "overview" };
}
function bt(r, t, e) {
  return Object.hasOwn(w, r) ? t === void 0 ? `/heima/${r}` : Object.hasOwn(w[r], t) ? e === void 0 ? `/heima/${r}/${t}` : !w[r][t] || !e ? "/heima/overview" : `/heima/${r}/${t}/${encodeURIComponent(e)}` : "/heima/overview" : "/heima/overview";
}

// frontend/src/state.js
function At(r, t) {
  return t ? r.composed_generation_id === null ? "unconfigured" : "ready" : "unreachable";
}
function wt(r, t) {
  return r === "error" ? t.includes("administrator") ? "health_error_admin" : "health_error_public" : r === "degraded" && t.includes("administrator") ? "health_degraded" : null;
}

// frontend/src/panel.js
var jt = { en: L, it: vt }, tt = class extends g {
  static properties = {
    hass: { attribute: !1 },
    _session: { state: !0 },
    _reachable: { state: !0 },
    _address: { state: !0 },
    _toast: { state: !0 },
    _dialog: { state: !0 }
  };
  constructor() {
    super(), this._session = null, this._reachable = !1, this._address = j(window.location.href), this._toast = null, this._dialog = null, this._loading = !1, this._onPopState = () => {
      this._address = j(window.location.href);
    }, this._onOnline = () => this._loadSession();
  }
  connectedCallback() {
    super.connectedCallback(), window.addEventListener("popstate", this._onPopState), window.addEventListener("online", this._onOnline), this._loadSession();
  }
  disconnectedCallback() {
    window.removeEventListener("popstate", this._onPopState), window.removeEventListener("online", this._onOnline), super.disconnectedCallback();
  }
  updated(t) {
    t.has("hass") && (this.hass?.connection?.connected === !1 ? this._reachable = !1 : (!this._session || !this._reachable) && this._loadSession());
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
  _t(t) {
    let e = this.hass?.locale?.language?.split("-")[0] || "en";
    return (jt[e] || L)[t] || L[t];
  }
  _navigate(t) {
    let e = bt(t);
    window.history.pushState({}, "", e), this._address = j(e);
  }
  _health() {
    let t = this.hass?.entities || {}, e = Object.values(t).find((s) => s.unique_id === "heima_v3_health");
    return this.hass?.states?.[e?.entity_id || "sensor.heima_health"]?.state;
  }
  render() {
    let t = At(this._session, this._reachable), e = this._session?.roles || [], i = e.includes("administrator"), s = t === "unconfigured" || !i ? "overview" : this._address.section, o = t === "ready" ? wt(this._health(), e) : null;
    return t === "unreachable" ? u`
      <main class="center" role="alert"><h1>${this._t("unreachable")}</h1>
        <button @click=${() => this._loadSession()}>${this._t("retry")}</button></main>` : u`
      <header><h1>${this._t("panel_title")}</h1><span class="chip">${this._t("live")}</span>
        ${["ok", "degraded", "error"].includes(this._health()) ? u`<span class="chip">${this._t("status")}: ${this._t(`health_chip_${this._health()}`)}</span>` : ""}</header>
      ${t === "ready" && i ? u`<nav aria-label=${this._t("panel_title")}>
        ${yt.map((n) => u`<button class=${s === n ? "selected" : ""}
          @click=${() => this._navigate(n)}>${this._t(n)}</button>`)}</nav>` : ""}
      ${o ? u`<div class="banner" role="status">${this._t(o)}</div>` : ""}
      <div class="layout"><main>
        <h2>${this._t(s)}</h2>
        ${t === "unconfigured" ? u`<div class="empty"><p>${this._t(i ? "unconfigured_admin" : "unconfigured_public")}</p>
          ${i ? u`<button disabled>${this._t("start_setup")}</button><p>${this._t("setup_later")}</p>` : ""}</div>` : u`<div class="empty">${this._t("section_later")}</div>`}
        ${t === "ready" && s === "automations" ? u`<article class="automation-card">
          <span class="chip">${this._t("automation_preview")}</span>
          <p>${this._t("status")}: ${this._t("status_pending")}</p>
          <p>${this._t("why")}: ${this._t("why_placeholder")}</p>
          ${i ? u`<small>${this._t("technical_detail")}: ${this._t("technical_placeholder")}</small>` : ""}
        </article>` : ""}
      </main><aside><h2>${this._t("inspector")}</h2><p>${this._t("select_item")}</p>
        <ul class="warnings"><li>${this._t("warning_placeholder")}</li></ul></aside></div>
      ${this._dialog ? u`<div class="scrim"><div role="dialog" aria-modal="true"><p>${this._t(this._dialog)}</p>
        <button @click=${() => {
      this._dialog = null;
    }}>${this._t("cancel")}</button>
        <button @click=${() => {
      this._dialog = null;
    }}>${this._t("confirm")}</button></div></div>` : ""}
      ${this._toast ? u`<div class="toast" role="status">${this._t(this._toast)}</div>` : ""}`;
  }
  static styles = B`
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
    .automation-card { margin-top:16px; padding:20px; border:1px solid var(--divider-color); border-radius:12px; background:var(--card-background-color); }
    .automation-card small, .warnings { color:var(--secondary-text-color); } .warnings { padding-left:18px; }
    .center { display:grid; place-content:center; text-align:center; min-height:60vh; gap:14px; }
    .scrim { position:fixed; inset:0; display:grid; place-items:center; background:rgba(0,0,0,.45); } .scrim>div, .toast { background:var(--card-background-color); padding:20px; border-radius:12px; }
    .toast { position:fixed; bottom:20px; right:20px; }
    @media(max-width:899px) { .layout { grid-template-columns:1fr; } }
  `;
};
customElements.define("heima-v3-panel", tt);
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
