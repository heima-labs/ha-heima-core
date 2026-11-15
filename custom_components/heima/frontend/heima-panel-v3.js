// node_modules/@lit/reactive-element/css-tag.js
var H = globalThis, T = H.ShadowRoot && (H.ShadyCSS === void 0 || H.ShadyCSS.nativeShadow) && "adoptedStyleSheets" in Document.prototype && "replace" in CSSStyleSheet.prototype, V = Symbol(), ve = /* @__PURE__ */ new WeakMap(), C = class {
  constructor(e, t, i) {
    if (this._$cssResult$ = !0, i !== V) throw Error("CSSResult is not constructable. Use `unsafeCSS` or `css` instead.");
    this.cssText = e, this.t = t;
  }
  get styleSheet() {
    let e = this.o, t = this.t;
    if (T && e === void 0) {
      let i = t !== void 0 && t.length === 1;
      i && (e = ve.get(t)), e === void 0 && ((this.o = e = new CSSStyleSheet()).replaceSync(this.cssText), i && ve.set(t, e));
    }
    return e;
  }
  toString() {
    return this.cssText;
  }
}, be = (o) => new C(typeof o == "string" ? o : o + "", void 0, V), Q = (o, ...e) => {
  let t = o.length === 1 ? o[0] : e.reduce((i, r, s) => i + ((n) => {
    if (n._$cssResult$ === !0) return n.cssText;
    if (typeof n == "number") return n;
    throw Error("Value passed to 'css' function must be a 'css' function result: " + n + ". Use 'unsafeCSS' to pass non-literal values, but take care to ensure page security.");
  })(r) + o[s + 1], o[0]);
  return new C(t, o, V);
}, ye = (o, e) => {
  if (T) o.adoptedStyleSheets = e.map((t) => t instanceof CSSStyleSheet ? t : t.styleSheet);
  else for (let t of e) {
    let i = document.createElement("style"), r = H.litNonce;
    r !== void 0 && i.setAttribute("nonce", r), i.textContent = t.cssText, o.appendChild(i);
  }
}, K = T ? (o) => o : (o) => o instanceof CSSStyleSheet ? ((e) => {
  let t = "";
  for (let i of e.cssRules) t += i.cssText;
  return be(t);
})(o) : o;

