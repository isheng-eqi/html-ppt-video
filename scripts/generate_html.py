#!/usr/bin/env python3
"""
generate_html.py - Convert analysis.json to a data-driven HTML presentation.

Every slide's content is derived from the actual analysis data:
scene timing, frame-level colors, technique tags, and purple density.
No placeholders. No hardcoded text.

Usage:
  python generate_html.py --analysis analysis.json --output index.html
"""

import json, os, sys, argparse

# Force UTF-8 on Windows
if sys.platform == 'win32':
    try:
        sys.stdout.reconfigure(encoding='utf-8')
    except Exception:
        pass

# ============================================================
# DESIGN DECISIONS - maps analysis data to HTML parameters
# ============================================================

def decide_theme(global_style):
    """Map analyzed colors to CSS token values."""
    colors = global_style.get('primary_colors', ['#F0F0F0', '#6060F0', '#C0C0F0', '#3030C0', '#F0C0E8'])
    return {
        'bg': colors[0] if len(colors) > 0 else '#F0F0F0',
        'accent': colors[1] if len(colors) > 1 else '#6060F0',
        'accent_light': colors[2] if len(colors) > 2 else '#C0C0F0',
        'accent_dark': colors[3] if len(colors) > 3 else '#3030C0',
        'pink': colors[4] if len(colors) > 4 else '#F0C0E8',
    }

def decide_element_count(edge_density_max, edge_density_avg):
    """Map edge density to elements-per-slide."""
    if edge_density_max <= 2:
        return (1, 2)
    elif edge_density_max <= 4:
        return (1, 3)
    elif edge_density_max <= 7:
        return (3, 6)
    else:
        return (5, 12)

def decide_animation_style(motion_data, global_style):
    """Map motion rhythm to CSS animation parameters."""
    rhythm_type = global_style.get('motion_rhythm_type', 'gentle_flow')
    motion_max = global_style.get('motion_max', 10)

    if rhythm_type in ('violent_burst', 'pulsed_wave') or motion_max > 30:
        return {
            'type': 'snap_in', 'duration': '0.4s',
            'ease': 'cubic-bezier(.25,.8,.25,1)',
            'stagger_delay': '0.10s',
            'description': 'fast-snap'
        }
    elif rhythm_type == 'gentle_flow' or motion_max < 15:
        return {
            'type': 'gentle_fade', 'duration': '0.8s',
            'ease': 'ease-out', 'stagger_delay': '0.18s',
            'description': 'smooth-fade'
        }
    else:
        return {
            'type': 'balanced', 'duration': '0.5s',
            'ease': 'cubic-bezier(.25,.8,.25,1)',
            'stagger_delay': '0.12s',
            'description': 'balanced'
        }

def decide_slide_structure(scenes, purple_curve, white_gaps, global_style):
    """Build the slide sequence using the purple curve as energy guide."""
    num_slides = len(purple_curve)
    slides = []

    for i in range(num_slides):
        purple = purple_curve[i]
        is_gap = i in white_gaps

        if is_gap:
            pulse_level = 0
            description = "breath"
        elif purple >= 20:
            pulse_level = 4
            description = "purple_peak"
        elif purple >= 15:
            pulse_level = 3
            description = "purple_burst"
        elif purple >= 8:
            pulse_level = 2
            description = "purple_rise"
        elif purple >= 3:
            pulse_level = 1
            description = "purple_hint"
        else:
            pulse_level = 0
            description = "neutral"

        slides.append({
            'index': i,
            'pulse_level': pulse_level,
            'purple_density': purple,
            'description': description,
            'use_pink': purple >= 15,
            'is_gap': is_gap,
        })

    return slides

def decide_durations(slides, video_duration):
    """Distribute video duration across slides, weighted by purple density."""
    total_dur = video_duration
    weights = []
    for s in slides:
        if s['is_gap']:
            weights.append(0.6)
        elif s['pulse_level'] >= 3:
            weights.append(1.6)
        elif s['pulse_level'] == 2:
            weights.append(1.2)
        else:
            weights.append(1.0)

    total_weight = sum(weights)
    durs_ms = [int(total_dur * 1000 * w / total_weight) for w in weights]
    durs_ms = [max(1500, min(6000, d)) for d in durs_ms]
    return durs_ms

