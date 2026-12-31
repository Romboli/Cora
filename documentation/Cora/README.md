<!-- Generated above the family notes boundary. Run make docs to refresh. -->
# Romboli Cora

![Romboli Cora in 6 weights with a Portuguese reading sample](Specimen.png)

A name may appear on a building, in a mobile navigation bar and at the bottom of an invoice. Romboli Cora is a Brazilian sans serif designed for all three settings. Circular bowls meet square details. A curved foot distinguishes the lowercase l from the capital I.

The family takes its name from Brazilian poet Cora Coralina. Its first reading proofs were written in Brazilian Portuguese, with close attention to accents, currency and long passages of text. The upright and italic designs share a two-storey a and a closed, slashed zero. Tabular figures align columns of currency, while proportional figures follow the rhythm of prose.

## Specifications

**Upright and italic** · Light (300) · Regular (400) · Medium (500) · SemiBold (600) · Bold (700) · ExtraBold (800)

**Repertoire** · 969 glyphs · 886 Unicode code points

**OpenType** · `ccmp` `dnom` `frac` `kern` `liga` `locl` `mark` `mkmk` `numr` `pnum` `subs` `sups` `tnum`

## Use

Install the [variable fonts](../../fonts/variable) or the individual desktop styles from the [release](https://github.com/Romboli/Cora/releases). Installing both can duplicate styles.

For the web, keep `cora.css` beside the variable WOFF2 files and use `font-family: "Romboli Cora", sans-serif`.

## Language evidence

619 Latin-script inventories include every base character. 246 also have usable reference texts. These counts include variants. Editorial suitability requires native review.

### Auxiliary characters to review

| Language | Outside the font | Design consideration |
| --- | --- | --- |
| Acoli | Ʈ ʈ | Check the hook against local print samples. |
| Bushi | ƀ Ƀ | Check stroke placement in both cases. |
| Dazaga | Ɨ ɨ | Check bar height and distinction from I. |
| Galician | ɑ Ɑ | Establish where the phonetic alphabet is needed. |
| Gawwada | ʔ ʕ | Check the two opposing consonant forms in context. |
| Kasem | Ǝ Ɩ Ʊ ǝ ɩ ʊ | Compare the three vowel pairs with existing vowels. |
| Lakota | ƞ Ƞ | Verify the historic spelling and descending leg. |
| Loma, Liberia | Ƃ ƃ | Check the top bar against printed B variants. |
| Luo | Ʈ ʈ | Confirm local orthographic usage of hooked T. |
| Mbere | Ʃ Ɍ ɍ ʃ Ꞵ ꞵ | Review the three letter pairs together. Diaeresis below is included. |
| Ngambay | Ǝ Ɨ ǝ ɨ | Check turned E and barred I in running text. |
| Nuer | Ʈ ʈ | Check use in older texts and modern alternatives. |
| Punu | Ꞵ ꞵ | Verify preferred Latin beta proportions. |
| Riffian (Latin) | Ƹ ƹ Ȓ ȓ | Check inverted breve placement over R and reversed ezh forms. The combining inverted breve is included. |
| Skolt Sami | ˈ ˊ | Check spacing of modifier signs separately from combining accents. |
| Sudanese Arabic | ʾ ʿ | Distinguish both transliteration signs from quotation marks. The double macron below is included. |
| Tafi | Ɩ Ʊ ɩ ʊ | Validate vowel contrasts in both cases. Both requested tone marks are included. |
| Tsamai | ʕ | Check height and spacing in transliteration. |
| Wendat | Ȣ ȣ | Verify proportions of the single OU letter. |
| gevové | Ꞵ ꞵ | Verify Latin beta forms separately from Greek beta. |

<!-- Family notes -->

## Compatibility

- **macOS style selection.** In the tested AppKit environment, removing italics from Light Italic with `NSFontManager` can select Regular instead of Light. This affects both distributions. Select Light explicitly in the style menu. In native apps use `CTFontCreateCopyWithSymbolicTraits` with the italic mask, which retained all six weights in both directions. The release check registers each distribution only in its own process.
- **PDF search.** Some Core Graphics PDFs extract ligatures as single characters or insert spaces near combining marks. In PDFKit, search for `office`, `afflux` and `buffer`, then copy `Ọ̀YỌ́` and `ḭ́j`. Disabling standard ligatures can help with Latin words. For reliable extraction, preserve full Unicode clusters in the PDF’s ToUnicode map. The [proof exporter](../../scripts/searchable.py) demonstrates this for short left-to-right samples.
- **Technical symbols.** The full fonts cover µ/μ/Μ, π/Π, Ω/ω and Ⓓ/ⓓ. This is partial Greek coverage. Preserve the original case of units in technical documents because case changes can alter their meaning.

## Sources and review

Edit outlines, anchors and weight-dependent kerning in the UFOs under [sources/Cora](../../sources/Cora). Designspaces define axes, masters and instances. [Roman.designspace](../../sources/Cora/Roman.designspace) supplies the named weights. The build generates `cora.css` from `web_css()` in [metadata.py](../../scripts/metadata.py). All masters include the same four OpenType files in order.

| File | Edit here |
| --- | --- |
| [composition.fea](../../sources/Cora/composition.fea) | Character composition, mark selection and localized forms |
| [kerning.fea](../../sources/Cora/kerning.fea) | Shared enumerated pairs and classes |
| [fractions.fea](../../sources/Cora/fractions.fea) | Number classes, grouping, decimal boundaries and fractions |
| [forms.fea](../../sources/Cora/forms.fea) | Ligatures, superscripts, subscripts and number widths |

Keep fraction processing before proportional and tabular substitutions. It uses proportional glyphs internally and restores them before width selection.
