import pygame
import sys
import numpy as np
import math
import random
from mido import MidiFile
import fluidsynth
import pretty_midi
import colorsys

# --- Global const ---
FORM = ": "
PLAYER1 = "Yes"
PLAYER2 = "No"
PLAYER1_FORM = PLAYER1 + FORM
PLAYER2_FORM = PLAYER2 + FORM

# Songs
SONGDIR = "songs/"
SONG = SONGDIR + "happy.mid"
INSTR = 10

# Screen
SCREEN_LENGTH = 700
SCREEN_WIDTH = 800
CENTER = np.array([SCREEN_LENGTH // 2, SCREEN_WIDTH // 2], dtype=float)

# Colors
RED = (220, 50, 47)
WHITE = (255, 255, 255)
BLACK = (0, 0, 0)
BLUE = (38, 139, 210)
BLACK = (0, 0, 0)

# Ball
AMORTISSEMENT = 0.9999
RAYON = 17
VELOCITY = np.array([random.uniform(-10, 10), random.uniform(-10, 10)], dtype=float)
VELOCITY2 = np.array([random.uniform(-10, 10), random.uniform(-10, 10)], dtype=float)
ACCELERATION = np.array([0, 0.3], dtype=float)

# Arcs 
ANGLE_SPEED = 0.015
NUM_ARCS = 51
BASE_RADIUS = 150
SPACING = 15
ARC_WIDTH = 5
ARC_SPAN = 10 * math.pi / 6
ARC_ANGLE_OFFSET = math.pi / 20  # 30° de décalage entre arcs

# Sounds
SOUNDIR = "sounds/"
GLASS = SOUNDIR  + "pop.wav"

# --- Classes ---
class Screen:
    def __init__(self):
        self.length = SCREEN_LENGTH
        self.width = SCREEN_WIDTH
        self.ptr = 0

class Balle:
    def __init__(self, pos,  velocity):
        self.position = pos
        self.radius = RAYON
        self.velocity = velocity
        self.acceleration = ACCELERATION
        self.score = 0
        self.trail = []

    def update_trail(self):
        self.trail.append(self.position.copy())
        if len(self.trail) > 15:
            self.trail.pop(0)

    def draw_trail(self, surface, couleur_base):
        trail_length = len(self.trail)
        for i, pos in enumerate(self.trail):
            alpha = int(255 * (i / trail_length))
            radius = int(self.radius * (i / trail_length))  # rétrécissement
            if radius < 1: continue  # évite les artefacts
            surf = pygame.Surface((radius*2, radius*2), pygame.SRCALPHA)
            pygame.draw.circle(surf, (*couleur_base, alpha), (radius, radius), radius)
            surface.blit(surf, (pos[0] - radius, pos[1] - radius))

class RotatingArc:
    def __init__(self, radius, angle_offset, number, color, direction):
        self.center = CENTER
        self.radius = radius
        self.width = ARC_WIDTH
        self.angle = angle_offset
        self.angle_span = ARC_SPAN
        self.number = number
        self.direction = direction

        # Couleurs : initiale, actuelle, et cible
        self.color = color

    def update(self, base_angle_speed, time):
        # Angle speed varies sinusoidally with time for smoother motion
        dynamic_speed = base_angle_speed * (1 + 0.5 * math.sin(time / 60.0))
        self.angle += dynamic_speed * self.direction

    def draw(self, surface, color=None):
        color_to_use = color if color else self.current_color
        start_angle = self.angle
        end_angle = self.angle + self.angle_span
        draw_smooth_arc(surface, color_to_use, self.radius, start_angle, end_angle,)

class Particle:
    def __init__(self, pos, color):
        self.pos = np.array(pos, dtype=float)
        self.velocity = np.random.uniform(-2, 2, size=2)
        self.life = 30  # frames
        self.color = color

    def update(self):
        self.pos += self.velocity
        self.life -= 1

    def draw(self, surface):
        if self.life > 0:
            alpha = max(0, int(255 * (self.life / 30)))
            surf = pygame.Surface((6, 6), pygame.SRCALPHA)
            surf.fill((*self.color, alpha))
            surface.blit(surf, self.pos)

# --- Fonctions ---
def draw_smooth_arc(surface, color, radius, start_angle, end_angle, segments=60):
    if abs(end_angle - start_angle) < 0.01:
        return  # Trop petit pour être visible
    points = []
    for i in range(segments + 1):
        theta = start_angle + (end_angle - start_angle) * (i / segments)
        x = CENTER[0] + radius * math.cos(theta)
        y = CENTER[1] + radius * math.sin(theta)
        points.append((x, y))
    for i in range(len(points) - 1):
        pygame.draw.line(surface, color, points[i], points[i + 1], ARC_WIDTH)

def create_rotating_arcs():
    global index_color
    arcs = []
    for i in range(NUM_ARCS):
        radius = BASE_RADIUS + i * SPACING
        if i % 2 == 0:
            offset = ARC_ANGLE_OFFSET
            direction = -1
        else:
            offset = -ARC_ANGLE_OFFSET
            direction = 1
        color = couleur_cyclique(index_color)
        index_color += 1
        new_arc = RotatingArc(radius, offset, i, color, direction)
        arcs.append(new_arc)
    return arcs

def update_ball(ball, arcs, glass_sound):
    global index_note
    ball.velocity += ball.acceleration
    ball.position += ball.velocity
    collided = False
    arcs_to_remove = []
    for arc in sorted(arcs, key=lambda a: abs(np.linalg.norm(ball.position - CENTER) - a.radius)):
        vec = ball.position - CENTER
        distance_to_arc = np.linalg.norm(vec)
        if abs(distance_to_arc - arc.radius) <= ball.radius:
            angle_balle = math.atan2(vec[1], vec[0]) % (2 * math.pi)
            start_angle = arc.angle % (2 * math.pi)
            end_angle = (arc.angle + arc.angle_span) % (2 * math.pi)
            if start_angle < end_angle:
                in_arc = start_angle <= angle_balle <= end_angle
            else:
                in_arc = angle_balle >= start_angle or angle_balle <= end_angle
            if in_arc:
                if not collided:
                    # Une seule collision est gérée par frame
                    diff = ball.position - CENTER
                    distance = np.linalg.norm(diff)
                    n = diff / distance
                    v = ball.velocity
                    ball.velocity = v - 2 * np.dot(v, n) * n
                    ball.velocity *= AMORTISSEMENT
                    ball.position = CENTER + n * (distance - ball.radius - 1)
                    #bounce_sound.play()
                    if 0 <= index_note < len(piano_notes):
                        note = piano_notes[index_note]
                        fs.noteon(0, note.pitch, note.velocity)
                        fs.noteoff(0, note.pitch)
                        index_note += 1
                    else:
                        index_note = 0
                    collided = True
            else:
                arcs_to_remove.append(arc)
    for arc in arcs_to_remove:
        # Générer des particules tout le long de l’arc
        num_particles = 50
        for i in range(num_particles):
            theta = arc.angle + (arc.angle_span * i / num_particles)
            x = CENTER[0] + arc.radius * math.cos(theta)
            y = CENTER[1] + arc.radius * math.sin(theta)
            particles.append(Particle((x, y), arc.color))
        recycled_arc = arcs.pop(0)
        new_radius = BASE_RADIUS + len(arcs) * SPACING
        new_number = max(a.number for a in arcs) + 1
        direction = arcs[-2].direction
        offset = arcs[-2].angle
        recycle_arc(recycled_arc, new_radius, new_number, direction, offset)
        arcs.append(recycled_arc)
        glass_sound.play()
        ball.score += 1
        if arcs:
            for i, arc in enumerate(arcs):
                arc.number = i

def recycle_arc(arc, new_radius, number, direction, offset):
    global index_color
    arc.radius = new_radius
    arc.number = number
    arc.direction = direction
    arc.color = couleur_cyclique(index_color)
    index_color += 1
    arc.angle = offset

# Charger les notes d’un fichier MIDI
def extract_midi_notes(filename):
    midi = MidiFile(filename)
    notes = []
    for msg in midi:
        if msg.type == 'note_on' and msg.velocity > 0:
            notes.append(msg.note)
    return notes

def update_arc_reduction(balls, arcs):
    if not arcs:
        return
    arc_le_plus_petit = min(arcs, key=lambda arc: arc.radius)
    rayon = arc_le_plus_petit.radius
    # Vérifier si toutes les balles sont plus proches du centre que cet arc
    toutes_plus_proches = all(np.linalg.norm(ball.position - CENTER) + ball.radius + 1 < rayon for ball in balls)
    if toutes_plus_proches:
        for arc in arcs:
            if arc.radius - SPACING >= BASE_RADIUS + arc.number * SPACING:
                arc.radius -= SPACING

def couleur_cyclique(i, vitesse=0.01):
    hue = (i * vitesse) % 1.0
    saturation = 1.0
    value = 1.0
    r, g, b = colorsys.hsv_to_rgb(hue, saturation, value)
    return int(r * 255), int(g * 255), int(b * 255)

# --- Initialisation ---
# Screen init
pygame.init()
pygame.font.init()
screen = Screen()
screen.ptr = pygame.display.set_mode((screen.length, screen.width))

# Font init
font = pygame.font.SysFont('Verdana', 40, True)  # (nom, taille)
winner_text = ""
winner_font = pygame.font.SysFont("Verdana", 80, True)
winner_alpha = 0

# Sound init
pygame.mixer.init()
midi_data = pretty_midi.PrettyMIDI(SONG)
piano = midi_data.instruments[INSTR]
piano_notes = sorted(piano.notes, key=lambda n: n.start)
index_note = 0
fs = fluidsynth.Synth()
fs.start(driver="dsound")
sfid = fs.sfload("FluidR3_GM.sf2")  # Remplace par le chemin vers ton SoundFont
fs.program_select(0, sfid, 0, piano.program)  # programme 2 = piano
glass_sound = pygame.mixer.Sound(GLASS)
glass_sound.set_volume(0.1)

# Color init
index_color = random.randint(0, 100)

# Ball init
balle = Balle(np.array([screen.length // 2 - 30, screen.width // 2 - 50], dtype=float), VELOCITY)
balle2 = Balle(np.array([screen.length // 2 + 30, screen.width // 2 - 50], dtype=float), VELOCITY2)

# Score init
text1 = PLAYER1_FORM + str(balle.score)
text2 = PLAYER2_FORM + str(balle2.score)

# Particle init
particles = []

# Arc init
rotating_arcs = create_rotating_arcs()

# Countdown
for i in range(3, 0, -1):
    screen.ptr.fill(BLACK)
    for arc in rotating_arcs:
        arc.draw(screen.ptr, arc.color)
    pygame.draw.circle(screen.ptr, RED, balle.position.astype(int), balle.radius)
    pygame.draw.circle(screen.ptr, BLUE, balle2.position.astype(int), balle2.radius)
    pygame.draw.rect(screen.ptr, (0, 0, 0, 200), (0, 0, screen.length, 110))
    overlay = pygame.Surface((screen.length, 110), pygame.SRCALPHA)
    overlay_color = (30, 30, 30, 180)  # gris neutre
    overlay.fill(overlay_color)
    screen.ptr.blit(overlay, (0, 0))
    shadow_offset = 2
    score_red = font.render(text1, True, RED)
    shadow_red = font.render(text1, True, (0, 0, 0))
    score_blue = font.render(text2, True, BLUE)
    shadow_blue = font.render(text2, True, (0, 0, 0))
    x1 = 35
    screen.ptr.blit(shadow_red, (x1 + shadow_offset, 20 + shadow_offset))
    screen.ptr.blit(score_red, (x1, 10))
    x2 = screen.length - score_blue.get_width() - 35
    screen.ptr.blit(shadow_blue, (x2 + shadow_offset, 20 + shadow_offset))
    screen.ptr.blit(score_blue, (x2, 10))
    timer_str = f"{max(0, 70) // 60:02}:{max(0, 70) % 60:02}"
    timer_text = font.render(timer_str, True, WHITE)
    timer_rect = timer_text.get_rect(center=(screen.length // 2, 80))
    screen.ptr.blit(timer_text, timer_rect)
    countdown_text = winner_font.render(str(i), True, WHITE)
    countdown_rect = countdown_text.get_rect(center=(screen.length // 2, screen.width // 2))
    screen.ptr.blit(countdown_text, countdown_rect)
    pygame.display.flip()
    pygame.time.delay(1000)  # Pause 1 seconde

# Time init
clock = pygame.time.Clock()
running = True  # Commence en pause
countdown_seconds = 70
start_ticks = pygame.time.get_ticks()
game_ended = False
extra_time_added = False

# --- Boucle principale ---
while 1:
    time = pygame.time.get_ticks() / 1000  # temps en secondes
    for event in pygame.event.get():
        if event.type == pygame.QUIT:
            pygame.quit()
            sys.exit()
        elif event.type == pygame.KEYDOWN:
            if event.key == pygame.K_SPACE:
                running = not running
    # Décompte (countdown)
    elapsed_time = (pygame.time.get_ticks() - start_ticks) // 1000
    remaining_time = countdown_seconds - elapsed_time
    if running:
        if not game_ended and remaining_time <= 0:
            if balle.score != balle2.score:
                game_ended = True
                if balle.score > balle2.score:
                    winner_text = PLAYER1 + " WINS"
                    winner_color = RED
                else:
                    winner_text = PLAYER2 + " WINS"
                    winner_color = BLUE
                rotating_arcs.clear()
                particles.clear()
                winner_alpha = 0
            else:
                if not extra_time_added:
                    countdown_seconds += 5  # Ajoute 5 sec en cas d'égalité
                    extra_time_added = True
        # Calcul du bonus de vitesse si score trop déséquilibré
        score_diff = balle.score - balle2.score
        speed_boost1 = 1.0
        speed_boost2 = 1.0
        if abs(score_diff) >= 5:
            boost_factor = max(1, min(2, abs(score_diff) // 10))
            if score_diff < 0:
                speed_boost1 = boost_factor
            else:
                speed_boost2 = boost_factor
        # Appliquer le boost de vitesse
        balle.velocity *= speed_boost1
        balle2.velocity *= speed_boost2
        update_ball(balle, rotating_arcs, glass_sound)
        update_ball(balle2, rotating_arcs, glass_sound)
        balle.velocity /= speed_boost1
        balle2.velocity /= speed_boost2
        balls = [balle, balle2]
        update_arc_reduction(balls, rotating_arcs)
        time = pygame.time.get_ticks() / 1000  # Temps en secondes
        for arc in rotating_arcs:
            arc.update(ANGLE_SPEED, time)
        balle.update_trail()
        balle2.update_trail()
        for p in particles[:]:
            p.update()
            if p.life <= 0:
                particles.remove(p)
    # Fond de l'écran
    screen.ptr.fill(BLACK)
    # Rectangle semi-transparent en haut pour les scores et le chrono
    overlay = pygame.Surface((screen.length, 110), pygame.SRCALPHA)
    # Couleur du fond dynamique : bleu si joueur 2 mène, rouge si joueur 1 mène, gris sinon
    if balle.score > balle2.score:
        overlay_color = (80, 0, 0, 180)  # rouge foncé
    elif balle2.score > balle.score:
        overlay_color = (0, 0, 80, 180)  # bleu foncé
    else:
        overlay_color = (30, 30, 30, 180)  # gris neutre
    balle.draw_trail(screen.ptr, RED)
    balle2.draw_trail(screen.ptr, BLUE)
    pygame.draw.circle(screen.ptr, RED, balle.position.astype(int), balle.radius)
    pygame.draw.circle(screen.ptr, BLUE, balle2.position.astype(int), balle2.radius)
    for arc in rotating_arcs:
        arc.draw(screen.ptr, arc.color)
    for p in particles:
        p.draw(screen.ptr)
    # Score + Timer
    pygame.draw.rect(screen.ptr, (0, 0, 0, 200), (0, 0, screen.length, 110))
    overlay.fill(overlay_color)
    screen.ptr.blit(overlay, (0, 0))
    shadow_offset = 2
    # Score Player 1
    text1 = PLAYER1_FORM + str(balle.score)
    score_red = font.render(text1, True, RED)
    shadow_red = font.render(text1, True, (0, 0, 0))
    # Position fixe à 40px du bord gauche
    x1 = 35
    screen.ptr.blit(shadow_red, (x1 + shadow_offset, 20 + shadow_offset))
    screen.ptr.blit(score_red, (x1, 10))
    # Score Player 2
    text2 = PLAYER2_FORM + str(balle2.score)
    score_blue = font.render(text2, True, BLUE)
    shadow_blue = font.render(text2, True, (0, 0, 0))
    # Position fixe à 40px du bord droit
    x2 = screen.length - score_blue.get_width() - 35
    screen.ptr.blit(shadow_blue, (x2 + shadow_offset, 20 + shadow_offset))
    screen.ptr.blit(score_blue, (x2, 10))
    # Timer centré
    timer_str = f"{max(0, remaining_time) // 60:02}:{max(0, remaining_time) % 60:02}"
    timer_text = font.render(timer_str, True, WHITE)
    timer_rect = timer_text.get_rect(center=(screen.length // 2, 80))
    screen.ptr.blit(timer_text, timer_rect)
    if game_ended:
        if winner_alpha < 255:
            winner_alpha += 3  # vitesse du fondu
        winner_surf = winner_font.render(winner_text, True, winner_color)
        winner_overlay = pygame.Surface(winner_surf.get_size(), pygame.SRCALPHA)
        winner_overlay.fill((0, 0, 0, 0))
        winner_overlay.blit(winner_surf, (0, 0))
        winner_overlay.set_alpha(winner_alpha)
        x = screen.length // 2 - winner_surf.get_width() // 2
        y = screen.width // 2 - winner_surf.get_height() // 2
        screen.ptr.blit(winner_overlay, (x, y))
    pygame.display.flip()
    clock.tick(60)
# Fin de la boucle du jeu — enregistrement vidéo
pygame.quit()  # Ferme proprement Pygame (mais après avoir capturé les frames)
sys.exit()