# ============================================================
# CSS GENERATION
# ============================================================

def generate_css(tokens, anim_style, el_count, slides):
    """Generate the full inline <style> block."""
    has_pink = any(s['use_pink'] for s in slides)
    sd = anim_style['stagger_delay']
    sd_val = float(sd.replace('s', ''))

    css = f'''    *,*::before,*::after{{box-sizing:border-box;margin:0;padding:0}}
    html,body{{width:100vw;height:100vh;overflow:hidden;background:{tokens['bg']};font-family:'Noto Sans SC','Inter','Microsoft YaHei','PingFang SC',sans-serif;-webkit-font-smoothing:antialiased;letter-spacing:-.01em;color:{tokens['accent_dark']}}}
    .sc{{position:absolute;inset:0;display:flex;flex-direction:column;align-items:center;justify-content:center;overflow:hidden;opacity:0;transition:opacity .55s cubic-bezier(.4,0,.2,1);pointer-events:none}}
    .sc.on{{opacity:1;pointer-events:auto;z-index:2}}
    .ct{{position:relative;z-index:1;display:flex;flex-direction:column;align-items:center;justify-content:center;gap:14px;text-align:center}}
    .orb{{position:absolute;border-radius:50%;pointer-events:none;z-index:0}}
    .ring{{position:absolute;border-radius:50%;pointer-events:none;z-index:0;border:1px solid {tokens['accent']}18}}
    .kicker{{font-size:13px;font-weight:600;letter-spacing:.12em;text-transform:uppercase;color:{tokens['accent']};opacity:.8}}
    h1{{font-size:72px;font-weight:800;letter-spacing:-.035em;line-height:1.08}}
    h2{{font-size:46px;font-weight:700;letter-spacing:-.025em;line-height:1.12}}
    p{{font-size:16px;color:{tokens['accent_light']};max-width:480px;line-height:1.6}}
    .grad{{background:linear-gradient(135deg,{tokens['accent']},{tokens['accent_light']} 45%,{tokens['pink']});-webkit-background-clip:text;background-clip:text;-webkit-text-fill-color:transparent;color:transparent}}
    .tag{{display:inline-block;padding:4px 14px;border-radius:20px;font-size:11px;font-weight:500;letter-spacing:.04em;color:{tokens['accent']};background:{tokens['accent']}10;border:1px solid {tokens['accent']}26;transition:transform .15s}}
    .tag:hover{{transform:scale(1.08)}}'''

    if has_pink:
        css += f'\n    .tag.pk{{color:#C060A0;background:{tokens["pink"]}14;border-color:{tokens["pink"]}40}}'

    css += f'''
    .crd{{background:{tokens['bg']}DD;border:1px solid {tokens['accent']}1A;border-radius:18px;padding:28px 36px;box-shadow:0 4px 24px rgba(32,32,72,.04);text-align:center;transition:transform .4s}}
    .crd:hover{{transform:perspective(800px) rotateY(6deg) rotateX(-2deg)}}
    .sw{{display:inline-block;width:40px;height:40px;border-radius:10px;border:1px solid rgba(0,0,0,.05);transition:transform .2s}}
    .sw:hover{{transform:scale(1.25)}}
    .nav{{position:fixed;bottom:28px;left:50%;transform:translateX(-50%);display:flex;gap:10px;z-index:999}}
    .nd{{width:8px;height:8px;border-radius:50%;background:{tokens['accent']}33;border:none;cursor:pointer;transition:all .3s;padding:0}}
    .nd.on{{background:{tokens['accent']};transform:scale(1.4)}}
    .kb{{position:fixed;bottom:20px;right:24px;z-index:999;font-family:'JetBrains Mono',monospace;font-size:10px;color:{tokens['accent_light']};pointer-events:none}}
    .ai{{position:fixed;top:14px;right:14px;z-index:999;display:flex;align-items:center;gap:6px;padding:4px 10px;border-radius:14px;background:{tokens['accent']}0F;border:1px solid {tokens['accent']}1F;font-family:'JetBrains Mono',monospace;font-size:10px;color:{tokens['accent']};opacity:0;transition:opacity .4s;pointer-events:none}}
    .ai.show{{opacity:1}}
    .dt{{width:5px;height:5px;border-radius:50%;background:{tokens['accent']}}}
    .lv{{animation:blk .8s ease-in-out infinite}}@keyframes blk{{0%,100%{{opacity:1}}50%{{opacity:.2}}}}

    @keyframes up{{from{{opacity:0;transform:translateY(30px)}}to{{opacity:1;transform:translateY(0)}}}}
    @keyframes sc{{from{{opacity:0;transform:scale(.85)}}to{{opacity:1;transform:scale(1)}}}}
    @keyframes sl{{from{{opacity:0;transform:translateX(-40px)}}to{{opacity:1;transform:translateX(0)}}}}
    @keyframes float{{0%,100%{{transform:translate(0,0) scale(1)}}33%{{transform:translate(16px,-12px) scale(1.12)}}66%{{transform:translate(-12px,-20px) scale(.94)}}}}
    @keyframes ringp{{0%,100%{{transform:scale(.92);opacity:.4}}50%{{transform:scale(1.05);opacity:.15}}}}
    .up{{animation:up {anim_style['duration']} {anim_style['ease']}}}
    .sca{{animation:sc {anim_style['duration']} {anim_style['ease']}}}
    .sll{{animation:sl {anim_style['duration']} {anim_style['ease']}}}
    .d1{{animation-delay:{sd}}}.d2{{animation-delay:{sd_val*2:.2f}s}}.d3{{animation-delay:{sd_val*3:.2f}s}}
    .d4{{animation-delay:{sd_val*4:.2f}s}}.d5{{animation-delay:{sd_val*5:.2f}s}}.d6{{animation-delay:{sd_val*6:.2f}s}}
    .ds1{{animation-delay:.15s}}.ds2{{animation-delay:.35s}}.ds3{{animation-delay:.55s}}
    .sc[data-p="0"] .orb,.sc[data-p="0"] .ring{{opacity:0}}
    .sc[data-p="1"] .orb{{opacity:.5}}.sc[data-p="1"] .ring{{opacity:.6}}
    .sc[data-p="2"] .orb{{opacity:.7}}.sc[data-p="2"] .ring{{opacity:.8}}
    .sc[data-p="4"] .orb{{opacity:1.4}}'''
    return css

