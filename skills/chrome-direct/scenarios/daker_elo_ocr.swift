import Vision
import AppKit
for p in CommandLine.arguments.dropFirst() {
  guard let img = NSImage(contentsOfFile: p), let cg = img.cgImage(forProposedRect: nil, context: nil, hints: nil) else { continue }
  let r = VNRecognizeTextRequest(); r.recognitionLanguages = ["ko-KR","en-US"]; r.recognitionLevel = .accurate
  try? VNImageRequestHandler(cgImage: cg, options: [:]).perform([r])
  print((r.results ?? []).compactMap { $0.topCandidates(1).first?.string }.joined(separator: "\n")); print("\u{0C}")
}
