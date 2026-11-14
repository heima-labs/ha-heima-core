// node_modules/@lit/reactive-element/css-tag.js
var H = globalThis, T = H.ShadowRoot && (H.ShadyCSS === void 0 || H.ShadyCSS.nativeShadow) && "adoptedStyleSheets" in Document.prototype && "replace" in CSSStyleSheet.prototype, V = Symbol(), ge = /* @__PURE__ */ new WeakMap(), C = class {
  constructor(e, t, i) {
    if (this._$cssResult$ = !0, i !== V) throw Error("CSSResult is not constructable. Use `unsafeCSS` or `css` instead.");
    this.cssText = e, this.t = t;
  }
  get styleSheet() {
    let e = this.o, t = this.t;
    if (T && e === void 0) {
      let i = t !== void 0 && t.length === 1;
      i && (e = ge.get(t)), e === void 0 && ((this.o = e = new CSSStyleSheet()).replaceSync(this.cssText), i && ge.set(t, e));
    }
    return e;
  }
  toString() {
    return this.cssText;
  }
}, ve = (r) => new C(typeof r == "string" ? r : r + "", void 0, V), K = (r, ...e) => {
  let t = r.length === 1 ? r[0] : e.reduce((i, o, s) => i + ((n) => {
    if (n._$cssResult$ === !0) return n.cssText;
    if (typeof n == "number") return n;
    throw Error("Value passed to 'css' function must be a 'css' function result: " + n + ". Use 'unsafeCSS' to pass non-literal values, but take care to ensure page security.");
  })(o) + r[s + 1], r[0]);
  return new C(t, r, V);
}, be = (r, e) => {
  if (T) r.adoptedStyleSheets = e.map((t) => t instanceof CSSStyleSheet ? t : t.styleSheet);
  else for (let t of e) {
    let i = document.createElement("style"), o = H.litNonce;
    o !== void 0 && i.setAttribute("nonce", o), i.textContent = t.cssText, r.appendChild(i);
  }
}, Q = T ? (r) => r : (r) => r instanceof CSSStyleSheet ? ((e) => {
  let t = "";
  for (let i of e.cssRules) t += i.cssText;
  return ve(t);
})(r) : r;

