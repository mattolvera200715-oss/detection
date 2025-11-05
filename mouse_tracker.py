import pygame
import pydirectinput as pdi

# Keys:
#  Esc = Quit
#  F1  = Toggle tracking (when in TOGGLE mode)
#  F2  = Switch mode (TOGGLE <-> HOLD)
#  F3  = Toggle Focus-Guard (only active when window focused)
#  F4  = Toggle display mode (Exclusive Fullscreen <-> Borderless Fullscreen)
#  Hold activation (when in HOLD mode): hold Left Alt or Right Mouse Button

def main():
    # PyDirectInput config
    pdi.PAUSE = 0
    pdi.FAILSAFE = False

    pygame.init()
    display_mode = 0  # 0=Exclusive Fullscreen, 1=Borderless Fullscreen
    screen = set_display_mode(display_mode)
    clock = pygame.time.Clock()
    font = pygame.font.SysFont(None, 24)

    # State
    mode_hold = False           # False=TOGGLE, True=HOLD
    focus_guard = True          # Only active when our window has focus
    tracking_latch = True       # Used in TOGGLE mode
    tracking_active = False     # Effective (changes per-frame)
    prev_tracking_active = None
    rmb_held = False

    # Prepare relative motion
    pygame.mouse.get_rel()

    def compute_tracking_active():
        has_focus = pygame.key.get_focused()
        guard_ok = (not focus_guard) or has_focus
        if mode_hold:
            keys = pygame.key.get_pressed()
            hold_pressed = keys[pygame.K_LALT] or rmb_held
            return guard_ok and hold_pressed
        else:
            return guard_ok and tracking_latch

    def apply_grab(active: bool, force=False):
        nonlocal prev_tracking_active
        if force or active != prev_tracking_active:
            pygame.event.set_grab(active)
            pygame.mouse.set_visible(not active)
            if active:
                pygame.mouse.get_rel()  # reset accumulator when starting capture
            prev_tracking_active = active

    apply_grab(False, force=True)

    running = True
    while running:
        for event in pygame.event.get():
            if event.type == pygame.QUIT:
                running = False

            elif event.type == pygame.KEYDOWN:
                if event.key == pygame.K_ESCAPE:
                    running = False
                elif event.key == pygame.K_F1:
                    if not mode_hold:
                        tracking_latch = not tracking_latch
                elif event.key == pygame.K_F2:
                    mode_hold = not mode_hold
                elif event.key == pygame.K_F3:
                    focus_guard = not focus_guard
                elif event.key == pygame.K_F4:
                    # Toggle display mode
                    display_mode = 1 - display_mode
                    screen = set_display_mode(display_mode)
                    # Re-apply grab after mode switch
                    apply_grab(False, force=True)

            elif event.type == pygame.MOUSEBUTTONDOWN:
                if event.button == 3:  # Right mouse button
                    rmb_held = True
            elif event.type == pygame.MOUSEBUTTONUP:
                if event.button == 3:
                    rmb_held = False

            elif event.type == pygame.MOUSEMOTION:
                if tracking_active:
                    dx, dy = event.rel
                    if dx or dy:
                        pdi.moveRel(dx, dy)

        tracking_active = compute_tracking_active()
        apply_grab(tracking_active)

        # HUD (compact, single-line)
        screen.fill((10, 10, 10))
        hud = compact_hud_text(
            tracking_active=tracking_active,
            mode_hold=mode_hold,
            focus_guard=focus_guard,
            display_mode=display_mode,
            fps=int(clock.get_fps() or 0),
        )
        draw_hud(screen, font, hud)
        pygame.display.flip()
        clock.tick(240)

    apply_grab(False, force=True)
    pygame.quit()

def set_display_mode(mode: int):
    # mode 0: exclusive fullscreen; mode 1: borderless fullscreen
    if mode == 0:
        return pygame.display.set_mode((0, 0), pygame.FULLSCREEN)
    else:
        info = pygame.display.Info()
        return pygame.display.set_mode((info.current_w, info.current_h), pygame.NOFRAME)

def compact_hud_text(tracking_active, mode_hold, focus_guard, display_mode, fps):
    t = "ON" if tracking_active else "OFF"
    m = "HOLD" if mode_hold else "TOGGLE"
    fg = "ON" if focus_guard else "OFF"
    dm = "BRDL" if display_mode == 1 else "FULL"
    return f"T:{t}  M:{m}  FG:{fg}  DS:{dm}  FPS:{fps}  |  F1:Toggle  F2:Mode  F3:FG  F4:Disp  ESC:Quit  Hold:LALT/RMB"

def draw_hud(screen, font, text):
    # Draw a small translucent bar top-left
    pad = 8
    surf = font.render(text, True, (230, 230, 230))
    bg = pygame.Surface((surf.get_width() + pad*2, surf.get_height() + pad*2), pygame.SRCALPHA)
    bg.fill((0, 0, 0, 140))
    bg.blit(surf, (pad, pad))
    screen.blit(bg, (10, 10))

if __name__ == "__main__":
    main()
