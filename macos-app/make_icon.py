"""Draw the app icon (1024 px PNG): gradient rounded square with a white SF Symbols waveform."""

import sys

from AppKit import (
    NSBezierPath, NSBitmapImageRep, NSCalibratedRGBColorSpace, NSColor, NSGradient,
    NSGraphicsContext, NSImage, NSImageSymbolConfiguration, NSMakeRect, NSPNGFileType,
)

SIZE = 1024


def main(out: str) -> None:
    rep = NSBitmapImageRep.alloc().initWithBitmapDataPlanes_pixelsWide_pixelsHigh_bitsPerSample_samplesPerPixel_hasAlpha_isPlanar_colorSpaceName_bytesPerRow_bitsPerPixel_(
        None, SIZE, SIZE, 8, 4, True, False, NSCalibratedRGBColorSpace, 0, 0)
    NSGraphicsContext.saveGraphicsState()
    NSGraphicsContext.setCurrentContext_(NSGraphicsContext.graphicsContextWithBitmapImageRep_(rep))
    inset = 100  # macOS icon grid: 824 px body on a 1024 canvas
    body = NSMakeRect(inset, inset, SIZE - 2 * inset, SIZE - 2 * inset)
    path = NSBezierPath.bezierPathWithRoundedRect_xRadius_yRadius_(body, 185, 185)
    top = NSColor.colorWithCalibratedRed_green_blue_alpha_(0.42, 0.33, 0.93, 1.0)
    bottom = NSColor.colorWithCalibratedRed_green_blue_alpha_(0.11, 0.64, 0.86, 1.0)
    NSGradient.alloc().initWithStartingColor_endingColor_(bottom, top).drawInBezierPath_angle_(path, 90)
    cfg = NSImageSymbolConfiguration.configurationWithPointSize_weight_(420, 6)  # semibold
    sym = NSImage.imageWithSystemSymbolName_accessibilityDescription_("waveform", None)
    sym = sym.imageWithSymbolConfiguration_(cfg)
    w, h = sym.size().width, sym.size().height
    white = NSImage.alloc().initWithSize_(sym.size())
    white.lockFocus()
    NSColor.whiteColor().set()
    from AppKit import NSRectFill, NSCompositingOperationDestinationIn, NSZeroRect
    NSRectFill(NSMakeRect(0, 0, w, h))
    sym.drawInRect_fromRect_operation_fraction_(NSMakeRect(0, 0, w, h), NSZeroRect, NSCompositingOperationDestinationIn, 1.0)
    white.unlockFocus()
    white.drawInRect_(NSMakeRect((SIZE - w) / 2, (SIZE - h) / 2, w, h))
    NSGraphicsContext.restoreGraphicsState()
    rep.representationUsingType_properties_(NSPNGFileType, {}).writeToFile_atomically_(out, True)


if __name__ == "__main__":
    main(sys.argv[1])
