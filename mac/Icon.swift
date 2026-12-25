import AppKit

let destination = URL(fileURLWithPath: CommandLine.arguments[1])
let ivory = NSColor(srgbRed: 0.94, green: 0.91, blue: 0.85, alpha: 1)
let orange = NSColor(srgbRed: 0.81, green: 0.36, blue: 0.18, alpha: 1)
let dark = NSColor(srgbRed: 0.11, green: 0.13, blue: 0.12, alpha: 1)

func shape(_ rect: NSRect, _ radius: CGFloat, _ color: NSColor) {
    color.setFill()
    NSBezierPath(roundedRect: rect, xRadius: radius, yRadius: radius).fill()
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
        shape(NSRect(x: 84, y: 84, width: 856, height: 856), 190, ivory)
        shape(NSRect(x: 180, y: 458, width: 664, height: 340), 66, dark)
        for (index, height) in [70, 145, 210, 135, 85, 165, 95].enumerated() {
            shape(NSRect(x: 287 + index * 68, y: 628 - height / 2, width: 42, height: height), 21, orange)
        }
        for x in [180, 564] {
            shape(NSRect(x: x, y: 168, width: 280, height: 230), 115, dark.withAlphaComponent(0.17))
            shape(NSRect(x: x + 24, y: 180, width: 232, height: 232), 116, ivory)
            shape(NSRect(x: x + 127, y: 317, width: 26, height: 69), 13, orange)
        }
        let name = "icon_\(size)x\(size)" + (scale == 2 ? "@2x" : "") + ".png"
        try image.representation(using: .png, properties: [:])!.write(to: destination.appendingPathComponent(name))
    }
}
