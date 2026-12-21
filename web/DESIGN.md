# Design notes

**Subject.** A cutting-plan calculator for small metal, aluminium and wood shops.
**Audience.** The person who prices a job and the one at the saw, on a desktop in the office or
a phone next to the bar rack. **Primary job.** Turn an order into a cutting list that uses fewer
bars, and make the saving visible.

The vernacular comes from the shop floor: 6 m bars on a rack, a yellow tape measure, the RAL paint
dabs that code bar ends in a steel yard, the cutting list taped to the saw, the kerf a blade eats.

## Tokens

| Name       | Hex       | Role                                                       |
| ---------- | --------- | ---------------------------------------------------------- |
| Galvanized | `#E8EBED` | page, like zinc-plated sheet                               |
| Sheet      | `#F7F8F9` | the order sheet the pieces are written on                  |
| Graphite   | `#24282C` | text, kerf cuts, rules                                     |
| Steel      | `#A7AFB6` | unused bar length, borders                                 |
| Tape       | `#F2C230` | the one accent: the ruler, the primary action, "keep" tags |

Piece colors are RAL paint codes used to mark stock: gentian blue `#0E4C92`, mint green `#20603D`,
traffic red `#C1121C`, signal violet `#6C4675`, nut brown `#5B3A29`, water blue `#0E6B6B`, then
anthracite `#383E42`.

**Type.** Barlow Condensed (600, 700) for the wordmark, figures and bar counts: a road-sign
grotesk that reads like stencilled shop labels. Barlow (400, 500) for body and inputs. One family,
two widths. Tabular figures everywhere a number lines up. Sentence case throughout.

## Layout

```
kerfplan  one-line purpose                                   EN PT   GitHub
------------------------------------------------------------------------------
order sheet (cutting list form) | 0    1 m    2 m    3 m    4 m    5 m    6 m   <- tape
  bars in stock                 | 13 bars of 6 m, 95,6% ends up as pieces
  pieces                        | 5x  [850|850|850|850|850|430|430|430|430]
  saw kerf, keep from           | 1x  [1200|430|430|...                  ]
  [ Calculate plan ]            | 3x  [2300      |1200  |1200  |1200  |::]
```

Left aligned. The form is a narrow sheet on the left; the plan takes the rest. On phones the
plan follows the form.

## Principles

- The bar is the memorable thing: drawn to scale under a tape-measure ruler, with the kerf as a
  real dark cut. Everything around it stays quiet.
- No cards for numbers: the result is one sentence plus a short row of figures.
- Printable: the plan prints as a clean cutting list for the saw.
- One motion moment: a new plan's bars are cut in from left to right, once; none with
  reduced motion.

## Sheets

A switch at the top of the order sheet chooses Bars or Sheets; each mode keeps its own order and
plan. In sheets mode every distinct layout is drawn to scale as an SVG under the same tape, with
its count (`3×`) in the left column, as the bars are:

- the usable area is **Steel**, like unused bar length; the edge trim is a hatched band around it,
  like scrap;
- each panel is a rectangle in its RAL color (one per panel kind, in order of entry), labelled with
  its name and size as ordered when the label fits, across or along the panel, at 12 px whatever
  the drawing's scale; `↻` marks a panel turned 90°;
- the kerf is drawn as **Graphite** strips to the right of and below each panel, never thinner
  than a pixel;
- the largest reusable offcut is outlined with a dashed **Tape** line and its size, the same
  yellow that marks leftovers to keep in bars mode.

Each drawing has a text alternative (panels per sheet and the offcut), and a one-line summary
under it. Tall sheets are capped in width so a layout fits a phone screen. Printing adds a table
of panel positions (x, y from the sheet corner) under each layout: the cutting list for the
panel saw.
