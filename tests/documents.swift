// Verify native cursor positions and text extraction during make release.
// Invoked by tests/documents.py with the fonts and generated PDFs.
import AppKit
import CoreText
import PDFKit

// Verify both native PDFKit behaviour and the explicit ToUnicode proof.
let expected = try String(contentsOfFile: "tests/searchable.txt", encoding: .utf8)
    .trimmingCharacters(in: .newlines)
let weights = CommandLine.arguments[1].split(separator: ",").map { Int($0)! }
var checks = 0
var documents = 0
for file in CommandLine.arguments.dropFirst(2) {
    let path = URL(fileURLWithPath: file)
    if file.hasSuffix(".pdf") {
        documents += 1
        let doc = PDFDocument(url: path)!
        precondition(doc.string == expected, "\(file) \(doc.string ?? "")")
        for word in ["office", "afflux", "buffer", "Ọ̀YỌ́", "ḭ́j", "2Π", "Ωω", "ⓓ", "ȷ", "ǰ"] {
            precondition(doc.findString(word, withOptions: []).count == 1, "\(file) · \(word)")
        }
        continue
    }
    let d = (CTFontManagerCreateFontDescriptorsFromURL(path as CFURL) as! [CTFontDescriptor])[0]
    for w in file.contains("variable") ? weights : [0] {
        let descriptor = w == 0 ? d : CTFontDescriptorCreateCopyWithVariation(d,2003265652 as CFNumber,CGFloat(w))
        let font = CTFontCreateWithFontDescriptor(descriptor,1000,nil)
        func line(_ s: String) -> CTLine {
            CTLineCreateWithAttributedString(NSAttributedString(string:s,attributes:[.font:font,.ligature:1]))
        }
        for (text, character) in [("fi","ﬁ"),("ffi","ﬃ"),("fl","ﬂ"),("ffl","ﬄ"),("ff","ﬀ")] {
            let run = line(text)
            let runs = CTLineGetGlyphRuns(run) as! [CTRun]
            precondition(runs.count == 1 && CTLineGetGlyphCount(run) == 1, "Missing ligature: \(text)")
            let actual = (CTRunGetAttributes(runs[0]) as NSDictionary)[kCTFontAttributeName] as! CTFont
            let source = CTFontCopyAttribute(actual, kCTFontURLAttribute) as! URL
            precondition(source.resolvingSymlinksInPath().path == path.resolvingSymlinksInPath().path, file)
            if w != 0 {
                let axis = 2003265652 as NSNumber
                let axes = CTFontCopyVariationAxes(actual) as! [NSDictionary]
                let weight = axes.first { $0[kCTFontVariationAxisIdentifierKey] as? NSNumber == axis }!
                let values = CTFontCopyVariation(actual) as NSDictionary?
                let effective = values?[axis] ?? weight[kCTFontVariationAxisDefaultValueKey]
                precondition((effective as? NSNumber)?.doubleValue == Double(w), "Unexpected weight: \(w)")
            }
            var code = character.utf16.first!
            var expectedGlyph: CGGlyph = 0
            var glyph: CGGlyph = 0
            precondition(CTFontGetGlyphsForCharacters(font, &code, &expectedGlyph, 1))
            CTRunGetGlyphs(runs[0], CFRangeMake(0,1), &glyph)
            precondition(glyph == expectedGlyph && glyph != 0, text)
            let pos = (0...text.utf16.count).map{CTLineGetOffsetForStringIndex(run,$0,nil)}
            for (index,x) in pos.enumerated() {
                precondition(CTLineGetStringIndexForPosition(run,CGPoint(x:x,y:0)) == index)
            }
            if text != "ff" {
                let end = String(text.suffix(1))
                let width = CTLineGetOffsetForStringIndex(line(end),1,nil)
                precondition(abs(pos.last! - pos[pos.count-2] - width) <= 2,"\(file) \(text) \(pos) \(width)")
            }
        }
        checks += 1
    }
}
precondition(checks == 4 * weights.count && documents == checks)
print("CoreText caret settings", checks)
