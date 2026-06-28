import Foundation
import Vision
import AppKit

let args = CommandLine.arguments
guard args.count >= 3 else {
    fputs("Usage: swift ocr.swift <output-dir> <image>...\n", stderr)
    exit(2)
}

let outputDir = URL(fileURLWithPath: args[1], isDirectory: true)
try FileManager.default.createDirectory(at: outputDir, withIntermediateDirectories: true)

func pageNumber(_ path: String) -> Int {
    let name = URL(fileURLWithPath: path).deletingPathExtension().lastPathComponent
    if name == "手写英语词根词缀" { return 1 }
    let pattern = #"(\d+)$"#
    if let range = name.range(of: pattern, options: .regularExpression) {
        return Int(name[range]) ?? Int.max
    }
    return Int.max
}

let imagePaths = args.dropFirst(2).sorted {
    let lhs = pageNumber($0)
    let rhs = pageNumber($1)
    return lhs == rhs ? $0 < $1 : lhs < rhs
}

for path in imagePaths {
    autoreleasepool {
        let url = URL(fileURLWithPath: path)
        guard let image = NSImage(contentsOf: url),
              let cgImage = image.cgImage(forProposedRect: nil, context: nil, hints: nil) else {
            fputs("Could not load image: \(path)\n", stderr)
            return
        }

        let request = VNRecognizeTextRequest()
        request.recognitionLevel = .accurate
        request.usesLanguageCorrection = true
        request.recognitionLanguages = ["en-US", "zh-Hans"]
        request.minimumTextHeight = 0.01

        let handler = VNImageRequestHandler(cgImage: cgImage, options: [:])
        do {
            try handler.perform([request])
            let lines = (request.results ?? []).compactMap { $0.topCandidates(1).first?.string }
            let page = pageNumber(path)
            let out = outputDir.appendingPathComponent(String(format: "%03d.md", page))
            let body = """
            # 第 \(page) 页

            来源图片：\(url.lastPathComponent)

            \(lines.joined(separator: "\n"))

            """
            try body.write(to: out, atomically: true, encoding: .utf8)
            print("OCR page \(page): \(lines.count) lines")
        } catch {
            fputs("OCR failed for \(path): \(error)\n", stderr)
        }
    }
}