// node_modules/@lit/reactive-element/reactive-element.js
var { is: st, defineProperty: nt, getOwnPropertyDescriptor: at, getOwnPropertyNames: lt, getOwnPropertySymbols: dt, getPrototypeOf: ct } = Object, N = globalThis, $e = N.trustedTypes, _t = $e ? $e.emptyScript : "", ht = N.reactiveElementPolyfillSupport, R = (r, e) => r, J = { toAttribute(r, e) {
  switch (e) {
    case Boolean:
      r = r ? _t : null;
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
} }, we = (r, e) => !st(r, e), ye = { attribute: !0, type: String, converter: J, reflect: !1, useDefault: !1, hasChanged: we };
Symbol.metadata ??= Symbol("metadata"), N.litPropertyMetadata ??= /* @__PURE__ */ new WeakMap();
var f = class extends HTMLElement {
  static addInitializer(e) {
    this._$Ei(), (this.l ??= []).push(e);
  }
  static get observedAttributes() {
    return this.finalize(), this._$Eh && [...this._$Eh.keys()];
  }
  static createProperty(e, t = ye) {
    if (t.state && (t.attribute = !1), this._$Ei(), this.prototype.hasOwnProperty(e) && ((t = Object.create(t)).wrapped = !0), this.elementProperties.set(e, t), !t.noAccessor) {
      let i = Symbol(), o = this.getPropertyDescriptor(e, i, t);
      o !== void 0 && nt(this.prototype, e, o);
    }
  }
  static getPropertyDescriptor(e, t, i) {
    let { get: o, set: s } = at(this.prototype, e) ?? { get() {
      return this[t];
    }, set(n) {
      this[t] = n;
    } };
    return { get: o, set(n) {
      let l = o?.call(this);
      s?.call(this, n), this.requestUpdate(e, l, i);
    }, configurable: !0, enumerable: !0 };
  }
  static getPropertyOptions(e) {
    return this.elementProperties.get(e) ?? ye;
  }
  static _$Ei() {
    if (this.hasOwnProperty(R("elementProperties"))) return;
    let e = ct(this);
    e.finalize(), e.l !== void 0 && (this.l = [...e.l]), this.elementProperties = new Map(e.elementProperties);
  }
  static finalize() {
    if (this.hasOwnProperty(R("finalized"))) return;
    if (this.finalized = !0, this._$Ei(), this.hasOwnProperty(R("properties"))) {
      let t = this.properties, i = [...lt(t), ...dt(t)];
      for (let o of i) this.createProperty(o, t[o]);
    }
    let e = this[Symbol.metadata];
    if (e !== null) {
      let t = litPropertyMetadata.get(e);
      if (t !== void 0) for (let [i, o] of t) this.elementProperties.set(i, o);
    }
    this._$Eh = /* @__PURE__ */ new Map();
    for (let [t, i] of this.elementProperties) {
      let o = this._$Eu(t, i);
      o !== void 0 && this._$Eh.set(o, t);
    }
    this.elementStyles = this.finalizeStyles(this.styles);
  }
  static finalizeStyles(e) {
    let t = [];
    if (Array.isArray(e)) {
      let i = new Set(e.flat(1 / 0).reverse());
      for (let o of i) t.unshift(Q(o));
    } else e !== void 0 && t.push(Q(e));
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
    return be(e, this.constructor.elementStyles), e;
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
    let i = this.constructor.elementProperties.get(e), o = this.constructor._$Eu(e, i);
    if (o !== void 0 && i.reflect === !0) {
      let s = (i.converter?.toAttribute !== void 0 ? i.converter : J).toAttribute(t, i.type);
      this._$Em = e, s == null ? this.removeAttribute(o) : this.setAttribute(o, s), this._$Em = null;
    }
  }
  _$AK(e, t) {
    let i = this.constructor, o = i._$Eh.get(e);
    if (o !== void 0 && this._$Em !== o) {
      let s = i.getPropertyOptions(o), n = typeof s.converter == "function" ? { fromAttribute: s.converter } : s.converter?.fromAttribute !== void 0 ? s.converter : J;
      this._$Em = o;
      let l = n.fromAttribute(t, s.type);
      this[o] = l ?? this._$Ej?.get(o) ?? l, this._$Em = null;
    }
  }
  requestUpdate(e, t, i, o = !1, s) {
    if (e !== void 0) {
      let n = this.constructor;
      if (o === !1 && (s = this[e]), i ??= n.getPropertyOptions(e), !((i.hasChanged ?? we)(s, t) || i.useDefault && i.reflect && s === this._$Ej?.get(e) && !this.hasAttribute(n._$Eu(e, i)))) return;
      this.C(e, t, i);
    }
    this.isUpdatePending === !1 && (this._$ES = this._$EP());
  }
  C(e, t, { useDefault: i, reflect: o, wrapped: s }, n) {
    i && !(this._$Ej ??= /* @__PURE__ */ new Map()).has(e) && (this._$Ej.set(e, n ?? t ?? this[e]), s !== !0 || n !== void 0) || (this._$AL.has(e) || (this.hasUpdated || i || (t = void 0), this._$AL.set(e, t)), o === !0 && this._$Em !== e && (this._$Eq ??= /* @__PURE__ */ new Set()).add(e));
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
        for (let [o, s] of this._$Ep) this[o] = s;
        this._$Ep = void 0;
      }
      let i = this.constructor.elementProperties;
      if (i.size > 0) for (let [o, s] of i) {
        let { wrapped: n } = s, l = this[o];
        n !== !0 || this._$AL.has(o) || l === void 0 || this.C(o, void 0, s, l);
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
f.elementStyles = [], f.shadowRootOptions = { mode: "open" }, f[R("elementProperties")] = /* @__PURE__ */ new Map(), f[R("finalized")] = /* @__PURE__ */ new Map(), ht?.({ ReactiveElement: f }), (N.reactiveElementVersions ??= []).push("2.1.2");

// node_modules/lit-html/lit-html.js
var oe = globalThis, Ae = (r) => r, q = oe.trustedTypes, xe = q ? q.createPolicy("lit-html", { createHTML: (r) => r }) : void 0, Re = "$lit$", v = `lit$${Math.random().toFixed(9).slice(2)}$`, Pe = "?" + v, ut = `<${Pe}>`, w = document, O = () => w.createComment(""), z = (r) => r === null || typeof r != "object" && typeof r != "function", re = Array.isArray, pt = (r) => re(r) || typeof r?.[Symbol.iterator] == "function", Y = `[ \t\n\f\r]`, P = /<(?:(!--|\/[^a-zA-Z])|(\/?[a-zA-Z][^>\s]*)|(\/?$))/g, Se = /-->/g, ke = />/g, $ = RegExp(`>|${Y}(?:([^\\s"'>=/]+)(${Y}*=${Y}*(?:[^ \t\n\f\r"'\`<>=]|("|')|))|$)`, "g"), Ee = /'/g, je = /"/g, Oe = /^(?:script|style|textarea|title)$/i, se = (r) => (e, ...t) => ({ _$litType$: r, strings: e, values: t }), a = se(1), St = se(2), kt = se(3), A = Symbol.for("lit-noChange"), h = Symbol.for("lit-nothing"), Ce = /* @__PURE__ */ new WeakMap(), y = w.createTreeWalker(w, 129);
function ze(r, e) {
  if (!re(r) || !r.hasOwnProperty("raw")) throw Error("invalid template strings array");
  return xe !== void 0 ? xe.createHTML(e) : e;
}
var ft = (r, e) => {
  let t = r.length - 1, i = [], o, s = e === 2 ? "<svg>" : e === 3 ? "<math>" : "", n = P;
  for (let l = 0; l < t; l++) {
    let d = r[l], _, u, c = -1, p = 0;
    for (; p < d.length && (n.lastIndex = p, u = n.exec(d), u !== null); ) p = n.lastIndex, n === P ? u[1] === "!--" ? n = Se : u[1] !== void 0 ? n = ke : u[2] !== void 0 ? (Oe.test(u[2]) && (o = RegExp("</" + u[2], "g")), n = $) : u[3] !== void 0 && (n = $) : n === $ ? u[0] === ">" ? (n = o ?? P, c = -1) : u[1] === void 0 ? c = -2 : (c = n.lastIndex - u[2].length, _ = u[1], n = u[3] === void 0 ? $ : u[3] === '"' ? je : Ee) : n === je || n === Ee ? n = $ : n === Se || n === ke ? n = P : (n = $, o = void 0);
    let g = n === $ && r[l + 1].startsWith("/>") ? " " : "";
    s += n === P ? d + ut : c >= 0 ? (i.push(_), d.slice(0, c) + Re + d.slice(c) + v + g) : d + v + (c === -2 ? l : g);
  }
  return [ze(r, s + (r[t] || "<?>") + (e === 2 ? "</svg>" : e === 3 ? "</math>" : "")), i];
}, D = class r {
  constructor({ strings: e, _$litType$: t }, i) {
    let o;
    this.parts = [];
    let s = 0, n = 0, l = e.length - 1, d = this.parts, [_, u] = ft(e, t);
    if (this.el = r.createElement(_, i), y.currentNode = this.el.content, t === 2 || t === 3) {
      let c = this.el.content.firstChild;
      c.replaceWith(...c.childNodes);
    }
    for (; (o = y.nextNode()) !== null && d.length < l; ) {
      if (o.nodeType === 1) {
        if (o.hasAttributes()) for (let c of o.getAttributeNames()) if (c.endsWith(Re)) {
          let p = u[n++], g = o.getAttribute(c).split(v), I = /([.?@])?(.*)/.exec(p);
          d.push({ type: 1, index: s, name: I[2], strings: g, ctor: I[1] === "." ? X : I[1] === "?" ? ee : I[1] === "@" ? te : E }), o.removeAttribute(c);
        } else c.startsWith(v) && (d.push({ type: 6, index: s }), o.removeAttribute(c));
        if (Oe.test(o.tagName)) {
          let c = o.textContent.split(v), p = c.length - 1;
          if (p > 0) {
            o.textContent = q ? q.emptyScript : "";
            for (let g = 0; g < p; g++) o.append(c[g], O()), y.nextNode(), d.push({ type: 2, index: ++s });
            o.append(c[p], O());
          }
        }
      } else if (o.nodeType === 8) if (o.data === Pe) d.push({ type: 2, index: s });
      else {
        let c = -1;
        for (; (c = o.data.indexOf(v, c + 1)) !== -1; ) d.push({ type: 7, index: s }), c += v.length - 1;
      }
      s++;
    }
  }
  static createElement(e, t) {
    let i = w.createElement("template");
    return i.innerHTML = e, i;
  }
};
function k(r, e, t = r, i) {
  if (e === A) return e;
  let o = i !== void 0 ? t._$Co?.[i] : t._$Cl, s = z(e) ? void 0 : e._$litDirective$;
  return o?.constructor !== s && (o?._$AO?.(!1), s === void 0 ? o = void 0 : (o = new s(r), o._$AT(r, t, i)), i !== void 0 ? (t._$Co ??= [])[i] = o : t._$Cl = o), o !== void 0 && (e = k(r, o._$AS(r, e.values), o, i)), e;
}
var Z = class {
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
    let { el: { content: t }, parts: i } = this._$AD, o = (e?.creationScope ?? w).importNode(t, !0);
    y.currentNode = o;
    let s = y.nextNode(), n = 0, l = 0, d = i[0];
    for (; d !== void 0; ) {
      if (n === d.index) {
        let _;
        d.type === 2 ? _ = new U(s, s.nextSibling, this, e) : d.type === 1 ? _ = new d.ctor(s, d.name, d.strings, this, e) : d.type === 6 && (_ = new ie(s, this, e)), this._$AV.push(_), d = i[++l];
      }
      n !== d?.index && (s = y.nextNode(), n++);
    }
    return y.currentNode = w, o;
  }
  p(e) {
    let t = 0;
    for (let i of this._$AV) i !== void 0 && (i.strings !== void 0 ? (i._$AI(e, i, t), t += i.strings.length - 2) : i._$AI(e[t])), t++;
  }
}, U = class r {
  get _$AU() {
    return this._$AM?._$AU ?? this._$Cv;
  }
  constructor(e, t, i, o) {
    this.type = 2, this._$AH = h, this._$AN = void 0, this._$AA = e, this._$AB = t, this._$AM = i, this.options = o, this._$Cv = o?.isConnected ?? !0;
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
    e = k(this, e, t), z(e) ? e === h || e == null || e === "" ? (this._$AH !== h && this._$AR(), this._$AH = h) : e !== this._$AH && e !== A && this._(e) : e._$litType$ !== void 0 ? this.$(e) : e.nodeType !== void 0 ? this.T(e) : pt(e) ? this.k(e) : this._(e);
  }
  O(e) {
    return this._$AA.parentNode.insertBefore(e, this._$AB);
  }
  T(e) {
    this._$AH !== e && (this._$AR(), this._$AH = this.O(e));
  }
  _(e) {
    this._$AH !== h && z(this._$AH) ? this._$AA.nextSibling.data = e : this.T(w.createTextNode(e)), this._$AH = e;
  }
  $(e) {
    let { values: t, _$litType$: i } = e, o = typeof i == "number" ? this._$AC(e) : (i.el === void 0 && (i.el = D.createElement(ze(i.h, i.h[0]), this.options)), i);
    if (this._$AH?._$AD === o) this._$AH.p(t);
    else {
      let s = new Z(o, this), n = s.u(this.options);
      s.p(t), this.T(n), this._$AH = s;
    }
  }
  _$AC(e) {
    let t = Ce.get(e.strings);
    return t === void 0 && Ce.set(e.strings, t = new D(e)), t;
  }
  k(e) {
    re(this._$AH) || (this._$AH = [], this._$AR());
    let t = this._$AH, i, o = 0;
    for (let s of e) o === t.length ? t.push(i = new r(this.O(O()), this.O(O()), this, this.options)) : i = t[o], i._$AI(s), o++;
    o < t.length && (this._$AR(i && i._$AB.nextSibling, o), t.length = o);
  }
  _$AR(e = this._$AA.nextSibling, t) {
    for (this._$AP?.(!1, !0, t); e !== this._$AB; ) {
      let i = Ae(e).nextSibling;
      Ae(e).remove(), e = i;
    }
  }
  setConnected(e) {
    this._$AM === void 0 && (this._$Cv = e, this._$AP?.(e));
  }
}, E = class {
  get tagName() {
    return this.element.tagName;
  }
  get _$AU() {
    return this._$AM._$AU;
  }
  constructor(e, t, i, o, s) {
    this.type = 1, this._$AH = h, this._$AN = void 0, this.element = e, this.name = t, this._$AM = o, this.options = s, i.length > 2 || i[0] !== "" || i[1] !== "" ? (this._$AH = Array(i.length - 1).fill(new String()), this.strings = i) : this._$AH = h;
  }
  _$AI(e, t = this, i, o) {
    let s = this.strings, n = !1;
    if (s === void 0) e = k(this, e, t, 0), n = !z(e) || e !== this._$AH && e !== A, n && (this._$AH = e);
    else {
      let l = e, d, _;
      for (e = s[0], d = 0; d < s.length - 1; d++) _ = k(this, l[i + d], t, d), _ === A && (_ = this._$AH[d]), n ||= !z(_) || _ !== this._$AH[d], _ === h ? e = h : e !== h && (e += (_ ?? "") + s[d + 1]), this._$AH[d] = _;
    }
    n && !o && this.j(e);
  }
  j(e) {
    e === h ? this.element.removeAttribute(this.name) : this.element.setAttribute(this.name, e ?? "");
  }
}, X = class extends E {
  constructor() {
    super(...arguments), this.type = 3;
  }
  j(e) {
    this.element[this.name] = e === h ? void 0 : e;
  }
}, ee = class extends E {
  constructor() {
    super(...arguments), this.type = 4;
  }
  j(e) {
    this.element.toggleAttribute(this.name, !!e && e !== h);
  }
}, te = class extends E {
  constructor(e, t, i, o, s) {
    super(e, t, i, o, s), this.type = 5;
  }
  _$AI(e, t = this) {
    if ((e = k(this, e, t, 0) ?? h) === A) return;
    let i = this._$AH, o = e === h && i !== h || e.capture !== i.capture || e.once !== i.once || e.passive !== i.passive, s = e !== h && (i === h || o);
    o && this.element.removeEventListener(this.name, this, i), s && this.element.addEventListener(this.name, this, e), this._$AH = e;
  }
  handleEvent(e) {
    typeof this._$AH == "function" ? this._$AH.call(this.options?.host ?? this.element, e) : this._$AH.handleEvent(e);
  }
}, ie = class {
  constructor(e, t, i) {
    this.element = e, this.type = 6, this._$AN = void 0, this._$AM = t, this.options = i;
  }
  get _$AU() {
    return this._$AM._$AU;
  }
  _$AI(e) {
    k(this, e);
  }
};
var mt = oe.litHtmlPolyfillSupport;
mt?.(D, U), (oe.litHtmlVersions ??= []).push("3.3.3");
var De = (r, e, t) => {
  let i = t?.renderBefore ?? e, o = i._$litPart$;
  if (o === void 0) {
    let s = t?.renderBefore ?? null;
    i._$litPart$ = o = new U(e.insertBefore(O(), s), s, void 0, t ?? {});
  }
  return o._$AI(r), o;
};

// node_modules/lit-element/lit-element.js
var ne = globalThis, b = class extends f {
  constructor() {
    super(...arguments), this.renderOptions = { host: this }, this._$Do = void 0;
  }
  createRenderRoot() {
    let e = super.createRenderRoot();
    return this.renderOptions.renderBefore ??= e.firstChild, e;
  }
  update(e) {
    let t = this.render();
    this.hasUpdated || (this.renderOptions.isConnected = this.isConnected), super.update(e), this._$Do = De(t, this.renderRoot, this.renderOptions);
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
b._$litElement$ = !0, b.finalized = !0, ne.litElementHydrateSupport?.({ LitElement: b });
var gt = ne.litElementPolyfillSupport;
gt?.({ LitElement: b });
(ne.litElementVersions ??= []).push("4.2.2");

// frontend/locales/en.json
var M = {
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
  new_object: "New {kind}",
  object_id: "Object ID",
  add_item: "Add item",
  remove_item: "Remove item",
  stage_edit: "Keep edit in this session",
  stage_rename: "Keep rename in this session",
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
  grant_consent: "Grant consent",
  revoke_consent: "Revoke consent",
  no_automations: "No automations yet.",
  no_consent_requests: "No consent requests.",
  confirm_action: "Confirm action",
  cancel: "Cancel",
  action_rejected: "Action did not complete: {code}. Review the current state and try again.",
  "action.promote": "Promote automation",
  "action.grant": "Grant household consent",
  "action.revoke": "Revoke household consent",
  "action.stage_authority": "Change consent authority",
  "consequence.promote": "Promoting {name} authorizes its configured behavior. Household consent may still be required before automatic action.",
  "consequence.grant": "Granting consent lets {name} act automatically when its other conditions are met.",
  "consequence.revoke": "Revoking consent stops {name} from acting automatically until consent is granted again.",
  "consequence.stage_authority": "This changes who can grant or revoke household consent. Your choices for existing grants take effect immediately.",
  "mode.notification_only": "Trial notifications only",
  "mode.authorized_awaiting_household_consent": "Waiting for household consent",
  "mode.automatic": "Automatic",
  "mode.configuration_invalid": "Needs configuration review",
  "mode.disabled": "Disabled",
  edit_object: "Edit {kind}",
  saved_definition: "Saved definition",
  edit_object_button: "Edit",
  remove_object_button: "Remove"
};

// frontend/locales/it.json
var Ue = {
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
  new_object: "Nuovo {kind}",
  object_id: "ID oggetto",
  add_item: "Aggiungi elemento",
  remove_item: "Rimuovi elemento",
  stage_edit: "Mantieni la modifica in questa sessione",
  stage_rename: "Mantieni la rinomina in questa sessione",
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
  grant_consent: "Concedi il consenso",
  revoke_consent: "Revoca il consenso",
  no_automations: "Nessuna automazione.",
  no_consent_requests: "Nessuna richiesta di consenso.",
  confirm_action: "Conferma l\u2019azione",
  cancel: "Annulla",
  action_rejected: "Azione non completata: {code}. Controlla lo stato attuale e riprova.",
  "action.promote": "Promuovi l\u2019automazione",
  "action.grant": "Concedi il consenso della casa",
  "action.revoke": "Revoca il consenso della casa",
  "action.stage_authority": "Modifica l\u2019autorit\xE0 di consenso",
  "consequence.promote": "Promuovere {name} autorizza il comportamento configurato. Pu\xF2 essere ancora necessario il consenso della casa prima dell\u2019azione automatica.",
  "consequence.grant": "Concedere il consenso permette a {name} di agire automaticamente quando le altre condizioni sono soddisfatte.",
  "consequence.revoke": "Revocare il consenso impedisce a {name} di agire automaticamente finch\xE9 non viene concesso di nuovo.",
  "consequence.stage_authority": "Cambia chi pu\xF2 concedere o revocare il consenso della casa. Le scelte sui consensi esistenti hanno effetto immediato.",
  "mode.notification_only": "Solo notifiche di prova",
  "mode.authorized_awaiting_household_consent": "In attesa del consenso della casa",
  "mode.automatic": "Automatica",
  "mode.configuration_invalid": "Configurazione da rivedere",
  "mode.disabled": "Disattivata",
  edit_object: "Modifica {kind}",
  saved_definition: "Definizione salvata",
  edit_object_button: "Modifica",
  remove_object_button: "Rimuovi"
};

// frontend/src/addresses.js
var x = Object.freeze({
  overview: {},
  todo: {},
  house: { room: !0, opening: !0, zone: !0, map: !1 },
  devices: { sensor: !0, actuator: !0, fusion_rule: !0 },
  people: { person: !0, consent_authority: !1 },
  automations: { reaction: !0, proposal: !0, guard_profile: !0 }
}), Ie = Object.freeze(Object.keys(x).filter((r) => r !== "todo"));
function L(r) {
  let e;
  try {
    e = new URL(r, "http://heima.local");
  } catch {
    return { section: "overview" };
  }
  let t = e.pathname.split("/").filter(Boolean);
  if (t[0] !== "heima" || t.length > 4 || !Object.hasOwn(x, t[1])) return { section: "overview" };
  let i = t[1];
  if (t.length === 2) return { section: i };
  let o = t[2];
  if (!Object.hasOwn(x[i], o)) return { section: "overview" };
  if (t.length === 3) return { section: i, type: o };
  if (!x[i][o]) return { section: "overview" };
  let s;
  try {
    s = decodeURIComponent(t[3]);
  } catch {
    return { section: "overview" };
  }
  return s ? { section: i, type: o, id: s } : { section: "overview" };
}
function He(r, e, t) {
  return Object.hasOwn(x, r) ? e === void 0 ? `/heima/${r}` : Object.hasOwn(x[r], e) ? t === void 0 ? `/heima/${r}/${e}` : !x[r][e] || !t ? "/heima/overview" : `/heima/${r}/${e}/${encodeURIComponent(t)}` : "/heima/overview" : "/heima/overview";
}

// frontend/src/state.js
function Te(r, e) {
  return e ? r.composed_generation_id === null ? "unconfigured" : "ready" : "unreachable";
}
function Ne(r, e) {
  return r === "error" ? e.includes("administrator") ? "health_error_admin" : "health_error_public" : r === "degraded" && e.includes("administrator") ? "health_degraded" : null;
}
function qe(r) {
  let e = Object.entries(r?.entities || {}).find(
    ([, i]) => i.platform === "heima" && i.translation_key === "health"
  ), t = e?.[1].entity_id || e?.[0];
  return t ? r?.states?.[t]?.state : void 0;
}

// frontend/src/forms.js
var le = Object.freeze({
  house: ["room"],
  devices: ["sensor", "actuator", "fusion_rule"],
  people: ["person"],
  automations: ["guard_profile", "reaction"]
}), Me = Object.freeze({
  room: "room_id",
  sensor: "sensor_id",
  actuator: "actuator_id",
  fusion_rule: "fusion_id",
  person: "ha_person_id"
}), de = Object.freeze([
  "to_true",
  "to_false",
  "unavailable_grace",
  "maximum_delay_seconds",
  "minimum_delay_seconds",
  "seed_delay_seconds",
  "hold_duration",
  "support"
]);
function Le(r) {
  return r === "reaction" || r === "guard_profile" ? "layer5" : "layer2";
}
function ce(r, e) {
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
        display_name: null,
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
function _e(r, e, t) {
  return {
    owner_layer: Le(r),
    object_kind: r,
    object_id: e,
    operation: "add",
    expected_fingerprint: null,
    payload: t
  };
}
function m(r) {
  return Array.isArray(r) ? r.map(m) : r === null || typeof r != "object" ? r : Object.hasOwn(r, "$fields") ? m(r.$fields) : Object.hasOwn(r, "$map") ? Object.fromEntries(
    r.$map.map(([e, t]) => [e, m(t)])
  ) : Object.hasOwn(r, "$set") ? r.$set.map(m) : r.$type === "PreparedPayload" ? m(r.value) : Object.fromEntries(Object.entries(r).map(([e, t]) => [e, m(t)]));
}
function Fe(r, e) {
  let t = e.$fields;
  if (r === "reaction" || r === "guard_profile") {
    let o = r === "reaction" ? e.configuration : e.definition, s = ce(r, r === "reaction" ? {
      reaction_descriptor_id: o.reaction_descriptor_id,
      version: o.reaction_descriptor_version,
      permitted_direct_envelope: o.canonical_envelope,
      legal_action_intents: [o.bundle[0]?.action_intent]
    } : null), n = Object.fromEntries(Object.keys(s).filter((l) => Object.hasOwn(o, l)).map((l) => [l, structuredClone(o[l])]));
    if (r === "reaction") for (let l of ["minimum_delay_seconds", "seed_delay_seconds"])
      Object.hasOwn(o, l) && (n[l] = o[l]);
    return r === "reaction" && (n.display_name = e.display_name ?? null), n;
  }
  let i = m(t);
  return r === "room" || r === "person" ? i : r === "sensor" ? {
    sensor_id: i.sensor_input.read.sensor_id,
    entity_id: i.sensor_input.read.binding.entity_id,
    where: { scope: i.where.scope, room_id: i.where.room_id },
    fact_type: i.fact_type,
    mapping: i.sensor_input.interpretation.mapping,
    default: i.sensor_input.interpretation.default,
    physical_evidence_admission: i.physical_evidence_admission,
    correlation_group: i.correlation_group,
    recovery_observation: i.recovery_observation
  } : r === "actuator" ? {
    actuator_id: i.actuator_id,
    entity_id: i.entity_id,
    where: { scope: i.where.scope, room_id: i.where.room_id },
    hold_duration: i.hold_duration?.seconds ?? null,
    channels: i.channels
  } : r === "fusion_rule" ? {
    fusion_id: i.fusion_id,
    inputs: i.inputs.map((o) => ({
      fact_type: o.fact_type,
      where: { scope: o.where.scope, room_id: o.where.room_id }
    })),
    configuration: i.strategy.configuration,
    where: { scope: i.where.scope, room_id: i.where.room_id },
    stability: Object.fromEntries(["to_true", "to_false", "unavailable_grace"].map((o) => [o, i.stability[o]?.seconds ?? null]))
  } : null;
}
function F(r, e, t = null) {
  return {
    owner_layer: Le(r.object_kind),
    object_kind: r.object_kind,
    object_id: r.object_id,
    operation: e,
    expected_fingerprint: r.fingerprint,
    payload: e === "remove" ? null : t
  };
}
function We(r, e) {
  return {
    owner_layer: "layer5",
    object_kind: "reaction",
    object_id: r.object_id,
    operation: "rename",
    expected_fingerprint: r.fingerprint,
    payload: { display_name: e === "" ? null : e }
  };
}
function W(r, e, t = "") {
  return Me[r] ? e[Me[r]] : t;
}
function Be(r, e, t) {
  let i = structuredClone(r), o = e.slice(1).split("/"), s = i;
  for (let d of o.slice(0, -1)) s = s[d];
  let n = o.at(-1), l = s[n];
  return s[n] = typeof l == "boolean" ? t === "true" : typeof l == "number" ? t === "" ? null : Number(t) : l === null ? t === "" ? null : de.includes(n) ? Number(t) : t : t, n === "scope" && Object.hasOwn(s, "room_id") && (t === "casa" ? s.room_id = null : t === "room" && s.room_id === null && (s.room_id = "")), o[0] === "subject" && i.trigger && (i.trigger.where = structuredClone(i.subject)), e === "/timing_path_id" && (t ? (i.minimum_delay_seconds ??= null, i.seed_delay_seconds ??= null, i.trigger.from_value = "present", i.trigger.to_value = "absent") : (i.timing_path_id = null, delete i.minimum_delay_seconds, delete i.seed_delay_seconds, i.maximum_delay_seconds = null)), i;
}
function j(r, e) {
  let t = (i) => [i.owner_layer, i.object_kind, i.object_id].join("\0");
  return [...r.filter((i) => t(i) !== t(e)), e].sort((i, o) => t(i) < t(o) ? -1 : t(i) > t(o) ? 1 : 0);
}
function S(r, e) {
  return { base_composed_generation_id: r, edits: e };
}
function he(r) {
  let e = r[0]?.composed_generation_id;
  if (e === void 0 || r.some((t) => t.composed_generation_id !== e))
    throw new Error("Inconsistent object query generation");
  return e;
}
function B(r, e) {
  return r.object_kind !== e.kind || r.object_id !== e.id;
}
function Ge(r, e, t) {
  return r.filter((i) => !B(i, t) && i.field_path === e);
}
function ae(r, e = "", t = /* @__PURE__ */ new Set()) {
  for (let [i, o] of Object.entries(r)) {
    let s = `${e}/${i}`;
    t.add(s), !(i === "canonical_envelope" || o === null || typeof o != "object") && (Array.isArray(o) ? o.forEach((n, l) => {
      t.add(`${s}/${l}`), n !== null && typeof n == "object" && ae(n, `${s}/${l}`, t);
    }) : ae(o, s, t));
  }
  return t;
}
function G(r, e, t) {
  let i = ae(e);
  return r.filter((o) => B(o, t) || o.field_path === null || !i.has(o.field_path));
}

// frontend/src/change-set.js
function Ve(r) {
  return r.length > 0;
}
function ue(r) {
  return !!r?.impact && r.errors.length === 0;
}
function Ke(r) {
  return r.impact.entries.length ? r.impact_fingerprint : null;
}
function Qe(r, e = globalThis.crypto) {
  return r || (e.randomUUID ? e.randomUUID() : Array.from(e.getRandomValues(new Uint8Array(16)), (t) => t.toString(16).padStart(2, "0")).join(""));
}
function Je(r, e) {
  let t = [];
  return { edits: r.map((o) => {
    let s = (e[o.object_kind] || []).find(
      (n) => n.object_id === o.object_id
    );
    return o.operation === "add" ? (s && t.push({ edit: o, current: s }), o) : ((!s || s.fingerprint !== o.expected_fingerprint) && t.push({ edit: o, current: s || null }), o);
  }), conflicts: t };
}
function Ye(r, e) {
  return r.filter((t) => !(t.owner_layer === e.owner_layer && t.object_kind === e.object_kind && t.object_id === e.object_id));
}

// frontend/src/governance.js
function pe(r, e, t) {
  let i = new Set(r.person_ids.filter((s) => !e.includes(s))), o = r.current_grants.filter((s) => i.has(s.granted_by_person_id));
  return o.some((s) => !t[`${s.reaction_id}\0${s.granted_by}`]) ? null : o.map((s) => ({
    reaction_id: s.reaction_id,
    granted_by: s.granted_by,
    disposition: t[`${s.reaction_id}\0${s.granted_by}`]
  }));
}
function Ze(r, e, t, i, o, s) {
  let n = { operation_id: s, correlation_id: s };
  return r === "stage_authority" ? {
    type: "heima/v3/consent_authority/stage",
    ...n,
    expected_authority_generation_id: t.authority_generation_id,
    person_ids: i,
    dispositions: o
  } : {
    type: `heima/v3/reactions/${r === "grant" || r === "revoke" ? "set_consent" : "promote"}`,
    ...n,
    reaction_id: e.reaction_id,
    expected_configuration_generation_id: e.configuration_generation_id,
    expected_authority_transition_id: e.authority_transition_id,
    ...r === "grant" || r === "revoke" ? { household_consent: r === "grant" } : {}
  };
}
function Xe(r) {
  return r.mode === "notification_only" && !!r.configuration_generation_id;
}
function et(r) {
  return !!r.configuration_generation_id && r.authority_transition_id != null;
}

// frontend/src/setup.js
var fe = Object.freeze(["house", "devices", "people", "automations"]);
function tt(r) {
  return (r.room || []).length ? ["sensor", "actuator", "fusion_rule"].some((e) => (r[e] || []).length) ? (r.person || []).length ? (r.reaction || []).length ? null : "automations" : "people" : "devices" : "house";
}

// frontend/src/avatar.js
var it = "/heima_static/avatar/";
function ot(r) {
  return { still: `${it}${r.season}_${r.state}.webp`, animated: `${it}${r.state}.gif` };
}
function rt(r, e) {
  return e("avatar_alt", { state: e(`avatar_state.${r.state}`), season: e(`avatar_season.${r.season}`) });
}

// frontend/src/panel.js
var $t = { en: M, it: Ue }, me = class extends b {
  static properties = {
    hass: { attribute: !1 },
    _session: { state: !0 },
    _reachable: { state: !0 },
    _address: { state: !0 },
    _items: { state: !0 },
    _selected: { state: !0 },
    _renameName: { state: !0 },
    _draft: { state: !0 },
    _errors: { state: !0 },
    _dataError: { state: !0 },
    _descriptors: { state: !0 },
    _validationUnavailable: { state: !0 },
    _loadingData: { state: !0 },
    _preview: { state: !0 },
    _changeError: { state: !0 },
    _conflicts: { state: !0 },
    _busyChange: { state: !0 },
    _overview: { state: !0 },
    _todo: { state: !0 },
    _readError: { state: !0 },
    _setupStep: { state: !0 },
    _setupActive: { state: !0 },
    _authoritySelection: { state: !0 },
    _dispositionChoices: { state: !0 },
    _pendingAction: { state: !0 },
    _actionError: { state: !0 },
    _busyAction: { state: !0 }
  };
  constructor() {
    super(), this._session = null, this._reachable = !1, this._address = L(window.location.href), this._loading = !1, this._items = {}, this._selected = null, this._renameName = "", this._draft = null, this._errors = [], this._dataError = !1, this._descriptors = [], this._validationUnavailable = !1, this._loadingData = !1, this._edits = [], this._baseGeneration = void 0, this._loadSerial = 0, this._validateSerial = 0, this._preview = null, this._changeError = null, this._conflicts = [], this._busyChange = !1, this._operationId = null, this._overview = null, this._todo = null, this._readError = !1, this._setupStep = void 0, this._setupActive = !1, this._authoritySelection = null, this._dispositionChoices = {}, this._pendingAction = null, this._actionError = null, this._busyAction = !1, this._onBeforeUnload = (e) => {
      Ve(this._edits) && (e.preventDefault(), e.returnValue = "");
    }, this._onPopState = () => {
      this._selected = null, this._address = L(window.location.href);
    }, this._onOnline = () => this._loadSession();
  }
  connectedCallback() {
    super.connectedCallback(), window.addEventListener("popstate", this._onPopState), window.addEventListener("online", this._onOnline), window.addEventListener("beforeunload", this._onBeforeUnload), this._loadSession();
  }
  disconnectedCallback() {
    window.removeEventListener("popstate", this._onPopState), window.removeEventListener("online", this._onOnline), window.removeEventListener("beforeunload", this._onBeforeUnload), super.disconnectedCallback();
  }
  updated(e) {
    e.has("hass") && (this.hass?.connection?.connected === !1 ? this._reachable = !1 : (!this._session || !this._reachable) && this._loadSession()), (e.has("_address") || e.has("_session")) && this._loadObjects(), e.has("_session") && (this._loadPanelReads(), this._loadSetupProgress());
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
    return (($t[i] || M)[e] || M[e] || "").replace(/\{([a-z_]+)\}/g, (s, n) => String(t[n] ?? ""));
  }
  _navigate(e, t, i) {
    let o = He(e, t, i);
    window.history.pushState({}, "", o), this._address = L(o), this._selected = null, this._draft = null, this._errors = [], (e === "overview" || e === "todo" || e === "automations") && this._loadPanelReads();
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
  async _loadSetupProgress() {
    if (!(!this.hass || !(this._session?.roles || []).includes("administrator")))
      try {
        let e = ["room", "sensor", "actuator", "fusion_rule", "person", "reaction"], t = await Promise.all(e.map((i) => this.hass.callWS({ type: "heima/v3/objects/list", object_kind: i })));
        this._setupStep = tt(Object.fromEntries(e.map((i, o) => [i, t[o].objects]))), this._setupActive && this._setupStep && this._navigate(this._setupStep), this._setupStep || (this._setupActive = !1);
      } catch {
        this._setupStep = void 0;
      }
  }
  _startSetup() {
    this._setupStep && (this._setupActive = !0, this._navigate(this._setupStep));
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
    let i = this._overview?.consent_authority, o = this._authoritySelection || [], s = e === "stage_authority" ? pe(i, o, this._dispositionChoices) : null;
    if (e === "stage_authority" && s === null) return;
    let n = crypto.randomUUID();
    this._pendingAction = { action: e, item: t, command: Ze(
      e,
      t,
      i,
      o,
      s,
      n
    ) }, this._actionError = null;
  }
  async _confirmAction() {
    if (!(!this._pendingAction || this._busyAction)) {
      this._busyAction = !0, this._actionError = null;
      try {
        let e = await this.hass.callWS(this._pendingAction.command);
        if (e.outcome !== "applied" && e.outcome !== "idempotent_replay") {
          this._actionError = (e.rejection_codes || []).join(", ") || e.outcome, this._pendingAction = null, await this._loadPanelReads();
          return;
        }
        this._pendingAction = null, this._authoritySelection = null, this._dispositionChoices = {}, await this._loadSession(), await this._loadPanelReads();
      } catch (e) {
        this._actionError = e.code || "action_failed";
      } finally {
        this._busyAction = !1;
      }
    }
  }
  async _loadObjects() {
    let e = this._session?.roles || [], t = le[this._address.section];
    if (!this.hass || !e.includes("administrator") || !t) {
      ++this._loadSerial, this._selected = null;
      return;
    }
    let i = ++this._loadSerial;
    this._dataError = !1, this._loadingData = !0;
    try {
      let o = await Promise.all(t.map((l) => this.hass.callWS({ type: "heima/v3/objects/list", object_kind: l }))), s = this._address.section === "automations" ? (await this.hass.callWS({ type: "heima/v3/reactions/descriptors" })).descriptors : [];
      if (i !== this._loadSerial) return;
      let n = he(o);
      if (this._edits.length || (this._baseGeneration = n), this._items = Object.fromEntries(t.map((l, d) => [l, o[d].objects])), this._descriptors = s, this._selected = null, this._address.id) {
        let l = await this.hass.callWS({
          type: "heima/v3/objects/get",
          object_kind: this._address.type,
          object_id: this._address.id
        });
        if (l.composed_generation_id !== n) throw new Error("Stale object query");
        i === this._loadSerial && (this._selected = l.object, this._renameName = l.object?.definition?.display_name ?? "");
      }
    } catch {
      i === this._loadSerial && (this._dataError = !0);
    } finally {
      i === this._loadSerial && (this._loadingData = !1);
    }
  }
  _startDraft(e, t = null) {
    let i = ce(e, t);
    i && (this._draft = { kind: e, id: "", payload: i, descriptor: t }, this._errors = [], this._validationUnavailable = !1);
  }
  _editSelected() {
    let e = this._selected;
    if (!e) return;
    let t = e.object_kind === "reaction" ? this._descriptors.find((o) => o.reaction_descriptor_id === e.definition.configuration.reaction_descriptor_id) : null, i = Fe(e.object_kind, e.definition);
    i && (this._draft = {
      kind: e.object_kind,
      id: e.object_id,
      payload: i,
      descriptor: t,
      current: e
    }, this._errors = [], this._validationUnavailable = !1);
  }
  _setId(e) {
    this._draft = { ...this._draft, id: e.target.value }, this._validateDraft();
  }
  _setField(e, t) {
    this._draft = { ...this._draft, payload: Be(this._draft.payload, e, t) }, this._validateDraft();
  }
  _changeArray(e, t) {
    let i = structuredClone(this._draft), o = e.slice(1).split("/"), s = i.payload;
    for (let n of o) s = s[n];
    t === null ? s.push(structuredClone(s[0])) : s.splice(t, 1), this._draft = i, this._validateDraft();
  }
  async _validateDraft() {
    let e = this._draft, t = e && W(e.kind, e.payload, e.id);
    if (!t) {
      this._errors = [];
      return;
    }
    let i = e.current ? F(e.current, "replace", e.payload) : _e(e.kind, t, e.payload), o = j(this._edits, i), s = ++this._validateSerial;
    this._validationUnavailable = !1;
    try {
      let n = await this.hass.callWS({
        type: "heima/v3/change_set/validate_edit",
        edit: i,
        change_set: S(this._baseGeneration, o)
      });
      s === this._validateSerial && (this._errors = n.errors);
    } catch {
      s === this._validateSerial && (this._validationUnavailable = !0);
    }
  }
  async _stageDraft() {
    ++this._validateSerial;
    let { kind: e, id: t, payload: i } = this._draft, o = W(e, i, t);
    if (!o) {
      this._errors = [{ object_kind: e, object_id: o, field_path: null, code: "required", params: {} }];
      return;
    }
    let s = this._draft.current ? F(this._draft.current, "replace", i) : _e(e, o, i), n = j(this._edits, s);
    try {
      let l = await this.hass.callWS({
        type: "heima/v3/change_set/validate_edit",
        edit: s,
        change_set: S(this._baseGeneration, n)
      });
      if (this._errors = l.errors, l.errors.length) return;
      this._edits = n, this._preview = null, this._operationId = null, this._changeError = null, this._draft = null, this._validationUnavailable = !1, this.requestUpdate();
    } catch {
      this._validationUnavailable = !0;
    }
  }
  async _stageReactionRename() {
    if (this._address.type !== "reaction" || !this._selected) return;
    let e = We(this._selected, this._renameName), t = j(this._edits, e);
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
  async _stageRemove() {
    if (!this._selected) return;
    let e = F(this._selected, "remove"), t = j(this._edits, e);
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
  _discardEdit(e) {
    this._edits = Ye(this._edits, e), this._conflicts = this._conflicts.filter((t) => t.edit !== e), this._conflicts.length || (this._changeError = null), this._preview = null, this._operationId = null, this.requestUpdate();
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
          change_set: S(this._baseGeneration, this._edits)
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
      let e = [...new Set(this._edits.map((l) => l.object_kind))], t = await Promise.all(e.map((l) => this.hass.callWS({ type: "heima/v3/objects/list", object_kind: l }))), i = he(t), o = Object.fromEntries(e.map((l, d) => [l, t[d].objects])), { edits: s, conflicts: n } = Je(this._edits, o);
      this._edits = s, this._conflicts = n, this._baseGeneration = i, this._preview = null, this._operationId = null, n.length ? this._changeError = "resolve_conflicts" : (this._changeError = null, this._busyChange = !1, await this._previewChanges()), this.requestUpdate();
    } catch {
      this._changeError = "rebase_failed";
    }
  }
  async _applyChanges() {
    if (!(!ue(this._preview) || this._conflicts.length || this._busyChange)) {
      this._busyChange = !0, this._changeError = null, this._operationId = Qe(this._operationId);
      try {
        await this.hass.callWS({
          type: "heima/v3/change_set/apply",
          change_set: S(this._baseGeneration, this._edits),
          impact_fingerprint: Ke(this._preview),
          operation_id: this._operationId
        }), this._edits = [], this._preview = null, this._conflicts = [], this._operationId = null, await this._loadSession(), await this._loadObjects(), await this._loadSetupProgress(), await this._loadPanelReads();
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
                <button @click=${() => this._navigate("people")}>${this._t("open_related")}</button>` : a`${this._errorObject(t)} ${this._errorText(t)}`}
            ${t.field_path || ""}</p>`) : a`<p>${this._t("no_errors")}</p>`}</section>
        <button ?disabled=${this._busyChange || !ue(e)}
          @click=${() => this._applyChanges()}>${this._t("apply_changes")}</button>
      </div>` : ""}
    </section>`;
  }
  // The object whose form shows the errors; others keep their own reference (Layer 8 §6.3).
  _errorOwner() {
    if (this._draft) {
      let { kind: e, id: t, payload: i } = this._draft;
      return { kind: e, id: W(e, i, t) };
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
  _renderErrors(e) {
    return Ge(this._errors, e, this._errorOwner()).map((t) => this._renderError(t));
  }
  _renderError(e) {
    return a`<span class="field-error" role="alert">${B(e, this._errorOwner()) ? a`${this._errorObject(e)} ` : ""}${this._errorText(e)}
      ${e.code === "out_of_range" && e.params?.min !== void 0 && e.params?.max !== void 0 ? this._t("staging_error.range_bounds", e.params) : ""}</span>`;
  }
  _renderField(e, t, i) {
    return Array.isArray(t) ? a`<fieldset><legend>${this._t(`field.${e}`)}</legend>
      ${this._renderErrors(i)}
      ${t.map((o, s) => a`<div class="array-item">
        ${this._renderErrors(`${i}/${s}`)}
        ${this._renderFields(o, `${i}/${s}`)}
        ${t.length > 1 ? a`<button @click=${() => this._changeArray(i, s)}>${this._t("remove_item")}</button>` : ""}</div>`)}
      ${t.length && (i !== "/bundle" || t.length < this._draft?.descriptor?.max_actuation_members) ? a`<button @click=${() => this._changeArray(i, null)}>${this._t("add_item")}</button>` : ""}
    </fieldset>` : e === "canonical_envelope" ? a`<fieldset><legend>${this._t(`field.${e}`)}</legend>
      <p>${this._t("descriptor_provided")}</p>${this._renderErrors(i)}</fieldset>` : t !== null && typeof t == "object" ? a`<fieldset>
      <legend>${this._t(`field.${e}`)}</legend>${this._renderErrors(i)}
      ${this._renderFields(t, i)}</fieldset>` : a`<label>${this._t(`field.${e}`)}
      ${e === "reaction_descriptor_id" || e === "reaction_descriptor_version" || e === "display_name" && this._draft?.current?.object_kind === "reaction" ? a`<input .value=${t === null ? "" : String(t)} readonly>` : e === "action_intent" ? a`<select .value=${t}
          @change=${(o) => this._setField(i, o.target.value)}>
          ${(this._draft?.descriptor?.legal_action_intents || []).map((o) => a`
            <option value=${o}>${this._t(`action_intent.${o}`)}</option>`)}</select>` : e === "timing_path_id" ? a`<select .value=${t || ""}
        @change=${(o) => this._setField(i, o.target.value)}>
        <option value="">${this._t("timing_path.none")}</option>
        ${Object.keys(this._draft?.descriptor?.delay_timer_paths || {}).map((o) => a`
          <option value=${o}>${this._t(`timing_path.${o}`)}</option>`)}</select>` : e === "scope" ? a`<select .value=${t}
          @change=${(o) => this._setField(i, o.target.value)}>
          <option value="room">${this._t("scope.room")}</option>
          <option value="casa">${this._t("scope.casa")}</option></select>` : typeof t == "boolean" ? a`<select .value=${String(t)}
        @change=${(o) => this._setField(i, o.target.value)}>
        <option value="true">${this._t("yes")}</option><option value="false">${this._t("no")}</option></select>` : a`<input .value=${t === null ? "" : String(t)}
          type=${typeof t == "number" || de.includes(e) ? "number" : "text"}
          @input=${(o) => this._setField(i, o.target.value)}>`}
      ${this._renderErrors(i)}</label>`;
  }
  _renderFields(e, t = "") {
    return Object.entries(e).map(([i, o]) => this._renderField(i, o, `${t}/${i}`));
  }
  _renderAdmin(e) {
    let t = le[e];
    return t ? this._dataError ? a`<div role="alert">${this._t("load_error")}
      <button @click=${() => this._loadObjects()}>${this._t("retry")}</button></div>` : a`${t.map((i) => a`<section class="object-list">
      <h3>${this._t(`kind.${i}`)}</h3>
      ${(this._items[i] || []).map((o) => a`<button
        @click=${() => this._navigate(e, i, o.object_id)}>${o.object_id}</button>`)}
      ${i === "reaction" ? this._descriptors.map((o) => a`<button
        ?disabled=${this._loadingData || this._baseGeneration === void 0}
        @click=${() => this._startDraft(i, o)}>${this._t(
      "add_object",
      { kind: this._t(o.label_key) }
    )}</button>`) : a`<button ?disabled=${this._loadingData || this._baseGeneration === void 0}
        @click=${() => this._startDraft(i)}>${this._t("add_object", { kind: this._t(`kind.${i}`) })}</button>`}
    </section>`)}` : a`<div class="empty">${this._t("section_later")}</div>`;
  }
  _renderInspector() {
    return this._draft ? a`<h2>${this._draft.current ? this._t(
      "edit_object",
      { kind: this._t(`kind.${this._draft.kind}`) }
    ) : this._t(
      "new_object",
      { kind: this._t(`kind.${this._draft.kind}`) }
    )}</h2>
      ${this._draft.kind === "reaction" && this._draft.descriptor ? a`<p>${this._t(this._draft.descriptor.label_key)}</p>` : ""}
      ${this._draft.kind === "reaction" || this._draft.kind === "guard_profile" ? a`
        <label>${this._t("object_id")}<input .value=${this._draft.id}
          ?readonly=${!!this._draft.current} @input=${this._setId}></label>` : ""}
      ${this._validationUnavailable ? a`<p role="alert">${this._t("validation_unavailable")}</p>` : ""}
      ${G(this._errors, this._draft.payload, this._errorOwner()).map((e) => this._renderError(e))}
      ${this._renderFields(this._draft.payload)}
      <button @click=${() => this._stageDraft()}>${this._t("stage_edit")}</button>
      <button @click=${() => {
      this._draft = null, this._errors = [];
    }}>${this._t("cancel")}</button>` : this._address.id && !this._selected ? a`<h2>${this._t("inspector")}</h2>
      <p>${this._t(this._loadingData ? "loading" : "unavailable_item")}</p>` : this._selected ? a`<h2>${this._t("inspector")}</h2>
      <p>${this._selected.object_id}</p>
      <h3>${this._t("saved_definition")}</h3>
      <pre class="saved-definition">${JSON.stringify(m(this._selected.definition), null, 2)}</pre>
      <button @click=${() => this._editSelected()}>${this._t("edit_object_button")}</button>
      <button @click=${() => this._stageRemove()}>${this._t("remove_object_button")}</button>
      ${this._validationUnavailable ? a`<p role="alert">${this._t("validation_unavailable")}</p>` : ""}
      ${G(this._errors, {}, this._errorOwner()).map((e) => this._renderError(e))}
      ${this._address.type === "reaction" ? a`
        <label>${this._t("field.display_name")}
          <input .value=${this._renameName} @input=${(e) => {
      this._renameName = e.target.value, this._errors = [];
    }}>
          ${this._renderErrors("/display_name")}</label>
        ${this._validationUnavailable ? a`<p role="alert">${this._t("validation_unavailable")}</p>` : ""}
        ${G(this._errors, { display_name: this._renameName }, this._errorOwner()).map((e) => this._renderError(e))}
        <button @click=${() => this._stageReactionRename()}>${this._t("stage_rename")}</button>` : ""}` : a`<h2>${this._t("inspector")}</h2><p>${this._t("select_item")}</p>
      ${this._edits.length ? a`<p>${this._t("staged_count", { count: this._edits.length })}</p>` : ""}`;
  }
  _renderAutomations(e) {
    let t = e.includes("administrator"), i = e.includes("resident") && this._session?.consent_authority, o = this._overview?.consent_authority?.current_grants || [], s = this._overview?.automations || [];
    return a`<section class="object-list"><h3>${this._t("automations")}</h3>
      ${s.length ? s.map((n) => a`<article class="governance-item">
        <strong>${n.display_name}</strong><span>${this._t(`mode.${n.mode}`)}</span>
        ${t && Xe(n) ? a`<button
          @click=${() => this._prepareAction("promote", n)}>${this._t("promote")}</button>` : ""}
        ${i && et(n) && (!t || o.some((l) => l.reaction_id === n.reaction_id)) ? a`<button
          @click=${() => this._prepareAction("revoke", n)}>${this._t("revoke_consent")}</button>` : ""}
      </article>`) : a`<p>${this._t("no_automations")}</p>`}
    </section>`;
  }
  _renderAuthority() {
    let e = this._overview?.consent_authority;
    if (!e) return "";
    let t = this._authoritySelection || e.person_ids, i = (this._items.person || []).filter((l) => {
      let d = l.definition?.$fields || {};
      return d.household_role === "resident" && !!d.ha_user_id;
    }), o = new Set(e.person_ids.filter((l) => !t.includes(l))), s = e.current_grants.filter((l) => o.has(l.granted_by_person_id)), n = t.length !== e.person_ids.length || t.some((l) => !e.person_ids.includes(l));
    return a`<section class="object-list"><h3>${this._t("consent_authority")}</h3>
      <p>${this._t("authority_help")}</p>
      ${i.map((l) => a`<label><input type="checkbox"
        .checked=${t.includes(l.object_id)}
        @change=${(d) => this._setAuthorityPerson(l.object_id, d.target.checked)}>
        ${l.definition.$fields.display_name || l.object_id}</label>`)}
      ${s.map((l) => a`<label>${this._t("grant_disposition", { id: l.reaction_id })}
        <select .value=${this._dispositionChoices[`${l.reaction_id}\0${l.granted_by}`] || ""}
          @change=${(d) => this._setDisposition(l, d.target.value)}>
          <option value="">${this._t("choose_disposition")}</option>
          <option value="retain_current_consent">${this._t("retain_current_consent")}</option>
          <option value="revoke_current_consent">${this._t("revoke_current_consent")}</option>
        </select></label>`)}
      <button ?disabled=${!n || pe(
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
    return a`<section class="object-list">${e.length ? e.map((t) => a`
      <article class="governance-item"><strong>${t.display_name}</strong>
        <button @click=${() => this._prepareAction("grant", t)}>${this._t("grant_consent")}</button>
      </article>`) : a`<p>${this._t("no_consent_requests")}</p>`}</section>`;
  }
  _renderActionDialog() {
    let e = this._pendingAction;
    return e ? a`<div class="dialog-backdrop"><section class="action-dialog" role="dialog"
      aria-modal="true" aria-label=${this._t("confirm_action")}>
      <h2>${this._t(`action.${e.action}`)}</h2>
      <p>${this._t(
      `consequence.${e.action}`,
      { name: e.item?.display_name || "" }
    )}</p>
      ${this._actionError ? a`<p role="alert">${this._t(
      "action_rejected",
      { code: this._actionError }
    )}</p>` : ""}
      <button ?disabled=${this._busyAction} @click=${() => this._confirmAction()}>
        ${this._t("confirm_action")}</button>
      <button ?disabled=${this._busyAction} @click=${() => {
      this._pendingAction = null;
    }}>
        ${this._t("cancel")}</button>
    </section></div>` : "";
  }
  _renderAvatar() {
    let e = this._overview?.avatar;
    if (!e) return "";
    let t = ot(e);
    return a`<picture class="avatar">
      <source srcset=${t.animated} media="(prefers-reduced-motion: no-preference)">
      <img src=${t.still} width="96" height="96" alt=${rt(e, this._t.bind(this))}></picture>`;
  }
  render() {
    let e = Te(this._session, this._reachable), t = this._session?.roles || [], i = t.includes("administrator"), o = t.includes("resident"), s = i ? this._address.section : o && ["overview", "todo", "automations"].includes(this._address.section) ? this._address.section : "overview", n = qe(this.hass), l = e === "ready" ? Ne(n, t) : null;
    return e === "unreachable" ? a`
      <main class="center" role="alert"><h1>${this._t("unreachable")}</h1>
        <button @click=${() => this._loadSession()}>${this._t("retry")}</button></main>` : a`
      <header><h1>${this._t("panel_title")}</h1>
        ${this._renderAvatar()}
        ${["ok", "degraded", "error"].includes(n) ? a`<span class="chip">${this._t("status")}: ${this._t(`health_chip_${n}`)}</span>` : ""}</header>
      ${i || o ? a`<nav aria-label=${this._t("panel_title")}>
        ${(i ? Ie : ["overview", "todo", "automations"]).concat(i && o ? ["todo"] : []).map((d) => a`<button class=${s === d ? "selected" : ""}
          @click=${() => this._navigate(d)}>${this._t(d)}</button>`)}</nav>` : ""}
      ${l ? a`<div class="banner" role="status">${this._t(l)}</div>` : ""}
      ${i ? this._renderChanges() : ""}
      <div class="layout"><main>
        <h2>${this._t(s)}</h2>
        ${this._actionError && !this._pendingAction ? a`<p role="alert">${this._t(
      "action_rejected",
      { code: this._actionError }
    )}</p>` : ""}
        ${i && this._setupActive && this._setupStep === s ? a`<div class="banner" role="status">${this._t(
      "setup_current",
      { step: this._t(s), order: fe.indexOf(s) + 1 }
    )}</div>` : ""}
        ${this._readError ? a`<p role="alert">${this._t("load_error")}
          <button @click=${() => this._loadPanelReads()}>${this._t("retry")}</button></p>` : ""}
        ${!i && e === "unconfigured" ? a`<div class="empty"><p>${this._t("unconfigured_public")}</p></div>` : s === "overview" ? a`
            ${i && this._setupStep ? a`<div class="empty"><p>${this._t("setup_intro")}</p>
              <p>${fe.map((d) => this._t(d)).join(" \u2192 ")}</p>
              <button @click=${() => this._startSetup()}>${this._t("continue_setup")}</button></div>` : ""}
            ${this._renderAutomations(t)}` : s === "todo" ? this._renderTodo() : s === "automations" ? a`${i ? this._renderAdmin(s) : ""}
                ${this._renderAutomations(t)}` : s === "people" ? a`${this._renderAdmin(s)}${this._renderAuthority()}` : this._renderAdmin(s)}
      </main>${i ? a`<aside>${this._renderInspector()}</aside>` : ""}</div>
      ${this._renderActionDialog()}`;
  }
  static styles = K`
    :host { display:block; min-height:100%; color:var(--primary-text-color); background:var(--primary-background-color); font-family:var(--paper-font-body1_-_font-family, inherit); }
    header { display:flex; align-items:center; gap:12px; padding:18px 24px; border-bottom:1px solid var(--divider-color); }
    h1 { font-size:1.35rem; margin:0 auto 0 0; } h2 { font-size:1.2rem; margin:0 0 18px; }
    .avatar img { display:block; width:96px; height:96px; border-radius:16px; object-fit:cover; }
    @media (max-width: 600px) { .avatar img { width:72px; height:72px; } }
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
    .governance-item { display:flex; flex-wrap:wrap; align-items:center; gap:12px; padding:10px 0; border-top:1px solid var(--divider-color); }
    .governance-item strong { margin-right:auto; } .dialog-backdrop { position:fixed; inset:0; z-index:10; background:#0008; display:grid; place-items:center; padding:16px; }
    .action-dialog { background:var(--card-background-color); border-radius:12px; padding:22px; max-width:480px; width:100%; box-sizing:border-box; }
    .action-dialog button { margin-right:8px; }
    input[type=checkbox] { width:auto; margin-right:8px; }
    .change-set { margin:16px 20px; padding:12px; border:1px solid var(--divider-color); border-radius:8px; background:var(--card-background-color); }
    .change-set button { margin-left:8px; } .preview { display:grid; grid-template-columns:repeat(3,minmax(0,1fr)); gap:12px; margin-top:12px; }
    .preview section { padding:10px; border:1px solid var(--divider-color); border-radius:8px; overflow-wrap:anywhere; }
    .preview h3 { margin-top:0; } .preview ul { padding-left:20px; }
    .saved-definition { white-space:pre-wrap; overflow-wrap:anywhere; font-size:.8rem; }
    @media(max-width:899px) { .layout, .preview { grid-template-columns:1fr; } }
  `;
};
customElements.define("heima-v3-panel", me);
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
