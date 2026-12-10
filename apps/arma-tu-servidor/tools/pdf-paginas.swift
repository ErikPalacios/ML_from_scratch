import Foundation
import PDFKit
import AppKit
// La hoja para imprimir (tools/check.mjs --solo hoja): el texto de cada página de un PDF, con PDFKit (macOS).
// uso: swift tools/pdf-paginas.swift <archivo.pdf> [carpeta]: JSON con el tamaño y el texto de cada página; con carpeta, también un PNG por página
let args = CommandLine.arguments
guard let doc = PDFDocument(url: URL(fileURLWithPath: args[1])) else { print("{\"error\":\"no abre\"}"); exit(1) }
var paginas: [[String: Any]] = []
for i in 0..<doc.pageCount {
  let p = doc.page(at: i)!
  let r = p.bounds(for: .mediaBox)
  paginas.append(["w": r.width, "h": r.height, "texto": p.string ?? ""])
  if args.count > 2 {
    let img = p.thumbnail(of: NSSize(width: r.width * 1.3, height: r.height * 1.3), for: .mediaBox)
    if let tiff = img.tiffRepresentation, let rep = NSBitmapImageRep(data: tiff), let png = rep.representation(using: .png, properties: [:]) {
      try? png.write(to: URL(fileURLWithPath: "\(args[2])/p\(i + 1).png"))
    }
  }
}
let d = try! JSONSerialization.data(withJSONObject: ["paginas": paginas])
print(String(data: d, encoding: .utf8)!)
