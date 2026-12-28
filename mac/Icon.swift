import AppKit

let destination = URL(fileURLWithPath: CommandLine.arguments[1])
let ivory = NSColor(srgbRed: 0.94, green: 0.91, blue: 0.85, alpha: 1)
let orange = NSColor(srgbRed: 0.81, green: 0.36, blue: 0.18, alpha: 1)
let dark = NSColor(srgbRed: 0.11, green: 0.13, blue: 0.12, alpha: 1)
let cream = NSColor(srgbRed: 0.99, green: 0.97, blue: 0.91, alpha: 1)

func shape(_ rect: NSRect, _ radius: CGFloat, _ color: NSColor) {
    color.setFill()
    NSBezierPath(roundedRect: rect, xRadius: radius, yRadius: radius).fill()
}

func drawPortableRadio() {
    shape(NSRect(x: 84, y: 84, width: 856, height: 856), 190, dark)
    NSGraphicsContext.saveGraphicsState()
    let antenna = NSAffineTransform()
    antenna.translateX(by: 640, yBy: 674)
    antenna.rotate(byDegrees: -42)
    antenna.concat()
    shape(NSRect(x: -15, y: 0, width: 30, height: 277), 15, cream)
    shape(NSRect(x: -31, y: 246, width: 62, height: 62), 31, orange)
    NSGraphicsContext.restoreGraphicsState()

    shape(NSRect(x: 166, y: 207, width: 692, height: 449), 88, ivory)
    shape(NSRect(x: 220, y: 284, width: 308, height: 293), 40, dark)
    for row in 0..<6 {
        shape(NSRect(x: 250, y: 311 + row * 42, width: 248, height: 20), 10, cream)
    }

    shape(NSRect(x: 577, y: 318, width: 204, height: 204), 102, dark.withAlphaComponent(0.26))
    shape(NSRect(x: 577, y: 332, width: 204, height: 204), 102, cream)
    shape(NSRect(x: 587, y: 342, width: 184, height: 184), 92, ivory)
    let pointer = NSAffineTransform()
    pointer.translateX(by: 679, yBy: 434)
    pointer.rotate(byDegrees: -50)
    pointer.concat()
    shape(NSRect(x: -14, y: 20, width: 28, height: 66), 14, orange)
}

for size in [16, 32, 128, 256, 512] {
    for scale in [1, 2] {
        let pixels = size * scale
        let image = NSBitmapImageRep(bitmapDataPlanes: nil, pixelsWide: pixels, pixelsHigh: pixels,
            bitsPerSample: 8, samplesPerPixel: 4, hasAlpha: true, isPlanar: false,
            colorSpaceName: .deviceRGB, bytesPerRow: 0, bitsPerPixel: 0)!
        NSGraphicsContext.current = NSGraphicsContext(bitmapImageRep: image)
        let transform = NSAffineTransform()
        transform.scale(by: CGFloat(pixels) / 1024)
        transform.concat()
        drawPortableRadio()
        let name = "icon_\(size)x\(size)" + (scale == 2 ? "@2x" : "") + ".png"
        try image.representation(using: .png, properties: [:])!.write(to: destination.appendingPathComponent(name))
    }
}
