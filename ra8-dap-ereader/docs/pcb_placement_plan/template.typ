// ============================================================================
// RA8 Dual-Domain E-Reader & Digital Audio Player (Rev 1.0)
// Datasheet-Backed PCB Placement & Floorplan Guide — Typst Template
// IEEE / MIT Press Engineering Reference Style (Typst 0.15+)
// ============================================================================

// --- Color Palette (Print-Safe IEEE Engineering Theme) ---
#let col-navy     = rgb("#111827")
#let col-slate    = rgb("#1E3A5F")
#let col-accent   = rgb("#2563EB")
#let col-muted    = rgb("#4B5563")
#let col-subtle   = rgb("#6B7280")
#let col-rule     = rgb("#CBD5E1")
#let col-rule-lt  = rgb("#E2E8F0")
#let col-bg       = rgb("#F8FAFC")
#let col-bg-alt   = rgb("#F1F5F9")

// --- Semantic Verification Status Colors ---
#let col-pass-fg  = rgb("#065F46")
#let col-pass-bg  = rgb("#ECFDF5")
#let col-pass-bd  = rgb("#6EE7B7")

#let col-warn-fg  = rgb("#92400E")
#let col-warn-bg  = rgb("#FFFBEB")
#let col-warn-bd  = rgb("#FCD34D")

#let col-fail-fg  = rgb("#991B1B")
#let col-fail-bg  = rgb("#FEF2F2")
#let col-fail-bd  = rgb("#FCA5A5")

#let col-info-fg  = rgb("#1E3A5F")
#let col-info-bg  = rgb("#EFF6FF")
#let col-info-bd  = rgb("#93C5FD")

// --- Internal State for Chapter-Prefixed Equation Numbering & Running Headers ---
#let _chapter-label = state("chapter-label", "0")
#let _chapter-title = state("chapter-title", "")

// --- Internal Helpers ---
#let _soft-wrap(val) = {
  if type(val) == str {
    val.replace("_", "_\u{200B}").replace(":", ":\u{200B}").replace("/", "/\u{200B}")
  } else {
    val
  }
}

#let _is-tbd(val) = {
  if val == none { return true }
  if type(val) == str {
    let u = upper(val.trim())
    return (
      u == ""
        or u == "TBD"
        or u == "NONE"
        or u == "N/A"
        or u == "MISSING"
        or u == "PENDING"
        or u == "BLOCKED"
        or u.starts-with("TBD:")
        or u.starts-with("TBD ")
        or u.starts-with("PENDING:")
        or u.starts-with("BLOCKED:")
        or u.starts-with("UNAVAILABLE")
    )
  }
  false
}

#let _normalize-img-path(src) = {
  let p = src.trim().replace("\\", "/")
  if p.starts-with("/") {
    p
  } else if p.starts-with("docs/") or p.starts-with("exports/") or p.starts-with(".swarm_work/") {
    "/" + p
  } else if p.starts-with("assets/") {
    "/docs/pcb_placement_plan/" + p
  } else if p.starts-with("../") {
    "/docs/" + p.slice(3)
  } else {
    "/docs/pcb_placement_plan/" + p
  }
}

#let _placeholder-panel(label-text, note-text, min-height: 1.65in) = {
  block(
    width: 100%,
    height: min-height,
    fill: col-bg,
    stroke: (paint: col-rule, thickness: 0.8pt, dash: "dashed"),
    radius: 2pt,
    inset: 10pt,
    align(center + horizon, {
      set par(justify: false, leading: 0.50em)
      text(size: 8.0pt, weight: "bold", fill: col-slate, tracking: 0.06em)[#upper(label-text)]
      v(4pt)
      text(size: 7.9pt, fill: col-muted, style: "italic")[#note-text]
    }),
  )
}

#let _resolve-img(src, max-height: 2.55in, fallback-tag: "FIGURE TBD") = {
  if _is-tbd(src) {
    let reason = if type(src) == str and src.trim() != "" {
      src.trim()
    } else {
      "Asset pending extraction or vendor datasheet unavailable."
    }
    _placeholder-panel(fallback-tag, reason, min-height: calc.min(max-height, 1.75in))
  } else if type(src) == str {
    let p = _normalize-img-path(src)
    image(p, width: 100%, height: max-height, fit: "contain")
  } else {
    src
  }
}