# ============================================================
# TECHNIQUE TAG TRANSLATION
# ============================================================

TECHNIQUE_CN = {
    'white_dominant': 'White dominant',
    'dark_dominant': 'Dark dominant',
    'color_restrained': 'Restrained color',
    'color_rich': 'Rich color',
    'sparse_geometry': 'Sparse geo',
    'medium_geometry': 'Medium geo',
    'dense_geometry': 'Dense geo',
    'strong_center_focus': 'Center focus',
    'centered_layout': 'Centered',
    'uniform_distribution': 'Even distrib',
    'gray_transition': 'Gray transit',
}

def tcn(tag):
    """Translate a technique tag to a short readable label."""
    return TECHNIQUE_CN.get(tag, tag.replace('_', ' ').title())

# ============================================================
# DATA-DRIVEN SLIDE HTML
# ============================================================

def generate_slide_html(slide_data, tokens, el_count, scene_data, frame_data, global_style):
    """Generate one slide's HTML from actual analysis data."""
    p = slide_data['pulse_level']
    pd = slide_data['purple_density']
    use_pink = slide_data['use_pink']
    is_gap = slide_data['is_gap']
    idx = slide_data['index']
    n_total = slide_data.get('_total_slides', 10)
    total_dur = global_style.get('_video_dur', 30)

    def orb(color, size, top, left, opacity, delay=0):
        return f'<div class="orb a up" style="width:{size}px;height:{size}px;top:{top};left:{left};margin-left:-{size//2}px;margin-top:-{size//2}px;background:{color};opacity:{opacity};animation-name:float;animation-timing-function:ease-in-out;animation-iteration-count:infinite;animation-duration:{7+delay*0.5}s;animation-delay:-{delay}s"></div>'

    def ring(size, top='50%', left='50%'):
        return f'<div class="ring a up" style="width:{size}px;height:{size}px;top:{top};left:{left};margin-left:-{size//2}px;margin-top:-{size//2}px;animation-name:ringp;animation-timing-function:ease-in-out;animation-iteration-count:infinite;animation-duration:6s"></div>'

    def tag(text, pink=False):
        return f'<span class="tag{" pk" if pink else ""}">{text}</span>'

    # ---- Background layer ----
    elements = []
    if p >= 4:
        elements.append(orb(tokens['accent'], 300, '30%', '20%', round(pd/200, 2), 0))
        elements.append(orb(tokens['accent'], 180, '20%', '80%', round(pd/300, 2), 1.5))
        if use_pink:
            elements.append(orb(tokens['pink'], 160, '55%', '55%', round(pd/300, 2), 2))
        elements.append(ring(440))
    elif p >= 2:
        elements.append(orb(tokens['accent'], 200 if p >= 3 else 160, '40%', '30%', round(pd/250, 2), 0))
        elements.append(orb(tokens['accent'], 120, '75%', '60%', round(pd/500, 2), 2.5))
        if use_pink:
            elements.append(orb(tokens['pink'], 130, '20%', '20%', round(pd/400, 2), 1))
        elements.append(ring(300 if p >= 3 else 240))
    elif p >= 1:
        elements.append(orb(tokens['accent'], 140, '55%', '50%', round(pd/500, 2), 0))
        elements.append(orb(tokens['accent'], 90, '30%', '70%', round(pd/1000, 2), 2.5))
    elif is_gap:
        elements.append(ring(160))
    else:
        elements.append(orb(tokens['accent'], 180, '50%', '50%', 0.02, 0))
        elements.append(ring(180))

    # ---- Data-driven content ----
    slide_t = (idx / max(1, n_total - 1)) * total_dur

    # Find nearest scene
    nearest_scene = None
    for sc in scene_data:
        if sc['start'] <= slide_t <= sc['end']:
            nearest_scene = sc
            break
    if not nearest_scene and scene_data:
        nearest_scene = min(scene_data, key=lambda sc: abs((sc['start']+sc['end'])/2 - slide_t))

    # Find nearest frame
    nearest_frame = None
    if frame_data:
        nearest_frame = min(frame_data, key=lambda f: abs(f['time'] - slide_t))

    # Extract technique labels
    tech_tags = []
    if nearest_frame and nearest_frame.get('technique'):
        tech_tags = [tcn(t) for t in nearest_frame['technique'][:3]]

    content = []

    if idx == 0:
        # Opening: video metadata
        tone = global_style.get('dominant_tone', 'data-driven')
        fps = global_style.get('_fps', 30)
        n_scenes = len(scene_data)
        content.append('<p class="kicker a sll">Visual Analysis</p>')
        content.append(f'<h1 class="a sca ds1">{tone.replace("-"," ").title()}</h1>')
        content.append(f'<p class="a up ds2">{total_dur:.0f}s video, {n_total} slides, {n_scenes} scenes, {fps}fps</p>')

    elif idx == n_total - 1:
        # Closing
        content.append('<h1 class="a sca ds1"><span class="grad">Thank You</span></h1>')
        content.append(f'<p class="a up ds2">{n_total} slides from {len(frame_data)} frame analyses</p>')

    elif is_gap:
        content.append('<p class="kicker a up d3">-</p>')

    elif p >= 3 and nearest_scene:
        # High-energy burst slide
        dur_s = nearest_scene['duration']
        content.append('<div class="crd a sca ds1">')
        content.append(f'<h2 style="margin:0;color:{tokens["accent"]};font-size:48px">Visual Peak</h2>')
        content.append(f'<p style="margin-top:6px;color:{tokens["accent_light"]}">Scene {nearest_scene["start"]:.1f}s-{nearest_scene["end"]:.1f}s, {dur_s:.1f}s, purple {nearest_scene["avg_purple"]:.0f}%</p>')
        content.append('</div>')
        tag_list = []
        if use_pink: tag_list.append(tag(f'Pink {tokens["pink"]}', True))
        tag_list.append(tag(tokens['accent']))
        if tech_tags: tag_list.append(tag(tech_tags[0]))
        content.append('<div class="a up ds2" style="display:flex;gap:10px;margin-top:4px">' + ''.join(tag_list) + '</div>')

    elif p >= 1 and nearest_frame:
        # Info slide: frame analysis data
        rgb = nearest_frame['rgb']
        tag_line = ' | '.join(tech_tags[:2]) if tech_tags else 'frame analysis'
        content.append(f'<h2 class="a up d1">{tag_line}</h2>')
        content.append(f'<p class="a up d2">t={slide_t:.1f}s, RGB({rgb[0]},{rgb[1]},{rgb[2]}), purple {pd:.0f}%</p>')
        if nearest_scene:
            content.append(f'<p class="a up d3">Scene {nearest_scene["start"]:.0f}s-{nearest_scene["end"]:.0f}s</p>')

    else:
        # Neutral: basic stats
        tag_line = ' | '.join(tech_tags[:2]) if tech_tags else 'neutral'
        content.append(f'<p class="kicker a up d1">scene {idx}/{n_total-1}</p>')
        content.append(f'<p class="a up d2">t={slide_t:.1f}s, purple {pd:.0f}%, {tag_line}</p>')

    content_html = '\n      '.join(content)
    bg_html = '\n      '.join(elements)

    return f'''
  <div class="sc" data-p="{p}" id="s{idx}">
    {bg_html}
    <div class="ct">
      {content_html}
    </div>
  </div>'''

