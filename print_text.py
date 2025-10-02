#!/usr/bin/env python3
"""
Simple text printer for Brother PT-P710BT
Usage: python3 print_text.py "Your text here"
"""
import sys
import usb.core
import usb.util
from PIL import Image, ImageDraw, ImageFont

# Constants from brother_pt
USBID_BROTHER = 0x04f9
P710BT_PRODUCT_ID = 0x20af
USB_OUT_EP_ID = 0x2
USB_IN_EP_ID = 0x81
PRINT_HEAD_PINS = 128
LINE_LENGTH_BYTES = 0x10


class MediaWidthToTapeMargin:
    margin = {
        4: 52,   # 3.5mm
        6: 48,   # 6mm
        9: 39,   # 9mm
        12: 29,  # 12mm
        18: 8,   # 19mm
        24: 0,   # 24mm
    }

    @staticmethod
    def to_print_width(tape_width: int):
        return PRINT_HEAD_PINS - MediaWidthToTapeMargin.margin[tape_width] * 2


def compress_buffer(buffer: bytearray):
    """Compress bytes to bits"""
    bits = bytearray()
    for i in range(0, len(buffer), 8):
        byte = 0
        for j in range(0, 8):
            value = buffer[i + j] if i + j < len(buffer) else 0
            if value > 0:
                byte |= (1 << (7 - j))
        bits.append(byte)
    return bits


def simple_packbits_encode(data):
    """Simple PackBits RLE encoding"""
    result = bytearray()
    i = 0
    while i < len(data):
        run_length = 1
        # Check for run
        while i + run_length < len(data) and data[i] == data[i + run_length] and run_length < 128:
            run_length += 1

        if run_length > 1:
            # Compressed run
            result.append((257 - run_length) & 0xFF)
            result.append(data[i])
            i += run_length
        else:
            # Literal run
            literal_start = i
            while i < len(data) and (i + 1 >= len(data) or data[i] != data[i + 1]) and i - literal_start < 128:
                i += 1
            literal_length = i - literal_start
            result.append(literal_length - 1)
            result.extend(data[literal_start:i])

    return bytes(result)


def create_text_image(text: str, media_width: int):
    """Create a simple text image"""
    # Calculate print height (excluding margins)
    print_height = MediaWidthToTapeMargin.to_print_width(media_width)

    # Estimate width - use a reasonable default
    font_size = int(print_height * 0.9)  # 0.6 * 1.5 = 0.9

    # Try to load a system font with Japanese support (Bold variants)
    font_paths = [
        "/System/Library/Fonts/ヒラギノ角ゴシック W6.ttc",  # Bold
        "/System/Library/Fonts/ヒラギノ角ゴシック W3.ttc",
        "/System/Library/Fonts/Hiragino Sans GB.ttc",
        "/System/Library/Fonts/Supplemental/Arial Unicode.ttf",
        "/Library/Fonts/Arial Unicode.ttf",
        "/System/Library/Fonts/Helvetica.ttc",
    ]

    font = None
    for font_path in font_paths:
        try:
            font = ImageFont.truetype(font_path, font_size)
            break
        except:
            continue

    if font is None:
        font = ImageFont.load_default()

    # Create temporary image to measure text
    temp_img = Image.new('L', (1, 1))
    draw = ImageDraw.Draw(temp_img)
    bbox = draw.textbbox((0, 0), text, font=font)
    text_width = bbox[2] - bbox[0]
    text_height = bbox[3] - bbox[1]

    # Add some padding
    img_width = text_width + 20

    # Create actual image
    img = Image.new('L', (img_width, print_height), color=255)  # white background
    draw = ImageDraw.Draw(img)

    # Center text vertically
    y_offset = (print_height - text_height) // 2 - bbox[1]
    draw.text((10, y_offset), text, font=font, fill=0)  # black text

    return img


def prepare_raster_data(image: Image, media_width: int):
    """Convert image to raster data"""
    # Convert to binary
    binary_image = image.point(lambda x: 0xFF if x < 128 else 0)

    # Create raster buffer
    buffer = bytearray()

    # Process each column
    for column in range(binary_image.width):
        # Leading margin
        buffer += b'\x00' * MediaWidthToTapeMargin.margin[media_width]

        # Printable raster
        for row in range(binary_image.height):
            buffer += b'\xFF' if binary_image.getpixel((column, row)) else b'\x00'

        # Trailing margin
        buffer += b'\x00' * MediaWidthToTapeMargin.margin[media_width]

    return compress_buffer(buffer)


def gen_raster_commands(rasterized_image: bytes):
    """Generate raster commands"""
    raster_cmd = b'\x47'
    zero_cmd = b'\x5A'
    cmd_buffer = []

    for i in range(0, len(rasterized_image), LINE_LENGTH_BYTES):
        line = rasterized_image[i:i + LINE_LENGTH_BYTES]
        if line == b'\x00' * len(line):
            cmd_buffer.append(zero_cmd)
        else:
            packed_line = simple_packbits_encode(line)
            cmd = raster_cmd + len(packed_line).to_bytes(2, "little") + packed_line
            cmd_buffer.append(cmd)

    return cmd_buffer


def print_text(text: str, media_width: int = 12):
    """Print text to PT-P710BT"""
    # Find printer
    dev = usb.core.find(idVendor=USBID_BROTHER, idProduct=P710BT_PRODUCT_ID)
    if dev is None:
        print("Error: Printer not found")
        return False

    # Detach kernel driver if necessary (Linux)
    try:
        if dev.is_kernel_driver_active(0):
            dev.detach_kernel_driver(0)
    except:
        pass

    # Set configuration
    dev.set_configuration()

    # Create image
    print(f"Creating image for text: '{text}'")
    img = create_text_image(text, media_width)

    # Prepare raster data
    print("Preparing raster data...")
    raster_data = prepare_raster_data(img, media_width)

    # Build command sequence
    print("Sending commands to printer...")
    commands = [
        b"\x00" * 100,                          # Invalidate
        b"\x1B\x40",                            # Initialize
        b"\x1B\x69\x61\x01",                    # Enter dynamic command mode (raster)
        b"\x1B\x69\x21\x00",                    # Enable status notification
        b"\x1B\x69\x7A\x84\x00" +
        media_width.to_bytes(1, 'little') +
        b"\x00" +
        (len(raster_data) >> 4).to_bytes(4, 'little') +
        b"\x00\x00",                            # Print information
        b"\x1B\x69\x4D\x40",                    # Set mode (auto-cut)
        b"\x1B\x69\x4B\x08",                    # Set advanced mode
        b"\x1B\x69\x64\x00\x00",                # Margin amount (0)
        b"\x4D\x02",                            # Set compression mode (TIFF)
    ]

    # Send initialization commands
    for cmd in commands:
        dev.write(USB_OUT_EP_ID, cmd)

    # Send raster data
    print(f"Sending {len(raster_data)} bytes of raster data...")
    for cmd in gen_raster_commands(raster_data):
        dev.write(USB_OUT_EP_ID, cmd)

    # Print and feed
    print("Printing...")
    dev.write(USB_OUT_EP_ID, b"\x1A")

    print("Done!")
    return True


if __name__ == "__main__":
    if len(sys.argv) < 2:
        print("Usage: python3 print_text.py 'Your text here'")
        sys.exit(1)

    text = sys.argv[1]
    print_text(text)
