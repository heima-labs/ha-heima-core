// node_modules/@lit/reactive-element/css-tag.js
var ee = globalThis, te = ee.ShadowRoot && (ee.ShadyCSS === void 0 || ee.ShadyCSS.nativeShadow) && "adoptedStyleSheets" in Document.prototype && "replace" in CSSStyleSheet.prototype, me = Symbol(), Je = /* @__PURE__ */ new WeakMap(), B = class {
  constructor(e, t, i) {
    if (this._$cssResult$ = !0, i !== me) throw Error("CSSResult is not constructable. Use `unsafeCSS` or `css` instead.");
    this.cssText = e, this.t = t;
  }
  get styleSheet() {
    let e = this.o, t = this.t;
    if (te && e === void 0) {
      let i = t !== void 0 && t.length === 1;
      i && (e = Je.get(t)), e === void 0 && ((this.o = e = new CSSStyleSheet()).replaceSync(this.cssText), i && Je.set(t, e));
    }
    return e;
  }
  toString() {
    return this.cssText;
  }
}, Ze = (r) => new B(typeof r == "string" ? r : r + "", void 0, me), ge = (r, ...e) => {
  let t = r.length === 1 ? r[0] : e.reduce((i, o, n) => i + ((s) => {
    if (s._$cssResult$ === !0) return s.cssText;
    if (typeof s == "number") return s;
    throw Error("Value passed to 'css' function must be a 'css' function result: " + s + ". Use 'unsafeCSS' to pass non-literal values, but take care to ensure page security.");
  })(o) + r[n + 1], r[0]);
  return new B(t, r, me);
}, Ye = (r, e) => {
  if (te) r.adoptedStyleSheets = e.map((t) => t instanceof CSSStyleSheet ? t : t.styleSheet);
  else for (let t of e) {
    let i = document.createElement("style"), o = ee.litNonce;
    o !== void 0 && i.setAttribute("nonce", o), i.textContent = t.cssText, r.appendChild(i);
  }
}, ve = te ? (r) => r : (r) => r instanceof CSSStyleSheet ? ((e) => {
  let t = "";
  for (let i of e.cssRules) t += i.cssText;
  return Ze(t);
})(r) : r;

