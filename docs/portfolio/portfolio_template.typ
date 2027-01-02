// ============================================================================
// RA8 Hardware Engineering Portfolio Design Report — Typst Template (0.15+)
// Crisp IEEE / MIT Press Print-Safe Engineering Reference Theme
// ============================================================================

#let col-navy     = rgb("#0F172A")
#let col-slate    = rgb("#1E3A5F")
#let col-accent   = rgb("#2563EB")
#let col-muted    = rgb("#475569")
#let col-subtle   = rgb("#64748B")
#let col-rule     = rgb("#CBD5E1")
#let col-rule-lt  = rgb("#E2E8F0")
#let col-bg       = rgb("#F8FAFC")
#let col-bg-alt   = rgb("#F1F5F9")

// Semantic Verification Status Colors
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

#let _section-title = state("section-title", "")

#let soft-wrap(val) = {
  if type(val) == str {
    val.replace("_", "_\u{200B}").replace("/", "/\u{200B}").replace("-", "-\u{200B}")
  } else {
    val
  }
}

#let mono(body) = text(font: "DejaVu Sans Mono", size: 7.7pt)[#body]
#let mono-sm(body) = text(font: "DejaVu Sans Mono", size: 7.0pt)[#body]

#let badge(label-text) = {
  let u = upper(str(label-text).trim())
  let (fg, bg, bd) = if u.contains("FAIL") or u.contains("ERROR") or u.contains("BLOCK") or u.contains("HOLD") or u.contains("FALSE") {
    (col-fail-fg, col-fail-bg, col-fail-bd)
  } else if u.contains("WARN") or u.contains("PEND") or u.contains("DRAFT") or u.contains("WIP") or u.contains("OPEN") or u.contains("IN PROGRESS") {
    (col-warn-fg, col-warn-bg, col-warn-bd)
  } else if u.contains("PASS") or u.contains("VERIF") or u.contains("OK") or u.contains("CLEAN") or u.contains("LOCK") {
    (col-pass-fg, col-pass-bg, col-pass-bd)
  } else {
    (col-info-fg, col-info-bg, col-info-bd)
  }

  box(
    fill: bg,
    stroke: 0.55pt + bd,
    radius: 2pt,
    inset: (x: 5pt, y: 2pt),
    baseline: 15%,
    text(size: 7.1pt, weight: "bold", fill: fg, tracking: 0.04em)[#label-text],
  )
}

