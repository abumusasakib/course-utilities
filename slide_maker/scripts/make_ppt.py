"""
Module: make_ppt.py
Description: A reusable utility module for programmatically generating PowerPoint (.pptx)
             presentations using structured slide data loaded from JSON configuration files.
"""

import json
import sys
import os
from pptx import Presentation
from pptx.util import Inches, Pt
from pptx.enum.shapes import MSO_SHAPE
from pptx.dml.color import RGBColor


def create_presentation(title_text, subtitle_text, slides_data, output_path):
    """
    Generates a high-quality PowerPoint presentation using a blank layout
    and custom drawing commands.
    """
    prs = Presentation()
    
    # Set to standard 16:9 widescreen dimensions
    prs.slide_width = Inches(13.333)
    prs.slide_height = Inches(7.5)
    
    # 6 is usually the Blank slide layout in standard templates
    blank_layout = prs.slide_layouts[6]
    
    # Theme Colors
    color_navy = RGBColor(15, 30, 60)      # #0F1E3C
    color_teal = RGBColor(20, 184, 166)    # #14B8A6 (Bright Teal)
    color_dark_teal = RGBColor(13, 148, 136) # #0D9488 (Darker Teal)
    color_slate = RGBColor(71, 85, 105)    # #475569
    color_light_slate = RGBColor(148, 163, 184) # #94A3B8
    color_bg = RGBColor(248, 250, 252)     # #F8FAFC
    color_white = RGBColor(255, 255, 255)
    color_border = RGBColor(226, 232, 240)  # #E2E8F0
    color_coral = RGBColor(239, 68, 68)     # #EF4444
    color_amber = RGBColor(245, 158, 11)    # #F59E0B

    # --- Slide 1: Title Slide (Dark Theme) ---
    slide = prs.slides.add_slide(blank_layout)
    slide.background.fill.solid()
    slide.background.fill.fore_color.rgb = color_navy
    
    # Left accent vertical bar
    accent_bar = slide.shapes.add_shape(MSO_SHAPE.RECTANGLE, Inches(0), Inches(0), Inches(0.4), Inches(7.5))
    accent_bar.fill.solid()
    accent_bar.fill.fore_color.rgb = color_teal
    accent_bar.line.fill.background()
    
    # Title & Subtitle text box
    title_box = slide.shapes.add_textbox(Inches(1.0), Inches(2.2), Inches(11.3), Inches(3.5))
    tf = title_box.text_frame
    tf.word_wrap = True
    
    p1 = tf.paragraphs[0]
    p1.text = title_text
    p1.font.name = 'Tahoma'
    p1.font.size = Pt(44)
    p1.font.bold = True
    p1.font.color.rgb = color_white
    p1.space_after = Pt(14)
    
    p2 = tf.add_paragraph()
    p2.text = subtitle_text
    p2.font.name = 'Tahoma'
    p2.font.size = Pt(24)
    p2.font.italic = True
    p2.font.color.rgb = color_light_slate

    # --- Content Slides ---
    slide_counter = 0
    for slide_info in slides_data:
        slide = prs.slides.add_slide(blank_layout)
        
        # Set light background
        slide.background.fill.solid()
        slide.background.fill.fore_color.rgb = color_bg
        
        # Solid Navy header bar spanning the top width
        header_bar = slide.shapes.add_shape(MSO_SHAPE.RECTANGLE, Inches(0), Inches(0), Inches(13.333), Inches(1.2))
        header_bar.fill.solid()
        header_bar.fill.fore_color.rgb = color_navy
        header_bar.line.fill.background()
        
        # Group slide paragraphs into logically styled text
        paragraphs = slide_info.get("paragraphs", [])
        
        # Determine font sizes dynamically based on paragraph count to prevent overflow
        num_paragraphs = len(paragraphs)
        if num_paragraphs <= 5:
            size_title = 38
            size_l0 = 30
            size_l1 = 22
            space_before_l0 = 14
            space_after_l0 = 6
            space_after_l1 = 8
        elif num_paragraphs <= 8:
            size_title = 36
            size_l0 = 24
            size_l1 = 18
            space_before_l0 = 10
            space_after_l0 = 4
            space_after_l1 = 6
        else:
            size_title = 30
            size_l0 = 20
            size_l1 = 14
            space_before_l0 = 8
            space_after_l0 = 3
            space_after_l1 = 4

        # Slide Title text inside header bar (Tahoma, dynamically sized, not capitalized)
        title_box = slide.shapes.add_textbox(Inches(0.5), Inches(0.15), Inches(12.333), Inches(0.9))
        tf = title_box.text_frame
        tf.word_wrap = True
        p = tf.paragraphs[0]
        p.text = slide_info.get("title", "")
        p.font.name = 'Tahoma'
        p.font.size = Pt(size_title)
        p.font.bold = True
        p.font.color.rgb = color_white
        
        if paragraphs:
            # Layout parameters within the 95% "action safe" zone
            c_left = Inches(0.8)
            c_top = Inches(1.6)
            c_width = Inches(11.733)
            c_height = Inches(5.2)
            
            # Draw a single white content container card spanning the full width
            box = slide.shapes.add_shape(MSO_SHAPE.RECTANGLE, c_left, c_top, c_width, c_height)
            box.fill.solid()
            box.fill.fore_color.rgb = color_white
            box.line.color.rgb = color_border
            box.line.width = Pt(1.5)
            
            # Left accent strip (Teal)
            accent_w = Inches(0.15)
            strip = slide.shapes.add_shape(MSO_SHAPE.RECTANGLE, c_left, c_top, accent_w, c_height)
            strip.fill.solid()
            strip.fill.fore_color.rgb = color_dark_teal
            strip.line.fill.background()
            
            # Unified text frame inside the container
            tb = slide.shapes.add_textbox(c_left + Inches(0.4), c_top + Inches(0.2), c_width - Inches(0.6), c_height - Inches(0.4))
            tf = tb.text_frame
            tf.word_wrap = True
            
            first = True
            for p_info in paragraphs:
                level = p_info.get("level", 0)
                text = p_info.get("text", "")
                
                sp = tf.paragraphs[0] if first else tf.add_paragraph()
                first = False
                
                if level == 0:
                    # Main idea / Heading 1 inside slide (dynamically sized, bold, Navy)
                    sp.text = text
                    sp.font.name = 'Tahoma'
                    sp.font.size = Pt(size_l0)
                    sp.font.bold = True
                    sp.font.color.rgb = color_navy
                    sp.space_before = Pt(space_before_l0)
                    sp.space_after = Pt(space_after_l0)
                else:
                    # Sub-bullet (dynamically sized, regular, Slate)
                    indent = "    " * (level - 1) if level > 1 else ""
                    sp.text = f"{indent}• {text}"
                    sp.font.name = 'Tahoma'
                    sp.font.size = Pt(size_l1)
                    sp.font.bold = False
                    sp.font.color.rgb = color_slate
                    sp.space_after = Pt(space_after_l1)
        
        slide_counter += 1

    # Save presentation
    output_dir = os.path.dirname(output_path)
    if output_dir and not os.path.exists(output_dir):
        os.makedirs(output_dir, exist_ok=True)
        
    prs.save(output_path)
    print(f"[Success] Presentation saved as: {output_path}")


