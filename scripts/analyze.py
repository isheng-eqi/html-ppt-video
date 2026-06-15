#!/usr/bin/env python3
"""
analyze.py — Video visual analysis pipeline.

Extracts keyframes, analyzes colors, detects motion rhythm,
and identifies visual style. Outputs analysis.json for use
by generate_html.py.

Usage:
  python analyze.py --video "path/to/video.mp4" --output "out_dir" [--mode extract|analyze|full]
"""

import subprocess, os, sys, json, argparse
from pathlib import Path
from collections import Counter

# Force UTF-8 output on Windows (prevents GBK print crashes)
if sys.platform == 'win32':
    try:
        sys.stdout.reconfigure(encoding='utf-8')
    except Exception:
        pass

try:
    from PIL import Image
except ImportError:
    print("ERROR: Pillow not installed. Run: pip install Pillow", file=sys.stderr)
    sys.exit(1)

# ============================================================
# CONFIG
# ============================================================
DEFAULT_SAMPLE_COUNT = 25       # frames to extract
SAMPLE_SIZE = (640, 360)        # analysis resolution
MOTION_INTERVAL = 1.0            # seconds between motion frames
MOTION_SAMPLE_SIZE = (320, 180)

def safe_run(cmd, **kwargs):
    """Wrapper around subprocess.run that handles Windows encoding issues."""
    kwargs.setdefault('capture_output', True)
    # Remove text=True to avoid GBK decode errors on Windows
    kwargs.pop('text', None)
    r = subprocess.run(cmd, **kwargs)
    # Decode stdout/stderr manually with fallback
    out = r.stdout; err = r.stderr
    for attr in ['stdout', 'stderr']:
        val = getattr(r, attr)
        if isinstance(val, bytes):
            try: setattr(r, attr, val.decode('utf-8'))
            except: setattr(r, attr, val.decode('gbk', errors='replace'))
    return r

# ============================================================
# STEP 1: Extract keyframes
# ============================================================
def get_video_info(path):
    result = safe_run([
        'ffprobe', '-v', 'quiet', '-print_format', 'json',
        '-show_format', '-show_streams', path
    ])
    data = json.loads(result.stdout)
    fmt = data['format']
    streams = data.get('streams', [])
    vs = [s for s in streams if s['codec_type'] == 'video']
    if not vs: raise RuntimeError("No video stream found")
    v = vs[0]
    return {
        'duration': float(fmt.get('duration', 0)),
        'width': v.get('width', 0),
        'height': v.get('height', 0),
        'fps': eval(v.get('r_frame_rate', '30/1')),
        'codec': v.get('codec_name', 'unknown'),
        'bitrate': int(fmt.get('bit_rate', 0)) // 1000,
    }

def extract_keyframes(path, out_dir, count=DEFAULT_SAMPLE_COUNT):
    """Extract evenly-spaced frames."""
    info = get_video_info(path)
    dur = info['duration']
    os.makedirs(out_dir, exist_ok=True)

    frames = []
    for i in range(count):
        t = max(0.1, dur * (i + 0.5) / count)
        if t >= dur: break
        fname = f"frame_{i:03d}.png"
        fpath = os.path.join(out_dir, fname)
        safe_run([
            'ffmpeg', '-y', '-ss', str(t), '-i', path,
            '-vframes', '1', '-s', f'{SAMPLE_SIZE[0]}x{SAMPLE_SIZE[1]}',
            fpath
        ], capture_output=True)
        if os.path.getsize(fpath) > 100:
            frames.append({'index': i, 'time': round(t, 2), 'path': fname})
    return info, frames

