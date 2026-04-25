import cv2
import mediapipe as mp
from mediapipe.tasks import python as mp_python
from mediapipe.tasks.python.vision import HandLandmarker, HandLandmarkerOptions, RunningMode
import pygame
import random
import math
import os
import threading
import urllib.request
import ssl
from PIL import Image
import io

# ═══════════════════════════════════════════════════════════════
# SETUP & DOWNLOADS
# ═══════════════════════════════════════════════════════════════
BASE = os.path.dirname(os.path.abspath(__file__))

def ssl_opener():
    ctx = ssl.create_default_context()
    ctx.check_hostname = False
    ctx.verify_mode = ssl.CERT_NONE
    return urllib.request.build_opener(urllib.request.HTTPSHandler(context=ctx))

# Download MediaPipe model
MODEL_PATH = os.path.join(BASE, "hand_landmarker.task")
if not os.path.exists(MODEL_PATH):
    print("Downloading hand landmarker model...")
    opener = ssl_opener()
    url = "https://storage.googleapis.com/mediapipe-models/hand_landmarker/hand_landmarker/float16/1/hand_landmarker.task"
    with opener.open(url) as r, open(MODEL_PATH, "wb") as f:
        f.write(r.read())
    print("Model ready!")

# Fruit image URLs (OpenMoji — free open source emoji PNGs)
FRUIT_URLS = {
    "apple":      "https://raw.githubusercontent.com/hfg-gmuend/openmoji/master/color/618x618/1F34E.png",
    "orange":     "https://raw.githubusercontent.com/hfg-gmuend/openmoji/master/color/618x618/1F34A.png",
    "lemon":      "https://raw.githubusercontent.com/hfg-gmuend/openmoji/master/color/618x618/1F34B.png",
    "watermelon": "https://raw.githubusercontent.com/hfg-gmuend/openmoji/master/color/618x618/1F349.png",
    "grapes":     "https://raw.githubusercontent.com/hfg-gmuend/openmoji/master/color/618x618/1F347.png",
    "peach":      "https://raw.githubusercontent.com/hfg-gmuend/openmoji/master/color/618x618/1F351.png",
    "mango":      "https://raw.githubusercontent.com/hfg-gmuend/openmoji/master/color/618x618/1F96D.png",
    "strawberry": "https://raw.githubusercontent.com/hfg-gmuend/openmoji/master/color/618x618/1F353.png",
    "bomb":       "https://raw.githubusercontent.com/hfg-gmuend/openmoji/master/color/618x618/1F4A3.png",
}

IMG_DIR = os.path.join(BASE, "assets")
os.makedirs(IMG_DIR, exist_ok=True)

def download_image(name, url):
    path = os.path.join(IMG_DIR, f"{name}.png")
    if not os.path.exists(path):
        print(f"  Downloading {name}...")
        try:
            opener = ssl_opener()
            with opener.open(url) as r:
                data = r.read()
            img = Image.open(io.BytesIO(data)).convert("RGBA")
            img.save(path)
        except Exception as e:
            print(f"  Failed {name}: {e}")
            return None
    return path

print("Checking fruit images...")
for name, url in FRUIT_URLS.items():
    download_image(name, url)
print("All assets ready!")

# ═══════════════════════════════════════════════════════════════
# PYGAME INIT
# ═══════════════════════════════════════════════════════════════
pygame.init()
WIDTH, HEIGHT = 960, 680
screen = pygame.display.set_mode((WIDTH, HEIGHT))
pygame.display.set_caption("AI Fruit Ninja — Dark Blade")
clock = pygame.time.Clock()

# ── Colors ────────────────────────────────────────────
BG        = (6, 3, 3)
GRID_C    = (18, 10, 10)
DARK_RED  = (90, 0, 0)
NEON_RED  = (255, 45, 45)
WHITE     = (255, 255, 255)
GOLD      = (255, 195, 45)
GRAY      = (40, 40, 40)
ORANGE    = (255, 140, 0)

# ── Fonts ─────────────────────────────────────────────
font_xl    = pygame.font.SysFont("Arial", 62, bold=True)
font_large = pygame.font.SysFont("Arial", 46, bold=True)
font_med   = pygame.font.SysFont("Arial", 32, bold=True)
font_small = pygame.font.SysFont("Arial", 20)
font_tiny  = pygame.font.SysFont("Arial", 14)

