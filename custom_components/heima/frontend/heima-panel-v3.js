// node_modules/@lit/reactive-element/css-tag.js
var K = globalThis, J = K.ShadowRoot && (K.ShadyCSS === void 0 || K.ShadyCSS.nativeShadow) && "adoptedStyleSheets" in Document.prototype && "replace" in CSSStyleSheet.prototype, le = Symbol(), Fe = /* @__PURE__ */ new WeakMap(), U = class {
  constructor(e, t, i) {
    if (this._$cssResult$ = !0, i !== le) throw Error("CSSResult is not constructable. Use `unsafeCSS` or `css` instead.");
    this.cssText = e, this.t = t;
  }
  get styleSheet() {
    let e = this.o, t = this.t;
    if (J && e === void 0) {
      let i = t !== void 0 && t.length === 1;
      i && (e = Fe.get(t)), e === void 0 && ((this.o = e = new CSSStyleSheet()).replaceSync(this.cssText), i && Fe.set(t, e));
    }
    return e;
  }
  toString() {
    return this.cssText;
  }
}, Me = (r) => new U(typeof r == "string" ? r : r + "", void 0, le), ce = (r, ...e) => {
  let t = r.length === 1 ? r[0] : e.reduce((i, n, o) => i + ((a) => {
    if (a._$cssResult$ === !0) return a.cssText;
    if (typeof a == "number") return a;
    throw Error("Value passed to 'css' function must be a 'css' function result: " + a + ". Use 'unsafeCSS' to pass non-literal values, but take care to ensure page security.");
  })(n) + r[o + 1], r[0]);
  return new U(t, r, le);
}, Le = (r, e) => {
  if (J) r.adoptedStyleSheets = e.map((t) => t instanceof CSSStyleSheet ? t : t.styleSheet);
  else for (let t of e) {
    let i = document.createElement("style"), n = K.litNonce;
    n !== void 0 && i.setAttribute("nonce", n), i.textContent = t.cssText, r.appendChild(i);
  }
}, de = J ? (r) => r : (r) => r instanceof CSSStyleSheet ? ((e) => {
  let t = "";
  for (let i of e.cssRules) t += i.cssText;
  return Me(t);
})(r) : r;