def load_config_and_generate(config_path):
    """
    Loads presentation configuration from a JSON file and generates the slides.

    Parameters:
    -----------
    config_path : str
        Path to the JSON configuration file.
    """
    try:
        if not os.path.exists(config_path):
            print(f"[Error] Configuration file not found at: {config_path}")
            sys.exit(1)

        with open(config_path, "r", encoding="utf-8") as f:
            config = json.load(f)

        course_title = config.get("course_title", "Discrete Mathematics")
        course_subtitle = config.get("course_subtitle", "")
        output_file = config.get("output_file", "Slides.pptx")
        slides_data = config.get("slides_data", [])

        if not slides_data:
            print("[Warning] No slide data found in the configuration file.")

        create_presentation(course_title, course_subtitle, slides_data, output_file)

    except json.JSONDecodeError as e:
        print(f"[Error] Failed to parse JSON configuration file: {e}")
        sys.exit(1)
    except Exception as e:
        print(f"[Error] An unexpected error occurred: {e}")
        sys.exit(1)

if __name__ == "__main__":
    # If a configuration path is passed as a command-line argument, use it.
    # Otherwise, default to the Week 1 configuration.
    if len(sys.argv) > 1:
        config_file = sys.argv[1]
    else:
        config_file = "d:/courses/cse201/config/week1.json"
        print(f"[Info] No configuration file specified. Using default: {config_file}")

    load_config_and_generate(config_file)
