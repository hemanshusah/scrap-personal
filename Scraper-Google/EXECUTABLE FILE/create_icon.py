# create_icon.py
import os
from PIL import Image, ImageDraw, ImageFont

def create_app_icon():
    # Create different size requirements for macOS icons
    sizes = [16, 32, 64, 128, 256, 512, 1024]
    
    # Create base image (1024x1024)
    icon_size = (2024, 1024)
    background_color = "white"  # White background
    
    # Create base image
    base = Image.new('RGB', icon_size, background_color)
    draw = ImageDraw.Draw(base)
    
    try:
        # Try to use a bold system font
        font = ImageFont.truetype("/System/Library/Fonts/Helvetica.ttc", 400)
    except:
        try:
            # Alternative font paths
            font = ImageFont.truetype("/usr/share/fonts/truetype/helvetica.ttf", 400)
        except:
            # Fallback to default font
            font = ImageFont.load_default()
    
    # Text settings
    text_parts = ["DA", "Z", "U'S"]
    colors = ["#FF4500", "black", "#FF4500"]  # Orange, Black, Orange
    
    # Calculate total width to center the text
    total_width = 0
    for part in text_parts:
        bbox = draw.textbbox((0, 0), part, font=font)
        total_width += bbox[2] - bbox[0]
    
    # Add some spacing between letters
    spacing = 5
    total_width += spacing * (len(text_parts) - 1)
    
    # Starting position
    x = (icon_size[0] - total_width) // 2
    y = (icon_size[1] - (font.size + 100)) // 2
    
    # Draw each part of the text
    for text, color in zip(text_parts, colors):
        bbox = draw.textbbox((0, 0), text, font=font)
        text_width = bbox[2] - bbox[0]
        draw.text((x, y), text, fill=color, font=font)
        x += text_width + spacing
    
    # Create iconset directory
    iconset_dir = "CompanyScraper.iconset"
    os.makedirs(iconset_dir, exist_ok=True)
    
    # Generate all required sizes
    for size in sizes:
        scaled = base.resize((size, size), Image.Resampling.LANCZOS)
        scaled.save(f"{iconset_dir}/icon_{size}x{size}.png")
    
    # Convert to icns using iconutil (macOS command)
    os.system(f"iconutil -c icns {iconset_dir}")
    
    return "CompanyScraper.icns"

if __name__ == "__main__":
    create_app_icon()