// node_modules/@lit/reactive-element/reactive-element.js
var { is: Tt, defineProperty: Ft, getOwnPropertyDescriptor: Mt, getOwnPropertyNames: Lt, getOwnPropertySymbols: Gt, getPrototypeOf: Wt } = Object, Z = globalThis, Ge = Z.trustedTypes, Bt = Ge ? Ge.emptyScript : "", Vt = Z.reactiveElementPolyfillSupport, H = (r, e) => r, _e = { toAttribute(r, e) {
  switch (e) {
    case Boolean:
      r = r ? Bt : null;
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
} }, Be = (r, e) => !Tt(r, e), We = { attribute: !0, type: String, converter: _e, reflect: !1, useDefault: !1, hasChanged: Be };
Symbol.metadata ??= Symbol("metadata"), Z.litPropertyMetadata ??= /* @__PURE__ */ new WeakMap();
var $ = class extends HTMLElement {
  static addInitializer(e) {
    this._$Ei(), (this.l ??= []).push(e);
  }
  static get observedAttributes() {
    return this.finalize(), this._$Eh && [...this._$Eh.keys()];
  }
  static createProperty(e, t = We) {
    if (t.state && (t.attribute = !1), this._$Ei(), this.prototype.hasOwnProperty(e) && ((t = Object.create(t)).wrapped = !0), this.elementProperties.set(e, t), !t.noAccessor) {
      let i = Symbol(), n = this.getPropertyDescriptor(e, i, t);
      n !== void 0 && Ft(this.prototype, e, n);
    }
  }
  static getPropertyDescriptor(e, t, i) {
    let { get: n, set: o } = Mt(this.prototype, e) ?? { get() {
      return this[t];
    }, set(a) {
      this[t] = a;
    } };
    return { get: n, set(a) {
      let s = n?.call(this);
      o?.call(this, a), this.requestUpdate(e, s, i);
    }, configurable: !0, enumerable: !0 };
  }
  static getPropertyOptions(e) {
    return this.elementProperties.get(e) ?? We;
  }
  static _$Ei() {
    if (this.hasOwnProperty(H("elementProperties"))) return;
    let e = Wt(this);
    e.finalize(), e.l !== void 0 && (this.l = [...e.l]), this.elementProperties = new Map(e.elementProperties);
  }
  static finalize() {
    if (this.hasOwnProperty(H("finalized"))) return;
    if (this.finalized = !0, this._$Ei(), this.hasOwnProperty(H("properties"))) {
      let t = this.properties, i = [...Lt(t), ...Gt(t)];
      for (let n of i) this.createProperty(n, t[n]);
    }
    let e = this[Symbol.metadata];
    if (e !== null) {
      let t = litPropertyMetadata.get(e);
      if (t !== void 0) for (let [i, n] of t) this.elementProperties.set(i, n);
    }
    this._$Eh = /* @__PURE__ */ new Map();
    for (let [t, i] of this.elementProperties) {
      let n = this._$Eu(t, i);
      n !== void 0 && this._$Eh.set(n, t);
    }
    this.elementStyles = this.finalizeStyles(this.styles);
  }
  static finalizeStyles(e) {
    let t = [];
    if (Array.isArray(e)) {
      let i = new Set(e.flat(1 / 0).reverse());
      for (let n of i) t.unshift(de(n));
    } else e !== void 0 && t.push(de(e));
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
    return Le(e, this.constructor.elementStyles), e;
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
    let i = this.constructor.elementProperties.get(e), n = this.constructor._$Eu(e, i);
    if (n !== void 0 && i.reflect === !0) {
      let o = (i.converter?.toAttribute !== void 0 ? i.converter : _e).toAttribute(t, i.type);
      this._$Em = e, o == null ? this.removeAttribute(n) : this.setAttribute(n, o), this._$Em = null;
    }
  }
  _$AK(e, t) {
    let i = this.constructor, n = i._$Eh.get(e);
    if (n !== void 0 && this._$Em !== n) {
      let o = i.getPropertyOptions(n), a = typeof o.converter == "function" ? { fromAttribute: o.converter } : o.converter?.fromAttribute !== void 0 ? o.converter : _e;
      this._$Em = n;
      let s = a.fromAttribute(t, o.type);
      this[n] = s ?? this._$Ej?.get(n) ?? s, this._$Em = null;
    }
  }
  requestUpdate(e, t, i, n = !1, o) {
    if (e !== void 0) {
      let a = this.constructor;
      if (n === !1 && (o = this[e]), i ??= a.getPropertyOptions(e), !((i.hasChanged ?? Be)(o, t) || i.useDefault && i.reflect && o === this._$Ej?.get(e) && !this.hasAttribute(a._$Eu(e, i)))) return;
      this.C(e, t, i);
    }
    this.isUpdatePending === !1 && (this._$ES = this._$EP());
  }
  C(e, t, { useDefault: i, reflect: n, wrapped: o }, a) {
    i && !(this._$Ej ??= /* @__PURE__ */ new Map()).has(e) && (this._$Ej.set(e, a ?? t ?? this[e]), o !== !0 || a !== void 0) || (this._$AL.has(e) || (this.hasUpdated || i || (t = void 0), this._$AL.set(e, t)), n === !0 && this._$Em !== e && (this._$Eq ??= /* @__PURE__ */ new Set()).add(e));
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
        for (let [n, o] of this._$Ep) this[n] = o;
        this._$Ep = void 0;
      }
      let i = this.constructor.elementProperties;
      if (i.size > 0) for (let [n, o] of i) {
        let { wrapped: a } = o, s = this[n];
        a !== !0 || this._$AL.has(n) || s === void 0 || this.C(n, void 0, o, s);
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
$.elementStyles = [], $.shadowRootOptions = { mode: "open" }, $[H("elementProperties")] = /* @__PURE__ */ new Map(), $[H("finalized")] = /* @__PURE__ */ new Map(), Vt?.({ ReactiveElement: $ }), (Z.reactiveElementVersions ??= []).push("2.1.2");

// node_modules/lit-html/lit-html.js
var ve = globalThis, Ve = (r) => r, Y = ve.trustedTypes, Qe = Y ? Y.createPolicy("lit-html", { createHTML: (r) => r }) : void 0, et = "$lit$", k = `lit$${Math.random().toFixed(9).slice(2)}$`, tt = "?" + k, Qt = `<${tt}>`, j = document, T = () => j.createComment(""), F = (r) => r === null || typeof r != "object" && typeof r != "function", be = Array.isArray, Kt = (r) => be(r) || typeof r?.[Symbol.iterator] == "function", ue = `[ \t\n\f\r]`, N = /<(?:(!--|\/[^a-zA-Z])|(\/?[a-zA-Z][^>\s]*)|(\/?$))/g, Ke = /-->/g, Je = />/g, A = RegExp(`>|${ue}(?:([^\\s"'>=/]+)(${ue}*=${ue}*(?:[^ \t\n\f\r"'\`<>=]|("|')|))|$)`, "g"), Ze = /'/g, Ye = /"/g, it = /^(?:script|style|textarea|title)$/i, ye = (r) => (e, ...t) => ({ _$litType$: r, strings: e, values: t }), l = ye(1), hi = ye(2), pi = ye(3), E = Symbol.for("lit-noChange"), m = Symbol.for("lit-nothing"), Xe = /* @__PURE__ */ new WeakMap(), x = j.createTreeWalker(j, 129);
function ot(r, e) {
  if (!be(r) || !r.hasOwnProperty("raw")) throw Error("invalid template strings array");
  return Qe !== void 0 ? Qe.createHTML(e) : e;
}
var Jt = (r, e) => {
  let t = r.length - 1, i = [], n, o = e === 2 ? "<svg>" : e === 3 ? "<math>" : "", a = N;
  for (let s = 0; s < t; s++) {
    let c = r[s], _, u, d = -1, h = 0;
    for (; h < c.length && (a.lastIndex = h, u = a.exec(c), u !== null); ) h = a.lastIndex, a === N ? u[1] === "!--" ? a = Ke : u[1] !== void 0 ? a = Je : u[2] !== void 0 ? (it.test(u[2]) && (n = RegExp("</" + u[2], "g")), a = A) : u[3] !== void 0 && (a = A) : a === A ? u[0] === ">" ? (a = n ?? N, d = -1) : u[1] === void 0 ? d = -2 : (d = a.lastIndex - u[2].length, _ = u[1], a = u[3] === void 0 ? A : u[3] === '"' ? Ye : Ze) : a === Ye || a === Ze ? a = A : a === Ke || a === Je ? a = N : (a = A, n = void 0);
    let p = a === A && r[s + 1].startsWith("/>") ? " " : "";
    o += a === N ? c + Qt : d >= 0 ? (i.push(_), c.slice(0, d) + et + c.slice(d) + k + p) : c + k + (d === -2 ? s : p);
  }
  return [ot(r, o + (r[t] || "<?>") + (e === 2 ? "</svg>" : e === 3 ? "</math>" : "")), i];
}, M = class r {
  constructor({ strings: e, _$litType$: t }, i) {
    let n;
    this.parts = [];
    let o = 0, a = 0, s = e.length - 1, c = this.parts, [_, u] = Jt(e, t);
    if (this.el = r.createElement(_, i), x.currentNode = this.el.content, t === 2 || t === 3) {
      let d = this.el.content.firstChild;
      d.replaceWith(...d.childNodes);
    }
    for (; (n = x.nextNode()) !== null && c.length < s; ) {
      if (n.nodeType === 1) {
        if (n.hasAttributes()) for (let d of n.getAttributeNames()) if (d.endsWith(et)) {
          let h = u[a++], p = n.getAttribute(d).split(k), f = /([.?@])?(.*)/.exec(h);
          c.push({ type: 1, index: o, name: f[2], strings: p, ctor: f[1] === "." ? pe : f[1] === "?" ? fe : f[1] === "@" ? me : P }), n.removeAttribute(d);
        } else d.startsWith(k) && (c.push({ type: 6, index: o }), n.removeAttribute(d));
        if (it.test(n.tagName)) {
          let d = n.textContent.split(k), h = d.length - 1;
          if (h > 0) {
            n.textContent = Y ? Y.emptyScript : "";
            for (let p = 0; p < h; p++) n.append(d[p], T()), x.nextNode(), c.push({ type: 2, index: ++o });
            n.append(d[h], T());
          }
        }
      } else if (n.nodeType === 8) if (n.data === tt) c.push({ type: 2, index: o });
      else {
        let d = -1;
        for (; (d = n.data.indexOf(k, d + 1)) !== -1; ) c.push({ type: 7, index: o }), d += k.length - 1;
      }
      o++;
    }
  }
  static createElement(e, t) {
    let i = j.createElement("template");
    return i.innerHTML = e, i;
  }
};
function D(r, e, t = r, i) {
  if (e === E) return e;
  let n = i !== void 0 ? t._$Co?.[i] : t._$Cl, o = F(e) ? void 0 : e._$litDirective$;
  return n?.constructor !== o && (n?._$AO?.(!1), o === void 0 ? n = void 0 : (n = new o(r), n._$AT(r, t, i)), i !== void 0 ? (t._$Co ??= [])[i] = n : t._$Cl = n), n !== void 0 && (e = D(r, n._$AS(r, e.values), n, i)), e;
}
var he = class {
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
    let { el: { content: t }, parts: i } = this._$AD, n = (e?.creationScope ?? j).importNode(t, !0);
    x.currentNode = n;
    let o = x.nextNode(), a = 0, s = 0, c = i[0];
    for (; c !== void 0; ) {
      if (a === c.index) {
        let _;
        c.type === 2 ? _ = new L(o, o.nextSibling, this, e) : c.type === 1 ? _ = new c.ctor(o, c.name, c.strings, this, e) : c.type === 6 && (_ = new ge(o, this, e)), this._$AV.push(_), c = i[++s];
      }
      a !== c?.index && (o = x.nextNode(), a++);
    }
    return x.currentNode = j, n;
  }
  p(e) {
    let t = 0;
    for (let i of this._$AV) i !== void 0 && (i.strings !== void 0 ? (i._$AI(e, i, t), t += i.strings.length - 2) : i._$AI(e[t])), t++;
  }
}, L = class r {
  get _$AU() {
    return this._$AM?._$AU ?? this._$Cv;
  }
  constructor(e, t, i, n) {
    this.type = 2, this._$AH = m, this._$AN = void 0, this._$AA = e, this._$AB = t, this._$AM = i, this.options = n, this._$Cv = n?.isConnected ?? !0;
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
    e = D(this, e, t), F(e) ? e === m || e == null || e === "" ? (this._$AH !== m && this._$AR(), this._$AH = m) : e !== this._$AH && e !== E && this._(e) : e._$litType$ !== void 0 ? this.$(e) : e.nodeType !== void 0 ? this.T(e) : Kt(e) ? this.k(e) : this._(e);
  }
  O(e) {
    return this._$AA.parentNode.insertBefore(e, this._$AB);
  }
  T(e) {
    this._$AH !== e && (this._$AR(), this._$AH = this.O(e));
  }
  _(e) {
    this._$AH !== m && F(this._$AH) ? this._$AA.nextSibling.data = e : this.T(j.createTextNode(e)), this._$AH = e;
  }
  $(e) {
    let { values: t, _$litType$: i } = e, n = typeof i == "number" ? this._$AC(e) : (i.el === void 0 && (i.el = M.createElement(ot(i.h, i.h[0]), this.options)), i);
    if (this._$AH?._$AD === n) this._$AH.p(t);
    else {
      let o = new he(n, this), a = o.u(this.options);
      o.p(t), this.T(a), this._$AH = o;
    }
  }
  _$AC(e) {
    let t = Xe.get(e.strings);
    return t === void 0 && Xe.set(e.strings, t = new M(e)), t;
  }
  k(e) {
    be(this._$AH) || (this._$AH = [], this._$AR());
    let t = this._$AH, i, n = 0;
    for (let o of e) n === t.length ? t.push(i = new r(this.O(T()), this.O(T()), this, this.options)) : i = t[n], i._$AI(o), n++;
    n < t.length && (this._$AR(i && i._$AB.nextSibling, n), t.length = n);
  }
  _$AR(e = this._$AA.nextSibling, t) {
    for (this._$AP?.(!1, !0, t); e !== this._$AB; ) {
      let i = Ve(e).nextSibling;
      Ve(e).remove(), e = i;
    }
  }
  setConnected(e) {
    this._$AM === void 0 && (this._$Cv = e, this._$AP?.(e));
  }
}, P = class {
  get tagName() {
    return this.element.tagName;
  }
  get _$AU() {
    return this._$AM._$AU;
  }
  constructor(e, t, i, n, o) {
    this.type = 1, this._$AH = m, this._$AN = void 0, this.element = e, this.name = t, this._$AM = n, this.options = o, i.length > 2 || i[0] !== "" || i[1] !== "" ? (this._$AH = Array(i.length - 1).fill(new String()), this.strings = i) : this._$AH = m;
  }
  _$AI(e, t = this, i, n) {
    let o = this.strings, a = !1;
    if (o === void 0) e = D(this, e, t, 0), a = !F(e) || e !== this._$AH && e !== E, a && (this._$AH = e);
    else {
      let s = e, c, _;
      for (e = o[0], c = 0; c < o.length - 1; c++) _ = D(this, s[i + c], t, c), _ === E && (_ = this._$AH[c]), a ||= !F(_) || _ !== this._$AH[c], _ === m ? e = m : e !== m && (e += (_ ?? "") + o[c + 1]), this._$AH[c] = _;
    }
    a && !n && this.j(e);
  }
  j(e) {
    e === m ? this.element.removeAttribute(this.name) : this.element.setAttribute(this.name, e ?? "");
  }
}, pe = class extends P {
  constructor() {
    super(...arguments), this.type = 3;
  }
  j(e) {
    this.element[this.name] = e === m ? void 0 : e;
  }
}, fe = class extends P {
  constructor() {
    super(...arguments), this.type = 4;
  }
  j(e) {
    this.element.toggleAttribute(this.name, !!e && e !== m);
  }
}, me = class extends P {
  constructor(e, t, i, n, o) {
    super(e, t, i, n, o), this.type = 5;
  }
  _$AI(e, t = this) {
    if ((e = D(this, e, t, 0) ?? m) === E) return;
    let i = this._$AH, n = e === m && i !== m || e.capture !== i.capture || e.once !== i.once || e.passive !== i.passive, o = e !== m && (i === m || n);
    n && this.element.removeEventListener(this.name, this, i), o && this.element.addEventListener(this.name, this, e), this._$AH = e;
  }
  handleEvent(e) {
    typeof this._$AH == "function" ? this._$AH.call(this.options?.host ?? this.element, e) : this._$AH.handleEvent(e);
  }
}, ge = class {
  constructor(e, t, i) {
    this.element = e, this.type = 6, this._$AN = void 0, this._$AM = t, this.options = i;
  }
  get _$AU() {
    return this._$AM._$AU;
  }
  _$AI(e) {
    D(this, e);
  }
};
var Zt = ve.litHtmlPolyfillSupport;
Zt?.(M, L), (ve.litHtmlVersions ??= []).push("3.3.3");
var nt = (r, e, t) => {
  let i = t?.renderBefore ?? e, n = i._$litPart$;
  if (n === void 0) {
    let o = t?.renderBefore ?? null;
    i._$litPart$ = n = new L(e.insertBefore(T(), o), o, void 0, t ?? {});
  }
  return n._$AI(r), n;
};

// node_modules/lit-element/lit-element.js
var $e = globalThis, S = class extends $ {
  constructor() {
    super(...arguments), this.renderOptions = { host: this }, this._$Do = void 0;
  }
  createRenderRoot() {
    let e = super.createRenderRoot();
    return this.renderOptions.renderBefore ??= e.firstChild, e;
  }
  update(e) {
    let t = this.render();
    this.hasUpdated || (this.renderOptions.isConnected = this.isConnected), super.update(e), this._$Do = nt(t, this.renderRoot, this.renderOptions);
  }
  connectedCallback() {
    super.connectedCallback(), this._$Do?.setConnected(!0);
  }
  disconnectedCallback() {
    super.disconnectedCallback(), this._$Do?.setConnected(!1);
  }
  render() {
    return E;
  }
};
S._$litElement$ = !0, S.finalized = !0, $e.litElementHydrateSupport?.({ LitElement: S });
var Yt = $e.litElementPolyfillSupport;
Yt?.({ LitElement: S });
($e.litElementVersions ??= []).push("4.2.2");

// frontend/locales/en.json
var X = {
  panel_title: "Heima",
  overview: "Overview",
  house: "House",
  devices: "Devices",
  people: "People",
  automations: "Automations",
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
  "variant.where.zone.help": "Locate this definition in one zone."
};

// frontend/locales/it.json
var rt = {
  panel_title: "Heima",
  overview: "Panoramica",
  house: "Casa",
  devices: "Dispositivi",
  people: "Persone",
  automations: "Automazioni",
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
  "variant.where.zone.help": "Colloca questa definizione in una zona."
};

// frontend/src/addresses.js
var C = Object.freeze({
  overview: {},
  todo: {},
  house: { room: !0, opening: !0, zone: !0, map: !1 },
  devices: { sensor: !0, actuator: !0, fusion_rule: !0 },
  people: { person: !0, consent_authority: !1 },
  automations: { reaction: !0, proposal: !0, guard_profile: !0 },
  system: { info: !1 }
}), at = Object.freeze(Object.keys(C).filter((r) => r !== "todo"));
function ee(r) {
  let e;
  try {
    e = new URL(r, "http://heima.local");
  } catch {
    return { section: "overview" };
  }
  let t = e.pathname.split("/").filter(Boolean);
  if (t[0] !== "heima" || t.length > 4 || !Object.hasOwn(C, t[1])) return { section: "overview" };
  let i = t[1];
  if (t.length === 2) return { section: i };
  let n = t[2];
  if (!Object.hasOwn(C[i], n)) return { section: "overview" };
  if (t.length === 3) return { section: i, type: n };
  if (!C[i][n]) return { section: "overview" };
  let o;
  try {
    o = decodeURIComponent(t[3]);
  } catch {
    return { section: "overview" };
  }
  return o ? { section: i, type: n, id: o } : { section: "overview" };
}
function st(r, e, t) {
  return Object.hasOwn(C, r) ? e === void 0 ? `/heima/${r}` : Object.hasOwn(C[r], e) ? t === void 0 ? `/heima/${r}/${e}` : !C[r][e] || !t ? "/heima/overview" : `/heima/${r}/${e}/${encodeURIComponent(t)}` : "/heima/overview" : "/heima/overview";
}

// frontend/src/state.js
function lt(r, e) {
  return e ? r.composed_generation_id === null ? "unconfigured" : "ready" : "unreachable";
}
function ct(r, e, t, i) {
  return r === "error" ? e.includes("administrator") ? "health_error_admin" : "health_error_public" : t && i && t !== i ? "panel_outdated" : r === "degraded" && e.includes("administrator") ? "health_degraded" : null;
}
function dt(r) {
  let e = Object.entries(r?.entities || {}).find(
    ([, i]) => i.platform === "heima" && i.translation_key === "health"
  ), t = e?.[1].entity_id || e?.[0];
  return t ? r?.states?.[t]?.state : void 0;
}

// frontend/src/forms.js
var ke = Object.freeze({
  house: ["room", "zone"],
  devices: ["sensor", "actuator", "fusion_rule"],
  people: ["person"],
  automations: ["guard_profile", "reaction"]
}), _t = Object.freeze({
  room: "room_id",
  zone: "zone_id",
  sensor: "sensor_id",
  actuator: "actuator_id",
  fusion_rule: "fusion_id",
  person: "ha_person_id"
}), ti = Object.freeze([
  "physical_evidence_admission",
  "physical_evidence_vacancy",
  "correlation_group"
]), Se = Object.freeze([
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
function Ae(r) {
  return r === "reaction" || r === "guard_profile" ? "layer5" : "layer2";
}
var we = "numeric.hysteresis_condition.v1", ii = "physical_evidence.weighted_evidence", Ri = Object.freeze({ sensor: ["numeric"], fusion_rule: ["hysteresis"] });
function te(r) {
  if (r.default !== null && r.default !== void 0) {
    let e = structuredClone(r.default);
    if (r.widget === "list" && r.length !== null && r.length !== void 0) {
      for (; e.length < r.length; ) e.push(G(r.item_fields || []));
      e.length = r.length;
    }
    return e;
  }
  if (r.widget === "object") return Object.fromEntries((r.item_fields || []).filter((e) => e.field_path).map((e) => [e.field_path.slice(1), te(e)]));
  if (r.widget === "list") {
    let e = Array.isArray(r.default) ? structuredClone(r.default) : [];
    if (r.length !== null && r.length !== void 0) {
      for (; e.length < r.length; ) e.push(G(r.item_fields || []));
      e.length = r.length;
    }
    return e;
  }
  return r.widget === "map" ? {} : r.widget === "text" ? r.required_decision ? "" : null : r.default ?? null;
}
function oe(r) {
  return Object.fromEntries(r.fields.map((e) => [e.field_path.slice(1), te(e)]));
}
function G(r) {
  let e = r.find((t) => t.field_path === "");
  return e ? te(e) : Object.fromEntries(r.map((t) => [t.field_path.slice(1), te(t)]));
}
function xe(r, e) {
  return (r.variants || []).find((t) => Object.keys(t.match || {}).length ? Object.entries(t.match).every(([i, n]) => (i.startsWith("/") ? i.slice(1).split("/").reduce((a, s) => a?.[s.replaceAll("~1", "/").replaceAll("~0", "~")], e) : e?.[i]) === n) : t.variant === "null" ? e === null : e == null ? !1 : t.widget === "object" || t.widget === "duration" ? typeof e == "object" && !Array.isArray(e) : t.widget === "list" ? Array.isArray(e) : t.widget === "text" ? typeof e == "string" : t.widget === "number" ? typeof e == "number" : t.widget === "boolean" ? typeof e == "boolean" : !1) || null;
}
function z(r) {
  return Array.isArray(r) ? `[${r.map(z).join(",")}]` : r !== null && typeof r == "object" ? `{${Object.keys(r).sort().map((e) => `${JSON.stringify(e)}:${z(r[e])}`).join(",")}}` : JSON.stringify(r);
}
function ut(r, e, t = {}, i = []) {
  let n = [...r.choices || []], o = [...r.choice_values || []], a = (c, _ = null) => {
    n.includes(c) || (n.push(c), r.choice_values && o.push(_));
  };
  if (r.reference === "state_producer")
    for (let c of i.filter((_) => _.operation === "add" && ["sensor", "fusion_rule"].includes(_.object_kind))) {
      let _ = c.payload || {}, u = c.object_kind === "sensor" ? _.fact_type : _.produces;
      if (u) {
        if (!r.choice_values) a(u);
        else if (_.where) {
          let d = { fact_type: u, where: _.where, previous_cycle: !1 };
          a(z(d), {
            "/fact_type": u,
            "/where": _.where,
            "/previous_cycle": !1
          });
        }
      }
    }
  else if (r.reference)
    for (let c of i.filter((_) => _.operation === "add" && _.object_kind === r.reference))
      a(c.object_id);
  let s = r.choice_values ? e == null ? "" : z(e) : e;
  return s != null && s !== "" && a(s, r.choice_values ? {
    "/fact_type": e.fact_type,
    "/where": e.where,
    "/previous_cycle": e.previous_cycle
  } : null), { choices: n, values: o, selected: s ?? "" };
}
function je(r, e, t, i) {
  return r?.scope === "casa" ? t("scope.casa") : r?.scope === "room" ? e("room", r.room_id) : r?.scope === "zone" ? e("zone", r.zone_id) : r?.scope === "rooms" ? new Intl.ListFormat(i).format(
    (r.room_ids || []).map((n) => e("room", n))
  ) : "";
}
function O(r, e, t, i, n, o, a) {
  if (r.reference === "state_producer") {
    if (!r.choice_values) return e;
    let c = JSON.parse(e), _ = je(
      c.where,
      (u, d) => oi(u, d, i, n),
      o,
      a
    );
    return [c.fact_type, _, c.previous_cycle ? o("choice.previous_cycle.true") : ""].filter(Boolean).join(" \xB7 ");
  }
  let s = [...i[r.reference] || [], ...n.filter((c) => c.operation === "add" && c.object_kind === r.reference).map((c) => ({ object_id: c.object_id, definition: c.payload }))].find((c) => c.object_id === e);
  return s ? s.definition?.display_name || e : o(`choice.${t}.${e}`);
}
function oi(r, e, t, i) {
  return O({ reference: r }, e, "", t, i, () => e, "en");
}
function ni(r) {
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
function ht(r) {
  if (r.bindings.some((t) => t.capability.capability_id === "ambient_dark")) return r;
  let e = structuredClone(r);
  return e.bindings.unshift(ni(e.subject)), e;
}
function pt(r) {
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
function ie(r, e, t = null) {
  let i = { scope: "room", room_id: "", zone_id: null, room_ids: null }, n = {
    kind: "mapping_interpretation",
    mapping: { on: !0, off: !1 },
    default: { kind: "no_default" }
  };
  if (r === "sensor" && t === "numeric") {
    let o = ie(r);
    return o.interpretation = { kind: "numeric_interpretation" }, o.unit = "lx", o.unit_contract = {
      source_unit: "lx",
      canonical_unit: "lx",
      source_unit_authority: "ha_state_metadata",
      conversion_ref: null
    }, o.physical_evidence_admission = null, o.physical_evidence_vacancy = null, o.recovery_observation = "none", o;
  }
  if (r === "fusion_rule" && t === "hysteresis") {
    let o = ie(r);
    return o.inputs.push({ fact_type: o.produces, where: structuredClone(o.where), previous_cycle: !0 }), o.produces = "occupancy.physical", o.inputs[1].fact_type = o.produces, o.strategy = {
      kind: "formula_strategy",
      formula_id: we,
      configuration: { source_unit: "lx", direction: "below", entry_threshold: 20, exit_threshold: 40 }
    }, o;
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
        interpretation: n,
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
        strategy: { kind: "formula_strategy", formula_id: ii, configuration: {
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
var ri = Object.freeze([
  "reaction_id",
  "guard_profile_id",
  "reaction_descriptor_id",
  "reaction_descriptor_version"
]);
function q(r, e = null, t = null) {
  if (Array.isArray(t) && !t.some((n) => r === n || r.startsWith(`${n}/`))) return !0;
  let i = r.slice(r.lastIndexOf("/") + 1);
  return r === `/${i}` && ri.includes(i) ? !0 : r === "/display_name" && e === "reaction";
}
function ft(r, e) {
  let t = e?.stability;
  if (r !== "fusion_rule" || t?.kind !== "stability") return e;
  let i = structuredClone(e);
  for (let n of ["to_true", "to_false", "unavailable_grace"])
    typeof t[n] == "number" && (i.stability[n] = { seconds: t[n] });
  return i;
}
function B(r, e, t) {
  return {
    owner_layer: Ae(r),
    object_kind: r,
    object_id: e,
    operation: "add",
    expected_fingerprint: null,
    payload: ft(r, t)
  };
}
function g(r) {
  return Array.isArray(r) ? r.map(g) : r === null || typeof r != "object" ? r : Object.hasOwn(r, "$fields") ? g(r.$fields) : Object.hasOwn(r, "$map") ? Object.fromEntries(
    r.$map.map(([e, t]) => [e, g(t)])
  ) : Object.hasOwn(r, "$set") ? r.$set.map(g) : r.$type === "PreparedPayload" ? g(r.value) : Object.fromEntries(Object.entries(r).map(([e, t]) => [e, g(t)]));
}
function mt(r, e) {
  if (Ae(r) === "layer2" || r === "reaction" || r === "guard_profile") return g(e);
  let t = e?.$fields || e, i = g(t);
  return r === "room" || r === "person" ? i : r === "sensor" && i.sensor_input.unit_contract ? {
    sensor_id: i.sensor_input.read.sensor_id,
    entity_id: i.sensor_input.read.binding.entity_id,
    where: { scope: i.where.scope, room_id: i.where.room_id },
    fact_type: i.fact_type,
    unit: i.sensor_input.unit_contract.canonical_unit
  } : r === "fusion_rule" && i.strategy.formula_id === we ? {
    fusion_id: i.fusion_id,
    formula_id: we,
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
    inputs: i.inputs.map((n) => ({
      fact_type: n.fact_type,
      where: { scope: n.where.scope, room_id: n.where.room_id }
    })),
    configuration: i.strategy.configuration,
    where: { scope: i.where.scope, room_id: i.where.room_id },
    stability: Object.fromEntries(["to_true", "to_false", "unavailable_grace"].map((n) => [n, i.stability[n]?.seconds ?? null]))
  } : null;
}
function R(r, e, t = null) {
  return {
    owner_layer: Ae(r.object_kind),
    object_kind: r.object_kind,
    object_id: r.object_id,
    operation: e,
    expected_fingerprint: r.fingerprint,
    payload: e === "remove" ? null : ft(r.object_kind, t)
  };
}
function ne(r, e) {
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
function I(r, e, t = "") {
  return _t[r] ? e[_t[r]] : r === "reaction" ? e.reaction_id : r === "guard_profile" ? e.guard_profile_id : t;
}
function w(r, e, t) {
  let i = structuredClone(r);
  if (e === "/hold_duration" && i.hold_duration === null)
    return i.hold_duration = t === "" ? null : { seconds: Number(t) }, i;
  if (e === "/interpretation/default") {
    let c = i.interpretation.default;
    return i.interpretation.default = t === "no_default" ? { kind: "no_default" } : t === "boolean_default" ? !1 : t === "string_default" ? "" : typeof c == "boolean" ? t === !0 || t === "true" : t, i;
  }
  if (e === "/stability/kind" && i.stability === null)
    return i.stability = t === "window" ? { kind: "window", seconds: 1 } : { kind: "stability", to_true: null, to_false: null, unavailable_grace: null }, i;
  let n = e.slice(1).split("/").map((c) => c.replaceAll("~1", "/").replaceAll("~0", "~")), o = i;
  for (let c of n.slice(0, -1)) o = o[c];
  let a = n.at(-1), s = o[a];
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
      let u = _ === "/interpretation/default" ? i.interpretation : i;
      return _ === "/interpretation/default" ? u.default = structuredClone(c[_][t]) : _ === "/stability" && i.stability === null ? i.stability = structuredClone(c[_][t]) : u[a === "kind" ? _.split("/").at(-1) : a] = structuredClone(c[_][t]), i;
    }
  }
  if (o[a] = t === "" && ti.includes(a) ? null : typeof s == "boolean" ? t === "true" : typeof s == "number" ? t === "" ? null : Number(t) : s === null ? t === "" ? null : Se.includes(a) || e.startsWith("/strategy/configuration/weights/") ? Number(t) : t : t, a === "scope" && Object.hasOwn(o, "room_id") && (t === "casa" ? o.room_id = null : t === "room" && o.room_id === null && (o.room_id = "")), n[0] === "subject" && i.canonical_descriptor_configuration?.trigger && (i.canonical_descriptor_configuration.trigger.where = structuredClone(i.subject)), e === "/canonical_descriptor_configuration/timing_path_id") {
    let c = i.canonical_descriptor_configuration;
    t ? (c.minimum_delay_seconds ??= null, c.seed_delay_seconds ??= null, c.trigger.from_value = "present", c.trigger.to_value = "absent") : (c.timing_path_id = null, delete c.minimum_delay_seconds, delete c.seed_delay_seconds, c.maximum_delay_seconds = null);
  }
  return i;
}
function v(r, e) {
  let t = (i) => [i.owner_layer, i.object_kind, i.object_id].join("\0");
  return [...r.filter((i) => t(i) !== t(e)), e].sort((i, n) => t(i) < t(n) ? -1 : t(i) > t(n) ? 1 : 0);
}
function b(r, e) {
  return { base_composed_generation_id: r, edits: e };
}
function Ee(r) {
  let e = r[0]?.composed_generation_id;
  if (e === void 0 || r.some((t) => t.composed_generation_id !== e))
    throw new Error("Inconsistent object query generation");
  return e;
}
function re(r, e) {
  return r.object_kind !== e.kind || r.object_id !== e.id;
}
function gt(r, e, t) {
  return r.filter((i) => !re(i, t) && i.field_path === e);
}
function W(r, e = "", t = /* @__PURE__ */ new Set()) {
  for (let [i, n] of Object.entries(r)) {
    let o = `${e}/${i}`;
    t.add(o), !(i === "canonical_envelope" || n === null || typeof n != "object") && (Array.isArray(n) ? n.forEach((a, s) => {
      t.add(`${o}/${s}`), a !== null && typeof a == "object" && W(a, `${o}/${s}`, t);
    }) : W(n, o, t));
  }
  return t;
}
function ae(r, e, t) {
  let i = W(e);
  return r.filter((n) => re(n, t) || n.field_path === null || !i.has(n.field_path));
}

// frontend/src/change-set.js
function vt(r) {
  return r.length > 0;
}
function Ce(r) {
  return !!r?.impact && r.errors.length === 0;
}
function bt(r) {
  return r.impact.entries.length ? r.impact_fingerprint : null;
}
function yt(r, e = globalThis.crypto) {
  return r || (e.randomUUID ? e.randomUUID() : Array.from(e.getRandomValues(new Uint8Array(16)), (t) => t.toString(16).padStart(2, "0")).join(""));
}
function $t(r, e) {
  let t = [];
  return { edits: r.map((n) => {
    let o = (e[n.object_kind] || []).find(
      (a) => a.object_id === n.object_id
    );
    return n.operation === "add" ? (o && t.push({ edit: n, current: o }), n) : ((!o || o.fingerprint !== n.expected_fingerprint) && t.push({ edit: n, current: o || null }), n);
  }), conflicts: t };
}
function wt(r, e) {
  return r.filter((t) => !(t.owner_layer === e.owner_layer && t.object_kind === e.object_kind && t.object_id === e.object_id));
}
function kt(r, e) {
  let t = new Set((e || []).map((i) => i.object_id));
  return [...new Set((r || []).filter((i) => i.layer === "layer5" && i.classification === "breaking" && t.has(i.consumer_id)).map((i) => i.consumer_id))];
}

// frontend/src/governance.js
function ze(r, e, t) {
  let i = new Set(r.person_ids.filter((o) => !e.includes(o))), n = r.current_grants.filter((o) => i.has(o.granted_by_person_id));
  return n.some((o) => !t[`${o.reaction_id}\0${o.granted_by}`]) ? null : n.map((o) => ({
    reaction_id: o.reaction_id,
    granted_by: o.granted_by,
    disposition: t[`${o.reaction_id}\0${o.granted_by}`]
  }));
}
function Re(r, e, t, i, n, o) {
  let a = { operation_id: o, correlation_id: o };
  return r === "stage_authority" ? {
    type: "heima/v3/consent_authority/stage",
    ...a,
    expected_authority_generation_id: t.authority_generation_id,
    person_ids: i,
    dispositions: n
  } : {
    type: `heima/v3/reactions/${r === "grant" || r === "revoke" ? "set_consent" : r === "disable" ? "disable" : "promote"}`,
    ...a,
    reaction_id: e.reaction_id,
    expected_configuration_generation_id: e.configuration_generation_id,
    expected_authority_transition_id: e.authority_transition_id,
    ...r === "grant" || r === "revoke" ? { household_consent: r === "grant" } : {}
  };
}
function St(r) {
  return r.mode === "notification_only" && !!r.configuration_generation_id;
}
function At(r) {
  return !!r.configuration_generation_id && (r.mode === "automatic" || r.mode === "authorized_awaiting_household_consent");
}
function xt(r) {
  return !!r.configuration_generation_id && r.authority_transition_id != null;
}
function jt(r) {
  return {
    automatic: "on",
    notification_only: "held",
    authorized_awaiting_household_consent: "held",
    configuration_invalid: "bad"
  }[r] || "off";
}

// frontend/src/setup.js
var Ie = Object.freeze(["house", "devices", "people", "automations"]);
function Et(r) {
  return (r.room || []).length ? ["sensor", "actuator", "fusion_rule"].some((e) => (r[e] || []).length) ? (r.person || []).length ? (r.reaction || []).length ? null : "automations" : "people" : "devices" : "house";
}

// frontend/src/suggestions.js
function ai(r) {
  return r.object_kind === "room" || r.object_kind === "zone" ? "house" : r.object_kind === "person" ? "people" : "devices";
}
function Ct(r, e, t = /* @__PURE__ */ new Set()) {
  let i = r.filter((a) => ai(a) === e), n = /* @__PURE__ */ new Map(), o = (a, s) => {
    n.has(a) || n.set(a, /* @__PURE__ */ new Map()), n.get(a).set(`${s.key.source}\0${s.key.source_id}`, s);
  };
  for (let a of i) {
    let s = a.key.source === "actuator_entity" && a.grouping_key ? `actuator:${a.grouping_key}` : a.key.source === "device_sibling" && a.device_id ? `device:${a.device_id}` : a.suggested_location?.room_id ? `room:${a.suggested_location.room_id}:${a.object_kind}` : a.object_kind === "room" && a.key.source === "ha_area" ? "rooms:areas" : `single:${a.key.source}:${a.key.source_id}`;
    o(s, a), e === "devices" && a.device_id && t.has(a.device_id) && o(`device:${a.device_id}`, a);
  }
  return [...n.entries()].map(([a, s]) => ({ key: a, items: [...s.values()] }));
}
function se(r, e) {
  return r.some((t) => t === e || t === "/" || e.startsWith(`${t}/`) || t.startsWith(`${e}/`));
}
function De(r) {
  return structuredClone(r.definition);
}
function zt(r, e) {
  let t = {
    room: "room_id",
    zone: "zone_id",
    sensor: "sensor_id",
    actuator: "actuator_id",
    person: "ha_person_id"
  }, i = r.definition[t[r.object_kind]];
  return e.some((n) => n.object_kind === r.object_kind && (n.object_id === i || r.object_kind === "actuator" && n.payload?.entity_id === r.definition.entity_id || r.object_kind === "sensor" && JSON.stringify(n.payload?.binding) === JSON.stringify(r.definition.binding)));
}
function V(r, e) {
  if (!e.has(r))
    return e.add(r), r;
  let t = 2;
  for (; e.has(`${r}_${t}`); ) t += 1;
  let i = `${r}_${t}`;
  return e.add(i), i;
}
function Pe(r, e, t, i = !1, n = !1) {
  let o = e.where?.room_id, a = e.where?.scope;
  if (i) return e;
  let s = structuredClone(e);
  if (r.object_kind === "actuator" && o) {
    let c = r.definition.channels?.[0]?.channel_kind;
    c && (s.actuator_id = V(`${o}_${c}`, t));
  } else if (r.object_kind === "sensor") {
    let c = r.template_id?.startsWith("layer2.environmental."), _ = c ? r.template_id.split(".").at(-1) : r.definition.fact_type?.split(".")[2];
    if (!_) return s;
    if (o || c && a === "casa") {
      let u = V(o ? `${o}_${_}` : `outdoor_${_}`, t);
      s.sensor_id = u, n || (s.fact_type = c ? `${o ? "room_signal" : "external"}.${_}.${u}` : `occupancy.evidence.${_}.${u}`), !c && r.definition.correlation_group?.startsWith("sensor:") && (s.correlation_group = `sensor:${u}`);
    }
  }
  return s;
}
function Rt(r, e, t = /* @__PURE__ */ new Set()) {
  let i = new Set(t);
  return r.map((n) => {
    let o = De(n);
    if (o.where = structuredClone(e.where), o.hold_duration = structuredClone(e.hold_duration), o.channels = structuredClone(e.channels), o.where?.room_id !== n.definition.where?.room_id) {
      let a = o.channels?.[0]?.channel_kind || n.definition.channels?.[0]?.channel_kind;
      a && o.where?.room_id && (o.actuator_id = V(`${o.where.room_id}_${a}`, i));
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

// frontend/src/avatar.js
var It = "/heima_static/avatar/";
function Dt(r) {
  return { still: `${It}${r.season}_${r.state}.webp`, animated: `${It}${r.state}.gif` };
}
function Pt(r, e) {
  return e("avatar_alt", { state: e(`avatar_state.${r.state}`), season: e(`avatar_season.${r.season}`) });
}

// frontend/src/groups.js
function Oe(r) {
  let e = [], t = /* @__PURE__ */ new Map();
  for (let i of r) {
    if (i.group_key == null) {
      e.push({ key: null, label: null, members: [i] });
      continue;
    }
    let n = t.get(i.group_key);
    n || (n = { key: i.group_key, label: i.group_label, members: [] }, t.set(i.group_key, n), e.push(n)), n.members.push(i);
  }
  return e;
}
function qt(r, e) {
  return r.map((t) => ({
    ...ne(t, t.definition.display_name ?? ""),
    payload: { display_name: t.definition.display_name ?? null, group_label: e || null }
  }));
}
function Ut(r, e, t, i, n = []) {
  let o = new Set(t);
  return r.canonical_descriptor_configuration.bundle.map((a, s) => {
    let c = structuredClone(r);
    return c.reaction_id = V(`${e}_${a.actuator_id}`, o), c.display_name = n[s] ?? `${r.group_label} \xB7 ${i(a.actuator_id)}`, c.canonical_descriptor_configuration.bundle = [structuredClone(a)], B("reaction", c.reaction_id, c);
  });
}
function qe(r) {
  if (!r.length) return null;
  let e = g(r[0].definition);
  if (!r.every((n) => {
    let o = g(n.definition);
    return o.reaction_descriptor_id === e.reaction_descriptor_id && o.reaction_descriptor_version === e.reaction_descriptor_version;
  })) return null;
  let t = r.find((n) => n.editable_fields == null);
  if (!t) return null;
  let i = structuredClone(g(t.definition));
  return !Array.isArray(i.canonical_descriptor_configuration?.bundle) || !i.canonical_descriptor_configuration.bundle.length ? null : (i.reaction_id = "", i.display_name = null, i.canonical_descriptor_configuration.bundle = [
    { ...structuredClone(i.canonical_descriptor_configuration.bundle[0]), actuator_id: "" }
  ], i);
}
var si = /* @__PURE__ */ new Set([
  "/reaction_id",
  "/reaction_descriptor_id",
  "/reaction_descriptor_version",
  "/display_name",
  "/group_label"
]);
function Ot(r, e) {
  return e.slice(1).split("/").map((t) => t.replaceAll("~1", "/").replaceAll("~0", "~")).reduce((t, i) => t?.[i], r);
}
function Ue(r, e = []) {
  if (!r.length) return null;
  let t = r.map((a) => {
    let s = e.find((c) => c.object_kind === "reaction" && c.object_id === a.object_id && c.operation === "replace");
    return g(s?.payload ?? a.definition);
  }), { reaction_descriptor_id: i, reaction_descriptor_version: n } = t[0];
  return t.some((a) => a.reaction_descriptor_id !== i || a.reaction_descriptor_version !== n) ? null : [...new Set(t.flatMap((a) => [...W(a)]))].filter((a) => !si.has(a) && !a.startsWith("/canonical_descriptor_configuration/bundle") && t.every((s) => {
    let c = Ot(s, a);
    return c !== void 0 && (c === null || typeof c != "object");
  })).map((a) => {
    let s = r.flatMap((u, d) => q(a, "reaction", u.editable_fields) ? [] : [d]), _ = (s.length ? s : r.map((u, d) => d)).map((u) => Ot(t[u], a));
    return {
      path: a,
      value: _[0],
      different: _.some((u) => z(u) !== z(_[0])),
      editableMemberIds: s.map((u) => r[u].object_id),
      readonlyMemberIds: r.filter((u, d) => !s.includes(d)).map((u) => u.object_id)
    };
  });
}
function Ht(r, e, t, i) {
  let n = r.filter((a) => !q(t, "reaction", a.editable_fields) && !e.some((s) => s.object_kind === "reaction" && s.object_id === a.object_id && s.operation === "remove")), o = (a) => {
    let s = e.find((_) => _.object_kind === "reaction" && _.object_id === a.object_id), c = structuredClone(s?.operation === "replace" ? s.payload : g(a.definition));
    return s?.operation === "rename" && (c.display_name = s.payload.display_name, c.group_label = s.payload.group_label), c;
  };
  return n.length ? n.map((a) => R(a, "replace", w(o(a), t, i))) : [];
}

// frontend/src/panel.js
var li = { en: X, it: rt }, He = "HEIMA_BUNDLE_ID:1f940a967d359ddd".slice(16), Nt = {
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
}, Ne = class extends S {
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
    super(), this._session = null, this._info = null, this._infoError = !1, this._reachable = !1, this._address = ee(window.location.href), this._loading = !1, this._items = {}, this._suggestions = [], this._showDismissed = !1, this._suggestionSelection = [], this._reactionItems = [], this._selected = null, this._renameName = "", this._renameGroup = "", this._groupLabels = {}, this._openGroupKey = null, this._draft = null, this._errors = [], this._dataError = !1, this._descriptors = [], this._formSchemas = {}, this._haPersons = [], this._haUsers = [], this._personPickerItems = () => this._haPersons.map((e) => ({ id: e.id, primary: e.name })), this._validationUnavailable = !1, this._loadingData = !1, this._edits = [], this._baseGeneration = void 0, this._loadSerial = 0, this._validateSerial = 0, this._preview = null, this._changeError = null, this._conflicts = [], this._busyChange = !1, this._operationId = null, this._overview = null, this._todo = null, this._readError = !1, this._setupStep = void 0, this._setupActive = !1, this._authoritySelection = null, this._dispositionChoices = {}, this._pendingAction = null, this._actionError = null, this._busyAction = !1, this._toast = null, this._onBeforeUnload = (e) => {
      vt(this._edits) && (e.preventDefault(), e.returnValue = "");
    }, this._onPopState = () => {
      this._selected = null, this._address = ee(window.location.href);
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
    return ((li[i] || X)[e] || Nt[i]?.[e] || X[e] || Nt.en[e] || "").replace(/\{([a-z_]+)\}/g, (o, a) => String(t[a] ?? ""));
  }
  _showToast() {
    this._toast = this._t("toast_done"), clearTimeout(this._toastTimer), this._toastTimer = setTimeout(() => {
      this._toast = null;
    }, 2800);
  }
  _navigate(e, t, i) {
    let n = st(e, t, i);
    window.history.pushState({}, "", n), this._address = ee(n), this._selected = null, this._draft = null, this._errors = [], (e === "overview" || e === "todo" || e === "automations") && this._loadPanelReads();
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
        this._setupStep = Et(Object.fromEntries(e.map((i, n) => [i, t[n].objects]))), this._setupActive && this._setupStep && this._navigate(this._setupStep), this._setupStep || (this._setupActive = !1);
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
    let i = this._overview?.consent_authority, n = this._authoritySelection || [], o = e === "stage_authority" ? ze(i, n, this._dispositionChoices) : null;
    if (e === "stage_authority" && o === null) return;
    let a = crypto.randomUUID();
    this._pendingAction = { action: e, item: t, command: Re(
      e,
      t,
      i,
      n,
      o,
      a
    ) }, this._actionError = null;
  }
  _prepareGroupAction(e, t) {
    let i = t.filter((n) => this._canOfferAction(e, n)).map((n) => ({
      member: n,
      command: Re(e, n, null, null, null, crypto.randomUUID())
    }));
    this._pendingAction = { action: e, members: t, commands: i, results: null }, this._actionError = null;
  }
  _canOfferAction(e, t) {
    let i = this._session?.roles || [], n = i.includes("administrator");
    if (e === "promote") return n && St(t);
    if (e === "disable") return n && At(t);
    let o = i.includes("resident") && this._session?.consent_authority, a = this._overview?.consent_authority?.current_grants || [];
    return e === "revoke" && o && xt(t) && (!n || a.some((s) => s.reaction_id === t.reaction_id));
  }
  async _confirmAction() {
    if (!(!this._pendingAction || this._pendingAction.results || this._busyAction)) {
      if (this._busyAction = !0, this._actionError = null, this._pendingAction.members) {
        let e = this._pendingAction, t = [];
        for (let { member: i, command: n } of e.commands)
          try {
            let o = await this.hass.callWS(n);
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
    let e = this._session?.roles || [], t = ke[this._address.section];
    if (!this.hass || !e.includes("administrator") || !t) {
      ++this._loadSerial, this._selected = null, this._suggestions = [];
      return;
    }
    let i = ++this._loadSerial;
    this._dataError = !1, this._loadingData = !0;
    try {
      let n = [.../* @__PURE__ */ new Set([...t, "room", "zone", "opening", "sensor", "fusion_rule"])], o = await Promise.all(n.map((h) => this.hass.callWS({ type: "heima/v3/objects/list", object_kind: h }))), a = await Promise.all(t.filter((h) => h !== "reaction").map((h) => this.hass.callWS({ type: "heima/v3/forms/schema", object_kind: h }))), s = await this.hass.callWS({
        type: "heima/v3/suggestions/list",
        show_dismissed: this._showDismissed
      }), c = this._address.section === "automations" ? (await this.hass.callWS({ type: "heima/v3/reactions/descriptors" })).descriptors : [], _ = this._address.section === "people" ? await this.hass.callWS({ type: "person/list" }) : null, u = this._address.section === "people" ? await this.hass.callWS({ type: "config/auth/list" }).catch(() => []) : [];
      if (i !== this._loadSerial) return;
      let d = Ee(o);
      if (s.composed_generation_id !== d) throw new Error("Stale suggestion query");
      if (this._edits.length || (this._baseGeneration = d), this._items = Object.fromEntries(n.map((h, p) => [h, o[p].objects])), this._formSchemas = Object.fromEntries(a.map((h) => [h.object_kind, h])), this._suggestions = s.suggestions, this._descriptors = c, this._haPersons = _ ? [..._.storage || [], ..._.config || []] : [], this._haUsers = Array.isArray(u) ? u : u.users || [], this._selected = null, this._address.id) {
        let h = await this.hass.callWS({
          type: "heima/v3/objects/get",
          object_kind: this._address.type,
          object_id: this._address.id
        });
        if (h.composed_generation_id !== d) throw new Error("Stale object query");
        i === this._loadSerial && (this._selected = h.object, this._renameName = h.object?.definition?.display_name ?? "", this._renameGroup = h.object?.definition?.group_label ?? "");
      }
    } catch {
      i === this._loadSerial && (this._dataError = !0);
    } finally {
      i === this._loadSerial && (this._loadingData = !1);
    }
  }
  _startDraft(e, t = null, i = null) {
    let n = this._formSchemas[e], o = n ? oe(n) : ie(e, t, i);
    o && (this._draft = {
      kind: e,
      id: "",
      payload: o,
      descriptor: t,
      schema: n,
      templateChoice: n?.templates?.length ? "" : null
    }, this._errors = [], this._validationUnavailable = !1, this._revealDraft());
  }
  _startGroupMember(e) {
    let t = e.members.map((o) => (this._items.reaction || []).find((a) => a.object_id === o.reaction_id));
    if (t.some((o) => !o)) return;
    let i = qe(t);
    if (!i) return;
    let n = this._descriptors.find((o) => o.reaction_descriptor_id === i.reaction_descriptor_id && o.version === i.reaction_descriptor_version);
    this._draft = { kind: "reaction", id: "", payload: i, descriptor: n, schema: null }, this._errors = [], this._validationUnavailable = !1, this._revealDraft();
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
    let t = De(e), i = null;
    if (e.operation === "replace") {
      let n = e.definition.ha_person_id, o = (this._items.person || []).find((a) => a.object_id === n);
      if (!o) return;
      i = { ...o, fingerprint: e.expected_fingerprint };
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
    let i = `${e.key.source}\0${e.key.source_id}`, n = new Set(this._suggestionSelection);
    t ? n.add(i) : n.delete(i), this._suggestionSelection = [...n];
  }
  _isSuggestionStaged(e) {
    return zt(e, this._edits);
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
      payload: oe(t.schema),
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
      payload: oe(t.schema),
      suggestion: null,
      requiredDecisions: [],
      confirmedDecisions: [],
      question: null,
      questionAnswer: null
    }, this._errors = [], !e) return;
    let n = new Set(this._edits.filter((o) => o.object_kind === t.kind && o.operation === "add").map((o) => o.object_id));
    try {
      let o = await this.hass.callWS({
        type: "heima/v3/forms/template_prefill",
        template_id: i,
        entity_id: e
      });
      if (this._draft.templateChoice !== i || this._draft.templateEntityId !== e) return;
      let a = structuredClone(o.definition), s = I(t.kind, a);
      n.has(s) && (a = Pe(o, a, n)), this._draft = {
        ...this._draft,
        payload: a,
        suggestion: o,
        decisionBaseline: structuredClone(a),
        requiredDecisions: t.kind === "actuator" ? [.../* @__PURE__ */ new Set([...o.required_decisions || [], "/hold_duration"])] : o.required_decisions || [],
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
  _suggestionEntityId(e) {
    return e.object_kind === "sensor" ? e.definition.binding?.entity_id : e.definition.entity_id;
  }
  _suggestionTitle(e) {
    let t = e.definition.display_name || (e.key.source === "floor" ? this._t("suggestion.floor_zone", { level: e.key.source_id }) : this._suggestionEntityId(e) || e.key.source_id);
    return `${this._t(`kind.${e.object_kind}`)} \xB7 ${t}`;
  }
  _suggestionSummary(e) {
    let { source: t } = e.key, i = e.definition, n = this.hass?.locale?.language || "en", o = (a, s) => O(
      { reference: a },
      s,
      "",
      this._items,
      this._edits,
      (c) => this._t(c),
      n
    );
    if (t === "ha_area") return [
      i.display_name || e.key.source_id,
      i.floor == null ? this._t("suggestion.floor_undecided") : `${this._t("field.floor")} ${i.floor}`
    ].join(" \xB7 ");
    if (t === "ha_label" || t === "floor") return new Intl.ListFormat(n).format(
      (i.room_ids || []).map((a) => o("room", a))
    );
    if (["discovery_entity", "device_sibling", "actuator_entity"].includes(t)) {
      let a = this._suggestionEntityId(e);
      return [
        this.hass?.states?.[a]?.attributes?.friendly_name || a,
        e.template_id ? this._t(`template.${e.template_id}`) : "",
        e.suggested_location ? je(
          e.suggested_location,
          o,
          (s) => this._t(s),
          n
        ) : ""
      ].filter(Boolean).join(" \xB7 ");
    }
    return t === "person_user" ? [
      this._haPersons.find((a) => a.id === i.ha_person_id)?.name || i.display_name || e.key.source_id,
      this._haUsers.find((a) => a.id === i.ha_user_id)?.name || i.ha_user_id
    ].filter(Boolean).join(" \xB7 ") : "";
  }
  _renderSuggestions(e) {
    let t = new Set(["sensor", "actuator"].flatMap((n) => (this._items[n] || []).map((o) => o.definition?.device_id).filter(Boolean))), i = Ct(this._suggestions, e, t);
    return ["house", "devices", "people"].includes(e) ? l`<section class="suggestions"><h3>${this._t("suggestions")}</h3>
      <label class="suggestion-toggle"><input type="checkbox" .checked=${this._showDismissed}
        @change=${(n) => {
      this._showDismissed = n.target.checked, this._loadObjects();
    }}>
        ${this._t("show_dismissed")}</label>
      ${i.length ? i.map((n) => l`<article class="suggestion-group">
        ${n.key.startsWith("room:") ? l`<h4>${this._t(
      "suggested_room",
      { id: n.key.split(":")[1] }
    )}</h4>` : n.key.startsWith("device:") ? l`<h4>${this._t("suggested_device", { id: n.key.slice(7) })}</h4>` : n.key.startsWith("actuator:") ? l`<h4>${this._t("suggested_actuator_group", {
      room: n.items[0].suggested_location?.room_id || ""
    })}</h4>` : ""}
        ${n.items.map((o) => l`<div class="suggestion">
          ${n.key === "rooms:areas" || n.key.startsWith("actuator:") ? l`<input type="checkbox" ?disabled=${this._isSuggestionStaged(o)}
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
          ${o.dismissed ? l`<button @click=${() => this._dismissSuggestion(o, !0)}>
            ${this._t("restore_suggestion")}</button>` : l`<button
            ?disabled=${this._isSuggestionStaged(o)}
            @click=${() => this._startSuggestion(o)}>${this._t(this._isSuggestionStaged(o) ? "suggestion_staged" : "accept_suggestion")}</button><button @click=${() => this._dismissSuggestion(o)}>
            ${this._t("dismiss_suggestion")}</button>`}
        </div>`)}
        ${n.items.length > 1 && (n.key.startsWith("actuator:") || n.key === "rooms:areas") ? (() => {
      let o = n.items.filter((a) => !this._isSuggestionStaged(a) && this._suggestionSelection.includes(`${a.key.source}\0${a.key.source_id}`));
      return l`<button ?disabled=${o.length < 2}
            @click=${() => n.key.startsWith("actuator:") ? this._startSuggestionBatch(o) : this._startSuggestionQueue(o)}>
            ${this._t("accept_group", { count: o.length })}</button>`;
    })() : ""}
      </article>`) : l`<p class="hint">${this._t("no_suggestions")}</p>`}</section>` : "";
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
    return t.slice(1).split("/").reduce((i, n) => i?.[n.replaceAll("~1", "/").replaceAll("~0", "~")], e);
  }
  _decisionChanged(e) {
    return JSON.stringify(this._decisionValue(this._draft.decisionBaseline, e)) !== JSON.stringify(this._decisionValue(this._draft.payload, e));
  }
  _decisionNeedsConfirmation(e) {
    if (this._decisionChanged(e)) return !1;
    let t = this._decisionValue(this._draft.payload, e);
    if (t != null && t !== "" && (!Array.isArray(t) || t.length)) return !0;
    let i = this._draft.schema?.fields.find((n) => n.field_path === e);
    return i?.widget === "variant" && xe(i, t)?.variant === "null";
  }
  _startSuggestionBatch(e) {
    let t = e[0];
    this._startSuggestion(t), this._draft && (this._draft = { ...this._draft, suggestionBatch: e });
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
        let n = Rt(e, t, this._takenSuggestionIds("actuator")), o = this._edits;
        for (let a of n) {
          o = v(o, a);
          let s = await this.hass.callWS({
            type: "heima/v3/change_set/validate_edit",
            edit: a,
            change_set: b(this._baseGeneration, o)
          });
          if (s.errors.length) {
            this._errors = s.errors;
            return;
          }
        }
        this._edits = o, this._preview = null, this._operationId = null, this._changeError = null, this._draft = null, this._errors = [], this._validationUnavailable = !1;
      } catch {
        this._validationUnavailable = !0;
      }
  }
  _editSelected() {
    let e = this._selected;
    if (!e) return;
    let t = e.object_kind === "reaction" ? this._descriptors.find((n) => n.reaction_descriptor_id === e.definition.reaction_descriptor_id) : null, i = mt(e.object_kind, e.definition);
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
      let s = Oe(this._overview?.automations || []).find((c) => c.key === this._openGroupKey);
      s && this._stageGroupField(s, e, t);
      return;
    }
    let i = this._draft, n = i.idEdited || e === `/${i.kind}_id`, o = i.factTypeEdited || e === "/fact_type", a = w(i.payload, e, t);
    i.suggestion && !i.suggestionBatch && (e === "/where/room_id" || e === "/where/scope") && (a.where?.room_id !== i.payload.where?.room_id || a.where?.scope !== i.payload.where?.scope) && (a = Pe(
      i.suggestion,
      a,
      this._takenSuggestionIds(i.kind),
      n,
      o
    )), this._draft = { ...i, payload: a, idEdited: n, factTypeEdited: o }, this._validateDraft();
  }
  _unionKinds(e) {
    return e === "/interpretation" ? ["mapping_interpretation", "numeric_interpretation", "bucket_interpretation"] : e === "/strategy" ? ["formula_strategy"] : e === "/binding" ? ["state_read_binding", "attribute_read_binding"] : e === "/interpretation/default" ? ["no_default"] : e === "/stability" ? ["window", "stability"] : [];
  }
  _changeArray(e, t) {
    let i = structuredClone(this._draft), n = e.slice(1).split("/"), o = i.payload;
    for (let a of n) o = o[a];
    t === null ? o.push(structuredClone(o[0])) : (o.splice(t, 1), i.groupCreate && e === "/canonical_descriptor_configuration/bundle" && i.memberNames.splice(t, 1)), this._draft = i, this._validateDraft();
  }
  async _validateDraft() {
    let e = this._draft;
    if (e?.groupCreate) {
      this._errors = [];
      return;
    }
    let t = e && I(e.kind, e.payload, e.id);
    if (!t) {
      this._errors = [];
      return;
    }
    let i = e.current ? R(e.current, "replace", e.payload) : B(e.kind, t, e.payload), n = v(this._edits, i), o = ++this._validateSerial;
    this._validationUnavailable = !1;
    try {
      let a = await this.hass.callWS({
        type: "heima/v3/change_set/validate_edit",
        edit: i,
        change_set: b(this._baseGeneration, n)
      });
      o === this._validateSerial && (this._errors = a.errors);
    } catch {
      o === this._validateSerial && (this._validationUnavailable = !0);
    }
  }
  async _stageDraft() {
    if (++this._validateSerial, this._draft.suggestionBatch) return this._stageSuggestionBatch();
    if (this._draft.groupCreate) return this._stageGroupCreate();
    let e = this._missingSuggestionDecision();
    if (e) {
      this._errors = [{
        object_kind: this._draft.kind,
        object_id: I(this._draft.kind, this._draft.payload),
        field_path: e,
        code: "required",
        params: {}
      }];
      return;
    }
    if (this._draft.question && !this._draft.questionAnswer) {
      this._errors = [{ object_kind: this._draft.kind, object_id: I(
        this._draft.kind,
        this._draft.payload
      ), field_path: "/channels", code: "required", params: {} }];
      return;
    }
    let { kind: t, id: i, payload: n } = this._draft, o = I(t, n, i);
    if (!o) {
      this._errors = [{ object_kind: t, object_id: o, field_path: null, code: "required", params: {} }];
      return;
    }
    let a = this._draft.current ? R(this._draft.current, "replace", n) : B(t, o, n), s = v(this._edits, a);
    try {
      let c = await this.hass.callWS({
        type: "heima/v3/change_set/validate_edit",
        edit: a,
        change_set: b(this._baseGeneration, s)
      });
      if (this._errors = c.errors, c.errors.length) return;
      this._edits = s, this._preview = null, this._operationId = null, this._changeError = null, this._validationUnavailable = !1;
      let [_, ...u] = this._draft.suggestionQueue || [];
      this._draft = null, _ && (this._startSuggestion(_), this._draft = { ...this._draft, suggestionQueue: u }), this.requestUpdate();
    } catch {
      this._validationUnavailable = !0;
    }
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
    let n = (s) => O(
      { reference: "actuator" },
      s,
      "",
      this._items,
      this._edits,
      () => s,
      this.hass?.locale?.language || "en"
    ), o = Ut(
      e,
      t,
      this._takenSuggestionIds("reaction"),
      n,
      i
    ), a = this._edits;
    this._validationUnavailable = !1;
    try {
      for (let s of o) {
        a = v(a, s);
        let c = await this.hass.callWS({
          type: "heima/v3/change_set/validate_edit",
          edit: s,
          change_set: b(this._baseGeneration, a)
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
    let e = ne(this._selected, this._renameName);
    e.payload.group_label = this._renameGroup || null;
    let t = v(this._edits, e);
    this._validationUnavailable = !1;
    try {
      let i = await this.hass.callWS({
        type: "heima/v3/change_set/validate_edit",
        edit: e,
        change_set: b(this._baseGeneration, t)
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
    let i = qt(t, this._groupLabels[e.key] ?? e.label), n = this._edits;
    try {
      for (let o of i) {
        n = v(n, o);
        let a = await this.hass.callWS({
          type: "heima/v3/change_set/validate_edit",
          edit: o,
          change_set: b(this._baseGeneration, n)
        });
        if (a.errors.length) {
          this._errors = a.errors;
          return;
        }
      }
      this._edits = n, this._preview = null, this._operationId = null, this._changeError = null, this._errors = [], this.requestUpdate();
    } catch {
      this._validationUnavailable = !0;
    }
  }
  async _stageGroupField(e, t, i) {
    let n = e.members.map((s) => (this._items.reaction || []).find((c) => c.object_id === s.reaction_id));
    if (n.some((s) => !s) || !Ue(n, this._edits)?.some((s) => s.path === t && s.editableMemberIds.length)) return;
    let o = Ht(n, this._edits, t, i), a = this._edits;
    this._validationUnavailable = !1;
    try {
      for (let s of o) {
        a = v(a, s);
        let c = await this.hass.callWS({
          type: "heima/v3/change_set/validate_edit",
          edit: s,
          change_set: b(this._baseGeneration, a)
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
    let t = R(e, "remove"), i = v(this._edits, t);
    this._validationUnavailable = !1;
    try {
      let n = await this.hass.callWS({
        type: "heima/v3/change_set/validate_edit",
        edit: t,
        change_set: b(this._baseGeneration, i)
      });
      if (this._errors = n.errors, n.errors.length) return;
      this._edits = i, this._preview = null, this._operationId = null, this._changeError = null, this.requestUpdate();
    } catch {
      this._validationUnavailable = !0;
    }
  }
  _discardEdit(e) {
    this._edits = wt(this._edits, e), this._conflicts = this._conflicts.filter((t) => t.edit !== e), this._conflicts.length || (this._changeError = null), this._preview = null, this._operationId = null, this.requestUpdate();
  }
  _editStagedAdd(e) {
    let t = this._descriptors.find((i) => i.reaction_descriptor_id === e.payload?.reaction_descriptor_id) || null;
    this._draft = {
      kind: e.object_kind,
      id: e.object_id,
      payload: structuredClone(e.payload),
      descriptor: t
    }, this._discardEdit(e), this._revealDraft();
  }
  async _previewChanges() {
    if (!(!this._edits.length || this._busyChange)) {
      this._busyChange = !0, this._changeError = null, this._preview = null;
      try {
        let e = await this.hass.callWS({
          type: "heima/v3/change_set/preview",
          change_set: b(this._baseGeneration, this._edits)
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
          this._edits = v(
            this._edits,
            R(i.object, "replace", i.object.definition)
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
      let e = [...new Set(this._edits.map((s) => s.object_kind))], t = await Promise.all(e.map((s) => this.hass.callWS({ type: "heima/v3/objects/list", object_kind: s }))), i = Ee(t), n = Object.fromEntries(e.map((s, c) => [s, t[c].objects])), { edits: o, conflicts: a } = $t(this._edits, n);
      this._edits = o, this._conflicts = a, this._baseGeneration = i, this._preview = null, this._operationId = null, a.length ? this._changeError = "resolve_conflicts" : (this._changeError = null, this._busyChange = !1, await this._previewChanges()), this.requestUpdate();
    } catch {
      this._changeError = "rebase_failed";
    }
  }
  async _applyChanges() {
    if (!(!Ce(this._preview) || this._conflicts.length || this._busyChange)) {
      this._busyChange = !0, this._changeError = null, this._operationId = yt(this._operationId);
      try {
        await this.hass.callWS({
          type: "heima/v3/change_set/apply",
          change_set: b(this._baseGeneration, this._edits),
          impact_fingerprint: bt(this._preview),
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
    return l`<section class="change-set" aria-label=${this._t("change_set")}>
      <strong>${this._t("staged_count", { count: this._edits.length })}</strong>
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
      let t = kt(e.impact.entries, this._reactionItems);
      return l`${e.impact.entries.map((i) => {
        let n = t.includes(i.consumer_id);
        return l`<p>
              ${this._t(n ? `impact.${i.classification}_reaction` : `impact.${i.classification}`, { id: i.consumer_id })}
              ${n ? l`<button ?disabled=${this._busyChange}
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
        <button class="primary" ?disabled=${this._busyChange || !Ce(e)}
          @click=${() => this._applyChanges()}>${this._t("apply_changes")}</button>
      </div>` : ""}
    </section>`;
  }
  // The object whose form shows the errors; others keep their own reference (Layer 8 §6.3).
  _errorOwner() {
    if (this._draft) {
      let { kind: e, id: t, payload: i } = this._draft;
      return { kind: e, id: I(e, i, t) };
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
    return gt(this._errors, e, this._errorOwner()).map((t) => this._renderError(t));
  }
  _schemaPath(e, t) {
    return `${e}${t}` || e || "";
  }
  _schemaFieldName(e, t) {
    return this._schemaPath(t, e.field_path).split("/").filter(Boolean).at(-1) || this._draft.kind;
  }
  _setSchemaField(e, t, i) {
    let n = this._draft.payload, o;
    if (i.choice_values) {
      let a = i.choices.indexOf(t), s = i.choice_values[a];
      if (o = n, i.field_path === "") {
        let c = n;
        for (let _ of e.slice(1).split("/"))
          c = c?.[_.replaceAll("~1", "/").replaceAll("~0", "~")];
        c === null && (o = w(o, e, {}));
      }
      for (let [c, _] of Object.entries(s || {}))
        o = w(o, `${e}${c}`, _);
    } else i.widget === "number" ? o = w(n, e, t === "" ? null : Number(t)) : i.widget === "boolean" ? o = w(n, e, t === "" ? null : t === "true") : o = w(n, e, t);
    this._draft = { ...this._draft, payload: o }, this._validateDraft();
  }
  _renderSchemaFields(e, t, i = "", n = !1, o = "", a = !1) {
    let s = (h) => !!h.advanced && !se(this._draft?.requiredDecisions || [], this._schemaPath(i, h.field_path)), _ = e.filter((h) => s(h) === n).map((h) => this._renderSchemaField(h, t, i, !1, o, a)), u = n ? [] : e.filter(s);
    if (!u.length) return _;
    let d = u.some((h) => {
      let p = this._schemaPath(i, h.field_path);
      return this._errors.some((f) => f.field_path === p || f.field_path?.startsWith(`${p}/`));
    });
    return [..._, l`<details ?open=${d}><summary>${this._t("advanced")}</summary>
      ${u.map((h) => this._renderSchemaField(h, t, i, !0, o, a))}</details>`];
  }
  _renderSchemaField(e, t, i, n = !1, o = "", a = !1) {
    let s = this._schemaPath(i, e.field_path), c = e.field_path === "" ? o : this._schemaFieldName(e, i), _ = e.required_decision || se(this._draft?.requiredDecisions || [], s), u = e.field_path === "" ? t : t?.[c], d = `${this._t(`field.${c}`)}${_ ? ` \xB7 ${this._t("required_field")}` : ""}`, h = q(
      s,
      this._draft?.current?.object_kind,
      this._draft?.current?.editable_fields
    );
    if (e.widget === "object") return l`<fieldset><legend>${d}</legend>
      ${this._renderErrors(s)}${this._renderSchemaFields(e.item_fields || [], u || {}, s, !1, c)}</fieldset>`;
    if (e.widget === "list") {
      let p = Array.isArray(u) ? u : [], f = e.length !== null && e.length !== void 0;
      return l`<fieldset><legend>${d}</legend>${this._renderErrors(s)}
        ${p.map((y, Q) => {
        let Te = `${s}/${Q}`;
        return l`<div class="array-item">${this._renderErrors(Te)}
            ${this._renderSchemaFields(e.item_fields || [], y, Te, !1, c)}
            ${!h && !f ? l`<button @click=${() => this._removeSchemaItem(s, Q)}>${this._t("remove_item")}</button>` : ""}
          </div>`;
      })}
        ${!h && !f ? l`<button @click=${() => this._addSchemaItem(s, e.item_fields || [])}>${this._t("add_item")}</button>` : ""}
      </fieldset>`;
    }
    if (e.widget === "map") return l`<fieldset><legend>${d}</legend>${this._renderErrors(s)}
      ${Object.entries(u || {}).map(([p, f]) => {
      let y = `${s}/${p.replaceAll("~", "~0").replaceAll("/", "~1")}`;
      return l`<div class="array-item"><input aria-label=${this._t("map_key")}
          .value=${p} ?readonly=${h} @change=${(Q) => this._renameMapKey(s, p, Q.target.value)}>
          ${this._renderSchemaFields(e.item_fields || [], f, y, !1, c, !0)}
          ${h ? "" : l`<button @click=${() => this._removeMapItem(s, p)}>${this._t("remove_item")}</button>`}</div>`;
    })}
      ${h ? "" : l`<button @click=${() => this._addMapItem(s, e.item_fields || [])}>${this._t("add_item")}</button>`}
    </fieldset>`;
    if (e.widget === "variant") {
      let p = xe(e, u);
      return l`<fieldset>${a ? "" : l`<legend>${d}</legend>`}
        <select aria-label=${d} .value=${p?.variant || ""} ?disabled=${h}
          @change=${(f) => this._replaceSchemaValue(
        s,
        e.variants.find((y) => y.variant === f.target.value)?.default ?? null
      )}>
          <option value="">${this._t("choose_variant")}</option>${(e.variants || []).map((f) => l`
            <option value=${f.variant} ?selected=${p?.variant === f.variant}>
              ${this._t(`variant.${c}.${f.variant}`) || this._t(`variant.${f.variant}`)}</option>`)}</select>
        ${p?.widget === "list" ? this._renderSchemaField({
        ...e,
        widget: "list",
        item_fields: p.item_fields,
        default: p.default
      }, t, i) : ""}
        ${p?.widget === "object" && p.item_fields ? this._renderSchemaFields(p.item_fields.filter((f) => !Object.keys(p.match || {}).some((y) => (y.startsWith("/") ? y.slice(1).split("/")[0].replaceAll("~1", "/").replaceAll("~0", "~") : y) === f.field_path.slice(1))), u, s, !1, c) : ""}
        ${p && p.variant !== "null" && !p.item_fields && p.widget !== "object" ? this._renderSchemaScalar(p, u, s, c, _, h, d, !0) : ""}
        ${this._renderErrors(s)}</fieldset>`;
    }
    return this._renderSchemaScalar(e, u, s, c, _, h, d, a);
  }
  _replaceSchemaValue(e, t) {
    let i = structuredClone(this._draft.payload), n = e.slice(1).split("/").map((a) => a.replaceAll("~1", "/").replaceAll("~0", "~")), o = i;
    for (let a of n.slice(0, -1)) o = o[a];
    o[n.at(-1)] = structuredClone(t), this._draft = { ...this._draft, payload: i }, this._validateDraft();
  }
  _renderSchemaScalar(e, t, i, n, o, a, s = this._t(`field.${n}`), c = !1) {
    if (this._draft?.templateChoice && (this._draft.kind === "sensor" && i === "/binding/entity_id" || this._draft.kind === "actuator" && i === "/entity_id")) return "";
    if (e.widget === "choice") {
      let _ = e.reference ? ut(e, t, this._items, this._edits) : { choices: e.choices || [], values: e.choice_values, selected: t ?? "" }, u = this.hass?.locale?.language || "en";
      return l`<label>${c ? "" : s}<select aria-label=${c ? s : void 0} .value=${_.selected}
        ?required=${o} ?disabled=${a} @change=${(d) => this._setSchemaField(
        i,
        d.target.value,
        { ...e, choices: _.choices, choice_values: _.values }
      )}>
        <option value=""></option>${_.choices.map((d) => l`<option value=${d}
          ?selected=${d === _.selected}>
          ${e.reference ? O(
        e,
        d,
        n,
        this._items || {},
        this._edits || [],
        (h) => this._t(h),
        u
      ) : this._t(`choice.${n}.${d}`)}</option>`)}</select>
        ${this._renderErrors(i)}</label>`;
    }
    if (e.widget === "ha_picker") {
      let _ = e.picker?.registry, u = e.picker || {}, d = (h) => this._setHAPickerField(
        i,
        h.detail?.value ?? h.target.value ?? null,
        _
      );
      return _ === "entity" ? l`<label>${c ? "" : s}<ha-entity-picker
        aria-label=${c ? s : void 0}
        .hass=${this.hass} .value=${t ?? ""}
        .includeDomains=${u.domains?.length ? u.domains : void 0}
        .includeDeviceClasses=${u.device_classes?.length ? u.device_classes : void 0}
        ?disabled=${a}
        ?required=${o} @value-changed=${d} @change=${d}></ha-entity-picker>
        ${this._renderErrors(i)}</label>` : _ === "area" ? l`<label>${c ? "" : s}<ha-area-picker
        aria-label=${c ? s : void 0} .hass=${this.hass}
        .value=${t ?? ""} ?disabled=${a} ?required=${o}
        @value-changed=${d} @change=${d}></ha-area-picker>${this._renderErrors(i)}</label>` : _ === "device" ? l`<label>${c ? "" : s}<ha-device-picker
        aria-label=${c ? s : void 0} .hass=${this.hass}
        .value=${t ?? ""} ?disabled=${a} ?required=${o}
        @value-changed=${d} @change=${d}></ha-device-picker>${this._renderErrors(i)}</label>` : l`<label>${c ? "" : s}<ha-generic-picker
        aria-label=${c ? s : void 0} .value=${t ?? ""}
        .getItems=${this._personPickerItems} .valueRenderer=${(h) => this._haPersons.find((p) => p.id === h)?.name || h}
        ?disabled=${a} ?required=${o} @value-changed=${d}>
        </ha-generic-picker>${this._renderErrors(i)}</label>`;
    }
    return e.widget === "boolean" ? l`<label>${c ? "" : s}<select
      aria-label=${c ? s : void 0} .value=${t === null ? "" : String(t)}
      ?required=${o} ?disabled=${a} @change=${(_) => this._setSchemaField(i, _.target.value, e)}>
      <option value=""></option><option value="true">${this._t("yes")}</option><option value="false">${this._t("no")}</option>
      </select>${this._renderErrors(i)}</label>` : e.widget === "duration" ? l`<label>${c ? "" : s}<input type="number"
      aria-label=${c ? s : void 0}
      .value=${t?.seconds ?? ""} ?readonly=${a} @input=${(_) => this._setField(
      `${i}/seconds`,
      _.target.value === "" ? null : Number(_.target.value)
    )}>${this._renderErrors(i)}</label>` : l`<label>${c ? "" : s}<input type=${e.widget === "number" ? "number" : "text"}
      aria-label=${c ? s : void 0}
      .value=${t ?? ""} ?required=${o} ?readonly=${a}
      @input=${(_) => this._setSchemaField(i, _.target.value, e)}>${this._renderErrors(i)}</label>`;
  }
  async _setHAPickerField(e, t, i) {
    if (this._setField(e, t), !t) {
      i === "person" && e === "/ha_person_id" && this._replaceSchemaValue("/ha_user_id", null), i === "entity" && Object.hasOwn(this._draft.payload, "device_id") && this._replaceSchemaValue("/device_id", null);
      return;
    }
    if (!this.hass) return;
    let n, o;
    try {
      if (i === "person" && e === "/ha_person_id") {
        let s = await this.hass.callWS({ type: "person/list" }), c = [...s.storage || [], ...s.config || []].find((_) => _.id === t);
        n = "/ha_user_id", o = c?.user_id ?? null;
      } else if (i === "entity") {
        let s = await this.hass.callWS({ type: "config/entity_registry/list" });
        Object.hasOwn(this._draft.payload, "device_id") && (n = "/device_id", o = s.find((c) => c.entity_id === t)?.device_id ?? null);
      } else if (i === "area" && e === "/ha_area_id") {
        let [s, c] = await Promise.all([
          this.hass.callWS({ type: "config/area_registry/list" }),
          this.hass.callWS({ type: "config/floor_registry/list" })
        ]), _ = s.find((u) => u.area_id === t);
        o = c.find((u) => u.floor_id === _?.floor_id)?.level, typeof o == "number" && (n = "/floor");
      }
      let a = e.slice(1).split("/").reduce(
        (s, c) => s?.[c],
        this._draft?.payload
      );
      n && a === t && this._replaceSchemaValue(n, o);
    } catch {
      this._validationUnavailable = !0;
    }
  }
  _changeSchemaList(e, t) {
    let i = structuredClone(this._draft.payload), n = i;
    for (let o of e.slice(1).split("/")) n = n[o.replaceAll("~1", "/").replaceAll("~0", "~")];
    t(n), this._draft = { ...this._draft, payload: i }, this._validateDraft();
  }
  _addSchemaItem(e, t) {
    this._changeSchemaList(e, (i) => i.push(G(t)));
  }
  _removeSchemaItem(e, t) {
    this._changeSchemaList(e, (i) => i.splice(t, 1));
  }
  _addMapItem(e, t) {
    let i = structuredClone(this._draft.payload), n = i;
    for (let s of e.slice(1).split("/")) n = n[s.replaceAll("~1", "/").replaceAll("~0", "~")];
    let o = "", a = 2;
    for (; Object.hasOwn(n, o); ) o = `key_${a++}`;
    n[o] = G(t), this._draft = { ...this._draft, payload: i }, this._validateDraft();
  }
  _removeMapItem(e, t) {
    let i = structuredClone(this._draft.payload), n = i;
    for (let o of e.slice(1).split("/")) n = n[o.replaceAll("~1", "/").replaceAll("~0", "~")];
    delete n[t], this._draft = { ...this._draft, payload: i }, this._validateDraft();
  }
  _renameMapKey(e, t, i) {
    if (!i || i === t) return;
    let n = structuredClone(this._draft.payload), o = n;
    for (let a of e.slice(1).split("/")) o = o[a.replaceAll("~1", "/").replaceAll("~0", "~")];
    Object.hasOwn(o, i) || (o[i] = o[t], delete o[t], this._draft = { ...this._draft, payload: n }, this._validateDraft());
  }
  _renderError(e) {
    return l`<span class="field-error" role="alert">${re(e, this._errorOwner()) ? l`${this._errorObject(e)} ` : ""}${this._errorText(e)}
      ${e.code === "out_of_range" && e.params?.min !== void 0 && e.params?.max !== void 0 ? this._t("staging_error.range_bounds", e.params) : ""}</span>`;
  }
  _renderField(e, t, i, n = null, o = !1) {
    let a = t;
    o && (t = null);
    let s = !this._draft && this._openGroupKey !== null, c = se(this._draft?.requiredDecisions || [], i), _ = `${this._t(`field.${e}`)}${c ? ` \xB7 ${this._t("required_field")}` : ""}`, u = q(
      i,
      this._draft?.current?.object_kind,
      this._draft?.current?.editable_fields
    );
    if (e === "default" && i === "/interpretation/default") return l`<label>${_}
      <select .value=${t && typeof t == "object" ? "no_default" : typeof t == "boolean" ? "boolean_default" : "string_default"}
        ?disabled=${u}
        @change=${(d) => this._setField(i, d.target.value)}>
        <option value="no_default">${this._t("kind.no_default")}</option>
        <option value="boolean_default">${this._t("yes_no_default")}</option>
        <option value="string_default">${this._t("text_default")}</option></select>
      ${t && typeof t == "object" ? "" : typeof t == "boolean" ? l`<select .value=${String(t)} ?disabled=${u} @change=${(d) => this._setField(i, d.target.value === "true")}>
          <option value="true">${this._t("yes")}</option><option value="false">${this._t("no")}</option></select>` : l`<input .value=${String(t)} ?readonly=${u} @input=${(d) => this._setField(i, d.target.value)}>`}
      ${this._renderErrors(i)}</label>`;
    if (e === "kind") {
      let d = i.slice(0, i.lastIndexOf("/")), h = this._unionKinds(d);
      if (h.length) return l`<label>${_}<select .value=${t} ?required=${c}
        ?disabled=${u}
        @change=${(p) => this._setField(i, p.target.value)}>
        ${h.map((p) => l`<option value=${p} ?selected=${p === t}>${this._t(`kind.${p}`)}</option>`)}</select>
        ${this._renderErrors(i)}</label>`;
    }
    return e === "stability" && t === null && i === "/stability" ? l`<label>${_}
      <select .value="" ?disabled=${u} @change=${(d) => d.target.value && this._setField("/stability/kind", d.target.value)}>
        <option value=""></option><option value="window">${this._t("kind.window")}</option>
        <option value="stability">${this._t("kind.stability")}</option></select></label>` : Array.isArray(t) ? l`<fieldset><legend>${this._t(`field.${e}`)}</legend>
      ${this._renderErrors(i)}
      ${t.map((d, h) => l`<div class="array-item">
        ${this._renderErrors(`${i}/${h}`)}
        ${d !== null && typeof d == "object" ? this._renderFields(d, `${i}/${h}`) : this._renderField(e, d, `${i}/${h}`)}
        ${!u && (t.length > 1 || i === "/bindings") ? l`<button @click=${() => this._changeArray(i, h)}>${this._t("remove_item")}</button>` : ""}</div>`)}
      ${!u && t.length && i !== "/bindings" && (i !== "/canonical_descriptor_configuration/bundle" || this._draft?.groupCreate || t.length < this._draft?.descriptor?.max_actuation_members) ? l`<button @click=${() => this._changeArray(i, null)}>${this._t("add_item")}</button>` : ""}
    </fieldset>` : e === "canonical_envelope" ? l`<fieldset><legend>${this._t(`field.${e}`)}</legend>
      <p>${this._t("descriptor_provided")}</p>${this._renderErrors(i)}</fieldset>` : t !== null && typeof t == "object" ? l`<fieldset>
      <legend>${this._t(`field.${e}`)}</legend>${this._renderErrors(i)}
      ${this._renderFields(t, i)}</fieldset>` : l`<label>${_}
      ${u ? l`<input .value=${t === null ? "" : String(t)} readonly>` : e === "action_intent" ? l`<select .value=${t}
          @change=${(d) => this._setField(i, d.target.value)}>
          ${o ? l`<option value=""></option>` : ""}
          ${(this._draft?.descriptor?.legal_action_intents || n?.legal_action_intents || []).map((d) => l`
            <option value=${d} ?selected=${d === t}>${this._t(`action_intent.${d}`)}</option>`)}</select>` : e === "timing_path_id" ? l`<select .value=${t || ""}
        @change=${(d) => this._setField(i, d.target.value)}>
        <option value="">${this._t("timing_path.none")}</option>
        ${Object.keys(this._draft?.descriptor?.delay_timer_paths || n?.delay_timer_paths || {}).map((d) => l`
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
          type=${typeof a == "number" || Se.includes(e) ? "number" : "text"}
          @input=${(d) => {
      s || this._setField(i, d.target.value);
    }}
          @change=${(d) => {
      s && this._setField(i, d.target.value);
    }}>`}
      ${this._renderErrors(i)}</label>`;
  }
  _renderFields(e, t = "") {
    return Object.entries(e).filter(([i]) => !this._draft?.groupCreate || t || i !== "reaction_id" && i !== "display_name").map(([i, n]) => this._renderField(i, n, `${t}/${i}`));
  }
  _renderInfo() {
    if (this._infoError) return l`<p role="alert">${this._t("info_load_error")}
      <button @click=${() => this._loadInfo()}>${this._t("retry")}</button></p>`;
    let e = this._info;
    if (!e) return l`<p>${this._t("info_loading")}</p>`;
    let t = this.hass?.locale?.language || "en", i = (a) => a ? new Intl.DateTimeFormat(
      t,
      { dateStyle: "medium", timeStyle: "medium" }
    ).format(new Date(a)) : null, n = [
      ["core_version", e.core_version],
      ["build_fingerprint", e.build_fingerprint],
      ["source_revision", e.source_revision],
      ["home_assistant_version", e.home_assistant_version],
      ["python_version", e.python_version],
      ["served_panel_bundle", e.panel_bundle_id],
      ["loaded_panel_bundle", He],
      ["panel_bundle_match", e.panel_bundle_id === He],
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
    return l`<div class="object-list"><dl>${n.map(([a, s]) => l`
      <dt>${this._t(`info_${a}`)}</dt><dd><code>${o(s)}</code></dd>`)}</dl>
      <h3>${this._t("info_persisted_schemas")}</h3>
      <ul>${Object.entries(e.persisted_schemas || {}).map(([a, s]) => l`
        <li><code>${a}: ${s}</code></li>`)}</ul>
      <h3>${this._t("info_code_upgrade_versions")}</h3>
      ${Object.entries(e.code_upgrade_versions || {}).map(([a, s]) => l`
        <h3>${this._t(`info_${a}`)}</h3><ul>${Object.entries(s).map(([c, _]) => l`
          <li><code>${c}: ${_}</code></li>`)}</ul>`)}
      ${Object.entries(e.errors || {}).map(([a]) => l`
        <p role="alert">${this._t(`info_error_${a}`)}</p>`)}
    </div>`;
  }
  _renderAdmin(e) {
    let t = ke[e];
    return t ? this._dataError ? l`<div role="alert">${this._t("load_error")}
      <button @click=${() => this._loadObjects()}>${this._t("retry")}</button></div>` : l`${this._renderSuggestions(e)}${t.map((i) => l`<section class="object-list">
      <h3>${this._t(`kind.${i}`)}</h3>
      ${(i === "reaction" ? [] : this._items[i] || []).map((n) => l`<button class="item"
        @click=${() => this._navigate(e, i, n.object_id)}>${n.object_id}</button>`)}
      ${i === "reaction" ? this._descriptors.map((n) => l`<button
        ?disabled=${this._loadingData || this._baseGeneration === void 0}
        @click=${() => this._startDraft(i, n)}>${this._t(
      "add_object",
      { kind: this._t(n.label_key) }
    )}</button>`) : l`<button ?disabled=${this._loadingData || this._baseGeneration === void 0}
        @click=${() => this._startDraft(i)}>${this._t("add_object", { kind: this._t(`kind.${i}`) })}</button>`}
    </section>`)}` : l`<div class="empty"><p>${this._t("section_later")}</p></div>`;
  }
  _renderInspector() {
    return this._draft ? l`<h2>${this._draft.current ? this._t(
      "edit_object",
      { kind: this._t(`kind.${this._draft.kind}`) }
    ) : this._t(
      "new_object",
      { kind: this._t(`kind.${this._draft.kind}`) }
    )}</h2>
      ${this._draft.kind === "reaction" && this._draft.descriptor ? l`<p>${this._t(this._draft.descriptor.label_key)}</p>` : ""}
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
      return l`<label>${this._t("field.entity_id")}<ha-entity-picker .hass=${this.hass}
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
      ${this._draft.kind === "reaction" || this._draft.kind === "guard_profile" ? l`
        <label>${this._t(this._draft.groupCreate ? "group.base_id" : "object_id")}<input
          .value=${this._draft.groupCreate ? this._draft.groupBaseId : this._draft.id}
          ?readonly=${!!this._draft.current} @input=${this._setId}>
          ${this._draft.groupCreate ? this._renderErrors("/reaction_id") : ""}</label>` : ""}
      ${this._draft.kind === "guard_profile" && this._draft.current ? l`
        <section class="guard-profile-impact"><h3>${this._t("guard_profile_used_by")}</h3>
          ${(this._draft.current.used_by || []).length ? l`<ul>${this._draft.current.used_by.map((e) => l`<li>${e}</li>`)}</ul>` : l`<p>${this._t("guard_profile_unused")}</p>`}
          <p>${this._t("guard_profile_adoption_consequence")}</p></section>` : ""}
      ${this._validationUnavailable ? l`<p role="alert">${this._t("validation_unavailable")}</p>` : ""}
      ${ae(this._errors, this._draft.payload, this._errorOwner()).map((e) => this._renderError(e))}
      ${this._draft.schema ? this._renderSchemaFields(this._draft.schema.fields, this._draft.payload) : this._renderFields(this._draft.payload)}
      ${this._draft.groupCreate ? this._draft.payload.canonical_descriptor_configuration.bundle.map(
      (e, t) => l`<label>${this._t("group.member_name", { id: e.actuator_id })}
          <input .value=${this._draft.memberNames[t] ?? `${this._draft.payload.group_label || ""} \xB7 ${O(
        { reference: "actuator" },
        e.actuator_id,
        "",
        this._items,
        this._edits,
        () => e.actuator_id,
        this.hass?.locale?.language || "en"
      )}`}
            @input=${(i) => {
        let n = [...this._draft.memberNames];
        n[t] = i.target.value, this._draft = { ...this._draft, memberNames: n };
      }}></label>`
    ) : ""}
      ${this._draft.kind === "guard_profile" && !this._draft.payload.bindings.some((e) => e.capability.capability_id === "ambient_dark") ? l`<button @click=${() => {
      this._draft = { ...this._draft, payload: ht(this._draft.payload) }, this._validateDraft();
    }}>${this._t("add_ambient_dark")}</button>` : ""}
      ${this._draft.kind === "guard_profile" && !this._draft.payload.bindings.some((e) => e.capability.capability_id === "occupancy") ? l`<button @click=${() => {
      this._draft = { ...this._draft, payload: pt(this._draft.payload) }, this._validateDraft();
    }}>${this._t("add_occupancy")}</button>` : ""}
      <button class="primary" ?disabled=${this._draft.templateLoading || !!(this._draft.templateChoice && !this._draft.suggestion)}
        @click=${() => this._stageDraft()}>${this._t("stage_edit")}</button>
      <button @click=${() => {
      this._validateSerial += 1, this._draft = null, this._errors = [], this._validationUnavailable = !1;
    }}>${this._t("cancel")}</button>` : this._address.id && !this._selected ? l`<h2>${this._t("inspector")}</h2>
      <p class="hint">${this._t(this._loadingData ? "loading" : "unavailable_item")}</p>` : this._selected ? l`<h2>${this._t("inspector")}</h2>
      <p><code>${this._selected.object_id}</code></p>
      <h3>${this._t("saved_definition")}</h3>
      <pre class="saved-definition">${JSON.stringify(g(this._selected.definition), null, 2)}</pre>
      <button @click=${() => this._editSelected()}>${this._t("edit_object_button")}</button>
      <button @click=${() => this._stageRemove()}>${this._t("remove_object_button")}</button>
      ${this._validationUnavailable ? l`<p role="alert">${this._t("validation_unavailable")}</p>` : ""}
      ${ae(this._errors, {}, this._errorOwner()).map((e) => this._renderError(e))}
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
        ${ae(this._errors, { display_name: this._renameName }, this._errorOwner()).map((e) => this._renderError(e))}
        <button @click=${() => this._stageReactionRename()}>${this._t("stage_rename")}</button>` : ""}` : l`<h2>${this._t("inspector")}</h2><p class="hint">${this._t("select_item")}</p>
      ${this._edits.length ? l`<p class="hint">${this._t("staged_count", { count: this._edits.length })}</p>` : ""}`;
  }
  _renderAutomationCard(e, t) {
    return l`<article class="auto">
      <div class="hd"><span class="pill ${jt(e.mode)}">${this._t(`mode.${e.mode}`)}</span>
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
    let i = Ue(t, this._edits);
    if (!i) return "";
    let n = (this._descriptors || []).find((o) => o.reaction_descriptor_id === t[0].definition.reaction_descriptor_id && o.version === t[0].definition.reaction_descriptor_version);
    return l`<section class="group-fields"><button @click=${() => {
      this._openGroupKey = this._openGroupKey === e.key ? null : e.key;
    }}>${this._t(this._openGroupKey === e.key ? "group.close_form" : "group.edit_common")}</button>
      ${this._openGroupKey === e.key ? l`<div>${i.map((o) => {
      let a = o.path.split("/").at(-1);
      return l`<div>${o.different ? l`<span>${this._t("group.different_values")}</span>` : ""}
          ${o.editableMemberIds.length ? this._renderField(a, o.value, o.path, n, o.different) : l`<label>${this._t(`field.${a}`)}<input readonly
              .value=${o.different ? "" : o.value ?? ""}></label>`}
          ${o.readonlyMemberIds.length ? l`<p>${this._t(
        "group.read_only_for",
        { members: o.readonlyMemberIds.join(", ") }
      )}</p>` : ""}</div>`;
    })}</div>` : ""}</section>`;
  }
  _renderAutomations(e) {
    let t = e.includes("administrator"), i = this._overview?.automations || [], n = Oe(i);
    return l`<section class="object-list"><h3>${this._t("automations")}</h3>
      ${i.length ? l`<div class="cards">${n.map((o) => o.key === null ? this._renderAutomationCard(o.members[0], t) : l`<article class="auto"><details><summary><strong>${o.label}</strong>
            <span>${this._t("group.member_count", { count: o.members.length })}</span></summary>
            <div class="cards">${o.members.map((a) => l`${this._renderAutomationCard(
      a,
      t
    )}${t && this._address.section === "automations" ? l`<button @click=${() => this._stageRemove((this._items.reaction || []).find(
      (s) => s.object_id === a.reaction_id
    ) || null)}>${this._t("group.remove_member")}</button>` : ""}`)}</div>
          </details><div class="actions">
            ${o.members.some((a) => this._canOfferAction("promote", a)) ? l`<button
              @click=${() => this._prepareGroupAction("promote", o.members)}>
              ${this._t("group.promote_all")}</button>` : ""}
            ${o.members.some((a) => this._canOfferAction("disable", a)) ? l`<button
              @click=${() => this._prepareGroupAction("disable", o.members)}>
              ${this._t("group.disable_all")}</button>` : ""}
            ${o.members.some((a) => this._canOfferAction("revoke", a)) ? l`<button
              @click=${() => this._prepareGroupAction("revoke", o.members)}>
              ${this._t("group.revoke_all")}</button>` : ""}
          </div>${t && this._address.section === "automations" ? l`
            ${(() => {
      let a = o.members.map((s) => (this._items?.reaction || []).find((c) => c.object_id === s.reaction_id));
      return a.every(Boolean) ? l`${this._renderGroupFields(o, a)}
                ${qe(a) ? l`<button
                  @click=${() => this._startGroupMember(o)}>${this._t("group.add_member")}</button>` : ""}` : "";
    })()}
            <label>${this._t("group.rename")}<input
              .value=${this._groupLabels[o.key] ?? o.label}
              @input=${(a) => {
      this._groupLabels = {
        ...this._groupLabels,
        [o.key]: a.target.value
      };
    }}></label>
            <button @click=${() => this._stageGroupRename(o)}>${this._t("stage_rename")}</button>` : ""}
          ${this._errors.filter((a) => o.members.some((s) => s.reaction_id === a.object_id)).map((a) => l`<p role="alert">
              ${this._errorObject(a)} ${this._errorText(a)}</p>`)}</article>`)}</div>` : l`<p class="hint">${this._t("no_automations")}</p>`}
    </section>`;
  }
  _renderAuthority() {
    let e = this._overview?.consent_authority;
    if (!e) return "";
    let t = this._authoritySelection || e.person_ids, i = (this._items.person || []).filter((s) => {
      let c = s.definition || {};
      return c.household_role === "resident" && !!c.ha_user_id;
    }), n = new Set(e.person_ids.filter((s) => !t.includes(s))), o = e.current_grants.filter((s) => n.has(s.granted_by_person_id)), a = t.length !== e.person_ids.length || t.some((s) => !e.person_ids.includes(s));
    return l`<section class="object-list"><h3>${this._t("consent_authority")}</h3>
      <p class="hint">${this._t("authority_help")}</p>
      ${i.map((s) => l`<label><input type="checkbox"
        .checked=${t.includes(s.object_id)}
        @change=${(c) => this._setAuthorityPerson(s.object_id, c.target.checked)}>
        ${s.object_id}</label>`)}
      ${o.map((s) => l`<label>${this._t("grant_disposition", { id: s.reaction_id })}
        <select .value=${this._dispositionChoices[`${s.reaction_id}\0${s.granted_by}`] || ""}
          @change=${(c) => this._setDisposition(s, c.target.value)}>
          <option value="">${this._t("choose_disposition")}</option>
          <option value="retain_current_consent">${this._t("retain_current_consent")}</option>
          <option value="revoke_current_consent">${this._t("revoke_current_consent")}</option>
        </select></label>`)}
      <button ?disabled=${!a || ze(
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
    let t = Dt(e);
    return l`<picture class="avatar">
      <source srcset=${t.animated} media="(prefers-reduced-motion: no-preference)">
      <img src=${t.still} width="96" height="96" alt=${Pt(e, this._t.bind(this))}></picture>`;
  }
  render() {
    let e = lt(this._session, this._reachable), t = this._session?.roles || [], i = t.includes("administrator"), n = t.includes("resident"), o = i ? this._address.section : n && ["overview", "todo", "automations"].includes(this._address.section) ? this._address.section : "overview", a = dt(this.hass), s = e === "unreachable" ? null : ct(a, t, He, this._session?.panel_bundle_id);
    if (e === "unreachable") return l`
      <main class="center" role="alert"><h1>${this._t("unreachable")}</h1>
        <button @click=${() => this._loadSession()}>${this._t("retry")}</button></main>`;
    let c = this._overview?.automations || [], _ = c.filter((d) => d.mode === "automatic").length, u = this._todo?.items?.length || 0;
    return l`<div class="app">
      <header>${this._renderAvatar()}<h1>${this._t("panel_title")}</h1>
        <div class="chips">
        ${["ok", "degraded", "error"].includes(a) ? l`<span class="chip ${a}"><span class="dot"></span>${this._t("status")}: ${this._t(`health_chip_${a}`)}</span>` : ""}
        ${i && c.length ? l`<span class="chip todo"><span class="dot"></span>${this._t(
      "chip_automations",
      { active: _, stopped: c.length - _ }
    )}</span>` : ""}
        ${n && u ? l`<span class="chip todo"><span class="dot"></span>${this._t(
      "chip_todo",
      { count: u }
    )}</span>` : ""}</div></header>
      ${i || n ? l`<nav role="tablist" aria-label=${this._t("panel_title")}>
        ${(i ? at : ["overview", "todo", "automations"]).concat(i && n ? ["todo"] : []).map((d) => l`<button
          role="tab" class="tab" aria-selected=${o === d ? "true" : "false"}
          @click=${() => this._navigate(d, d === "system" ? "info" : void 0)}>${this._t(d)}</button>`)}</nav>` : ""}
      ${s ? l`<div class="banner" role="status">${this._t(s)}
        ${s === "panel_outdated" ? l`<button @click=${() => window.location.reload()}>
          ${this._t("reload_page")}</button>` : ""}</div>` : ""}
      ${i ? this._renderChanges() : ""}
      <div class="layout"><main>
        <h2>${this._t(o)}</h2>
        ${this._actionError && !this._pendingAction ? l`<p role="alert">${this._t(
      "action_rejected",
      { code: this._actionError }
    )}</p>` : ""}
        ${i && this._setupActive && this._setupStep === o ? l`<div class="banner" role="status">${this._t(
      "setup_current",
      { step: this._t(o), order: Ie.indexOf(o) + 1 }
    )}</div>` : ""}
        ${o !== "system" && this._readError ? l`<p role="alert">${this._t("load_error")}
          <button @click=${() => this._loadPanelReads()}>${this._t("retry")}</button></p>` : ""}
        ${i && o === "system" ? this._renderInfo() : !i && e === "unconfigured" ? l`<div class="empty"><p>${this._t("unconfigured_public")}</p></div>` : o === "overview" ? l`
            ${i && this._setupStep ? l`<div class="empty"><p>${this._t("setup_intro")}</p>
              <p>${Ie.map((d) => this._t(d)).join(" \u2192 ")}</p>
              <button @click=${() => this._startSetup()}>${this._t("continue_setup")}</button></div>` : ""}
            ${this._renderAutomations(t)}` : o === "todo" ? this._renderTodo() : o === "automations" ? l`${i ? this._renderAdmin(o) : ""}
                ${this._renderAutomations(t)}` : o === "people" ? l`${this._renderAdmin(o)}${this._renderAuthority()}` : this._renderAdmin(o)}
      </main>${i && o !== "system" ? l`<aside>${this._renderInspector()}</aside>` : ""}</div>
      ${this._renderActionDialog()}
      ${this._toast ? l`<div class="toast" role="status">${this._toast}</div>` : ""}</div>`;
  }
  // Mockup tokens of D-I6-5 mapped onto HA theme variables; map-only tokens wait for the map.
  static styles = ce`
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
customElements.define("heima-v3-panel", Ne);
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