# ============================================================
# FULL HTML PAGE
# ============================================================

def generate_full_html(analysis, output_path):
    """Generate complete self-contained HTML from analysis data."""
    global_style = analysis['global']
    motion_data = analysis['motion']
    video_info = analysis['video']
    scenes = analysis.get('scenes', [])
    frames = analysis.get('frames', [])

    # Enrich global_style with video metadata for content generation
    global_style['_video_dur'] = video_info['duration']
    global_style['_fps'] = video_info['fps']
    global_style['_width'] = video_info['width']
    global_style['_height'] = video_info['height']

    # Decisions
    tokens = decide_theme(global_style)
    el_count = decide_element_count(global_style['edge_density_max'], global_style['edge_density_avg'])
    anim_styles = decide_animation_style(motion_data, global_style)
    purple_curve = global_style.get('purple_curve', [0] * 10)
    white_gaps = global_style.get('white_gap_positions', [])
    slides = decide_slide_structure(scenes, purple_curve, white_gaps, global_style)
    durations = decide_durations(slides, video_info['duration'])

    # Inject metadata into each slide
    for s in slides:
        s['_all_slides'] = slides
        s['_total_slides'] = len(slides)

    css = generate_css(tokens, anim_styles, el_count, slides)

    # Build slide HTML
    slides_html = '\n'.join(
        generate_slide_html(s, tokens, el_count, scenes, frames, global_style)
        for s in slides
    )

    durs_js = ','.join(str(d) for d in durations)
    curve_str = ' -> '.join(f"{s['purple_density']}%" for s in slides)

    html = f'''<!DOCTYPE html>
<html lang="zh-CN">
<head>
<meta charset="utf-8"><meta name="viewport" content="width=device-width,initial-scale=1">
<title>Visual Analysis - {video_info['width']}x{video_info['height']}, {video_info['duration']:.0f}s</title>
<link rel="stylesheet" href="https://fonts.font.im/css2?family=Noto+Sans+SC:wght@300;400;500;600;700;900&family=Inter:wght@300;400;500;600;700;800;900&family=JetBrains+Mono:wght@400;500;700&display=swap">
<style>
/*
 * Generated from video analysis
 * Source: {video_info['duration']:.0f}s video, {len(frames)} frames analyzed
 * Tone: {global_style['dominant_tone']}
 * Purple curve: {curve_str}
 * Elements/slide: {el_count[0]}-{el_count[1]}
 * Animation: {anim_styles['description']} ({anim_styles['duration']})
 * Pink: {'yes (peak slides only)' if any(s['use_pink'] for s in slides) else 'no'}
 */
{css}
</style>
</head>
<body>

<div id="deck">
{slides_html}
</div>

<div class="ai" id="ai"><span class="dt lv"></span><span id="al">AUTO</span></div>
<div class="nav" id="nav"></div>
<div class="kb">Space play, arrows nav, F fullscreen</div>

<script>
(function(){{
'use strict';

var slides = document.querySelectorAll('.sc');
var durs = [{durs_js}];
var current = 0, playing = false, timer = null;

var nav = document.getElementById('nav');
slides.forEach(function(_, i){{
  var dot = document.createElement('button');
  dot.className = 'nd';
  dot.onclick = function(){{ stop(); go(i); }};
  nav.appendChild(dot);
}});
var dots = document.querySelectorAll('.nd');

function go(idx){{
  if(idx < 0 || idx >= slides.length) return;
  slides.forEach(function(s, i){{ s.classList.toggle('on', i === idx); }});
  dots.forEach(function(d, i){{ d.classList.toggle('on', i === idx); }});
  current = idx;
  document.getElementById('al').textContent = 'AUTO - ' + (idx + 1) + '/' + slides.length;
}}

function next(){{
  if(!playing) return;
  var nxt = (current + 1) % slides.length;
  go(nxt);
  timer = setTimeout(next, durs[current]);
}}

function start(){{
  if(playing) return;
  playing = true;
  document.getElementById('ai').classList.add('show');
  go(current);
  timer = setTimeout(next, durs[current] + 300);
}}

function stop(){{
  playing = false;
  document.getElementById('ai').classList.remove('show');
  if(timer){{ clearTimeout(timer); timer = null; }}
}}

function toggle(){{ playing ? stop() : start(); }}

document.addEventListener('keydown', function(e){{
  if(e.code === 'Space' && e.target === document.body){{ e.preventDefault(); toggle(); return; }}
  if(e.code === 'Escape'){{ stop(); return; }}
  if(e.code === 'ArrowLeft'){{ stop(); go(Math.max(0, current - 1)); return; }}
  if(e.code === 'ArrowRight'){{ stop(); go(Math.min(slides.length - 1, current + 1)); return; }}
  if(e.code === 'KeyF'){{ document.fullscreenElement ? document.exitFullscreen() : document.documentElement.requestFullscreen(); }}
}});

go(0);
setTimeout(start, 1200);
}})();
</script>

</body>
</html>'''

    with open(output_path, 'w', encoding='utf-8') as f:
        f.write(html)

    print(f"[DONE] HTML generated -> {output_path}")
    print(f"   {len(slides)} slides, {sum(durations)/1000:.0f}s total")
    print(f"   Purple curve: {curve_str}")
    print(f"   Pink on slides: {[i for i,s in enumerate(slides) if s['use_pink']]}")
    print(f"   White gaps: {[i for i,s in enumerate(slides) if s['is_gap']]}")
    print(f"   Animation: {anim_styles['description']}")
    print(f"   Elements/slide: {el_count[0]}-{el_count[1]}")