#let portfolio-doc(
  title: "RA8 Hardware Engineering Portfolio",
  subtitle: "Design & Verification Report",
  doc-id: "RA8-HW-PORTFOLIO",
  author: "bsikar <bsikar@tuta.io>",
  generated-at: "",
  purchasing-authorized: false,
  body,
) = {
  set document(
    title: title + " — " + subtitle,
    author: author,
  )

  set page(
    paper: "us-letter",
    margin: (top: 0.72in, bottom: 0.72in, left: 0.68in, right: 0.68in),
    header: context {
      let pg = counter(page).get().first()
      let cur-page = here().page()
      let on-opener = query(<section-opener>).any(m => m.location().page() == cur-page)
      if pg > 1 and not on-opener {
        let sec = _section-title.get()
        set text(font: "New Computer Modern", size: 7.8pt, fill: col-muted)
        grid(
          columns: (1fr, auto),
          align: (left, right),
          smallcaps(if sec != "" { sec } else { title }),
          [#doc-id · #if purchasing-authorized [RELEASE] else [HOLD: purchasing\_authorized = false]],
        )
        v(-4pt)
        line(length: 100%, stroke: 0.45pt + col-rule)
      }
    },
    footer: context {
      let pg = counter(page).get().first()
      if pg > 1 {
        let total = counter(page).final().first()
        set text(font: "New Computer Modern", size: 7.8pt, fill: col-muted)
        line(length: 100%, stroke: 0.45pt + col-rule)
        v(-4pt)
        grid(
          columns: (1fr, auto, 1fr),
          align: (left, center, right),
          [github.com/bsikar/ra8-hardware],
          [Snapshot #generated-at],
          [Page #pg of #total],
        )
      }
    },
  )

  set text(
    font: "New Computer Modern",
    size: 9.0pt,
    fill: col-navy,
    lang: "en",
  )

  set par(
    justify: true,
    leading: 0.56em,
    spacing: 0.70em,
    first-line-indent: 0pt,
  )

  show raw: set text(font: "DejaVu Sans Mono", size: 7.7pt)
  show raw.where(block: true): it => block(
    width: 100%,
    fill: col-bg,
    stroke: (left: 1.5pt + col-slate, rest: 0.4pt + col-rule),
    inset: (x: 7pt, y: 5pt),
    radius: 2pt,
    it,
  )

  set heading(numbering: "1.1")

  show heading.where(level: 1): it => {
    set text(font: "New Computer Modern", size: 15.0pt, weight: "bold", fill: col-navy)
    set par(justify: false)
    block(above: 0.15em, below: 0.35em, sticky: true, it.body)
  }

  show heading.where(level: 2): it => {
    set text(font: "New Computer Modern", size: 10.8pt, weight: "bold", fill: col-slate)
    set par(justify: false)
    block(above: 1.05em, below: 0.40em, sticky: true, {
      if it.numbering != none {
        counter(heading).display(it.numbering)
        h(0.45em)
      }
      it.body
      v(-3.5pt)
      line(length: 100%, stroke: 0.4pt + col-rule)
    })
  }

  show heading.where(level: 3): it => {
    set text(font: "New Computer Modern", size: 9.4pt, weight: "bold", fill: col-navy)
    set par(justify: false)
    block(above: 0.75em, below: 0.25em, sticky: true, {
      if it.numbering != none {
        text(fill: col-slate)[#counter(heading).display(it.numbering)]
        h(0.4em)
      }
      it.body
    })
  }

  show figure.where(kind: table): set figure.caption(position: top)
  show figure.where(kind: table): set block(breakable: true)
  show figure.where(kind: image): set figure.caption(position: bottom)
  show figure.caption: it => {
    set text(size: 7.9pt, fill: col-muted)
    set par(justify: true, leading: 0.45em)
    block(width: 98%, sticky: true, {
      strong(text(fill: col-navy)[#it.supplement #context it.counter.display(it.numbering)#it.separator])
      it.body
    })
  }

  set list(indent: 0.9em, body-indent: 0.45em, spacing: 0.32em)
  set enum(indent: 0.9em, body-indent: 0.45em, spacing: 0.32em)

  show outline.entry.where(level: 1): it => {
    v(0.28em, weak: true)
    strong(it)
  }

  body
}

// ============================================================================
// SECTION OPENER BANNER
// ============================================================================
#let section-opener(num, kicker, title, summary: none) = {
  pagebreak(weak: true)
  _section-title.update("Section " + str(num) + ": " + title)
  counter(heading).update((num - 1,))

  block(width: 100%, above: 0pt, below: 0.75em, {
    [#metadata(str(num)) <section-opener>]
    line(length: 100%, stroke: 1.4pt + col-navy)
    v(4pt)
    text(size: 7.8pt, weight: "bold", fill: col-slate, tracking: 0.08em)[#upper(kicker)]
    v(2pt)
    heading(level: 1)[#title]
    v(2pt)
    line(length: 100%, stroke: 0.5pt + col-rule)
    if summary != none {
      v(4pt)
      block(
        width: 100%,
        fill: col-bg,
        stroke: (left: 2pt + col-slate),
        inset: (left: 9pt, right: 9pt, top: 5.5pt, bottom: 5.5pt),
        {
          set text(size: 8.5pt, fill: col-navy)
          set par(leading: 0.50em)
          summary
        },
      )
    }
  })
}

// ============================================================================
// KPI METRIC STRIP
// ============================================================================
#let kpi-strip(items) = {
  grid(
    columns: items.map(_ => 1fr),
    column-gutter: 6pt,
    ..items.map(it => block(
      width: 100%,
      fill: col-bg,
      stroke: (top: 1.4pt + col-slate, rest: 0.45pt + col-rule),
      radius: 2pt,
      inset: (x: 6.5pt, y: 5pt),
      {
        set par(justify: false, leading: 0.42em)
        text(size: 6.7pt, weight: "bold", fill: col-muted, tracking: 0.05em)[#upper(it.label)]
        v(2pt)
        text(size: 11.2pt, weight: "bold", fill: col-navy)[#it.value]
        if "sub" in it and it.sub != "" {
          v(1.5pt)
          text(size: 7.1pt, fill: col-subtle)[#it.sub]
        }
      },
    )),
  )
}

// ============================================================================
// BOOKTABS ENGINEERING TABLE
// ============================================================================
#let eng-table(
  columns: auto,
  align: left,
  caption: none,
  inset: (x: 4.5pt, y: 3.0pt),
  text-size: 7.6pt,
  breakable: true,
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
    set par(justify: false, leading: 0.40em)
    table(
      columns: columns,
      align: align,
      inset: inset,
      fill: (_, y) => if y == 0 { col-bg-alt } else if calc.rem(y, 2) == 0 { col-bg } else { white },
      stroke: (_, y) => (
        top: if y == 0 { 0.9pt + col-navy } else { none },
        bottom: if y == 0 { 0.5pt + col-navy } else { 0.25pt + col-rule-lt },
        left: none,
        right: none,
      ),
      ..body-items,
      table.hline(stroke: 0.9pt + col-navy),
    )
  }

  if caption != none {
    block(breakable: breakable, width: 100%, above: 0.35em, below: 0.45em, figure(kind: table, caption: caption, tbl))
  } else {
    block(breakable: breakable, width: 100%, above: 0.40em, below: 0.50em, tbl)
  }
}

// ============================================================================
// CALLOUT BOX
// ============================================================================
#let callout(title: "Engineering Note", kind: "info", body) = {
  let k = lower(str(kind).trim())
  let (fg, bg, bd) = if k == "fail" or k == "danger" or k == "hold" {
    (col-fail-fg, col-fail-bg, col-fail-bd)
  } else if k == "warn" or k == "warning" or k == "caution" {
    (col-warn-fg, col-warn-bg, col-warn-bd)
  } else if k == "pass" or k == "ok" {
    (col-pass-fg, col-pass-bg, col-pass-bd)
  } else {
    (col-info-fg, col-info-bg, col-info-bd)
  }

  block(
    width: 100%,
    breakable: true,
    above: 0.5em,
    below: 0.6em,
    fill: bg,
    stroke: (left: 2.0pt + fg, top: 0.45pt + bd, right: 0.45pt + bd, bottom: 0.45pt + bd),
    inset: (left: 8.5pt, right: 8.5pt, top: 5.5pt, bottom: 5.5pt),
    radius: (right: 2pt),
    {
      if title != none {
        block(below: 0.25em, sticky: true,
          text(size: 7.9pt, weight: "bold", fill: fg, tracking: 0.04em)[#upper(title)]
        )
      }
      set text(size: 8.3pt, fill: col-navy)
      set par(leading: 0.48em)
      body
    },
  )
}

// ============================================================================
// FIGURE CARD HELPERS (Single, Pair, Quad Grid)
// ============================================================================
#let _img-box(path, max-h, tag, subcap: none) = {
  let content = if path == none or path == "" {
    block(
      width: 100%,
      height: calc.min(max-h, 1.5in),
      fill: col-bg,
      stroke: (paint: col-rule, thickness: 0.7pt, dash: "dashed"),
      inset: 8pt,
      align(center + horizon, text(size: 7.6pt, fill: col-muted, style: "italic")[Pending Phase Render Export]),
    )
  } else {
    image("/" + path, width: 100%, height: max-h, fit: "contain")
  }

  block(
    width: 100%,
    breakable: false,
    {
      block(
        width: 100%,
        fill: white,
        stroke: 0.5pt + col-rule,
        radius: 2pt,
        clip: true,
        {
          block(
            width: 100%,
            fill: col-bg,
            stroke: (bottom: 0.4pt + col-rule),
            inset: (x: 6pt, y: 2.8pt),
            align(left, text(size: 6.7pt, weight: "bold", fill: col-slate, tracking: 0.05em)[#upper(tag)]),
          )
          block(
            width: 100%,
            inset: 3.5pt,
            align(center + horizon, content),
          )
        },
      )
      if subcap != none {
        v(2pt)
        align(center, text(size: 7.4pt, fill: col-muted, style: "italic")[#subcap])
      }
    },
  )
}

#let figure-single(path, tag, caption, max-h: 2.65in) = {
  figure(kind: image, caption: caption, _img-box(path, max-h, tag))
}

#let figure-pair(
  p1, t1, s1,
  p2, t2, s2,
  caption: none,
  max-h: 2.15in,
  cols: (1fr, 1fr),
) = {
  let g = grid(
    columns: cols,
    column-gutter: 8pt,
    align: top,
    _img-box(p1, max-h, t1, subcap: s1),
    _img-box(p2, max-h, t2, subcap: s2),
  )
  if caption != none {
    figure(kind: image, caption: caption, g)
  } else {
    block(width: 100%, breakable: false, above: 0.45em, below: 0.55em, g)
  }
}

#let figure-quad(
  p1, t1, s1,
  p2, t2, s2,
  p3, t3, s3,
  p4, t4, s4,
  caption: none,
  max-h: 1.72in,
) = {
  let g = grid(
    columns: (1fr, 1fr),
    column-gutter: 8pt,
    row-gutter: 6pt,
    align: top,
    _img-box(p1, max-h, t1, subcap: s1),
    _img-box(p2, max-h, t2, subcap: s2),
    _img-box(p3, max-h, t3, subcap: s3),
    _img-box(p4, max-h, t4, subcap: s4),
  )
  if caption != none {
    figure(kind: image, caption: caption, g)
  } else {
    block(width: 100%, breakable: false, above: 0.45em, below: 0.55em, g)
  }
}