// --- Semantic Verdict Badge ---
#let verdict_badge(verdict) = {
  let raw-str = if type(verdict) == str { upper(verdict.trim()) } else { "" }
  let (fg, bg, bd) = if raw-str.contains("FAIL") or raw-str.contains("CRIT") or raw-str.contains("BLOCK") or raw-str.contains("NEVER") or raw-str.contains("FORBID") {
    (col-fail-fg, col-fail-bg, col-fail-bd)
  } else if raw-str.contains("WARN") or raw-str.contains("PROV") or raw-str.contains("COND") or raw-str.contains("MAJOR") or raw-str.contains("MINOR") or raw-str.contains("TBD") or raw-str.contains("PEND") {
    (col-warn-fg, col-warn-bg, col-warn-bd)
  } else if raw-str.contains("PASS") or raw-str.contains("VERIF") or raw-str.contains("OK") or raw-str.contains("LOCK") {
    (col-pass-fg, col-pass-bg, col-pass-bd)
  } else {
    (col-info-fg, col-info-bg, col-info-bd)
  }

  box(
    fill: bg,
    stroke: 0.6pt + bd,
    radius: 2pt,
    inset: (x: 6pt, y: 2.5pt),
    baseline: 15%,
    text(size: 7.6pt, weight: "bold", fill: fg, tracking: 0.05em)[#verdict],
  )
}