# ============================================================
# CLI
# ============================================================
if __name__ == '__main__':
    parser = argparse.ArgumentParser(description='Generate HTML PPT from video analysis')
    parser.add_argument('--analysis', required=True, help='Path to analysis.json')
    parser.add_argument('--output', default='index.html', help='Output HTML file')
    args = parser.parse_args()

    if not os.path.exists(args.analysis):
        print(f"ERROR: analysis.json not found: {args.analysis}", file=sys.stderr)
        sys.exit(1)

    try:
        with open(args.analysis, 'r', encoding='utf-8') as f:
            analysis = json.load(f)
        generate_full_html(analysis, args.output)
    except FileNotFoundError:
        print(f"ERROR: File not found: {args.analysis}", file=sys.stderr)
        sys.exit(1)
    except json.JSONDecodeError as e:
        print(f"ERROR: Invalid JSON in {args.analysis}: {e}", file=sys.stderr)
        sys.exit(1)
    except KeyError as e:
        print(f"ERROR: Missing required field in analysis: {e}", file=sys.stderr)
        print("Make sure to run analyze.py first to generate a valid analysis.json", file=sys.stderr)
        sys.exit(1)
    except Exception as e:
        print(f"ERROR: {e}", file=sys.stderr)
        sys.exit(1)
