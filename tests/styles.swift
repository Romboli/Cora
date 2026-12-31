// Check process-local style switching without installing fonts.
// tests/documents.py invokes this once per desktop distribution during make release.
import AppKit
import CoreText

let args = Array(CommandLine.arguments.dropFirst())
let family = args[0]
let expected = args[1].split(separator: ",").map(String.init)
for path in args.dropFirst(2) {
    let url = URL(fileURLWithPath: path) as CFURL
    precondition(CTFontManagerRegisterFontsForURL(url, .process, nil), path)
}

let regular = expected.first { $0.hasSuffix("-Regular") }!
let manager = NSFontManager.shared
let members = manager.availableMembers(ofFontFamily: family) ?? []
precondition(Set(members.map { $0[0] as! String }) == Set(expected), family)
for pair in stride(from: 0, to: expected.count, by: 2) {
    for direction in 0...1 {
        let name = expected[pair + direction]
        let target = expected[pair + 1 - direction]
        let font = NSFont(name: name, size: 18)!
        let desired: CTFontSymbolicTraits = direction == 0 ? .traitItalic : []
        let switched = CTFontCreateCopyWithSymbolicTraits(font, 18, nil, desired, .traitItalic)!
        precondition(CTFontCopyPostScriptName(switched) as String == target, name)
        let legacy = direction == 0
            ? manager.convert(font, toHaveTrait: .italicFontMask)
            : manager.convert(font, toNotHaveTrait: .italicFontMask)
        if legacy.fontName != target {
            // AppKit can assign different internal weights to the two Light faces.
            precondition(name.hasSuffix("-LightItalic") && legacy.fontName == regular, name)
            print("AppKit compatibility warning: \(name) → \(legacy.fontName). Core Text selected \(target).")
        }
    }
}
print("Style transitions verified", expected.count)