// node_modules/@lit/reactive-element/reactive-element.js
var { is: Yt, defineProperty: Xt, getOwnPropertyDescriptor: ei, getOwnPropertyNames: ti, getOwnPropertySymbols: ii, getPrototypeOf: oi } = Object, ie = globalThis, Xe = ie.trustedTypes, ni = Xe ? Xe.emptyScript : "", ri = ie.reactiveElementPolyfillSupport, M = (r, e) => r, be = { toAttribute(r, e) {
  switch (e) {
    case Boolean:
      r = r ? ni : null;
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
} }, tt = (r, e) => !Yt(r, e), et = { attribute: !0, type: String, converter: be, reflect: !1, useDefault: !1, hasChanged: tt };
Symbol.metadata ??= Symbol("metadata"), ie.litPropertyMetadata ??= /* @__PURE__ */ new WeakMap();
var A = class extends HTMLElement {
  static addInitializer(e) {
    this._$Ei(), (this.l ??= []).push(e);
  }
  static get observedAttributes() {
    return this.finalize(), this._$Eh && [...this._$Eh.keys()];
  }
  static createProperty(e, t = et) {
    if (t.state && (t.attribute = !1), this._$Ei(), this.prototype.hasOwnProperty(e) && ((t = Object.create(t)).wrapped = !0), this.elementProperties.set(e, t), !t.noAccessor) {
      let i = Symbol(), o = this.getPropertyDescriptor(e, i, t);
      o !== void 0 && Xt(this.prototype, e, o);
    }
  }
  static getPropertyDescriptor(e, t, i) {
    let { get: o, set: n } = ei(this.prototype, e) ?? { get() {
      return this[t];
    }, set(s) {
      this[t] = s;
    } };
    return { get: o, set(s) {
      let l = o?.call(this);
      n?.call(this, s), this.requestUpdate(e, l, i);
    }, configurable: !0, enumerable: !0 };
  }
  static getPropertyOptions(e) {
    return this.elementProperties.get(e) ?? et;
  }
  static _$Ei() {
    if (this.hasOwnProperty(M("elementProperties"))) return;
    let e = oi(this);
    e.finalize(), e.l !== void 0 && (this.l = [...e.l]), this.elementProperties = new Map(e.elementProperties);
  }
  static finalize() {
    if (this.hasOwnProperty(M("finalized"))) return;
    if (this.finalized = !0, this._$Ei(), this.hasOwnProperty(M("properties"))) {
      let t = this.properties, i = [...ti(t), ...ii(t)];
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
      for (let o of i) t.unshift(ve(o));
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
    return Ye(e, this.constructor.elementStyles), e;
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
      let n = (i.converter?.toAttribute !== void 0 ? i.converter : be).toAttribute(t, i.type);
      this._$Em = e, n == null ? this.removeAttribute(o) : this.setAttribute(o, n), this._$Em = null;
    }
  }
  _$AK(e, t) {
    let i = this.constructor, o = i._$Eh.get(e);
    if (o !== void 0 && this._$Em !== o) {
      let n = i.getPropertyOptions(o), s = typeof n.converter == "function" ? { fromAttribute: n.converter } : n.converter?.fromAttribute !== void 0 ? n.converter : be;
      this._$Em = o;
      let l = s.fromAttribute(t, n.type);
      this[o] = l ?? this._$Ej?.get(o) ?? l, this._$Em = null;
    }
  }
  requestUpdate(e, t, i, o = !1, n) {
    if (e !== void 0) {
      let s = this.constructor;
      if (o === !1 && (n = this[e]), i ??= s.getPropertyOptions(e), !((i.hasChanged ?? tt)(n, t) || i.useDefault && i.reflect && n === this._$Ej?.get(e) && !this.hasAttribute(s._$Eu(e, i)))) return;
      this.C(e, t, i);
    }
    this.isUpdatePending === !1 && (this._$ES = this._$EP());
  }
  C(e, t, { useDefault: i, reflect: o, wrapped: n }, s) {
    i && !(this._$Ej ??= /* @__PURE__ */ new Map()).has(e) && (this._$Ej.set(e, s ?? t ?? this[e]), n !== !0 || s !== void 0) || (this._$AL.has(e) || (this.hasUpdated || i || (t = void 0), this._$AL.set(e, t)), o === !0 && this._$Em !== e && (this._$Eq ??= /* @__PURE__ */ new Set()).add(e));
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
        for (let [o, n] of this._$Ep) this[o] = n;
        this._$Ep = void 0;
      }
      let i = this.constructor.elementProperties;
      if (i.size > 0) for (let [o, n] of i) {
        let { wrapped: s } = n, l = this[o];
        s !== !0 || this._$AL.has(o) || l === void 0 || this.C(o, void 0, n, l);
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
A.elementStyles = [], A.shadowRootOptions = { mode: "open" }, A[M("elementProperties")] = /* @__PURE__ */ new Map(), A[M("finalized")] = /* @__PURE__ */ new Map(), ri?.({ ReactiveElement: A }), (ie.reactiveElementVersions ??= []).push("2.1.2");

// node_modules/lit-html/lit-html.js
var xe = globalThis, it = (r) => r, oe = xe.trustedTypes, ot = oe ? oe.createPolicy("lit-html", { createHTML: (r) => r }) : void 0, lt = "$lit$", j = `lit$${Math.random().toFixed(9).slice(2)}$`, dt = "?" + j, si = `<${dt}>`, z = document, G = () => z.createComment(""), L = (r) => r === null || typeof r != "object" && typeof r != "function", je = Array.isArray, ai = (r) => je(r) || typeof r?.[Symbol.iterator] == "function", ye = `[ \t\n\f\r]`, W = /<(?:(!--|\/[^a-zA-Z])|(\/?[a-zA-Z][^>\s]*)|(\/?$))/g, nt = /-->/g, rt = />/g, C = RegExp(`>|${ye}(?:([^\\s"'>=/]+)(${ye}*=${ye}*(?:[^ \t\n\f\r"'\`<>=]|("|')|))|$)`, "g"), st = /'/g, at = /"/g, _t = /^(?:script|style|textarea|title)$/i, Ee = (r) => (e, ...t) => ({ _$litType$: r, strings: e, values: t }), c = Ee(1), xi = Ee(2), ji = Ee(3), P = Symbol.for("lit-noChange"), g = Symbol.for("lit-nothing"), ct = /* @__PURE__ */ new WeakMap(), D = z.createTreeWalker(z, 129);
function ut(r, e) {
  if (!je(r) || !r.hasOwnProperty("raw")) throw Error("invalid template strings array");
  return ot !== void 0 ? ot.createHTML(e) : e;
}
var ci = (r, e) => {
  let t = r.length - 1, i = [], o, n = e === 2 ? "<svg>" : e === 3 ? "<math>" : "", s = W;
  for (let l = 0; l < t; l++) {
    let a = r[l], _, u, d = -1, p = 0;
    for (; p < a.length && (s.lastIndex = p, u = s.exec(a), u !== null); ) p = s.lastIndex, s === W ? u[1] === "!--" ? s = nt : u[1] !== void 0 ? s = rt : u[2] !== void 0 ? (_t.test(u[2]) && (o = RegExp("</" + u[2], "g")), s = C) : u[3] !== void 0 && (s = C) : s === C ? u[0] === ">" ? (s = o ?? W, d = -1) : u[1] === void 0 ? d = -2 : (d = s.lastIndex - u[2].length, _ = u[1], s = u[3] === void 0 ? C : u[3] === '"' ? at : st) : s === at || s === st ? s = C : s === nt || s === rt ? s = W : (s = C, o = void 0);
    let h = s === C && r[l + 1].startsWith("/>") ? " " : "";
    n += s === W ? a + si : d >= 0 ? (i.push(_), a.slice(0, d) + lt + a.slice(d) + j + h) : a + j + (d === -2 ? l : h);
  }
  return [ut(r, n + (r[t] || "<?>") + (e === 2 ? "</svg>" : e === 3 ? "</math>" : "")), i];
}, V = class r {
  constructor({ strings: e, _$litType$: t }, i) {
    let o;
    this.parts = [];
    let n = 0, s = 0, l = e.length - 1, a = this.parts, [_, u] = ci(e, t);
    if (this.el = r.createElement(_, i), D.currentNode = this.el.content, t === 2 || t === 3) {
      let d = this.el.content.firstChild;
      d.replaceWith(...d.childNodes);
    }
    for (; (o = D.nextNode()) !== null && a.length < l; ) {
      if (o.nodeType === 1) {
        if (o.hasAttributes()) for (let d of o.getAttributeNames()) if (d.endsWith(lt)) {
          let p = u[s++], h = o.getAttribute(d).split(j), f = /([.?@])?(.*)/.exec(p);
          a.push({ type: 1, index: n, name: f[2], strings: h, ctor: f[1] === "." ? we : f[1] === "?" ? ke : f[1] === "@" ? Se : T }), o.removeAttribute(d);
        } else d.startsWith(j) && (a.push({ type: 6, index: n }), o.removeAttribute(d));
        if (_t.test(o.tagName)) {
          let d = o.textContent.split(j), p = d.length - 1;
          if (p > 0) {
            o.textContent = oe ? oe.emptyScript : "";
            for (let h = 0; h < p; h++) o.append(d[h], G()), D.nextNode(), a.push({ type: 2, index: ++n });
            o.append(d[p], G());
          }
        }
      } else if (o.nodeType === 8) if (o.data === dt) a.push({ type: 2, index: n });
      else {
        let d = -1;
        for (; (d = o.data.indexOf(j, d + 1)) !== -1; ) a.push({ type: 7, index: n }), d += j.length - 1;
      }
      n++;
    }
  }
  static createElement(e, t) {
    let i = z.createElement("template");
    return i.innerHTML = e, i;
  }
};
function N(r, e, t = r, i) {
  if (e === P) return e;
  let o = i !== void 0 ? t._$Co?.[i] : t._$Cl, n = L(e) ? void 0 : e._$litDirective$;
  return o?.constructor !== n && (o?._$AO?.(!1), n === void 0 ? o = void 0 : (o = new n(r), o._$AT(r, t, i)), i !== void 0 ? (t._$Co ??= [])[i] = o : t._$Cl = o), o !== void 0 && (e = N(r, o._$AS(r, e.values), o, i)), e;
}
var $e = class {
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
    let { el: { content: t }, parts: i } = this._$AD, o = (e?.creationScope ?? z).importNode(t, !0);
    D.currentNode = o;
    let n = D.nextNode(), s = 0, l = 0, a = i[0];
    for (; a !== void 0; ) {
      if (s === a.index) {
        let _;
        a.type === 2 ? _ = new K(n, n.nextSibling, this, e) : a.type === 1 ? _ = new a.ctor(n, a.name, a.strings, this, e) : a.type === 6 && (_ = new Ae(n, this, e)), this._$AV.push(_), a = i[++l];
      }
      s !== a?.index && (n = D.nextNode(), s++);
    }
    return D.currentNode = z, o;
  }
  p(e) {
    let t = 0;
    for (let i of this._$AV) i !== void 0 && (i.strings !== void 0 ? (i._$AI(e, i, t), t += i.strings.length - 2) : i._$AI(e[t])), t++;
  }
}, K = class r {
  get _$AU() {
    return this._$AM?._$AU ?? this._$Cv;
  }
  constructor(e, t, i, o) {
    this.type = 2, this._$AH = g, this._$AN = void 0, this._$AA = e, this._$AB = t, this._$AM = i, this.options = o, this._$Cv = o?.isConnected ?? !0;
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
    e = N(this, e, t), L(e) ? e === g || e == null || e === "" ? (this._$AH !== g && this._$AR(), this._$AH = g) : e !== this._$AH && e !== P && this._(e) : e._$litType$ !== void 0 ? this.$(e) : e.nodeType !== void 0 ? this.T(e) : ai(e) ? this.k(e) : this._(e);
  }
  O(e) {
    return this._$AA.parentNode.insertBefore(e, this._$AB);
  }
  T(e) {
    this._$AH !== e && (this._$AR(), this._$AH = this.O(e));
  }
  _(e) {
    this._$AH !== g && L(this._$AH) ? this._$AA.nextSibling.data = e : this.T(z.createTextNode(e)), this._$AH = e;
  }
  $(e) {
    let { values: t, _$litType$: i } = e, o = typeof i == "number" ? this._$AC(e) : (i.el === void 0 && (i.el = V.createElement(ut(i.h, i.h[0]), this.options)), i);
    if (this._$AH?._$AD === o) this._$AH.p(t);
    else {
      let n = new $e(o, this), s = n.u(this.options);
      n.p(t), this.T(s), this._$AH = n;
    }
  }
  _$AC(e) {
    let t = ct.get(e.strings);
    return t === void 0 && ct.set(e.strings, t = new V(e)), t;
  }
  k(e) {
    je(this._$AH) || (this._$AH = [], this._$AR());
    let t = this._$AH, i, o = 0;
    for (let n of e) o === t.length ? t.push(i = new r(this.O(G()), this.O(G()), this, this.options)) : i = t[o], i._$AI(n), o++;
    o < t.length && (this._$AR(i && i._$AB.nextSibling, o), t.length = o);
  }
  _$AR(e = this._$AA.nextSibling, t) {
    for (this._$AP?.(!1, !0, t); e !== this._$AB; ) {
      let i = it(e).nextSibling;
      it(e).remove(), e = i;
    }
  }
  setConnected(e) {
    this._$AM === void 0 && (this._$Cv = e, this._$AP?.(e));
  }
}, T = class {
  get tagName() {
    return this.element.tagName;
  }
  get _$AU() {
    return this._$AM._$AU;
  }
  constructor(e, t, i, o, n) {
    this.type = 1, this._$AH = g, this._$AN = void 0, this.element = e, this.name = t, this._$AM = o, this.options = n, i.length > 2 || i[0] !== "" || i[1] !== "" ? (this._$AH = Array(i.length - 1).fill(new String()), this.strings = i) : this._$AH = g;
  }
  _$AI(e, t = this, i, o) {
    let n = this.strings, s = !1;
    if (n === void 0) e = N(this, e, t, 0), s = !L(e) || e !== this._$AH && e !== P, s && (this._$AH = e);
    else {
      let l = e, a, _;
      for (e = n[0], a = 0; a < n.length - 1; a++) _ = N(this, l[i + a], t, a), _ === P && (_ = this._$AH[a]), s ||= !L(_) || _ !== this._$AH[a], _ === g ? e = g : e !== g && (e += (_ ?? "") + n[a + 1]), this._$AH[a] = _;
    }
    s && !o && this.j(e);
  }
  j(e) {
    e === g ? this.element.removeAttribute(this.name) : this.element.setAttribute(this.name, e ?? "");
  }
}, we = class extends T {
  constructor() {
    super(...arguments), this.type = 3;
  }
  j(e) {
    this.element[this.name] = e === g ? void 0 : e;
  }
}, ke = class extends T {
  constructor() {
    super(...arguments), this.type = 4;
  }
  j(e) {
    this.element.toggleAttribute(this.name, !!e && e !== g);
  }
}, Se = class extends T {
  constructor(e, t, i, o, n) {
    super(e, t, i, o, n), this.type = 5;
  }
  _$AI(e, t = this) {
    if ((e = N(this, e, t, 0) ?? g) === P) return;
    let i = this._$AH, o = e === g && i !== g || e.capture !== i.capture || e.once !== i.once || e.passive !== i.passive, n = e !== g && (i === g || o);
    o && this.element.removeEventListener(this.name, this, i), n && this.element.addEventListener(this.name, this, e), this._$AH = e;
  }
  handleEvent(e) {
    typeof this._$AH == "function" ? this._$AH.call(this.options?.host ?? this.element, e) : this._$AH.handleEvent(e);
  }
}, Ae = class {
  constructor(e, t, i) {
    this.element = e, this.type = 6, this._$AN = void 0, this._$AM = t, this.options = i;
  }
  get _$AU() {
    return this._$AM._$AU;
  }
  _$AI(e) {
    N(this, e);
  }
};
var li = xe.litHtmlPolyfillSupport;
li?.(V, K), (xe.litHtmlVersions ??= []).push("3.3.3");
var ht = (r, e, t) => {
  let i = t?.renderBefore ?? e, o = i._$litPart$;
  if (o === void 0) {
    let n = t?.renderBefore ?? null;
    i._$litPart$ = o = new K(e.insertBefore(G(), n), n, void 0, t ?? {});
  }
  return o._$AI(r), o;
};

// node_modules/lit-element/lit-element.js
var Ce = globalThis, E = class extends A {
  constructor() {
    super(...arguments), this.renderOptions = { host: this }, this._$Do = void 0;
  }
  createRenderRoot() {
    let e = super.createRenderRoot();
    return this.renderOptions.renderBefore ??= e.firstChild, e;
  }
  update(e) {
    let t = this.render();
    this.hasUpdated || (this.renderOptions.isConnected = this.isConnected), super.update(e), this._$Do = ht(t, this.renderRoot, this.renderOptions);
  }
  connectedCallback() {
    super.connectedCallback(), this._$Do?.setConnected(!0);
  }
  disconnectedCallback() {
    super.disconnectedCallback(), this._$Do?.setConnected(!1);
  }
  render() {
    return P;
  }
};
E._$litElement$ = !0, E.finalized = !0, Ce.litElementHydrateSupport?.({ LitElement: E });
var di = Ce.litElementPolyfillSupport;
di?.({ LitElement: E });
(Ce.litElementVersions ??= []).push("4.2.2");

// frontend/locales/en.json
var ne = {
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
  suggestions: "Suggestions",
  show_dismissed: "Show dismissed",
  no_suggestions: "No suggestions right now.",
  accept_suggestion: "Accept",
  suggestion_staged: "Already staged",
  dismiss_suggestion: "Dismiss",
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
  stage_rename: "Keep rename in this session",
  yes: "Yes",
  no: "No",
  "kind.room": "Room",
  "kind.zone": "Zone",
  "kind.sensor": "Sensor",
  "kind.actuator": "Light",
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
  "staging_error.range_bounds": "Allowed: {min}\u2013{max}.",
  loading: "Loading\u2026",
  "reaction_descriptor.routine.actuation_bundle.label": "Routine actuation bundle",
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
  "sensor_batch.kind": "Evidence kind"
};

// frontend/locales/it.json
var pt = {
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
  suggestions: "Suggerimenti",
  show_dismissed: "Mostra ignorati",
  no_suggestions: "Nessun suggerimento al momento.",
  accept_suggestion: "Accetta",
  suggestion_staged: "Gi\xE0 preparato",
  dismiss_suggestion: "Ignora",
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
  stage_rename: "Mantieni la rinomina in questa sessione",
  yes: "S\xEC",
  no: "No",
  "kind.room": "Stanza",
  "kind.zone": "Zona",
  "kind.sensor": "Sensore",
  "kind.actuator": "Luce",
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
  "staging_error.range_bounds": "Consentito: {min}\u2013{max}.",
  loading: "Caricamento\u2026",
  "reaction_descriptor.routine.actuation_bundle.label": "Gruppo di attuazioni di routine",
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
  "sensor_batch.kind": "Tipo di evidenza"
};

// frontend/src/addresses.js
var R = Object.freeze({
  overview: {},
  todo: {},
  house: { room: !0, opening: !0, zone: !0, map: !1 },
  devices: { sensor: !0, actuator: !0, fusion_rule: !0 },
  people: { person: !0, consent_authority: !1 },
  automations: { reaction: !0, proposal: !0, guard_profile: !0 },
  notifications: { recipient: !0 },
  system: { info: !1 }
}), ft = Object.freeze(Object.keys(R).filter((r) => r !== "todo"));
function re(r) {
  let e;
  try {
    e = new URL(r, "http://heima.local");
  } catch {
    return { section: "overview" };
  }
  let t = e.pathname.split("/").filter(Boolean);
  if (t[0] !== "heima" || t.length > 4 || !Object.hasOwn(R, t[1])) return { section: "overview" };
  let i = t[1];
  if (t.length === 2) return { section: i };
  let o = t[2];
  if (!Object.hasOwn(R[i], o)) return { section: "overview" };
  if (t.length === 3) return { section: i, type: o };
  if (!R[i][o]) return { section: "overview" };
  let n;
  try {
    n = decodeURIComponent(t[3]);
  } catch {
    return { section: "overview" };
  }
  return n ? { section: i, type: o, id: n } : { section: "overview" };
}
function mt(r, e, t) {
  return Object.hasOwn(R, r) ? e === void 0 ? `/heima/${r}` : Object.hasOwn(R[r], e) ? t === void 0 ? `/heima/${r}/${e}` : !R[r][e] || !t ? "/heima/overview" : `/heima/${r}/${e}/${encodeURIComponent(t)}` : "/heima/overview" : "/heima/overview";
}

// frontend/src/state.js
function gt(r, e) {
  return e ? r.composed_generation_id === null ? "unconfigured" : "ready" : "unreachable";
}
function vt(r, e, t, i) {
  return r === "error" ? e.includes("administrator") ? "health_error_admin" : "health_error_public" : t && i && t !== i ? "panel_outdated" : r === "degraded" && e.includes("administrator") ? "health_degraded" : null;
}
function bt(r) {
  let e = Object.entries(r?.entities || {}).find(
    ([, i]) => i.platform === "heima" && i.translation_key === "health"
  ), t = e?.[1].entity_id || e?.[0];
  return t ? r?.states?.[t]?.state : void 0;
}

// frontend/src/suggestions.js
function hi(r) {
  return r.object_kind === "room" || r.object_kind === "zone" ? "house" : r.object_kind === "person" ? "people" : "devices";
}
function yt(r, e, t = /* @__PURE__ */ new Set()) {
  let i = r.filter((s) => hi(s) === e), o = /* @__PURE__ */ new Map(), n = (s, l) => {
    o.has(s) || o.set(s, /* @__PURE__ */ new Map()), o.get(s).set(`${l.key.source}\0${l.key.source_id}`, l);
  };
  for (let s of i) {
    let l = s.key.source === "actuator_entity" && s.grouping_key ? `actuator:${s.grouping_key}` : s.key.source === "device_sibling" && s.device_id ? `device:${s.device_id}` : s.suggested_location?.room_id ? `room:${s.suggested_location.room_id}:${s.object_kind}` : s.object_kind === "room" && s.key.source === "ha_area" ? "rooms:areas" : `single:${s.key.source}:${s.key.source_id}`;
    n(l, s), e === "devices" && s.device_id && t.has(s.device_id) && n(`device:${s.device_id}`, s);
  }
  return [...o.entries()].map(([s, l]) => ({ key: s, items: [...l.values()] }));
}
function se(r, e) {
  return r.some((t) => t === e || t === "/" || e.startsWith(`${t}/`) || t.startsWith(`${e}/`));
}
function ae(r) {
  return structuredClone(r.definition);
}
function ce(r, e) {
  let t = {
    room: "room_id",
    zone: "zone_id",
    sensor: "sensor_id",
    actuator: "actuator_id",
    person: "ha_person_id"
  }, i = r.definition[t[r.object_kind]];
  return e.some((o) => o.object_kind === r.object_kind && (o.object_id === i || r.object_kind === "actuator" && o.payload?.entity_id === r.definition.entity_id || r.object_kind === "sensor" && JSON.stringify(o.payload?.binding) === JSON.stringify(r.definition.binding)));
}
function Q(r, e) {
  if (!e.has(r))
    return e.add(r), r;
  let t = 2;
  for (; e.has(`${r}_${t}`); ) t += 1;
  let i = `${r}_${t}`;
  return e.add(i), i;
}
function U(r, e, t, i = !1, o = !1, n = void 0) {
  let s = e.where?.room_id, l = e.where?.scope;
  if (i) return e;
  let a = structuredClone(e);
  if (r.object_kind === "actuator" && s) {
    let _ = r.definition.channels?.[0]?.channel_kind;
    _ && (a.actuator_id = Q(`${s}_${_}`, t));
  } else if (r.object_kind === "sensor") {
    let _ = r.template_id?.startsWith("layer2.environmental."), u = _ ? r.template_id.split(".").at(-1) : n === void 0 ? r.definition.fact_type?.split(".")[2] : n;
    if (!u) return a;
    if (s || _ && l === "casa") {
      let d = Q(s ? `${s}_${u}` : `outdoor_${u}`, t);
      a.sensor_id = d, o || (a.fact_type = _ ? `${s ? "room_signal" : "external"}.${u}.${d}` : `occupancy.evidence.${u}.${d}`), !_ && r.definition.correlation_group?.startsWith("sensor:") && (a.correlation_group = `sensor:${d}`);
    }
  }
  return a;
}
function $t(r, e, t = /* @__PURE__ */ new Set()) {
  let i = new Set(t);
  return r.map((o) => {
    let n = ae(o);
    if (n.where = structuredClone(e.where), n.hold_duration = structuredClone(e.hold_duration), n.channels = structuredClone(e.channels), n.where?.room_id !== o.definition.where?.room_id) {
      let s = n.channels?.[0]?.channel_kind || o.definition.channels?.[0]?.channel_kind;
      s && n.where?.room_id && (n.actuator_id = Q(`${n.where.room_id}_${s}`, i));
    }
    return {
      owner_layer: "layer2",
      object_kind: "actuator",
      object_id: n.actuator_id,
      operation: "add",
      expected_fingerprint: null,
      payload: n
    };
  });
}
function De(r, e = /* @__PURE__ */ new Set()) {
  let t = new Set(e);
  return r.flatMap((i) => i.rows.map((o) => {
    let n = U(
      o.suggestion,
      { ...structuredClone(o.payload), where: structuredClone(i.where) },
      t,
      !1,
      !1,
      i.kind === "evidence" ? o.kind || o.suggestion.definition.fact_type?.split(".")[2] : void 0
    );
    return {
      owner_layer: "layer2",
      object_kind: "sensor",
      object_id: n.sensor_id,
      operation: "add",
      expected_fingerprint: null,
      payload: n
    };
  }));
}

// frontend/src/forms.js
var Pe = Object.freeze({
  house: ["room", "zone"],
  devices: ["sensor", "actuator", "fusion_rule"],
  people: ["person"],
  automations: ["guard_profile", "reaction", "sensor", "fusion_rule"],
  notifications: ["recipient"]
}), wt = Object.freeze({
  room: "room_id",
  zone: "zone_id",
  sensor: "sensor_id",
  actuator: "actuator_id",
  fusion_rule: "fusion_id",
  person: "ha_person_id",
  recipient: "recipient_id"
}), pi = Object.freeze([
  "physical_evidence_admission",
  "physical_evidence_vacancy",
  "correlation_group"
]), Re = Object.freeze([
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
function Fe(r) {
  return r === "recipient" ? "layer6" : r === "reaction" || r === "guard_profile" ? "layer5" : "layer2";
}
var ze = "numeric.hysteresis_condition.v1", fi = "physical_evidence.weighted_evidence", Li = Object.freeze({ sensor: ["numeric"], fusion_rule: ["hysteresis"] });
function le(r) {
  if (r.default !== null && r.default !== void 0) {
    let e = structuredClone(r.default);
    if (r.widget === "list" && r.length !== null && r.length !== void 0) {
      for (; e.length < r.length; ) e.push(J(r.item_fields || []));
      e.length = r.length;
    }
    return e;
  }
  if (r.widget === "object") return Object.fromEntries((r.item_fields || []).filter((e) => e.field_path).map((e) => [e.field_path.slice(1), le(e)]));
  if (r.widget === "list") {
    let e = Array.isArray(r.default) ? structuredClone(r.default) : [];
    if (r.length !== null && r.length !== void 0) {
      for (; e.length < r.length; ) e.push(J(r.item_fields || []));
      e.length = r.length;
    }
    return e;
  }
  return r.widget === "map" ? {} : r.widget === "text" ? r.required_decision ? "" : null : r.default ?? null;
}
function X(r) {
  return Object.fromEntries(r.fields.map((e) => [e.field_path.slice(1), le(e)]));
}
function J(r) {
  let e = r.find((t) => t.field_path === "");
  return e ? le(e) : Object.fromEntries(r.map((t) => [t.field_path.slice(1), le(t)]));
}
function Ie(r, e) {
  return (r.variants || []).find((t) => Object.keys(t.match || {}).length ? Object.entries(t.match).every(([i, o]) => (i.startsWith("/") ? i.slice(1).split("/").reduce((s, l) => s?.[l.replaceAll("~1", "/").replaceAll("~0", "~")], e) : e?.[i]) === o) : t.variant === "null" ? e === null : e == null ? !1 : t.widget === "object" || t.widget === "duration" ? typeof e == "object" && !Array.isArray(e) : t.widget === "list" ? Array.isArray(e) : t.widget === "text" ? typeof e == "string" : t.widget === "number" ? typeof e == "number" : t.widget === "boolean" ? typeof e == "boolean" : !1) || null;
}
function $(r) {
  return Array.isArray(r) ? `[${r.map($).join(",")}]` : r !== null && typeof r == "object" ? `{${Object.keys(r).sort().map((e) => `${JSON.stringify(e)}:${$(r[e])}`).join(",")}}` : JSON.stringify(r);
}
function kt(r, e, t = {}, i = []) {
  let o = /* @__PURE__ */ new Set();
  if (r.reference === "state_producer")
    for (let u of i.filter((d) => ["remove", "replace"].includes(d.operation) && ["sensor", "fusion_rule"].includes(d.object_kind))) {
      let p = (t[u.object_kind] || []).find((f) => f.object_id === u.object_id)?.definition;
      if (!p) continue;
      let h = u.object_kind === "sensor" ? p.fact_type : p.produces;
      o.add($(r.choice_values ? { fact_type: h, where: p.where } : h));
    }
  let n = (r.choices || []).map((u, d) => ({
    choice: u,
    fields: r.choice_values?.[d]
  })).filter(({ choice: u, fields: d }) => !o.has(
    $(r.choice_values ? { fact_type: d?.["/fact_type"], where: d?.["/where"] } : u)
  )), s = n.map((u) => u.choice), l = n.map((u) => u.fields), a = (u, d = null) => {
    s.includes(u) || (s.push(u), r.choice_values && l.push(d));
  };
  if (r.reference === "state_producer")
    for (let u of i.filter((d) => ["add", "replace"].includes(d.operation) && ["sensor", "fusion_rule"].includes(d.object_kind))) {
      let d = u.payload || {};
      if (r.requirement && !mi(u.object_kind, d, r.requirement)) continue;
      let p = u.object_kind === "sensor" ? d.fact_type : d.produces;
      if (p) {
        if (!r.choice_values) a(p);
        else if (d.where) {
          let h = { fact_type: p, where: d.where, previous_cycle: !1 };
          a($(h), {
            "/fact_type": p,
            "/where": d.where,
            "/previous_cycle": !1
          });
        }
      }
    }
  else if (r.reference)
    for (let u of i.filter((d) => d.operation === "add" && d.object_kind === r.reference))
      a(u.object_id);
  let _ = r.choice_values ? e == null ? "" : $(e) : e;
  return _ != null && _ !== "" && a(_, r.choice_values ? {
    "/fact_type": e.fact_type,
    "/where": e.where,
    "/previous_cycle": e.previous_cycle
  } : null), { choices: s, values: r.choice_values ? l : null, selected: _ ?? "" };
}
function Z(r, e = {}, t = []) {
  let i = new Map((e[r] || []).map((o) => [
    o.object_id,
    { id: o.object_id, definition: o.definition }
  ]));
  for (let o of t.filter((n) => n.object_kind === r))
    o.operation === "remove" ? i.delete(o.object_id) : (o.operation === "add" || o.operation === "replace") && i.set(o.object_id, { id: o.object_id, definition: o.payload });
  return [...i.values()];
}
function St(r, e = {}, t = []) {
  return r?.scope === "room" ? [r.room_id] : r?.scope === "zone" ? Z("zone", e, t).find((i) => i.id === r.zone_id)?.definition?.room_ids || [] : r?.scope === "casa" ? Z("room", e, t).map((i) => i.id) : [];
}
function At(r, e, t, i = {}, o = []) {
  let n = t?.member_channel_pairs?.[r.action_intent] || [], s = new Set(St(e, i, o)), l = Z("actuator", i, o).flatMap((a) => {
    if (a.definition?.where?.scope !== "room" || e?.scope !== "casa" && !s.has(a.definition.where.room_id)) return [];
    let _ = a.definition.channels || [];
    return _.filter((u) => n.some((d) => d.channel_kind === u.channel_kind && d.actuation_adapter_id === u.actuation_adapter_id)).map((u) => ({
      actuator_id: a.id,
      controlled_channel: u.controlled_channel,
      label: `${a.definition.display_name || a.id}${_.length > 1 ? ` \xB7 ${u.controlled_channel}` : ""}`
    }));
  });
  return r.actuator_id && !l.some((a) => a.actuator_id === r.actuator_id && a.controlled_channel === r.controlled_channel) && l.push({
    actuator_id: r.actuator_id,
    controlled_channel: r.controlled_channel,
    label: `${r.actuator_id} \xB7 ${r.controlled_channel}`
  }), l;
}
function Oe(r, e, t, i, o, n = {}, s = []) {
  let l = t?.member_channel_pairs?.[r.action_intent] || [], a = new Set(l.map((d) => d.actuation_adapter_id)), _ = new Set(St(e, n, s)), u = (d) => d?.startsWith("layer2.channel.") && a.has(d.slice(15));
  return {
    suggestions: i.filter((d) => d.key?.source === "actuator_entity" && _.has(d.room_id) && u(d.template_id) && !ce(d, s)),
    templates: xt(r, t, o).filter((d) => d.question)
  };
}
function xt(r, e, t) {
  let i = new Set((e?.member_channel_pairs?.[r.action_intent] || []).map((o) => o.actuation_adapter_id));
  return (t || []).filter((o) => o.template_id?.startsWith("layer2.channel.") && i.has(o.template_id.slice(15)));
}
function jt(r, e, t, i, o) {
  return xt(r, e, t).find(({ picker: n = {} }) => (!n.domains?.length || n.domains.includes(i.split(".")[0])) && (!n.device_classes?.length || n.device_classes.includes(o)));
}
function Et(r, e) {
  let t = (r.channels || []).find((i) => e.some((o) => o.channel_kind === i.channel_kind && o.actuation_adapter_id === i.actuation_adapter_id));
  return t ? {
    actuator_id: r.actuator_id,
    controlled_channel: t.controlled_channel
  } : null;
}
function qe(r, e, t) {
  return !r || r.met ? { suggestions: [], templates: [] } : {
    suggestions: (r.suggestion_keys || []).map((i) => e.find((o) => o.key?.source === i.source && o.key?.source_id === i.source_id)).filter(Boolean),
    templates: (t || []).filter((i) => (r.template_ids || []).includes(i.template_id))
  };
}
function mi(r, e, t) {
  let i = e.where;
  if (!i || !t.location_kinds?.includes(i.scope)) return !1;
  let o = r === "sensor" ? e.fact_type : e.produces;
  if (!o || t.fact_type && o !== t.fact_type) return !1;
  if (t.fusion) {
    let n = e.strategy;
    return r === "fusion_rule" && n?.kind === "formula_strategy" && n.formula_id === t.fusion.strategy_id && Object.entries(t.fusion.parameters || {}).every(([s, l]) => $(n.configuration?.[s]) === $(l));
  }
  return $(e.value_contract) === $(t.value_contract);
}
function Ne(r, e, t, i) {
  return r?.scope === "casa" ? t("scope.casa") : r?.scope === "room" ? e("room", r.room_id) : r?.scope === "zone" ? e("zone", r.zone_id) : r?.scope === "rooms" ? new Intl.ListFormat(i).format(
    (r.room_ids || []).map((o) => e("room", o))
  ) : "";
}
function F(r, e, t, i, o, n, s) {
  if (r.reference === "state_producer") {
    if (!r.choice_values) return e;
    let a = JSON.parse(e), _ = Ne(
      a.where,
      (u, d) => gi(u, d, i, o),
      n,
      s
    );
    return [a.fact_type, _, a.previous_cycle ? n("choice.previous_cycle.true") : ""].filter(Boolean).join(" \xB7 ");
  }
  let l = [...i[r.reference] || [], ...o.filter((a) => a.operation === "add" && a.object_kind === r.reference).map((a) => ({ object_id: a.object_id, definition: a.payload }))].find((a) => a.object_id === e);
  return l ? l.definition?.display_name || e : n(`choice.${t}.${e}`);
}
function gi(r, e, t, i) {
  return F({ reference: r }, e, "", t, i, () => e, "en");
}
function vi(r) {
  return {
    capability: { capability_id: "ambient_dark", version: "1" },
    canonical_binding: { fact_type: "", where: {
      scope: "room",
      room_id: r?.room_id ?? "",
      zone_id: null,
      room_ids: null
    } }
  };
}
function Ct(r) {
  if (r.bindings.some((t) => t.capability.capability_id === "ambient_dark")) return r;
  let e = structuredClone(r);
  return e.bindings.unshift(vi(e.subject)), e;
}
function Dt(r) {
  if (r.bindings.some((t) => t.capability.capability_id === "occupancy")) return r;
  let e = structuredClone(r);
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
function de(r, e, t = null) {
  let i = { scope: "room", room_id: "", zone_id: null, room_ids: null }, o = {
    kind: "mapping_interpretation",
    mapping: { on: !0, off: !1 },
    default: { kind: "no_default" }
  };
  if (r === "sensor" && t === "numeric") {
    let n = de(r);
    return n.interpretation = { kind: "numeric_interpretation" }, n.unit = "lx", n.unit_contract = {
      source_unit: "lx",
      canonical_unit: "lx",
      source_unit_authority: "ha_state_metadata",
      conversion_ref: null
    }, n.physical_evidence_admission = null, n.physical_evidence_vacancy = null, n.recovery_observation = "none", n;
  }
  if (r === "fusion_rule" && t === "hysteresis") {
    let n = de(r);
    return n.inputs.push({ fact_type: n.produces, where: structuredClone(n.where), previous_cycle: !0 }), n.produces = "occupancy.physical", n.inputs[1].fact_type = n.produces, n.strategy = {
      kind: "formula_strategy",
      formula_id: ze,
      configuration: { source_unit: "lx", direction: "below", entry_threshold: 20, exit_threshold: 40 }
    }, n;
  }
  switch (r) {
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
        interpretation: o,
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
    case "fusion_rule":
      return {
        fusion_id: "",
        inputs: [{ fact_type: "", where: i, previous_cycle: !1 }],
        strategy: { kind: "formula_strategy", formula_id: fi, configuration: {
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
var bi = Object.freeze([
  "reaction_id",
  "guard_profile_id",
  "reaction_descriptor_id",
  "reaction_descriptor_version"
]);
function I(r, e = null, t = null) {
  if (Array.isArray(t) && !t.some((o) => r === o || r.startsWith(`${o}/`))) return !0;
  let i = r.slice(r.lastIndexOf("/") + 1);
  return r === `/${i}` && bi.includes(i) ? !0 : r === "/display_name" && e === "reaction";
}
function zt(r, e) {
  let t = e?.stability;
  if (r !== "fusion_rule" || t?.kind !== "stability") return e;
  let i = structuredClone(e);
  for (let o of ["to_true", "to_false", "unavailable_grace"])
    typeof t[o] == "number" && (i.stability[o] = { seconds: t[o] });
  return i;
}
function H(r, e, t) {
  return {
    owner_layer: Fe(r),
    object_kind: r,
    object_id: e,
    operation: "add",
    expected_fingerprint: null,
    payload: zt(r, t)
  };
}
function v(r) {
  return Array.isArray(r) ? r.map(v) : r === null || typeof r != "object" ? r : Object.hasOwn(r, "$fields") ? v(r.$fields) : Object.hasOwn(r, "$map") ? Object.fromEntries(
    r.$map.map(([e, t]) => [e, v(t)])
  ) : Object.hasOwn(r, "$set") ? r.$set.map(v) : r.$type === "PreparedPayload" ? v(r.value) : Object.fromEntries(Object.entries(r).map(([e, t]) => [e, v(t)]));
}
function Pt(r, e) {
  if (Fe(r) === "layer2" || r === "reaction" || r === "guard_profile" || r === "recipient") return v(e);
  let t = e?.$fields || e, i = v(t);
  return r === "room" || r === "person" ? i : r === "sensor" && i.sensor_input.unit_contract ? {
    sensor_id: i.sensor_input.read.sensor_id,
    entity_id: i.sensor_input.read.binding.entity_id,
    where: { scope: i.where.scope, room_id: i.where.room_id },
    fact_type: i.fact_type,
    unit: i.sensor_input.unit_contract.canonical_unit
  } : r === "fusion_rule" && i.strategy.formula_id === ze ? {
    fusion_id: i.fusion_id,
    formula_id: ze,
    input: {
      fact_type: i.inputs[0].fact_type,
      where: { scope: i.inputs[0].where.scope, room_id: i.inputs[0].where.room_id }
    },
    configuration: i.strategy.configuration,
    produces: i.produces
  } : r === "sensor" ? {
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
function O(r, e, t = null) {
  return {
    owner_layer: Fe(r.object_kind),
    object_kind: r.object_kind,
    object_id: r.object_id,
    operation: e,
    expected_fingerprint: r.fingerprint,
    payload: e === "remove" ? null : zt(r.object_kind, t)
  };
}
function _e(r, e) {
  return {
    owner_layer: "layer5",
    object_kind: "reaction",
    object_id: r.object_id,
    operation: "rename",
    expected_fingerprint: r.fingerprint,
    payload: {
      display_name: e === "" ? null : e,
      group_label: r.definition?.group_label ?? null
    }
  };
}
function q(r, e, t = "") {
  return wt[r] ? e[wt[r]] : r === "reaction" ? e.reaction_id : r === "guard_profile" ? e.guard_profile_id : t;
}
function y(r, e, t) {
  let i = structuredClone(r);
  if (e === "/hold_duration" && i.hold_duration === null)
    return i.hold_duration = t === "" ? null : { seconds: Number(t) }, i;
  if (e === "/interpretation/default") {
    let a = i.interpretation.default;
    return i.interpretation.default = t === "no_default" ? { kind: "no_default" } : t === "boolean_default" ? !1 : t === "string_default" ? "" : typeof a == "boolean" ? t === !0 || t === "true" : t, i;
  }
  if (e === "/stability/kind" && i.stability === null)
    return i.stability = t === "window" ? { kind: "window", seconds: 1 } : { kind: "stability", to_true: null, to_false: null, unavailable_grace: null }, i;
  let o = e.slice(1).split("/").map((a) => a.replaceAll("~1", "/").replaceAll("~0", "~")), n = i;
  for (let a of o.slice(0, -1)) n = n[a];
  let s = o.at(-1), l = n[s];
  if (s === "kind") {
    let a = {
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
    if (a[_]?.[t]) {
      let u = _ === "/interpretation/default" ? i.interpretation : i;
      return _ === "/interpretation/default" ? u.default = structuredClone(a[_][t]) : _ === "/stability" && i.stability === null ? i.stability = structuredClone(a[_][t]) : u[s === "kind" ? _.split("/").at(-1) : s] = structuredClone(a[_][t]), i;
    }
  }
  if (n[s] = t === "" && pi.includes(s) ? null : typeof l == "boolean" ? t === "true" : typeof l == "number" ? t === "" ? null : Number(t) : l === null ? t === "" ? null : Re.includes(s) || e.startsWith("/strategy/configuration/weights/") ? Number(t) : t : t, s === "scope" && Object.hasOwn(n, "room_id") && (t === "casa" ? n.room_id = null : t === "room" && n.room_id === null && (n.room_id = "")), o[0] === "subject" && i.canonical_descriptor_configuration?.trigger && (i.canonical_descriptor_configuration.trigger.where = structuredClone(i.subject)), e === "/canonical_descriptor_configuration/timing_path_id") {
    let a = i.canonical_descriptor_configuration;
    t ? (a.minimum_delay_seconds ??= null, a.seed_delay_seconds ??= null, a.trigger.from_value = "present", a.trigger.to_value = "absent") : (a.timing_path_id = null, delete a.minimum_delay_seconds, delete a.seed_delay_seconds, a.maximum_delay_seconds = null);
  }
  return i;
}
function w(r, e) {
  let t = (i) => [i.owner_layer, i.object_kind, i.object_id].join("\0");
  return [...r.filter((i) => t(i) !== t(e)), e].sort((i, o) => t(i) < t(o) ? -1 : t(i) > t(o) ? 1 : 0);
}
function k(r, e) {
  return { base_composed_generation_id: r, edits: e };
}
function Te(r) {
  let e = r[0]?.composed_generation_id;
  if (e === void 0 || r.some((t) => t.composed_generation_id !== e))
    throw new Error("Inconsistent object query generation");
  return e;
}
function ue(r, e) {
  return r.object_kind !== e.kind || r.object_id !== e.id;
}
function Ue(r, e, t) {
  return r.filter((i) => !ue(i, t) && i.field_path === e);
}
function Y(r, e = "", t = /* @__PURE__ */ new Set()) {
  for (let [i, o] of Object.entries(r)) {
    let n = `${e}/${i}`;
    t.add(n), !(i === "canonical_envelope" || o === null || typeof o != "object") && (Array.isArray(o) ? o.forEach((s, l) => {
      t.add(`${n}/${l}`), s !== null && typeof s == "object" && Y(s, `${n}/${l}`, t);
    }) : Y(o, n, t));
  }
  return t;
}
function he(r, e, t) {
  let i = Y(e);
  return r.filter((o) => ue(o, t) || o.field_path === null || !i.has(o.field_path));
}

// frontend/src/change-set.js
function Rt(r) {
  return r.length > 0;
}
function He(r) {
  return !!r?.impact && r.errors.length === 0;
}
function Ft(r) {
  return r.impact.entries.length ? r.impact_fingerprint : null;
}
function It(r, e = globalThis.crypto) {
  return r || (e.randomUUID ? e.randomUUID() : Array.from(e.getRandomValues(new Uint8Array(16)), (t) => t.toString(16).padStart(2, "0")).join(""));
}
function Ot(r, e) {
  let t = [];
  return { edits: r.map((o) => {
    let n = (e[o.object_kind] || []).find(
      (s) => s.object_id === o.object_id
    );
    return o.operation === "add" ? (n && t.push({ edit: o, current: n }), o) : ((!n || n.fingerprint !== o.expected_fingerprint) && t.push({ edit: o, current: n || null }), o);
  }), conflicts: t };
}
function qt(r, e) {
  return r.filter((t) => !(t.owner_layer === e.owner_layer && t.object_kind === e.object_kind && t.object_id === e.object_id));
}
function Nt(r, e) {
  let t = new Set((e || []).map((i) => i.object_id));
  return [...new Set((r || []).filter((i) => i.layer === "layer5" && i.classification === "breaking" && t.has(i.consumer_id)).map((i) => i.consumer_id))];
}

// frontend/src/governance.js
function Be(r, e, t) {
  let i = new Set(r.person_ids.filter((n) => !e.includes(n))), o = r.current_grants.filter((n) => i.has(n.granted_by_person_id));
  return o.some((n) => !t[`${n.reaction_id}\0${n.granted_by}`]) ? null : o.map((n) => ({
    reaction_id: n.reaction_id,
    granted_by: n.granted_by,
    disposition: t[`${n.reaction_id}\0${n.granted_by}`]
  }));
}
function Me(r, e, t, i, o, n) {
  let s = { operation_id: n, correlation_id: n };
  return r === "stage_authority" ? {
    type: "heima/v3/consent_authority/stage",
    ...s,
    expected_authority_generation_id: t.authority_generation_id,
    person_ids: i,
    dispositions: o
  } : {
    type: `heima/v3/reactions/${r === "grant" || r === "revoke" ? "set_consent" : r === "disable" ? "disable" : "promote"}`,
    ...s,
    reaction_id: e.reaction_id,
    expected_configuration_generation_id: e.configuration_generation_id,
    expected_authority_transition_id: e.authority_transition_id,
    ...r === "grant" || r === "revoke" ? { household_consent: r === "grant" } : {}
  };
}
function Tt(r) {
  return r.mode === "notification_only" && !!r.configuration_generation_id;
}
function Ut(r) {
  return !!r.configuration_generation_id && (r.mode === "automatic" || r.mode === "authorized_awaiting_household_consent");
}
function Ht(r) {
  return !!r.configuration_generation_id && r.authority_transition_id != null;
}
function Bt(r) {
  return {
    automatic: "on",
    notification_only: "held",
    authorized_awaiting_household_consent: "held",
    configuration_invalid: "bad"
  }[r] || "off";
}

// frontend/src/setup.js
var We = Object.freeze(["house", "devices", "people", "automations"]);
function Mt(r) {
  return (r.room || []).length ? ["sensor", "actuator", "fusion_rule"].some((e) => (r[e] || []).length) ? (r.person || []).length ? (r.reaction || []).length ? null : "automations" : "people" : "devices" : "house";
}

// frontend/src/avatar.js
var Wt = "/heima_static/avatar/";
function Gt(r) {
  return { still: `${Wt}${r.season}_${r.state}.webp`, animated: `${Wt}${r.state}.gif` };
}
function Lt(r, e) {
  return e("avatar_alt", { state: e(`avatar_state.${r.state}`), season: e(`avatar_season.${r.season}`) });
}

// frontend/src/groups.js
function Ge(r) {
  let e = [], t = /* @__PURE__ */ new Map();
  for (let i of r) {
    if (i.group_key == null) {
      e.push({ key: null, label: null, members: [i] });
      continue;
    }
    let o = t.get(i.group_key);
    o || (o = { key: i.group_key, label: i.group_label, members: [] }, t.set(i.group_key, o), e.push(o)), o.members.push(i);
  }
  return e;
}
function Kt(r, e) {
  return r.map((t) => ({
    ..._e(t, t.definition.display_name ?? ""),
    payload: { display_name: t.definition.display_name ?? null, group_label: e || null }
  }));
}
function Qt(r, e, t, i, o = []) {
  let n = new Set(t);
  return r.canonical_descriptor_configuration.bundle.map((s, l) => {
    let a = structuredClone(r);
    return a.reaction_id = Q(`${e}_${s.actuator_id}`, n), a.display_name = o[l] ?? `${r.group_label} \xB7 ${i(s.actuator_id)}`, a.canonical_descriptor_configuration.bundle = [structuredClone(s)], H("reaction", a.reaction_id, a);
  });
}
function Le(r) {
  if (!r.length) return null;
  let e = v(r[0].definition);
  if (!r.every((o) => {
    let n = v(o.definition);
    return n.reaction_descriptor_id === e.reaction_descriptor_id && n.reaction_descriptor_version === e.reaction_descriptor_version;
  })) return null;
  let t = r.find((o) => o.editable_fields == null);
  if (!t) return null;
  let i = structuredClone(v(t.definition));
  return !Array.isArray(i.canonical_descriptor_configuration?.bundle) || !i.canonical_descriptor_configuration.bundle.length ? null : (i.reaction_id = "", i.display_name = null, i.canonical_descriptor_configuration.bundle = [
    { ...structuredClone(i.canonical_descriptor_configuration.bundle[0]), actuator_id: "" }
  ], i);
}
var yi = /* @__PURE__ */ new Set([
  "/reaction_id",
  "/reaction_descriptor_id",
  "/reaction_descriptor_version",
  "/display_name",
  "/group_label"
]);
function Vt(r, e) {
  return e.slice(1).split("/").map((t) => t.replaceAll("~1", "/").replaceAll("~0", "~")).reduce((t, i) => t?.[i], r);
}
function Ve(r, e = []) {
  if (!r.length) return null;
  let t = r.map((s) => {
    let l = e.find((a) => a.object_kind === "reaction" && a.object_id === s.object_id && a.operation === "replace");
    return v(l?.payload ?? s.definition);
  }), { reaction_descriptor_id: i, reaction_descriptor_version: o } = t[0];
  return t.some((s) => s.reaction_descriptor_id !== i || s.reaction_descriptor_version !== o) ? null : [...new Set(t.flatMap((s) => [...Y(s)]))].filter((s) => !yi.has(s) && !s.startsWith("/canonical_descriptor_configuration/bundle") && t.every((l) => {
    let a = Vt(l, s);
    return a !== void 0 && (a === null || typeof a != "object");
  })).map((s) => {
    let l = r.flatMap((u, d) => I(s, "reaction", u.editable_fields) ? [] : [d]), _ = (l.length ? l : r.map((u, d) => d)).map((u) => Vt(t[u], s));
    return {
      path: s,
      value: _[0],
      different: _.some((u) => $(u) !== $(_[0])),
      editableMemberIds: l.map((u) => r[u].object_id),
      readonlyMemberIds: r.filter((u, d) => !l.includes(d)).map((u) => u.object_id)
    };
  });
}
function Jt(r, e, t, i) {
  let o = r.filter((s) => !I(t, "reaction", s.editable_fields) && !e.some((l) => l.object_kind === "reaction" && l.object_id === s.object_id && l.operation === "remove")), n = (s) => {
    let l = e.find((_) => _.object_kind === "reaction" && _.object_id === s.object_id), a = structuredClone(l?.operation === "replace" ? l.payload : v(s.definition));
    return l?.operation === "rename" && (a.display_name = l.payload.display_name, a.group_label = l.payload.group_label), a;
  };
  return o.length ? o.map((s) => O(s, "replace", y(n(s), t, i))) : [];
}

// frontend/src/panel.js
var $i = { en: ne, it: pt }, Ke = "HEIMA_BUNDLE_ID:50761497410c00c5".slice(16), Zt = {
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
}, Qe = class extends E {
  static properties = {
    hass: { attribute: !1 },
    _session: { state: !0 },
    _reachable: { state: !0 },
    _address: { state: !0 },
    _items: { state: !0 },
    _suggestions: { state: !0 },
    _showDismissed: { state: !0 },
    _suggestionSelection: { state: !0 },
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
    _infoError: { state: !0 }
  };
  constructor() {
    super(), this._session = null, this._info = null, this._infoError = !1, this._reachable = !1, this._address = re(window.location.href), this._loading = !1, this._items = {}, this._suggestions = [], this._showDismissed = !1, this._suggestionSelection = [], this._reactionItems = [], this._selected = null, this._renameName = "", this._renameGroup = "", this._groupLabels = {}, this._openGroupKey = null, this._draft = null, this._producerFlow = null, this._deviceFlow = null, this._draftNeed = null, this._needSerial = 0, this._deviceEntities = [], this._producerEntities = [], this._errors = [], this._dataError = !1, this._descriptors = [], this._formSchemas = {}, this._haPersons = [], this._haUsers = [], this._personPickerItems = () => this._haPersons.map((e) => ({ id: e.id, primary: e.name })), this._validationUnavailable = !1, this._loadingData = !1, this._edits = [], this._baseGeneration = void 0, this._loadSerial = 0, this._validateSerial = 0, this._preview = null, this._changeError = null, this._conflicts = [], this._busyChange = !1, this._operationId = null, this._overview = null, this._todo = null, this._readError = !1, this._setupStep = void 0, this._setupActive = !1, this._authoritySelection = null, this._dispositionChoices = {}, this._pendingAction = null, this._actionError = null, this._busyAction = !1, this._toast = null, this._onBeforeUnload = (e) => {
      Rt(this._edits) && (e.preventDefault(), e.returnValue = "");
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
    e.has("hass") && (this.hass?.connection?.connected === !1 ? this._reachable = !1 : (!this._session || !this._reachable) && this._loadSession()), (e.has("_address") || e.has("_session")) && this._loadObjects(), (e.has("_address") || e.has("_session")) && this._loadInfo(), e.has("_session") && (this._loadPanelReads(), this._loadSetupProgress());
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
    return (($i[i] || ne)[e] || Zt[i]?.[e] || ne[e] || Zt.en[e] || "").replace(/\{([a-z_]+)\}/g, (n, s) => String(t[s] ?? ""));
  }
  _showToast() {
    this._toast = this._t("toast_done"), clearTimeout(this._toastTimer), this._toastTimer = setTimeout(() => {
      this._toast = null;
    }, 2800);
  }
  _navigate(e, t, i) {
    let o = mt(e, t, i);
    window.history.pushState({}, "", o), this._address = re(o), this._selected = null, this._draft = null, this._producerFlow = null, this._deviceFlow = null, this._errors = [], (e === "overview" || e === "todo" || e === "automations") && this._loadPanelReads();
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
  async _loadSetupProgress() {
    if (!(!this.hass || !(this._session?.roles || []).includes("administrator")))
      try {
        let e = ["room", "sensor", "actuator", "fusion_rule", "person", "reaction"], t = await Promise.all(e.map((i) => this.hass.callWS({ type: "heima/v3/objects/list", object_kind: i })));
        this._setupStep = Mt(Object.fromEntries(e.map((i, o) => [i, t[o].objects]))), this._setupActive && this._setupStep && this._navigate(this._setupStep), this._setupStep || (this._setupActive = !1);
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
    let i = this._overview?.consent_authority, o = this._authoritySelection || [], n = e === "stage_authority" ? Be(i, o, this._dispositionChoices) : null;
    if (e === "stage_authority" && n === null) return;
    let s = crypto.randomUUID();
    this._pendingAction = { action: e, item: t, command: Me(
      e,
      t,
      i,
      o,
      n,
      s
    ) }, this._actionError = null;
  }
  _prepareGroupAction(e, t) {
    let i = t.filter((o) => this._canOfferAction(e, o)).map((o) => ({
      member: o,
      command: Me(e, o, null, null, null, crypto.randomUUID())
    }));
    this._pendingAction = { action: e, members: t, commands: i, results: null }, this._actionError = null;
  }
  _canOfferAction(e, t) {
    let i = this._session?.roles || [], o = i.includes("administrator");
    if (e === "promote") return o && Tt(t);
    if (e === "disable") return o && Ut(t);
    let n = i.includes("resident") && this._session?.consent_authority, s = this._overview?.consent_authority?.current_grants || [];
    return e === "revoke" && n && Ht(t) && (!o || s.some((l) => l.reaction_id === t.reaction_id));
  }
  async _confirmAction() {
    if (!(!this._pendingAction || this._pendingAction.results || this._busyAction)) {
      if (this._busyAction = !0, this._actionError = null, this._pendingAction.members) {
        let e = this._pendingAction, t = [];
        for (let { member: i, command: o } of e.commands)
          try {
            let n = await this.hass.callWS(o);
            t.push({
              reaction_id: i.reaction_id,
              outcome: n.outcome,
              code: (n.rejection_codes || []).join(", ")
            });
          } catch (n) {
            t.push({
              reaction_id: i.reaction_id,
              outcome: "rejected",
              code: n.code || "action_failed"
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
    let e = this._session?.roles || [], t = Pe[this._address.section];
    if (!this.hass || !e.includes("administrator") || !t) {
      ++this._loadSerial, this._selected = null, this._suggestions = [];
      return;
    }
    let i = ++this._loadSerial;
    this._dataError = !1, this._loadingData = !0;
    try {
      let o = [.../* @__PURE__ */ new Set([...t, "room", "zone", "opening", "sensor", "fusion_rule", "actuator"])], n = await Promise.all(o.map((p) => this.hass.callWS({ type: "heima/v3/objects/list", object_kind: p }))), s = await Promise.all(t.filter((p) => p !== "reaction").map((p) => this.hass.callWS({ type: "heima/v3/forms/schema", object_kind: p }))), l = await this.hass.callWS({
        type: "heima/v3/suggestions/list",
        show_dismissed: this._showDismissed
      }), a = this._address.section === "automations" ? (await this.hass.callWS({ type: "heima/v3/reactions/descriptors" })).descriptors : [], _ = ["people", "notifications"].includes(this._address.section) ? await this.hass.callWS({ type: "person/list" }) : null, u = this._address.section === "people" ? await this.hass.callWS({ type: "config/auth/list" }).catch(() => []) : [];
      if (i !== this._loadSerial) return;
      let d = Te(n);
      if (l.composed_generation_id !== d) throw new Error("Stale suggestion query");
      if (this._edits.length || (this._baseGeneration = d), this._items = Object.fromEntries(o.map((p, h) => [p, n[h].objects])), this._formSchemas = Object.fromEntries(s.map((p) => [p.object_kind, p])), this._suggestions = l.suggestions, this._descriptors = a, this._haPersons = _ ? [..._.storage || [], ..._.config || []] : [], this._haUsers = Array.isArray(u) ? u : u.users || [], this._selected = null, this._address.id) {
        let p = await this.hass.callWS({
          type: "heima/v3/objects/get",
          object_kind: this._address.type,
          object_id: this._address.id
        });
        if (p.composed_generation_id !== d) throw new Error("Stale object query");
        i === this._loadSerial && (this._selected = p.object, this._renameName = p.object?.definition?.display_name ?? "", this._renameGroup = p.object?.definition?.group_label ?? "");
      }
    } catch {
      i === this._loadSerial && (this._dataError = !0);
    } finally {
      i === this._loadSerial && (this._loadingData = !1);
    }
  }
  _startDraft(e, t = null, i = null) {
    this._deviceFlow = null;
    let o = this._formSchemas[e], n = o ? X(o) : de(e, t, i);
    n && (this._draft = {
      kind: e,
      id: "",
      payload: n,
      descriptor: t,
      schema: o,
      templateChoice: o?.templates?.length ? "" : null
    }, this._errors = [], this._validationUnavailable = !1, this._revealDraft(), this._loadDraftNeed());
  }
  _startGroupMember(e) {
    this._deviceFlow = null;
    let t = e.members.map((n) => (this._items.reaction || []).find((s) => s.object_id === n.reaction_id));
    if (t.some((n) => !n)) return;
    let i = Le(t);
    if (!i) return;
    let o = this._descriptors.find((n) => n.reaction_descriptor_id === i.reaction_descriptor_id && n.version === i.reaction_descriptor_version);
    this._draft = { kind: "reaction", id: "", payload: i, descriptor: o, schema: null }, this._errors = [], this._validationUnavailable = !1, this._revealDraft(), this._loadDraftNeed();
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
    this._deviceFlow = null;
    let t = ae(e), i = null;
    if (e.operation === "replace") {
      let o = e.definition.ha_person_id, n = (this._items.person || []).find((s) => s.object_id === o);
      if (!n) return;
      i = { ...n, fingerprint: e.expected_fingerprint };
    }
    this._draft = {
      kind: e.object_kind,
      id: "",
      payload: t,
      current: i,
      decisionBaseline: structuredClone(t),
      requiredDecisions: e.object_kind === "actuator" ? [.../* @__PURE__ */ new Set([...e.required_decisions || [], "/hold_duration"])] : e.required_decisions || [],
      question: e.question ? e.question : null,
      questionAnswer: e.question ? "" : null,
      suggestion: e,
      schema: this._formSchemas[e.object_kind]
    }, this._errors = [], this._validationUnavailable = !1, this._revealDraft();
  }
  _toggleSuggestion(e, t) {
    let i = `${e.key.source}\0${e.key.source_id}`, o = new Set(this._suggestionSelection);
    t ? o.add(i) : o.delete(i), this._suggestionSelection = [...o];
  }
  _isSuggestionStaged(e) {
    return ce(e, this._edits);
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
      payload: X(t.schema),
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
      payload: X(t.schema),
      suggestion: null,
      requiredDecisions: [],
      confirmedDecisions: [],
      question: null,
      questionAnswer: null
    }, this._errors = [], !e) return;
    let o = new Set(this._edits.filter((n) => n.object_kind === t.kind && n.operation === "add").map((n) => n.object_id));
    try {
      let n = await this.hass.callWS({
        type: "heima/v3/forms/template_prefill",
        template_id: i,
        entity_id: e
      });
      if (this._draft.templateChoice !== i || this._draft.templateEntityId !== e) return;
      let s = structuredClone(n.definition), l = q(t.kind, s);
      if (o.has(l) && (s = U(n, s, o)), this._producerFlow?.step === "sensor") {
        let u = this._producerFlow.consumer.payload.subject;
        this._producerFlow.requirement.location_kinds.includes(u?.scope) && (s.where = structuredClone(u), s = U(n, s, this._takenSuggestionIds("sensor")));
      }
      this._draft.deviceFlow === !0 && this._deviceFlow?.kind === "sensor" && (s.where = structuredClone(this._deviceFlow.consumer.payload.subject), s = U(n, s, this._takenSuggestionIds("sensor")));
      let a = n.required_decisions || [], _ = this._producerFlow?.step === "sensor" ? this._producerFlow.requirement.location_kinds.includes(
        this._producerFlow.consumer.payload.subject?.scope
      ) ? a.filter((u) => u !== "/where") : [.../* @__PURE__ */ new Set([...a, "/where"])] : this._draft.deviceFlow === !0 && this._deviceFlow?.kind === "sensor" ? a.filter((u) => u !== "/where") : a;
      this._draft = {
        ...this._draft,
        payload: s,
        suggestion: n,
        decisionBaseline: structuredClone(s),
        requiredDecisions: t.kind === "actuator" ? [.../* @__PURE__ */ new Set([...a, "/hold_duration"])] : _,
        question: n.question || null,
        questionAnswer: n.question ? "" : null,
        templateLoading: !1
      }, this._validateDraft();
    } catch (n) {
      if (this._draft.templateChoice === i && this._draft.templateEntityId === e) {
        let s = [
          "template_not_applicable.entity_missing",
          "template_not_applicable.rule_mismatch"
        ].includes(n.message) ? n.message : "template_not_applicable";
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
  _suggestionEntityId(e) {
    return e.object_kind === "sensor" ? e.definition.binding?.entity_id : e.definition.entity_id;
  }
  _suggestionTitle(e) {
    let t = e.definition.display_name || (e.key.source === "floor" ? this._t("suggestion.floor_zone", { level: e.key.source_id }) : this._suggestionEntityId(e) || e.key.source_id);
    return `${this._t(`kind.${e.object_kind}`)} \xB7 ${t}`;
  }
  _suggestionSummary(e) {
    let { source: t } = e.key, i = e.definition, o = this.hass?.locale?.language || "en", n = (s, l) => F(
      { reference: s },
      l,
      "",
      this._items,
      this._edits,
      (a) => this._t(a),
      o
    );
    if (t === "ha_area") return [
      i.display_name || e.key.source_id,
      i.floor == null ? this._t("suggestion.floor_undecided") : `${this._t("field.floor")} ${i.floor}`
    ].join(" \xB7 ");
    if (t === "ha_label" || t === "floor") return new Intl.ListFormat(o).format(
      (i.room_ids || []).map((s) => n("room", s))
    );
    if (["discovery_entity", "device_sibling", "actuator_entity"].includes(t)) {
      let s = this._suggestionEntityId(e);
      return [
        this.hass?.states?.[s]?.attributes?.friendly_name || s,
        e.template_id ? this._t(`template.${e.template_id}`) : "",
        e.suggested_location ? Ne(
          e.suggested_location,
          n,
          (l) => this._t(l),
          o
        ) : ""
      ].filter(Boolean).join(" \xB7 ");
    }
    return t === "person_user" ? [
      this._haPersons.find((s) => s.id === i.ha_person_id)?.name || i.display_name || e.key.source_id,
      this._haUsers.find((s) => s.id === i.ha_user_id)?.name || i.ha_user_id
    ].filter(Boolean).join(" \xB7 ") : "";
  }
  _renderSuggestions(e) {
    let t = new Set(["sensor", "actuator"].flatMap((o) => (this._items[o] || []).map((n) => n.definition?.device_id).filter(Boolean))), i = yt(this._suggestions, e, t);
    return ["house", "devices", "people"].includes(e) ? c`<section class="suggestions"><h3>${this._t("suggestions")}</h3>
      <label class="suggestion-toggle"><input type="checkbox" .checked=${this._showDismissed}
        @change=${(o) => {
      this._showDismissed = o.target.checked, this._loadObjects();
    }}>
        ${this._t("show_dismissed")}</label>
      ${i.length ? i.map((o) => c`<article class="suggestion-group">
        ${o.key.startsWith("room:") ? c`<h4>${this._t(
      "suggested_room",
      { id: o.key.split(":")[1] }
    )}</h4>` : o.key.startsWith("device:") ? c`<h4>${this._t("suggested_device", { id: o.key.slice(7) })}</h4>` : o.key.startsWith("actuator:") ? c`<h4>${this._t("suggested_actuator_group", {
      room: o.items[0].suggested_location?.room_id || ""
    })}</h4>` : ""}
        ${o.items.map((n) => c`<div class="suggestion">
          ${o.key === "rooms:areas" || o.key.startsWith("actuator:") || o.key.startsWith("room:") && o.key.endsWith(":sensor") && n.key.source === "discovery_entity" && (n.template_id === "layer2.occupancy_evidence" || n.template_id?.startsWith("layer2.environmental.")) ? c`<input type="checkbox" ?disabled=${this._isSuggestionStaged(n)}
              .checked=${this._suggestionSelection.includes(
      `${n.key.source}\0${n.key.source_id}`
    )}
              aria-label=${this._t("select_suggestion")}
              @change=${(s) => this._toggleSuggestion(n, s.target.checked)}>` : ""}
          <strong>${this._suggestionTitle(n)}</strong>
          <p>${this._suggestionSummary(n)}</p>
          ${(n.required_decisions || []).map((s) => c`<p>
            ${this._t("confirm_decision", { field: this._t(`field.${s.split("/").filter(Boolean).at(-1)}`) })}
          </p>`)}
          ${n.question ? c`<p>${this._t(n.question)}</p>` : ""}
          ${n.dismissed ? c`<button @click=${() => this._dismissSuggestion(n, !0)}>
            ${this._t("restore_suggestion")}</button>` : c`<button
            ?disabled=${this._isSuggestionStaged(n)}
            @click=${() => this._startSuggestion(n)}>${this._t(this._isSuggestionStaged(n) ? "suggestion_staged" : "accept_suggestion")}</button><button @click=${() => this._dismissSuggestion(n)}>
            ${this._t("dismiss_suggestion")}</button>`}
        </div>`)}
        ${o.items.length > 1 && (o.key.startsWith("actuator:") || o.key === "rooms:areas" || o.key.startsWith("room:") && o.key.endsWith(":sensor")) ? (() => {
      let n = o.items.filter((s) => !this._isSuggestionStaged(s) && (o.key.endsWith(":sensor") ? s.key.source === "discovery_entity" && (s.template_id === "layer2.occupancy_evidence" || s.template_id?.startsWith("layer2.environmental.")) : !0) && this._suggestionSelection.includes(`${s.key.source}\0${s.key.source_id}`));
      return c`<button ?disabled=${n.length < 2}
            @click=${() => o.key.startsWith("actuator:") ? this._startSuggestionBatch(n) : o.key.endsWith(":sensor") ? this._startSensorBatch(n) : this._startSuggestionQueue(n)}>
            ${this._t("accept_group", { count: n.length })}</button>`;
    })() : ""}
      </article>`) : c`<p class="hint">${this._t("no_suggestions")}</p>`}</section>` : "";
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
    return t.slice(1).split("/").reduce((i, o) => i?.[o.replaceAll("~1", "/").replaceAll("~0", "~")], e);
  }
  _decisionChanged(e) {
    return JSON.stringify(this._decisionValue(this._draft.decisionBaseline, e)) !== JSON.stringify(this._decisionValue(this._draft.payload, e));
  }
  _decisionNeedsConfirmation(e) {
    if (this._decisionChanged(e)) return !1;
    let t = this._decisionValue(this._draft.payload, e);
    if (t != null && t !== "" && (!Array.isArray(t) || t.length)) return !0;
    let i = this._draft.schema?.fields.find((o) => o.field_path === e);
    return i?.widget === "variant" && Ie(i, t)?.variant === "null";
  }
  _startSuggestionBatch(e) {
    let t = e[0];
    this._startSuggestion(t), this._draft && (this._draft = { ...this._draft, suggestionBatch: e });
  }
  _startSensorBatch(e) {
    let t = ["environmental", "evidence"].map((i) => {
      let o = e.filter((n) => i === "environmental" ? n.template_id?.startsWith("layer2.environmental.") : n.template_id === "layer2.occupancy_evidence");
      return o.length ? {
        kind: i,
        where: structuredClone(o[0].suggested_location),
        confirmed: !1,
        rows: o.map((n) => {
          let s = ae(n);
          return i === "evidence" && (s.physical_evidence_admission = null, s.physical_evidence_vacancy = "required"), { suggestion: n, payload: s, kind: i === "evidence" ? n.definition.fact_type?.split(".")[2] || "" : null, confirmed: [] };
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
    let o = structuredClone(this._draft.sensorBatch);
    o[e].rows[t].kind = i, this._draft = { ...this._draft, sensorBatch: o }, this._errors = [];
  }
  _setSensorBatchRow(e, t, i, o) {
    let n = structuredClone(this._draft.sensorBatch);
    n[e].rows[t].payload[i] = o, this._draft = { ...this._draft, sensorBatch: n }, this._errors = [];
  }
  async _stageSensorBatch() {
    ++this._validateSerial;
    let e = this._draft.sensorBatch, t = De(e, this._takenSuggestionIds("sensor")), i = [], o = 0, n = (s, l) => i.push({
      object_kind: "sensor",
      object_id: s,
      field_path: l,
      code: "required",
      params: {}
    });
    for (let s of e) {
      let l = t.slice(o, o + s.rows.length);
      o += s.rows.length, (!(s.where?.scope === "room" ? !!s.where.room_id : s.kind === "environmental" && s.where?.scope === "casa") || !s.confirmed && JSON.stringify(s.where) === JSON.stringify(s.rows[0].suggestion.suggested_location)) && n(l[0].object_id, "/where"), s.rows.forEach((_, u) => {
        if (s.kind !== "evidence") return;
        let d = l[u].object_id;
        _.kind.trim() || n(d, "/fact_type"), _.payload.physical_evidence_admission || n(
          d,
          "/physical_evidence_admission"
        );
        for (let p of _.suggestion.required_decisions || []) {
          if (p === "/where" || p === "/physical_evidence_admission" || p === "/fact_type" && !_.kind.trim()) continue;
          !(p === "/fact_type" ? _.kind !== _.suggestion.definition.fact_type?.split(".")[2] : JSON.stringify(this._decisionValue(_.payload, p)) !== JSON.stringify(this._decisionValue(_.suggestion.definition, p))) && !_.confirmed.includes(p) && n(d, p);
        }
      });
    }
    if (i.length) {
      this._errors = i;
      return;
    }
    try {
      let s = this._edits;
      for (let l of t) {
        s = w(s, l);
        let a = await this.hass.callWS({
          type: "heima/v3/change_set/validate_edit",
          edit: l,
          change_set: k(this._baseGeneration, s)
        });
        if (a.errors.length) {
          this._errors = a.errors;
          return;
        }
      }
      this._edits = s, this._preview = null, this._operationId = null, this._changeError = null, this._draft = null, this._errors = [], this._validationUnavailable = !1;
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
        let o = $t(e, t, this._takenSuggestionIds("actuator")), n = this._edits;
        for (let s of o) {
          n = w(n, s);
          let l = await this.hass.callWS({
            type: "heima/v3/change_set/validate_edit",
            edit: s,
            change_set: k(this._baseGeneration, n)
          });
          if (l.errors.length) {
            this._errors = l.errors;
            return;
          }
        }
        this._edits = n, this._preview = null, this._operationId = null, this._changeError = null, this._draft = null, this._errors = [], this._validationUnavailable = !1;
      } catch {
        this._validationUnavailable = !0;
      }
  }
  _editSelected() {
    this._deviceFlow = null;
    let e = this._selected;
    if (!e) return;
    let t = e.object_kind === "reaction" ? this._descriptors.find((o) => o.reaction_descriptor_id === e.definition.reaction_descriptor_id) : null, i = Pt(e.object_kind, e.definition);
    i && (this._draft = {
      kind: e.object_kind,
      id: e.object_id,
      payload: i,
      descriptor: t,
      current: e,
      schema: this._formSchemas[e.object_kind]
    }, this._errors = [], this._validationUnavailable = !1, this._revealDraft());
  }
  _setId(e) {
    if (this._draft.groupCreate) {
      this._draft = { ...this._draft, groupBaseId: e.target.value };
      return;
    }
    let t = structuredClone(this._draft.payload);
    t[this._draft.kind === "reaction" ? "reaction_id" : "guard_profile_id"] = e.target.value, this._draft = { ...this._draft, id: e.target.value, payload: t }, this._validateDraft();
  }
  _setField(e, t) {
    if (!this._draft && this._openGroupKey !== null) {
      let i = Ge(this._overview?.automations || []).find((o) => o.key === this._openGroupKey);
      i && this._stageGroupField(i, e, t);
      return;
    }
    this._setDraftPayload(e, y(this._draft.payload, e, t));
  }
  _setDraftPayload(e, t) {
    let i = this._draft, o = i.idEdited || e === `/${i.kind}_id`, n = i.factTypeEdited || e === "/fact_type";
    i.suggestion && !i.suggestionBatch && (e === "/where" || e.startsWith("/where/")) && JSON.stringify(t.where) !== JSON.stringify(i.payload.where) && (t = U(
      i.suggestion,
      t,
      this._takenSuggestionIds(i.kind),
      o,
      n
    )), this._draft = { ...i, payload: t, idEdited: o, factTypeEdited: n }, this._validateDraft();
  }
  _unionKinds(e) {
    return e === "/interpretation" ? ["mapping_interpretation", "numeric_interpretation", "bucket_interpretation"] : e === "/strategy" ? ["formula_strategy"] : e === "/binding" ? ["state_read_binding", "attribute_read_binding"] : e === "/interpretation/default" ? ["no_default"] : e === "/stability" ? ["window", "stability"] : [];
  }
  _changeArray(e, t) {
    let i = structuredClone(this._draft), o = e.slice(1).split("/"), n = i.payload;
    for (let s of o) n = n[s];
    t === null ? n.push(structuredClone(n[0])) : (n.splice(t, 1), i.groupCreate && e === "/canonical_descriptor_configuration/bundle" && i.memberNames.splice(t, 1)), this._draft = i, this._validateDraft();
  }
  async _validateDraft() {
    let e = this._draft;
    if (this._loadDraftNeed(), e?.groupCreate) {
      this._errors = [];
      return;
    }
    let t = e && q(e.kind, e.payload, e.id);
    if (!t) {
      this._errors = [];
      return;
    }
    let i = e.current ? O(e.current, "replace", e.payload) : H(e.kind, t, e.payload), o = w(this._edits, i), n = ++this._validateSerial;
    this._validationUnavailable = !1;
    try {
      let s = await this.hass.callWS({
        type: "heima/v3/change_set/validate_edit",
        edit: i,
        change_set: k(this._baseGeneration, o)
      });
      n === this._validateSerial && (this._errors = s.errors);
    } catch {
      n === this._validateSerial && (this._validationUnavailable = !0);
    }
  }
  async _loadDraftNeed() {
    let e = this._draft, t = ++this._needSerial;
    if (e?.kind !== "reaction" || e.current || e.payload.subject?.scope !== "room") {
      this._draftNeed = null, this._draftNeedBinding = null;
      return;
    }
    let i = e.payload, o = { reaction_id: i.reaction_id, room_id: i.subject.room_id };
    this._needMatchesDraft(this._draftNeedBinding) || (this._draftNeed = null), this._draftNeedBinding = o;
    let n = H("reaction", i.reaction_id, i);
    try {
      let s = await this.hass.callWS({
        type: "heima/v3/goals/list",
        room_id: i.subject.room_id,
        change_set: k(this._baseGeneration, w(this._edits, n))
      });
      if (t !== this._needSerial || !this._needMatchesDraft(o)) return;
      if (s.errors?.length || s.goals == null) {
        this._draftNeed = null;
        return;
      }
      this._draftNeed = s.staged_reactions?.find((l) => l.reaction_id === i.reaction_id)?.needs?.find((l) => l.kind === "generated_producer") || null;
    } catch {
      t === this._needSerial && this._needMatchesDraft(o) && (this._draftNeed = null);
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
    if (this._deviceFlow.kind === "sensor") return qe(
      this._needMatchesDraft(this._draftNeedBinding) ? this._draftNeed : null,
      this._suggestions,
      this._formSchemas.sensor?.templates
    ).templates;
    let { path: e } = this._deviceFlow, t = e.slice(1).split("/").reduce((i, o) => i?.[o], this._draft.payload);
    return Oe(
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
    let t = this.hass?.states?.[e.entity_id], i = e.device_class || t?.attributes?.device_class, o = this._deviceFlow;
    if (o.kind === "actuator") {
      let n = o.path.slice(1).split("/").reduce(
        (s, l) => s?.[l],
        this._draft.payload
      );
      return jt(
        n,
        this._draft.descriptor,
        this._formSchemas.actuator?.templates,
        e.entity_id,
        i
      );
    }
    return this._deviceTemplates().find(({ picker: n = {} }) => (!n.domains?.length || n.domains.includes(e.entity_id.split(".")[0])) && (!n.device_classes?.length || n.device_classes.includes(i)));
  }
  _chooseDeviceSuggestion(e) {
    let t = { ...this._deviceFlow, consumer: this._draft };
    this._startSuggestion(e), this._draft && this._draft !== t.consumer && (this._deviceFlow = t, this._draft = { ...this._draft, deviceFlow: !0 });
  }
  _chooseDeviceTemplate(e, t = null) {
    let i = { ...this._deviceFlow, consumer: this._draft };
    this._startDraft(i.kind), this._deviceFlow = i, this._draft = { ...this._draft, deviceFlow: !0 }, this._chooseTemplate(e), t && this._prefillTemplateEntity(t);
  }
  _finishDeviceFlow(e) {
    let t = this._deviceFlow, i = t.consumer.payload;
    if (t.kind === "actuator") {
      let o = Et(e, t.pairs);
      o && (i = y(i, `${t.path}/actuator_id`, o.actuator_id), i = y(
        i,
        `${t.path}/controlled_channel`,
        o.controlled_channel
      ));
    }
    this._deviceFlow = null, this._draft = { ...t.consumer, payload: i }, this._errors = [], this._validateDraft();
  }
  _cancelDeviceFlow() {
    this._draft = this._deviceFlow.consumer, this._deviceFlow = null, this._errors = [], this._validateDraft();
  }
  _cancelDraft() {
    if (this._validateSerial += 1, this._draftNeed = null, this._draftNeedBinding = null, ++this._needSerial, this._producerFlow) {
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
    if (++this._validateSerial, this._draft.sensorBatch) return this._stageSensorBatch();
    if (this._draft.suggestionBatch) return this._stageSuggestionBatch();
    if (this._draft.groupCreate) return this._stageGroupCreate();
    let e = this._missingSuggestionDecision();
    if (e) {
      this._errors = [{
        object_kind: this._draft.kind,
        object_id: q(this._draft.kind, this._draft.payload),
        field_path: e,
        code: "required",
        params: {}
      }];
      return;
    }
    if (this._draft.question && !this._draft.questionAnswer) {
      this._errors = [{ object_kind: this._draft.kind, object_id: q(
        this._draft.kind,
        this._draft.payload
      ), field_path: "/channels", code: "required", params: {} }];
      return;
    }
    let { kind: t, id: i, payload: o } = this._draft, n = q(t, o, i);
    if (!n) {
      this._errors = [{ object_kind: t, object_id: n, field_path: null, code: "required", params: {} }];
      return;
    }
    let s = this._draft.current ? O(this._draft.current, "replace", o) : H(t, n, o), l = w(this._edits, s);
    try {
      let a = await this.hass.callWS({
        type: "heima/v3/change_set/validate_edit",
        edit: s,
        change_set: k(this._baseGeneration, l)
      });
      if (this._errors = a.errors, a.errors.length) return;
      if (this._edits = l, this._preview = null, this._operationId = null, this._changeError = null, this._validationUnavailable = !1, t === "reaction" && (this._deviceFlow = null), this._deviceFlow && this._draft.deviceFlow === !0) {
        this._finishDeviceFlow(o);
        return;
      }
      if (this._producerFlow?.step === "sensor") {
        this._startFusionProducer({
          fact_type: o.fact_type,
          where: o.where,
          unit: o.unit
        });
        return;
      }
      if (this._producerFlow?.step === "fusion") {
        this._finishProducerFlow(o);
        return;
      }
      let [_, ...u] = this._draft.suggestionQueue || [];
      this._draft = null, _ && (this._startSuggestion(_), this._draft = { ...this._draft, suggestionQueue: u }), this.requestUpdate();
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
    let e = this._producerTemplates().flatMap((o) => o.picker?.device_classes || []), t = (this._items.sensor || []).map((o) => ({
      id: o.object_id,
      definition: o.definition
    })), i = this._edits.filter((o) => o.operation === "add" && o.object_kind === "sensor").map((o) => ({ id: o.object_id, definition: o.payload }));
    return [...t, ...i].filter((o) => e.includes(o.definition?.expected_device_class));
  }
  _producerTemplateFor(e) {
    let t = this.hass?.states?.[e.entity_id], i = e.device_class || t?.attributes?.device_class;
    return this._producerTemplates().find(({ picker: o = {} }) => (!o.domains?.length || o.domains.includes(e.entity_id.split(".")[0])) && (!o.device_classes?.length || o.device_classes.includes(i)));
  }
  _producerEntityChoices() {
    return this._producerEntities.filter((e) => this._producerTemplateFor(e) && (this._producerFlow.showAll || !e.disabled_by && !e.hidden_by && !e.entity_category));
  }
  _groupMembers(e) {
    let t = this.hass?.states?.[e]?.attributes || {};
    for (let i of ["entity_id", "group_entities"]) {
      let o = t[i], n = o instanceof Set ? [...o] : o;
      if (Array.isArray(n) && n.length && n.every((s) => typeof s == "string" && s.includes(".")))
        return n;
    }
    return null;
  }
  _actuatorGroupOverlaps() {
    let e = this._draft?.payload?.entity_id;
    if (!e) return [];
    let t = this._groupMembers(e), i = (this._items.actuator || []).map((n) => ({
      id: n.object_id,
      definition: n.definition
    })), o = this._edits.filter((n) => n.object_kind === "actuator" && n.operation === "add").map((n) => ({ id: n.object_id, definition: n.payload }));
    return [...i, ...o].filter((n) => n.id !== this._draft.id && n.definition?.entity_id && (t?.includes(n.definition.entity_id) || this._groupMembers(n.definition.entity_id)?.includes(e))).map((n) => n.definition.display_name || n.id);
  }
  _createProducerSensor(e) {
    let t = this._producerEntities.find((o) => o.entity_id === e) || { entity_id: e }, i = this._producerTemplateFor(t);
    if (i)
      return this._producerFlow = { ...this._producerFlow, step: "sensor" }, this._startDraft("sensor"), this._chooseTemplate(i.template_id), this._prefillTemplateEntity(e);
  }
  _startFusionProducer(e) {
    this._deviceFlow = null;
    let t = this._producerFlow, i = t.requirement, o = this._formSchemas.fusion_rule, n = X(o), s = t.consumer.payload.subject;
    n.strategy = {
      kind: "formula_strategy",
      formula_id: i.fusion.strategy_id,
      configuration: {
        ...i.fusion.parameters,
        source_unit: e.unit,
        entry_threshold: null,
        exit_threshold: null
      }
    }, n.inputs = [{
      fact_type: e.fact_type,
      where: structuredClone(e.where),
      previous_cycle: !1
    }], n.where = i.location_kinds.includes(s?.scope) ? structuredClone(s) : n.where, n.produces = i.fact_type || "", n.fusion_id = "", this._producerFlow = { ...t, step: "fusion", input: e }, this._draft = {
      kind: "fusion_rule",
      id: "",
      payload: n,
      schema: o,
      requiredDecisions: [
        "/fusion_id",
        ...i.fact_type ? [] : ["/produces"],
        "/strategy/configuration/entry_threshold",
        "/strategy/configuration/exit_threshold",
        ...i.location_kinds.includes(s?.scope) ? [] : ["/where"]
      ],
      decisionBaseline: structuredClone(n)
    }, this._errors = [], this._revealDraft();
  }
  _finishProducerFlow(e) {
    let { consumer: t, path: i } = this._producerFlow, o = y(t.payload, i, e.produces);
    o = y(o, i.replace(/\/fact_type$/, "/where"), e.where), this._producerFlow = null, this._draft = { ...t, payload: o }, this._errors = [], this._validateDraft();
  }
  _cancelProducerFlow() {
    this._producerFlow && (this._draft = this._producerFlow.consumer, this._producerFlow = null, this._errors = [], this._validateDraft());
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
    let o = (l) => F(
      { reference: "actuator" },
      l,
      "",
      this._items,
      this._edits,
      () => l,
      this.hass?.locale?.language || "en"
    ), n = Qt(
      e,
      t,
      this._takenSuggestionIds("reaction"),
      o,
      i
    ), s = this._edits;
    this._validationUnavailable = !1;
    try {
      for (let l of n) {
        s = w(s, l);
        let a = await this.hass.callWS({
          type: "heima/v3/change_set/validate_edit",
          edit: l,
          change_set: k(this._baseGeneration, s)
        });
        if (a.errors.length) {
          this._errors = a.errors;
          return;
        }
      }
      this._edits = s, this._preview = null, this._operationId = null, this._changeError = null, this._draft = null, this._errors = [], this.requestUpdate();
    } catch {
      this._validationUnavailable = !0;
    }
  }
  async _stageReactionRename() {
    if (this._address.type !== "reaction" || !this._selected) return;
    let e = _e(this._selected, this._renameName);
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
    let t = e.members.map((n) => (this._items.reaction || []).find((s) => s.object_id === n.reaction_id));
    if (t.some((n) => !n)) return;
    let i = Kt(t, this._groupLabels[e.key] ?? e.label), o = this._edits;
    try {
      for (let n of i) {
        o = w(o, n);
        let s = await this.hass.callWS({
          type: "heima/v3/change_set/validate_edit",
          edit: n,
          change_set: k(this._baseGeneration, o)
        });
        if (s.errors.length) {
          this._errors = s.errors;
          return;
        }
      }
      this._edits = o, this._preview = null, this._operationId = null, this._changeError = null, this._errors = [], this.requestUpdate();
    } catch {
      this._validationUnavailable = !0;
    }
  }
  async _stageGroupField(e, t, i) {
    let o = e.members.map((l) => (this._items.reaction || []).find((a) => a.object_id === l.reaction_id));
    if (o.some((l) => !l) || !Ve(o, this._edits)?.some((l) => l.path === t && l.editableMemberIds.length)) return;
    let n = Jt(o, this._edits, t, i), s = this._edits;
    this._validationUnavailable = !1;
    try {
      for (let l of n) {
        s = w(s, l);
        let a = await this.hass.callWS({
          type: "heima/v3/change_set/validate_edit",
          edit: l,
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
  async _stageRemove(e = this._selected) {
    if (!e) return;
    let t = O(e, "remove"), i = w(this._edits, t);
    this._validationUnavailable = !1;
    try {
      let o = await this.hass.callWS({
        type: "heima/v3/change_set/validate_edit",
        edit: t,
        change_set: k(this._baseGeneration, i)
      });
      if (this._errors = o.errors, o.errors.length) return;
      this._edits = i, this._preview = null, this._operationId = null, this._changeError = null, this.requestUpdate();
    } catch {
      this._validationUnavailable = !0;
    }
  }
  _discardEdit(e) {
    this._edits = qt(this._edits, e), this._conflicts = this._conflicts.filter((t) => t.edit !== e), this._conflicts.length || (this._changeError = null), this._preview = null, this._operationId = null, this.requestUpdate();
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
    let i = this._descriptors.find((o) => o.reaction_descriptor_id === e.payload?.reaction_descriptor_id) || null;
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
            O(i.object, "replace", i.object.definition)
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
      let e = [...new Set(this._edits.map((l) => l.object_kind))], t = await Promise.all(e.map((l) => this.hass.callWS({ type: "heima/v3/objects/list", object_kind: l }))), i = Te(t), o = Object.fromEntries(e.map((l, a) => [l, t[a].objects])), { edits: n, conflicts: s } = Ot(this._edits, o);
      this._edits = n, this._conflicts = s, this._baseGeneration = i, this._preview = null, this._operationId = null, s.length ? this._changeError = "resolve_conflicts" : (this._changeError = null, this._busyChange = !1, await this._previewChanges()), this.requestUpdate();
    } catch {
      this._changeError = "rebase_failed";
    }
  }
  async _applyChanges() {
    if (!(!He(this._preview) || this._conflicts.length || this._busyChange)) {
      this._busyChange = !0, this._changeError = null, this._operationId = It(this._operationId);
      try {
        await this.hass.callWS({
          type: "heima/v3/change_set/apply",
          change_set: k(this._baseGeneration, this._edits),
          impact_fingerprint: Ft(this._preview),
          operation_id: this._operationId
        }), this._edits = [], this._preview = null, this._conflicts = [], this._operationId = null, this._showToast(), await this._loadSession(), await this._loadObjects(), await this._loadSetupProgress(), await this._loadPanelReads();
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
    return c`<section class="change-set" aria-label=${this._t("change_set")}>
      <strong>${this._t("staged_count", { count: this._edits.length })}</strong>
      <ul class="rows">${this._edits.map((t) => c`<li class="row">
        <span class="nm">${this._t(`operation.${t.operation}`)} ${this._t(`kind.${t.object_kind}`)}
          <code>${t.object_id}</code></span>
        ${t.operation === "add" ? c`<button @click=${() => this._editStagedAdd(t)}>
          ${this._t("edit_again")}</button>` : ""}
        <button @click=${() => this._discardEdit(t)}>${this._t("discard_edit")}</button>
      </li>`)}</ul>
      <button ?disabled=${this._busyChange || !!this._conflicts.length}
        @click=${() => this._previewChanges()}>${this._t("preview_changes")}</button>
      ${this._changeError ? c`<p role="alert">${this._t(this._changeError)}</p>` : ""}
      ${this._conflicts.map(({ edit: t, current: i }) => c`<p role="alert">
        ${this._t("edit_conflict", { kind: this._t(`kind.${t.object_kind}`), id: t.object_id })}
        ${i ? this._t("current_definition", { value: JSON.stringify(i.definition) }) : this._t("object_removed")}
        ${t.operation === "add" ? c`<button @click=${() => this._editStagedAdd(t)}>
          ${this._t("edit_again")}</button>` : ""}
        <button @click=${() => this._discardEdit(t)}>${this._t("discard_edit")}</button></p>`)}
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
      let t = Nt(e.impact.entries, this._reactionItems);
      return c`${e.impact.entries.map((i) => {
        let o = t.includes(i.consumer_id);
        return c`<p>
              ${this._t(o ? `impact.${i.classification}_reaction` : `impact.${i.classification}`, { id: i.consumer_id })}
              ${o ? c`<button ?disabled=${this._busyChange}
                @click=${() => this._adoptReactions([i.consumer_id])}>${this._t("adopt_change")}</button>` : ""}
            <button @click=${() => this._navigate(i.layer === "layer5" ? "automations" : "devices")}>
              ${this._t("open_related")}</button></p>`;
      })}${t.length > 0 ? c`<button ?disabled=${this._busyChange}
              @click=${() => this._adoptReactions(t)}>${this._t("adopt_all")}</button>` : ""}`;
    })()}` : c`<p class="hint">${this._t("no_effects")}</p>`}</section>
        <section><h3>${this._t("blocking_errors")}</h3>
          ${e.errors.length ? e.errors.map((t) => c`<p role="alert">
            ${t.params?.reference_kind === "household_consent_authority" ? c`${this._t("remove_consent_authority_first", { id: t.object_id })}
                <button @click=${() => this._navigate("people")}>${this._t("open_related")}</button>` : c`${this._errorObject(t)} ${this._errorText(t)}`}
            ${t.field_path || ""}</p>`) : c`<p class="ok-item">${this._t("no_errors")}</p>`}</section>
        <button class="primary" ?disabled=${this._busyChange || !He(e)}
          @click=${() => this._applyChanges()}>${this._t("apply_changes")}</button>
      </div>` : ""}
    </section>`;
  }
  // The object whose form shows the errors; others keep their own reference (Layer 8 §6.3).
  _errorOwner() {
    if (this._draft) {
      let { kind: e, id: t, payload: i } = this._draft;
      return { kind: e, id: q(e, i, t) };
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
    return Ue(this._errors, e, this._errorOwner()).map((t) => this._renderError(t));
  }
  _producerRequirementCard(e, t, i) {
    if (!Ue(this._errors, e, this._errorOwner()).some((_) => _.code === "unknown_reference")) return "";
    let { kind: o, id: n } = this._errorOwner(), s = F(
      { reference: o },
      n,
      "",
      this._items,
      this._edits,
      (_) => this._t(_),
      this.hass?.locale?.language || "en"
    ), l = t.fact_type || (t.slot ? `slot.${t.slot}` : i), a = { source: "producer_requirement", source_id: `${o}:${n}:${e}` };
    return c`<div class="suggestion producer-requirement" data-source=${a.source}
      data-source-id=${a.source_id}>
      <p>${l} · ${s}</p>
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
    let o = this._draft.payload, n;
    if (i.choice_values) {
      let s = i.choices.indexOf(t), l = i.choice_values[s];
      if (n = o, i.field_path === "") {
        let a = o;
        for (let _ of e.slice(1).split("/"))
          a = a?.[_.replaceAll("~1", "/").replaceAll("~0", "~")];
        a === null && (n = y(n, e, {}));
      }
      for (let [a, _] of Object.entries(l || {}))
        n = y(n, `${e}${a}`, _);
    } else i.widget === "number" ? n = y(o, e, t === "" ? null : Number(t)) : i.widget === "boolean" ? n = y(o, e, t === "" ? null : t === "true") : n = y(o, e, t);
    this._setDraftPayload(e, n);
  }
  _renderSchemaFields(e, t, i = "", o = !1, n = "", s = !1, l = "") {
    let a = (h) => !!h.advanced && !se(this._draft?.requiredDecisions || [], this._schemaPath(i, h.field_path)), u = e.filter((h) => a(h) === o).map((h) => this._renderSchemaField(
      h,
      t,
      i,
      !1,
      n,
      s,
      l
    )), d = o ? [] : e.filter(a);
    if (!d.length) return u;
    let p = d.some((h) => {
      let f = this._schemaPath(i, h.field_path);
      return this._errors.some((b) => b.field_path === f || b.field_path?.startsWith(`${f}/`));
    });
    return [...u, c`<details ?open=${p}><summary>${this._t("advanced")}</summary>
      ${d.map((h) => this._renderSchemaField(
      h,
      t,
      i,
      !0,
      n,
      s,
      l
    ))}</details>`];
  }
  _renderSchemaField(e, t, i, o = !1, n = "", s = !1, l = "") {
    let a = this._schemaPath(i, e.field_path), _ = e.field_path === "" ? n : this._schemaFieldName(e, i), u = e.required_decision || se(this._draft?.requiredDecisions || [], a), d = e.field_path === "" ? t : t?.[_], p = `${this._t(`field.${_}`)}${u ? ` \xB7 ${this._t("required_field")}` : ""}`, h = I(
      a,
      this._draft?.current?.object_kind,
      this._draft?.current?.editable_fields
    );
    if (e.widget === "object") return c`<fieldset><legend>${p}</legend>
      ${this._renderErrors(a)}${this._renderSchemaFields(
      e.item_fields || [],
      d || {},
      a,
      !1,
      _,
      !1,
      l
    )}</fieldset>`;
    if (e.widget === "list") {
      let f = Array.isArray(d) ? d : [], b = e.length !== null && e.length !== void 0;
      return c`<fieldset><legend>${p}</legend>${this._renderErrors(a)}
        ${f.map((x, m) => {
        let S = `${a}/${m}`;
        return c`<div class="array-item">${this._renderErrors(S)}
            ${this._renderSchemaFields(e.item_fields || [], x, S, !1, _, !1, l)}
            ${!h && !b ? c`<button @click=${() => this._removeSchemaItem(a, m)}>${this._t("remove_item")}</button>` : ""}
          </div>`;
      })}
        ${!h && !b ? c`<button @click=${() => this._addSchemaItem(a, e.item_fields || [])}>${this._t("add_item")}</button>` : ""}
      </fieldset>`;
    }
    if (e.widget === "map") return c`<fieldset><legend>${p}</legend>${this._renderErrors(a)}
      ${Object.entries(d || {}).map(([f, b]) => {
      let x = `${a}/${f.replaceAll("~", "~0").replaceAll("/", "~1")}`;
      return c`<div class="array-item"><input aria-label=${this._t("map_key")}
          .value=${f} ?readonly=${h} @change=${(m) => this._renameMapKey(a, f, m.target.value)}>
          ${this._renderSchemaFields(e.item_fields || [], b, x, !1, _, !0, l)}
          ${h ? "" : c`<button @click=${() => this._removeMapItem(a, f)}>${this._t("remove_item")}</button>`}</div>`;
    })}
      ${h ? "" : c`<button @click=${() => this._addMapItem(a, e.item_fields || [])}>${this._t("add_item")}</button>`}
    </fieldset>`;
    if (e.widget === "variant") {
      let f = Ie(e, d), b = a === "/where" && this._draft?.kind === "sensor" && [this._draft.suggestion?.template_id, this._draft.templateChoice].some((m) => m?.startsWith("layer2.environmental.")), x = (m) => b && m === "casa" ? "scope.casa.outdoor" : `variant.${_}.${m}`;
      return c`<fieldset>${s ? "" : c`<legend>${p}</legend>`}
        <select aria-label=${p} .value=${f?.variant || ""} ?disabled=${h}
          @change=${(m) => this._replaceSchemaValue(
        a,
        e.variants.find((S) => S.variant === m.target.value)?.default ?? null
      )}>
          <option value="">${this._t("choose_variant")}</option>${(e.variants || []).map((m) => c`
            <option value=${m.variant} ?selected=${f?.variant === m.variant}>
              ${this._t(x(m.variant)) || this._t(`variant.${m.variant}`)}</option>`)}</select>
        ${b ? c`<p class="hint">${this._t("scope.casa.outdoor.help")}</p>` : ""}
        ${f?.widget === "list" ? this._renderSchemaField({
        ...e,
        widget: "list",
        item_fields: f.item_fields,
        default: f.default
      }, t, i) : ""}
        ${f?.widget === "object" && f.item_fields ? this._renderSchemaFields(
        f.item_fields.filter((m) => !Object.keys(f.match || {}).some((S) => (S.startsWith("/") ? S.slice(1).split("/")[0].replaceAll("~1", "/").replaceAll("~0", "~") : S) === m.field_path.slice(1))),
        d,
        a,
        !1,
        _,
        !1,
        this._t(x(f.variant))
      ) : ""}
        ${f && f.variant !== "null" && !f.item_fields && f.widget !== "object" ? this._renderSchemaScalar(f, d, a, _, u, h, p, !0) : ""}
        ${this._renderErrors(a)}</fieldset>`;
    }
    return this._renderSchemaScalar(
      e,
      d,
      a,
      _,
      u,
      h,
      p,
      s,
      l
    );
  }
  _replaceSchemaValue(e, t) {
    let i = structuredClone(this._draft.payload), o = e.slice(1).split("/").map((s) => s.replaceAll("~1", "/").replaceAll("~0", "~")), n = i;
    for (let s of o.slice(0, -1)) n = n[s];
    n[o.at(-1)] = structuredClone(t), this._setDraftPayload(e, i);
  }
  _renderSchemaScalar(e, t, i, o, n, s, l = this._t(`field.${o}`), a = !1, _ = "") {
    if (this._draft?.templateChoice && (this._draft.kind === "sensor" && i === "/binding/entity_id" || this._draft.kind === "actuator" && i === "/entity_id")) return "";
    if (e.widget === "choice") {
      let u = e.reference ? kt(e, t, this._items, this._edits) : { choices: e.choices || [], values: e.choice_values, selected: t ?? "" }, d = this.hass?.locale?.language || "en";
      return c`<label>${a ? "" : l}<select aria-label=${a ? l : void 0} .value=${u.selected}
        ?required=${n} ?disabled=${s} @change=${(p) => this._setSchemaField(
        i,
        p.target.value,
        { ...e, choices: u.choices, choice_values: u.values }
      )}>
        <option value=""></option>${u.choices.map((p) => c`<option value=${p}
          ?selected=${p === u.selected}>
          ${e.reference ? F(
        e,
        p,
        o,
        this._items || {},
        this._edits || [],
        (h) => this._t(h),
        d
      ) : this._t(`choice.${o}.${p}`)}</option>`)}</select>
        ${this._renderErrors(i)}</label>${e.requirement?.fusion && !s ? c`
          <button @click=${() => this._startProducerFlow(i, e.requirement)}
            >${this._t("create_from_ha_entity")}</button>` : ""}
        ${e.requirement && !s ? this._producerRequirementCard(
        i,
        e.requirement,
        _
      ) : ""}`;
    }
    if (e.widget === "ha_picker") {
      let u = e.picker?.registry, d = e.picker || {}, p = (h) => this._setHAPickerField(
        i,
        h.detail?.value ?? h.target.value ?? null,
        u
      );
      return u === "entity" ? c`<label>${a ? "" : l}<ha-entity-picker
        aria-label=${a ? l : void 0}
        .hass=${this.hass} .value=${t ?? ""}
        .includeDomains=${d.domains?.length ? d.domains : void 0}
        .includeDeviceClasses=${d.device_classes?.length ? d.device_classes : void 0}
        ?disabled=${s}
        ?required=${n} @value-changed=${p} @change=${p}></ha-entity-picker>
        ${this._renderErrors(i)}</label>` : u === "area" ? c`<label>${a ? "" : l}<ha-area-picker
        aria-label=${a ? l : void 0} .hass=${this.hass}
        .value=${t ?? ""} ?disabled=${s} ?required=${n}
        @value-changed=${p} @change=${p}></ha-area-picker>${this._renderErrors(i)}</label>` : u === "device" ? c`<label>${a ? "" : l}<ha-device-picker
        aria-label=${a ? l : void 0} .hass=${this.hass}
        .value=${t ?? ""} ?disabled=${s} ?required=${n}
        @value-changed=${p} @change=${p}></ha-device-picker>${this._renderErrors(i)}</label>` : c`<label>${a ? "" : l}<ha-generic-picker
        aria-label=${a ? l : void 0} .value=${t ?? ""}
        .getItems=${this._personPickerItems} .valueRenderer=${(h) => this._haPersons.find((f) => f.id === h)?.name || h}
        ?disabled=${s} ?required=${n} @value-changed=${p}>
        </ha-generic-picker>${this._renderErrors(i)}</label>`;
    }
    return e.widget === "boolean" ? c`<label>${a ? "" : l}<select
      aria-label=${a ? l : void 0} .value=${t === null ? "" : String(t)}
      ?required=${n} ?disabled=${s} @change=${(u) => this._setSchemaField(i, u.target.value, e)}>
      <option value=""></option><option value="true">${this._t("yes")}</option><option value="false">${this._t("no")}</option>
      </select>${this._renderErrors(i)}</label>` : e.widget === "duration" ? c`<label>${a ? "" : l}<input type="number"
      aria-label=${a ? l : void 0}
      .value=${t?.seconds ?? ""} ?readonly=${s} @input=${(u) => this._setField(
      `${i}/seconds`,
      u.target.value === "" ? null : Number(u.target.value)
    )}>${this._renderErrors(i)}</label>` : c`<label>${a ? "" : l}<input type=${e.widget === "number" ? "number" : "text"}
      aria-label=${a ? l : void 0}
      .value=${t ?? ""} ?required=${n} ?readonly=${s}
      @input=${(u) => this._setSchemaField(i, u.target.value, e)}>${this._renderErrors(i)}</label>`;
  }
  async _setHAPickerField(e, t, i) {
    if (this._setField(e, t), !t) {
      i === "person" && e === "/ha_person_id" && this._replaceSchemaValue("/ha_user_id", null), i === "entity" && Object.hasOwn(this._draft.payload, "device_id") && this._replaceSchemaValue("/device_id", null);
      return;
    }
    if (!this.hass) return;
    let o, n;
    try {
      if (i === "person" && e === "/ha_person_id") {
        let l = await this.hass.callWS({ type: "person/list" }), a = [...l.storage || [], ...l.config || []].find((_) => _.id === t);
        o = "/ha_user_id", n = a?.user_id ?? null;
      } else if (i === "entity") {
        let l = await this.hass.callWS({ type: "config/entity_registry/list" });
        Object.hasOwn(this._draft.payload, "device_id") && (o = "/device_id", n = l.find((a) => a.entity_id === t)?.device_id ?? null);
      } else if (i === "area" && e === "/ha_area_id") {
        let [l, a] = await Promise.all([
          this.hass.callWS({ type: "config/area_registry/list" }),
          this.hass.callWS({ type: "config/floor_registry/list" })
        ]), _ = l.find((u) => u.area_id === t);
        n = a.find((u) => u.floor_id === _?.floor_id)?.level, typeof n == "number" && (o = "/floor");
      }
      let s = e.slice(1).split("/").reduce(
        (l, a) => l?.[a],
        this._draft?.payload
      );
      o && s === t && this._replaceSchemaValue(o, n);
    } catch {
      this._validationUnavailable = !0;
    }
  }
  _changeSchemaList(e, t) {
    let i = structuredClone(this._draft.payload), o = i;
    for (let n of e.slice(1).split("/")) o = o[n.replaceAll("~1", "/").replaceAll("~0", "~")];
    t(o), this._draft = { ...this._draft, payload: i }, this._validateDraft();
  }
  _addSchemaItem(e, t) {
    this._changeSchemaList(e, (i) => i.push(J(t)));
  }
  _removeSchemaItem(e, t) {
    this._changeSchemaList(e, (i) => i.splice(t, 1));
  }
  _addMapItem(e, t) {
    let i = structuredClone(this._draft.payload), o = i;
    for (let l of e.slice(1).split("/")) o = o[l.replaceAll("~1", "/").replaceAll("~0", "~")];
    let n = "", s = 2;
    for (; Object.hasOwn(o, n); ) n = `key_${s++}`;
    o[n] = J(t), this._draft = { ...this._draft, payload: i }, this._validateDraft();
  }
  _removeMapItem(e, t) {
    let i = structuredClone(this._draft.payload), o = i;
    for (let n of e.slice(1).split("/")) o = o[n.replaceAll("~1", "/").replaceAll("~0", "~")];
    delete o[t], this._draft = { ...this._draft, payload: i }, this._validateDraft();
  }
  _renameMapKey(e, t, i) {
    if (!i || i === t) return;
    let o = structuredClone(this._draft.payload), n = o;
    for (let s of e.slice(1).split("/")) n = n[s.replaceAll("~1", "/").replaceAll("~0", "~")];
    Object.hasOwn(n, i) || (n[i] = n[t], delete n[t], this._draft = { ...this._draft, payload: o }, this._validateDraft());
  }
  _renderError(e) {
    return c`<span class="field-error" role="alert">${ue(e, this._errorOwner()) ? c`${this._errorObject(e)} ` : ""}${this._errorText(e)}
      ${e.code === "out_of_range" && e.params?.min !== void 0 && e.params?.max !== void 0 ? this._t("staging_error.range_bounds", e.params) : ""}</span>`;
  }
  _renderDeviceOffers() {
    let e = this._deviceFlow;
    if (!e || e.consumer || this._draft?.kind !== "reaction") return "";
    let t = this._deviceTemplates(), i = e.kind === "sensor" ? qe(
      this._needMatchesDraft(this._draftNeedBinding) ? this._draftNeed : null,
      this._suggestions,
      this._formSchemas.sensor?.templates
    ).suggestions : (() => {
      let n = e.path.slice(1).split("/").reduce(
        (s, l) => s?.[l],
        this._draft.payload
      );
      return Oe(
        n,
        this._draft.payload.subject,
        this._draft.descriptor,
        this._suggestions,
        this._formSchemas.actuator?.templates,
        this._items,
        this._edits
      ).suggestions;
    })(), o = e.showAll ? this._deviceEntities.filter((n) => this._deviceTemplateFor(n)) : [];
    return c`<div class="device-offers">
      ${i.map((n) => c`<button @click=${() => this._chooseDeviceSuggestion(n)}
        >${n.definition.display_name || n.key.source_id}</button>`)}
      ${t.map((n) => c`<button @click=${() => this._chooseDeviceTemplate(n.template_id)}
        >${this._t(`template.${n.template_id}`)}</button>`)}
      <label><input type="checkbox" .checked=${e.showAll}
        @change=${(n) => {
      this._deviceFlow = { ...e, showAll: n.target.checked };
    }}
        >${this._t("producer_show_all")}</label>
      ${e.showAll ? c`<select @change=${(n) => {
      let s = this._deviceEntities.find((a) => a.entity_id === n.target.value), l = s && this._deviceTemplateFor(s);
      l && this._chooseDeviceTemplate(l.template_id, s.entity_id);
    }}><option value=""></option>${o.map((n) => c`<option value=${n.entity_id}
        >${n.name || n.entity_id}</option>`)}</select>` : ""}
      <button @click=${() => {
      this._deviceFlow = null;
    }}>${this._t("cancel")}</button>
    </div>`;
  }
  _renderMemberChannel(e) {
    let t = e.split("/"), i = t.slice(0, -1).join("/"), o = t.slice(1, -1).reduce((a, _) => a?.[_], this._draft.payload), n = At(
      o,
      this._draft.payload.subject,
      this._draft.descriptor,
      this._items,
      this._edits
    ), s = n.findIndex((a) => a.actuator_id === o.actuator_id && a.controlled_channel === o.controlled_channel), l = I(
      e,
      this._draft?.current?.object_kind,
      this._draft?.current?.editable_fields
    );
    return c`<label>${this._t("field.actuator_channel")}<select .value=${String(s)}
      ?disabled=${l} @change=${(a) => {
      let _ = n[Number(a.target.value)];
      if (!_) return;
      let u = y(this._draft.payload, `${i}/actuator_id`, _.actuator_id);
      u = y(u, `${i}/controlled_channel`, _.controlled_channel), this._setDraftPayload(i, u);
    }}><option value="-1"></option>${n.map((a, _) => c`
        <option value=${String(_)}>${a.label}</option>`)}</select>
      ${this._renderErrors(e)}${this._renderErrors(`${i}/controlled_channel`)}
      ${this._renderErrors(i)}</label>
      ${l ? "" : c`<button @click=${() => this._startDeviceFlow(
      i,
      "actuator",
      this._draft.descriptor?.member_channel_pairs?.[o.action_intent] || []
    )}
        >${this._t("create_from_ha_entity")}</button>`}
      ${this._deviceFlow?.path === i ? this._renderDeviceOffers() : ""}`;
  }
  _renderTriggerNeed() {
    if (this._draft?.kind !== "reaction" || this._draft.current || this._draft.payload.subject?.scope !== "room" || !this._draftNeed || this._draftNeedBinding && !this._needMatchesDraft(this._draftNeedBinding)) return "";
    let e = this._draftNeed, t = "/canonical_descriptor_configuration/trigger";
    return c`<p>${this._t(e.met ? "generated_producer_met" : "generated_producer_unmet")}</p>
      ${e.met ? "" : c`<button @click=${() => this._startDeviceFlow(t, "sensor")}
        >${this._t("create_from_ha_entity")}</button>`}
      ${this._deviceFlow?.path === t ? this._renderDeviceOffers() : ""}`;
  }
  _renderSensorBatch() {
    let e = Z("room", this._items, this._edits), t = this._draft.sensorBatch, i = this._formSchemas.sensor?.fields?.find((_) => _.field_path === "/where"), o = this._formSchemas.sensor?.fields?.find((_) => _.field_path === "/physical_evidence_admission")?.choices || [], n = this._formSchemas.sensor?.fields?.find((_) => _.field_path === "/physical_evidence_vacancy")?.choices || [], s = De(t, this._takenSuggestionIds("sensor")), l = 0, a = (_, u) => this._errors.filter((d) => _.includes(d.object_id) && d.field_path === u).map((d) => c`<span class="field-error" role="alert">${this._errorText(d)}</span>`);
    return c`<h2>${this._t("sensor_batch_title")}</h2>
      ${t.map((_, u) => {
      let d = s.slice(l, l + _.rows.length);
      l += _.rows.length;
      let p = d.map((h) => h.object_id);
      return c`<section class="sensor-batch-section">
        <h3>${this._t(`sensor_batch.${_.kind}`)}</h3>
        ${i?.widget === "variant" ? c`<label>${this._t("field.where")}
          <select .value=${_.where?.scope || ""}
            @change=${(h) => this._setSensorBatchWhere(
        u,
        structuredClone(i.variants.find((f) => f.variant === h.target.value)?.default || null)
      )}>
            ${(i.variants || []).filter((h) => h.variant === "room" || _.kind === "environmental" && h.variant === "casa").map((h) => c`<option value=${h.variant}
              ?selected=${_.where?.scope === h.variant}>${this._t(h.variant === "casa" && _.kind === "environmental" ? "scope.casa.outdoor" : `variant.where.${h.variant}`)}</option>`)}
          </select>${_.where?.scope === "room" ? "" : a(p, "/where")}</label>` : ""}
        ${_.where?.scope === "room" ? c`
        <label>${this._t("field.where")} · ${this._t("required_field")}
          <select .value=${_.where?.room_id || ""} required
            @change=${(h) => this._setSensorBatchWhere(
        u,
        { ..._.where, scope: "room", room_id: h.target.value }
      )}>
            <option value=""></option>${e.map((h) => c`<option value=${h.id}
              ?selected=${h.id === _.where?.room_id}>${h.definition?.display_name || h.id}</option>`)}
          </select>${a(p, "/where")}</label>` : ""}
        <label class="suggestion-decision"><input type="checkbox" required
          .checked=${_.confirmed} @change=${(h) => {
        let f = structuredClone(this._draft.sensorBatch);
        f[u].confirmed = h.target.checked, this._draft = { ...this._draft, sensorBatch: f };
      }}>${this._t("confirm_decision", { field: this._t("field.where") })}</label>
        ${_.rows.map((h, f) => {
        let b = d[f].object_id, x = this._errors.filter((m) => m.object_id === b && ![
          "/where",
          "/fact_type",
          "/physical_evidence_admission",
          "/physical_evidence_vacancy"
        ].includes(m.field_path));
        return c`<div class="sensor-batch-row">
          <strong>${this._suggestionTitle(h.suggestion)}</strong>
          ${x.map((m) => c`<p role="alert">${this._errorText(m)}</p>`)}
          ${_.kind === "evidence" ? c`
            <label>${this._t("sensor_batch.kind")}
              <input type="text" .value=${h.kind} required
                @input=${(m) => this._setSensorBatchKind(u, f, m.target.value)}>
              ${a([b], "/fact_type")}</label>
            ${(h.suggestion.required_decisions || []).filter((m) => m !== "/where" && m !== "/physical_evidence_admission" && !(m === "/fact_type" && h.kind !== h.suggestion.definition.fact_type?.split(".")[2])).map((m) => c`
              <label class="suggestion-decision"><input type="checkbox" required
                .checked=${h.confirmed.includes(m)} @change=${(S) => {
          let pe = structuredClone(this._draft.sensorBatch), fe = new Set(pe[u].rows[f].confirmed);
          S.target.checked ? fe.add(m) : fe.delete(m), pe[u].rows[f].confirmed = [...fe], this._draft = { ...this._draft, sensorBatch: pe };
        }}>${this._t("confirm_decision", { field: this._t(`field.${m.split("/").at(-1)}`) })}</label>`)}
            <label>${this._t("field.physical_evidence_admission")} · ${this._t("required_field")}
              <select .value=${h.payload.physical_evidence_admission || ""} required
                @change=${(m) => this._setSensorBatchRow(
          u,
          f,
          "physical_evidence_admission",
          m.target.value || null
        )}>
                <option value=""></option>${o.map((m) => c`<option value=${m}
                  ?selected=${m === h.payload.physical_evidence_admission}
                  >${this._t(`choice.physical_evidence_admission.${m}`)}</option>`)}
              </select>${a([b], "/physical_evidence_admission")}</label>
            <label>${this._t("field.physical_evidence_vacancy")}
              <select .value=${h.payload.physical_evidence_vacancy}
                @change=${(m) => this._setSensorBatchRow(
          u,
          f,
          "physical_evidence_vacancy",
          m.target.value
        )}>
                ${n.map((m) => c`<option value=${m}
                  ?selected=${m === h.payload.physical_evidence_vacancy}
                  >${this._t(`choice.physical_evidence_vacancy.${m}`)}</option>`)}
              </select>${a([b], "/physical_evidence_vacancy")}</label>` : ""}
        </div>`;
      })}
      </section>`;
    })}
      ${this._validationUnavailable ? c`<p role="alert">${this._t("validation_unavailable")}</p>` : ""}
      <button class="primary" @click=${() => this._stageSensorBatch()}>${this._t("stage_edit")}</button>
      <button @click=${() => this._cancelDraft()}>${this._t("cancel")}</button>`;
  }
  _renderField(e, t, i, o = null, n = !1) {
    if (this._draft?.kind === "reaction" && /^\/canonical_descriptor_configuration\/bundle\/\d+\/actuator_id$/.test(i))
      return this._renderMemberChannel(i);
    if (this._draft?.kind === "reaction" && /^\/canonical_descriptor_configuration\/bundle\/\d+\/controlled_channel$/.test(i))
      return "";
    let s = t;
    n && (t = null);
    let l = !this._draft && this._openGroupKey !== null, a = se(this._draft?.requiredDecisions || [], i), _ = `${this._t(`field.${e}`)}${a ? ` \xB7 ${this._t("required_field")}` : ""}`, u = I(
      i,
      this._draft?.current?.object_kind,
      this._draft?.current?.editable_fields
    );
    if (e === "default" && i === "/interpretation/default") return c`<label>${_}
      <select .value=${t && typeof t == "object" ? "no_default" : typeof t == "boolean" ? "boolean_default" : "string_default"}
        ?disabled=${u}
        @change=${(d) => this._setField(i, d.target.value)}>
        <option value="no_default">${this._t("kind.no_default")}</option>
        <option value="boolean_default">${this._t("yes_no_default")}</option>
        <option value="string_default">${this._t("text_default")}</option></select>
      ${t && typeof t == "object" ? "" : typeof t == "boolean" ? c`<select .value=${String(t)} ?disabled=${u} @change=${(d) => this._setField(i, d.target.value === "true")}>
          <option value="true">${this._t("yes")}</option><option value="false">${this._t("no")}</option></select>` : c`<input .value=${String(t)} ?readonly=${u} @input=${(d) => this._setField(i, d.target.value)}>`}
      ${this._renderErrors(i)}</label>`;
    if (e === "kind") {
      let d = i.slice(0, i.lastIndexOf("/")), p = this._unionKinds(d);
      if (p.length) return c`<label>${_}<select .value=${t} ?required=${a}
        ?disabled=${u}
        @change=${(h) => this._setField(i, h.target.value)}>
        ${p.map((h) => c`<option value=${h} ?selected=${h === t}>${this._t(`kind.${h}`)}</option>`)}</select>
        ${this._renderErrors(i)}</label>`;
    }
    return e === "stability" && t === null && i === "/stability" ? c`<label>${_}
      <select .value="" ?disabled=${u} @change=${(d) => d.target.value && this._setField("/stability/kind", d.target.value)}>
        <option value=""></option><option value="window">${this._t("kind.window")}</option>
        <option value="stability">${this._t("kind.stability")}</option></select></label>` : Array.isArray(t) ? c`<fieldset><legend>${this._t(`field.${e}`)}</legend>
      ${this._renderErrors(i)}
      ${t.map((d, p) => c`<div class="array-item">
        ${this._renderErrors(`${i}/${p}`)}
        ${d !== null && typeof d == "object" ? this._renderFields(d, `${i}/${p}`) : this._renderField(e, d, `${i}/${p}`)}
        ${!u && (t.length > 1 || i === "/bindings") ? c`<button @click=${() => this._changeArray(i, p)}>${this._t("remove_item")}</button>` : ""}</div>`)}
      ${!u && t.length && i !== "/bindings" && (i !== "/canonical_descriptor_configuration/bundle" || this._draft?.groupCreate || t.length < this._draft?.descriptor?.max_actuation_members) ? c`<button @click=${() => this._changeArray(i, null)}>${this._t("add_item")}</button>` : ""}
    </fieldset>` : e === "canonical_envelope" ? c`<fieldset><legend>${this._t(`field.${e}`)}</legend>
      <p>${this._t("descriptor_provided")}</p>${this._renderErrors(i)}</fieldset>` : t !== null && typeof t == "object" ? c`<fieldset>
      <legend>${this._t(`field.${e}`)}</legend>${this._renderErrors(i)}
      ${this._renderFields(t, i)}
      ${i === "/canonical_descriptor_configuration/trigger" ? this._renderTriggerNeed() : ""}</fieldset>` : c`<label>${_}
      ${u ? c`<input .value=${t === null ? "" : String(t)} readonly>` : e === "action_intent" ? c`<select .value=${t}
          @change=${(d) => this._setField(i, d.target.value)}>
          ${n ? c`<option value=""></option>` : ""}
          ${(this._draft?.descriptor?.legal_action_intents || o?.legal_action_intents || []).map((d) => c`
            <option value=${d} ?selected=${d === t}>${this._t(`action_intent.${d}`)}</option>`)}</select>` : e === "timing_path_id" ? c`<select .value=${t || ""}
        @change=${(d) => this._setField(i, d.target.value)}>
        <option value="">${this._t("timing_path.none")}</option>
        ${Object.keys(this._draft?.descriptor?.delay_timer_paths || o?.delay_timer_paths || {}).map((d) => c`
          <option value=${d} ?selected=${d === t}>${this._t(`timing_path.${d}`)}</option>`)}</select>` : e === "scope" ? c`<select .value=${t} ?required=${a}
          @change=${(d) => this._setField(i, d.target.value)}>
          ${n ? c`<option value=""></option>` : ""}
          <option value="room">${this._t("scope.room")}</option>
          <option value="casa">${this._t("scope.casa")}</option></select>` : e === "physical_evidence_vacancy" && s !== null ? c`<select .value=${t ?? ""} ?required=${a}
          @change=${(d) => this._setField(i, d.target.value)}>
          ${n ? c`<option value=""></option>` : ""}
          <option value="required">${this._t("vacancy.required")}</option>
          <option value="sufficient">${this._t("vacancy.sufficient")}</option></select>` : typeof s == "boolean" ? c`<select .value=${t === null ? "" : String(t)} ?required=${a}
        @change=${(d) => this._setField(i, d.target.value)}>
        ${n ? c`<option value=""></option>` : ""}
        <option value="true">${this._t("yes")}</option><option value="false">${this._t("no")}</option></select>` : c`<input .value=${t === null ? "" : String(t)} ?required=${a}
          type=${typeof s == "number" || Re.includes(e) ? "number" : "text"}
          @input=${(d) => {
      l || this._setField(i, d.target.value);
    }}
          @change=${(d) => {
      l && this._setField(i, d.target.value);
    }}>`}
      ${this._renderErrors(i)}</label>`;
  }
  _renderFields(e, t = "") {
    return Object.entries(e).filter(([i]) => !this._draft?.groupCreate || t || i !== "reaction_id" && i !== "display_name").map(([i, o]) => this._renderField(i, o, `${t}/${i}`));
  }
  _renderInfo() {
    if (this._infoError) return c`<p role="alert">${this._t("info_load_error")}
      <button @click=${() => this._loadInfo()}>${this._t("retry")}</button></p>`;
    let e = this._info;
    if (!e) return c`<p>${this._t("info_loading")}</p>`;
    let t = this.hass?.locale?.language || "en", i = (s) => s ? new Intl.DateTimeFormat(
      t,
      { dateStyle: "medium", timeStyle: "medium" }
    ).format(new Date(s)) : null, o = [
      ["core_version", e.core_version],
      ["build_fingerprint", e.build_fingerprint],
      ["source_revision", e.source_revision],
      ["home_assistant_version", e.home_assistant_version],
      ["python_version", e.python_version],
      ["served_panel_bundle", e.panel_bundle_id],
      ["loaded_panel_bundle", Ke],
      ["panel_bundle_match", e.panel_bundle_id === Ke],
      ["process_start", i(e.process_start)],
      ["uptime_seconds", e.uptime_seconds == null ? null : new Intl.NumberFormat(t, { maximumFractionDigits: 0 }).format(e.uptime_seconds)],
      ["restart_required", e.restart_required],
      ["last_system_commit", e.last_system_commit?.manifest_id],
      ["last_system_instant", i(e.last_system_commit?.instant)],
      ["invalidated_dependents", e.last_system_commit?.invalidated_dependents],
      ["active_generation", e.active_generation?.manifest_id],
      ["active_generation_instant", i(e.active_generation?.instant)],
      ["active_generation_actor", e.active_generation?.actor_role]
    ], n = (s) => s === !0 ? this._t("yes") : s === !1 ? this._t("no") : s == null ? this._t("info_unknown") : String(s);
    return c`<div class="object-list"><dl>${o.map(([s, l]) => c`
      <dt>${this._t(`info_${s}`)}</dt><dd><code>${n(l)}</code></dd>`)}</dl>
      <h3>${this._t("info_persisted_schemas")}</h3>
      <ul>${Object.entries(e.persisted_schemas || {}).map(([s, l]) => c`
        <li><code>${s}: ${l}</code></li>`)}</ul>
      <h3>${this._t("info_code_upgrade_versions")}</h3>
      ${Object.entries(e.code_upgrade_versions || {}).map(([s, l]) => c`
        <h3>${this._t(`info_${s}`)}</h3><ul>${Object.entries(l).map(([a, _]) => c`
          <li><code>${a}: ${_}</code></li>`)}</ul>`)}
      ${Object.entries(e.errors || {}).map(([s]) => c`
        <p role="alert">${this._t(`info_error_${s}`)}</p>`)}
    </div>`;
  }
  _renderAdmin(e) {
    let t = Pe[e];
    if (!t) return c`<div class="empty"><p>${this._t("section_later")}</p></div>`;
    if (this._dataError) return c`<div role="alert">${this._t("load_error")}
      <button @click=${() => this._loadObjects()}>${this._t("retry")}</button></div>`;
    let i = e === "automations" ? t.filter((o) => o === "guard_profile" || o === "reaction") : t;
    return c`${this._renderSuggestions(e)}${i.map((o) => c`<section class="object-list">
      <h3>${this._t(`kind.${o}`)}</h3>
      ${(o === "reaction" ? [] : this._items[o] || []).map((n) => c`<button class="item"
        @click=${() => this._navigate(e, o, n.object_id)}>${n.object_id}</button>`)}
      ${o === "reaction" ? this._descriptors.map((n) => c`<button
        ?disabled=${this._loadingData || this._baseGeneration === void 0}
        @click=${() => this._startDraft(o, n)}>${this._t(
      "add_object",
      { kind: this._t(n.label_key) }
    )}</button>`) : c`<button ?disabled=${this._loadingData || this._baseGeneration === void 0}
        @click=${() => this._startDraft(o)}>${this._t("add_object", { kind: this._t(`kind.${o}`) })}</button>`}
    </section>`)}`;
  }
  _renderInspector() {
    return this._producerFlow?.step === "input" ? c`
      <h2>${this._t("producer_choose_input")}</h2>
      ${this._producerInputs().map((e) => c`<button class="item"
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
        ${this._producerEntityChoices().map((e) => c`<option value=${e.entity_id}
          >${e.name || e.entity_id}</option>`)}</select></label>
      <label><input type="checkbox" .checked=${this._producerFlow.showAll}
        @change=${(e) => {
      this._producerFlow = {
        ...this._producerFlow,
        showAll: e.target.checked
      };
    }}>${this._t("producer_show_all")}</label>
      <button @click=${() => this._cancelProducerFlow()}>${this._t("cancel")}</button>` : this._draft?.sensorBatch ? this._renderSensorBatch() : this._draft ? c`<h2>${this._draft.current ? this._t(
      "edit_object",
      { kind: this._t(`kind.${this._draft.kind}`) }
    ) : this._t(
      "new_object",
      { kind: this._t(`kind.${this._draft.kind}`) }
    )}</h2>
      ${this._draft.kind === "reaction" && this._draft.descriptor ? c`<p>${this._t(this._draft.descriptor.label_key)}</p>` : ""}
      ${this._draft.kind === "reaction" && this._draft.descriptor && !this._draft.current && Array.isArray(this._draft.payload.canonical_descriptor_configuration?.bundle) ? c`<label><input type="checkbox" .checked=${!!this._draft.groupCreate}
          @change=${(e) => this._setGroupMode(e.target.checked)}>
          ${this._t("group.one_per_member")}</label>` : ""}
      ${this._draft.templateChoice !== null && this._draft.templateChoice !== void 0 ? c`
        <label>${this._t("purpose_template")}<select .value=${this._draft.templateChoice}
          @change=${(e) => this._chooseTemplate(e.target.value)}>
          <option value="">${this._t("empty_form")}</option>
          ${(this._draft.schema.templates || []).map((e) => c`<option value=${e.template_id}
            ?selected=${e.template_id === this._draft.templateChoice}>
            ${this._t(`template.${e.template_id}`)}</option>`)}</select></label>
        ${this._draft.templateChoice ? (() => {
      let e = this._draft.schema.templates.find((t) => t.template_id === this._draft.templateChoice)?.picker || {};
      return c`<label>${this._t("field.entity_id")}<ha-entity-picker .hass=${this.hass}
            .value=${this._draft.templateEntityId || ""}
            .includeDomains=${e.domains?.length ? e.domains : void 0}
            .includeDeviceClasses=${e.device_classes?.length ? e.device_classes : void 0}
            @value-changed=${(t) => this._prefillTemplateEntity(t.detail?.value ?? null)}
            ></ha-entity-picker>${this._renderErrors(this._draft.kind === "sensor" ? "/binding/entity_id" : "/entity_id")}${this._draft.templateError ? c`<span role="alert">${this._draft.templateError}</span>` : ""}</label>`;
    })() : ""}` : ""}
      ${this._draft.question ? c`<p>${this._t(this._draft.question)}</p><label>
        ${this._t("suggestion_answer")}<select .value=${this._draft.questionAnswer || ""}
          required @change=${(e) => this._answerSuggestionQuestion(e.target.value)}>
          <option value=""></option><option value="yes">${this._t("yes")}</option>
          <option value="no">${this._t("no")}</option></select></label>` : ""}
      ${this._draft.suggestionBatch ? c`<p>${this._t(
      "suggestion_batch_count",
      { count: this._draft.suggestionBatch.length }
    )}</p>` : ""}
      ${(this._draft.requiredDecisions || []).filter((e) => this._decisionNeedsConfirmation(e)).map((e) => c`<label class="suggestion-decision">
        <input type="checkbox" .checked=${(this._draft.confirmedDecisions || []).includes(e)}
          required @change=${(t) => this._confirmSuggestionDecision(e, t.target.checked)}>
        ${this._t("confirm_decision", { field: this._t(`field.${e.split("/").filter(Boolean).at(-1)}`) })}
        ${this._renderErrors(e)}</label>`)}
      ${this._draft.kind === "reaction" || this._draft.kind === "guard_profile" ? c`
        <label>${this._t(this._draft.groupCreate ? "group.base_id" : "object_id")}<input
          .value=${this._draft.groupCreate ? this._draft.groupBaseId : this._draft.id}
          ?readonly=${!!this._draft.current} @input=${this._setId}>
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
      ${he(this._errors, this._draft.payload, this._errorOwner()).map((e) => this._renderError(e))}
      ${this._draft.schema ? this._renderSchemaFields(this._draft.schema.fields, this._draft.payload) : this._renderFields(this._draft.payload)}
      ${this._draft.groupCreate ? this._draft.payload.canonical_descriptor_configuration.bundle.map(
      (e, t) => c`<label>${this._t("group.member_name", { id: e.actuator_id })}
          <input .value=${this._draft.memberNames[t] ?? `${this._draft.payload.group_label || ""} \xB7 ${F(
        { reference: "actuator" },
        e.actuator_id,
        "",
        this._items,
        this._edits,
        () => e.actuator_id,
        this.hass?.locale?.language || "en"
      )}`}
            @input=${(i) => {
        let o = [...this._draft.memberNames];
        o[t] = i.target.value, this._draft = { ...this._draft, memberNames: o };
      }}></label>`
    ) : ""}
      ${this._draft.kind === "guard_profile" && !this._draft.payload.bindings.some((e) => e.capability.capability_id === "ambient_dark") ? c`<button @click=${() => {
      this._draft = { ...this._draft, payload: Ct(this._draft.payload) }, this._validateDraft();
    }}>${this._t("add_ambient_dark")}</button>` : ""}
      ${this._draft.kind === "guard_profile" && !this._draft.payload.bindings.some((e) => e.capability.capability_id === "occupancy") ? c`<button @click=${() => {
      this._draft = { ...this._draft, payload: Dt(this._draft.payload) }, this._validateDraft();
    }}>${this._t("add_occupancy")}</button>` : ""}
      <button class="primary" ?disabled=${this._draft.templateLoading || !!(this._draft.templateChoice && !this._draft.suggestion)}
        @click=${() => this._stageDraft()}>${this._t("stage_edit")}</button>
      <button @click=${() => this._cancelDraft()}>${this._t("cancel")}</button>` : this._address.id && !this._selected ? c`<h2>${this._t("inspector")}</h2>
      <p class="hint">${this._t(this._loadingData ? "loading" : "unavailable_item")}</p>` : this._selected ? c`<h2>${this._t("inspector")}</h2>
      <p><code>${this._selected.object_id}</code></p>
      <h3>${this._t("saved_definition")}</h3>
      <pre class="saved-definition">${JSON.stringify(v(this._selected.definition), null, 2)}</pre>
      <button @click=${() => this._editSelected()}>${this._t("edit_object_button")}</button>
      <button @click=${() => this._stageRemove()}>${this._t("remove_object_button")}</button>
      ${this._validationUnavailable ? c`<p role="alert">${this._t("validation_unavailable")}</p>` : ""}
      ${he(this._errors, {}, this._errorOwner()).map((e) => this._renderError(e))}
      ${this._address.type === "reaction" ? c`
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
        ${this._validationUnavailable ? c`<p role="alert">${this._t("validation_unavailable")}</p>` : ""}
        ${he(this._errors, { display_name: this._renameName }, this._errorOwner()).map((e) => this._renderError(e))}
        <button @click=${() => this._stageReactionRename()}>${this._t("stage_rename")}</button>` : ""}` : c`<h2>${this._t("inspector")}</h2><p class="hint">${this._t("select_item")}</p>
      ${this._edits.length ? c`<p class="hint">${this._t("staged_count", { count: this._edits.length })}</p>` : ""}`;
  }
  _renderAutomationCard(e, t) {
    return c`<article class="auto">
      <div class="hd"><span class="pill ${Bt(e.mode)}">${this._t(`mode.${e.mode}`)}</span>
        <strong>${e.display_name}</strong></div>
      <div>${this._t(`why.${e.mode}`)}</div>
      ${t ? c`<code class="tech">${e.reaction_id} · ${e.mode}</code>` : ""}
      <div class="actions">
      ${t ? c`<button @click=${() => this._navigate("automations", "reaction", e.reaction_id)}>
        ${this._t("open_related")}</button>` : ""}
      ${this._canOfferAction("promote", e) ? c`<button
        @click=${() => this._prepareAction("promote", e)}>${this._t("promote")}</button>` : ""}
      ${this._canOfferAction("disable", e) ? c`<button
        @click=${() => this._prepareAction("disable", e)}>${this._t("disable")}</button>` : ""}
      ${this._canOfferAction("revoke", e) ? c`<button
        @click=${() => this._prepareAction("revoke", e)}>${this._t("revoke_consent")}</button>` : ""}
      </div></article>`;
  }
  _renderGroupFields(e, t) {
    let i = Ve(t, this._edits);
    if (!i) return "";
    let o = (this._descriptors || []).find((n) => n.reaction_descriptor_id === t[0].definition.reaction_descriptor_id && n.version === t[0].definition.reaction_descriptor_version);
    return c`<section class="group-fields"><button @click=${() => {
      this._openGroupKey = this._openGroupKey === e.key ? null : e.key;
    }}>${this._t(this._openGroupKey === e.key ? "group.close_form" : "group.edit_common")}</button>
      ${this._openGroupKey === e.key ? c`<div>${i.map((n) => {
      let s = n.path.split("/").at(-1);
      return c`<div>${n.different ? c`<span>${this._t("group.different_values")}</span>` : ""}
          ${n.editableMemberIds.length ? this._renderField(s, n.value, n.path, o, n.different) : c`<label>${this._t(`field.${s}`)}<input readonly
              .value=${n.different ? "" : n.value ?? ""}></label>`}
          ${n.readonlyMemberIds.length ? c`<p>${this._t(
        "group.read_only_for",
        { members: n.readonlyMemberIds.join(", ") }
      )}</p>` : ""}</div>`;
    })}</div>` : ""}</section>`;
  }
  _renderAutomations(e) {
    let t = e.includes("administrator"), i = this._overview?.automations || [], o = Ge(i);
    return c`<section class="object-list"><h3>${this._t("automations")}</h3>
      ${i.length ? c`<div class="cards">${o.map((n) => n.key === null ? this._renderAutomationCard(n.members[0], t) : c`<article class="auto"><details><summary><strong>${n.label}</strong>
            <span>${this._t("group.member_count", { count: n.members.length })}</span></summary>
            <div class="cards">${n.members.map((s) => c`${this._renderAutomationCard(
      s,
      t
    )}${t && this._address.section === "automations" ? c`<button @click=${() => this._stageRemove((this._items.reaction || []).find(
      (l) => l.object_id === s.reaction_id
    ) || null)}>${this._t("group.remove_member")}</button>` : ""}`)}</div>
          </details><div class="actions">
            ${n.members.some((s) => this._canOfferAction("promote", s)) ? c`<button
              @click=${() => this._prepareGroupAction("promote", n.members)}>
              ${this._t("group.promote_all")}</button>` : ""}
            ${n.members.some((s) => this._canOfferAction("disable", s)) ? c`<button
              @click=${() => this._prepareGroupAction("disable", n.members)}>
              ${this._t("group.disable_all")}</button>` : ""}
            ${n.members.some((s) => this._canOfferAction("revoke", s)) ? c`<button
              @click=${() => this._prepareGroupAction("revoke", n.members)}>
              ${this._t("group.revoke_all")}</button>` : ""}
          </div>${t && this._address.section === "automations" ? c`
            ${(() => {
      let s = n.members.map((l) => (this._items?.reaction || []).find((a) => a.object_id === l.reaction_id));
      return s.every(Boolean) ? c`${this._renderGroupFields(n, s)}
                ${Le(s) ? c`<button
                  @click=${() => this._startGroupMember(n)}>${this._t("group.add_member")}</button>` : ""}` : "";
    })()}
            <label>${this._t("group.rename")}<input
              .value=${this._groupLabels[n.key] ?? n.label}
              @input=${(s) => {
      this._groupLabels = {
        ...this._groupLabels,
        [n.key]: s.target.value
      };
    }}></label>
            <button @click=${() => this._stageGroupRename(n)}>${this._t("stage_rename")}</button>` : ""}
          ${this._errors.filter((s) => n.members.some((l) => l.reaction_id === s.object_id)).map((s) => c`<p role="alert">
              ${this._errorObject(s)} ${this._errorText(s)}</p>`)}</article>`)}</div>` : c`<p class="hint">${this._t("no_automations")}</p>`}
    </section>`;
  }
  _renderAuthority() {
    let e = this._overview?.consent_authority;
    if (!e) return "";
    let t = this._authoritySelection || e.person_ids, i = (this._items.person || []).filter((l) => {
      let a = l.definition || {};
      return a.household_role === "resident" && !!a.ha_user_id;
    }), o = new Set(e.person_ids.filter((l) => !t.includes(l))), n = e.current_grants.filter((l) => o.has(l.granted_by_person_id)), s = t.length !== e.person_ids.length || t.some((l) => !e.person_ids.includes(l));
    return c`<section class="object-list"><h3>${this._t("consent_authority")}</h3>
      <p class="hint">${this._t("authority_help")}</p>
      ${i.map((l) => c`<label><input type="checkbox"
        .checked=${t.includes(l.object_id)}
        @change=${(a) => this._setAuthorityPerson(l.object_id, a.target.checked)}>
        ${l.object_id}</label>`)}
      ${n.map((l) => c`<label>${this._t("grant_disposition", { id: l.reaction_id })}
        <select .value=${this._dispositionChoices[`${l.reaction_id}\0${l.granted_by}`] || ""}
          @change=${(a) => this._setDisposition(l, a.target.value)}>
          <option value="">${this._t("choose_disposition")}</option>
          <option value="retain_current_consent">${this._t("retain_current_consent")}</option>
          <option value="revoke_current_consent">${this._t("revoke_current_consent")}</option>
        </select></label>`)}
      <button ?disabled=${!s || Be(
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
    return c`<section class="object-list">${e.length ? c`<div class="cards">${e.map((t) => c`
      <article class="auto"><div class="hd"><span class="pill held">${this._t(
      "mode.authorized_awaiting_household_consent"
    )}</span><strong>${t.display_name}</strong></div>
        <div>${this._t("why.authorized_awaiting_household_consent")}</div>
        <div class="actions"><button class="primary" @click=${() => this._prepareAction("grant", t)}>
          ${this._t("grant_consent")}</button></div>
      </article>`)}</div>` : c`<p class="hint">${this._t("no_consent_requests")}</p>`}</section>`;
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
      <div class="actions"><button ?disabled=${this._busyAction} @click=${() => {
      this._pendingAction = null;
    }}>
        ${this._t("cancel")}</button>
      ${e.results ? "" : c`<button class="primary" ?disabled=${this._busyAction}
        @click=${() => this._confirmAction()}>${this._t("confirm_action")}</button>`}</div>
    </section></div>` : "";
  }
  _renderAvatar() {
    let e = this._overview?.avatar;
    if (!e) return "";
    let t = Gt(e);
    return c`<picture class="avatar">
      <source srcset=${t.animated} media="(prefers-reduced-motion: no-preference)">
      <img src=${t.still} width="96" height="96" alt=${Lt(e, this._t.bind(this))}></picture>`;
  }
  render() {
    let e = gt(this._session, this._reachable), t = this._session?.roles || [], i = t.includes("administrator"), o = t.includes("resident"), n = i ? this._address.section : o && ["overview", "todo", "automations"].includes(this._address.section) ? this._address.section : "overview", s = bt(this.hass), l = e === "unreachable" ? null : vt(s, t, Ke, this._session?.panel_bundle_id);
    if (e === "unreachable") return c`
      <main class="center" role="alert"><h1>${this._t("unreachable")}</h1>
        <button @click=${() => this._loadSession()}>${this._t("retry")}</button></main>`;
    let a = this._overview?.automations || [], _ = a.filter((d) => d.mode === "automatic").length, u = this._todo?.items?.length || 0;
    return c`<div class="app">
      <header>${this._renderAvatar()}<h1>${this._t("panel_title")}</h1>
        <div class="chips">
        ${["ok", "degraded", "error"].includes(s) ? c`<span class="chip ${s}"><span class="dot"></span>${this._t("status")}: ${this._t(`health_chip_${s}`)}</span>` : ""}
        ${i && a.length ? c`<span class="chip todo"><span class="dot"></span>${this._t(
      "chip_automations",
      { active: _, stopped: a.length - _ }
    )}</span>` : ""}
        ${o && u ? c`<span class="chip todo"><span class="dot"></span>${this._t(
      "chip_todo",
      { count: u }
    )}</span>` : ""}</div></header>
      ${i || o ? c`<nav role="tablist" aria-label=${this._t("panel_title")}>
        ${(i ? ft : ["overview", "todo", "automations"]).concat(i && o ? ["todo"] : []).map((d) => c`<button
          role="tab" class="tab" aria-selected=${n === d ? "true" : "false"}
          @click=${() => this._navigate(d, d === "system" ? "info" : void 0)}>${this._t(d)}</button>`)}</nav>` : ""}
      ${l ? c`<div class="banner" role="status">${this._t(l)}
        ${l === "panel_outdated" ? c`<button @click=${() => window.location.reload()}>
          ${this._t("reload_page")}</button>` : ""}</div>` : ""}
      ${i ? this._renderChanges() : ""}
      <div class="layout"><main>
        <h2>${this._t(n)}</h2>
        ${this._actionError && !this._pendingAction ? c`<p role="alert">${this._t(
      "action_rejected",
      { code: this._actionError }
    )}</p>` : ""}
        ${i && this._setupActive && this._setupStep === n ? c`<div class="banner" role="status">${this._t(
      "setup_current",
      { step: this._t(n), order: We.indexOf(n) + 1 }
    )}</div>` : ""}
        ${n !== "system" && this._readError ? c`<p role="alert">${this._t("load_error")}
          <button @click=${() => this._loadPanelReads()}>${this._t("retry")}</button></p>` : ""}
        ${i && n === "system" ? this._renderInfo() : !i && e === "unconfigured" ? c`<div class="empty"><p>${this._t("unconfigured_public")}</p></div>` : n === "overview" ? c`
            ${i && this._setupStep ? c`<div class="empty"><p>${this._t("setup_intro")}</p>
              <p>${We.map((d) => this._t(d)).join(" \u2192 ")}</p>
              <button @click=${() => this._startSetup()}>${this._t("continue_setup")}</button></div>` : ""}
            ${this._renderAutomations(t)}` : n === "todo" ? this._renderTodo() : n === "automations" ? c`${i ? this._renderAdmin(n) : ""}
                ${this._renderAutomations(t)}` : n === "people" ? c`${this._renderAdmin(n)}${this._renderAuthority()}` : this._renderAdmin(n)}
      </main>${i && n !== "system" ? c`<aside>${this._renderInspector()}</aside>` : ""}</div>
      ${this._renderActionDialog()}
      ${this._toast ? c`<div class="toast" role="status">${this._toast}</div>` : ""}</div>`;
  }
  // Mockup tokens of D-I6-5 mapped onto HA theme variables; map-only tokens wait for the map.
  static styles = ge`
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
    button:disabled { opacity:.45; cursor:default; }
    button:focus-visible { outline:2px solid var(--primary-color); outline-offset:2px; }
    nav .tab { border:0; border-radius:0; background:none; color:var(--secondary-text-color); font-size:.95rem; font-weight:600; letter-spacing:.06em; text-transform:uppercase; padding:8px 14px; border-bottom:3px solid transparent; margin-bottom:-1px; }
    nav .tab[aria-selected="true"] { color:var(--primary-text-color); border-bottom-color:var(--primary-color); }
    .layout { display:grid; grid-template-columns:minmax(0,1fr) 320px; gap:16px; align-items:start; }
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
customElements.define("heima-v3-panel", Qe);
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