# ── Load & scale fruit images ─────────────────────────
FRUIT_SIZE = 72   # px — nice big fruits

def load_surf(name, size=FRUIT_SIZE):
    path = os.path.join(IMG_DIR, f"{name}.png")
    if not os.path.exists(path):
        return None
    pil = Image.open(path).convert("RGBA").resize((size, size), Image.LANCZOS)
    raw = pil.tobytes()
    surf = pygame.image.fromstring(raw, (size, size), "RGBA").convert_alpha()
    return surf

FRUIT_DATA = [
    {"name": "apple",      "juice": (255, 60,  60)},
    {"name": "orange",     "juice": (255, 155, 40)},
    {"name": "lemon",      "juice": (255, 240, 60)},
    {"name": "watermelon", "juice": (60,  220, 90)},
    {"name": "grapes",     "juice": (180, 60,  220)},
    {"name": "peach",      "juice": (255, 150, 110)},
    {"name": "mango",      "juice": (255, 195, 45)},
    {"name": "strawberry", "juice": (255, 70,  100)},
]

fruit_surfs = []
for fd in FRUIT_DATA:
    s = load_surf(fd["name"])
    fruit_surfs.append(s)

bomb_surf_orig = load_surf("bomb", 66)

# Fallback colored circles if images failed
def fallback_surf(color, size=FRUIT_SIZE):
    s = pygame.Surface((size, size), pygame.SRCALPHA)
    pygame.draw.circle(s, color, (size//2, size//2), size//2 - 2)
    pygame.draw.circle(s, WHITE, (size//3, size//3), size//8)
    return s

for i, s in enumerate(fruit_surfs):
    if s is None:
        fruit_surfs[i] = fallback_surf(FRUIT_DATA[i]["juice"])

if bomb_surf_orig is None:
    bomb_surf_orig = fallback_surf((30, 30, 30), 66)

# ── Heart surfaces (drawn with pygame, no emoji needed) ──
def make_heart(size, color):
    surf = pygame.Surface((size, size), pygame.SRCALPHA)
    cx, cy = size // 2, size // 2 + size // 8
    r = size // 4
    pygame.draw.circle(surf, color, (cx - r, cy - r), r)
    pygame.draw.circle(surf, color, (cx + r, cy - r), r)
    pygame.draw.polygon(surf, color, [
        (cx - size//2 + 2, cy - r + 2),
        (cx + size//2 - 2, cy - r + 2),
        (cx, cy + size//2 - 4)
    ])
    return surf

HEART_SIZE  = 22
heart_red   = make_heart(HEART_SIZE, (220, 30, 30))
heart_dark  = make_heart(HEART_SIZE, (55, 20, 20))

# ── Glow surface helper ───────────────────────────────
def make_glow(radius, color, alpha=80):
    size = radius * 2
    surf = pygame.Surface((size, size), pygame.SRCALPHA)
    for r in range(radius, 0, -1):
        a = int(alpha * (r / radius) ** 0.5)
        pygame.draw.circle(surf, (*color, a), (radius, radius), r)
    return surf

glow_red  = make_glow(40, (255, 40, 40), 100)
glow_gold = make_glow(30, (255, 200, 50), 90)

# ═══════════════════════════════════════════════════════════════
# MEDIAPIPE
# ═══════════════════════════════════════════════════════════════
finger_x = finger_y = None
_lock = threading.Lock()

def on_result(result, output_image, ts):
    global finger_x, finger_y
    with _lock:
        if result.hand_landmarks:
            lm = result.hand_landmarks[0][8]
            finger_x = int(lm.x * WIDTH)
            finger_y = int(lm.y * HEIGHT)
        else:
            finger_x = finger_y = None

opts = HandLandmarkerOptions(
    base_options=mp_python.BaseOptions(model_asset_path=MODEL_PATH),
    running_mode=RunningMode.LIVE_STREAM,
    num_hands=1,
    min_hand_detection_confidence=0.5,
    min_tracking_confidence=0.5,
    result_callback=on_result
)
landmarker = HandLandmarker.create_from_options(opts)

cap = cv2.VideoCapture(0)
cap.set(cv2.CAP_PROP_FRAME_WIDTH,  320)
cap.set(cv2.CAP_PROP_FRAME_HEIGHT, 240)
cap.set(cv2.CAP_PROP_FPS, 30)

# ═══════════════════════════════════════════════════════════════
# PARTICLES & EFFECTS
# ═══════════════════════════════════════════════════════════════
class Particle:
    __slots__ = ["x","y","vx","vy","life","mx","r","col"]
    def __init__(self, x, y, color):
        a = random.uniform(0, 2*math.pi)
        s = random.uniform(3, 12)
        self.x, self.y = x + random.randint(-6,6), y + random.randint(-6,6)
        self.vx, self.vy = math.cos(a)*s, math.sin(a)*s
        self.life = self.mx = random.randint(22, 45)
        self.r  = random.randint(3, 9)
        self.col = color

    def update(self):
        self.x += self.vx; self.y += self.vy
        self.vy += 0.28; self.vx *= 0.97
        self.life -= 1

    def draw(self, surf):
        t = self.life / self.mx
        s = max(1, int(self.r * t))
        pygame.draw.circle(surf, self.col, (int(self.x), int(self.y)), s)

class JuiceDrop:
    __slots__ = ["x","y","vx","vy","life","mx","r","col"]
    def __init__(self, x, y, color):
        a = random.uniform(0, 2*math.pi)
        s = random.uniform(2, 9)
        self.x, self.y = float(x), float(y)
        self.vx, self.vy = math.cos(a)*s, math.sin(a)*s
        self.life = self.mx = random.randint(30, 55)
        self.r  = random.randint(4, 11)
        self.col = color

    def update(self):
        self.x += self.vx; self.y += self.vy
        self.vy += 0.35; self.vx *= 0.95
        self.life -= 1

    def draw(self, surf):
        t = self.life / self.mx
        r = max(1, int(self.r * t))
        c = tuple(min(255, int(v)) for v in self.col)
        pygame.draw.circle(surf, c, (int(self.x), int(self.y)), r)
        # white shine
        if r > 3:
            pygame.draw.circle(surf, (255,255,255,120),
                               (int(self.x)-r//3, int(self.y)-r//3), max(1,r//3))

class SliceTrail:
    def __init__(self): self.pts = []

    def add(self, x, y):
        self.pts.append([x, y, 20])
        if len(self.pts) > 28: self.pts.pop(0)

    def update(self):
        self.pts = [p for p in self.pts if p[2] > 0]
        for p in self.pts: p[2] -= 1

    def draw(self, surf):
        n = len(self.pts)
        if n < 2: return
        for i in range(1, n):
            x1,y1,l1 = self.pts[i-1]
            x2,y2,l2 = self.pts[i]
            t = l2 / 20
            # Outer glow
            w_out = max(1, int(10 * t))
            col_out = (int(200*t), int(20*t), int(20*t))
            pygame.draw.line(surf, col_out, (x1,y1),(x2,y2), w_out)
            # Mid layer
            w_mid = max(1, int(6 * t))
            pygame.draw.line(surf, (int(255*t), int(80*t), int(80*t)),
                             (x1,y1),(x2,y2), w_mid)
            # White hot core
            w_core = max(1, int(2 * t))
            pygame.draw.line(surf, (255, 230, 230), (x1,y1),(x2,y2), w_core)

# ═══════════════════════════════════════════════════════════════
# SCORE POPUP
# ═══════════════════════════════════════════════════════════════
class ScorePopup:
    def __init__(self, x, y, text, color=GOLD):
        self.x = float(x); self.y = float(y)
        self.text = text; self.color = color
        self.life = 45; self.mx = 45

    def update(self):
        self.y -= 1.5; self.life -= 1

    def draw(self, surf):
        t = self.life / self.mx
        alpha = int(255 * t)
        size = int(28 + 10 * (1 - t))
        f = pygame.font.SysFont("Arial", size, bold=True)
        txt = f.render(self.text, True, self.color)
        txt.set_alpha(alpha)
        surf.blit(txt, (int(self.x) - txt.get_width()//2, int(self.y)))

# ═══════════════════════════════════════════════════════════════
# FRUIT
# ═══════════════════════════════════════════════════════════════
class Fruit:
    def __init__(self):
        idx = random.randint(0, len(FRUIT_DATA)-1)
        self.orig_surf = fruit_surfs[idx]
        self.juice     = FRUIT_DATA[idx]["juice"]
        self.x  = float(random.randint(100, WIDTH-100))
        self.y  = float(HEIGHT + 50)
        spd     = random.uniform(16, 21)        # HIGH jump speed
        self.vx = random.uniform(-2.5, 2.5)
        self.vy = -spd
        self.grav   = 0.38
        self.rad    = 40
        self.sliced = False
        self.angle  = 0.0
        self.spin   = random.uniform(-3, 3)
        self.size   = FRUIT_SIZE

    def move(self):
        self.x += self.vx; self.y += self.vy
        self.vy += self.grav
        self.angle = (self.angle + self.spin) % 360

    def draw(self, surf):
        if self.sliced: return
        rot = pygame.transform.rotate(self.orig_surf, -self.angle)
        rw, rh = rot.get_size()
        surf.blit(rot, (int(self.x)-rw//2, int(self.y)-rh//2))

    def check_slice(self, fx, fy, pfx, pfy):
        if fx is None or self.sliced: return False
        pts = [(fx, fy)]
        if pfx is not None:
            pts.append(((fx+pfx)//2, (fy+pfy)//2))
        for px, py in pts:
            if math.hypot(self.x-px, self.y-py) < self.rad:
                self.sliced = True; return True
        return False

# ═══════════════════════════════════════════════════════════════
# BOMB
# ═══════════════════════════════════════════════════════════════
class Bomb:
    def __init__(self):
        self.orig_surf = bomb_surf_orig
        self.x   = float(random.randint(100, WIDTH-100))
        self.y   = float(HEIGHT + 50)
        spd      = random.uniform(14, 18)
        self.vx  = random.uniform(-1.5, 1.5)
        self.vy  = -spd
        self.grav= 0.38
        self.rad = 32
        self.sliced = False
        self.tick   = 0
        self.angle  = 0.0

    def move(self):
        self.x+=self.vx; self.y+=self.vy
        self.vy+=self.grav; self.tick+=1
        self.angle = (self.angle + 1.5) % 360

    def draw(self, surf):
        if self.sliced: return
        rot = pygame.transform.rotate(self.orig_surf, -self.angle)
        rw, rh = rot.get_size()
        surf.blit(rot, (int(self.x)-rw//2, int(self.y)-rh//2))
        if self.tick % 12 < 6:
            lbl = font_tiny.render("BOMB", True, NEON_RED)
            surf.blit(lbl, (int(self.x)-lbl.get_width()//2, int(self.y)+34))

    def check_slice(self, fx, fy):
        if fx is None or self.sliced: return False
        if math.hypot(self.x-fx, self.y-fy) < self.rad:
            self.sliced=True; return True
        return False

# ═══════════════════════════════════════════════════════════════
# BACKGROUND — animated scanlines + vignette
# ═══════════════════════════════════════════════════════════════
bg_surf = pygame.Surface((WIDTH, HEIGHT))
bg_surf.fill(BG)
for x in range(0, WIDTH, 64):
    pygame.draw.line(bg_surf, GRID_C, (x,0),(x,HEIGHT),1)
for y in range(0, HEIGHT, 64):
    pygame.draw.line(bg_surf, GRID_C, (0,y),(WIDTH,y),1)
# Vignette
vignette = pygame.Surface((WIDTH, HEIGHT), pygame.SRCALPHA)
for i in range(120):
    a = int(180 * (i/120)**2)
    pygame.draw.rect(vignette, (0,0,0,a), (i,i,WIDTH-2*i,HEIGHT-2*i), 1)

scanline_surf = pygame.Surface((WIDTH, HEIGHT), pygame.SRCALPHA)
for y in range(0, HEIGHT, 4):
    pygame.draw.line(scanline_surf, (0,0,0,40),(0,y),(WIDTH,y),1)

def draw_bg(surf):
    surf.blit(bg_surf, (0,0))
    surf.blit(scanline_surf, (0,0))
    surf.blit(vignette, (0,0))
    pygame.draw.rect(surf, (50,5,5),(0,HEIGHT-6,WIDTH,6))

# ═══════════════════════════════════════════════════════════════
# HUD
# ═══════════════════════════════════════════════════════════════
def draw_hud(surf, score, lives, high_score):
    # Top bar with gradient feel
    bar = pygame.Surface((WIDTH, 62), pygame.SRCALPHA)
    bar.fill((14, 5, 5, 220))
    surf.blit(bar, (0,0))
    pygame.draw.line(surf, DARK_RED, (0,62),(WIDTH,62), 2)

    # Score with glow
    sc_txt = font_med.render(f"SCORE  {score:04d}", True, NEON_RED)
    surf.blit(glow_red, (14, 10))
    surf.blit(sc_txt, (22, 16))

    # Best score
    hi = font_small.render(f"BEST  {high_score:04d}", True, (140,50,50))
    surf.blit(hi, (WIDTH//2 - hi.get_width()//2, 20))

    # Hearts — small and clean
    hx = WIDTH - 16
    for i in range(3):
        hs = heart_red if i < lives else heart_dark
        hx -= HEART_SIZE + 6
        surf.blit(hs, (hx, 20))

# ═══════════════════════════════════════════════════════════════
# SCREENS
# ═══════════════════════════════════════════════════════════════
def draw_start(surf):
    draw_bg(surf)
    t1 = font_xl.render("FRUIT  NINJA  AI", True, NEON_RED)
    t2 = font_med.render("D A R K   B L A D E", True, (160,35,35))
    t3 = font_small.render("Point your INDEX FINGER at the webcam to slice fruits", True, (200,110,110))
    t4 = font_small.render("Avoid  BOMBS  or lose a life!     Miss a fruit = lose a life", True, (150,70,70))
    t5 = font_med.render("Click  or  Press SPACE  to Start", True, GOLD)

    surf.blit(t1, (WIDTH//2 - t1.get_width()//2, 130))
    surf.blit(t2, (WIDTH//2 - t2.get_width()//2, 205))
    pygame.draw.line(surf, DARK_RED, (80,268),(WIDTH-80,268), 2)
    surf.blit(t3, (WIDTH//2 - t3.get_width()//2, 288))
    surf.blit(t4, (WIDTH//2 - t4.get_width()//2, 322))

    # Show fruit images in a row
    row_y = 378
    total_w = len(fruit_surfs) * (48 + 10)
    sx = WIDTH//2 - total_w//2
    small = [pygame.transform.smoothscale(s,(48,48)) for s in fruit_surfs]
    for i, s in enumerate(small):
        surf.blit(s, (sx + i*(48+10), row_y))

    surf.blit(glow_gold, (WIDTH//2 - 30, 448))
    surf.blit(t5, (WIDTH//2 - t5.get_width()//2, 462))

def draw_gameover(surf, score, high_score):
    draw_bg(surf)
    t1 = font_xl.render("GAME  OVER", True, NEON_RED)
    t2 = font_large.render(f"Score :  {score}", True, WHITE)
    t3 = font_large.render(f"Best  :  {high_score}", True, GOLD)
    t4 = font_small.render("Click  or  Press SPACE  to Play Again", True, (180,90,90))
    t5 = font_small.render("Press  ESC  to Quit", True, (110,50,50))
    surf.blit(t1, (WIDTH//2 - t1.get_width()//2, 155))
    surf.blit(t2, (WIDTH//2 - t2.get_width()//2, 275))
    surf.blit(t3, (WIDTH//2 - t3.get_width()//2, 330))
    pygame.draw.line(surf, DARK_RED,(180,395),(WIDTH-180,395),1)
    surf.blit(t4, (WIDTH//2 - t4.get_width()//2, 415))
    surf.blit(t5, (WIDTH//2 - t5.get_width()//2, 450))

# ═══════════════════════════════════════════════════════════════
# MAIN LOOP
# ═══════════════════════════════════════════════════════════════
def new_game():
    return [], [], [], [], [], SliceTrail(), 0, 3, 0

fruits, bombs, particles, juice_drops, popups, trail, score, lives, spawn_t = new_game()
high_score = 0
prev_fx = prev_fy = None
STATE   = "START"
timestamp = 0
combo   = 0
combo_timer = 0

running = True
while running:

    for event in pygame.event.get():
        if event.type == pygame.QUIT:
            running = False
        if event.type == pygame.KEYDOWN:
            if event.key == pygame.K_ESCAPE:
                running = False
            if event.key in (pygame.K_SPACE, pygame.K_RETURN):
                if STATE != "PLAY":
                    fruits,bombs,particles,juice_drops,popups,trail,score,lives,spawn_t = new_game()
                    combo = 0; STATE = "PLAY"
        if event.type == pygame.MOUSEBUTTONDOWN:
            if STATE != "PLAY":
                fruits,bombs,particles,juice_drops,popups,trail,score,lives,spawn_t = new_game()
                combo = 0; STATE = "PLAY"

    if STATE == "START":
        draw_start(screen); pygame.display.flip(); clock.tick(30); continue

    if STATE == "GAMEOVER":
        draw_gameover(screen, score, high_score)
        pygame.display.flip(); clock.tick(30); continue

    # ── Camera ────────────────────────────────────────
    ret, frame = cap.read()
    if ret:
        frame = cv2.flip(frame, 1)
        rgb   = cv2.cvtColor(frame, cv2.COLOR_BGR2RGB)
        mp_img = mp.Image(image_format=mp.ImageFormat.SRGB, data=rgb)
        timestamp += 33
        landmarker.detect_async(mp_img, timestamp)

    with _lock:
        fx, fy = finger_x, finger_y

    # ── BG ────────────────────────────────────────────
    draw_bg(screen)

    # ── Juice drops (background layer) ───────────────
    for jd in juice_drops: jd.update(); jd.draw(screen)
    juice_drops = [jd for jd in juice_drops if jd.life > 0]

    # ── Spawn ─────────────────────────────────────────
    spawn_t += 1
    interval = max(28, 56 - score // 4)
    if spawn_t >= interval:
        fruits.append(Fruit())
        if random.random() < 0.12:
            bombs.append(Bomb())
        spawn_t = 0

    # ── Fruits ────────────────────────────────────────
    sliced_this_frame = 0
    for fr in fruits:
        fr.move(); fr.draw(screen)
        if fr.check_slice(fx, fy, prev_fx, prev_fy):
            score += 1; sliced_this_frame += 1
            if score > high_score: high_score = score
            combo += 1; combo_timer = 45
            pts = "+1" if combo < 2 else f"+1  COMBO x{combo}!"
            col = GOLD if combo >= 3 else WHITE
            popups.append(ScorePopup(fr.x, fr.y - 20, pts, col))
            for _ in range(28):
                particles.append(Particle(fr.x, fr.y, fr.juice))
            for _ in range(16):
                juice_drops.append(JuiceDrop(fr.x, fr.y, fr.juice))

    if sliced_this_frame == 0:
        combo_timer -= 1
        if combo_timer <= 0: combo = 0

    # ── Bombs ─────────────────────────────────────────
    for bm in bombs:
        bm.move(); bm.draw(screen)
        if bm.check_slice(fx, fy):
            lives -= 1; combo = 0
            popups.append(ScorePopup(bm.x, bm.y-20, "BOMB!", NEON_RED))
            for _ in range(40):
                particles.append(Particle(bm.x, bm.y, (255,130,0)))
            if lives <= 0: STATE = "GAMEOVER"

    # ── Miss fruits ───────────────────────────────────
    before = len(fruits)
    fruits = [f for f in fruits if f.y < HEIGHT+90 and not f.sliced]
    missed = before - len(fruits)
    if missed > 0:
        lives -= missed; combo = 0
        if lives <= 0: STATE = "GAMEOVER"

    bombs = [b for b in bombs if b.y < HEIGHT+90 and not b.sliced]

    # ── Particles ─────────────────────────────────────
    for p in particles: p.update(); p.draw(screen)
    particles = [p for p in particles if p.life > 0]

    # ── Trail ─────────────────────────────────────────
    trail.update(); trail.draw(screen)

    # ── Finger cursor ─────────────────────────────────
    if fx is not None:
        trail.add(fx, fy)
        # Outer glow
        g = make_glow(24, (255,40,40), 110)
        screen.blit(g, (fx-24, fy-24))
        pygame.draw.circle(screen, NEON_RED, (fx,fy), 11)
        pygame.draw.circle(screen, (255,180,180),(fx,fy), 5)
        pygame.draw.circle(screen, WHITE, (fx,fy), 2)

    prev_fx, prev_fy = fx, fy

    # ── Score popups ──────────────────────────────────
    for pop in popups: pop.update(); pop.draw(screen)
    popups = [p for p in popups if p.life > 0]

    # ── HUD ───────────────────────────────────────────
    draw_hud(screen, score, lives, high_score)
    pygame.display.flip()
    clock.tick(30)

cap.release()
landmarker.close()
pygame.quit()