// node_modules/@lit/reactive-element/reactive-element.js
var { is: lt, defineProperty: ct, getOwnPropertyDescriptor: _t, getOwnPropertyNames: ht, getOwnPropertySymbols: ut, getPrototypeOf: pt } = Object, N = globalThis, $e = N.trustedTypes, ft = $e ? $e.emptyScript : "", mt = N.reactiveElementPolyfillSupport, R = (o, e) => o, J = { toAttribute(o, e) {
  switch (e) {
    case Boolean:
      o = o ? ft : null;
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
} }, xe = (o, e) => !lt(o, e), we = { attribute: !0, type: String, converter: J, reflect: !1, useDefault: !1, hasChanged: xe };
Symbol.metadata ??= Symbol("metadata"), N.litPropertyMetadata ??= /* @__PURE__ */ new WeakMap();
var f = class extends HTMLElement {
  static addInitializer(e) {
    this._$Ei(), (this.l ??= []).push(e);
  }
  static get observedAttributes() {
    return this.finalize(), this._$Eh && [...this._$Eh.keys()];
  }
  static createProperty(e, t = we) {
    if (t.state && (t.attribute = !1), this._$Ei(), this.prototype.hasOwnProperty(e) && ((t = Object.create(t)).wrapped = !0), this.elementProperties.set(e, t), !t.noAccessor) {
      let i = Symbol(), r = this.getPropertyDescriptor(e, i, t);
      r !== void 0 && ct(this.prototype, e, r);
    }
  }
  static getPropertyDescriptor(e, t, i) {
    let { get: r, set: s } = _t(this.prototype, e) ?? { get() {
      return this[t];
    }, set(n) {
      this[t] = n;
    } };
    return { get: r, set(n) {
      let d = r?.call(this);
      s?.call(this, n), this.requestUpdate(e, d, i);
    }, configurable: !0, enumerable: !0 };
  }
  static getPropertyOptions(e) {
    return this.elementProperties.get(e) ?? we;
  }
  static _$Ei() {
    if (this.hasOwnProperty(R("elementProperties"))) return;
    let e = pt(this);
    e.finalize(), e.l !== void 0 && (this.l = [...e.l]), this.elementProperties = new Map(e.elementProperties);
  }
  static finalize() {
    if (this.hasOwnProperty(R("finalized"))) return;
    if (this.finalized = !0, this._$Ei(), this.hasOwnProperty(R("properties"))) {
      let t = this.properties, i = [...ht(t), ...ut(t)];
      for (let r of i) this.createProperty(r, t[r]);
    }
    let e = this[Symbol.metadata];
    if (e !== null) {
      let t = litPropertyMetadata.get(e);
      if (t !== void 0) for (let [i, r] of t) this.elementProperties.set(i, r);
    }
    this._$Eh = /* @__PURE__ */ new Map();
    for (let [t, i] of this.elementProperties) {
      let r = this._$Eu(t, i);
      r !== void 0 && this._$Eh.set(r, t);
    }
    this.elementStyles = this.finalizeStyles(this.styles);
  }
  static finalizeStyles(e) {
    let t = [];
    if (Array.isArray(e)) {
      let i = new Set(e.flat(1 / 0).reverse());
      for (let r of i) t.unshift(K(r));
    } else e !== void 0 && t.push(K(e));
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
    return ye(e, this.constructor.elementStyles), e;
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
    let i = this.constructor.elementProperties.get(e), r = this.constructor._$Eu(e, i);
    if (r !== void 0 && i.reflect === !0) {
      let s = (i.converter?.toAttribute !== void 0 ? i.converter : J).toAttribute(t, i.type);
      this._$Em = e, s == null ? this.removeAttribute(r) : this.setAttribute(r, s), this._$Em = null;
    }
  }
  _$AK(e, t) {
    let i = this.constructor, r = i._$Eh.get(e);
    if (r !== void 0 && this._$Em !== r) {
      let s = i.getPropertyOptions(r), n = typeof s.converter == "function" ? { fromAttribute: s.converter } : s.converter?.fromAttribute !== void 0 ? s.converter : J;
      this._$Em = r;
      let d = n.fromAttribute(t, s.type);
      this[r] = d ?? this._$Ej?.get(r) ?? d, this._$Em = null;
    }
  }
  requestUpdate(e, t, i, r = !1, s) {
    if (e !== void 0) {
      let n = this.constructor;
      if (r === !1 && (s = this[e]), i ??= n.getPropertyOptions(e), !((i.hasChanged ?? xe)(s, t) || i.useDefault && i.reflect && s === this._$Ej?.get(e) && !this.hasAttribute(n._$Eu(e, i)))) return;
      this.C(e, t, i);
    }
    this.isUpdatePending === !1 && (this._$ES = this._$EP());
  }
  C(e, t, { useDefault: i, reflect: r, wrapped: s }, n) {
    i && !(this._$Ej ??= /* @__PURE__ */ new Map()).has(e) && (this._$Ej.set(e, n ?? t ?? this[e]), s !== !0 || n !== void 0) || (this._$AL.has(e) || (this.hasUpdated || i || (t = void 0), this._$AL.set(e, t)), r === !0 && this._$Em !== e && (this._$Eq ??= /* @__PURE__ */ new Set()).add(e));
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
        for (let [r, s] of this._$Ep) this[r] = s;
        this._$Ep = void 0;
      }
      let i = this.constructor.elementProperties;
      if (i.size > 0) for (let [r, s] of i) {
        let { wrapped: n } = s, d = this[r];
        n !== !0 || this._$AL.has(r) || d === void 0 || this.C(r, void 0, s, d);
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
f.elementStyles = [], f.shadowRootOptions = { mode: "open" }, f[R("elementProperties")] = /* @__PURE__ */ new Map(), f[R("finalized")] = /* @__PURE__ */ new Map(), mt?.({ ReactiveElement: f }), (N.reactiveElementVersions ??= []).push("2.1.2");

// node_modules/lit-html/lit-html.js
var oe = globalThis, Ae = (o) => o, q = oe.trustedTypes, ke = q ? q.createPolicy("lit-html", { createHTML: (o) => o }) : void 0, Pe = "$lit$", v = `lit$${Math.random().toFixed(9).slice(2)}$`, Oe = "?" + v, gt = `<${Oe}>`, w = document, O = () => w.createComment(""), z = (o) => o === null || typeof o != "object" && typeof o != "function", re = Array.isArray, vt = (o) => re(o) || typeof o?.[Symbol.iterator] == "function", Y = `[ \t\n\f\r]`, P = /<(?:(!--|\/[^a-zA-Z])|(\/?[a-zA-Z][^>\s]*)|(\/?$))/g, Se = /-->/g, Ee = />/g, y = RegExp(`>|${Y}(?:([^\\s"'>=/]+)(${Y}*=${Y}*(?:[^ \t\n\f\r"'\`<>=]|("|')|))|$)`, "g"), je = /'/g, Ce = /"/g, ze = /^(?:script|style|textarea|title)$/i, se = (o) => (e, ...t) => ({ _$litType$: o, strings: e, values: t }), a = se(1), Rt = se(2), Pt = se(3), x = Symbol.for("lit-noChange"), u = Symbol.for("lit-nothing"), Re = /* @__PURE__ */ new WeakMap(), $ = w.createTreeWalker(w, 129);
function De(o, e) {
  if (!re(o) || !o.hasOwnProperty("raw")) throw Error("invalid template strings array");
  return ke !== void 0 ? ke.createHTML(e) : e;
}
var bt = (o, e) => {
  let t = o.length - 1, i = [], r, s = e === 2 ? "<svg>" : e === 3 ? "<math>" : "", n = P;
  for (let d = 0; d < t; d++) {
    let l = o[d], _, h, c = -1, p = 0;
    for (; p < l.length && (n.lastIndex = p, h = n.exec(l), h !== null); ) p = n.lastIndex, n === P ? h[1] === "!--" ? n = Se : h[1] !== void 0 ? n = Ee : h[2] !== void 0 ? (ze.test(h[2]) && (r = RegExp("</" + h[2], "g")), n = y) : h[3] !== void 0 && (n = y) : n === y ? h[0] === ">" ? (n = r ?? P, c = -1) : h[1] === void 0 ? c = -2 : (c = n.lastIndex - h[2].length, _ = h[1], n = h[3] === void 0 ? y : h[3] === '"' ? Ce : je) : n === Ce || n === je ? n = y : n === Se || n === Ee ? n = P : (n = y, r = void 0);
    let g = n === y && o[d + 1].startsWith("/>") ? " " : "";
    s += n === P ? l + gt : c >= 0 ? (i.push(_), l.slice(0, c) + Pe + l.slice(c) + v + g) : l + v + (c === -2 ? d : g);
  }
  return [De(o, s + (o[t] || "<?>") + (e === 2 ? "</svg>" : e === 3 ? "</math>" : "")), i];
}, D = class o {
  constructor({ strings: e, _$litType$: t }, i) {
    let r;
    this.parts = [];
    let s = 0, n = 0, d = e.length - 1, l = this.parts, [_, h] = bt(e, t);
    if (this.el = o.createElement(_, i), $.currentNode = this.el.content, t === 2 || t === 3) {
      let c = this.el.content.firstChild;
      c.replaceWith(...c.childNodes);
    }
    for (; (r = $.nextNode()) !== null && l.length < d; ) {
      if (r.nodeType === 1) {
        if (r.hasAttributes()) for (let c of r.getAttributeNames()) if (c.endsWith(Pe)) {
          let p = h[n++], g = r.getAttribute(c).split(v), I = /([.?@])?(.*)/.exec(p);
          l.push({ type: 1, index: s, name: I[2], strings: g, ctor: I[1] === "." ? Z : I[1] === "?" ? ee : I[1] === "@" ? te : E }), r.removeAttribute(c);
        } else c.startsWith(v) && (l.push({ type: 6, index: s }), r.removeAttribute(c));
        if (ze.test(r.tagName)) {
          let c = r.textContent.split(v), p = c.length - 1;
          if (p > 0) {
            r.textContent = q ? q.emptyScript : "";
            for (let g = 0; g < p; g++) r.append(c[g], O()), $.nextNode(), l.push({ type: 2, index: ++s });
            r.append(c[p], O());
          }
        }
      } else if (r.nodeType === 8) if (r.data === Oe) l.push({ type: 2, index: s });
      else {
        let c = -1;
        for (; (c = r.data.indexOf(v, c + 1)) !== -1; ) l.push({ type: 7, index: s }), c += v.length - 1;
      }
      s++;
    }
  }
  static createElement(e, t) {
    let i = w.createElement("template");
    return i.innerHTML = e, i;
  }
};
function S(o, e, t = o, i) {
  if (e === x) return e;
  let r = i !== void 0 ? t._$Co?.[i] : t._$Cl, s = z(e) ? void 0 : e._$litDirective$;
  return r?.constructor !== s && (r?._$AO?.(!1), s === void 0 ? r = void 0 : (r = new s(o), r._$AT(o, t, i)), i !== void 0 ? (t._$Co ??= [])[i] = r : t._$Cl = r), r !== void 0 && (e = S(o, r._$AS(o, e.values), r, i)), e;
}
var X = class {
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
    let { el: { content: t }, parts: i } = this._$AD, r = (e?.creationScope ?? w).importNode(t, !0);
    $.currentNode = r;
    let s = $.nextNode(), n = 0, d = 0, l = i[0];
    for (; l !== void 0; ) {
      if (n === l.index) {
        let _;
        l.type === 2 ? _ = new U(s, s.nextSibling, this, e) : l.type === 1 ? _ = new l.ctor(s, l.name, l.strings, this, e) : l.type === 6 && (_ = new ie(s, this, e)), this._$AV.push(_), l = i[++d];
      }
      n !== l?.index && (s = $.nextNode(), n++);
    }
    return $.currentNode = w, r;
  }
  p(e) {
    let t = 0;
    for (let i of this._$AV) i !== void 0 && (i.strings !== void 0 ? (i._$AI(e, i, t), t += i.strings.length - 2) : i._$AI(e[t])), t++;
  }
}, U = class o {
  get _$AU() {
    return this._$AM?._$AU ?? this._$Cv;
  }
  constructor(e, t, i, r) {
    this.type = 2, this._$AH = u, this._$AN = void 0, this._$AA = e, this._$AB = t, this._$AM = i, this.options = r, this._$Cv = r?.isConnected ?? !0;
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
    e = S(this, e, t), z(e) ? e === u || e == null || e === "" ? (this._$AH !== u && this._$AR(), this._$AH = u) : e !== this._$AH && e !== x && this._(e) : e._$litType$ !== void 0 ? this.$(e) : e.nodeType !== void 0 ? this.T(e) : vt(e) ? this.k(e) : this._(e);
  }
  O(e) {
    return this._$AA.parentNode.insertBefore(e, this._$AB);
  }
  T(e) {
    this._$AH !== e && (this._$AR(), this._$AH = this.O(e));
  }
  _(e) {
    this._$AH !== u && z(this._$AH) ? this._$AA.nextSibling.data = e : this.T(w.createTextNode(e)), this._$AH = e;
  }
  $(e) {
    let { values: t, _$litType$: i } = e, r = typeof i == "number" ? this._$AC(e) : (i.el === void 0 && (i.el = D.createElement(De(i.h, i.h[0]), this.options)), i);
    if (this._$AH?._$AD === r) this._$AH.p(t);
    else {
      let s = new X(r, this), n = s.u(this.options);
      s.p(t), this.T(n), this._$AH = s;
    }
  }
  _$AC(e) {
    let t = Re.get(e.strings);
    return t === void 0 && Re.set(e.strings, t = new D(e)), t;
  }
  k(e) {
    re(this._$AH) || (this._$AH = [], this._$AR());
    let t = this._$AH, i, r = 0;
    for (let s of e) r === t.length ? t.push(i = new o(this.O(O()), this.O(O()), this, this.options)) : i = t[r], i._$AI(s), r++;
    r < t.length && (this._$AR(i && i._$AB.nextSibling, r), t.length = r);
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
  constructor(e, t, i, r, s) {
    this.type = 1, this._$AH = u, this._$AN = void 0, this.element = e, this.name = t, this._$AM = r, this.options = s, i.length > 2 || i[0] !== "" || i[1] !== "" ? (this._$AH = Array(i.length - 1).fill(new String()), this.strings = i) : this._$AH = u;
  }
  _$AI(e, t = this, i, r) {
    let s = this.strings, n = !1;
    if (s === void 0) e = S(this, e, t, 0), n = !z(e) || e !== this._$AH && e !== x, n && (this._$AH = e);
    else {
      let d = e, l, _;
      for (e = s[0], l = 0; l < s.length - 1; l++) _ = S(this, d[i + l], t, l), _ === x && (_ = this._$AH[l]), n ||= !z(_) || _ !== this._$AH[l], _ === u ? e = u : e !== u && (e += (_ ?? "") + s[l + 1]), this._$AH[l] = _;
    }
    n && !r && this.j(e);
  }
  j(e) {
    e === u ? this.element.removeAttribute(this.name) : this.element.setAttribute(this.name, e ?? "");
  }
}, Z = class extends E {
  constructor() {
    super(...arguments), this.type = 3;
  }
  j(e) {
    this.element[this.name] = e === u ? void 0 : e;
  }
}, ee = class extends E {
  constructor() {
    super(...arguments), this.type = 4;
  }
  j(e) {
    this.element.toggleAttribute(this.name, !!e && e !== u);
  }
}, te = class extends E {
  constructor(e, t, i, r, s) {
    super(e, t, i, r, s), this.type = 5;
  }
  _$AI(e, t = this) {
    if ((e = S(this, e, t, 0) ?? u) === x) return;
    let i = this._$AH, r = e === u && i !== u || e.capture !== i.capture || e.once !== i.once || e.passive !== i.passive, s = e !== u && (i === u || r);
    r && this.element.removeEventListener(this.name, this, i), s && this.element.addEventListener(this.name, this, e), this._$AH = e;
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
    S(this, e);
  }
};
var yt = oe.litHtmlPolyfillSupport;
yt?.(D, U), (oe.litHtmlVersions ??= []).push("3.3.3");
var Ue = (o, e, t) => {
  let i = t?.renderBefore ?? e, r = i._$litPart$;
  if (r === void 0) {
    let s = t?.renderBefore ?? null;
    i._$litPart$ = r = new U(e.insertBefore(O(), s), s, void 0, t ?? {});
  }
  return r._$AI(o), r;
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
    this.hasUpdated || (this.renderOptions.isConnected = this.isConnected), super.update(e), this._$Do = Ue(t, this.renderRoot, this.renderOptions);
  }
  connectedCallback() {
    super.connectedCallback(), this._$Do?.setConnected(!0);
  }
  disconnectedCallback() {
    super.disconnectedCallback(), this._$Do?.setConnected(!1);
  }
  render() {
    return x;
  }
};
b._$litElement$ = !0, b.finalized = !0, ne.litElementHydrateSupport?.({ LitElement: b });
var $t = ne.litElementPolyfillSupport;
$t?.({ LitElement: b });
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
  "field.formula_id": "Formula",
  "field.input": "Input",
  "field.produces": "Output fact type",
  "field.source_unit": "Source unit",
  "field.direction": "Direction",
  "field.entry_threshold": "Entry threshold",
  "field.exit_threshold": "Exit threshold",
  "kind.sensor.numeric": "numeric Sensor (lux)",
  "kind.fusion_rule.hysteresis": "threshold condition (dark)",
  add_ambient_dark: "Act only when dark"
};

// frontend/locales/it.json
var Ie = {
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
  "field.formula_id": "Formula",
  "field.input": "Ingresso",
  "field.produces": "Tipo di fatto in uscita",
  "field.source_unit": "Unit\xE0 sorgente",
  "field.direction": "Direzione",
  "field.entry_threshold": "Soglia di entrata",
  "field.exit_threshold": "Soglia di uscita",
  "kind.sensor.numeric": "Sensor numerico (lux)",
  "kind.fusion_rule.hysteresis": "condizione a soglia (buio)",
  add_ambient_dark: "Agisci solo quando \xE8 buio"
};

// frontend/src/addresses.js
var A = Object.freeze({
  overview: {},
  todo: {},
  house: { room: !0, opening: !0, zone: !0, map: !1 },
  devices: { sensor: !0, actuator: !0, fusion_rule: !0 },
  people: { person: !0, consent_authority: !1 },
  automations: { reaction: !0, proposal: !0, guard_profile: !0 }
}), He = Object.freeze(Object.keys(A).filter((o) => o !== "todo"));
function F(o) {
  let e;
  try {
    e = new URL(o, "http://heima.local");
  } catch {
    return { section: "overview" };
  }
  let t = e.pathname.split("/").filter(Boolean);
  if (t[0] !== "heima" || t.length > 4 || !Object.hasOwn(A, t[1])) return { section: "overview" };
  let i = t[1];
  if (t.length === 2) return { section: i };
  let r = t[2];
  if (!Object.hasOwn(A[i], r)) return { section: "overview" };
  if (t.length === 3) return { section: i, type: r };
  if (!A[i][r]) return { section: "overview" };
  let s;
  try {
    s = decodeURIComponent(t[3]);
  } catch {
    return { section: "overview" };
  }
  return s ? { section: i, type: r, id: s } : { section: "overview" };
}
function Te(o, e, t) {
  return Object.hasOwn(A, o) ? e === void 0 ? `/heima/${o}` : Object.hasOwn(A[o], e) ? t === void 0 ? `/heima/${o}/${e}` : !A[o][e] || !t ? "/heima/overview" : `/heima/${o}/${e}/${encodeURIComponent(t)}` : "/heima/overview" : "/heima/overview";
}

// frontend/src/state.js
function Ne(o, e) {
  return e ? o.composed_generation_id === null ? "unconfigured" : "ready" : "unreachable";
}
function qe(o, e) {
  return o === "error" ? e.includes("administrator") ? "health_error_admin" : "health_error_public" : o === "degraded" && e.includes("administrator") ? "health_degraded" : null;
}
function Me(o) {
  let e = Object.entries(o?.entities || {}).find(
    ([, i]) => i.platform === "heima" && i.translation_key === "health"
  ), t = e?.[1].entity_id || e?.[0];
  return t ? o?.states?.[t]?.state : void 0;
}

// frontend/src/forms.js
var le = Object.freeze({
  house: ["room"],
  devices: ["sensor", "actuator", "fusion_rule"],
  people: ["person"],
  automations: ["guard_profile", "reaction"]
}), Fe = Object.freeze({
  room: "room_id",
  sensor: "sensor_id",
  actuator: "actuator_id",
  fusion_rule: "fusion_id",
  person: "ha_person_id"
}), ce = Object.freeze([
  "to_true",
  "to_false",
  "unavailable_grace",
  "maximum_delay_seconds",
  "minimum_delay_seconds",
  "seed_delay_seconds",
  "hold_duration",
  "support"
]);
function Le(o) {
  return o === "reaction" || o === "guard_profile" ? "layer5" : "layer2";
}
var ae = "numeric.hysteresis_condition.v1", We = Object.freeze({ sensor: ["numeric"], fusion_rule: ["hysteresis"] });
function At(o) {
  return {
    capability_id: "ambient_dark",
    version: "1",
    fact_type: "",
    where: { scope: "room", room_id: o?.room_id ?? "" }
  };
}
function Be(o) {
  if (o.bindings.some((t) => t.capability_id === "ambient_dark")) return o;
  let e = structuredClone(o);
  return e.bindings.unshift(At(e.subject)), e;
}
function _e(o, e, t = null) {
  let i = { scope: "room", room_id: "" };
  if (o === "sensor" && t === "numeric") return {
    sensor_id: "",
    entity_id: "",
    where: i,
    fact_type: "",
    unit: "lx"
  };
  if (o === "fusion_rule" && t === "hysteresis") return {
    fusion_id: "",
    formula_id: ae,
    input: { fact_type: "", where: i },
    configuration: { source_unit: "lx", direction: "below", entry_threshold: 20, exit_threshold: 40 },
    produces: ""
  };
  switch (o) {
    case "room":
      return { room_id: "", ha_area_id: null, display_name: "", floor: 0, enclosure: "interior" };
    case "sensor":
      return {
        sensor_id: "",
        entity_id: "",
        where: i,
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
        where: i,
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
        inputs: [{ fact_type: "", where: i }],
        configuration: { bindings: [{
          input_index: 0,
          role: "primary",
          true_weight: 1,
          false_weight: 1,
          required_for_false: !0
        }], true_threshold: 1, false_threshold: 1 },
        where: i,
        stability: { to_true: null, to_false: null, unavailable_grace: null }
      };
    case "person":
      return { ha_person_id: "", household_role: "resident", ha_user_id: null };
    case "guard_profile":
      return { subject: i, bindings: [{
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
        subject: i,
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
      } : null;
    default:
      return null;
  }
}
function he(o, e, t) {
  return {
    owner_layer: Le(o),
    object_kind: o,
    object_id: e,
    operation: "add",
    expected_fingerprint: null,
    payload: t
  };
}
function m(o) {
  return Array.isArray(o) ? o.map(m) : o === null || typeof o != "object" ? o : Object.hasOwn(o, "$fields") ? m(o.$fields) : Object.hasOwn(o, "$map") ? Object.fromEntries(
    o.$map.map(([e, t]) => [e, m(t)])
  ) : Object.hasOwn(o, "$set") ? o.$set.map(m) : o.$type === "PreparedPayload" ? m(o.value) : Object.fromEntries(Object.entries(o).map(([e, t]) => [e, m(t)]));
}
function Ge(o, e) {
  let t = e.$fields;
  if (o === "reaction" || o === "guard_profile") {
    let r = o === "reaction" ? e.configuration : e.definition, s = _e(o, o === "reaction" ? {
      reaction_descriptor_id: r.reaction_descriptor_id,
      version: r.reaction_descriptor_version,
      permitted_direct_envelope: r.canonical_envelope,
      legal_action_intents: [r.bundle[0]?.action_intent]
    } : null), n = Object.fromEntries(Object.keys(s).filter((d) => Object.hasOwn(r, d)).map((d) => [d, structuredClone(r[d])]));
    if (o === "reaction") for (let d of ["minimum_delay_seconds", "seed_delay_seconds"])
      Object.hasOwn(r, d) && (n[d] = r[d]);
    return o === "reaction" && (n.display_name = e.display_name ?? null), n;
  }
  let i = m(t);
  return o === "room" || o === "person" ? i : o === "sensor" && i.sensor_input.unit_contract ? {
    sensor_id: i.sensor_input.read.sensor_id,
    entity_id: i.sensor_input.read.binding.entity_id,
    where: { scope: i.where.scope, room_id: i.where.room_id },
    fact_type: i.fact_type,
    unit: i.sensor_input.unit_contract.canonical_unit
  } : o === "fusion_rule" && i.strategy.formula_id === ae ? {
    fusion_id: i.fusion_id,
    formula_id: ae,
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
    inputs: i.inputs.map((r) => ({
      fact_type: r.fact_type,
      where: { scope: r.where.scope, room_id: r.where.room_id }
    })),
    configuration: i.strategy.configuration,
    where: { scope: i.where.scope, room_id: i.where.room_id },
    stability: Object.fromEntries(["to_true", "to_false", "unavailable_grace"].map((r) => [r, i.stability[r]?.seconds ?? null]))
  } : null;
}
function L(o, e, t = null) {
  return {
    owner_layer: Le(o.object_kind),
    object_kind: o.object_kind,
    object_id: o.object_id,
    operation: e,
    expected_fingerprint: o.fingerprint,
    payload: e === "remove" ? null : t
  };
}
function Ve(o, e) {
  return {
    owner_layer: "layer5",
    object_kind: "reaction",
    object_id: o.object_id,
    operation: "rename",
    expected_fingerprint: o.fingerprint,
    payload: { display_name: e === "" ? null : e }
  };
}
function W(o, e, t = "") {
  return Fe[o] ? e[Fe[o]] : t;
}
function Qe(o, e, t) {
  let i = structuredClone(o), r = e.slice(1).split("/"), s = i;
  for (let l of r.slice(0, -1)) s = s[l];
  let n = r.at(-1), d = s[n];
  return s[n] = typeof d == "boolean" ? t === "true" : typeof d == "number" ? t === "" ? null : Number(t) : d === null ? t === "" ? null : ce.includes(n) ? Number(t) : t : t, n === "scope" && Object.hasOwn(s, "room_id") && (t === "casa" ? s.room_id = null : t === "room" && s.room_id === null && (s.room_id = "")), r[0] === "subject" && i.trigger && (i.trigger.where = structuredClone(i.subject)), e === "/timing_path_id" && (t ? (i.minimum_delay_seconds ??= null, i.seed_delay_seconds ??= null, i.trigger.from_value = "present", i.trigger.to_value = "absent") : (i.timing_path_id = null, delete i.minimum_delay_seconds, delete i.seed_delay_seconds, i.maximum_delay_seconds = null)), i;
}
function j(o, e) {
  let t = (i) => [i.owner_layer, i.object_kind, i.object_id].join("\0");
  return [...o.filter((i) => t(i) !== t(e)), e].sort((i, r) => t(i) < t(r) ? -1 : t(i) > t(r) ? 1 : 0);
}
function k(o, e) {
  return { base_composed_generation_id: o, edits: e };
}
function ue(o) {
  let e = o[0]?.composed_generation_id;
  if (e === void 0 || o.some((t) => t.composed_generation_id !== e))
    throw new Error("Inconsistent object query generation");
  return e;
}
function B(o, e) {
  return o.object_kind !== e.kind || o.object_id !== e.id;
}
function Ke(o, e, t) {
  return o.filter((i) => !B(i, t) && i.field_path === e);
}
function de(o, e = "", t = /* @__PURE__ */ new Set()) {
  for (let [i, r] of Object.entries(o)) {
    let s = `${e}/${i}`;
    t.add(s), !(i === "canonical_envelope" || r === null || typeof r != "object") && (Array.isArray(r) ? r.forEach((n, d) => {
      t.add(`${s}/${d}`), n !== null && typeof n == "object" && de(n, `${s}/${d}`, t);
    }) : de(r, s, t));
  }
  return t;
}
function G(o, e, t) {
  let i = de(e);
  return o.filter((r) => B(r, t) || r.field_path === null || !i.has(r.field_path));
}

// frontend/src/change-set.js
function Je(o) {
  return o.length > 0;
}
function pe(o) {
  return !!o?.impact && o.errors.length === 0;
}
function Ye(o) {
  return o.impact.entries.length ? o.impact_fingerprint : null;
}
function Xe(o, e = globalThis.crypto) {
  return o || (e.randomUUID ? e.randomUUID() : Array.from(e.getRandomValues(new Uint8Array(16)), (t) => t.toString(16).padStart(2, "0")).join(""));
}
function Ze(o, e) {
  let t = [];
  return { edits: o.map((r) => {
    let s = (e[r.object_kind] || []).find(
      (n) => n.object_id === r.object_id
    );
    return r.operation === "add" ? (s && t.push({ edit: r, current: s }), r) : ((!s || s.fingerprint !== r.expected_fingerprint) && t.push({ edit: r, current: s || null }), r);
  }), conflicts: t };
}
function et(o, e) {
  return o.filter((t) => !(t.owner_layer === e.owner_layer && t.object_kind === e.object_kind && t.object_id === e.object_id));
}

// frontend/src/governance.js
function fe(o, e, t) {
  let i = new Set(o.person_ids.filter((s) => !e.includes(s))), r = o.current_grants.filter((s) => i.has(s.granted_by_person_id));
  return r.some((s) => !t[`${s.reaction_id}\0${s.granted_by}`]) ? null : r.map((s) => ({
    reaction_id: s.reaction_id,
    granted_by: s.granted_by,
    disposition: t[`${s.reaction_id}\0${s.granted_by}`]
  }));
}
function tt(o, e, t, i, r, s) {
  let n = { operation_id: s, correlation_id: s };
  return o === "stage_authority" ? {
    type: "heima/v3/consent_authority/stage",
    ...n,
    expected_authority_generation_id: t.authority_generation_id,
    person_ids: i,
    dispositions: r
  } : {
    type: `heima/v3/reactions/${o === "grant" || o === "revoke" ? "set_consent" : "promote"}`,
    ...n,
    reaction_id: e.reaction_id,
    expected_configuration_generation_id: e.configuration_generation_id,
    expected_authority_transition_id: e.authority_transition_id,
    ...o === "grant" || o === "revoke" ? { household_consent: o === "grant" } : {}
  };
}
function it(o) {
  return o.mode === "notification_only" && !!o.configuration_generation_id;
}
function ot(o) {
  return !!o.configuration_generation_id && o.authority_transition_id != null;
}
function rt(o) {
  return {
    automatic: "on",
    notification_only: "held",
    authorized_awaiting_household_consent: "held",
    configuration_invalid: "bad"
  }[o] || "off";
}

// frontend/src/setup.js
var me = Object.freeze(["house", "devices", "people", "automations"]);
function st(o) {
  return (o.room || []).length ? ["sensor", "actuator", "fusion_rule"].some((e) => (o[e] || []).length) ? (o.person || []).length ? (o.reaction || []).length ? null : "automations" : "people" : "devices" : "house";
}

// frontend/src/avatar.js
var nt = "/heima_static/avatar/";
function at(o) {
  return { still: `${nt}${o.season}_${o.state}.webp`, animated: `${nt}${o.state}.gif` };
}
function dt(o, e) {
  return e("avatar_alt", { state: e(`avatar_state.${o.state}`), season: e(`avatar_season.${o.season}`) });
}

// frontend/src/panel.js
var kt = { en: M, it: Ie }, ge = class extends b {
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
    _busyAction: { state: !0 },
    _toast: { state: !0 }
  };
  constructor() {
    super(), this._session = null, this._reachable = !1, this._address = F(window.location.href), this._loading = !1, this._items = {}, this._selected = null, this._renameName = "", this._draft = null, this._errors = [], this._dataError = !1, this._descriptors = [], this._validationUnavailable = !1, this._loadingData = !1, this._edits = [], this._baseGeneration = void 0, this._loadSerial = 0, this._validateSerial = 0, this._preview = null, this._changeError = null, this._conflicts = [], this._busyChange = !1, this._operationId = null, this._overview = null, this._todo = null, this._readError = !1, this._setupStep = void 0, this._setupActive = !1, this._authoritySelection = null, this._dispositionChoices = {}, this._pendingAction = null, this._actionError = null, this._busyAction = !1, this._toast = null, this._onBeforeUnload = (e) => {
      Je(this._edits) && (e.preventDefault(), e.returnValue = "");
    }, this._onPopState = () => {
      this._selected = null, this._address = F(window.location.href);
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
    return ((kt[i] || M)[e] || M[e] || "").replace(/\{([a-z_]+)\}/g, (s, n) => String(t[n] ?? ""));
  }
  _showToast() {
    this._toast = this._t("toast_done"), clearTimeout(this._toastTimer), this._toastTimer = setTimeout(() => {
      this._toast = null;
    }, 2800);
  }
  _navigate(e, t, i) {
    let r = Te(e, t, i);
    window.history.pushState({}, "", r), this._address = F(r), this._selected = null, this._draft = null, this._errors = [], (e === "overview" || e === "todo" || e === "automations") && this._loadPanelReads();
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
        this._setupStep = st(Object.fromEntries(e.map((i, r) => [i, t[r].objects]))), this._setupActive && this._setupStep && this._navigate(this._setupStep), this._setupStep || (this._setupActive = !1);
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
    let i = this._overview?.consent_authority, r = this._authoritySelection || [], s = e === "stage_authority" ? fe(i, r, this._dispositionChoices) : null;
    if (e === "stage_authority" && s === null) return;
    let n = crypto.randomUUID();
    this._pendingAction = { action: e, item: t, command: tt(
      e,
      t,
      i,
      r,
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
        this._pendingAction = null, this._authoritySelection = null, this._dispositionChoices = {}, this._showToast(), await this._loadSession(), await this._loadPanelReads();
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
      let r = await Promise.all(t.map((d) => this.hass.callWS({ type: "heima/v3/objects/list", object_kind: d }))), s = this._address.section === "automations" ? (await this.hass.callWS({ type: "heima/v3/reactions/descriptors" })).descriptors : [];
      if (i !== this._loadSerial) return;
      let n = ue(r);
      if (this._edits.length || (this._baseGeneration = n), this._items = Object.fromEntries(t.map((d, l) => [d, r[l].objects])), this._descriptors = s, this._selected = null, this._address.id) {
        let d = await this.hass.callWS({
          type: "heima/v3/objects/get",
          object_kind: this._address.type,
          object_id: this._address.id
        });
        if (d.composed_generation_id !== n) throw new Error("Stale object query");
        i === this._loadSerial && (this._selected = d.object, this._renameName = d.object?.definition?.display_name ?? "");
      }
    } catch {
      i === this._loadSerial && (this._dataError = !0);
    } finally {
      i === this._loadSerial && (this._loadingData = !1);
    }
  }
  _startDraft(e, t = null, i = null) {
    let r = _e(e, t, i);
    r && (this._draft = { kind: e, id: "", payload: r, descriptor: t }, this._errors = [], this._validationUnavailable = !1);
  }
  _editSelected() {
    let e = this._selected;
    if (!e) return;
    let t = e.object_kind === "reaction" ? this._descriptors.find((r) => r.reaction_descriptor_id === e.definition.configuration.reaction_descriptor_id) : null, i = Ge(e.object_kind, e.definition);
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
    this._draft = { ...this._draft, payload: Qe(this._draft.payload, e, t) }, this._validateDraft();
  }
  _changeArray(e, t) {
    let i = structuredClone(this._draft), r = e.slice(1).split("/"), s = i.payload;
    for (let n of r) s = s[n];
    t === null ? s.push(structuredClone(s[0])) : s.splice(t, 1), this._draft = i, this._validateDraft();
  }
  async _validateDraft() {
    let e = this._draft, t = e && W(e.kind, e.payload, e.id);
    if (!t) {
      this._errors = [];
      return;
    }
    let i = e.current ? L(e.current, "replace", e.payload) : he(e.kind, t, e.payload), r = j(this._edits, i), s = ++this._validateSerial;
    this._validationUnavailable = !1;
    try {
      let n = await this.hass.callWS({
        type: "heima/v3/change_set/validate_edit",
        edit: i,
        change_set: k(this._baseGeneration, r)
      });
      s === this._validateSerial && (this._errors = n.errors);
    } catch {
      s === this._validateSerial && (this._validationUnavailable = !0);
    }
  }
  async _stageDraft() {
    ++this._validateSerial;
    let { kind: e, id: t, payload: i } = this._draft, r = W(e, i, t);
    if (!r) {
      this._errors = [{ object_kind: e, object_id: r, field_path: null, code: "required", params: {} }];
      return;
    }
    let s = this._draft.current ? L(this._draft.current, "replace", i) : he(e, r, i), n = j(this._edits, s);
    try {
      let d = await this.hass.callWS({
        type: "heima/v3/change_set/validate_edit",
        edit: s,
        change_set: k(this._baseGeneration, n)
      });
      if (this._errors = d.errors, d.errors.length) return;
      this._edits = n, this._preview = null, this._operationId = null, this._changeError = null, this._draft = null, this._validationUnavailable = !1, this.requestUpdate();
    } catch {
      this._validationUnavailable = !0;
    }
  }
  async _stageReactionRename() {
    if (this._address.type !== "reaction" || !this._selected) return;
    let e = Ve(this._selected, this._renameName), t = j(this._edits, e);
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
  async _stageRemove() {
    if (!this._selected) return;
    let e = L(this._selected, "remove"), t = j(this._edits, e);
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
  _discardEdit(e) {
    this._edits = et(this._edits, e), this._conflicts = this._conflicts.filter((t) => t.edit !== e), this._conflicts.length || (this._changeError = null), this._preview = null, this._operationId = null, this.requestUpdate();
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
          change_set: k(this._baseGeneration, this._edits)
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
      let e = [...new Set(this._edits.map((d) => d.object_kind))], t = await Promise.all(e.map((d) => this.hass.callWS({ type: "heima/v3/objects/list", object_kind: d }))), i = ue(t), r = Object.fromEntries(e.map((d, l) => [d, t[l].objects])), { edits: s, conflicts: n } = Ze(this._edits, r);
      this._edits = s, this._conflicts = n, this._baseGeneration = i, this._preview = null, this._operationId = null, n.length ? this._changeError = "resolve_conflicts" : (this._changeError = null, this._busyChange = !1, await this._previewChanges()), this.requestUpdate();
    } catch {
      this._changeError = "rebase_failed";
    }
  }
  async _applyChanges() {
    if (!(!pe(this._preview) || this._conflicts.length || this._busyChange)) {
      this._busyChange = !0, this._changeError = null, this._operationId = Xe(this._operationId);
      try {
        await this.hass.callWS({
          type: "heima/v3/change_set/apply",
          change_set: k(this._baseGeneration, this._edits),
          impact_fingerprint: Ye(this._preview),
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
    return a`<section class="change-set" aria-label=${this._t("change_set")}>
      <strong>${this._t("staged_count", { count: this._edits.length })}</strong>
      <ul class="rows">${this._edits.map((t) => a`<li class="row">
        <span class="nm">${this._t(`operation.${t.operation}`)} ${this._t(`kind.${t.object_kind}`)}
          <code>${t.object_id}</code></span>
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
              ${this._t("open_related")}</button></p>`) : a`<p class="hint">${this._t("no_effects")}</p>`}</section>
        <section><h3>${this._t("blocking_errors")}</h3>
          ${e.errors.length ? e.errors.map((t) => a`<p role="alert">
            ${t.params?.reference_kind === "household_consent_authority" ? a`${this._t("remove_consent_authority_first", { id: t.object_id })}
                <button @click=${() => this._navigate("people")}>${this._t("open_related")}</button>` : a`${this._errorObject(t)} ${this._errorText(t)}`}
            ${t.field_path || ""}</p>`) : a`<p class="ok-item">${this._t("no_errors")}</p>`}</section>
        <button class="primary" ?disabled=${this._busyChange || !pe(e)}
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
    return Ke(this._errors, e, this._errorOwner()).map((t) => this._renderError(t));
  }
  _renderError(e) {
    return a`<span class="field-error" role="alert">${B(e, this._errorOwner()) ? a`${this._errorObject(e)} ` : ""}${this._errorText(e)}
      ${e.code === "out_of_range" && e.params?.min !== void 0 && e.params?.max !== void 0 ? this._t("staging_error.range_bounds", e.params) : ""}</span>`;
  }
  _renderField(e, t, i) {
    return Array.isArray(t) ? a`<fieldset><legend>${this._t(`field.${e}`)}</legend>
      ${this._renderErrors(i)}
      ${t.map((r, s) => a`<div class="array-item">
        ${this._renderErrors(`${i}/${s}`)}
        ${this._renderFields(r, `${i}/${s}`)}
        ${t.length > 1 ? a`<button @click=${() => this._changeArray(i, s)}>${this._t("remove_item")}</button>` : ""}</div>`)}
      ${t.length && i !== "/bindings" && (i !== "/bundle" || t.length < this._draft?.descriptor?.max_actuation_members) ? a`<button @click=${() => this._changeArray(i, null)}>${this._t("add_item")}</button>` : ""}
    </fieldset>` : e === "canonical_envelope" ? a`<fieldset><legend>${this._t(`field.${e}`)}</legend>
      <p>${this._t("descriptor_provided")}</p>${this._renderErrors(i)}</fieldset>` : t !== null && typeof t == "object" ? a`<fieldset>
      <legend>${this._t(`field.${e}`)}</legend>${this._renderErrors(i)}
      ${this._renderFields(t, i)}</fieldset>` : a`<label>${this._t(`field.${e}`)}
      ${e === "reaction_descriptor_id" || e === "reaction_descriptor_version" || e === "display_name" && this._draft?.current?.object_kind === "reaction" ? a`<input .value=${t === null ? "" : String(t)} readonly>` : e === "action_intent" ? a`<select .value=${t}
          @change=${(r) => this._setField(i, r.target.value)}>
          ${(this._draft?.descriptor?.legal_action_intents || []).map((r) => a`
            <option value=${r}>${this._t(`action_intent.${r}`)}</option>`)}</select>` : e === "timing_path_id" ? a`<select .value=${t || ""}
        @change=${(r) => this._setField(i, r.target.value)}>
        <option value="">${this._t("timing_path.none")}</option>
        ${Object.keys(this._draft?.descriptor?.delay_timer_paths || {}).map((r) => a`
          <option value=${r}>${this._t(`timing_path.${r}`)}</option>`)}</select>` : e === "scope" ? a`<select .value=${t}
          @change=${(r) => this._setField(i, r.target.value)}>
          <option value="room">${this._t("scope.room")}</option>
          <option value="casa">${this._t("scope.casa")}</option></select>` : typeof t == "boolean" ? a`<select .value=${String(t)}
        @change=${(r) => this._setField(i, r.target.value)}>
        <option value="true">${this._t("yes")}</option><option value="false">${this._t("no")}</option></select>` : a`<input .value=${t === null ? "" : String(t)}
          type=${typeof t == "number" || ce.includes(e) ? "number" : "text"}
          @input=${(r) => this._setField(i, r.target.value)}>`}
      ${this._renderErrors(i)}</label>`;
  }
  _renderFields(e, t = "") {
    return Object.entries(e).map(([i, r]) => this._renderField(i, r, `${t}/${i}`));
  }
  _renderAdmin(e) {
    let t = le[e];
    return t ? this._dataError ? a`<div role="alert">${this._t("load_error")}
      <button @click=${() => this._loadObjects()}>${this._t("retry")}</button></div>` : a`${t.map((i) => a`<section class="object-list">
      <h3>${this._t(`kind.${i}`)}</h3>
      ${(this._items[i] || []).map((r) => a`<button class="item"
        @click=${() => this._navigate(e, i, r.object_id)}>${r.object_id}</button>`)}
      ${i === "reaction" ? this._descriptors.map((r) => a`<button
        ?disabled=${this._loadingData || this._baseGeneration === void 0}
        @click=${() => this._startDraft(i, r)}>${this._t(
      "add_object",
      { kind: this._t(r.label_key) }
    )}</button>`) : a`<button ?disabled=${this._loadingData || this._baseGeneration === void 0}
        @click=${() => this._startDraft(i)}>${this._t("add_object", { kind: this._t(`kind.${i}`) })}</button>
        ${(We[i] || []).map((r) => a`<button
          ?disabled=${this._loadingData || this._baseGeneration === void 0}
          @click=${() => this._startDraft(i, null, r)}>${this._t(
      "add_object",
      { kind: this._t(`kind.${i}.${r}`) }
    )}</button>`)}`}
    </section>`)}` : a`<div class="empty"><p>${this._t("section_later")}</p></div>`;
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
      ${this._draft.kind === "guard_profile" && !this._draft.payload.bindings.some((e) => e.capability_id === "ambient_dark") ? a`<button @click=${() => {
      this._draft = { ...this._draft, payload: Be(this._draft.payload) }, this._validateDraft();
    }}>${this._t("add_ambient_dark")}</button>` : ""}
      <button class="primary" @click=${() => this._stageDraft()}>${this._t("stage_edit")}</button>
      <button @click=${() => {
      this._draft = null, this._errors = [];
    }}>${this._t("cancel")}</button>` : this._address.id && !this._selected ? a`<h2>${this._t("inspector")}</h2>
      <p class="hint">${this._t(this._loadingData ? "loading" : "unavailable_item")}</p>` : this._selected ? a`<h2>${this._t("inspector")}</h2>
      <p><code>${this._selected.object_id}</code></p>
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
        <button @click=${() => this._stageReactionRename()}>${this._t("stage_rename")}</button>` : ""}` : a`<h2>${this._t("inspector")}</h2><p class="hint">${this._t("select_item")}</p>
      ${this._edits.length ? a`<p class="hint">${this._t("staged_count", { count: this._edits.length })}</p>` : ""}`;
  }
  _renderAutomations(e) {
    let t = e.includes("administrator"), i = e.includes("resident") && this._session?.consent_authority, r = this._overview?.consent_authority?.current_grants || [], s = this._overview?.automations || [];
    return a`<section class="object-list"><h3>${this._t("automations")}</h3>
      ${s.length ? a`<div class="cards">${s.map((n) => a`<article class="auto">
        <div class="hd"><span class="pill ${rt(n.mode)}">${this._t(`mode.${n.mode}`)}</span>
          <strong>${n.display_name}</strong></div>
        <div>${this._t(`why.${n.mode}`)}</div>
        ${t ? a`<code class="tech">${n.reaction_id} · ${n.mode}</code>` : ""}
        <div class="actions">
        ${t && it(n) ? a`<button
          @click=${() => this._prepareAction("promote", n)}>${this._t("promote")}</button>` : ""}
        ${i && ot(n) && (!t || r.some((d) => d.reaction_id === n.reaction_id)) ? a`<button
          @click=${() => this._prepareAction("revoke", n)}>${this._t("revoke_consent")}</button>` : ""}
        </div></article>`)}</div>` : a`<p class="hint">${this._t("no_automations")}</p>`}
    </section>`;
  }
  _renderAuthority() {
    let e = this._overview?.consent_authority;
    if (!e) return "";
    let t = this._authoritySelection || e.person_ids, i = (this._items.person || []).filter((d) => {
      let l = d.definition?.$fields || {};
      return l.household_role === "resident" && !!l.ha_user_id;
    }), r = new Set(e.person_ids.filter((d) => !t.includes(d))), s = e.current_grants.filter((d) => r.has(d.granted_by_person_id)), n = t.length !== e.person_ids.length || t.some((d) => !e.person_ids.includes(d));
    return a`<section class="object-list"><h3>${this._t("consent_authority")}</h3>
      <p class="hint">${this._t("authority_help")}</p>
      ${i.map((d) => a`<label><input type="checkbox"
        .checked=${t.includes(d.object_id)}
        @change=${(l) => this._setAuthorityPerson(d.object_id, l.target.checked)}>
        ${d.definition.$fields.display_name || d.object_id}</label>`)}
      ${s.map((d) => a`<label>${this._t("grant_disposition", { id: d.reaction_id })}
        <select .value=${this._dispositionChoices[`${d.reaction_id}\0${d.granted_by}`] || ""}
          @change=${(l) => this._setDisposition(d, l.target.value)}>
          <option value="">${this._t("choose_disposition")}</option>
          <option value="retain_current_consent">${this._t("retain_current_consent")}</option>
          <option value="revoke_current_consent">${this._t("revoke_current_consent")}</option>
        </select></label>`)}
      <button ?disabled=${!n || fe(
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
    return a`<section class="object-list">${e.length ? a`<div class="cards">${e.map((t) => a`
      <article class="auto"><div class="hd"><span class="pill held">${this._t(
      "mode.authorized_awaiting_household_consent"
    )}</span><strong>${t.display_name}</strong></div>
        <div>${this._t("why.authorized_awaiting_household_consent")}</div>
        <div class="actions"><button class="primary" @click=${() => this._prepareAction("grant", t)}>
          ${this._t("grant_consent")}</button></div>
      </article>`)}</div>` : a`<p class="hint">${this._t("no_consent_requests")}</p>`}</section>`;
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
      <div class="actions"><button ?disabled=${this._busyAction} @click=${() => {
      this._pendingAction = null;
    }}>
        ${this._t("cancel")}</button>
      <button class="primary" ?disabled=${this._busyAction} @click=${() => this._confirmAction()}>
        ${this._t("confirm_action")}</button></div>
    </section></div>` : "";
  }
  _renderAvatar() {
    let e = this._overview?.avatar;
    if (!e) return "";
    let t = at(e);
    return a`<picture class="avatar">
      <source srcset=${t.animated} media="(prefers-reduced-motion: no-preference)">
      <img src=${t.still} width="96" height="96" alt=${dt(e, this._t.bind(this))}></picture>`;
  }
  render() {
    let e = Ne(this._session, this._reachable), t = this._session?.roles || [], i = t.includes("administrator"), r = t.includes("resident"), s = i ? this._address.section : r && ["overview", "todo", "automations"].includes(this._address.section) ? this._address.section : "overview", n = Me(this.hass), d = e === "ready" ? qe(n, t) : null;
    if (e === "unreachable") return a`
      <main class="center" role="alert"><h1>${this._t("unreachable")}</h1>
        <button @click=${() => this._loadSession()}>${this._t("retry")}</button></main>`;
    let l = this._overview?.automations || [], _ = l.filter((c) => c.mode === "automatic").length, h = this._todo?.items?.length || 0;
    return a`<div class="app">
      <header>${this._renderAvatar()}<h1>${this._t("panel_title")}</h1>
        <div class="chips">
        ${["ok", "degraded", "error"].includes(n) ? a`<span class="chip ${n}"><span class="dot"></span>${this._t("status")}: ${this._t(`health_chip_${n}`)}</span>` : ""}
        ${i && l.length ? a`<span class="chip todo"><span class="dot"></span>${this._t(
      "chip_automations",
      { active: _, stopped: l.length - _ }
    )}</span>` : ""}
        ${r && h ? a`<span class="chip todo"><span class="dot"></span>${this._t(
      "chip_todo",
      { count: h }
    )}</span>` : ""}</div></header>
      ${i || r ? a`<nav role="tablist" aria-label=${this._t("panel_title")}>
        ${(i ? He : ["overview", "todo", "automations"]).concat(i && r ? ["todo"] : []).map((c) => a`<button
          role="tab" class="tab" aria-selected=${s === c ? "true" : "false"}
          @click=${() => this._navigate(c)}>${this._t(c)}</button>`)}</nav>` : ""}
      ${d ? a`<div class="banner" role="status">${this._t(d)}</div>` : ""}
      ${i ? this._renderChanges() : ""}
      <div class="layout"><main>
        <h2>${this._t(s)}</h2>
        ${this._actionError && !this._pendingAction ? a`<p role="alert">${this._t(
      "action_rejected",
      { code: this._actionError }
    )}</p>` : ""}
        ${i && this._setupActive && this._setupStep === s ? a`<div class="banner" role="status">${this._t(
      "setup_current",
      { step: this._t(s), order: me.indexOf(s) + 1 }
    )}</div>` : ""}
        ${this._readError ? a`<p role="alert">${this._t("load_error")}
          <button @click=${() => this._loadPanelReads()}>${this._t("retry")}</button></p>` : ""}
        ${!i && e === "unconfigured" ? a`<div class="empty"><p>${this._t("unconfigured_public")}</p></div>` : s === "overview" ? a`
            ${i && this._setupStep ? a`<div class="empty"><p>${this._t("setup_intro")}</p>
              <p>${me.map((c) => this._t(c)).join(" \u2192 ")}</p>
              <button @click=${() => this._startSetup()}>${this._t("continue_setup")}</button></div>` : ""}
            ${this._renderAutomations(t)}` : s === "todo" ? this._renderTodo() : s === "automations" ? a`${i ? this._renderAdmin(s) : ""}
                ${this._renderAutomations(t)}` : s === "people" ? a`${this._renderAdmin(s)}${this._renderAuthority()}` : this._renderAdmin(s)}
      </main>${i ? a`<aside>${this._renderInspector()}</aside>` : ""}</div>
      ${this._renderActionDialog()}
      ${this._toast ? a`<div class="toast" role="status">${this._toast}</div>` : ""}</div>`;
  }
  // Mockup tokens of D-I6-5 mapped onto HA theme variables; map-only tokens wait for the map.
  static styles = Q`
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
    aside, .empty, .object-list, .change-set { background:var(--card-background-color); border:1px solid var(--divider-color); border-radius:12px; padding:16px; }
    aside { max-height:calc(100vh - 180px); overflow:auto; }
    .object-list { margin-bottom:14px; } .object-list button { margin:0 6px 6px 0; }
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
    @media(max-width:899px) { .layout, .preview { grid-template-columns:1fr; } aside { max-height:none; } }
  `;
};
customElements.define("heima-v3-panel", ge);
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