# ============================================================
# STEP 2: Color analysis
# ============================================================
def analyze_frame_color(fpath):
    """Return color stats for a single frame."""
    img = Image.open(fpath).convert('RGB')
    px = list(img.getdata())
    w, h = img.size
    total = len(px)

    # RGB averages
    r = sum(p[0] for p in px) // total
    g = sum(p[1] for p in px) // total
    b = sum(p[2] for p in px) // total

    # Brightness histogram (10 buckets)
    sample = [(p[0] + p[1] + p[2]) / 3 for p in px[::4]]
    hist = [0] * 10
    for br in sample: hist[min(int(br // 26), 9)] += 1
    n = len(sample)
    dark_pct = sum(hist[:2]) * 100 // max(1, n)
    mid_pct  = sum(hist[2:7]) * 100 // max(1, n)
    bright_pct = sum(hist[7:]) * 100 // max(1, n)

    # Purple / pink detection
    purple = sum(1 for p in px[::4] if p[2] > p[1] + 20 and p[0] > p[1] + 10 and p[2] > 100)
    pink = sum(1 for p in px[::4] if p[0] > 180 and p[2] > 150 and (p[0] - p[1]) > 30)
    purple_pct = purple * 100 // max(1, len(px) // 4)
    pink_pct = pink * 100 // max(1, len(px) // 4)

    # Saturation
    sat_samples = [max(p[0], p[1], p[2]) - min(p[0], p[1], p[2]) for p in px[::8]]
    avg_sat = sum(sat_samples) // max(1, len(sat_samples))
    high_sat = sum(1 for s in sat_samples if s > 60) * 100 // max(1, len(sat_samples))

    # Edge density
    img_gray = img.convert('L')
    edges = 0
    for row in range(0, h, 2):
        for col in range(1, w, 2):
            edges += abs(img_gray.getpixel((col, row)) - img_gray.getpixel((col - 1, row)))
    edge_density = edges // max(1, (w * h // 4))

    # Centeredness
    center_mass = 0; edge_mass = 0
    for y in range(0, h, 4):
        for x in range(0, w, 4):
            p = px[y * w + x]
            br = (p[0] + p[1] + p[2]) / 3
            dx, dy = abs(x - w / 2) / (w / 2), abs(y - h / 2) / (h / 2)
            dist = (dx + dy) / 2
            if dist < 0.3: center_mass += br
            elif dist > 0.7: edge_mass += br
    centeredness = center_mass / max(1, edge_mass)

    # Dominant colors (quantized)
    quant_colors = Counter()
    for p in px[::16]:
        quant_colors[(p[0] // 24 * 24, p[1] // 24 * 24, p[2] // 24 * 24)] += 1
    top_colors = ['#{:02x}{:02x}{:02x}'.format(*c) for c, _ in quant_colors.most_common(6)]

    # Technique tags
    technique = []
    if dark_pct > 50: technique.append("dark_dominant")
    elif bright_pct > 60: technique.append("white_dominant")
    if mid_pct > 40: technique.append("gray_transition")
    if high_sat > 25: technique.append("color_rich")
    else: technique.append("color_restrained")
    if edge_density > 8: technique.append("dense_geometry")
    elif edge_density > 4: technique.append("medium_geometry")
    else: technique.append("sparse_geometry")
    if centeredness > 1.8: technique.append("strong_center_focus")
    elif centeredness > 1.2: technique.append("centered_layout")
    else: technique.append("uniform_distribution")

    return {
        'time': None,  # filled by caller
        'rgb': [r, g, b],
        'dark_pct': dark_pct, 'bright_pct': bright_pct, 'mid_pct': mid_pct,
        'purple_pct': purple_pct, 'pink_pct': pink_pct,
        'avg_saturation': avg_sat, 'high_sat_pct': high_sat,
        'edge_density': edge_density,
        'centeredness': round(centeredness, 2),
        'top_colors': top_colors,
        'technique': technique,
    }

def analyze_all_frames(info, frames_dir, frame_files):
    """Analyze every extracted frame."""
    results = []
    for f in frame_files:
        fpath = os.path.join(frames_dir, f['path'])
        if not os.path.exists(fpath): continue
        stat = analyze_frame_color(fpath)
        stat['time'] = f['time']
        stat['index'] = f['index']
        results.append(stat)
    return results

# ============================================================
# STEP 3: Motion analysis
# ============================================================
def analyze_motion(path, dur):
    """Compare frame pairs at regular intervals to detect motion intensity."""
    intervals = []
    times = []
    t = 0.3
    while t + MOTION_INTERVAL < dur:
        times.append(t)
        t += MOTION_INTERVAL

    if len(times) < 3: return {'intervals': [], 'rhythm': [], 'rhythm_type': 'unknown'}

    for i in range(len(times) - 1):
        t1, t2 = times[i], times[i + 1]
        frames_data = []
        for t in [t1, t2]:
            proc = subprocess.run([
                'ffmpeg', '-y', '-ss', str(t), '-i', path,
                '-vframes', '1',
                '-s', f'{MOTION_SAMPLE_SIZE[0]}x{MOTION_SAMPLE_SIZE[1]}',
                '-f', 'rawvideo', '-pix_fmt', 'gray', '-'
            ], stdout=subprocess.PIPE, stderr=subprocess.DEVNULL)
            if proc.stdout and len(proc.stdout) == MOTION_SAMPLE_SIZE[0] * MOTION_SAMPLE_SIZE[1]:
                frames_data.append(proc.stdout)

        if len(frames_data) != 2: continue

        total = len(frames_data[0])
        changes = sum(1 for a, b in zip(frames_data[0], frames_data[1]) if abs(a - b) > 20)
        motion_pct = changes * 100 // max(1, total)

        # Center vs edge motion
        w, h = MOTION_SAMPLE_SIZE
        center_changes = 0; edge_changes = 0
        for y in range(h):
            for x in range(w):
                idx = y * w + x
                if idx >= total: continue
                changed = abs(frames_data[0][idx] - frames_data[1][idx]) > 20
                dx, dy = abs(x - w / 2) / (w / 2), abs(y - h / 2) / (h / 2)
                dist = (dx + dy) / 2
                if dist < 0.3 and changed: center_changes += 1
                elif dist > 0.7 and changed: edge_changes += 1

        intervals.append({
            't1': round(t1, 1), 't2': round(t2, 1),
            'motion_pct': motion_pct,
            'center_motion': center_changes * 100 // max(1, total // 3),
            'edge_motion': edge_changes * 100 // max(1, total // 3),
        })

    rhythm = [inv['motion_pct'] for inv in intervals]

    # Classify rhythm type
    if not rhythm: return {'intervals': intervals, 'rhythm': [], 'rhythm_type': 'unknown'}
    max_r = max(rhythm)
    min_r = min(rhythm)
    mean_r = sum(rhythm) / len(rhythm)
    variance = sum((x - mean_r) ** 2 for x in rhythm) / len(rhythm)

    if max_r > 50: rhythm_type = 'violent_burst'
    elif variance > 100: rhythm_type = 'pulsed_wave'
    elif max_r < 15: rhythm_type = 'gentle_flow'
    else: rhythm_type = 'smooth_rhythm'

    return {
        'intervals': intervals,
        'rhythm': rhythm,
        'rhythm_type': rhythm_type,
        'motion_stats': {
            'max': max_r, 'min': min_r, 'mean': round(mean_r, 1),
            'variance': round(variance, 1),
        }
    }

# ============================================================
# STEP 4: Scene segmentation + global style
# ============================================================
def detect_scenes(frame_stats, dur):
    """Group frames into logical scenes based on color shifts."""
    if not frame_stats: return []

    scenes = []
    current_start = 0
    current_tags = set(frame_stats[0]['technique'])
    current_purple = [frame_stats[0]['purple_pct']]

    for i, f in enumerate(frame_stats[1:], 1):
        new_tags = set(f['technique'])
        overlap = len(current_tags & new_tags) / max(1, len(current_tags | new_tags))

        # Scene break: technique shifts significantly or purple jump >15%
        purple_jump = abs(f['purple_pct'] - frame_stats[i - 1]['purple_pct'])
        if overlap < 0.4 or purple_jump > 15:
            scenes.append({
                'start': frame_stats[current_start]['time'],
                'end': f['time'],
                'duration': round(f['time'] - frame_stats[current_start]['time'], 1),
                'avg_purple': round(sum(current_purple) / len(current_purple), 1),
                'dominant_tags': list(current_tags)[:4],
            })
            current_start = i
            current_tags = new_tags
            current_purple = [f['purple_pct']]
        else:
            current_tags |= new_tags
            current_purple.append(f['purple_pct'])

    # Last scene
    if current_purple:
        scenes.append({
            'start': frame_stats[current_start]['time'],
            'end': dur,
            'duration': round(dur - frame_stats[current_start]['time'], 1),
            'avg_purple': round(sum(current_purple) / len(current_purple), 1),
            'dominant_tags': list(current_tags)[:4],
        })

    return scenes

def identify_global_style(frame_stats, info, motion_data):
    """Aggregate frame-level data into global style decisions."""
    if not frame_stats: return {}

    # Dominant colors across all frames
    all_colors = Counter()
    for f in frame_stats:
        for c in f.get('top_colors', [])[:3]:
            all_colors[c] += 1
    primary_colors = [c for c, _ in all_colors.most_common(8)]

    avg_bright = sum((f['rgb'][0] + f['rgb'][1] + f['rgb'][2]) / 3 for f in frame_stats) / len(frame_stats)

    # Mode of each metric
    avg_dark = sum(f['dark_pct'] for f in frame_stats) / len(frame_stats)
    avg_bright_pct = sum(f['bright_pct'] for f in frame_stats) / len(frame_stats)
    max_edge = max(f['edge_density'] for f in frame_stats)
    avg_edge = sum(f['edge_density'] for f in frame_stats) / len(frame_stats)
    max_purple = max(f['purple_pct'] for f in frame_stats)
    avg_purple = sum(f['purple_pct'] for f in frame_stats) / len(frame_stats)
    avg_pink = sum(f['pink_pct'] for f in frame_stats) / len(frame_stats)

    # Dominant tone classification
    if avg_bright > 200 and avg_dark < 5:
        tone = "light"
    elif avg_dark > 50:
        tone = "dark"
    else:
        tone = "mid"

    if max_purple > 15:
        tone += "-purple-heavy"
    elif avg_purple > 5:
        tone += "-purple-light"
    else:
        tone += "-neutral"

    if avg_pink > 3:
        tone += "-pink-accent"

    if max_edge <= 3:
        tone += "-minimal"
    elif max_edge <= 6:
        tone += "-medium"
    else:
        tone += "-dense"

    # Purple density curve (for slide-level distribution)
    num_slides = 10  # default slide count
    from math import ceil
    curve = []
    seg_size = max(1, len(frame_stats) // num_slides)
    for i in range(num_slides):
        seg = frame_stats[i * seg_size:(i + 1) * seg_size]
        if seg:
            curve.append(round(sum(f['purple_pct'] for f in seg) / len(seg), 1))
        else:
            curve.append(0)

    # Detect white gap positions (where purple drops below threshold)
    white_gaps = [i for i, p in enumerate(curve) if p < 3]

    return {
        'primary_colors': primary_colors,
        'avg_brightness': round(avg_bright, 1),
        'avg_dark_pct': round(avg_dark, 1),
        'avg_bright_pct': round(avg_bright_pct, 1),
        'edge_density_max': max_edge,
        'edge_density_avg': round(avg_edge, 1),
        'purple_max': max_purple,
        'purple_avg': round(avg_purple, 1),
        'pink_avg': round(avg_pink, 1),
        'dominant_tone': tone,
        'purple_curve': curve,
        'white_gap_positions': white_gaps,
        'motion_rhythm_type': motion_data.get('rhythm_type', 'unknown'),
        'motion_max': motion_data.get('motion_stats', {}).get('max', 0),
    }

# ============================================================
# MAIN PIPELINE
# ============================================================
def run_full_pipeline(video_path, output_dir):
    os.makedirs(output_dir, exist_ok=True)
    frames_dir = os.path.join(output_dir, 'frames')
    os.makedirs(frames_dir, exist_ok=True)

    print(f"[1/5] Extracting keyframes...")
    info, frame_files = extract_keyframes(video_path, frames_dir)
    print(f"      {len(frame_files)} frames from {info['duration']:.1f}s video")
    print(f"      {info['width']}x{info['height']} @ {info['fps']}fps {info['codec']}")

    print(f"[2/5] Analyzing frame colors...")
    frame_stats = analyze_all_frames(info, frames_dir, frame_files)
    print(f"      {len(frame_stats)} frames analyzed")

    print(f"[3/5] Analyzing motion...")
    motion_data = analyze_motion(video_path, info['duration'])
    print(f"      Rhythm: {motion_data['rhythm_type']} (max={motion_data.get('motion_stats',{}).get('max',0)}%)")

    print(f"[4/5] Segmenting scenes + identifying style...")
    scenes = detect_scenes(frame_stats, info['duration'])
    global_style = identify_global_style(frame_stats, info, motion_data)
    print(f"      {len(scenes)} scenes, tone={global_style['dominant_tone']}")

    print(f"[5/5] Writing analysis.json...")
    analysis = {
        'video': info,
        'global': global_style,
        'frames': frame_stats,
        'motion': motion_data,
        'scenes': scenes,
    }

    analysis_path = os.path.join(output_dir, 'analysis.json')
    with open(analysis_path, 'w', encoding='utf-8') as f:
        json.dump(analysis, f, indent=2, ensure_ascii=False)

    print(f"\n[DONE] Analysis complete -> {analysis_path}")
    print(f"   {len(frame_stats)} frames, {len(scenes)} scenes, {len(global_style.get('purple_curve',[]))}-segment purple curve")

    return analysis

# ============================================================
# OS DIAGNOSTICS
# ============================================================
def print_diagnostics():
    """Print system info to help diagnose issues."""
    import platform
    print(f"  OS: {platform.system()} {platform.release()}")
    print(f"  Python: {platform.python_version()}")
    print(f"  Encoding: stdout={sys.stdout.encoding}, filesystem={sys.getfilesystemencoding()}")

    # Check ffmpeg
    try:
        r = subprocess.run(['ffmpeg', '-version'], capture_output=True)
        line = (r.stdout or r.stderr or b'').decode('utf-8', errors='replace').split('\n')[0]
        print(f"  ffmpeg: {line[:80]}")
    except FileNotFoundError:
        print("  ffmpeg: NOT FOUND - please install ffmpeg")

    # Check PIL
    try:
        from PIL import Image
        print(f"  Pillow: {Image.__version__}")
    except ImportError:
        print("  Pillow: NOT INSTALLED - run: pip install Pillow")

# ============================================================
# CLI
# ============================================================
if __name__ == '__main__':
    parser = argparse.ArgumentParser(description='Video visual analysis pipeline')
    parser.add_argument('--video', help='Path to video file (required unless --diagnose)')
    parser.add_argument('--output', default='.', help='Output directory')
    parser.add_argument('--diagnose', action='store_true', help='Print system diagnostics and exit')
    parser.add_argument('--mode', default='full',
                        choices=['extract', 'analyze', 'full'],
                        help='Pipeline stage to run')
    args = parser.parse_args()

    if args.diagnose:
        print("[Diagnostics]")
        print_diagnostics()
        sys.exit(0)

    if not args.video:
        parser.error('--video is required (unless --diagnose)')
        sys.exit(1)

    if not os.path.exists(args.video):
        print(f"ERROR: Video not found: {args.video}", file=sys.stderr)
        print(f"Check the path and try again.", file=sys.stderr)
        sys.exit(1)

    try:
        run_full_pipeline(args.video, args.output)
    except FileNotFoundError as e:
        print(f"ERROR: Required tool not found: {e}", file=sys.stderr)
        print("Make sure ffmpeg is installed and accessible in PATH.", file=sys.stderr)
        sys.exit(1)
    except RuntimeError as e:
        print(f"ERROR: {e}", file=sys.stderr)
        print("The video file may be corrupted or in an unsupported format.", file=sys.stderr)
        sys.exit(1)
    except json.JSONDecodeError as e:
        print(f"ERROR: Failed to parse ffprobe output: {e}", file=sys.stderr)
        print("The video file may be corrupted.", file=sys.stderr)
        sys.exit(1)
    except Exception as e:
        print(f"ERROR: Unexpected error during analysis: {e}", file=sys.stderr)
        print("Run with --diagnose to check your setup.", file=sys.stderr)
        import traceback
        traceback.print_exc(file=sys.stderr)
        sys.exit(1)