// --- Document Page & Typography Setup ---
#let project-doc(
  title: "RA8 Dual-Domain E-Reader & Digital Audio Player",
  subtitle: "Datasheet-Backed PCB Placement & Floorplan Guide",
  rev: "Rev 1.0",
  author: "bsikar <bsikar@tuta.io>",
  body,
) = {
  set document(
    title: title + " — " + subtitle,
    author: author,
  )

  set page(
    paper: "us-letter",
    margin: (top: 0.85in, bottom: 0.85in, left: 0.80in, right: 0.80in),
    header: context {
      let pg = counter(page).get().first()
      let cur-page = here().page()
      let on-opener = query(<chapter-opener>).any(m => m.location().page() == cur-page)
      if pg > 1 and not on-opener {
        let ch-t = _chapter-title.get()
        set text(font: "New Computer Modern", size: 8.0pt, fill: col-muted)
        grid(
          columns: (1fr, auto),
          align: (left, right),
          smallcaps(if ch-t != "" { ch-t } else { title }),
          [#rev · PCB Placement Guide],
        )
        v(-4pt)
        line(length: 100%, stroke: 0.45pt + col-rule)
      }
    },
    footer: context {
      let pg = counter(page).get().first()
      if pg > 1 {
        let total = counter(page).final().first()
        set text(font: "New Computer Modern", size: 8.0pt, fill: col-muted)
        line(length: 100%, stroke: 0.45pt + col-rule)
        v(-4pt)
        grid(
          columns: (1fr, auto, 1fr),
          align: (left, center, right),
          [#author],
          [#rev],
          [Page #pg of #total],
        )
      }
    },
  )

  set text(
    font: "New Computer Modern",
    size: 9.5pt,
    fill: col-navy,
    lang: "en",
  )

  set par(
    justify: true,
    leading: 0.60em,
    spacing: 0.80em,
    first-line-indent: 0pt,
  )

  show math.equation: set text(font: "New Computer Modern Math")
  set math.equation(
    numbering: n => context {
      let ch = _chapter-label.get()
      [(#ch.#n)]
    },
    number-align: right + horizon,
  )
  show math.equation.where(block: true): set block(
    above: 0.75em,
    below: 0.75em,
  )

  show raw: set text(font: "DejaVu Sans Mono", size: 8.1pt)
  show raw.where(block: true): it => block(
    width: 100%,
    fill: col-bg,
    stroke: (left: 1.5pt + col-slate, rest: 0.4pt + col-rule),
    inset: (x: 8pt, y: 6pt),
    radius: 2pt,
    it,
  )

  set heading(numbering: (..nums) => {
    let arr = nums.pos()
    if arr.len() > 0 and arr.first() > 100 {
      let letter = str.from-unicode(64 + arr.first() - 100)
      if arr.len() == 1 { letter } else { letter + "." + arr.slice(1).map(str).join(".") }
    } else {
      arr.map(str).join(".")
    }
  })

  show heading.where(level: 1): it => {
    set text(font: "New Computer Modern", size: 16.5pt, weight: "bold", fill: col-navy)
    set par(justify: false)
    block(above: 0.2em, below: 0.45em, sticky: true, it.body)
  }

  show heading.where(level: 2): it => {
    set text(font: "New Computer Modern", size: 11.8pt, weight: "bold", fill: col-slate)
    set par(justify: false)
    block(above: 1.25em, below: 0.50em, sticky: true, {
      if it.numbering != none {
        counter(heading).display(it.numbering)
        h(0.55em)
      }
      it.body
      v(-4pt)
      line(length: 100%, stroke: 0.4pt + col-rule)
    })
  }

  show heading.where(level: 3): it => {
    set text(font: "New Computer Modern", size: 10.2pt, weight: "bold", fill: col-navy)
    set par(justify: false)
    block(above: 0.95em, below: 0.35em, sticky: true, {
      if it.numbering != none {
        text(fill: col-slate)[#counter(heading).display(it.numbering)]
        h(0.5em)
      }
      it.body
    })
  }

  show heading.where(level: 4): it => {
    set text(font: "New Computer Modern", size: 9.5pt, weight: "bold", style: "italic", fill: col-muted)
    set par(justify: false)
    block(above: 0.75em, below: 0.28em, sticky: true, it.body)
  }

  // Booktabs table captions above; image captions below
  show figure.where(kind: table): set figure.caption(position: top)
  show figure.where(kind: table): set block(breakable: true)
  show figure.where(kind: image): set figure.caption(position: bottom)
  show figure.caption: it => {
    set text(size: 8.4pt, fill: col-muted)
    set par(justify: true, leading: 0.50em)
    block(width: 97%, {
      strong(text(fill: col-navy)[#it.supplement #context it.counter.display(it.numbering)#it.separator])
      it.body
    })
  }

  set list(indent: 1.0em, body-indent: 0.5em, spacing: 0.40em)
  set enum(indent: 1.0em, body-indent: 0.5em, spacing: 0.40em)

  show outline.entry.where(level: 1): it => {
    v(0.45em, weak: true)
    strong(it)
  }

  body
}

// ============================================================================
// 1. CHAPTER OPENER
// ============================================================================
#let chapter-header(num, title, sheets: none, summary: none) = {
  pagebreak(weak: true)

  let is-int = type(num) == int
  let ch-str = str(num)
  let kicker = if is-int {
    if num == 0 { "STACKUP, MECHANICAL ENVELOPE & FLOORPLAN ARCHITECTURE" } else { "CHAPTER " + ch-str }
  } else {
    "APPENDIX " + ch-str
  }

  _chapter-label.update(ch-str)
  _chapter-title.update(
    if is-int and num > 0 { "Chapter " + ch-str + ": " + title }
    else if is-int and num == 0 { "Chapter 0: " + title }
    else { "Appendix " + ch-str + ": " + title }
  )
  counter(math.equation).update(0)

  if is-int {
    if num == 0 {
      counter(heading).update((0,))
    } else {
      counter(heading).update((num - 1,))
    }
  } else {
    let ch-u = upper(ch-str.trim())
    if ch-u.len() > 0 {
      let code = str.to-unicode(ch-u.at(0))
      if code >= 65 and code <= 90 {
        counter(heading).update((100 + (code - 64),))
      }
    }
  }

  block(width: 100%, above: 0pt, below: 1.0em, {
    [#metadata(ch-str) <chapter-opener>]
    line(length: 100%, stroke: 1.5pt + col-navy)
    v(6pt)
    text(size: 8.4pt, weight: "bold", fill: col-slate, tracking: 0.08em)[#kicker]
    v(3pt)
    if is-int and num > 0 {
      heading(level: 1)[#title]
    } else if is-int and num == 0 {
      heading(level: 1, numbering: none)[#title]
    } else {
      heading(level: 1, numbering: none)[Appendix #ch-str: #title]
    }
    if sheets != none {
      v(-2pt)
      text(size: 8.6pt, fill: col-muted, style: "italic")[Zone / Schematic Reference: #sheets]
    }
    v(4pt)
    line(length: 100%, stroke: 0.6pt + col-rule)
    if summary != none {
      v(6pt)
      block(
        width: 100%,
        fill: col-bg,
        stroke: (left: 2pt + col-slate),
        inset: (left: 10pt, right: 10pt, top: 7pt, bottom: 7pt),
        {
          set text(size: 9.0pt, fill: col-navy)
          summary
        },
      )
    }
  })
}

#let chapter_header = chapter-header

// ============================================================================
// 2. BOOKTABS ENGINEERING TABLE & CALLOUTS
// ============================================================================
#let eng-table(
  columns: auto,
  align: left,
  caption: none,
  inset: (x: 5.5pt, y: 4.0pt),
  text-size: 8.2pt,
  ..cells,
) = {
  let pos = cells.pos()
  let ncol = if type(columns) == int {
    columns
  } else if type(columns) == array {
    columns.len()
  } else {
    0
  }

  let has-explicit-header = pos.len() > 0 and repr(pos.first()).starts-with("header(")
  let body-items = if (not has-explicit-header) and ncol > 0 and pos.len() >= ncol {
    let hdr = pos.slice(0, ncol).map(c => text(weight: "bold", fill: col-navy, c))
    (table.header(..hdr),) + pos.slice(ncol)
  } else {
    pos
  }

  let tbl = {
    set text(size: text-size)
    set par(justify: false, leading: 0.46em)
    table(
      columns: columns,
      align: align,
      inset: inset,
      fill: (_, y) => if y == 0 { col-bg } else { none },
      stroke: (_, y) => (
        top: if y == 0 { 1.0pt + col-navy } else { none },
        bottom: if y == 0 { 0.5pt + col-navy } else { 0.25pt + col-rule-lt },
        left: none,
        right: none,
      ),
      ..body-items,
      table.hline(stroke: 1.0pt + col-navy),
    )
  }

  if caption != none {
    figure(kind: table, caption: caption, tbl)
  } else {
    block(width: 100%, above: 0.7em, below: 0.8em, tbl)
  }
}

#let eng_table = eng-table

#let design-rationale(title: "Engineering Note", body) = {
  block(
    width: 100%,
    breakable: true,
    above: 0.75em,
    below: 0.8em,
    fill: rgb("#FFFFFF"),
    stroke: (left: 1.5pt + col-slate, top: 0.4pt + col-rule, bottom: 0.4pt + col-rule, right: 0.4pt + col-rule),
    inset: (left: 10pt, right: 10pt, top: 6.5pt, bottom: 6.5pt),
    {
      block(below: 0.3em, sticky: true,
        text(size: 8.5pt, weight: "bold", fill: col-slate)[#smallcaps(title)]
      )
      set text(size: 8.9pt, fill: col-navy)
      set par(leading: 0.54em)
      body
    },
  )
}

#let design_rationale = design-rationale

#let callout(title: "Engineering Callout", kind: "info", body) = {
  let k = lower(str(kind).trim())
  let (fg, bg, bd) = if k == "fail" or k == "danger" or k == "critical" or k == "error" {
    (col-fail-fg, col-fail-bg, col-fail-bd)
  } else if k == "warn" or k == "warning" or k == "caution" or k == "pending" {
    (col-warn-fg, col-warn-bg, col-warn-bd)
  } else if k == "pass" or k == "ok" or k == "success" {
    (col-pass-fg, col-pass-bg, col-pass-bd)
  } else {
    (col-info-fg, col-info-bg, col-info-bd)
  }

  block(
    width: 100%,
    breakable: true,
    above: 0.70em,
    below: 0.80em,
    fill: bg,
    stroke: (left: 2.2pt + fg, top: 0.45pt + bd, right: 0.45pt + bd, bottom: 0.45pt + bd),
    inset: (left: 10pt, right: 10pt, top: 6.5pt, bottom: 6.5pt),
    radius: (right: 2pt),
    {
      if title != none {
        block(below: 0.30em, sticky: true,
          text(size: 8.4pt, weight: "bold", fill: fg, tracking: 0.04em)[#upper(title)]
        )
      }
      set text(size: 8.8pt, fill: col-navy)
      set par(leading: 0.54em)
      body
    },
  )
}

// ============================================================================
// 3. CHIP / ZONE HEADER BANNER
//    #chip_header(ref, mpn, desc, sheet, page_num, domain, footprint, verdict)
// ============================================================================
#let chip_header(
  ref,
  mpn,
  desc,
  sheet,
  page_num,
  domain,
  footprint,
  verdict,
  outlined: true,
) = {
  let pg-display = if type(page_num) == int { "P" + str(page_num) } else { page_num }
  block(
    width: 100%,
    breakable: false,
    sticky: true,
    above: 1.25em,
    below: 0.65em,
    radius: 2.5pt,
    stroke: 0.75pt + col-slate,
    clip: true,
    {
      block(
        width: 100%,
        fill: col-slate,
        inset: (x: 9pt, y: 6pt),
        {
          show heading.where(level: 3): it => {
            set text(font: "New Computer Modern", size: 10.2pt, weight: "bold", fill: white)
            set par(justify: false)
            block(above: 0pt, below: 0pt, it.body)
          }
          grid(
            columns: (1fr, auto),
            column-gutter: 8pt,
            align: (left + horizon, right + horizon),
            heading(level: 3, numbering: none, outlined: outlined)[
              #text(font: "DejaVu Sans Mono", size: 9.8pt, weight: "bold", fill: white)[#ref]
              #h(5pt)
              #text(fill: rgb("#93C5FD"))[·]
              #h(5pt)
              #text(font: "DejaVu Sans Mono", size: 9.2pt, weight: "regular", fill: rgb("#F8FAFC"))[#mpn]
            ],
            verdict_badge(verdict),
          )
        },
      )
      block(
        width: 100%,
        fill: col-bg,
        inset: (x: 9pt, y: 5pt),
        stroke: (bottom: 0.45pt + col-rule),
        text(size: 8.9pt, weight: "bold", fill: col-navy)[#desc],
      )
      block(
        width: 100%,
        fill: white,
        inset: (x: 9pt, y: 5pt),
        {
          set text(size: 8.0pt, fill: col-navy)
          set par(justify: false, leading: 0.45em)
          grid(
            columns: (1.30fr, 1.10fr, 1.60fr),
            column-gutter: 8pt,
            align: left + top,
            [
              #text(size: 7.2pt, weight: "bold", fill: col-muted, tracking: 0.04em)[SCHEMATIC SHEET]\
              #text(font: "DejaVu Sans Mono", size: 7.4pt)[#_soft-wrap(sheet)] #text(fill: col-slate, weight: "bold")[(#pg-display)]
            ],
            [
              #text(size: 7.2pt, weight: "bold", fill: col-muted, tracking: 0.04em)[POWER / ZONE DOMAIN]\
              #domain
            ],
            [
              #text(size: 7.2pt, weight: "bold", fill: col-muted, tracking: 0.04em)[PACKAGE / FOOTPRINT]\
              #text(font: "DejaVu Sans Mono", size: 7.3pt)[#_soft-wrap(footprint)]
            ],
          )
        },
      )
    },
  )
}

// ============================================================================
// 4. COMPACT INTER-CHIP SIGNAL FLOW TABLE
// ============================================================================
#let chip_signal_flow(rows, caption: none) = {
  let normalized-rows = if type(rows) == array and rows.len() > 0 {
    if type(rows.first()) == array {
      rows
    } else {
      let out = ()
      let i = 0
      while i < rows.len() {
        let end = calc.min(i + 4, rows.len())
        let chunk = rows.slice(i, end)
        while chunk.len() < 4 { chunk.push([]) }
        out.push(chunk)
        i += 4
      }
      out
    }
  } else {
    ()
  }

  let flat-cells = ()
  for r in normalized-rows {
    let c0 = if r.len() > 0 { r.at(0) } else { [] }
    let c1 = if r.len() > 1 { r.at(1) } else { [] }
    let c2 = if r.len() > 2 { r.at(2) } else { [] }
    let c3 = if r.len() > 3 { r.at(3) } else { [] }
    flat-cells.push(c0)
    flat-cells.push(text(font: "DejaVu Sans Mono", size: 7.3pt, weight: "bold", fill: col-slate)[#c1])
    flat-cells.push(c2)
    flat-cells.push(c3)
  }

  let tbl = {
    set text(size: 7.8pt)
    set par(justify: false, leading: 0.44em)
    table(
      columns: (1.28fr, 0.40fr, 1.82fr, 1.50fr),
      align: (left, center, left, left),
      inset: (x: 4.5pt, y: 3.4pt),
      fill: (_, y) => if y == 0 { col-bg-alt } else if calc.rem(y, 2) == 0 { col-bg } else { white },
      stroke: (_, y) => (
        top: if y == 0 { 0.9pt + col-navy } else { none },
        bottom: if y == 0 { 0.5pt + col-navy } else { 0.25pt + col-rule-lt },
        left: none,
        right: none,
      ),
      table.header(
        text(weight: "bold", fill: col-navy)[Pin / Net],
        text(weight: "bold", fill: col-navy)[Dir],
        text(weight: "bold", fill: col-navy)[Connected Upstream / Downstream Chip & Sheet],
        text(weight: "bold", fill: col-navy)[Domain & Note],
      ),
      ..flat-cells,
      table.hline(stroke: 0.9pt + col-navy),
    )
  }

  if caption != none {
    figure(kind: table, caption: caption, tbl)
  } else {
    block(width: 100%, above: 0.45em, below: 0.65em, tbl)
  }
}

// ============================================================================
// 5. FIGURE & DATASHEET LAYOUT CROP HELPERS
// ============================================================================
#let chip_figure_pair(
  sch_img,
  sch_cap,
  ds_img,
  ds_cap,
  caption: none,
  max_height: 2.45in,
  left_tag: "ZONE PLACEMENT / FLOORPLAN",
  right_tag: "VENDOR DATASHEET LAYOUT",
) = {
  let panel(img, subcap, tag) = block(
    width: 100%,
    {
      block(
        width: 100%,
        fill: white,
        stroke: 0.55pt + col-rule,
        radius: 2pt,
        clip: true,
        {
          block(
            width: 100%,
            fill: col-bg,
            stroke: (bottom: 0.4pt + col-rule),
            inset: (x: 6pt, y: 3pt),
            align(left, text(size: 7.0pt, weight: "bold", fill: col-slate, tracking: 0.06em)[#tag]),
          )
          block(
            width: 100%,
            inset: 4pt,
            align(center + horizon, _resolve-img(img, max-height: max_height, fallback-tag: tag + " — TBD")),
          )
        },
      )
      v(2.5pt)
      align(center, text(size: 7.9pt, fill: col-muted, style: "italic", subcap))
    },
  )

  let pair-grid = grid(
    columns: (1fr, 1fr),
    column-gutter: 9pt,
    align: top,
    panel(sch_img, sch_cap, left_tag),
    panel(ds_img, ds_cap, right_tag),
  )

  if caption != none {
    figure(kind: image, caption: caption, pair-grid)
  } else {
    block(width: 100%, breakable: false, above: 0.6em, below: 0.7em, pair-grid)
  }
}

#let chip_figure_single(
  img,
  cap,
  tag: "PCB FLOORPLAN / DATASHEET LAYOUT DIAGRAM",
  max_height: 3.8in,
) = {
  let card = block(
    width: 100%,
    fill: white,
    stroke: 0.55pt + col-rule,
    radius: 2pt,
    clip: true,
    {
      block(
        width: 100%,
        fill: col-bg,
        stroke: (bottom: 0.4pt + col-rule),
        inset: (x: 7pt, y: 3.5pt),
        align(left, text(size: 7.2pt, weight: "bold", fill: col-slate, tracking: 0.06em)[#tag]),
      )
      block(
        width: 100%,
        inset: 5pt,
        align(center + horizon, _resolve-img(img, max-height: max_height, fallback-tag: tag + " — TBD")),
      )
    },
  )
  figure(kind: image, caption: cap, card)
}

#let placement_figure = chip_figure_single

// ============================================================================
// 6. MATHEMATICAL PROOF & MARGIN ANALYSIS BOX
// ============================================================================
#let math_proof_box(title, body, breakable: true) = {
  block(
    width: 100%,
    breakable: breakable,
    above: 0.6em,
    below: 0.7em,
    fill: col-bg,
    stroke: (left: 2.0pt + col-slate, top: 0.4pt + col-rule, right: 0.4pt + col-rule, bottom: 0.4pt + col-rule),
    inset: (left: 10pt, right: 10pt, top: 7pt, bottom: 7pt),
    radius: (right: 2pt),
    {
      if title != none {
        block(below: 0.45em, sticky: true, {
          text(size: 7.4pt, weight: "bold", fill: col-muted, tracking: 0.06em)[ANALYTICAL PROOF · ]
          text(size: 8.6pt, weight: "bold", fill: col-slate)[#title]
        })
      }
      set text(size: 9.0pt, fill: col-navy)
      set par(leading: 0.56em)
      body
    },
  )
}

#let eq-box(title: none, breakable: false, body) = math_proof_box(title, body, breakable: breakable)

// ============================================================================
// 7. TESTABILITY, FOOTPRINT & PCB KEEP-OUT AUDIT BOX
// ============================================================================
#let testability_footprint_box(
  test_points,
  footprint_spec,
  keepout_margins,
  title: "Bench Testability, Footprint Landing & Keep-Out Margins",
) = {
  let fmt(v) = if v == none or (type(v) == str and v.trim() == "") {
    text(fill: col-muted, style: "italic")[None / Not Applicable]
  } else {
    v
  }

  block(
    width: 100%,
    breakable: false,
    above: 0.55em,
    below: 0.85em,
    radius: 2pt,
    stroke: 0.6pt + col-rule,
    clip: true,
    {
      block(
        width: 100%,
        fill: col-bg-alt,
        stroke: (bottom: 0.5pt + col-rule),
        inset: (x: 8pt, y: 4.5pt),
        text(size: 7.7pt, weight: "bold", fill: col-slate, tracking: 0.05em)[#upper(title)],
      )
      block(
        width: 100%,
        fill: white,
        inset: 0pt,
        {
          set text(size: 8.2pt, fill: col-navy)
          set par(justify: false, leading: 0.48em)
          table(
            columns: (24%, 76%),
            align: (left + top, left + top),
            inset: (x: 8pt, y: 5pt),
            fill: (x, _) => if x == 0 { col-bg } else { white },
            stroke: (x, y) => (
              top: if y > 0 { 0.35pt + col-rule-lt } else { none },
              right: if x == 0 { 0.4pt + col-rule-lt } else { none },
              left: none,
              bottom: none,
            ),
            text(size: 7.2pt, weight: "bold", fill: col-slate, tracking: 0.04em)[TEST POINTS &\ BRING-UP HOOKS],
            fmt(test_points),
            text(size: 7.2pt, weight: "bold", fill: col-slate, tracking: 0.04em)[FOOTPRINT &\ LANDING PATTERN],
            fmt(footprint_spec),
            text(size: 7.2pt, weight: "bold", fill: col-slate, tracking: 0.04em)[CLEARANCE &\ KEEP-OUT MARGINS],
            fmt(keepout_margins),
          )
        },
      )
    },
  )
}
